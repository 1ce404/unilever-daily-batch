"""Current-folder flower-title selection and checks; no rendering/resource mutation."""
import copy
import hashlib
import json
import random
from pathlib import Path

POLICY=Path(__file__).resolve().parents[1]/'config/flower-title-policy.json'


def enabled(pid):return POLICY.exists() and pid in json.loads(POLICY.read_text())['product_ids']
def digest(code):return hashlib.sha256(code.encode()).hexdigest()


def current_catalog(request):
    policy=json.loads(POLICY.read_text());rows=[]
    for skip in range(0,5000,100):
        d=request('GET','/resource/remotion-effect-template?folder_id='+policy['folder_id']+'&limit=100&skip='+str(skip),tries=1)
        part=d if isinstance(d,list) else d.get('items',[]);rows+=part
        if len(part)<100:break
    else:raise RuntimeError('花字目录分页超出核验上限')
    if not rows or any(r.get('folderId')!=policy['folder_id'] for r in rows):raise RuntimeError('当前花字模版文件夹为空或资源归属不一致，不恢复旧资源')
    return rows


def select_video(catalog,slots,key,used_sets=(),previous=None):
    """Per-slot suitability comes from actual scene/template review, not a type whitelist."""
    expected=json.loads(POLICY.read_text())['folder_id']
    if any(r.get('folderId')!=expected for r in catalog):raise RuntimeError('花字选择候选包含指定文件夹外的资源')
    byid={r['id']:r for r in catalog};choices=[]
    for i,slot in enumerate(slots):
        ids=slot.get('compatible_template_ids')
        if not ids or not slot.get('visual_review_note'):raise RuntimeError('每处花字先登记实际适配候选和画面检查依据，不能盲抽全库')
        picked=[byid[x] for x in ids if x in byid]
        random.Random(key+'|'+str(i)).shuffle(picked);choices.append(picked)
    def fingerprint(row):return digest(row['code']) if row.get('code') else row['id']
    forbidden={frozenset(fingerprint(byid[i]) if i in byid else i for i in s) for s in used_sets}
    if previous is not None:
        if len(previous)!=len(slots):raise RuntimeError('花字重试计划数量发生变化')
        result=[]
        for i,old in enumerate(previous):
            match=next((r for r in choices[i] if r['id']==old['id']),None)
            if not match or (old.get('code') and fingerprint(old)!=fingerprint(match)):raise RuntimeError('已分配花字已删除/变更或不再适配，不能静默换款')
            result.append(match)
        if len({fingerprint(r) for r in result})!=len(result):raise RuntimeError('重试花字样式重复')
        return result
    order=sorted(range(len(slots)),key=lambda i:len(choices[i]));selected={}
    def search(at,used):
        if at==len(order):return frozenset(fingerprint(r) for r in selected.values()) not in forbidden
        i=order[at]
        for row in choices[i]:
            mark=fingerprint(row)
            if mark in used:continue
            selected[i]=row
            if search(at+1,used|{mark}):return True
        selected.pop(i,None);return False
    if not search(0,set()):raise RuntimeError('当前适配花字不足以做到单片不重复和brief组合变化；在同文件夹内补选合适候选，不拿不适配款凑数')
    return [selected[i] for i in range(len(slots))]


def script_report(script,brief,request):
    catalog=current_catalog(request);allowed={r['id'] for r in catalog};entries=[];details={}
    for s in script.get('segments',[]):
        effect=s.get('effect') or {};rid=effect.get('template_id')
        if rid not in allowed:continue  # Other picture FX are not automatically counted as flower titles.
        row=request('GET','/resource/remotion-effect-template/'+rid,tries=1)
        if row.get('folderId')!=json.loads(POLICY.read_text())['folder_id'] or not row.get('code'):raise RuntimeError('花字详情归属/源码失效')
        details[rid]=row;entries.append(dict(segment_id=s.get('id'),template_id=rid,source_code_sha256=digest(row['code'])))
    for instance in (brief.get('flower_template_instances') or {}).values():
        rid=instance.get('template_id')
        if rid not in allowed:raise RuntimeError('任务花字适配引用了当前指定文件夹外/已删除资源')
        if rid not in details:details[rid]=request('GET','/resource/remotion-effect-template/'+rid,tries=1)
    errors=[];ids=[r['template_id'] for r in entries];styles=[r['source_code_sha256'] for r in entries]
    if len(ids)!=len(set(ids)) or len(styles)!=len(set(styles)):errors.append('同片花字模板/样式重复；换文案或ID不算换款')
    if len(ids) not in (3,4) and not brief.get('flower_count_exception'):errors.append('普通新任务花字优先3～4处；不足/超出请补计划或记录已审具体例外')
    return dict(entries=entries,details=details,errors=errors)


def effect_signature(draft):
    return {c['id']:digest(json.dumps({k:c.get(k) for k in ('from','durationInFrames','props')},ensure_ascii=False,sort_keys=True))
            for c in draft.get('clips',[]) if c.get('component')=='RemotionClip' and (c.get('props') or {}).get('params',{}).get('text') and c.get('trackId')=='effect'}


def draft_report(draft,script_info,brief):
    sources={digest(row['code']):row for row in script_info['details'].values()};entries=[];unknown=[]
    for c in draft.get('clips',[]):
        if c.get('component')!='RemotionClip' or c.get('trackId')!='effect' or not (c.get('props') or {}).get('params',{}).get('text'):continue
        if (brief.get('non_flower_text_effects') or {}).get(c['id']):continue
        row=sources.get(digest(c['props'].get('code') or ''))
        if not row:
            instance=(brief.get('flower_template_instances') or {}).get(c['id']) or {}
            candidate=script_info['details'].get(instance.get('template_id'))
            if candidate and instance.get('source_code_sha256')==digest(candidate['code']) and instance.get('applied_code_sha256')==digest(c['props'].get('code') or '') and instance.get('visual_review_note'):row=candidate
        if not row:unknown.append(c['id']);continue
        entries.append(dict(clip_id=c['id'],template_id=row['id'],source_code_sha256=digest(row['code']),text=c['props']['params']['text']))
    errors=[];ids=[e['template_id'] for e in entries];styles=[e['source_code_sha256'] for e in entries]
    if len(ids)!=len(set(ids)) or len(styles)!=len(set(styles)):errors.append('实际同片花字样式重复')
    if len(ids) not in (3,4) and not brief.get('flower_count_exception'):errors.append('实际花字数量未达到3～4处优先计划，且未记录具体例外')
    # Adapted templates require a task-owned source/applied-code mapping, never a false source claim.
    if unknown:errors.append('文字特效来源尚未核实到该条当前花字计划：'+','.join(unknown))
    return dict(entries=entries,errors=errors,actual_signature=effect_signature(draft))


def batch_issues(brief,videos,cfg):
    reports=[v.get('flower_title_report') for _,v in videos]
    if not any(reports):return []  # Do not retrospectively reclassify old delivered videos.
    if any(r is None for r in reports):return ['同brief花字实际使用记录不完整']
    if any(r.get('errors') for r in reports):return ['同brief存在花字来源/单片去重等未解决问题']
    combinations=[frozenset(e.get('source_code_sha256') or e['template_id'] for e in r['entries']) for r in reports]
    if len(combinations)>1 and len(set(combinations))==1:return ['同brief多条成片全部用了同一套花字，需在适配候选中轮换组合']
    return []
