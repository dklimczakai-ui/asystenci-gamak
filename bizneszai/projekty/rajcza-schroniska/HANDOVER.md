# HANDOVER — Projekt Rajcza (gdzie skończyliśmy 11.05.2026 ~22:00)

> **Czytaj to PIERWSZE** gdy wracasz do projektu. Wszystko inne w tym folderze.

---

## STATUS OGÓLNY

✅ **Fundament gotowy do wysyłki klientce** (oferta, mail, strona, biznesplan, asystenci).
⚠️ **Cinematic scroll — NIE działa, wrzucone do osobnego folderu** (do debugowania innym razem).

**Następna akcja Daniela:** wysłać mail v2 do klientki z 8 pytaniami + linkiem do oferty 3-tier.

---

## CO ZOSTAŁO ZROBIONE (11.05.2026 yolo session)

### 1. Research klientki
- WebFetch dwdrajcza.pl + ssmrajcza.pl
- Odkrycie: 2 brandy ten sam tel `33 864 33 55` = ta sama organizacja (Fundacja "POZNAJ BESKIDY")
- Lokalizacje rozjeżdżają się między stronami (3 lub 4 obiekty — do potwierdzenia z klientką)
- **Literówka w mailu Węgierskiej Górki:** `iwojam@gmial.com` (gmial, nie gmail) — Twój quick win na otwarcie rozmowy

### 2. Deep research konkurencji + SEO (Agent Explore)
- **`research/konkurencja-beskidy.md`** — TOP 10 ośrodków Beskidy z URL/cenami/pojemnością
  - KRÓL SEO: Zawojka.pl (TOP 1 na "zielona szkoła Beskidy" + featured snippet)
  - KONKURENT LOKALNY: nowe schronisko Oźna w Rycerce Górnej (2025) — uwaga długoterminowo
  - Wasza cena 615 zł vs średnia 760-980 zł = przewaga
  - **NIKT nie specjalizuje się w harcerstwie** → Wasza nisza
- **`biznesplan/seo-keyword-research.md`** — 7 fraz z trudnością + roadmap 12 mies.
  - Łatwe wins: "obozy harcerskie Beskidy", "schronisko młodzieżowe Beskidy"
  - Trudne: "zielona szkoła Beskidy" (Zawojka dominuje)

### 3. Strategia (CMO + CSO + biznesplan)
- **`biznesplan/biznesplan-master.md`** — 5 kanałów pozyskiwania, lejek B2B, harmonogram 8 tyg
- **`biznesplan/pozycjonowanie.md`** — USP (4 filary), brand promise, voice & tone, 5 hook variants, content calendar
- **`oferta/pricing-logic.md`** — model kosztowy (250 zł/h × godziny), uzasadnienie 8k/22k/40k
- **`oferta/oferta-3tier-v2.md`** — value stack, anchor pricing, decoy effect, ROI 3-letni
- **`oferta/mail-do-klientki-v2.md`** — PAS framework (Problem→Agitation→Solution→CTA)
- **`oferta/mail-do-klientki-1.md`** — v1, ciepła wersja otwierająca z 8 pytaniami (alternatywa)

### 4. 5 dedykowanych asystentów AI (specyfikacje)
- **`asystenci/rezerwator.md`** — auto-quote w godzinę
- **`asystenci/ghost-rajcza.md`** — styl klientki
- **`asystenci/outreach-szkoly.md`** — kampanie mailowe do bazy szkół
- **`asystenci/content-rajcza.md`** — blog + social media
- **`asystenci/koordynator.md`** — grafik turnusów

### 5. Strona internetowa (działająca!)
- **`website/index.html`** + **`website/styles.css`** — dark hero + aurora + bento + glassmorphism
- Sekcje: hero, marquee target groups, obiekty bento, **Czemu My** (4 filary USP), program 5 dni, dla kogo, cennik + kalkulator, realizacje Daniela (5 case studies + 1 CTA), FAQ, kontakt dark
- SEO/LEO/GEO: schema.org @graph, llms.txt, sitemap.xml, robots.txt z explicit AI crawlers
- **STATUS: DZIAŁA. Otwórz `website/index.html` w przeglądarce.**

---

## CO NIE DZIAŁA / DO POPRAWY

### 🔴 Cinematic scroll (GSAP + Lenis)
- Próbowałem dodać scroll animations (parallax gór, counter stats, reveal sekcji)
- **Bug:** `gsap.from(opacity:0)` bez fallback zostawia sekcje niewidoczne gdy lib się nie załaduje. Plus Lenis konflikt z native scroll.
- **Pliki broken:** `website-cinematic-broken/` (zachowane do debugowania)
- **Rollback:** strona w `website/` to v1 odzyskana z `website-v1-backup/` + nałożone poprawki treści (real stats, Czemu My, Realizacje, marquee target groups)
- **Lekcja:** następnym razem testować w przeglądarce ZANIM zatwierdzę. Plus `gsap.to()` z baseline visible zamiast `from(opacity:0)`.

### 🟡 Plik `cinematic.js` i `cinematic-plan.md`
Zostały w `website-cinematic-broken/`. Plan jest dobry, kod ma bug. Do iteracji.

---

## STRUKTURA FOLDERU (33+ pliki)

