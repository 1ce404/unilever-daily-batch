#!/usr/bin/env python3
# ---------- 文件契约 ----------
# [INPUT]: 依赖 common 的配置、范本与卡审库；依赖 lint_copy 的历史文案；读取 $R/platform/ 下 MCP 存下的平台写稿规则。
# [OUTPUT]: 输出逐 brief 写稿任务卡；说明实拍默认标签随机、AI分镜按交付数备池；平台提示词无「分段文案」小节时按标题列出原文条目。
# [POS]: scripts 的写稿上下文入口；不代写文案，不调平台；平台提示词由 Agent 经 MCP 读取后落盘。
# [PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""④ Print one page per brief with everything the agent needs to write it the team's way (references/writing.md).

    python3 scripts/brief_card.py --config qingyang --run runs/20261105 [--brief 1105-B01]

It does not write copy or call the platform. Per brief it shows:
  the task (direction / selling point / audience) and which part of the script should change because of it,
  the fixed lines (selling-point say, mechanism + CTA) that team scripts reuse,
  the product rules, footage, banned words, a one-line pointer to the product's review-block library (if any),
  and the platform's own copy rules (video_script_create saved from MCP to $R/platform/; the card stops without them),
  the meme assigned to it in runs/<day>/hotspots.json, if any,
  team scripts of the same product and direction (gold, plus rows of the team script collection fetched at ①),
  and the openings already used today and in the last days (so this one's opening is new).
"""
import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SKILL_DIR, ai_pool_minimum, day_briefs, load_config, load_gold, review_blocks, voiced
from lint_copy import earlier_copy, seg_text


def same_direction(g, brief):
    d = brief.get("direction_core") or brief.get("direction") or ""
    gd = g.get("direction") or ""
    return bool(gd) and (gd[:4] in d or d[:4] in gd)


def team_rows(run, cfg, brief, n=3):
    """Newest rows of the team script collection (runs/<day>/sources/recent_scripts*.txt, fetched at ①) for
    this product, preferring rows of the same direction or selling point: what the team actually delivered."""
    prod = cfg["products"][brief["product_key"]]
    labels = prod.get("collection_labels") or [prod["full_name"]]
    keys = [k for k in re.split(r"[：:—\-（）()，,、\s]+", brief.get("direction_core") or brief["direction"]) if len(k) >= 2][:1]
    keys += [k for k in re.split(r"[\s（）()]+", brief.get("selling_point") or "") if len(k) >= 2][:1]
    rows = []
    for f in sorted(Path(run).glob("sources/recent_scripts*.txt")):
        for sec in re.split(r"\n#{1,3} ", f.read_text()):
            day = re.match(r"(\d{2})\.?(\d{2})", sec)
            if not day:
                continue
            raw = re.findall(r"<tr>(.*?)</tr>", sec, re.S) + [l for l in sec.splitlines() if l.startswith("|") and "-|-" not in l]
            for r in raw:
                t = re.sub(r"</t[dh]>", " | ", re.sub(r"<br/?>", " / ", r))
                t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("**", "")
                t = re.sub(r"\s*/\s*(/\s*)+", " / ", re.sub(r"[ \t]+", " ", t)).strip(" |")
                if len(t) > 60 and any(l in t for l in labels):
                    rows.append((day.group(1) + day.group(2), any(k in t for k in keys), t))
    seen, out = set(), []
    for d, hit, t in sorted(rows, key=lambda x: (x[1], x[0]), reverse=True):
        if t not in seen:
            seen.add(t); out.append(f"{d}：{t}")
    return out[:n]


def hotspot_for(run, brief):
    """The meme assigned to this brief in runs/<day>/hotspots.json (see references/writing.md §8), or None."""
    p = Path(run) / "hotspots.json"
    if not p.exists():
        return None
    return next((h for h in json.loads(p.read_text()) if brief["brief_id"] in h.get("briefs", [])), None)


def card(cfg, run, brief, today):
    prod = cfg["products"][brief["product_key"]]
    sp = prod["selling_points"].get(brief.get("selling_point") or "", {})
    camp = cfg.get("campaign")
    in_camp = camp and brief.get("date", "") <= camp["until"]
    concern = prod.get("concern_word") or "头发"  # 11-16 AHC: a skincare product talks about the skin
    out = [f"######## {brief['brief_id']} · {prod['full_name']} · {brief['quantity']} 条",
           f"内容方向：{brief['direction']}" + (f"（括号「{brief['direction_note']}」是标签，不写进口播）" if brief.get("direction_note") else ""),
           f"测试卖点：{brief.get('selling_point') or '（无，写机制）'}　人群：{brief.get('audience') or '通用'}（人群是标签，不念）"]
    if brief.get("schedule_notes"):
        out.append(f"排期备注：{brief['schedule_notes']}")
    if brief.get("template"):
        label = f"排期结构 {brief['structure']}" if brief.get("structure") else "用户给的结构"
        out.append(f"{label}：{brief['template']}（照这个顺序分段，下面的通用骨架只作参考）")
    out += ["",
            "骨架（团队写法，5~6 句，每句一个任务）：",
            f"  ① 开头：按「方向 + 人群」写，每条新写；同产品当天的几条轮换开头类型（反问 / 判断 / 金句 / 场景引子 / 香味 / 对话 / 热梗 / 直戳{concern}状态，"
            f"同类型最多两次，见 writing.md 第 3 节），第二句落到{concern}状态",
            f"  ② 引产品：一句话带出全名「{prod['full_name']}」（尽量第 3 段才出现）",
            f"  ③ 卖点：{sp.get('say') or '（config 没写，按产品卖点表）'}",
            "  ④ 效果：洗完 / 用完看得见、摸得到的结果",
            f"  ⑤ 机制 + CTA：{'、'.join(prod['mechanism']['spoken'])}"
            f"{'，带「' + camp['name'] + '」' if in_camp else ''}，结尾「{'/'.join(prod['cta_required'])}」"]
    if sp.get("must_mention"):
        out.append(f"  卖点必须出现：{'、'.join(sp['must_mention'])}（第一次讲卖点那句要带产品全名）")
    out.append("  每句写 2~3 个说法（主版 text + alt），语气各一版：口语带情绪 / 正常叙述 / 偏书面。③⑤ 可以沿用固定说法")
    out.append("  非AI实拍默认用 visual_tags 从合格素材初选；同稿产品实拍整批组合不重复，相邻成片至少两镜换合格源，生成后回读绑定。用户指定源按要求固定。")
    out.append(f"  若使用 AI 分镜：本稿交付 {brief['quantity']} 条时，每个 AI 分镜至少准备 {ai_pool_minimum(brief['quantity'])} 条有明显差异的合格源；产品实拍按分镜语义从合格候选轮换，不套用 AI 配比。")
    if prod.get("audience_note"):
        out.append(f"\n受众 / 口吻：{prod['audience_note']}")
    if prod.get("rules"):
        out.append("这个产品的要求：")
        out += [f"  - {r}" for r in prod["rules"]]
    if prod.get("footage"):
        out.append("素材里有的画面（每句要接得住，不写素材里没有的场景）：")
        out += [f"  - {k}：{v}" for k, v in prod["footage"].items() if not k.startswith("_") and v != "同 hook"]
    banned = [w for w in cfg["banned_words"]["error"] + prod.get("warn_words", []) if w not in prod.get("allow_words", [])]
    out.append(f"不能写：{'、'.join(dict.fromkeys(banned))}、具体时长（几小时 / 几天）")
    if prod.get("review_blocks"):  # 用户 11-24：库只给机器查，卡片只放一行，不把三百条词塞给写稿的 agent
        top = sorted({(b["id"], b["name"]) for b in review_blocks(prod, "copy") if b["risk"] == "high"})
        out.append(f"卡审库（{prod['review_blocks']}，lint 会逐词拦）：高风险 {len(top)} 类——"
                   + "、".join(n for _, n in top) + "。写法见 references/review-blocks/" + prod["review_blocks"] + "-guide.md")
    plat = prod.get("_platform_copy_rules")
    head = "平台建脚本提示词 video_script_create 的文案规则（终稿必须照做）：" if prod.get("_platform_rules_sect") \
        else "平台建脚本提示词 video_script_create 的条目（该产品没有单列文案小节，按原文照做）："
    out.append(head)
    out += [f"  - {r}" for r in plat] if plat else ["  - 平台提示词没有可执行的文案条目：按本卡上面的产品要求写，不自行加平台没要求的约束"]
    gold = load_gold(cfg, brief["product_key"])
    near = [g for g in gold if same_direction(g, brief)] or [g for g in gold if g.get("status") == "confirmed"] or gold
    out.append(f"\n团队稿（同产品{'、同方向' if any(same_direction(g, brief) for g in gold) else ''}，学骨架和口吻，开头不要照抄）：")
    for g in near[:4]:
        out.append(f"  {g['id']}（{g.get('direction', '')}，{g.get('status')}）")
        out += [f"     [{b['role']}] {b['text']}" for b in g["beats"]]
    hot = hotspot_for(run, brief)
    if hot:
        out.append(f"\n今天的热梗：「{hot['topic']}」（{hot.get('meaning', '')}；来源 {hot.get('source', '')}）"
                   f"\n  只用在开头一句，马上转到{concern}状态；不编数据，不提平台名")
    rows = team_rows(run, cfg, brief)
    if rows:
        out.append("团队交付过的同方向稿（脚本合集，「/」隔开的是同一句的几个说法）：")
        out += [f"  · {r[:900]}" for r in rows]
    seen = earlier_copy(run, brief, cfg) + [(o["brief_id"], o["segments"]) for o in today
                                            if o["brief_id"] != brief["brief_id"] and o.get("segments")]
    used = [(label, seg_text(voiced(segs)[0])) for label, segs in seen if voiced(segs) and not label.startswith("范本")]
    if used:
        out.append("已经用过的开头（这条换一个）：")
        out += [f"  {label}：{t}" for label, t in used[-10:]]
    return "\n".join(out)


def platform_rules(cfg, run, keys):
    """读取 Agent 用 MCP get_product_prompts 存下的 video_script_create 原文；缺文件即停，不出没有平台规则的卡片。

    平台提示词各产品写法不同：有的把文案规则写成「### 分段文案」小节，有的只在「## 脚本分段」里给几条短要求，
    力士这类只写配置不给文案规则。三种都按原文列出，不把「没有这一节」当成连接故障。
    """
    for k in keys:
        p = Path(run) / "platform" / f"{k}-video_script_create.txt"
        if not p.exists():  # 用户 11-24：终稿必须参考平台提示词
            raise SystemExit(f"❌ 缺 {p}\n   先用 MCP get_product_prompts(product_id={cfg['products'][k]['clipo_product_id']}, "
                             "prompt_type=video_script_create) 读取，把 prompt 原文存到该文件再跑")
        prompt = p.read_text()
        rules, sect = [], False
        i = prompt.find("### 分段文案")
        if i >= 0:
            sect = True
            rules = [l.lstrip("- ").strip() for l in prompt[i:].splitlines()[1:] if l.strip().startswith("-")]
        else:  # 没有专门小节：按标题分段列出原文条目，让写稿的 agent 看到平台口径，不当成连接故障
            head = "总则"
            for line in prompt.splitlines():
                if re.match(r"^#{2,3} ", line):
                    head = line.lstrip("# ").strip()
                elif line.strip().startswith("- "):
                    rules.append(f"{head}：{line.strip()[2:].strip()}")
        cfg["products"][k]["_platform_copy_rules"] = rules or None
        cfg["products"][k]["_platform_rules_sect"] = sect


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief")
    args = ap.parse_args()
    cfg = load_config(args.config)
    run = Path(args.run)
    today = day_briefs(run, cfg)
    todo = [b for b in today if not args.brief or b["brief_id"] == args.brief]
    platform_rules(cfg, run, sorted({b["product_key"] for b in todo}))
    for b in todo:
        print(card(cfg, run, b, today) + "\n")
    print("写完填进 brief 的 segments（每段 role / title / text / alt），再跑 lint_copy.py。")


if __name__ == "__main__":
    main()
