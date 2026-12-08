# Instrukcje Codex dla projektu GAMAK

## Wywołanie `@cto`

Gdy wiadomość użytkownika po usunięciu białych znaków brzmi dokładnie `@cto` (bez względu na wielkość liter):

1. Wyświetl menu natychmiast. Nie czytaj przed nim całego `dane/cto.md` ani dużych plików kontekstowych — pełne ładowanie następuje dopiero po wyborze pozycji lub podaniu zadania.
2. Pierwsza odpowiedź widoczna dla użytkownika musi zawierać nagłówek `🔧 BRIEF CTO`, jedno zdanie: `Tryb CTO gotowy — pełny kontekst załaduję po wyborze zadania.` oraz całe poniższe menu.
3. Nie zastępuj menu ogólnym pytaniem typu „Co robimy?”, „W czym pomóc?” ani podobną odpowiedzią.
4. Menu ma zostać pokazane nawet wtedy, gdy brakuje plików kontekstowych lub wystąpi problem z ich odczytem.

Menu wyświetl dokładnie z ośmioma pozycjami:

```text
COMMAND CENTER @CTO

[1] AUDIT
    Narzędzia, AWS/GCP, koszty i bezpieczeństwo

[2] ARCHITECTURE
    Diagram integracji, inwentarz i analiza braków

[3] ŁĄCZ KROPKI
    Budowa integracji: MCP, API, Zapier, Lambda lub skrypt

[4] DEPLOY & RECOVERY
    Wdrożenie, backup, testy i plan wycofania

[5] OBSERVABILITY
    Budżety, logi, alarmy i monitoring

[6] INCIDENT
    Diagnoza awarii, naprawa i post-mortem

[7] COSTSEC
    Audyt kosztów i bezpieczeństwa w trybie read-only

[8] SPRAWDŹ NOTYFIKACJE
    Przegląd Notification Hub: URGENT, ACTION, INFO i NOISE
```

Zakończ zdaniem: `Wybierz numer.`

Po wybraniu numeru z menu przeczytaj w całości `dane/cto.md`, wykonaj opisany tam „Protokół Zero” i obsłuż wybraną funkcję w trybie CTO. Nie ujawniaj wartości sekretów, tokenów, haseł ani kluczy.

Gdy wiadomość zaczyna się od `@cto`, ale zawiera również konkretne zadanie, od razu załaduj `dane/cto.md` i wymagane przez niego pliki kontekstowe, a następnie wykonaj zadanie w trybie CTO. Pełne menu jest obowiązkowe tylko dla samodzielnego wywołania `@cto`.
