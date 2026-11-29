import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cta_categories import STANDARD, REMOVED, validate_write
from sticker_category_cleanup import replace_categories
import clipo_batch as cb


class CTACategories(unittest.TestCase):
    def test_standard_categories_are_allowed(self):
        for category in STANDARD:
            validate_write('PUT', '/video-scripts/example', {'segments': [{'sticker': {'props': [{'category': category}]}}]})

    def test_temporary_category_is_rejected_before_network(self):
        with patch.object(cb.urllib.request, 'urlopen', side_effect=AssertionError('No network')):
            for category in [*REMOVED, 'HC1201-戳链接-新任务']:
                with self.assertRaises(RuntimeError):
                    cb.api('PATCH', '/resource/sticker/example', {'categories': [category]})

    def test_existing_arrow_cannot_be_registered_again(self):
        with self.assertRaises(RuntimeError):
            validate_write('POST', '/resource/sticker', {'name': '新任务箭头', 'categories': ['戳链接-箭头'], 'object_key': 'existing.gif'})

    def test_non_arrow_resources_and_compliance_text_are_unchanged(self):
        validate_write('PATCH', '/resource/sticker/example', {'categories': ['合规说明']})
        validate_write('PUT', '/products/example/prompts/video_script_create', {'prompt': '具体机制以直播间为准'})
        validate_write('PUT', '/video-scripts/example', {'segments': [{'sticker': {'props': [{'category': '彩带炸开'}]}}]})

    def test_cleanup_only_changes_category_fields(self):
        old = {'title': REMOVED[0], 'segments': [{'content': '具体机制以直播间为准', 'sticker': {'props': [{'category': REMOVED[0], 'x': 123, 'scale': .8}]}}]}
        new = replace_categories(old)
        self.assertEqual(new['title'], old['title'])
        self.assertEqual(new['segments'][0]['content'], old['segments'][0]['content'])
        self.assertEqual(new['segments'][0]['sticker']['props'][0], {'category': '戳链接-箭头', 'x': 123, 'scale': .8})


if __name__ == '__main__':
    unittest.main()
