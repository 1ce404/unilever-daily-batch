"""Read-only subtitle library, prompt and rendered-cut evidence. No platform writes."""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from task_configuration import pages, save


def snapshot(out, catalog):
    for version, path in [('v1', '/resource/subtitle-style'), ('v2', '/resource/subtitle-style-v2')]:
        data = pages(path)
        save(out / ('styles-' + version + '.json'), data)
        print(version, len(data), 'styles', flush=True)
    samples = {
        'pc-lux-bamboo': ('6b0956ffcc8af22d7970978b', '6b095707cc8af22d79709794'),
        'pc-lux-orchid': ('6b0956ffcc8af22d7970978d', '6b095710cc8af22d7970979c'),
        'pc-lux-jasmine': ('6b095701cc8af22d7970978f', '6b09570fcc8af22d7970979b'),
        'pc-dove': ('6b07b4182121eff25f495c58', '6b0981757c78b20ce1374e1f'),
        'lux-citrus': ('6b06ec7164ff19827964a64a', '6b07e616f0de5ff2dd7bcbf2'),
        'dove-mask': ('6b09078095c8953001f9b6dc', '6b09078195c8953001f9b6dd'),
    }
    jobs = []
    for name, (sid, cid) in samples.items():
        jobs += [(name + '-script', '/video-scripts/' + sid), (name + '-cut', '/video-cuts/' + cid)]
    for row in json.loads(catalog.read_text()):
        jobs.append(('prompts/' + row['product_id'], '/products/' + row['product_id'] + '/prompts'))

    def one(job):
        name, path = job
        data = cb.api('GET', path, tries=1)
        save(out / (name + '.json'), data)
        return name

    with ThreadPoolExecutor(max_workers=4) as pool:
        done = list(pool.map(one, jobs))
    save(out / 'snapshot-receipt.json', {'read_only': True, 'saved': done})
    print('Captured', len(done), 'read-only script/cut/prompt snapshots', flush=True)


def library(out):
    for version, path in [('v1', '/resource/subtitle-style'), ('v2', '/resource/subtitle-style-v2')]:
        rows = pages(path)
        save(out / ('styles-' + version + '.json'), rows)
        for row in rows:
            if row['name'] in ('白字_黑描边', '黑字_白描边', '白字_蓝底'):
                print(version, row['id'], row['name'], json.dumps(row, ensure_ascii=False), flush=True)


def recent(out, catalog):
    """Sample the first returned successful output per catalog product, not all history."""
    def one(row):
        pid = row['product_id']
        listing = cb.api('GET', '/video-cuts?product_id=' + pid + '&has_output=true&skip=0&limit=3', tries=1)
        save(out / 'recent-lists' / (pid + '.json'), listing)
        items = listing if isinstance(listing, list) else listing.get('items', [])
        candidates = [c for c in items if c.get('output_object_key')]
        if not candidates:
            return dict(product_id=pid, refs=row['refs'], cut_id=None)
        cut = cb.api('GET', '/video-cuts/' + candidates[0]['id'], tries=1)
        save(out / 'recent-cuts' / (pid + '.json'), cut)
        return dict(product_id=pid, refs=row['refs'], cut_id=cut['id'])
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(one, json.loads(catalog.read_text())))
    save(out / 'recent-sample-index.json', rows)
    print('Read-only output sampling:', len(rows), 'products;', sum(bool(x['cut_id']) for x in rows), 'cuts')


def pools(out, source):
    index = json.loads((source / 'recent-sample-index.json').read_text())
    libraries = {v: json.loads((source / ('styles-' + v + '.json')).read_text()) for v in ('v1', 'v2')}
    names = {s['id']: s['name'] for rows in libraries.values() for s in rows}
    def one(row):
        if not row['cut_id']:
            return dict(product=row['refs'], has_sample=False)
        cut = json.loads((source / 'recent-cuts' / (row['product_id'] + '.json')).read_text())
        script = cb.api('GET', '/video-scripts/' + cut['script_id'], tries=1)
        save(out / 'sample-parents' / (script['id'] + '.json'), script)
        style = (script.get('config') or {}).get('subtitle_style') or {}
        ids = style.get('style_ids') or []
        return dict(product=row['refs'], has_sample=True, script_id=script['id'],
                    candidate_ids=ids, candidate_names=[names.get(i, i) for i in ids],
                    segment_overrides=[dict(id=s.get('id'), style=s['subtitle_style']) for s in script.get('segments', []) if s.get('subtitle_style')])
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(one, index))
    save(out / 'candidate-pool-findings.json', dict(scope='Current parent configurations of sampled existing outputs, not every historical script', products=rows))
    print('Read-only parent candidate pools captured:', sum(x['has_sample'] for x in rows))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--catalog', required=True, type=Path)
    p.add_argument('--recent', action='store_true')
    p.add_argument('--pools-from', type=Path)
    p.add_argument('--library-only', action='store_true')
    args = p.parse_args()
    cb.BASE = load_config('dove')['clipo']['base_url'].rstrip('/') + '/api/v1'
    if args.library_only:
        library(args.out)
    elif args.pools_from:
        pools(args.out, args.pools_from)
    else:
        (recent if args.recent else snapshot)(args.out, args.catalog)
