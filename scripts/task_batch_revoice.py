#!/usr/bin/env python3
"""Explicit whole-batch same-cut copy/voice revision; preserves AI, packaging and old receipts.
INPUT: exact user instruction, current render bindings, punctuated full-copy rows and actual voices.
OUTPUT: bounded whole TTS, real word-timed captions, original-speed footage, same-cut renders.
No approval/QC passes, new cuts, new AI or uncertain paid retries. See references/rework.md.
"""
import argparse,copy,concurrent.futures,fcntl,hashlib,json,math,re,subprocess,sys,time,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb,task_demo as td
from common import load_config
from footage_qc import stable_media
from urllib.parse import urlparse

def punctuated_text(texts):
 if not texts or any(not isinstance(t,str) or not re.search(r'[。！？!?]$',t.strip()) for t in texts):
  raise RuntimeError('Every narration sentence must retain a terminal pause mark; subtitle omission is separate')
 return ''.join(t.strip() for t in texts)

def validate_plan(p,root):
 auth=p.get('authorization') or {}
 if auth.get('by')!='用户' or not auth.get('instruction') or Path(p['run']).resolve()!=Path(root).resolve():raise RuntimeError('Task-specific user revision required')
 keys=[x['key'] for x in p['items']];bid=p['brief_id'];expected={bid+f'-V{i:02d}' for i in range(1,p['quantity']+1)}
 if p['quantity']!=len(keys) or set(keys)!=expected or len(set(keys))!=len(keys):raise RuntimeError('Exact existing full-batch scope required')
 if p.get('whole_tts')!=len(keys) or p.get('new_videos')!=0 or p.get('new_ai')!=0:raise RuntimeError('Only one whole TTS per existing cut is authorized')
 seen=set()
 for row in p['items']:
  if len(row['texts'])!=len(row['caption_chunks']):raise RuntimeError('Semantic role/chunk count mismatch')
  spoken=punctuated_text(row['texts']);fingerprint=td.norm(spoken)
  if fingerprint in seen:raise RuntimeError('Duplicate full copy')
  seen.add(fingerprint)
  for text,chunks in zip(row['texts'],row['caption_chunks']):
   if td.norm(text)!=td.norm(''.join(chunks)) or any(not 3<=len(td.norm(c))<=12 or re.search(r'[，。！？；：,.!?;:]$',c) for c in chunks):raise RuntimeError('Whole semantic caption chunks of3..12 characters required, no end punctuation')
  v=row['voice'];speed=v.get('speed_ratio')
  if speed!=p['speech_rate'] or not .8<=speed<=1.5:raise RuntimeError('Uniform explicit whole-voice speed required')
  if not all(row.get(k) for k in ['cut_id','expected_render_job','expected_output_object_key']):raise RuntimeError('Missing current output identity')
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',p['revision']):raise RuntimeError('Invalid revision')
 return keys

def upload_voice(tts,work):
 receipt=work/'voice-upload.json'
 if not receipt.exists():
  src=work/'voice.mp3';wav=work/'voice-normalized.wav'
  if not src.exists():cb.fetch_file(tts['audio_url'],src)
  import numpy as np
  pcm=np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-i',str(src),'-ac','1','-f','f32le','-']),dtype='<f4');peak=float(np.max(np.abs(pcm)));gain=min(6,20*math.log10(.88/max(.001,peak)))
  subprocess.run(['ffmpeg','-v','error','-y','-i',str(src),'-af',f'volume={gain}dB','-c:a','pcm_s16le',str(wav)],check=True)
  tok=cb.api('POST','/storage/upload-tokens',{'filename':work.parent.name+'-whole-revoice.wav','content_type':'audio/wav','content_length':wav.stat().st_size,'purpose':'material'},tries=1)
  request=urllib.request.Request(tok['upload_url'],data=wav.read_bytes(),method='PUT',headers=dict(tok.get('headers') or {},**{'Content-Type':'audio/wav'}));urllib.request.urlopen(request,timeout=120).read();td.save(receipt,{'object_key':tok['object_key'],'gain_db':gain,'source_peak':peak})
 result=copy.deepcopy(tts);result['audio_url']=cb.api('POST','/storage/download-tokens',{'object_key':td.load(receipt)['object_key']})['download_url'];return result

