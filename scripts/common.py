# ---------- 文件契约 ----------
# [INPUT]: 依赖 Python 标准库读取配置、解析表格与计算文案指纹。
#          通过 lark-cli 读取飞书文档；读取品牌、产品配置与金标脚本。
# [OUTPUT]: 提供配置合并、卡审库读取、飞书读取、表格解析、分句与字幕宽度计算。
#           提供 brief 筛选、单稿交付上限、文案、AIGC 素材与 demo 人审校验、单条 demo 委托许可、品牌文件命名；demo 默认开启。
#           提供单脚本交付上限、按交付数计算AI分镜素材池下限、平台脚本标题与分享/分组名。
#           分享名支持任务产品机制 delivery_product_naming / delivery_grams、明确的关键词与分类；缺省读产品配置和排期。
# [POS]: scripts 的共享规则底座；排期、文案与人审命令依赖它。平台操作由 Clipo Remix MCP 完成，本文件不调平台。
#        人审凭据绑定文案指纹，防止改稿沿用旧批准。
# [PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""Shared helpers: config loading, Feishu fetch via lark-cli, HTML-ish table parsing, clause splitting."""
import csv
import functools
import html
import json
import re
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MAX_SCRIPT_DELIVERIES = 20


def ai_pool_minimum(deliveries):
    """Minimum distinct usable AI sources per shot for a batch of deliverable videos."""
    if type(deliveries) is not int or deliveries < 1:
        raise ValueError("交付数量必须是正整数")
    return max(4, (deliveries * 4 + 9) // 10)


def load_config(path_or_key):
    """Brand file config/<brand>.json (sources, store mapping, shared rules) merged with one file per
    product under config/<brand>/<product_key>.json. Scripts see cfg["products"][key] as before."""
    p = Path(path_or_key)
    if not p.exists():
        p = SKILL_DIR / "config" / f"{path_or_key}.json"
    cfg = json.loads(p.read_text())
    cfg.setdefault("products", {})
    for f in sorted((p.parent / p.stem).glob("*.json")):
        cfg["products"][f.stem] = json.loads(f.read_text())
    return cfg


# ---------- 卡审库（用户 11-24）----------
# 产品 config 写 "review_blocks": "<库名>" 时启用 references/review-blocks/<库名>.csv。
# 库是数据，不进 SKILL.md：lint 按它机械拦文案，brief_card 只打一行指引；AIGC 提示词按画面条目自查。
@functools.lru_cache(maxsize=None)
def _review_rows(name):
    path = SKILL_DIR / "references" / "review-blocks" / f"{name}.csv"
    rows = []
    with path.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            phrase = (r.get("违规词/表述") or "").strip()
            if phrase:
                rows.append({"id": r["卡审点"], "name": r["卡审点名称"], "dim": r["维度"], "risk": r["风险等级"],
                             "phrase": phrase, "fix": (r.get("合规替换建议") or "").strip() or "直接删除"})
    return tuple(rows)


def review_blocks(product, kind=None):
    """产品启用的卡审条目。kind="copy" 只要文案相关（维度含 文案 / 医疗混淆 / 资质 / 功效 / 违禁词），
    kind="visual" 只要纯画面条目；产品 allow_words 里的说法不拦。"""
    name = (product or {}).get("review_blocks")
    if not name:
        return []
    allow = set(product.get("allow_words") or [])
    copy_dims = ("文案", "医疗混淆", "资质", "功效", "违禁词")
    out = []
    for r in _review_rows(name):
        if r["phrase"] in allow:
            continue
        is_copy = any(d in r["dim"] for d in copy_dims) and r["dim"] not in ("画面", "画面·资质")
        if kind == "copy" and not is_copy or kind == "visual" and is_copy:
            continue
        out.append(r)
    return out


def lark_fetch(doc_url):
    """Return the document body (Lark XML-ish markdown) of a wiki/docx URL."""
    out = subprocess.run(
        ["lark-cli", "docs", "+fetch", "--doc", doc_url, "--doc-format", "markdown"],
        capture_output=True, text=True, timeout=180,
    )
    if out.returncode != 0:
        raise RuntimeError(f"lark-cli fetch failed for {doc_url}: {out.stderr[-800:]}")
    data = json.loads(out.stdout)
    if not data.get("ok"):
        raise RuntimeError(f"lark-cli fetch error for {doc_url}: {json.dumps(data, ensure_ascii=False)[:800]}")
    return data["data"]["document"]["content"]


def cell_text(raw):
    """Lark cell HTML → plain text, keeping <br/> as newlines."""
    t = re.sub(r"<br\s*/?>", "\n", raw)
    t = re.sub(r"<[^>]+>", "", t)
    return html.unescape(t).strip()


def parse_table(table_html, spans=False):
    """Expand a Lark <table> (with rowspan/colspan) into a rectangular grid of plain-text cells.
    spans=True returns (text, colspan) per cell: the master schedule writes a weekly total as one colspan="5" cell."""
    rows = re.findall(r"<tr>(.*?)</tr>", table_html, re.S)
    grid, carry = [], {}  # carry[col] = [remaining_rows, text]
    for row in rows:
        cells = re.findall(r"<t([dh])([^>]*)>(.*?)</t[dh]>", row, re.S)
        out, col = [], 0
        pending = list(cells)
        while pending or col in carry:
            if col in carry:
                left, text = carry[col]
                out.append(text)
                if left <= 1:
                    del carry[col]
                else:
                    carry[col] = [left - 1, text]
                col += 1
                continue
            _, attrs, raw = pending.pop(0)
            text = cell_text(raw)
            rs = int((re.search(r'rowspan="(\d+)"', attrs) or [0, 1])[1])
            cs = int((re.search(r'colspan="(\d+)"', attrs) or [0, 1])[1])
            for _ in range(cs):
                out.append((text, cs) if spans else text)
                if rs > 1:
                    carry[col] = [rs - 1, (text, cs) if spans else text]
                col += 1
        grid.append(out)
    return grid


def split_clauses(text):
    """Split copy into short clauses on reading punctuation; decimal points (89.9) don't split."""
    text = re.sub(r"\[#[^\]]*\]", "", text)
    parts = re.split(r"[，。！？；：、…!?;:,]|(?<!\d)\.|\.(?!\d)", text)
    return [p.strip(" 　“”\"'（）()【】") for p in parts if p.strip(" 　“”\"'（）()【】")]


def visible_len(s):
    return len(re.sub(r"\s", "", s))


def display_len(s):
    """Subtitle width: a CJK character is 1, a half-width letter or digit is 0.5 (HONOR X7e = 4)."""
    s = re.sub(r"\s", "", s)
    return sum(0.5 if ord(ch) < 128 else 1 for ch in s)


def normalize_copy(text):
    """For exact-match comparison: drop voice instructions, punctuation and whitespace."""
    t = re.sub(r"\[#[^\]]*\]", "", text)
    t = re.sub(r"[\s，。！？；：、…,.!?;:“”\"'（）()【】~～]", "", t)
    return t.lower()


def seg_alts(seg):
    """Other ways to say this line (team scripts give 2~3 per line). Stored as a list; a string is one alternative."""
    a = seg.get("alt") or []
    return [a] if isinstance(a, str) else [x for x in a if x]


def voiced(segs):
    """The spoken segments. A `silent` segment (user 11-11: open on a pinned 爆款 clip with its own sound, no
    voiceover) has no copy; every copy check and the platform's voiceover rewrite skip it."""
    return [s for s in segs or [] if not s.get("silent")]


def copy_hash(brief):
    """Fingerprint of the copy a reviewer saw. Approval is only valid while this still matches."""
    import hashlib
    body = "\n".join(f"{x.get('id')}|{x.get('role')}|{x.get('text', '')}" + "".join(f"|{a}" for a in seg_alts(x))
                     + (f"|footage:{(x.get('footage') or {}).get('segment_id')}" if x.get("silent") else "")
                     for x in brief.get("segments") or [])
    return hashlib.sha1(body.encode()).hexdigest()[:12]


def permits_preview(brief):
    """用户委托“先做 demo、稍后客户检查”时的单条许可；不是人审通过，不放行量产。"""
    a = brief.get("demo_production_authorization") or {}
    return (brief.get("status") == "draft" and brief.get("demo_first", True) is True
            and not brief.get("approval") and not brief.get("demo_approval")
            and a.get("mode") == "demo_only_before_review" and a.get("by") == "用户"
            and isinstance(a.get("instruction"), str) and bool(a["instruction"].strip())
            and a.get("quantity") == 1 and type(a.get("quantity")) is int
            and a.get("copy_hash") == copy_hash(brief)
            and sorted(a.get("ai_tags") or []) == aigc_tags(brief)
            and a.get("review_pending") is True)


def script_quantity_problem(brief):
    quantity = brief.get("quantity")
    if quantity is None:
        return None
    if type(quantity) is not int or quantity < 1:
        return "单脚本交付数量必须是正整数"
    if quantity > MAX_SCRIPT_DELIVERIES:
        return f"单脚本交付需求 {quantity} 条超过上限 {MAX_SCRIPT_DELIVERIES} 条，必须拆稿"
    return None


def approval_problem(brief):
    """Why this brief may not go to Clipo. Demo-only permission never changes approval."""
    quantity_issue = script_quantity_problem(brief)
    if quantity_issue:
        return quantity_issue
    if permits_preview(brief):
        return None
    if brief.get("status") != "approved":
        return f"status={brief.get('status')}（未审核通过）"
    a = brief.get("approval") or {}
    if not a.get("by"):
        return "没有审核记录：status 是手改的，要走 review_doc.py sync 或 approve"
    if a.get("copy_hash") != copy_hash(brief):
        return f"{a['by']} 审过之后文案又改了，要重新给人看"
    return None


def demo_first(cfg, brief):
    """用户 11-22：所有品牌都走 脚本人审 →（AIGC 素材人审）→ 每个脚本 1 条 demo 人审 → 量产。
    默认开启；只有 brief / config 显式写 false 才跳过（须是用户原话授权）。"""
    return bool(brief.get("demo_first", cfg.get("demo_first", True)))


def aigc_tags(brief):
    """brief 画面计划里引用的 AI 素材标签（以「AI」开头）。"""
    return sorted({t for sg in brief.get("segments") or []
                   for t in (sg.get("visual_tags") or []) + ((sg.get("footage_pool") or {}).get("tags") or [])
                   if t.startswith("AI")})


def aigc_problem(brief):
    """用户 11-22：脚本要用 AIGC 素材时，素材先给人审，通过后才出 demo。None = 可以提交。
    审核凭据记住当时审过的标签；画面计划新增未审的 AI 标签要重新给人看。"""
    if permits_preview(brief):
        return None
    tags = aigc_tags(brief)
    if not tags:
        return None
    a = brief.get("aigc_approval") or {}
    if not a.get("by"):
        return f"AIGC 素材 {tags} 还没人审过（review_doc.py approve-aigc）"
    missing = sorted(set(tags) - set(a.get("tags") or []))
    if missing:
        return f"{a['by']} 审过素材之后画面计划又加了 {missing}，要重新给人看"
    return None


def demo_problem(brief):
    """Why this demo-first brief may not go to bulk yet, or None. Only a person's recorded OK of the demo counts,
    and it must be for the copy the platform script was built from."""
    a = brief.get("demo_approval") or {}
    if not a.get("by"):
        return "demo 还没人审过（review_doc.py approve-demo）"
    if a.get("copy_hash") != copy_hash(brief):
        return f"{a['by']} 审过 demo 之后文案又改了，要重新出 demo"
    return None


def load_gold(cfg, product_key=None):
    """Gold scripts for the brand; with product_key, only that product's (each script carries `product`)."""
    p = SKILL_DIR / "gold" / f"{cfg['brand_key']}.json"
    scripts = json.loads(p.read_text())["scripts"] if p.exists() else []
    return [g for g in scripts if not product_key or g.get("product", "2x") == product_key]


def day_briefs(run, cfg):
    """All briefs of this brand in a day folder (several brands share runs/<day>/briefs/)."""
    out = []
    for p in sorted((Path(run) / "briefs").glob("*.json")):
        b = json.loads(p.read_text())
        if b.get("brand", cfg["brand_key"]) == cfg["brand_key"]:
            out.append(b)
    return out


def out_name(cfg, name):
    """Per-brand file name inside a day folder. 清扬 keeps the bare names (existing runs)."""
    if cfg["brand_key"] == "qingyang":
        return name
    stem, dot, ext = name.partition(".")
    return f"{stem}-{cfg['brand_key']}{dot}{ext}"


# ---------- 平台命名与改写要求（MCP 建脚本、分享时照抄） ----------
def video_title(cfg, brief, n=None):
    """平台脚本标题（n 给了就是单条视频名），按 config naming。"""
    prod = cfg["products"][brief["product_key"]]
    fmt = cfg["naming"] if n else cfg["naming"].replace("-V{n:02d}", "")
    return fmt.format(
        date=brief["date"].replace("-", "")[4:], brief_no=brief["brief_id"].split("-")[-1], n=n,
        product=prod["full_name"], selling_point=brief.get("selling_point") or "机制",
        audience=brief.get("audience") or "通用", direction=brief["direction"].replace("/", "-"))


def direction_tags(cfg, brief):
    """交付名里的二级标签 / 十大类型（用户 11-10），从排期方向匹配；brief 字段优先。"""
    dt = cfg.get("direction_tags") or {}
    hit = next((r for r in dt.get("rules", []) if any(m in (brief.get("direction") or "") for m in r["match"])),
               dt.get("default") or {"video_type": "", "content_type": ""})
    return {"video_type": brief.get("video_type") or hit["video_type"],
            "content_type": brief.get("content_type") or hit["content_type"]}


def delivery_name(cfg, brief, briefs):
    """分享名（用户 11-06：TZ-26-1106-LUX-精油香氛-brief1）。brief n 按同日同产品 brief 顺序计数；
    brief 的 delivery_date / delivery_no 覆盖日期与序号；delivery_keyword、direction_core、direction_detail 可显式指定。
    没有 delivery_naming 时用脚本标题。"""
    fmt = cfg.get("delivery_naming")
    if not fmt or brief.get("delivery_legacy_name"):
        return video_title(cfg, brief)
    day = lambda b: b.get("delivery_date") or b["date"].replace("-", "")[4:]
    if brief.get("delivery_no"):
        n = brief["delivery_no"]
    else:
        same = sorted(x["brief_id"] for x in briefs if x["product_key"] == brief["product_key"] and day(x) == day(brief)
                      and not x.get("delivery_no"))
        n = same.index(brief["brief_id"]) + 1
    prod = cfg["products"][brief["product_key"]]
    tags = direction_tags(cfg, brief)
    camp = cfg.get("campaign")
    in_camp = camp and brief.get("date", "") <= camp["until"]
    clause = re.split(r"[，,。！？!?；;、]", ((voiced(brief.get("segments")) or [{}])[0]).get("text", ""))[0]
    first = brief.get("delivery_keyword") or re.sub(r"[^一-鿿A-Za-z0-9]", "", clause)[:5]
    direction = (brief.get("direction") or "").translate(str.maketrans({"（": "(", "）": ")", "｜": "|", "/": "|"}))
    direction_core = brief.get("direction_core")
    if not direction_core:
        direction_core = re.sub(r"^(?:aigc|ai)\s*", "", direction.split("(", 1)[0], flags=re.I)
    detail_match = re.search(r"\(([^()]*)\)", direction)
    direction_detail = brief.get("direction_detail") or brief.get("direction_note") or (detail_match.group(1) if detail_match else "")
    name = fmt.format(yy=brief["date"][2:4], yymmdd=brief["date"].replace("-", "")[2:], date=day(brief),
                      brand_tag=cfg.get("brand_tag", cfg["brand"]),
                      product_short=prod.get("short_name", brief["product_key"]),
                      product_naming=brief.get("delivery_product_naming") or prod.get("naming_product", prod.get("short_name", brief["product_key"])),
                      grams=brief.get("delivery_grams") or prod.get("naming_grams") or "（克数待确认）",
                      naming_code=prod.get("naming_code") or "（产品段待确认）",
                      campaign=camp["name"] if in_camp else "", video_type=tags["video_type"],
                      content_type=tags["content_type"], keyword=first, n=n,
                      brief_no=int(re.sub(r"\D", "", brief["brief_id"].split("-")[-1]) or 0), direction=direction,
                      direction_core=direction_core, direction_detail=direction_detail)
    return re.sub(r"--+", "-", name)


def group_name(cfg, day):
    """当天交付分组名（day = YYYYMMDD），按 config delivery_group_naming。"""
    camp = cfg.get("campaign")
    in_camp = camp and f"{day[:4]}-{day[4:6]}-{day[6:8]}" <= camp["until"]
    return re.sub(r"--+", "-", cfg.get("delivery_group_naming", "{date}-{brand_tag}").format(
        yy=day[2:4], yymmdd=day[2:8], date=day[4:8], brand_tag=cfg.get("brand_tag", cfg["brand"]),
        campaign=camp["name"] if in_camp else ""))
