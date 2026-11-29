"""Back up and sync user BGM category scopes only; zero resource/media/render writes."""
import argparse,difflib,json,re,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save,signature
from bgm_policy import catalog_rule,rows
ROOT=Path(__file__).resolve().parents[1]
HEADER='### BGM分类范围（用户2026-11-30确认）'
TYPES=('video_script_create','video_script_rewrite','video_cut_review')

def snapshot(out,catalog):
    def one(row):return dict(row,prompts=cb.api('GET','/products/'+row['product_id']+'/prompts',tries=1))
    with ThreadPoolExecutor(max_workers=4) as pool:data=list(pool.map(one,json.loads(catalog.read_text())))
    if len(data)!=51 or len({r['product_id'] for r in data})!=51:raise RuntimeError('Expected51 SKU')
    save(out/'platform-before.json',data);save(out/'bgm-catalog.json',cb.api('GET','/resource/bgm/catalog',tries=1))
    print('Read51 current prompt sets and live BGM catalog;0 writes',flush=True)

def revise(text,kind,rule):
    text=re.sub(r'\n*'+re.escape(HEADER)+r'\n.*?(?=\n#{1,3} |\Z)','',text,flags=re.S)
    # Remove old category/song directives from the dedicated BGM section, keep volume.
    def section(m):
        lines=m.group(0).splitlines();kept=[line for line in lines if not re.search(r'分类选择|模式：|模式:|指定.*(?:歌曲|音乐)|仅.*(?:分类|BGM|音乐)|只.*(?:分类|BGM|音乐)',line)]
        return '\n'.join(kept).rstrip()+'\n\n'
    text=re.sub(r'(?m)^#{1,4}\s*背景音乐[^\n]*\n.*?(?=^#{1,4}\s|\Z)',section,text,flags=re.S)
    names='、'.join('【'+x+'】' for x in rule['allowed_categories'])
    if rule['preferred_categories']:
        choice='本品线为HC-MKT，优先从'+ '、'.join('【'+x+'】' for x in rule['preferred_categories'])+'选择适配音乐；不设固定占比。仅当优先池无适配曲目并在本次制作计划记录具体原因时，可从通用四类【7月】【快节奏电商（快消）】【清扬专属bgm】【电商促销-快节奏】补选；不能静默扩大到其他分类。'
    else:choice='本SKU（'+rule['line']+'）只从以下分类选BGM：'+names+'。不混入其他分类。'
    block=[HEADER,'- '+choice,
      '- 以上名称为平台资源中心实际分类名；界面括号数字为当前歌曲数量，不是分类名或固定歌单数量。按当前库读取这些分类中的可用音乐，新增可用歌曲可纳入，删除歌曲不恢复；不把旧任务的1/3/6/7首歌曲ID当作永久SKU曲库，不扩大到整个平台。',
      '- 本规则取代此前本SKU的其他BGM分类/旧热门包装歌单/固定歌曲默认，以及品牌级通用选歌覆盖。未来用户明确指定的具体任务歌曲或分类优先，仅限该明确任务，不反向扩大所有SKU。已审具体旧片保留，不由本次规则重做。',
      '- 从允许范围按实际画面、节奏和口播选适配音乐；保留已定BGM音量与人声关系，不盖口播、不过分突兀，实际混音仍需试听。BGM与事件音效分开，音色、字幕、花字、贴图、转场不因此改变。',
      '- 创建时落实真实BGM分类配置并清除旧固定歌曲ID，写回核对；生成后核对实际BGM来源属于当前允许分类，不以提示词/候选清单代替成片配置。超范围或来源不明先修正，不作为合格成片。']
    if kind=='video_cut_review':block+=['- 审核记录本条实际曲名、当前分类及来源；HC-MKT使用补选池须有具体适配原因。只判当前实际配置，不因歌词标题猜测分类。']
    return text.rstrip()+'\n\n'+'\n'.join(block)

