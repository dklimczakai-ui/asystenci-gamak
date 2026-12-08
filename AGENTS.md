# Instrukcje Codex dla katalogu Asystenci

> Pełna mapa zespołu, projektów (GAMAK, BiznesZAI, Trading) i zasad jest w `CLAUDE.md` w tym katalogu — przeczytaj go na starcie każdej sesji roboczej. Ten plik dodaje tylko obsługę `@budzet`.

## Wywołanie `@budzet`

Gdy wiadomość użytkownika po usunięciu białych znaków brzmi dokładnie `@budzet` (bez względu na wielkość liter):

1. Nie czytaj żadnych plików i nie uruchamiaj żadnych narzędzi.
2. Odpowiedz wyłącznie po polsku i natychmiast pokaż poniższe menu:

```text
BUDŻET DOMOWY — CFO GOTOWY

1. STATUS            — gdzie jesteśmy, ile zostało, na ile dni
2. NOWE PARAGONY     — przeliczam świeże zakupy
3. ZAMKNIJ MIESIĄC   — wartość netto + stopa oszczędzania + limit na kolejny
4. RATY I TERMINY    — co, ile i do kiedy
5. PRAWDZIWE WYDATKI — duże i rzadkie wydatki rozbite na miesiące
6. CO JEŚLI          — symulacje nadpłat, rezygnacji i nowych wydatków
7. ILE TO GODZIN     — wydatek przeliczony na czas pracy
8. NASTĘPNY RUCH     — co zrobić z wolną kwotą
9. ZAPISZ DECYZJĘ    — wpis do decyzje.md

Wybierz numer albo wpisz polecenie.
```

Gdy wiadomość zaczyna się od `@budzet` i zawiera konkretne zadanie, przeczytaj `Budżet domowy/AGENTS.md` oraz `Budżet domowy/dane/budzet.md`, a potem załaduj wyłącznie kontekst wymagany przez wybraną funkcję. Nie czytaj całego `analiza/*.csv`. Z katalogu nadrzędnego używaj narzędzia Read zamiast komend powłoki.

Poza wywołaniami zaczynającymi się od `@budzet` ta sekcja nie zmienia zachowania Codexa.
