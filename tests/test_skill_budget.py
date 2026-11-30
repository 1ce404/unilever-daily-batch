"""用户 11-24：skill 不能越写越大。SKILL.md 每次都进 agent 上下文，只放流程与铁律；规则正文放 config / references，
卡审库这类数据只给脚本读。这里给常驻文本设上限，超了就该拆，不该加。"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------- 脚本白名单（用户 2026-11-30）----------
# 平台操作全部走 Clipo Remix MCP。脚本只做飞书排期、写稿上下文、文案门禁、人审记录与版本同步。
# 新增脚本即测试失败：先确认 MCP 做不到、且属于这五类职责，再经用户同意改这份名单。
ALLOWED_SCRIPTS = {"common.py", "fetch_sources.py", "parse_schedule.py", "overview.py",
                   "brief_card.py", "lint_copy.py", "review_doc.py", "sync_skill.py"}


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

    def test_copy_rules_exclude_aigc_notes(self):
        """任务卡打印产品 rules：只放写稿规则，AIGC 画面规则放 aigc_notes。"""
        for f in (ROOT / "config").glob("*/*.json"):
            for r in json.loads(f.read_text()).get("rules") or []:
                self.assertFalse(r.startswith("外貌（用户 11-18）"), f"{f.name}: 外貌规则属于 aigc_notes")


if __name__ == "__main__":
    unittest.main()
