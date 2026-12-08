"""
[INPUT]: 依赖 common 的人审与 demo 许可校验；依赖 review_doc 的三道人审记录；依赖 lint_copy 的文案、画面计划与改写闸门。
[OUTPUT]: 验证单稿交付上限、人审顺序、文案指纹失效、单条 demo 许可边界、画面计划、平台改写闸门与交付命名。
[POS]: tests 的本地门禁回归；平台操作走 MCP，本文件不调平台。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import brief_card
import review_doc as rd
from common import ai_pool_minimum, load_config, aigc_problem, approval_problem, copy_hash, demo_first, demo_problem, permits_preview, delivery_name, script_quantity_problem
from lint_copy import lint_brief, lint_pools, lint_rewrites, lint_script, lint_visual_plan

PRODUCT = {'full_name': '清扬控油蓬松洗发水', 'name_aliases': ['清扬控油蓬松洗发水'],
           'ingredient_terms': ['SCA'], 'intro_footage': ['产品外观']}


def brief(tags=None):
    b = {'brief_id': 'B1', 'product_key': 'p', 'status': 'approved', 'quantity': 10,
         'segments': [{'id': '1', 'role': '钩子', 'text': '开头', 'visual_tags': tags or ['产品外观']}]}
    b['approval'] = {'by': '用户', 'note': '通过', 'copy_hash': copy_hash(b)}
    return b


class DeliveryNamingTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config('qingyang')
        self.b = brief()
        self.b.update(brief_id='1203-B07', product_key='huxi', date='2026-12-03',
                      direction='AI剧情演绎（夫妻对话）')
        self.b['segments'][0]['text'] = '衣领理好了，刘海还没理顺。'

    def test_schedule_direction_and_first_clause(self):
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]),
                         '261203-TZ-控油樱花1500g-AIGC-剧情演绎-夫妻对话-衣领理好了')

    def test_explicit_direction_and_keyword_override(self):
        self.b.update(direction_core='价格优惠（机制）', direction_detail='机制优惠：货架、超市，丰富场景',
                      delivery_keyword='货架怎么选')
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]),
                         '261203-TZ-控油樱花1500g-AIGC-价格优惠（机制）-机制优惠：货架、超市，丰富场景-货架怎么选')

    def test_explicit_ai_direction_keeps_schedule_name(self):
        self.b.update(direction_core='AI单人口播（测试）', direction_detail='单人演绎')
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]),
                         '261203-TZ-控油樱花1500g-AIGC-AI单人口播（测试）-单人演绎-衣领理好了')

    def test_task_single_bottle_mechanism_does_not_change_product_config(self):
        self.b.update(delivery_product_naming='青少年单瓶', delivery_grams='650g',
                      direction_core='香味种草', direction_detail='海盐味道',
                      delivery_keyword='清新海盐香')
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]),
                         '261203-TZ-青少年单瓶650g-AIGC-香味种草-海盐味道-清新海盐香')
        self.assertEqual(self.cfg['products']['huxi']['naming_grams'], '1500g')

    def test_video_suffix_is_natural_number(self):
        self.cfg['delivery_naming'] = self.cfg['delivery_video_naming']
        self.b['delivery_no'] = 12
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]),
                         '261203-TZ-控油樱花1500g-AIGC-剧情演绎-夫妻对话-衣领理好了-12')


class ReviewGateTest(unittest.TestCase):
    def test_ai_pool_scales_with_delivery_quantity(self):
        for deliveries, expected in ((8, 4), (10, 4), (11, 5), (15, 6), (16, 7), (20, 8)):
            self.assertEqual(ai_pool_minimum(deliveries), expected)

    def test_script_delivery_limit_is_twenty(self):
        for quantity in (8, 10, 15, 16, 20):
            self.assertIsNone(script_quantity_problem({'quantity': quantity}))
        self.assertIn('超过上限 20 条', script_quantity_problem({'quantity': 21}))
        self.assertIn('超过上限 20 条', approval_problem({**brief(), 'quantity': 21}))
        issues = lint_brief({**brief(), 'quantity': 21, 'product_key': 'huxi'}, load_config('qingyang'))
        self.assertTrue(any(level == 'error' and '超过上限 20 条' in message for level, message in issues))

    def test_every_brand_demo_first_by_default(self):
        self.assertTrue(demo_first({}, {}))
        self.assertFalse(demo_first({}, {'demo_first': False}))

    def test_copy_edit_after_approval_needs_new_review(self):
        b = brief()
        self.assertIsNone(approval_problem(b))
        b['segments'][0]['text'] = '改过的开头'
        self.assertIn('文案又改了', approval_problem(b))

    def test_aigc_footage_needs_recorded_review(self):
        b = brief(['AI-1124-夫妻对话', '产品外观'])
        self.assertIn('还没人审过', aigc_problem(b))
        b['aigc_approval'] = {'by': '用户', 'tags': ['AI-1124-夫妻对话']}
        self.assertIsNone(aigc_problem(b))
        b['segments'][0]['visual_tags'].append('AI-1124-单人口播')
        self.assertIn('AI-1124-单人口播', aigc_problem(b))

    def test_approve_aigc_then_demo_order(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            path = run / 'briefs' / 'B1.json'
            path.write_text(json.dumps(brief(['AI-1124-夫妻对话']), ensure_ascii=False))
            rd.approve_demo({}, run, ['B1'], '用户', 'demo 可以')
            self.assertNotIn('demo_approval', json.loads(path.read_text()))
            rd.approve_aigc({}, run, ['B1'], '用户', '素材可以')
            rd.approve_demo({}, run, ['B1'], '用户', 'demo 可以')
            b = json.loads(path.read_text())
            self.assertEqual(b['demo_approval']['note'], 'demo 可以')
            self.assertIsNone(demo_problem(b))

    def test_demo_only_permission_is_one_draft_demo_not_an_approval(self):
        b = {'brief_id': 'B1', 'status': 'draft', 'segments': [{'id': '1', 'text': '开头', 'visual_tags': ['x']}]}
        b['demo_production_authorization'] = {'mode': 'demo_only_before_review', 'by': '用户', 'instruction': '先做demo',
                                              'quantity': 1, 'copy_hash': copy_hash(b), 'ai_tags': [],
                                              'review_pending': True}
        self.assertTrue(permits_preview(b))
        self.assertIsNone(approval_problem(b))
        self.assertIn('还没人审过', demo_problem(b))
        b['demo_production_authorization']['quantity'] = 10
        self.assertFalse(permits_preview(b))


    def test_gate_blocks_bulk_until_demo_review(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            (run / 'briefs' / 'B1.json').write_text(json.dumps(brief(), ensure_ascii=False))
            with self.assertRaises(SystemExit) as ok:
                rd.gate({}, run, ['B1'], 'demo')
            self.assertEqual(ok.exception.code, 0)
            with self.assertRaises(SystemExit) as held:
                rd.gate({}, run, ['B1'], 'bulk')
            self.assertEqual(held.exception.code, 1)
            rd.approve_demo({}, run, ['B1'], 'Agent', '已看字体/音色/素材证据', '你确认满足要求后批量')
            a = json.loads((run / 'briefs' / 'B1.json').read_text())['demo_approval']
            self.assertEqual((a['by'], a['mode'], a['instruction']), ('Agent（用户委托）', 'delegated_check', '你确认满足要求后批量'))
            with self.assertRaises(SystemExit) as passed:
                rd.gate({}, run, ['B1'], 'bulk')
            self.assertEqual(passed.exception.code, 0)


    def test_gate_prints_platform_names_from_config(self):
        cfg = load_config('lux')
        key = next(iter(cfg['products']))
        b = brief()
        b.update(product_key=key, brand=cfg['brand_key'], date='2026-11-30', direction='聚会出场', selling_point='香')
        b['approval']['copy_hash'] = copy_hash(b)
        b['demo_first'] = False
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            (run / 'briefs' / 'B1.json').write_text(json.dumps(b, ensure_ascii=False))
            from io import StringIO
            from unittest.mock import patch
            with patch('sys.stdout', new=StringIO()) as out, self.assertRaises(SystemExit):
                rd.gate(cfg, run, ['B1'], 'bulk')
        self.assertIn('脚本标题：', out.getvalue())
        self.assertIn('分组名：', out.getvalue())


class PlatformRuleCardTest(unittest.TestCase):
    """力士这类产品平台提示词没有「### 分段文案」小节，任务卡不能把这当成连接故障。"""

    def _run_with(self, prompt):
        tmp = tempfile.mkdtemp()
        (Path(tmp) / "platform").mkdir()
        (Path(tmp) / "platform" / "p-video_script_create.txt").write_text(prompt)
        cfg = {"products": {"p": {"clipo_product_id": "x"}}}
        brief_card.platform_rules(cfg, tmp, ["p"])
        return cfg["products"]["p"]

    def test_section_rules_are_read_verbatim(self):
        p = self._run_with("## 脚本分段\n\n### 分段文案\n\n- 每段不超过 12 字\n- 只写正向描述\n")
        self.assertTrue(p["_platform_rules_sect"])
        self.assertEqual(p["_platform_copy_rules"], ["每段不超过 12 字", "只写正向描述"])

    def test_missing_section_lists_lines_under_their_own_heading(self):
        p = self._run_with("## 基本配置\n\n- 语速 1.5\n\n## 脚本分段\n\n- 一般 4~6 段\n")
        self.assertFalse(p["_platform_rules_sect"])
        self.assertEqual(p["_platform_copy_rules"], ["基本配置：语速 1.5", "脚本分段：一般 4~6 段"])

    def test_prompt_without_bullets_is_empty_not_an_error(self):
        p = self._run_with("## 基本配置\n\n只说一句话。\n")
        self.assertIsNone(p["_platform_copy_rules"])

    def test_missing_file_stops_with_the_mcp_command(self):
        tmp = tempfile.mkdtemp()
        with self.assertRaises(SystemExit) as e:
            brief_card.platform_rules({"products": {"p": {"clipo_product_id": "abc"}}}, tmp, ["p"])
        self.assertIn("get_product_prompts", str(e.exception))


