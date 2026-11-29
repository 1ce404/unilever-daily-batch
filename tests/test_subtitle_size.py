"""Protect non-caption elements and preserve a fixed size through production."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import subtitle_size as sizes
import clipo_batch as cb


class SubtitleSizeTests(unittest.TestCase):
    def draft(self):
        return dict(composition=dict(width=1080, height=1920, fps=30), clips=[
            dict(id='main-caption', component='SubtitleV2Clip', trackId='overlay', **{'from':20}, durationInFrames=30,
                 props=dict(text='完整产品名和这句口播必须逐字保留', font_size=32, x=0, y=230, style={'fill':'white'})),
            dict(id='legacy-caption', component='SubtitleClip', trackId='intro-captions', **{'from':0}, durationInFrames=20,
                 props=dict(text='等一下', font_size=46, top=78)),
            dict(id='compliance-mark', component='SubtitleClip', trackId='overlay', props=dict(text='内容由AI生成', font_size=18, top=95)),
            dict(id='headline', component='SubtitleClip', trackId='titles', props=dict(text='亮点', font_size=48)),
            dict(id='cover-type', component='RemotionClip', trackId='cover', props=dict(params={'font_size':66})),
            dict(id='main-1', component='VideoClip', trackId='main', **{'from':0}, props=dict(src='unchanged.mp4', startFrom=12)),
            dict(id='arrow', component='StickerClip', trackId='sticker', props=dict(src='arrow.webm', x=0, y=120)),
            dict(id='vo', component='AudioClip', trackId='audio', props=dict(src='voice.wav', volume=1))])

    def test_change_only_main_font_size_and_keep_input_immutable(self):
        before = self.draft()
        original = copy.deepcopy(before)
        after = sizes.apply_draft(before, 36)
        self.assertEqual(before, original)
        for clip in after['clips']:
            expected = next(x for x in original['clips'] if x['id']==clip['id'])
            expected = copy.deepcopy(expected)
            if clip['id'] in ('main-caption', 'legacy-caption'):
                expected['props']['font_size'] = 36
            self.assertEqual(clip, expected)
        self.assertEqual(after['composition'], original['composition'])

    def test_long_caption_does_not_shrink_when_size_fixed(self):
        before = self.draft()
        after = cb.fit_single_line_subtitles(before, fixed_size=36)
        self.assertEqual(after['clips'][0]['props']['font_size'], 36)
        self.assertEqual(after['clips'][0]['props']['text'], before['clips'][0]['props']['text'])
        self.assertEqual(after['clips'][2], before['clips'][2])

    def test_script_overrides_cannot_keep_old_size(self):
        script = dict(config=dict(subtitle_style=dict(font_size=30,y=310,style_ids=['keep']),cover={'mode':'upload','files':['keep.png']}),
                      segments=[dict(id='1',subtitle_style={'font_size':48,'x':3}),dict(id='2',subtitle_style=None)])
        result = sizes.apply_script(script,36)
        self.assertEqual(sizes.script_issues(result,36),[])
        self.assertEqual(result['config']['subtitle_style']['y'],310)
        self.assertEqual(result['config']['cover'],script['config']['cover'])
        self.assertIsNone(result['segments'][1]['subtitle_style'])

    def test_readback_rejects_wrong_main_size(self):
        wanted = sizes.apply_draft(self.draft(),36)
        got = copy.deepcopy(wanted)
        got['clips'][0]['props']['font_size'] = 32
        with self.assertRaisesRegex(RuntimeError,'主字幕字号'):
            cb.check_readback(wanted,got,False)
        cb.check_readback(wanted,copy.deepcopy(wanted),False)

    def test_unlisted_products_have_no_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'policy.json'
            path.write_text(json.dumps(dict(font_size=36,product_ids=['included'])))
            with patch.object(sizes,'POLICY',path):
                self.assertEqual(sizes.size_for_product('included'),36)
                self.assertIsNone(sizes.size_for_product('unrelated'))


if __name__=='__main__':
    unittest.main()
