"""Synchronize the explicitly requested size36 policy for the current 51 SKUs.

Updates product prompts only; no existing script/cut writes and no render jobs.
"""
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

HEADER = '### 本SKU主字幕字号（用户2026-11-29暂定）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
SIZE = 36


def revise(text, kind):
    text = re.sub(r'\n*' + re.escape(HEADER) + r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    # AHC's old default-position sentence also prohibited setting font_size;
    # keep its position instruction while removing that one contradiction.
    text = text.replace('不要写 x / y / font_size。', '保留现有x / y位置；主字幕font_size固定36。')
    block = [HEADER,
             '- 当前统一规则：主字幕字号固定为36（font_size: 36），一条成片内保持一致；替代此前主字幕30、32、44、46、48等任务字号或默认值。字体、颜色、描边和高亮样式沿用各产品要求。',
             '- 只调整主字幕字号；封面文案、独立花字、装饰文字、合规角标及原片已烧录的文字各按原有要求，不把这些文字一并改为36。',
             '- 长句放不下时按语义合理分屏，完整产品名、成分名不拆词，保持已审文案和口播同步；不靠缩小字号塞进一屏。',
             '- 本次保留现有字幕位置和箭头位置。字号改变后检查实际字幕及其描边/底板是否与箭头整段动画、花字、人脸或主要产品标识重叠；仅写了36不代表实际布局已合格。']
    if kind == 'video_script_create':
        block += ['- 将36落实到脚本全局字幕配置；分段字幕继承该字号，存在分段覆盖时也须为36。新生成任务回读配置并检查实际主字幕。']
    elif kind == 'video_script_rewrite':
        block += ['- 改写保持主字幕36号，不恢复旧字号或自动缩字；变长时调整语义分屏，不改变已确定的产品事实及引导入口。']
    else:
        block += ['- 审核实际成片主字幕是否为36、片内是否一致、分屏是否合理及箭头是否遮字。错字号、缩字、裁切或遮挡时指出对应片段；封面/花字/角标字号不同不作为主字幕字号错误。']
    return text.rstrip() + '\n\n' + '\n'.join(block)


def plan(out):
    rows = json.loads((out / 'platform-before.json').read_text())
    if len(rows) != 51 or len({r['product_id'] for r in rows}) != 51:
        raise RuntimeError('Expected51 distinct current products')
    changes, diff = [], []
    for row in rows:
        prompts = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        for kind in TYPES:
            before, after = prompts[kind], revise(prompts[kind], kind)
            changes.append(dict(product_id=row['product_id'], type=kind, before=before, after=after))
            diff.extend(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile=row['product_id']+'/'+kind+':before', tofile=row['product_id']+'/'+kind+':after'))
    value = dict(authorization='那就把所有的暂时都调整成为36把', products=rows, changes=changes)
    save(out / 'plan.json', value)
    save(out / 'dryrun.json', dict(at=time.time(), hash=signature(value)))
    (out / 'proposed.diff').write_text(''.join(diff))
    print('PLAN:51 products,153 prompt edits;main subtitles36;0 old scripts/cuts/renders changed', flush=True)


def apply(out):
    value = json.loads((out / 'plan.json').read_text())
    receipt = json.loads((out / 'dryrun.json').read_text())
    if signature(value) != receipt['hash'] or time.time() - receipt['at'] > 3600:
        raise RuntimeError('Exact recent authorized plan required')
    for i, row in enumerate(value['products'], 1):
        pid = row['product_id']
        path = '/products/' + pid + '/prompts'
        live = {p['prompt_type']: p.get('prompt') or '' for p in cb.api('GET', path, tries=1)}
        original = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        changes = [c for c in value['changes'] if c['product_id'] == pid]
        wanted = dict(original, **{c['type']: c['after'] for c in changes})
        if any(live.get(kind) not in (original[kind], wanted[kind]) for kind in original):
            raise RuntimeError('Concurrent prompt edit:' + pid)
        for c in changes:
            if live[c['type']] != c['after']:
                save(out / 'intents' / (pid + '-' + c['type'] + '.json'), c)
                cb.api('PUT', path + '/' + c['type'], {'prompt': c['after']}, tries=1)
        after = cb.api('GET', path, tries=1)
        if {p['prompt_type']: p.get('prompt') or '' for p in after} != wanted:
            raise RuntimeError('Full prompt readback mismatch:' + pid)
        save(out / 'platform-after' / (pid + '.json'), after)
        if i % 10 == 0 or i == 51:
            print('Main-subtitle36 readback verified:%d/51 products' % i, flush=True)
    policy = Path(__file__).resolve().parents[1] / 'config/subtitle-size-policy.json'
    if policy.exists():
        save(out / 'local-policy-before.json', json.loads(policy.read_text()))
    save(policy, dict(font_size=SIZE, product_ids=[r['product_id'] for r in value['products']],
                     authorization=value['authorization'], scope='Future script creation and native render preparation;main subtitles only',
                     preserve_positions=True, existing_deliveries_unchanged=True))
    save(out / 'completion.json', dict(products_verified=51, prompt_updates=153, main_subtitle_size=SIZE,
                                      existing_scripts_changed=0, existing_cuts_changed=0, renders=0, github_pushes=0))
    print('COMPLETE:51 product prompts and local future-production size policy saved', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('cmd', choices=['plan', 'apply'])
    p.add_argument('--out', required=True)
    args = p.parse_args()
    cb.BASE = load_config('dove')['clipo']['base_url'].rstrip('/') + '/api/v1'
    globals()[args.cmd](Path(args.out))
