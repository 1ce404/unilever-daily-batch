"""Authorized HC-MKT/AHC subtitle pools. Only product prompts and local policy."""
import argparse
import difflib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save, signature
from task_configuration import pages

ROOT = Path(__file__).resolve().parents[1]
HEADER = '### 本品线固定字幕候选与轮换（用户2026-11-29确认）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
POOLS = {'HC-MKT': ['白字_黑描边', '黑字_白描边'], 'AHC-千川': ['白字_黑描边', '黑字_白描边', '白字_蓝底']}


def snapshot(out):
    lines = json.loads((ROOT/'config/lines.json').read_text())['lines']
    library = pages('/resource/subtitle-style-v2')
    save(out/'styles-v2.json', library)
    rows = []
    for line, names in POOLS.items():
        config = load_config(lines[line]['brand'])
        selected = []
        for name in names:
            matches = [s for s in library if s['name'] == name]
            if len(matches) != 1:
                raise RuntimeError('Ambiguous/missing current V2 subtitle:'+name)
            selected.append(matches[0])
        for key in lines[line]['products']:
            product = config['products'][key]; pid = product['clipo_product_id']
            rows.append(dict(product_id=pid, line=line, key=key, name=product['full_name'], styles=selected,
                             prompts=cb.api('GET', '/products/'+pid+'/prompts', tries=1)))
    if len(rows) != 4 or len({r['product_id'] for r in rows}) != 4:
        raise RuntimeError('Expected2 HC-MKT and2 AHC products')
    save(out/'platform-before.json', rows)
    print('Captured4 products, all5 prompts, exact current V2 style names/IDs; HC-逛逛 excluded')


def revise(text, kind, row):
    text = re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    text = text.replace('字体与字幕样式一般各选择 5~10 种', '字体一般选择5～10种；字幕样式仅限下方本品线固定候选')
    choices = '；'.join(s['name']+'（'+s['id']+'）' for s in row['styles'])
    block = [HEADER,
             '- 适用品线：'+row['line']+'。本段是该品线主字幕候选的最终限制，替代此前“字幕选择5～10种”、旧任务配色候选、固定demo样式或“沿用原候选”的宽泛要求。',
             '- 只允许使用Clipo当前V2字幕库的以下资源，按平台完整名称和ID绑定：'+choices+'。不得混入其他彩色、灰底、阴影、泡泡字或清透款；不因旧库同名而替换资源ID。',
             '- 白字_黑描边与黑字_白描边允许对产品名、成分或关键卖点合理使用黄色高亮（#ffde00）；保留基础字色和描边，不整片泛黄，不要求每句话都有重点。'+('白字_蓝底保持蓝底白字，不额外加黄色高亮。' if row['line']=='AHC-千川' else ''),
             '- 每条视频内主字幕保持同一个底样式；同批只在上述候选内按条轮换。数量足够时覆盖全部允许款，合理均衡，不只写候选数量就声称已轮换。数量少于候选款数时无需为凑样式额外生产；返工同条保留本条分配，补产沿用批次顺序。',
             '- 主字幕固定36号，既有字幕/箭头位置、字体选择、口播、产品事实和音色等保持原要求；不把封面、独立花字、角标或原片自带字幕限制成这几款。无需新增共享字幕资源。']
    if kind == 'video_script_create':
        block += ['- 新脚本全局及分段覆盖仅绑定上述候选；渲染前按本条轮换分配落实原生V2底样式及条件高亮，回读实际配置并汇总批次样式及数量。旧demo的固定单款不能覆盖本条规则。']
    elif kind == 'video_script_rewrite':
        block += ['- 改写不扩大字幕候选，不改变本条已分配底样式或混入其他款式；重点标记与改写后的实际词句相符，完整产品名/成分不拆词，不新增未经确认事实。']
    else:
        block += ['- 审核实际主字幕是否属于允许款、片内是否一致，以及黄色高亮是否符合条件。出现禁用底样式时按本品线明确禁止要求指出时间和实际效果；单片不凭猜测判断整批轮换，缺批次上下文时记录轮换待批次检查。']
    return text.rstrip()+'\n\n'+'\n'.join(block)


def plan(out):
    rows = json.loads((out/'platform-before.json').read_text()); changes = []; diff = []
    for row in rows:
        for prompt in row['prompts']:
            kind = prompt['prompt_type']
            if kind not in TYPES:
                continue
            before = prompt['prompt'] or ''; after = revise(before, kind, row)
            changes.append(dict(product_id=row['product_id'], type=kind, before=before, after=after))
            diff += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile=row['key']+'/'+kind+':before', tofile=row['key']+'/'+kind+':after'))
    if len(changes) != 12:
        raise RuntimeError('Expected12 prompt edits')
    value = dict(authorization='HC-MKT只用图2黑白基础款；AHC只能用白字蓝底和这两款；只在其中轮换，其他品线后谈', products=rows, changes=changes)
    save(out/'plan.json', value); save(out/'dryrun.json', dict(at=time.time(), hash=signature(value)))
    (out/'proposed.diff').write_text(''.join(diff)); print('PLAN:4 products,12 prompts;0 existing scripts/cuts/resources/renders')


def apply(out):
    value = json.loads((out/'plan.json').read_text()); receipt = json.loads((out/'dryrun.json').read_text())
    if signature(value) != receipt['hash'] or time.time()-receipt['at'] > 3600:
        raise RuntimeError('Exact recent authorized plan required')
    for row in value['products']:
        pid = row['product_id']; path = '/products/'+pid+'/prompts'
        original = {p['prompt_type']:p['prompt'] or '' for p in row['prompts']}
        changes = [c for c in value['changes'] if c['product_id']==pid]
        wanted = dict(original, **{c['type']:c['after'] for c in changes})
        live = {p['prompt_type']:p['prompt'] or '' for p in cb.api('GET', path, tries=1)}
        if set(live)!=set(original) or any(live[k] not in (original[k], wanted[k]) for k in original):
            raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'), c)
                cb.api('PUT', path+'/'+c['type'], {'prompt':c['after']}, tries=1)
        after = cb.api('GET', path, tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after} != wanted:
            raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'), after); print(row['line'], row['key'], 'all5 prompts verified', flush=True)
    policy = dict(products={r['product_id']:dict(line=r['line'], key=r['key'], styles=r['styles']) for r in value['products']},
                  rotation='Stable per brief/video index; uniform within video; audit actual batch use',
                  preserve_positions=True, preserve_font_size=36, scope='Future tasks only; no old deliveries changed')
    target=ROOT/'config/subtitle-pool-policy.json'
    if target.exists():save(out/'local-policy-before.json', json.loads(target.read_text()))
    save(target, policy); save(out/'local-policy.json', policy)
    save(out/'completion.json', dict(products_verified=4, prompt_updates=12, resource_writes=0, old_script_writes=0, old_cut_writes=0, renders=0, github_pushes=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('cmd', choices=['snapshot','plan','apply']); p.add_argument('--out', required=True, type=Path)
    args=p.parse_args(); cb.BASE=load_config('hc')['clipo']['base_url'].rstrip('/')+'/api/v1'; globals()[args.cmd](args.out)
