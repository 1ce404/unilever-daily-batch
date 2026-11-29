import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import clipo_batch as cb

class RequestCaptured(Exception):pass

class VisualDecorRequestTests(unittest.TestCase):
    def capture(self,plan):
        recorded=[]
        def api(method,path,body=None,**kw):
            self.assertEqual((method,path),('POST','/video-script-generations'))
            recorded.append(body);raise RequestCaptured()
        brief=dict(segments=[dict(id='1',role='product',text='这款产品很清爽')],production_plan=plan)
        with patch('subtitle_modes.live_policy_for_product',return_value=None),patch.object(cb,'api',side_effect=api):
            with self.assertRaises(RequestCaptured):cb.build_script('product',brief,'title')
        return recorded[0]['requirement']

    def test_decor_plan_reaches_platform_without_adding_transition_demand(self):
        plan='卖点段短暂星光，避开产品、字幕和CTA，CTA及合规保持原布局'
        request=self.capture(dict(visual_decor=plan))
        self.assertIn(plan,request)
        self.assertNotIn('至少两种适当转场',request)
        self.assertIn('不因增加包装自动添加转场',request)
        self.assertIn('这款产品很清爽',request)

    def test_explicit_transition_direction_is_preserved_when_later_requested(self):
        instruction='本次已明确指定：仅第2段使用原生快速淡化'
        request=self.capture(dict(visual_decor='短暂聚焦',transitions=instruction))
        self.assertIn(instruction,request)
        self.assertNotIn('至少两种适当转场',request)

if __name__=='__main__':unittest.main()
