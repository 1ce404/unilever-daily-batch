"""Apply the authorized shared audiovisual semantic rule to current SKU prompts.

Preserve product-specific facts, exceptions, voices, CTA, covers, size and position.
No existing script/cut/material writes and no generation or render calls.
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

HEADER = '### 共用音画语义匹配（用户2026-11-29确认）'
TYPES = ('video_script_create', 'video_script_rewrite', 'video_cut_review')
REVIEW_ITEM = '5. 音画语义不匹配：同期画面与口播的产品、动作、质地、使用阶段或结果存在明确矛盾，或前后动作顺序与脚本矛盾。按下方“共用音画语义匹配”逐项核对实际画面与声音，不仅核对标签或素材描述。'


def revise(text, kind):
    text = re.sub(r'\n*' + re.escape(HEADER) + r'\n.*?(?=\n#{1,3} |\Z)', '', text, flags=re.S)
    # The common four-item reviewer explicitly limits failure conditions. Make
    # semantic mismatch an actual fifth item, not an unrelated trailing wish.
    if kind == 'video_cut_review' and '【通用审核标准｜所有产品适用】' in text and REVIEW_ITEM not in text:
        marker = '\n每个不通过问题都要写明：'
        if marker not in text:
            raise RuntimeError('Common reviewer format changed; inspect before editing')
        text = text.replace(marker, '\n' + REVIEW_ITEM + '\n' + marker, 1)
    block = [HEADER,
             '- 本条音画语义要求与原有产品信息、字幕、故障及其他质量要求同时生效；保留当前SKU、已审brief的更具体限制和明确例外，不把其他品线的限制搬入本产品。',
             '- 按实际口播的完整语义段核对同期画面：产品/款式/规格、动作、质地、使用阶段和结果应对应，前后步骤应与脚本相符。除脚本明确的回忆或场景切换外，不出现已完成步骤倒回去且与讲解矛盾的情况。',
             '- 素材标签、名称和检索描述只作为选片线索，不能代替查看实际画面。声音清晰、字幕同步、标签命中也不等于语义已经匹配。',
             '- 场景/香氛/情绪类描述可使用本产品已审的相关场景或氛围镜头，允许合理转场；不机械要求每个词有具象镜头，不把装饰性画面当成功效实测证据。']
    if kind == 'video_script_create':
        block += ['- 为每个语义段说明本句要表达的产品、动作/状态、阶段/结果及对应画面，再选择符合要求的实际素材。产品外观、质地或成分示意等选择仍服从本SKU已有规则。',
                  '- 没有匹配素材时先查找现有合格素材，再在该SKU和本次任务允许范围内补充；仍不足则列为素材缺项。不得用无关或明确矛盾的画面凑数，不擅改已审口播迁就不匹配素材。素材补充不豁免既有人审和数量授权。']
    elif kind == 'video_script_rewrite':
        block += ['- 改写保持已确定的产品范围、动作、质地、使用阶段/结果及前后因果，不把洗澡改成换衣等会改变画面需求的表达。',
                  '- 改写若确实改变画面需求，应重新匹配并检查素材；不能继续沿用旧镜头却声称音画一致，也不能新增未经确认的功效、规格或使用动作。']
    else:
        block += ['- 这是独立有效的审核项目：既检查每个完整语义段的同期画面，也检查相邻片段的动作顺序；检查实际可见可听内容，不根据素材描述猜测画面。',
                  '- 确认不匹配时输出具体起止时间、该段实际口播、实际画面、不对应或矛盾的原因及对应标准；不要只写“音画不匹配”。',
                  '- 对短暂转场、已审相关氛围画面、无法从视频确认的细节，不凭猜测判错；需要更细SKU事实而当前标准不足时明确待核实，不补编产品限制。']
    return text.rstrip() + '\n\n' + '\n'.join(block)


def plan(out):
    rows = json.loads((out / 'platform-before.json').read_text())
    if len(rows) != 51 or len({r['product_id'] for r in rows}) != 51:
        raise RuntimeError('Expected51 current products')
    changes, diff = [], []
    for row in rows:
        prompts = {p['prompt_type']:p.get('prompt') or '' for p in row['prompts']}
        for kind in TYPES:
            before = prompts[kind]
            after = revise(before, kind)
            changes.append(dict(product_id=row['product_id'], type=kind, before=before, after=after))
            diff.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=row['product_id']+'/'+kind+':before',tofile=row['product_id']+'/'+kind+':after'))
    value = dict(authorization='好的，你直接提交吧（仅当前共性问题：音画匹配）', products=rows, changes=changes)
    save(out/'plan.json',value)
    save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)))
    (out/'proposed.diff').write_text(''.join(diff))
    print('PLAN:51 products,153 creation/rewrite/review prompt edits;0 old scripts/cuts/materials/renders changed',flush=True)


def apply(out):
    value=json.loads((out/'plan.json').read_text())
    receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:
        raise RuntimeError('Exact recent plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts'
        live={p['prompt_type']:p.get('prompt') or '' for p in cb.api('GET',path,tries=1)}
        original={p['prompt_type']:p.get('prompt') or '' for p in row['prompts']}
        changes=[c for c in value['changes'] if c['product_id']==pid]
        wanted=dict(original,**{c['type']:c['after'] for c in changes})
        if set(live)!=set(original) or any(live[k] not in (original[k],wanted[k]) for k in original):
            raise RuntimeError('Concurrent prompt edit:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:
                save(out/'intents'/(pid+'-'+c['type']+'.json'),c)
                cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p.get('prompt') or '' for p in after}!=wanted:
            raise RuntimeError('Full prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('AV semantic rule verified:%d/51 products'%i,flush=True)
    save(out/'completion.json',dict(products_verified=51,prompt_updates=153,types=list(TYPES),
         existing_scripts_changed=0,existing_cuts_changed=0,materials_changed=0,renders=0,github_pushes=0))
    print('COMPLETE:shared audiovisual semantics aligned across51 product prompt sets',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['plan','apply']);p.add_argument('--out',required=True)
    args=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1'
    globals()[args.cmd](Path(args.out))
