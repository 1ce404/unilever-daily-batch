#!/usr/bin/env python3
# [INPUT]: 已确认的排期、本轮 MCP 写稿提示词。按需附历史资料与范本。
# [OUTPUT]: 每个产品一份完整口径，每份 brief 独立列出本次要求。
# [POS]: 本地写稿任务卡。不访问平台，不改客户确认表或生产记录。
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import day_briefs, load_config, load_gold


def platform_rules(cfg, run, keys):
    for key in keys:
        p = Path(run) / "platform" / f"{key}-video_script_create.txt"
        if not p.exists():
            product_id = cfg["products"][key]["clipo_product_id"]
            raise SystemExit(
                f"缺少 {p}。请按 MCP v2 的当前产品契约，用 execute 读取产品 {product_id} "
                "本轮的写稿提示词全文，保存到上述路径。"
            )
        cfg["products"][key]["_platform_prompt"] = p.read_text()


def product_context(cfg, key, history):
    product = cfg["products"][key]
    prompt = product.get("_platform_prompt")
    if prompt is None:
        raise ValueError(f"{key} 缺少本轮平台写稿口径")
    lines = [f"## {product['full_name']} [{key}] · 本轮写稿口径",
             prompt or "（本产品未配置写稿提示词，按平台当前缺省处理）"]
    if history:
        fields = ("_note", "selling_points", "mechanism", "audience_note", "keep_terms")
        facts = {k: product[k] for k in fields if k in product}
        examples = load_gold(cfg, key)[:2]
        lines.append("历史参考仅供借鉴表达。人群、卖点、价格和机制须以本期需求与产品资料为准。")
        if facts:
            lines.append(json.dumps(facts, ensure_ascii=False, indent=2))
        if examples:
            lines.append(json.dumps(examples, ensure_ascii=False, indent=2))
    return "\n".join(lines)


def brief_requirements(brief):
    """Keep editorial inputs scoped to the schedule row, including AHC's structure."""
    lines = [f"## {brief['brief_id']} [{brief['product_key']}] · {brief['quantity']} 条",
             f"方向：{brief['direction']}"]
    for field, label in (("audience", "测试人群"), ("selling_point", "测试卖点"),
                         ("channel", "渠道"), ("store", "店铺"), ("direction_hint", "方向说明"),
                         ("template", "结构要求"), ("schedule_notes", "排期备注")):
        value = brief.get(field)
        if value and str(value).strip():
            lines.append(f"{label}：{value}")
    lines.append(f"交期：{brief.get('delivery_date') or '待确认'}")
    return "\n".join(lines)


def render_batch(cfg, run, briefs, history=False):
    keys = dict.fromkeys(b["product_key"] for b in briefs)
    platform_rules(cfg, run, keys)
    blocks = [product_context(cfg, key, history) for key in keys]
    blocks.append("# 逐稿要求\n按产品编号匹配口径。每稿先保留方向里的核心情节、人物关系和动作，"
                  "再用场景体现人群，让卖点接住情节。同方向各稿独立成篇。\n"
                  "测试项保留原意，功效表述以当期产品口径为准。结尾跟随本稿渠道或店铺明确的投放入口。"
                  "与通用话术冲突时单列说明，无法核实的内容留待确认。")
    blocks.extend(brief_requirements(b) for b in briefs)
    return "\n\n".join(blocks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief", action="append", help="只取指定 brief，可重复")
    ap.add_argument("--history", action="store_true", help="每个产品附一份历史资料和最多两篇团队范本")
    args = ap.parse_args()
    cfg = load_config(args.config)
    selected = set(args.brief or [])
    todo = [b for b in day_briefs(args.run, cfg) if not selected or b["brief_id"] in selected]
    missing = selected.difference(b["brief_id"] for b in todo)
    if missing:
        ap.error("在本批品牌中找不到 " + "、".join(sorted(missing)))
    if not todo:
        ap.error("本批没有该品牌的 brief")
    for brief in todo:
        if brief.get("product_key") not in cfg["products"]:
            ap.error(f"{brief['brief_id']} 尚未映射到本品牌产品")
    print(render_batch(cfg, args.run, todo, history=args.history))


if __name__ == "__main__":
    main()
