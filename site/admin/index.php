<?php
/**
 * NorthPeak Staffing – blog admin (served at /admin/).
 *
 * - Password login (hash stored in the private data folder), simple brute-force lock.
 * - Write an article in one language, translate it to the other two with Gemini,
 *   check the translations, publish.
 * - Publishing writes static pages with the same templates as tools/build.py
 *   (site/_tpl/*) and refreshes the blog lists, the homepage blog section and the sitemap.
 * - No shell commands, no external code; the only outbound call is the Gemini API.
 */
declare(strict_types=1);

const NP_VERSION = '1.0';
$WEB = dirname(__DIR__);                       // web root (…/web)
$TPL = $WEB . '/_tpl';

/* ---------- private data folder (outside the web root when possible) ---------- */
function np_data_dir(string $web): string {
    $cands = [dirname($web) . '/blogdata', $web . '/_blogdata'];
    foreach ($cands as $d) {
        if (is_dir($d) || @mkdir($d, 0750, true)) {
            if (is_writable($d)) {
                if (strpos($d, $web) === 0 && !is_file($d . '/.htaccess')) {
                    file_put_contents($d . '/.htaccess', "Require all denied\nDeny from all\n");
                }
                @mkdir($d . '/posts', 0750, true);
                return $d;
            }
        }
    }
    http_response_code(500); exit('Data folder is not writable.');
}
$DATA = np_data_dir($WEB);

function jread(string $f, $def = null) { return is_file($f) ? (json_decode((string)file_get_contents($f), true) ?? $def) : $def; }
function jwrite(string $f, $v): void { file_put_contents($f, json_encode($v, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES), LOCK_EX); }
function h(?string $s): string { return htmlspecialchars((string)$s, ENT_QUOTES | ENT_HTML5, 'UTF-8'); }

$CFG_FILE = $DATA . '/config.json';
$cfg = jread($CFG_FILE, []);
$STATIC = jread($TPL . '/static.json', ['posts' => [], 'conf' => []]);
$CONF = $STATIC['conf'];
$LANGS = $CONF['langs'] ?? ['en', 'cs', 'de'];
$LANG_NAMES = ['cs' => 'Čeština', 'en' => 'English', 'de' => 'Deutsch'];

/* ---------- security headers & session ---------- */
header('X-Robots-Tag: noindex, nofollow');
header('X-Frame-Options: DENY');
header('Referrer-Policy: same-origin');
header('X-Content-Type-Options: nosniff');
session_name('NPADMIN');
session_set_cookie_params(['lifetime' => 0, 'path' => '/admin/', 'secure' => true, 'httponly' => true, 'samesite' => 'Strict']);
session_start();

$action = $_GET['a'] ?? '';

/* ---------- public, idempotent: rebuild lists after a site deploy ---------- */
if ($action === 'regen') {
    header('Content-Type: application/json');
    $stamp = $DATA . '/regen.stamp';
    if (is_file($stamp) && time() - filemtime($stamp) < 20) { echo json_encode(['ok' => true, 'skipped' => true]); exit; }
    touch($stamp);
    np_regen_all();
    echo json_encode(['ok' => true]);
    exit;
}

/* ---------- auth ---------- */
function throttle_file(): string { global $DATA; return $DATA . '/throttle.json'; }
function is_locked(): bool {
    $t = jread(throttle_file(), []); $ip = $_SERVER['REMOTE_ADDR'] ?? '-';
    return isset($t[$ip]) && $t[$ip]['n'] >= 5 && time() - $t[$ip]['t'] < 900;
}
function note_fail(): void {
    $t = jread(throttle_file(), []); $ip = $_SERVER['REMOTE_ADDR'] ?? '-';
    if (!isset($t[$ip]) || time() - $t[$ip]['t'] > 900) $t[$ip] = ['n' => 0, 't' => time()];
    $t[$ip]['n']++; $t[$ip]['t'] = time(); jwrite(throttle_file(), $t);
}
function clear_fail(): void { $t = jread(throttle_file(), []); unset($t[$_SERVER['REMOTE_ADDR'] ?? '-']); jwrite(throttle_file(), $t); }
function csrf(): string { if (empty($_SESSION['csrf'])) $_SESSION['csrf'] = bin2hex(random_bytes(16)); return $_SESSION['csrf']; }

$msg = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST' && in_array($action, ['setup', 'login'], true)) {
    if (($_POST['csrf'] ?? '') !== csrf()) { $msg = 'Platnost formuláře vypršela, zkuste to znovu.'; }
    elseif ($action === 'setup' && empty($cfg['pass_hash'])) {
        $code = trim((string)@file_get_contents($DATA . '/setup-code.txt'));
        $p = (string)($_POST['pass'] ?? '');
        if ($code === '' || !hash_equals($code, trim((string)($_POST['code'] ?? '')))) { note_fail(); $msg = 'Neplatný instalační kód.'; }
        elseif (mb_strlen($p) < 10) { $msg = 'Heslo musí mít aspoň 10 znaků.'; }
        elseif ($p !== ($_POST['pass2'] ?? '')) { $msg = 'Hesla se neshodují.'; }
        else {
            $cfg['pass_hash'] = password_hash($p, PASSWORD_DEFAULT);
            jwrite($CFG_FILE, $cfg); @unlink($DATA . '/setup-code.txt');
            session_regenerate_id(true); $_SESSION['ok'] = true;
            header('Location: /admin/'); exit;
        }
    } elseif ($action === 'login') {
        if (is_locked()) { $msg = 'Příliš mnoho pokusů. Zkuste to za 15 minut.'; }
        elseif (!empty($cfg['pass_hash']) && password_verify((string)($_POST['pass'] ?? ''), $cfg['pass_hash'])) {
            clear_fail(); session_regenerate_id(true); $_SESSION['ok'] = true; header('Location: /admin/'); exit;
        } else { note_fail(); $msg = 'Nesprávné heslo.'; }
    }
}
if ($action === 'logout') { $_SESSION = []; session_destroy(); header('Location: /admin/'); exit; }

$authed = !empty($_SESSION['ok']);
if ($authed && in_array($action, ['setup', 'login'], true)) { header('Location: /admin/'); exit; }   // re-submitted form

