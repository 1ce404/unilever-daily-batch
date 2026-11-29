"""Caption constraints use real cue boundaries/timing and never alter other tracks."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import caption_segmentation as c

def timeline(text, words=None):
    words=words or list(c.norm(text))
    return {'timeline':{'items':[{'text':word,'start_ms':i*500,'end_ms':(i+1)*500}
                               for i,word in enumerate(words)]}}

def draft(texts):
    return {'composition':{'width':1080,'height':1920,'fps':30},'clips':[
        {'id':str(i),'component':'SubtitleClip','trackId':'overlay','from':i*30,
         'durationInFrames':30,'props':{'text':t,'font_size':36,'top':78}}
        for i,t in enumerate(texts)]}

class SegmentationTests(unittest.TestCase):
    def test_looks_ahead_for_one_and_two_character_tails(self):
        for text in ['让头发每天保持柔顺亮泽不毛躁','头发柔顺亮泽每天出门不怕毛躁呀']:
            out=c.native_cues(timeline(text),[text],30)
            self.assertEqual(c.norm(''.join(x['text'] for x in out)),c.norm(text))
            self.assertTrue(all(len(c.norm(x['text']))>=3 for x in out))

    def test_actual_sku_names_are_dynamic_and_not_split(self):
        name='清扬青少年海盐呼吸瓶';text='就用'+name+'，洗完清爽不紧绷。'
        with tempfile.TemporaryDirectory() as root:
            policy=Path(root)/'policy.json';policy.write_text(json.dumps({'product_ids':['p'],'product_terms':{'p':[name]}}))
            with patch.object(c,'POLICY',policy):
                terms=c.terms_for('p');out=c.native_cues(timeline(text),[text],30,terms)
                self.assertTrue(any(name in row['text'] for row in out))
                self.assertTrue(c.enabled('p'));self.assertFalse(c.enabled('other'))

    def test_name_inside_native_token_does_not_require_invented_boundary(self):
        text='就用清扬呼吸瓶，清爽每一天。'
        out=c.native_cues(timeline(text,['就用清扬呼吸瓶','清爽每一天']),[text],30,['清扬呼吸瓶'],chunks=['就用清扬呼吸瓶，','清爽每一天。'])
        self.assertEqual(out[0]['from'],0);self.assertEqual(out[0]['durationInFrames'],15)
        self.assertIn('清扬呼吸瓶',out[0]['text'])

    def test_name_longer_than_target_remains_complete(self):
        name='超长完整产品名称绝对不允许拆开';text='选用'+name+'每天好心情'
        out=c.native_cues(timeline(text),[text],30,[name],max_units=8)
        self.assertTrue(any(name in row['text'] for row in out))

    def test_short_whole_text_and_explicit_short_cues_rejected(self):
        with self.assertRaises(RuntimeError):c.native_cues(timeline('好的'),['好的'],30)
        text='就是清扬洗发水'
        with self.assertRaises(RuntimeError):c.native_cues(timeline(text),[text],30,['清扬洗发水'],chunks=['就是','清扬洗发水'])
        with self.assertRaises(RuntimeError):c.native_cues(timeline(text),[text],30,['清扬洗发水'],chunks=['就是清扬','洗发水'])

    def test_preserves_punctuation_and_whole_highlights(self):
        text='今天试试【完整产品名称】，洗后清爽。'
        out=c.native_cues(timeline(text),[text],30)
        self.assertEqual(''.join(x['text'] for x in out),text)
        self.assertTrue(any('【完整产品名称】' in row['text'] for row in out))

    def test_no_missing_or_invalid_word_times(self):
        text='清爽每一天';t=timeline(text);t['timeline']['items'][0].pop('start_ms')
        with self.assertRaises(RuntimeError):c.native_cues(t,[text],30)
        with self.assertRaises(RuntimeError):c.native_cues(timeline('另一个文案'),[text],30)

    def test_structure_gate_catches_names_short_cues_overlap_newline(self):
        d=draft(['清扬青少','年洗发水','呀']);d['clips'][1]['from']=29;d['clips'][1]['props']['text']+='\n'
        errors='；'.join(c.draft_issues(d,['清扬青少年洗发水']))
        for expected in ['拆屏','不足3字','重叠','换行']:self.assertIn(expected,errors)

    def test_coalesces_safe_existing_cues_and_keeps_audio_visual_exact(self):
        d=draft(['选用清扬','呼吸瓶','呀']);other=[{'id':'voice','component':'AudioClip','trackId':'voiceover','props':{'src':'real.wav'}},
            {'id':'product','component':'VideoClip','trackId':'main','props':{'src':'real.mp4'}},
            {'id':'flower','component':'SubtitleV2Clip','trackId':'title','props':{'text':'福利'}}]
        d['clips']+=other;before=copy.deepcopy(d);out=c.coalesce(d,['清扬呼吸瓶'])
        self.assertEqual(d,before);self.assertEqual([x for x in out['clips'] if x['id'] in ['voice','product','flower']],other)
        self.assertFalse(c.draft_issues(out,['清扬呼吸瓶']))
        self.assertEqual(c.captions(out)[0]['props']['font_size'],36)

    def test_cannot_split_existing_cue_or_guess_overlapping_time(self):
        d=draft(['很长的一条已有字幕需要按照词级时间重新断句','呀'])
        with self.assertRaises(RuntimeError):c.coalesce(d)
        d=draft(['完整短句','完整短句']);d['clips'][1]['from']=29
        with self.assertRaises(RuntimeError):c.coalesce(d)

    def test_legal_and_flower_layers_do_not_count_as_second_main_caption(self):
        d=draft(['这是完整主字幕'])
        for track in ['title','compliance','legal','角标']:
            row=copy.deepcopy(d['clips'][0]);row.update(id=track,trackId=track,component='SubtitleV2Clip');row['props']['text']='字';d['clips'].append(row)
        self.assertFalse(c.draft_issues(d));self.assertEqual(len(c.captions(d)),1)

    def test_actual_font_width_overflow_stops_without_shrinking(self):
        class Font:
            def getlength(self,text):return 1000
        d=draft(['完整产品名称']);before=copy.deepcopy(d)
        import site
        sys.path.insert(0,site.getusersitepackages())
        with patch('PIL.ImageFont.truetype',return_value=Font()):
            report=c.measure_lines(d,{'file_path':'real-font.ttf'})
        self.assertTrue(report['errors']);self.assertTrue(report['rendered_frame_review_required']);self.assertEqual(d,before)
        with self.assertRaises(RuntimeError):c.measure_lines(d,None)

    def test_readback_gate_checks_caption_timing(self):
        import clipo_batch as cb
        d=draft(['完整主字幕']);changed=copy.deepcopy(d);changed['clips'][0]['from']+=1
        with self.assertRaisesRegex(RuntimeError,'分屏时段'):cb.check_readback(d,changed,False)

    def test_generic_preparation_merges_before_styles_and_records_actual_font_measure(self):
        import clipo_batch as cb
        before=draft(['产品很','好']);video={};brief={'brief_id':'B01','product_key':'p','quantity':1}
        cfg={'products':{'p':{'clipo_product_id':'test'}}}
        font={'id':'font','name':'Test','native_family':'Test','url':'https://test/font.ttf','file_path':'actual.ttf','file_sha256':'abc'}
        class Font:
            def getlength(self,text):return len(text)*36
        with patch.object(cb,'CFG',cfg),patch.object(cb,'with_bgm_volume',side_effect=lambda d,k:copy.deepcopy(d)),patch.object(cb,'bad_footage',return_value=[]),patch.object(c,'enabled',return_value=True),patch('subtitle_pool.pool_for_product',return_value=None),patch('subtitle_modes.live_policy_for_product',return_value=None),patch('subtitle_highlight.policy_for_product',return_value=None),patch('font_rotation.enabled',return_value=True),patch('font_rotation.live_candidates',return_value=([font],{'fonts_checked':[],'shortfall':0})),patch('flower_titles.enabled',return_value=False),patch('sound_events.enabled',return_value=False),patch('cyber_scope.is_cyber',return_value=False),patch('PIL.ImageFont.truetype',return_value=Font()):
            out,_=cb.prepare_draft(None,brief,video,'B01-V01',{'id':'cut','draft':before})
        self.assertEqual([x['props']['text'] for x in c.captions(out)],['产品很好'])
        self.assertEqual(video['caption_segmentation_report']['actual_signature'],c.signature(out))
        self.assertEqual(len(video['caption_segmentation_report']['measurements']),1)

if __name__=='__main__':unittest.main()
