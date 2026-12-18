"""Build a portable storyboard HTML, overview JPG, and source-image ZIP."""

import argparse
import base64
from decimal import Decimal
from html import escape
from io import BytesIO
import json
import os
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from PIL import Image, ImageDraw, ImageFont, ImageOps


IMAGE_TYPES = {'.jpeg', '.jpg', '.png', '.webp'}
REQUIRED_SHOT_FIELDS = ('title', 'lens', 'action', 'continuity', 'sound', 'status')
RESAMPLE = Image.Resampling.LANCZOS


def timecode(seconds):
    minutes, seconds = divmod(seconds, Decimal(60))
    tail = f'{seconds:02.0f}' if seconds % 1 == 0 else f'{seconds:04.1f}'
    return f'{int(minutes):02d}:{tail}'


def resolve_image(raw, folder, portrait=False):
    if raw is None:
        return None
    path = folder / raw
    if path.suffix.lower() not in IMAGE_TYPES:
        raise ValueError(f'Unsupported image type: {path}')
    with Image.open(path) as image:
        oriented = ImageOps.exif_transpose(image)
        if portrait and abs(oriented.width / oriented.height - 9 / 16) > 0.005:
            raise ValueError(f'Shot image must be 9:16: {path} ({oriented.size})')
        oriented.load()
    return path


def read_manifest(path):
    manifest = json.loads(path.read_text(encoding='utf-8-sig'), parse_float=Decimal)
    if not all(isinstance(manifest[key], str) and manifest[key].strip()
               for key in ('title', 'episode', 'slug')):
        raise ValueError('title, episode, and slug must be nonempty strings')
    if not re.fullmatch(r'[\w-]+', manifest['slug']):
        raise ValueError('slug may contain letters, digits, underscores and hyphens')
    if not isinstance(manifest['shots'], list) or not manifest['shots']:
        raise ValueError('shots must be a nonempty array')
    end = Decimal(0)
    for order, shot in enumerate(manifest['shots'], 1):
        for field in REQUIRED_SHOT_FIELDS:
            if not isinstance(shot[field], str) or not shot[field].strip():
                raise ValueError(f'Shot {order}: {field} must be a nonempty string')
        if isinstance(shot['seconds'], bool):
            raise ValueError(f'Shot {order}: invalid seconds')
        duration = Decimal(str(shot['seconds']))
        if not duration.is_finite() or duration <= 0 or duration % Decimal('0.1'):
            raise ValueError(f'Shot {order}: seconds must be positive, in tenths of a second')
        start, end = end, end + duration
        shot['code'] = f'S{order:02d}'
        shot['span'] = f'{timecode(start)}–{timecode(end)}'
        shot['image_path'] = resolve_image(shot.get('image'), path.parent, portrait=True)
        if shot['image_path'] is None and shot['status'] != '待绘':
            raise ValueError(f'Shot {order}: add an image or mark the status 待绘')
    manifest['total'] = timecode(end)
    manifest.setdefault('references', [])
    for ref in manifest['references']:
        if not isinstance(ref['title'], str) or not ref['title'].strip() or not ref.get('image'):
            raise ValueError('Each reference requires a title and image')
        ref['image_path'] = resolve_image(ref['image'], path.parent)
    return manifest


def open_rgb(path):
    with Image.open(path) as image:
        rgba = ImageOps.exif_transpose(image).convert('RGBA')
        backdrop = Image.new('RGBA', rgba.size, '#211a2c')
        return Image.alpha_composite(backdrop, rgba).convert('RGB')


def jpeg_url(path, limit=(720, 1280), preserve=False):
    if preserve:
        data = path.read_bytes()
    else:
        image = open_rgb(path)
        image.thumbnail(limit, RESAMPLE)
        stream = BytesIO()
        image.save(stream, 'JPEG', quality=87, optimize=True)
        data = stream.getvalue()
    return 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')


