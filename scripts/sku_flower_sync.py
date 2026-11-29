"""Authorized flower-title content/source/uniqueness rules; no sound/visual-FX changes."""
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

ROOT=Path(__file__).resolve().parents[1]
HEADER='### 花字重点、来源与跨片变化（用户2026-11-29确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')
FOLDER='6b09070795c8953001f9b6d6'


def snapshot(out,catalog):
    folders=cb.api('GET','/resource/remotion-effect-folder',tries=1);save(out/'folders-current.json',folders)
    rows=folders if isinstance(folders,list) else folders.get('items',[])
    folder=next((f for f in rows if f['id']==FOLDER and f['name'] in ('花字模版','花字模板')),None)
    if not folder:raise RuntimeError('User-selected current flower folder not found; no auto replacement')
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:products=list(pool.map(one,json.loads(catalog.read_text())))
    if len(products)!=51:raise RuntimeError('Expected51 products')
    save(out/'platform-before.json',products);save(out/'folder-binding.json',folder)
    print('Captured51 complete prompt sets; bound current folder',folder['name'],folder['id'],flush=True)


def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
        '- 花字用于本条已审文案的产品名、成分、卖点、福利等重点位置；根据语义提炼忠实短关键词，不新增产品事实、功效、价格、赠品或优惠承诺。CTA也可以用花字，话术必须符合本SKU已确定的戳链接/直播间目标，不能遮挡或代替引导箭头。',
        '- 普通新任务每条优先3～4处花字，CTA花字计入这3～4处；不每句都加、不同时堆多处。若具体已审brief有更明确数量则保留该例外；不足合适重点或版式空间时说明具体原因，不为凑数添加无关花字或新卖点。',
        '- 同一条成片内每款样式只能出现一次，不同文案复用同模板仍算重复；换名字或重复登记同一源码也不算不同样式。',
        '- 同一个brief的多条成片也要切换花字组合，不能10条全部沿用同一套款式或只改文案、顺序。款式可以跨片再次使用，但应轮换组合和重点位置；候选充足时优先避免重复整套。若适配候选不足以变化，明确缺项，不能拿不适配模板硬凑。',
        '- 只复用平台资源中心→特效→当前“花字模版”文件夹（folder_id: '+FOLDER+'）中的现有可用模板；每次现读目录与模板详情，不把封面文案、边框或其他文件夹当花字，不恢复已删除款，也不新建重复资源。',
        '- 选款先核可替换文案、内容语气、画面色彩/明暗、构图留白、动作节奏、产品与品牌适配，再从合适候选中轮换或随机选；不固定少数模板，也不预设只能某一风格。需查看实际模板和对应画面；无法替换的内置品牌、价格、活动文案等不能带进成片。',
        '- 1080×1920等尺寸是透明模板画布，不能当作实际花字尺寸。默认设计不必原尺寸照搬；依据该模板真实支持的参数和视频原生图层设置位置、缩放/宽度，保持原样式与动效比例、清晰可读、单行且不裁切。不要对所有模板硬传同一font_size/scale/position后就认为已生效；不改共享模板。',
        '- 沿用该条已审布局并按实际画面适配，进场/停留/退场全程避让人脸、发顶、产品、品牌标识、主字幕和CTA箭头；需要调整时验证实际回读/渲染效果。独立花字不受主字幕36号及主字幕字体统一约束，不能机械把花字也改成36。',
        '- 本段明确允许上述原生花字effect配置，覆盖旧“默认不配word_art/effect”在花字上的默认限制；不等于允许任意画面特效或转场。本轮音效、BGM、主字幕样式/字体、入口坐标与其他产品限制保持，音效和画面特效另行梳理。']
    if kind=='video_script_create':block+=['- 制作计划逐处记录语义位置、真实花字文本、模板ID、时段及已检查的布局参数，记录每片不同组合；落实到实际Clipo花字层并回读。模板名称和候选数量不能代替实际应用与检查。']
    elif kind=='video_script_rewrite':block+=['- 改写后花字与该句口播/产品事实仍对应，已定模板和词句长度变化后重新核对适配；不能只换口播却保留不对应花字，不能把不同文案当成不同款式。']
    else:block+=['- 审核实际每处花字是否忠实、同片有无重复款、是否只用指定当前文件夹的模板、是否裁切/遮挡。普通任务3～4处是优先目标，已审具体例外不误判；同brief组合变化须汇总实际模板ID/源码与画面核对，缺批次上下文时标记待批次检查，不单片猜测达标。']
    return text.rstrip()+'\n\n'+'\n'.join(block)


def plan(out,catalog=None):
    rows=json.loads((out/'platform-before.json').read_text());changes=[];diff=[]
    for row in rows:
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            before=p['prompt'] or '';after=revise(before,p['prompt_type']);changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=before,after=after))
            diff+=list(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after'))
    if len(changes)!=153:raise RuntimeError('Expected153 flower rule prompt edits')
    value=dict(authorization='用户定义花字3～4处、单片每样式一次、同brief轮换组合、可有CTA，只用当前花字模版且适配画面',products=rows,changes=changes)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff))
    print('PLAN:51 products/153 append-only flower rules;0 resources/scripts/cuts/renders',flush=True)


def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());r=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=r['hash'] or time.time()-r['at']>3600:raise RuntimeError('Exact recent authorized flower plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid];wanted=dict(old,**{c['type']:c['after'] for c in changes})
        live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('Flower rules verified:%d/51 products'%i,flush=True)
    policy=dict(product_ids=[r['product_id'] for r in value['products']],folder_id=FOLDER,folder_name='花字模版',preferred_count=[3,4],
                unique_styles_within_video=True,vary_combinations_within_brief=True,cta_allowed=True,preserve_approved_specific_counts=True,
                scope='Future tasks; only actual current folder; no shared template or old delivery changes')
    target=ROOT/'config/flower-title-policy.json'
    if target.exists():save(out/'local-policy-before.json',json.loads(target.read_text()))
    save(target,policy);save(out/'local-policy.json',policy)
    save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,old_script_writes=0,old_video_writes=0,renders=0,github_pushes=0))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[args.cmd](args.out,args.catalog)
