"""Sync whole-video material and packaging diversity to all current SKU prompts."""
import argparse,difflib,json,re,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save,signature
ROOT=Path(__file__).resolve().parents[1]
HEADER='### 单条及同brief整批成片差异化（用户2026-11-30确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')

def snapshot(out,catalog):
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51 or len({r['product_id'] for r in rows})!=51:raise RuntimeError('Expected51 distinct SKU')
    save(out/'platform-before.json',rows);print('Read51 current full prompt sets;0 writes',flush=True)

def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
      '- 全部SKU执行，检查整条与同brief整批，不只检查钩子。单条不反复回用相同源素材或近似画面；同一源片分段回用、换ID/文件名、镜像、裁切、调色、加速、换字幕包装不能冒充新的镜头。一个原生连续镜头因时间轴结构连续拆片不算反复回放；具体已审Live尾帧定格等只按该明确任务保留，不扩成通用重复许可。',
      '- 默认禁止重复或过度集中；用户明确指定本次任务共用同一开头时允许。须记录用户原话、具体brief、实际指定视觉组和本次数量，只对该任务的开头放行复用；不能据此取消结尾、正文、整片及包装的差异要求，不能扩成以后全部SKU默认。用户另有更具体指令时按其明确范围执行，不反复询问已有授权。',
      '- 用户确认同brief的10条至少4种实质差异，且结尾、正文和整体也执行：开头画面至少4种，结尾画面至少4种，正文素材组合及整体包装搭配也至少4套；每条完整主画面组合不能照搬另一条。其他批量按实际条数检查，少于4条尽量各异，不为凑差异额外生产。',
      '- 差异分配要均衡，不能有4种但7条仍用一个开头或同一个结尾。10条在至少4种实际画面中分配，同款通常最多3条，例如3/3/2/2；这是执行均衡默认，不是只允许4种。能更多就更多，不把整批所有钩子或结尾限制成两款轮换。开头、结尾、正文分别检查集中程度，不能只换首镜而整片中后段照搬。',
      '- 实质不同按实际画面中的场景、动作、主体展示与构图区别判断，不按资源ID、标签或文件数量判断。先预览并把相同/近似画面归组，再分配每条开头、正文、结尾；同品类标签不是同画面，同源不同ID也不是新画面。候选很多或随机选择不证明最终差异，必须核实际采用来源与画面序列。',
      '- 包装在已定SKU规则和当前资源内变化花字样式/搭配、字幕路线/字体、事件音效、适配装饰、允许BGM等实际组合；不要求每一维都4种。不能为差异突破HC-MKT/AHC字幕名单、Core男声限制、caliber两款1.2倍优先、SKU的BGM分类或单片花字不重复要求。只换文字、移动几帧或改文件名不算换包装；素材与包装要分别检查，不互相替代。',
      '- 结尾差异改变实际收口画面和适配包装组合，CTA目标、口播机制、标准箭头分类/落点/方向、合规说明及安全位置按既定SKU要求，不为凑4种改错戳链接/戳直播间或新建临时箭头。音画匹配、产品事实、36号单行字幕和配音要求始终优先，不拿错产品/无关镜头凑变化。',
      '- 量产前按整组排期核现有可用素材与实际视觉分组，保存逐条开头/正文/结尾及包装分配。若不足以满足去重、至少4种和均衡，先列具体缺失的场景/动作/数量，向用户确认是否AI补素材或调整方案；不得先循环凑数、靠反复渲染碰碰运气或未获授权就生成AI。补AI仍遵守计划报数、素材人审和demo确认。',
      '- 逐条渲染前查实际来源/片内重复及分配落实；整批交付前汇总全部成片开头、正文、结尾、包装真实使用次数，并对比实际画面。相似分组和最终观感须实际看图/看片，机器只能核已有来源和经核分组，不声称已有自动理解近似画面的能力。未核或不合格不作整批已通过。',
      '- 本段取代此前开头可无条件复用、不按重复拦截、少数钩子随意轮换等默认。不追溯重做既有已审具体旧片，也不因此新增生成/渲染、改变转场、音色、BGM或其他已定SKU边界。']
    if kind=='video_script_rewrite':block+=['- 改写后的实际词句变化须复核画面适配；文案变化不等于素材变化，不为凑不同乱改已审产品事实与福利。']
    if kind=='video_cut_review':block+=['- 审核同时输出本条重复/近似画面时段及同brief各类实际频次；只有单条上下文时写明整批差异待整组检查，不能据此声称整批满足4种。']
    return text.rstrip()+'\n\n'+'\n'.join(block)

def plan(out,catalog=None):
    rows=json.loads((out/'platform-before.json').read_text());changes=[];diff=[]
    for row in rows:
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            old=p['prompt'] or '';new=revise(old,p['prompt_type']);changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=old,after=new));diff+=difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after')
    if len(changes)!=153:raise RuntimeError('Expected153 prompt edits')
    policy=dict(product_ids=[r['product_id'] for r in rows],minimum_variants=4,scope='whole video: opening,body material combinations,ending,packaging combinations',balanced=True,review_visual_groups=True,no_old_video_rework=True,ai_shortage_requires_user_confirmation=True,explicit_task_opening_reuse_allowed=True)
    value=dict(products=rows,changes=changes,policy=policy,authorization='用户要求单片无重复/近似素材、同brief整体差异，确认至少4种并明确结尾和整片同样适用')
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff));print('PLAN51 SKU/153 whole-video diversity prompt updates;0 media actions',flush=True)

def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent diversity plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid];wanted=dict(old,**{c['type']:c['after'] for c in changes});live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5 prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('Whole-video diversity verified:%d/51'%i,flush=True)
    save(ROOT/'config/production-diversity-policy.json',value['policy']);save(out/'local-policy.json',value['policy']);save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,old_video_writes=0,tts=0,renders=0,ai_generations=0,github_pushes=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path);a=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[a.cmd](a.out,a.catalog)
