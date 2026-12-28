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
    if key.startswith('#'):
        return (pre + '/' if pre else '/') + key
    return f'{pre}/{key}'

SOCIAL = [
    ('Instagram', 'https://instagram.com/northpeak_staffing', 'M12 2.2c3.2 0 3.6 0 4.8.1 3.3.1 4.8 1.7 4.9 4.9.1 1.3.1 1.6.1 4.8s0 3.6-.1 4.8c-.1 3.2-1.7 4.8-4.9 4.9-1.3.1-1.6.1-4.8.1s-3.6 0-4.8-.1c-3.3-.1-4.8-1.7-4.9-4.9C2.2 15.6 2.2 15.2 2.2 12s0-3.6.1-4.8C2.4 3.9 3.9 2.4 7.2 2.3 8.4 2.2 8.8 2.2 12 2.2zM12 0C8.7 0 8.3 0 7.1.1 2.7.3.3 2.7.1 7.1 0 8.3 0 8.7 0 12s0 3.7.1 4.9c.2 4.4 2.6 6.8 7 7C8.3 24 8.7 24 12 24s3.7 0 4.9-.1c4.4-.2 6.8-2.6 7-7 .1-1.2.1-1.6.1-4.9s0-3.7-.1-4.9c-.2-4.4-2.6-6.8-7-7C15.7 0 15.3 0 12 0zm0 5.8a6.2 6.2 0 1 0 0 12.4 6.2 6.2 0 0 0 0-12.4zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.4-11.8a1.4 1.4 0 1 0 0 2.9 1.4 1.4 0 0 0 0-2.9z'),
    ('Facebook', 'https://www.facebook.com/profile.php?id=61577902821020', 'M24 12.07C24 5.4 18.63 0 12 0S0 5.4 0 12.07C0 18.1 4.39 23.1 10.13 24v-8.44H7.08v-3.49h3.04V9.41c0-3.02 1.8-4.7 4.54-4.7 1.31 0 2.68.24 2.68.24v2.97h-1.5c-1.5 0-1.96.93-1.96 1.89v2.26h3.33l-.53 3.49h-2.8V24C19.62 23.1 24 18.1 24 12.07z'),
    ('LinkedIn', 'https://www.linkedin.com/company/107560122', 'M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z'),
    ('WhatsApp', 'https://wa.me/420773233229', 'M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.26-.46-2.4-1.48-.89-.79-1.49-1.77-1.66-2.07-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.62-.92-2.22-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48s1.07 2.88 1.21 3.08c.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.63.71.23 1.36.2 1.87.12.57-.09 1.76-.72 2.01-1.41.25-.7.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35zM12.05 21.8h-.01a9.8 9.8 0 0 1-4.99-1.37l-.36-.21-3.71.97.99-3.62-.23-.37a9.8 9.8 0 1 1 8.31 4.6zM20.4 3.6A11.8 11.8 0 0 0 1.82 17.82L.1 24l6.33-1.66a11.8 11.8 0 0 0 5.62 1.43h.01c6.51 0 11.81-5.3 11.81-11.81 0-3.16-1.23-6.12-3.47-8.36z'),
]


from jinja2 import FileSystemLoader
env = Environment(loader=FileSystemLoader(os.path.join(SRC, 'templates')), autoescape=False)
tpl = env.get_template('base.html')
home_tpl = env.get_template('home.html')
HOME = json.load(open(os.path.join(SRC, 'home.json')))
VER = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d%H%M')

SOCIAL_ORDER = ['Facebook', 'WhatsApp', 'Instagram', 'LinkedIn']
SOCIAL = sorted([x for x in SOCIAL if x[0] in SOCIAL_ORDER], key=lambda x: SOCIAL_ORDER.index(x[0]))

OG_DIR = os.path.join(OUT, 'assets', 'og')