def choose_sources(rows,cut,tts,script,library,cfg,groups,hook):
 fps=cut['draft']['composition']['fps'];_,bounds,_=td.timing(tts,rows,fps)
 if hook:bounds[1]=max(bounds[1],min(hook['durationInFrames'],bounds[2]-hook.get('minimum_bridge_frames',30)))
 byid={m['id']:m for m in library};bypath={urlparse(m['object_url']).path:m for m in library};used=set();parents=set();seen_groups=set();allocation={}
 for i,row in enumerate(rows):
  old=sorted([c for c in cut['draft']['clips'] if c['trackId']=='main' and c['id'].split('-')[0]==row['id']],key=lambda c:c['from']);preferred=[bypath[urlparse(c['props']['src']).path]['id'] for c in old];pool=next(x for x in script['segments'] if x['id']==row['id'])['visual']['props']['segment_ids'];ai=all(t.startswith('AI-') for t in row['visual_tags']);candidates=list(dict.fromkeys(preferred+(list(pool) if not ai else [])))
  if hook and i==0:candidates=[hook['segment_id']]
  length=bounds[i+1]-bounds[i];found=None
  for count in range(1,min(5,len(candidates))+1):
   local=set(used);localparents=set(parents);localgroups=set(seen_groups);trial=[]
   for j in range(count):
    frames=length//count+(j<length%count);pick=None
    for sid in candidates:
     m=byid[sid];path=urlparse(m['object_url']).path;parent=m.get('material_id') or sid;group=groups.get(path);win=cfg.get('source_highlight_windows',{}).get(path.rsplit('/',1)[-1],{});start=math.ceil(win.get('start_seconds',0)*fps);end=min(math.floor((m['end_ms']-m['begin_ms'])*fps/1000),math.floor(win.get('end_seconds',10000)*fps))
     if path in local or parent in localparents or group and group in localgroups or end-start<frames+4:continue
     pick=sid;local.add(path);localparents.add(parent)
     if group:localgroups.add(group)
     break
    if pick is None:break
    trial.append(pick)
   else:found=(trial,local,localparents,localgroups);break
  if found is None:raise RuntimeError('Actual whole voice needs more original-speed footage '+row['id']+'/'+str(length))
  allocation[row['id']],used,parents,seen_groups=found
 return allocation

