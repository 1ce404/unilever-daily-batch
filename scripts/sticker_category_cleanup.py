"""Remove the four user-rejected sticker categories, preserving media and references.

Plan is read-only. Apply only reassigns categories and updates exact category references;
it never deletes a sticker, uploads media, or generates/renders a video.
"""
import argparse
import copy
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from cta_categories import STANDARD, REMOVED

REMOVED, STANDARD = list(REMOVED), list(STANDARD)
REPLACEMENTS = {key: '戳链接-箭头' for key in REMOVED[:3]}
REPLACEMENTS[REMOVED[3]] = '合规说明'
FIELDS = ['product_id', 'title', 'video', 'config', 'vo_rewrite_prompt', 'segments']


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pages(path):
    out = []
    for skip in range(0, 10000, 100):
        data = cb.api('GET', path + ('&' if '?' in path else '?') + f'limit=100&skip={skip}', tries=1)
        rows = data if isinstance(data, list) else data.get('items', [])
        out += rows
        if isinstance(data, list) or len(rows) < 100 or len(out) >= data.get('total', len(out)):
            return out
    raise RuntimeError('Pagination exceeded bounded inventory')


def replace_categories(value):
    if isinstance(value, dict):
        return {key: REPLACEMENTS.get(item, item) if key in ('category', 'catalog') and isinstance(item, str)
                else replace_categories(item) for key, item in value.items()}
    if isinstance(value, list):
        return [replace_categories(item) for item in value]
    return value


def script_body(row):
    return {key: copy.deepcopy(row[key]) for key in FIELDS if key in row}


