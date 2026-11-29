import copy,json,sys,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import bgm_policy as b
from sku_bgm_sync import revise

class BgmTests(unittest.TestCase):
    def rule(self,cats=None,preferred=None):return dict(allowed_categories=cats or b.DEFAULT,preferred_categories=preferred or [],line='test')
    def api(self,method,path,**kw):
        self.assertEqual(method,'GET')
        if path=='/resource/bgm/catalog':return [{'catalog':x,'count':2} for x in ['清扬专用',*b.DEFAULT,*b.HC]]
        params=parse_qs(urlparse(path).query);cats=params.get('catalog') or ['7月'];cat=cats[0]
        return {'items':[dict(id=cat,name='音乐'+cat,url='https://cdn/audio/'+cat+'.mp3?new=1',categories=[cat])],'total':1}
    def draft(self,cat='7月'):
        return {'clips':[dict(id='bgm',component='AudioClip',trackId='audio',**{'from':0},durationInFrames=300,props=dict(src='https://cdn/audio/'+cat+'.mp3?old=1',volume=.08,startFrom=0)),dict(id='voice',component='AudioClip',trackId='voiceover',props=dict(src='https://cdn/voice.wav'))]}
    def test_product_line_mapping_and_core_matches_cyber(self):
        refs=lambda g,k,p='other':dict(product_id=p,refs=[dict(group=g,key=k)])
        self.assertEqual(b.catalog_rule(refs('qingyang','2x','6ad5a00843d91170f3d22588'))['allowed_categories'],['清扬专用'])
        for key in ['huxi','huxi_teen','selenium','cyber_green']:self.assertEqual(b.catalog_rule(refs('qingyang',key))['allowed_categories'],b.QINGYANG)
        self.assertEqual(b.catalog_rule(refs('hc','cf_beads'))['allowed_categories'],b.HC)
        self.assertEqual(b.catalog_rule(refs('hc','cf_xiaoxiang_mumian'))['preferred_categories'],b.MKT)
        self.assertEqual(b.catalog_rule(refs('dove','mask_repair'))['allowed_categories'],b.DEFAULT)
    def test_hcmkt_uses_priority_until_explicit_fallback_reason(self):
        rule=self.rule(list(dict.fromkeys(b.MKT+b.DEFAULT)),b.MKT)
        self.assertEqual(b.categories(rule),b.MKT)
        self.assertEqual(b.categories(rule,{'bgm_fallback_reason':'本条画面需要明显快节奏，优先曲目均不适配'}),rule['allowed_categories'])
    def test_deleted_or_empty_category_does_not_expand_pool(self):
        with self.assertRaises(RuntimeError):b.live_categories(self.rule(['已删除']),self.api)
        with self.assertRaises(RuntimeError):b.live_categories(self.rule(['7月']),lambda *a,**k:[{'catalog':'7月','count':0}])
    def test_pin_clears_old_ids_preserves_volume(self):
        s={'config':{'bgm':{'mode':'ids','volume':.123,'props':{'ids':['old'],'categories':['旧分类']}}}}
        b.pin(s,self.rule(['清扬专用']),self.api)
        self.assertEqual(s['config']['bgm'],dict(mode='category',volume=.123,props=dict(ids=[],categories=['清扬专用'])))
        self.assertFalse(b.script_issues(s,self.rule(['清扬专用'])))
    def test_clear_old_brand_override_cannot_leak_back(self):
        import clipo_batch as cb
        cfg=dict(products={'p':{'clipo_product_id':'p'}},bgm_categories=['旧品牌覆盖'],bgm_volume=.09)
        s={'config':{'bgm':{'mode':'ids','props':{'ids':['old']}}}}
        with patch.object(cb,'CFG',cfg),patch.object(cb,'api',side_effect=self.api),patch.object(b,'rule_for',return_value=self.rule(['清扬专用'])):cb.pin_bgm(s,'p')
        self.assertEqual(s['config']['bgm']['props']['categories'],['清扬专用']);self.assertEqual(s['config']['bgm']['volume'],.09)
    def test_actual_membership_uses_current_files_not_title_or_signed_query(self):
        d=self.draft();before=copy.deepcopy(d);r=b.inspect(d,self.rule(),self.api)
        self.assertFalse(r['errors']);self.assertEqual(r['actual'][0]['resource_id'],'7月');self.assertEqual(d,before)
        self.assertTrue(b.inspect(self.draft('旧音乐'),self.rule(),self.api)['errors'])
    def test_wrong_category_response_is_rejected(self):
        def api(method,path,**kw):
            data=self.api(method,path,**kw)
            if path.startswith('/resource/bgm?'):data['items'][0]['categories']=['其他']
            return data
        with self.assertRaises(RuntimeError):b.live_pool(self.rule(),api)
    def test_current_added_songs_join_pool_and_duplicate_ids_are_deduped(self):
        def api(method,path,**kw):
            data=self.api(method,path,**kw)
            if path.startswith('/resource/bgm?'):data['items'][0]['id']='shared'
            return data
        pool,_=b.live_pool(self.rule(),api);self.assertEqual(len(pool),1)
    def test_missing_bgm_does_not_accept_sound_effect_or_voice_as_music(self):
        d=self.draft();d['clips'][0]['trackId']='sound_effects';self.assertTrue(b.inspect(d,self.rule(),self.api)['errors'])
    def test_explicit_future_song_exception_requires_user_note(self):
        with self.assertRaises(RuntimeError):b.pin({},self.rule(),self.api,{'bgm_override':{'ids':['7月']}})
        s={};brief={'bgm_override':{'ids':['7月'],'user_note':'用户明确本条使用该歌'}};b.pin(s,self.rule(),self.api,brief)
        self.assertEqual(s['config']['bgm']['mode'],'ids');self.assertFalse(b.script_issues(s,self.rule(),brief))
        with self.assertRaises(RuntimeError):b.pin({},self.rule(),self.api,{'bgm_override':{'ids':['deleted'],'user_note':'使用此歌'}})
    def test_bgm_readback_checks_source_and_start(self):
        import clipo_batch as cb
        d=self.draft();out=copy.deepcopy(d);out['clips'][0]['props']['startFrom']=30
        with self.assertRaisesRegex(RuntimeError,'BGM'):cb.check_readback(d,out,False)
    def test_prompt_replacement_keeps_volume_and_other_sections(self):
        before='### 背景音乐\n\n- 音量：0.08\n- 模式：按分类随机\n- 分类选择：只用旧分类\n\n## 字幕\n- 字号36\n\n### 主字幕完整断句\n- 名称不拆\n'
        after=revise(before,'video_script_create',self.rule(['清扬专用']))
        self.assertIn('- 音量：0.08',after);self.assertNotIn('分类选择：只用旧分类',after);self.assertIn('## 字幕\n- 字号36\n\n### 主字幕完整断句\n- 名称不拆',after)
        self.assertIn('【清扬专用】',after)
    def test_category_configuration_does_not_fail_old_fixed_id_count_gate(self):
        import quality_contract as q
        contract=dict(min_fonts=1,min_subtitle_styles=1,min_bgm=3,min_voice_choices=1,min_upper_titles=0)
        script=dict(product_id='p',config={'subtitle_style':{'font_ids':['f'],'style_ids':['s']},'tts':{'voices':[{'id':'v'}]},'bgm':{'mode':'category','props':{'ids':[],'categories':b.DEFAULT}}},segments=[])
        with patch.object(q,'contract',return_value=contract),patch.object(b,'rule_for',return_value=self.rule()):
            self.assertFalse(q.config_issues(script,{'quantity':10},{}))

if __name__=='__main__':unittest.main()
