#!/usr/bin/env python3
"""Reflow native batch captions using cached word times, without TTS or source changes.
The original production snapshot supplies API/state/QC code; the repair has its own
exact plan, backup and idempotent receipt. Never alters the running production code.
"""
import argparse
import copy
import hashlib
import json
import re
import sys
import time
from pathlib import Path

TERMS = ('力士精油香氛洗发水', '力士护发精油喷雾', '天然鲜花精油', '4D玻尿酸')


def norm(text):
    return re.sub(r'[^\w\u4e00-\u9fff]', '', text)


def semantic_cues(tts, texts, fps, max_units=12, chunks=None, protected_terms=None):
    from caption_segmentation import native_cues, terms_for
    return [{k:v for k,v in cue.items() if k not in ('char_start','char_end')}
            for cue in native_cues(tts,texts,fps,protected_terms or terms_for(),max_units,chunks)]


def reflow(draft, tts, texts, cfg, chunks=None):
    result = copy.deepcopy(draft)
    old = [c for c in draft['clips'] if c['trackId'] == 'overlay']
    if not old or norm(''.join(c['props']['text'] for c in sorted(old, key=lambda c: c['from']))).casefold() != norm(''.join(texts)).casefold():
        raise RuntimeError('Existing subtitles and actual batch copy differ')
    native_v2=all(c.get('component')=='SubtitleV2Clip' for c in old)
    ignored=('text','text_color','style','highlight_style') if native_v2 else ('text','text_color')
    signature = lambda c: {k: v for k, v in c['props'].items() if k not in ignored}
    if any(signature(c) != signature(old[0]) for c in old):
        raise RuntimeError('Existing per-video subtitle style is not uniform')
    template = old[0]
    # Restore the actual non-highlight color, not the first cue's possible keyword color.
    rules = cfg.get('caption_highlights', {}).get('rules', [])
    ordinary = next((c for c in old if not any(term in c['props']['text'] for rule in rules for term in rule['terms'])), None)
    if ordinary is None:
        raise RuntimeError('No ordinary native caption style available')
    base_color = ordinary['props'].get('text_color')
    captions = []
    from quality_contract import contract
    maximum = contract(cfg).get('subtitle_max_units', 12)
    from caption_segmentation import terms_for,native_cues,partition
    terms=terms_for(cfg=cfg)
    # Partition each original semantic role independently. A soft preference is
    # insufficient: the optimizer must not attach a role's tail to the next.
    if chunks is None:
        offset=0;boundaries={0};chunks=[]
        for token in tts.get('timeline',{}).get('items',[]):
            offset+=len(norm(token['text']));boundaries.add(offset)
        offset=0
        for text in texts:
            size=len(norm(text));local={z-offset for z in boundaries if offset<=z<=offset+size}
            chunks.extend(row[2] for row in partition(text,local,terms,maximum))
            offset+=size
    role_ends=[];offset=0
    for text in texts:
        offset+=len(norm(text));role_ends.append(offset)
    for i, cue in enumerate(native_cues(tts,texts,draft['composition']['fps'],terms,maximum,chunks)):
        start=cue.pop('char_start');end=cue.pop('char_end')
        role=next(j for j,stop in enumerate(role_ends,1) if start<stop)
        if end>role_ends[role-1]:
            raise RuntimeError('Caption chunk crosses an original semantic role')
        c = copy.deepcopy(template)
        c.update(cue, id=f's{role}-{i}', transitionIn=None, transitionOut=None, motion=None)
        c['props']['text'] = c.pop('text')
        if cfg.get('caption_end_punctuation')=='omit':
            from task_demo import caption_text
            c['props']['text']=caption_text(c['props']['text'],cfg)
        if not native_v2:c['props']['text_color'] = base_color
        for rule in ([] if native_v2 else rules):
            if any(term in c['props']['text'] for term in rule['terms']):
                color = rule['color']
                if str(base_color).lower() == '#000000':
                    color = '#8F5700' if color == '#FFD36A' else '#944868'
                c['props']['text_color'] = color
                break
        captions.append(c)
    result['clips'] = [c for c in result['clips'] if c['trackId'] != 'overlay'] + captions
    if [c for c in result['clips'] if c['trackId'] != 'overlay'] != [c for c in draft['clips'] if c['trackId'] != 'overlay']:
        raise RuntimeError('Protected audio, source or packaging changed')
    return result


