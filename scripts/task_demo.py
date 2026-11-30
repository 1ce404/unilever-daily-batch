#!/usr/bin/env python3
"""Task-owned approved demo finishing: whole native TTS, word-timed native captions, same-cut render.
Never expands quota, changes approved copy, bypasses AI review, or uses local final-video rendering.
"""
import argparse,copy,hashlib,json,math,re,sys,time,random,subprocess,urllib.request
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config,approval_problem,aigc_problem
from product_scene import validate_code

def save(p,x):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);q=p.with_suffix('.pending');q.write_text(json.dumps(x,ensure_ascii=False,indent=2));q.replace(p)
def norm(s):return re.sub(r'[^\w\u4e00-\u9fff]','',s)
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def load(p):return json.loads(Path(p).read_text())

def caption_text(text,cfg):
 if cfg.get('caption_end_punctuation')=='omit':
  return re.sub(r'[，。！？；：、,.!?;:]+$','',text.strip())
 return text

def effect_template(eid,run):
 try:return cb.api('GET','/resource/remotion-effect-template/'+eid)
 except RuntimeError as exc:
  if 'remotion_effect_template_not_found' not in str(exc):raise
  cache=Path(run)/'clipo/task-inventory'/('effect-'+eid+'.json')
  if not cache.exists():raise
  item=load(cache)
  if item.get('id')!=eid or not item.get('code'):raise RuntimeError('Native effect cache identity mismatch')
  validate_code(item['code'])
  save(Path(run)/'clipo/effect-cache-reuse'/('effect-'+eid+'.json'),{'id':eid,'cache':str(cache.resolve()),'sha256':hashlib.sha256(cache.read_bytes()).hexdigest(),'reason':'native template removed; exact previously fetched code retained','at':time.time()})
  return item

def fit_source_count(ordered,used,length,minimum,cfg,fps,margin=4):
 """Fit reviewed, original-speed windows by adding genuine shots, never looping a short source."""
 for count in range(max(1,minimum),len(ordered)+1):
  chosen=set(used)
  for j in range(count):
   frames=length//count+(j<length%count);pick=None
   for m in ordered:
    path=urlparse(m['object_url']).path;available=math.floor((m['end_ms']-m['begin_ms'])*fps/1000);window=(cfg.get('source_highlight_windows') or {}).get(path.rsplit('/',1)[-1],{});start=math.ceil(window.get('start_seconds',0)*fps);end=min(available,math.floor(window.get('end_seconds',available/fps)*fps))
    if path not in chosen and end-start>=frames+margin:pick=path;break
   if pick is None:break
   chosen.add(pick)
  else:return count
 raise RuntimeError('Reviewed unique original-speed windows cannot cover segment')

def timing(tts,rows,fps,protected_terms=None):
 from caption_segmentation import native_cues,terms_for
 tokens=[];pos=0
 for t in tts.get('timeline',{}).get('items',[]):
  word=norm(t['text'])
  if word:tokens.append(dict(t,a=pos,b=pos+len(word)));pos+=len(word)
 bounds=[];starts=[];preferred=[];pos=0
 for row in rows:
  stop=pos+len(norm(row['text']));hits=[t for t in tokens if t['b']>pos and t['a']<stop]
  if not hits:raise RuntimeError('Native word timing text incomplete; no guessed word times')
  bounds.append(math.floor(hits[0]['start_ms']*fps/1000));starts.append((pos,row['id']))
  hint=pos
  for part in row.get('caption_chunks',[]):hint+=len(norm(part));preferred.append(hint)
  if row.get('caption_chunks') and hint!=stop:raise RuntimeError('Caption plan differs from approved copy')
  preferred.append(stop);pos=stop
 cues=[]
 explicit=[part for row in rows for part in row.get('caption_chunks',[])] if all(row.get('caption_chunks') for row in rows) else None
 for c in native_cues(tts,[r['text'] for r in rows],fps,terms=protected_terms or terms_for(),chunks=explicit,preferred=preferred):
  segment=next(sid for start,sid in reversed(starts) if start<=c['char_start'])
  cues.append(dict(text=c['text'],start=c['from'],end=c['from']+c['durationInFrames'],segment=segment))
 total=math.ceil(tts['audio']['duration_ms']*fps/1000);bounds[0]=0;bounds.append(total)
 return total,bounds,cues

