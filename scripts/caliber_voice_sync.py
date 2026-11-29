"""Sync only Caliber voice prompts, never other Qingyang products or existing media."""
import argparse,difflib,json,re,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save,signature
from caliber_voices import PID
ROOT=Path(__file__).resolve().parents[1]
HEADER='### caliber新增音色及长期优先（用户2026-11-30确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')
UNTOUCHED=('6afae3446f30d38e72d8d47b','6adb4eaf5772ef9c43bab367','6affb6e6fcfeaaf9db29b59f')

def snapshot(out):
    save(out/'before.json',cb.api('GET','/products/'+PID+'/prompts',tries=1));voices=[]
    for pid in UNTOUCHED:save(out/'other-qingyang-before'/(pid+'.json'),cb.api('GET','/products/'+pid+'/prompts',tries=1))
    for name in ['直率英子 2.0','译制片男 2.0']:
        result=cb.api('POST','/tts/speaker/search',dict(query=name,limit=50,include_disabled=False,platform=None),tries=1);save(out/(name+'.json'),result)
        found=[r for r in result['items'] if r['speaker']['name']==name and not r['disabled']]
        if len(found)!=1:raise RuntimeError('当前启用音色未唯一命中：'+name)
        row=found[0];v=row['speaker'];voices.append(dict(id=row['id'],platform=row['platform'],voice_type=v['voice_type'],config=dict(resource_id=v['resource_id'],speed_ratio=1.2)))
    save(out/'policy-proposed.json',dict(product_id=PID,scope='Only Qingyang caliber / official flagship / oil-control-volume 2X',preferred_voices=voices,speed=1.2,expires=None,retain_original_as_fallback=True,other_skus_unchanged=True))
    print('Read Caliber full5 prompts and verified two live voices;0 writes',flush=True)

def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    text=text.replace('全局 TTS 朗读人列表固定为 6 个中文音色。','原有 TTS 朗读人候选为 6 个中文音色，继续保留为可选项；本次新增两款及优先规则见文末。')
    text=text.replace('语速 1.5，以上 6 个音色统一使用。','原有以上6款维持原语速1.5；新增直率英子2.0、译制片男2.0固定1.2倍速，优先使用规则见文末。')
    block=[HEADER,
      '- 仅适用于清扬caliber＝清扬官方旗舰店＝控油蓬松2X，本次不扩展到Core樱花、Core青少年或Cyber，也不修改其他SKU的男女声要求。',
      '- 长期加入并优先使用【直率英子 2.0】（zh_female_zhishuaiyingzi_uranus_bigtts）和【译制片男 2.0】（zh_male_yizhipiannan_uranus_bigtts），两款均使用seed-tts-2.0、1.2倍速；2.0为音色版本，不是语速。不设置本周结束或其他到期时间，后续用户另行调整前持续保留。',
      '- 原有音色候选保留，不删除或重建共享音色。默认制作先在新增两款中选，跨成片合理轮换，一条口播全篇同一音色；不逐段换声、不因旧脚本索引或1.4/1.5倍默认覆盖这两款的1.2倍速。',
      '- 优先不等于永久排除原候选。两款均不适配具体内容时，制作计划记录实际原因再从原候选选；不能无说明继续全批用旧音色。回退只影响该具体任务，不取消两款长期候选资格。',
      '- 将音色ID和实际语速落实到本条任务的Clipo原生TTS配置或实际整篇合成请求，写回核对；全局/分段配置不能覆盖1.2倍。实际试听仍检查语速、自然度、全篇声音一致和口播响度；候选配置存在不等于已验收成片。',
      '- 此段优先于本SKU旧固定6款名单和所有音色统一1.5倍的泛化默认。其他音色、已审具体旧片、音画、字幕、BGM、花字、贴图和音效保持各自要求，不追溯重配旧片，不额外生成音频或视频。']
    if kind=='video_cut_review':block+=['- 审核记录实际音色及语速依据；新增两款不为1.2倍、段间换声或无原因未采用优先池均须修订。']
    return text.rstrip()+'\n\n'+'\n'.join(block)

def plan(out):
    before=json.loads((out/'before.json').read_text());changes=[dict(type=p['prompt_type'],before=p['prompt'] or '',after=revise(p['prompt'] or '',p['prompt_type'])) for p in before if p['prompt_type'] in TYPES]
    if len(changes)!=3:raise RuntimeError('Expected3 Caliber prompt edits')
    value=dict(product_id=PID,before=before,changes=changes,policy=json.loads((out/'policy-proposed.json').read_text()),authorization='用户纠正只长期加入caliber，不放到其他清扬线、不设本周截止；原要求caliber优先使用两款1.2倍')
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)))
    (out/'proposed.diff').write_text(''.join(''.join(difflib.unified_diff(c['before'].splitlines(True),c['after'].splitlines(True),fromfile=c['type']+':before',tofile=c['type']+':after')) for c in changes))
    print('PLAN only1 Caliber SKU/3 prompts; permanent additions;0 media/TTS',flush=True)

def apply(out):
    value=json.loads((out/'plan.json').read_text());dry=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=dry['hash'] or time.time()-dry['at']>3600:raise RuntimeError('Exact recent voice plan required')
    path='/products/'+PID+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in value['before']};wanted=dict(old,**{c['type']:c['after'] for c in value['changes']});live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
    if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt change')
    for c in value['changes']:
        if live[c['type']]!=c['after']:save(out/'intents'/(c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
    after=cb.api('GET',path,tries=1)
    if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5 prompt readback mismatch')
    for pid in UNTOUCHED:
        current=cb.api('GET','/products/'+pid+'/prompts',tries=1);save(out/'other-qingyang-after'/(pid+'.json'),current)
        before=json.loads((out/'other-qingyang-before'/(pid+'.json')).read_text())
        if {p['prompt_type']:p['prompt'] for p in current}!={p['prompt_type']:p['prompt'] for p in before}:raise RuntimeError('Other Qingyang prompt changed externally:'+pid)
    save(out/'after.json',after);save(ROOT/'config/caliber-voice-policy.json',value['policy']);save(out/'completion.json',dict(products_updated=1,prompt_updates=3,expires=None,other_product_writes=0,old_script_writes=0,voice_resource_writes=0,tts=0,renders=0,github_pushes=0));print('Caliber3 prompts written and full5 verified; other SKU writes0;TTS/renders0',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);a=p.parse_args();cb.BASE=load_config('qingyang')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[a.cmd](a.out)
