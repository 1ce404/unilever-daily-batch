"""Real Cyber directions must route separately and keep actual footage in scope."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from common import load_config
from cyber_scope import draft_issues, lint_scope, lint_segments
from parse_schedule import resolve_row
from lint_copy import lint_text
import clipo_batch as cb


class CyberScope(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config("qingyang")
        self.combo = self.cfg["products"]["selenium"]
        self.green = self.cfg["products"]["cyber_green"]
        self.sel = self.cfg["products"]["cyber_selenium"]

    def route(self, direction, **extra):
        return resolve_row(dict(store="Cyber", direction=direction, **extra), self.cfg)

    def test_real_single_green_titles(self):
        for title in ["爆款裂变：绿蓬蓬功效种草（单瓶live＋产品混剪）", "纯混剪：绿蓬蓬香味种草（海洋香）"]:
            self.assertEqual(self.route(title)["product_key"], "cyber_green")

    def test_real_selenium_title(self):
        self.assertEqual(self.route("爆款裂变：二硫化硒功效种草（开头2秒不变＋产品混剪）")["product_key"], "cyber_selenium")

    def test_cp_and_shared_titles(self):
        for title in ["兜底CP机制种草", "兜底CP功效种草（控油切入，绿先黄后，不明确机制）", "超硒瓶200g＋超蓬瓶300g，赠钦小扬挂件", "AIGC前贴＋混剪（自主安排）"]:
            self.assertEqual(self.route(title)["product_key"], "selenium")
        self.assertEqual(self.route("兜底CP（绿先黄后）")["visual_product_order"], ["green", "selenium"])

    def test_ingredient_in_selling_point_does_not_force_single_product(self):
        self.assertEqual(self.route("AIGC前贴＋混剪（自主安排）", selling_point="二硫化硒")["product_scope"], "combo")

    def test_explicit_scope_and_contradictions(self):
        self.assertEqual(self.route("自主安排", product_scope="绿蓬蓬")["product_key"], "cyber_green")
        with self.assertRaises(ValueError):
            self.route("兜底CP，绿先黄后", product_scope="green")
        with self.assertRaises(ValueError):
            self.route("绿蓬蓬香味", product_scope="selenium")

    def test_existing_core_and_caliber_routes_are_unchanged(self):
        for store, key in [("洗护号青少年品线（商品卡）", "huxi_teen"), ("清扬洗护号直播间", "huxi"), ("清扬官方旗舰店", "2x")]:
            self.assertEqual(resolve_row({"store": store, "direction": "普通种草"}, self.cfg)["product_key"], key)

    def test_one_platform_library_and_inherited_shared_rules(self):
        self.assertEqual({p["clipo_product_id"] for p in [self.combo, self.green, self.sel]}, {"6afae3446f30d38e72d8d47b"})
        self.assertEqual(self.green["review_blocks"], self.combo["review_blocks"])
        self.assertIn(self.combo["rules"][0], self.green["rules"])
        self.assertNotIn("二硫化硒", self.green["selling_points"])
        self.assertFalse(self.green["mechanism"]["allowed_numbers"])
        self.assertFalse(self.combo["mechanism"]["allowed_numbers"])

    def test_cross_sku_claims_and_old_price_are_rejected(self):
        for text, product in [("含二硫化硒。", self.green), ("绿蓬蓬，海洋香。", self.sel), ("149.9元，拍一发六。", self.green)]:
            self.assertTrue([m for level, m in lint_text(text, self.cfg, product) if level == "error"])

    def test_named_product_requires_its_exclusive_tags(self):
        sg = {"id": "1", "text": "清扬绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}
        self.assertEqual(lint_segments([sg], self.green), [])
        for tags in [["二硫化硒-外观"], ["绿蓬蓬-外观", "二硫化硒-外观"], ["绿蓬蓬-外观", "洗头"]]:
            self.assertTrue(lint_segments([dict(sg, visual_tags=tags)], self.green))
        self.assertTrue(lint_segments([dict(sg, visual_tags=["二硫化硒-外观"])], self.combo))

    def test_cp_order_is_checked(self):
        segments = [{"id": "1", "text": "绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}, {"id": "2", "text": "二硫化硒。", "visual_tags": ["二硫化硒-外观"]}]
        b = {"segments": segments, "visual_product_order": ["green", "selenium"]}
        self.assertEqual(lint_scope(b, self.combo), [])
        self.assertTrue(lint_scope(dict(b, segments=list(reversed(segments))), self.combo))

    def test_selected_source_is_checked_not_only_the_plan(self):
        index = {"g": {"object_url": "https://media/green.mp4", "tags": ["绿蓬蓬-外观"]}, "s": {"object_url": "https://media/sel.mp4", "tags": ["二硫化硒-外观"]}}
        b = {"segments": [{"id": "1", "text": "绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}]}
        d = {"clips": [{"id": "1-video", "trackId": "main", "from": 0, "props": {"src": "https://media/green.mp4?signature=new"}}]}
        self.assertEqual(draft_issues(b, self.green, d, index), [])
        d["clips"][0]["props"]["src"] = "https://media/sel.mp4"
        self.assertTrue(draft_issues(b, self.green, d, index))
        d["clips"][0]["props"]["src"] = "https://media/unknown.mp4"
        self.assertTrue(draft_issues(b, self.green, d, index))

    def test_caption_rewrite_cannot_switch_product(self):
        index = {"g": {"object_url": "https://media/green.mp4", "tags": ["绿蓬蓬-外观"]}}
        b = {"segments": [{"id": "1", "text": "绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}]}
        d = {"clips": [{"id": "1-video", "trackId": "main", "from": 0, "props": {"src": "https://media/green.mp4"}}, {"id": "s1-1", "trackId": "overlay", "from": 0, "props": {"text": "二硫化硒。"}}]}
        self.assertTrue(draft_issues(b, self.combo, d, index))

    def test_render_entry_rejects_wrong_actual_product_without_writes(self):
        b = {"brief_id": "B1", "product_key": "cyber_green", "segments": [{"id": "1", "text": "绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}]}
        d = {"clips": [{"id": "1-video", "trackId": "main", "from": 0, "props": {"src": "https://media/sel.mp4"}}]}
        with patch.object(cb, "CFG", dict(self.cfg, watermark={})), patch.object(cb, "with_bgm_volume", side_effect=lambda d, p: d), patch.object(cb, "bad_footage", return_value=[]), patch.object(cb, "footage_index", return_value={"s": {"object_url": "https://media/sel.mp4", "tags": ["二硫化硒-外观"]}}), patch.object(cb, "api", side_effect=AssertionError("No API write")):
            with self.assertRaises(RuntimeError):
                cb.prepare_draft(type("S", (), {})(), b, {"cut_id": "cut"}, "B1-V01", {"id": "cut", "draft": d})

    def test_shared_scene_is_allowed_for_a_single_product(self):
        index = {"oil": {"object_url": "https://media/oil.mp4", "tags": ["头皮出油"]}}
        b = {"segments": [{"id": "1", "text": "发根看着油塌。", "visual_tags": ["头皮出油"]}]}
        d = {"clips": [{"id": "1-video", "trackId": "main", "from": 0, "props": {"src": "https://media/oil.mp4"}}]}
        self.assertEqual(draft_issues(b, self.green, d, index), [])

    def test_actual_cp_source_order_must_match_schedule(self):
        index = {"g": {"object_url": "https://media/green.mp4", "tags": ["绿蓬蓬-外观"]}, "s": {"object_url": "https://media/sel.mp4", "tags": ["二硫化硒-外观"]}}
        b = {"segments": [{"id": "1", "text": "绿蓬蓬。", "visual_tags": ["绿蓬蓬-外观"]}, {"id": "2", "text": "二硫化硒。", "visual_tags": ["二硫化硒-外观"]}], "visual_product_order": ["green", "selenium"]}
        d = {"clips": [{"id": "1-video", "trackId": "main", "from": 0, "props": {"src": "https://media/green.mp4"}}, {"id": "2-video", "trackId": "main", "from": 30, "props": {"src": "https://media/sel.mp4"}}]}
        self.assertEqual(draft_issues(b, self.combo, d, index), [])
        d["clips"][0]["from"], d["clips"][1]["from"] = 30, 0
        self.assertTrue(draft_issues(b, self.combo, d, index))


if __name__ == "__main__":
    unittest.main()
