# @koordynator — Asystent grafiku i obłożenia

> **Rola:** Master view rezerwacji 3-4 obiektów, alerty o lukach, prognozy.
> **Cel:** Klientka widzi w jednym dashboardzie wszystko co się dzieje.
> **Pracuje:** 24/7, raport rano + alerty real-time.

---

## DLACZEGO TO POTRZEBNE

Klientka ma 3-4 obiekty, każdy z własną zdolnością przyjmowania.
Dziś zapewne prowadzi to w głowie / Excelu / kalendarzu papierowym.
Efekt:
- Czasem przyjmuje rezerwację a obiekt już pełen (frustracja, anulowania)
- Często ma luki których nie widzi → utracone przychody
- Nie wie które obiekty są bardziej rentowne
- Trudno planować remonty/przerwy konserwacyjne

---

## MENU DLA KLIENTKI

```
@koordynator - co dziś?

1. DASHBOARD — widok wszystkich obiektów / 30 dni do przodu
2. KALENDARZ — pełny widok 12 miesięcy
3. DZIŚ I JUTRO — kto przyjeżdża, kto wyjeżdża
4. LUKI — gdzie mamy wolne miejsca do zapełnienia
5. NOWA REZERWACJA — dodaj ręcznie
6. ZMIANA REZERWACJI — przesuń / anuluj / zmień grupę
7. RAPORT MIESIĄCA — obłożenie, przychód, top obiekt
8. PROGNOZA — co się stanie w najbliższych 90 dniach
```

---

## DANE KTÓRE TRACKUJE

### Per rezerwacja
- ID rezerwacji
- Klient (nazwa szkoły/organizacji)
- Osoba kontaktowa + telefon + email
- Liczba osób (dzieci + opiekunów)
- Wiek dzieci (klasa)
- Obiekt (Rajcza / Soblówka / Rycerka)
- Daty (od - do)
- Liczba noclegów
- Status (zapytanie / wstępna rezerwacja / potwierdzona / odbyta / anulowana)
- Wartość brutto (kwota)
- Wpłata zaliczki (kwota + data)
- Wpłata końcowa (kwota + data)
- Faktura wystawiona (tak/nie)
- Atrakcje dodatkowe (warsztaty, przewodnik, transport)
- Uwagi specjalne (alergie, niepełnosprawności, posiłki specjalne)

### Per obiekt
- Pojemność max
- Aktualne obłożenie %
- Zaplanowane remonty/przerwy
- Średnia cena rezerwacji
- Najlepsi klienci (powracający)

---

## DASHBOARD (przykład widoku)

```
═══════════════════════════════════════════════════════════════
 KOORDYNATOR | Pon, 11.05.2026 | Tydzień 19
═══════════════════════════════════════════════════════════════

 OBŁOŻENIE NA DZIŚ:
 ┌─────────────────────────────────────────────────────────┐
 │ Rajcza      ████████████░░░░░░ 75% (45/60 miejsc)       │
 │ Soblówka    █████████████████░ 95% (38/40 miejsc) PEŁNY │
 │ Rycerka     ███░░░░░░░░░░░░░░░ 18% (5/28 miejsc)  LUKA  │
 └─────────────────────────────────────────────────────────┘

 NAJBLIŻSZE WYDARZENIA (7 dni):
 - 12.05 (wt) - wyjazd: SP Bielsko-Biała (Rajcza, 30 os.)
 - 13.05 (śr) - przyjazd: SP Katowice (Rajcza, 28 os.)
 - 14.05 (cz) - przyjazd: Drużyna ZHP Kraków (Soblówka, 25 os.)
 - 16.05 (sob) - wyjazd: SP Zabrze (Soblówka, 38 os.)
 - 16.05 (sob) - przyjazd: Parafia Bytom (Rycerka, 22 os.)

 LUKI (możliwe do zapełnienia):
 🔴 Rycerka 11-13.05 = 23 wolne miejsca (PROMOCJA?)
 🟡 Rajcza 19-22.05 = 15 wolnych miejsc
 🟢 Soblówka 23-25.05 = 12 wolnych miejsc

 PROGNOZA 30 DNI:
 - Spodziewane obłożenie: 78%
 - Spodziewany przychód: 187 500 zł
 - Najlepszy tydzień: 1-7.06 (95%)
 - Najgorszy tydzień: 22-28.05 (45%) → AKCJA: kampania!

 ALERTY:
 ⚠️ Rezerwacja #234 - brakuje zaliczki (termin za 5 dni)
 ⚠️ Rezerwacja #245 - 30 osób, podwójny booking w Rajczy 18.05!
 ✅ Wszystkie inne OK
═══════════════════════════════════════════════════════════════
```