/* ---------- JSON API (logged in) ---------- */
if ($authed && $action !== '' && $action !== 'logout') {
    header('Content-Type: application/json; charset=utf-8');
    if ($_SERVER['REQUEST_METHOD'] !== 'POST' || ($_SERVER['HTTP_X_CSRF'] ?? '') !== csrf()) { http_response_code(403); echo json_encode(['error' => 'csrf']); exit; }
    session_write_close();   // release the session lock so both translations can run in parallel
    $in = json_decode((string)file_get_contents('php://input'), true) ?: [];
    try { echo json_encode(api($action, $in), JSON_UNESCAPED_UNICODE); }
    catch (Throwable $e) { http_response_code(400); echo json_encode(['error' => $e->getMessage()], JSON_UNESCAPED_UNICODE); }
    exit;
}

function post_file(string $id): string { global $DATA; if (!preg_match('/^[a-z0-9]{8,32}$/', $id)) throw new Exception('Neplatné ID.'); return $DATA . '/posts/' . $id . '.json'; }
function all_posts(): array {
    global $DATA; $out = [];
    foreach (glob($DATA . '/posts/*.json') ?: [] as $f) { $p = jread($f); if ($p) $out[] = $p; }
    usort($out, fn($a, $b) => strcmp($b['updated'] ?? '', $a['updated'] ?? ''));
    return $out;
}

function api(string $a, array $in) {
    global $cfg, $CFG_FILE, $LANGS, $WEB;
    switch ($a) {
        case 'list':
            return ['posts' => array_map(fn($p) => [
                'id' => $p['id'], 'updated' => $p['updated'] ?? '', 'published' => !empty($p['published']),
                'title' => ($p['versions'][$p['source_lang']]['title'] ?? '') ?: '(bez názvu)',
                'langs' => array_values(array_filter($LANGS, fn($l) => !empty($p['versions'][$l]['title']))),
                'slugs' => array_map(fn($v) => $v['slug'] ?? '', $p['versions'] ?? []),
            ], all_posts()), 'settings' => ['has_key' => !empty($cfg['gemini_key']), 'key_end' => !empty($cfg['gemini_key']) ? substr($cfg['gemini_key'], -4) : '',
                'model' => $cfg['model'] ?? 'gemini-flash-latest', 'author' => $cfg['author'] ?? 'Vojtěch Machula']];
        case 'get':
            return ['post' => jread(post_file((string)$in['id']))];
        case 'save':
            return ['post' => save_post($in['post'] ?? [])];
        case 'translate':
            return ['version' => translate($in['from'] ?? [], (string)$in['source_lang'], (string)$in['target_lang'])];
        case 'publish':
            $p = save_post($in['post'] ?? []);
            publish($p);
            return ['post' => jread(post_file($p['id']))];
        case 'unpublish':
            $p = jread(post_file((string)$in['id']));
            if ($p) { unpublish_files($p); $p['published'] = false; jwrite(post_file($p['id']), $p); np_regen_all(); }
            return ['ok' => true];
        case 'delete':
            $p = jread(post_file((string)$in['id']));
            if ($p) { if (!empty($p['published'])) { unpublish_files($p); } @unlink(post_file($p['id'])); np_regen_all(); }
            return ['ok' => true];
        case 'upload':
            return ['thumb' => upload_image((string)($in['data'] ?? ''))];
        case 'settings':
            if (isset($in['gemini_key']) && trim($in['gemini_key']) !== '') $cfg['gemini_key'] = trim($in['gemini_key']);
            if (!empty($in['model'])) $cfg['model'] = preg_replace('/[^a-z0-9.\-]/', '', strtolower($in['model']));
            if (isset($in['author'])) $cfg['author'] = trim(strip_tags($in['author'])) ?: 'Vojtěch Machula';
            if (!empty($in['new_pass'])) {
                if (!password_verify((string)($in['old_pass'] ?? ''), $cfg['pass_hash'])) throw new Exception('Současné heslo nesouhlasí.');
                if (mb_strlen($in['new_pass']) < 10) throw new Exception('Nové heslo musí mít aspoň 10 znaků.');
                $cfg['pass_hash'] = password_hash($in['new_pass'], PASSWORD_DEFAULT);
            }
            jwrite($CFG_FILE, $cfg);
            return ['ok' => true];
    }
    throw new Exception('Neznámá akce.');
}

