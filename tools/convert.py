#!/usr/bin/env python3
"""One-time conversion of the Duda export (source/duda_export.json) into clean
HTML content fragments in source/pages/<lang>/<key>.html.

After this step the fragments are the editable source of the web; the Duda
export is kept only for reference. Run:  python3 tools/convert.py
"""
import json, os, re, html
from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'source')
d = json.load(open(os.path.join(SRC, 'duda_export.json')))
imgmap = json.load(open(os.path.join(SRC, 'image_map.json')))
bgcfg = json.load(open(os.path.join(SRC, 'backgrounds.json')))

# ---------- page registry ----------
LANGS = {'en': '', 'cs': '/cs', 'de': '/de-at'}
PAGE_KEYS = ['home', 'about', 'specialities', 'our-services-for-employers', 'contact',
             'build-your-cv', 'blog', 'kitchen', 'reception', 'servis',
             'housekeeping-and-technician', 'privacy-policy', 'terms']

def duda_path(key, lang):
    pre = LANGS[lang]
    if key == 'home':
        return pre or '/'
    if key == 'terms':
        return '/terms---conditions' if lang == 'en' else pre + '/terms-conditions'
    return pre + '/' + key

def img_by_basename(name):
    """Resolve an original CDN file name (or URL) to an optimized file."""
    base = name.split('?')[0].split('/')[-1]
    norm = lambda s: re.sub(r'[^a-z0-9]', '', re.sub(r'-(\d+w|\d+h)(?=\.)', '', s.lower()).rsplit('.', 1)[0])
    nb = norm(base)
    for url, fn in imgmap.items():
        if norm(url.split('?')[0].split('/')[-1]) == nb:
            return fn
    return None

def img_url(u):
    if not u:
        return None
    u = u.strip()
    if u.startswith('//'):
        u = 'https:' + u
    if u in imgmap:
        return imgmap[u]
    return img_by_basename(u)

# ---------- inline cleaning ----------
ALLOWED = {'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'a', 'strong', 'b',
           'em', 'i', 'br', 'u', 'table', 'thead', 'tbody', 'tr', 'td', 'th', 'blockquote'}

def rewrite_href(h):
    if not h:
        return h
    h = h.strip()
    h = re.sub(r'^https?://(www\.)?northpeakstaffing\.com', '', h) or '/'
    if re.match(r'^https?://cv\.northpeakstaffing\.com/?$', h):
        return '/cv/'
    return h

def clean(node):
    """Return cleaned HTML string for node's children."""
    out = []
    for c in node.children:
        if isinstance(c, NavigableString):
            if c.__class__.__name__ in ('Comment',):
                continue
            out.append(html.escape(str(c), quote=False))
            continue
        if not isinstance(c, Tag):
            continue
        name = c.name.lower()
        if name in ('script', 'style', 'svg', 'noscript', 'iframe', 'video'):
            continue
        inner = clean(c)
        if name in ALLOWED:
            attrs = ''
            if name == 'a':
                href = rewrite_href(c.get('href', ''))
                if not href:
                    out.append(inner); continue
                attrs = f' href="{html.escape(href)}"'
                if href.startswith('http'):
                    attrs += ' target="_blank" rel="noopener"'
            cls = ' '.join(c.get('class', []))
            if 'text-align-center' in cls:
                attrs += ' class="tc"'
            elif 'text-align-right' in cls:
                attrs += ' class="tr"'
            if name == 'b':
                name = 'strong'
            if name == 'i':
                name = 'em'
            if name in ('p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li') and not re.sub(r'(<br>|\s|&nbsp;|​|﻿)', '', inner):
                continue
            if name == 'br':
                out.append('<br>'); continue
            out.append(f'<{name}{attrs}>{inner.strip()}</{name}>')
        else:
            out.append(inner)
    return ''.join(out)

# ---------- structure conversion ----------
def col_span(el):
    for c in el.get('class', []):
        m = re.match(r'large-(\d+)$', c)
        if m:
            return int(m.group(1))
    return 12

def bg_for(el_id, page_key, lang):
    bp = bgcfg['by_page']
    for k in (f'{page_key}:{LANGS[lang].strip("/") or "en"}', page_key):
        name = bp.get(k, {}).get(el_id)
        if name:
            return img_by_basename(name)
    return None

FONT_JUNK = set('Alata,Alice,Open Sans,Noto Sans,Bebas Neue,Great Vibes,Rock Salt,Exo,Belgrano,Overlock,Cinzel,Indie Flower,Staatliches,Roboto Slab,Lato,Noto Serif,Montserrat,Ubuntu,Rubik,Delius,Amiri'.split(','))

def guess_lang(text):
    t = text.lower()
    cs = len(re.findall(r'[ěščřžýáíéůú]', t))
    de = len(re.findall(r'\b(und|der|die|das|nicht|ist|mit|für|sind)\b', t)) + t.count('ß') * 3
    en = len(re.findall(r'\b(the|and|you|with|for|are|is)\b', t))
    best = max((cs * 3, 'cs'), (de, 'de'), (en, 'en'))
    return best[1]