def continuous_demo_hook(main,sources,rule,fps,key):
 """One reviewed source continues across subtitle boundaries; never loop or slow it."""
 if not rule:return main,sources
 from demo_authorization import permits_preview
 proof=Path(rule['evidence_path']);frames=rule['durationInFrames']
 if (rule.get('key')!=key or type(frames) is not int or not 1<=frames<=6*fps
  or not proof.is_file() or hashlib.sha256(proof.read_bytes()).hexdigest()!=rule['evidence_sha256']):raise RuntimeError('Continuous demo hook evidence/scope mismatch')
 first=next(x for x in main if x['id']=='1-0');source=next(x for x in sources if x['clip']=='1-0')
 if first['from']!=0 or source['source_segment_id']!=rule['segment_id'] or first['props']['startFrom']+frames>source['source_available_frames']:raise RuntimeError('Continuous demo source identity/length mismatch')
 frames=max(frames,first['durationInFrames'])
 if first['props']['startFrom']+frames>source['source_available_frames']:raise RuntimeError('Hook speech exceeds safe source')
 first=copy.deepcopy(first);first.update(durationInFrames=frames,transitionIn=None,transitionOut=None,motion=None)
 result=[first];records=[dict(source,used_frames=frames)]
 for old in main:
  if old['id']=='1-0' or old['from']+old['durationInFrames']<=frames:continue
  x=copy.deepcopy(old);delta=max(0,frames-x['from']);x['from']+=delta;x['durationInFrames']-=delta;x['props']['startFrom']+=delta
  if delta:x['transitionIn']=None
  result.append(x);prior=next(z for z in sources if z['clip']==x['id']);records.append(dict(prior,startFrom=x['props']['startFrom'],used_frames=x['durationInFrames']))
 return result,records

def original_opening(cfg, brief, key, fps):
    """Bind a bounded demo to observed original dialogue and exact source evidence."""
    rule = (cfg.get('demo_original_openings') or {}).get(key)
    if not rule:
        return None
    from demo_authorization import permits_preview, preview_ai_ids
    from common import approval_problem,demo_problem,aigc_problem
    from checked_batch_authorization import permits_checked_batch
    bulk=(key.startswith(brief['brief_id']+'-V') and key.rsplit('-V',1)[1].isdigit() and 2<=int(key.rsplit('-V',1)[1])<=brief.get('quantity',0) and not approval_problem(brief) and not demo_problem(brief) and not aigc_problem(brief))
    approved_demo=(key==brief['brief_id']+'-V01' and not approval_problem(brief) and not demo_problem(brief) and not aigc_problem(brief))
    if not (permits_preview(brief) or bulk or approved_demo):
        raise RuntimeError('Original dialogue opening requires current demo or bounded approved batch permission')
    evidence = Path(rule['evidence_path'])
    frames = rule['durationInFrames']
    allowed_ids=set((cfg.get('approved_ai_hook_ids') or {}).get(brief['brief_id'],[])) if (bulk or approved_demo) else set(preview_ai_ids(brief,cfg,key))
    if (rule['segment_id'] not in allowed_ids
            or type(frames) is not int or not 0 < frames <= 6 * fps
            or not evidence.is_file()
            or hashlib.sha256(evidence.read_bytes()).hexdigest() != rule['evidence_sha256']):
        raise RuntimeError('Original opening source or evidence changed')
    cues = rule.get('cues') or []
    if ''.join(norm(x['text']) for x in cues) != norm(brief['segments'][0]['text']):
        raise RuntimeError('Original opening captions differ from current script')
    if any(not 0 <= x['from'] < x['from'] + x['durationInFrames'] <= frames for x in cues):
        raise RuntimeError('Original opening cue exceeds its observed interval')
    return rule


def spoken_segments(cfg, brief, key):
    return brief['segments'][1:] if original_opening(cfg, brief, key, 30) else brief['segments']


