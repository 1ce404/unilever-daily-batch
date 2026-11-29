"""Conditional native V2 caption highlights; never chooses a subtitle base style."""
import copy
import json
import re
from pathlib import Path

from subtitle_size import is_main_caption

POLICY = Path(__file__).resolve().parents[1] / 'config/subtitle-highlight-policy.json'


def policy_for_product(product_id):
    if not POLICY.exists():
        return None
    policy = json.loads(POLICY.read_text())
    return policy if product_id in policy['product_ids'] else None


def is_allowed(style, policy):
    # Match the whole base style, not just white fill: white-on-blue is excluded.
    return any(style == row['style'] for row in policy['allowed_bases'])


def apply_draft(draft, policy):
    result = copy.deepcopy(draft)
    for clip in result.get('clips', []):
        if not is_main_caption(clip) or clip.get('component') != 'SubtitleV2Clip':
            continue
        props = clip['props']
        if is_allowed(props.get('style'), policy):
            props['highlight_style'] = {'fill': policy['highlight_color']}
        else:
            props['highlight_style'] = None
            # Markers describe emphasis, not spoken copy. Keep their characters' content.
            props['text'] = re.sub(r'【([^【】]*)】', r'\1', props.get('text', ''))
    return result


def draft_issues(draft, policy):
    issues = []
    for clip in draft.get('clips', []):
        if not is_main_caption(clip):
            continue
        props = clip.get('props') or {}; text = props.get('text') or ''
        if clip['component'] == 'SubtitleClip':
            if '【' in text or '】' in text:
                issues.append('局部高亮须落实为原生V2字幕，不把标记直接显示：'+clip['id'])
            continue
        allowed = is_allowed(props.get('style'), policy)
        highlight = props.get('highlight_style')
        if not allowed and highlight:
            issues.append('非允许底样式被额外配置高亮：'+clip['id'])
        if allowed and '【' in text and (highlight or {}).get('fill') != policy['highlight_color']:
            issues.append('重点标记未配当前黄色：'+clip['id'])
    return issues


def readback_signature(draft):
    return {c['id']: {k: copy.deepcopy((c.get('props') or {}).get(k)) for k in ('text', 'style', 'highlight_style')}
            for c in draft.get('clips', []) if is_main_caption(c) and c.get('component') == 'SubtitleV2Clip'}
