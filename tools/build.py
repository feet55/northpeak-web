#!/usr/bin/env python3
"""Build the static site from source/ into site/.

    python3 tools/build.py            # production build (indexable)
    python3 tools/build.py --staging  # adds noindex everywhere

Content lives in source/pages/<lang>/<key>.html (plain HTML fragments),
page titles/descriptions in source/meta.json, UI texts in source/i18n.json.
"""
import json, os, re, shutil, sys, html, datetime
from jinja2 import Environment, BaseLoader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'source')
OUT = os.path.join(ROOT, 'site')
STAGING = '--staging' in sys.argv
BASE_URL = 'https://www.northpeakstaffing.com'
FORM_URL = 'https://script.google.com/macros/s/AKfycbyrjIbV1wkBPCJUDKGUu6ib9KL4W5V4gwxYq515mTl3LOmVzZjBxVzImUuaUEIsB83Q/exec'

meta = json.load(open(os.path.join(SRC, 'meta.json')))
i18n = json.load(open(os.path.join(SRC, 'i18n.json')))
LANGS = ['en', 'cs', 'de']

def page_path(key, lang):
    pre = i18n[lang]['prefix']
    if key == 'home':
        return pre + '/' if pre else '/'
    if key == 'terms':
        return '/terms---conditions' if lang == 'en' else pre + '/terms-conditions'
    if key == 'cv':
        return '/cv/'
    return f'{pre}/{key}'

SOCIAL = [
    ('Instagram', 'https://instagram.com/northpeak_staffing', 'M12 2.2c3.2 0 3.6 0 4.8.1 3.3.1 4.8 1.7 4.9 4.9.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 3.2-1.7 4.8-4.9 4.9-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-3.3-.1-4.8-1.7-4.9-4.9C2.2 15.6 2.2 15.2 2.2 12s0-3.6.1-4.8C2.4 3.9 3.9 2.4 7.2 2.3 8.4 2.2 8.8 2.2 12 2.2zM12 0C8.7 0 8.3 0 7.1.1 2.7.3.3 2.7.1 7.1 0 8.3 0 8.7 0 12s0 3.7.1 4.9c.2 4.4 2.6 6.8 7 7C8.3 24 8.7 24 12 24s3.7 0 4.9-.1c4.4-.2 6.8-2.6 7-7 .1-1.2.1-1.6.1-4.9s0-3.7-.1-4.9c-.2-4.4-2.6-6.8-7-7C15.7 0 15.3 0 12 0zm0 5.8a6.2 6.2 0 1 0 0 12.4 6.2 6.2 0 0 0 0-12.4zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.4-11.8a1.4 1.4 0 1 0 0 2.9 1.4 1.4 0 0 0 0-2.9z'),
    ('Facebook', 'https://www.facebook.com/profile.php?id=61577902821020', 'M24 12.07C24 5.4 18.63 0 12 0S0 5.4 0 12.07C0 18.1 4.39 23.1 10.13 24v-8.44H7.08v-3.49h3.04V9.41c0-3.02 1.8-4.7 4.54-4.7 1.31 0 2.68.24 2.68.24v2.97h-1.5c-1.5 0-1.96.93-1.96 1.89v2.26h3.33l-.53 3.49h-2.8V24C19.62 23.1 24 18.1 24 12.07z'),
    ('LinkedIn', 'https://www.linkedin.com/company/107560122', 'M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z'),
    ('WhatsApp', 'https://wa.me/420773233229', 'M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.26-.46-2.4-1.48-.89-.79-1.49-1.77-1.66-2.07-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.62-.92-2.22-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48s1.07 2.88 1.21 3.08c.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.63.71.23 1.36.2 1.87.12.57-.09 1.76-.72 2.01-1.41.25-.7.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35zM12.05 21.8h-.01a9.8 9.8 0 0 1-4.99-1.37l-.36-.21-3.71.97.99-3.62-.23-.37a9.8 9.8 0 1 1 8.31 4.6zM20.4 3.6A11.8 11.8 0 0 0 1.82 17.82L.1 24l6.33-1.66a11.8 11.8 0 0 0 5.62 1.43h.01c6.51 0 11.81-5.3 11.81-11.81 0-3.16-1.23-6.12-3.47-8.36z'),
]

