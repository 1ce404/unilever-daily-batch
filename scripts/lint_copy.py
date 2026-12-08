#!/usr/bin/env python3
"""
[INPUT]: 依赖 common 的品牌事实、已审文案、卡审库与句长工具。
[OUTPUT]: 提供单稿交付上限、底稿与平台改写的合规检查；产品配了 review_blocks 时按卡审库拦文案（high 报错，mid/low 提醒）；
          正面干净、干爽与时间顺序不算负面或极限词；开头切片可复用，不要求素材数量匹配交付条数。
[POS]: scripts 的机械文案门禁；review_doc 与 brief_card 复用；--rewrites 检查 MCP 读回的平台改写，不改输入文案。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md

Lint brief scripts against the QC doc rules that can be checked mechanically.

    python3 scripts/lint_copy.py --config qingyang --run runs/20261030 [--brief 1030-B01]

Checks facts and compliance, plus variety. The team's way of writing (references/writing.md) reuses the
fixed selling-point line and the mechanism + CTA line across briefs on purpose; what must differ is the
opening, so variety only compares openings (lint_variety). Style itself is not checked.
Exit 1 when any brief has errors. Writes runs/<day>/lint.json. Warnings are for the reviewer.
Also: --rewrites <file> checks the copy Clipo rewrote per cut (saved from MCP) with lint_text() / lint_script().
"""
import argparse
import difflib
import json
import re
import sys
from datetime import date
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import seg_alts, voiced, day_briefs, display_len, out_name, load_config, load_gold, normalize_copy, split_clauses, visible_len, review_blocks, script_quantity_problem

PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*元|拍[一二三四五六七八九十\d]+发[一二三四五六七八九十\d]+|\d+\s*[gG克]")


def lint_text(text, cfg, product):
    """Issues for one line of copy: [(level, message)]."""
    issues = []
    bw = cfg["banned_words"]
    scrubbed = text
    for ok in bw.get("allow_exceptions", []):
        scrubbed = scrubbed.replace(ok, "")
    for w in bw["error"]:
        if w in scrubbed:
            issues.append(("error", f"禁用词「{w}」"))
    for w in product.get("banned_words", []):  # per-product words the user ruled out (e.g. spray ingredients)
        if w in scrubbed:
            issues.append(("error", f"这个产品不写「{w}」"))
    allowed = set(product.get("allow_words", []))
    for w in bw["warn"] + product.get("warn_words", []):
        if w in scrubbed and w not in allowed:
            issues.append(("warn", f"卡审风险词「{w}」"))
    for b in review_blocks(product, "copy"):  # 用户 11-24：Cyber 卡审库（references/review-blocks/）
        if b["phrase"] in scrubbed:
            level = "error" if b["risk"] == "high" and b["phrase"] not in product.get("review_warn_only", []) else "warn"
            issues.append((level, f"卡审 {b['id']} {b['name']}：「{b['phrase']}」→ {b['fix']}"))
    for rx in product.get("regex_error", []):  # per-product patterns (11-17 Dove-PC / Lux-PC: no numbers at all)
        for m in re.finditer(rx, scrubbed):
            issues.append(("error", f"这个产品不写数字 / 倍数「{m.group(0)}」（QC）"))
    for rx in bw.get("regex_error", []):
        for m in re.finditer(rx, scrubbed):
            # ---------- 最先表达时间顺序，不是质量或价格极限 ----------
            if m.group(0) == '最' and scrubbed[m.start():m.start() + 2] == '最先':
                continue
            issues.append(("error", f"极限词/时间承诺「{m.group(0)}」"))
    for rx in bw.get("regex_warn", []):
        for m in re.finditer(rx, scrubbed):
            issues.append(("warn", f"可能是时间承诺「{m.group(0)}」"))
    for w in bw.get("scene_warn", []):
        if w in text:
            issues.append(("warn", f"「{w}」是具体场景，素材里没有这类画面（见 config.products.*.footage），换成画面接得住的说法"))
    for w in product.get("speaker_warn", []):
        if w in text:
            issues.append(("warn", f"「{w}」和这个产品的受众 / 说话人对不上（{product.get('audience_note', '')}）"))
    lim = cfg["copy_limits"]
    for c in split_clauses(text):
        n = display_len(c)
        if n > lim["clause_hard_max"]:
            issues.append(("error", f"短句 {n} 字超过 {lim['clause_hard_max']}：「{c}」（字幕放不下，加标点断开）"))
        elif lim.get("clause_warn_max") and n > lim["clause_warn_max"]:
            issues.append(("warn", f"短句 {n} 字偏长（建议 ≤ {lim['clause_warn_max']} 字，单句单屏最佳）：「{c}」"))
        elif lim.get("clause_warn_min") and n <= lim["clause_warn_min"]:
            issues.append(("warn", f"短句「{c}」只有 {n} 字：字幕易一闪而过，建议用逗号连入相邻句"))
    flat = normalize_copy(text)
    for alias in product["name_aliases"]:
        if normalize_copy(alias) in flat and not any(a in text for a in product["name_aliases"]):
            issues.append(("error", f"产品名「{alias}」被标点或空格拆开，字幕会分成两屏"))
    allowed = product["mechanism"]["allowed_numbers"]
    for m in PRICE_RE.finditer(text):
        tok = m.group(0)
        if not any(a in tok or tok in a for a in allowed):
            issues.append(("error", f"机制/价格「{tok}」不在当前机制 {allowed} 里"))
    for w in product.get("foreign_claims", []):
        if w in text:
            issues.append(("error", f"「{w}」是别的产品/系列的卖点，不同系列信息不可混淆"))
    if re.search(r"[\U0001F300-\U0001FAFF]", text):
        issues.append(("error", "含 emoji"))
    if "[#" in text:
        issues.append(("error", "正文里出现 [#…] 语音指令，会被念出来"))
    return issues


