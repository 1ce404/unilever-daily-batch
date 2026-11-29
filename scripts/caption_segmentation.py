"""Shared, native-timed main-caption partitioning and strict structural gates."""
import copy
import json
import math
import re
from pathlib import Path
from subtitle_size import is_main_caption

POLICY=Path(__file__).resolve().parents[1]/'config/caption-segmentation-policy.json'
COMMON=('力士精油香氛洗发水','力士护发精油喷雾','天然鲜花精油','鲜花精油','4D玻尿酸','忍不住','一样不少','洗发水','沐浴露','呼吸瓶','直播间','下方链接','氨基酸','神经酰胺')
PUNCT='，。！？、；：,.!?;:'

def norm(text):return re.sub(r'[^\w\u4e00-\u9fff]','',text or '')
def units(text):return sum(.5 if ord(c)<128 else 1 for c in norm(text))
def enabled(pid):return POLICY.exists() and pid in json.loads(POLICY.read_text())['product_ids']
def terms_for(pid=None,product=None,brief=None,cfg=None):
    terms=list(COMMON)
    if POLICY.exists():
        data=json.loads(POLICY.read_text())['product_terms']
        terms+=data.get(pid,[]) if pid else [t for rows in data.values() for t in rows]
    products=[product] if product else list((cfg or {}).get('products',{}).values())
    for p in products:
        terms += [p.get('full_name') or '',p.get('short_name') or '']+list(p.get('name_aliases') or [])
    terms+=list((brief or {}).get('keep_terms') or [])+list((brief or {}).get('caption_protected_terms') or [])
    terms+=list((cfg or {}).get('caption_protected_terms') or [])
    return list(dict.fromkeys(norm(t) for t in terms if isinstance(t,str) and norm(t)))

def spans(whole,terms):
    return sorted({(m.start(),m.end()) for term in terms if norm(term) for m in re.finditer(re.escape(norm(term)),whole,re.I)})

def partition(display,boundaries,terms=(),max_units=12,chunks=None,preferred=()):
    """Look ahead over all remaining text; never leave a1–2-character tail."""
    display=display.replace('\r','').replace('\n','').replace('\u2028','').replace('\u2029','')
    whole=norm(display);length=len(whole);atoms=spans(whole,terms)
    # Existing highlight spans are indivisible too; never leave dangling markers.
    atoms+= [(len(norm(display[:m.start()])),len(norm(display[:m.end()])))
             for m in re.finditer(r'【[^【】]+】',display)]
    if not whole or length<3:raise RuntimeError('主字幕全文不足3字，不能增删口播凑字或独立显示1～2字')
    cuts=sorted({0,length,*boundaries});cuts=[z for z in cuts if 0<=z<=length and not any(a<z<b for a,b in atoms)]
    if chunks is not None:
        if norm(''.join(chunks)).casefold()!=whole.casefold():raise RuntimeError('语义分屏计划改变实际口播文字')
        result=[];start=0
        for chunk in chunks:
            end=start+len(norm(chunk))
            if any(c in chunk for c in ('\n','\r','\u2028','\u2029')) or re.search(r'<br\s*/?>',chunk,re.I):raise RuntimeError('主字幕分屏计划包含换行')
            if end not in cuts or len(norm(chunk))<3:raise RuntimeError('分屏拆产品名/原生词或出现1～2字孤屏')
            result.append((start,end,chunk));start=end
        return result
    punct=set();offset=0
    for char in display:
        offset+=len(norm(char))
        if char in PUNCT:punct.add(offset)
    # Long complete names may exceed a nominal12-unit target; actual font/width
    # is checked later. The target is not permission to split a product name.
    limit=max(max_units,max((units(whole[a:b])+2 for a,b in atoms),default=0))
    best={length:(0,None)}
    for start in reversed(cuts[:-1]):
        choices=[]
        for end in cuts:
            if end-start<3 or end not in best:continue
            width=units(whole[start:end])
            if width>limit:continue
            cost=5+max(0,max_units-width)*.35+max(0,width-max_units)*12
            if end in punct or end==length:cost-=5
            if end in preferred:cost-=5
            if any(end==a or end==b for a,b in atoms):cost-=2
            if end-start<=4:cost+=2
            choices.append((cost+best[end][0],end))
        if choices:best[start]=min(choices,key=lambda x:(x[0],-x[1]))
    if 0 not in best:raise RuntimeError('没有满足产品名完整、每屏至少3字的真实边界；需按实际词级时间重排，不能硬切')
    indexes=[i for i,c in enumerate(display) if norm(c)]
    raw_cuts={0:0,length:len(display)}
    for end in cuts[1:-1]:
        left=indexes[end-1]+1;right=indexes[end];gap=display[left:right]
        # Opening quotation/highlight markers belong to the following cue.
        opening=next((i for i,c in enumerate(gap) if c in '【（([“「'),len(gap))
        raw_cuts[end]=left+opening
    result=[];start=0
    while start<length:
        end=best[start][1];result.append((start,end,display[raw_cuts[start]:raw_cuts[end]].strip()));start=end
    return result

