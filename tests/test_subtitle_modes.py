import collections
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import subtitle_modes as m
import subtitle_highlight as h
import quality_contract as q

PID='6afacd9c444be1e093bbb548'


class SubtitleModesTests(unittest.TestCase):
    def setUp(self):
        self.p=m.policy_for_product(PID)

    def draft(self):
        clips=[{'id':'main-1','trackId':'main','component':'VideoClip','from':0,'durationInFrames':360,'props':{'src':'keep.mp4'}},
               {'id':'audio-1','trackId':'audio','component':'AudioClip','from':0,'durationInFrames':360,'props':{'src':'keep.wav','volume':.08}}]
        for group in range(1,7):
            for cue in range(2):
                clips.append({'id':f's{group}-{cue}','trackId':'overlay','component':'SubtitleV2Clip','from':(group-1)*60+cue*30,'durationInFrames':30,
                              'props':{'text':'含有【成分】' if group==3 else '保留原文','style':{},'highlight_style':{'fill':'#bad'},'font_size':36,'y':230,'font_family':'keep'}})
        return {'composition':{'durationInFrames':360,'fps':30},'clips':clips}

    def test_only47_other_products_and_current_ids(self):
        self.assertEqual(len(self.p['product_ids']),47)
        self.assertIsNone(m.policy_for_product('6afaa2711e11d1a9bd53333d'))
        self.assertIsNone(m.policy_for_product('6afacd9f444be1e093bbb54c'))
        self.assertNotIn('白字_黑阴影',[s['name'] for rows in self.p['categories'].values() for s in rows])
        self.assertIsNone(self.p['mode_ratio'])

    def test_70_20_10_is_video_count_only_and_small_batches_no_inflation(self):
        self.assertEqual(m.category_counts(100,self.p['uniform_weights']),dict(black=70,blue=20,color=10))
        self.assertEqual(dict(collections.Counter(m.category_schedule(10,self.p['uniform_weights']))),dict(black=7,blue=2,color=1))
        for n in range(1,10):self.assertEqual(sum(m.category_counts(n,self.p['uniform_weights']).values()),n)

    def test_uniform10_outputs_have_exact_7_2_1_and_stable_retries(self):
        categories=[]
        for i in range(1,11):
            b={'quantity':10,'subtitle_mode':'uniform'};key=f'1129-D01-V{i:02d}'
            draft,a=m.apply_draft(self.draft(),self.p,b,key);facts=m.inspect(draft,self.p)
            categories.append(facts['uniform_category'])
            self.assertEqual(facts['uniform_category'],a['category'])
            self.assertFalse(m.draft_issues(draft,self.p,'uniform'))
            self.assertEqual(m.apply_draft(self.draft(),self.p,b,key)[1],a)
        self.assertEqual(dict(collections.Counter(categories)),dict(black=7,blue=2,color=1))

    def test_mixed_groups_keep_whole_semantics_and_protect_other_tracks(self):
        before=self.draft();saved=copy.deepcopy(before)
        after,a=m.apply_draft(before,self.p,{'subtitle_mode':'mixed'},'1129-D01-V01')
        after=h.apply_draft(after,h.policy_for_product(PID));facts=m.inspect(after,self.p)
        self.assertGreater(facts['category_frames']['black'],180)
        self.assertGreater(facts['category_frames']['blue'],0);self.assertGreater(facts['category_frames']['color'],0)
        for g in a['groups']:
            rows=[x for x in after['clips'] if x['id'] in g['clip_ids']]
            self.assertTrue(all(x['props']['style']==rows[0]['props']['style'] for x in rows))
        self.assertEqual(after['clips'][:2],before['clips'][:2]);self.assertEqual(before,saved)
        for c in after['clips'][2:]:self.assertEqual((c['props']['font_size'],c['props']['y'],c['props']['font_family']),(36,230,'keep'))

    def test_color_and_blue_do_not_gain_yellow(self):
        after,_=m.apply_draft(self.draft(),self.p,{'subtitle_mode':'mixed'},'1129-D01-V01')
        after=h.apply_draft(after,h.policy_for_product(PID))
        for c in after['clips'][2:]:
            isblack=any(c['props']['style']==s['style'] for s in self.p['categories']['black'])
            if not isblack:self.assertIsNone(c['props']['highlight_style']);self.assertNotIn('【',c['props']['text'])

    def test_deleted_resource_is_pruned_never_recreated(self):
        library=[s for rows in self.p['categories'].values() for s in rows]
        removed=self.p['categories']['color'][0]['id'];library=[s for s in library if s['id']!=removed]
        current=m.policy_for_product(PID,library)
        self.assertNotIn(removed,[s['id'] for s in current['categories']['color']])
        with self.assertRaises(RuntimeError):m.policy_for_product(PID,self.p['categories']['black']+self.p['categories']['blue'])
        calls=[]
        def request(method,path,**kw):calls.append((method,path));return {'items':library}
        self.assertEqual(m.live_policy_for_product(PID,request),current)
        self.assertTrue(all(method=='GET' for method,_ in calls))

    def test_unknown_sentence_boundaries_need_explicit_groups(self):
        d=self.draft()
        for c in d['clips'][2:]:c['id']='caption-'+c['id']
        with self.assertRaises(RuntimeError):m.apply_draft(d,self.p,{},'1129-D01-V01')
        groups=[{'id':str(g),'clip_ids':[f'caption-s{g}-{i}' for i in range(2)]} for g in range(1,7)]
        after,_=m.apply_draft(d,self.p,{'subtitle_groups':groups},'1129-D01-V01')
        self.assertFalse(m.draft_issues(after,self.p,'mixed'))

    def test_old_uniform_gate_is_overridden_only_for_approved_mixed_route(self):
        d,_=m.apply_draft(self.draft(),self.p,{},'1129-D01-V01')
        rules=dict(min_upper_titles=0,subtitle_uniform_within_video=True,subtitle_max_units=100,subtitle_max_font_size=36,subtitle_safe_top_percent=0)
        with patch.object(q,'contract',return_value=rules):
            self.assertNotIn('一条片内原生主字幕样式不统一',q.cut_issues(d,{},product_id=PID,subtitle_mode='mixed'))
            self.assertIn('一条片内原生主字幕样式不统一',q.cut_issues(d,{},product_id=PID,subtitle_mode='uniform'))
            self.assertIn('一条片内原生主字幕样式不统一',q.cut_issues(d,{},product_id='unrelated'))

    def test_ratio_gate_uses_actual_captions_even_without_brand_contract(self):
        b={'product_key':'test','quantity':10,'subtitle_mode':'uniform'};cfg={'products':{'test':{'clipo_product_id':PID}}};videos=[]
        for i in range(1,11):
            d,_=m.apply_draft(self.draft(),self.p,b,f'1129-D01-V{i:02d}')
            videos.append((str(i),{'quality_facts':{'subtitle_modes':m.inspect(d,self.p)}}))
        with patch('font_rotation.enabled',return_value=False):
            self.assertFalse(q.batch_issues(b,videos,cfg))
            for _,v in videos:v['quality_facts']['subtitle_modes']['uniform_category']='black'
            self.assertTrue(q.batch_issues(b,videos,cfg))

    def test_normal_render_preparation_applies_route_then_reads_back_style(self):
        import clipo_batch as cb
        library=[s for rows in self.p['categories'].values() for s in rows]
        before=self.draft();video={};brief={'brief_id':'1129-D01','product_key':'test','quantity':10,'subtitle_mode':'mixed'}
        cfg={'products':{'test':{'clipo_product_id':PID}}}
        font={'id':'font','name':'TestFamily','url':'https://test/fonts.ttf','native_family':'TestFamily','file_sha256':'abc'}
        report={'shortfall':4,'fonts_checked':[dict(font,missing_chars=[])]}
        with patch.object(cb,'CFG',cfg),patch.object(cb,'with_bgm_volume',side_effect=lambda d,k:copy.deepcopy(d)),patch.object(cb,'bad_footage',return_value=[]),patch.object(cb,'api',return_value={'items':library}),patch('font_rotation.live_candidates',return_value=([font],report)),patch('production_diversity.enabled',return_value=False),patch('bgm_policy.rule_for',return_value=None),patch('caption_segmentation.enabled',return_value=False),patch('flower_titles.enabled',return_value=False),patch('sound_events.enabled',return_value=False),patch('cyber_scope.is_cyber',return_value=False):
            after,spans=cb.prepare_draft(None,brief,video,'1129-D01-V01',{'id':'cut','draft':before})
        self.assertEqual(video['subtitle_modes_assignment']['mode'],'mixed')
        self.assertFalse(m.draft_issues(after,self.p,'mixed'))
        cb.check_readback(after,copy.deepcopy(after),spans)
        changed=copy.deepcopy(after);changed['clips'][2]['props']['style']={'fill':'#bad'}
        with self.assertRaises(RuntimeError):cb.check_readback(after,changed,spans)


if __name__=='__main__':unittest.main()