def blog_index():
    """Titles, dates, teasers and thumbnails in the order of the original blog page."""
    body = d['pages']['/blog']['body'].split('\n')
    items, cur = [], None
    for ln in body:
        if ln.startswith('[BG] ') and cur is None:
            cur = {'img': img_url(ln[5:])}
        elif ln.startswith('### ') and cur is not None:
            cur['title'] = ln[4:].strip()
        elif cur is not None and 'title' in cur and re.match(r'^[A-Z][a-z]+ \d{1,2}, \d{4}$', ln.strip()):
            cur['date'] = ln.strip()
        elif cur is not None and 'date' in cur and 'teaser' not in cur and ln.strip() and not ln.startswith('['):
            cur['teaser'] = ln.strip(); items.append(cur); cur = None
    return items

class Ctx:
    def __init__(self, page_key, lang):
        self.page_key, self.lang = page_key, lang
        self.used_imgs = set()

def widget(el, ctx):
    """Convert a widget/non-structural element."""
    cls = ' '.join(el.get('class', []))
    if el.name == 'a' and 'dmButtonLink' in cls:
        txt = el.get_text(' ', strip=True)
        href = rewrite_href(el.get('href', ''))
        if not txt or txt.lower() == 'button' or not href or href.startswith('javascript'):
            return ''
        ext = ' target="_blank" rel="noopener"' if href.startswith('http') else ''
        return f'<p class="btns"><a class="btn" href="{html.escape(href)}"{ext}>{html.escape(txt)}</a></p>'
    if 'dmPhotoGallery' in cls:
        cards = []
        for th in el.select('.photoGalleryThumbs'):
            im = th.find('img')
            src = img_url((im.get('data-src') or im.get('src')) if im else None)
            if src:
                ctx.used_imgs.add(src)
            title = th.select_one('.caption-title')
            text = th.select_one('.caption-text')
            btn = th.select_one('a.caption-button')
            href = rewrite_href(btn.get('href', '')) if btn else ''
            alt = html.escape(im.get('alt', '') if im else '')
            inner = f'<img src="/assets/img/{src}" alt="{alt}" loading="lazy">' if src else ''
            body = ''
            if title and title.get_text(strip=True):
                body += f'<h3>{html.escape(title.get_text(" ", strip=True))}</h3>'
            if text:
                body += clean(text)
            tag_open = f'<a class="gcard" href="{html.escape(href)}"' + (' target="_blank" rel="noopener"' if href.startswith('http') else '') + '>' if href else '<div class="gcard">'
            tag_close = '</a>' if href else '</div>'
            cards.append(f'{tag_open}{inner}<div class="gbd">{body}</div>{tag_close}')
        return f'<div class="gallery">{"".join(cards)}</div>'
    if 'dmNewParagraph' in cls and FONT_JUNK.issuperset({t.strip() for t in el.stripped_strings}):
        return ''
    if 'dmNewParagraph' in cls or el.name in ('p', 'h1', 'h2', 'h3', 'h4', 'ul', 'ol'):
        if el.name in ('p', 'h1', 'h2', 'h3', 'h4', 'ul', 'ol'):
            wrap = BeautifulSoup('<div></div>', 'lxml').div
            wrap.append(el.__copy__())
            return clean(wrap)
        return clean(el)
    if 'dmDivider' in cls or 'dmDividerWrapper' in cls:
        return '<hr>'
    if any(k in cls for k in ('dmShare', 'dmSocial', 'postArticle', 'dmBlogSearch', 'dmSpacer',
                               'videobgwrapper', 'bgExtraLayerOverlay', 'dmPopup')):
        if 'postArticle' in cls:
            return '<!--BLOGLIST-->'
        return ''
    if el.find(class_='postArticle') or el.find(class_='dmBlogSearch'):
        return '<!--BLOGLIST-->'
    imgs = el.find_all('img') if el.name != 'img' else [el]
    if imgs and not el.find(class_='dmNewParagraph'):
        res = []
        for im in imgs:
            src = img_url(im.get('data-src') or im.get('src'))
            if not src or src in ctx.used_imgs or src.endswith('nobgcolor.svg'):
                continue
            ctx.used_imgs.add(src)
            alt = html.escape(im.get('alt', '') or '')
            res.append(f'<figure class="img"><img src="/assets/img/{src}" alt="{alt}" loading="lazy"></figure>')
        return ''.join(res)
    # generic container: recurse
    return ''.join(node(c, ctx) for c in el.find_all(recursive=False))

def node(el, ctx):
    if not isinstance(el, Tag):
        return ''
    cls = el.get('class', [])
    if 'dmRespRow' in cls:
        return row(el, ctx, nested=True)
    if 'dmRespColsWrapper' in cls:
        return ''.join(node(c, ctx) for c in el.find_all(recursive=False))
    return widget(el, ctx)