def seg_text(seg):
    return seg.get("text", "")


def lint_visual_plan(segs, product):
    """User 11-19/11-20: the footage is planned while writing, not left to the platform. Every voiced segment pins
    `visual_tags` (or a pool / visual_query); a line naming the product shows the bottle (intro_footage), so the
    product name and an ingredient do not share one line; an ingredient line shows texture."""
    out = []
    names = product.get("name_aliases") or [product.get("full_name", "")]
    terms = product.get("ingredient_terms") or []
    look = set(product.get("intro_footage") or ["产品外观"])
    for sg in segs:
        sid, text = sg.get("id"), seg_text(sg)
        tags = set(sg.get("visual_tags") or (sg.get("footage_pool") or {}).get("tags") or [])
        if not tags and not sg.get("visual_query"):
            out.append(("error", f"S{sid} 没写画面（visual_tags）：每段写稿时就定好配什么画面，不交给平台挑"))
            continue
        named = any(n and n in text for n in names)
        bare = text
        for n in names:  # 11-20：「二硫化硒」本身在产品名「清扬二硫化硒蓝C瓶」里，去掉产品名再看有没有成分
            bare = bare.replace(n, "") if n else bare
        if named and any(t in bare for t in terms):
            out.append(("error", f"S{sid} 产品名和成分写在一句：拆成两段，产品名那段配{'/'.join(sorted(look))}，成分那段配质地"))
        elif named and tags and not tags & look and sg.get("role") != "cta":
            out.append(("error", f"S{sid} 念到产品名，画面配的是 {sorted(tags)}：产品亮相配{'/'.join(sorted(look))}"))
    return out


