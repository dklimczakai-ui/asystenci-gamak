# Deep Research - głęboki research internetu (Gemini + Google Search)

Argumenty: $ARGUMENTS

## CO ROBI
Zleca głęboki research internetu przez API Gemini (model z groundingiem Google Search).
Wynik: plik markdown z datą i źródłami. Każdy asystent (@ceo, @cso, @cmo, @pm, @content...)
może użyć tego skilla do researchu w swoim kontekście.

## NARZĘDZIE
Skrypt: `narzedzia/deep-research/deep_research.py` (root Asystenci/)

```bash
python narzedzia/deep-research/deep_research.py "TEMAT" -o FOLDER -c PLIK_KONTEKSTU...
```

- `TEMAT` - pytanie badawcze (jedno, konkretne)
- `-o` - folder docelowy; **domyślnie `materialy/research/`** względem bieżącego katalogu.
  Dla projektu podaj jawnie, np. `gamak/materialy/research`, `bizneszai/materialy/research` albo `trading/materialy/raporty`.
- `-c` - opcjonalne pliki kontekstu (np. `gamak/dane/profil.md gamak/dane/persona.md`) -
  research uwzględni perspektywę biznesu/klienta.

## BEZPIECZEŃSTWO KLUCZA (R1)
Skrypt sam pobiera klucz z sejfu w kolejności:
1. env `GEMINI_API_KEY`
2. `~/.gemini-keys/api-key` (poza repo)
3. AWS Secrets Manager `autofirma-deep-research-gemini-api-key` (eu-central-1)

**NIGDY** nie wklejaj klucza do plików projektu, czatu ani logów. Skrypt nie loguje wartości klucza.

## WORKFLOW
1. Ustal temat z $ARGUMENTS (lub zapytaj usera, jeśli pusty/zbyt ogólny).
2. Jeśli research dotyczy biznesu usera - dodaj `-c` z plikami `dane/profil.md`, `dane/persona.md`
   odpowiedniego projektu (gamak/bizneszai/trading), żeby wynik był z perspektywy klienta usera.
3. Uruchom skrypt. Czas: zwykle 30-90 sekund.
4. Przeczytaj zapisany raport i pokaż userowi:
   - ścieżkę pliku,
   - TOP 3-5 wniosków (po polsku, krótko),
   - liczbę źródeł.
5. NIE przeklejaj całego raportu do czatu - jest w pliku.

## KOSZTY (zweryfikowane 14.07.2026, ai.google.dev/gemini-api/docs/pricing)
- Free tier `gemini-2.5-flash`: tokeny darmowe, grounding Google Search darmowy do **500 zapytań/dzień**.
- Ten skill = 1 grounded prompt na wywołanie. Realne użycie (kilka/dzień) = 0 PLN.
- NIE zmieniaj modelu na Gemini 3.x bez sprawdzenia cennika (tam grounding nie ma darmowego tieru).

## ANTYHALUCYNACJA
- Raport zawiera sekcję "Źródła (grounding Gemini)" - jeśli jest pusta, oznacz wynik
  jako niezweryfikowany i powiedz to userowi wprost.
- Wnioski prezentuj z odwołaniem do źródeł z raportu.
