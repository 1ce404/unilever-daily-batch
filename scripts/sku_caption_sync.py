"""Sync strict main-caption segmentation rules; no media, TTS or render actions."""
import argparse,difflib,json,re,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save,signature

ROOT=Path(__file__).resolve().parents[1]
HEADER='### 主字幕完整断句与单行硬要求（用户2026-11-30确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')

def snapshot(out,catalog):
    configs={g:load_config(g) for g in ('qingyang','lux','ahc','hc','dove','luxpc')}
    def one(row):
        pid=row['product_id'];product=cb.api('GET','/products/'+pid,tries=1);terms=[product.get('name') or '']
        for ref in row['refs']:
            p=configs[ref['group']].get('products',{}).get(ref.get('key'),{})
            terms += [ref.get('name') or '',p.get('full_name') or '',p.get('short_name') or '']+list(p.get('name_aliases') or [])
        return dict(row,product=product,product_terms=list(dict.fromkeys(t for t in terms if t.strip())),prompts=cb.api('GET','/products/'+pid+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51 or len({r['product_id'] for r in rows})!=51:raise RuntimeError('Expected51 distinct products')
    save(out/'platform-before.json',rows);print('Read51 current product names/aliases and full prompt sets;0 writes',flush=True)

def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
      '- 适用于主口播/对白字幕，所有SKU统一执行。品牌/产品实际完整名称及已确认别称作为不可拆分词组，不跨字幕屏、不拆到不同时间；按实际口播及当前SKU产品资料保护，不能只保护少数品牌。成分名、数量单位和其他完整词组同样按语义保护，不把单词尾字留给下一屏。',
      '- 每屏主字幕至少3个有效文字字符，标点、空格、颜色高亮标记不计数；不允许一个字或两个字单独成屏。先读完整实际文案、按完整短句规划分屏，再按真实配音词级时间落字幕；短尾字回并或重新平衡相邻短句，不机械把前屏塞满固定字数。原脚本分段/换镜头不是必须换字幕的边界。',
      '- 同一时刻只显示一条、一行主字幕：不能有两个主字幕片段时间重叠，也不能同片段显式换行或实际自动折成两行。字号保持36，主字幕字体、样式路线、位置及CTA避让按既定规则；不缩字、不裁切、不删字、不加无关字凑最低字数。完整产品名太长时先核实际字体和可用宽度；不能满足时暂停该条修订，不擅自改产品名或拆开。',
      '- 分屏前后主字幕拼合的实际文字必须与该条实际口播一致，不用共同母稿覆盖改写后的词句。切点使用真实配音词级时间或已存在字幕的完整边界；缺时间证据时不能均分/编造逐字时间，也不为修断句重新合成配音。',
      '- 检查实际渲染每一屏，包括产品名称完整出现、没有1～2字孤屏、没有两行/两条主字幕并存，以及字体样式变化后是否折行或遮挡。机器核文字/边界/时间重叠和宽度估计不能代替逐屏实看；未核或失败先修字幕，不送作合格成片。独立花字、封面和合规角标按各自规则，不当成第二行主字幕，也不由此取消。',
      '- 本段优先于旧的固定每屏字数切分、只保护少数词组等默认做法。本轮只改未来任务主字幕断句与单行执行/检查，不改已审口播、配音音色/语速、主画面、花字、贴图、音效、BGM或转场，不追溯重做旧片。']
    if kind=='video_script_create':block+=['- 制作计划为每条实际口播登记完整语义分屏和产品保护词，落实到实际字幕层并完整回读。逐屏验证后才继续渲染，不能只在提示词里写了规则就声称已符合。']
    elif kind=='video_script_rewrite':block+=['- 改写完成后以实际新文案重做分屏，不沿用已经不对应的母稿切点；保留产品名和已审事实，检查新短句没有落单尾字。']
    else:block+=['- 发现产品名跨屏、1～2字孤屏、显式/自动折行或重叠主字幕即判不合格，写明实际时段和字幕内容；不能只查最大字数，不可把长句删字或缩小36号来判通过。']
    return text.rstrip()+'\n\n'+'\n'.join(block)

def plan(out,catalog=None):
    rows=json.loads((out/'platform-before.json').read_text());changes=[];diff=[]
    for row in rows:
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            before=p['prompt'] or '';after=revise(before,p['prompt_type']);changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=before,after=after))
            diff+=difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after')
    if len(changes)!=153:raise RuntimeError('Expected153 prompt edits')
    value=dict(authorization='用户要求所有SKU产品名不拆、无1～2字孤屏、同一时刻一行主字幕，修执行和审核',products=rows,changes=changes)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff));print('PLAN51 products/153 main-caption prompt additions;0 media/TTS/renders',flush=True)

def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent caption plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid];wanted=dict(old,**{c['type']:c['after'] for c in changes})
        live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('Caption rules verified:%d/51'%i,flush=True)
    policy=dict(product_ids=[r['product_id'] for r in value['products']],product_terms={r['product_id']:r['product_terms'] for r in value['products']},min_characters=3,target_units=12,max_main_lines=1,forbid_main_overlap=True,font_size=36,scope='Main speech/dialogue captions only; native timing; no old video/TTS/BGM changes')
    save(ROOT/'config/caption-segmentation-policy.json',policy);save(out/'local-policy.json',policy);save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,tts=0,renders=0,old_video_writes=0,github_pushes=0))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path);a=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[a.cmd](a.out,a.catalog)