def lint_brief(brief, cfg):
    issues = []
    quantity_issue = script_quantity_problem(brief)
    if quantity_issue:
        issues.append(("error", quantity_issue))
    pk = brief.get("product_key")
    if pk not in cfg["products"]:
        return [("error", f"product_key={pk!r} 不在配置里")]
    product = cfg["products"][pk]
    segs = brief.get("segments") or []
    if not segs:
        return [("error", "还没有写分段")]
    issues += lint_silent(segs)
    segs = voiced(segs)
    texts = [seg_text(s) for s in segs]
    for s, t in zip(segs, texts):
        if not t.strip():
            issues.append(("error", f"S{s.get('id')} 没有文案"))
            continue
        # user 11-11: a line pinned to an AI scene clip (visual_query / footage_pool) may name that scene: the footage shows it
        keep = (lambda m: "是具体场景" not in m) if (s.get("visual_query") or s.get("footage_pool")) else (lambda m: True)
        issues += [(lvl, f"S{s['id']} {msg}") for lvl, msg in lint_text(t, cfg, product) if keep(msg)]
        for k, a in enumerate(seg_alts(s), 2):
            issues += [(lvl, f"S{s['id']} 说法{k} {msg}") for lvl, msg in lint_text(a, cfg, product) if keep(msg)]
        q = s.get("visual_query")
        if q and not (q.get("query") and q.get("segment_id") and s.get("visual_tags")):
            issues.append(("error", f"S{s['id']} visual_query 要写 segment_id、query，并配 visual_tags（检索范围）"))
    issues += lint_pools(brief, brief.get("segments") or [])
    if any(i[0] == "error" and "没有文案" in i[1] for i in issues):
        return issues
    issues += lint_script(texts, segs, brief, cfg, product)
    issues += lint_opening(segs, cfg, product, brief)
    for sg in segs:  # user 11-10: a line about an ingredient / tech shows texture footage
        vt = sg.get("visual_tags")
        if vt and any(t in seg_text(sg) for t in product.get("ingredient_terms", [])) \
                and not set(vt) & set(product.get("ingredient_footage") or []):
            issues.append(("warn", f"S{sg.get('id')} 讲到成分，画面配的是 {vt}：成分句配质地画面 {product.get('ingredient_footage')}"))
    known = set(product.get("footage_tags") or [])
    for sg in segs:
        for t in sg.get("visual_tags") or []:
            if known and t not in known:
                issues.append(("error", f"S{sg.get('id')} 画面标签「{t}」这个产品没有素材（有：{'、'.join(sorted(known))}）"))
    issues += lint_visual_plan(segs, product)
    camp = cfg.get("campaign")
    if camp and brief.get("date", "") <= camp["until"] and not any(camp["name"] in t for t in texts):
        issues.append(("warn", f"{camp['name']}期间没提「{camp['name']}」（放进机制或 CTA 句）"))
    stale = mechanism_age(product, brief.get("date"))
    if stale is not None and stale > STALE_DAYS:
        issues.append(("warn", f"机制 {product['mechanism']['spoken']} 已 {stale} 天没核对（{product['mechanism']['verified_on']}），请审核人确认"))
    return issues


STALE_DAYS = 7


def mechanism_age(product, day):
    """Days since the product's mechanism was last verified against the sources, or None."""
    v = product.get("mechanism", {}).get("verified_on")
    if not v or not day:
        return None
    return (date.fromisoformat(day) - date.fromisoformat(v)).days


