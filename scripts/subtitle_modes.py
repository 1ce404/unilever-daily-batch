"""Two approved native caption routes; no resource writes or video generation."""
import copy
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from subtitle_size import is_main_caption

POLICY = Path(__file__).resolve().parents[1]/'config/subtitle-modes-policy.json'


def policy_for_product(pid, library=None):
    if not POLICY.exists():return None
    p=json.loads(POLICY.read_text())
    if pid not in p['product_ids'] or pid in p['excluded_product_ids']:return None
    if library is not None:
        live={s['id']:s for s in library}
        p['categories']={k:[copy.deepcopy(live[s['id']]) for s in rows if s['id'] in live] for k,rows in p['categories'].items()}
        if any(not rows for rows in p['categories'].values()):
            raise RuntimeError('当前字幕库缺少双路线必要类别；不得恢复已删除资源')
    return p


def live_policy_for_product(pid,request):
    if not policy_for_product(pid):return None
    rows=[]
    for skip in range(0,5000,100):
        data=request('GET','/resource/subtitle-style-v2?limit=100&skip='+str(skip),tries=1)
        page=data if isinstance(data,list) else data.get('items',[]);rows.extend(page)
        if len(page)<100:break
    else:raise RuntimeError('字幕库分页超出核验上限')
    return policy_for_product(pid,rows)


def mode_for_brief(brief):
    mode=(brief.get('production_plan') or {}).get('subtitle_mode') or brief.get('subtitle_mode') or 'mixed'
    if mode not in ('mixed','uniform'):raise ValueError('字幕路线只能是mixed或uniform')
    return mode


