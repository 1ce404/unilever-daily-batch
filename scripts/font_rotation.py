"""Live font coverage, one main-caption family per video, stable batch rotation."""
import copy
import hashlib
import json
import re
import site
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

from subtitle_size import is_main_caption

POLICY=Path(__file__).resolve().parents[1]/'config/font-rotation-policy.json'
CACHE=Path.home()/'.cache/clipo-native-fonts'


def enabled(pid):
    return POLICY.exists() and pid in json.loads(POLICY.read_text())['product_ids']


def object_path(url):return urlparse(url or '').path


def metadata(row,text,fetch,cache=CACHE):
    try:
        from PIL import ImageFont
    except ImportError:
        sys.path.insert(0,site.getusersitepackages())
        from PIL import ImageFont
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    url=row.get('url')
    if not url:raise RuntimeError('字体缺实际文件地址：'+row.get('name',''))
    key=hashlib.sha256((row['id']+'|'+object_path(url)).encode()).hexdigest()
    path=cache/(key+'.font')
    if not path.exists():fetch(url,path)
    font=ImageFont.truetype(str(path),36);raw_family,native_style=font.getname()
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    family_valid=isinstance(raw_family,str) and raw_family.strip().casefold() not in ('','none') and bool(re.search(r'\w',raw_family))
    native_family=raw_family if family_valid else row['name']
    family_identity=re.sub(r'[\W_]+','',native_family).casefold() if family_valid else 'file:'+digest
    text=re.sub(r'[【】]','',text)
    chars=sorted({c for c in text if not c.isspace() and unicodedata.category(c) not in ('Cf','Cc')})
    missing_mask=font.getmask('\U0010ffff');missing_shape=(missing_mask.size,bytes(missing_mask))
    missing=[]
    for char in chars:
        mask=font.getmask(char)
        if (mask.size,bytes(mask))==missing_shape:missing.append(char)
    return dict(row,native_family=native_family,native_style=native_style,family_identity=family_identity,
                native_family_decoded=family_valid,file_sha256=digest,file_path=str(path),missing_chars=missing)


def live_candidates(request,fetch,text,preferred_ids=(),cache=CACHE):
    rows=[]
    for skip in range(0,5000,100):
        data=request('GET','/resource/font?limit=100&skip='+str(skip),tries=1)
        page=data if isinstance(data,list) else data.get('items',[]);rows.extend(page)
        if len(page)<100:break
    else:raise RuntimeError('字体资源分页超出核验上限')
    byid={r['id']:r for r in rows};order=list(dict.fromkeys(list(preferred_ids)+list(byid)))
    policy=json.loads(POLICY.read_text()) if POLICY.exists() else dict(min_candidates=5,max_candidates=10)
    valid=[];families=set();diagnostics=[]
    for rid in order:
        if rid not in byid:continue  # Deleted IDs are not restored or silently treated as a fallback font.
        item=metadata(byid[rid],text,fetch,cache)
        diagnostics.append({k:item[k] for k in ('id','name','native_family','file_sha256','missing_chars')})
        family=item['family_identity']
        if item['missing_chars'] or family in families:continue
        families.add(family);valid.append(item)
        if len(valid)>=policy['max_candidates']:break
    if not valid:raise RuntimeError('当前字体均不能完整显示本条主字幕，需合格字体，不生成方框/缺字凑数')
    return valid,dict(candidates=len(valid),shortfall=max(0,policy['min_candidates']-len(valid)),fonts_checked=diagnostics,
                      candidate_families=[f['native_family'] for f in valid],candidate_identities=[f['family_identity'] for f in valid])


def apply_script(script,candidates):
    d=copy.deepcopy(script);ids=[f['id'] for f in candidates]
    d.setdefault('config',{}).setdefault('subtitle_style',{})['font_ids']=ids
    for s in d.get('segments',[]):
        if isinstance(s.get('subtitle_style'),dict):s['subtitle_style']['font_ids']=ids
    return d


def script_issues(script,candidates):
    ids={f['id'] for f in candidates};main=(script.get('config') or {}).get('subtitle_style') or {};out=[]
    if set(main.get('font_ids') or [])!=ids:out.append('主字幕实际字体候选写回不一致')
    for s in script.get('segments',[]):
        other=(s.get('subtitle_style') or {}).get('font_ids') or []
        if not set(other).issubset(ids):out.append('分段主字幕字体越出当前合格候选')
    return out


