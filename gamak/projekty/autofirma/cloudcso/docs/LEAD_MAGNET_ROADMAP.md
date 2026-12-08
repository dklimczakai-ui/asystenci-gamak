# Lead Magnet Roadmap: CLOUDCSO

**Status:** plan, bez wdrożenia
**Data:** 2026-05-11
**Zakres:** własne źródło leadów dla GAMAK + analiza przez Cloud CSO

Nie tworzymy publicznego formularza. Nie konfigurujemy wysyłki. Nie zapisujemy sekretów. Nie podpinamy domeny. To jest roadmapa do decyzji właściciela.

## LEAD MAGNET POMYSŁ

**Rekomendacja:** mini audyt / lista kontrolna:

```text
Checklista gotowości inwestycji sportowej do wyceny i dofinansowania
```

Wariant materiału:

- krótki PDF,
- checklist dla JST, MOSiR, szkoły, klubu albo operatora obiektu,
- 10-15 pytań przygotowujących do rozmowy o lodowisku, nawierzchni, boisku 2w1, rolbie, padlu albo PFU.

Dlaczego to pasuje:

- persona często nie jest inżynierem i potrzebuje prostego porządku przed wnioskiem, przetargiem albo wyceną,
- oferta GAMAK ma naturalne wejście przez konsulting, PFU, dofinansowanie i doprecyzowanie zakresu,
- materiał daje wartość od razu, bez obietnicy wyniku,
- zbiera minimalne dane,
- przygotowuje lead do sensownej rozmowy sprzedażowej.

Alternatywy później:

- kalkulator orientacyjnej klasy projektu,
- szablon danych do wyceny,
- mini raport “czy temat nadaje się pod dofinansowanie”,
- checklista PFU dla lodowiska albo boiska 2w1.

## ANKIETA

Minimalne pola:

1. Email.
2. Imię albo nazwa jednostki / firmy.
3. Rola: JST / MOSiR / szkoła / klub / inwestor / wykonawca / inne.
4. Typ inwestycji: lodowisko, boisko-lodowisko 2w1, nawierzchnia, rolba, padel, PFU, inne.
5. Główny problem albo cel.
6. Etap decyzji: pomysł, wniosek, rozeznanie rynku, przetarg, modernizacja, pilna potrzeba.
7. Skala albo pilność: lokalizacja, metraż albo planowany termin, jeśli znane.
8. Zgoda na otrzymanie materiału.
9. Osobna zgoda marketingowa, tylko jeśli właściciel chce wysyłać więcej niż obiecany materiał.

Nie zbierać na starcie:

- PESEL,
- pełnych danych osobowych wielu osób,
- prywatnych numerów telefonów, jeśli nie są potrzebne,
- plików z dokumentacją,
- danych budżetowych jako wymaganych,
- sekretów, magic linków, tokenów.

## ARCHITEKTURA AWS

### 1. S3 albo CloudFront dla strony i materiału

Opcja startowa:

- S3 private bucket dla PDF,
- CloudFront tylko po planie i review COSTSEC,
- publiczna strona dopiero po decyzji właściciela.

Nie używać `aws s3 sync --delete`. Każdy upload z Content-Type i po sprawdzeniu celu.

### 2. API Gateway albo bezpieczny endpoint formularza

Docelowo:

- API Gateway HTTPS,
- throttling,
- walidacja pól,
- CORS tylko dla zatwierdzonej domeny,
- brak sekretów w formularzu,
- brak pełnych danych w logach.

Na start:

- brak publicznego endpointu,
- można testować lokalnie albo na fikcyjnym zgłoszeniu.

### 3. Lambda do walidacji zgłoszenia

Lambda:

- waliduje email i wymagane zgody,
- normalizuje typ inwestycji i etap decyzji,
- odcina spam,
- nie loguje pełnych danych osobowych,
- zapisuje minimalny rekord do DynamoDB.

### 4. DynamoDB

Proponowana przyszła tabela:

```text
cloudcso-leadmagnet-submissions
```

Pola minimalne:

- `submission_id`,
- `created_at`,
- `email_hash`,
- `email_for_delivery` albo referencja do bezpiecznego kanału MAILE, do decyzji COSTSEC,
- `role`,
- `investment_type`,
- `stage`,
- `problem_summary`,
- `consent_material`,
- `consent_marketing`,
- `delivery_status`,
- `analysis_status`,
- `owner_decision_status`,
- `ttl`.

