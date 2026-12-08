# Agent serii grafik GAMAK

`social_series.py` tworzy lokalnie pięć grafik dla koordynatora infrastruktury sportowej w JST. Przed startem czyta `dane/profil.md` i `dane/persona.md`, używa lokalnego generatora `/image` (`generate.py`) i zapisuje wynik w `materialy/grafiki/`.

Nie publikuje w social mediach. Jedyna integracja zewnętrzna to opcjonalne wysłanie gotowej grafiki do jednego, sparowanego prywatnego czatu właściciela w Telegramie.

## Token Telegrama

Token nie należy do projektu, pliku `.env` ani rozmowy. Zapisz go w **Menedżerze poświadczeń Windows**:

1. Otwórz *Menedżer poświadczeń* → *Poświadczenia systemu Windows* → *Dodaj poświadczenie ogólne*.
2. Nazwa internetowa/adres: `GAMAK_TELEGRAM_SOCIAL_GRAPHICS_BOT`
3. Nazwa użytkownika: `telegram-bot`
4. Hasło: token z BotFather.

## Pierwsze parowanie Telegrama

Najpierw wyślij dowolną wiadomość do własnego bota, a potem uruchom:

```powershell
python narzedzia/image-gen/social_series.py pair-telegram prepare
```

Skrypt poda jednorazowy kod. Wyślij **dokładnie ten kod** do bota ze swojego prywatnego czatu, po czym uruchom:

```powershell
python narzedzia/image-gen/social_series.py pair-telegram finish
```

Parowanie akceptuje tylko prywatny chat, w którym `from.id` jest równy `chat.id`. Nie odczytuje ani nie wypisuje treści innych wiadomości. Jeżeli bot ma webhook, skrypt zatrzyma się bez jego zmiany.

## Plan, test, uruchomienie i stop

```powershell
# plan i koszt bez wywołań API
python narzedzia/image-gen/social_series.py plan

# bezpieczny status: nie wyświetla tokenu ani chat_id
python narzedzia/image-gen/social_series.py status

# 1 grafika testowa low: zapis lokalny + wysyłka wyłącznie do sparowanego telefonu
python narzedzia/image-gen/social_series.py test-telegram

# 5 grafik medium po kolei, limit całej serii $0.28
python narzedzia/image-gen/social_series.py run

# tylko lokalne pliki, bez Telegrama
python narzedzia/image-gen/social_series.py run --local-only

# poproś działającą serię o zatrzymanie
python narzedzia/image-gen/social_series.py stop
```

`stop` działa przed następną grafiką i ponownie przed wysłaniem. Bieżące wywołanie generatora obrazu może jeszcze zostać rozliczone; `Ctrl+C` przerywa proces lokalny.

Wyniki mają datę i kolejny numer, np. `2026-07-14_01_pytania-przed-inwestycja-sportowa.png`. Agent nie nadpisuje wcześniejszych plików.