def choose(candidates,brief,key,previous=None):
    explicit=brief.get('main_font_id')
    if explicit and not brief.get('main_font_note'):raise RuntimeError('单条字体例外需要用户原话记录')
    if explicit and int(brief.get('quantity') or 1)>1:raise RuntimeError('单条指定字体不能扩大为整批；先记录该单条的包装例外范围')
    rid=explicit or (previous or {}).get('resource_id')
    if rid:
        match=next((f for f in candidates if f['id']==rid),None)
        if not match:raise RuntimeError('本条已指定/分配字体已删除或不能覆盖当前文案，需重新核定：'+rid)
        return match
    match=re.search(r'-V(\d+)$',key)
    if not match or int(match[1])<1:raise RuntimeError('字体轮换需要稳定的brief-V编号')
    seed=sum(map(ord,key[:match.start()]));index=(seed+int(match[1])-1)%len(candidates)
    return candidates[index]


def apply_draft(draft,font):
    d=copy.deepcopy(draft)
    for c in d.get('clips',[]):
        if is_main_caption(c):c['props'].update(font_family=font['name'],font_url=font['url'])
    return d


def signature(draft):
    return {c['id']:(c.get('props',{}).get('font_family'),object_path(c.get('props',{}).get('font_url')))
            for c in draft.get('clips',[]) if is_main_caption(c)}


def inspect(draft):
    values=list(signature(draft).values());families=sorted({v[0] for v in values if v[0]});paths=sorted({v[1] for v in values if v[1]})
    return dict(font_families=families,file_paths=paths,caption_count=len(values),uniform=bool(values) and len(families)==1 and len(paths)==1 and all(v[0] and v[1] for v in values))


def draft_issues(draft,font=None):
    facts=inspect(draft);out=[]
    if not facts['uniform']:out.append('主字幕片内字体不一致或缺实际字体文件')
    if font and (facts['font_families']!=[font['name']] or facts['file_paths']!=[object_path(font['url'])]):out.append('主字幕实际字体与本条分配不一致')
    return out


def assignment(font,report):
    return dict(resource_id=font['id'],font_family=font['name'],native_family=font['native_family'],
                native_identity=font.get('family_identity') or font['native_family'].casefold(),
                file_path=object_path(font['url']),file_sha256=font['file_sha256'],
                candidate_families=report.get('candidate_families') or [f['native_family'] for f in report['fonts_checked'] if not f['missing_chars']],
                candidate_identities=report.get('candidate_identities') or [f['native_family'].casefold() for f in report['fonts_checked'] if not f['missing_chars']],candidate_shortfall=report['shortfall'])


def batch_issues(brief,videos,cfg):
    pid=((cfg.get('products') or {}).get(brief.get('product_key')) or {}).get('clipo_product_id')
    if not enabled(pid) or len(videos)<int(brief.get('quantity') or 1):return []
    used=[];candidate_counts=[];candidate_sets=[]
    for _,v in videos:
        facts=(v.get('quality_facts') or {}).get('font_rotation');a=v.get('font_rotation_assignment')
        if not facts or not a:return ['字体实际使用记录不完整，不能以候选数证明已轮换']
        if not facts['uniform'] or facts['font_families']!=[a['font_family']] or facts['file_paths']!=[a['file_path']]:return ['字体轮换记录与实际字幕文件不符']
        family_set=tuple(sorted(set(a.get('candidate_identities') or [f.casefold() for f in a['candidate_families']])))
        used.append(a.get('native_identity') or a['native_family'].casefold());candidate_counts.append(len(family_set));candidate_sets.append(family_set)
    if brief.get('main_font_id') and brief.get('main_font_note') and int(brief.get('quantity') or 1)==1:return []
    required=min(len(videos),min(candidate_counts or [1]))
    if len(set(used))<required:return ['整批实际字体家族只用%d种，本批应轮换至少%d种；核对分配与真实文件'%(len(set(used)),required)]
    counts=[used.count(f) for f in set(used)]
    return ['同批字体使用过于集中，需按实际记录调整轮换'] if len(set(candidate_sets))==1 and counts and max(counts)-min(counts)>1 else []
