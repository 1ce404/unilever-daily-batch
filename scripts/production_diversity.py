"""Actual whole-video material/packaging diversity, with reviewed visual grouping."""
import collections,hashlib,json,math
from pathlib import Path
from urllib.parse import unquote,urlparse
POLICY=Path(__file__).resolve().parents[1]/'config/production-diversity-policy.json'
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def enabled(pid):return POLICY.exists() and pid in json.loads(POLICY.read_text())['product_ids']
def source(url):return unquote(urlparse(url or '').path)
def required(quantity):
    minimum=json.loads(POLICY.read_text()).get('minimum_variants',4) if POLICY.exists() else 4
    return min(minimum,max(1,int(quantity)))
def concentration_limit(quantity):return math.ceil(int(quantity)/required(quantity))

def opening_reuse(brief):
    rule=brief.get('opening_reuse_authorization') or {}
    if not rule:return None
    if rule.get('by')!='用户' or not rule.get('user_note') or rule.get('brief_id')!=brief.get('brief_id') or not rule.get('visual_group'):
        raise RuntimeError('共用开头例外须用户原话、本次brief及实际指定视觉组，不接受全SKU永久放开')
    maximum=rule.get('max_uses',int(brief['quantity']))
    if type(maximum) is not int or not 1<=maximum<=int(brief['quantity']):raise RuntimeError('共用开头例外数量超本次排期')
    return dict(rule,max_uses=maximum)

def shots(d):
    return sorted([c for c in d.get('clips',[]) if c.get('trackId') in ('main','intro','opening','outro','ending','prelude')],key=lambda c:(c.get('from',0),c.get('id','')))

def runs(d):
    result=[]
    for c in shots(d):
        p=c.get('props') or {};identity=source(p.get('src')) or ('native:'+digest(p.get('code'))) if p.get('src') or p.get('code') else ''
        item=dict(source=identity,start=p.get('startFrom',0),duration=c.get('durationInFrames',0),at=c.get('from',0),rate=p.get('playbackRate',1),clip_ids=[c['id']],loop=bool(p.get('loop')))
        prev=result[-1] if result else None
        if prev and identity==prev['source'] and item['rate']==prev['rate'] and item['at']==prev['at']+prev['duration'] and abs(item['start']-(prev['start']+prev['duration']*prev['rate']))<.01 and not item['loop'] and not prev['loop']:
            prev['duration']+=item['duration'];prev['clip_ids']+=item['clip_ids']
        else:result.append(item)
    return result

def draft_issues(d):
    rows=runs(d);out=[];seen={}
    if not rows:return ['没有可核实的主素材画面']
    for row in rows:
        if not row['source']:out.append('主素材缺实际来源：'+','.join(row['clip_ids']))
        elif row['source'] in seen:out.append('单片反复使用相同源素材：'+seen[row['source']]+'/'+','.join(row['clip_ids']))
        seen[row['source']]=','.join(row['clip_ids'])
        if row['loop']:out.append('主素材循环重复播放：'+','.join(row['clip_ids']))
    return out

def read_review(brief):
    ref=brief.get('diversity_review') or {};path=Path(ref.get('path') or '')
    if not path.is_absolute() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=ref.get('sha256'):raise RuntimeError('需先保存并核实整组素材视觉分组与分配计划；缺失/变更，先不生产')
    review=json.loads(path.read_text())
    if not review.get('reviewer') or not review.get('visual_review_note') or not review.get('source_groups'):raise RuntimeError('视觉分组须实际预览并记录依据，不能按ID/标签猜相似')
    evidence=review.get('evidence') or []
    if not evidence:raise RuntimeError('素材视觉分组缺实际预览证据')
    for ref in evidence:
        path=Path(ref.get('path') or '')
        if not path.is_absolute() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=ref.get('sha256'):raise RuntimeError('素材视觉预览证据缺失或已变更')
    return review

def distribution_issues(records,quantity,opening_exception=None):
    if not records:return ['缺整组差异化记录']
    need=required(quantity);limit=concentration_limit(quantity);out=[]
    for field,label in [('opening_group','开头'),('ending_group','结尾'),('body_signature','正文用料组合'),('packaging_signature','包装搭配')]:
        values=[r.get(field) for r in records]
        if any(not x for x in values):out.append(label+'差异记录不完整');continue
        counts=collections.Counter(values)
        if field=='opening_group' and opening_exception:
            for group,count in counts.items():
                cap=opening_exception['max_uses'] if group==opening_exception['visual_group'] else limit
                if count>cap:out.append('开头使用次数超出本次明确例外/默认上限：'+str(group))
        else:
            if max(counts.values())>limit:out.append(f'{label}过度集中：同款{max(counts.values())}条，本组均衡上限{limit}条')
            if len(records)>=quantity and len(counts)<need:out.append(f'{label}实质变化仅{len(counts)}种，至少需{need}种')
    sequences=[r.get('whole_signature') for r in records]
    if any(not x for x in sequences):out.append('整片主画面序列记录不完整')
    elif len(sequences)!=len(set(sequences)):out.append('同brief有整条画面组合照搬，不能仅靠包装或换字算不同成片')
    return out

def effective_quantity(brief):
    from checked_batch_authorization import permits_checked_batch
    if permits_checked_batch(brief):return int(brief['quantity'])
    from demo_authorization import permits_preview
    return 1 if permits_preview(brief) else int(brief['quantity'])

