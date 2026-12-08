# JAK ZBUDOWAĆ BAZĘ 5000+ SZKÓŁ DO OUTREACHU

> **Cel:** Mieć aktualną, zsegmentowaną bazę kontaktów do szkół w 7 województwach.
> **Czas:** 2-4 tygodnie pracy (głównie automatyzacja + sprawdzanie).
> **Koszt:** ~500-1000 zł (proxy + tools), reszta = praca dewelopera.

---

## STRATEGIA W 4 KROKACH

### Krok 1: Źródła jawnych danych
### Krok 2: Scrapowanie + parsowanie
### Krok 3: Wzbogacanie (kontakty osobowe)
### Krok 4: Walidacja + utrzymanie

---

## KROK 1: ŹRÓDŁA JAWNYCH DANYCH (PRIMARY)

### 1.1 Rejestr Szkół i Placówek Oświatowych (RSPO)
- **URL:** rspo.men.gov.pl
- **Co zawiera:** Wszystkie szkoły PL (publiczne + niepubliczne)
- **Pola:** REGON, RSPO, nazwa, adres, telefon, email, organ prowadzący, typ, liczba uczniów
- **Format:** Strona webowa + plik CSV (otwarte dane gov.pl)
- **Dostępność:** Pełna, dane publiczne, brak ograniczeń

### 1.2 Mapa Karier (MEN)
- **URL:** mapakarier.org
- **Co zawiera:** Szkoły branżowe + zawodowe + technika
- **Przydatne:** mniej priorytetowe, ale czasem mają zielone szkoły

### 1.3 Kuratoria oświaty (16 wojewódzkich)
- **Co zawiera:** Listy szkół podlegających + dane teleadresowe
- **Format:** Strona webowa per kuratorium
- **Priorytet:** Województwa Śląskie, Małopolskie, Dolnośląskie, Podkarpackie, Opolskie, Świętokrzyskie, Lubuskie

### 1.4 Strony BIP szkół (Biuletyn Informacji Publicznej)
- **URL:** bip.[gmina].pl / [szkola].bip.gov.pl
- **Co zawiera:** Imiona dyrektorów, rady pedagogicznej, telefony bezpośrednie
- **Przydatne:** Personalizacja maili (do imienia dyrektora)

### 1.5 PTSM (Polskie Towarzystwo Schronisk Młodzieżowych)
- **URL:** ptsm.org.pl
- **Co zawiera:** Szkoły zrzeszone w PTSM (już rozumieją koncept)
- **Wartość:** WYSOKA - to nasi natural fit

---

## KROK 2: SCRAPOWANIE + PARSOWANIE

### Tool 1: RSPO Open Data (najprostsza ścieżka)
```bash
# Pobierz CSV z danych otwartych
curl -O https://rspo.men.gov.pl/api/eksport/csv?wojewodztwo=SLASKIE

# Parsuj w Pythonie
python -c "
import pandas as pd
df = pd.read_csv('rspo.csv')
# Filter: szkoły podstawowe + ponadpodstawowe
filtered = df[df['Typ szkoły'].isin(['Szkoła podstawowa', 'Liceum', 'Technikum'])]
filtered.to_csv('szkoly-slaskie.csv')
"
```

### Tool 2: Scrapowanie BIP-ów (dla osobistych imion)
- Stack: Python + BeautifulSoup + requests
- Throttling: 1 request / 2 sekundy (anti-block)
- Wyszukiwanie: "dyrektor szkoły [nazwa]"
- Parsowanie: regex na "Imię Nazwisko" + "Dyrektor"

### Tool 3: Apify Actor (jeśli budżet)
- ~$50/miesiąc plan
- Gotowe scrapery dla popularnych źródeł
- Eksport CSV/JSON

---

## KROK 3: WZBOGACANIE (kontakty osobowe)

### Co chcemy mieć per szkoła
1. **Email sekretariat (główny)** - z RSPO
2. **Email opiekuna samorządu uczniowskiego** (jeśli dostępny) - ze strony szkoły
3. **Email dyrektora** - z BIP
4. **Imię dyrektora** - z BIP
5. **Telefon główny** - z RSPO
6. **Liczba uczniów** - z RSPO (do segmentacji)
7. **Adres pocztowy** - z RSPO