def lint_day(briefs, cfg):
    """Cross-brief checks: Clipo's rewrite does not create distance between briefs, so the base copy must.
    Product names and keep_terms are meant to repeat, so they are stripped before comparing.
    Returns {brief_id: [(level, msg)]}."""
    out = {}
    fixed = sorted({t for p in cfg["products"].values()
                    for t in p.get("keep_terms", []) + p["name_aliases"] + p["mechanism"]["allowed_numbers"]}
                   | {(cfg.get("campaign") or {}).get("name", "")} - {""}, key=len, reverse=True)
    def own_words(c):
        for t in fixed:
            c = c.replace(t, "")
        return visible_len(c) >= 7
    def clauses(b):
        return {c for s in b.get("segments", []) if s.get("role") != "cta"
                for c in split_clauses(seg_text(s)) if own_words(c)}
    for a, b in combinations([b for b in briefs if b.get("segments")], 2):
        shared = clauses(a) & clauses(b)
        if shared:
            for x, y in ((a, b), (b, a)):
                out.setdefault(x["brief_id"], []).append(
                    ("warn", f"和 {y['brief_id']} 有相同的句子：{'、'.join(sorted(shared)[:3])}"))
        if a.get("product_key") == b.get("product_key") and a.get("direction") == b.get("direction"):
            ha, hb = (normalize_copy(seg_text((voiced(x["segments"]) or [{}])[0]))[:6] for x in (a, b))
            if ha and ha == hb:
                for x, y in ((a, b), (b, a)):
                    out.setdefault(x["brief_id"], []).append(
                        ("warn", f"和 {y['brief_id']} 同方向、开头一样「{ha}」：换钩子类型或说话人"))
    return out


def opening(segs, n=2):
    """The first `n` lines with product names, selling-point terms, mechanism and the campaign stripped:
    the part of a script that is supposed to be new every time (team scripts reuse the rest)."""
    return "".join(seg_text(s) for s in voiced(segs)[:n] if s.get("role") != "cta")


def strip_fixed(text, cfg):
    fixed = sorted({t for p in cfg["products"].values()
                    for t in p.get("keep_terms", []) + p["name_aliases"] + p["mechanism"]["allowed_numbers"]}
                   | {cfg["brand"], (cfg.get("campaign") or {}).get("name", "")} - {""}, key=len, reverse=True)
    for f in fixed:
        text = text.replace(f, "")
    return re.sub(r"[^一-鿿A-Za-z0-9]", "", text)


def head(segs):
    """First four characters of the opening line (谁懂啊 / 双十一 / 头盔一…)."""
    segs = voiced(segs)
    return strip_fixed(seg_text(segs[0]), {"products": {}, "brand": "", "campaign": None})[:4] if segs else ""


def earlier_copy(run, brief, cfg):
    """What this brief must not resemble: every gold script, and the same product's briefs from the
    previous `history_days` days. [(label, segments)]"""
    out = [(f"范本 {g['id']}", [{"role": x["role"], "text": x["text"]} for x in g["beats"]])
           for g in load_gold(cfg, brief.get("product_key")) if brief["brief_id"] not in g["id"]]
    day = brief.get("date", "").replace("-", "")
    keep = cfg["copy_limits"].get("history_days", 7)
    for d in sorted(Path(run).resolve().parent.glob("2*")):
        if not (d.name.isdigit() and len(d.name) == 8 and d.name < day):
            continue
        if (date.fromisoformat(f"{day[:4]}-{day[4:6]}-{day[6:]}") -
                date.fromisoformat(f"{d.name[:4]}-{d.name[4:6]}-{d.name[6:]}")).days > keep:
            continue
        for p in (d / "briefs").glob("*.json"):
            b = json.loads(p.read_text())
            if b.get("segments") and b.get("product_key") == brief.get("product_key"):
                out.append((b["brief_id"], b["segments"]))
    return out


def other_brand_openings(run, cfg):
    """First lines of the same day's briefs of the OTHER brands in this run (user 11-10: 清扬 B14 and 力士 L03
    opened with the same sentence; per-brand lint never compared them)."""
    out = []
    for p in sorted((Path(run) / "briefs").glob("*.json")):
        b = json.loads(p.read_text())
        if b.get("brand") != cfg.get("brand_key") and b.get("segments"):
            out.append((b["brief_id"], seg_text((voiced(b["segments"]) or [{}])[0])))
    return out


