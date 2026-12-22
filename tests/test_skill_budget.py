"""Protect the small entrypoint, local-only helper boundary and schema integrity."""
import json
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent


# ---------- 脚本白名单（用户 2026-11-30）----------
# 平台操作全部走 Clipo Remix MCP。脚本只做飞书排期、写稿上下文、任务卡、人审记录与版本同步。
# 新增脚本即测试失败：先确认 MCP 做不到、且属于这五类职责，再经用户同意改这份名单。
ALLOWED_SCRIPTS = {"common.py", "fetch_sources.py", "parse_schedule.py", "overview.py",
                   "brief_card.py", "review_doc.py", "sync_skill.py"}


class Budget(unittest.TestCase):
    def test_no_new_scripts(self):
        actual = {p.name for p in (ROOT / "scripts").glob("*.py")}
        self.assertEqual(actual, ALLOWED_SCRIPTS, "skill 不加脚本：平台能力用 MCP；确需新增先问用户")

    def test_scripts_never_call_platform(self):
        for p in (ROOT / "scripts").glob("*.py"):
            text = p.read_text()
            for marker in ("clipo-remix.tezign.com", "/api/v1", "urllib.request", "import requests"):
                self.assertNotIn(marker, text, f"{p.name} 直接调平台：平台操作走 MCP")

    def test_skill_md_stays_small(self):
        n = len((ROOT / "SKILL.md").read_text())
        self.assertLessEqual(n, 7000, f"SKILL.md {n} 字符：规则正文移到 references/ 或 config，不往主流程加")

    def test_local_reading_paths_resolve_within_the_installed_skill(self):
        # Platform chapters come from MCP. Relative links must work in a standalone install.
        for source in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", source.read_text()):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                with self.subTest(source=source.name, link=link):
                    target = (source.parent / unquote(url.path)).resolve()
                    self.assertIn(ROOT, target.parents)
                    self.assertTrue(target.is_file(), target)

    def test_json_config_remains_readable_and_has_real_product_identity(self):
        for f in (ROOT / "config").rglob("*.json"):
            d = json.loads(f.read_text())
            if f.parent.parent == ROOT / "config":
                self.assertTrue(d.get("full_name"), str(f))
                self.assertTrue(d.get("clipo_product_id"), str(f))



if __name__ == "__main__":
    unittest.main()