def native_cues(tts,texts,fps,terms=(),max_units=12,chunks=None,preferred=()):
    display=''.join(texts);whole=norm(display);tokens=[];offset=0
    for item in tts.get('timeline',{}).get('items',[]):
        word=norm(item.get('text'))
        if not word:continue
        if item.get('start_ms') is None or item.get('end_ms') is None or item['end_ms']<=item['start_ms']:raise RuntimeError('缺失/无效真实词级时间，不能编造字幕切点')
        tokens.append(dict(item,a=offset,b=offset+len(word)));offset+=len(word)
    if ''.join(norm(t['text']) for t in tokens).casefold()!=whole.casefold():raise RuntimeError('真实配音词级时间与实际文案不一致')
    groups=partition(display,{t['b'] for t in tokens},terms,max_units,chunks,preferred)
    cues=[]
    for a,b,text in groups:
        selected=[t for t in tokens if t['b']>a and t['a']<b]
        if not selected or selected[0]['a']!=a or selected[-1]['b']!=b:raise RuntimeError('字幕切点落在原生配音词内部')
        start=math.floor(selected[0]['start_ms']*fps/1000);end=math.floor(selected[-1]['end_ms']*fps/1000)
        cues.append(dict(text=text,**{'from':start},durationInFrames=end-start,char_start=a,char_end=b))
    for left,right in zip(cues,cues[1:]):left['durationInFrames']=min(left['durationInFrames'],right['from']-left['from'])
    if any(c['durationInFrames']<=0 for c in cues):raise RuntimeError('真实词级时间无法形成有效单行字幕区间')
    return cues

def captions(draft):
    disabled={t['id'] for t in draft.get('tracks',[]) if t.get('enabled') is False}
    return sorted([c for c in draft.get('clips',[]) if is_main_caption(c) and c.get('trackId') not in disabled and (c.get('props') or {}).get('opacity',1)!=0],key=lambda c:(c.get('from',0),c.get('id','')))

def draft_issues(draft,terms=()):
    rows=captions(draft);out=[];offset=0;bounds=[];whole=''
    if not rows:return ['主字幕缺失，不能靠省略短句规避断句要求']
    for c in rows:
        text=(c.get('props') or {}).get('text') or '';clean=norm(text)
        if text.count('【')!=text.count('】') or re.search(r'【[^】]*【|】[^【]*】',text):out.append('主字幕高亮标记不完整：'+c['id'])
        if len(clean)<3:out.append('主字幕不足3字：'+c['id']+'「'+text+'」')
        if any(x in text for x in ('\n','\r','\u2028','\u2029')) or re.search(r'<br\s*/?>',text,re.I):out.append('主字幕含显式换行：'+c['id'])
        if c.get('durationInFrames',0)<=0:out.append('主字幕时段无效：'+c['id'])
        whole+=clean;offset+=len(clean);bounds.append(offset)
    for left,right in zip(rows,rows[1:]):
        if left.get('from',0)+left.get('durationInFrames',0)>right.get('from',0):out.append('同一时刻两条主字幕重叠：'+left['id']+'/'+right['id'])
    for a,b in spans(whole,terms):
        if any(a<cut<b for cut in bounds[:-1]):out.append('产品名/完整词组被拆屏：'+whole[a:b])
    return list(dict.fromkeys(out))