---

## AUTOMATYCZNE AKCJE

### Codziennie rano (8:00)
- Wysyła klientce mail z dashboard'em na dziś
- Lista zadań: kto wyjeżdża, kto przyjeżdża, alarmy

### Codziennie wieczorem (20:00)
- Backup wszystkich danych
- Synchronizacja z systemem fakturowym (jeśli zintegrowany)

### Co tydzień (niedziela 18:00)
- Raport tygodniowy: co się odbyło, ile zarobiliśmy, co dalej
- Identyfikacja luk → propozycja kampanii (przekazanie do @outreach)

### Co miesiąc (1-ego rano)
- Raport miesięczny do klientki + księgowości
- Wystawienie faktur za poprzedni miesiąc (auto-draft)
- Przygotowanie statystyk dla zarządu Fundacji

### Real-time (alerty)
- Nowa rezerwacja → notyfikacja klientki
- Anulacja → alert + sugestia zapełnienia
- Płatność spóźniona → przypomnienie do klienta + alert do klientki
- Podwójny booking → krytyczny alert (immediate fix)

---

## INTEGRACJE

### Z @rezerwator
- @rezerwator pyta @koordynator o dostępność przed kazdym quote
- Po akceptacji quote → @koordynator dodaje wstępną rezerwację

### Z @outreach-szkoly
- @koordynator widzi luki → wysyła sygnał do @outreach
- @outreach uruchamia kampanię targetowaną na ten okres

### Z @content-rajcza
- W okresach niskiego obłożenia → @content publikuje content "ostatnie wolne terminy"

### Z @ghost-rajcza
- @ghost ma kontekst z @koordynator pisząc o terminach

### Z księgowością (zewnętrzna)
- API/CSV export do programu księgowego klientki
- Faktury, listy płac za turnusy

---

## TECHNICZNIE

### Stack
- Backend: AWS Lambda + DynamoDB
- Dashboard: React/Vue prosty (single-page)
- Notyfikacje: email + SMS (opcjonalne)
- Mobile: PWA (klientka otwiera w przeglądarce, działa jak app)

### Migracja z obecnego systemu
- Import historycznych rezerwacji (Excel/Google Calendar)
- Manualny lub auto-parsing (jeśli OK forma)
- Backup pierwotnych danych

### Koszty
- AWS infrastructure: ~$5-10/miesiąc dla tej skali
- SMS (opcjonalne): ~30 zł/100 SMS
- Łącznie: ~50-80 zł/miesiąc

---

## ROADMAPA ASYSTENTA

### v1.0 (start) - MVP
- Dashboard read-only
- Manualne dodawanie rezerwacji przez klientkę
- Alerty email

### v1.5 (3 miesiące)
- Integracja z @rezerwator (auto-dodawanie)
- Booking online dla klientów (real-time availability)
- API integracja z systemem księgowym

### v2.0 (12 miesięcy)
- ML prognozy obłożenia
- Auto-pricing (dynamic pricing dla okresów niskiego obłożenia)
- Aplikacja mobilna native

---

*@koordynator v1.0 - 11.05.2026*
