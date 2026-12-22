"""Offline regression for explicit human approvals, current-version fingerprints and naming.
No platform calls and no local content QC criteria.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import brief_card
import review_doc as rd
from common import load_config, aigc_problem, approval_problem, copy_hash, demo_first, demo_problem, permits_preview, delivery_name, script_quantity_problem
from common import configuration_hash, configuration_problem, demo_hash

PRODUCT = {'full_name': '清扬控油蓬松洗发水', 'name_aliases': ['清扬控油蓬松洗发水'],
           'ingredient_terms': ['SCA'], 'intro_footage': ['产品外观']}


def brief(tags=None, configured=True):
    b = {'brief_id': 'B1', 'product_key': 'p', 'status': 'approved', 'quantity': 10,
         'segments': [{'id': '1', 'role': '钩子', 'text': '开头', 'visual_tags': tags or ['产品外观']}]}
    b['approval'] = {'by': '用户', 'note': '通过', 'copy_hash': copy_hash(b)}
    if configured:
        b['configuration_approval'] = {'by': '用户', 'note': '配置可以', 'configuration_hash': configuration_hash(b)}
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

    def test_name_starts_with_first_spoken_line_after_original_video_or_image(self):
        expected = delivery_name(self.cfg, self.b, [self.b])
        self.b['segments'] = [
            {'id': '1', 'silent': True, 'footage': '原片开头'},
            {'id': '2', 'type': 'original', 'duration_seconds': 2},
            {'id': '3', 'type': 'dubbing', 'content': '衣领理好了，刘海还没理顺。'},
        ]
        self.assertEqual(delivery_name(self.cfg, self.b, [self.b]), expected)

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
    def test_quantity_is_task_input_not_a_local_quality_threshold(self):
        for quantity in (1, 10, 15, 21, 40):
            self.assertIsNone(script_quantity_problem({'quantity': quantity}))
        for quantity in (0, -1, True, '10'):
            self.assertIn('正整数', script_quantity_problem({'quantity': quantity}))

    def test_every_brand_demo_first_by_default(self):
        self.assertTrue(demo_first({}, {}))
        self.assertTrue(demo_first({}, {'demo_first': False}))
        self.assertFalse(demo_first({}, {'demo_first': False, 'demo_skip_instruction': '这批不用demo'}))

    def test_copy_edit_after_approval_needs_new_review(self):
        b = brief()
        self.assertIsNone(approval_problem(b))
        b['segments'][0]['text'] = '改过的开头'
        self.assertIn('文案或画面条件又改了', approval_problem(b))

    def test_aigc_footage_needs_recorded_review(self):
        b = brief(['AI-1124-夫妻对话'])
        b['new_aigc_tags'] = ['AI-1124-夫妻对话']
        self.assertIn('还没人审过', aigc_problem(b))
        b['aigc_approval'] = {'by': '用户', 'tags': ['AI-1124-夫妻对话']}
        self.assertIsNone(aigc_problem(b))
        b['new_aigc_tags'].append('AI-1124-单人口播')
        self.assertIn('AI-1124-单人口播', aigc_problem(b))

    def test_approve_aigc_then_demo_order(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            path = run / 'briefs' / 'B1.json'
            b = brief(['AI-1124-夫妻对话'])
            b['new_aigc_tags'] = ['AI-1124-夫妻对话']
            path.write_text(json.dumps(b, ensure_ascii=False))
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
                                              'quantity': 1, 'copy_hash': copy_hash(b), 'configuration_hash': configuration_hash(b), 'ai_tags': [],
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
            with self.assertRaises(SystemExit) as pending:
                rd.gate({}, run, ['B1'], 'bulk')
            self.assertEqual(pending.exception.code, 1)
            rd.set_ai_review({}, run, ['B1'], '用户', '这批开成片审核', 'on')
            self.assertEqual(json.loads((run / 'briefs' / 'B1.json').read_text())['demo_approval'], a)
            with self.assertRaises(SystemExit) as passed:
                rd.gate({}, run, ['B1'], 'bulk')
            self.assertEqual(passed.exception.code, 0)


    def test_gate_prints_platform_names_from_config(self):
        cfg = load_config('lux')
        key = next(iter(cfg['products']))
        b = brief()
        b.update(product_key=key, brand=cfg['brand_key'], date='2026-11-30', direction='聚会出场', selling_point='香')
        b['approval']['copy_hash'] = copy_hash(b)
        b['configuration_approval']['configuration_hash'] = configuration_hash(b)
        b['demo_first'] = False
        b['demo_skip_instruction'] = '这批不用demo'
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            (run / 'briefs' / 'B1.json').write_text(json.dumps(b, ensure_ascii=False))
            with self.assertRaises(SystemExit) as pending:
                rd.gate(cfg, run, ['B1'], 'bulk')
            self.assertEqual(pending.exception.code, 1)
            rd.set_ai_review(cfg, run, ['B1'], '用户', '不开成片审核', 'off')
            from io import StringIO
            from unittest.mock import patch
            with patch('sys.stdout', new=StringIO()) as out, self.assertRaises(SystemExit):
                rd.gate(cfg, run, ['B1'], 'bulk')
        self.assertIn('脚本标题：', out.getvalue())
        self.assertIn('分组名：', out.getvalue())


class FinalReviewChoiceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name)
        self.folder = self.run_dir / 'briefs'
        self.folder.mkdir()
        for bid in ('B1', 'B2', 'B3'):
            (self.folder / f'{bid}.json').write_text(json.dumps(dict(brief(), brief_id=bid)))

    def read(self, bid='B1'):
        return json.loads((self.folder / f'{bid}.json').read_text())

    def record(self, cmd, note, *flags):
        argv = ['review_doc.py', cmd, '--config', 'lux', '--run', str(self.run_dir),
                '--brief', 'B1', '--by', '用户', '--note', note, *flags]
        with patch.object(sys, 'argv', argv):
            rd.main()

    def assert_bulk(self, allowed, *ids):
        with self.assertRaises(SystemExit) as status:
            rd.gate({}, self.run_dir, ids or ['B1'], 'bulk')
        self.assertEqual(status.exception.code, 0 if allowed else 1)

    def test_demo_and_review_together_apply_only_to_selected_briefs(self):
        for mode, note in [('on', '两条 demo 都可以，这批开审核'), ('off', '两条都可以，本批不审')]:
            with self.subTest(mode=mode):
                self.record('approve-demo', note, '--brief', 'B2', '--ai-review', mode)
                for bid in ('B1', 'B2'):
                    saved = self.read(bid)
                    self.assertEqual(saved['demo_approval']['note'], note)
                    self.assertEqual(rd.review_mode(saved), mode)
                    self.assertEqual(saved['ai_review']['note'], note)
                self.assert_bulk(True, 'B1', 'B2')
                self.assertNotIn('ai_review', self.read('B3'))
                self.assertNotIn('demo_approval', self.read('B3'))

    def test_early_opt_out_survives_new_demo_without_approving_it(self):
        self.record('set-ai-review', '这批成片不审', '--ai-review', 'off')
        self.assertNotIn('demo_approval', self.read())
        self.assert_bulk(False)
        self.record('approve-demo', '样片可以')
        self.assert_bulk(True)
        b = self.read()
        b.update(job_id='new-task', demo_cut_ids=['new-cut'])
        (self.folder / 'B1.json').write_text(json.dumps(b))
        self.assert_bulk(False)
        self.record('approve-demo', '新版也可以')
        self.assertEqual(self.read()['ai_review'], b['ai_review'])
        self.assert_bulk(True)

    def test_demo_only_waits_for_choice_even_for_one_cut(self):
        b = self.read()
        b['quantity'] = 1
        (self.folder / 'B1.json').write_text(json.dumps(b))
        self.record('approve-demo', 'demo 通过')
        self.assertIsNone(rd.review_mode(self.read()))
        self.assert_bulk(False)
        self.record('set-ai-review', '这条开审核', '--ai-review', 'on')
        self.assertEqual(self.read()['demo_approval']['note'], 'demo 通过')
        self.assert_bulk(True)

    def test_no_default_or_implicit_review_permission(self):
        with patch('sys.stderr'):
            for cmd, flags in [('set-ai-review', []), ('approve-demo', ['--ai-review', 'auto']),
                               ('approve-config', ['--ai-review', 'on'])]:
                with self.subTest(cmd=cmd), self.assertRaises(SystemExit):
                    self.record(cmd, '好的', *flags)
        self.assertNotIn('ai_review', self.read())
        self.assertIsNone(rd.review_mode({'ai_review': {'mode': 'off'}}))

    def test_delegated_demo_records_users_choice_separately_from_agent_evidence(self):
        instruction = '你检查 demo，没问题就继续，这批不用成片审核'
        self.record('approve-demo', '已核对配置和素材', '--delegated', instruction, '--ai-review', 'off')
        saved = self.read()
        self.assertEqual(saved['demo_approval']['by'], 'Agent（用户委托）')
        self.assertEqual(saved['ai_review']['by'], '用户')
        self.assertEqual(saved['ai_review']['note'], instruction)
        self.assert_bulk(True)


class PlatformRuleCardTest(unittest.TestCase):
    def test_full_current_prompt_is_preserved_without_extracting_only_bullets(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'platform'
            path.mkdir()
            prompt = '## 当前口径\n段数按本次需求。\n- 语速 1.5\n\n附注不得丢失。'
            (path / 'p-video_script_create.txt').write_text(prompt)
            cfg = {'products': {'p': {'clipo_product_id': 'x'}}}
            brief_card.platform_rules(cfg, root, ['p'])
            self.assertEqual(cfg['products']['p']['_platform_prompt'], prompt)

    def test_empty_prompt_is_unconfigured_but_missing_source_is_an_error(self):
        with tempfile.TemporaryDirectory() as root:
            cfg = {'products': {'p': {'clipo_product_id': 'abc'}}}
            with self.assertRaises(SystemExit) as error:
                brief_card.platform_rules(cfg, root, ['p'])
            self.assertIn('abc', str(error.exception))
            self.assertIn(str(Path(root, 'platform', 'p-video_script_create.txt')), str(error.exception))
            path = Path(root) / 'platform'
            path.mkdir()
            (path / 'p-video_script_create.txt').write_text('')
            brief_card.platform_rules(cfg, root, ['p'])
            self.assertEqual(cfg['products']['p']['_platform_prompt'], '')


class ReviewRecordsTest(unittest.TestCase):
    def test_existing_ai_material_needs_no_new_material_review(self):
        b = brief(['AI-1124-现有素材'])
        self.assertIsNone(aigc_problem(b))
        b['new_aigc_segment_ids'] = ['new-source']
        self.assertIn('还没人审过', aigc_problem(b))
        b['aigc_approval'] = {'by': '用户', 'segment_ids': ['new-source']}
        self.assertIsNone(aigc_problem(b))
        b['new_aigc_segment_ids'].append('another-source')
        self.assertIn('新增素材', aigc_problem(b))

    def test_resource_change_reopens_configuration_and_demo_only(self):
        b = brief()
        b['config'] = {'speech_rate': 1.4}
        b['approval']['copy_hash'] = copy_hash(b)
        b['configuration_approval']['configuration_hash'] = configuration_hash(b)
        b['demo_approval'] = {'by': '用户', 'copy_hash': copy_hash(b), 'configuration_hash': configuration_hash(b), 'demo_hash': demo_hash(b)}
        b['delivery_date'] = '2026-12-11'
        self.assertIsNone(approval_problem(b))
        self.assertIsNone(configuration_problem(b))
        self.assertIsNone(demo_problem(b))
        b['config']['speech_rate'] = 1.2
        self.assertIsNone(approval_problem(b))
        self.assertIsNotNone(configuration_problem(b))
        self.assertIsNotNone(demo_problem(b))

    def test_brief_confirmation_and_script_confirmation_are_separate(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            b = brief()
            b.update(status='draft', segments=[])
            b.pop('approval')
            path = run / 'briefs' / 'B1.json'
            path.write_text(json.dumps(b))
            rd.approve_brief({}, run, ['B1'], '用户', '按这个安排直接建稿')
            saved = json.loads(path.read_text())
            self.assertEqual(saved['brief_approval']['note'], '按这个安排直接建稿')
            self.assertNotIn('approval', saved)
            self.assertNotIn('demo_approval', saved)
            self.assertEqual(saved['status'], 'draft')

    def test_brief_table_does_not_expose_script_or_asset_planning(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            b = brief()
            b.update(brand='test', date='2026-12-09', direction='产品使用场景', channel='千川', delivery_date='2026-12-11')
            b['segments'][0]['text'] = '只在脚本阶段展示的正文'
            (run / 'briefs/B1.json').write_text(json.dumps(b))
            cfg = {'brand_key': 'test', 'products': {'p': {'full_name': '测试产品'}}}
            rd.render_brief(cfg, run)
            text = (run / 'brief-test.md').read_text()
            self.assertIn('2026-12-11', text)
            self.assertIn('总条数：10；brief 数：1', text)
            self.assertNotIn('只在脚本阶段展示的正文', text)
            self.assertNotIn('产品外观', text)

    def test_user_script_approval_is_not_blocked_by_a_removed_wordlist(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            b = brief()
            b.update(status='draft')
            b.pop('approval')
            path = run / 'briefs' / 'B1.json'
            path.write_text(json.dumps(b))
            rd.approve({'banned_words': {'error': ['开头']}}, run, ['B1'], '用户', '正文确认')
            self.assertIsNone(approval_problem(json.loads(path.read_text())))


class TwoStageScriptTest(unittest.TestCase):
    def test_original_timing_and_transitions_reopen_configuration_and_demo_only(self):
        fade = {'name': '快速淡化', 'type': 'quickFade', 'durationInFrames': 6}
        for change in ({'duration_seconds': 4}, {'transition': [fade]},
                       {'visual': {'shot_transitions': [fade]}}, {'visual': {'shot_transition': fade}}):
            with self.subTest(change=change):
                b = brief()
                segment = {'id': '1', 'type': 'original', 'visual': {}}
                b['segments'] = [segment]
                b['approval']['copy_hash'] = copy_hash(b)
                b['configuration_approval']['configuration_hash'] = configuration_hash(b)
                b['demo_approval'] = {'by': '用户', 'configuration_hash': configuration_hash(b), 'demo_hash': demo_hash(b)}
                self.assertIsNone(demo_problem(b))
                segment.update(change)
                self.assertIsNone(approval_problem(b))
                self.assertIsNotNone(configuration_problem(b))
                self.assertIsNotNone(demo_problem(b))

    def test_empty_transition_list_turns_off_legacy_fade_but_null_keeps_it(self):
        b = brief()
        visual = {'shot_transition': {'name': '快速淡化', 'type': 'quickFade', 'durationInFrames': 6}}
        b['segments'][0]['visual'] = visual
        b['approval']['copy_hash'] = copy_hash(b)
        b['configuration_approval']['configuration_hash'] = configuration_hash(b)
        visual['shot_transitions'] = None
        self.assertIsNone(configuration_problem(b))
        visual['shot_transitions'] = []
        self.assertIsNone(approval_problem(b))
        self.assertIsNotNone(configuration_problem(b))
        self.assertIn('shot_transition', visual)

    def test_review_round_trip_keeps_an_original_image_out_of_the_voiceover(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            cfg = {'brand_key': 'test', 'brand': '测试品牌', 'products': {'p': PRODUCT}}
            b = brief()
            image = {'id': '1', 'type': 'original', 'duration_seconds': 2.5,
                     'visual': {'props': {'tags': ['产品外观']}, 'shot_transitions': []}}
            b.update(date='2026-12-18', direction='使用演示',
                     segments=[image, {'id': '2', 'type': 'dubbing', 'content': '原来的口播'},
                               {'id': '3', 'text': '旧版正文'}])
            path = run / 'briefs/B1.json'
            path.write_text(json.dumps(b))
            rd.render(cfg, run)
            xml = (run / 'review-test.xml').read_text()
            self.assertIn('（无口播）', xml)
            self.assertNotIn('原片原声', xml)
            modified = xml.replace('原来的口播', '修改后的口播').replace('旧版正文', '旧版修改')
            with patch.object(rd, 'lark_fetch', return_value=modified):
                rd.sync(cfg, run, 'offline-review')
            segments = json.loads(path.read_text())['segments']
            self.assertEqual(segments[0], image)
            self.assertEqual(segments[1]['content'], '修改后的口播')
            self.assertNotIn('text', segments[1])
            self.assertEqual(segments[2]['text'], '旧版修改')

    def test_rebuilt_demo_does_not_inherit_the_previous_cut_release(self):
        b = brief()
        b.update(job_id='old-task', demo_cut_ids=['old-cut'])
        b['demo_approval'] = {'by': '用户', 'configuration_hash': configuration_hash(b), 'demo_hash': demo_hash(b)}
        self.assertIsNone(demo_problem(b))
        b.update(job_id='new-task', demo_cut_ids=['new-cut'])
        self.assertIsNone(approval_problem(b))
        self.assertIsNone(configuration_problem(b))
        self.assertIsNotNone(demo_problem(b))

    def test_script_release_allows_configuration_but_not_demo(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            path = run / 'briefs/B1.json'
            path.write_text(json.dumps(brief(configured=False)))
            with self.assertRaises(SystemExit) as ready:
                rd.gate({}, run, ['B1'], 'config')
            self.assertEqual(ready.exception.code, 0)
            with self.assertRaises(SystemExit) as held:
                rd.gate({}, run, ['B1'], 'demo')
            self.assertEqual(held.exception.code, 1)
            rd.approve_demo({}, run, ['B1'], '用户', '仍缺配置确认')
            self.assertNotIn('demo_approval', json.loads(path.read_text()))
            rd.approve_config({}, run, ['B1'], '用户', '当前配置可以，出一条demo')
            saved = json.loads(path.read_text())
            self.assertEqual(saved['configuration_approval']['note'], '当前配置可以，出一条demo')
            self.assertNotIn('demo_approval', saved)
            with self.assertRaises(SystemExit) as ready:
                rd.gate({}, run, ['B1'], 'demo')
            self.assertEqual(ready.exception.code, 0)
            with self.assertRaises(SystemExit) as held:
                rd.gate({}, run, ['B1'], 'bulk')
            self.assertEqual(held.exception.code, 1)

    def test_configuration_cannot_substitute_for_script_release(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            b = brief(configured=False)
            b.update(status='draft')
            b.pop('approval')
            path = run / 'briefs/B1.json'
            path.write_text(json.dumps(b))
            rd.approve_config({}, run, ['B1'], '用户', '配置可以')
            self.assertNotIn('configuration_approval', json.loads(path.read_text()))

    def test_segment_effect_change_reopens_configuration_without_reopening_copy(self):
        b = brief()
        b['segments'][0]['sound_effects'] = {'mode': 'category', 'volume': 0.5, 'props': {'category': '提示音'}}
        self.assertIsNone(approval_problem(b))
        self.assertIsNotNone(configuration_problem(b))

    def test_visual_condition_change_invalidates_both_releases(self):
        b = brief()
        b['segments'][0]['visual_tags'] = ['另一个标签']
        self.assertIsNotNone(approval_problem(b))
        self.assertIsNotNone(configuration_problem(b))

    def test_reading_candidate_counts_does_not_reopen_script_or_configuration(self):
        b = brief()
        for count in [0, 5, None]:
            b['segments'][0]['visual_count'] = count
            self.assertIsNone(approval_problem(b))
            self.assertIsNone(configuration_problem(b))

    def test_explicit_arrangement_changes_reviewed_visual_condition_and_does_not_mutate_payload(self):
        import copy
        b = brief()
        b['segments'][0]['visual'] = {'mode': 'material_segment', 'props': {'product_id': 'id', 'tags': ['使用演示']}}
        before = copy.deepcopy(b)
        fingerprint = copy_hash(b)
        self.assertEqual(b, before)
        b['segments'][0]['visual']['arrangement_mode'] = 'random_interval'
        self.assertEqual(copy_hash(b), fingerprint)
        b['segments'][0]['visual']['arrangement_mode'] = 'full_sequence'
        self.assertNotEqual(copy_hash(b), fingerprint)

    def test_preview_permission_is_bound_to_configuration_as_well_as_copy(self):
        b = {'status': 'draft', 'segments': [{'id': '1', 'text': 'demo口播'}]}
        b['demo_production_authorization'] = {'mode': 'demo_only_before_review', 'by': '用户', 'instruction': '先只做一条demo',
                                              'quantity': 1, 'copy_hash': copy_hash(b), 'configuration_hash': configuration_hash(b),
                                              'ai_tags': [], 'review_pending': True}
        self.assertTrue(permits_preview(b))
        b['config'] = {'tts': {'speech_rate': 1.1}}
        self.assertFalse(permits_preview(b))

    def test_rendered_script_uses_current_visual_counts_and_native_content(self):
        with tempfile.TemporaryDirectory() as root:
            run = Path(root)
            (run / 'briefs').mkdir()
            b = brief()
            b.update(brand='test', date='2026-12-10', direction='使用演示')
            b['segments'] = [{'id': '1', 'type': 'dubbing', 'content': '实际正文',
                              'visual': {'mode': 'material_segment', 'arrangement_mode': 'full_sequence', 'props': {'tags': ['使用实录']}},
                              'visual_count': None}]
            (run / 'briefs/B1.json').write_text(json.dumps(b))
            rd.render({'brand': '测试品牌', 'brand_key': 'test', 'products': {'p': {'full_name': '测试产品'}}}, run)
            text = (run / 'review-test.md').read_text()
            self.assertIn('实际正文', text)
            self.assertIn('使用实录', text)
            self.assertIn('数不出', text)
            self.assertNotIn('| 秒数 |', text)
            self.assertNotIn('QC', text)


if __name__ == '__main__':
    unittest.main()
