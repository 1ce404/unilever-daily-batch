# [INPUT]: 品牌／产品定位、飞书原文、人审原话与当前任务内容。
# [OUTPUT]: 文案、画面、时长与转场的分阶段确认记录，配置与表格读取，交付命名。
# [POS]: 本地辅助共享模块，平台操作只用 MCP。
"""Shared helpers: config loading, Feishu fetch via lark-cli, HTML-ish table parsing, clause splitting."""
import html
import json
import re
import subprocess
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent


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


def seg_alts(seg):
    """Other ways to say this line (team scripts give 2~3 per line). Stored as a list; a string is one alternative."""
    a = seg.get("alt") or []
    return [a] if isinstance(a, str) else [x for x in a if x]


def segment_type(segment):
    """Accept native script rows and the legacy silent opening."""
    return segment.get("type") or ("original" if segment.get("silent") else "dubbing")


def seg_text(segment):
    return segment.get("text", segment.get("content")) or ""


def segment_visual(segment):
    visual = segment.get("visual")
    return visual if isinstance(visual, dict) else {}


def voiced(segs):
    return [s for s in segs or [] if segment_type(s) == "dubbing"]


def _fingerprint(body):
    import hashlib
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:16]


def copy_hash(brief):
    """G1 covers the wording and visual conditions, independently of later resource settings."""
    body = {key: brief[key] for key in ("product_key", "product_id", "script_id", "title") if key in brief}
    body["language"] = (brief.get("config") or {}).get("language", "中文")
    fields = ("id", "alt", "visual", "visual_tags", "visual_query", "footage", "footage_pool")
    body["segments"] = []
    for segment in brief.get("segments") or []:
        item = {key: segment[key] for key in fields if key in segment}
        item["content"] = seg_text(segment)
        item["type"] = segment_type(segment)
        item["ai_rewrite"] = segment.get("ai_rewrite", True)
        if isinstance(item.get("visual"), dict):
            # Transitions live inside visual but are configured after copy approval.
            visual = {k: v for k, v in item["visual"].items() if k not in ("shot_transitions", "shot_transition")}
            visual.setdefault("arrangement_mode", "random_interval")
            item["visual"] = visual
        body["segments"].append(item)
    return _fingerprint(body)


def configuration_hash(brief):
    """G2 and demo approval cover both the accepted script and every resource/segment setting."""
    fields = ("sticker", "sound_effects", "remotion_effects", "tts", "split_screen", "effect", "transition")
    settings = []
    for segment in brief.get("segments") or []:
        item = {key: segment.get(key) for key in fields}
        item.update(id=segment.get("id"), show_subtitle=segment.get("show_subtitle", True))
        if segment_type(segment) == "original" and segment.get("duration_seconds") is not None:
            item["duration_seconds"] = segment["duration_seconds"]
        # An explicit empty list requests a hard cut even when a legacy value is present.
        visual = segment_visual(segment)
        transitions = visual.get("shot_transitions")
        if transitions is None and visual.get("shot_transition"):
            transitions = [visual["shot_transition"]]
        if transitions:
            item["shot_transitions"] = transitions
        settings.append(item)
    return _fingerprint({"copy_hash": copy_hash(brief), "video": brief.get("video"),
                         "config": brief.get("config"), "vo_rewrite_prompt": brief.get("vo_rewrite_prompt") or "",
                         "segment_settings": settings})


def demo_hash(brief):
    """A rebuilt demo needs its own release even when the script and settings are unchanged."""
    return _fingerprint({"configuration_hash": configuration_hash(brief), "job_id": brief.get("job_id"),
                         "demo_cut_ids": sorted(set(brief.get("demo_cut_ids") or []))})


def brief_hash(brief):
    """Production arrangement approval is separate from script approval."""
    import hashlib
    fields = ("product_key", "channel", "quantity", "delivery_date", "direction")
    body = {key: brief.get(key) for key in fields}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def permits_preview(brief):
    """用户委托“先做 demo、稍后客户检查”时的单条许可；不是人审通过，不放行量产。"""
    a = brief.get("demo_production_authorization") or {}
    return (brief.get("status") == "draft" and brief.get("demo_first", True) is True
            and not brief.get("approval") and not brief.get("demo_approval")
            and a.get("mode") == "demo_only_before_review" and a.get("by") == "用户"
            and isinstance(a.get("instruction"), str) and bool(a["instruction"].strip())
            and a.get("quantity") == 1 and type(a.get("quantity")) is int
            and a.get("copy_hash") == copy_hash(brief)
            and a.get("configuration_hash") == configuration_hash(brief)
            and sorted(a.get("ai_tags") or []) == aigc_tags(brief)
            and a.get("review_pending") is True)


def script_quantity_problem(brief):
    quantity = brief.get("quantity")
    if quantity is None:
        return None
    if type(quantity) is not int or quantity < 1:
        return "单脚本交付数量必须是正整数"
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
        return "没有人审记录，要走 review_doc.py sync 或 approve"
    if a.get("copy_hash") != copy_hash(brief):
        return f"{a['by']} 审过之后文案或画面条件又改了，要重新给人看"
    return None


def configuration_problem(brief):
    if permits_preview(brief):
        return None
    approval = brief.get("configuration_approval") or {}
    if not approval.get("by"):
        return "脚本配置还没获用户放行（review_doc.py approve-config）"
    if approval.get("configuration_hash") != configuration_hash(brief):
        return "配置确认后脚本或配置有变化，要交回当前配置重新确认"
    return None


def demo_first(cfg, brief):
    """Only an explicit task-scoped instruction can skip the demo review."""
    return not (brief.get("demo_first") is False and bool(str(brief.get("demo_skip_instruction") or "").strip()))


def aigc_tags(brief):
    """Only newly generated material in this request needs a new human review."""
    return sorted(set(brief.get("new_aigc_tags") or []))


def aigc_problem(brief):
    if permits_preview(brief):
        return None
    tags = aigc_tags(brief)
    segment_ids = set(brief.get("new_aigc_segment_ids") or [])
    if not tags and not segment_ids:
        return None
    a = brief.get("aigc_approval") or {}
    if not a.get("by"):
        return f"本次新增 AIGC 素材 {tags} 还没人审过（review_doc.py approve-aigc）"
    missing = sorted(set(tags) - set(a.get("tags") or []))
    if missing or segment_ids - set(a.get("segment_ids") or []):
        return f"{a['by']} 审过后又有新增素材／标签 {missing}，要重新给人看"
    return None


def demo_problem(brief):
    """Why this demo-first brief may not go to bulk yet, or None. Only a person's recorded OK of the demo counts,
    and it must be for the copy the platform script was built from."""
    a = brief.get("demo_approval") or {}
    if not a.get("by"):
        return "demo 还没人审过（review_doc.py approve-demo）"
    if a.get("configuration_hash") != configuration_hash(brief):
        return f"{a['by']} 审过 demo 之后脚本内容或配置又改了，要重新出 demo"
    if a.get("demo_hash") != demo_hash(brief):
        return "demo 任务或成片已更换，需要确认本次 demo"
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
    opening = (voiced(brief.get("segments")) or [{}])[0]
    clause = re.split(r"[，,。！？!?；;、]", seg_text(opening))[0]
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
