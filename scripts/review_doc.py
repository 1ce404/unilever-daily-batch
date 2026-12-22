#!/usr/bin/env python3
# [INPUT]: brief、脚本内容、本次新增素材与用户原话；飞书评审原文按需读取。
# [OUTPUT]: brief／脚本待审文档，保留无口播段，分阶段记录文案、配置、素材、demo 确认与本批成片 AI 审核选择。
# [POS]: 本地确认辅助，平台操作只走 MCP；无终端时可在对话记录同样信息。
"""Render the day's briefs for human review, and read reviewer edits back.

    # 1) build the review doc body (Lark XML) + a local markdown copy
    python3 scripts/review_doc.py render --config qingyang --run runs/20261030
    #    → runs/<day>/review.xml   (lark-cli docs +create --content @review.xml)
    #    → runs/<day>/review.md

    # 2) after the reviewer edited/approved in Feishu: re-fetch the doc and sync it into briefs/*.json
    python3 scripts/review_doc.py sync --config qingyang --run runs/20261030 --doc <review doc url>

    # or: the reviewer approved outside Feishu (said so in chat) — record who and their words
    python3 scripts/review_doc.py approve --config qingyang --run runs/20261030 --brief 1030-B01 --by 用户 --note "这几条通过"
    # Record both answers together, or use set-ai-review for a separate batch decision.
    python3 scripts/review_doc.py approve-demo --config qingyang --run runs/20261030 --brief 1030-B01 --by 用户 --note "demo 通过，这批不用 AI 审核" --ai-review off

The 文案 cell lists each segment as one line, 【S1 钩子】 followed by that segment's sentence; reviewers
edit the sentence in place. The 审核 cell takes 通过 / 驳回 / 修改意见.
"""
import argparse
import html
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import seg_alts, brief_hash, copy_hash, day_briefs, lark_fetch, load_config, out_name, parse_table
from common import seg_text, segment_type, segment_visual
from common import approval_problem, aigc_problem, aigc_tags, demo_first, demo_problem, permits_preview
from common import delivery_name, group_name, video_title
from common import configuration_hash, configuration_problem, demo_hash

ROLE_CN = {"hook": "钩子", "pain": "痛点", "product": "产品", "selling": "卖点", "effect": "体感", "cta": "CTA"}
HEAD = ["编号", "产品", "内容方向", "文案", "审核"]
AI_REVIEW = {"on": "已开启", "off": "已关闭"}


def esc(s):
    return html.escape(s or "", quote=False)


def copy_cell(b):
    lines = []
    for s in b["segments"]:
        tag = f"【S{s['id']} {s.get('title') or ROLE_CN.get(s.get('role'), s.get('role', ''))}】"
        if segment_type(s) == "original":
            footage = s.get("footage") or {}
            if isinstance(footage, str):
                footage = {"name": footage}
            label = "无口播，原片原声" if s.get("silent") and footage.get("kind") != "image" else "无口播"
            name = footage.get("name") or footage.get("query", "")
            quote = f"｜原片里说：{footage['says']}" if footage.get("says") else ""
            lines.append(f"{tag}（{label}）{name}{quote}")
            continue
        lines.append(f"{tag}{seg_text(s)}")
        if seg_alts(s):
            lines.append("备选：" + " / ".join(seg_alts(s)))
    return lines


def render_brief(cfg, run):
    """The confirmation table contains arrangements only, even if scripts already exist."""
    groups = {}
    for b in day_briefs(run, cfg):
        prod = cfg["products"].get(b.get("product_key"), {})
        key = (prod.get("full_name") or b.get("product_key") or "待确认产品", b.get("channel") or b.get("store") or "待确认渠道")
        groups.setdefault(key, []).append(b)
    out = []
    for (product, channel), briefs in groups.items():
        out += [f"产品：{product}；渠道：{channel}；总条数：{sum(b['quantity'] for b in briefs)}；brief 数：{len(briefs)}", "",
                "| 编号 | 生产条数 | 交付日期 | 一句话脚本方向 |", "|---|---:|---|---|"]
        for b in briefs:
            clean = lambda value: str(value).replace("|", "／").replace("\n", " ")
            out.append(f"| {clean(b['brief_id'])} | {b['quantity']} | {clean(b.get('delivery_date') or '待确认')} | {clean(b['direction'])} |")
        out.append("")
    text = "\n".join(out)
    (run / out_name(cfg, "brief.md")).write_text(text)
    print(text)


def approve_brief(cfg, run, ids, by, note):
    for bid in ids:
        p = run / "briefs" / f"{bid}.json"
        b = json.loads(p.read_text())
        b["brief_approval"] = {"by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M"), "brief_hash": brief_hash(b)}
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        print(f"{bid} brief 已确认，直接创建对应脚本；尚未确认脚本或 demo")


