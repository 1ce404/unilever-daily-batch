import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import flower_titles as f

FOLDER='6b09070795c8953001f9b6d6'


def template(i):return dict(id=str(i),name='style'+str(i),folderId=FOLDER,code='native-code-'+str(i),params={'text':'demo'})
def slots(ids,n=3):return [dict(compatible_template_ids=ids,visual_review_note='已检查本句画面及模板预览') for _ in range(n)]


class FlowerTitleTests(unittest.TestCase):
    def setUp(self):self.catalog=[template(i) for i in range(8)]

    def test_single_video_unique_and_compatible_not_just_random(self):
        plan=slots(['0','1','2','3']);plan[0]['compatible_template_ids']=['0'];plan[1]['compatible_template_ids']=['0','1'];plan[2]['compatible_template_ids']=['2','3']
        chosen=f.select_video(self.catalog,plan,'1129-B01-V01')
        self.assertEqual(len({r['id'] for r in chosen}),3)
        for s,r in zip(plan,chosen):self.assertIn(r['id'],s['compatible_template_ids'])
        self.assertEqual(chosen,f.select_video(self.catalog,plan,'1129-B01-V01'))

    def test_ten_videos_change_whole_sets_and_retry_preserves_assignment(self):
        used=[]
        for i in range(1,11):
            chosen=f.select_video(self.catalog,slots([r['id'] for r in self.catalog]),f'1129-B01-V{i:02d}',used)
            used.append([r['id'] for r in chosen])
            self.assertEqual(chosen,f.select_video(self.catalog,slots([r['id'] for r in self.catalog]),f'1129-B01-V{i:02d}',previous=chosen))
        self.assertEqual(len({frozenset(s) for s in used}),10)

    def test_renamed_same_code_is_not_a_new_style(self):
        rows=[template(0),dict(template(1),code=template(0)['code']),template(2)]
        with self.assertRaises(RuntimeError):f.select_video(rows,slots(['0','1','2']),'1129-B01-V01')
        with self.assertRaises(RuntimeError):f.select_video(self.catalog,slots(['0','1','2']),'1129-B01-V02',used_sets=[['0','1','2']])

    def test_no_automatic_scope_expansion_or_unreviewed_fitting(self):
        with self.assertRaises(RuntimeError):f.select_video([dict(template(0),folderId='cover')],slots(['0'],1),'1129-B01-V01')
        with self.assertRaises(RuntimeError):f.select_video(self.catalog,[{'compatible_template_ids':['0']}],'1129-B01-V01')
        with self.assertRaises(RuntimeError):f.select_video(self.catalog,slots(['0','1','2']),'1129-B01-V01',previous=[template(0),template(1),dict(template(2),code='old')])

    def script(self):return {'segments':[{'id':str(i),'effect':{'template_id':str(i),'params':{'text':'已审文案'}}} for i in range(3)]}
    def request(self,method,path,**kw):
        if '?' in path:return {'items':self.catalog}
        return next(r for r in self.catalog if r['id']==path.rsplit('/',1)[-1])

    def draft(self):return {'clips':[{'id':'fx'+str(i),'trackId':'effect','component':'RemotionClip','from':i*90,'durationInFrames':60,'props':{'code':template(i)['code'],'params':{'text':'已审文案'},'x':0,'y':0,'scale':1}} for i in range(3)]}

    def test_actual_source_count_and_size_readback_signature(self):
        info=f.script_report(self.script(),{},self.request);self.assertFalse(info['errors'])
        d=self.draft();report=f.draft_report(d,info,{});self.assertFalse(report['errors']);self.assertEqual(len(report['entries']),3)
        changed=copy.deepcopy(d);changed['clips'][0]['props']['scale']=.8
        self.assertNotEqual(report['actual_signature'],f.effect_signature(changed))
        duplicate=copy.deepcopy(d);duplicate['clips'][1]['props']['code']=template(0)['code']
        self.assertIn('实际同片花字样式重复',f.draft_report(duplicate,info,{})['errors'])

    def test_specific_approved_count_exception_does_not_waive_uniqueness(self):
        script=self.script();script['segments']=script['segments'][:2]
        self.assertTrue(f.script_report(script,{},self.request)['errors'])
        self.assertFalse(f.script_report(script,{'flower_count_exception':'用户已审指定2处'},self.request)['errors'])
        script['segments'][1]['effect']['template_id']='0'
        self.assertTrue(f.script_report(script,{'flower_count_exception':'用户已审指定2处'},self.request)['errors'])

    def test_inspected_adapter_requires_actual_source_and_applied_hash(self):
        info=f.script_report(self.script(),{},self.request);d=self.draft();d['clips'][0]['props']['code']='inspected-adapted-native'
        self.assertTrue(f.draft_report(d,info,{})['errors'])
        mapping={'fx0':dict(template_id='0',source_code_sha256=f.digest(template(0)['code']),applied_code_sha256=f.digest('inspected-adapted-native'),visual_review_note='实际检查布局适配')}
        self.assertFalse(f.draft_report(d,info,{'flower_template_instances':mapping})['errors'])

    def test_batch_not_all_identical_and_no_retroactive_old_delivery_check(self):
        report=f.draft_report(self.draft(),f.script_report(self.script(),{},self.request),{})
        videos=[(str(i),{'flower_title_report':copy.deepcopy(report)}) for i in range(10)]
        self.assertTrue(f.batch_issues({},videos,{}))
        videos[-1][1]['flower_title_report']['entries'][0].update(template_id='4',source_code_sha256=f.digest(template(4)['code']))
        self.assertFalse(f.batch_issues({},videos,{}));self.assertFalse(f.batch_issues({},[('old',{})],{}))


if __name__=='__main__':unittest.main()
