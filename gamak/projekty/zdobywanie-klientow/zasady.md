# SYSTEM ZDOBYWANIA KLIENTÓW — PADEL RAZE

**Wersja:** 0.1  
**Data:** 16.07.2026  
**Właściciel procesu:** @cso  
**Zasada nadrzędna:** system przygotowuje research i wiadomości; wysyła zawsze człowiek.

---

## CEL SYSTEMU

System pomaga zdobywać klientów dla Padel Raze przez regularne wyszukiwanie, kwalifikowanie i przygotowywanie indywidualnych wiadomości do dobrze dobranych kandydatów.

Pierwszy obszar działania:

- Małopolska i Śląsk;
- pierwsza paczka: maksymalnie 10 dobrze udokumentowanych kandydatów;
- po sprawdzeniu jakości procesu: rozszerzenie na całą Polskę.

System nie wysyła wiadomości, nie kupuje baz i nie podejmuje decyzji sprzedażowych za człowieka.

---

## PODZIAŁ RÓL

### @cso — właściciel procesu

- wybiera segment i cel tygodnia;
- zatwierdza fakty o kandydacie;
- kwalifikuje kandydatów;
- nadaje statusy;
- zleca przygotowanie wiadomości;
- analizuje odpowiedzi;
- raportuje wyniki do @ceo.

### @ghost — głos wiadomości

- pisze każdą wiadomość do człowieka;
- korzysta z `gamak/dane/ghost_styl.md`;
- nie dodaje faktów, których nie ma w researchu;
- nie wysyła wiadomości.

### @cto — warstwa techniczna

- utrzymuje strukturę plików, skille i automatyzacje;
- pilnuje, aby automatyzacja kończyła się na przygotowaniu draftu;
- nie ustala strategii sprzedaży i nie wysyła wiadomości.

### @ceo — cele i raporty

- wyznacza cele strategiczne;
- otrzymuje tygodniowy raport;
- podejmuje decyzje wymagające zmiany kierunku, budżetu lub priorytetu.

### @cmo — wsparcie marketingowe

- przygotowuje treści wspierające segment wskazany przez @cso;
- nie zarządza kandydatami i nie przejmuje procesu sprzedażowego;
- obecnie działa przez rolę `gamak/dane/cmo.md`, ponieważ `gamak/projekty/cmo/` nie istnieje.

### Człowiek

- czyta każdy draft;
- poprawia go, jeśli trzeba;
- samodzielnie wysyła wiadomość ze swojego konta;
- jako jedyny oznacza wiadomość jako wysłaną.

---

## PRZEPŁYW PROCESU

```text
@ceo wyznacza cel
        ↓
@cso wybiera segment i prowadzi proces
        ↓
system przygotowuje research z publicznych źródeł
        ↓
@cso kwalifikuje kandydatów
        ↓
@ghost przygotowuje wiadomości w głosie Daniela
        ↓
człowiek czyta i sam wysyła
        ↓
@cso analizuje wyniki i raportuje do @ceo
        ↓
@cmo przygotowuje treści na podstawie wniosków z rynku
```

---

## OGNIWO 1. KOGO SZUKAM

### Główny segment

Właściciele i operatorzy istniejących albo powstających obiektów sportowych i rekreacyjnych w Polsce:

- kluby tenisowe i squash;
- kluby fitness i hale sportowe;
- centra sportowe i rekreacyjne;
- hotele, resorty, aparthotele i ośrodki wypoczynkowe z infrastrukturą sportową;
- deweloperzy budujący obiekty sportowo-rekreacyjne;
- istniejące obiekty zapowiadające rozbudowę lub modernizację.

### Segment dodatkowy

JST i MOSiR-y, ale tylko wtedy, gdy istnieje publiczny, potwierdzony sygnał planowanej inwestycji sportowej.

### Po czym poznajemy kandydata z zewnątrz

- prowadzi obiekt sportowy lub rekreacyjny;
- buduje albo rozbudowuje obiekt;
- ma potwierdzoną część sportową w nowej inwestycji;
- posiada korty tenisowe, squash, boiska, halę, fitness, wellness albo inną infrastrukturę sportową;
- ogłosił inwestycję, modernizację, budżet, dotację albo postępowanie;
- można wskazać osobę odpowiedzialną za rozwój lub oficjalną drogę kontaktu.