def render(cfg, run):
    briefs = day_briefs(run, cfg)
    day = briefs[0]["date"] if briefs else ""
    rows, md = [], [f"# {cfg['brand']} {day} 脚本待审", ""]
    for b in briefs:
        prod = cfg["products"].get(b.get("product_key"), {})
        cells = [esc(b["brief_id"]), esc(prod.get("full_name", "")), esc(b["direction"]),
                 "<br/>".join(esc(line) for line in copy_cell(b)) or "（未写）", esc(b.get("review_notes") or "")]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
        md += [f"## {b['brief_id']} · {prod.get('full_name', '')}", f"数量：{b['quantity']}；方向：{b['direction']}", ""]
        if b.get("script_url"):
            md += [f"脚本页：{b['script_url']}", ""]
        md += ["| 段 | 文案 | 画面 | 画面数量 |", "|---|---|---|---|"]
        for segment in b.get("segments") or []:
            visual = segment_visual(segment)
            tags = (visual.get("props") or {}).get("tags") or segment.get("visual_tags") or []
            picture = "、".join(tags) or visual.get("mode") or "待指定"
            original = segment_type(segment) == "original"
            if not original and visual.get("arrangement_mode") == "full_sequence":
                picture += "（素材整段顺播）"
            count = segment.get("visual_count", "未查询")
            count = "数不出" if count is None else str(count)
            clean = lambda value: str(value).replace("|", "／").replace("\n", " ")
            copy = "（无口播）" if original else seg_text(segment) or "（待填写）"
            md.append("| " + " | ".join(clean(x) for x in (segment.get("id"), copy, picture, count)) + " |")
        md.append("")
    xml = (f"<title>{esc(cfg['brand'])} {day} 脚本待审</title>"
           "<p>在文案中修改或在审核栏写通过／修改意见；确认只针对对应脚本，不代表 demo 已通过。</p>"
           "<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in HEAD) + "</tr></thead><tbody>"
           + "".join(rows) + "</tbody></table>")
    (run / out_name(cfg, "review.xml")).write_text(xml)
    (run / out_name(cfg, "review.md")).write_text("\n".join(md))
    print(f"{len(briefs)} 个脚本 → {run / out_name(cfg, 'review.md')}")


def parse_copy(text):
    segs, cur = [], None
    for line in [l.strip() for l in text.splitlines()]:
        if not line:
            continue
        m = re.match(r"【S(\d+)\s*([^】]*)】\s*(.*)", line)
        if m:
            cur = {"id": m.group(1), "title": m.group(2).strip(), "text": m.group(3).strip()}
            segs.append(cur)
        elif cur is not None and re.match(r"备选[:：]", line):
            cur["alt"] = [x.strip() for x in re.split(r"\s+/\s+|／", re.sub(r"^备选[:：]\s*", "", line)) if x.strip()]
        elif cur is not None:  # reviewer broke a line: keep it as one sentence
            cur["text"] += re.sub(r"^[-•·]\s*", "", line)
    return segs


def sync(cfg, run, doc):
    text = lark_fetch(doc)
    (run / "review_fetched.txt").write_text(text)
    table = re.search(r"<table>.*?</table>", text, re.S)
    if not table:
        raise SystemExit("评审文档里找不到表格")
    grid = parse_table(table.group(0))
    head = [h.strip() for h in grid[0]]
    changed, edits = 0, []
    for r in grid[1:]:
        row = dict(zip(head, r))
        bid = (row.get("编号") or row.get("结构") or "").strip()
        p = run / "briefs" / f"{bid}.json"
        if not p.exists():
            print(f"⚠️ 评审表里有未知 brief {bid!r}，忽略")
            continue
        b = json.loads(p.read_text())
        new = parse_copy(row.get("文案", ""))
        old = {s["id"]: s for s in b["segments"]}
        merged = []
        for s in new:
            base = dict(old.get(s["id"], {"id": s["id"], "role": ""}))
            if segment_type(base) == "original":  # The review label is not spoken copy.
                merged.append(base)
                continue
            if seg_text(base) != s["text"]:
                changed += 1
                edits.append({"date": b.get("date"), "brief_id": bid, "direction": b.get("direction"),
                              "product_key": b.get("product_key"),
                              "selling_point": b.get("selling_point"), "role": base.get("role"),
                              "before": seg_text(base), "after": s["text"]})
            # Keep the original field names so a later platform update uses the edited line.
            if "content" in base:
                base["content"] = s["text"]
            if "text" in base or "content" not in base:
                base["text"] = s["text"]
            base["title"] = s["title"] or base.get("title")
            if s.get("alt"):
                base["alt"] = s["alt"]
            merged.append(base)
        verdict = row.get("审核", "").strip()
        b["segments"] = merged or b["segments"]
        b["review_notes"] = verdict
        if verdict.startswith("通过"):
            b["status"] = "approved"
            b["approval"] = {"by": "飞书待审文档", "doc": doc, "note": verdict, "at": time.strftime("%Y-%m-%d %H:%M"),
                             "copy_hash": copy_hash(b)}
        elif verdict.startswith("驳回"):
            b["status"] = "rejected"
            b.pop("approval", None)
        elif verdict:
            b["status"] = "changes_requested"
            b.pop("approval", None)
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        print(f"{bid}: {b['status']:18} {verdict[:40]}")
    print(f"同步完成，{changed} 个分段被审核人改过（已以飞书为准）")
    if edits:
        (run / "review_edits.json").write_text(json.dumps(edits, ensure_ascii=False, indent=2))
        print(f"审核人改写 {len(edits)} 处 → {run / 'review_edits.json'}")
        for e in edits:
            print(f"  {e['brief_id']} [{e['role']}]\n    - {e['before']}\n    + {e['after']}")