def og_image(name):
    """1200x630 JPG for social sharing, generated from the page image."""
    if not name or 'logo' in name or 'symbol' in name:
        name = HOME['images']['hero']
    base = os.path.splitext(name)[0] + '.jpg'
    dst = os.path.join(OG_DIR, base)
    if not os.path.exists(dst):
        from PIL import Image
        os.makedirs(OG_DIR, exist_ok=True)
        im = Image.open(os.path.join(OUT, 'assets', 'img', name)).convert('RGB')
        w, h = im.size; r = 1200 / 630
        if w / h > r:
            nw = int(h * r); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w / r); top = 0 if name.startswith('cv-') else int((h - nh) * (0.45 if h > w else 0.3)); im = im.crop((0, top, w, top + nh))
        im.resize((1200, 630), Image.LANCZOS).save(dst, quality=82, optimize=True, progressive=True)
    return '/assets/og/' + base

MONTHS = {'cs': ['ledna', 'února', 'března', 'dubna', 'května', 'června', 'července', 'srpna', 'září', 'října', 'listopadu', 'prosince'],
          'de': ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'],
          'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}

def fmt_date(m, lang):
    if str(m.get('iso', '')).startswith('__'):
        return '__DATE__'
    iso = (m.get('iso') or '')[:10]
    if not iso:
        return m.get('date', '')
    y, mo, d = (int(x) for x in iso.split('-'))
    if lang == 'cs':
        return f'{d}. {MONTHS["cs"][mo - 1]} {y}'
    if lang == 'de':
        return f'{d}. {MONTHS["de"][mo - 1]} {y}'
    return f'{MONTHS["en"][mo - 1]} {d}, {y}'

def esc(s):
    return html.escape(s or '', quote=True)

def write(path, content):
    fp = OUT + (path if path.endswith('/') else path + '/') + 'index.html'
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, 'w').write(content)

def sorted_posts(lang):
    posts = sorted(meta['posts'].items(), key=lambda kv: kv[1].get('iso', ''), reverse=True)
    return [p for p in posts if p[1]['lang'] == lang] + [p for p in posts if p[1]['lang'] != lang]

def post_cards(lang, exclude=None, limit=None, only=None):
    t = i18n[lang]
    posts = sorted_posts(lang)
    if only == 'same':
        posts = [p for p in posts if p[1]['lang'] == lang]
    elif only == 'other':
        have = {m.get('group') for _, m in posts if m['lang'] == lang and m.get('group')}
        posts = [p for p in posts if p[1]['lang'] != lang and not (p[1].get('group') and p[1]['group'] in have)]
        seen = set(); dedup = []
        for p in sorted(posts, key=lambda x: x[1]['lang'] != 'en'):
            g = p[1].get('group')
            if g and g in seen:
                continue
            seen.add(g); dedup.append(p)
        posts = [p for p in posts if p in dedup]
    cards = []
    for slug, m in posts:
        if slug == exclude:
            continue
        cards.append(card_html(slug, m, lang))
        if limit and len(cards) >= limit:
            break
    return '<div class="posts">' + ''.join(cards) + '</div>'

BADGE = {'cs': 'CZ', 'de': 'DE', 'en': 'EN'}

def card_html(slug, m, lang):
    """One blog card. The admin (PHP) fills the same markup from _tpl/card.<lang>.html."""
    t = i18n[lang]
    thumb = m.get('thumb') or m.get('og') or ''
    title = esc(m.get('list_title') or m['title'])
    return (f'<a class="card" href="/{slug}"><div class="ph" role="img" aria-label="{title}" style="background-image:url(/assets/img/{thumb})"></div>'
            f'<div class="bd"><div class="meta"><span class="badge">{BADGE.get(m["lang"], m["lang"])}</span>{esc(fmt_date(m, lang))}</div>'
            f'<h3>{title}</h3><p>{esc(m.get("teaser") or m["desc"])}</p>'
            f'<span class="more">{t["read_more"]} →</span></div></a>')

