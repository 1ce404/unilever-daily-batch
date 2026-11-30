import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from task_demo import apply_reviewed_title_palette
from sound_events import signature
class DemoPaletteTests(unittest.TestCase):
 def fixture(self):
  d={'composition':{'fps':30,'durationInFrames':180},'tracks':[],'clips':[{'id':str(i)+'-x0','trackId':'effect','component':'RemotionClip','from':i*20,'durationInFrames':15,'props':{'params':{'text':'完整花字'}}} for i in [3,4,6]]+[{'id':'voice','trackId':'voiceover','props':{'src':'voice','playbackRate':1}}]};pool=[{'id':str(i),'url':'https://x/'+str(i),'duration':1} for i in range(3)];p={'sound_ids':['0','1','2'],'review_note':'Existing task palette'};return d,pool,p
 def test_every_title_has_quiet_short_exact_sound(self):
  d,pool,p=self.fixture();a,r=apply_reviewed_title_palette(d,pool,p,'1201-L01-V01');sounds=[x for x in a['clips'] if x['trackId']=='sound_effects'];self.assertEqual([x['from'] for x in sounds],[60,80,120]);self.assertTrue(all(x['props']['volume']==.1 and x['durationInFrames']==16 for x in sounds));self.assertEqual(a['clips'][:4],d['clips'])
 def test_native_null_and_float_normalization_is_stable(self):
  d,pool,p=self.fixture();a,_=apply_reviewed_title_palette(d,pool,p,'1201-L01-V01');b=copy.deepcopy(a)
  for c in b['clips']:
   if c['trackId']=='sound_effects':c.setdefault('motion',None);c.setdefault('transitionIn',None);c.setdefault('transitionOut',None);c['props']['playbackRate']=1.0
  self.assertEqual(signature(a),signature(b))
 def test_missing_reviewed_resource_fails(self):
  d,pool,p=self.fixture()
  with self.assertRaises(RuntimeError):apply_reviewed_title_palette(d,pool[:2],p,'1201-L01-V01')
if __name__=='__main__':unittest.main()
