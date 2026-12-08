# LinkedIn Roadmap: CLOUDCSO

**Status:** plan przyszłej integracji, bez wdrożenia
**Data:** 2026-05-11
**Zakres:** LinkedIn jako źródło sygnałów, leadów i kontekstu, nie jako silnik automatycznego outboundu

Nie tworzymy aplikacji LinkedIn. Nie konfigurujemy OAuth. Nie podpinamy webhooków. Nie używamy scrapingu, automatyzacji przeglądarki ani nieoficjalnych narzędzi. Nie zapisujemy sekretów.

## Sytuacja obecna

Znalezione w plikach:

1. **Typ konta LinkedIn:** brak potwierdzenia w plikach.
2. **LinkedIn Premium / Sales Navigator:** brak potwierdzenia w plikach.
3. **Strona firmowa / Lead Gen Forms / kampanie:** brak potwierdzenia w plikach.
4. **CRM:** istnieje lokalny CRM v0.2.2 i kopia kontaktów w DDB `mail-contacts`.
5. **Integracja CRM z LinkedIn / Sales Navigator:** brak potwierdzenia w plikach.
6. **Źródło leadów z LinkedIn w CSV, CRM albo formularzu:** brak potwierdzenia w plikach.
7. **Polityka prywatności / podstawa prawna / retencja:** COSTSEC ma zasady RODO i retencji, ale brak konkretnej decyzji dla LinkedIn.
8. **Region przetwarzania:** dla AUTOFIRMA/AWS używamy `eu-central-1`.
9. **Kanał decyzji właściciela:** istnieje, MAILE PWA zakładka `CSO`, DDB `cloudcso-decisions`.

Źródła lokalne:
- `dane/plan.md`
- `dane/projekty-status.md`
- `dane/decyzje.md`
- `projekty/autofirma/cloudcso/docs/DECISION_CHANNEL.md`
- `projekty/autofirma/costsec/docs/SYSTEMY.md`
- `projekty/autofirma/maile/docs/SYSTEM_MAP.md`

Źródła publiczne sprawdzone:
- LinkedIn Lead Sync API docs: `https://learn.microsoft.com/en-us/linkedin/marketing/lead-sync/leadsync`
- LinkedIn Marketing API Terms: `https://www.linkedin.com/legal/l/marketing-api-terms`
- LinkedIn API Terms of Use: `https://www.linkedin.com/legal/l/api-terms-of-use`
- LinkedIn GDPR help for Lead Gen Forms: `https://www.linkedin.com/help/linkedin/answer/a1444756`

## LINKEDIN ROADMAP STATUS

### 1. Co mogę zrobić teraz

Możemy zrobić wariant A bez integracji API:

- ręcznie zebrać lead z LinkedIn, CRM albo CSV,
- wrzucić sygnał do bezpiecznego miejsca,
- Cloud CSO analizuje sygnał,
- Cloud CSO używa `oferta.md`, `persona.md`, `ghost.md`, `cso.md`,
- Bedrock przygotowuje draft,
- Agent Harness Quality Gate blokuje ryzykowne odpowiedzi,
- właściciel decyduje w MAILE PWA,
- człowiek wysyła ręcznie w dozwolonym kanale.

### 2. Co wymaga dostępu, licencji albo akceptacji LinkedIn

Wariant B i C wymagają decyzji oraz dostępu:

- typ konta LinkedIn,
- dostęp do strony firmowej,
- dostęp do Campaign Manager / Lead Gen Forms,
- ewentualny Sales Navigator,
- oficjalny dostęp do Lead Sync API,
- akceptacja programu API, jeśli LinkedIn tego wymaga,
- polityka prywatności i zgody,
- decyzja retencji danych.

LinkedIn Lead Sync API jest osobnym programem dostępu. Sam dostęp do Advertising API nie oznacza automatycznie dostępu do Lead Sync.

### 3. Czego nie wolno robić

Nie robimy:

- scrapingu profili,
- scrapingu komentarzy, reakcji i followersów,
- automatyzacji przeglądarki,
- wtyczek klikających po LinkedIn,
- nieoficjalnych API do DM, InMail, zaproszeń albo odwiedzin profili,
- automatycznej wysyłki DM, InMail, zaproszeń, komentarzy i follow upów,
- obchodzenia limitów LinkedIn,
- zapisu haseł, cookies albo tokenów sesji LinkedIn,
- budowania list prospectów z danych członków, jeśli źródło i cel nie są oficjalnie dozwolone,
- zapisu danych osobowych bez podstawy prawnej, celu, retencji i możliwości usunięcia.