Jeśli nie tworzymy nowej tabeli, decyzje sprzedażowe mogą trafić do istniejącego `cloudcso-decisions`, a zgłoszenie pozostaje w MAILE albo ręcznym pliku testowym.

### 5. S3 na plik lead magnetu i wersje kontekstu

Kontekst Cloud CSO:

```text
s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/
```

Materiał lead magnetu:

```text
s3://<do-decyzji>/lead-magnets/checklista-inwestycji-sportowej.pdf
```

Bucket albo prefix do decyzji właściciela. Wymagane: BlockPublicAccess, Versioning, KMS, lifecycle.

### 6. Bedrock

Bedrock analizuje zgłoszenie:

- czy to dobry lead,
- dopasowanie do persony,
- ryzyko antyklienta,
- produkt albo oferta,
- braki danych,
- ryzyko sprzedażowe,
- draft odpowiedzi albo follow upu.

### 7. Agent Harness Quality Gate

Każdy draft sprzedażowy po zgłoszeniu przechodzi przez Agent Harness Quality Gate.

Blokady:

- zmyślona cena,
- zmyślony termin,
- obietnica dofinansowania,
- obietnica wyniku,
- sprzedaż produktu nieaktywnego,
- brak zgody marketingowej przy kampanii,
- za dużo danych osobowych w draftach/logach.

### 8. Kanał dostarczenia materiału

Najbezpieczniej:

- dostarczenie obiecanego materiału przez istniejący MAILE albo zatwierdzony kanał mailowy,
- tylko po zgodzie na otrzymanie materiału,
- bez sprzedażowego follow upu automatycznego.

### 9. COSTSEC

Wymagane:

- KMS,
- IAM minimum,
- CloudTrail / log audytowy,
- brak PII w CloudWatch Logs,
- retencja,
- prawo usunięcia danych,
- rollback,
- koszt Bedrock,
- limity API,
- ochrona przed spamem i botami.

## CO WYSYŁAMY AUTOMATYCZNIE

Można automatycznie wysłać tylko obiecany materiał:

```text
Checklista gotowości inwestycji sportowej do wyceny i dofinansowania
```

Warunki:

- użytkownik wypełnił formularz,
- podał email,
- zaznaczył zgodę na otrzymanie materiału,
- treść maila jest transakcyjna: dostarczenie obiecanego materiału,
- brak ukrytej sprzedaży w mailu dostarczającym materiał.

Nie wysyłamy automatycznie:

- sprzedażowego follow upu,
- kampanii marketingowej,
- sekwencji,
- wiadomości do CRM,
- wiadomości LinkedIn.

## CO WYMAGA TAK WŁAŚCICIELA

Wymaga TAK Daniela:

1. Publiczny formularz.
2. Publiczna strona lead magnetu.
3. Nowy bucket, nowa tabela, nowy endpoint albo nowa Lambda.
4. Podpięcie domeny.
5. Wysłanie sprzedażowego follow upu.
6. Zapis leadu do CRM.
7. Użycie zgody marketingowej do kampanii.
8. Zmiana retencji.
9. Dodanie telefonu albo innych danych do ankiety.
10. Automatyzacja tygodniowego raportu.

## JAK CLOUD CSO ANALIZUJE ZGŁOSZENIE

Po zgłoszeniu Cloud CSO zwraca:

1. Czy to dobry lead.
2. Dopasowanie do persony i antyklienta.
3. Produkt albo oferta, która może pasować.
4. Brakujące fakty.
5. Ryzyko sprzedażowe i bezpieczeństwa.
6. Jaki materiał został wysłany.
7. Draft odpowiedzi albo follow upu.
8. Pytanie do właściciela.
9. Co zapisać do bazy decyzji i uczenia.

Przykładowa klasyfikacja:

- `GOOD_LEAD`: JST/MOSiR/szkoła/klub, realny projekt, produkt z oferty, etap decyzji widoczny.
- `NURTURE`: temat pasuje, ale timing odległy albo brak danych.
- `DOPYTAJ`: brakuje lokalizacji, zakresu, metrażu albo etapu decyzji.
- `STOP`: spam, temat poza ofertą, brak zgody, dane ryzykowne.

