"""Read current SKU voice prompt rules and latest parent TTS configs; no TTS/writes."""
import argparse,json,re,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config

def main():
    p=argparse.ArgumentParser();p.add_argument('--catalog',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';args.out.mkdir(parents=True,exist_ok=True)
    def one(row):
        pid=row['product_id'];prompts=cb.api('GET','/products/'+pid+'/prompts',tries=1)
        data=cb.api('GET','/video-scripts?product_id='+pid+'&limit=1&skip=0',tries=1);items=data if isinstance(data,list) else data.get('items',[])
        parent=cb.api('GET','/video-scripts/'+items[0]['id'],tries=1) if items else None
        record=dict(row,prompts=prompts,parent=parent);(args.out/(pid+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2))
        create=next((x.get('prompt') or '' for x in prompts if x['prompt_type']=='video_script_create'),'')
        rules=[line.strip() for line in create.splitlines() if re.search(r'音色|男声|女声|语速|TTS|整条.*声音|段间换声',line,re.I)]
        return dict(product_id=pid,refs=row['refs'],prompt_voice_rules=rules,parent_id=(parent or {}).get('id'),tts=((parent or {}).get('config') or {}).get('tts'),segment_tts=[dict(id=s['id'],tts=s['tts']) for s in (parent or {}).get('segments',[]) if s.get('tts')])
    with ThreadPoolExecutor(max_workers=4) as pool:result=list(pool.map(one,json.loads(args.catalog.read_text())))
    (args.out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    from collections import Counter
    groups=Counter(tuple(r['prompt_voice_rules']) for r in result)
    for rules,count in groups.items():print(json.dumps(dict(sku_count=count,prompt_rules=rules),ensure_ascii=False))
    print('Read',len(result),'SKU prompt sets;',sum(bool(r['parent_id']) for r in result),'latest parent configs;0 synthesis/actions',flush=True)

if __name__=='__main__':main()