def patch_reviewed_sources(draft,changes,library,brief):
    """Only explicit real-source substitutions in already owned main clips."""
    from urllib.parse import urlparse
    result=copy.deepcopy(draft);fps=result['composition']['fps'];clips={c['id']:c for c in result['clips']};segments={x['id']:x for x in brief['segments']}
    for cid,rule in changes.items():
        c=clips[cid];m=library[rule['segment_id']];role=segments[cid.split('-')[0]]
        start=rule['startFrom'];finish=start+c['durationInFrames'];proof=Path(rule['evidence_path'])
        if (c['trackId']!='main' or m.get('ai_generated') or m.get('review_result')!='pass'
            or not set(m.get('tags') or [])&set(role['visual_tags']) or type(start) is not int
            or not rule['safe_start_frame']<=start<finish<=rule['safe_end_frame']
            or finish>int((m['end_ms']-m['begin_ms'])*fps/1000)
            or not proof.is_absolute() or not proof.is_file()
            or hashlib.sha256(proof.read_bytes()).hexdigest()!=rule['evidence_sha256']):
            raise RuntimeError('Unreviewed or out-of-window source replacement '+cid)
        c['props'].update(src=m['object_url'],alt=m.get('description',''),startFrom=start)
    paths=[urlparse(c['props']['src']).path for c in result['clips'] if c['trackId']=='main']
    if len(paths)!=len(set(paths)):raise RuntimeError('Reviewed replacement duplicates an existing source')
    return result

def fit_native_effect_instances(draft,transforms):
    """Move an entire native 3D+text instance together; retain its original recipe."""
    result=copy.deepcopy(draft);clips={c['id']:c for c in result['clips']}
    for cid,rule in transforms.items():
        c=clips[cid];code=c['props']['code'];scale=rule['scale'];x=rule['translate_x'];y=rule['translate_y']
        if (c['trackId']!='effect' or hashlib.sha256(code.encode()).hexdigest()!=rule['source_code_sha256']
            or not .4<=scale<=1 or not -400<=x<=400 or not -400<=y<=400):
            raise RuntimeError('Uninspected native effect instance transform')
        named=re.search(r'export\s+default\s+function\s+([A-Za-z_$][\w$]*)',code)
        if named:
            component=named.group(1);code=code[:named.start()]+code[named.start():].replace('export default','',1)
        else:
            named=re.search(r'export\s+default\s+([A-Za-z_$][\w$]*)\s*;',code)
            if named:
                component=named.group(1);code=code[:named.start()]+code[named.end():]
            else:
                named=re.search(r'export\s+(?:const|function)\s+([A-Za-z_$][\w$]*)',code)
                if not named or len(re.findall(r'\bexport\b',code))!=1:raise RuntimeError('Native effect export cannot be safely wrapped')
                component=named.group(1);code=code[:named.start()]+code[named.start():].replace('export ','',1)
        if component=='Composition':
            if rule.get('allow_composition_adapter') is not True or len(re.findall(r'\bComposition\b',code))!=1:
                raise RuntimeError('Native Composition export needs an explicit adapter')
            code=re.sub(r'\bComposition\b','BoundNativeComposition',code,count=1)
            component='BoundNativeComposition'
        transform=f'translate({x}px, {y}px) scale({scale})'
        wrapper='\nexport const Composition = (props) => React.createElement("div", {style: {position: "absolute", inset: 0, transform: '+json.dumps(transform)+', transformOrigin: "50% 0%", pointerEvents: "none"}}, React.createElement('+component+', props));\n'
        c['props']['code']=code+wrapper
    return result


