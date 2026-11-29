import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from sku_cta_sync import HEADER, revise, forbidden
from common import load_config
from lint_copy import lint_text


class SKU_CTA(unittest.TestCase):
    def test_link_create_changes_category_but_preserves_voice_music_and_position(self):
        old = '### TTS\n- 音色：小何\n- 语速1.4\n### 背景音乐\n- 音量0.08\n## 脚本分段\n- CTA选“戳直播间头像-箭头”，position: bottom_left、scale: 1.5、x: 12、y: 120\n'
        new = revise(old, 'link', 'video_script_create')
        self.assertIn('CTA选“戳链接-箭头”', new)
        self.assertEqual(old.split('## 脚本分段')[0], new.split('## 脚本分段')[0])
        for field in ['position: bottom_left', 'scale: 1.5', 'x: 12', 'y: 120']:
            self.assertIn(field, new)

    def test_review_is_narrowed_to_one_target_and_checks_actual_arrow(self):
        old = '2.结尾要有引导观众进直播间或点下方链接或戳小黄车的话术，意思相近即可。\n3.字幕不能出现两行。'
        new = revise(old, 'live', 'video_cut_review')
        rule = new.splitlines()[0]
        self.assertIn('戳直播间或进入直播间', rule)
        self.assertNotIn('链接', rule)
        self.assertIn('3.字幕不能出现两行。', new)
        self.assertIn('缺箭头或目标错误', new)

    def test_teen_positive_product_card_description_is_removed(self):
        old = '- 青少年为单瓶商品卡，不添加成人六瓶套组机制；仅活泼爽朗2.0青年男声；戳链接箭头y=120像素。\n- 保留箭头指向商品卡。'
        new = revise(old, 'link', 'video_script_create', teen=True)
        self.assertNotIn('单瓶商品卡', new)
        self.assertNotIn('指向商品卡', new)
        self.assertIn('仅活泼爽朗2.0青年男声', new)
        self.assertIn('y=120像素', new)

    def test_managed_block_is_idempotent(self):
        one = revise('## 内容\n- 原有规则\n', 'link', 'video_script_rewrite')
        self.assertEqual(revise(one, 'link', 'video_script_rewrite'), one)
        self.assertEqual(one.count(HEADER), 1)

    def test_local_lint_rejects_opposite_cta_without_banning_ordinary_context(self):
        cfg = load_config('qingyang')
        product = dict(cfg['products']['huxi_teen'], cta_forbidden_phrases=forbidden('link'))
        self.assertTrue([msg for level, msg in lint_text('快戳直播间。', cfg, product) if level == 'error'])
        valid = lint_text('活动以直播间页面为准。', cfg, product)
        self.assertFalse([msg for level, msg in valid if 'CTA引导目标不符' in msg])


if __name__ == '__main__':
    unittest.main()
