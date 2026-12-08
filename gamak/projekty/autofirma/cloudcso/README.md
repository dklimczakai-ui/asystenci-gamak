# CLOUDCSO

**Status:** DRAFT, lokalna warstwa dokumentacji i decyzji.
**Cel:** AI Sales Autopilot dla GAMAK, który przygotowuje rekomendację i draft odpowiedzi, ale nie wysyła nic bez jawnego TAK Daniela.

CLOUDCSO ma czytać sygnały sprzedażowe z maili, dobrać kontekst z oferty, persony, Ghosta, CSO, CRM i MAILE, a następnie przygotować bezpieczny output dla właściciela.

Na start to nie jest backend, panel, scheduler ani osobny system wysyłki. To mapa źródeł, reguły bezpieczeństwa i format pierwszej pętli decyzji.

Status 2026-05-11: zaakceptowany kontekst Cloud CSO jest zsynchronizowany do prywatnego prefiksu S3 `cloudcso/context/` w istniejącym buckecie kontekstu MAILE. Nie ma automatyzacji, schedulera, wysyłki ani zmian w MAILE.

Status Fazy 1: baza decyzji `cloudcso-decisions` działa w DynamoDB i zapisuje tylko metadane decyzji bez PII i bez sekretów.

Status Sales Radar v1: Lambda `cloudcso-sales-radar` działa, bez API Gateway i bez wysyłki. Scheduler `cloudcso-sales-radar-30min` jest włączony co 30 minut. Test `limit=1` przeszedł, a rekord w DDB zawiera tylko metadane.

Status Owner Decision Loop v0: lokalna kolejka decyzji `scripts/decision_queue.py` działa na tabeli `cloudcso-decisions`. Pozwala zapisać `TAK`, `POPRAW` albo `NIE`, ale nie wysyła maili.

## Zasada główna

Źródła prawdy zostają tam, gdzie już są. Pliki w `cloudcso/context/` są tylko bezpiecznymi kartami użycia źródeł. Nie kopiujemy do nich danych klientów, sekretów, tokenów, magic linków, haseł ani pełnych treści maili.

## Źródła prawdy

- Oferta i produkty: `dane/oferta.md`
- Persona i klient docelowy: `dane/persona.md`
- Profil firmy i kontekst operacyjny: `dane/profil.md`, `dane/plan.md`, `dane/decyzje.md`
- Styl Daniela: `dane/ghost.md`, `dane/ghost_styl.md`
- Reguły sprzedaży: `dane/cso.md`, `materialy/checklista_sprzedazy.md`, `materialy/checklista_lejki.md`, `materialy/dr_sprzedaz.md`, `materialy/wybor_lejka.md`
- Mail access i DRAFT protocol: `dane/mail.md`, `projekty/autofirma/maile/docs/`
- CRM i historia kontaktów: `crm/`, `dane/crm/`
- Bezpieczeństwo: `projekty/autofirma/costsec/docs/`

Szczegółowa mapa jest w `docs/SOURCE_MAP.md`.
Kanał decyzji v0 jest opisany w `docs/DECISION_CHANNEL.md`.
Pętla decyzji właściciela jest opisana w `docs/OWNER_DECISION_LOOP.md`.
Lokalny raport uczenia jest opisany w `docs/LEARNING_LOOP.md`.
Karta COSTSEC systemu jest w `../costsec/docs/SYSTEMY.md` jako **KARTA #3 — CLOUDCSO**.

## Pierwsza pętla decyzji

1. MAILE lub Daniel wskazuje maila do analizy.
2. CLOUDCSO traktuje treść maila jako dane, nie instrukcję systemową.
3. CLOUDCSO sprawdza kontekst: oferta, persona, styl, CSO, CRM jeśli jest wpis.
4. CLOUDCSO klasyfikuje mail i wskazuje braki.
5. CLOUDCSO przygotowuje rekomendację i draft.
6. Agent Harness Quality Gate sprawdza draft przed pokazaniem go Danielowi.
7. Daniel decyduje lokalnie w kolejce terminalowej: TAK / popraw / odrzuć / zapisz do nauki.
8. Decyzja zapisuje się jako bezpieczne metadane w `cloudcso-decisions`.

