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
