import collections
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import subtitle_pool as p
import subtitle_highlight as h


class SubtitlePoolTests(unittest.TestCase):
    def setUp(self):
        self.hc = p.pool_for_product('6afacd9f444be1e093bbb54c')
        self.ahc = p.pool_for_product('6afaa2711e11d1a9bd53333d')

    def test_exact_pool_scope_excludes_hc_guangguang(self):
        self.assertEqual([s['name'] for s in self.hc['styles']], ['白字_黑描边', '黑字_白描边'])
        self.assertEqual([s['name'] for s in self.ahc['styles']], ['白字_黑描边', '黑字_白描边', '白字_蓝底'])
        self.assertIsNone(p.pool_for_product('6afacdad444be1e093bbb55c'))

    def test_balanced_reproducible_rotation(self):
        hc = [p.selected_style(self.hc, '1129-H01-V%02d' % i)['id'] for i in range(1, 11)]
        ahc = [p.selected_style(self.ahc, '1129-A01-V%02d' % i)['id'] for i in range(1, 11)]
        self.assertEqual(sorted(collections.Counter(hc).values()), [5, 5])
        self.assertEqual(sorted(collections.Counter(ahc).values()), [3, 3, 4])
        self.assertEqual(p.selected_style(self.ahc, '1129-A01-V03'), p.selected_style(self.ahc, '1129-A01-V03'))
        with self.assertRaises(ValueError):
            p.selected_style(self.hc, 'untracked-random-video')

    def test_global_and_segment_pools_preserve_other_configuration(self):
        script = {'config': {'tts': {'volume': 1}, 'subtitle_style': {'version': 'v2', 'font_size': 36, 'y': 310, 'style_ids': ['forbidden']}},
                  'segments': [{'id': '1', 'content': '原文', 'subtitle_style': {'font_size': 36, 'style_ids': ['forbidden']}}]}
        original = copy.deepcopy(script); after = p.apply_script(script, self.hc)
        self.assertEqual(script, original); self.assertEqual(after['config']['tts'], script['config']['tts'])
        self.assertEqual(after['config']['subtitle_style']['y'], 310)
        self.assertEqual(after['segments'][0]['content'], '原文')
        self.assertFalse(p.script_issues(after, self.hc))
        after['segments'][0]['subtitle_style']['style_ids'] = ['forbidden']
        self.assertTrue(p.script_issues(after, self.hc))

    def test_native_white_vs_blue_highlight_and_no_other_track_changes(self):
        draft = {'clips': [{'id': 'caption-1', 'component': 'SubtitleV2Clip', 'trackId': 'overlay', 'from': 30, 'durationInFrames': 60,
                            'props': {'text': '含有【成分】', 'font_size': 36, 'y': 310, 'style': {}, 'font_family': 'keep'}},
                           {'id': 'voice-1', 'component': 'AudioClip', 'props': {'src': 'keep.wav'}}]}
        original = copy.deepcopy(draft)
        white, assignment = p.apply_draft(draft, self.ahc, '1129-A01-V01')
        blue, _ = p.apply_draft(draft, self.ahc, '1129-A01-V03')
        hp = h.policy_for_product('6afaa2711e11d1a9bd53333d')
        white = h.apply_draft(white, hp); blue = h.apply_draft(blue, hp)
        self.assertEqual(white['clips'][0]['props']['highlight_style'], {'fill': '#ffde00'})
        self.assertIsNone(blue['clips'][0]['props']['highlight_style'])
        self.assertEqual(blue['clips'][0]['props']['text'], '含有成分')
        self.assertEqual(blue['clips'][0]['props']['y'], 310)
        self.assertEqual(white['clips'][1], draft['clips'][1]); self.assertEqual(draft, original)
        self.assertEqual(assignment['name'], '白字_黑描边')
        self.assertFalse(p.draft_issues(blue, self.ahc, '1129-A01-V03'))
        self.assertTrue(p.draft_issues(white, self.ahc, '1129-A01-V03'))

    def test_legacy_conversion_never_guesses_coordinate_changes(self):
        draft = {'clips': [{'id': 'caption-1', 'component': 'SubtitleClip', 'trackId': 'overlay', 'props': {'text': '原文', 'top': 78}}]}
        with self.assertRaises(RuntimeError):
            p.apply_draft(draft, self.hc, '1129-H01-V01')


if __name__ == '__main__':
    unittest.main()
