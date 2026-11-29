import copy,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import production_diversity as d

def clip(identity,n,at=None,start=0):
    return dict(id=str(n),trackId='main',component='VideoClip',**{'from':n*30 if at is None else at},durationInFrames=30,props=dict(src='https://cdn/'+identity+'.mp4?signature=1',startFrom=start,playbackRate=1))

class DiversityTests(unittest.TestCase):
    def records(self):
        opening=[0,1,2,3,0,1,2,3,0,1];body=[0,1,2,3,2,3,0,1,1,0];ending=[0,1,2,3,1,2,3,0,2,3]
        return [dict(opening_group='o'+str(o),ending_group='e'+str(e),body_signature='b'+str(b),whole_signature=d.digest([o,b,e]),packaging_signature='p'+str(i%4)) for i,(o,b,e) in enumerate(zip(opening,body,ending))]
    def reviewed(self,root):
        evidence=root/'actually-previewed.txt';evidence.write_text('test preview fixture; tests do not claim real visual review')
        groups={};videos={};drafts={}
        for i,row in enumerate(self.records(),1):
            values=[row['opening_group'],row['body_signature'],row['ending_group']];key='B01-V%02d'%i
            videos[key]=dict(visual_groups=values,packaging_signature=row['packaging_signature']);drafts[key]={'clips':[clip(v,n) for n,v in enumerate(values)]}
            groups.update({'/'+v+'.mp4':v for v in values})
        review=dict(reviewer='test',visual_review_note='fixture only',evidence=[dict(path=str(evidence),sha256=hashlib.sha256(evidence.read_bytes()).hexdigest())],source_groups=groups,videos=videos)
        path=root/'review.json';path.write_text(json.dumps(review));b=dict(brief_id='B01',product_key='p',quantity=10,diversity_review=dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        return b,review,path,drafts
    def test_repeated_file_different_signatures_or_clip_ids_is_rejected(self):
        a=clip('same',0);b=clip('same',1);b['props']['src']='https://othercdn/same.mp4?signature=2';out=d.draft_issues({'clips':[a,b]});self.assertTrue(any('反复' in x for x in out))
    def test_continuous_source_split_is_one_shot_but_replay_is_not(self):
        a=clip('same',0);b=clip('same',1,start=30)
        self.assertEqual(len(d.runs({'clips':[a,b]})),1);self.assertFalse(d.draft_issues({'clips':[a,b]}))
        b['props']['startFrom']=0;self.assertTrue(d.draft_issues({'clips':[a,b]}))
    def test_source_loop_is_rejected(self):
        c=clip('once',0);c['props']['loop']=True;self.assertTrue(any('循环' in x for x in d.draft_issues({'clips':[c]})))
    def test_four_balanced_variants_with_unique_whole_combinations_pass(self):self.assertFalse(d.distribution_issues(self.records(),10))
    def test_four_variants_do_not_allow_seven_identical_openings(self):
        rows=self.records()
        for i,r in enumerate(rows):r['opening_group']='same' if i<7 else str(i)
        self.assertTrue(any('开头过度集中' in x for x in d.distribution_issues(rows,10)))
    def test_ending_body_and_packaging_are_independently_checked(self):
        for field,label in [('ending_group','结尾'),('body_signature','正文'),('packaging_signature','包装')]:
            rows=self.records()
            for i,r in enumerate(rows):r[field]=str(i%2)
            self.assertTrue(any(label in x for x in d.distribution_issues(rows,10)))
    def test_changing_packaging_cannot_rescue_identical_whole_footage(self):
        rows=self.records();rows[1]['whole_signature']=rows[0]['whole_signature'];self.assertTrue(any('照搬' in x for x in d.distribution_issues(rows,10)))
    def test_partial_batch_concentration_is_checked_before_render(self):
        rows=self.records()[:4]
        for r in rows:r['ending_group']='same'
        self.assertTrue(any('结尾过度集中' in x for x in d.distribution_issues(rows,10)))
    def test_small_batch_uses_available_count_without_extra_generation(self):
        self.assertEqual(d.required(1),1);self.assertEqual(d.required(3),3);self.assertEqual(d.concentration_limit(10),3)
    def test_real_source_review_and_plan_bindings_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,review,path,drafts=self.reviewed(Path(tmp))
            with patch.object(d,'enabled',return_value=True):self.assertFalse(d.plan_issues(b,'pid'))
            report=d.actual_report(drafts['B01-V01'],b,'B01-V01');self.assertFalse(report['errors'])
            drafts['B01-V01']['clips'][1]['props']['src']='https://cdn/unreviewed.mp4'
            self.assertTrue(any('缺视觉分组' in x for x in d.actual_report(drafts['B01-V01'],b,'B01-V01')['errors']))
            path.write_text(path.read_text()+' ')
            with self.assertRaises(RuntimeError):d.actual_report(drafts['B01-V02'],b,'B01-V02')
    def test_near_duplicates_under_different_paths_are_same_visual_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            b,review,path,drafts=self.reviewed(Path(tmp));review['source_groups']['/b0.mp4']='o0';path.write_text(json.dumps(review));b['diversity_review']['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertTrue(any('近似' in x for x in d.actual_report(drafts['B01-V01'],b,'B01-V01')['errors']))
    def test_shortage_stops_before_ai_or_video_requests(self):
        import clipo_batch as cb
        with patch.object(d,'enabled',return_value=True),patch.object(cb,'api') as api:
            with self.assertRaisesRegex(RuntimeError,'先保存'):cb.build_script('pid',{'quantity':10},'title')
            api.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            b,review,path,_=self.reviewed(Path(tmp));review['material_shortage']='结尾只有2种，缺2种适配画面';path.write_text(json.dumps(review));b['diversity_review']['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            with patch.object(d,'enabled',return_value=True):self.assertTrue(any('确认是否AI' in x for x in d.plan_issues(b,'pid')))
    def test_text_timing_and_ids_do_not_fake_packaging_change(self):
        a={'clips':[dict(id='s1',trackId='overlay',component='SubtitleClip',**{'from':0},props={'text':'原文字','font_family':'Same','text_color':'white'})]};b=copy.deepcopy(a);b['clips'][0].update(id='new',**{'from':30});b['clips'][0]['props']['text']='改文案'
        self.assertEqual(d.packaging_signature(a),d.packaging_signature(b));b['clips'][0]['props']['font_family']='Different';self.assertNotEqual(d.packaging_signature(a),d.packaging_signature(b))
    def test_old_deliveries_are_not_reclassified_but_new_plans_need_records(self):
        with patch.object(d,'enabled',return_value=True):
            self.assertFalse(d.batch_issues({'product_key':'p','quantity':10},[('v',{})],{'products':{'p':{}}}))
            self.assertTrue(d.batch_issues({'product_key':'p','quantity':10,'diversity_review':{'path':'new'}},[('v',{})],{'products':{'p':{}}}))
    def test_user_specific_same_opening_is_allowed_without_waiving_other_parts(self):
        records=self.records()
        for i,r in enumerate(records):r['opening_group']='approved';r['whole_signature']='whole-'+str(i)
        b=dict(brief_id='B01',quantity=10,opening_reuse_authorization=dict(by='用户',user_note='今天这组用同一个已确认开头',brief_id='B01',visual_group='approved'))
        rule=d.opening_reuse(b);self.assertFalse(d.distribution_issues(records,10,rule))
        for r in records:r['ending_group']='same'
        errors=d.distribution_issues(records,10,rule);self.assertTrue(any('结尾' in e for e in errors));self.assertFalse(any('开头' in e for e in errors))
    def test_opening_exception_cannot_apply_to_other_brief_or_source_or_extra_count(self):
        b=dict(brief_id='B02',quantity=10,opening_reuse_authorization=dict(by='用户',user_note='B01用同一开头',brief_id='B01',visual_group='approved'))
        with self.assertRaises(RuntimeError):d.opening_reuse(b)
        rows=self.records()
        for r in rows:r['opening_group']='not-approved'
        self.assertTrue(any('开头' in x for x in d.distribution_issues(rows,10,dict(visual_group='approved',max_uses=10))))
        b['opening_reuse_authorization'].update(brief_id='B02',max_uses=11)
        with self.assertRaises(RuntimeError):d.opening_reuse(b)

if __name__=='__main__':unittest.main()
