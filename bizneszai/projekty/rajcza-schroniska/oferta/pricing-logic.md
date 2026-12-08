# PRICING LOGIC — uzasadnienie cen 8k / 22k / 40k

> **Audytorium:** Daniel (do bronienia ceny gdy klientka zapyta "skąd tyle?").
> NIE pokazuj klientce. To Twój wewnętrzny model.

---

## ZAŁOŻENIA BAZOWE

### Stawka Daniela (fractional CTO/CMO/Builder)
- **250 zł netto / godzina** — mid-senior PL freelance rate 2026
- Realistyczna, średnia rynkowa dla AI builderów z portfolio
- Niżej niż agencje (300-450 zł/h), wyżej niż student/junior (80-150 zł/h)

### Koszty zmienne per klient
- AWS infrastructure: ~50-150 zł/mc (Lambda + DDB + S3 + SES, w zależności od skali)
- Domeny (jeśli kupujemy): ~80 zł/rok
- Hosting strony statycznej: ~30 zł/mc (jeśli na Cyber-Folks albo S3+CloudFront ~$1/m)
- Tooling proporcja: ~50 zł/mc (część Cursor / Claude API / Brevo)
- Bedrock dla asystentów: ~30-200 zł/mc (zależy od wolumenu)

### Marża celowa
- **Setup jednorazowy: 30-40% marży** (po opłaceniu mojego czasu)
- **Recurring abonament: 50-65% marży** (skala daje lepszą marżę)

---

## TIER 1 — BASIC (8 000 zł setup + 500 zł/mc)

### Co wchodzi (godziny pracy Daniela)
| Zadanie | Godziny | Koszt (×250 zł) |
|---------|---------|-----------------|
| Strona statyczna (HTML/CSS) - 1 single-page MVP | 12h | 3 000 zł |
| SEO/LEO/GEO setup (meta, schema, llms.txt, robots, sitemap) | 4h | 1 000 zł |
| Google My Business × 3 obiekty + verification | 3h | 750 zł |
| @rezerwator setup (Lambda + DDB + integracja z formularzem) | 6h | 1 500 zł |
| Onboarding klientki + 4h szkolenia | 4h | 1 000 zł |
| Project management + dokumentacja | 2h | 500 zł |
| **RAZEM PRACA** | **31h** | **7 750 zł** |
| Bufor + marża 3% | | 250 zł |
| **CENA OFEROWANA** | | **8 000 zł** |

