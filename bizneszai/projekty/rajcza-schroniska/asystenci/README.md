# DEDYKOWANI ASYSTENCI — Schroniska Rajcza

> **Zasada:** Każdy asystent = JEDNA rola, JEDEN cel, JEDNO menu.
> Proste prompty, proste zadania, proste wyniki. Klientka rozumie i potrafi obsługiwać.

---

## SPIS ASYSTENTÓW (5 sztuk)

| Asystent | Cel | Trigger (wywołanie) | Output | Tier |
|----------|-----|---------------------|--------|------|
| **@rezerwator** | Zapytanie szkoły → quote w <1h | Formularz na stronie / mail rezerwacyjny | Mail z wyceną | BASIC+ |
| **@ghost-rajcza** | Pisanie w stylu klientki | "Napisz mail do..." | Draft maila | PREMIUM |
| **@outreach-szkoly** | Cold mailing do szkół | Kampania sezonowa (auto-trigger) | Wysłany mailing + raport | FULL+ |
| **@content-rajcza** | Blog + social media | Codziennie (post FB/IG), 1x/mies (blog) | Gotowy do publikacji content | FULL+ |
| **@koordynator** | Grafik turnusów + obłożenie | Codziennie rano (status) | Dashboard + alerty | PREMIUM |

---

## ARCHITEKTURA (prosto)

```
KLIENT (szkoła, harcerstwo, parafia)
        │
        ▼
┌──────────────────────────────────┐
│  STRONA WWW (formularz + blog)   │
│  ↓                                │
│  @rezerwator (auto-quote 24/7)    │
└──────────────────────────────────┘
        │
        │ szkoła pyta o termin
        ▼
┌──────────────────────────────────┐
│  @ghost-rajcza (styl klientki)    │
│  ↓                                │
│  Klientka czyta draft → wysyła    │
└──────────────────────────────────┘
        │
        │ klient zarezerwował
        ▼
┌──────────────────────────────────┐
│  @koordynator (grafik 3-4 obiekt) │
│  ↓                                │
│  Aktualizacja kalendarza          │
└──────────────────────────────────┘

PARALELNIE (cały czas):

┌──────────────────────────────────┐
│  @outreach-szkoly                 │
│  ↓                                │
│  Sekwencja mailowa do 5000 szkół  │
└──────────────────────────────────┘

┌──────────────────────────────────┐
│  @content-rajcza                  │
│  ↓                                │
│  1 post/dzień FB+IG, 1 art/mies   │
└──────────────────────────────────┘
```

---

## CO ASYSTENT POTRZEBUJE OD KLIENTKI (training data)

### @rezerwator
- Aktualny cennik (zaktualizowany Excel/PDF)
- Lista atrakcji + ich koszt
- Pojemność każdego obiektu
- Reguły rezerwacji (min. liczba osób, terminy odwołań)
- Wzory poprzednich quote'ów (10+ przykładów)

### @ghost-rajcza
- 30+ przykładów maili napisanych przez klientkę (do nauczycieli, do harcerzy, do partnerów)
- Tonacja: ciepła, rodzinna, bez korporacyjnej sztywności
- Stałe zwroty: "Drogi/Droga...", "Pozdrawiam serdecznie z Beskidów"
- Ulubione słowa/sformułowania

### @outreach-szkoly
- Lista szkół docelowych (my zbudujemy 5000+)
- Wzory maili sezonowych (4 sezony × 3 wersje = 12 wzorców)
- Reguły segmentacji (szkoła podstawowa vs ponadpodstawowa, harcerstwo vs parafie)
- Aprobata klientki dla każdego wzorca

### @content-rajcza
- Galeria zdjęć (min. 200) z różnych turnusów
- Lista atrakcji (do rotacji w postach)
- Kalendarz świąt/eventów (Dzień Ziemi, Dzień Dziecka, Boże Narodzenie itd.)
- Hashtagi i konta do oznaczania (partnerzy, gmina, szkoły wracające)

### @koordynator
- Aktualny system rezerwacji (Excel/Google Calendar/kalendarz papierowy)
- Pojemność per obiekt
- Aktualne rezerwacje (Excel/PDF z najbliższych 6 miesięcy)
- Reguły overbookingu (czy dozwolony 5%? 10%?)

---

## INSTRUKCJA UŻYCIA DLA KLIENTKI (po wdrożeniu)

### Codziennie rano (5 min)
1. Otwórz dashboard `https://rajcza-asystenci.bizneszai.pl/dashboard`
2. Sprawdź **@koordynator** - jakie nowe rezerwacje, czy są luki
3. Sprawdź **@rezerwator** - jakie quote'y czekają na Twoje OK
4. Sprawdź **@outreach-szkoly** - ile szkół odpowiedziało (jeśli aktywna kampania)
5. Sprawdź **@content-rajcza** - co zaplanowane na dziś (akceptujesz/odrzucasz)

### Co tydzień (30 min)
- Przegląd raportów wszystkich asystentów
- Decyzje strategiczne (jakie nowe kampanie, jakie zmiany w cenniku)

### Co miesiąc (1h)
- Spotkanie z Danielem (review wyników, plan na nowy miesiąc)
- Aktualizacja contentu/strategii

---

## ZASADA ZŁOTA: KAŻDY DRAFT WYMAGA TWOJEJ AKCEPTACJI

Asystenci NIE wysyłają nic same. Każdy mail, post, mailing - **najpierw widzisz Ty, akceptujesz Ty, wysyłany jest po Twoim "TAK"**.

Wyjątek: @rezerwator dla bardzo prostych zapytań typu "Czy macie wolne terminy w listopadzie?" - tu pyta back zanim cokolwiek wyśle.

Można skonfigurować poziom autonomii:
- **MANUAL** (start): wszystko czeka na Ciebie
- **HALF-AUTO** (po 3 miesiącach): asystent wysyła sam jeśli pewność >90%
- **AUTO** (po 6 miesiącach): pełna autonomia z weekly review

---

*Spis asystentów - 11.05.2026*
