"""Cyber schedule routing and product-specific material guards; no API writes.

Shared Clipo library, shared local rules, separate green/selenium facts.
The legacy selenium key remains the shared/default entry for old runs.
"""
import re


def is_cyber(product):
    return product.get("product_family") == "cyber"


def text_products(text, product):
    return {key for key, spec in product.get("material_products", {}).items()
            if any(name in text for name in spec["names"])}


def tag_products(tags, product):
    return {key for key, spec in product.get("material_products", {}).items()
            if set(tags) & set(spec["appearance"] + spec["texture"])}


def route_row(row, cfg):
    """Only explicit product mentions in the row's title/store narrow the scope.

    Selling-point-only ingredient words do not turn a shared brief into a single SKU.
    A CP title wins over individual name mentions, including green-first/yellow-after.
    """
    row = dict(row)
    pk = row.get("product_key")
    product = cfg.get("products", {}).get(pk, {})
    if not is_cyber(product):
        return row
    title = " ".join(row.get(k, "") for k in ("store", "direction"))
    names = text_products(title, product)
    cp = bool(re.search(r"兜底\s*CP|绿先黄后", title, re.I)) or len(names) == 2
    explicit = row.get("product_scope")
    explicit = {"绿蓬蓬": "green", "二硫化硒": "selenium", "共用": "combo", "兜底CP": "combo", "CP": "combo"}.get(explicit, explicit)
    if explicit and explicit not in ("combo", "green", "selenium"):
        raise ValueError("未知Cyber产品范围: " + str(explicit))
    if explicit and cp and explicit != "combo":
        raise ValueError("Cyber排期的单品范围与CP/双品要求冲突")
    scope = explicit or ("combo" if cp else next(iter(names)) if names else product.get("product_scope", "combo"))
    if explicit in ("green", "selenium") and names - {explicit}:
        raise ValueError("Cyber显式单品范围与排期产品名称冲突")
    keys = product["scope_keys"]
    row.update(product_key=keys[scope], product_scope=scope,
               product_scope_source=row.get("direction", "") or row.get("store", ""))
    if "绿先黄后" in title:
        row["visual_product_order"] = ["green", "selenium"]
    return row


def segment_products(segment, product):
    named = text_products(segment.get("text", ""), product)
    explicit = segment.get("visual_product")
    if explicit in ("green", "selenium"):
        return named | {explicit}
    if named:
        return named
    scope = product.get("product_scope")
    if scope in ("green", "selenium"):
        return {scope}
    tags = segment.get("visual_tags") or (segment.get("footage_pool") or {}).get("tags", [])
    return tag_products(tags, product)


def lint_segments(segments, product):
    if not is_cyber(product):
        return []
    out = []
    scope = product["product_scope"]
    for sg in segments:
        sid = sg.get("id", "?")
        tags = set(sg.get("visual_tags") or (sg.get("footage_pool") or {}).get("tags", []))
        named = text_products(sg.get("text", ""), product)
        chosen = segment_products(sg, product)
        tagged = tag_products(tags, product)
        if scope != "combo" and (named - {scope} or tagged - {scope} or chosen - {scope}):
            out.append(("error", f"S{sid} Cyber单品串款：本brief只讲{scope}"))
        if len(named) > 1 or len(tagged) > 1 or len(chosen) > 1:
            out.append(("error", f"S{sid} Cyber两款须分段配画面，不能把两款标签合成随机池"))
        if named or sg.get("visual_product") in ("green", "selenium"):
            expected = next(iter(chosen), None) if len(chosen) == 1 else None
            if expected:
                spec = product["material_products"][expected]
                allowed = set(spec["appearance"] + spec["texture"])
                if not tags or not tags <= allowed:
                    out.append(("error", f"S{sid} Cyber讲到具体产品须只用对应外观/质地标签，不能混入通用或另一款标签"))
    return out


def lint_scope(brief, product):
    if not is_cyber(product):
        return []
    out = []
    if brief.get("product_scope") and brief["product_scope"] != product["product_scope"]:
        out.append(("error", "Cyber brief范围与所选产品配置不一致"))
    expected = brief.get("visual_product_order")
    if expected:
        seen = []
        for sg in brief.get("segments", []):
            keys = segment_products(sg, product)
            if len(keys) == 1:
                key = next(iter(keys))
                if not seen or seen[-1] != key:
                    seen.append(key)
        if seen != expected:
            out.append(("error", "Cyber排期要求绿先黄后，分段顺序必须先green后selenium"))
    return out


def draft_issues(brief, product, draft, index):
    """Check selected source tags after generation as well as the planned tags.

    Unknown sources remain unverified. Shared scene clips still require semantic QC.
    """
    if not is_cyber(product):
        return []
    file_key = lambda url: (url or "").split("?", 1)[0].rsplit("/", 1)[-1]
    sources = {file_key(row.get("object_url")): row for row in index.values()}
    out, sequence = [], []
    for clip in sorted((c for c in draft.get("clips", []) if c.get("trackId") == "main"), key=lambda c: c["from"]):
        row = sources.get(file_key(clip.get("props", {}).get("src")))
        if row is None:
            out.append("Cyber实际源片无法在当前产品库核实: " + str(clip.get("id")))
            continue
        actual = tag_products(row.get("tags", []), product)
        prefix = str(clip.get("id", "")).split("-", 1)[0]
        segment = brief.get("segments", [])
        sg = segment[int(prefix) - 1] if prefix.isdigit() and 0 < int(prefix) <= len(segment) else {}
        if not sg:
            out.append("Cyber实际镜头无法绑定分段: " + str(clip.get("id")))
            continue
        # The generated captions can differ from the original brief after AI rewrite.
        captions = sorted((c for c in draft.get("clips", []) if c.get("trackId") == "overlay"
                           and str(c.get("id", "")).startswith("s" + prefix + "-")), key=lambda c: c["from"])
        text = "".join(c.get("props", {}).get("text", "") for c in captions)
        sg = dict(sg, text=text or sg.get("text", ""))
        expected = segment_products(sg, product)
        planned_tags = sg.get("visual_tags") or (sg.get("footage_pool") or {}).get("tags", [])
        strict_visual = bool(text_products(sg.get("text", ""), product)
                             or sg.get("visual_product") in ("green", "selenium")
                             or tag_products(planned_tags, product))
        scope = product["product_scope"]
        if scope != "combo" and (actual - {scope} or expected - {scope}):
            out.append("Cyber单品实际画面/改写串款: " + str(clip.get("id")))
        if strict_visual and expected and actual != expected:
            out.append("Cyber实际源片与该段产品不符: " + str(clip.get("id")))
        if len(actual) == 1:
            key = next(iter(actual))
            if not sequence or sequence[-1] != key:
                sequence.append(key)
    if brief.get("visual_product_order") and sequence != brief["visual_product_order"]:
        out.append("Cyber实际镜头没有按绿先黄后排列")
    return out