def home_card(p, cat, lang):
    t = i18n[lang]
    return (f'<a href="/{p["slug"]}" class="reveal group flex flex-col overflow-hidden rounded-3xl border border-borderSubtle bg-white shadow-card transition hover:-translate-y-1 hover:shadow-elevated">'
            f'<div class="aspect-[16/10] overflow-hidden"><img src="/assets/img/{p["thumb"]}" alt="{esc(p["title"])}" loading="lazy" class="h-full w-full object-cover transition duration-700 group-hover:scale-105"></div>'
            f'<div class="flex flex-1 flex-col p-6"><div class="flex items-center gap-2 text-xs font-semibold"><span class="rounded-md bg-copper-soft px-2 py-1 text-copper">{p["badge"]}</span>'
            f'<span class="uppercase tracking-wider text-slateMuted">{esc(cat)}</span></div>'
            f'<h3 class="mt-3 font-serif text-lg font-semibold leading-snug">{esc(p["title"])}</h3>'
            f'<p class="mt-2 line-clamp-3 text-sm leading-relaxed text-slateMuted">{esc(p["teaser"])}</p>'
            f'<span class="mt-auto pt-4 text-sm font-semibold text-copper">{t["read_more"]} →</span></div></a>')

def render(key, lang, body, title, desc, path, og=None, alternates=None, switch=None, post=False, legal=False, jsonld=None, noindex=False):
    t = i18n[lang]
    h = HOME[lang]
    link = lambda k: page_path(k, lang)
    body = body.replace('class="grid"', 'class="cgrid"')
    nav = [(k, h['nav'][k2]) for k, k2 in (('positions', 'positions'), ('process', 'process'), ('employers', 'employers'),
                                              ('cv-builder', 'cv'), ('about', 'about'), ('blog', 'blog'))]
    return tpl.render(t=t, L=i18n, lang=lang, key=key, body=body, title=esc(title), desc=esc(desc), path=path,
                      og=og, alternates=alternates or [], switch=switch or [], post=post, legal=legal,
                      link=link, home=link('home'), social=SOCIAL, staging=STAGING, base=BASE_URL, ver=VER,
                      year=datetime.date.today().year, nav=nav, links=HOME['links'], cta_jobs=h['cta_jobs'],
                      jsonld=jsonld, noindex=noindex or STAGING, og_img=og_image(og))

def home_body(lang):
    h = HOME[lang]
    posts = []
    pick = [s for s, m in sorted_posts(lang) if m['lang'] == lang][:2]
    pick += [s for s in HOME['blog'] if s not in pick][:4 - len(pick)]
    for slug in pick:
        m = meta['posts'][slug]
        posts.append({'slug': slug, 'thumb': m.get('thumb') or m.get('og'), 'title': m.get('list_title') or m['title'],
                      'teaser': m.get('teaser') or m['desc'], 'badge': {'cs': 'CZ', 'de': 'DE', 'en': 'EN'}[m['lang']]})
    posts_html = '<!--NP:HOME-POSTS-->' + ''.join(home_card(p, h['blog']['cats'][i], lang) for i, p in enumerate(posts)) + '<!--/NP:HOME-POSTS-->'
    return home_tpl.render(posts_html=posts_html, h=h, t=i18n[lang], img=HOME['images'], depts=HOME['departments'], links=HOME['links'],
                           link=lambda k: page_path(k, lang), posts=posts, form_url=FORM_URL, reviews=HOME['reviews'], lang=lang)

ORG_JSONLD = json.dumps({
    '@context': 'https://schema.org', '@type': 'EmploymentAgency', 'name': 'NorthPeak Staffing s.r.o.',
    'url': BASE_URL, 'logo': BASE_URL + '/assets/img/symbol.webp', 'email': 'info@northpeakstaffing.com',
    'telephone': '+420773233229', 'vatID': 'CZ23388161',
    'address': {'@type': 'PostalAddress', 'streetAddress': 'Křepelčí 1019/6', 'addressLocality': 'Brno',
                'postalCode': '641 00', 'addressCountry': 'CZ'},
    'sameAs': [x[1] for x in SOCIAL] + ['https://maps.google.com/?cid=17025693413410588925'],
    'areaServed': ['AT', 'DE', 'CH', 'NL', 'CZ', 'SK'],
    'founder': {'@type': 'Person', 'name': 'Vojtěch Machula'},
    'aggregateRating': None}, ensure_ascii=False).replace(', "aggregateRating": null', '')

HREFLANG = {'en': 'en', 'cs': 'cs', 'de': 'de-at'}
HIDDEN_PAGES = set()