def build(b,cut,tts,script,library,cfg,key,allocation=None,authorization_brief=None):
 from caption_segmentation import terms_for
 product=(cfg.get('products') or {}).get(b.get('product_key'),{})
 d=copy.deepcopy(cut['draft']);fps=d['composition']['fps'];intro=original_opening(cfg,authorization_brief or b,key,fps)
 if intro and norm(''.join(x['text'] for x in intro['cues']))!=norm(b['segments'][0]['text']):raise RuntimeError('Batch original dialogue differs from this row')
 rows=b['segments'][1:] if intro else b['segments']
 total,bounds,cues=timing(tts,rows,fps,terms_for(product.get('clipo_product_id'),product,b,cfg))
 if intro:
  offset=intro['durationInFrames'];total+=offset;bounds=[0]+[offset+x for x in bounds]
  cues=[dict(c,start=c['start']+offset,end=c['end']+offset) for c in cues]
  cues=[dict(text=c['text'],start=c['from'],end=c['from']+c['durationInFrames'],segment=b['segments'][0]['id']) for c in intro['cues']]+cues
 original=sorted([x for x in d['clips'] if x['trackId']=='main'],key=lambda x:x['from']);oldbounds=[];groups={}
 for s in b['segments']:
  group=[x for x in original if x['id'].split('-')[0]==s['id']]
  if not group:raise RuntimeError('No native main shots for segment '+s['id'])
  groups[s['id']]=group;oldbounds.append(group[0]['from'])
 oldbounds.append(d['composition']['durationInFrames']);by_path={urlparse(x.get('object_url') or '').path:x for x in library};used=set();main=[];sources=[];rng=random.Random(key);hook_rule=copy.deepcopy((cfg.get('continuous_demo_hooks') or {}).get(key))
 if hook_rule and hook_rule.get('fit_first_two_segments'):
  hook_rule['durationInFrames']=max(bounds[1],min(hook_rule['durationInFrames'],bounds[2]-hook_rule.get('minimum_bridge_frames',30)))
 for i,s in enumerate(b['segments']):
  begin,end=bounds[i:i+2]
  if hook_rule and i==0:end=hook_rule['durationInFrames']
  if hook_rule and i==1:begin=hook_rule['durationInFrames']
  length=end-begin
  if length<=0:raise RuntimeError('Whole voice is too short for continuous opening')
  tag=s['visual_tags'];base=groups[s['id']];ai_role=bool(tag) and all(t.startswith('AI-') for t in tag);approved_ai=(set((cfg.get('approved_ai_hook_ids') or {}).get(b['brief_id'],[])) if i==0 else set(((cfg.get('approved_ai_segment_ids') or {}).get(b['brief_id'],{}) or {}).get(s['id'],[])))
  from demo_authorization import preview_ai_ids
  approved_ai.update(preview_ai_ids(b,cfg,key,s['id']))
  material_brief=authorization_brief or b
  if authorization_brief is not None:
   from checked_batch_authorization import permits_checked_batch
   from common import aigc_tags
   a=authorization_brief.get('checked_batch_authorization') or {}
   delegated=permits_checked_batch(authorization_brief) and key in a.get('exact_video_keys',[])
   from common import demo_problem
   approved=(not approval_problem(authorization_brief) and not demo_problem(authorization_brief) and not aigc_problem(authorization_brief) and key.startswith(authorization_brief['brief_id']+'-V') and 1<=int(key.rsplit('-V',1)[1])<=authorization_brief['quantity'])
   if not (delegated or approved) or any(b.get(k)!=authorization_brief.get(k) for k in ['brief_id','product_key']) or aigc_tags(b)!=aigc_tags(authorization_brief):raise RuntimeError('Batch source permission mismatch')
  if ai_role and (not approved_ai or aigc_problem(material_brief)):raise RuntimeError('AI source needs human approval or exact delegated production permission')
  meta=[x for x in library if (ai_role or set(tag)&set(x.get('tags',[]))) and ((x.get('ai_generated') and x['id'] in approved_ai) if ai_role else (not x.get('ai_generated') and x.get('review_result')=='pass')) and x.get('object_url') and x['object_url'].split('?')[0].rsplit('/',1)[-1] not in (cfg.get('banned_footage_files') or {}) and not any(w in x.get('description','') for w in cb.banned_words_for(b['product_key']))];rng.shuffle(meta)
  valid={x['id'] for x in meta}
  if allocation is not None:
   chosen=allocation.get(s['id']) or []
   if not chosen or any(x not in valid for x in chosen):raise RuntimeError('Reviewed source allocation missing or incompatible '+s['id'])
   indexed={x['id']:x for x in meta};ordered=[indexed[x] for x in chosen]
  else:
   preferred=[by_path.get(urlparse(x['props']['src']).path) for x in base];ordered=[x for x in preferred if x and x['id'] in valid]+meta
  count=(1 if ai_role or hook_rule and (i==1 or s.get('role')=='product') else (max(1,math.ceil(length/60)) if hook_rule else max(len(base),math.ceil(length/60))));cursor=begin
  if allocation is not None:count=fit_source_count(ordered,used,length,1,cfg,fps,0 if intro and i==0 else 4)
  for j in range(count):
   frames=length//count+(j<length%count);pick=None
   for m in ordered:
    path=urlparse(m['object_url']).path;available=math.floor((m['end_ms']-m['begin_ms'])*fps/1000)
    window=(cfg.get('source_highlight_windows') or {}).get(path.rsplit('/',1)[-1],{});safe_start=math.ceil(window.get('start_seconds',0)*fps);safe_end=min(available,math.floor(window.get('end_seconds',available/fps)*fps))
    if path in used or safe_end-safe_start<frames+(0 if intro and i==0 else 4):continue
    pick=m;break
   if not pick:raise RuntimeError('Insufficient original-speed unique source windows '+s['id'])
   path=urlparse(pick['object_url']).path;used.add(path);x=copy.deepcopy(base[min(j,len(base)-1)]);x.update(id=s['id']+'-'+str(j),**{'from':cursor,'durationInFrames':frames,'motion':None,'transitionIn':base[0].get('transitionIn') if j==0 else None,'transitionOut':None})
   if (x.get('transitionIn') or {}).get('type') in cfg.get('task_remove_black_reveal_transitions',[]):x['transitionIn']=None
   native_start=next((z['props'].get('startFrom',0) for z in base if urlparse(z['props']['src']).path==path),0);native_start=max(safe_start,min(native_start,max(safe_start,safe_end-frames-2)));x['props'].update(src=pick['object_url'],startFrom=native_start,playbackRate=1,volume=0,muted=True,fit='cover',scale=cfg.get('task_ai_footer_crop_scale',1) if ai_role else 1,x=0,y=0,alt=pick.get('description',''));x['props'].pop('loop',None);main.append(x);sources.append({'clip':x['id'],'source_segment_id':pick['id'],'source_path':path,'source_available_frames':available,'used_frames':frames,'startFrom':native_start});cursor+=frames
 if hook_rule:
  from demo_authorization import permits_preview
  from common import demo_problem
  allowed=permits_preview(b) if authorization_brief is None else (not demo_problem(authorization_brief) or permits_checked_batch(authorization_brief))
  if not allowed:raise RuntimeError('Continuous hook lacks current demo or batch permission')
  main,sources=continuous_demo_hook(main,sources,hook_rule,fps,key)
 if intro:
  main[0]['props'].update(volume=1,muted=False)
 caption=next(x for x in d['clips'] if x['trackId']=='overlay');style=copy.deepcopy(caption['props']);style.pop('text',None);style.update(font_size=36,top=78);native=[]
 for i,c in enumerate(cues):
  props={**style,'text':caption_text(c['text'],cfg)};hi=cfg.get('caption_highlights') or {}
  for rule in hi.get('rules',[]):
   if any(word in c['text'] for word in rule['terms']):props['text_color']=rule['color'];break
  native.append({**copy.deepcopy(caption),'id':'s'+c['segment']+'-'+str(i),'from':c['start'],'durationInFrames':c['end']-c['start'],'transitionIn':None,'transitionOut':None,'motion':None,'props':props})
 def tf(frame):
  i=min(len(b['segments'])-1,max(0,max((i for i,z in enumerate(oldbounds[:-1]) if z<=frame),default=0)));return min(total,bounds[i]+round((frame-oldbounds[i])*(bounds[i+1]-bounds[i])/max(1,oldbounds[i+1]-oldbounds[i])))
 extras=[]
 for old in d['clips']:
  if old['trackId'] in ['main','overlay','voiceover','watermark'] or old['id']=='cover':continue
  x=copy.deepcopy(old)
  if x['trackId']=='audio':x.update(**{'from':0,'durationInFrames':total});x['props']['volume']=script['config']['bgm']['volume'];x['props']['loop']=True
  else:
   x['from']=tf(old['from']);x['durationInFrames']=max(1,min(total-x['from'],tf(old['from']+old['durationInFrames'])-x['from']))
   if x['trackId']=='sticker' and x['from']<bounds[-2]:x['durationInFrames']=min(x['durationInFrames'],round(.9*fps))
   if x['trackId']=='sticker' and x['from']>=bounds[-2]:x['from']=bounds[-2];x['durationInFrames']=total-bounds[-2]
   if x['component']=='RemotionClip':validate_code(x['props']['code']);x['durationInFrames']=min(x['durationInFrames'],round(2.2*fps))
  if x['durationInFrames']>0:extras.append(x)
 voice=copy.deepcopy(next(x for x in d['clips'] if x['trackId']=='voiceover'));voice.update(id='voice-continuous',**{'from':0,'durationInFrames':total});voice['props'].update(src=tts['audio_url'],startFrom=0,playbackRate=1,volume=1)
 if intro:voice.update(**{'from':intro['durationInFrames'],'durationInFrames':total-intro['durationInFrames']})
 d['clips']=main+native+[voice]+extras;d['composition']['durationInFrames']=total
 if (cfg.get('watermark') or {}).get('add',True) and any(all(t.startswith('AI-') for t in s['visual_tags']) for s in b['segments']):
  from footage_qc import with_watermark
  d=with_watermark(d,[(x['from'],x['durationInFrames']) for x in main if (by_path.get(urlparse(x['props']['src']).path) or {}).get('ai_generated')])
 return d,{'segment_frames':bounds,'source_windows':sources,'native_word_cues':cues,'whole_voice_tracks':1}