def frame_main(draft, changes):
    """Apply evidence-bound native framing to explicit main clips, without exposing edges."""
    import math
    result=copy.deepcopy(draft);clips={c['id']:c for c in result['clips']}
    width=result['composition']['width'];height=result['composition']['height'];unit=min(width,height)/1080
    for cid, rule in changes.items():
        c=clips[cid];proof=Path(rule['renderer_evidence_path']);scale=rule['scale'];x=rule['x'];y=rule['y']
        if (c['trackId']!='main' or c['component']!='VideoClip' or c.get('motion')
            or not proof.is_absolute() or not proof.is_file()
            or hashlib.sha256(proof.read_bytes()).hexdigest()!=rule['renderer_evidence_sha256']
            or any(type(z) not in (int,float) or not math.isfinite(z) for z in (scale,x,y))
            or not 1<=scale<=1.5 or abs(x*unit)>width*(scale-1)/2 or abs(y*unit)>height*(scale-1)/2):
            raise RuntimeError('Unreviewed main framing or exposed canvas edge '+cid)
        c['props'].update(scale=scale,x=x,y=y)
    return result


def reconcile_reports(video,draft,brief,key,preflight,assignment):
    """Refresh structural records from a validated same-cut repair, never visual pass."""
    from caption_segmentation import signature
    if json.loads(json.dumps(signature(draft)))!=preflight['actual_signature']:
        raise RuntimeError('Repaired caption preflight differs from actual draft')
    from production_diversity import actual_report
    report=actual_report(draft,brief,key)
    if report['errors']:raise RuntimeError('Repaired source plan mismatch: '+str(report['errors']))
    video['caption_segmentation_report']=copy.deepcopy(preflight)
    video['production_diversity_report']=report
    if assignment:video['subtitle_modes_assignment']=copy.deepcopy(assignment)
    # This is structural evidence only. The current output still needs actual
    # visual sampling and its own technical report after a new render.


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config', required=True)
    p.add_argument('--run', required=True)
    p.add_argument('--production-skill', required=True)
    p.add_argument('--plan', required=True)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--reconcile-only',action='store_true',help='Refresh verified existing repair reports, no API mutation or render')
    a = p.parse_args()
    root = Path(a.run).resolve()
    snapshot = Path(a.production_skill).resolve()
    plan = json.loads(Path(a.plan).read_text())
    manifest = Path(plan.get('production_manifest') or root/'clipo/18条返工与量产-后台收据.json')
    background = json.loads(manifest.read_text())
    if str(snapshot) != background['production_snapshot']:
        raise RuntimeError('Repair must use the saved original production snapshot')
    if background.get('production_commit'):
        installed = json.loads((snapshot/'.skill-version.json').read_text())
        if installed.get('commit') != background['production_commit']:
            raise RuntimeError('Original production version has changed')
        for name,expected in installed['files'].items():
            if hashlib.sha256((snapshot/name).read_bytes()).hexdigest()!=expected:
                raise RuntimeError('Original production file changed: '+name)
    if background.get('video_keys') and not set(plan.get('keys') or []).issubset(background['video_keys']):
        raise RuntimeError('Caption repair keys exceed the original production manifest')
    sys.path.insert(0, str(snapshot/'scripts'))
    import clipo_batch as cb
    import task_demo as td
    from common import load_config
    from footage_qc import stable_media
    from qc import cut_checks
    from quality_contract import cut_facts
    cfg = load_config(a.config)
    cb.CFG = cfg
    cb.BASE = cfg['clipo']['base_url'].rstrip('/')+'/api/v1'
    plan = td.load(a.plan)
    if not plan.get('authorization') or not plan.get('keys'):
        raise RuntimeError('Explicit scoped repair authorization required')
    st = cb.State(root)
    briefs = {b['brief_id']: b for b in cb.load_briefs(root)}
    out = root/'caption-repair'/plan['revision']
    out.mkdir(parents=True, exist_ok=True)
    prepared = []
    libraries = {};mode_policies={};sound_meta={};sound_catalog=None
    for key in plan['keys']:
        v = st.videos[key]
        if v.get('customer_rework_required') or v['brief_id'] not in set(cfg.get('task_native_bulk_briefs') or ('1126-L02', '1126-L03')) or key.endswith('V01'):
            raise RuntimeError('Outside authorized new-batch repair scope '+key)
        cut = cb.api('GET', '/video-cuts/'+v['cut_id'])
        tts = td.load(root/'task-bulk'/key/'tts.json')
        changes=(plan.get('source_replacements') or {}).get(key,{})
        source_base=cut['draft']
        if changes:
            pk=briefs[v['brief_id']]['product_key']
            if pk not in libraries:libraries[pk]={x['id']:x for x in cb.list_segments(cfg['products'][pk]['clipo_product_id'])}
            source_base=patch_reviewed_sources(source_base,changes,libraries[pk],briefs[v['brief_id']])
        source_base=frame_main(source_base,(plan.get('main_framing') or {}).get(key,{}))
        source_base=fit_native_effect_instances(source_base,(plan.get('effect_instance_transforms') or {}).get(key,{}))
        from product_scene import validate_code
        for c in source_base['clips']:
            if c.get('component')=='RemotionClip':validate_code(c['props']['code'])
        draft = reflow(source_base, tts, v['texts'], cfg, chunks=plan.get('caption_chunks',{}).get(key))
        from caption_segmentation import enabled as caption_enabled,preflight_existing,terms_for
        brief=briefs[v['brief_id']];product=cfg['products'][brief['product_key']]
        from subtitle_modes import live_policy_for_product,apply_draft as modes_draft
        pid=product.get('clipo_product_id')
        if pid not in mode_policies:mode_policies[pid]=live_policy_for_product(pid,cb.api)
        if mode_policies[pid]:draft,assignment=modes_draft(draft,mode_policies[pid],brief,key)
        else:assignment=None
        from subtitle_highlight import policy_for_product,apply_draft as highlight_draft
        if policy_for_product(pid):draft=highlight_draft(draft,policy_for_product(pid))
        palette=plan.get('title_sound_palette')
        if palette:
            from sound_events import live_catalog,apply_plan,inspect as sound_report
            from task_bulk import title_sound_plan
            if sound_catalog is None:sound_catalog=live_catalog(cb.api)
            events=title_sound_plan(draft,sound_catalog,palette,key)
            draft,notes=apply_plan(draft,events,sound_catalog);report=sound_report(draft,sound_catalog,notes)
            if report['errors']:raise RuntimeError('Title sound repair gate: '+str(report['errors']))
            sound_meta[key]={'plan':events,'notes':notes,'report':report}
        if caption_enabled(product.get('clipo_product_id')):
            td.save(out/(key+'-caption-preflight.json'),preflight_existing(draft,terms_for(product.get('clipo_product_id'),product,brief,cfg),cb.fetch_file))
        issues = cut_checks(briefs[v['brief_id']], draft, v.get('voice'))
        if issues:
            raise RuntimeError('Caption repair gate '+key+': '+str(issues))
        sig = td.digest(stable_media(draft))
        prepared.append((key, cut, draft, sig, assignment))
    budget = {'plan': plan, 'hashes': {k:s for k,c,d,s,m in prepared}, 'TTS': 0, 'new_videos': 0, 'rerenders':0 if a.reconcile_only else len(prepared)}
    if a.dry_run:
        td.save(out/'budget.json', {**budget, 'at': time.time()})
        print('DRY-RUN',budget['rerenders'],'same-cut caption rerenders, 0 TTS, 0 new videos')
        return
    prior = td.load(out/'budget.json')
    if time.time()-prior['at'] > 3600 or {k:prior[k] for k in budget} != budget:
        raise RuntimeError('Missing exact recent caption repair dry-run')
    for key, cut, draft, sig, assignment in prepared:
        v=st.videos[key]
        receipt = out/(key+'-'+sig[:16]+'.json')
        if a.reconcile_only and not receipt.exists() and v.get('caption_repair'):
            # Native JSON can coerce 0 into 0.0: strict JSON digests change even
            # while validated media values remain exactly equivalent. Reuse only
            # this current video's existing receipt and saved readback, not an alias.
            prior_receipt=Path(v['caption_repair']).resolve()
            saved_after=out/(key+'-after.json')
            saved_media=stable_media(td.load(saved_after)['draft']) if saved_after.is_file() else {}
            current_media=stable_media(cut['draft'])
            # Render success may refresh only the auto cover URL. Prove current
            # output identity first, then retain every non-cover media field.
            if cut.get('output_status')!='success' or cut.get('output_object_key')!=v.get('object_key'):raise RuntimeError('Current repaired output is not bound')
            saved_media.pop('cover_url',None);current_media.pop('cover_url',None)
            if (prior_receipt.parent!=out.resolve() or not prior_receipt.is_file() or not saved_after.is_file()
                or saved_media!=current_media
                or stable_media(cut['draft'])!=stable_media(draft)):
                raise RuntimeError('Current repair provenance mismatch')
            receipt=prior_receipt
        if key in sound_meta:
            v['sound_effect_plan']=sound_meta[key]['plan'];v['sound_event_notes']=sound_meta[key]['notes'];v['sound_event_report']=sound_meta[key]['report']
        if receipt.exists():
            job=td.load(receipt)
            if v.get('render_job')!=job['job_id'] or stable_media(cut['draft'])!=stable_media(draft):raise RuntimeError('Existing repair is no longer current')
            reconcile_reports(v,cut['draft'],briefs[v['brief_id']],key,td.load(out/(key+'-caption-preflight.json')),assignment)
            v['qc_issues']=cut_checks(briefs[v['brief_id']],cut['draft'],v.get('voice'))
            st.save()
            print(key, 'verified current repair reports; no resubmit',flush=True)
            continue
        if a.reconcile_only:raise RuntimeError('No existing current repair receipt; refusing render')
        before = out/(key+'-before.json')
        if before.exists():
            raise RuntimeError('Uncertain previous repair; inspect before retrying '+key)
        td.save(before, cut)
        cb.api('PUT', '/video-cuts/'+cut['id'], {'script_id':cut['script_id'], 'draft':draft}, tries=1)
        back = cb.api('GET', '/video-cuts/'+cut['id'])
        if stable_media(back['draft']) != stable_media(draft):
            raise RuntimeError('Caption repair readback mismatch')
        td.save(out/(key+'-after.json'), back)
        td.save(out/(key+'-render-intent.json'), {'cut_id':cut['id'], 'hash':sig})
        job = cb.api('POST', '/render-jobs', {'spec':back['draft'], 'cut_id':cut['id'], 'options':{'codec':'h264','quality':'high','scale':1}, 'idempotency_key':'caption-repair-'+cut['id']+'-'+sig[:16]}, tries=1)
        td.save(receipt, job)
        v = st.videos[key]
        reconcile_reports(v,back['draft'],briefs[v['brief_id']],key,td.load(out/(key+'-caption-preflight.json')),assignment)
        v.update(render_job=job['job_id'], stage='rendering', ai_review=None, ai_reason=None, qc_issues=[], quality_facts=cut_facts(back['draft']), caption_repair=str(receipt))
        for field in ('object_key','error','last_error','media_qc','visual_review','review_waived'):
            v.pop(field, None)
        original=Path(v.get('task_bulk_prepared_path') or root/'task-bulk'/key/'prepared.json')
        if original.exists():
            actual=td.load(original);actual['draft']=draft
            if (plan.get('main_framing') or {}).get(key):actual['evidence']['reviewed_main_framing']=plan['main_framing'][key]
            for row in actual['evidence']['source_windows']:
                change=(plan.get('source_replacements') or {}).get(key,{}).get(row['clip'])
                if change:
                    pk=briefs[v['brief_id']]['product_key'];m=libraries[pk][change['segment_id']]
                    row.update(source_segment_id=m['id'],source_path=__import__('urllib.parse',fromlist=['urlparse']).urlparse(m['object_url']).path,startFrom=change['startFrom'],source_available_frames=int((m['end_ms']-m['begin_ms'])*draft['composition']['fps']/1000))
            target=out/(key+'-prepared.json');td.save(target,actual);v['task_bulk_prepared_path']=str(target.resolve())
        st.save()
        print(key,'caption/source repair rendering',job['job_id'],flush=True)


if __name__ == '__main__':
    main()