def breadcrumbs(lang, items):
    home = page_path('home', lang)
    trail = [(i18n[lang]['home_label'], home)] + items
    return {'@context': 'https://schema.org', '@type': 'BreadcrumbList',
            'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': BASE_URL + u}
                                for i, (n, u) in enumerate(trail)]}

PERSON = {'@type': 'Person', 'name': 'Vojtěch Machula', 'jobTitle': 'Founder',
          'worksFor': {'@type': 'Organization', 'name': 'NorthPeak Staffing s.r.o.'}}

LANDING = json.load(open(os.path.join(SRC, 'landing.json')))

def landing_link(target, lang):
    if target == 'talent_pool':
        return HOME['links']['talent_pool'], True
    if target.startswith('/'):
        return target, False
    return page_path(target, lang), False

def landing_body(key):
    d = LANDING[key]; lang = d['lang']; h = HOME[lang]
    def btn(label, target, cls='btn'):
        href, ext = landing_link(target, lang)
        x = ' target="_blank" rel="noopener"' if ext else ''
        return f'<a class="{cls}" href="{href}"{x}>{esc(label)}{" ↗" if ext else ""}</a>'
    out = [f'<section class="land-hero" style="--bg:url(/assets/img/{d["image"]})"><div class="wrap">'
           f'<h1>{esc(d["h1"])}</h1><p class="lead">{esc(d["lead"])}</p>'
           f'<p class="btns">{btn(*d["cta_primary"], cls="btn-copper btn-lg")}</p></div></section>',
           f'<figure class="sr-only"><img src="/assets/img/{d["image"]}" alt="{esc(d["image_alt"])}"></figure>']
    depts = list(HOME['departments']) if d.get('roles_all') else ([d['dept']] if d.get('dept') else [])
    if depts:
        rows = ''.join(f'<tr><td>{esc(r["title"])}</td><td>{esc(r["salary"])}</td><td>{esc(r["lang"])}</td></tr>'
                       for k in depts for r in HOME['departments'][k]['roles'])
        out.append(f'<section class="sec"><div class="wrap"><h2>{esc(h["positions"]["detail"])}</h2>'
                   f'<div class="table-wrap"><table class="roles"><thead><tr><th>{esc(h["positions"]["modal_role"])}</th>'
                   f'<th>{esc(h["positions"]["modal_salary"])}</th><th>{esc(h["positions"]["modal_lang"])}</th></tr></thead>'
                   f'<tbody>{rows}</tbody></table></div><p class="note">{esc(h["positions"]["modal_note"])}</p>'
                   f'<h3>{esc(h["positions"]["modal_benefits_h"])}</h3><ul>' +
                   ''.join(f'<li>{esc(b)}</li>' for b in h['positions']['benefits']) + '</ul></div></section>')
    for sec in d['sections']:
        body = ''.join(f'<p>{p}</p>' for p in sec.get('paras', []))
        if sec.get('bullets'):
            body += '<ul>' + ''.join(f'<li>{b}</li>' for b in sec['bullets']) + '</ul>'
        if sec.get('steps'):
            body += '<ol class="land-steps">' + ''.join(f'<li><strong>{esc(a)}</strong><span>{esc(b)}</span></li>' for a, b in sec['steps']) + '</ol>'
        out.append(f'<section class="sec"><div class="wrap"><h2>{esc(sec["h2"])}</h2>{body}</div></section>')
    faq_h = {'en': 'Frequently asked questions', 'de': 'Häufige Fragen', 'cs': 'Časté dotazy'}[lang]
    out.append(f'<section class="sec" id="faq"><div class="wrap"><h2>{faq_h}</h2><div class="faq">' +
               ''.join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in d['faq']) + '</div></div></section>')
    ch, cp, cb, ct = d['cta']
    out.append(f'<section class="sec"><div class="wrap"><div class="post-cta"><h2>{esc(ch)}</h2><p>{esc(cp)}</p>'
               f'<p class="btns">{btn(cb, ct)}</p></div></div></section>')
    if d.get('related'):
        rel_h = {'en': 'Read more', 'de': 'Weiterlesen', 'cs': 'Další informace'}[lang]
        out.append(f'<section class="sec"><div class="wrap"><h2>{rel_h}</h2><ul class="related">' +
                   ''.join(f'<li><a href="{landing_link(t, lang)[0]}">{esc(n)} →</a></li>' for n, t in d['related']) + '</ul></div></section>')
    return '\n'.join(out)

