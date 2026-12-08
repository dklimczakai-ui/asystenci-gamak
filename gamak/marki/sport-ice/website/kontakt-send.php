<?php
/**
 * sportice.pl — wysyłka formularza zapytania o wycenę.
 * Kopia mechanizmu z gamak.eu / padelraze.com. Wysyła zapytanie z serwera hostingu
 * na biuro@gamak.eu (główna skrzynka obsługiwana przez biuro) z kopią na biuro@sportice.pl.
 * Zwraca JSON: {"ok": true|false}. Przy błędzie app.js otwiera program pocztowy.
 * Bez zewnętrznych usług, bez bazy danych, bez zapisu treści zapytań na dysku.
 */

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex, nofollow');

const MAIL_TO = 'biuro@gamak.eu';
const MAIL_CC = 'biuro@sportice.pl';
const MAIL_FROM = 'biuro@sportice.pl';
const RATE_LIMIT = 5;          // maks. liczba zgłoszeń z jednego adresu IP...
const RATE_WINDOW = 3600;      // ...w ciągu godziny

function respond($code, $data)
{
    http_response_code($code);
    echo json_encode($data);
    exit;
}

function cut($value, $max)
{
    return function_exists('mb_substr') ? mb_substr($value, 0, $max, 'UTF-8') : substr($value, 0, $max);
}

/** Pole wielowierszowe (treść wiadomości). */
function field($key, $max)
{
    $value = isset($_POST[$key]) && is_string($_POST[$key]) ? $_POST[$key] : '';
    $value = trim(str_replace(array("\r", "\0"), '', $value));
    return cut($value, $max);
}

/** Pole jednowierszowe — bez znaków nowej linii (ochrona nagłówków maila). */
function line($key, $max)
{
    $value = field($key, $max);
    $clean = preg_replace('/\s+/u', ' ', $value);
    if ($clean === null) {
        // nieprawidłowe kodowanie znaków — czyścimy bez trybu Unicode zamiast gubić treść
        $clean = preg_replace('/\s+/', ' ', $value);
    }
    return trim((string) $clean);
}

function header_text($text)
{
    $text = str_replace(array("\r", "\n"), ' ', $text);
    return function_exists('mb_encode_mimeheader')
        ? mb_encode_mimeheader($text, 'UTF-8', 'B', "\r\n")
        : '=?UTF-8?B?' . base64_encode($text) . '?=';
}

if (!isset($_SERVER['REQUEST_METHOD']) || $_SERVER['REQUEST_METHOD'] !== 'POST') {
    respond(405, array('ok' => false, 'error' => 'method'));
}

// Zgłoszenia tylko z naszej strony
$origin = isset($_SERVER['HTTP_ORIGIN']) ? $_SERVER['HTTP_ORIGIN'] : '';
if ($origin !== '' && !preg_match('~^https://(www\.)?sportice\.pl$~i', $origin)) {
    respond(403, array('ok' => false, 'error' => 'origin'));
}

// Pułapki na boty: ukryte pole oraz zbyt szybkie wypełnienie. Botowi odpowiadamy "ok", nic nie wysyłamy.
$elapsed = isset($_POST['elapsed']) ? (int) $_POST['elapsed'] : -1;
if (line('website', 200) !== '' || ($elapsed >= 0 && $elapsed < 2000)) {
    respond(200, array('ok' => true));
}

$name = line('name', 120);
$email = line('email', 160);
$phone = line('phone', 40);
$company = line('company', 120);
$org = line('org', 80);
$model = line('model', 80);
$rink = line('rink', 80);
$message = field('message', 5000);
$consent = line('rodo', 10) !== '';
$page = line('page', 200);

if (strlen($name) < 2 || strlen($message) < 5 || !filter_var($email, FILTER_VALIDATE_EMAIL) || !$consent) {
    respond(422, array('ok' => false, 'error' => 'validation'));
}

// Limit zgłoszeń z jednego adresu IP (plik tymczasowy zawiera wyłącznie znaczniki czasu)
$ip = isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : 'unknown';
$rateFile = rtrim(sys_get_temp_dir(), '/\\') . '/sportice_form_' . md5($ip) . '.txt';
$now = time();
$hits = array();
if (is_readable($rateFile)) {
    foreach (explode("\n", (string) @file_get_contents($rateFile)) as $stamp) {
        $stamp = (int) $stamp;
        if ($stamp > $now - RATE_WINDOW) {
            $hits[] = $stamp;
        }
    }
}
if (count($hits) >= RATE_LIMIT) {
    respond(429, array('ok' => false, 'error' => 'rate'));
}
$hits[] = $now;
@file_put_contents($rateFile, implode("\n", $hits), LOCK_EX);

$none = 'nie podano';
$rows = array(
    'Imię i nazwisko' => $name,
    'E-mail' => $email,
    'Telefon' => $phone !== '' ? $phone : $none,
    'Organizacja / obiekt' => $company !== '' ? $company : $none,
    'Kogo reprezentuje' => $org !== '' ? $org : $none,
    'Interesujący model' => $model !== '' ? $model : $none,
    'Wielkość tafli' => $rink !== '' ? $rink : $none,
);

$body = "Nowe zapytanie z formularza na sportice.pl\n";
$body .= str_repeat('-', 48) . "\n";
foreach ($rows as $label => $value) {
    $body .= $label . ': ' . $value . "\n";
}
$body .= str_repeat('-', 48) . "\n\n";
$body .= "Wiadomość:\n" . $message . "\n\n";
$body .= str_repeat('-', 48) . "\n";
$body .= 'Strona: ' . ($page !== '' ? $page : 'sportice.pl') . "\n";
$body .= 'Wysłano: ' . date('Y-m-d H:i') . "\n";
$body .= "Aby odpowiedzieć klientowi, użyj po prostu „Odpowiedz”.\n";

$mailSubject = 'Zapytanie ze strony sportice.pl' . ($model !== '' ? ' — ' . $model : '') . ' — ' . $name;
$headers = array(
    'From: ' . header_text('Formularz sportice.pl') . ' <' . MAIL_FROM . '>',
    'Reply-To: ' . header_text($name) . ' <' . $email . '>',
    'Cc: ' . MAIL_CC,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
    'X-Mailer: sportice.pl-form',
);
$headerString = implode("\r\n", $headers);
$encodedSubject = header_text($mailSubject);

$sent = @mail(MAIL_TO, $encodedSubject, $body, $headerString, '-f' . MAIL_FROM);
if (!$sent) {
    $sent = @mail(MAIL_TO, $encodedSubject, $body, $headerString);
}

if (!$sent) {
    respond(500, array('ok' => false, 'error' => 'send'));
}

respond(200, array('ok' => true));
