#!/usr/bin/env python3
"""Rendered-video black/silence/peak checks and per-shot visual review evidence; no fake visual pass."""
import argparse,hashlib,json,math,re,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import load_config
from quality_contract import contract,upper_titles

def inspect(video,draft,out,rules):
 out=Path(out);out.mkdir(parents=True,exist_ok=True);video=Path(video);frames=[]
 p=subprocess.run(['ffmpeg','-hide_banner','-i',str(video),'-vf','crop=iw*.78:ih*.86:iw*.11:ih*.05,blackdetect=d=0:pix_th=0.1:pic_th=0.98','-af','astats=metadata=1:reset=0','-f','null','-'],capture_output=True,text=True,check=True)
 black=[{'start':float(a),'end':float(b),'duration':float(c)} for a,b,c in re.findall(r'black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)',p.stderr) if float(c)>=(0 if rules.get('reject_single_frame_black',True) else rules.get('max_black_interval_seconds',.035))]
 peaks=re.findall(r'Peak level dB: ([-\d.inf]+)',p.stderr);peak=max((float(x) for x in peaks),default=-math.inf);fps=draft['composition'].get('fps',30)
 # Every source window gets a beginning/middle/end view for empty tails, shake and overlays.
 for i,clip in enumerate(sorted([x for x in draft['clips'] if x.get('trackId')=='main'],key=lambda x:x['from'])):
  for j,fraction in enumerate([.12,.5,.88]):
   t=(clip['from']+clip['durationInFrames']*fraction)/fps;dest=out/f'shot-{i:02d}-{j}.jpg';subprocess.run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=180:-2',str(dest)],check=True);frames.append({'clip':clip['id'],'time':t,'file':str(dest)})
 upper_frames=[]
 for i,clip in enumerate(upper_titles(draft)):
  for j,fraction in enumerate([.25,.5,.75]):
   t=(clip['from']+clip['durationInFrames']*fraction)/fps;dest=out/f'upper-{i:02d}-{j}.jpg';subprocess.run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=360:-2',str(dest)],check=True);upper_frames.append({'clip':clip['id'],'text':clip['props']['params']['text'],'time':t,'file':str(dest)})
 # Every main cue is sampled independently; shot midpoints can miss short cues.
 from caption_segmentation import captions,draft_issues,terms_for
 caption_frames=[]
 for i,clip in enumerate(captions(draft)):
  for j,frame in enumerate(sorted({clip['from'],clip['from']+(clip['durationInFrames']-1)//2,clip['from']+clip['durationInFrames']-1})):
   t=frame/fps;dest=out/f'caption-{i:03d}-{j}.jpg';subprocess.run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',str(video),'-frames:v','1','-vf','scale=540:-2',str(dest)],check=True);caption_frames.append({'clip':clip['id'],'text':clip['props']['text'],'frame':frame,'time':t,'file':str(dest)})
 caption_errors=draft_issues(draft,terms_for()) if captions(draft) else []
 evidence={'video':str(video.resolve()),'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'draft_hash':hashlib.sha256(json.dumps(draft,sort_keys=True).encode()).hexdigest(),'black_intervals':black,'peak_dbfs':peak if math.isfinite(peak) else None,'technical_pass':not black and not caption_errors and math.isfinite(peak) and -60<peak<=0,'visual_review':'pending','caption_structure_errors':caption_errors,'caption_frames':caption_frames,'caption_sample_count':len(caption_frames),'visual_review_required':['单片不反复回用相同/近似镜头，实看视觉分组；同brief开头、正文用料、结尾、包装分别至少4种且均衡，整片序列不照搬，不能只换开头或文件ID','逐屏主字幕：产品名/完整词组不断开、没有1～2字孤屏、同一时刻仅一条一行，含原片烧录字幕和自动折行；逐屏样张外仍核完整播放及切点','空镜拖长/产品出画','未出液/未出雾准备帧','抖动/黑屏','主字幕和每处花字单行/不挡脸头发产品','音画词级同步','逐句实际产品/动作/质地/阶段/结果对应及相邻动作顺序','包装与品牌适配','主字幕黄色高亮仅用于允许底样式，彩色款保持原配色，重点合理且无可见标记','按该条mixed或uniform路线核对实际样式，换款不跨半句；批次比例按实际成片数核对','主字幕片内一种字体、字形完整且无回退；整组核对实际字体家族及文件轮换','花字实际来源为当前指定文件夹，单片每样式一次、普通优先3～4处或具体例外；同brief轮换组合','每处花字进场/停留/退场完整检查大小位置、单行和裁切，避让人物产品字幕及CTA箭头','逐处及整片混音实听：每片至少一处音效，轻柔低于口播，不大声/刺耳/突兀/跳响，不盖字；无口播段也不突然放大，整组核对事件/声音及CTA变化','仅装饰画面特效：当前资源、真实节点、全程不遮挡/裁切、同brief搭配；CTA/合规功能贴图另按原规则，零装饰不直接判错'],'frames':frames,'upper_title_frames':upper_frames,'upper_title_sample_count':len(upper_frames)}
 (out/'media-qc.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2));return evidence

def main():
 from quality_contract import cut_facts
 import clipo_batch as cb
 p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--video');p.add_argument('--draft');p.add_argument('--out');p.add_argument('--run');p.add_argument('--key');p.add_argument('--all',action='store_true');p.add_argument('--reviewer');p.add_argument('--review-note');a=p.parse_args();cfg=load_config(a.config);rules=contract(cfg)
 if a.run and a.all:
  from concurrent.futures import ThreadPoolExecutor
  cb.CFG=cfg;cb.BASE=cfg['clipo']['base_url'].rstrip('/')+'/api/v1';st=cb.State(a.run);keys=[k for k,v in sorted(st.videos.items()) if v.get('stage')=='done' and v.get('object_key')]
  def one(key):
   r=subprocess.run([sys.executable,'-I',str(Path(__file__).resolve()),'--config',a.config,'--run',a.run,'--key',key],capture_output=True,text=True)
   print(r.stdout.strip() or key+' '+r.stderr[-350:],flush=True);return {'video':key,'technical_exit':r.returncode,'visual_review':'pending'}
  with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(one,keys))
  out=Path(a.run)/'qc';out.mkdir(exist_ok=True);(out/'batch-technical-qc.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));return int(any(x['technical_exit'] for x in results))
 if a.run and a.key:
  cb.CFG=cfg;cb.BASE=cfg['clipo']['base_url'].rstrip('/')+'/api/v1';st=cb.State(a.run);v=st.videos[a.key];out=Path(a.run)/'qc'/a.key;out.mkdir(parents=True,exist_ok=True)
  if a.review_note:
   e=v.get('media_qc') or {}
   if not a.reviewer or not e.get('technical_pass') or e.get('render_job')!=v.get('render_job') or e.get('output_object_key')!=v.get('object_key'):raise RuntimeError('不能确认未检查或已换版本的视频')
   e.update(visual_pass=True,reviewer=a.reviewer,review_note=a.review_note);v['media_qc']=e;st.save();print(a.key,'visual review recorded for exact render');return 0
  job=cb.api('GET',f"/render-jobs/{v['render_job']}")
  if job.get('status')!='success' or job.get('object_key')!=v.get('object_key'):raise RuntimeError('当前成片输出未就绪/不匹配')
  video=out/'current.mp4';cb.fetch_file(job['download_url'],video);cut=cb.api('GET',f"/video-cuts/{v['cut_id']}");r=inspect(video,cut['draft'],out,rules);r.update(render_job=v['render_job'],output_object_key=v.get('object_key'));(out/'media-qc.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));v['media_qc']={k:r[k] for k in ['technical_pass','render_job','output_object_key','sha256','draft_hash','upper_title_sample_count','caption_sample_count']};v['quality_facts']=cut_facts(cut['draft']);st.save();print(a.key,'technical PASS' if r['technical_pass'] else 'technical BLOCK',str(out/'media-qc.json'),'visual review pending');return 0 if r['technical_pass'] else 1
 if not (a.video and a.draft and a.out):p.error('使用 --run --key，或同时指定 --video --draft --out')
 d=json.loads(Path(a.draft).read_text());d=d.get('draft',d);r=inspect(a.video,d,a.out,rules);print(json.dumps({k:v for k,v in r.items() if k!='frames'},ensure_ascii=False));return 0 if r['technical_pass'] else 1
if __name__=='__main__':sys.exit(main())