```
bizneszai/projekty/rajcza-schroniska/
├── HANDOVER.md ⬅ czytasz teraz
├── README.md
├── dane/
│   ├── klient.md ⭐ (audyt klientki, pytania do zadania)
│   ├── persona-nauczyciel.md
│   ├── persona-dziecko.md
│   └── stan-aktualny.md
├── biznesplan/
│   ├── biznesplan-master.md
│   ├── pozycjonowanie.md
│   └── seo-keyword-research.md
├── oferta/
│   ├── oferta-3tier-v2.md ⭐ (gotowa do wysyłki)
│   ├── pricing-logic.md (Twoje wewnętrzne — NIE pokazuj klientce)
│   ├── mail-do-klientki-1.md (wersja ciepła otwierająca)
│   ├── mail-do-klientki-v2.md ⭐ (wersja PAS — bardziej sprzedażowa)
│   └── oferta-3tier.md (v1 — zachowana do referencji)
├── asystenci/
│   ├── README.md
│   ├── rezerwator.md
│   ├── ghost-rajcza.md
│   ├── outreach-szkoly.md
│   ├── content-rajcza.md
│   └── koordynator.md
├── research/
│   ├── konkurencja-beskidy.md ⭐ (real data 10 ośrodków)
│   └── baza-szkol-howto.md
├── website/                          ⬅ DZIAŁA, używaj tej
│   ├── index.html
│   ├── styles.css
│   ├── llms.txt
│   ├── robots.txt
│   └── sitemap.xml
├── website-v1-backup/                ⬅ bezpieczna kopia (pierwsza działająca wersja)
└── website-cinematic-broken/         ⬅ próba cinematic, do debugowania
    ├── (+ cinematic.js i cinematic-plan.md)
```

---

## CO ZROBIĆ JAK WRÓCIMY

### Priorytet 1 — WYŚLIJ MAIL KLIENTCE (10 min)
1. Otwórz `oferta/mail-do-klientki-v2.md` (PAS) ALBO `mail-do-klientki-1.md` (ciepły)
2. Skopiuj treść do swojego maila
3. Uzupełnij `[imię]`, `[data]`, `[telefon]`
4. Zweryfikuj że literówka `iwojam@gmial.com` nadal jest na stronie DWD (jeśli nie — usuń tę sekcję z maila)
5. Wyślij

### Priorytet 2 — Po odpowiedzi klientki
1. Otrzymujesz odpowiedzi na 8 pytań z `dane/klient.md` (sekcja "Dane brakujące")
2. Doprecyzuj scope (np. ile obiektów, jaki budżet → tier BASIC/FULL/PREMIUM)
3. Wyślij `oferta/oferta-3tier-v2.md` jako załącznik
4. Umów 30-min konsultację telefoniczną

### Priorytet 3 — Cinematic scroll (opcjonalne, ostrożnie)
Jeśli chcesz iterować cinematic:
1. Otwórz `website-cinematic-broken/` żeby zobaczyć co było zrobione
2. Plan jest dobry (`cinematic-plan.md`) — ale `cinematic.js` ma bug `gsap.from(opacity:0)`
3. **Fix podejścia:** użyć `gsap.to()` z baseline opacity:1, animować tylko `transform` (slide, scale)
4. **Test każdy krok w przeglądarce PRZED commit**
5. **Lenis pomiń** — zwykły scroll wystarczy

### Priorytet 4 — Domena i hosting (gdy klientka zaakceptuje)
1. Decyzja brand: zachować 2 strony (dwdrajcza + ssmrajcza) czy konsolidować pod `domwbeskidach.pl`
2. Zakup domeny (jeśli nowa)
3. Setup hostingu (Cyber-Folks / Hostcreators / AWS S3+CloudFront)
4. Deploy: FTP upload static files
5. Google Search Console + GMB × 3 obiekty

---

## KLUCZOWE LICZBY DO ZAPAMIĘTANIA

| Co | Wartość |
|----|---------|
| Tel klientki centrala | 33 864 33 55 |
| Email klientki Rajcza | biuro@dwdrajcza.pl / biuro@ssmrajcza.pl |
| Cena turnusu Rajcza (5 dni) | ~615 zł / dziecko |
| Cena Zawojki (konkurent #1) | 760 zł — przewaga 145 zł |
| Cena Jodły (tania) | 360 zł — ale tylko 70 osób, słabe GMB |
| BASIC tier | 8 000 zł setup + 500 zł/mc |
| FULL tier (rekomendowany) | 22 000 zł setup + 1 500 zł/mc |
| PREMIUM tier | 40 000 zł setup + 3 000 zł/mc |
| Średni turnus klientki | 25 osób × 12 500 zł brutto × 30% marża = 3 750 zł/turnus |
| ROI FULL | break-even rok 1, +100 tys w 3 lata |

---

## DECYZJE OTWARTE (wymagają klientki + Daniel)

- [ ] **Brand:** zachować 2 brandy (DWD + SSM) czy konsolidować pod parasol „Dom w Beskidach"?
- [ ] **Domena:** dwdrajcza.pl + ssmrajcza.pl zostawić, czy kupić wspólną?
- [ ] **Cold outreach do szkół:** klientka musi świadomie zaakceptować (legal OK, ale jej zgoda warunek)
- [ ] **Liczba obiektów:** 3 czy 4? (Węgierska Górka w DWD vs Rycerka w SSM)
- [ ] **Wybór tieru:** BASIC / FULL / PREMIUM (zależy od budżetu klientki)
- [ ] **Termin startu:** czy zdążymy przed sezonem szkolnym wrzesień 2026?

---

## NIE ZAPOMNIJ

- 🔴 **Chrzanów dokumenty deadline 15.05** — to gamak/Padel Raze, NIE Rajcza. Priorytet wyższy! (Basia robi)
- 🟡 **Karpacz follow-up** — wynajem lodowiska 2027, mail z auto-importu 05.05
- 🟡 **Warsztat Mirka kontynuacja** — gdy wróci, lista braków infrastruktury

---

*HANDOVER zapisany 11.05.2026 ~22:10 po sesji yolo*
*Następna sesja: zacznij od czytania tego pliku.*
