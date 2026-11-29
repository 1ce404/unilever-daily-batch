"""Sync decorative visual-overlay rules only; preserve CTA/legal stickers and other packaging."""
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
HEADER='### 装饰性画面特效贴图（用户2026-11-29确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')

def snapshot(out,catalog):
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51 or len({r['product_id'] for r in rows})!=51:raise RuntimeError('Expected51 distinct products')
    save(out/'platform-before.json',rows)
    for name,path in [('sticker-catalog','/resource/sticker/catalog'),('stickers-current','/resource/sticker')]:save(out/(name+'.json'),pages(path))
    print('Read51 prompt sets and current sticker library; no writes',flush=True)

def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
      '- 本段只规定装饰性的画面特效贴图，如彩带、星光、强调、氛围、聚焦等叠加效果，不覆盖全部贴图。CTA引导箭头、合规说明及其他功能性贴图沿用各自已确认的规则，不把它们混入装饰随机池。花字模板、主字幕、音效和转场均另按原已定规则，本轮不改。',
      '- 装饰特效跟随实际内容节点适量点缀：产品亮相、卖点强调、效果展示、福利等位置可选，不能只固定在产品第一次出现时。先看本句文案与画面，再选适配效果；不固定每片同一位置同一款，也不要求每个节点或每条成片必加装饰特效，不为凑数量堆贴图。',
      '- 只从平台资源中心贴图库当前实际可用、经预览确认属于装饰画面特效且适合本片的资源中选。每次现读当前目录和实际素材，后续新增适配资源可纳入，删除资源不恢复；不把现有分类名或几款资源ID固定为永久白名单，不新建临时分类或重复资源。',
      '- 产品亮相可用适合的出场/彩带效果，卖点可用强调/聚焦，效果展示可用适合的星光等，福利可用庆祝氛围；这些只是示例，不能机械按关键词套模板或把装饰效果当作产品功效、科学或前后对比证据。所有SKU使用同一适配原则，彩带/礼花/礼炮无品线特殊禁用，但也不必配。',
      '- 同brief多条成片在实际合适候选中轮换款式、搭配和重点位置，避免整批照搬同一套装饰。资源少时跨片可合理复用，不强行要求每条独占不同资源，不拿不适配款式凑差异；仅改名字或移动几帧不算实质变化。',
      '- 装饰贴图位置、大小、时长按本镜头构图、真实素材透明内容及动效适配，不把整张画布尺寸当可见内容大小。保持比例、清晰不过度遮挡，进场/停留/退场避让人物脸部、发顶、产品/品牌标识、主字幕、花字和CTA箭头；短促点缀，不无意义铺满全片或密集叠加。只能用真实支持的参数，写回后核实实际效果。',
      '- 上述位置/缩放调整仅适用装饰特效贴图，不能套到CTA箭头或合规说明上；它们的资源、入口落点、位置/大小、时段及文案保持已审要求。装饰贴图需要声音时遵循已定事件音效规则，不自动每处加声，保持轻柔低于口播。',
      '- 本段覆盖旧“产品外观固定配彩带炸开”和默认不配sticker在装饰效果上的泛化限制：彩带改为可选装饰，不每片必配；不覆盖CTA、合规、独立花字或其他功能性贴图规则。保留BGM、配音、字幕、产品事实和已审具体成片；转场先不配置，不重做旧片。']
    if kind=='video_script_create':block+=['- 制作计划逐处记录装饰用途、对应文案/画面事件、当前资源ID/实际源、起止时段及已核实布局，落实到Clipo原生贴图层并回读；区分装饰、CTA和合规用途，不能只列候选就声称已应用。']
    elif kind=='video_script_rewrite':block+=['- 改写后复核装饰特效与实际内容和时段是否仍适配，文案/镜头变化后不留错位特效；不因此改变CTA入口、箭头、合规说明或音效配置。']
    else:block+=['- 审核实际装饰是否来自当前可用库、符合语义/画面、适量、没有遮挡/裁切，进退场完整检查；同brief核实际款式和搭配变化。CTA与合规单独按原规则审核，不能拿箭头数量充当装饰丰富度；无合适装饰而未添加不单凭零数量判错。']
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
    value=dict(authorization='用户要求按讨论规则修改装饰画面特效贴图，明确不是所有贴图；CTA/合规/转场等保持',products=rows,changes=changes)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff))
    print('PLAN51 products/153 decoration-only prompt additions;0 resource/media writes',flush=True)

def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent authorized decoration plan required')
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
        if i%10==0 or i==51:print('Visual decoration rules verified:%d/51'%i,flush=True)
    policy=dict(product_ids=[r['product_id'] for r in value['products']],scope='Decorative visual overlay stickers only',use_current_library=True,dynamic_candidates=True,fit_content_before_selection=True,optional_decorations=True,minimum_count=None,vary_within_brief=True,protected_uses=['cta_arrow','compliance','other_functional_stickers'],preserve_cta_geometry=True,preserve_compliance_geometry=True,no_transition_changes=True,no_resource_writes=True,no_old_video_rework=True)
    save(ROOT/'config/visual-decor-policy.json',policy);save(out/'local-policy.json',policy)
    save(out/'completion.json',dict(products_verified=51,prompt_updates=153,scope='Decorative visual overlays only',resource_writes=0,old_video_writes=0,renders=0,transition_changes=0,github_pushes=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[args.cmd](args.out,args.catalog)
