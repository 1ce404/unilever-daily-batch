"""Exercise actual schedule CLI with isolated task requests, without Feishu or platform calls."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from common import load_config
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
                                                  'direction': '本次脚本方向', 'channel': '千川', 'delivery_date': '2026-12-11'}]))
                run = root / 'new-run'
                result = subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/parse_schedule.py'), '--config', brand,
                                         '--run', str(run), '--date', '2026-12-09', '--requests', str(requests)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                briefs = [json.loads(p.read_text()) for p in sorted((run / 'briefs').glob('*.json'))]
                self.assertEqual([b['quantity'] for b in briefs], expected)
                self.assertTrue(all(b['delivery_date'] == '2026-12-11' and b['segments'] == [] for b in briefs))
                first = next((run / 'briefs').glob('*.json'))
                before = first.read_text()
                repeated = subprocess.run(result.args, capture_output=True, text=True)
                self.assertEqual(repeated.returncode, 0, repeated.stderr)
                self.assertEqual(first.read_text(), before)

    def test_fetch_defaults_to_schedule_only(self):
        with tempfile.TemporaryDirectory() as root, patch.object(fetch_sources, 'lark_fetch', return_value='当期原文') as fetch:
            with patch.object(sys, 'argv', ['fetch_sources.py', '--config', 'qingyang', '--run', root]):
                fetch_sources.main()
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual({p.name for p in (Path(root) / 'sources').iterdir()}, {'schedule-qingyang.txt'})


if __name__ == '__main__':
    unittest.main()
