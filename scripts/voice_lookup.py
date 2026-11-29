"""Read-only current speaker search; never invokes speech synthesis or changes prompts."""
import argparse,json,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--names',nargs='+',required=True);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';args.out.mkdir(parents=True,exist_ok=True)
    def one(name):
        result=cb.api('POST','/tts/speaker/search',{'query':name,'limit':50,'platform':None,'include_disabled':False},tries=1)
        (args.out/(name+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2))
        rows=result if isinstance(result,list) else result.get('items',result.get('speakers',[]))
        matches=[]
        for row in rows:
            speaker=row.get('speaker') or row
            if name in speaker.get('name',''):
                matches.append(dict(id=row.get('id'),platform=row.get('platform'),disabled=row.get('disabled'),**{k:speaker.get(k) for k in ('name','voice_type','resource_id')}))
        return dict(query=name,result_count=len(rows),exact_name_matches=matches,top_names=[(r.get('speaker') or r).get('name') for r in rows[:5]])
    with ThreadPoolExecutor(max_workers=min(5,len(args.names))) as pool:results=list(pool.map(one,args.names))
    (args.out/'summary.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
