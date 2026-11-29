"""User-selected HC-MKT/AHC V2 subtitle pools and stable per-video rotation."""
import copy
import json
import re
from pathlib import Path

from subtitle_size import is_main_caption

POLICY = Path(__file__).resolve().parents[1] / 'config/subtitle-pool-policy.json'


def pool_for_product(product_id):
    if not POLICY.exists():
        return None
    return json.loads(POLICY.read_text())['products'].get(product_id)


def apply_script(script, pool):
    result = copy.deepcopy(script)
    style = result.setdefault('config', {}).setdefault('subtitle_style', {})
    style.update(version='v2', style_ids=[s['id'] for s in pool['styles']])
    for segment in result.get('segments', []):
        if isinstance(segment.get('subtitle_style'), dict):
            segment['subtitle_style'].update(version='v2', style_ids=[s['id'] for s in pool['styles']])
    return result


def script_issues(script, pool):
    expected = {s['id'] for s in pool['styles']}; errors = []
    global_style = (script.get('config') or {}).get('subtitle_style') or {}
    if global_style.get('version') != 'v2' or set(global_style.get('style_ids') or []) != expected:
        errors.append('本品线字幕候选未绑定完整的当前V2白名单')
    for segment in script.get('segments', []):
        style = segment.get('subtitle_style') or {}
        if style.get('style_ids') and not set(style['style_ids']).issubset(expected):
            errors.append('分段字幕含本品线禁止款：'+str(segment.get('id')))
    return errors


def selected_style(pool, key):
    match = re.search(r'-V(\d+)$', key)
    if not match or int(match.group(1)) < 1:
        raise ValueError('字幕轮换需要稳定的brief-V编号，不能重新随机分配：'+key)
    brief = key[:match.start()]; number = int(match.group(1))
    suffix = re.search(r'(\d+)$', brief)
    offset = int(suffix.group(1))-1 if suffix else 0
    return pool['styles'][(offset+number-1) % len(pool['styles'])]


def apply_draft(draft, pool, key):
    result = copy.deepcopy(draft); selected = selected_style(pool, key)
    for clip in result.get('clips', []):
        if not is_main_caption(clip):
            continue
        if clip['component'] != 'SubtitleV2Clip':
            raise RuntimeError('本品线须使用原生V2主字幕；未转换旧字幕，不猜测改变坐标：'+clip['id'])
        clip['props']['style'] = copy.deepcopy(selected['style'])
        clip['props']['highlight_style'] = None if selected['name'] == '白字_蓝底' else {'fill': '#ffde00'}
        if selected['name'] == '白字_蓝底':
            clip['props']['text'] = re.sub(r'【([^【】]*)】', r'\1', clip['props'].get('text', ''))
    return result, dict(line=pool['line'], resource_id=selected['id'], name=selected['name'], video_key=key)


def draft_issues(draft, pool, key):
    expected = selected_style(pool, key); errors = []
    for clip in draft.get('clips', []):
        if not is_main_caption(clip):
            continue
        if clip['component'] != 'SubtitleV2Clip' or clip.get('props', {}).get('style') != expected['style']:
            errors.append('实际主字幕不符合本条轮换分配：'+clip['id'])
        elif expected['name'] == '白字_蓝底' and clip['props'].get('highlight_style'):
            errors.append('白字_蓝底不得额外高亮：'+clip['id'])
    return errors
