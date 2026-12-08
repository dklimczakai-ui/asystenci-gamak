# SOURCE MAP: CLOUDCSO

Mapa źródeł kontekstu dla Cloud CSO. Ten plik nie zawiera danych klientów, sekretów ani pełnych treści maili.

## 1. Oferta i produkty

- Źródło: `dane/oferta.md`, pomocniczo `dane/plan.md`
- Aktualność: aktualne źródło robocze GAMAK
- Czy może trafić do Cloud CSO: tak, jako główne źródło prawdy o produktach, zakresie i cenach
- Anonimizacja: wymagana tylko dla konkretnych klientów, dealów i historii
- Brakuje: decyzji, czy Cloud CSO czyta źródło live, czy pracuje na okresowym snapshotcie w `context/oferta.md`

## 2. Persona, idealny klient i antyklient

- Źródło: `dane/persona.md`, pomocniczo `dane/profil.md`
- Aktualność: do użycia, ale wymaga odświeżenia pod aktualną ofertę i Cloud CSO
- Czy może trafić do Cloud CSO: tak
- Anonimizacja: wymagana, jeśli pojawią się realne osoby, firmy lub historie klientów
- Brakuje: krótkiego opisu antyklienta i sygnałów "nie kwalifikować"

## 3. Styl pisania i Ghost

- Źródło: `dane/ghost.md`, `dane/ghost_styl.md`, pomocniczo `dane/mail_context_updates.md`
- Aktualność: `ghost_styl.md` jest preferowany jako świeższy ekstrakt stylu
- Czy może trafić do Cloud CSO: tak, jako reguły tonu i formatu draftu
- Anonimizacja: wymagana dla przykładów realnych wiadomości i relacji
- Brakuje: krótkiego, bezpiecznego style guide do maili sprzedażowych

## 4. Reguły sprzedaży

- Źródło: `dane/cso.md`, `materialy/checklista_sprzedazy.md`, `materialy/checklista_lejki.md`, `materialy/dr_sprzedaz.md`, `materialy/wybor_lejka.md`
- Aktualność: źródła istnieją; checklisty są bazą, nie finalnym promptem Cloud CSO
- Czy może trafić do Cloud CSO: tak, jako logika kwalifikacji, następnego kroku i recenzji draftu
- Anonimizacja: zwykle nie, chyba że w przykładach są dane klientów
- Brakuje: lekkiej listy reguł "mail sprzedażowy: TAK / POPRAW / ODRZUĆ"

## 5. CRM lub arkusz leadów

- Źródło: `crm/`, `dane/crm/`
- Aktualność: CRM lokalny istnieje
- Czy może trafić do Cloud CSO: tak, jako lookup statusu, historii i segmentu klienta
- Anonimizacja: zawsze, bo to dane klientów
- Brakuje: decyzji, czy Cloud CSO używa CRM od startu. Brak CRM lookup nie blokuje startu; wtedy historia klienta = pusta

## 6. Skrzynki mailowe i MAILE

- Źródło: `dane/mail.md`, `projekty/autofirma/maile/docs/ROADMAP.md`, `projekty/autofirma/maile/docs/SYSTEM_MAP.md`
- Aktualność: MAILE istnieje i ma własne zasady DRAFT protocol
- Czy może trafić do Cloud CSO: tak, ale jako warstwa dostępu i decyzji, nie jako źródło prawdy o ofercie
- Anonimizacja: zawsze dla treści maili, nadawców, odbiorców, załączników i historii wątku
- Brakuje: osobnego OK na jakąkolwiek integrację techniczną

## 7. COSTSEC

- Źródło: `projekty/autofirma/costsec/docs/ZASADY.md`, `projekty/autofirma/costsec/docs/CLOUD_SAFETY.md`
- Aktualność: obowiązujące zasady nadrzędne
- Czy może trafić do Cloud CSO: tak, jako guardraile bezpieczeństwa
- Anonimizacja: nie dla zasad, tak dla incydentów, logów i przykładów
- Brakuje: brak. CLOUDCSO jest zarejestrowany w `projekty/autofirma/costsec/docs/SYSTEMY.md` jako karta systemu.

## 8. Role i odpowiedzialność

- `@mail`: narzędzie operacyjne do maili, DRAFT protocol i wysyłki po TAK. Nie zmieniać konfiguracji bez osobnego OK.
- `@cso`: źródło reguł sprzedażowych i recenzent logiki. Nie podejmuje decyzji o wysyłce.
- `@ghost`: źródło stylu. Nie jest źródłem prawdy o faktach, cenach ani historii klienta.
- CRM: źródło prawdy o aktualnym wpisie klienta, jeśli istnieje.
- Daniel: jedyna osoba, która zatwierdza wysyłkę.

## Decyzje właściciela do domknięcia

- Czy Cloud CSO ma czytać źródła `dane/*` live, czy używać snapshotów w `context/*`.
- Czy odświeżamy `persona.md` przed pierwszym promptem sprzedażowym.
- Czy CRM lookup jest obowiązkowy przed każdym draftem dla znanego nadawcy.
- Zamknięte 2026-05-11: CLOUDCSO dopisany do `costsec/docs/SYSTEMY.md`.
- Czy MAILE ma przekazywać do Cloud CSO tylko wybrane maile LEAD/KLIENT, czy pełną kolejkę do ręcznej decyzji.