def prepare_row(row,p,b,script,library,cfg,out,groups):
 work=out/row['key'];work.mkdir(parents=True,exist_ok=True);done=work/'prepared.json'
 if done.exists():return td.load(done)
 cut=cb.api('GET','/video-cuts/'+row['cut_id'])
 if cut.get('output_object_key')!=row['expected_output_object_key'] or cut['script_id']!=p['script_id']:raise RuntimeError('Current owned output changed '+row['key'])
 td.save(work/'before.json',cut);body={'text':punctuated_text(row['texts']),'voice':row['voice'],'force':False};intent=work/'tts-intent.json';receipt=work/'tts.json'
 if receipt.exists():
  if td.load(intent)!=body:raise RuntimeError('Cached whole voice input changed')
  tts=td.load(receipt)
 else:
  if intent.exists():raise RuntimeError('Uncertain paid TTS request: do not repeat '+row['key'])
  td.save(intent,body);tts=cb.api('POST','/tts',body,tries=1);td.save(receipt,tts)
 if td.norm(tts['synthesized_text']).casefold()!=td.norm(body['text']).casefold():raise RuntimeError('Actual synthesized copy mismatch')
 tts=upload_voice(tts,work);local=copy.deepcopy(cfg);local.setdefault('demo_original_openings',{}).pop(row['key'],None);local.setdefault('continuous_demo_hooks',{})[row['key']]=row['hook'];local['caption_end_punctuation']='omit';local['source_highlight_windows'].update(p.get('source_windows',{}))
 newbrief=copy.deepcopy(b)
 for s,text,chunks in zip(newbrief['segments'],row['texts'],row['caption_chunks']):s['text']=text;s['caption_chunks']=chunks
 allocation=choose_sources(newbrief['segments'],cut,tts,script,library,local,groups,row['hook'])
 td.cb=cb;draft,evidence=td.build(newbrief,cut,tts,script,library,local,row['key'],allocation=allocation,authorization_brief=b)
 # Preserve the old native per-source composition, random title designs, caption family and CTA arrow.
 oldframes={urlparse(c['props']['src']).path:{k:c['props'].get(k,0 if k!='scale' else 1) for k in ['x','y','scale']} for c in cut['draft']['clips'] if c['trackId']=='main'}
 for c in draft['clips']:
  if c['trackId']=='main' and urlparse(c['props']['src']).path in oldframes:c['props'].update(oldframes[urlparse(c['props']['src']).path])
 from task_caption_repair import reflow
 draft=reflow(draft,tts,row['texts'],local,chunks=[c for cs in row['caption_chunks'] for c in cs])
 from sound_events import apply_plan
 from task_bulk import title_sound_plan
 catalog=td.load(Path(p['run'])/'clipo/task-inventory/sfx.json');events=title_sound_plan(draft,catalog,cfg['task_bulk_title_sound_palette'],row['key']);draft,notes=apply_plan(draft,events,catalog)
 voices=[c for c in draft['clips'] if c['trackId']=='voiceover'];assert len(voices)==1 and voices[0]['from']==0 and voices[0]['props']['playbackRate']==1
 cues=sorted([c for c in draft['clips'] if c['trackId']=='overlay'],key=lambda c:c['from'])
 if any(a['from']+a['durationInFrames']>z['from'] for a,z in zip(cues,cues[1:])):raise RuntimeError('Caption overlaps')
 if any(c['durationInFrames']<7 for c in cues):raise RuntimeError('Caption is too brief; fix wording/chunks, never speed-stretch audio')
 from caption_segmentation import preflight_existing,terms_for
 width=preflight_existing(draft,terms_for(script['product_id'],cfg['products'][b['product_key']],newbrief,local),cb.fetch_file)
 td.save(work/'caption-preflight.json',width)
 result={'draft':draft,'evidence':evidence,'allocation':allocation,'voice':row['voice'],'sound_effect_plan':events,'sound_event_notes':notes,'tts_path':str(receipt),'caption_chunks':row['caption_chunks'],'quality_claim':'current copy/timing/technical preparation only; no subjective listening or customer approval claimed'};td.save(done,result);print('PREPARED',row['key'],'whole voice, complete sentences, original-speed footage',flush=True);return result

