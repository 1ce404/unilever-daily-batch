"""Current main-caption size policy; independent from titles, covers and watermarks."""
import copy
import json
from pathlib import Path

POLICY = Path(__file__).resolve().parents[1] / 'config/subtitle-size-policy.json'


def size_for_product(product_id):
    if not POLICY.exists():
        return None
    value = json.loads(POLICY.read_text())
    return value['font_size'] if product_id in value['product_ids'] else None


def is_main_caption(clip):
    if clip.get('component') not in ('SubtitleClip', 'SubtitleV2Clip'):
        return False
    track = str(clip.get('trackId') or '').lower()
    identity = str(clip.get('id') or '').lower()
    if any(term in track or term in identity for term in ('watermark', 'compliance', 'cover', 'disclaimer', 'legal', '合规', '角标')):
        return False
    if track in ('title', 'titles', 'word-art', 'word_art'):
        return False
    if (clip.get('props') or {}).get('text', '').strip() in ('内容由AI生成', 'AI生成', 'AI生成画面'):
        return False
    return clip['component'] == 'SubtitleV2Clip' or track == 'overlay' or any(term in track for term in ('caption', 'subtitle', '字幕'))


def apply_script(script, size):
    result = copy.deepcopy(script)
    result.setdefault('config', {}).setdefault('subtitle_style', {})['font_size'] = size
    for segment in result.get('segments', []):
        if isinstance(segment.get('subtitle_style'), dict):
            segment['subtitle_style']['font_size'] = size
    return result


def script_issues(script, size):
    issues = []
    if ((script.get('config') or {}).get('subtitle_style') or {}).get('font_size') != size:
        issues.append('主字幕全局字号未按当前要求设为%d' % size)
    for segment in script.get('segments', []):
        style = segment.get('subtitle_style')
        if isinstance(style, dict) and style.get('font_size') not in (None, size):
            issues.append('分段主字幕字号覆盖全局要求：' + str(segment.get('id')))
    return issues


def apply_draft(draft, size):
    result = copy.deepcopy(draft)
    for clip in result.get('clips', []):
        if is_main_caption(clip):
            clip['props']['font_size'] = size
    return result


def draft_issues(draft, size):
    return ['主字幕字号须为%d，实际%s：%s' % (size, c.get('props', {}).get('font_size'), c.get('id'))
            for c in draft.get('clips', []) if is_main_caption(c) and c.get('props', {}).get('font_size') != size]
