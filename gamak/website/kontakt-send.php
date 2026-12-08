<?php
/**
 * gamak.eu — wysyłka formularza kontaktowego (PL + EN + FI).
 * Wysyła zapytanie na biuro@gamak.eu z serwera hostingu. Wersja fińska (lang=fi) idzie do partnera
 * w Finlandii (MAIL_TO_FI, KSI Group Oy) z kopią do biura, treść po angielsku. Zwraca JSON: {"ok": true|false}.
 * Jeśli zwróci błąd, js/main.js wraca do starego sposobu (otwarcie programu pocztowego).
 * Bez zewnętrznych usług, bez bazy danych, bez zapisu treści zapytań na dysku.
 */

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex, nofollow');

const MAIL_TO = 'biuro@gamak.eu';
const MAIL_FROM = 'biuro@gamak.eu';
const MAIL_TO_FI = 'ksi.arena@gmail.com';   // partner w Finlandii (od 08.12.2026)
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
if ($origin !== '' && !preg_match('~^https://(www\.)?gamak\.eu$~i', $origin)) {
    respond(403, array('ok' => false, 'error' => 'origin'));
}

// Pułapki na boty: ukryte pole oraz zbyt szybkie wypełnienie. Botowi odpowiadamy "ok", nic nie wysyłamy.
$elapsed = isset($_POST['elapsed']) ? (int) $_POST['elapsed'] : -1;
if (line('website', 200) !== '' || ($elapsed >= 0 && $elapsed < 2000)) {
    respond(200, array('ok' => true));
}

$lang = line('lang', 5);
if ($lang !== 'en' && $lang !== 'fi') { $lang = 'pl'; }
$name = line('name', 120);
$email = line('email', 160);
$phone = line('phone', 40);
$subject = line('subject', 80);
$org = line('org', 80);
$city = line('city', 120);
$timeline = line('timeline', 80);
$funding = line('funding', 80);
$message = field('message', 5000);
$consent = line('rodo', 10) !== '' || line('gdpr', 10) !== '';
$page = line('page', 200);

if (strlen($name) < 2 || strlen($message) < 5 || !filter_var($email, FILTER_VALIDATE_EMAIL) || !$consent) {
    respond(422, array('ok' => false, 'error' => 'validation'));
}

// Limit zgłoszeń z jednego adresu IP (plik tymczasowy zawiera wyłącznie znaczniki czasu)
$ip = isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : 'unknown';
$rateFile = rtrim(sys_get_temp_dir(), '/\\') . '/gamak_form_' . md5($ip) . '.txt';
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

$none = $lang === 'pl' ? 'nie podano' : 'not provided';
if ($lang === 'fi') {
    // Partner nie czyta po polsku — mail z wersji fińskiej w całości po angielsku
    $rows = array(
        'Name' => $name,
        'E-mail' => $email,
        'Phone' => $phone !== '' ? $phone : $none,
        'Topic' => $subject !== '' ? $subject : $none,
        'Represents' => $org !== '' ? $org : $none,
        'City / country' => $city !== '' ? $city : $none,
        'Planned timeline' => $timeline !== '' ? $timeline : $none,
    );
} else {
$rows = array(
    'Imię i nazwisko' => $name,
    'E-mail' => $email,
    'Telefon' => $phone !== '' ? $phone : $none,
    'Temat' => $subject !== '' ? $subject : $none,
    'Kogo reprezentuje' => $org !== '' ? $org : $none,
    'Miejscowość / gmina' => $city !== '' ? $city : $none,
    'Planowany termin' => $timeline !== '' ? $timeline : $none,
    'Dofinansowanie' => $funding !== '' ? $funding : $none,
);
}

if ($lang === 'fi') {
$body = "New enquiry from the Finnish version of gamak.eu (gamak.eu/fi/)\n";
$body .= str_repeat('-', 48) . "\n";
foreach ($rows as $label => $value) {
    $body .= $label . ': ' . $value . "\n";
}
$body .= str_repeat('-', 48) . "\n\n";
$body .= "Message:\n" . $message . "\n\n";
$body .= str_repeat('-', 48) . "\n";
$body .= 'Page: ' . ($page !== '' ? $page : 'gamak.eu/fi/') . "\n";
$body .= 'Sent: ' . date('Y-m-d H:i') . "\n";
$body .= "To reply to the customer, simply use \"Reply\". A copy of this enquiry was sent to GAMAK (biuro@gamak.eu).\n";
$mailSubject = 'Enquiry from gamak.eu/fi' . ($subject !== '' ? ' — ' . $subject : '') . ' — ' . $name;
} else {
$body = "Nowe zapytanie z formularza na gamak.eu" . ($lang === 'en' ? ' (wersja angielska)' : ($lang === 'fi' ? ' (wersja fińska)' : '')) . "\n";
$body .= str_repeat('-', 48) . "\n";
foreach ($rows as $label => $value) {
    $body .= $label . ': ' . $value . "\n";
}
$body .= str_repeat('-', 48) . "\n\n";
$body .= "Wiadomość:\n" . $message . "\n\n";
$body .= str_repeat('-', 48) . "\n";
$body .= 'Strona: ' . ($page !== '' ? $page : 'gamak.eu') . "\n";
$body .= 'Wysłano: ' . date('Y-m-d H:i') . "\n";
$body .= "Aby odpowiedzieć klientowi, użyj po prostu „Odpowiedz”.\n";

$mailSubject = 'Zapytanie ze strony gamak.eu' . ($subject !== '' ? ' — ' . $subject : '') . ' — ' . $name;
}
$mailTo = $lang === 'fi' ? MAIL_TO_FI : MAIL_TO;
$headers = array(
    'From: ' . header_text($lang === 'fi' ? 'gamak.eu form' : 'Formularz gamak.eu') . ' <' . MAIL_FROM . '>',
    'Reply-To: ' . header_text($name) . ' <' . $email . '>',
    'MIME-Version: 1.0',
    ($lang === 'fi' ? 'Cc: ' . MAIL_TO : 'X-Form-Lang: ' . $lang),
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
    'X-Mailer: gamak.eu-form',
);
$headerString = implode("\r\n", $headers);
$encodedSubject = header_text($mailSubject);

$sent = @mail($mailTo, $encodedSubject, $body, $headerString, '-f' . MAIL_FROM);
if (!$sent) {
    $sent = @mail($mailTo, $encodedSubject, $body, $headerString);
}

if (!$sent) {
    respond(500, array('ok' => false, 'error' => 'send'));
}

respond(200, array('ok' => true));