def landing_jsonld(key):
    d = LANDING[key]; lang = d['lang']
    return json.dumps([
        {'@context': 'https://schema.org', '@type': 'FAQPage',
         'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in d['faq']]},
        breadcrumbs(lang, [(d['h1'], page_path(key, lang))])], ensure_ascii=False)

def build_cards():
    """Digital business cards: /<slug>/index.html + vCard with embedded photo."""
    import base64
    from PIL import Image as _Im
    cards = json.load(open(os.path.join(SRC, 'cards.json')))
    ctpl = env.get_template('card.html')
    icon = {n: path for n, _, path in SOCIAL}
    for slug, p in cards.items():
        if slug.startswith('_') or not p.get('active'):
            continue
        tel = p['phone'].replace(' ', '')
        import unicodedata
        vcf = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', p['name']).encode('ascii', 'ignore').decode().lower()).strip('-') + '.vcf'
        def esc_v(x): return x.replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;')
        lines = ['BEGIN:VCARD', 'VERSION:3.0',
                 f'N:{esc_v(p["family"])};{esc_v(p["given"])};;;', f'FN:{esc_v(p["name"])}',
                 'ORG:NorthPeak Staffing s.r.o.', f'TITLE:{esc_v(p["vcard_title"])}']
        if tel: lines.append(f'TEL;TYPE=CELL,VOICE:{tel}')
        if p.get('email'): lines.append(f'EMAIL;TYPE=INTERNET,WORK:{p["email"]}')
        lines += [f'URL:{BASE_URL}/{slug}', f'URL;TYPE=WORK:{BASE_URL}/']
        if p.get('linkedin'): lines.append(f'X-SOCIALPROFILE;TYPE=linkedin:{p["linkedin"]}')
        ph = os.path.join(ROOT, p['contact_photo'])
        if os.path.exists(ph):
            b64 = base64.b64encode(open(ph, 'rb').read()).decode()
            lines.append('PHOTO;ENCODING=b;TYPE=JPEG:' + b64)
        lines.append('END:VCARD')
        def fold(l):  # RFC 2425 line folding (75 octets)
            out, b = [], l.encode('utf-8')
            while len(b) > 75:
                cut = 75 if not out else 74
                while cut > 0 and (b[cut] & 0xC0) == 0x80: cut -= 1
                out.append(b[:cut].decode()); b = b[cut:]
            out.append(b.decode())
            return '\r\n '.join(out)
        d = os.path.join(OUT, slug); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, vcf), 'w', newline='').write('\r\n'.join(fold(l) for l in lines) + '\r\n')
        pw = _Im.open(os.path.join(OUT, p['photo'].lstrip('/'))).size
        ld = {'@context': 'https://schema.org', '@type': 'Person', 'name': p['name'], 'jobTitle': p['vcard_title'],
              'image': BASE_URL + p['photo'], 'url': f'{BASE_URL}/{slug}', 'telephone': tel or None, 'email': p.get('email') or None,
              'worksFor': {'@type': 'Organization', 'name': 'NorthPeak Staffing s.r.o.', 'url': BASE_URL + '/'},
              'sameAs': [p['linkedin']] if p.get('linkedin') and '/in/' in p['linkedin'] else None}
        ld = {k: v for k, v in ld.items() if v}
        html_out = ctpl.render(p=p, slug=slug, base=BASE_URL, tel=tel, vcf=vcf, pw=int(pw[0] * 1100 / pw[1]),
                               wa_icon=icon['WhatsApp'], li_icon=icon['LinkedIn'], jsonld=json.dumps(ld, ensure_ascii=False))
        open(os.path.join(d, 'index.html'), 'w').write(html_out)
    return cards

def fragment(lang, key):
    return open(os.path.join(SRC, 'pages', lang, key + '.html')).read()

