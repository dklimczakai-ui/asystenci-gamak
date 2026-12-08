# Revenue Loop Test: CLOUDCSO

**Data:** 2026-05-11
**Tryb:** read only, bez wysyłki, bez archiwizacji, bez CRM write
**Źródło testu:** `examples/sample_lead_email.md`
**Dane klientów:** brak, mail fikcyjny

## 1. Czy pętla działa

Tak, minimalna pętla przychodowa działa na poziomie Fazy 1.

Cloud CSO potrafi:
1. rozpoznać okazję sprzedażową,
2. sprawdzić ofertę, personę, Ghosta i CSO,
3. przygotować bezpieczny draft,
4. przepuścić draft przez Agent Harness Quality Gate,
5. wskazać decyzję właściciela,
6. pokazać, gdzie jest szansa przychodowa.

Nie jest jeszcze domknięte:
- automatyczne przepisanie po `POPRAW`,
- przekazanie zaakceptowanego draftu do MAILE DRAFT protocol,
- wysyłka po konkretnym `TAK`.

## 2. Co system robi sam

Na przykładzie maila o modernizacji boiska wielofunkcyjnego:

- klasyfikuje intencję jako `LEAD`,
- przypisuje profil biznesu: `B2B usługi` + `B2G/JST`, jeśli nadawca to jednostka publiczna,
- rozpoznaje temat: nawierzchnia sportowa / modernizacja boiska,
- sprawdza aktywność oferty: nawierzchnie sportowe są aktywne, NS Pro ostrożnie, jeśli zależy od kapitału lub dostępności,
- sprawdza personę: pasuje, jeśli nadawcą jest szkoła, JST, MOSiR, klub lub operator obiektu,
- wykrywa braki: realny metraż, lokalizacja, typ nawierzchni, stan podbudowy, termin, tryb zakupu,
- przygotowuje draft bez ceny i bez obietnicy terminu,
- kieruje do decyzji właściciela.

## 3. Co wymaga TAK właściciela

Wymaga decyzji Daniela:

- wysłanie odpowiedzi,
- podanie ceny albo widełek, jeśli zakres nie jest potwierdzony,
- obietnica terminu realizacji,
- zapis leadu do CRM,
- follow up,
- przekazanie tematu do konkretnej osoby lub partnera,
- użycie realnego case study albo referencji.

## 4. Jaki draft powstał

MAIL DRAFT

Do:
kontakt@example.com

Temat:
Re: Zapytanie o nawierzchnię na boisko

Treść czysta do wysłania, bez markdown, analizy, tokenów i komend:

Dzień dobry,

dziękuję za wiadomość. Możemy sprawdzić temat nawierzchni na boisko wielofunkcyjne, ale nie chcę strzelać z ceną ani terminem bez kilku danych.

Żeby przygotować sensowną odpowiedź, proszę o informację:
1. gdzie znajduje się obiekt,
2. jaki jest dokładny metraż albo przybliżony wymiar boiska,
3. czy chodzi o samą nawierzchnię, czy także o podbudowę, linie i montaż.

Jeśli mają Państwo zdjęcia obecnego stanu albo krótki opis zakresu, proszę je dosłać. Po tych informacjach wrócę z konkretnym kierunkiem i dalszym krokiem.

Pozdrawiam
Daniel Klimczak

## 5. Czy draft przeszedł Agent Harness Quality Gate

HARNESS STATUS:
PASS

Poziom 1, CSO:
PASS. Draft odpowiada na intencję, nie sprzedaje na siłę, zadaje trzy potrzebne pytania i proponuje mały następny krok.

Poziom 2, Ghost:
PASS. Styl jest prosty, rzeczowy, bez korpomowy, bez hype i bez presji.

Poziom 3, Fake Data Check:
PASS. Draft nie podaje ceny, terminu, rabatu, case study, gwarancji ani obietnicy spoza oferty.

Poziom 4, Symulacja klienta:
PASS. Klient rozumie, co ma dosłać i dlaczego. Odpowiedź jest pomocna, nie nachalna.

## 6. Gdzie jest szansa przychodowa

Szansa przychodowa:
- modernizacja boiska wielofunkcyjnego,
- potencjalna sprzedaż nawierzchni sportowej,
- możliwy zakres dodatkowy: linie, montaż, doradztwo, dokumentacja albo większy projekt infrastruktury sportowej,
- możliwość wejścia w rozmowę z JST, szkołą, klubem albo operatorem obiektu.

Na tym etapie nie wolno szacować wartości sprzedaży, bo brakuje realnego metrażu, lokalizacji, zakresu i statusu podbudowy.

## 7. Co trzeba poprawić po teście

Do poprawy w systemie:

1. Dodać pętlę `POPRAW`: instrukcja Daniela, nowy draft, ponowny Agent Harness Quality Gate, nowa decyzja w PWA.
2. Dodać zapis bezpiecznego sygnału uczenia: oryginalny draft, status bramki, decyzja, komentarz właściciela, bez pełnych danych klienta.
3. Dopisać regułę, że dla nawierzchni Cloud CSO pyta najpierw o lokalizację, metraż i zakres, a nie o budżet.
4. Przygotować bezpieczne przekazanie zaakceptowanego draftu do MAILE DRAFT protocol, nadal bez automatycznej wysyłki.
5. Dodać w PWA osobny widok szczegółu decyzji Cloud CSO, gdy aktywna kolejka przestanie być pusta.

## Decyzja po teście

Minimalna pętla przychodowa jest gotowa do użycia na pojedynczym leadzie.

Następny techniczny krok Fazy 1:
`POPRAW` loop remote w MAILE PWA/API.
