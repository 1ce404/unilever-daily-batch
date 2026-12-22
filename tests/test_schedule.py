"""Exercise actual schedule CLI with isolated task requests, without Feishu or platform calls."""
import json
from io import StringIO
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import load_config
import brief_card
import fetch_sources
from unittest.mock import patch


class ScheduleTest(unittest.TestCase):
    def test_brand_defaults_and_remainder_use_confirmed_split(self):
        for brand, expected in [('qingyang', [10, 10, 10, 2]), ('ahc', [15, 15, 2])]:
            cfg = load_config(brand)
            with self.subTest(brand=brand), tempfile.TemporaryDirectory() as root:
                root = Path(root)
                requests = root / 'request.json'
                requests.write_text(json.dumps([{'product_key': next(iter(cfg['products'])), 'quantity': 32,
                                                  'direction': '本次脚本方向', 'channel': '千川', 'delivery_date': '2026-12-11',
                                                  'audience': '本期人群', 'selling_point': '本期卖点'}]))
                run = root / 'new-run'
                result = subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/parse_schedule.py'), '--config', brand,
                                         '--run', str(run), '--date', '2026-12-09', '--requests', str(requests)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                briefs = [json.loads(p.read_text()) for p in sorted((run / 'briefs').glob('*.json'))]
                self.assertEqual([b['quantity'] for b in briefs], expected)
                self.assertTrue(all((b['audience'], b['selling_point']) == ('本期人群', '本期卖点') for b in briefs))
                self.assertTrue(all(b['delivery_date'] == '2026-12-11' and b['segments'] == [] for b in briefs))
                first = next((run / 'briefs').glob('*.json'))
                before = first.read_text()
                repeated = subprocess.run(result.args, capture_output=True, text=True)
                self.assertEqual(repeated.returncode, 0, repeated.stderr)
                self.assertEqual(first.read_text(), before)

    def test_missing_test_point_does_not_become_a_historical_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            cfg = {'brand_key': 'example', 'brief_size': 10,
                   'products': {'p': {'default_selling_point': '过期活动'}}}
            (run / 'brand.json').write_text(json.dumps(cfg))
            (run / 'request.json').write_text(json.dumps([{'product_key': 'p', 'quantity': 1, 'direction': '开箱'}]))
            subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'scripts/parse_schedule.py'),
                            '--config', str(run / 'brand.json'), '--run', str(run), '--date', '2026-12-02',
                            '--requests', str(run / 'request.json')], check=True, capture_output=True)
            b = json.loads(next((run / 'briefs').glob('*.json')).read_text())
            self.assertFalse(b['selling_point'])
            self.assertFalse(b['audience'])

    def test_fetch_defaults_to_schedule_only(self):
        with tempfile.TemporaryDirectory() as root, patch.object(fetch_sources, 'lark_fetch', return_value='当期原文') as fetch:
            with patch.object(sys, 'argv', ['fetch_sources.py', '--config', 'qingyang', '--run', root]):
                fetch_sources.main()
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual({p.name for p in (Path(root) / 'sources').iterdir()}, {'schedule-qingyang.txt'})


class BatchCardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name)
        (self.run / 'briefs').mkdir()
        (self.run / 'platform').mkdir()
        self.cfg = {'brand_key': 'brand', 'products': {
            k: {'full_name': k + '产品', 'mechanism': k + '历史活动', 'clipo_product_id': k}
            for k in ('p', 'q')}}
        for key in ('p', 'q'):
            (self.run / 'platform' / (key + '-video_script_create.txt')).write_text(key + '原文\n' + key + '附注')
        self.briefs = [
            dict(brief_id=bid, brand='brand', product_key=k, quantity=10, direction='居家对话',
                 audience=bid + '人群', selling_point=bid + '卖点', channel='千川', delivery_date='2026-12-20')
            for bid, k in [('A', 'p'), ('B', 'q'), ('C', 'p')]]
        for b in self.briefs:
            (self.run / 'briefs' / (b['brief_id'] + '.json')).write_text(json.dumps(b))

    def render(self, *args):
        argv = ['brief_card.py', '--config', 'brand', '--run', str(self.run), *args]
        with patch.object(brief_card, 'load_config', return_value=self.cfg), patch.object(sys, 'argv', argv), \
                patch('sys.stdout', new=StringIO()) as out:
            brief_card.main()
            return out.getvalue()

    def test_interleaved_products_share_only_context(self):
        with patch.object(brief_card, 'load_gold') as gold:
            text = self.render()
            gold.assert_not_called()
        for key in ('p', 'q'):
            self.assertEqual(text.count(key + '原文\n' + key + '附注'), 1)
        self.assertNotIn('历史活动', text)
        self.assertLess(text.index('A人群'), text.index('B人群'))
        self.assertLess(text.index('B人群'), text.index('C人群'))
        for b in self.briefs:
            block = brief_card.brief_requirements(b)
            self.assertIn(block, text)
            for field in ('audience', 'selling_point', 'channel', 'delivery_date', 'direction', 'product_key'):
                self.assertIn(b[field], block)
            for other in self.briefs:
                if b != other:
                    self.assertNotIn(other['audience'], block)
                    self.assertNotIn(other['selling_point'], block)

    def test_select_only_one_product_and_attach_history_once(self):
        (self.run / 'platform/q-video_script_create.txt').unlink()
        with patch.object(brief_card, 'load_gold', return_value=['旧稿一', '旧稿二', '旧稿三']) as gold:
            text = self.render('--brief', 'C', '--brief', 'A', '--history')
            gold.assert_called_once_with(self.cfg, 'p')
        for part in ['p历史活动', '旧稿一', '旧稿二', 'A人群', 'C卖点']:
            self.assertEqual(text.count(part), 1)
        for part in ['旧稿三', 'q历史活动', 'B人群']:
            self.assertNotIn(part, text)

    def test_refuse_partial_selection_instead_of_silently_losing_a_brief(self):
        with patch('sys.stderr', new=StringIO()), self.assertRaises(SystemExit):
            self.render('--brief', 'C', '--brief', 'unknown')

    def test_same_direction_still_honors_row_edits_and_weekly_template(self):
        b = dict(self.briefs[0], template='按指定顺序展示', schedule_notes='首段用实拍')
        first = brief_card.brief_requirements(b)
        for f in ('template', 'schedule_notes'):
            self.assertIn(b[f], first)
        for f in ('audience', 'selling_point'):
            revised = brief_card.brief_requirements(dict(b, **{f: '新条件'}))
            self.assertIn('新条件', revised)
            self.assertNotIn(b[f], revised)


if __name__ == '__main__':
    unittest.main()