def make_overview(manifest, font_path, output):
    palette = {'background': '#171222', 'blank': '#271f35', 'text': '#f5ecf5', 'accent': '#efc08a'}
    font = lambda size: ImageFont.truetype(str(font_path), size)
    title_font, heading_font, small_font = font(58), font(22), font(18)
    columns, left, top, gap = 4, 30, 162, 16
    thumb_w, thumb_h, row_step = 258, 458, 523
    rows = (len(manifest['shots']) + columns - 1) // columns
    width = left * 2 + columns * thumb_w + (columns - 1) * gap
    height = top + rows * row_step + 20
    page = Image.new('RGB', (width, height), palette['background'])
    draw = ImageDraw.Draw(page)
    draw.text((left, 22), f'阿紫和小黄 · {manifest["episode"]}', font=heading_font, fill=palette['accent'])
    draw.text((left, 51), manifest['title'], font=title_font, fill=palette['text'])
    draw.text((left, 125), f'9:16  ·  {len(manifest["shots"])} 镜  ·  {manifest["total"]}',
              font=small_font, fill=palette['text'])
    for index, shot in enumerate(manifest['shots']):
        row, column = divmod(index, columns)
        x = left + column * (thumb_w + gap)
        y = top + row * row_step
        if shot['image_path'] is None:
            draw.rectangle((x, y, x+thumb_w, y+thumb_h), fill=palette['blank'])
            draw.text((x+thumb_w/2, y+thumb_h/2), '待绘', font=heading_font,
                      fill=palette['accent'], anchor='mm')
        else:
            frame = open_rgb(shot['image_path'])
            page.paste(ImageOps.fit(frame, (thumb_w, thumb_h), RESAMPLE), (x, y))
        draw.text((x, y+thumb_h+5), f'{shot["code"]}  {shot["span"]}',
                  font=small_font, fill=palette['accent'])
        full_title = shot['title']
        title = full_title
        while draw.textlength(title, font=small_font) > thumb_w:
            title = title[:-2] + '…' if title.endswith('…') else title[:-1] + '…'
        draw.text((x, y+thumb_h+28), title, font=small_font, fill=palette['text'])
    page.save(output, 'JPEG', quality=90, optimize=True, progressive=True)


def picture(path, title, asset_id, download_name, limit, is_overview=False):
    data = jpeg_url(path, limit, preserve=is_overview)
    return (f'<img id="{asset_id}" src="{data}" alt="{escape(title)}" loading="lazy">'
            f'<button type="button" data-asset="{asset_id}" data-name="{escape(download_name)}">'
            '下载 JPG</button>')


def safe_name(text):
    safe = re.sub(r'[^\w -]', '_', text).strip()[:70]
    return safe or '图片'


def make_html(manifest, overview, output):
    cards = []
    for shot in manifest['shots']:
        text = {k: escape(shot[k]) for k in REQUIRED_SHOT_FIELDS}
        code, span = shot['code'], shot['span']
        name = f'{code}_{safe_name(shot["title"])}.jpg'
        preview = ('<div class="blank">待绘</div>' if shot['image_path'] is None else
                   picture(shot['image_path'], shot['title'], code, name, (720, 1280)))
        cards.append(f'''<article class="shot"><figure>{preview}</figure><div>
<p class="tag">{code} · {span} · {text['status']}</p><h3>{text['title']}</h3>
<p class="lens">{text['lens']}</p><p>{text['action']}</p><p><b>画面与衔接</b> {text['continuity']}</p>
<p><b>声音</b> {text['sound']}</p></div></article>''')
    reference_cards = []
    for index, ref in enumerate(manifest['references'], 1):
        name = f'R{index:02d}_{safe_name(ref["title"])}.jpg'
        preview = picture(ref['image_path'], ref['title'], f'R{index:02d}', name, (850, 800))
        reference_cards.append(f'<article><h3>{escape(ref["title"])}</h3><figure>{preview}</figure></article>')
    title = escape(manifest['title'])
    episode = escape(manifest['episode'])
    references = (f'<section><h2>角色与场景参考</h2><div class="refs">{"".join(reference_cards)}</div></section>'
                  if reference_cards else '')
    overview_html = picture(overview, '整集分镜总览', 'overview', overview.name,
                            (1200, 3000), is_overview=True)
    page = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>阿紫和小黄 · {episode} · {title}</title><style>{STYLE}</style></head>