/* ---------- posts ---------- */
function slugify(string $s): string {
    $map = ['á'=>'a','č'=>'c','ď'=>'d','é'=>'e','ě'=>'e','í'=>'i','ň'=>'n','ó'=>'o','ř'=>'r','š'=>'s','ť'=>'t','ú'=>'u','ů'=>'u','ý'=>'y','ž'=>'z',
            'ä'=>'ae','ö'=>'oe','ü'=>'ue','ß'=>'ss','à'=>'a','â'=>'a','è'=>'e','ê'=>'e','ë'=>'e','î'=>'i','ï'=>'i','ô'=>'o','ù'=>'u','û'=>'u','ç'=>'c','ñ'=>'n','ł'=>'l','ś'=>'s','ż'=>'z','ź'=>'z','ć'=>'c','ń'=>'n','ę'=>'e','ą'=>'a'];
    $s = strtr(mb_strtolower($s, 'UTF-8'), $map);
    $s = preg_replace('/[^a-z0-9]+/', '-', $s);
    return trim(substr(trim($s, '-'), 0, 80), '-') ?: 'clanek';
}
function reserved_slug(string $slug, string $ownId): bool {
    global $WEB, $STATIC;
    if (in_array($slug, ['admin', 'assets', 'cs', 'de-at', 'cv', 'blog', 'about', 'contact', 'request', 'jobs', 'api', '_tpl', '_blogdata'], true)) return true;
    foreach ($STATIC['posts'] as $sp) if ($sp['slug'] === $slug) return true;
    foreach (all_posts() as $p) {
        if ($p['id'] === $ownId) continue;
        foreach ($p['versions'] ?? [] as $v) if (($v['slug'] ?? '') === $slug) return true;
    }
    return is_dir($WEB . '/' . $slug) && !is_file($WEB . '/' . $slug . '/.np-admin');
}
function sanitize_html(string $html): string {
    $allowed = ['p', 'h2', 'h3', 'ul', 'ol', 'li', 'strong', 'b', 'em', 'i', 'a', 'br', 'blockquote'];
    $doc = new DOMDocument();
    libxml_use_internal_errors(true);
    $doc->loadHTML('<?xml encoding="utf-8"?><div id="r">' . $html . '</div>', LIBXML_HTML_NOIMPLIED | LIBXML_HTML_NODEFDTD);
    libxml_clear_errors();
    $root = $doc->getElementById('r');
    if (!$root) return '';
    $walk = function (DOMNode $node) use (&$walk, $allowed, $doc) {
        foreach (iterator_to_array($node->childNodes) as $c) {
            if ($c instanceof DOMElement) {
                $tag = strtolower($c->tagName);
                if (in_array($tag, ['script', 'style', 'iframe', 'object', 'embed', 'form'], true)) { $node->removeChild($c); continue; }
                $walk($c);
                if ($tag === 'h1') $tag = 'h2';
                if ($tag === 'h4' || $tag === 'h5' || $tag === 'h6') $tag = 'h3';
                if ($tag === 'div') $tag = 'p';
                if (!in_array($tag, $allowed, true)) {           // unwrap
                    while ($c->firstChild) $node->insertBefore($c->firstChild, $c);
                    $node->removeChild($c); continue;
                }
                $href = $tag === 'a' ? trim($c->getAttribute('href')) : '';
                $new = $doc->createElement($tag);
                while ($c->firstChild) $new->appendChild($c->firstChild);
                if ($tag === 'a') {
                    if (preg_match('#^(https?://|mailto:|/)#i', $href)) {
                        $new->setAttribute('href', $href);
                        if (preg_match('#^https?://#i', $href) && stripos($href, 'northpeakstaffing.com') === false) { $new->setAttribute('target', '_blank'); $new->setAttribute('rel', 'noopener'); }
                    }
                }
                $node->replaceChild($new, $c);
            } elseif ($c->nodeType === XML_COMMENT_NODE) { $node->removeChild($c); }
        }
    };
    $walk($root);
    $out = '';
    foreach ($root->childNodes as $c) $out .= $doc->saveHTML($c);
    $out = preg_replace('#<p>(\s|&nbsp;|<br>)*</p>#', '', $out);
    return trim($out);
}
function save_post(array $in): array {
    global $LANGS, $cfg;
    $id = !empty($in['id']) ? (string)$in['id'] : bin2hex(random_bytes(6));
    $old = is_file(post_file($id)) ? jread(post_file($id)) : [];
    $src = in_array($in['source_lang'] ?? '', $LANGS, true) ? $in['source_lang'] : 'cs';
    $p = [
        'id' => $id, 'source_lang' => $src,
        'created' => $old['created'] ?? date('c'), 'updated' => date('c'),
        'iso' => $old['iso'] ?? null, 'published' => !empty($old['published']),
        'author' => trim(strip_tags((string)($in['author'] ?? ($old['author'] ?? ($cfg['author'] ?? 'Vojtěch Machula'))))) ?: 'Vojtěch Machula',
        'thumb' => preg_match('#^blog/[a-z0-9]+\.(webp|jpg|png)$#', (string)($in['thumb'] ?? '')) ? $in['thumb'] : ($old['thumb'] ?? ''),
        'versions' => [],
    ];
    foreach ($LANGS as $l) {
        $v = $in['versions'][$l] ?? null;
        if (!$v || trim((string)($v['title'] ?? '')) === '') continue;
        $title = trim(strip_tags((string)$v['title']));
        $slug = slugify((string)(($v['slug'] ?? '') ?: $title));
        $base = $slug; $n = 2;
        while (reserved_slug($slug, $id)) { $slug = $base . '-' . $n++; }
        $p['versions'][$l] = [
            'title' => $title,
            'seo_title' => trim(strip_tags((string)($v['seo_title'] ?? ''))),
            'teaser' => trim(strip_tags((string)($v['teaser'] ?? ''))),
            'content' => sanitize_html((string)($v['content'] ?? '')),
            'slug' => $slug,
        ];
        if (!empty($old['versions'][$l]['published_slug'])) $p['versions'][$l]['published_slug'] = $old['versions'][$l]['published_slug'];
    }
    // a language removed from a published post → take its page down
    foreach ($old['versions'] ?? [] as $l => $ov) {
        if (!isset($p['versions'][$l]) && !empty($ov['published_slug'])) unpublish_files(['versions' => [$ov]]);
    }
    jwrite(post_file($id), $p);
    return $p;
}

/* ---------- images ---------- */
function upload_image(string $dataUrl): string {
    global $WEB;
    if (!preg_match('#^data:image/(jpeg|png|webp);base64,(.+)$#', $dataUrl, $m)) throw new Exception('Nahrajte obrázek JPG, PNG nebo WebP.');
    $bin = base64_decode($m[2], true);
    if ($bin === false || strlen($bin) > 12 * 1024 * 1024) throw new Exception('Obrázek je příliš velký (max. 12 MB).');
    $info = @getimagesizefromstring($bin);
    if (!$info || !in_array($info[2], [IMAGETYPE_JPEG, IMAGETYPE_PNG, IMAGETYPE_WEBP], true)) throw new Exception('Soubor není platný obrázek.');
    $dir = $WEB . '/assets/img/blog'; @mkdir($dir, 0755, true);
    $name = bin2hex(random_bytes(8));
    if (function_exists('imagecreatefromstring') && function_exists('imagewebp') && ($im = @imagecreatefromstring($bin))) {
        $w = imagesx($im); $hh = imagesy($im); $max = 1800;
        if ($w > $max) { $nh = (int)round($hh * $max / $w); $dst = imagecreatetruecolor($max, $nh); imagecopyresampled($dst, $im, 0, 0, 0, 0, $max, $nh, $w, $hh); imagedestroy($im); $im = $dst; }
        imagewebp($im, "$dir/$name.webp", 82); imagedestroy($im);
        return "blog/$name.webp";
    }
    $ext = [IMAGETYPE_JPEG => 'jpg', IMAGETYPE_PNG => 'png', IMAGETYPE_WEBP => 'webp'][$info[2]];
    file_put_contents("$dir/$name.$ext", $bin);
    return "blog/$name.$ext";
}