## REKOMENDOWANY WARIANT NA START

**Wariant A, najbezpieczniejszy start.**

Powód:

- działa bez nowych sekretów,
- nie wymaga aplikacji LinkedIn,
- nie wymaga OAuth,
- nie wymaga zgody LinkedIn API,
- nie dotyka DM ani InMail,
- pasuje do obecnego Cloud CSO remote v1,
- daje wartość od razu: ocena sygnału, draft i decyzja właściciela.

## Wariant A, najbezpieczniejszy start

1. Ręczny eksport CSV, ręczny wpis z CRM albo pojedynczy lead opisany przez właściciela.
2. Upload do bezpiecznego miejsca albo ręczne przekazanie sygnału do Cloud CSO.
3. Cloud CSO czyta sygnał jako `UNTRUSTED`.
4. Cloud CSO pobiera `oferta.md`, `persona.md`, `ghost.md`, `cso.md`.
5. Bedrock analizuje intencję i przygotowuje draft.
6. Agent Harness Quality Gate sprawdza draft.
7. Właściciel widzi decyzję w PWA.
8. Właściciel wysyła ręcznie w dozwolonym kanale.

## Wariant B, oficjalny sygnał z LinkedIn

1. LinkedIn Lead Gen Forms.
2. Lead Sync albo webhook, jeśli mamy dostęp i akceptację.
3. API Gateway lub inny bezpieczny endpoint.
4. Lambda normalizuje sygnał.
5. DynamoDB zapisuje lead, draft, decyzję i ślad audytowy.
6. S3 trzyma wersjonowany kontekst Cloud CSO.
7. Bedrock robi analizę i draft.
8. Agent Harness Quality Gate blokuje słabe albo ryzykowne drafty.
9. Właściciel zatwierdza albo odrzuca.

Warunek wejścia: potwierdzony dostęp do LinkedIn Lead Gen Forms i oficjalnego Lead Sync API albo zatwierdzonej integracji.

## Wariant C, produkcyjny przez CRM

1. CRM jest źródłem prawdy.
2. Oficjalna integracja CRM z LinkedIn albo Sales Navigator, jeśli mamy licencję i dostęp.
3. Cloud CSO czyta sygnał z CRM, a nie z nieoficjalnego scrapingu LinkedIn.
4. Draft i rekomendacja wracają do CRM albo kanału decyzji.
5. Człowiek wysyła wiadomość ręcznie w LinkedIn, Sales Navigator, emailu albo innym dozwolonym kanale.

Warunek wejścia: decyzja, który CRM jest źródłem prawdy dla leadów LinkedIn.

## ARCHITEKTURA AWS

### 1. Źródło sygnału

Start:
- CSV,
- ręczny wpis,
- CRM,
- zaakceptowany lead z formularza.

Później:
- LinkedIn Lead Gen Forms przez oficjalny Lead Sync,
- CRM z oficjalną integracją LinkedIn / Sales Navigator.

### 2. API Gateway albo inny endpoint

Wariant A:
- brak publicznego endpointu na start.

Wariant B:
- API Gateway z auth,
- weryfikacja podpisu lub oficjalnego mechanizmu integracji,
- throttling,
- brak pełnych danych osobowych w logach.

### 3. Lambda

Lambda normalizuje sygnał:

- źródło,
- data,
- zgoda,
- minimalne dane,
- temat,
- produkt,
- status analizy,
- status decyzji właściciela.

### 4. S3 z kontekstem Cloud CSO

Używamy istniejącego modelu:

```text
s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/
```

Tylko zaakceptowane pliki:

- `oferta.md`,
- `persona.md`,
- `ghost.md`,
- `cso.md`,
- `manifest.json`.

### 5. Bedrock

Bedrock analizuje:

- intencję,
- dopasowanie do persony,
- ryzyko antyklienta,
- braki danych,
- produkt lub temat,
- rekomendowany następny krok,
- draft.

Region: `eu-central-1`, jeśli model i konfiguracja są dostępne.

### 6. DynamoDB

Proponowane tabele albo rozszerzenie:

- `cloudcso-decisions` dla decyzji i statusów,
- osobny future table `cloudcso-linkedin-leads`, tylko po OK.

