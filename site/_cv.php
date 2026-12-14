<?php
/**
 * Serves the CV builder at /cv/ straight from the hosting folder ../cv
 * (the same files that run on cv.northpeakstaffing.com – one codebase).
 * .htaccess:  RewriteRule ^cv/(.*)$ /_cv.php?__cvp=$1 [L,QSA]
 */
declare(strict_types=1);
$base = realpath(dirname(__DIR__) . '/cv');
if ($base === false) { http_response_code(503); exit('CV builder not available'); }

$p = (string)($_GET['__cvp'] ?? '');
unset($_GET['__cvp']);
$p = ltrim(str_replace(["\0", '\\'], ['', '/'], $p), '/');
if ($p === '') $p = 'index.html';

function deny(int $code = 404): never { http_response_code($code); header('Content-Type: text/plain'); exit($code === 403 ? 'Forbidden' : 'Not found'); }

// never expose data/config/helper files
$lower = strtolower($p);
if (preg_match('~(^|/)\.|(^|/)_data(/|$)|(^|/)config(\.sample)?\.php$|(^|/)_lib\.php$~', $lower)) deny(403);

$f = realpath($base . '/' . $p);
if ($f === false || ($f !== $base && !str_starts_with($f, $base . DIRECTORY_SEPARATOR))) deny();
if (is_dir($f)) {
    if (!str_ends_with($p, '/') && $p !== 'index.html') { header('Location: /cv/' . $p . '/', true, 301); exit; }
    foreach (['index.html', 'index.php'] as $idx) { if (is_file("$f/$idx")) { $f = "$f/$idx"; break; } }
    if (is_dir($f)) deny();
}
$ext = strtolower(pathinfo($f, PATHINFO_EXTENSION));

if ($ext === 'php') {
    chdir(dirname($f));
    $_SERVER['SCRIPT_FILENAME'] = $f;
    $_SERVER['SCRIPT_NAME'] = $_SERVER['PHP_SELF'] = '/cv/' . substr($f, strlen($base) + 1);
    require $f;
    exit;
}

$types = [
    'html' => 'text/html; charset=utf-8', 'css' => 'text/css; charset=utf-8', 'js' => 'text/javascript; charset=utf-8',
    'mjs' => 'text/javascript; charset=utf-8', 'json' => 'application/json', 'svg' => 'image/svg+xml',
    'png' => 'image/png', 'jpg' => 'image/jpeg', 'jpeg' => 'image/jpeg', 'webp' => 'image/webp', 'gif' => 'image/gif',
    'ico' => 'image/x-icon', 'woff2' => 'font/woff2', 'woff' => 'font/woff', 'ttf' => 'font/ttf',
    'txt' => 'text/plain; charset=utf-8', 'md' => 'text/plain; charset=utf-8', 'pdf' => 'application/pdf', 'map' => 'application/json',
];
if (!isset($types[$ext])) deny(403);

$mtime = filemtime($f);
$etag = '"' . dechex($mtime) . '-' . dechex(filesize($f)) . '"';
header('Content-Type: ' . $types[$ext]);
header('ETag: ' . $etag);
header('Last-Modified: ' . gmdate('D, d M Y H:i:s', $mtime) . ' GMT');
header('Cache-Control: ' . ($ext === 'html' ? 'no-cache' : 'public, max-age=86400'));
if (($_SERVER['HTTP_IF_NONE_MATCH'] ?? '') === $etag) { http_response_code(304); exit; }
header('Content-Length: ' . filesize($f));
readfile($f);
