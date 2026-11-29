import collections
import copy
import hashlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import font_rotation as f
import quality_contract as q

PID='6afacd9c444be1e093bbb548'


def font(i):
    return dict(id=str(i),name='Font'+str(i),url=f'https://test/font{i}.ttf?signature=fresh',native_family='Family'+str(i),
                family_identity='family'+str(i),file_sha256='sha'+str(i),missing_chars=[])


class FontRotationTests(unittest.TestCase):
    def draft(self):
        return {'clips':[{'id':'s1-0','trackId':'overlay','component':'SubtitleV2Clip','from':0,'durationInFrames':30,
                          'props':{'text':'含有【天然海盐】','font_family':'old-a','font_url':'https://test/a.ttf','font_size':36,'y':230,'style':{'fill':'white'}}},
                         {'id':'s2-0','trackId':'overlay','component':'SubtitleV2Clip','from':30,'durationInFrames':30,
                          'props':{'text':'第二句','font_family':'old-b','font_url':'https://test/b.ttf','font_size':36,'y':230,'style':{'fill':'blue'}}},
                         {'id':'watermark','trackId':'watermark','component':'SubtitleV2Clip','props':{'text':'内容由AI生成','font_family':'keep'}},
                         {'id':'audio','trackId':'audio','component':'AudioClip','props':{'src':'keep.wav'}}]}

    def test_all51_products_including_fixed_style_lines(self):
        self.assertTrue(f.enabled(PID));self.assertTrue(f.enabled('6afaa2711e11d1a9bd53333d'))
        self.assertTrue(f.enabled('6afacd9f444be1e093bbb54c'));self.assertFalse(f.enabled('unrelated'))

    def test_rotation_balanced_repeatable_and_retry_uses_existing_font(self):
        fonts=[font(i) for i in range(5)]
        chosen=[f.choose(fonts,{},f'1129-D01-V{i:02d}') for i in range(1,21)]
        self.assertEqual(sorted(collections.Counter(x['id'] for x in chosen).values()),[4]*5)
        previous={'resource_id':chosen[0]['id']}
        self.assertEqual(f.choose(list(reversed(fonts)),{},'1129-D01-V01',previous),chosen[0])
        with self.assertRaises(RuntimeError):f.choose(fonts,{},'1129-D01-V01',{'resource_id':'deleted'})

    def test_one_font_across_palette_changes_preserves_all_other_properties(self):
        before=self.draft();expected=copy.deepcopy(before);selected=font(1)
        after=f.apply_draft(before,selected)
        for c in expected['clips'][:2]:c['props'].update(font_family=selected['name'],font_url=selected['url'])
        self.assertEqual(after,expected);self.assertNotEqual(after,before);self.assertFalse(f.draft_issues(after,selected))
        self.assertTrue(f.draft_issues(before))

    def test_live_candidates_filter_glyph_missing_duplicates_and_deleted_ids(self):
        rows=[font(1),dict(font(2),family_identity='family1'),dict(font(3),missing_chars=['缺']),font(4)]
        byid={x['id']:x for x in rows};calls=[]
        def request(method,path,**kw):calls.append((method,path));return {'items':rows}
        with patch.object(f,'metadata',side_effect=lambda row,*args:byid[row['id']]):
            candidates,report=f.live_candidates(request,None,'中文',['deleted','4','1'])
        self.assertEqual([c['id'] for c in candidates],['4','1'])
        self.assertEqual(report['shortfall'],3);self.assertEqual(len(report['candidate_identities']),2)
        self.assertTrue(all(method=='GET' for method,_ in calls))

    def test_actual_glyph_mask_and_unreadable_family_fallback(self):
        class Mask(bytes):size=(1,1)
        class Face:
            def getname(self):return (None,'Bold')
            def getmask(self,c):return Mask(b'?' if c in ('\U0010ffff','缺') else b'x')
        pillow=types.SimpleNamespace(ImageFont=types.SimpleNamespace(truetype=lambda *a,**k:Face()))
        with tempfile.TemporaryDirectory() as tmp,patch.dict(sys.modules,{'PIL':pillow}):
            def fetch(url,path):path.write_bytes(b'actual-font-bytes')
            result=f.metadata({'id':'id','name':'APIName','url':'https://test/font.ttf'},'汉【缺】',fetch,Path(tmp))
        self.assertEqual(result['missing_chars'],['缺']);self.assertFalse(result['native_family_decoded'])
        self.assertEqual(result['native_family'],'APIName')
        self.assertEqual(result['family_identity'],'file:'+hashlib.sha256(b'actual-font-bytes').hexdigest())

    def test_font_file_readback_ignores_only_signature_query(self):
        before=f.apply_draft(self.draft(),font(1));renewed=copy.deepcopy(before)
        for c in renewed['clips'][:2]:c['props']['font_url']='https://test/font1.ttf?signature=renewed'
        self.assertEqual(f.signature(before),f.signature(renewed))
        renewed['clips'][0]['props']['font_url']='https://test/other.ttf'
        self.assertNotEqual(f.signature(before),f.signature(renewed))

    def test_batch_gate_uses_actual_font_records_and_rejects_fake_variety(self):
        fonts=[font(i) for i in range(5)];report=dict(shortfall=0,fonts_checked=fonts,candidate_families=[x['native_family'] for x in fonts],candidate_identities=[x['family_identity'] for x in fonts])
        b={'product_key':'p','quantity':10};cfg={'products':{'p':{'clipo_product_id':PID}}};videos=[]
        for i in range(1,11):
            chosen=f.choose(fonts,b,f'1129-D01-V{i:02d}');draft=f.apply_draft(self.draft(),chosen)
            videos.append((str(i),{'font_rotation_assignment':f.assignment(chosen,report),'quality_facts':{'font_rotation':f.inspect(draft)}}))
        self.assertFalse(f.batch_issues(b,videos,cfg))
        one=fonts[0]
        for _,v in videos:v.update(font_rotation_assignment=f.assignment(one,report),quality_facts={'font_rotation':f.inspect(f.apply_draft(self.draft(),one))})
        self.assertTrue(f.batch_issues(b,videos,cfg))
        videos[0][1]['quality_facts']['font_rotation']['font_families']=['NotActual']
        self.assertIn('实际字幕文件不符',f.batch_issues(b,videos,cfg)[0])

    def test_explicit_single_video_font_exception_requires_note(self):
        with self.assertRaises(RuntimeError):f.choose([font(1)],{'main_font_id':'1'},'1129-D01-V01')
        self.assertEqual(f.choose([font(1)],{'main_font_id':'1','main_font_note':'用户指定本条字体'},'1129-D01-V01')['id'],'1')
        with self.assertRaises(RuntimeError):f.choose([font(1)],{'main_font_id':'1','main_font_note':'用户指定本条字体','quantity':10},'1129-D01-V01')

    def test_script_pool_updates_only_font_ids_and_rejects_foreign_segment_font(self):
        script={'config':{'subtitle_style':{'style_ids':['blue'],'font_size':36,'font_ids':['old']}},'segments':[{'content':'原文','subtitle_style':{'font_ids':['old'],'y':230}}]}
        after=f.apply_script(script,[font(1),font(2)])
        self.assertEqual(after['config']['subtitle_style']['style_ids'],['blue']);self.assertEqual(after['segments'][0]['content'],'原文')
        self.assertFalse(f.script_issues(after,[font(1),font(2)]))
        after['segments'][0]['subtitle_style']['font_ids']=['deleted']
        self.assertTrue(f.script_issues(after,[font(1),font(2)]))


if __name__=='__main__':unittest.main()