def plan(out,catalog=None):
    products=json.loads((out/'platform-before.json').read_text());live={x['catalog']:x['count'] for x in rows(json.loads((out/'bgm-catalog.json').read_text()))};policy=dict(products={r['product_id']:catalog_rule(r) for r in products},category_counts=live,date='2026-11-30')
    missing={cat for r in policy['products'].values() for cat in r['allowed_categories'] if live.get(cat,0)<=0}
    if missing:raise RuntimeError('分类不存在/为空：'+str(missing))
    changes=[];diff=[]
    for row in products:
        rule=policy['products'][row['product_id']]
        for prompt in row['prompts']:
            if prompt['prompt_type'] not in TYPES:continue
            old=prompt['prompt'] or '';new=revise(old,prompt['prompt_type'],rule);changes.append(dict(product_id=row['product_id'],type=prompt['prompt_type'],before=old,after=new))
            diff+=difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=row['product_id']+'/'+prompt['prompt_type']+':before',tofile=row['product_id']+'/'+prompt['prompt_type']+':after')
    if len(changes)!=153:raise RuntimeError('Expected153 prompt edits')
    value=dict(products=products,changes=changes,policy=policy,authorization='用户指定全SKU分类，并明确caliber=官方旗舰店=控油蓬松，Core与Cyber用同三个分类')
    save(out/'plan.json',value);save(out/'dryrun.json',dict(at=time.time(),hash=signature(value)));(out/'proposed.diff').write_text(''.join(diff));save(out/'local-policy-proposed.json',policy)
    print('PLAN51 SKU/153 BGM prompt edits; actual counts:'+str({c:live[c] for c in sorted({x for r in policy['products'].values() for x in r['allowed_categories']})}),flush=True)

def apply(out,catalog=None):
    value=json.loads((out/'plan.json').read_text());receipt=json.loads((out/'dryrun.json').read_text())
    if signature(value)!=receipt['hash'] or time.time()-receipt['at']>3600:raise RuntimeError('Exact recent BGM plan required')
    for i,row in enumerate(value['products'],1):
        pid=row['product_id'];path='/products/'+pid+'/prompts';old={p['prompt_type']:p['prompt'] or '' for p in row['prompts']};changes=[c for c in value['changes'] if c['product_id']==pid];wanted=dict(old,**{c['type']:c['after'] for c in changes});live={p['prompt_type']:p['prompt'] or '' for p in cb.api('GET',path,tries=1)}
        if set(live)!=set(old) or any(live[k] not in (old[k],wanted[k]) for k in old):raise RuntimeError('Concurrent prompt change:'+pid)
        for c in changes:
            if live[c['type']]!=c['after']:save(out/'intents'/(pid+'-'+c['type']+'.json'),c);cb.api('PUT',path+'/'+c['type'],{'prompt':c['after']},tries=1)
        after=cb.api('GET',path,tries=1)
        if {p['prompt_type']:p['prompt'] or '' for p in after}!=wanted:raise RuntimeError('Full5-prompt readback mismatch:'+pid)
        save(out/'platform-after'/(pid+'.json'),after)
        if i%10==0 or i==51:print('BGM scopes verified:%d/51'%i,flush=True)
    save(ROOT/'config/bgm-category-policy.json',value['policy']);save(out/'local-policy.json',value['policy']);save(out/'completion.json',dict(products_verified=51,prompt_updates=153,resource_writes=0,old_video_writes=0,tts=0,renders=0,github_pushes=0))

def library(out,catalog=None):
    from bgm_policy import live_pool
    policy=json.loads((out/'plan.json').read_text())['policy'];results={}
    for pid,rule in policy['products'].items():
        if rule['line'] in results:continue
        pool,cats=live_pool(rule,cb.api);save(out/'current-pools'/(rule['line'].split('（')[0].replace('/','-')+'.json'),pool)
        results[rule['line']]=dict(categories=cats,count=len(pool),songs=[dict(id=x['id'],name=x['name'],categories=x['categories']) for x in pool])
    save(out/'library-verification.json',results);print('Verified live allowed pools:'+str({k:v['count'] for k,v in results.items()}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=['snapshot','plan','apply','library']);p.add_argument('--out',required=True,type=Path);p.add_argument('--catalog',type=Path);a=p.parse_args();cb.BASE=load_config('dove')['clipo']['base_url'].rstrip('/')+'/api/v1';globals()[a.cmd](a.out,a.catalog)
