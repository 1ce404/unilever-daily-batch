#!/usr/bin/env python3
# [INPUT]: 已确认的排期、本轮产品提示词和按需选取的本地说明。
# [OUTPUT]: 同一对话只补逐稿要求，独立写稿时按产品附完整口径。
# [POS]: 本地写稿任务卡。不访问平台，不改客户确认表或生产记录。
import argparse
import json
import re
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
                f"缺少 {p}。请按 MCP v2 的当前提示词契约，用 execute 读取产品 {product_id} "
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


def guide_sections(path, titles):
    """Select full sections from a local guide, ignoring headings in fenced examples."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    headings = []
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if fence.fullmatch(line.rstrip()):
                fence = None
            continue
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker[1]
            fence = re.compile(r" {0,3}%s{%d,}" % (token[0], len(token)))
            continue
        heading = re.match(r"^ {0,3}(#{1,6})[ \t]+(.+)", line)
        if heading:
            headings.append((i, len(heading[1]), heading[2].strip()))

    for title in titles:
        if sum(name == title for _, _, name in headings) != 1:
            raise ValueError(f"{path} 中标题「{title}」缺失或重名，请核对本轮文件后重新选取。")
    end = 0
    for i, level, title in headings:
        if title in titles and i >= end:
            end = next((j for j, depth, _ in headings if j > i and depth <= level), len(lines))
            yield "".join(lines[i:end]).rstrip()


def brief_requirements(brief, product_name=None):
    """Keep editorial inputs scoped to the schedule row, including AHC's structure."""
    product = f"· {product_name} " if product_name else ""
    lines = [f"## {brief['brief_id']} {product}[{brief['product_key']}] · {brief['quantity']} 条",
             f"方向：{brief['direction']}"]
    for field, label in (("audience", "测试人群"), ("selling_point", "测试卖点"),
                         ("channel", "渠道"), ("store", "排期店铺或品类"), ("direction_hint", "方向说明"),
                         ("template", "结构要求"), ("schedule_notes", "排期备注")):
        value = brief.get(field)
        if value and str(value).strip():
            lines.append(f"{label}：{value}")
    lines.append(f"交期：{brief.get('delivery_date') or '待确认'}")
    return "\n".join(lines)


def render_batch(cfg, run, briefs, history=False, *, rows_only=False, sections=()):
    blocks = []
    if rows_only:
        if history or sections:
            raise ValueError("--rows-only 只输出逐稿要求，不能同时附加说明或历史参考。")
        blocks.append("仅列排期要求，写稿须结合当前对话已读的产品提示词全文。")
    else:
        guides = {}
        for filename, title in sections:
            guides.setdefault(Path(filename).resolve(), set()).add(title)
        for path, titles in guides.items():
            blocks.extend(guide_sections(path, titles))
        keys = dict.fromkeys(b["product_key"] for b in briefs)
        platform_rules(cfg, run, keys)
        blocks.extend(product_context(cfg, key, history) for key in keys)
    blocks.append("# 逐稿要求\n每个编号独立写一稿，条数是成片目标。保留情节、人物关系和动作，用人群场景带出卖点。"
                  "功效、香型和优惠只用有依据的说法。按本稿明确的购买入口收尾，缺省按产品提示词。"
                  "不念内部代号，不自行拼出店铺或直播间名。口径差异在稿外单列。")
    blocks.extend(brief_requirements(b, cfg["products"][b["product_key"]]["full_name"]) for b in briefs)
    return "\n\n".join(blocks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief", action="append", help="只取指定 brief，可重复")
    ap.add_argument("--rows-only", action="store_true", help="当前对话已读完整口径时，只补充逐稿要求")
    ap.add_argument("--section", nargs=2, action="append", default=[], metavar=("FILE", "TITLE"),
                    help="从本地说明文件摘取指定标题及子节，可重复。标题不含前导 #")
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
    try:
        print(render_batch(cfg, args.run, todo, history=args.history,
                           rows_only=args.rows_only, sections=args.section))
    except (OSError, ValueError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