### Recurring 500 zł/mc
| Pozycja | Koszt | Zysk |
|---------|-------|------|
| AWS infrastructure (Lambda + DDB skala podstawowa) | 80 zł | |
| Hosting strony + domena (proporcja) | 50 zł | |
| Bedrock Haiku dla @rezerwator (~5-15 quote'ów/dzień) | 60 zł | |
| Monitoring + maintenance (2h/mc × 250) | 500 zł | -190 zł 😱 |
| **RAZEM KOSZT** | **690 zł** | |
| **CENA** | **500 zł** | **−190 zł / mc** |

⚠️ **UWAGA BASIC ABONAMENT:** Mam ujemną marżę miesięczną na BASIC.
To **strategia akwizycji** — BASIC ma być przynętą do upgrade na FULL po 6-12 miesiącach.
Alternatywa: BASIC = 800 zł/mc. Decyzja Daniela: rozmiar leadgen vs cash flow.

### Decoy effect dla BASIC
BASIC celowo:
- Tylko 1 asystent (rezerwator) — gdy klient zacznie używać, zobaczy że potrzebuje też outreach
- Brak bloga (więc SEO rośnie wolno — klient sam zechce blog dodać)
- Brak osobnych stron per obiekt — gdy zauważy że to byłoby mocniejsze SEO, zechce FULL

---

## TIER 2 — FULL (22 000 zł setup + 1 500 zł/mc) ⭐ TARGET

### Co wchodzi (godziny pracy)
| Zadanie | Godziny | Koszt (×250 zł) |
|---------|---------|-----------------|
| Strona multi-page (4 strony: home + 3 obiekty) | 24h | 6 000 zł |
| Blog SEO setup + 6 pierwszych artykułów | 16h | 4 000 zł |
| SEO/GEO/LEO pełny + linkbuilding setup | 8h | 2 000 zł |
| @rezerwator setup | 6h | 1 500 zł |
| @outreach-szkoly: setup pipeline + baza 5000 szkół (scraping RSPO + walidacja) | 16h | 4 000 zł |
| @content-rajcza setup + pierwszy 30-dniowy plan postów | 8h | 2 000 zł |
| Facebook Ads setup (Pixel, audiencje, pierwsze 3 kampanie) | 4h | 1 000 zł |
| Onboarding + 8h szkolenia | 8h | 2 000 zł |
| **RAZEM PRACA** | **90h** | **22 500 zł** |
| Round-down | | -500 zł |
| **CENA OFEROWANA** | | **22 000 zł** |

### Recurring 1 500 zł/mc
| Pozycja | Koszt |
|---------|-------|
| AWS infrastructure (3 asystenci) | 150 zł |
| Hosting + domena + Brevo (mailing 5000+) | 100 zł |
| Bedrock (Haiku + Sonnet dla content) | 200 zł |
| Maintenance + monitoring + raporty (3h/mc × 250) | 750 zł |
| 1 artykuł blog/mc (1.5h × 250) | 375 zł |
| **RAZEM KOSZT** | **1 575 zł** |
| **CENA** | **1 500 zł** |
| **Marża** | **−75 zł 😬** |

⚠️ FULL też ma cieniutką marżę na recurring. Robi się rentowny przy 2-3 klientach (skala maintenance).

### Dlaczego FULL = TARGET dla 80% klientów
- Pełen pakiet od ręki — outreach + content + SEO razem
- Cena 22k vs wartość rynkowa pojedynczych usług (~43k = patrz value stack w ofercie)
- W cyklu 12 miesięcznym zwraca się: +30% obłożenia = ~9 turnusów × 3750 zł marży klientki = 33 750 zł zysk klientki
- 1500/m × 12 = 18 000 zł — klient czuje że to "godziwa cena za to wszystko"

---

## TIER 3 — PREMIUM (40 000 zł setup + 3 000 zł/mc)

### Co wchodzi (godziny pracy)
| Zadanie | Godziny | Koszt |
|---------|---------|-------|
| Wszystko z FULL | 90h | 22 500 zł |
| @koordynator (grafik 3-4 obiektów, dashboard) | 12h | 3 000 zł |
| @ghost-rajcza (trening na 30+ maili klientki) | 8h | 2 000 zł |
| CRM dedykowany (lista szkół historycznych + nowych) | 16h | 4 000 zł |
| Booking real-time (real availability + payment integration) | 24h | 6 000 zł |
| Wirtualne spacery 360° × 3 obiekty (Google Indoor) | 8h | 2 000 zł |
| Setup PR/media outreach | 4h | 1 000 zł |
| Onboarding rozszerzony + 16h szkoleń | 16h | 4 000 zł |
| **RAZEM PRACA** | **178h** | **44 500 zł** |
| Round-down | | -4 500 zł |
| **CENA OFEROWANA** | | **40 000 zł** |

### Recurring 3 000 zł/mc
| Pozycja | Koszt |
|---------|-------|
| AWS infrastructure pełna | 250 zł |
| Hosting + domeny + tooling | 200 zł |
| Bedrock pełen (5 asystentów) | 400 zł |
| Wideo marketing (1/kwartał × 250 zł = ~83/mc + production) | 500 zł |
| 8h CMO Daniel/mc (250 × 8) | 2 000 zł |
| 2 artykuły blog/mc | 750 zł |
| Maintenance + raporty | 500 zł |
| Mailing + reklamy management (ad spend osobno) | 200 zł |
| **RAZEM KOSZT** | **4 800 zł** |
| **CENA** | **3 000 zł** |
| **Marża** | **−1 800 zł** |

⚠️ PREMIUM też ujemny na recurring. **Ale 40k setup + 3 sponsoring x 12 = 76k rok 1.**
Praca = 178h setup + 12×8h = 274h × 250 = 68 500 zł.
**Marża projektu: 76 000 - 68 500 - 12×koszt operacyjny (200+400+500+200+250 = 1550 ×12 = 18 600) = -11 100.**
**PREMIUM jest NIERENTOWNY w cyklu rocznym chyba że Daniel obetnie swój czas.**

### Decyzja strategiczna dla PREMIUM
- Jako **CASE STUDY na rok 1** — zaakceptowalne stracone 10k jeśli klient daje dobry referral
- W roku 2 — kontrakt automatic obniża się do 1500/mc utrzymanie (jak napisane w ofercie) → rentowność wraca
- Najlepiej: PREMIUM nie sprzedawać na start. Tylko gdy klient sam pyta o "wszystko".

---

## STRATEGIA SPRZEDAŻOWA

### Co mówić klientce o cenie

**NIE:**
- ❌ "Bo 250 zł × 90 godzin"
- ❌ "Marża 30%"
- ❌ Cokolwiek z modelu kosztowego

**TAK (value stack):**
- ✅ "Pełna wartość rynkowa tych usług to 43 000 zł"
- ✅ "Nasza cena 22 000 zł to ~50% wartości rynkowej"
- ✅ "Po 9 dodatkowych turnusach zwraca się — przy +30% obłożenia"

### Anchor (psychologia)
Pokazuj ceny w kolejności: PREMIUM (40k) → FULL (22k) → BASIC (8k).
Klient widzi najpierw 40k → 22k wygląda jak "rozsądny środek" → 80% wybiera FULL.
**NIE odwrotnie** (8k → 22k → 40k = 80% wybiera BASIC, najtańsze).

### Jak bronić ceny w rozmowie
**"To dużo"**
→ "Średni turnus klasy 25 dzieci × 500 zł = 12 500 zł. Marża 30% = 3750 zł. **3 dodatkowe turnusy** w roku i FULL już się zwrócił. A system pracuje 12 miesięcy."

**"Mogę sam zrobić tańszą stronę"**
→ "Strona to 10% wartości. 90% to outreach, asystenci, content, baza szkół. Sam zbudujesz to w pół roku — Twoich 100h pracy = ile to warte u Ciebie?"

**"Pomyślę"**
→ "Oczywiście. Tylko termin — jeśli ruszymy w maju → sezon 2026/2027 łapiemy z marszu. Każdy miesiąc opóźnienia = 5-10 utraconych turnusów."

---

## BENCHMARK RYNKOWY

### Co kosztują KONKURENCYJNE rozwiązania
- Pojedyncza strona statyczna z SEO (agencja): 8-15 tys
- Blog SEO 12 art/rok (copywriter): 6-12 tys
- Outreach mailing (HubSpot setup + listy): 5-10 tys + 500/m
- CRM dedykowany: 8-20 tys
- AI Chatbot (Custom Bedrock): 10-25 tys
- **Razem konkurencyjnie:** 37-82 tys
- **My: 22 000 zł.** Bo Daniel = jeden człowiek z jednym stackiem = brak kosztów obsługi agencji.

### Czemu nasza cena jest UCZCIWA dla klienta
- Klient płaci Danielowi za pracę + minimalną marżę
- AWS koszt prawie żaden (skala bardzo mała)
- Brak agency overhead (project manager, account manager, juniorzy)
- Klient dostaje SENIOR experience za junior price

### Czemu nasza cena jest UCZCIWA dla Daniela
- Setup 22k = 90h × 250 zł = uczciwa stawka senior freelance
- Recurring na granicy break-even → strategia: zbieraj klientów, gdy 5+ klientów → procesy + automatyzacje obniżają cost ×3-5

---

*Pricing logic v1.0 - 11.05.2026*
*UWAGA: rewizja po 3 klientach (kalibracja recurring marży)*
