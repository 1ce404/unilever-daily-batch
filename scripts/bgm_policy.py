"""Current user BGM category ownership; no broad brand override or historic song pin."""
import json
from pathlib import Path
from urllib.parse import quote,unquote,urlparse

POLICY=Path(__file__).resolve().parents[1]/'config/bgm-category-policy.json'
DEFAULT=['7月','快节奏电商（快消）','清扬专属bgm','电商促销-快节奏']
QINGYANG=['7月','快节奏电商（快消）','清扬专属bgm']
HC=['7月','奥妙五星香护洗衣液','氛围感bgm','氛围感3.0','温柔vlog（家清、美妆、vlog）']
MKT=['氛围感3.0','温柔vlog（家清、美妆、vlog）','奥妙五星香护洗衣液']

def rule_for(pid):
    return json.loads(POLICY.read_text()).get('products',{}).get(pid) if POLICY.exists() else None

def rows(data):return data if isinstance(data,list) else data.get('items',[])

def override(brief):
    value=(brief or {}).get('bgm_override') or {}
    if value and (not value.get('user_note') or bool(value.get('ids'))==bool(value.get('categories'))):
        raise RuntimeError('BGM任务例外须记录用户原话，并且只指定歌曲ID或分类其中一种')
    return value

def categories(rule,brief=None):
    special=override(brief)
    if special:return special.get('categories') or []
    if rule.get('preferred_categories'):
        return rule['allowed_categories'] if (brief or {}).get('bgm_fallback_reason') else rule['preferred_categories']
    return rule['allowed_categories']

def live_categories(rule,request,brief=None):
    selected=categories(rule,brief)
    present={x['catalog'] for x in rows(request('GET','/resource/bgm/catalog',tries=1)) if x.get('count',0)>0}
    missing=set(selected)-present
    if missing:raise RuntimeError('BGM指定分类缺失或为空，不擅自扩库：'+','.join(sorted(missing)))
    return selected

def live_pool(rule,request,brief=None):
    selected=live_categories(rule,request,brief);found={}
    ids=override(brief).get('ids') or []
    if ids:
        for skip in range(0,5000,100):
            page=rows(request('GET','/resource/bgm?limit=100&skip='+str(skip),tries=1))
            found.update({x['id']:x for x in page if x['id'] in ids and x.get('url')})
            if set(found)==set(ids):return sorted(found.values(),key=lambda x:x['id']),[]
            if len(page)<100:break
        raise RuntimeError('用户指定BGM不存在或已删除，不恢复旧资源')
    for category in selected:
        for skip in range(0,5000,100):
            data=request('GET','/resource/bgm?catalog='+quote(category)+'&limit=100&skip='+str(skip),tries=1)
            page=rows(data)
            for item in page:
                if category not in item.get('categories',[]):raise RuntimeError('BGM分类返回不一致：'+category)
                if item.get('url'):found[item['id']]=item
            if len(page)<100:break
        else:raise RuntimeError('BGM分页超过上限')
    if not found:raise RuntimeError('指定分类没有可用BGM，不复用历史固定曲目')
    return sorted(found.values(),key=lambda x:x['id']),selected

def pin(script,rule,request,brief=None):
    cats=live_categories(rule,request,brief);bgm=script.setdefault('config',{}).setdefault('bgm',{})
    ids=override(brief).get('ids') or []
    if ids:
        live_pool(rule,request,brief);bgm['mode']='ids';bgm.setdefault('props',{}).update(categories=[],ids=list(ids));return script
    bgm['mode']='category';bgm.setdefault('props',{}).update(categories=list(cats),ids=[])
    return script

def script_issues(script,rule,brief=None):
    bgm=(script.get('config') or {}).get('bgm') or {};p=bgm.get('props') or {}
    ids=override(brief).get('ids') or []
    if ids:return [] if bgm.get('mode')=='ids' and set(p.get('ids') or [])==set(ids) and not p.get('categories') else ['BGM未按本次用户指定歌曲配置']
    if bgm.get('mode')!='category' or set(p.get('categories') or [])!=set(categories(rule,brief)) or p.get('ids'):
        return ['BGM分类未按本SKU当前规则配置，或残留旧固定歌曲ID']
    return []

def source(url):return unquote(urlparse(url or '').path)
def music_clips(draft):
    return [c for c in draft.get('clips',[]) if c.get('component')=='AudioClip' and str(c.get('trackId','')).lower() in ('audio','bgm','background_music','background-music')]

def signature(draft):
    return {c['id']:[source(c.get('props',{}).get('src')),c.get('from'),c.get('durationInFrames'),c.get('props',{}).get('startFrom'),c.get('props',{}).get('volume')] for c in music_clips(draft)}

def inspect(draft,rule,request,brief=None):
    pool,cats=live_pool(rule,request,brief);indexed={source(x['url']):x for x in pool};clips=music_clips(draft);errors=[];actual=[]
    if not clips:errors.append('缺实际BGM轨道，不能以分类候选当作已配置')
    for clip in clips:
        item=indexed.get(source(clip.get('props',{}).get('src')))
        if not item:errors.append('实际BGM不在本SKU当前指定分类中：'+clip['id'])
        else:actual.append(dict(clip_id=clip['id'],resource_id=item['id'],name=item['name'],categories=item.get('categories',[])))
    return dict(errors=errors,selected_categories=cats,candidate_count=len(pool),actual=actual,actual_signature=signature(draft),fallback_reason=(brief or {}).get('bgm_fallback_reason'))

def preflight(draft,pid,request,brief=None):
    rule=rule_for(pid)
    if not rule:return None
    report=inspect(draft,rule,request,brief)
    if report['errors']:raise RuntimeError('；'.join(report['errors']))
    return report

def catalog_rule(row):
    pid=row['product_id'];refs=row['refs'];keys={r.get('key') for r in refs};groups={r.get('group') for r in refs}
    if pid=='6ad5a00843d91170f3d22588':line='清扬caliber（官方旗舰店/控油蓬松）';allowed=['清扬专用'];preferred=[]
    elif 'qingyang' in groups:line='清扬Core/Cyber';allowed=QINGYANG;preferred=[]
    elif keys & {'cf_xiaoxiang_mumian','cf_xiaoxiang_tanxiang'}:line='HC-MKT';allowed=list(dict.fromkeys(MKT+DEFAULT));preferred=MKT
    elif 'hc' in groups:line='HC逛逛';allowed=HC;preferred=[]
    else:line='其余SKU';allowed=DEFAULT;preferred=[]
    return dict(line=line,allowed_categories=list(allowed),preferred_categories=list(preferred))
