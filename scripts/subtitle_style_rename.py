"""Rename four authorized V2 resources without changing IDs or drawing parameters."""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from task_configuration import pages
from sku_cta_sync import save, signature

RENAMES = {
    '6b09611f3800a7c6dfe351f3': ('LUX1117-茉莉琥珀-产品整句黄字', '白字_黑阴影_黄色高亮'),
    '6b09611e3800a7c6dfe351f2': ('LUX1117-墨兰乌木-产品整句黄字', '白字_黑描边_黄色高亮'),
    '6b0961143800a7c6dfe351f0': ('LUX1117-竹林青柚-产品整句黄字', '白字_灰底_黄色高亮'),
    '6b07ee20aa460020bed0f4ff': ('力士小香瓶_清透字幕_20261026', '白字_紫描边阴影_黄色高亮'),
}
FAMILY = '白字_灰底_黄色高亮、白字_黑描边_黄色高亮、白字_黑阴影_黄色高亮'


def revise(text):
    for old, new in RENAMES.values():
        text = text.replace(old, new)
    return text.replace('LUX1117三款', FAMILY+'这三款')


def plan(out, catalog):
    styles = pages('/resource/subtitle-style-v2'); byid = {s['id']:s for s in styles}
    resources = []
    for rid, (old, new) in RENAMES.items():
        before = byid[rid]
        if before['name'] not in (old, new):
            raise RuntimeError('Resource name changed concurrently:'+rid)
        if any(s['id'] != rid and s['name'] == new for s in styles):
            raise RuntimeError('Target resource name already exists:'+new)
        resources.append(dict(before=before, after=dict(before, name=new)))
    save(out/'styles-before.json', styles)
    def one(row):
        return dict(row, prompts=cb.api('GET', '/products/'+row['product_id']+'/prompts', tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(one, json.loads(catalog.read_text())))
    save(out/'platform-before.json', rows)
    changes = []
    for row in rows:
        for p in row['prompts']:
            before = p['prompt'] or ''; after = revise(before)
            if after != before:
                changes.append(dict(product_id=row['product_id'], type=p['prompt_type'], before=before, after=after))
    value = dict(authorization='这几个命名改通用一点，不要产品专用感觉（截图4款）', resources=resources, products=rows, changes=changes)
    save(out/'plan.json', value); save(out/'dryrun.json', dict(at=time.time(), hash=signature(value)))
    print('PLAN:4 name-only resource updates,',len(changes),'prompt name-reference edits;0 new resources/renders',flush=True)


def apply(out, catalog=None):
    value=json.loads((out/'plan.json').read_text()); receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:
        raise RuntimeError('Exact recent authorized rename plan required')
    for change in value['resources']:
        rid=change['before']['id']; live=next(s for s in pages('/resource/subtitle-style-v2') if s['id']==rid)
        if live not in (change['before'], change['after']):
            raise RuntimeError('Resource changed concurrently:'+rid)
        if live!=change['after']:
            save(out/'resource-intents'/(rid+'.json'), change)
            cb.api('PATCH','/resource/subtitle-style-v2/'+rid, {'name':change['after']['name']}, tries=1)
        after=next(s for s in pages('/resource/subtitle-style-v2') if s['id']==rid)
        if after!=change['after']:
            raise RuntimeError('Name-only resource readback mismatch:'+rid)
        print('Renamed:',after['name'],';same ID/style/highlight',flush=True)
    styles=pages('/resource/subtitle-style-v2'); before=json.loads((out/'styles-before.json').read_text())
    expected={s['id']:s for s in before}
    expected.update({c['after']['id']:c['after'] for c in value['resources']})
    if {s['id']:s for s in styles}!=expected:
        raise RuntimeError('Unexpected subtitle library changes')
    save(out/'styles-after.json',styles)
    for row in value['products']:
        pid=row['product_id']; path='/products/'+pid+'/prompts'
        changes=[c for c in value['changes'] if c['product_id']==pid]
        if not changes:
            continue
        old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']}
        wanted=dict(old,**{c['type']:c['after'] for c in changes})
        live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):
            raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'prompt-intents'/(pid+'-'+c['type']+'.json'),c)
                cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:
            raise RuntimeError('Full prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
    save(out/'completion.json',dict(resources_renamed=4,resource_parameters_unchanged=True,
        prompt_name_references_updated=len(value['changes']),resources_created=0,
        existing_scripts_changed=0,existing_cuts_changed=0,renders=0,github_pushes=0))
    print('COMPLETE:4 names and all affected prompt references verified',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('cmd',choices=['plan','apply']); p.add_argument('--out',type=Path,required=True);p.add_argument('--catalog',type=Path)
    args=p.parse_args(); cb.BASE=load_config('luxpc')['clipo']['base_url'].rstrip('/')+'/api/v1'
    globals()[args.cmd](args.out,args.catalog)
