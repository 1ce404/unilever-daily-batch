"""Event-led native SFX plans and actual single/batch checks. No semantic guessing."""
import copy
import hashlib
import json
import math
import random
from pathlib import Path
from urllib.parse import urlsplit,unquote

POLICY=Path(__file__).resolve().parents[1]/'config/sound-event-policy.json'
TRACKS={'sound_effects','sfx'}
PROMPT_HEADER='### 按内容事件适量音效与跨片变化（用户2026-11-29确认）'

def enabled(pid):return POLICY.exists() and pid in json.loads(POLICY.read_text())['product_ids']
def managed_prompt(text,pid):return enabled(pid) and PROMPT_HEADER in (text or '')
def source(url):
    p=urlsplit(url or '')
    return p.netloc.lower()+unquote(p.path)  # Signed-query renewal is not a different sound.

def signature(d):
    def stable_clip(c):
        value=copy.deepcopy(c)
        if value.get('props',{}).get('src'):
            value['props']['src']=value['props']['src'].split('?',1)[0]
        return value
    result={c['id']:hashlib.sha256(json.dumps(stable_clip(c),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            for c in d.get('clips',[]) if c.get('trackId') in TRACKS}
    result['@tracks']=hashlib.sha256(json.dumps([t for t in d.get('tracks',[]) if t.get('id') in TRACKS],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return result

def audible(d):
    disabled={t['id'] for t in d.get('tracks',[]) if t.get('enabled') is False}
    end=d.get('composition',{}).get('durationInFrames',0)
    return [c for c in d.get('clips',[]) if c.get('trackId') in TRACKS and c.get('trackId') not in disabled
            and c.get('component')=='AudioClip' and c.get('durationInFrames',0)>0
            and c.get('from',0)<end and c.get('from',0)+c.get('durationInFrames',0)>0
            and c.get('props',{}).get('src') and not c['props'].get('muted') and c['props'].get('volume',1)>0]

def draft_issues(d):
    if not audible(d):return ['整条成片没有实际启用的独立音效；BGM/口播不计音效']
    return []

def live_catalog(request):
    rows=[]
    for skip in range(0,5000,100):
        value=request('GET','/resource/sound-effect?limit=100&skip='+str(skip),tries=1)
        part=value if isinstance(value,list) else value.get('items',[]);rows+=part
        if len(part)<100:break
    else:raise RuntimeError('音效分页超出核验上限')
    return [r for r in rows if r.get('url') and float(r.get('duration') or 0)>0]

def choose(catalog,events,key,history=(),previous=None):
    """Agent supplies auditioned fit sets and event timing; never infer fit from category."""
    byid={r['id']:r for r in catalog};result=[];usage={};prior_cta=set()
    for report in history:
        for e in report.get('entries',[]):
            identity=e['source'];usage[identity]=usage.get(identity,0)+1
            if e['role']=='cta':prior_cta.add(identity)
    for i,event in enumerate(events):
        if not event.get('role') or not event.get('review_note'):raise RuntimeError('音效事件须登记语义位置和试听/画面适配依据')
        candidates=[byid[rid] for rid in event.get('compatible_sound_ids',[]) if rid in byid]
        if not candidates:raise RuntimeError('当前事件没有已试听适配且仍可用的音效候选')
        if previous is not None:
            if len(previous)!=len(events):raise RuntimeError('音效重试事件数改变')
            match=next((r for r in candidates if r['id']==previous[i]['sound_id'] and source(r['url'])==previous[i]['source']),None)
            if not match:raise RuntimeError('已定音效删除/变更或不再适配，不静默换音')
        else:
            random.Random(key+'|'+str(i)).shuffle(candidates)
            if event['role']=='cta':
                fresh=[r for r in candidates if source(r['url']) not in prior_cta]
                if fresh:candidates=fresh
            candidates.sort(key=lambda r:usage.get(source(r['url']),0))
            match=candidates[0]
        identity=source(match['url']);usage[identity]=usage.get(identity,0)+1
        result.append(dict(event,sound_id=match['id'],source=identity))
    if not result:raise RuntimeError('每条至少规划一处适配音效，不盲加声音凑数')
    return result

def apply_plan(d,plan,catalog):
    """Replace only independent SFX tracks when a concrete task plan is supplied."""
    if not plan:raise RuntimeError('音效计划不能空，须按内容事件选配')
    byid={r['id']:r for r in catalog};result=copy.deepcopy(d);fps=d['composition']['fps'];end=d['composition']['durationInFrames'];notes={}
    result['clips']=[c for c in result.get('clips',[]) if c.get('trackId') not in TRACKS]
    if any(t.get('id')=='sound_effects' and t.get('enabled') is False for t in result.get('tracks',[])):raise RuntimeError('音效轨被禁用，先核实任务配置')
    if not any(t.get('id')=='sound_effects' for t in result.get('tracks',[])):result.setdefault('tracks',[]).append(dict(id='sound_effects',name='音效',enabled=True))
    for i,event in enumerate(plan):
        row=byid.get(event.get('sound_id'));role=event.get('role');note=event.get('review_note');start=event.get('from');volume=event.get('volume')
        if not row or not role or not note:raise RuntimeError('音效来源/事件/试听依据缺失或资源已删')
        if event.get('source') and event['source']!=source(row['url']):raise RuntimeError('已定音效实际源变化，须重新试听')
        if not isinstance(start,int) or start<0 or start>=end:raise RuntimeError('音效事件起点超出成片')
        if not isinstance(volume,(int,float)) or not math.isfinite(volume) or not 0<volume<=1:raise RuntimeError('音效音量须有实听依据且在原生范围内')
        offset=event.get('startFrom',0);length=event.get('durationInFrames',min(math.floor(float(row['duration'])*fps)-offset,end-start))
        if not isinstance(offset,int) or offset<0 or not isinstance(length,int) or length<1 or start+length>end or offset+length>math.ceil(float(row['duration'])*fps):raise RuntimeError('音效时段越界，不循环/拉伸凑长')
        cid='event-sfx-'+str(i+1)
        if any(c.get('id')==cid for c in result['clips']):raise RuntimeError('音效ID与受保护图层冲突')
        result['clips'].append(dict(id=cid,trackId='sound_effects',component='AudioClip',**{'from':start},durationInFrames=length,transitionIn=None,transitionOut=None,motion=None,
                                   props=dict(src=row['url'],volume=volume,startFrom=offset,playbackRate=1.0,loop=False,fadeIn=0,fadeOut=min(3,length))))
        notes[cid]=dict(role=role,review_note=note,sound_id=row['id'])
    return result,notes

def inspect(d,catalog,notes):
    bysource={source(r['url']):r for r in catalog};byid={r['id']:r for r in catalog};entries=[];errors=draft_issues(d)
    for c in audible(d):
        p=c['props'];identity=source(p['src']);row=bysource.get(identity);note=notes.get(c['id'],{})
        if note.get('sound_id') in byid and source(byid[note['sound_id']]['url'])==identity:row=byid[note['sound_id']]
        if not row:errors.append('音效未核实为当前平台资源：'+c['id']);continue
        if not note.get('role') or not note.get('review_note'):errors.append('音效缺对应事件及试听依据：'+c['id']);continue
        if note.get('sound_id') and note['sound_id']!=row['id']:errors.append('音效来源与计划不一致：'+c['id'])
        if p.get('loop') or p.get('playbackRate',1)!=1:errors.append('音效循环/变速须重新明确事件适配，默认不接受：'+c['id'])
        fps=d['composition']['fps'];offset=p.get('startFrom',0);end=d['composition']['durationInFrames']
        if c['from']<0 or c['from']+c['durationInFrames']>end or offset<0 or offset+c['durationInFrames']>math.ceil(float(row['duration'])*fps):errors.append('音效实际时段超出成片/源声音：'+c['id'])
        entries.append(dict(clip_id=c['id'],sound_id=row['id'],name=row.get('name'),source=identity,role=note['role'],review_note=note['review_note'],**{'from':c['from']},durationInFrames=c['durationInFrames']))
    return dict(entries=entries,errors=errors,actual_signature=signature(d))

def prepare(d,b,v,key,request):
    catalog=live_catalog(request);plan=v.get('sound_effect_plan') if 'sound_effect_plan' in v else (b.get('sound_effect_plans') or {}).get(key)
    notes=dict(b.get('sound_event_notes') or {},**(v.get('sound_event_notes') or {}))
    if plan is not None:d,notes=apply_plan(d,plan,catalog)
    report=inspect(d,catalog,notes)
    if report['errors']:raise RuntimeError('；'.join(report['errors']))
    v['sound_event_notes']=notes;v['sound_event_report']=report
    return d

def batch_issues(b,videos,cfg):
    reports=[v.get('sound_event_report') for _,v in videos]
    if not any(reports):return []  # Old deliveries are not retroactively re-rendered.
    if any(r is None for r in reports):return ['同brief音效实际事件记录不完整']
    out=[]
    if any(r.get('errors') or not r.get('entries') for r in reports):out.append('同brief存在无音效或来源/事件未核实成片')
    combinations=[tuple(sorted((e['role'],e['source']) for e in r['entries'])) for r in reports]
    if len(combinations)>1 and len(set(combinations))==1:out.append('同brief所有视频照搬同一套事件/声音，仅改时间或名字不算变化')
    cta=[e['source'] for r in reports for e in r['entries'] if e['role']=='cta']
    cta_videos=sum(any(e['role']=='cta' for e in r['entries']) for r in reports)
    if cta_videos>1 and len(set(cta))==1:out.append('同brief多条CTA全用同一实际音效，需在适配声音中轮换')
    return out
