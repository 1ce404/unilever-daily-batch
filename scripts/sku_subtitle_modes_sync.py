"""Authorized subtitle modes for47 products; preserve HC-MKT/AHC prompts exactly."""
import argparse
import difflib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save, signature
from task_configuration import pages

ROOT = Path(__file__).resolve().parents[1]
HEADER = '### 主字幕双路线与批次风格比例（用户2026-11-29确认）'
OLD = '### 主字幕黄色高亮范围（用户2026-11-29确认）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
BLACK = ('白字_黑描边', '黑字_白描边')
BLUE = '白字_蓝底'
NEUTRAL = ('白字_灰底', '白字_灰底_黄色高亮', '白字_黑描边_黄色高亮')


def classify(library):
    categories = {'black': [], 'blue': [], 'color': []}
    for name in BLACK+(BLUE,):
        matches = [s for s in library if s['name']==name]
        if len(matches)!=1:
            raise RuntimeError('Current required subtitle missing/ambiguous:'+name)
        categories['blue' if name==BLUE else 'black'].append(matches[0])
    categories['color'] = [s for s in library if s['name'] not in BLACK+(BLUE,)+NEUTRAL]
    if not categories['color']:
        raise RuntimeError('No current color styles; do not restore deleted resources')
    return categories


def revise(text, kind, policy):
    for header in (OLD, HEADER):
        text = re.sub(r'\n*'+re.escape(header)+r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    text = text.replace('字体与字幕样式一般各选择 5~10 种', '字体一般选择5～10种；主字幕按下方双路线规则选择当前平台资源')
    text = text.replace('字幕和花字整体用白底加浅阴影，或粉白花字（QC Dove）', '独立花字沿用白底浅阴影或粉白要求（QC Dove）；主字幕按下方双路线规则')
    choices = {k:'；'.join(s['name']+'（'+s['id']+'）' for s in v) for k,v in policy['categories'].items()}
    block = [HEADER,
        '- 本SKU适用两条路线，按本次brief/制作计划选择并记录mixed或uniform，不规定两条路线彼此的占比。替代旧任务“整条主字幕必须同款”、只用白字/粉白、固定demo单款和“字幕选5～10种”的宽泛要求；不修改独立花字、封面或音色要求。HC-MKT和AHC属于例外，保持各自此前的固定名单，本SKU不套用其规则。',
        '- 路线一mixed（片内搭配）：同一条成片以黑白基础款为主，少量完整句子/语义段用白字_蓝底，偶尔少量完整句子/语义段用彩色款强调。换款在完整语义段之间进行，不在半句或同一词组里跳款；不每屏机械随机，不按70/20/10硬切单条片的句数或时长。短片或无合适强调句时允许减少点缀。',
        '- 路线二uniform（整条统一）：一条成片的主字幕保持同一个底样式；只在选用此路线的实际批次里，按成片条数约70%黑白基础、20%白字_蓝底、10%彩色分配，并在各类当前款式中轮换。70/20/10不是每条视频的字幕句数或时长比例，也不是mixed与uniform的分配比例。小批次按整数合理近似，不为凑比例额外生成。',
        '- 当前黑白基础款：'+choices['black']+'。当前蓝底白字：'+choices['blue']+'。当前彩色款：'+choices['color']+'。按当前V2库资源ID绑定，不混用旧库同名ID；灰底和同底样式的高亮副本不额外算成彩色风格。',
        '- 每次开工和最终渲染准备重新核对平台当前可用资源；用户删除的款式从候选里排除，不从旧截图/旧demo/旧库恢复、不重建副本。必要类别缺资源时说明缺项，不擅自新建或用已删除ID凑数。',
        '- 黑白基础款可用#ffde00合理强调产品名、成分、关键卖点或已确认数字；完整产品名/成分不拆词，有重点才标，不整片泛黄。白字_蓝底和彩色款保留原生配色，不额外叠加黄色高亮；原生整句黄字本身不是额外高亮。',
        '- 主字幕仍固定36号，保留既有字幕与箭头位置；切换底样式不切换字号，不擅改已审口播、产品事实、配音、BGM、花字或封面。底板、描边、动效和对比度须适配实际背景且不遮挡脸、产品和CTA。']
    if kind=='video_script_create':
        block += ['- 制作计划明确本次路线、具体资源和逐句/逐片分配；mixed需记录哪些完整语义段用蓝底或彩色，uniform需记录批次各类目标数与每条分配。落实到脚本及原生V2字幕图层，写回后核对实际样式，不用候选数量证明已经轮换。']
    elif kind=='video_script_rewrite':
        block += ['- 改写保留该条已定路线和风格分配。语义或分屏变化时重新核对完整句边界，不能沿用旧时间/旧高亮词；不为彩色包装增加未经确认的成分、功效或数字。']
    else:
        block += ['- 按该条已记录路线检查实际字幕：mixed允许按完整句/语义段少量换款，不因片内出现多种样式而误判；uniform应片内同款。检查资源是否仍存在、基础为主/点缀克制、黄色条件、36号及实际无遮挡。只审核本条可见事实；70/20/10须汇总实际uniform批次核对，无上下文时记批次比例待核实，不能单片猜测整批达标。']
    return text.rstrip()+'\n\n'+'\n'.join(block)


def plan(out, catalog):
    library=pages('/resource/subtitle-style-v2');save(out/'styles-current.json',library)
    fixed=json.loads((ROOT/'config/subtitle-pool-policy.json').read_text())
    excluded=set(fixed['products']); liveids={s['id'] for s in library}
    if len(excluded)!=4 or any(s['id'] not in liveids for r in fixed['products'].values() for s in r['styles']):
        raise RuntimeError('HC-MKT/AHC fixed policy changed or resource removed; preserve it, inspect first')
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51:raise RuntimeError('Expected current51 product catalog')
    save(out/'platform-before.json',rows)
    policy=dict(product_ids=[r['product_id'] for r in rows if r['product_id'] not in excluded],excluded_product_ids=sorted(excluded),
                categories=classify(library),uniform_weights=dict(black=70,blue=20,color=10),
                default_mode='mixed',mode_ratio=None,font_size=36,preserve_positions=True,live_library_required=True)
    if len(policy['product_ids'])!=47:raise RuntimeError('Expected47 other SKUs')
    changes=[];diff=[]
    for row in rows:
        if row['product_id'] in excluded:continue
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            before=p['prompt'] or '';after=revise(before,p['prompt_type'],policy)
            changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=before,after=after))
            diff += list(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after'))
    if len(changes)!=141:raise RuntimeError('Expected141 prompt changes')
    value=dict(authorization='其他SKU按确认两条路线修改，uniform批次70/20/10；HC-MKT/AHC保持，样式以当前平台为准',products=rows,changes=changes,policy=policy)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)))
    (out/'proposed.diff').write_text(''.join(diff));print('PLAN:47 products/141 prompts;4 products preserved;current library',len(library),'styles;0 resources/scripts/cuts/renders written',flush=True)


def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent authorized plan required')
    library=pages('/resource/subtitle-style-v2')
    if library!=json.loads((out/'styles-current.json').read_text()):raise RuntimeError('Subtitle library changed after planning; refresh plan without restoring resources')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts'
        old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid]
        wanted=dict(old,**{c['type']:c['after'] for c in changes});live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('Verified product prompt sets:%d/51'%i,flush=True)
    target=ROOT/'config/subtitle-modes-policy.json'
    if target.exists():save(out/'local-policy-before.json',json.loads(target.read_text()))
    save(target,value['policy']);save(out/'local-policy.json',value['policy'])
    save(out/'completion.json',dict(products_updated=47,prompts_updated=141,excluded_products_verified_unchanged=4,new_resources=0,old_scripts_changed=0,old_cuts_changed=0,renders=0,github_pushes=0))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[args.cmd](args.out,args.catalog)