### Kogo nie szukamy

- zawodników, trenerów i konsumentów;
- osób bez potwierdzonego związku z inwestycją;
- podmiotów bez infrastruktury, projektu albo sygnału rozwoju;
- przypadkowych firm z ogólnej bazy;
- kandydatów ze statusem STOP;
- rynków CEE obsługiwanych przez B.R.A.

---

## OGNIWO 2. GDZIE ON JEST

### Źródła dla klientów prywatnych

1. Google Maps i publiczne katalogi — tylko do odkrywania obiektów.
2. Oficjalne strony obiektów — potwierdzenie infrastruktury, właściciela i kontaktu.
3. Oficjalne aktualności i profile obiektów — sygnały rozbudowy, modernizacji i nowych lokalizacji.
4. Publiczne rejestry KRS i CEIDG — potwierdzenie podmiotu i reprezentacji.
5. Mapa Polskiej Federacji Padla — istniejące kluby, rozbudowy i sytuacja rynkowa.
6. Oficjalne komunikaty inwestorów, deweloperów, hoteli i resortów.

### Źródła dla JST i MOSiR-ów

1. BIP, budżety, wieloletnie prognozy finansowe i uchwały.
2. Budżety obywatelskie i konsultacje mieszkańców.
3. Plany postępowań, BZP i e-Zamówienia.
4. Wyniki programów dofinansowania infrastruktury sportowej.
5. Oficjalne komunikaty o budowie lub modernizacji obiektów.

### Hierarchia źródeł

- katalog, mapa albo lokalne media mogą wskazać trop;
- fakt użyty w kwalifikacji lub wiadomości musi zostać potwierdzony w źródle oficjalnym;
- każde źródło zapisujemy z adresem i datą sprawdzenia;
- brak potwierdzenia oznacza brak kwalifikacji do kontaktu.

---

## OGNIWO 3. JAK SPRAWDZAM

### Warunki obowiązkowe

Kandydat przechodzi dalej tylko wtedy, gdy:

1. działa w Polsce;
2. prowadzi, buduje lub rozbudowuje obiekt sportowy, rekreacyjny albo hotelowy;
3. istnieje aktywny podmiot i oficjalna droga kontaktu;
4. możemy wskazać decydenta albo osobę odpowiedzialną za inwestycję;
5. nie ma statusu STOP ani trwającego kontaktu prowadzonego przez inną osobę z GAMAK;
6. każdy fakt ma źródło i datę sprawdzenia.

### Mocne sygnały

- padel, tenis albo sporty rakietowe wymienione w projekcie;
- zapowiedziana rozbudowa lub nowa lokalizacja;
- rozpoczęte projektowanie albo budowa;
- inwestycja lub modernizacja strefy sportowej;
- budżet, dotacja, uchwała albo przetarg dotyczący infrastruktury;
- istniejące korty i potwierdzona informacja o dalszym rozwoju;
- oficjalnie zgłoszone zainteresowanie padlem.

### Sygnały pomocnicze

- istniejące korty tenisowe albo squash;
- kilka lokalizacji;
- rozbudowana baza sportowa;
- aktywna społeczność sportowa;
- oferta hotelowa lub rekreacyjna obejmująca sport, fitness albo wellness.

Sygnał pomocniczy bez mocnego sygnału nie wystarcza do kontaktu.

### Statusy

- **GO-A:** bezpośredni, aktualny sygnał inwestycji w padel albo sporty rakietowe.
- **GO-B:** potwierdzona inwestycja lub rozbudowa obiektu, do której padel pasuje jako propozycja do sprawdzenia.
- **OBSERWUJ:** dobry profil, ale brak aktualnego powodu kontaktu.
- **NO-GO:** brak dopasowania albo brak możliwości potwierdzenia danych.
- **STOP:** kandydat odmówił lub poprosił o zakończenie kontaktu.

Sygnały z ostatnich 12 miesięcy traktujemy jako aktualne. Starszy sygnał może kwalifikować tylko wtedy, gdy istnieje potwierdzenie, że inwestycja nadal trwa.

