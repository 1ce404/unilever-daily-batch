#!/usr/bin/env python3
"""Read the schedule first; load writing references only when requested.

    python3 scripts/fetch_sources.py --config qingyang --run runs/20261030

Writes sources/schedule-<brand>.txt (each brand its own: brands share a run dir) and
sources/recent_scripts.txt only with --scripts; history_scripts only with --history.
"""
import argparse
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import lark_fetch, load_config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--scripts", action="store_true", help="写稿阶段才读取当期脚本参考")
    ap.add_argument("--history", action="store_true", help="also fetch the historical script collection")
    args = ap.parse_args()

    cfg = load_config(args.config)
    out = Path(args.run) / "sources"
    out.mkdir(parents=True, exist_ok=True)
    keys = ["schedule"] + (["recent_scripts"] if args.scripts else []) + (["history_scripts"] if args.history else [])
    for key in keys:
        if not cfg["sources"].get(key):
            print(f"{key}: 这个品牌没有（{'用 config.daily_quota 固定条数' if key == 'schedule' else '跳过'}）")
            continue
        text = lark_fetch(cfg["sources"][key])
        dest = out / (f"schedule-{cfg['brand_key']}.txt" if key == "schedule" else f"{key}.txt")
        if dest.exists() and dest.read_text() != text and key != "schedule":
            dest = out / f"{key}-{cfg['brand_key']}.txt"  # two brands on the same day can point at different docs
        dest.write_text(text)
        print(f"{key}: {len(text)} chars -> {dest}")


if __name__ == "__main__":
    main()
