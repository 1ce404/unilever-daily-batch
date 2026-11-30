import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import task_batch_revoice as m
class RevoiceTests(unittest.TestCase):
 def fixture(self):
  return {'run':'/tmp/revoice-test','brief_id':'B','quantity':2,'whole_tts':2,'new_videos':0,'new_ai':0,'revision':'r1','speech_rate':1.25,'authorization':{'by':'用户','instruction':'01这一批重新产'},'items':[{'key':'B-V%02d'%i,'cut_id':str(i),'expected_render_job':'j'+str(i),'expected_output_object_key':'o'+str(i),'texts':['给头发挑份礼物。' if i==1 else '给发丝一份惊喜。'],'caption_chunks':[['给头发挑份礼物'] if i==1 else ['给发丝一份惊喜']],'voice':{'speed_ratio':1.25}} for i in [1,2]]}
 def test_v2_omits_unsupported_top_only(self):
  d={'clips':[{'component':'SubtitleV2Clip','props':{'top':78,'text':'完整短句','style':{'position':'bottom'}}},{'component':'SubtitleClip','props':{'top':78}}]}
  fixed=m.native_draft(d)
  self.assertNotIn('top',fixed['clips'][0]['props']);self.assertEqual(fixed['clips'][0]['props']['style'],{'position':'bottom'});self.assertEqual(fixed['clips'][1]['props']['top'],78);self.assertEqual(d['clips'][0]['props']['top'],78)
 def test_pause_marks_preserved(self):self.assertEqual(m.punctuated_text(['先敲开冰壳。','原来是洗发水！']),'先敲开冰壳。原来是洗发水！')
 def test_run_on_rejected(self):
  with self.assertRaisesRegex(RuntimeError,'pause mark'):m.punctuated_text(['敲开才知道','原来是洗发水。'])
 def test_exact_valid_scope(self):self.assertEqual(m.validate_plan(self.fixture(),'/tmp/revoice-test'),['B-V01','B-V02'])
 def test_mixed_speed_rejected(self):
  p=self.fixture();p['items'][1]['voice']['speed_ratio']=1.5
  with self.assertRaisesRegex(RuntimeError,'speed'):m.validate_plan(p,'/tmp/revoice-test')
 def test_scope_cannot_expand(self):
  p=self.fixture();p['items'][1]['key']='B-V03'
  with self.assertRaisesRegex(RuntimeError,'scope'):m.validate_plan(p,'/tmp/revoice-test')
 def test_no_extra_generation(self):
  p=self.fixture();p['new_videos']=1
  with self.assertRaisesRegex(RuntimeError,'existing cut'):m.validate_plan(p,'/tmp/revoice-test')
 def test_display_punctuation_rejected(self):
  p=self.fixture();p['items'][0]['caption_chunks']=[['给头发挑份礼物。']]
  with self.assertRaisesRegex(RuntimeError,'semantic caption'):m.validate_plan(p,'/tmp/revoice-test')
 def test_detached_word_rejected(self):
  p=self.fixture();p['items'][0]['caption_chunks']=[['给头','发挑份礼物']]
  with self.assertRaisesRegex(RuntimeError,'semantic caption'):m.validate_plan(p,'/tmp/revoice-test')
 def test_duplicates_rejected(self):
  p=self.fixture();p['items'][1]['texts']=p['items'][0]['texts'];p['items'][1]['caption_chunks']=p['items'][0]['caption_chunks']
  with self.assertRaisesRegex(RuntimeError,'Duplicate'):m.validate_plan(p,'/tmp/revoice-test')
if __name__=='__main__':unittest.main()