### Minimalna karta kwalifikacji

- nazwa podmiotu i obiektu;
- typ kandydata i lokalizacja;
- potwierdzony fakt uzasadniający kontakt;
- źródło i data sprawdzenia;
- decydent, jego rola oraz publiczne źródło kontaktu;
- etap inwestycji;
- hipoteza dopasowania Padel Raze, wyraźnie oznaczona jako hipoteza;
- status i uzasadnienie;
- sprawdzenie duplikatu, wcześniejszego kontaktu i statusu STOP.

Najlepszy moment kontaktu: po potwierdzeniu inwestycji, ale przed zamknięciem projektu i budżetu części sportowej.

---

## OGNIWO 4. JAK PISZĘ

### Proces przygotowania

1. @cso wybiera cel kontaktu i zatwierdza fakt.
2. System przekazuje @ghost wyłącznie potwierdzone dane.
3. @ghost przygotowuje wiadomość według `gamak/dane/ghost_styl.md`.
4. System zapisuje draft w `wiadomosci/`, po jednym pliku na kandydata.
5. Człowiek czyta, poprawia i samodzielnie wysyła wiadomość.

### Pierwsza wiadomość

- podstawowy kanał: e-mail;
- temat odnosi się do konkretnej inwestycji lub obiektu;
- maksymalnie 5–6 krótkich zdań;
- pierwsze zdanie zawiera potwierdzony fakt o kandydacie;
- drugie wskazuje, dlaczego padel może pasować do inwestycji;
- wiadomość zawiera jedno pytanie i jeden prosty następny krok;
- bez katalogu, cennika i załączników w pierwszym kontakcie;
- bez niezweryfikowanych obietnic dotyczących wzrostu rynku, dotacji, przychodu albo okresu zwrotu.

### Konstrukcja robocza dla @ghost

```text
Dzień dobry, zauważyłem, że [potwierdzony fakt o inwestycji].
Przy takim zakresie warto sprawdzić, czy część sportową można uzupełnić o korty padel.
Czy ten element jest już rozważany w projekcie?
Jeśli temat jest otwarty, możemy przygotować wstępny wariant realizacji do oceny.
```

To konstrukcja procesu, nie gotowa wiadomość. Ostateczny tekst zawsze przygotowuje @ghost.

### Jeden follow-up

- przygotowywany po 5 dniach roboczych;
- wysyłany wyłącznie przez człowieka;
- wnosi nową wartość, nie pyta jedynie o poprzednią wiadomość;
- może zawierać listę informacji potrzebnych do oceny inwestycji, wariant liczby kortów, zakres realizacji pod klucz albo pytanie o etap projektu;
- link do treści marketingowej trafia do follow-upu tylko wtedy, gdy odpowiada na konkretną potrzebę kandydata;
- po braku odpowiedzi kandydat wraca do obserwacji; nie tworzymy automatycznej sekwencji kolejnych wiadomości.

---

## OGNIWO 5. JAKI RYTM

### Poniedziałek — kierunek

- @cso przegląda wyniki poprzedniego tygodnia;
- wybiera priorytet: obiekty sportowe, nowe inwestycje, hotele albo JST;
- sprawdza statusy STOP i wiadomości wymagające follow-upu.

### Wtorek — research

- system wyszukuje kandydatów w zatwierdzonych źródłach;
- zapisuje fakty, źródła i daty;
- nie przygotowuje wiadomości bez kwalifikacji.

### Środa — kwalifikacja

- @cso nadaje statusy;
- do paczki trafia maksymalnie 10 najlepiej dopasowanych kandydatów.

### Czwartek — wiadomości

- @ghost przygotowuje osobny draft dla każdego zatwierdzonego kandydata;
- człowiek czyta i samodzielnie wysyła wybrane wiadomości;
- tylko człowiek oznacza wiadomość jako wysłaną.

### Piątek — kontrola

- sprawdzamy odpowiedzi i aktualizujemy statusy;
- przygotowujemy follow-upy przypadające na kolejny tydzień;
- @cso sporządza krótki raport dla @ceo;
- wartościowe wnioski z odpowiedzi przekazuje @cmo.

