<?php
/**
 * Open positions from RecruitCRM, served as JSON for /jobs pages.
 * Reads the public job list of the account (the same data the RecruitCRM
 * jobs page shows), keeps a 10-minute cache and falls back to the last
 * good copy when RecruitCRM is unreachable. Closed jobs disappear on the
 * next refresh because they are no longer in the list.
 */
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex');

const NP_ACCOUNT = 'NorthPeak_Staffing_sro_jobs';
const NP_TTL = 600;
$cache = sys_get_temp_dir() . '/np_jobs_cache.json';

function np_fetch() {
    $url = 'https://albatross.recruitcrm.io/v1/external-pages/jobs-by-account/get?account=' . NP_ACCOUNT . '&batch=true';
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => json_encode(['search_data' => '', 'limit' => 100, 'offset' => 0, 'onlyJobs' => true]),
        CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'Accept: application/json'],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 10,
    ]);
    $raw = curl_exec($ch);
    $code = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    if ($raw === false || $code !== 200) return null;
    $j = json_decode($raw, true);
    if (!is_array($j) || ($j['message_type'] ?? '') !== 'is-success' || !isset($j['data']['jobs'])) return null;
    $out = [];
    foreach ($j['data']['jobs'] as $job) {
        $html = (string)($job['jdtext'] ?? '');
        $html = strip_tags($html, '<p><br><ul><ol><li><strong><b><em><i><h2><h3><h4>');
        $html = preg_replace('/<(\w+)\s[^>]*>/', '<$1>', $html);   // drop all attributes
        $out[] = [
            'id' => preg_replace('/[^A-Za-z0-9]/', '', (string)$job['slug']),
            'title' => trim((string)$job['name']),
            'city' => trim((string)($job['city'] ?? '')),
            'locality' => trim((string)($job['locality'] ?? '')),
            'postalcode' => trim((string)($job['postalcode'] ?? '')),
            'html' => $html,
        ];
    }
    return ['updated' => gmdate('c'), 'jobs' => $out];
}

$data = null;
if (is_file($cache) && time() - filemtime($cache) < NP_TTL) {
    $data = json_decode(file_get_contents($cache), true);
}
if (!$data) {
    $fresh = np_fetch();
    if ($fresh) {
        $data = $fresh;
        @file_put_contents($cache, json_encode($data, JSON_UNESCAPED_UNICODE), LOCK_EX);
    } elseif (is_file($cache)) {
        $data = json_decode(file_get_contents($cache), true);   // stale copy is better than nothing
        $data['stale'] = true;
    }
}
if (!$data) {
    http_response_code(503);
    echo json_encode(['jobs' => [], 'error' => 'unavailable']);
    exit;
}
header('Cache-Control: public, max-age=300');
echo json_encode($data, JSON_UNESCAPED_UNICODE);
