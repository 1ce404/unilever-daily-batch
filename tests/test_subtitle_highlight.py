import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import subtitle_highlight as h


class HighlightTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads(h.POLICY.read_text())
        self.white = next(x['style'] for x in self.policy['allowed_bases'] if x['name'] == '白字_黑描边')
        self.blue = {'fill': '#ffffff', 'tile': {'color': '#3a67ad'}}

    def draft(self, style, text='含有【天然海盐】'):
        return {'composition': {'fps': 30, 'width': 1080}, 'clips': [
            {'id': 'caption-1', 'component': 'SubtitleV2Clip', 'trackId': 'overlay', 'from': 42, 'durationInFrames': 90,
             'props': {'text': text, 'font_size': 36, 'y': 230, 'style': copy.deepcopy(style),
                       'highlight_style': {'fill': '#FFD530', 'fontWeight': 700}}},
            {'id': 'watermark-1', 'component': 'SubtitleV2Clip', 'trackId': 'watermark', 'props': {'text': '内容由AI生成', 'highlight_style': {'fill': '#abc'}}},
            {'id': 'audio-1', 'component': 'AudioClip', 'trackId': 'audio', 'props': {'src': 'unchanged.wav', 'volume': .1}}]}

    def test_white_emphasis_preserves_every_other_track_and_property(self):
        before = self.draft(self.white); original = copy.deepcopy(before)
        after = h.apply_draft(before, self.policy)
        expected = copy.deepcopy(before); expected['clips'][0]['props']['highlight_style'] = {'fill': '#ffde00'}
        self.assertEqual(after, expected); self.assertEqual(before, original)
        self.assertEqual(h.draft_issues(after, self.policy), [])

    def test_white_on_blue_is_excluded_and_copy_is_retained(self):
        after = h.apply_draft(self.draft(self.blue), self.policy)
        self.assertEqual(after['clips'][0]['props']['text'], '含有天然海盐')
        self.assertIsNone(after['clips'][0]['props']['highlight_style'])
        self.assertEqual(after['clips'][0]['props']['style'], self.blue)

    def test_black_on_white_outline_is_in_user_allowed_list(self):
        style = next(x['style'] for x in self.policy['allowed_bases'] if x['name'] == '黑字_白描边')
        after = h.apply_draft(self.draft(style), self.policy)
        self.assertEqual(after['clips'][0]['props']['highlight_style']['fill'], '#ffde00')

    def test_original_whole_yellow_style_remains_yellow(self):
        style = {'fill': '#ffde00', 'layers': [{'color': '#000000'}]}
        after = h.apply_draft(self.draft(style, '产品名称'), self.policy)
        self.assertEqual(after['clips'][0]['props']['style'], style)
        self.assertIsNone(after['clips'][0]['props']['highlight_style'])

    def test_no_keywords_does_not_invent_emphasis(self):
        after = h.apply_draft(self.draft(self.white, '今天来看看'), self.policy)
        self.assertEqual(after['clips'][0]['props']['text'], '今天来看看')
        self.assertEqual(h.draft_issues(after, self.policy), [])

    def test_colored_override_and_unimplemented_legacy_are_reported(self):
        self.assertTrue(h.draft_issues(self.draft(self.blue), self.policy))
        legacy = self.draft(self.white); legacy['clips'][0]['component'] = 'SubtitleClip'
        self.assertTrue(h.draft_issues(legacy, self.policy))

    def test_normalization_is_idempotent_and_readback_detects_changes(self):
        draft = h.apply_draft(self.draft(self.white), self.policy)
        self.assertEqual(h.apply_draft(draft, self.policy), draft)
        changed = copy.deepcopy(draft); changed['clips'][0]['props']['highlight_style']['fill'] = '#fff'
        self.assertNotEqual(h.readback_signature(draft), h.readback_signature(changed))
        self.assertIsNone(h.policy_for_product('unrelated-product'))


if __name__ == '__main__':
    unittest.main()