SNOW_CODE='import React from \'react\';\nimport {AbsoluteFill,useCurrentFrame,useVideoConfig} from \'remotion\';\nexport const Composition=()=>{const f=useCurrentFrame(),{fps,width,height}=useVideoConfig();const t=f/fps;\nreturn <AbsoluteFill style={{pointerEvents:\'none\',overflow:\'hidden\'}}><svg width={width} height={height} viewBox="0 0 1080 1920" style={{position:\'absolute\',inset:0}}>{Array.from({length:18},(_,i)=>{const x=(i*173+61)%1080+Math.sin(t*.7+i)*9;const y=((i*83+20)+t*(22+i%4*5))%470;const a=.22+(i%4)*.08;const rad=1.8+i%3;return <g key={i} transform={`translate(${x} ${y}) rotate(${i*23+t*8})`} opacity={a} stroke="white" strokeWidth="1.4" strokeLinecap="round">{i%4===0?<g><path d="M-4 0H4M0-4V4M-3-3L3 3M-3 3L3-3"/></g>:<circle r={rad} fill="white" stroke="none"/>}</g>})}</svg></AbsoluteFill>};'

def apply_reviewed_title_palette(draft,catalog,palette,key):
 from task_bulk import title_sound_plan
 from sound_events import apply_plan
 events=title_sound_plan(draft,catalog,palette,key)
 result,notes=apply_plan(draft,events,catalog)
 return result,{'plan':events,'notes':notes,'scope':'task-specific reviewed short quiet palette; native optional clip fields explicit'}