<body><header><p class="tag">阿紫和小黄 · {episode}</p><h1>{title}</h1>
<p>9:16 · {len(cards)} 镜 · {manifest["total"]}</p>
<details><summary>查看并下载分镜总览长图</summary><figure>{overview_html}</figure></details></header>
<main><h2>逐镜分镜</h2><div class="shots">{"".join(cards)}</div>{references}</main>
<script>{DOWNLOAD_SCRIPT}</script></body></html>'''
    output.write_text(page, encoding='utf-8')


STYLE = '''
*{box-sizing:border-box}body{margin:auto;max-width:1100px;padding:20px;background:#161021;color:#f5edf7;font:16px/1.55 "Microsoft YaHei UI",sans-serif}
header{padding:20px 0;border-bottom:1px solid #463653}.tag{color:#ddbee8;font-size:13px}h1{font-size:clamp(34px,7vw,60px)}h1,h3,p,figure{margin:0 0 6px}
h2{margin:22px 0 12px}.shots,.refs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
article{background:#251a32;border:1px solid #483653;border-radius:8px;padding:10px}.shot{display:grid;align-items:start;grid-template-columns:29% 1fr;gap:12px}
.shot p{font-size:13px}.lens,b{color:#ebc8dc}img{display:block;width:100%;height:auto;border-radius:4px}.blank{aspect-ratio:9/16;display:grid;place-items:center;background:#372948}
button{display:block;margin-top:6px;background:#382742;color:#fff2fb;border:1px solid #785b83;border-radius:5px;padding:5px 8px;cursor:pointer}
summary{margin:10px 0;color:#f4c488;cursor:pointer}details figure{max-width:700px}.refs img{max-height:330px;object-fit:contain}
@media(max-width:750px){.shots,.refs{grid-template-columns:1fr}.shot{grid-template-columns:27% 1fr}}
@media(max-width:440px){body{padding:12px}.shot{gap:8px;padding:8px}}
'''

DOWNLOAD_SCRIPT = '''
document.addEventListener('click', event => {
  const button = event.target.closest('button[data-asset]');
  if (!button) return;
  const preview = document.getElementById(button.dataset.asset).getAttribute('src');
  const bytes = Uint8Array.from(atob(preview.split(',')[1]), letter => letter.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], {type: 'image/jpeg'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = button.dataset.name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
});
'''


def choose_font(requested):
    if requested:
        return requested
    windows_font = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'msyh.ttc'
    if windows_font.is_file():
        return windows_font
    raise ValueError('Pass --font with a path to a font that supports Chinese')


def package(source, destination, font_path):
    manifest = read_manifest(source)
    slug = manifest['slug']
    html = destination / f'{slug}_分镜稿.html'
    overview = destination / f'{slug}_分镜总览.jpg'
    archive = destination / f'{slug}_分镜与图片.zip'
    for file in (html, overview, archive):
        if file.exists():
            raise FileExistsError(file)
    destination.mkdir(parents=True, exist_ok=True)
    make_overview(manifest, font_path, overview)
    make_html(manifest, overview, html)
    with ZipFile(archive, 'x', compression=ZIP_DEFLATED) as zip_file:
        zip_file.write(html, html.name)
        zip_file.write(overview, overview.name, compress_type=ZIP_STORED)
        for shot in manifest['shots']:
            path = shot['image_path']
            if path:
                name = f'{shot["code"]}_{safe_name(shot["title"])}{path.suffix.lower()}'
                zip_file.write(path, f'单镜图片/{name}', compress_type=ZIP_STORED)
        for index, ref in enumerate(manifest['references'], 1):
            path = ref['image_path']
            name = f'R{index:02d}_{safe_name(ref["title"])}{path.suffix.lower()}'
            zip_file.write(path, f'角色与场景参考/{name}', compress_type=ZIP_STORED)
    with ZipFile(archive) as zip_file:
        bad_member = zip_file.testzip()
        if bad_member:
            raise ValueError(f'ZIP integrity failure: {bad_member}')
    return html, overview, archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--font', type=Path)
    args = parser.parse_args()
    for file in package(args.source, args.destination, choose_font(args.font)):
        print(file)


if __name__ == '__main__':
    main()
