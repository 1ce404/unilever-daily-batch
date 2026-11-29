"""Keep the real youth schedule rows separate from the adult core bundle."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import load_config
from lint_copy import lint_text
from parse_schedule import product_key


class CoreProducts(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config("qingyang")
        self.teen = self.cfg["products"]["huxi_teen"]

    def test_youth_schedule_does_not_match_generic_xihu_bundle(self):
        for store in [
            "洗护号青少年品线（商品卡）",
            "洗护号青少年品线（商品卡）青少年单瓶650g，49.9元",
            "青少年呼吸瓶",
        ]:
            with self.subTest(store=store):
                key = product_key(self.cfg, store)
                self.assertEqual(key, "huxi_teen")
                self.assertEqual(
                    self.cfg["products"][key]["clipo_product_id"],
                    "6affb6e6fcfeaaf9db29b59f",
                )

    def test_existing_products_keep_their_routes(self):
        for store, expected in [
            ("清扬官方旗舰店", "2x"),
            ("洗护号", "huxi"),
            ("清扬洗护号直播间", "huxi"),
            ("控油樱花", "huxi"),
            ("Cyber", "selenium"),
        ]:
            self.assertEqual(product_key(self.cfg, store), expected)

    def test_single_bottle_cannot_inherit_adult_bundle_copy(self):
        issues = lint_text("樱花套组，79.9元拍一发六。", self.cfg, self.teen)
        errors = [msg for level, msg in issues if level == "error"]
        self.assertTrue(any("樱花" in msg for msg in errors))
        self.assertTrue(any("拍一发六" in msg for msg in errors))
        self.assertTrue(any("79.9" in msg for msg in errors))
        valid = lint_text("青少年呼吸瓶，海盐香味，戳下方链接。", self.cfg, self.teen)
        self.assertFalse([msg for level, msg in valid if level == "error"])

    def test_distinct_purchase_forms_and_cta(self):
        bundle = self.cfg["products"]["huxi"]
        self.assertNotEqual(bundle["clipo_product_id"], self.teen["clipo_product_id"])
        self.assertEqual(bundle["short_name"], "控油樱花")
        self.assertEqual(bundle["sales_form"], "bundle")
        self.assertEqual(bundle["cta_required"], ["直播间"])
        self.assertEqual(self.teen["sales_form"], "single_bottle")
        self.assertEqual(self.teen["scent"], "海盐")
        self.assertEqual(self.teen["mechanism"]["allowed_numbers"], [])
        self.assertNotIn("直播间", self.teen["cta_required"])
        self.assertEqual(self.teen["cta_required"], ["链接"])
        self.assertTrue([msg for level, msg in lint_text("戳商品卡。", self.cfg, self.teen) if level == "error"])


if __name__ == "__main__":
    unittest.main()
