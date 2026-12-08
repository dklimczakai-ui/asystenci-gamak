<?php
// Formularz kontaktowy bizneszai.pl — wysyłka z serwera na kontakt@bizneszai.pl
declare(strict_types=1);

const ODBIORCA = 'kontakt@bizneszai.pl';
const NADAWCA  = 'formularz@bizneszai.pl';

$ajax = ($_SERVER['HTTP_X_REQUESTED_WITH'] ?? '') === 'fetch';

function odpowiedz(bool $ok, bool $ajax, int $kod = 200): void
{
    if ($ajax) {
        http_response_code($kod);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode(['ok' => $ok]);
    } else {
        header('Location: /' . ($ok ? '?wyslano=1' : '?wyslano=0') . '#kontakt', true, 303);
    }
    exit;
}

function pole(string $nazwa, int $max): string
{
    $v = trim((string)($_POST[$nazwa] ?? ''));
    return mb_substr($v, 0, $max);
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    odpowiedz(false, $ajax, 405);
}

// Pułapka na boty: ukryte pole musi zostać puste. Botowi odpowiadamy "ok" i nic nie wysyłamy.
if (trim((string)($_POST['strona_www'] ?? '')) !== '') {
    odpowiedz(true, $ajax);
}

// Nagłówki maila nie mogą dostać znaków nowej linii z formularza.
$imie      = str_replace(["\r", "\n"], ' ', pole('imie', 80));
$kontakt   = str_replace(["\r", "\n"], ' ', pole('kontakt', 120));
$wiadomosc = pole('wiadomosc', 3000);

if ($imie === '' || $kontakt === '') {
    odpowiedz(false, $ajax, 422);
}

$temat = mb_encode_mimeheader('Zapytanie ze strony bizneszai.pl — ' . $imie, 'UTF-8', 'B');

$tresc = "Nowa wiadomość z formularza na bizneszai.pl\n\n"
       . "Imię: {$imie}\n"
       . "Kontakt: {$kontakt}\n\n"
       . "Wiadomość:\n" . ($wiadomosc !== '' ? $wiadomosc : '(brak treści)') . "\n\n"
       . "---\nWysłano: " . date('d.m.Y H:i') . "\n";

$naglowki = [
    'From: Formularz bizneszai.pl <' . NADAWCA . '>',
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
];
if (filter_var($kontakt, FILTER_VALIDATE_EMAIL)) {
    $naglowki[] = 'Reply-To: ' . $kontakt;
}

$ok = mail(ODBIORCA, $temat, $tresc, implode("\r\n", $naglowki));

odpowiedz($ok, $ajax, $ok ? 200 : 500);