/* ---------- Gemini translation ---------- */
function translate(array $from, string $src, string $dst): array {
    global $cfg;
    if (empty($cfg['gemini_key'])) throw new Exception('Nejdřív vložte Gemini API klíč v Nastavení.');
    $names = ['cs' => 'Czech', 'en' => 'English', 'de' => 'German (Austrian usage, informal "du" for candidates)'];
    $payload = ['title' => (string)($from['title'] ?? ''), 'seo_title' => (string)($from['seo_title'] ?? ''), 'teaser' => (string)($from['teaser'] ?? ''), 'content_html' => (string)($from['content'] ?? '')];
    $prompt = "Translate this blog article of a hospitality recruitment agency (NorthPeak Staffing) from {$names[$src]} to {$names[$dst]}.\n"
            . "Keep the meaning, tone and all HTML tags in content_html exactly (translate only text). Keep names, places, numbers and currencies. "
            . "Use natural, fluent language a native speaker would write, not word-for-word. Return JSON with the same keys.\n\n"
            . json_encode($payload, JSON_UNESCAPED_UNICODE);
    $models = array_values(array_unique(array_filter([$cfg['model'] ?? '', 'gemini-flash-latest', 'gemini-3.5-flash', 'gemini-2.5-flash'])));
    $err = '';
    foreach ($models as $model) {
        $ch = curl_init("https://generativelanguage.googleapis.com/v1beta/models/$model:generateContent");
        curl_setopt_array($ch, [CURLOPT_POST => true, CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 120,
            CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'x-goog-api-key: ' . $cfg['gemini_key']],
            CURLOPT_POSTFIELDS => json_encode(['contents' => [['role' => 'user', 'parts' => [['text' => $prompt]]]],
                'generationConfig' => ['responseMimeType' => 'application/json', 'temperature' => 0.3]])]);
        $raw = curl_exec($ch); $code = curl_getinfo($ch, CURLINFO_HTTP_CODE); curl_close($ch);
        if ($code === 404) { $err = "Model $model není dostupný."; continue; }
        $j = json_decode((string)$raw, true);
        if ($code !== 200) { $err = 'Gemini: ' . ($j['error']['message'] ?? "HTTP $code"); if ($code === 400 || $code === 403 || $code === 429) break; continue; }
        $txt = $j['candidates'][0]['content']['parts'][0]['text'] ?? '';
        $txt = preg_replace('/^```(json)?|```$/m', '', trim($txt));
        $t = json_decode($txt, true);
        if (!is_array($t)) { $err = 'Gemini vrátil nečitelnou odpověď.'; continue; }
        return ['title' => trim(strip_tags((string)($t['title'] ?? ''))), 'seo_title' => trim(strip_tags((string)($t['seo_title'] ?? ''))),
                'teaser' => trim(strip_tags((string)($t['teaser'] ?? ''))), 'content' => sanitize_html((string)($t['content_html'] ?? '')), 'slug' => ''];
    }
    throw new Exception($err ?: 'Překlad se nepodařil.');
}

/* ---------- rendering ---------- */
function fmt_date(string $iso, string $lang): string {
    global $CONF;
    if (!preg_match('/^(\d{4})-(\d{2})-(\d{2})/', $iso, $m)) return '';
    [$y, $mo, $d] = [(int)$m[1], (int)$m[2], (int)$m[3]];
    $mn = $CONF['months'][$lang][$mo - 1] ?? $mo;
    return $lang === 'en' ? "$mn $d, $y" : "$d. $mn $y";
}
function admin_entries(): array {   // published admin versions as list entries
    $out = [];
    foreach (all_posts() as $p) {
        if (empty($p['published'])) continue;
        foreach ($p['versions'] as $l => $v) {
            if (empty($v['published_slug'])) continue;
            $out[] = ['slug' => $v['published_slug'], 'lang' => $l, 'group' => 'a' . $p['id'], 'iso' => substr((string)$p['iso'], 0, 10),
                      'title' => $v['seo_title'] ?: $v['title'], 'list_title' => $v['title'], 'teaser' => $v['teaser'], 'thumb' => $p['thumb'], 'admin' => true];
        }
    }
    return $out;
}
function all_entries(): array {
    global $STATIC;
    $all = array_merge($STATIC['posts'], admin_entries());
    usort($all, fn($a, $b) => strcmp($b['iso'], $a['iso']));
    return $all;
}
function sorted_for(string $lang): array {
    $all = all_entries();
    return array_merge(array_values(array_filter($all, fn($p) => $p['lang'] === $lang)), array_values(array_filter($all, fn($p) => $p['lang'] !== $lang)));
}
function card(array $p, string $lang): string {
    global $TPL, $CONF;
    static $tpl = [];
    $tpl[$lang] ??= (string)file_get_contents("$TPL/card.$lang.html");
    return strtr($tpl[$lang], ['__SLUG__' => h($p['slug']), '__THUMB__' => h($p['thumb']), '__H1__' => h($p['list_title']),
        '__BADGE__' => h($CONF['badge'][$p['lang']] ?? strtoupper($p['lang'])), '__DATE__' => h(fmt_date($p['iso'], $lang)), '__TEASER__' => h($p['teaser'])]);
}
function cards(array $list, string $lang): string { return '<div class="posts">' . implode('', array_map(fn($p) => card($p, $lang), $list)) . '</div>'; }
function list_same(string $lang): array { return array_values(array_filter(sorted_for($lang), fn($p) => $p['lang'] === $lang)); }
function list_other(string $lang): array {
    $all = sorted_for($lang);
    $have = []; foreach ($all as $p) if ($p['lang'] === $lang && $p['group']) $have[$p['group']] = 1;
    $other = array_values(array_filter($all, fn($p) => $p['lang'] !== $lang && !($p['group'] && isset($have[$p['group']]))));
    $pref = $other; usort($pref, fn($a, $b) => ($a['lang'] !== 'en') <=> ($b['lang'] !== 'en'));
    $seen = []; $keep = [];
    foreach ($pref as $p) { if ($p['group'] && isset($seen[$p['group']])) continue; if ($p['group']) $seen[$p['group']] = 1; $keep[$p['slug']] = 1; }
    return array_values(array_filter($other, fn($p) => isset($keep[$p['slug']])));
}
function replace_region(string $file, string $name, string $html): void {
    if (!is_file($file)) return;
    $s = (string)file_get_contents($file);
    $n = preg_replace('#<!--NP:' . $name . '-->.*?<!--/NP:' . $name . '-->#s', '<!--NP:' . $name . '-->' . str_replace(['\\', '$'], ['\\\\', '\\$'], $html) . '<!--/NP:' . $name . '-->', $s, 1, $cnt);
    if ($cnt && $n !== $s) file_put_contents($file, $n, LOCK_EX);
}
function page_file(string $path): string { global $WEB; return $WEB . rtrim($path, '/') . '/index.html'; }

