<?php
/**
 * Password gate for the staging site (new.northpeakstaffing.com).
 * First visit: the owner sets the password. Then: login form -> 180-day cookie.
 */
declare(strict_types=1);
header('X-Robots-Tag: noindex, nofollow');
header('Cache-Control: no-store');
$STATE = dirname(__DIR__) . '/.deploy';
$hashFile = "$STATE/preview.hash";
$tokFile  = "$STATE/preview.token";
if (!is_dir($STATE)) mkdir($STATE, 0700, true);
if (!is_file($tokFile)) file_put_contents($tokFile, bin2hex(random_bytes(24)));
$tok = trim(file_get_contents($tokFile));
$hasPw = is_file($hashFile);
$msg = '';
$next = $_POST['next'] ?? ($_SERVER['REQUEST_URI'] ?? '/');
if (!is_string($next) || !str_starts_with($next, '/') || str_starts_with($next, '//') || str_starts_with($next, '/_gate')) $next = '/';

function grant(string $tok, string $next): void {
    setcookie('np_preview', $tok, ['expires' => time() + 180 * 86400, 'path' => '/', 'secure' => true, 'httponly' => true, 'samesite' => 'Lax']);
    header('Location: ' . $next, true, 303);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $pw = (string)($_POST['pw'] ?? '');
    if (!$hasPw) {
        $pw2 = (string)($_POST['pw2'] ?? '');
        if (strlen($pw) < 8) $msg = 'Heslo musí mít aspoň 8 znaků.';
        elseif ($pw !== $pw2) $msg = 'Hesla se neshodují.';
        else { file_put_contents($hashFile, password_hash($pw, PASSWORD_DEFAULT)); grant($tok, $next); }
    } else {
        $fails = "$STATE/gate.fails";
        $f = is_file($fails) ? (int)file_get_contents($fails) : 0;
        if ($f > 20 && time() - filemtime($fails) < 600) { $msg = 'Příliš mnoho pokusů, zkuste to za 10 minut.'; }
        elseif (password_verify($pw, trim(file_get_contents($hashFile)))) { @unlink($fails); grant($tok, $next); }
        else { file_put_contents($fails, (string)($f + 1)); $msg = 'Nesprávné heslo.'; usleep(400000); }
    }
}
http_response_code(401);
?><!DOCTYPE html>
<html lang="cs"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>NorthPeak – testovací verze</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#032f40;font:16px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;color:#222}
form{background:#fff;padding:32px 30px;border-radius:14px;width:min(380px,92vw);box-shadow:0 20px 50px rgba(0,0,0,.3)}
h1{font:400 24px/1.2 Georgia,serif;margin:0 0 6px;color:#032f40}p{margin:0 0 18px;color:#555;font-size:14px}
label{display:block;font-size:13px;font-weight:600;margin:12px 0 4px}input{width:100%;padding:12px;border:1px solid #ccd;border-radius:8px;font-size:16px;box-sizing:border-box}
button{margin-top:18px;width:100%;padding:13px;border:0;border-radius:999px;background:#f78152;color:#fff;font-weight:600;font-size:16px;cursor:pointer}
.err{color:#b3261e;font-weight:600;margin-top:12px}
</style></head><body>
<form method="post">
  <h1>NorthPeak – testovací verze</h1>
  <?php if (!$hasPw): ?>
    <p>První spuštění: nastavte heslo, kterým se bude testovací web otevírat (min. 8 znaků).</p>
    <label for="pw">Nové heslo</label><input id="pw" name="pw" type="password" autocomplete="new-password" required minlength="8" autofocus>
    <label for="pw2">Heslo znovu</label><input id="pw2" name="pw2" type="password" autocomplete="new-password" required minlength="8">
    <button type="submit">Nastavit heslo a vstoupit</button>
  <?php else: ?>
    <p>Tato stránka je chráněná heslem.</p>
    <label for="pw">Heslo</label><input id="pw" name="pw" type="password" autocomplete="current-password" required autofocus>
    <button type="submit">Vstoupit</button>
  <?php endif; ?>
  <input type="hidden" name="next" value="<?= htmlspecialchars($next, ENT_QUOTES) ?>">
  <?php if ($msg): ?><div class="err"><?= htmlspecialchars($msg) ?></div><?php endif; ?>
</form>
</body></html>
