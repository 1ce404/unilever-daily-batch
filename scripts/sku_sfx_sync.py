"""Sync authorized event-led SFX rules; no visual FX, media or generation writes."""
import argparse
import difflib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save,signature
from task_configuration import pages

ROOT=Path(__file__).resolve().parents[1]
HEADER='### 按内容事件适量音效与跨片变化（用户2026-11-29确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')

def snapshot(out,catalog):
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51:raise RuntimeError('Expected51 products')
    save(out/'platform-before.json',rows)
    for name,path in [('sound-catalog','/resource/sound-effect/catalog'),('sounds-current','/resource/sound-effect')]:
        save(out/(name+'.json'),pages(path))
    print('Read51 prompt sets and current SFX library;0 platform writes',flush=True)

def revise(text,kind):
    # User now removes celebration-effect exclusions for all SKUs. Strip only
    # these known obsolete clauses; preserve CTA targets, BGM and footage rules.
    replacements={
      '- 禁止彩带、礼花、礼炮的主画面、贴图和相关音效，其他画面不随机加音效。保留正确CTA箭头。':'- 彩带、礼花、礼炮及相关贴图音效与所有SKU按相同适配规则选用；保留正确CTA箭头。',
      '- 禁止彩带、礼花、礼炮的画面、贴图和相关音效；保留CTA分段“戳链接-箭头”指向下方链接，其他画面不随机搜索音效。':'- 彩带、礼花、礼炮及相关贴图音效与所有SKU按相同适配规则选用；保留CTA分段“戳链接-箭头”指向下方链接，按内容事件适量配置音效。',
      '- 不重新引入彩带或相关音效，保持7月BGM、机制与洗后干净头发画面规则。':'- 保持7月BGM、机制与洗后干净头发画面规则。'}
    for old,new in replacements.items():text=text.replace(old,new)
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
      '- 每条新成片至少一处实际可听见且符合内容的独立音效；BGM、口播、源片环境声不能冒充已配置包装音效。全片适量点缀，不机械规定每句、每处花字或每次切镜必配，也不为凑数塞无关声音。',
      '- 以本句语义和可见事件选音效并对齐：部分花字进场可有短提示声；讲泡泡/实际起泡可用合适的泡泡声；产品真实出现可用轻叮/亮相声；CTA箭头出现可有短指向提示；彩带炸开等已允许贴图可配相应炸开声。示例是适配方向，不是要求每片全部照搬，也不是新建“泡泡”“叮叮”等分类。',
      '- 只用平台当前可用音效，现读分类及资源、试听实际内容后选合适候选，不按名字盲抽、不恢复删除资源、不新增重复分类。彩带、礼花、礼炮及相关画面贴图/音效对所有SKU统一按内容和画面适配选用，取消清扬CORE控油樱花、青少年呼吸瓶的原特殊禁用，不按SKU排除这类效果，也不要求每条必配。缺适配声效就换合适事件/候选，不用不匹配声音硬凑。',
      '- 同brief多条成片轮换实际声音及搭配，按各片真实语义事件选择触发位置；不能所有视频在同样事件/位置都用同一套音效，不能只移动几帧或换资源名字冒充变化。CTA可配但不必每条都配；多条都配CTA时不得全部用同一个实际声音。逻辑上同一产品亮相/CTA位置可以沿用，但声音与整片搭配要变化，不为变化错开真实事件。',
      '- 音效与BGM、口播分轨，整体轻、短、柔和，音量明显低于同期口播；不能太大声、刺耳、突兀或突然跳响，不能盖住任何字，也不直接用音效原素材满音量。无口播的段落同样控制与前后整体听感一致，不因没口播就突然放大。按事件时长短促收尾，避免密集连响、无意义循环、同点堆叠及爆音。逐处试听后再完整听整片混音，按各素材真实响度调整，不把同一滑杆值或轨道存在当作音量合格；发现抢声/突兀先降音量或换更柔和的合适声音。',
      '- 本段取代旧“其他画面不配置音效”“CTA音效不配置”及默认不配sound_effects的普遍限制，也取代“每处花字必须配音效”和固定少数类别的通用做法；原位置的旧类别示例不再作为必配名单，按当前资源与事件适配选择。明确具体已审成片仍按原范围保留，不追溯改旧片。本轮不新增/修改画面特效、转场、贴图及其位置、BGM或配音。']
    if kind=='video_script_create':block+=['- 制作计划逐处记录对应事件/画面、音效ID及实际源、起止时段、音量和试听适配依据，落实到Clipo音效层并回读；同brief保存各片实际使用表以核对CTA及整体搭配变化。']
    elif kind=='video_script_rewrite':block+=['- 改写后重新核对音效对应的语义事件与实际时段，不留已经失去对应画面的泡泡/炸开/提示声，不修改已审事实和引导目标。']
    else:block+=['- 审核实际音效至少一处、语义/动作/进场同步、听感适量及口播清晰；同brief按实际声音和事件对照检查，CTA不能整批同声。候选数量、资源名称和轨道存在不等于听感/变化通过；缺批次上下文标记待整组检查。']
    return text.rstrip()+'\n\n'+'\n'.join(block)

def plan(out,catalog=None):
    rows=json.loads((out/'platform-before.json').read_text());changes=[];diff=[]
    for row in rows:
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            before=p['prompt'] or '';after=revise(before,p['prompt_type'])
            changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=before,after=after))
            diff+=difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after')
    if len(changes)!=153:raise RuntimeError('Expected153 edits')
    value=dict(authorization='用户确认每片至少一处、按花字/泡泡/产品/CTA等合理事件适量加音效，跨片不照搬同声同事件',products=rows,changes=changes)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff))
    print('PLAN51 products/153 SFX-only prompt additions; no resource/media writes',flush=True)

def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent authorized SFX plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']}
        changes=[c for c in value['changes'] if c['product_id']==pid];wanted=dict(old,**{c['type']:c['after'] for c in changes})
        live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('SFX rules verified:%d/51'%i,flush=True)
    policy=dict(product_ids=[r['product_id'] for r in value['products']],minimum_actual_sfx=1,event_led=True,require_every_flower_sound=False,cta_optional=True,vary_cta_sounds=True,vary_event_sound_combinations=True,preserve_specific_effect_bans=False,unified_celebration_effect_eligibility=True,scope='Future tasks; celebration effects eligible equally for all SKUs; no old video/resource/transition changes')
    save(ROOT/'config/sound-event-policy.json',policy);save(out/'local-policy.json',policy)
    save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,old_video_writes=0,renders=0,github_pushes=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[args.cmd](args.out,args.catalog)