class CopyGateTest(unittest.TestCase):
    def test_every_segment_plans_footage(self):
        segs = [{'id': '1', 'role': 'hook', 'text': '头发又塌了。'}]
        self.assertTrue(any('没写画面' in m for _, m in lint_visual_plan(segs, PRODUCT)))

    def test_name_and_ingredient_split(self):
        segs = [{'id': '1', 'role': 'product', 'text': '清扬控油蓬松洗发水，有SCA技术。', 'visual_tags': ['产品外观']}]
        self.assertTrue(any('拆成两段' in m for _, m in lint_visual_plan(segs, PRODUCT)))

    def test_opening_pool_allows_reuse_but_requires_valid_candidates(self):
        seg = {'id': '1', 'footage_pool': {'query': '开头', 'tags': ['开头'], 'score': 0.8, 'clips': [{'segment_id': 'a'}]}}
        self.assertEqual(lint_pools({'quantity': 10}, [seg]), [])
        seg['footage_pool']['clips'] = []
        self.assertTrue(any('素材池为空' in m for _, m in lint_pools({'quantity': 10}, [seg])))
        body = [{'id': '1'}, {'id': '2', 'visual_query': {'segment_id': 'b'}}]
        self.assertTrue(lint_pools({'quantity': 10}, body))

    def test_form_question_must_be_immediately_answered_by_named_product(self):
        cfg = {'copy_limits': {'name_not_before': 2, 'combo_chars_min': 1, 'combo_chars_max': 200, 'chars_per_second': 4.2}}
        product = {'full_name': '力士护发精油喷雾', 'name_aliases': ['力士护发精油喷雾'],
                   'selling_points': {'全SKU': {'must_mention': ['喷']}}, 'cta_required': ['直播间']}

        def errors(lines):
            segs = [{'role': role, 'text': text} for role, text in lines]
            return [m for level, m in lint_script([s['text'] for s in segs], segs, {'selling_point': '全SKU'}, cfg, product)
                    if level == 'error' and '第一次讲卖点' in m]
        answered = [('hook', '护发精油，还能用喷的？'), ('product', '力士护发精油喷雾，一喷化雾。'), ('cta', '进直播间看看。')]
        self.assertEqual(errors(answered), [])
        self.assertTrue(errors([('hook', '一喷就有效？')] + answered[1:]))

    def test_rewrite_gate_rejects_dropped_cta_and_segment_mismatch(self):
        cfg = load_config('qingyang')
        key, product = next((k, v) for k, v in cfg['products'].items() if v.get('cta_required'))
        name, cta = product['full_name'], product['cta_required'][0]
        b = {'brief_id': 'B1', 'product_key': key, 'brand': cfg['brand_key'], 'selling_point': '',
             'segments': [{'id': '1', 'role': 'product', 'text': f'{name}。'},
                          {'id': '2', 'role': 'cta', 'text': f'去{cta}看看。'}]}
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            (run / 'briefs' / 'B1.json').write_text(json.dumps(b, ensure_ascii=False))
            rewrites = run / 'rewrites.json'
            rewrites.write_text(json.dumps({'ok': {'brief_id': 'B1', 'texts': [f'{name}。', f'快去{cta}看看。']},
                                            'no_cta': {'brief_id': 'B1', 'texts': [f'{name}。', '快去看看。']},
                                            'short': {'brief_id': 'B1', 'texts': [f'{name}。']}}, ensure_ascii=False))
            bad = lint_rewrites(rewrites, cfg, run)
        self.assertEqual(sorted(bad), ['no_cta', 'short'])

if __name__ == '__main__':
    unittest.main()