def row(el, ctx, nested=False):
    rid = el.get('id', '')
    bg = bg_for(rid, ctx.page_key, ctx.lang)
    dark = bgcfg['dark'].get(rid)
    cols = []
    wrapper = el.find(class_='dmRespColsWrapper', recursive=False) or el
    for col in wrapper.find_all(class_='dmRespCol', recursive=False):
        cid = col.get('id', '')
        cbg = bg_for(cid, ctx.page_key, ctx.lang)
        inner = ''.join(node(c, ctx) for c in col.find_all(recursive=False))
        span = col_span(col)
        if cbg and cbg not in ctx.used_imgs and not re.search(r'<img', inner):
            ctx.used_imgs.add(cbg)
            klass = 'col media' if not re.sub(r'<[^>]+>|\s', '', inner) else 'col has-bg'
            cols.append(f'<div class="{klass} s{span}" style="--bg:url(/assets/img/{cbg})">{inner}</div>')
        elif inner.strip():
            cols.append(f'<div class="col s{span}">{inner}</div>')
    body = ''.join(cols)
    if not body and not bg:
        return ''
    if nested:
        return f'<div class="grid">{body}</div>'
    klass = ['sec']
    style = ''
    if bg:
        ctx.used_imgs.add(bg)
        klass.append('band')
        style = f' style="--bg:url(/assets/img/{bg})"'
    elif dark:
        klass.append('dark')
    if not body:
        klass.append('spacer-img')
    return f'<section class="{" ".join(klass)}"{style}><div class="wrap"><div class="grid">{body}</div></div></section>'

def convert(raw_html, page_key, lang):
    soup = BeautifulSoup(raw_html, 'lxml')
    ctx = Ctx(page_key, lang)
    wrapper = soup.find(class_='dmRespRowsWrapper') or soup.body
    parts = []
    for r in wrapper.find_all(class_='dmRespRow', recursive=False):
        parts.append(row(r, ctx))
    out = '\n'.join(p for p in parts if p)
    # collapse multiple blog list markers into one
    out = re.sub(r'(<!--BLOGLIST-->)+', '<!--BLOGLIST-->', out)
    return out

def main():
    import sys
    if os.path.exists(os.path.join(SRC, 'meta.json')) and '--force' not in sys.argv:
        sys.exit('source/meta.json already exists – the content has been edited since the conversion. '
                 'Re-running would overwrite it. Use --force only if you really want to start over.')
    pages_dir = os.path.join(SRC, 'pages')
    meta = {'pages': {}, 'posts': {}}
    for lang in LANGS:
        os.makedirs(os.path.join(pages_dir, lang), exist_ok=True)
        for key in PAGE_KEYS:
            p = duda_path(key, lang)
            raw = d['raw'].get(p)
            if not raw:
                print('missing', p); continue
            html_out = convert(raw['html'], key, lang)
            open(os.path.join(pages_dir, lang, key + '.html'), 'w').write(html_out + '\n')
            pg = d['pages'][p]
            meta['pages'].setdefault(key, {})[lang] = {'path': p, 'title': pg['title'], 'desc': pg['desc'],
                                                      'og': img_url(pg.get('ogimg'))}
    # blog posts (single language each)
    os.makedirs(os.path.join(pages_dir, 'posts'), exist_ok=True)
    known = {duda_path(k, l) for k in PAGE_KEYS for l in LANGS}
    for p, raw in d['raw'].items():
        if p in known:
            continue
        slug = p.strip('/')
        pbody = d['pages'][p]['body']
        lines = [l for l in pbody.split('\n') if not l.startswith('[')]
        lang = guess_lang('\n'.join(lines[:40]))
        mdate = re.search(r'•\s*([A-Z][a-z]+ \d{1,2}, \d{4})', pbody)
        mtitle = re.search(r'^#{1,3} (.+)$', pbody, re.M)
        html_out = convert(raw['html'], 'post', lang)
        open(os.path.join(pages_dir, 'posts', slug + '.html'), 'w').write(html_out + '\n')
        pg = d['pages'][p]
        meta['posts'][slug] = {'path': p, 'title': pg['title'], 'desc': pg['desc'], 'lang': lang,
                               'date': mdate.group(1) if mdate else '', 'og': img_url(pg.get('ogimg')),
                               'list_title': mtitle.group(1).strip() if mtitle else pg['title'], 'teaser': pg['desc']}
    import datetime
    idx = blog_index()
    norm = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
    for slug, m in meta['posts'].items():
        for i, it in enumerate(idx):
            if norm(it['title'])[:25] and norm(it['title'])[:25] in norm(m['title'] + ' ' + slug.replace('-', '')) or norm(slug)[:20] == norm(it['title'])[:20]:
                m.update({'order': i, 'teaser': it.get('teaser', m['teaser']), 'thumb': it.get('img'), 'list_title': it['title']})
                break
    for m in meta['posts'].values():
        m.setdefault('thumb', m.get('og'))
        try:
            m['iso'] = datetime.datetime.strptime(m['date'], '%B %d, %Y').date().isoformat()
        except Exception:
            m['iso'] = ''
    json.dump(meta, open(os.path.join(SRC, 'meta.json'), 'w'), indent=1, ensure_ascii=False)
    print('pages', sum(len(v) for v in meta['pages'].values()), 'posts', len(meta['posts']))

if __name__ == '__main__':
    main()