def approve(cfg, run, ids, by, note):
    """Record a human approval given outside Feishu (e.g. the user said so in chat). Pins the copy they saw."""
    for bid in ids:
        p = run / "briefs" / f"{bid}.json"
        b = json.loads(p.read_text())
        if not b.get("segments"):
            raise ValueError(f"{bid} 没有脚本正文，不能记录脚本确认")
        b["status"] = "approved"
        b["approval"] = {"by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M"), "copy_hash": copy_hash(b)}
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        print(f"✅ {bid} 已记为 {by} 审核通过")


def review_mode(brief):
    """A missing decision is distinct from an explicit opt-out."""
    choice = brief.get("ai_review")
    if not isinstance(choice, dict) or not isinstance(choice.get("mode"), str) or choice["mode"] not in AI_REVIEW:
        return None
    if not all(isinstance(choice.get(k), str) and choice[k].strip() for k in ("by", "note")):
        return None
    return choice["mode"]


def record_ai_review(brief, mode, by, note):
    if mode not in AI_REVIEW or not (by or "").strip() or not (note or "").strip():
        raise ValueError("成片 AI 审核需要明确的 on/off、确认人和原话")
    brief["ai_review"] = {"mode": mode, "by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M")}


def set_ai_review(cfg, run, ids, by, note, ai_review):
    """Record a batch choice only for the specified briefs, independently of demo release."""
    for bid in ids:
        path = run / "briefs" / f"{bid}.json"
        brief = json.loads(path.read_text())
        record_ai_review(brief, ai_review, by, note)
        path.write_text(json.dumps(brief, ensure_ascii=False, indent=2))
        print(f"✅ {bid} 本批成片 AI 审核{AI_REVIEW[ai_review]}")


def gate(cfg, run, ids, stage):
    """配置前要 G1，demo 前要 G1/G2/新素材确认，量产另要 demo 放行与成片 AI 审核选择。任一不过 exit 1。
    通过的同时打印平台要照抄的名字：脚本标题、分享名、当天分组名。"""
    blocked, everyone = 0, (day_briefs(run, cfg) if cfg.get("naming") else [])
    for bid in ids:
        b = json.loads((run / "briefs" / f"{bid}.json").read_text())
        why = approval_problem(b)
        if not why and stage != "config":
            why = configuration_problem(b) or aigc_problem(b) or (stage == "bulk" and demo_first(cfg, b) and demo_problem(b))
        if not why and stage == "bulk" and permits_preview(b):
            why = "只有单条 demo 委托，客户还没审"
        mode = review_mode(b)
        if not why and stage == "bulk" and not mode:
            why = "本批成片 AI 审核尚未选择。已有答复用 set-ai-review 记录，否则只补问这一项"
        blocked += bool(why)
        action = {"config": "配置脚本", "demo": "出 demo", "bulk": "量产"}[stage]
        print(f"⛔ {bid} 不能{action}：{why}" if why else f"✅ {bid} 可以{action}")
        if not why and stage == "bulk":
            print(f"   本批成片 AI 审核{AI_REVIEW[mode]}")
        if not why and cfg.get("naming"):
            print(f"   脚本标题：{video_title(cfg, b)}\n   分享名：{delivery_name(cfg, b, everyone)}"
                  f"\n   分组名：{group_name(cfg, b['date'].replace('-', ''))}")
    sys.exit(1 if blocked else 0)


def approve_config(cfg, run, ids, by, note):
    """Record actual user release of the current configuration, without changing G1 or demo state."""
    for bid in ids:
        path = run / "briefs" / f"{bid}.json"
        brief = json.loads(path.read_text())
        why = approval_problem(brief)
        if why:
            print(f"❌ {bid} 文案还没确认（{why}），不能记配置放行")
            continue
        brief["configuration_approval"] = {"by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M"),
                                             "configuration_hash": configuration_hash(brief)}
        path.write_text(json.dumps(brief, ensure_ascii=False, indent=2))
        print(f"✅ {bid} 配置已记为 {by} 放行；demo 尚待确认")