def coalesce(draft,terms=()):
    """Only merge whole existing cues, never fabricate internal word timestamps."""
    problems=draft_issues(draft,terms)
    if not problems:return copy.deepcopy(draft)
    if any('重叠' in p or '时段无效' in p for p in problems):raise RuntimeError('；'.join(problems)+'；请用该条真实词级时间重新分屏')
    rows=captions(draft)
    if not rows:raise RuntimeError('；'.join(problems))
    if any(re.search(r'<br\s*/?>',(c.get('props') or {}).get('text',''),re.I) for c in rows):raise RuntimeError('HTML换行字幕需按实际文字及真实词级时间重排')
    texts=[c['props']['text'] for c in rows];boundaries=[];offset=0
    for text in texts:offset+=len(norm(text));boundaries.append(offset)
    groups=partition(''.join(texts),boundaries,terms)
    result=copy.deepcopy(draft);replacement=[]
    for a,b,text in groups:
        indexes=[];pos=0
        for i,old in enumerate(rows):
            end=pos+len(norm(old['props']['text']))
            if end>a and pos<b:indexes.append(i)
            pos=end
        first,last=rows[indexes[0]],rows[indexes[-1]];c=copy.deepcopy(first)
        c['props']['text']=text;c['durationInFrames']=last['from']+last['durationInFrames']-first['from']
        c.update(transitionIn=None,transitionOut=None,motion=None);replacement.append(c)
    oldids={c['id'] for c in rows};result['clips']=[c for c in result['clips'] if c['id'] not in oldids]+replacement
    errors=draft_issues(result,terms)
    if errors:raise RuntimeError('；'.join(errors))
    return result

def measure_lines(draft,font):
    """Actual-font preflight estimate; native rendered-frame review remains required."""
    if not font or not font.get('file_path'):raise RuntimeError('主字幕单行宽度缺真实字体文件证据，不能假称不会折行')
    try:from PIL import ImageFont
    except ImportError:
        import site,sys
        sys.path.insert(0,site.getusersitepackages());from PIL import ImageFont
    width=draft['composition']['width'];measured=[];errors=[]
    for c in captions(draft):
        p=c['props'];size=p.get('font_size');text=re.sub(r'【([^【】]*)】',r'\1',p.get('text',''))
        if not isinstance(size,(int,float)) or size<=0:raise RuntimeError('主字幕缺实际字号')
        face=ImageFont.truetype(font['file_path'],round(size));style=p.get('style') or {}
        stroke=p.get('stroke_width') or style.get('strokeWidth') or 0
        stroke=float(stroke) if isinstance(stroke,(int,float)) else 0
        padding=p.get('padding_x');available=min(width*.84,width-2*padding) if isinstance(padding,(int,float)) else width*.84
        needed=float(face.getlength(text))+2*stroke+size*.12
        if needed>available:errors.append('主字幕实际字体宽度超单行安全范围：'+c['id']+'；保持36号，需语义重排，产品名不能硬拆')
        measured.append(dict(id=c['id'],text=text,font_size=size,text_width_px=needed,available_width_px=available))
    return dict(errors=errors,measurements=measured,rendered_frame_review_required=True)

def preflight_existing(draft,terms,fetch):
    """Dedicated maintenance entrypoints measure their actual existing font files."""
    from font_rotation import metadata
    result=dict(errors=draft_issues(draft,terms),measurements=[],rendered_frame_review_required=True)
    groups={}
    for clip in captions(draft):
        p=clip['props'];url=p.get('font_url');name=p.get('font_family')
        if not url or not name:raise RuntimeError('主字幕单行预检缺现有真实字体/文件，不能假称可容纳')
        groups.setdefault((url,name),[]).append(clip)
    for (url,name),clips in groups.items():
        face=metadata(dict(id=name,url=url,name=name),''.join(c['props']['text'] for c in clips),fetch)
        if face['missing_chars']:raise RuntimeError('主字幕现有字体缺字，需先修订字体')
        report=measure_lines(dict(draft,clips=clips),face)
        result['errors']+=report['errors'];result['measurements']+=report['measurements']
    if result['errors']:raise RuntimeError('；'.join(result['errors']))
    result['actual_signature']=signature(draft)
    return result

def signature(draft):
    return {c['id']:(c.get('from'),c.get('durationInFrames'),c.get('trackId'),c.get('props',{}).get('text')) for c in captions(draft)}