function np_regen_all(): void {
    global $LANGS, $CONF, $TPL, $STATIC, $WEB;
    if (empty($CONF)) return;
    foreach ($LANGS as $l) {
        $bf = page_file($CONF['blog_path'][$l]);
        replace_region($bf, 'LIST-SAME', cards(list_same($l), $l));
        replace_region($bf, 'LIST-OTHER', cards(list_other($l), $l));
        // homepage: two newest in the page language, then the editors' picks
        $pick = array_slice(list_same($l), 0, 2);
        $by = []; foreach (all_entries() as $p) $by[$p['slug']] = $p;
        foreach ($CONF['home_defaults'] as $s) { if (count($pick) >= 4) break; if (isset($by[$s]) && !in_array($by[$s], $pick, true)) $pick[] = $by[$s]; }
        $hc = (string)file_get_contents("$TPL/homecard.$l.html"); $html = '';
        foreach ($pick as $i => $p) $html .= strtr($hc, ['__SLUG__' => h($p['slug']), '__THUMB__' => h($p['thumb']), '__H1__' => h($p['list_title']),
            '__TEASER__' => h($p['teaser']), '__BADGE__' => h($CONF['badge'][$p['lang']]), '__CAT__' => h($CONF['cats'][$l][$i] ?? '')]);
        replace_region(page_file($CONF['home_path'][$l]), 'HOME-POSTS', $html);
    }
    // sitemap: all posts with their translations
    $groups = []; foreach (all_entries() as $p) if ($p['group']) $groups[$p['group']][$p['lang']] = $p['slug'];
    $x = '';
    foreach (all_entries() as $p) {
        $alts = '';
        if ($p['group'] && count($groups[$p['group']]) > 1)
            foreach ($groups[$p['group']] as $gl => $gs) $alts .= '<xhtml:link rel="alternate" hreflang="' . $CONF['hreflang'][$gl] . '" href="' . $CONF['base'] . '/' . $gs . '"/>';
        $x .= '<url><loc>' . $CONF['base'] . '/' . h($p['slug']) . '</loc><lastmod>' . h($p['iso']) . '</lastmod>' . $alts . "</url>\n";
    }
    $sm = $WEB . '/sitemap.xml';
    if (is_file($sm)) {
        $s = (string)file_get_contents($sm);
        $n = preg_replace('#<!--NP:POSTS-->.*?<!--/NP:POSTS-->#s', '<!--NP:POSTS-->' . "\n" . str_replace(['\\', '$'], ['\\\\', '\\$'], $x) . '<!--/NP:POSTS-->', $s, 1);
        if ($n) file_put_contents($sm, $n, LOCK_EX);
    }
    // re-render admin post pages (keeps "more articles" and language links current)
    foreach (all_posts() as $p) if (!empty($p['published'])) write_post_pages($p);
}

function write_post_pages(array $p): void {
    global $TPL, $CONF, $WEB, $LANGS;
    $tr = []; foreach ($p['versions'] as $l => $v) if (!empty($v['published_slug'])) $tr[$l] = '/' . $v['published_slug'];
    foreach ($p['versions'] as $l => $v) {
        if (empty($v['published_slug'])) continue;
        $slug = $v['published_slug']; $path = '/' . $slug;
        $tpl = (string)file_get_contents("$TPL/post.$l.html");
        $alts = '';
        if (count($tr) > 1) foreach ($tr as $tl => $tp) $alts .= '<link rel="alternate" hreflang="' . $CONF['hreflang'][$tl] . '" href="' . $CONF['base'] . $tp . "\">\n";
        $more = array_slice(array_values(array_filter(sorted_for($l), fn($e) => $e['slug'] !== $slug && !($e['group'] === 'a' . $p['id']))), 0, 3);
        $iso = substr((string)$p['iso'], 0, 10);
        $title = $v['seo_title'] ?: $v['title'];
        $ld = [
            ['@context' => 'https://schema.org', '@type' => 'BlogPosting', 'headline' => $v['title'], 'description' => $v['teaser'],
             'inLanguage' => $CONF['hreflang'][$l], 'mainEntityOfPage' => $CONF['base'] . $path, 'image' => $CONF['base'] . '/assets/img/' . $p['thumb'],
             'datePublished' => $iso, 'dateModified' => substr((string)$p['updated'], 0, 10),
             'author' => ['@type' => 'Person', 'name' => $p['author'], 'url' => $CONF['base'] . $CONF['about_path'][$l]],
             'publisher' => ['@type' => 'Organization', 'name' => 'NorthPeak Staffing', 'logo' => ['@type' => 'ImageObject', 'url' => $CONF['base'] . '/assets/img/symbol.webp']]],
            ['@context' => 'https://schema.org', '@type' => 'BreadcrumbList', 'itemListElement' => [
                ['@type' => 'ListItem', 'position' => 1, 'name' => $CONF['home_label'][$l], 'item' => $CONF['base'] . $CONF['home_path'][$l]],
                ['@type' => 'ListItem', 'position' => 2, 'name' => $CONF['blog_label'][$l], 'item' => $CONF['base'] . $CONF['blog_path'][$l]],
                ['@type' => 'ListItem', 'position' => 3, 'name' => $v['title'], 'item' => $CONF['base'] . $path]]],
        ];
        $rep = ['__ALTERNATES__' => $alts, '__SLUG__' => h($slug), '__TITLE__' => h($title . ' | NorthPeak'), '__DESC__' => h($v['teaser']),
                '__H1__' => h($v['title']), '__ISO__' => h($iso), '__DATE__' => h(fmt_date($iso, $l)), '__AUTHOR__' => h($p['author']),
                '__THUMB__' => h($p['thumb']), '__OGIMG__' => h($CONF['base'] . '/assets/img/' . $p['thumb']),
                '__MORE__' => cards($more, $l), '__JSONLD__' => str_replace('</', '<\/', json_encode($ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)),
                '__CONTENT__' => $v['content']];
        foreach ($LANGS as $sl) $rep['__SW_' . strtoupper($sl) . '__'] = $tr[$sl] ?? $CONF['blog_path'][$sl];
        $html = strtr($tpl, $rep);
        @mkdir($WEB . $path, 0755, true);
        file_put_contents($WEB . $path . '/index.html', $html, LOCK_EX);
        touch($WEB . $path . '/.np-admin');
    }
}
function unpublish_files(array $p): void {
    global $WEB;
    foreach ($p['versions'] as $v) {
        $s = $v['published_slug'] ?? '';
        if ($s && is_file("$WEB/$s/.np-admin")) { @unlink("$WEB/$s/index.html"); @unlink("$WEB/$s/.np-admin"); @rmdir("$WEB/$s"); }
    }
}
function publish(array $p): void {
    $p = jread(post_file($p['id']));
    if (empty($p['thumb'])) throw new Exception('Před publikací nahrajte úvodní obrázek.');
    if (empty($p['versions'])) throw new Exception('Článek nemá žádný text.');
    foreach ($p['versions'] as $l => $v) if ($v['content'] === '' || $v['teaser'] === '') throw new Exception("Verze $l nemá vyplněný úvod nebo text.");
    // slug changed since last publish → remove the old page
    foreach ($p['versions'] as $l => $v) {
        if (!empty($v['published_slug']) && $v['published_slug'] !== $v['slug']) unpublish_files(['versions' => [$v]]);
    }
    foreach ($p['versions'] as $l => &$v) { $v['published_slug'] = $v['slug']; } unset($v);
    $p['published'] = true; $p['iso'] = $p['iso'] ?: date('Y-m-d');
    jwrite(post_file($p['id']), $p);
    np_regen_all();
}

