"""Explicit user Caliber voice additions and persistent priority; other SKUs unchanged."""
import copy,json,re
from pathlib import Path
POLICY=Path(__file__).resolve().parents[1]/'config/caliber-voice-policy.json'
PID='6ad5a00843d91170f3d22588'

def policy(pid):
    return json.loads(POLICY.read_text()) if pid==PID and POLICY.exists() else None

def apply_script(script,rule,brief=None):
    result=copy.deepcopy(script);tts=result.setdefault('config',{}).setdefault('tts',{})
    if (brief or {}).get('caliber_voice_fallback_reason'):
        old=[v for v in tts.get('voices',[]) if v['voice_type'] not in {x['voice_type'] for x in rule['preferred_voices']}]
        if not old:raise RuntimeError('caliber原有音色候选缺失，不能伪造回退名单')
        tts['voices']=old
    else:
        tts['voices']=copy.deepcopy(rule['preferred_voices']);tts['speech_rate']=1.2
    for segment in result.get('segments',[]):
        if segment.get('tts'):
            # Global preference must not be silently bypassed by an old segment voice/rate.
            segment['tts']['voice']=None;segment['tts']['speech_rate']=tts.get('speech_rate',1)
    return result

def script_issues(script,rule,brief=None):
    if (brief or {}).get('caliber_voice_fallback_reason'):return []
    tts=(script.get('config') or {}).get('tts') or {};voices=tts.get('voices') or []
    wanted={v['voice_type'] for v in rule['preferred_voices']}
    errors=[]
    if {v.get('voice_type') for v in voices}!=wanted:errors.append('caliber未按用户要求优先直率英子/译制片男')
    if tts.get('speech_rate')!=1.2:errors.append('caliber新增两款音色须1.2倍速')
    for s in script.get('segments',[]):
        if s.get('tts') and (s['tts'].get('voice') or s['tts'].get('speech_rate') not in (None,1.2)):errors.append('caliber分段音色/语速覆盖全片规则')
    return errors

def native_choice(script,pid,key,brief=None,index=None):
    rule=policy(pid)
    if not rule:return None
    script=apply_script(script,rule,brief);voices=script['config']['tts']['voices']
    match=re.search(r'-V(\d+)$',key)
    number=int(match[1])-1 if match else 0
    voice=voices[(index if index is not None else number)%len(voices)]
    return voice,script['config']['tts'].get('speech_rate',1.4)

def actual_issues(speaker,rule,brief=None):
    if (brief or {}).get('caliber_voice_fallback_reason'):return []
    allowed={v['voice_type'] for v in rule['preferred_voices']}|{v['id'] for v in rule['preferred_voices']}
    return [] if speaker in allowed else ['caliber实际配音未采用优先两款；需说明具体不适配原因后再用原候选']