def make_plan(out):
    stickers = pages('/resource/sticker')
    catalogs = cb.api('GET', '/resource/sticker/catalog', tries=1)
    present = {row['catalog'] for row in catalogs}
    if not set(STANDARD + ['合规说明']) <= present:
        raise RuntimeError('Expected existing standard categories are missing')
    resources = []
    for row in stickers:
        if set(row['categories']) & set(REMOVED):
            after = list(dict.fromkeys(REPLACEMENTS.get(cat, cat) for cat in row['categories']))
            resources.append({'id': row['id'], 'name': row['name'],
                              'before': row['categories'], 'after': after})
    products = pages('/products')
    own_products = {row['id'] for row in products if row.get('workspace_id') == '6afa92d71e11d1a9bd53333b'}
    def read_prompts(pid):
        return pid, cb.api('GET', '/products/' + pid + '/prompts', tries=1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        prompt_rows = dict(pool.map(read_prompts, sorted(own_products)))
    prompts = []
    for pid, rows in prompt_rows.items():
        for row in rows:
            before = row.get('prompt') or ''
            after = before
            # Only the three distinctive temporary arrow category names are replaced
            # in prose. The compliance phrase can be ordinary text, so it is preserved.
            for old in REMOVED[:3]:
                after = after.replace(old, REPLACEMENTS[old])
            if after != before:
                prompts.append({'product_id': pid, 'type': row['prompt_type'], 'before': before, 'after': after})
    script_index = pages('/video-scripts')
    own_scripts = [row['id'] for row in script_index if row.get('product_id') in own_products]
    def read_script(sid):
        return sid, cb.api('GET', '/video-scripts/' + sid, tries=1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        script_rows = dict(pool.map(read_script, own_scripts))
    scripts = []
    for sid, row in script_rows.items():
        before = script_body(row)
        after = replace_categories(before)
        if before != after:
            scripts.append({'id': sid, 'before': before, 'after': after})
    save(out / 'stickers-before.json', stickers)
    save(out / 'catalogs-before.json', catalogs)
    save(out / 'prompts-before.json', prompt_rows)
    save(out / 'scripts-before.json', script_rows)
    plan = {'authorization': {'by': '用户', 'quote': '把这四个都删掉；以后这里面的只允许直接调用前面那个图2的那些来做'},
            'remove_categories': REMOVED, 'resources': resources, 'prompts': prompts,
            'scripts': scripts, 'script_inventory_count': len(own_scripts)}
    save(out / 'plan.json', plan)
    save(out / 'dryrun.json', {'hash': digest(plan), 'at': time.time()})
    print(f'DRY-RUN: {len(resources)} category assignments, {len(prompts)} product prompts, {len(scripts)} script references; {len(own_scripts)} scripts read; 0 asset deletions/uploads/renders', flush=True)


def apply(out):
    plan = json.loads((out / 'plan.json').read_text())
    receipt = json.loads((out / 'dryrun.json').read_text())
    if receipt['hash'] != digest(plan) or time.time() - receipt['at'] > 3600 or plan['remove_categories'] != REMOVED:
        raise RuntimeError('Exact recent authorized plan required')
    for change in plan['prompts']:
        path = '/products/' + change['product_id'] + '/prompts'
        before = cb.api('GET', path, tries=1)
        current = next(row['prompt'] for row in before if row['prompt_type'] == change['type'])
        if current == change['before']:
            save(out / 'intents' / (change['product_id'] + '-prompt.json'), change)
            cb.api('PUT', path + '/' + change['type'], {'prompt': change['after']}, tries=1)
        elif current != change['after']:
            raise RuntimeError('Concurrent prompt change: ' + change['product_id'])
        after = cb.api('GET', path, tries=1)
        wanted = {row['prompt_type']: row['prompt'] for row in before}
        wanted[change['type']] = change['after']
        if {row['prompt_type']: row['prompt'] for row in after} != wanted:
            raise RuntimeError('Prompt full readback mismatch')
        save(out / 'prompts-after' / (change['product_id'] + '.json'), after)
    for change in plan['scripts']:
        path = '/video-scripts/' + change['id']
        current = script_body(cb.api('GET', path, tries=1))
        if current == change['before']:
            save(out / 'intents' / (change['id'] + '-script.json'), change)
            cb.api('PUT', path, change['after'], tries=1)
        elif current != change['after']:
            raise RuntimeError('Concurrent script change: ' + change['id'])
        after = cb.api('GET', path, tries=1)
        if script_body(after) != change['after']:
            raise RuntimeError('Script full readback mismatch')
        save(out / 'scripts-after' / (change['id'] + '.json'), after)
    for change in plan['resources']:
        rows = pages('/resource/sticker')
        current = next(row for row in rows if row['id'] == change['id'])
        if current['categories'] == change['before']:
            save(out / 'intents' / (change['id'] + '-resource.json'), change)
            cb.api('PATCH', '/resource/sticker/' + change['id'], {'categories': change['after']}, tries=1)
        elif current['categories'] != change['after']:
            raise RuntimeError('Concurrent resource change: ' + change['id'])
    after = pages('/resource/sticker')
    before = json.loads((out / 'stickers-before.json').read_text())
    if {row['id'] for row in before} != {row['id'] for row in after}:
        raise RuntimeError('Resource records changed during category cleanup')
    expected = {row['id']: row['after'] for row in plan['resources']}
    old = {row['id']: row for row in before}
    for row in after:
        previous = old[row['id']]
        if row['categories'] != expected.get(row['id'], previous['categories']):
            raise RuntimeError('Resource category readback mismatch')
        for key in ('name', 'width', 'height', 'format', 'size'):
            if row.get(key) != previous.get(key):
                raise RuntimeError('Unexpected resource metadata change')
        if row.get('url', '').split('?', 1)[0] != previous.get('url', '').split('?', 1)[0]:
            raise RuntimeError('Underlying media changed')
    catalogs = cb.api('GET', '/resource/sticker/catalog', tries=1)
    if set(REMOVED) & {row['catalog'] for row in catalogs}:
        raise RuntimeError('Rejected categories are still present')
    save(out / 'stickers-after.json', after)
    save(out / 'catalogs-after.json', catalogs)
    save(out / 'completion.json', {'removed_categories': REMOVED, 'resources_preserved': len(after),
                                 'updated_product_prompts': len(plan['prompts']), 'updated_script_references': len(plan['scripts']),
                                 'uploads': 0, 'asset_deletions': 0, 'renders': 0})
    print('COMPLETE: four categories removed; all resource IDs/media preserved; prompts and script references read back', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cmd', choices=['plan', 'apply'])
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    cb.BASE = load_config('hc')['clipo']['base_url'].rstrip('/') + '/api/v1'
    globals()[args.cmd if args.cmd == 'apply' else 'make_plan'](Path(args.out))