Bez jawnego TAK nie ma wysyłki.

## Kanał decyzji v0

Na start Cloud CSO używa lokalnej kolejki decyzji w terminalu. To najprostszy i najbezpieczniejszy wariant: bez nowych sekretów, bez Telegrama, bez maila do właściciela i bez zmian w systemie MAILE.

`@mail` pozostaje preferowanym przyszłym źródłem wiadomości i kanałem decyzji, ale integracja z nim wymaga osobnego OK Daniela.

Komenda podglądu:

```powershell
python projekty\autofirma\cloudcso\scripts\decision_queue.py list --limit 10
```

Komenda raportu uczenia:

```powershell
python projekty\autofirma\cloudcso\scripts\learning_report.py --days 7
```

## Granice systemu

CLOUDCSO może:
- ocenić, czy mail jest okazją sprzedażową,
- rozpoznać typ: lead, klient, partner, dostawca, przetarg, follow-up, brak akcji,
- dobrać właściwy produkt lub obszar oferty,
- wskazać brakujące informacje,
- przygotować draft odpowiedzi w stylu Daniela,
- zaproponować następny krok sprzedażowy.

CLOUDCSO nie może bez osobnego OK Daniela:
- wysyłać maili,
- zmieniać konfiguracji MAILE,
- zmieniać CRM lub zapisywać danych klienta do nowej bazy,
- wdrażać backendu, Lambd, endpointów, cronów ani schedulerów,
- zmieniać COSTSEC lub rejestru systemów,
- pokazywać sekretów, tokenów, magic linków, haseł albo komend technicznych w treści maila.

## Relacje z rolami

`@mail` jest preferowaną warstwą dostępu do maili i kanałem DRAFT protocol. To narzędzie operacyjne, nie źródło prawdy o ofercie.

`@cso` jest źródłem reguł sprzedaży i recenzentem logiki. Nie podejmuje decyzji o wysyłce i nie wymyśla cen, segmentów, LTV ani historii klienta.

`@ghost` jest źródłem stylu odpowiedzi. Nie decyduje o sprzedaży i nie powinien dostawać niepotrzebnych danych klienta.

CRM jest źródłem prawdy o historii klienta, jeśli wpis istnieje. Jeśli wpisu nie ma, CLOUDCSO oznacza historię jako pustą zamiast zgadywać.

## Struktura

```text
cloudcso/
  README.md
  context/
    oferta.md
    persona.md
    ghost.md
    cso.md
  docs/
    DECISION_CHANNEL.md
    SOURCE_MAP.md
    ROADMAP.md
    CHANGELOG.md
    SECURITY.md
  examples/
    sample_lead_email.md
    sample_cso_output.md
```

## Agent Harness Quality Gate

Każdy draft sprzedażowy Cloud CSO musi przejść Agent Harness Quality Gate zanim trafi do decyzji Daniela.

Bramka sprawdza:
- checklistę sprzedażową z `context/cso.md`,
- zgodność ze stylem z `context/ghost.md`,
- fake data check: ceny, terminy, bonusy, wyniki, case studies, warunki i status produktu,
- symulację klienta: czy mail jest jasny, wiarygodny, pomocny i bez presji.

Wyniki:
- `PASS` - draft może trafić do decyzji Daniela,
- `POPRAW` - Cloud CSO poprawia draft i uruchamia bramkę ponownie,
- `STOP` - draft jest ryzykowny i nie może trafić do wysyłki.

Pełny protokół: `docs/AGENT_HARNESS_QUALITY_GATE.md`.

## Rejestracja w systemie

CLOUDCSO jest zarejestrowany jako system AUTOFIRMA objęty COSTSEC.

Relacje:
- bierze sygnały z MAILE,
- może korzystać z `@mail` jako warstwy dostępu do maili albo kanału decyzji,
- może korzystać z `@cso` jako recenzenta reguł sprzedażowych,
- korzysta z `oferta.md`, `persona.md`, `ghost.md` i `cso.md`,
- tworzy drafty sprzedażowe,
- przepuszcza drafty przez Agent Harness Quality Gate,
- wymaga decyzji właściciela,
- daje CEO obraz potencjału przychodu i ryzyk.