def lint_variety(briefs, cfg, run):
    """Team scripts share the selling-point line and the mechanism + CTA line across briefs (see
    references/writing.md), so only the opening is compared: the first two lines, with product names,
    selling-point terms and mechanism stripped, against gold scripts, the same product's last
    `history_days` days and today's other briefs. Returns {brief_id: [(level, msg)]}."""
    lim = cfg["copy_limits"].get("opening_similar_max", 0.5)
    out = {}
    todays = [b for b in briefs if b.get("segments")]
    cross = other_brand_openings(run, cfg)
    for b in todays:
        first = re.sub(r"[^一-鿿A-Za-z0-9]", "", seg_text((voiced(b["segments"]) or [{}])[0]))
        for label, t in cross:
            r = difflib.SequenceMatcher(None, first, re.sub(r"[^一-鿿A-Za-z0-9]", "", t), autojunk=False).ratio()
            if r > lim:
                out.setdefault(b["brief_id"], []).append(
                    ("error", f"第一句和另一个品牌的 {label} 相似度 {r:.0%}：同一天两个品牌的开头也要不一样"))
        mine = strip_fixed(opening(b["segments"]), cfg)
        others = earlier_copy(run, b, cfg) + [(o["brief_id"], o["segments"]) for o in todays if o is not b]
        worst = None
        for label, segs in others:
            r = difflib.SequenceMatcher(None, mine, strip_fixed(opening(segs), cfg), autojunk=False).ratio()
            if worst is None or r > worst[0]:
                worst = (r, label)
            if len(head(b["segments"])) >= 3 and head(b["segments"]) == head(segs) and o_same_day(label, todays):
                out.setdefault(b["brief_id"], []).append(
                    ("error", f"和 {label} 第一句开头一样「{head(segs)}」：同一天的开头要换"))
        if worst and worst[0] > lim:
            out.setdefault(b["brief_id"], []).append(
                ("error", f"开头两句和 {worst[1]} 相似度 {worst[0]:.0%}（上限 {lim:.0%}）：按这条的方向和人群换一个开头"))
        b["_closest"] = worst  # review doc shows it next to the copy
    return out


def o_same_day(label, todays):
    return any(o["brief_id"] == label for o in todays)


OPENING_BANNED = re.compile(r"拍[一二三四五六七八九十\d]+发|到手|\d+(?:\.\d+)?\s*元|套组|瓶背|背面|成分表|配方表")


MECH_OPENING_OK = ("爆款复刻", "价格优惠")  # user 11-11: 爆款复刻 copies viral videos that open with the deal; 11-20: 价格优惠 opens with the deal


POOL_MIN = 3  # 非开头段的素材池下限；开头段允许单条切片。


def k_open(segs, sg):
    """True for the opening segment (the hook every video starts on)."""
    return bool(segs) and sg is segs[0]


