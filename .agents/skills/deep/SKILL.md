---
name: deep
description: Deep research internetu przez Gemini API (grounding Google Search). Uzyj gdy user pisze $deep albo prosi o glebokie badanie rynku/branzy/konkurencji z aktualnymi zrodlami z internetu. Wynik = raport markdown z data i zrodlami. NIE uzywaj do prostych pytan, na ktore znasz odpowiedz.
---

# Deep Research (Gemini + Google Search)

Zlecasz głęboki research internetu przez API Gemini. Wynik: plik markdown z datą
w nazwie i sekcją źródeł, zapisany w folderze wskazanym przez usera
(domyślnie `materialy/research/` względem projektu).

## NARZĘDZIE

Skrypt (root repo Asystenci/):

```bash
python narzedzia/deep-research/deep_research.py "TEMAT" -o FOLDER -c PLIK_KONTEKSTU...
```

- `TEMAT` — jedno konkretne pytanie badawcze (po polsku).
- `-o` — folder docelowy, np. `gamak/materialy/research`, `bizneszai/materialy/research` lub `trading/materialy/raporty`.
  Domyślnie: `materialy/research/` względem bieżącego katalogu.
- `-c` — opcjonalne pliki kontekstu (np. `gamak/dane/profil.md gamak/dane/persona.md`),
  żeby research uwzględniał perspektywę biznesu/klienta usera.

Skrypt wymaga dostępu do sieci (generativelanguage.googleapis.com) oraz odczytu klucza
z sejfu — jeśli sandbox blokuje sieć, poproś usera o zgodę na uruchomienie poza sandboxem.

## BEZPIECZEŃSTWO KLUCZA (R1 — bezwzględne)

Skrypt sam pobiera klucz w kolejności:
1. env `GEMINI_API_KEY`
2. `~/.gemini-keys/api-key` (poza repo)
3. AWS Secrets Manager `autofirma-deep-research-gemini-api-key` (eu-central-1)

NIGDY nie wklejaj wartości klucza do plików projektu, odpowiedzi ani logów.
NIE modyfikuj sekcji ładowania klucza w skrypcie.

## WORKFLOW

1. Ustal temat z wiadomości usera; jeśli zbyt ogólny — doprecyzuj jednym pytaniem.
2. Research o biznesie usera → dodaj `-c` z `dane/profil.md` i `dane/persona.md`
   właściwego projektu (gamak, bizneszai lub trading).
3. Uruchom skrypt (zwykle 30–90 s).
4. Przeczytaj zapisany raport i pokaż userowi: ścieżkę pliku, TOP 3–5 wniosków
   po polsku, liczbę źródeł. Nie wklejaj całego raportu do czatu.
5. Jeśli sekcja "Zrodla (grounding Gemini)" jest pusta — powiedz wprost, że wynik
   jest niezweryfikowany.

## KOSZTY (zweryfikowane 14.07.2026)

Model `gemini-2.5-flash`: free tier = 500 zapytań z groundingiem dziennie, 0 zł przy
normalnym użyciu. NIE zmieniaj modelu na Gemini 3.x bez sprawdzenia cennika
(tam grounding nie ma darmowego tieru).