## JAKIE DANE ZAPISUJEMY

Minimalnie:

- email albo hash emaila + referencja do bezpiecznego kanału dostarczenia,
- typ roli,
- typ inwestycji,
- etap decyzji,
- skrót problemu,
- zgoda na materiał,
- zgoda marketingowa, jeśli istnieje,
- status dostarczenia,
- status analizy,
- decyzja właściciela,
- timestamp,
- TTL.

Nie zapisujemy:

- zbędnych danych osobowych,
- sekretów,
- cookies,
- tokenów,
- pełnych danych z dokumentacji klienta,
- plików uploadowanych przez klienta na starcie,
- pełnych promptów z PII w logach.

## RETENCJA I ZGODY

Rekomendacja startowa:

- rekord zgłoszenia: 12 miesięcy,
- logi techniczne: 14-30 dni,
- zgoda na materiał: przechowywana razem ze zgłoszeniem,
- zgoda marketingowa: osobne pole, domyślnie `false`,
- możliwość usunięcia danych na żądanie,
- brak kampanii bez zgody marketingowej albo innej zatwierdzonej podstawy prawnej.

Do decyzji właściciela:

- dokładny okres retencji,
- treść checkboxów,
- link do polityki prywatności,
- czy lead magnet działa tylko jako jednorazowa dostawa, czy też jako początek nurture.

## RYZYKA

1. RODO: zbieranie danych bez podstawy prawnej.
2. Zgody: pomylenie zgody na materiał ze zgodą marketingową.
3. Fake data: AI może obiecać dofinansowanie albo termin.
4. PII w logach: formularz może zawierać dane osobowe.
5. Spam: publiczny formularz może generować śmieciowe zgłoszenia.
6. Koszt: boty mogą odpalać Bedrock, jeśli nie ma limitów.
7. Dostarczalność: automatyczny mail z PDF może trafiać do spamu.
8. Zakres: lead magnet może przyciągnąć ludzi spoza persony, jeśli obietnica będzie za szeroka.
9. CRM write: zapis do CRM bez decyzji może zaśmiecić bazę.
10. Utrzymanie: formularz i zgody trzeba aktualizować, gdy zmienia się oferta.

## Koszt

Szacunek po wdrożeniu MVP:

- S3/CloudFront: niski, grosze przy małym ruchu.
- API Gateway + Lambda: zwykle niski koszt przy małych wolumenach.
- DynamoDB PAY_PER_REQUEST: niski koszt przy małych wolumenach.
- Bedrock: zależny od liczby zgłoszeń i długości analizy.
- Secrets Manager: tylko jeśli powstanie nowy sekret, około stały koszt miesięczny per sekret.

Próg COSTSEC dla MVP:

- obserwacyjny: $3/mies,
- decyzyjny: $10/mies,
- blokujący: $25/mies bez osobnego TAK.

## PIERWSZE 5 KROKÓW

1. Właściciel zatwierdza lead magnet: `Checklista gotowości inwestycji sportowej do wyceny i dofinansowania`.
2. Przygotować treść PDF i 8-9 pytań ankiety w dokumencie, bez publicznego formularza.
3. Przetestować jedno fikcyjne zgłoszenie przez Cloud CSO read only.
4. Przygotować projekt architektury AWS z nazwami zasobów, kosztem, rollbackiem i COSTSEC.
5. Dopiero po OK właściciela stworzyć formularz, endpoint i automatyczne dostarczenie obiecanego materiału.

## Decyzje właściciela

1. Czy lead magnet dotyczy ogólnej inwestycji sportowej, czy tylko lodowiska / nawierzchni / padla.
2. Czy materiał ma być PDF, checklistą online, kalkulatorem czy mini audytem.
3. Czy automatycznie wysyłamy tylko materiał, czy także proponujemy rozmowę w tym samym mailu.
4. Treść zgody na materiał.
5. Czy dodajemy osobną zgodę marketingową.
6. Retencja: rekomendacja 12 miesięcy.
7. Czy zapis do CRM ma być ręczny po decyzji, czy później automatyczny po TAK.

## Rekomendacja

Na dziś najlepszy wariant:

```text
PDF + krótka ankieta + automatyczna dostawa materiału + Cloud CSO draft follow upu tylko do decyzji właściciela.
```

Nie wdrażać jeszcze publicznie bez osobnego OK.