def main():
 p=argparse.ArgumentParser();p.add_argument('cmd',choices=['voice','gain','prepare','patch','snow','render','music']);p.add_argument('--config',required=True);p.add_argument('--run',required=True);p.add_argument('--brief',required=True);p.add_argument('--patch-plan');p.add_argument('--revision',default='');p.add_argument('--voice-index',type=int);p.add_argument('--dry-run',action='store_true');a=p.parse_args();cfg=load_config(a.config);cb.CFG=cfg;cb.BASE=cfg['clipo']['base_url'].rstrip('/')+'/api/v1';r=Path(a.run);st=cb.State(r);b=next(x for x in cb.load_briefs(r) if x['brief_id']==a.brief);key=a.brief+'-V01';out=r/'demo-native'/key
 if a.revision:
  if not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',a.revision):raise RuntimeError('Invalid revision name')
  out=out/a.revision
 out.mkdir(parents=True,exist_ok=True)
 if approval_problem(b) or aigc_problem(b):raise RuntimeError(approval_problem(b) or aigc_problem(b))
 if key not in st.videos:raise RuntimeError('Native cut not collected yet')
 v=st.videos[key];cut=cb.api('GET','/video-cuts/'+v['cut_id']);script=cb.api('GET','/video-scripts/'+cut['script_id']);save(out/'native-cut.json',cut)
 if a.cmd=='snow':
  plan=load(a.patch_plan)
  if plan.get('by')!='用户' or not plan.get('instruction') or plan.get('key')!=key or plan.get('expected_render_job')!=v.get('render_job') or plan.get('expected_object_key')!=v.get('object_key'):raise RuntimeError('Exact customer snow-overlay revision required')
  frames=plan['durationInFrames']
  if type(frames) is not int or frames!=150 or key!='1127-L04-V01':raise RuntimeError('Snow overlay is bounded to this confirmed five-second opening')
  draft=copy.deepcopy(cut['draft']);validate_code(SNOW_CODE)
  if any(c['id']=='snowkiss-soft-snow' for c in draft['clips']):raise RuntimeError('Snow already present; inspect current render, do not stack twice')
  draft['clips'].append({'id':'snowkiss-soft-snow','trackId':'effect','from':0,'durationInFrames':frames,'component':'RemotionClip','props':{'code':SNOW_CODE,'params':{},'x':0,'y':0,'scale':1}})
  from qc import cut_checks
  issues=cut_checks(b,draft,v['voice']);save(out/'snow-before.json',cut);save(out/'snow-authorization.json',plan);save(out/'draft.json',draft);save(out/'preflight.json',{'issues':issues,'draft_hash':digest(draft)})
  if issues:raise RuntimeError('Snow overlay gate '+str(issues))
  print(key,'prepared gentle native snow, frames0..149, background y0..470; source/voice/captions/packaging unchanged');return
 if a.cmd=='music':
  from bgm_policy import live_pool,rule_for,override
  if not override(b):raise RuntimeError('Current user music revision required')
  pool,categories=live_pool(rule_for(cfg['products'][b['product_key']]['clipo_product_id']),cb.api,b)
  for item in pool:
   target=out/'music-candidates'/(item['id']+'.mp3');target.parent.mkdir(exist_ok=True)
   if not target.exists():cb.fetch_file(item['url'],target)
   item.update(local_file=str(target.resolve()),sha256=hashlib.sha256(target.read_bytes()).hexdigest())
  save(out/'music-candidates.json',{'categories':categories,'items':pool,'user_note':b['bgm_override']['user_note']})
  print(key,'music candidates physically fetched',len(pool));return
 if a.cmd=='voice':
  from caliber_voices import native_choice
  choice=native_choice(script,cfg['products'][b['product_key']]['clipo_product_id'],key,b,a.voice_index)
  voice,speed=choice if choice else (script['config']['tts']['voices'][a.voice_index if a.voice_index is not None else (3 if a.brief.endswith('02') else 6)],1.4)
  exclusions=cfg.get('customer_voice_exclusions') or {}
  if voice['voice_type'] in exclusions.get('voice_types',[]):raise RuntimeError('User banned this narrator')
  requested=(cfg.get('demo_voice_speeds') or {}).get(key)
  if requested:
   if not requested.get('user_note') or not .8<=requested['speed_ratio']<=1.8:raise RuntimeError('Invalid user-requested voice speed')
   speed=requested['speed_ratio']
  spoken=''.join(s['text'] for s in spoken_segments(cfg,b,key));body={'text':spoken,'voice':{'platform':voice['platform'],'voice_type':voice['voice_type'],'resource_id':voice['config']['resource_id'],'speed_ratio':speed},'force':False};receipt=out/'voice-budget.json'
  if a.dry_run:save(receipt,{'body':body,'at':time.time(),'count':1});print('DRY-RUN',key,'1 continuous native TTS',voice['voice_type'],'speed',speed);return
  if (out/'tts.json').exists():
   if load(out/'voice-intent.json')!=body:raise RuntimeError('Voice changed; use a new explicit revision')
   print(key,'reuse continuous TTS');return
  budget=load(receipt)
  if budget['body']!=body or time.time()-budget['at']>3600:raise RuntimeError('Missing exact recent TTS dry-run')
  intent=out/'voice-intent.json'
  if intent.exists():raise RuntimeError('Uncertain TTS outcome; no duplicate submit')
  save(intent,body);tts=cb.api('POST','/tts',body,tries=1);save(out/'tts.json',tts)
  if norm(tts['synthesized_text']).casefold()!=norm(spoken).casefold():raise RuntimeError('Native TTS copy mismatch')
  cb.fetch_file(tts['audio_url'],out/'voice.mp3');print(key,'continuous TTS ready',tts['audio']['duration_ms']);return
 if a.cmd=='gain':
  import numpy as np
  source=out/'voice.mp3';budget={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'target_gain_db':4,'peak_ceiling':.9,'uploads':1,'TTS':0};receipt=out/'gain-budget.json'
  if a.dry_run:save(receipt,{**budget,'at':time.time()});print('DRY-RUN',key,'1 original-voice gain upload, 0 TTS; pitch/speed/timing unchanged');return
  prior=load(receipt)
  if {k:prior[k] for k in budget}!=budget or time.time()-prior['at']>3600:raise RuntimeError('Missing gain dry-run')
  asset=out/'gain-upload.json'
  if asset.exists():print(key,'reuse original-voice gain upload');return
  raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(source),'-ac','1','-f','f32le','-']);peak=float(np.max(np.abs(np.frombuffer(raw,dtype='<f4'))));gain=min(4,20*math.log10(.9/peak));dest=out/'voice-plus-gain.wav'
  if gain<=0:raise RuntimeError('No peak headroom for lossless linear gain')
  subprocess.run(['ffmpeg','-v','error','-y','-i',str(source),'-af',f'volume={gain}dB','-c:a','pcm_s16le',str(dest)],check=True)
  tok=cb.api('POST','/storage/upload-tokens',{'filename':key+'-original-voice-gain.wav','content_type':'audio/wav','content_length':dest.stat().st_size,'purpose':'material'},tries=1)
  request=urllib.request.Request(tok['upload_url'],data=dest.read_bytes(),method='PUT',headers=dict(tok.get('headers') or {},**{'Content-Type':'audio/wav'}));urllib.request.urlopen(request,timeout=120).read();save(asset,{'object_key':tok['object_key'],'gain_db':gain,'source_peak':peak,'source_sha256':budget['source_sha256'],'TTS':0});print(key,'original voice gain uploaded',round(gain,2),'dB');return
 if a.cmd=='patch':
  plan=load(a.patch_plan);entry=plan['videos'][key]
  if not plan.get('authorization'):raise RuntimeError('Missing user revision authorization')
  draft=copy.deepcopy(cut['draft'])
  if entry.get('expected_prepared_hash'):
   stored=load(out/'draft.json');check=load(out/'preflight.json')
   if digest(stored)!=entry['expected_prepared_hash'] or check['draft_hash']!=digest(stored) or check['issues']:raise RuntimeError('Prepared demo patch binding changed')
   draft=stored
  save(out/('patch-before-'+digest(draft)[:12]+'.json'),cut)
  for x in draft['clips']:
   if x['trackId']=='overlay':
    x['props']['text']=caption_text(x['props']['text'],cfg)
    for rule in (cfg.get('caption_highlights') or {}).get('rules',[]):
     if any(term in x['props']['text'] for term in rule['terms']):x['props']['text_color']=rule['color'];break
   if x['trackId']=='voiceover':
    x['props']['volume']=entry['voice_volume']
    if entry.get('original_voice_gain'):
     asset=load(out/'gain-upload.json');x['props']['src']=cb.api('POST','/storage/download-tokens',{'object_key':asset['object_key']})['download_url']
   if x['id'] in entry.get('source_starts',{}):
    change=entry['source_starts'][x['id']]
    if urlparse(x['props']['src']).path!=change['source_path']:raise RuntimeError('Changed source identity')
    if change.get('replacement_src'):
     x['props']['src']=change['replacement_src'];x['props']['alt']=change['replacement_description']
    x['props']['startFrom']=change['startFrom']
    if x['props']['startFrom']+x['durationInFrames']>change['available_frames']:raise RuntimeError('Source overrun')
  if entry.get('effect_instance_transforms'):
   if entry.get('expected_render_job')!=v.get('render_job'):raise RuntimeError('Effect repair current render changed')
   from task_caption_repair import fit_native_effect_instances
   draft=fit_native_effect_instances(draft,entry['effect_instance_transforms'])
  if entry.get('add_configured_cta'):
   if entry.get('expected_render_job')!=v.get('render_job'):raise RuntimeError('CTA current render changed')
   from task_bulk import random_title_templates,title_template_instance
   fx=script['segments'][-1]['effect'];template=random.Random(key+'-closing').choice(load(r/'task-bulk/effects.json'));code,params=title_template_instance(template,fx['params'],cfg)
   main=[c for c in draft['clips'] if c['trackId']=='main' and c['id'].split('-')[0]=='8'];start=min(c['from'] for c in main);end=max(c['from']+c['durationInFrames'] for c in main)
   if any(c['id']=='8-x0' for c in draft['clips']):raise RuntimeError('Closing title already present')
   draft['clips'].append({'id':'8-x0','trackId':'effect','from':start,'durationInFrames':min(66,end-start),'component':'RemotionClip','props':{'code':code,'params':params,'x':0,'y':0,'scale':1}})
   from title_audio import from_inventory
   draft=from_inventory(draft,r,key)
  if entry.get('use_task_title_sound_palette'):
   if not cfg.get('task_bulk_title_sound_palette'):raise RuntimeError('No task-authorized title palette')
   draft,receipt=apply_reviewed_title_palette(draft,load(r/'clipo/task-inventory/sfx.json'),cfg['task_bulk_title_sound_palette'],key);save(out/'task-title-sounds.json',receipt)
  from qc import cut_checks
  issues=cut_checks(b,draft,load(out/'voice-intent.json')['voice']['voice_type']);save(out/'draft.json',draft);save(out/'preflight.json',{'issues':issues,'draft_hash':digest(draft),'patch_plan':plan})
  if issues:raise RuntimeError('Patch gate: '+str(issues))
  print(key,'prepared volume/source-window patch; voice, speed, copy and all timing preserved');return
 if a.cmd=='prepare':
  b=copy.deepcopy(b)
  for sg in b['segments']:
   hints=(cfg.get('demo_caption_chunks',{}).get(b['brief_id'],{})).get(sg['id'])
   if hints:sg['caption_chunks']=hints
  tts=load(out/'tts.json')
  if (out/'gain-upload.json').exists():tts['audio_url']=cb.api('POST','/storage/download-tokens',{'object_key':load(out/'gain-upload.json')['object_key']})['download_url']
  library=cb.list_segments(cfg['products'][b['product_key']]['clipo_product_id']);draft,evidence=build(b,cut,tts,script,library,cfg,key,allocation=(cfg.get('demo_source_allocations') or {}).get(key))
  # Native assembly can omit an effect node; materialize every configured product/texture title.
  existing={x['id'].split('-')[0] for x in draft['clips'] if x['trackId']=='effect'}
  for x in draft['clips']:
   if x['trackId']=='effect':
    parent=next((s for s in script['segments'] if s['id']==x['id'].split('-')[0]),None)
    if parent and parent.get('effect'):x['props']['params']=copy.deepcopy(parent['effect'].get('params',{}))
  for i,sg in enumerate(script['segments']):
   if not sg.get('effect') or sg['id'] in existing:continue
   fx=sg['effect'];template=effect_template(fx['template_id'],r);validate_code(template['code']);start,end=evidence['segment_frames'][i:i+2];draft['clips'].append({'id':sg['id']+'-x0','trackId':'effect','from':start,'durationInFrames':min(end-start,66),'component':'RemotionClip','props':{'code':template['code'],'params':fx.get('params',{}),'x':0,'y':0,'scale':1}})
  layout=(cfg.get('demo_effect_layouts') or {}).get(key)
  if layout:
   from task_caption_repair import fit_native_effect_instances
   transforms={c['id']:{**layout,'source_code_sha256':hashlib.sha256(c['props']['code'].encode()).hexdigest(),'allow_composition_adapter':True} for c in draft['clips'] if c.get('trackId')=='effect' and c.get('component')=='RemotionClip'}
   draft=fit_native_effect_instances(draft,transforms);save(out/'effect-layout.json',transforms)
  from quality_contract import contract
  if contract(cfg).get('require_title_entry_sound'):
   from title_audio import from_inventory
   draft=from_inventory(draft,r,key)
  if cfg.get('task_bulk_title_sound_palette'):
   draft,receipt=apply_reviewed_title_palette(draft,load(r/'clipo/task-inventory/sfx.json'),cfg['task_bulk_title_sound_palette'],key);save(out/'task-title-sounds.json',receipt)
  from caption_segmentation import enabled as caption_enabled,preflight_existing,terms_for
  product=cfg['products'][b['product_key']]
  from subtitle_modes import live_policy_for_product,apply_draft
  modes=live_policy_for_product(product.get('clipo_product_id'),cb.api)
  if modes:
   draft,assignment=apply_draft(draft,modes,b,key)
   save(out/'subtitle-modes-preflight.json',assignment)
  from bgm_policy import preflight as bgm_preflight,override,live_pool,rule_for
  if override(b):
   bank,categories=live_pool(rule_for(product.get('clipo_product_id')),cb.api,b)
   chosen=random.Random(key+'-customer-music').choice(bank)
   for clip in draft['clips']:
    if clip.get('trackId')=='audio':clip['props'].update(src=chosen['url'],startFrom=0,loop=True)
   save(out/'customer-music-choice.json',{'id':chosen['id'],'name':chosen['name'],'categories':chosen.get('categories'),'user_note':b['bgm_override']['user_note']})
  report=bgm_preflight(draft,product.get('clipo_product_id'),cb.api,b)
  if report:save(out/'bgm-preflight.json',report)
  if caption_enabled(product.get('clipo_product_id')):
   try:
    caption_report=preflight_existing(draft,terms_for(product.get('clipo_product_id'),product,b,cfg),cb.fetch_file)
   except RuntimeError as exc:
    if str(exc)!='主字幕现有字体缺字，需先修订字体':raise
    from font_rotation import live_candidates,choose,apply_draft as apply_font,assignment
    preferred=script['config']['subtitle_style'].get('font_ids') or []
    candidates,checked=live_candidates(cb.api,cb.fetch_file,''.join(s['text'] for s in b['segments']),preferred)
    font=choose(candidates,b,key);draft=apply_font(draft,font)
    save(out/'font-coverage-repair.json',assignment(font,checked))
    caption_report=preflight_existing(draft,terms_for(product.get('clipo_product_id'),product,b,cfg),cb.fetch_file)
   save(out/'caption-preflight.json',caption_report)
  from production_diversity import enabled as diversity_enabled,prepare as prepare_diversity
  if diversity_enabled(product.get('clipo_product_id')):save(out/'diversity-preflight.json',prepare_diversity(draft,b,v,key,st))
  save(out/'draft.json',draft);save(out/'timing-and-sources.json',evidence)
  from qc import cut_checks
  issues=cut_checks(b,draft,load(out/'voice-intent.json')['voice']['voice_type']);save(out/'preflight.json',{'issues':issues,'draft_hash':digest(draft)})
  if issues:raise RuntimeError('Pre-render gate: '+str(issues))
  print(key,'prepared native demo',draft['composition']['durationInFrames']/draft['composition']['fps'],'seconds');return
 draft=load(out/'draft.json');check=load(out/'preflight.json')
 if check['issues'] or check['draft_hash']!=digest(draft):raise RuntimeError('Prepared draft changed or failed')
 if a.dry_run:save(out/'render-budget.json',{'hash':digest(draft),'at':time.time(),'count':1});print('DRY-RUN',key,'1 same-cut cloud render');return
 prior=load(out/'render-budget.json')
 if prior['hash']!=digest(draft) or time.time()-prior['at']>3600:raise RuntimeError('Missing render dry-run')
 receipt=out/('render-'+digest(draft)[:16]+'.json')
 if receipt.exists():job=load(receipt)
 else:
  save(out/'before-write.json',cut);cb.api('PUT','/video-cuts/'+v['cut_id'],{'script_id':cut['script_id'],'draft':draft},tries=1);back=cb.api('GET','/video-cuts/'+v['cut_id']);cb.check_readback(draft,back['draft'],False);save(out/'after-write.json',back);job=cb.api('POST','/render-jobs',{'spec':back['draft'],'cut_id':v['cut_id'],'options':{'codec':'h264','quality':'high','scale':1},'idempotency_key':'demo-whole-'+v['cut_id']+'-'+digest(draft)[:12]},tries=1);save(receipt,job)
 save(out/'render.json',job)
 if v.get('customer_rework_required'):
  from demo_authorization import permits_preview
  if not permits_preview(b) or not b.get('demo_rework_instruction'):raise RuntimeError('Explicit new demo revision instruction required')
  v.setdefault('customer_rework_history',[]).append({'reason':v.pop('customer_rework_required'),'resumed_by':b['demo_rework_instruction'],'new_render_job':job['job_id']})
 v.update(render_job=job['job_id'],stage='rendering',duration_s=draft['composition']['durationInFrames']/draft['composition']['fps'],voice=load(out/'voice-intent.json')['voice']['voice_type'],texts=[s['text'] for s in b['segments']],voice_cmd=False,qc_issues=[],copy_issues=[],ai_review=None,ai_reason=None)
 for f in ['error','last_error','object_key','bad_voice','watermark_missing']:v.pop(f,None)
 st.save();print(key,'rendering',job['job_id'])
if __name__=='__main__':main()