def plan_issues(brief,pid):
    if not enabled(pid):return []
    try:review=read_review(brief);exception=opening_reuse(brief)
    except RuntimeError as e:return [str(e)]
    if review.get('material_shortage'):return ['素材不足：'+str(review['material_shortage'])+'；先确认是否AI补素材，不靠重复凑数或直接补产']
    plan=review.get('videos') or {};q=effective_quantity(brief);records=[]
    if q == 1 and effective_quantity(brief) != int(brief['quantity']) and set(plan) != {brief['brief_id']+'-V01'}:
        return ['单条demo许可仅支持当前brief的V01计划']
    if len(plan)!=q:return ['需先为排期全部%d条记录开头、正文、结尾及包装分配；现%d条'%(q,len(plan))]
    for key,row in plan.items():
        groups=row.get('visual_groups') or []
        if not groups or len(groups)!=len(set(groups)):return ['计划内相同/近似画面重复或分组缺失：'+key]
        if not set(groups)<=set(review['source_groups'].values()):return ['计划使用了尚无实际预览来源的视觉组：'+key+'；先核实素材缺口，不虚构候选凑数']
        records.append(dict(opening_group=groups[0],ending_group=groups[-1],body_signature=digest(groups[1:-1] or groups),whole_signature=digest(groups),packaging_signature=row.get('packaging_signature')))
    return distribution_issues(records,q,exception)

def packaging_signature(d):
    details=[]
    for c in d.get('clips',[]):
        p=c.get('props') or {};track=c.get('trackId');component=c.get('component')
        if component in ('SubtitleClip','SubtitleV2Clip') and track not in ('watermark','cover','compliance'):
            details.append(['caption',{k:p.get(k) for k in ('style','font_family','text_color','stroke_color','stroke_width','background_color','text_shadow')}])
        elif component=='RemotionClip' and track=='effect':details.append(['flower',digest(p.get('code') or '')])
        elif track in ('audio','bgm','sound_effects','sticker'):details.append([track,source(p.get('src'))])
    # Repeated subtitle cues and different IDs/timing/copy alone are not new packaging.
    return digest(sorted(set(json.dumps(x,sort_keys=True,ensure_ascii=False) for x in details)))

def actual_report(d,brief,key):
    review=read_review(brief);rows=runs(d);out=draft_issues(d);groups=[]
    for row in rows:
        group=review['source_groups'].get(row['source'])
        if not group:out.append('实际素材缺视觉分组，不能仅凭新ID当作不同画面：'+','.join(row['clip_ids']))
        groups.append(group)
    known=[g for g in groups if g]
    if len(known)!=len(set(known)):out.append('单片实际用了近似/同组画面，换ID或裁切不算去重')
    fact=dict(opening_group=groups[0] if groups else None,ending_group=groups[-1] if groups else None,body_signature=digest(groups[1:-1] or groups),whole_signature=digest(groups),packaging_signature=packaging_signature(d))
    planned=(review.get('videos') or {}).get(key)
    if not planned or planned.get('visual_groups')!=groups:out.append('实际开头/正文/结尾未落实已核分配计划：'+key)
    return dict(errors=out,facts=fact,source_runs=rows,visual_groups=groups,actual_source_signature=digest(rows),review=brief['diversity_review'])

def prepare(d,brief,v,key,st=None):
    report=actual_report(d,brief,key)
    peers=[x['production_diversity_report']['facts'] for k,x in (st.videos.items() if st else []) if k!=key and x.get('brief_id')==brief['brief_id'] and x.get('production_diversity_report') and not x.get('customer_rework_required') and x.get('stage')!='failed']
    report['errors']+=distribution_issues(peers+[report['facts']],effective_quantity(brief),opening_reuse(brief))
    if report['errors']:raise RuntimeError('；'.join(report['errors']))
    v['production_diversity_report']=report
    return report

def batch_issues(brief,videos,cfg):
    pid=((cfg.get('products') or {}).get(brief.get('product_key')) or {}).get('clipo_product_id')
    if not enabled(pid):return []
    reports=[v.get('production_diversity_report') for _,v in videos]
    if not any(reports) and not brief.get('diversity_review'):return []  # Historical deliveries are not reclassified.
    if any(r is None or r.get('errors') for r in reports):return ['整组素材/包装差异化实际记录缺失或有未解决问题']
    return distribution_issues([r['facts'] for r in reports],effective_quantity(brief),opening_reuse(brief))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['check-plan','audit']);p.add_argument('--brief',type=Path,required=True);p.add_argument('--product-id',required=True);p.add_argument('--drafts',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();b=json.loads(a.brief.read_text());errors=plan_issues(b,a.product_id);report={'plan_errors':errors}
    if a.cmd=='audit':
        if not a.drafts:p.error('audit requires --drafts (JSON map of video key to current native draft)')
        drafts=json.loads(a.drafts.read_text());reports={k:actual_report(d,b,k) for k,d in drafts.items()};errors+=[e for r in reports.values() for e in r['errors']];errors+=distribution_issues([r['facts'] for r in reports.values()],int(b['quantity']),opening_reuse(b));report['videos']=reports
    report['errors']=errors;a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2));print('Diversity PASS' if not errors else 'Diversity BLOCK',str(a.out));raise SystemExit(bool(errors))