### Cztery mierzone liczby

1. **Nowi kandydaci:** nowe, unikalne podmioty ze statusem GO-A lub GO-B.
2. **Wysłane:** wiadomości rzeczywiście wysłane przez człowieka i oznaczone datą.
3. **Odpowiedzi:** unikalni kandydaci, którzy odpowiedzieli; bez autoresponderów.
4. **Rozmowy:** nowe rozmowy handlowe umówione w danym tygodniu.

### Raport do @ceo

```text
Nowi kandydaci: X
Wysłane przez Daniela: X
Odpowiedzi: X
Umówione rozmowy: X
Najważniejszy wniosek: jedno zdanie
Bloker lub decyzja potrzebna od @ceo: jedno zdanie
```

System nie rozlicza człowieka z liczby wygenerowanych draftów. Liczy się realny kontakt i przejście do rozmowy.

---

## OGNIWO 6. MARKETING WSPIERA

Właścicielem procesu zdobywania klientów pozostaje @cso. @cmo i jego przyszłe systemy są wykonawcami wsparcia.

### Treści dla inwestorów prywatnych

- jak ocenić obiekt pod budowę kortów;
- etapy realizacji inwestycji padel;
- zakres realizacji pod klucz;
- różnice między kortem zewnętrznym i halowym;
- pytania przed wyborem dostawcy.

### Treści dla hoteli i resortów

- jak padel może uzupełnić ofertę sportową obiektu;
- jakie elementy przewidzieć na etapie projektu;
- warianty liczby kortów;
- utrzymanie, serwis i organizacja korzystania z kortów.

### Treści dla JST i MOSiR-ów

- przygotowanie inwestycji do postępowania;
- dokumenty i parametry wymagające sprawdzenia;
- wyłącznie aktualne i potwierdzone programy finansowania;
- case study Chrzanowa dopiero po zakończeniu realizacji i uzyskaniu zgody na publikację.

### Kanały

1. LinkedIn Daniela i GAMAK — inwestorzy oraz osoby zarządzające.
2. Strona i blog Padel Raze — materiały dla osób analizujących inwestycję.
3. Facebook i Instagram — proces budowy i dowody realizacji.
4. Wiadomość bezpośrednia — indywidualny kontakt przygotowany przez @cso i @ghost.

### Pętla @cso → @cmo

W piątek @cso przekazuje @cmo tylko wartościowe wnioski:

- powtarzające się pytania kandydatów;
- najczęstsze obiekcje;
- brakujące materiały lub dowody;
- segment wykazujący największe zainteresowanie.

@cmo wybiera na tej podstawie jeden materiał wspierający na kolejny tydzień. Nie zarządza listą kandydatów, statusami ani wiadomościami sprzedażowymi.

---

## ZASADY BEZPIECZEŃSTWA — NIENEGOCJOWALNE

1. System PRZYGOTOWUJE wiadomości do plików. Wysyła zawsze człowiek, po przeczytaniu, ze swojego konta.

2. Personalizacja tylko z FAKTÓW o kandydacie. Zero zmyślonych szczegółów i udawanej znajomości.

3. Dane kandydatów tylko ze źródeł publicznych. Nie zbieramy danych zza logowania i nie kupujemy baz.

4. Kto odpisał „nie" albo poprosił o koniec kontaktu, dostaje status STOP i nigdy więcej nie proponujemy kontaktu.

5. Jakość ponad ilość. Lepiej 10 dobrze dobranych kandydatów z powodem kontaktu niż 100 przypadkowych adresów.

---

## ZASADY PLIKÓW

- Research zapisujemy w `research/` z datą w nazwie.
- Wiadomości zapisujemy w `wiadomosci/`, po jednym pliku na kandydata.
- `INDEX.md` jest spisem historii systemu.
- `kandydaci.md` powstaje dopiero podczas pierwszego prawdziwego researchu i zawiera wyłącznie realne dane.
- Nie tworzymy fikcyjnych przykładów kandydatów.
- Nie zmieniamy wcześniejszych materiałów sprzedażowych ani systemu Cloud CSO w ramach tego projektu.
