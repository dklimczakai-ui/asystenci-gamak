# sportice.pl — strona v3 (19.10.2026)

Statyczna strona marki Sport Ice Polska. Pliki HTML w tym katalogu są **źródłem** wdrażanym na serwer.
Do spójnej przebudowy wszystkich stron służy generator w `../build/` (treść w `data.py`, szablony w `build.py`).

## Jak edytować

- Drobna poprawka tekstu w jednej stronie: edytuj HTML bezpośrednio **i** tę samą treść w `../build/data.py`,
  żeby kolejna przebudowa jej nie cofnęła.
- Zmiana w wielu stronach (nagłówek, stopka, formularz, FAQ, specyfikacje): popraw `../build/` i uruchom
  `python -X utf8 build/build.py` z katalogu `marki/sport-ice/`.
- Po zmianie `assets/css/si.css` lub `assets/js/si.js` podbij `VER` w `../build/data.py` i przebuduj (cache 30 dni).
- Obrazki OG (`assets/img/og-*.jpg`) powstają ze szablonu w sesji budowy (Edge headless); przy nowej stronie
  dopisz pozycję do listy i wygeneruj ponownie.

## Źródła liczb

- `../materialy/SportIce_160_248_348_Generics_v1.0.pdf` — karta producenta 2026 (wymiary, masy, zbiorniki, gwarancje).
- `../materialy/Poland_dealer_price_list_2026.pdf` — konfiguracja standardowa dla Polski i lista opcji (cen NIE publikujemy).
- Ice Edger: dane z komunikatu producenta 2024 (dotychczasowa strona).

## Deploy

`python upload.py` (FTPS cyberFolks, hasło w zmiennej `GAMAK_FTP_PASS`, lista plików w `FILES`).
Przed wdrożeniem porównaj serwer z lokalnymi plikami; snapshot sprzed v3: `gamak/backup/sportice-website_przed-formularzem_20261019/`.

## Formularz

`kontakt-send.php` wysyła zgłoszenie z serwera na `biuro@gamak.eu` z kopią na `biuro@sportice.pl`
(nadawca `biuro@sportice.pl`, odpowiedź do klienta przez Reply-To). Awaryjnie `si.js` otwiera program pocztowy.
