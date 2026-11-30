import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import sound_events as s

def catalog():return [dict(id=str(i),name='sound'+str(i),url='https://media.test/'+str(i)+'.mp3?sig=old',duration=.5,categories=['产品出场']) for i in range(4)]
def draft():return dict(composition=dict(fps=30,durationInFrames=300),tracks=[dict(id='audio'),dict(id='voiceover'),dict(id='effect')],clips=[dict(id='music',trackId='audio',component='AudioClip',props=dict(src='bgm')),dict(id='voice',trackId='voiceover',component='AudioClip',props=dict(src='voice')),dict(id='title',trackId='effect',component='RemotionClip',props=dict(params=dict(text='产品')))])
def event(role='product',sound_id='0',at=30):return dict(role=role,sound_id=sound_id,review_note='已试听，短提示声配产品亮相',**{'from':at},volume=.2)
def report(role='product',identity='media.test/0.mp3',at=30):return dict(entries=[dict(role=role,source=identity,**{'from':at})],errors=[])

class SoundEventTests(unittest.TestCase):
    def test_native_readback_materializes_only_explicit_null_transitions(self):
        d,_=s.apply_plan(draft(),[event()],catalog());back=copy.deepcopy(d)
        for clip in back['clips']:
            if clip.get('trackId')=='sound_effects':
                for field in ('transitionIn','transitionOut','motion'):clip.setdefault(field,None)
        self.assertEqual(s.signature(d),s.signature(back))
        back['clips'][-1]['props']['volume']=.9
        self.assertNotEqual(s.signature(d),s.signature(back))

    def test_bgm_voice_muted_disabled_offscreen_do_not_satisfy_minimum(self):
        self.assertTrue(s.draft_issues(draft()))
        d,notes=s.apply_plan(draft(),[event()],catalog());self.assertFalse(s.draft_issues(d))
        for change in ('muted','zero','disabled','offscreen'):
            a=copy.deepcopy(d)
            if change=='muted':a['clips'][-1]['props']['muted']=True
            if change=='zero':a['clips'][-1]['props']['volume']=0
            if change=='disabled':a['tracks'][-1]['enabled']=False
            if change=='offscreen':a['clips'][-1]['from']=300
            self.assertTrue(s.draft_issues(a),change)

    def test_apply_protects_all_non_sfx_tracks_and_does_not_sound_every_title(self):
        before=draft();saved=copy.deepcopy(before);after,notes=s.apply_plan(before,[event()],catalog())
        self.assertEqual(before,saved);self.assertEqual(after['clips'][:-1],before['clips'])
        self.assertEqual(len(s.audible(after)),1);self.assertEqual(after['clips'][-1]['from'],30)
        self.assertFalse(s.inspect(after,catalog(),notes)['errors'])

    def test_no_filler_no_invalid_or_overlong_plans(self):
        for plan in ([],[event(sound_id='deleted')],[dict(event(),volume=0)],[dict(event(),durationInFrames=100)],[event(at=300)]):
            with self.assertRaises(RuntimeError):s.apply_plan(draft(),plan,catalog())
        with self.assertRaises(RuntimeError):s.choose(catalog(),[dict(role='bubble',compatible_sound_ids=['0'])],'v1')

    def test_source_signed_queries_are_not_new_sounds(self):
        self.assertEqual(s.source('https://media.test/0.mp3?a'),s.source('https://media.test/0.mp3?b'))
        d,notes=s.apply_plan(draft(),[event()],catalog());new=copy.deepcopy(catalog());new[0]['url']='https://media.test/0.mp3?sig=new'
        self.assertFalse(s.inspect(d,new,notes)['errors'])

    def test_current_deleted_sources_and_missing_fit_evidence_are_blocked(self):
        d,notes=s.apply_plan(draft(),[event()],catalog())
        self.assertTrue(s.inspect(d,catalog()[1:],notes)['errors'])
        self.assertTrue(s.inspect(d,catalog(),{})['errors'])
        changed=copy.deepcopy(d);changed['clips'][-1]['props']['startFrom']=40
        self.assertTrue(s.inspect(changed,catalog(),notes)['errors'])

    def test_cta_selection_rotates_only_inside_auditioned_fit_pool(self):
        e=dict(role='cta',compatible_sound_ids=['0','1'],review_note='已试听适合指向',**{'from':250},volume=.2)
        first=s.choose(catalog(),[e],'v1');history=[dict(entries=[dict(role='cta',source=first[0]['source'])])]
        second=s.choose(catalog(),[e],'v2',history=history)
        self.assertNotEqual(first[0]['source'],second[0]['source'])
        self.assertEqual(s.choose(catalog(),[e],'retry',previous=first),first)

    def test_retry_does_not_silently_replace_deleted_sound(self):
        e=dict(role='bubble',compatible_sound_ids=['0'],review_note='已试听气泡',**{'from':50},volume=.2)
        first=s.choose(catalog(),[e],'v1')
        with self.assertRaises(RuntimeError):s.choose(catalog()[1:],[e],'v1',previous=first)

    def test_batch_same_pattern_even_at_different_frames_is_rejected(self):
        videos=[('v1',dict(sound_event_report=report(at=20))),('v2',dict(sound_event_report=report(at=50)))]
        self.assertTrue(s.batch_issues({},videos,{}))
        videos[1][1]['sound_event_report']=report(identity='media.test/1.mp3')
        self.assertFalse(s.batch_issues({},videos,{}))

    def test_repeated_cta_detected_even_when_other_events_vary(self):
        a=report('cta');b=report('cta');b['entries'].append(dict(role='bubble',source='media.test/2.mp3',**{'from':60}))
        videos=[('v1',dict(sound_event_report=a)),('v2',dict(sound_event_report=b))]
        self.assertTrue(any('CTA' in e for e in s.batch_issues({},videos,{})))
        b['entries'][0]['source']='media.test/1.mp3';self.assertFalse(s.batch_issues({},videos,{}))

    def test_optional_cta_and_one_sound_allowed_old_deliveries_not_retroactive(self):
        videos=[('v1',dict(sound_event_report=report('cta'))),('v2',dict(sound_event_report=report('bubble')))]
        self.assertFalse(s.batch_issues({},videos,{}));self.assertFalse(s.batch_issues({},[('old',{})],{}))

    def test_native_prepare_and_readback_signature(self):
        rows=catalog();v=dict(sound_effect_plan=[event()]);request=lambda *a,**k:dict(items=rows)
        after=s.prepare(draft(),{},v,'v1',request)
        self.assertEqual(v['sound_event_report']['actual_signature'],s.signature(after))
        changed=copy.deepcopy(after);changed['clips'][-1]['props']['volume']=.3
        self.assertNotEqual(s.signature(changed),s.signature(after))
        changed=copy.deepcopy(after);changed['tracks'][-1]['enabled']=False
        self.assertNotEqual(s.signature(changed),s.signature(after))
        with self.assertRaises(RuntimeError):s.prepare(draft(),{},dict(sound_effect_plan=[]),'v2',request)

    def test_general_cut_gate_uses_new_minimum_without_every_title_rule(self):
        import quality_contract as q
        with patch('sound_events.enabled',return_value=True),patch('font_rotation.enabled',return_value=False):
            self.assertTrue(any('没有实际' in e for e in q.cut_issues(draft(),{},product_id='test')))
            after,_=s.apply_plan(draft(),[event()],catalog())
            self.assertEqual(q.cut_issues(after,{},product_id='test'),[])
        with patch('sound_events.enabled',return_value=True):
            self.assertTrue(s.managed_prompt('旧搜索相关音效\n'+s.PROMPT_HEADER,'test'))
            self.assertFalse(s.managed_prompt('只写搜索相关音效','test'))

if __name__=='__main__':unittest.main()
