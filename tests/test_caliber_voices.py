import copy,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import caliber_voices as c
from caliber_voice_sync import revise

class CaliberVoiceTests(unittest.TestCase):
    def setUp(self):
        self.rule=dict(product_id=c.PID,expires=None,preferred_voices=[dict(id='yingzi',platform='volcengine',voice_type='yingzi',config={'resource_id':'seed-tts-2.0','speed_ratio':1.2}),dict(id='yizhi',platform='volcengine',voice_type='yizhi',config={'resource_id':'seed-tts-2.0','speed_ratio':1.2})])
        self.script=dict(product_id=c.PID,config=dict(tts=dict(volume=.8,speech_rate=1.5,voices=[dict(id='old',voice_type='old')])),segments=[dict(id='1',tts=dict(volume=.7,speech_rate=1.5,voice={'voice_type':'old'}))])
    def test_only_caliber_policy_applies_and_has_no_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'policy.json';path.write_text(json.dumps(self.rule))
            with patch.object(c,'POLICY',path):
                self.assertIsNone(c.policy('6adb4eaf5772ef9c43bab367'));self.assertIsNone(c.policy('6affb6e6fcfeaaf9db29b59f'));self.assertIsNone(c.policy('6afae3446f30d38e72d8d47b'));self.assertIsNone(c.policy(c.PID)['expires'])
    def test_priority_pair_and_12_speed_with_volume_and_other_config_preserved(self):
        s=copy.deepcopy(self.script);s['config']['bgm']={'keep':'exact'};before=copy.deepcopy(s);out=c.apply_script(s,self.rule)
        self.assertEqual(s,before);self.assertEqual(out['config']['bgm'],before['config']['bgm']);self.assertEqual(out['config']['tts']['volume'],.8);self.assertEqual(out['config']['tts']['speech_rate'],1.2);self.assertEqual(len(out['config']['tts']['voices']),2);self.assertEqual(out['segments'][0]['tts'],dict(volume=.7,speech_rate=1.2,voice=None));self.assertFalse(c.script_issues(out,self.rule))
    def test_fallback_keeps_original_candidates_and_speed(self):
        brief={'caliber_voice_fallback_reason':'本条两款均不适配，保留原有指定人设'};out=c.apply_script(self.script,self.rule,brief)
        self.assertEqual(out['config']['tts'],self.script['config']['tts']);self.assertFalse(c.actual_issues('old',self.rule,brief))
    def test_pair_rotates_across_videos_and_native_speed_not_14(self):
        with patch.object(c,'policy',return_value=self.rule):
            first=c.native_choice(self.script,c.PID,'B01-V01');second=c.native_choice(self.script,c.PID,'B01-V02')
        self.assertEqual((first[0]['voice_type'],second[0]['voice_type']),('yingzi','yizhi'));self.assertEqual(first[1],1.2);self.assertEqual(second[1],1.2)
    def test_other_skus_native_calls_are_untouched(self):
        with patch.object(c,'policy',return_value=None):self.assertIsNone(c.native_choice(self.script,'other','B-V01'))
    def test_readback_gate_rejects_wrong_speed_voice_and_segment_override(self):
        out=c.apply_script(self.script,self.rule)
        for mutate in [lambda s:s['config']['tts'].update(speech_rate=1.4),lambda s:s['config']['tts'].update(voices=[]),lambda s:s['segments'][0]['tts'].update(voice={'voice_type':'old'})]:
            d=copy.deepcopy(out);mutate(d);self.assertTrue(c.script_issues(d,self.rule))
    def test_actual_voice_must_match_priority_or_have_fallback_reason(self):
        self.assertFalse(c.actual_issues('yingzi',self.rule));self.assertTrue(c.actual_issues('old',self.rule))
    def test_prompt_has_permanent_additions_and_keeps_other_sections(self):
        old='### TTS\n- 全局 TTS 朗读人列表固定为 6 个中文音色。小何等。\n- 语速 1.5，以上 6 个音色统一使用。\n### BGM\n- 仅清扬专用\n'
        after=revise(old,'video_script_create');self.assertIn('### BGM\n- 仅清扬专用',after);self.assertIn('不设置本周结束或其他到期时间',after);self.assertIn('不扩展到Core',after);self.assertIn('1.2倍速',after);self.assertIn('继续保留为可选项',after)

if __name__=='__main__':unittest.main()