TPL = r"""<!DOCTYPE html>
<html lang="{{ t.html_lang }}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }}</title>
<meta name="description" content="{{ desc }}">
{% if staging %}<meta name="robots" content="noindex, nofollow">{% endif %}
<link rel="canonical" href="{{ base }}{{ path }}">
{% for l, p in alternates %}<link rel="alternate" hreflang="{{ l }}" href="{{ base }}{{ p }}">
{% endfor %}<meta property="og:title" content="{{ title }}">
<meta property="og:description" content="{{ desc }}">
<meta property="og:type" content="{{ 'article' if post else 'website' }}">
<meta property="og:url" content="{{ base }}{{ path }}">
{% if og %}<meta property="og:image" content="{{ base }}/assets/img/{{ og }}">{% endif %}
<link rel="icon" href="/assets/img/symbol.webp" type="image/webp">
<link rel="preload" href="/assets/fonts/alice-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/site.css?v={{ ver }}">
</head>
<body class="pg-{{ key }}{% if legal %} legal{% endif %}">
<a class="skip" href="#main">{{ t.skip }}</a>
<header class="hdr"><div class="in">
  <a class="logo" href="{{ home }}" aria-label="NorthPeak Staffing"><img src="/assets/img/nobgcolor.svg" alt="NorthPeak Staffing – We grow together" width="101" height="64"></a>
  <button class="burger" aria-expanded="false" aria-controls="nav">☰ {{ t.menu }}</button>
  <nav class="nav" id="nav">
    {% for k, label in t.nav %}<a href="{{ link(k) }}"{% if k == key %} aria-current="page"{% endif %}>{{ label }}</a>
    {% endfor %}<a class="cta" href="{{ link('request') }}"{% if key == 'request' %} aria-current="page"{% endif %}>{{ t.cta }}</a>
    <span class="langs">{% for l, href in switch %}<a href="{{ href }}" hreflang="{{ L[l].html_lang }}" lang="{{ L[l].html_lang }}" title="{{ L[l].lang_name }}"{% if l == lang %} aria-current="true"{% endif %}>{{ 'de' if l == 'de' else l }}</a>{% endfor %}</span>
  </nav>
</div></header>
<main id="main">
{{ body }}
</main>
<footer class="ftr"><div class="wrap">
  <div class="cols">
    <div class="brand">
      <img src="/assets/img/nobgcolor.svg" alt="NorthPeak Staffing" width="111" height="70" loading="lazy">
      <div><strong style="color:#fff">NorthPeak Staffing s.r.o.</strong><br>{{ t.company_reg }}<br>{{ t.company_id }}<br>{{ t.address }}</div>
    </div>
    <div>
      <h4>NorthPeak</h4>
      <ul>{% for k, label in t.footer_links %}<li><a href="{{ link(k) }}">{{ label }}</a></li>{% endfor %}</ul>
    </div>
    <div>
      <h4>{{ t.follow }}</h4>
      <ul>
        <li><a href="tel:+420773233229">+420 773 233 229</a></li>
        <li><a href="mailto:info@northpeakstaffing.com">info@northpeakstaffing.com</a></li>
      </ul>
      <div class="social">{% for name, href, path in social %}<a href="{{ href }}" target="_blank" rel="noopener" aria-label="{{ name }}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{{ path }}"/></svg></a>{% endfor %}</div>
    </div>
  </div>
  <div class="bottom"><span>© {{ year }} NorthPeak Staffing s.r.o. {{ t.all_rights }}</span><span>We grow together</span></div>
</div></footer>
<script>
(function(){var b=document.querySelector('.burger'),n=document.getElementById('nav');
b&&b.addEventListener('click',function(){var o=n.classList.toggle('open');b.setAttribute('aria-expanded',o)});})();
</script>
</body>
</html>
"""

env = Environment(loader=BaseLoader(), autoescape=False)
tpl = env.from_string(TPL)
VER = datetime.datetime.utcnow().strftime('%Y%m%d%H%M')

def esc(s):
    return html.escape(s or '', quote=True)

def write(path, content):
    fp = OUT + (path if path.endswith('/') else path + '/') + 'index.html'
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, 'w').write(content)

def post_cards(lang, exclude=None, limit=None):
    t = i18n[lang]
    posts = sorted(meta['posts'].items(), key=lambda kv: kv[1].get('iso', ''), reverse=True)
    cards = []
    for slug, m in posts:
        if slug == exclude:
            continue
        thumb = m.get('thumb') or m.get('og') or ''
        badge = {'cs': 'CZ', 'de': 'DE', 'en': 'EN'}[m['lang']]
        cards.append(
            f'<a class="card" href="/{slug}"><div class="ph" style="background-image:url(/assets/img/{thumb})"></div>'
            f'<div class="bd"><div class="meta"><span class="badge">{badge}</span>{esc(m.get("date", ""))}</div>'
            f'<h3>{esc(m.get("list_title") or m["title"])}</h3><p>{esc(m.get("teaser") or m["desc"])}</p>'
            f'<span class="more">{t["read_more"]} →</span></div></a>')
        if limit and len(cards) >= limit:
            break
    return '<div class="posts">' + ''.join(cards) + '</div>'

def render(key, lang, body, title, desc, path, og=None, alternates=None, switch=None, post=False, legal=False):
    t = i18n[lang]
    link = lambda k: page_path(k, lang)
    return tpl.render(t=t, L=i18n, lang=lang, key=key, body=body, title=esc(title), desc=esc(desc), path=path,
                      og=og, alternates=alternates or [], switch=switch or [], post=post, legal=legal,
                      link=link, home=link('home'), social=SOCIAL, staging=STAGING, base=BASE_URL, ver=VER,
                      year=datetime.date.today().year)

def fragment(lang, key):
    return open(os.path.join(SRC, 'pages', lang, key + '.html')).read()

def fix_links(body, lang):
    pre = i18n[lang]['prefix']
    # internal links to other languages' pages keep their own prefix; plain links stay as they are
    body = body.replace('href="http://cv.northpeakstaffing.com"', 'href="/cv/"')
    return body

