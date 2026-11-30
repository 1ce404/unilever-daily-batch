import hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from common import copy_hash
from production_diversity import effective_quantity,plan_issues
from task_demo import original_opening,spoken_segments

class DemoScopeTests(unittest.TestCase):
    def brief(self):
        b={'brief_id':'B','quantity':10,'status':'draft','demo_first':True,'segments':[{'id':'1','role':'hook','text':'这也算礼物？拆开才惊喜。','visual_tags':['AI-demo']},{'id':'2','role':'product','text':'力士精油香氛洗发水。','visual_tags':['产品外观']}]}
        b['demo_production_authorization']={'mode':'demo_only_before_review','by':'用户','instruction':'先做demo','quantity':1,'copy_hash':copy_hash(b),'ai_tags':['AI-demo'],'review_pending':True}
        return b
    def test_scope_returns_to_full_quantity_after_copy_changes(self):
        b=self.brief();self.assertEqual(effective_quantity(b),1)
        b['segments'][1]['text']='改变文案';self.assertEqual(effective_quantity(b),10)
    def test_original_dialogue_bound_to_current_demo_and_exact_evidence(self):
        b=self.brief()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'proof.json';p.write_text('observed actual source')
            cfg={'preview_ai_hook_ids':{'B':['source']},'demo_original_openings':{'B-V01':{'segment_id':'source','durationInFrames':180,'evidence_path':str(p),'evidence_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'cues':[{'text':'这也算礼物？','from':14,'durationInFrames':35},{'text':'拆开才惊喜。','from':150,'durationInFrames':30}]}}}
            self.assertEqual(spoken_segments(cfg,b,'B-V01'),b['segments'][1:]);self.assertEqual(original_opening(cfg,b,'B-V01',30)['segment_id'],'source')
            p.write_text('changed')
            with self.assertRaises(RuntimeError):original_opening(cfg,b,'B-V01',30)
    def test_original_intro_cannot_extend_beyond_observed_video(self):
        b=self.brief()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'proof';p.write_text('observed')
            cfg={'preview_ai_hook_ids':{'B':['source']},'demo_original_openings':{'B-V01':{'segment_id':'source','durationInFrames':181,'evidence_path':str(p),'evidence_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'cues':[]}}}
            with self.assertRaises(RuntimeError):original_opening(cfg,b,'B-V01',30)
if __name__=='__main__':unittest.main()
