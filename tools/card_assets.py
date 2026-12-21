"""One-off image prep for digital business cards (/vojtech, /michal).
Usage: python3 tools/card_assets.py <slug> <cutout.png> <source-photo>"""
import sys, os
from PIL import Image, ImageFilter
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, 'site', 'assets', 'img'); OUT = os.path.join(ROOT, 'site', 'assets', 'card')
os.makedirs(OUT, exist_ok=True)

def backgrounds():
    for name, src, box in [('summer', 'alpine-lake-clouds.webp', None), ('winter', 'lech-village-winter.webp', None)]:
        im = Image.open(os.path.join(IMG, src)).convert('RGB')
        w, h = im.size; tw = int(h * 0.75)          # 3:4 portrait crop
        x = {'summer': int(w * 0.30), 'winter': int(w * 0.38)}[name]
        x = max(0, min(w - tw, x))
        im = im.crop((x, 0, x + tw, h)).resize((900, 1200), Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.2))
        im.save(os.path.join(OUT, f'bg-{name}.webp'), quality=78)
        im.resize((1200, 1600)).save(os.path.join('/tmp', f'_bg-{name}.png'))  # used for OG composition only

def person(slug, cut_path, photo_path):
    c = Image.open(cut_path).convert('RGBA')
    a = np.array(c).astype(np.float32)
    # soften the light fringe left by the snowy background: shrink alpha 1px and darken semi-transparent edge
    alpha = Image.fromarray(a[:, :, 3].astype(np.uint8)).filter(ImageFilter.MinFilter(3))
    al = np.array(alpha).astype(np.float32)
    edge = (al > 0) & (al < 250)
    a[:, :, :3][edge] *= 0.82
    a[:, :, 3] = al
    c = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    h = 1100; c = c.resize((int(c.width * h / c.height), h), Image.LANCZOS)
    c.save(os.path.join(OUT, f'{slug}.webp'), quality=86, method=6)
    # contact photo (square, head and shoulders, natural background)
    p = Image.open(photo_path).convert('RGB')
    return c, p

def contact_photo(slug, photo_path, box):
    p = Image.open(photo_path).convert('RGB').crop(box).resize((480, 480), Image.LANCZOS)
    p.save(os.path.join(OUT, f'{slug}-contact.jpg'), quality=82)

def og(slug, cut, season='winter'):
    bg = Image.open(os.path.join('/tmp', f'_bg-{season}.png')).convert('RGB')
    W, H = 1200, 630
    bg = bg.crop((0, 300, 1200, 930))
    navy = Image.new('RGB', (W, H), (10, 30, 48))
    mask = Image.linear_gradient('L').rotate(90).resize((W, H))  # left dark -> right clear
    bg = Image.composite(bg, navy, mask)
    p = cut.copy(); ph = 600; p = p.resize((int(p.width * ph / p.height), ph), Image.LANCZOS)
    bg.paste(p, (W - p.width - 90, H - ph), p)
    logo = Image.open(os.path.join(IMG, 'white-logo-no-background.webp')).convert('RGBA')
    lw = 300; logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    bg.paste(logo, (70, (H - logo.height) // 2), logo)
    bg.save(os.path.join(ROOT, 'site', 'assets', 'card', f'{slug}-og.jpg'), quality=84)

if __name__ == '__main__':
    slug, cut_path, photo_path = sys.argv[1:4]
    box = tuple(int(v) for v in sys.argv[4].split(',')) if len(sys.argv) > 4 else None
    backgrounds()
    cut, _ = person(slug, cut_path, photo_path)
    if box: contact_photo(slug, photo_path, box)
    og(slug, cut)
    print('ok', slug)