def build():
    if os.path.isdir(OUT):
        for name in os.listdir(OUT):
            if name in ('assets',):
                continue
            p = os.path.join(OUT, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    # assets
    shutil.copytree(os.path.join(SRC, 'assets', 'css'), os.path.join(OUT, 'assets', 'css'), dirs_exist_ok=True)
    urls = []
    LEGAL = {'privacy-policy', 'terms'}
    keys = list(meta['pages'].keys()) + ['request']
    for key in keys:
        for lang in LANGS:
            t = i18n[lang]
            path = page_path(key, lang)
            alternates = [(i18n[l]['html_lang'].lower() if l != 'de' else 'de-at', page_path(key, l)) for l in LANGS]
            alternates.append(('x-default', page_path(key, 'en')))
            switch = [(l, page_path(key, l)) for l in LANGS]
            if key == 'request':
                body = (f'<section class="req-intro"><div class="wrap"><h1>{t["request_h1"]}</h1><p>{t["request_intro"]}</p></div></section>'
                        f'<iframe class="req-frame" src="{FORM_URL}" title="{t["request_title"]}" loading="eager" allow="clipboard-write"></iframe>'
                        f'<div class="wrap req-alt"><a href="{FORM_URL}" target="_blank" rel="noopener">{t["request_open"]} ↗</a></div>')
                html_out = render(key, lang, body, f'{t["request_title"]} | NorthPeak Staffing', t['request_desc'], path,
                                  og='offering-2.webp', alternates=alternates, switch=switch)
            else:
                m = meta['pages'][key][lang]
                body = fix_links(fragment(lang, key), lang)
                if key == 'blog':
                    body = body.replace('<!--BLOGLIST-->', post_cards(lang))
                    if 'class="posts"' not in body:
                        body += f'<section class="sec"><div class="wrap">{post_cards(lang)}</div></section>'
                if key == 'our-services-for-employers':
                    body = re.sub(r'href="mailto:info@northpeakstaffing\.com"', f'href="{page_path("request", lang)}"', body)
                html_out = render(key, lang, body, m['title'], m['desc'], path, og=m.get('og'),
                                  alternates=alternates, switch=switch, legal=key in LEGAL)
            write(path, html_out)
            urls.append(path)
    # blog posts
    for slug, m in meta['posts'].items():
        lang = m['lang']
        t = i18n[lang]
        raw = open(os.path.join(SRC, 'pages', 'posts', slug + '.html')).read()
        secs = re.findall(r'<section.*?</section>', raw, flags=re.S)
        hero_bg = None
        content = []
        for s in secs:
            mbg = re.search(r'--bg:url\(/assets/img/([^)]+)\)', s)
            if 'spacer-img' in s and mbg and hero_bg is None:
                hero_bg = mbg.group(1); continue
            txt = re.sub(r'<[^>]+>', '', s)
            if '•' in txt and len(txt) < 300:
                continue  # title + author line (rendered by template)
            if not re.sub(r'\s', '', txt) and '<figure' in s:
                continue  # related posts thumbnails
            s = re.sub(r'<div class="grid"><div class="col s12"><p>(Newer Post|Older Post)[^<]*</p></div></div>', '', s)
            s = re.sub(r'<p>(&lt;\s*)?(Newer|Older) Post( &gt;)?</p>', '', s)
            content.append(s)
        hero_img = m.get('thumb') or hero_bg
        hero = (f'<section class="sec band post-hero" style="--bg:url(/assets/img/{hero_img})"><div class="wrap">'
                f'<p class="meta">{t["by"]} Vojtech Machula · {esc(m.get("date", ""))}</p>'
                f'<h1>{esc(m.get("list_title") or m["title"])}</h1></div></section>')
        body = hero + '<div class="article">' + '\n'.join(content) + '</div>'
        body += (f'<section class="sec"><div class="wrap"><h2>{t["more_posts"]}</h2>{post_cards(lang, exclude=slug, limit=3)}'
                 f'<p style="margin-top:24px"><a class="back" href="{page_path("blog", lang)}">← {t["back_blog"]}</a></p></div></section>')
        path = '/' + slug
        switch = [(l, page_path('blog', l) if l != lang else path) for l in LANGS]
        html_out = render('post', lang, body, m['title'], m['desc'], path, og=m.get('og') or hero_img,
                          alternates=[], switch=switch, post=True)
        write(path, html_out)
        urls.append(path)
    # sitemap + robots + .htaccess
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sm.append(f'<url><loc>{BASE_URL}{u}</loc></url>')
    sm.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    robots = 'User-agent: *\nDisallow: /\n' if STAGING else f'User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n'
    open(os.path.join(OUT, 'robots.txt'), 'w').write(robots)
    shutil.copy(os.path.join(SRC, 'htaccess'), os.path.join(OUT, '.htaccess'))
    shutil.copy(os.path.join(SRC, '404.html'), os.path.join(OUT, '404.html'))
    print('built', len(urls), 'pages', 'STAGING' if STAGING else 'PROD')

if __name__ == '__main__':
    build()
