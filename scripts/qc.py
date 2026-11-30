#!/usr/bin/env python3
"""
[INPUT]: 依赖 clipo_batch 的配置、素材索引与 AI 镜头时段；读取剪辑草稿、已核动作高光窗口与审核状态。
[OUTPUT]: 提供单片与整组质量检查；默认检查单片及整批素材/包装差异；明确本次同开头按任务例外处理。
[POS]: scripts 的交付闸门。poll 检查草稿，share 检查已配置的整组质量要求。
       独立命令汇总成片验收凭据；不改草稿、不调写接口。
       音色由产品的平台提示词决定；闸门检查音量，不限制音色或配音性别。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md

用户 11-19/11-20：返工都是交付后看片才发现的（角标在右上、实拍也加角标、BGM 听不见、
念产品名配质地、女生形象、慢动作）。这些都能从草稿判断，交付前机器挡住，不靠人看。

    python3 -I scripts/qc.py --config qingyang --run $R [--brief <id>]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# clipo_batch 以脚本运行时模块名是 __main__；再 import clipo_batch 会得到第二份、CFG 为 None 的副本
# （11-20 poll 在这里崩：cfg["products"] on None）。被 clipo_batch 调用时用正在跑的那一份
_main = sys.modules.get("__main__")
if getattr(_main, "cmd_poll", None):
    cb = _main
else:
    import clipo_batch as _cb
from common import load_config

# clipo_batch 当脚本跑时是 __main__，它的 CFG/BASE 不在另一份 import 的 clipo_batch 里（11-20 poll 因 CFG=None 崩）
cb = sys.modules.get("__main__") if getattr(sys.modules.get("__main__"), "CFG", None) else _cb


def _name(clip):
    return (clip.get("props", {}).get("src") or "").split("?")[0].rsplit("/", 1)[-1]


def cut_checks(brief, draft, voice=None):
    """Problems one cut has before it may be delivered: [str]. Empty list = passes the gate."""
    cfg, pk = cb.CFG, brief["product_key"]
    prod = cfg["products"][pk]
    out = []
    from caliber_voices import policy as caliber_policy,actual_issues as caliber_voice_issues
    voice_rule=caliber_policy(prod.get('clipo_product_id'))
    if voice_rule:out+=caliber_voice_issues(voice,voice_rule,brief)
    clips = draft.get("clips", [])
    main = sorted((c for c in clips if c.get("trackId") == "main"), key=lambda c: c["from"])
    for c in main:
        window=(cfg.get('source_highlight_windows') or {}).get(_name(c))
        if window:
            fps=draft['composition']['fps'];start=c['props'].get('startFrom',0)/fps;end=start+c['durationInFrames']/fps
            if start<window['start_seconds'] or end>window['end_seconds']:
                out.append(f"非高光准备帧/超出已核高光区间：{c['id']}")
    idx = cb.footage_index(pk)
    if cfg.get('forbid_repeated_main_source'):
        from urllib.parse import urlparse
        seen = {}
        for c in main:
            path = urlparse(c['props'].get('src','')).path
            if path in seen: out.append(f"片内重复素材：{c['id']} 与 {seen[path]}")
            seen[path] = c['id']
    # ---------- 角标：右下角样式；ai_only 时只盖 AI 镜头 ----------
    wm_cfg = cfg.get("watermark") or {}
    if wm_cfg.get("add"):
        from footage_qc import WATERMARK_PROPS
        wm = sorted((c for c in clips if c.get("trackId") == "watermark"), key=lambda c: c["from"])
        if any(c.get("props") != WATERMARK_PROPS for c in wm):
            out.append("角标不是右下角标准样式")
        want = cb.ai_spans(pk, draft) if wm_cfg.get("ai_only") else [(0, draft["composition"]["durationInFrames"])]
        if [(c["from"], c["durationInFrames"]) for c in wm] != want:
            out.append("角标时段和 AI 镜头不一致（实拍不加、AI 镜头要加）")
    # ---------- BGM 音量 ----------
    vol, voice_vol = cb.mix_volumes(pk)
    approved_mix = brief.get("mix") or {}
    vol = approved_mix.get("bgm_volume", vol)
    voice_vol = approved_mix.get("voice_volume", voice_vol)
    if voice_vol is not None and any(abs((c["props"].get("volume") or 0) - voice_vol) > 1e-6
                                     for c in clips if c.get("trackId") == "voiceover"):
        out.append(f"口播音量不是 {voice_vol}")
    variant_music = next((c for c in clips if c.get('trackId')=='audio' and c.get('id','').startswith('bgm-variant-')),None)
    if variant_music:
        mid=variant_music['id'].removeprefix('bgm-variant-')
        if mid not in (cfg.get('batch_native_variants') or {}).get('bgm_ids',[]):out.append('BGM不在本批已选素材池')
        vol=.16 if mid=='6aafcfe4f406342b4dc429c5' else .23
    per_cut_mix=(brief.get('mix_overrides') or {}).get(draft.get('composition',{}).get('id'),{})
    if per_cut_mix.get('reason') and per_cut_mix.get('evidence'):
        vol=per_cut_mix.get('bgm_volume',vol)
    if vol is not None:
        bgm = [c for c in clips if c.get("trackId") == "audio"]
        if not bgm:
            out.append("没有 BGM")
        elif any(abs((c["props"].get("volume") or 0) - vol) > 1e-6 for c in bgm):
            out.append(f"BGM 音量不是 {vol}")
    # ---------- 禁用画面：品牌 + 产品（头屑、女生形象、慢动作…）与禁用文件 ----------
    out += [f"禁用画面 {x}" for x in cb.bad_footage(pk, draft)]
    # ---------- 每段画面和 brief 写的标签一致（平台会配错，如爆款带字幕、绿瓶混蓝瓶） ----------
    plan = {sg["id"]: set(sg.get("visual_tags") or (sg.get("footage_pool") or {}).get("tags") or [])
            for sg in brief.get("segments") or []}
    for c in main:
        seg = str(c["id"]).split("-")[0]
        tags, x = plan.get(seg), idx.get(_name(c)) or {}
        if tags and x and not tags & set(x.get("tags") or []):
            from demo_authorization import preview_ai_ids
            bound = preview_ai_ids(brief, cfg, brief['brief_id']+'-V01', seg)
            from common import aigc_problem,demo_problem
            task_ids=(cfg.get('approved_ai_hook_ids') or {}).get(brief['brief_id'],[]) if seg==str(brief['segments'][0]['id']) else ((cfg.get('approved_ai_segment_ids') or {}).get(brief['brief_id'],{}) or {}).get(seg,[])
            task_bound=x.get('ai_generated') and x.get('id') in task_ids and not aigc_problem(brief) and not demo_problem(brief) and all(t.startswith('AI-') for t in tags)
            if not (x.get('ai_generated') and x.get('id') in bound and all(t.startswith('AI-') for t in tags)) and not task_bound:
                out.append(f"第{seg}段画面「{(x.get('name') or '')[:16]}」不在计划标签 {sorted(tags)} 里")
    from quality_contract import cut_issues
    from subtitle_modes import mode_for_brief, live_policy_for_product
    current_subtitle_policy=live_policy_for_product(prod.get('clipo_product_id'),cb.api)
    preservation=brief.get('approved_voice_preservation') or {}
    approved_multitrack=isinstance(preservation,dict) and preservation.get('note') and preservation.get('composition_id')==draft.get('composition',{}).get('id')
    if not approved_multitrack:
        out += cut_issues(draft,cfg,product_id=prod.get('clipo_product_id'),subtitle_mode=mode_for_brief(brief),subtitle_policy=current_subtitle_policy)
    else:
        # Preserve an explicitly approved multi-part demo audio without waiving captions/footage.
        copy_cfg=dict(cfg)
        out += [x for x in cut_issues(draft,copy_cfg,product_id=prod.get('clipo_product_id'),subtitle_mode=mode_for_brief(brief),subtitle_policy=current_subtitle_policy) if not x.startswith('口播未采用')]
    return list(dict.fromkeys(out))


def brief_checks(brief, videos):
    """复核已配置的整组质量要求；包含实际开头/正文/结尾及包装频次与具体任务例外。"""
    from quality_contract import batch_issues
    return batch_issues(brief, videos, cb.CFG)


def final_delivery_issues(video,cfg):
    from quality_contract import delivery_issues
    issues=list(video.get('qc_issues') or [])+delivery_issues(video,cfg)
    if not cb.deliverable(video) and not issues:
        reason=video.get('ai_reason') or ('自动审核未通过' if video.get('ai_review')!='pass' else '文案/声音/画面交付标记未通过')
        issues.append('未通过交付资格：'+str(reason))
    return issues

def main():
    ap = argparse.ArgumentParser(description="交付闸门：检查角标、音量、画面标签与成片验收凭据")
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--brief")
    ap.add_argument("--key",action="append",help="Check only exact current owned video keys; no approval waiver")
    args = ap.parse_args()
    cfg = load_config(args.config)
    cb.CFG, cb.BASE = cfg, cfg["clipo"]["base_url"].rstrip("/") + "/api/v1"
    st = cb.State(args.run)
    briefs = {b["brief_id"]: b for b in cb.load_briefs(args.run, args.brief)}
    if args.key:
        if len(args.key)!=len(set(args.key)) or any(k not in st.videos or st.videos[k]["brief_id"] not in briefs for k in args.key):raise RuntimeError("QC key scope mismatch")
    rows, bad = [], 0
    for bid, b in sorted(briefs.items()):
        vids = [(k, v) for k, v in sorted(st.videos.items()) if v["brief_id"] == bid and v.get("stage") == "done" and (not args.key or k in args.key)]
        for k, v in vids:
            cut = cb.api("GET", f"/video-cuts/{v['cut_id']}")
            v["qc_issues"] = cut_checks(b, cut["draft"], v.get("voice") or (cut.get("random_result") or {}).get("tts_speaker_id"))
            from quality_contract import cut_facts
            v['quality_facts']=cut_facts(cut['draft'])
            if v.get('caption_segmentation_report'):
                from caption_segmentation import signature as caption_signature
                expected=json.loads(json.dumps(v['caption_segmentation_report']['actual_signature']))
                if json.loads(json.dumps(caption_signature(cut['draft'])))!=expected:
                    v['qc_issues'].append('实际主字幕文字/分屏时段与已核定记录不一致')
            if v.get('production_diversity_report'):
                from production_diversity import actual_report as diversity_report
                try:
                    current=diversity_report(cut['draft'],b,k)
                    expected=v['production_diversity_report']
                    if current['actual_source_signature']!=expected['actual_source_signature'] or current['facts']!=expected['facts']:
                        v['qc_issues'].append('实际整片用料/包装与已核差异化记录不符')
                    v['qc_issues']+=current['errors']
                except RuntimeError as error:v['qc_issues'].append(str(error))
            if v.get('bgm_category_report'):
                from bgm_policy import signature as bgm_signature,rule_for as bgm_rule_for,inspect as inspect_bgm
                product_id=cfg['products'][b['product_key']]['clipo_product_id']
                if bgm_signature(cut['draft'])!=v['bgm_category_report']['actual_signature']:
                    v['qc_issues'].append('实际BGM与已核定分类/来源/时段/音量记录不符')
                if bgm_rule_for(product_id):v['qc_issues']+=inspect_bgm(cut['draft'],bgm_rule_for(product_id),cb.api,b)['errors']
            if v.get('sound_event_report'):
                from sound_events import signature as sound_signature
                if sound_signature(cut['draft'])!=v['sound_event_report']['actual_signature']:
                    v['qc_issues'].append('实际音效来源/时段/音量与已核实事件计划不一致')
            if v.get('flower_title_report'):
                from flower_titles import effect_signature
                if effect_signature(cut['draft'])!=v['flower_title_report']['actual_signature']:
                    v['qc_issues'].append('实际花字参数与已核定的模板/位置大小记录不一致')
            from font_rotation import enabled as font_enabled, inspect as inspect_fonts
            font_product=((cfg.get('products') or {}).get(b.get('product_key')) or {}).get('clipo_product_id')
            if font_enabled(font_product):
                v['quality_facts']['font_rotation']=inspect_fonts(cut['draft'])
            from subtitle_modes import live_policy_for_product, inspect as inspect_subtitle_modes
            modes_product=((cfg.get('products') or {}).get(b.get('product_key')) or {}).get('clipo_product_id')
            modes_policy=live_policy_for_product(modes_product,cb.api)
            if modes_policy:
                v['quality_facts']['subtitle_modes']=inspect_subtitle_modes(cut['draft'],modes_policy)
            combined=final_delivery_issues(v,cfg)
            bad += bool(combined)
            rows.append((k,combined))
        picked, _ = cb.picks(st, bid, b["quantity"])
        if len(picked)<b["quantity"]:
            rows.append((bid,[f"合格成片不足 {len(picked)}/{b['quantity']}"]))
            bad+=1
        for m in brief_checks(b, [(k, st.videos[k]) for k in picked]):
            rows.append((bid, [m]))
            bad += 1
    st.save()
    for k, issues in rows:
        print(("❌ " if issues else "✅ ") + k + ("：" + "；".join(issues) if issues else ""))
    print(f"\n闸门：{bad} 处问题" + ("，不进链接" if bad else "，可以交付"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
