"""Apply the authorized conditional highlight rule; product prompts only."""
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

HEADER = '### 主字幕黄色高亮范围（用户2026-11-29确认）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
AUTH = '那你就写进去吧；复用现有字幕，不新增黄色高亮款，基础黑白款可高亮，其他彩色款不额外加黄'
BASES = ('白字_灰底', '白字_黑描边', '白字_黑阴影', '黑字_白描边')


def revise(text, kind):
    text = re.sub(r'\n*' + re.escape(HEADER) + r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    block = [HEADER,
             '- 这是按最终选中的主字幕样式生效的条件规则，取代此前不区分样式就额外叠加黄色高亮的做法。沿用本SKU原有候选范围；本条不要求只选黑白款，也不要求额外新建字幕资源。',
             '- 允许黄色高亮的基础款仅为：白字_灰底、白字_黑描边、白字_黑阴影、黑字_白描边；现有白字_灰底_黄色高亮、白字_黑描边_黄色高亮、白字_黑阴影_黄色高亮这三款分别沿用灰底/黑描边/黑阴影的底样式，也属于允许范围。基础款复用现有资源，高亮配置可写入具体视频的Clipo原生字幕图层，不必另建每SKU或每日期的资源。更具体的品线固定候选优先于共用允许范围。',
             '- 选到允许款时，可将本句最值得强调的产品名、成分名、关键卖点或已确认数字标为黄色（#ffde00）。有重点才标，不要求每句都有，不整片持续泛黄；完整产品名和成分词组不拆词。用成对【】标记重点内容，标记本身不显示、不朗读；若产品已有更具体的重点数量要求则保留。',
             '- 选到其他样式时，保留其原生颜色、描边、底板和动效，不额外叠加黄色高亮。包括白字_蓝底、蓝字_白描边、冰蓝同色系、粉色逐字牌、黄色贴纸、错位套印、绯红光晕、白字绿立体、粉字奶油底等；不能只看字面是白色就加入允许范围。原生整句黄字样式仍可按原候选使用，不把原生配色当作额外高亮。',
             '- 只约束主字幕的额外黄色高亮；保留主字幕36号、既有字幕与箭头坐标、封面、独立花字、合规角标、产品事实、口播和音色等要求。']
    if kind == 'video_script_create':
        block += ['- 将样式选择、高亮文字与实际字幕图层参数落实并回读。仅写“需要高亮”不算完成；彩色款不得被制作步骤再次加黄。字幕候选列表只表示可选项，不代表这些款式已经全部用于成片。']
    elif kind == 'video_script_rewrite':
        block += ['- 改写后的强调词仍须符合最终样式条件且与口播一致；混合候选池中的重点标记只在允许款上显示黄色。不得为制造高亮添加未经确认的成分、数字或卖点，不把整句改成黄色。']
    else:
        block += ['- 检查实际字幕底样式、具体高亮文字和颜色是否符合上述条件。允许款没有值得强调的词时可不高亮；彩色款本身没有黄色高亮不判错。彩色款被额外加黄、整片泛黄、标记直接显示或强调词与口播不符时，给出具体时间、实际效果和原因；不凭候选列表推断成片效果。']
    return text.rstrip() + '\n\n' + '\n'.join(block)


def plan(out):
    rows = json.loads((out / 'platform-before.json').read_text())
    if len(rows) != 51 or len({r['product_id'] for r in rows}) != 51:
        raise RuntimeError('Expected51 distinct live products')
    changes, diff = [], []
    for row in rows:
        prompts = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        for kind in TYPES:
            before, after = prompts[kind], revise(prompts[kind], kind)
            changes.append(dict(product_id=row['product_id'], type=kind, before=before, after=after))
            diff += list(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile=row['product_id']+'/'+kind+':before', tofile=row['product_id']+'/'+kind+':after'))
    value = dict(authorization=AUTH, products=rows, changes=changes)
    save(out/'plan.json', value)
    save(out/'dryrun.json', dict(at=time.time(), hash=signature(value)))
    (out/'proposed.diff').write_text(''.join(diff))
    print('PLAN:51 products,153 conditional highlight prompt edits;0 resources/scripts/cuts/renders changed')


def apply(out):
    value = json.loads((out/'plan.json').read_text())
    receipt = json.loads((out/'dryrun.json').read_text())
    if signature(value) != receipt['hash'] or time.time()-receipt['at'] > 3600:
        raise RuntimeError('Exact recent authorized plan required')
    for i, row in enumerate(value['products'], 1):
        pid = row['product_id']; path = '/products/'+pid+'/prompts'
        original = {p['prompt_type']: p.get('prompt') or '' for p in row['prompts']}
        changes = [c for c in value['changes'] if c['product_id'] == pid]
        wanted = dict(original, **{c['type']: c['after'] for c in changes})
        current = {p['prompt_type']: p.get('prompt') or '' for p in cb.api('GET', path, tries=1)}
        if set(current) != set(original) or any(current[k] not in (original[k], wanted[k]) for k in original):
            raise RuntimeError('Concurrent product prompt edit:'+pid)
        for c in changes:
            if current[c['type']] != c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'), c)
                cb.api('PUT', path+'/'+c['type'], {'prompt': c['after']}, tries=1)
        after = cb.api('GET', path, tries=1)
        if {p['prompt_type']: p.get('prompt') or '' for p in after} != wanted:
            raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'), after)
        if i % 10 == 0 or i == 51:
            print('Conditional highlight verified:%d/51 products' % i, flush=True)
    save(out/'completion.json', dict(products_verified=51, prompt_updates=153,
         resources_created=0, resources_changed=0, existing_scripts_changed=0,
         existing_cuts_changed=0, renders=0, github_pushes=0))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('cmd', choices=['plan', 'apply']); p.add_argument('--out', type=Path, required=True)
    args = p.parse_args(); cb.BASE = load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1'
    globals()[args.cmd](args.out)