def lint_pools(brief, segs):
    """开头段与连续无口播开头允许固定单条切片；素材池仍须非空并提供检索参数。
    非开头段保留素材池下限与 pack 例外，不按开头重复次数拦截。"""
    out = []
    if brief.get("within_folder_material_diversity_required") and brief.get("visual_sets"):
        return out  # per-video exact sets are validated by bind-aigc/share, not random pools
    for sg in segs:
        pool = sg.get("footage_pool")
        single = sg.get("visual_query") or (sg.get("silent") and sg.get("footage") and not pool)
        if pool:
            n = len(pool.get("clips") or [])
            if not (pool.get("query") and pool.get("score") and pool.get("tags") is not None):
                out.append(("error", f"S{sg.get('id')} footage_pool 要有 query、tags、score（用 MCP search_video_segments 选出）"))
            opener = k_open(segs, sg) or sg.get("silent")
            if not n:
                out.append(("error", f"S{sg.get('id')} 素材池为空，至少选一条合格素材"))
            elif not opener and n < POOL_MIN:
                out.append(("error", f"S{sg.get('id')} 素材池只有 {n} 条，非开头段至少 {POOL_MIN} 条同类素材"))
            elif not opener and brief.get("quantity") and -(-brief["quantity"] // n) > 4:
                out.append(("warn", f"S{sg.get('id')} 池子 {n} 条、交付 {brief['quantity']} 条，每条素材要用 {-(-brief['quantity'] // n)} 次，再多找几条"))
        elif single and not brief.get("pack") and not (k_open(segs, sg) or sg.get("silent")):
            out.append(("error", f"S{sg.get('id')} 只钉了一条素材，这个 brief 的视频画面会全一样：用 MCP search_video_segments 选 {POOL_MIN} 条以上做素材池，"
                                 "或按素材拆小 brief 再 pack 合并交付"))
    return out


def lint_silent(segs):
    """A `silent` segment opens on one pinned clip with its own sound (user 11-11: 爆款 clip first, no voiceover).
    It needs the clip (`footage.segment_id` + `footage.query` the platform matches it by) and no copy."""
    out = []
    for k, sg in enumerate(segs):
        if not sg.get("silent"):
            continue
        f = sg.get("footage") or {}
        if any(not x.get("silent") for x in segs[:k]):  # 11-20：原片开头超过 10 秒要拆成连续几段无口播，都在最前面
            out.append(("error", f"S{sg.get('id')} 无口播原片段只能放在最前面（开头）"))
        if not sg.get("footage_pool") and not (f.get("segment_id") and f.get("query")):
            out.append(("error", f"S{sg.get('id')} 无口播原片段要写 footage_pool（MCP search_video_segments 选出），或 footage.segment_id + footage.query"))
        if seg_text(sg).strip() or seg_alts(sg):
            out.append(("error", f"S{sg.get('id')} 是无口播原片段，不能写文案"))
    if segs and all(s.get("silent") for s in segs):
        out.append(("error", "全是无口播段，没有口播文案"))
    return out


def lint_opening(segs, cfg, product, brief=None):
    """User 11-06: the first line is about the viewer's hair, never the price / deal / bottle back / ingredient list.
    User 11-11: 爆款复刻 may open with the deal, because the viral videos it copies do; bottle back is still out."""
    segs = voiced(segs)
    if not segs:
        return []
    deal_ok = brief is not None and any(k in (brief.get("direction") or "") for k in MECH_OPENING_OK)
    out = []
    for k, t in enumerate([seg_text(segs[0])] + seg_alts(segs[0]), 1):
        m = OPENING_BANNED.search(t)
        if m and deal_ok and m.group(0) not in ("瓶背", "背面", "成分表", "配方表"):
            continue
        if m:
            label = "第一句" if k == 1 else f"第一句说法{k}"
            out.append(("error", f"{label}出现「{m.group(0)}」：开头只写人和头发状态，机制放最后一句，不讲瓶背成分表"))
    return out


def approved_variant(text, seg):
    """True when a rewritten line keeps the substance of one of the approved phrasings of its segment."""
    norm = lambda x: re.sub(r"[^一-鿿A-Za-z0-9]", "", x)
    return any(difflib.SequenceMatcher(None, norm(text), norm(a)).ratio() >= 0.6 for a in [seg_text(seg)] + seg_alts(seg))


def covered_by_variant(term, texts, segs):
    """A kept term may be missing when the rewrite follows an approved alternative that leaves it out."""
    return any(term in seg_text(sg) and any(term not in a for a in seg_alts(sg)) and approved_variant(t, sg)
               for t, sg in zip(texts, segs))


AFTER_USE_BAD = re.compile(r"(下班|下午|晚上|回家|一天下来|过了一会|没多久|又)[^。！？]{0,8}(干(?!净|爽)|毛躁|乱|塌|油|打结|炸)")
def after_use_bad(t):
    """The first span saying the hair turns bad again, or None. 11-11: not 「细软又爱出油的男生」 (who the video
    is for: the span runs into 的) nor 「又轻盈，摸着不干」 (negated by 不 / 没)."""
    for m in AFTER_USE_BAD.finditer(t):
        before_bad_word = t[m.end() - 2:m.end() - 1]   # 「不干」「没油」: the bad word is negated
        after_span = t[m.end():m.end() + 1]             # 「爱出油的男生」: describes the audience
        if before_bad_word in ("不", "没") or after_span == "的":
            continue
        return m.group(0)
    return None


TIMELINE = re.compile(r"早上|下午|下班|出门前|晚上")


def lint_script(texts, segs, brief, cfg, product):
    """Whole-script checks; also used on Clipo's rewritten copy."""
    issues = []
    # user 11-09: never let the copy say the hair turns bad again after the product (reads as "it doesn't work")
    # 11-11: a 爆款复刻 hook names the product with the deal and the pain line comes after it; count from the
    # first naming outside the hook
    named = next((k for k, (s, t) in enumerate(zip(segs, texts))
                  if s.get("role") != "hook" and any(a in t for a in product["name_aliases"])), None)
    for k, t in enumerate(texts):
        m = after_use_bad(t) if named is not None and k > named else None
        if m:
            issues.append(("error", f"S{k + 1} 产品出现后又写头发变差「{m}」：像在说产品没用"))
    if sum(bool(TIMELINE.search(t)) for t in texts) >= 2:
        issues.append(("error", "文案里有早上 / 下班这类时间线：容易被读成用了以后又变差，不写时间线"))
    cta = [t for s, t in zip(segs, texts) if s.get("role") == "cta"] or texts[-1:]
    if not any(p in cta[-1] for p in product["cta_required"]):
        issues.append(("error", f"结尾没有「{'/'.join(product['cta_required'])}」"))
    named = [k for k, t in enumerate(texts) if any(a in t for a in product["name_aliases"])]
    if not named:
        issues.append(("error", f"没有完整说出产品名「{product['full_name']}」"))
    else:
        early = cfg["copy_limits"].get("name_not_before", 0)
        if named[0] < early and not brief.get("template"):
            issues.append(("warn", f"S{named[0] + 1} 就说了产品名：尽量放到第 {early + 1} 段以后，前面先讲{product.get('concern_word') or '头发'}的状态"))
        prod_seg = next((k for k, s in enumerate(segs) if s.get("role") == "product"), None)
        if prod_seg is not None and not any(k <= prod_seg for k in named):
            issues.append(("error", f"S{prod_seg + 1} 是产品段但没说完整产品名「{product['full_name']}」（不能用「这瓶」「它」代替）"))
        sp = product["selling_points"].get(brief.get("selling_point", ""))
        first_sp = next((k for k, t in enumerate(texts) if sp and any(m in t for m in sp["must_mention"])), None)
        # A short form/use question is answered immediately by the named product;
        # the question is not itself an unbound efficacy assertion. All other claims keep this gate.
        form_question = (first_sp == 0 and len(texts) > 1 and segs[0].get("role") == "hook"
                         and re.fullmatch(r"[^。！？!?；;]+[，,](?:还)?(?:能|可以)(?:用|做成)[^。！？!?；;]+的[？?]", texts[0].strip())
                         and 1 in named and segs[1].get("role") == "product"
                         and sp and any(m in texts[1] for m in sp["must_mention"]))
        if first_sp is not None and first_sp not in named and (not named or named[0] > first_sp) and not form_question:
            issues.append(("error", f"S{first_sp + 1} 第一次讲卖点时没带产品名：这句要说是「{product['full_name']}」的（卖点和产品名要在同一句，或产品名已在前面出现）"))
    for k, t in enumerate(texts):
        if re.search(r"(这|那)(瓶|款|个洗发水)", t) and k not in named and (not named or named[0] > k):
            issues.append(("error", f"S{k + 1}「{re.search(r'(这|那)(瓶|款|个洗发水)', t).group(0)}」指代产品：这一句要说完整产品名「{product['full_name']}」"))
    # A rewrite may say a line the way one of its reviewer-approved alternatives does (user 11-06): judge
    # the selling point and kept terms segment by segment, against the approved text and alternatives.
    said = lambda m: any(m in t for t in texts) or any(
        any(m in a for a in [seg_text(sg)] + seg_alts(sg)) and approved_variant(t, sg)
        for t, sg in zip(texts, segs))
    sp = product["selling_points"].get(brief.get("selling_point", ""))
    if sp and not any(said(m) for m in sp["must_mention"]):
        issues.append(("error", f"测试卖点「{brief['selling_point']}」没有出现（需要提到 {sp['must_mention']}）"))
    base = " ".join(seg_text(s) for s in segs)
    for term in product.get("keep_terms", []):
        if term in base and not any(term in t for t in texts) and not covered_by_variant(term, texts, segs):
            issues.append(("error", f"术语「{term}」没有逐字保留（可能被改写成近义词）"))
    lim = cfg["copy_limits"]
    n = sum(visible_len("".join(split_clauses(t))) for t in texts)
    if not lim["combo_chars_min"] <= n <= lim["combo_chars_max"]:
        cps = lim["chars_per_second"]
        issues.append(("warn", f"整条 {n} 字（约 {n/cps:.0f} 秒），建议 {lim['combo_chars_min']}~{lim['combo_chars_max']}"))
    return issues


def lint_rewrites(path, cfg, run):
    """平台改写闸门：文件是 {cut_id: {"brief_id": ..., "texts": [每个口播段的改写全文]}}，由 Agent 经 MCP 读回落盘。
    违规的 cut 不渲染、不送审、不交付（铁律 3）。返回 {cut_id: [错误]}。"""
    briefs = {b["brief_id"]: b for b in day_briefs(run, cfg)}
    out = {}
    for cut, row in json.loads(Path(path).read_text()).items():
        b = briefs.get(row.get("brief_id"))
        if not b:
            out[cut] = [f"brief {row.get('brief_id')} 不在 {run}/briefs"]
            continue
        product, segs, texts = cfg["products"][b["product_key"]], voiced(b["segments"]), row.get("texts") or []
        if len(texts) != len(segs):
            out[cut] = [f"改写 {len(texts)} 段，审过的脚本 {len(segs)} 段"]
            continue
        errs = [m for t in texts for l, m in lint_text(t, cfg, product) if l == "error"]
        errs += [m for l, m in lint_script(texts, segs, b, cfg, product) if l == "error"]
        if errs:
            out[cut] = errs
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief")
    ap.add_argument("--rewrites", help="MCP 读回的每条平台改写 JSON；只查改写，不查底稿")
    args = ap.parse_args()
    cfg = load_config(args.config)
    run = Path(args.run)
    if args.rewrites:
        bad = lint_rewrites(args.rewrites, cfg, run)
        for cut, errs in bad.items():
            print(f"❌ {cut}：" + "；".join(errs[:3]))
        print(f"改写闸门：{len(bad)} 条驳回" if bad else "改写闸门：0 条驳回")
        sys.exit(1 if bad else 0)
    every = day_briefs(run, cfg)
    cross = lint_day(every, cfg)
    for k, v in lint_variety(every, cfg, run).items():
        cross.setdefault(k, []).extend(v)
    report, bad = {}, 0
    for b in every:
        if args.brief and b["brief_id"] != args.brief:
            continue
        iss = lint_brief(b, cfg) + cross.get(b["brief_id"], [])
        report[b["brief_id"]] = [{"level": l, "msg": m} for l, m in iss]
        errs = [m for l, m in iss if l == "error"]
        warns = [m for l, m in iss if l == "warn"]
        bad += bool(errs)
        print(f"{'❌' if errs else ('⚠️ ' if warns else '✅')} {b['brief_id']} {b['direction'][:24]} · {len(errs)} 错误 {len(warns)} 提醒")
        for m in errs:
            print("    ✗", m)
        for m in warns:
            print("    !", m)
    (run / out_name(cfg, "lint.json")).write_text(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
