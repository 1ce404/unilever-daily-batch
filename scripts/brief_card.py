#!/usr/bin/env python3
# [INPUT]: 已确认 brief、本轮平台写稿口径、产品历史资料和团队范本。
# [OUTPUT]: 写稿任务与参考原文，不代写、不检查 QC。
# [POS]: 本地任务卡；平台数据由 Agent 经 MCP 获取，不直接调平台。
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


def card(cfg, run, brief, today):
    prod = cfg["products"][brief["product_key"]]
    out = [f"# {brief['brief_id']} · {prod['full_name']} · {brief['quantity']} 条",
           f"方向：{brief['direction']}；渠道：{brief.get('channel') or brief.get('store', '')}；交期：{brief.get('delivery_date') or '待确认'}",
           "以下本地产品资料是历史参考；当前事实须核 Remix 与飞书当期原文："]
    fields = ("_note", "selling_points", "mechanism", "audience_note", "keep_terms")
    out.append(json.dumps({key: prod[key] for key in fields if key in prod}, ensure_ascii=False, indent=2))
    prompt = prod.get("_platform_prompt")
    if prompt is None:
        raise ValueError("先读取本轮平台写稿口径")
    out += ["平台 video_script_create 本轮原文：", prompt or "（产品未配置该口径，按当前工具缺省并说明）"]
    gold = load_gold(cfg, brief["product_key"])
    if gold:
        out += ["团队历史范本（参考表达，不代表当前事实或本稿已确认）：", json.dumps(gold[:2], ensure_ascii=False, indent=2)]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief")
    args = ap.parse_args()
    cfg = load_config(args.config)
    today = day_briefs(args.run, cfg)
    todo = [b for b in today if not args.brief or b["brief_id"] == args.brief]
    platform_rules(cfg, args.run, sorted({b["product_key"] for b in todo}))
    for b in todo:
        print(card(cfg, args.run, b, today) + "\n")
    print("先直接创建文案与画面条件，回读后交脚本页及四列脚本表；文案确认后再配规格与资源并交配置确认。")


if __name__ == "__main__":
    main()