def category_counts(n, weights):
    if n<1:raise ValueError('Batch size must be positive')
    total=sum(weights.values());counts={k:n*w//total for k,w in weights.items()}
    order=sorted(weights,key=lambda k:-(n*weights[k]%total))
    for k in order[:n-sum(counts.values())]:counts[k]+=1
    return counts


def category_schedule(n, weights):
    counts=category_counts(n,weights)
    tickets=[((i+.5)/count,k) for k,count in counts.items() for i in range(count)]
    return [k for _,k in sorted(tickets)]


def ordinal(key):
    m=re.search(r'-V(\d+)$',key)
    if not m or int(m[1])<1:raise ValueError('需要稳定的brief-V编号来分配字幕：'+key)
    return int(m[1])-1


def apply_script(script,policy):
    result=copy.deepcopy(script);ids=[s['id'] for rows in policy['categories'].values() for s in rows]
    result.setdefault('config',{}).setdefault('subtitle_style',{}).update(version='v2',style_ids=ids)
    for s in result.get('segments',[]):
        if isinstance(s.get('subtitle_style'),dict):s['subtitle_style'].update(version='v2',style_ids=ids)
    return result


def script_issues(script,policy):
    allowed={s['id'] for rows in policy['categories'].values() for s in rows};c=(script.get('config') or {}).get('subtitle_style') or {}
    errors=[]
    if c.get('version')!='v2' or not c.get('style_ids') or not set(c['style_ids']).issubset(allowed):errors.append('主字幕未绑定当前双路线V2候选')
    for s in script.get('segments',[]):
        ids=(s.get('subtitle_style') or {}).get('style_ids') or []
        if not set(ids).issubset(allowed):errors.append('分段字幕含当前库外或未允许资源：'+str(s.get('id')))
    return errors


def captions(draft):
    return sorted([c for c in draft.get('clips',[]) if is_main_caption(c)],key=lambda c:(c.get('from',0),c['id']))


def semantic_groups(cues,brief):
    explicit=brief.get('subtitle_groups')
    if explicit:
        byid={c['id']:c for c in cues};flat=[i for g in explicit for i in g['clip_ids']]
        if len(flat)!=len(set(flat)) or set(flat)!=set(byid):raise RuntimeError('人工语义分组须不重不漏覆盖全部主字幕')
        return [(str(g['id']),[byid[i] for i in g['clip_ids']]) for g in explicit]
    groups=defaultdict(list)
    for c in cues:
        m=re.match(r'^s(.+?)-\d+$',c['id'])
        if not m:raise RuntimeError('此字幕ID无法证明完整语义段；先在brief.subtitle_groups登记完整句的clip_ids，不按屏随机换款')
        groups[m[1]].append(c)
    return list(groups.items())


def apply_draft(draft,policy,brief,key):
    policy=copy.deepcopy(policy)
    exclusion=brief.get('subtitle_style_exclusions') or {}
    if exclusion:
        if not exclusion.get('user_note'):raise RuntimeError('Subtitle exclusions need current user instruction')
        forbidden=set(exclusion.get('ids') or [])
        policy['categories']={kind:[row for row in rows if row['id'] not in forbidden] for kind,rows in policy['categories'].items()}
        if not policy['categories'].get('black'):raise RuntimeError('No permitted basic subtitle styles remain')
    result=copy.deepcopy(draft);cues=captions(result);mode=mode_for_brief(brief);n=ordinal(key)
    if not cues:raise RuntimeError('没有可配置的主字幕')
    if any(c['component']!='SubtitleV2Clip' for c in cues):raise RuntimeError('双路线需原生V2主字幕；不猜测转换旧字幕坐标')
    assignment=dict(mode=mode,video_key=key,groups=[])
    style_offset=sum(map(ord,key.rsplit('-V',1)[0]))
    if mode=='uniform':
        schedule=category_schedule(max(1,int(brief.get('quantity') or 1)),{k:v for k,v in policy['uniform_weights'].items() if policy['categories'].get(k)})
        kind=schedule[n%len(schedule)];row=policy['categories'][kind][(n+style_offset)%len(policy['categories'][kind])]
        targets=[('whole',cues,kind,row)];assignment.update(category=kind,batch_target_counts=category_counts(len(schedule),policy['uniform_weights']))
    else:
        groups=semantic_groups(cues,brief);kinds={gid:'black' for gid,_ in groups}
        duration=lambda cs:sum(c.get('durationInFrames',0) for c in cs)
        total=sum(duration(cs) for _,cs in groups)
        marked=[(gid,cs) for gid,cs in groups if any('【' in c['props'].get('text','') for c in cs)]
        explicit=set(map(str,(brief.get('production_plan') or {}).get('subtitle_color_groups',[])))
        eligible=[(gid,cs) for gid,cs in groups if gid in explicit or (gid,cs) in marked]
        # Conservative point accents, not a70/20/10 rule inside the video.
        if len(groups)>=5:
            for gid,cs in sorted(eligible,key=lambda x:duration(x[1])):
                if duration(cs)<total/4:kinds[gid]='color';break
        if len(groups)>=3:
            candidates=[(i,gid,cs) for i,(gid,cs) in enumerate(groups) if kinds[gid]=='black' and duration(cs)<total/3]
            if candidates and policy['categories'].get('blue'):
                _,gid,_=min(candidates,key=lambda x:abs(x[0]-(len(groups)-1)/2));kinds[gid]='blue'
        while sum(duration(cs) for gid,cs in groups if kinds[gid]=='black')<=total/2:
            changed=next((gid for gid,_ in groups if kinds[gid]!='black'),None)
            if changed is None:break
            kinds[changed]='black'
        targets=[]
        for i,(gid,cs) in enumerate(groups):
            kind=kinds[gid];rows=policy['categories'][kind];row=rows[(style_offset+n+(0 if kind=='black' else i))%len(rows)]
            targets.append((gid,cs,kind,row))
    for gid,cs,kind,row in targets:
        for c in cs:
            c['props']['style']=copy.deepcopy(row['style'])
            c['props']['highlight_style']={'fill':'#ffde00'} if kind=='black' else None
            if kind!='black':c['props']['text']=re.sub(r'【([^【】]*)】',r'\1',c['props'].get('text',''))
        assignment['groups'].append(dict(id=gid,clip_ids=[c['id'] for c in cs],category=kind,resource_id=row['id'],name=row['name']))
    errors=draft_issues(result,policy,mode)
    if errors:raise RuntimeError('；'.join(errors))
    return result,assignment


def inspect(draft,policy):
    cues=captions(draft);times=Counter();styles=[];unknown=[]
    for c in cues:
        match=next(((kind,s) for kind,rows in policy['categories'].items() for s in rows if s['style']==c['props'].get('style')),None)
        if not match:unknown.append(c['id']);continue
        kind,row=match;times[kind]+=c.get('durationInFrames',0);styles.append(row['id'])
    return dict(category_frames=dict(times),resource_ids=sorted(set(styles)),unknown_captions=unknown,captions=len(cues),
                uniform_category=next(iter(times)) if len(times)==1 and len(set(styles))==1 else None)


def draft_issues(draft,policy,mode):
    cues=captions(draft);facts=inspect(draft,policy);errors=[]
    if not cues:return ['没有主字幕可核对双路线']
    if any(c['component']!='SubtitleV2Clip' for c in cues):errors.append('双路线主字幕不是原生V2')
    if facts['unknown_captions']:errors.append('实际字幕含当前候选外的底样式')
    if mode=='uniform' and len(facts['resource_ids'])!=1:errors.append('uniform路线主字幕未整条同款')
    if mode=='mixed':
        times=facts['category_frames']
        if times.get('black',0)<=sum(times.values())/2:errors.append('mixed路线黑白基础未占主导')
    for c in cues:
        allowed=any(c['props'].get('style')==s['style'] for s in policy['categories']['black'])
        if not allowed and c['props'].get('highlight_style'):errors.append('蓝底或彩色字幕被额外加黄')
    return errors


def batch_issues(brief,videos,cfg):
    pid=((cfg.get('products') or {}).get(brief.get('product_key')) or {}).get('clipo_product_id');policy=policy_for_product(pid)
    if not policy:return []
    if len(videos)<int(brief.get('quantity') or 1):return []
    summaries=[(v.get('quality_facts') or {}).get('subtitle_modes') for _,v in videos]
    if any(s is None for s in summaries):return ['双路线实际字幕统计不完整，不能以候选数证明已执行']
    if mode_for_brief(brief)!='uniform':return []
    actual=Counter(s.get('uniform_category') for s in summaries);target=category_counts(len(videos),policy['uniform_weights'])
    if actual.get(None):return ['uniform批次存在非整条统一或无法核实类别的成片']
    return ['uniform实际风格数量偏离约70/20/10，需核对批次分配：'+str(dict(actual))] if any(abs(actual[k]-target[k])>1 for k in target) else []