### Wzbogacanie za pomocą AI
- Bedrock Claude Haiku przetwarza tekst ze strony szkoły
- Wyciąga: imię dyrektora, opiekuna, godziny pracy, kontakt do wycieczek
- Koszt: ~$0.01/szkoła = ~$50 dla 5000 szkół

---

## KROK 4: WALIDACJA + UTRZYMANIE

### Walidacja emaili (PRZED wysłaniem!)
- **Tool:** ZeroBounce / NeverBounce / Hunter.io
- **Koszt:** ~$0.005/email = ~$25 dla 5000 emaili
- **Cel:** Usunąć bounce'y PRZED kampanią (reputacja domeny!)

### Bounce rate target
- <5% bounce rate = dobra dostarczalność
- 5-10% = ostrzeżenie
- >10% = pause + cleanup

### Aktualizacja co kwartał
- Re-scraping RSPO (nowe szkoły, zlikwidowane)
- Re-walidacja emaili (zmiany adresów)
- Update segmentacji
- Czas: 1-2 dni co kwartał

---

## SEGMENTACJA BAZY (do kampanii)

### Wymiary
1. **Województwo** (7 priorytetowych)
2. **Typ szkoły** (podstawowa I-III, IV-VIII, liceum, technikum)
3. **Wielkość** (do 100, 100-300, 300-500, 500+)
4. **Charakter** (publiczna, prywatna, kościelna)
5. **Odległość od Rajczy** (km)
6. **Historia kontaktu** (nowy, kontaktowany, klient, blacklist)

### Buckets do kampanii
- **Hot:** Klienci historyczni (mail re-engagement)
- **Warm:** Otwierali poprzednie maile (offer-driven)
- **Cold:** Pierwszy kontakt (intro + value)
- **Blocked:** Unsubscribed (NIGDY nie kontaktować)

---

## COMPLIANCE I RYZYKA

### RODO
- Adresy szkolne = **dane jawne** (publiczne instytucje publiczne)
- Wysyłka oferty biznesowej do instytucji = **OK legalnie** (uzasadniony interes)
- Każdy mail MUSI mieć:
  - Klauzulę informacyjną o przetwarzaniu danych
  - Link do polityki prywatności
  - Możliwość unsubscribe (jedno kliknięcie)

### UODO recommendations
- Nie wysyłać do adresów typu jan.kowalski@szkola.pl (to osobiste, nie instytucjonalne)
- Tylko sekretariat@, biuro@, kontakt@ etc.

### Anti-spam
- Pause wysyłki gdy bounce rate >5%
- Re-warming domeny jeśli postawiona nowa
- Authenticate SPF/DKIM/DMARC

---

## NARZĘDZIA - REKOMENDOWANY STACK

### Free/Open Source
- Python (parsing)
- pandas (data manipulation)
- BeautifulSoup (scraping)
- requests (HTTP)

### Paid (~$100/miesiąc)
- ZeroBounce (email validation): $25/m dla 5k weryfikacji
- Brevo (mailing platform): $50/m dla 10k maili
- AWS Bedrock (AI enrichment): $25/m

### Total cost startup
- Setup: 0 zł (open source)
- Pierwsze 5000 szkół: ~$50 (walidacja + AI enrichment)
- Miesięcznie: ~$100 (mailing + utrzymanie)

---

## TIMELINE BUDOWY (4 tygodnie)

### Tydzień 1
- Setup środowiska Python
- Download RSPO CSV (wszystkie województwa)
- Filter do 7 priorytetowych województw

### Tydzień 2
- Scraping BIP-ów (imię dyrektora)
- Walidacja emaili (ZeroBounce)
- Czyszczenie duplikatów

### Tydzień 3
- AI enrichment (Bedrock Haiku)
- Segmentacja (województwo, typ, wielkość)
- Import do CRM

### Tydzień 4
- Pilotażowa kampania (500 szkół z bucketa Cold)
- Analiza wyników (open/click/bounce)
- Optymalizacja przed pełnym rolloutem

---

## DELIVERABLE

Po 4 tygodniach klientka dostaje:
- **Baza:** 5000+ szkół w CSV + dostęp do panelu
- **Segmentacja:** 4-wymiarowa (województwo × typ × wielkość × status)
- **Wzbogacenie:** średnio 6 pól per szkoła
- **Walidacja:** 95%+ emaili działa
- **Update plan:** kwartalna aktualizacja

---

*Howto v1.0 - 11.05.2026*