/* ---------- HTML ---------- */
$needSetup = empty($cfg['pass_hash']);
?><!DOCTYPE html>
<html lang="cs"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>Administrace blogu – NorthPeak Staffing</title>
<link rel="icon" href="/assets/img/symbol.webp">
<style>
:root{--navy:#0A1E30;--copper:#D96B38;--ice:#EDF3F8;--al:#F7F6F2;--bd:#E5E9EF;--mut:#4B5C6B}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--al);color:var(--navy)}
header{background:var(--navy);color:#fff;padding:12px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px}
header a{color:#fff;opacity:.85;text-decoration:none;margin-left:14px}header b{font-size:16px}
main{max-width:1100px;margin:24px auto;padding:0 16px}
.card{background:#fff;border:1px solid var(--bd);border-radius:14px;padding:20px;margin-bottom:16px}
h1{font-size:22px;margin:0 0 14px}h2{font-size:18px;margin:0 0 10px}
input,select,textarea{width:100%;font:inherit;padding:9px 11px;border:1px solid var(--bd);border-radius:9px;background:#fff;color:inherit}
label{display:block;font-weight:600;font-size:13px;margin:12px 0 4px}
.btn{display:inline-block;border:0;border-radius:999px;padding:9px 18px;font-weight:600;cursor:pointer;background:var(--navy);color:#fff;font:inherit;font-weight:600}
.btn.c{background:var(--copper)}.btn.l{background:var(--ice);color:var(--navy)}.btn.d{background:#fde8e8;color:#a61b1b}.btn:disabled{opacity:.5;cursor:default}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}.sp{flex:1}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px 8px;border-bottom:1px solid var(--bd)}th{font-size:12px;color:var(--mut);text-transform:uppercase}
.tag{display:inline-block;font-size:11px;font-weight:700;border-radius:6px;padding:2px 7px;background:var(--ice);margin-right:4px}.tag.ok{background:#e3f6ea;color:#17663a}
.tabs{display:flex;gap:6px;margin-bottom:-1px}.tabs button{border:1px solid var(--bd);border-bottom:0;background:#eef1f4;border-radius:10px 10px 0 0;padding:8px 14px;cursor:pointer;font:inherit}
.tabs button.on{background:#fff;font-weight:700}.pane{border:1px solid var(--bd);border-radius:0 12px 12px 12px;background:#fff;padding:16px}
.tb{display:flex;gap:4px;flex-wrap:wrap;border:1px solid var(--bd);border-bottom:0;border-radius:9px 9px 0 0;padding:6px;background:#fafbfc}
.tb button{border:1px solid var(--bd);background:#fff;border-radius:6px;padding:4px 9px;cursor:pointer;font:inherit;font-size:13px}
.ed{min-height:320px;border:1px solid var(--bd);border-radius:0 0 9px 9px;padding:12px 14px;background:#fff;outline:none;overflow:auto}
.ed h2{font-size:20px}.ed h3{font-size:17px}.ed p{margin:0 0 10px}
.thumb{width:220px;aspect-ratio:16/10;object-fit:cover;border-radius:10px;border:1px solid var(--bd);background:var(--ice)}
.msg{padding:10px 14px;border-radius:10px;margin-bottom:14px;background:#fff4e5}.msg.ok{background:#e3f6ea}.msg.err{background:#fde8e8}
.hint{font-size:12.5px;color:var(--mut)}.hidden{display:none}
#toast{position:fixed;right:16px;bottom:16px;max-width:420px;z-index:9}
.login{max-width:380px;margin:12vh auto}
</style></head><body>
<header><b>NorthPeak · Administrace blogu</b><?php if ($authed): ?><nav><a href="/" target="_blank">Web ↗</a><a href="#" id="nav-list">Články</a><a href="#" id="nav-set">Nastavení</a><a href="/admin/?a=logout">Odhlásit</a></nav><?php endif; ?></header>
<?php if (!$authed): ?>
<div class="login card">
  <?php if ($msg): ?><div class="msg err"><?= h($msg) ?></div><?php endif; ?>
  <?php if ($needSetup): ?>
  <h1>První nastavení</h1>
  <p class="hint">Zadejte instalační kód a zvolte si heslo do administrace (aspoň 10 znaků).</p>
  <form method="post" action="/admin/?a=setup"><input type="hidden" name="csrf" value="<?= h(csrf()) ?>">
    <label>Instalační kód</label><input name="code" autocomplete="off" required>
    <label>Nové heslo</label><input type="password" name="pass" autocomplete="new-password" required minlength="10">
    <label>Heslo znovu</label><input type="password" name="pass2" autocomplete="new-password" required minlength="10">
    <p><button class="btn c">Uložit a přihlásit</button></p></form>
  <?php else: ?>
  <h1>Přihlášení</h1>
  <form method="post" action="/admin/?a=login"><input type="hidden" name="csrf" value="<?= h(csrf()) ?>">
    <label>Heslo</label><input type="password" name="pass" autocomplete="current-password" required autofocus>
    <p><button class="btn c">Přihlásit</button></p></form>
  <?php endif; ?>
</div>
<?php else: ?>
<main>
  <section id="v-list">
    <div class="row" style="margin-bottom:14px"><h1 style="margin:0">Články</h1><span class="sp"></span><button class="btn c" id="new">+ Nový článek</button></div>
    <div class="card" style="padding:6px 14px"><table><thead><tr><th>Název</th><th>Jazyky</th><th>Stav</th><th>Upraveno</th></tr></thead><tbody id="rows"><tr><td colspan="4">Načítám…</td></tr></tbody></table></div>
    <p class="hint">Starší články, které jsou na webu od začátku, se upravují přímo v kódu webu – tady jsou jen články napsané v administraci.</p>
  </section>

  <section id="v-edit" class="hidden">
    <div class="row" style="margin-bottom:14px"><a href="#" class="btn l" id="back">← Zpět</a><h1 style="margin:0" id="ed-h">Nový článek</h1><span class="sp"></span><span id="ed-state"></span></div>
    <div class="card">
      <div class="row" style="align-items:flex-start;gap:18px">
        <div><label style="margin-top:0">Úvodní obrázek</label><img id="thumb" class="thumb" alt=""><br><input type="file" id="file" accept="image/jpeg,image/png,image/webp" style="margin-top:8px;width:220px"></div>
        <div class="sp" style="min-width:240px">
          <label style="margin-top:0">Původní jazyk článku</label>
          <select id="src"><option value="cs">Čeština</option><option value="en">English</option><option value="de">Deutsch</option></select>
          <label>Autor</label><input id="author">
          <p class="hint">Napište článek v původním jazyce a klikněte na „Přeložit“. Překlady zkontrolujte v záložkách a pak publikujte.</p>
        </div>
      </div>
    </div>
    <div class="tabs" id="tabs"></div>
    <div class="pane">
      <label style="margin-top:0">Nadpis článku</label><input id="f-title" maxlength="140">
      <label>Úvod (zobrazí se ve výpisu a ve vyhledávači, ideálně 120–160 znaků)</label><textarea id="f-teaser" rows="2" maxlength="300"></textarea><div class="hint" id="cnt"></div>
      <label>Text článku</label>
      <div class="tb">
        <button type="button" data-c="formatBlock" data-v="h2">Nadpis</button><button type="button" data-c="formatBlock" data-v="h3">Podnadpis</button>
        <button type="button" data-c="formatBlock" data-v="p">Odstavec</button><button type="button" data-c="bold"><b>B</b></button><button type="button" data-c="italic"><i>I</i></button>
        <button type="button" data-c="insertUnorderedList">• Odrážky</button><button type="button" data-c="insertOrderedList">1. Číslování</button>
        <button type="button" data-c="link">Odkaz</button><button type="button" data-c="removeFormat">Vyčistit</button>
      </div>
      <div class="ed" id="f-content" contenteditable="true"></div>
      <details style="margin-top:12px"><summary class="hint">Pro pokročilé: adresa a titulek pro Google</summary>
        <label>Adresa článku (vyplní se sama z nadpisu)</label><input id="f-slug" placeholder="automaticky">
        <label>Titulek pro Google (nepovinné, max. 60 znaků)</label><input id="f-seo" maxlength="70">
      </details>
    </div>
    <div class="row" style="margin:16px 0 40px">
      <button class="btn l" id="save">Uložit koncept</button>
      <button class="btn" id="translate">Přeložit do ostatních jazyků</button>
      <span class="sp"></span>
      <button class="btn d hidden" id="unpub">Stáhnout z webu</button>
      <button class="btn d" id="del">Smazat</button>
      <button class="btn c" id="publish">Publikovat</button>
    </div>
  </section>

  <section id="v-set" class="hidden">
    <h1>Nastavení</h1>
    <div class="card">
      <h2>Překlady (Gemini)</h2>
      <label>Gemini API klíč</label><input id="s-key" type="password" autocomplete="off" placeholder="vložte klíč z Google AI Studio">
      <div class="hint" id="s-keyinfo"></div>
      <label>Model</label><input id="s-model"><div class="hint">Výchozí „gemini-flash-latest“ – nejnovější rychlý model. Když Google model zruší, administrace zkusí jiný.</div>
      <label>Výchozí autor článků</label><input id="s-author">
    </div>
    <div class="card"><h2>Změna hesla</h2>
      <label>Současné heslo</label><input id="s-old" type="password" autocomplete="current-password">
      <label>Nové heslo (aspoň 10 znaků)</label><input id="s-new" type="password" autocomplete="new-password"></div>
    <button class="btn c" id="s-save">Uložit nastavení</button>
  </section>
</main>
<div id="toast"></div>
<script>
const CSRF = <?= json_encode(csrf()) ?>, LANGS = ['cs','en','de'], NAMES = {cs:'Čeština',en:'English',de:'Deutsch'};
const $ = s => document.querySelector(s);
let post = null, cur = 'cs', settings = {};
function toast(t, cls) { const d = document.createElement('div'); d.className = 'msg ' + (cls||''); d.textContent = t; $('#toast').append(d); setTimeout(() => d.remove(), cls==='err'?9000:4000); }
async function api(a, body) {
  const r = await fetch('/admin/?a=' + a, {method:'POST', headers:{'Content-Type':'application/json','X-CSRF':CSRF}, body: JSON.stringify(body||{})});
  const j = await r.json().catch(() => ({error:'Neplatná odpověď serveru'}));
  if (!r.ok || j.error) { if (j.error === 'csrf') location.reload(); throw new Error(j.error || ('HTTP ' + r.status)); }
  return j;
}
function show(v) { ['list','edit','set'].forEach(x => $('#v-'+x).classList.toggle('hidden', x !== v)); }
async function loadList() {
  show('list');
  const j = await api('list'); settings = j.settings;
  $('#rows').innerHTML = j.posts.length ? j.posts.map(p => `<tr><td><a href="#" data-id="${p.id}">${esc(p.title)}</a></td><td>${p.langs.map(l=>`<span class="tag">${l.toUpperCase()}</span>`).join('')}</td>
    <td>${p.published ? '<span class="tag ok">Na webu</span>' : '<span class="tag">Koncept</span>'}</td><td>${new Date(p.updated).toLocaleString('cs-CZ')}</td></tr>`).join('')
    : '<tr><td colspan="4">Zatím žádné články. Začněte tlačítkem „Nový článek“.</td></tr>';
}
function esc(s) { const d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML; }
function blank() { return {id:'', source_lang:'cs', author: settings.author || 'Vojtěch Machula', thumb:'', published:false, versions:{}}; }
function openPost(p) {
  post = p; cur = p.source_lang || 'cs'; show('edit');
  $('#ed-h').textContent = p.id ? 'Úprava článku' : 'Nový článek';
  $('#src').value = p.source_lang || 'cs'; $('#author').value = p.author || '';
  $('#thumb').src = p.thumb ? '/assets/img/' + p.thumb : '';
  $('#ed-state').innerHTML = p.published ? '<span class="tag ok">Na webu</span>' : '<span class="tag">Koncept</span>';
  $('#unpub').classList.toggle('hidden', !p.published); $('#del').classList.toggle('hidden', !p.id);
  renderTabs(); fill();
}
function renderTabs() {
  $('#tabs').innerHTML = LANGS.map(l => `<button type="button" data-l="${l}" class="${l===cur?'on':''}">${NAMES[l]}${l===($('#src').value)?' (původní)':''}${post.versions[l]&&post.versions[l].title?' ✓':''}</button>`).join('');
}
function fill() {
  const v = post.versions[cur] || {};
  $('#f-title').value = v.title || ''; $('#f-teaser').value = v.teaser || ''; $('#f-content').innerHTML = v.content || '';
  $('#f-slug').value = v.slug || ''; $('#f-seo').value = v.seo_title || ''; count();
}
function grab() {
  const v = {title:$('#f-title').value.trim(), teaser:$('#f-teaser').value.trim(), content:$('#f-content').innerHTML, slug:$('#f-slug').value.trim(), seo_title:$('#f-seo').value.trim()};
  if (v.title || v.teaser || $('#f-content').textContent.trim()) post.versions[cur] = Object.assign(post.versions[cur]||{}, v); else delete post.versions[cur];
  post.source_lang = $('#src').value; post.author = $('#author').value.trim();
}
function count() { const n = $('#f-teaser').value.length; $('#cnt').textContent = n + ' znaků'; }
$('#f-teaser').addEventListener('input', count);
$('#tabs').addEventListener('click', e => { const b = e.target.closest('[data-l]'); if (!b) return; grab(); cur = b.dataset.l; renderTabs(); fill(); });
$('#src').addEventListener('change', () => { grab(); renderTabs(); });
document.querySelector('.tb').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return; $('#f-content').focus();
  if (b.dataset.c === 'link') { const u = prompt('Adresa odkazu (https://…)'); if (u) document.execCommand('createLink', false, u); return; }
  document.execCommand(b.dataset.c, false, b.dataset.v ? '<' + b.dataset.v + '>' : null);
});
$('#f-content').addEventListener('paste', e => {   // keep only clean structure from pasted Word/Docs text
  const html = e.clipboardData.getData('text/html');
  if (!html) return;
  e.preventDefault();
  const t = document.createElement('div'); t.innerHTML = html;
  t.querySelectorAll('style,script,meta,link,title').forEach(x => x.remove());
  t.querySelectorAll('*').forEach(x => { [...x.attributes].forEach(a => { if (!(x.tagName === 'A' && a.name === 'href')) x.removeAttribute(a.name); }); });
  document.execCommand('insertHTML', false, t.innerHTML);
});
async function save(quiet) { grab(); const j = await api('save', {post}); post = j.post; renderTabs(); fill(); if (!quiet) toast('Uloženo.', 'ok'); return post; }
function busy(b, on, label) { b.disabled = on; if (on) { b.dataset.t = b.textContent; b.textContent = label; } else if (b.dataset.t) b.textContent = b.dataset.t; }
$('#save').onclick = () => save().catch(e => toast(e.message, 'err'));
$('#translate').onclick = async () => {
  const b = $('#translate'); grab(); const src = $('#src').value, from = post.versions[src];
  if (!from || !from.title || !from.content) { toast('Nejdřív vyplňte nadpis a text v původním jazyce (' + NAMES[src] + ').', 'err'); return; }
  const targets = LANGS.filter(l => l !== src);
  if (targets.some(l => post.versions[l] && post.versions[l].title) && !confirm('Přepsat stávající překlady?')) return;
  busy(b, true, 'Překládám… (obvykle do minuty)');
  try {
    const res = await Promise.all(targets.map(l => api('translate', {from, source_lang: src, target_lang: l})));   // both languages at once
    targets.forEach((l, i) => { post.versions[l] = Object.assign({}, res[i].version, {slug: (post.versions[l]||{}).slug || ''}); });
    await save(true); toast('Přeloženo. Zkontrolujte prosím překlady v záložkách.', 'ok'); cur = targets[0]; renderTabs(); fill();
  } catch (e) { toast(e.message, 'err'); } finally { busy(b, false); }
};
$('#publish').onclick = async () => {
  const b = $('#publish'); grab();
  const miss = LANGS.filter(l => !(post.versions[l] && post.versions[l].title));
  if (miss.length && !confirm('Článek nemá verzi: ' + miss.map(l => NAMES[l]).join(', ') + '. Publikovat jen hotové jazyky?')) return;
  busy(b, true, 'Publikuji…');
  try { const j = await api('publish', {post}); openPost(j.post); toast('Článek je na webu.', 'ok'); }
  catch (e) { toast(e.message, 'err'); } finally { busy(b, false); }
};
$('#unpub').onclick = async () => { if (!confirm('Stáhnout článek z webu? Zůstane uložený jako koncept.')) return;
  try { await api('unpublish', {id: post.id}); post.published = false; openPost(post); toast('Článek už není na webu.', 'ok'); } catch (e) { toast(e.message, 'err'); } };
$('#del').onclick = async () => { if (!confirm('Opravdu článek smazat? Zmizí i z webu a nejde to vrátit.')) return;
  try { await api('delete', {id: post.id}); toast('Smazáno.', 'ok'); loadList(); } catch (e) { toast(e.message, 'err'); } };
$('#file').onchange = e => {
  const f = e.target.files[0]; if (!f) return;
  if (f.size > 12e6) { toast('Obrázek je příliš velký (max. 12 MB).', 'err'); return; }
  const r = new FileReader();
  r.onload = async () => { try { const j = await api('upload', {data: r.result}); post.thumb = j.thumb; $('#thumb').src = '/assets/img/' + j.thumb; toast('Obrázek nahrán.', 'ok'); } catch (er) { toast(er.message, 'err'); } };
  r.readAsDataURL(f);
};
$('#rows').addEventListener('click', async e => { const a = e.target.closest('[data-id]'); if (!a) return; e.preventDefault(); const j = await api('get', {id: a.dataset.id}); openPost(j.post); });
$('#new').onclick = () => openPost(blank());
$('#back').onclick = e => { e.preventDefault(); loadList(); };
$('#nav-list').onclick = e => { e.preventDefault(); loadList(); };
$('#nav-set').onclick = async e => { e.preventDefault(); const j = await api('list'); settings = j.settings; show('set');
  $('#s-key').value = ''; $('#s-keyinfo').textContent = settings.has_key ? 'Klíč je uložený (končí na …' + settings.key_end + '). Nový zadejte jen při změně.' : 'Klíč zatím není uložený.';
  $('#s-model').value = settings.model; $('#s-author').value = settings.author; $('#s-old').value = $('#s-new').value = ''; };
$('#s-save').onclick = async () => { try { await api('settings', {gemini_key: $('#s-key').value, model: $('#s-model').value, author: $('#s-author').value, old_pass: $('#s-old').value, new_pass: $('#s-new').value});
  toast('Nastavení uloženo.', 'ok'); $('#nav-set').click(); } catch (e) { toast(e.message, 'err'); } };
loadList().catch(e => toast(e.message, 'err'));
</script>
<?php endif; ?>
</body></html>