def fix_links(body, lang):
    pre = i18n[lang]['prefix']
    # internal links to other languages' pages keep their own prefix; plain links stay as they are
    body = body.replace('href="http://cv.northpeakstaffing.com"', 'href="/cv/"')
    return body

def export_admin_templates():
    """Templates and data for the blog admin (site/admin, PHP). It renders new posts and
    the post lists with exactly the same markup as this generator."""
    d = os.path.join(OUT, '_tpl'); os.makedirs(d, exist_ok=True)
    for lang in LANGS:
        t = i18n[lang]
        fake = {'title': '__TITLE__', 'desc': '__DESC__', 'list_title': '__H1__', 'iso': '__ISO__', 'lang': lang, 'teaser': '__TEASER__', 'thumb': '__THUMB__'}
        hero = ('<section class="sec band post-hero" style="--bg:url(/assets/img/__THUMB__)"><div class="wrap">'
                f'<p class="meta">{t["by"]} <a href="{page_path("about", lang)}">__AUTHOR__</a> · <time datetime="__ISO__">__DATE__</time></p>'
                '<h1>__H1__</h1></div></section>')
        body = hero + '<div class="article"><section class="sec"><div class="wrap"><div class="grid"><div class="col s12">__CONTENT__</div></div></div></section></div>'
        body += (f'<section class="sec"><div class="wrap"><div class="post-cta"><h2>{t["post_cta_h"]}</h2><p>{t["post_cta_p"]}</p>'
                 f'<p class="btns"><a class="btn" href="{HOME["links"]["talent_pool"]}" target="_blank" rel="noopener">{t["post_cta_btn"]} ↗</a></p></div></div></section>')
        body += (f'<section class="sec"><div class="wrap"><h2>{t["more_posts"]}</h2>__MORE__'
                 f'<p style="margin-top:24px"><a class="back" href="{page_path("blog", lang)}">← {t["back_blog"]}</a></p></div></section>')
        out = render('post', lang, body, '__TITLE__', '__DESC__', '/__SLUG__', og=None,
                     alternates=[('__ALT__', '')], switch=[(l, f'__SW_{l.upper()}__') for l in LANGS], post=True, jsonld='__JSONLD__')
        out = re.sub(r'<link rel="alternate" hreflang="__ALT__"[^>]*>\n?', '__ALTERNATES__', out)
        out = re.sub(r'(<meta property="og:image" content=")[^"]*(")', r'\1__OGIMG__\2', out)
        open(os.path.join(d, f'post.{lang}.html'), 'w').write(out)
        open(os.path.join(d, f'card.{lang}.html'), 'w').write(card_html('__SLUG__', dict(fake, lang='xx'), lang).replace('>xx<', '>__BADGE__<'))
        open(os.path.join(d, f'homecard.{lang}.html'), 'w').write(home_card({'slug': '__SLUG__', 'thumb': '__THUMB__', 'title': '__H1__', 'teaser': '__TEASER__', 'badge': '__BADGE__'}, '__CAT__', lang))
    static = [{'slug': sl, 'lang': m['lang'], 'group': m.get('group', ''), 'iso': m.get('iso', '')[:10], 'title': m['title'],
               'list_title': m.get('list_title') or m['title'], 'teaser': m.get('teaser') or m['desc'],
               'thumb': m.get('thumb') or m.get('og') or ''} for sl, m in meta['posts'].items()]
    conf = {'langs': LANGS, 'hreflang': HREFLANG, 'base': BASE_URL, 'badge': BADGE, 'months': MONTHS,
            'home_defaults': HOME['blog'], 'cats': {l: HOME[l]['blog']['cats'] for l in LANGS},
            'blog_path': {l: page_path('blog', l) for l in LANGS}, 'home_path': {l: page_path('home', l) for l in LANGS},
            'about_path': {l: page_path('about', l) for l in LANGS},
            'blog_label': {l: i18n[l]['blog_label'] for l in LANGS}, 'home_label': {l: i18n[l]['home_label'] for l in LANGS}}
    json.dump({'posts': static, 'conf': conf}, open(os.path.join(d, 'static.json'), 'w'), ensure_ascii=False)

