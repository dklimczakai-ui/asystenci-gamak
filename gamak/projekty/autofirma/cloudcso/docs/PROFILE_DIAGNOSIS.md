# Diagnoza profilu biznesu: Cloud CSO

**Data:** 2026-05-11
**Status:** domknięcie Kroku 3
**Źródła:** `dane/oferta.md`, `dane/persona.md`, `dane/profil.md`, `dane/plan.md`, `context/oferta.md`, `context/persona.md`, `context/cso.md`, `marki/padel-raze/dane/oferta.md`

## PROFIL GŁÓWNY:

`B2B enterprise albo przetarg`

Uzasadnienie:

- GAMAK sprzedaje infrastrukturę sportową, często do JST, MOSiR, gmin, klubów i operatorów obiektów.
- Duża część sprzedaży idzie przez zapytania ofertowe, przetargi, SWZ, budżety, terminy, dokumentację i formalną ścieżkę decyzji.
- Klient często potrzebuje nie tylko ceny, ale też zakresu, technologii, referencji, dokumentacji i wsparcia przy procedurze.

## PROFIL DRUGI:

`Firma usługowa B2B`

Uzasadnienie:

- Poza przetargami GAMAK obsługuje kluby, inwestorów prywatnych, podwykonawców i partnerów.
- Część rozmów dotyczy normalnego B2B: doprecyzowania zakresu, szybkiej wyceny, transportu, montażu, serwisu lub dystrybucji.

## CO TO ZMIENIA W CLOUD CSO:

Cloud CSO ma działać ostrożnie i źródłowo.

Zasady:

- nie podawać ceny bez danych,
- nie obiecywać terminu bez źródła,
- rozpoznawać przetargi i eskalować SWZ/formalne ryzyka,
- pytać o lokalizację, zakres, metraż, termin, tryb zakupu i dokumentację,
- rozdzielać leady sprzedażowe od dostawców, zakupów technicznych i fałszywych pozytywów,
- przygotowywać drafty jako pomoc i kwalifikację, nie agresywny pitch,
- zawsze czekać na decyzję właściciela przed wysyłką.

## PIERWSZY TEST MAILA:

Najlepszy test startowy:

1. realny mail z MAILE oznaczony jako `LEAD`,
2. read only,
3. bez wysyłki,
4. bez archiwizacji,
5. bez zmian w CRM,
6. draft tylko po sprawdzeniu `oferta.md`, `persona.md`, `ghost.md`, `cso.md`,
7. Agent Harness Quality Gate przed decyzją właściciela.

Wykonany test:

- Lead Padel Raze, Cluj-Napoca, Rumunia.
- Draft przygotowany bez ceny i bez obietnicy transportu.
- Agent Harness Quality Gate: `PASS`.
- Decyzja właściciela: `OWNER_ACCEPTED_DRAFT`.
- Mail nie został wysłany.

## NAJWIĘKSZE RYZYKO:

Największe ryzyko to pomylenie kategorii `LEAD` z realną okazją sprzedażową.

W MAILE znaleziono fałszywe pozytywy: e-commerce, newslettery, banki, ubezpieczenia, testy i dostawców technicznych. Cloud CSO musi robić semantyczny filtr przed draftem.

Drugie ryzyko to zmyślenie ceny, terminu, transportu, zgodności, referencji albo statusu produktu.

## DECYZJE WŁAŚCICIELA:

1. Czy leady CEE dla Padel Raze obsługuje bezpośrednio GAMAK, czy B.R.A. Company.
2. Czy bizneszai.pl ma być poza Cloud CSO dla GAMAK, czy może być używany w wyjątkowych sytuacjach.
3. Które produkty zależne od kapitału można oznaczyć jako aktywne sprzedażowo.
4. Czy finansowanie inwestycji jest ofertą, partnerstwem, czy tylko tematem do eskalacji.
5. Kiedy Cloud CSO może przejść z read only do integracji z MAILE jako kanałem operacyjnym.
