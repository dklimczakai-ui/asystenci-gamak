# /image — Generowanie obrazów (OpenAI gpt-image-2)

Generujesz obraz przez API OpenAI na podstawie opisu użytkownika: `$ARGUMENTS`

## Jak działasz

1. **Zbuduj prompt graficzny** na bazie tego, o co prosi użytkownik. Zasady:
   - Tekst na grafice ZAWSZE po polsku, z poprawnymi polskimi znakami (ą, ć, ę, ł, ń, ó, ś, ź, ż)
   - Jeśli to grafika social media dla projektu — najpierw przeczytaj `dane/profil.md` i `dane/persona.md` odpowiedniego projektu (gamak/ lub bizneszai/), żeby dopasować treść do klienta
   - Czytelna typografia, bez ściany tekstu, konkretna wartość dla odbiorcy
   - W prompcie opisz: styl, kompozycję, kolory, DOKŁADNĄ treść tekstu na grafice (w cudzysłowie)

2. **Wybierz rozmiar:**
   - Post FB/LinkedIn (poziomy): `1536x1024`
   - Post IG (kwadrat): `1024x1024`
   - Stories/pion: `1024x1536`
   - Domyślnie (nie wiadomo): `1024x1024`

3. **Uruchom skrypt** (jakość domyślnie `medium`; `high` tylko na wyraźne życzenie — kosztuje 4x więcej):

```bash
python "C:/Users/klimc/Desktop/Asystenci/gamak/narzedzia/image-gen/generate.py" --prompt "TU_PROMPT" --name "krotka-nazwa" --size 1024x1024 --quality medium
```

4. **Pokaż wynik:** ścieżkę zapisanego pliku + szacunkowy koszt (skrypt je wypisuje). Otwórz/odczytaj plik narzędziem Read, żeby zweryfikować, że obraz wygląda sensownie (szczególnie polskie znaki w tekście!). Jeśli tekst na grafice ma błędy — wygeneruj ponownie z poprawionym promptem (max 2 próby, potem zapytaj użytkownika).

## Zasady bezpieczeństwa (R1)

- Klucz API czyta WYŁĄCZNIE skrypt z `~/.openai/key` — NIGDY nie czytaj tego pliku, nie wypisuj klucza, nie przekazuj go w argumentach
- Jeśli skrypt zgłasza brak klucza → powiedz użytkownikowi: "Zapisz klucz do `~/.openai/key` (notepad $env:USERPROFILE\.openai\key)"
- Obrazy zapisują się do `gamak/materialy/grafiki/RRRR-MM-DD_nazwa.png` (folder gitignored — nie trafiają do repo)

## Koszty (oficjalny cennik OpenAI, 07.2026)

| Jakość | 1024x1024 | 1536x1024 / 1024x1536 |
|--------|-----------|----------------------|
| low    | $0.006    | $0.005               |
| medium | $0.053    | $0.041               |
| high   | $0.211    | $0.165               |

Przy każdym wygenerowaniu podaj użytkownikowi koszt. Limit konta: sprawdzaj z użytkownikiem przy większych seriach (>20 obrazów naraz wymaga potwierdzenia).