def approve_demo(cfg, run, ids, by, note, delegated=None, ai_review=None):
    """Bind approval to this demo. Retain any earlier batch choice unless explicitly changed."""
    for bid in ids:
        p = run / "briefs" / f"{bid}.json"
        b = json.loads(p.read_text())
        why = approval_problem(b) or configuration_problem(b) or aigc_problem(b)
        if why:
            print(f"❌ {bid} 前一步还没确认（{why}），不能记 demo 通过")
            continue
        b["demo_approval"] = {"by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M"),
                              "copy_hash": copy_hash(b), "configuration_hash": configuration_hash(b), "demo_hash": demo_hash(b)}
        if delegated:  # 用户原话委托 Agent 检查后量产：单独记委托，不冒充客户看过
            b["demo_approval"].update(by="Agent（用户委托）", mode="delegated_check", instruction=delegated, evidence=note)
        if ai_review is not None:
            record_ai_review(b, ai_review, "用户" if delegated else by, delegated or note)
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        print(f"✅ {bid} demo 已记为 {by} 确认通过，本批成片 AI 审核{AI_REVIEW.get(review_mode(b), '待选择')}")


def approve_aigc(cfg, run, ids, by, note):
    """记录本次新增素材的人审原话、标签与真实切片 id；已有素材不重复加人审。"""
    for bid in ids:
        p = run / "briefs" / f"{bid}.json"
        b = json.loads(p.read_text())
        why = approval_problem(b) or configuration_problem(b)
        if why:
            print(f"❌ {bid} 文案／配置还没确认（{why}），不能记素材通过")
            continue
        tags = aigc_tags(b)
        if not tags and not b.get("new_aigc_segment_ids"):
            print(f"⏭  {bid} 本次没有新生成 AIGC 素材，不需要新素材人审")
            continue
        b["aigc_approval"] = {"by": by, "note": note, "at": time.strftime("%Y-%m-%d %H:%M"), "tags": tags, "segment_ids": sorted(set(b.get("new_aigc_segment_ids") or []))}
        p.write_text(json.dumps(b, ensure_ascii=False, indent=2))
        print(f"✅ {bid} AIGC 素材 {tags} 已记为 {by} 审核通过，下一步按 SKILL ⑤ 用 MCP 出 demo")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["brief", "approve-brief", "render", "sync", "approve", "approve-config", "approve-aigc", "approve-demo", "set-ai-review", "gate"])
    ap.add_argument("--stage", choices=["config", "demo", "bulk"], help="gate: 配置、出 demo 还是量产")
    ap.add_argument("--delegated", help="approve-demo: 用户委托 Agent 检查后量产的原话；--note 写检查证据")
    ap.add_argument("--ai-review", choices=AI_REVIEW, help="用户明确选择的本批成片 AI 审核开关")
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--doc")
    ap.add_argument("--brief", action="append", help="approve: brief id，可重复")
    ap.add_argument("--by", help="approve: 谁审的（人，不能是 agent）")
    ap.add_argument("--note", help="approve: 审核人原话")
    args = ap.parse_args()
    if args.cmd == "set-ai-review" and args.ai_review is None:
        ap.error("set-ai-review 需要 --ai-review on 或 off")
    if args.ai_review is not None and args.cmd not in ("approve-demo", "set-ai-review"):
        ap.error("--ai-review 只用于 approve-demo 或 set-ai-review")
    cfg, run = load_config(args.config), Path(args.run)
    if args.cmd == "brief":
        render_brief(cfg, run)
    elif args.cmd == "render":
        render(cfg, run)
    elif args.cmd == "sync":
        sync(cfg, run, args.doc)
    elif args.cmd == "gate":
        if not (args.brief and args.stage):
            raise SystemExit("gate 要写 --brief 和 --stage config|demo|bulk")
        gate(cfg, run, args.brief, args.stage)
    elif args.cmd == "approve-demo" and args.brief and args.note and args.delegated:
        approve_demo(cfg, run, args.brief, "Agent", args.note, args.delegated, ai_review=args.ai_review)
    else:
        if not (args.brief and (args.by or "").strip() and (args.note or "").strip()):
            raise SystemExit(f"{args.cmd} 要写 --brief、--by（审核人）和 --note（审核人原话）")
        handlers = {"approve-brief": approve_brief, "approve": approve, "approve-config": approve_config,
                    "approve-aigc": approve_aigc, "approve-demo": approve_demo, "set-ai-review": set_ai_review}
        options = {"ai_review": args.ai_review} if args.ai_review is not None else {}
        handlers[args.cmd](cfg, run, args.brief, args.by, args.note, **options)


if __name__ == "__main__":
    main()