def build():
    if os.path.isdir(OUT):
        for name in os.listdir(OUT):
            if name in ('assets',):
                continue
            p = os.path.join(OUT, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    # assets
    os.makedirs(os.path.join(OUT, 'assets', 'css'), exist_ok=True)
    shutil.copytree(os.path.join(SRC, 'assets', 'js'), os.path.join(OUT, 'assets', 'js'), dirs_exist_ok=True)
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
                                  og='business-meeting-recruitment.webp', alternates=alternates, switch=switch, noindex=True)
                write(path, html_out)
                continue
            elif key == 'home':
                h = HOME[lang]
                html_out = render(key, lang, home_body(lang), h['title'], h['desc'], path, og=HOME['images']['hero'],
                                  alternates=alternates, switch=switch, jsonld=ORG_JSONLD)
            else:
                m = meta['pages'][key][lang]
                body = fix_links(fragment(lang, key), lang)
                if key == 'blog':
                    body = body.replace('<!--BLOGLIST-->', '<!--NP:LIST-SAME-->' + post_cards(lang, only='same') + '<!--/NP:LIST-SAME-->' +
                                        f'<h2 class="other-lang">{t["other_lang_posts"]}</h2>' +
                                        '<!--NP:LIST-OTHER-->' + post_cards(lang, only='other') + '<!--/NP:LIST-OTHER-->')
                    if 'class="posts"' not in body:
                        body += f'<section class="sec"><div class="wrap">{post_cards(lang)}</div></section>'
                if key == 'our-services-for-employers':
                    body = re.sub(r'href="mailto:info@northpeakstaffing\.com"', f'href="{page_path("request", lang)}"', body)
                ld = [breadcrumbs(lang, [(m['title'].split(' | ')[0].split(' – ')[0], path)])]
                if key == 'about':
                    ld.append(dict(PERSON, **{'@context': 'https://schema.org', 'url': BASE_URL + path,
                                              'image': BASE_URL + '/assets/img/' + HOME['images']['founder']}))
                html_out = render(key, lang, body, m['title'], m['desc'], path, og=m.get('og'),
                                  alternates=alternates, switch=switch, legal=key in LEGAL,
                                  jsonld=json.dumps(ld, ensure_ascii=False), noindex=key in HIDDEN_PAGES)
                if key in HIDDEN_PAGES:
                    write(path, html_out)
                    continue
            write(path, html_out)
            urls.append((path, [(a, b) for a, b in alternates]))
    # landing pages (one language each)
    for key, d in LANDING.items():
        lang = d['lang']; path = page_path(key, lang)
        tr = {x['lang']: page_path(k2, x['lang']) for k2, x in LANDING.items() if d.get('group') and x.get('group') == d['group']}
        alternates = [(HREFLANG[l], p) for l, p in tr.items()] if len(tr) > 1 else []
        switch = [(l, tr.get(l) or page_path('home', l)) for l in LANGS]
        html_out = render('landing', lang, landing_body(key), d['title'], d['desc'], path, og=d['image'],
                          alternates=alternates, switch=switch, jsonld=landing_jsonld(key))
        write(path, html_out)
        urls.append((path, alternates))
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
        content = [re.sub(r'<(/?)h1\b', r'<\1h2', c) for c in content]
        hero = (f'<section class="sec band post-hero" style="--bg:url(/assets/img/{hero_img})"><div class="wrap">'
                f'<p class="meta">{t["by"]} <a href="{page_path("about", lang)}">Vojtěch Machula</a> · <time datetime="{m.get("iso", "")[:10]}">{esc(fmt_date(m, lang))}</time></p>'
                f'<h1>{esc(m.get("list_title") or m["title"])}</h1></div></section>')
        body = hero + '<div class="article">' + '\n'.join(content) + '</div>'
        body += (f'<section class="sec"><div class="wrap"><div class="post-cta"><h2>{t["post_cta_h"]}</h2><p>{t["post_cta_p"]}</p>'
                 f'<p class="btns"><a class="btn" href="{HOME["links"]["talent_pool"]}" target="_blank" rel="noopener">{t["post_cta_btn"]} ↗</a></p></div></div></section>')
        body += (f'<section class="sec"><div class="wrap"><h2>{t["more_posts"]}</h2>{post_cards(lang, exclude=slug, limit=3)}'
                 f'<p style="margin-top:24px"><a class="back" href="{page_path("blog", lang)}">← {t["back_blog"]}</a></p></div></section>')
        path = '/' + slug
        tr = {x['lang']: '/' + sl for sl, x in meta['posts'].items() if m.get('group') and x.get('group') == m['group']}
        alternates = [(HREFLANG[l], p) for l, p in tr.items()] if len(tr) > 1 else []
        switch = [(l, tr.get(l) or (page_path('blog', l) if l != lang else path)) for l in LANGS]
        ld = [{'@context': 'https://schema.org', '@type': 'BlogPosting',
               'headline': m.get('list_title') or m['title'], 'description': m['desc'],
               'inLanguage': HREFLANG[lang], 'mainEntityOfPage': BASE_URL + path,
               'image': BASE_URL + '/assets/img/' + (m.get('og') or hero_img),
               'datePublished': m.get('iso', '')[:10], 'dateModified': m.get('iso', '')[:10],
               'author': {'@type': 'Person', 'name': 'Vojtěch Machula', 'url': BASE_URL + page_path('about', lang)},
               'publisher': {'@type': 'Organization', 'name': 'NorthPeak Staffing', 'logo': {'@type': 'ImageObject', 'url': BASE_URL + '/assets/img/symbol.webp'}}},
              breadcrumbs(lang, [(i18n[lang]['blog_label'], page_path('blog', lang)), (m.get('list_title') or m['title'], path)])]
        html_out = render('post', lang, body, m['title'], m['desc'], path, og=m.get('og') or hero_img,
                          alternates=alternates, switch=switch, post=True, jsonld=json.dumps(ld, ensure_ascii=False))
        write(path, html_out)
        urls.append((path, alternates))
    export_admin_templates()
    build_cards()
    # sitemap + robots + .htaccess
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    today = datetime.date.today().isoformat()
    post_paths = {'/' + sl for sl in meta['posts']}
    in_posts = False
    for u, alts in urls:
        if u in post_paths and not in_posts:
            sm.append('<!--NP:POSTS-->'); in_posts = True
        lm = today
        slug = u.strip('/')
        if slug in meta['posts'] and meta['posts'][slug].get('iso'):
            lm = meta['posts'][slug]['iso'][:10]
        x = ''.join(f'<xhtml:link rel="alternate" hreflang="{a}" href="{BASE_URL}{b}"/>' for a, b in alts)
        sm.append(f'<url><loc>{BASE_URL}{u}</loc><lastmod>{lm}</lastmod>{x}</url>')
    sm.append('<!--/NP:POSTS-->' if in_posts else '<!--NP:POSTS--><!--/NP:POSTS-->')
    sm.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    robots = 'User-agent: *\nDisallow: /\n' if STAGING else f'User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\n'
    open(os.path.join(OUT, 'robots.txt'), 'w').write(robots)
    shutil.copy(os.path.join(SRC, 'htaccess'), os.path.join(OUT, '.htaccess'))
    shutil.copy(os.path.join(SRC, '404.html'), os.path.join(OUT, '404.html'))
    shutil.copy(os.path.join(SRC, 'php', '_cv.php'), os.path.join(OUT, '_cv.php'))
    os.makedirs(os.path.join(OUT, 'admin'), exist_ok=True)
    shutil.copy(os.path.join(SRC, 'php', 'admin.php'), os.path.join(OUT, 'admin', 'index.php'))
    tw = os.path.join(ROOT, 'tools', 'tw')
    import subprocess
    subprocess.run(['npx', 'tailwindcss', '-c', 'tailwind.config.js', '-i', os.path.join(SRC, 'assets', 'css', 'input.css'),
                    '-o', os.path.join(OUT, 'assets', 'css', 'site.css'), '--minify'], cwd=tw, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('built', len(urls), 'pages', 'STAGING' if STAGING else 'PROD',
          'css', os.path.getsize(os.path.join(OUT, 'assets', 'css', 'site.css')) // 1024, 'kB')

if __name__ == '__main__':
    build()
