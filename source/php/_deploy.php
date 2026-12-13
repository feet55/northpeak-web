<?php
/**
 * NorthPeak – deploy from GitHub (public repo) into this web root.
 *
 * Call:  https://<host>/_deploy.php?run=1
 * - clones / updates the repo into ../.repo (shallow)
 * - copies repo/site/* into this folder, removes files that no longer exist
 * - keeps: cv (CV builder link), .well-known, anything listed in $KEEP
 * - on the staging host (new.*) it inserts the password gate into .htaccess
 */
declare(strict_types=1);
header('Content-Type: text/plain; charset=utf-8');
header('X-Robots-Tag: noindex');
set_time_limit(300);

$REPO_URL = 'https://github.com/feet55/northpeak-web.git';
$BRANCH   = 'main';
$ROOT     = __DIR__;                       // web root of this host
$BASE     = dirname($ROOT);                // /northpeakstaffing.com
$REPO     = $BASE . '/.repo';
$STATE    = $BASE . '/.deploy';
$KEEP     = ['cv', '.well-known', '.user.ini'];
$STAGING  = str_starts_with(strtolower($_SERVER['HTTP_HOST'] ?? ''), 'new.');

if (($_GET['run'] ?? '') !== '1') { echo "NorthPeak deploy. Use ?run=1\n"; exit; }
if (!is_dir($STATE)) mkdir($STATE, 0700, true);
$lock = $STATE . '/deploy.lock';
if (file_exists($lock) && time() - filemtime($lock) < 20) { http_response_code(429); echo "Deploy already running / too soon, try again in 20 s.\n"; exit; }
touch($lock);

function sh(string $cmd): string {
    $out = []; $rc = 0;
    exec($cmd . ' 2>&1', $out, $rc);
    $o = implode("\n", $out);
    echo "$ $cmd\n$o\n[rc=$rc]\n";
    if ($rc !== 0) throw new RuntimeException("command failed: $cmd");
    return $o;
}
function rrmdir(string $p): void {
    if (is_link($p) || is_file($p)) { @unlink($p); return; }
    if (!is_dir($p)) return;
    foreach (scandir($p) as $f) { if ($f === '.' || $f === '..') continue; rrmdir("$p/$f"); }
    @rmdir($p);
}
function copy_tree(string $src, string $dst, array &$seen, string $rel = ''): int {
    $n = 0;
    if (!is_dir($dst)) mkdir($dst, 0755, true);
    foreach (scandir($src) as $f) {
        if ($f === '.' || $f === '..') continue;
        $s = "$src/$f"; $d = "$dst/$f"; $r = ltrim("$rel/$f", '/');
        $seen[$r] = true;
        if (is_dir($s)) { $n += copy_tree($s, $d, $seen, $r); continue; }
        if (!file_exists($d) || filesize($d) !== filesize($s) || md5_file($d) !== md5_file($s)) {
            copy($s, $d); $n++;
        }
    }
    return $n;
}
function prune(string $dst, array $seen, array $keep, string $rel = ''): int {
    $n = 0;
    foreach (scandir($dst) as $f) {
        if ($f === '.' || $f === '..') continue;
        $r = ltrim("$rel/$f", '/');
        if ($rel === '' && in_array($f, $keep, true)) continue;
        if (!isset($seen[$r])) { rrmdir("$dst/$f"); $n++; continue; }
        if (is_dir("$dst/$f") && !is_link("$dst/$f")) $n += prune("$dst/$f", $seen, $keep, $r);
    }
    return $n;
}

try {
    $t0 = microtime(true);
    if (!is_dir("$REPO/.git")) {
        rrmdir($REPO);
        sh('git clone --depth 1 --branch ' . escapeshellarg($BRANCH) . ' ' . escapeshellarg($REPO_URL) . ' ' . escapeshellarg($REPO));
    } else {
        sh('git -C ' . escapeshellarg($REPO) . ' fetch --depth 1 origin ' . escapeshellarg($BRANCH));
        sh('git -C ' . escapeshellarg($REPO) . ' reset --hard FETCH_HEAD');
    }
    $rev = trim(sh('git -C ' . escapeshellarg($REPO) . ' log -1 --format=%h\ %s'));
    $seen = [];
    $copied = copy_tree("$REPO/site", $ROOT, $seen);
    // deploy + gate scripts come from repo/source/php
    foreach (['_deploy.php', '_gate.php'] as $f) {
        $s = "$REPO/source/php/$f";
        if (is_file($s)) { copy($s, "$ROOT/$f"); $seen[$f] = true; }
    }
    $removed = prune($ROOT, $seen, $KEEP);

    // CV builder: same code as cv.northpeakstaffing.com
    $cv = "$ROOT/cv";
    if (!file_exists($cv) && !is_link($cv)) {
        $ok = @symlink('../cv', $cv);
        echo "cv symlink: " . ($ok ? 'created' : 'FAILED') . "\n";
    } else {
        echo "cv: " . (is_link($cv) ? 'symlink -> ' . readlink($cv) : 'directory') . "\n";
    }

    // .htaccess – staging gate
    $ht = @file_get_contents("$ROOT/.htaccess") ?: '';
    if ($STAGING) {
        // staging is never indexed
        file_put_contents("$ROOT/robots.txt", "User-agent: *\nDisallow: /\n");
    }
    if ($STAGING && is_file("$STATE/gate.off")) {
        $ht = str_replace('#__STAGING_GATE__', "Header always set X-Robots-Tag \"noindex, nofollow\"", $ht);
        file_put_contents("$ROOT/.htaccess", $ht);
        echo "staging gate: OFF (gate.off present)\n";
    } elseif ($STAGING) {
        $tokFile = "$STATE/preview.token";
        if (!is_file($tokFile)) file_put_contents($tokFile, bin2hex(random_bytes(24)));
        $tok = trim(file_get_contents($tokFile));
        $gate = "Header always set X-Robots-Tag \"noindex, nofollow\"\n"
              . "RewriteCond %{REQUEST_URI} !^/_gate\\.php\n"
              . "RewriteCond %{REQUEST_URI} !^/_deploy\\.php\n"
              . "RewriteCond %{REQUEST_URI} !^/assets/\n"
              . "RewriteCond %{HTTP_COOKIE} !(^|;\\s*)np_preview=$tok\n"
              . "RewriteRule ^ /_gate.php [L]";
        $ht = str_replace('#__STAGING_GATE__', $gate, $ht);
        file_put_contents("$ROOT/.htaccess", $ht);
        echo "staging gate: on\n";
    }
    printf("\nOK  %s\ncopied %d, removed %d, %.1f s\n", $rev, $copied, $removed, microtime(true) - $t0);
} catch (Throwable $e) {
    http_response_code(500);
    echo "\nERROR: " . $e->getMessage() . "\n";
} finally {
    @unlink($lock);
    @touch($lock); // keeps the 20 s rate limit
}
