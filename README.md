# northpeak-web

Web **northpeakstaffing.com** – statický web (HTML/CSS) hostovaný na Active24.

## Struktura
- `source/pages/<en|cs|de>/*.html` – obsah stránek (čisté HTML fragmenty), `source/pages/posts/` – články blogu
- `source/meta.json` – titulky a popisy stránek, data článků
- `source/i18n.json` – texty menu, patičky a tlačítek ve 3 jazycích
- `source/home.json` – texty úvodní stránky (3 jazyky), pozice a platy, odkazy
- `source/templates/` – šablony (`base.html` hlavička/patička, `home.html` úvodní stránka)
- `source/assets/css/input.css` – vzhled (Tailwind; design „Alpine Editorial & Boutique Hospitality“), `source/assets/js/site.js` – menu, modaly, animace
- `site/` – **sestavený web** (to, co běží na hostingu; negeneruj ručně)
- `tools/build.py` – sestavení: `python3 tools/build.py` (poprvé `cd tools/tw && npm install` kvůli Tailwindu)
- `tools/convert.py` – jednorázový převod ze starého webu (Duda); znovu nespouštět, přepsal by úpravy obsahu
- `source/php/_deploy.php` – nasazení na hosting, `_gate.php` – heslo na testovací verzi

## Nasazení
1. upravit obsah v `source/`, spustit `python3 tools/build.py`, commit + push do `main`
2. otevřít `https://new.northpeakstaffing.com/_deploy.php?run=1` (testovací verze)

Poptávkový formulář běží v Google Apps Script (projekt NPS SRR) a je vložený na stránce `/request`.
CV builder je ve složce hostingu `cv/` a na webu je dostupný jako `/cv/` (stejný kód jako cv.northpeakstaffing.com).

## Blog admin (/admin/)
- PHP app `source/php/admin.php` → `site/admin/index.php`. Private data (password hash, Gemini key, drafts) lives in `../blogdata` next to the web root (never in the repo).
- It renders posts with the templates exported to `site/_tpl/` by `tools/build.py` and rewrites the regions marked `<!--NP:LIST-SAME-->`, `<!--NP:LIST-OTHER-->`, `<!--NP:HOME-POSTS-->` and `<!--NP:POSTS-->` (sitemap).
- **After every deploy** open `https://www.northpeakstaffing.com/admin/?a=regen` so admin posts reappear in the lists, the homepage and the sitemap. Admin post folders contain a `.np-admin` marker – do not delete them when deploying.
