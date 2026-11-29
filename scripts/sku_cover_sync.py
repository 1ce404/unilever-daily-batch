"""Write the authorized domestic cover requirements to existing product prompts.

No script, cut, resource, or render mutations. Exact snapshots and full prompt
readbacks protect CTA, voice, BGM and other product rules from accidental edits.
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

HEADER = '### 本SKU封面要求（2026-11-29配置）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
TEMPLATE = '6afeada56fe1f84732201d75'
DOVE = {'scrub_sakura', 'scrub_pomegranate', 'scrub_clear', 'dual_grape',
        'dual_strawberry', 'seasalt', 'bubble_milk', 'bubble_sakura', 'bubble_osmanthus'}
OIL = {'oil_bamboo', 'oil_orchid', 'oil_jasmine'}
CITRUS = {'citrus_bergamot', 'citrus_pomelo', 'citrus_kumquat', 'citrus_all'}


def line_for(refs):
    matches = set()
    for ref in refs:
        if ref['group'] == 'dove' and ref['key'] in DOVE:
            matches.add('PC-DOVE')
        elif ref['group'] == 'luxpc' and ref['key'] in OIL:
            matches.add('PC-LUX 2.0')
        elif ref['group'] == 'luxpc' and ref['key'] in CITRUS:
            matches.add('LUX 3.0')
    if len(matches) > 1:
        raise RuntimeError('Ambiguous cover scope')
    return next(iter(matches), None)


def revise(text, line, kind):
    text = re.sub(r'\n*' + re.escape(HEADER) + r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    if kind == 'video_script_create':
        text, count = re.subn(r'(?m)^- 视频封面：随机帧\s*$',
                             '- 视频封面：必须制作带产品名和卖点的封面，具体见本SKU封面要求。', text)
        if count != 1 and '- 视频封面：必须制作带产品名和卖点的封面' not in text:
            raise RuntimeError('Expected exact existing cover setting')
    block = [HEADER,
             '- 本产品每条成片必须带封面。封面包含清晰底图、完整产品名和从本条已审核脚本文案中提取的2～3条卖点；不添加脚本没有的成分、功效、价格或优惠承诺。',
             '- 封面底图优先选择产品清晰可辨的产品主视觉；允许“人＋产品”，人物出镜时产品也要实际出现在画面中，避免仅有人物、空景或文字的封面。',
             '- 有人物的封面选择自然睁眼、表情正常的清晰画面，避开闭眼、半闭眼、眨眼瞬间；遇到这类画面应重新选帧，不作为合格封面交付。',
             '- 香型、包装和卖点必须与本条实际产品一致；单香型不得用其他香型图或泛称全香型。全香型任务按脚本展示对应组合。',
             '- 沿用现有黄白字、黑描边、勾选卖点的版式；封面文字避让品牌标识和产品主体，小屏可读，无截断或遮挡。不同脚本按各自内容提炼卖点，不机械复制同一张封面。',
             '- 同批次每条封面尽量选取不同素材或有可见差异的帧、动作、构图，避免连续相邻且几乎相同的底帧；不能只因随机抽帧就认定已经去重。不得出现完全一模一样的封面，重新编码或另存文件仍视为同一张。',
             '- 同批次交付前把所有实际封面汇总对比，覆盖不同brief和SKU；重复时重新选取合适底帧，保持产品与卖点正确。素材不足时说明并补充或另选合格素材，不为了凑差异使用错产品或闭眼画面。']
    if line in ('PC-DOVE', 'PC-LUX 2.0'):
        block += ['- 当前优先沿用产品主视觉封面：从Clipo本产品现有素材中选取清晰、正确香型的真实产品图或产品展示帧作底；也可选自然睁眼的“人＋产品”画面。复用原生“封面文案01”模板（' + TEMPLATE + '）叠加产品名和卖点。']
    else:
        block += ['- 当前沿用成片清晰画面作底、叠加产品名和卖点的封面；优先产品主视觉，也可用自然睁眼的真人展示产品帧，产品不得遮挡。现有任务已用的文字版式保留，新任务复用Clipo现有“封面文案01”模板（' + TEMPLATE + '）。']
    if kind == 'video_script_create':
        block += ['- 封面必须落实到脚本cover配置和成片/分享封面。原生随机帧叠模板模式使用random_frame_effects并配置上述模板及本条产品名、卖点参数；产品图封面可在Clipo原生制作后以upload绑定已生成的完整封面。不得仅设置random_frame、none或上传无文字底图就算完成。',
                  '- 沿用现有首帧封面方式，不新增长时间封面停留。实际输出、分享缩略图均须显示完整封面。']
    elif kind == 'video_script_rewrite':
        block += ['- 改写保留必须带封面、产品可见、人物自然睁眼和同批次封面去重的要求；封面卖点随本条审核后的脚本文案更新，已有正确且不重复的封面配置保留，不因改写恢复成普通随机帧。']
    else:
        block += ['- 审核实际导出的封面和分享缩略图：检查产品实际可见、人物自然睁眼、完整产品名、2～3条脚本支持的卖点、香型包装一致、底图清晰和文字可读。不能只依据提示词写了“要封面”或存在cover字段判通过；缺封面、错产品、人物闭眼、缺卖点或缩略图不符时明确指出并返修。',
                  '- 批次审核额外检查全部封面是否完全重复、底帧是否缺少变化；完全重复不得通过，应指出重复的视频编号并重新选帧。单条审核没有同批其他封面可比时，明确“同批封面去重待批次检查”，不得据此宣称整批封面已去重。']
    return text.rstrip() + '\n\n' + '\n'.join(block)


def plan(out):
    before = json.loads((out / 'platform-before.json').read_text())
    products, changes, diff = {}, [], []
    for row in before:
        line = line_for(row['refs'])
        if line is None:
            continue
        pid = row['product_id']
        products[pid] = dict(row, line=line)
        prompts = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        for kind in TYPES:
            new = revise(prompts[kind], line, kind)
            changes.append(dict(product_id=pid, type=kind, before=prompts[kind], after=new))
            diff.extend(difflib.unified_diff(prompts[kind].splitlines(True), new.splitlines(True),
                                           fromfile=pid + '/' + kind + ':before', tofile=pid + '/' + kind + ':after'))
    if len(products) != 16 or len(changes) != 48:
        raise RuntimeError('Expected exactly 16 products and 48 prompts')
    value = dict(authorization='用户确认现有封面方式，并要求增加产品可见、人物自然睁眼、底帧差异与禁止完全重复的审核点', products=products, changes=changes)
    save(out / 'plan.json', value)
    save(out / 'dryrun.json', dict(at=time.time(), hash=signature(value)))
    (out / 'proposed.diff').write_text(''.join(diff))
    print('PLAN:16 products,48 cover prompt updates;0 renders/scripts/resources changed', flush=True)


def apply(out):
    value = json.loads((out / 'plan.json').read_text())
    receipt = json.loads((out / 'dryrun.json').read_text())
    if signature(value) != receipt['hash'] or time.time() - receipt['at'] > 3600:
        raise RuntimeError('Exact recent plan required')
    for n, (pid, row) in enumerate(value['products'].items(), 1):
        path = '/products/' + pid + '/prompts'
        current = {p['prompt_type']: p.get('prompt') or '' for p in cb.api('GET', path, tries=1)}
        original = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        changes = [x for x in value['changes'] if x['product_id'] == pid]
        wanted = dict(original, **{x['type']: x['after'] for x in changes})
        for kind in original:
            if current.get(kind) not in (original[kind], wanted[kind]):
                raise RuntimeError('Concurrent prompt edit:' + pid + '/' + kind)
        for change in changes:
            if current[change['type']] != change['after']:
                save(out / 'intents' / (pid + '-' + change['type'] + '.json'), change)
                cb.api('PUT', path + '/' + change['type'], {'prompt': change['after']}, tries=1)
        after = cb.api('GET', path, tries=1)
        if {p['prompt_type']: p.get('prompt') or '' for p in after} != wanted:
            raise RuntimeError('Full prompt readback mismatch:' + pid)
        save(out / 'platform-after' / (pid + '.json'), after)
        print('Cover readback verified:%d/16 %s' % (n, row['refs'][0]['name']), flush=True)
    save(out / 'completion.json', dict(products_verified=16, prompt_updates=48,
                                      existing_scripts_changed=0, renders=0, github_pushes=0,
                                      styles='Existing template confirmed; product visible, natural open eyes, varied frames and no identical batch covers required'))


def snapshot(out):
    catalog = json.loads((out / 'catalog.json').read_text())
    rows = []
    for row in catalog:
        prompts = cb.api('GET', '/products/' + row['product_id'] + '/prompts', tries=1)
        rows.append(dict(row, prompts=prompts))
    save(out / 'platform-before.json', rows)
    print('Snapshot:%d live product prompt sets saved' % len(rows), flush=True)


def inspect(out):
    samples = json.loads((out / 'samples.json').read_text())
    template = cb.api('GET', '/resource/remotion-effect-template/' + TEMPLATE, tries=1)
    save(out / 'current-native-template.json', template)
    facts = []
    for sample in samples:
        cut = cb.api('GET', '/video-cuts/' + sample['cut_id'], tries=1)
        script = cb.api('GET', '/video-scripts/' + cut['script_id'], tries=1)
        save(out / 'current-samples' / (sample['key'] + '-cut.json'), cut)
        save(out / 'current-samples' / (sample['key'] + '-script.json'), script)
        poster = out / 'current-samples' / (sample['key'] + '-cover.jpg')
        cb.fetch_file(cut['draft']['cover_url'], poster)
        covers = [c for c in cut['draft']['clips'] if 'cover' in c['id'].lower()]
        params = [c['props'].get('params', {}) for c in covers if c['component'] == 'RemotionClip']
        facts.append(dict(sample, script_id=cut['script_id'],
                          current_cover_mode=script.get('config', {}).get('cover', {}).get('mode'),
                          cover_template_ids=script.get('config', {}).get('cover', {}).get('remotion_effect_template_ids'),
                          first_frame_cover=all(c['from'] == 0 and c['durationInFrames'] == 1 for c in covers),
                          native_cover_template_matches=[c['props'].get('code') == template['code'] for c in covers if c['component'] == 'RemotionClip'],
                          text=params, preview=str(poster)))
    save(out / 'current-cover-facts.json', facts)
    print(json.dumps(facts, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cmd', choices=['snapshot', 'plan', 'apply', 'inspect'])
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    cb.BASE = load_config('dove')['clipo']['base_url'].rstrip('/') + '/api/v1'
    globals()[args.cmd](Path(args.out))
