"""Authorized all-SKU caption font rule; no existing video/resource writes."""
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
from task_configuration import pages
from sku_cta_sync import save,signature

ROOT=Path(__file__).resolve().parents[1]
HEADER='### 主字幕字体片内统一与跨片轮换（用户2026-11-29确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')


def snapshot(out,catalog):
    fonts=pages('/resource/font');save(out/'fonts-current.json',fonts)
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(one,json.loads(catalog.read_text())))
    if len(rows)!=51 or len({r['product_id'] for r in rows})!=51:raise RuntimeError('Expected51 current products')
    save(out/'platform-before.json',rows)
    print('Captured51 full prompt sets;',len(fonts),'current fonts; resource keys:',list(fonts[0]) if fonts else [])
    for f in fonts:print(json.dumps({k:v for k,v in f.items() if not any(w in k.lower() for w in ['url','path','code'])},ensure_ascii=False))


def inspect_fonts(out,catalog=None):
    from font_rotation import metadata,live_candidates
    text='清扬力士多芬金纺奥妙黄金绷带超水光控油蓬松氨基酸天然海盐玻尿酸茉莉竹林青柚木棉奶杏檀香落雪0123456789%+ABC'
    fonts=pages('/resource/font');rows=[]
    for row in fonts:
        result=metadata(row,text,cb.fetch_file)
        rows.append(result);print(row['name'],'native family:',result['native_family'],'sample missing:', ''.join(result['missing_chars']) or 'none',flush=True)
    save(out/'font-file-inspection.json',dict(sample_text=text,scope='Sample glyph coverage only; actual task text is checked again',fonts=rows))
    candidates,report=live_candidates(cb.api,cb.fetch_file,text)
    save(out/'sample-candidate-inspection.json',dict(sample_text=text,candidates=[{k:f[k] for k in ('id','name','native_family','family_identity','file_sha256')} for f in candidates],report=report))
    print('Sample-compatible distinct family candidates:',len(candidates),'(not a permanent per-product font list)',flush=True)


def revise(text,kind):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    block=[HEADER,
           '- 本SKU每条成片的主字幕固定一种字体家族，从头到尾一致；即使mixed路线中切换黑白、蓝底或彩色字幕底样式，也不切换主字幕字体。字号保持36，既有字幕/箭头坐标和各品线样式限制保留。',
           '- 不同成片之间从当前平台仍可用、支持本条中文/数字/符号、清晰易读且适合产品的字体候选中轮换，通常配置5～10种可用字体；候选不足时如实说明实际数量，不恢复删除资源、不用同一字体的不同名字凑数。',
           '- 批次按实际字体家族分散安排，避免长期固定一两款；随机选择可能重复，不能以“候选5～10种”代替已实际轮换。同条返工/重试保留已分配字体，补产按实际使用记录补足差异，不为凑字体额外生产。',
           '- 记录每条实际字体资源ID、font_family及对应字体文件，核对文字显示与文件引用，不仅检查候选；字体缺字、方框、错误回退、裁切或不可读时换合格字体并重新核对布局，不缩小36号来凑宽。',
           '- 仅约束主字幕。封面、独立花字、装饰文字、合规角标及原片烧录字幕沿用各自字体要求；不改字幕风格两路线、70/20/10条数口径、HC-MKT/AHC固定样式名单、配色高亮、口播、音色或产品事实。']
    if kind=='video_script_create':block+=['- 将当前可用候选落实到脚本font_ids，分段主字幕不另行指定其他字体；制作时为本条确定一种实际字体，统一写入全部主字幕图层并回读，按批次记录和检查跨片使用。用户明确指定本条字体时记录具体例外，不能把单条指定扩大成整批单款。']
    elif kind=='video_script_rewrite':block+=['- 改写保持本条已经分配的主字幕字体家族、36号与既有位置；新增中文词、数字或符号后复核该字体实际字形覆盖，完整产品名和成分不拆词。']
    else:block+=['- 审核实际主字幕是否片内字体一致、字号36、中文字形完整且清晰、没有因换风格而换字体。发现问题写实际时间、文字与现象；跨片字体轮换须按整批实际字体家族统计，缺批次上下文时标记待批次核对，不把独立花字/封面字体不同误判为主字幕混用。']
    return text.rstrip()+'\n\n'+'\n'.join(block)


def plan(out,catalog=None):
    rows=json.loads((out/'platform-before.json').read_text());changes=[];diff=[]
    for row in rows:
        for p in row['prompts']:
            if p['prompt_type'] not in TYPES:continue
            before=p['prompt'] or '';after=revise(before,p['prompt_type']);changes.append(dict(product_id=row['product_id'],type=p['prompt_type'],before=before,after=after))
            diff+=list(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+p['prompt_type']+':before',tofile=row['product_id']+'/'+p['prompt_type']+':after'))
    if len(changes)!=153:raise RuntimeError('Expected153 prompt updates')
    value=dict(authorization='好的，你改吧（主字幕单片一种字体，跨片轮换并检查实际使用）',products=rows,changes=changes)
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff))
    print('PLAN:51 products/153 append-only font rules;0 resources/scripts/cuts/renders changed')


def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());r=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=r['hash'] or time.time()-r['at']>3600:raise RuntimeError('Exact recent authorized plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid]
        wanted=dict(old,**{c['type']:c['after'] for c in changes});live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('Font rule verified:%d/51 products'%i,flush=True)
    policy=dict(product_ids=[r['product_id'] for r in value['products']],min_candidates=5,max_candidates=10,
                uniform_within_video=True,preserve_font_size=36,preserve_positions=True,scope='Future main-caption preparation only')
    target=ROOT/'config/font-rotation-policy.json'
    if target.exists():save(out/'local-policy-before.json',json.loads(target.read_text()))
    save(target,policy);save(out/'local-policy.json',policy)
    save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,existing_script_writes=0,existing_cut_writes=0,renders=0,github_pushes=0))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply','inspect_fonts']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[args.cmd](args.out,args.catalog)