Na start wariant A może użyć `cloudcso-decisions` bez nowej tabeli.

### 7. Agent Harness Quality Gate

Obowiązkowo przed decyzją właściciela.

Sprawdza:

- styl Ghosta,
- fake data,
- obietnice spoza oferty,
- zgodność z LinkedIn czerwonymi liniami,
- czy draft nie udaje automatycznej wiadomości,
- czy nie zawiera sekretów ani komend technicznych.

### 8. Kanał decyzji właściciela

Istniejący:

```text
MAILE PWA -> zakładka CSO -> cloudcso-decisions
```

Decyzje:

- `TAK`,
- `POPRAW`,
- `NIE`.

`TAK` nie wysyła wiadomości automatycznie.

### 9. COSTSEC

Wymagane:

- KMS dla S3 i DynamoDB,
- IAM minimalny,
- Secrets Manager dla oficjalnych tokenów, jeśli kiedyś powstaną,
- CloudTrail albo log audytowy decyzji,
- brak PII w CloudWatch Logs,
- throttling,
- rollback,
- retencja,
- prawo do usunięcia danych.

## Bezpieczeństwo i zgodność

1. Podstawa prawna: zgoda albo uzasadniony interes po LIA, do decyzji właściciela.
2. Informacja o prywatności: wymagana przed zbieraniem danych z formularzy.
3. Rezygnacja: prosta możliwość opt-out.
4. Minimalizacja danych: tylko dane potrzebne do decyzji i draftu.
5. Retencja: rekomendacja startowa 12 miesięcy lub krócej, jeśli polityka wymaga.
6. Usuwanie danych: procedura na żądanie.
7. Region UE: `eu-central-1` dla AWS.
8. IAM: minimalne uprawnienia per tabela/prefix.
9. KMS: S3 i DynamoDB.
10. Secrets Manager: tylko oficjalne tokeny, brak cookies i haseł.
11. Logi: brak pełnych danych osobowych w logach technicznych.
12. COSTSEC: koszt Bedrock, webhooki, OAuth, limity i rollback.

## DECYZJE WŁAŚCICIELA

1. Typ konta LinkedIn i dostęp: brak danych w plikach.
2. Źródło sygnału: rekomendacja startowa CSV / CRM / ręczny lead.
3. Podstawa prawna: do decyzji właściciela, rekomendacja LIA albo zgoda dla formularza.
4. Retencja danych: rekomendacja 12 miesięcy, do decyzji właściciela.
5. Region przetwarzania: rekomendacja `eu-central-1`.
6. Kanał decyzji: MAILE PWA, zakładka `CSO`.
7. Czy robimy tylko drafty, czy także taski w CRM: rekomendacja startowa tylko drafty i decyzje, bez CRM write.

## CZERWONE LINIE

1. Zero scrapingu profili, komentarzy, reakcji i followersów.
2. Zero automatyzacji przeglądarki.
3. Zero wtyczek klikających po LinkedIn.
4. Zero nieoficjalnych API do DM, InMail, zaproszeń albo odwiedzin profili.
5. Zero automatycznej wysyłki DM, InMail, zaproszeń, komentarzy i follow upów.
6. Zero obchodzenia limitów LinkedIn.
7. Zero haseł LinkedIn, cookies i tokenów sesji w Cloud CSO.
8. Zero budowania list prospectów z danych członków, jeśli źródło i cel nie są oficjalnie dozwolone.
9. Zero zapisu danych osobowych bez podstawy prawnej, celu, retencji i możliwości usunięcia.

## PIERWSZE 5 KROKÓW

1. Właściciel potwierdza typ konta LinkedIn, dostęp do strony firmowej i ewentualne Lead Gen Forms.
2. Właściciel wybiera start: CSV, ręczny lead albo CRM.
3. CTO przygotowuje format bezpiecznego sygnału LinkedIn dla Cloud CSO, bez sekretów i bez PII ponad minimum.
4. Cloud CSO analizuje jeden testowy lead LinkedIn w trybie read only.
5. Dopiero po wyniku testu właściciel decyduje, czy robić wariant B albo C.

## Status rekomendacji

Rekomendacja na dziś: **Wariant A**.

Nie wdrażać teraz:
- aplikacji LinkedIn,
- OAuth,
- webhooków,
- Lead Sync API,
- automatycznej wysyłki,
- integracji CRM write.
