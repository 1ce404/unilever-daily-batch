"""Read-only CTA animation bounds and subtitle layout evidence.

No prompt/script/resource writes or cloud renders. Proposed layout images are
diagnostics for user review; they are not delivered videos or customer approval.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clipo_batch as cb
from common import load_config
from sku_cta_sync import save

CATEGORIES = ('戳链接-箭头', '戳直播间头像-箭头')


def inventory(out):
    rows = {}
    for category in CATEGORIES:
        skip = 0
        while True:
            data = cb.api('GET', '/resource/sticker?' + urlencode(dict(catalog=category, skip=skip, limit=100)), tries=1)
            page = data if isinstance(data, list) else data['items']
            for row in page:
                rows[row['id']] = row
            if len(page) < 100:
                break
            skip += len(page)
    save(out / 'live-arrow-catalog.json', list(rows.values()))
    for cat in CATEGORIES:
        selected = [x for x in rows.values() if cat in x.get('categories', [])]
        print(cat, len(selected), [(x['name'], x['width'], x['height']) for x in selected], flush=True)


def measure(out):
    rows = json.loads((out / 'live-arrow-catalog.json').read_text())
    folder = out / 'assets'
    folder.mkdir(exist_ok=True)

    def one(row):
        suffix = Path(urlparse(row['url']).path).suffix or '.bin'
        path = folder / (row['id'] + suffix)
        if not path.exists():
            cb.fetch_file(row['url'], path)
        probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)]))
        stream = next(x for x in probe['streams'] if x['codec_type'] == 'video')
        decoder = ['-c:v', 'libvpx-vp9'] if stream['codec_name'] == 'vp9' else []
        result = subprocess.run(['ffmpeg', '-hide_banner', '-threads', '1'] + decoder + ['-i', str(path), '-vf', 'format=rgba,alphaextract,bbox=min_val=1', '-an', '-f', 'null', '-'], capture_output=True, text=True, check=True)
        boxes = [list(map(int, x)) for x in re.findall(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)', result.stderr)]
        if not boxes:
            raise RuntimeError('No visible animation pixels:' + row['name'])
        union = [min(x[0] for x in boxes), min(x[2] for x in boxes), max(x[1] for x in boxes) + 1, max(x[3] for x in boxes) + 1]
        duration = float(probe['format']['duration'])
        preview = folder / (row['id'] + '-mid.png')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-threads', '1'] + decoder + ['-ss', str(duration * .5), '-i', str(path), '-frames:v', '1', str(preview)], check=True)
        value = dict(id=row['id'], name=row['name'], categories=row.get('categories'),
                     file=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                     canvas=[stream['width'], stream['height']], frames_measured=len(boxes),
                     alpha_union_bbox=union, duration=duration, preview=str(preview))
        save(out / 'bounds' / (row['id'] + '.json'), value)
        print(row['name'], union, 'frames', len(boxes), flush=True)
        return value

    with ThreadPoolExecutor(max_workers=3) as pool:
        evidence = list(pool.map(one, rows))
    save(out / 'arrow-alpha-evidence.json', evidence)
    print('Measured all animation frames:', len(evidence), 'assets; no platform changes', flush=True)


def preview(out):
    sys.path.insert(0, str(Path.home() / 'Library/Python/3.9/lib/python/site-packages'))
    from PIL import Image, ImageDraw, ImageFont
    samples = json.loads((out / 'preview-samples.json').read_text())
    catalog = json.loads((out / 'live-arrow-catalog.json').read_text())
    metadata = {x['id']: x for x in json.loads((out / 'arrow-alpha-evidence.json').read_text())}
    by_path = {urlparse(x['url']).path: metadata[x['id']] for x in catalog}
    folder = out / 'layout-preview'
    folder.mkdir(exist_ok=True)
    font = '/System/Library/Fonts/Hiragino Sans GB.ttc'
    title_font = ImageFont.truetype(font, 24)
    body_font = ImageFont.truetype(font, 19)
    board = Image.new('RGB', (1040, 1120), '#faf9f6')
    draw = ImageDraw.Draw(board)
    facts = []
    for i, sample in enumerate(samples):
        cut = cb.api('GET', '/video-cuts/' + sample['cut_id'], tries=1)
        if cut['output_object_key'] != sample['expected_output']:
            raise RuntimeError('Current output changed:' + sample['key'])
        save(folder / (sample['key'] + '-current-cut.json'), cut)
        video = Path(sample['video'])
        if sample.get('sha256') and hashlib.sha256(video.read_bytes()).hexdigest() != sample['sha256']:
            raise RuntimeError('Delivered file hash mismatch:' + sample['key'])
        draft = cut['draft']
        frame = sample['frame']
        fps = draft['composition']['fps']
        raw = folder / (sample['key'] + '-actual-frame.png')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', 'select=eq(n\\,%d)' % frame, '-frames:v', '1', str(raw)], check=True)
        image = Image.open(raw).convert('RGB')
        if image.size != (1080, 1920):
            raise RuntimeError('Unsupported sample dimensions')
        left, top = i * 520 + 35, 72
        image = image.resize((450, 800))
        board.paste(image, (left, top))
        draw.text((left, 25), sample['label'], font=title_font, fill='#183234')
        band = [round(v * 1920) for v in sample['subtitle_band']]
        draw.rectangle((left + 12, top + band[0] * 800 / 1920,
                        left + 438, top + band[1] * 800 / 1920), outline='#00af83', width=4)
        arrow_bounds = []
        for clip in draft['clips']:
            if clip['component'] != 'StickerClip' or not clip['from'] <= frame < clip['from'] + clip['durationInFrames']:
                continue
            props = clip['props']
            meta = by_path.get(urlparse(props['src']).path)
            if meta is None:
                continue
            if props.get('rotation', 0) != 0:
                raise RuntimeError('Rotated arrow needs exact transform')
            w, h = props.get('width', 1080), props.get('height', 1920)
            scale = props.get('scale', 1)
            l, t, r, b = meta['alpha_union_bbox']
            l, r = [w / 2 + (v * w / meta['canvas'][0] - w / 2) * scale + props.get('x', 0) for v in (l, r)]
            t, b = [h / 2 + (v * h / meta['canvas'][1] - h / 2) * scale + props.get('y', 0) for v in (t, b)]
            draw.rectangle((left + l * 450 / 1080, top + t * 800 / 1920,
                            left + r * 450 / 1080, top + b * 800 / 1920), outline='#ee743b', width=3)
            if not (band[1] + 40 <= t or b + 40 <= band[0]):
                raise RuntimeError('Proposed subtitle band too close to sample arrow')
            arrow_bounds.append(dict(name=meta['name'], bounds=[l, t, r, b],
                                     vertical_gap=min(abs(band[1] - t), abs(band[0] - b))))
        if len(arrow_bounds) != 1:
            raise RuntimeError('Expected one measured CTA arrow')
        captions = [dict(component=c['component'], id=c['id'],
                         position={k:v for k,v in c['props'].items() if k in ['y', 'top', 'font_size']})
                    for c in draft['clips'] if 'Subtitle' in c['component'] and c['from'] <= frame < c['from'] + c['durationInFrames']]
        notes = ['绿色框：候选主字幕安全区', '橙色框：箭头整段动画占用范围', '画面取自已有成片，未移动任何元素', '此图供确认布局，尚未改产品提示词']
        for j, note in enumerate(notes):
            draw.text((left, 893 + j * 34), note, font=body_font, fill='#344441')
        facts.append(dict(key=sample['key'], cut_id=cut['id'],
                          frame=frame, time_seconds=frame / fps, subtitle_band_px=band,
                          arrow_bounds=arrow_bounds, captions=captions, source=str(video),
                          screenshot=str(raw), current_output_verified=True))
    board.save(folder / '两类入口字幕安全区对照.png')
    save(folder / 'preview-facts.json', facts)
    print(json.dumps(facts, ensure_ascii=False, indent=2), flush=True)


def size_preview(out):
    """Typography measurement chart, not a replacement or render of a video."""
    sys.path.insert(0, str(Path.home() / 'Library/Python/3.9/lib/python/site-packages'))
    from PIL import Image, ImageDraw, ImageFont
    folder = out / 'font-size-preview'
    folder.mkdir(exist_ok=True)
    data = cb.api('GET', '/resource/font?skip=0&limit=100', tries=1)
    fonts = data if isinstance(data, list) else data['items']
    save(folder / 'font-catalog.json', fonts)
    matches = [x for x in fonts if 'douyin' in json.dumps(x, ensure_ascii=False).lower()]
    if not matches:
        raise RuntimeError('Native Douyin font missing')
    row = next((x for x in matches if 'bold' in json.dumps(x).lower()), matches[0])
    url = row.get('url') or row.get('font_url')
    if not url:
        raise RuntimeError('Native font download URL missing')
    font_file = folder / ('native-font' + (Path(urlparse(url).path).suffix or '.ttf'))
    cb.fetch_file(url, font_file)
    source = json.loads((out / 'layout-preview/product-link-current-cut.json').read_text())
    cue = next(x for x in source['draft']['clips'] if x['id'] == 's8-16-font1')
    phrase = cue['props']['text']
    label_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 24)
    note_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 20)
    chart = Image.new('RGB', (1080, 1020), '#faf9f6')
    d = ImageDraw.Draw(chart)
    d.text((36, 24), '同一句话、同一字体：主字幕字号对照', font=label_font, fill='#183234')
    d.text((36, 66), '字号示意图，用于确认大小；不是平台重渲染成片', font=note_font, fill='#526060')
    facts = []
    # The chart retains a common coordinate scale for all samples. Its current
    # size32 reference is checked against the actual extracted screenshot.
    display_scale = 1920 / 1080
    for i, size in enumerate([32, 44, 48]):
        top = 126 + i * 275
        d.text((36, top), str(size) + ('：当前' if size == 32 else '：建议先看这一档' if size == 44 else '：更大一档'), font=label_font, fill='#183234')
        d.rounded_rectangle((36, top + 48, 1044, top + 219), radius=12, fill='#495354')
        font = ImageFont.truetype(str(font_file), round(size * display_scale))
        stroke = max(2, round(size * display_scale * .0278))
        box = d.textbbox((0, 0), phrase, font=font, stroke_width=stroke)
        x = (1080 - (box[2] - box[0])) / 2 - box[0]
        y = top + 133 - (box[3] - box[1]) / 2 - box[1]
        d.text((x, y), phrase, font=font, fill='white', stroke_width=stroke, stroke_fill='#3b254f')
        facts.append(dict(config_font_size=size, chart_font_px=round(size * display_scale), text=phrase,
                          width=box[2] - box[0], height=box[3] - box[1], scale_to_current=size / 32))
    d.text((36, 962), '选定后，连同字号、单行宽度和箭头间距一起确定位置。', font=note_font, fill='#344441')
    chart.save(folder / '主字幕32-44-48字号对照.png')
    save(folder / 'size-preview-facts.json', dict(kind='illustrative typography chart',
         font_name=row.get('name'), font_sha256=hashlib.sha256(font_file.read_bytes()).hexdigest(),
         native_video_rendered=False, actual_placement_not_verified_for_new_sizes=True, sizes=facts))
    print(json.dumps(facts, ensure_ascii=False), flush=True)


def context_size_preview(out):
    """Full portrait typography layout study using the same native source frame.

    These are clearly labeled diagrams, not screenshots of changed cloud cuts.
    """
    sys.path.insert(0, str(Path.home() / 'Library/Python/3.9/lib/python/site-packages'))
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    folder = out / 'font-size-preview'
    sample = json.loads((out / 'preview-samples.json').read_text())[0]
    cut = cb.api('GET', '/video-cuts/' + sample['cut_id'], tries=1)
    if cut['output_object_key'] != sample['expected_output']:
        raise RuntimeError('Sample current output changed')
    frame = sample['frame']
    draft = cut['draft']
    clip = next(c for c in draft['clips'] if c['trackId'] == 'main' and c['from'] <= frame < c['from'] + c['durationInFrames'])
    p = clip['props']
    if any(p.get(k, 0) != 0 for k in ('x', 'y')) or p.get('scale', 1) != 1:
        raise RuntimeError('Non-default source transform needs faithful preview support')
    source_frame = round(p['startFrom'] + (frame - clip['from']) * p.get('playbackRate', 1))
    source = folder / 'native-source.mp4'
    cb.fetch_file(p['src'], source)
    clean = folder / 'same-source-clean-frame.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(source), '-vf',
                    'select=eq(n\\,%d),scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920' % source_frame,
                    '-frames:v', '1', str(clean)], check=True)
    cue = next(c for c in draft['clips'] if c['component'] == 'SubtitleV2Clip' and c['from'] <= frame < c['from'] + c['durationInFrames'])
    arrow = next(c for c in draft['clips'] if c['component'] == 'StickerClip' and c['from'] <= frame < c['from'] + c['durationInFrames'])
    catalog = json.loads((out / 'live-arrow-catalog.json').read_text())
    row = next(x for x in catalog if urlparse(x['url']).path == urlparse(arrow['props']['src']).path)
    meta = next(x for x in json.loads((out / 'arrow-alpha-evidence.json').read_text()) if x['id'] == row['id'])
    if any(arrow['props'].get(k, 0) != 0 for k in ('x', 'y', 'rotation')) or arrow['props'].get('scale', 1) != 1:
        raise RuntimeError('Non-default arrow transform needs exact support')
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', meta['file']]))
    stream = next(x for x in probe['streams'] if x['codec_type'] == 'video')
    decoder = ['-c:v', 'libvpx-vp9'] if stream['codec_name'] == 'vp9' else []
    arrow_png = folder / 'same-time-arrow.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + decoder + ['-i', meta['file'], '-vf',
                    'select=eq(n\\,%d)' % (frame - arrow['from']), '-frames:v', '1', str(arrow_png)], check=True)
    font_file = next(folder.glob('native-font.*'))
    label_font = ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc', 30)
    sizes = [32, 36, 44, 48]
    board = Image.new('RGB', (1080 * len(sizes), 2080), '#faf9f6')
    labels = ImageDraw.Draw(board)
    results = []
    for i, size in enumerate(sizes):
        image = Image.open(clean).convert('RGBA')
        image.alpha_composite(Image.open(arrow_png).convert('RGBA'))
        fpx = round(size * 1920 / 1080)
        font = ImageFont.truetype(str(font_file), fpx)
        text = cue['props']['text']
        stroke = max(2, round(fpx * .0278))
        box = ImageDraw.Draw(image).textbbox((0, 0), text, font=font, stroke_width=stroke)
        w, h = box[2] - box[0], box[3] - box[1]
        center_y = 960 + cue['props']['y'] * 1920 / 1080
        x, y = (1080 - w) / 2 - box[0], center_y - h / 2 - box[1]
        shadow = Image.new('RGBA', image.size)
        ImageDraw.Draw(shadow).text((x + fpx * .0556, y + fpx * .0833), text, font=font, fill='#493550')
        image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(fpx * .1944)))
        ImageDraw.Draw(image).text((x, y), text, font=font, fill='white', stroke_width=stroke, stroke_fill='#3b254f')
        dest = folder / ('完整竖屏-字号%d-排版示意.png' % size)
        image.convert('RGB').save(dest)
        board.paste(image.convert('RGB'), (i * 1080, 80))
        labels.text((i * 1080 + 32, 22), '字号%d｜同背景、同位置的排版示意' % size, font=label_font, fill='#183234')
        labels.text((i * 1080 + 32, 2012), '非平台改后截图；实际效果须原生渲染确认', font=label_font, fill='#526060')
        results.append(dict(size=size, file=str(dest), text_bounds=[(1080-w)/2, center_y-h/2, (1080+w)/2, center_y+h/2],
                            arrow_gap=meta['alpha_union_bbox'][1] - (center_y + h/2)))
    board.save(folder / '完整竖屏32-36-44-48对照.png')
    save(folder / 'full-context-facts.json', dict(kind='full-portrait layout illustration, not native cut screenshot',
         source_frame=source_frame, original_cut=cut['id'], positions_preserved=True, platform_mutations=0, sizes=results))
    print(json.dumps(results, ensure_ascii=False), flush=True)


def inspect_product_fonts(out):
    rows = json.loads((out / 'font-product-catalog.json').read_text())
    findings = []
    for row in rows:
        data = cb.api('GET', '/video-scripts?' + urlencode(dict(product_id=row['product_id'], skip=0, limit=5)), tries=1)
        scripts = data if isinstance(data, list) else data['items']
        if any(s['product_id'] != row['product_id'] for s in scripts):
            raise RuntimeError('Product filter not honored')
        scripts = sorted(scripts, key=lambda x:x.get('updated_at') or x.get('created_at') or '', reverse=True)
        values = []
        for sample in scripts:
            script = cb.api('GET', '/video-scripts/' + sample['id'], tries=1)
            save(out / 'product-fonts' / (script['id'] + '.json'), script)
            style = (script.get('config') or {}).get('subtitle_style') or {}
            values.append(dict(script_id=script['id'], title=script.get('title'), updated_at=script.get('updated_at'),
                               subtitle_style={k:v for k,v in style.items() if k in ['version','font_size','x','y','top']},
                               segment_overrides=[dict(id=s.get('id'), subtitle_style=s.get('subtitle_style')) for s in script.get('segments',[]) if s.get('subtitle_style')]))
        findings.append(dict(row, samples=values))
    save(out / 'product-fonts-findings.json', findings)
    print(json.dumps(findings, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('cmd', choices=['inventory', 'measure', 'preview', 'size_preview', 'context_size_preview', 'inspect_product_fonts'])
    p.add_argument('--out', required=True)
    args = p.parse_args()
    cb.BASE = load_config('dove')['clipo']['base_url'].rstrip('/') + '/api/v1'
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    globals()[args.cmd](out)