def native_draft(draft):
 result=copy.deepcopy(draft)
 for clip in result.get('clips',[]):
  if clip.get('component')=='SubtitleV2Clip':clip['props'].pop('top',None)
 return result

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--config',required=True);ap.add_argument('--run',required=True);ap.add_argument('--plan',required=True);ap.add_argument('--dry-run',action='store_true');a=ap.parse_args();root=Path(a.run).resolve();p=td.load(a.plan);keys=validate_plan(p,root);cfg=load_config(a.config);cb.CFG=cfg;cb.BASE=cfg['clipo']['base_url'].rstrip('/')+'/api/v1';st=cb.State(root);b=next(x for x in cb.load_briefs(root) if x['brief_id']==p['brief_id']);out=root/'batch-revoice'/p['revision'];out.mkdir(parents=True,exist_ok=True)
 with (out/'lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  fixed={'plan':p,'new_videos':0,'new_ai':0,'whole_tts':len(keys),'same_cut_renders':len(keys),'speech_rate':p['speech_rate']};budget=out/'budget.json'
  for row in p['items']:
   v=st.videos[row['key']];applied=out/row['key']/'applied.json'
   if v.get('brief_id')!=p['brief_id'] or v.get('cut_id')!=row['cut_id']:raise RuntimeError('Owned-cut scope mismatch')
   if not applied.exists() and (v.get('render_job')!=row['expected_render_job'] or v.get('object_key')!=row['expected_output_object_key']):raise RuntimeError('Current render binding changed')
  if a.dry_run:
   td.save(budget,{**fixed,'at':time.time()});print('DRY-RUN',len(keys),'whole TTS,',len(keys),'same-cut renders,0 new videos,0 AI; no new approval or QC pass',flush=True);return
  from sync_skill import assert_local
  assert_local(Path(__file__).resolve().parent.parent)
  authorized=td.load(budget)
  if time.time()-authorized['at']>3600 or any(authorized[k]!=v for k,v in fixed.items()):raise RuntimeError('Exact recent speech budget required')
  script=td.load(root/'task-bulk'/(p['brief_id']+'-script.json'));library=cb.list_segments(script['product_id']);td.save(out/'library.json',library);proof=out/'library.json';sha=hashlib.sha256(proof.read_bytes()).hexdigest()
  for row in p['items']:row['hook'].update(evidence_path=str(proof),evidence_sha256=sha)
  groups=td.load(b['diversity_review']['path'])['source_groups']
  # Disjoint per-cut intents/receipts; no State writes occur in these workers.
  pending=[x for x in p['items'] if not (out/x['key']/'applied.json').exists()]
  with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
   futures={pool.submit(prepare_row,row,p,b,script,library,cfg,out,groups):row for row in pending}
   errors=[]
   for future in concurrent.futures.as_completed(futures):
    try:future.result()
    except Exception as exc:errors.append(futures[future]['key']+': '+str(exc))
  if errors:raise RuntimeError('Preparation incomplete; cached TTS retained, no automatic repeat: '+str(errors))
  from quality_contract import cut_facts
  for row in p['items']:
   work=out/row['key'];receipt=work/'applied.json'
   if receipt.exists():
    if st.videos[row['key']].get('render_job')!=td.load(receipt)['job']['job_id']:raise RuntimeError('Prior applied render no longer current')
    continue
   result=td.load(work/'prepared.json');draft=native_draft(result['draft']);signature=td.digest(stable_media(draft));current=cb.api('GET','/video-cuts/'+row['cut_id'])
   if (work/'write-intent.json').exists():
    if stable_media(current['draft'])!=stable_media(draft):raise RuntimeError('Uncertain prior PUT; inspect before retry')
   else:
    if current.get('output_object_key')!=row['expected_output_object_key']:raise RuntimeError('Cut changed before revision')
    td.save(work/'write-intent.json',{'hash':signature});cb.api('PUT','/video-cuts/'+row['cut_id'],{'script_id':p['script_id'],'draft':draft},tries=1);current=cb.api('GET','/video-cuts/'+row['cut_id'])
   td.save(work/'after.json',current)
   if stable_media(current['draft'])!=stable_media(draft):raise RuntimeError('Native readback changed content')
   if (work/'render-intent.json').exists():raise RuntimeError('Uncertain prior render request; do not repeat')
   body={'spec':current['draft'],'cut_id':row['cut_id'],'options':{'codec':'h264','quality':'high','scale':1},'idempotency_key':'whole-batch-revoice-'+row['cut_id']+'-'+signature[:16]};td.save(work/'render-intent.json',body);job=cb.api('POST','/render-jobs',body,tries=1);td.save(receipt,{'job':job,'authorization':p['authorization'],'plan_row':row})
   v=st.videos[row['key']];old=copy.deepcopy(v);td.save(work/'state-before.json',old);v.setdefault('revision_history',[]).append({'old_render':row['expected_render_job'],'reason':p['authorization']['instruction'],'backup':str(work/'state-before.json')});v.update(texts=row['texts'],voice=row['voice']['voice_type'],voice_synthesis_parameters=row['voice'],render_job=job['job_id'],stage='rendering',ai_review=None,ai_reason=None,copy_issues=[],qc_issues=[],voice_cmd=False,duration_s=draft['composition']['durationInFrames']/draft['composition']['fps'],quality_facts=cut_facts(draft),sound_effect_plan=result['sound_effect_plan'],sound_event_notes=result['sound_event_notes'],task_bulk_prepared_path=str(work/'prepared.json'),whole_copy_revision={'authorization':p['authorization'],'tts_path':result['tts_path'],'punctuated_whole_copy':punctuated_text(row['texts'])})
   for k in ['object_key','last_error','error','media_qc','visual_review','review_waived','delegated_review_resolution','customer_rework_required']:v.pop(k,None)
   st.data['briefs'][p['brief_id']].pop('customer_rework_hold',None);st.save();print('RENDERING',row['key'],job['job_id'],flush=True)
  td.save(out/'submitted.json',{'authorization':p['authorization'],'keys':keys,'whole_tts':len(keys),'same_cut_renders':len(keys),'new_videos':0,'new_ai':0});print('SUBMITTED existing-cut revoice',len(keys),flush=True)
if __name__=='__main__':main()
