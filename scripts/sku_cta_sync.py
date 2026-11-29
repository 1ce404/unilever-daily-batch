"""Align the user-confirmed SKU CTA targets across existing platform prompts.

Input: out/platform-before.json holds verified product targets, refs and prompt backups.
Only CTA wording/category requirements change. No media or scripts are generated;
voice, BGM, coordinates, copy facts and unrelated review rules are preserved.
"""
import argparse
import difflib
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from cta_categories import STANDARD

TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
HEADER = '### 本SKU结尾引导目标（用户2026-11-29确认）'


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def target_category(target):
    return '戳链接-箭头' if target == 'link' else '戳直播间头像-箭头'


def forbidden(target):
    common = ['戳小黄车', '点击小黄车', '戳商品卡', '点击商品卡']
    return common + (['戳直播间', '进直播间', '进入直播间', '点击头像', '戳头像'] if target == 'link'
                     else ['戳链接', '戳下方链接', '点下方链接', '点击链接', '点击下方链接'])


def revise(text, target, kind, teen=False):
    # Replace only this managed block when rerun.
    text = re.sub(r'\n*' + re.escape(HEADER) + r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    category = target_category(target)
    for old in STANDARD:
        text = text.replace(old, category)
    if teen:
        text = text.replace('青少年为单瓶商品卡', '青少年为海盐味控油单瓶，结尾统一戳下方链接')
        text = text.replace('指向商品卡', '指向下方链接')
    wording = '戳下方链接或点击下方链接' if target == 'link' else '戳直播间或进入直播间'
    if kind == 'video_cut_review':
        text = re.sub(r'(?m)^(\s*\d+[.、])结尾要有引导[^\n]*$',
                      lambda m: m[1] + '结尾只能引导观众' + wording + '，意思相近即可。', text)
    block = [HEADER, '- 唯一引导目标：' + ('下方链接。' if target == 'link' else '直播间。'),
             '- 结尾话术：' + wording + '；禁止改成' + '、'.join(forbidden(target)) + '。',
             '- 片尾CTA必须配置并实际显示“' + category + '”分类中的已有箭头贴纸，箭头与口播引导目标一致；不新建分类或重复登记资源。']
    if kind == 'video_script_create':
        block.append('- CTA贴纸是“默认不配置贴图”的明确例外；保留现有位置、大小、方向与避让设置，本次不新增或改动坐标。')
    elif kind == 'video_script_rewrite':
        block.append('- 改写保持该引导目标；不新增优惠、机制或承诺，不切换到其他入口。')
    else:
        block.append('- 审核同时检查结尾话术、箭头是否可见以及引导目标是否一致；缺箭头或目标错误时，注明实际时间和证据，不因仅出现引导文案就判通过。')
    # Platform saves prompt strings without a trailing newline; match its exact form.
    return text.rstrip() + '\n\n' + '\n'.join(block)


def signature(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def plan(out):
    before = json.loads((out / 'platform-before.json').read_text())
    changes, diff = [], []
    for pid, row in before.items():
        teen = any(ref['key'] == 'huxi_teen' for ref in row['refs'])
        prompts = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        for kind in TYPES:
            if kind not in prompts:
                raise RuntimeError('Missing prompt: ' + pid + '/' + kind)
            after = revise(prompts[kind], row['target'], kind, teen)
            changes.append({'product_id': pid, 'type': kind, 'target': row['target'], 'before': prompts[kind], 'after': after})
            diff.extend(difflib.unified_diff(prompts[kind].splitlines(True), after.splitlines(True), fromfile=pid + '/' + kind + ':before', tofile=pid + '/' + kind + ':after'))
    value = {'authorization': {'by': '用户', 'quote': '那你改成对的 现在'}, 'products': before, 'changes': changes}
    save(out / 'plan.json', value)
    save(out / 'dryrun.json', {'at': time.time(), 'hash': signature(value)})
    (out / 'proposed.diff').write_text(''.join(diff))
    print(f'DRY-RUN: {len(before)} products, {len(changes)} CTA prompt updates; 0 renders/uploads/generations; voice/BGM/coordinates preserved', flush=True)


def apply(out):
    value = json.loads((out / 'plan.json').read_text())
    receipt = json.loads((out / 'dryrun.json').read_text())
    if receipt['hash'] != signature(value) or time.time() - receipt['at'] > 3600:
        raise RuntimeError('Exact recent authorized CTA plan required')
    for n, (pid, row) in enumerate(value['products'].items(), 1):
        path = '/products/' + pid + '/prompts'
        live = cb.api('GET', path, tries=1)
        current = {p['prompt_type']: p.get('prompt') or '' for p in live}
        original = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        changes = [x for x in value['changes'] if x['product_id'] == pid]
        for change in changes:
            got = current[change['type']]
            if got not in (change['before'], change['after']):
                raise RuntimeError('Concurrent prompt edit: ' + pid + '/' + change['type'])
        for kind in original.keys() - set(TYPES):
            if current.get(kind) != original[kind]:
                raise RuntimeError('Unrelated prompt changed: ' + pid + '/' + kind)
        for change in changes:
            if current[change['type']] != change['after']:
                save(out / 'intents' / (pid + '-' + change['type'] + '.json'), change)
                cb.api('PUT', path + '/' + change['type'], {'prompt': change['after']}, tries=1)
        after = cb.api('GET', path, tries=1)
        wanted = dict(original, **{c['type']: c['after'] for c in changes})
        if {p['prompt_type']: p.get('prompt') or '' for p in after} != wanted:
            raise RuntimeError('Full prompt readback mismatch: ' + pid)
        save(out / 'platform-after' / (pid + '.json'), after)
        if n % 10 == 0 or n == len(value['products']):
            print(f'CTA readback verified: {n}/{len(value["products"])} products', flush=True)
    # Update only the local CTA fields; inherit shared Cyber fields through common.py.
    for pid, row in value['products'].items():
        for ref in row['refs']:
            if ref['key'] is None:
                continue
            path = Path(__file__).resolve().parents[1] / 'config' / ref['group'] / (ref['key'] + '.json')
            product = json.loads(path.read_text())
            backup = out / 'local-before' / (ref['group'] + '-' + ref['key'] + '.json')
            if not backup.exists():
                save(backup, product)
            product.update(cta_required=['链接' if row['target'] == 'link' else '直播间'],
                           cta_target='product_link' if row['target'] == 'link' else 'live_room',
                           cta_sticker_category=target_category(row['target']),
                           cta_forbidden_phrases=forbidden(row['target']))
            save(path, product)
    save(out / 'completion.json', {'products_verified': len(value['products']), 'prompt_updates': len(value['changes']),
                                  'link_products': sum(p['target'] == 'link' for p in value['products'].values()),
                                  'live_products': sum(p['target'] == 'live' for p in value['products'].values()),
                                  'positions_changed': False, 'renders': 0, 'uploads': 0, 'github_pushes': 0})
    print('COMPLETE: all CTA creation/rewrite/review prompts and local target fields aligned', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cmd', choices=['plan', 'apply'])
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    cb.BASE = load_config('qingyang')['clipo']['base_url'].rstrip('/') + '/api/v1'
    globals()[args.cmd](Path(args.out))
