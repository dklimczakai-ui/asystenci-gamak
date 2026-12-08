# GAMAK CRM v0.3

## 05.10.2026 — lokalny pilotaż z pocztą biura

**Główny widok: [index.html](index.html) → Projekty i realizacje.** Po ponownym
uruchomieniu komputera otwórz `START_CENTRUM.cmd`: uruchomi serwer i otworzy główny
szablon z dysku. Sam serwer: `python -B -X utf8 crm/centrum_server.py` z katalogu
GAMAK. Działa tylko na tym komputerze, na porcie 8011.

**Jedyny rozwijany ekran aplikacji: `crm/index.html`.** Pliki `centrum.html`,
`centrum.js`, `centrum.css`, `centrum-embedded.css` i `centre-shell.js` są jego
działającym modułem projektów, poczty i zadań. Nie są alternatywnymi makietami.
Serwery, importery, testy oraz `data/` pozostają częścią tej samej aplikacji.
05.10.2026 usunięto z katalogu CRM stare makiety i kopie sprzed przebudowy;
ich pojedyncze archiwum ZIP jest w `gamak/backup/`.

### Integracja z istniejącym szablonem

Kontakty, firmy, raporty i przetargi korzystają z tego samego serwera na porcie
8011. Przy starcie `index.html` importuje lokalną bazę 1783 kontaktów oraz tworzy
firmy z niepustych nazw przy kontaktach (600 nazw w obecnym źródle). Zachowuje
istniejące wartości, notatki, identyfikatory i powiązania; ponowny import nie
tworzy duplikatów. Nazwy pochodzą z istniejącej bazy korespondencji, nie z KRS.
Kontakty są połączone z kartami firm. Źródłem jest `dane/crm/kontakty-enriched.csv`
z 26.04.2026; ten import nie oznacza nowej synchronizacji całej książki Gmaila.

Przetargi wczytują bazę lokalną i najnowszy raport radaru. Przycisk **Pobierz
najnowsze** odczytuje publiczne BZP dla ostatnich siedmiu dni i importuje wynik.
Statusy oraz powiązania sprzedażowe pozostają zachowane. AWS i drugi serwer na
8010 nie są wymagane. Raport z 05.10.2026 został pobrany przez nowe API.
Raporty pokazują kontakty, firmy, projekty, propozycje i zadania według osób.
Wykresy sprzedażowe wymagają wpisanych szans i wartości w Pipeline; aplikacja
nie symuluje historii wartości.

Most między plikiem a serwerem przekazuje wyłącznie dozwolone zasoby CSV/JSON
i operacje radaru. Token CSRF pozostaje wewnątrz modułu serwera. GET i HEAD
mają zamkniętą listę udostępnianych plików; katalogi poczty i sekrety są niedostępne.
Test przeglądarkowy obejmuje import z `file://`, powtórny import, zachowanie
ręcznej poprawki, firmy, raporty, granice mostu i dotychczasowe zadania.

Centrum realizacji znajduje się w nawigacji `index.html`: Projekty i realizacje,
Moje zadania, Zadania, Zrobione dzisiaj i Do weryfikacji. Historia zmian jest
dostępna nad widokiem projektów. Moduł używa kolorów i tokenów `style.css` oraz
wspólnego przełącznika jasny/ciemny. Formularze otwierają się na całym obszarze
okna, również na telefonie. Baza dotychczasowych kontaktów i modułów CRM pozostaje
w IndexedDB tego samego pliku `file://`; nie ma migracji do innego originu.

Technicznie `centre-shell.js` łączy istniejący komponent Alpine z osadzonym
widokiem `/centrum.html?embedded=1`. Osadzenie zachowuje obsługę `file://` i dostęp
do serwera bez otwierania CORS dla wiadomości, zadań lub tokenu CSRF. Komunikacja
okien sprawdza źródło i origin; przekazuje nawigację, motyw i autora. Dane maili
są odczytywane wewnątrz modułu z jego własnego originu. CSP dopuszcza osadzenie
przez pliki lokalne, własny serwer i lokalny CRM na porcie 8010.

Jeżeli serwer nie działa, sekcja projektów pokazuje instrukcję uruchomienia
i przycisk „Połącz ponownie”. Pozostałe moduły głównego CRM są nadal dostępne.
Adres `http://127.0.0.1:8011/` również pokazuje główny szablon `index.html`.
Codzienną pracę kontynuujemy przez dotychczasowy plik `file://` lub skrót
`START_CENTRUM.cmd`, aby korzystać z tej samej bazy kontaktów w przeglądarce.

Import z `biuro.gamak@gmail.com` obejmuje 412 unikalnych wątków i 887 wiadomości
dla 11 wskazanych tematów. Wyszukiwanie od 01.01.2026, z pełną historią znalezionych
wątków; uzupełnione 05.10.2026 o 10:58 czasu polskiego. Jest 26 propozycji zadań
oraz 6 pobranych PDF-ów. Podsumowania mają wskazane źródłowe wiadomości.
Pocztę aktualizuje przycisk „Pobierz nowe maile” w każdym projekcie. Lista nie potwierdza, że
odnaleziono wszystkie otwarte sprawy firmy; obejmuje tematy wymienione przez Daniela.

Projekty: Kościan, Żuromin, Kamienna Góra, Łeba, Malbork, Zvolen (Słowacja),
Muran, Veľké Zálužie / Nitra, Łagów, serwis Oświęcim i serwis Sanok.
Malbork wymaga doprecyzowania bieżącego zakresu; część trafień poczty jest referencją
do dawnej realizacji. Pozostałe statusy również zaczynają jako „Do weryfikacji”.

Przegląd: otwórz projekt → przeczytaj podsumowanie i źródła → „Popraw projekt”.
W zakładce Zadania przyjmij/popraw/odrzuć propozycję, przypisz osobę i termin.
Można tworzyć zadania z maila, dodawać komentarze i przeglądać historię zmian.
Selektor Daniela/Basi/Wiesława/Pawła opisuje autora lokalnego wpisu; konta zespołowe
i dostęp z innych komputerów wymagają kolejnego wdrożenia.

### Aktualizacja poczty i wykonane zadania

- **Podsumowanie działań** — pierwsza sekcja po otwarciu projektu. Krótki opis
  bieżącej sytuacji, najnowsza uwaga i sekcje „Już zrobione”, „Teraz w toku”,
  „Na co czekamy” oraz „Następny krok” są wyliczane z aktualnych zapisów zadań.
  Przy działaniach widać osoby, terminy i uwagi; nazwa otwiera zadanie.
  Podsumowanie zmienia się po zapisie statusu lub komentarza. Szczegółową listę
  i historię można rozwinąć poniżej, a panel poczty znajduje się na końcu widoku.
  Opis zachowuje treść uwag i nie interpretuje niepotwierdzonych informacji jako
  wykonanych prac — wykonanie wynika z zapisanego statusu „Zrobione”.

- **Aktualny stan projektu** — podsumowanie zaczyna się od bieżących zadań:
  zrobionych, otwartych i propozycji, wraz z najbliższymi otwartymi krokami.
  Zapis statusu, opisu lub komentarza jest od razu widoczny w projekcie oraz
  na liście zadań. Projekt pokazuje ostatnie uwagi, autora i datę wykonania.
  Karta projektu wybiera następny krok z aktualnych otwartych zadań; poprzedni
  plan i podsumowanie importu pozostają dostępne poniżej. Licznik nie zalicza
  propozycji i odrzuconych zadań do przyjętych prac. Status całego projektu
  nadal ustala użytkownik. Spóźniona odpowiedź odświeżania nie cofa nowszych danych.

- **Drukuj listę** — przycisk w „Zadaniach zespołu” i „Moich zadaniach”.
  Otwiera podgląd z filtrami: osoba / cały zespół / nieprzypisane, status i projekt.
  Domyślnie uwzględnia wszystkie statusy i projekty; osoba wynika z otwartej listy.
  Można dołączyć opisy. „Otwórz wydruk / PDF” przygotowuje osobne okno z listą A4,
  datą, filtrami, liczbą zadań, odpowiedzialnymi, terminami i statusem. Przycisk
  w tym oknie otwiera drukowanie lub zapis PDF. Obejmuje zadania projektowe,
  lokalne i podzadania. Zadanie wspólne drukuje raz, ze wszystkimi osobami.
  Filtry wydruku nie zmieniają filtrów listy ani danych zadań.

- **Kilka osób przy zadaniu** — przy polu odpowiedzialnego kliknij „+ Dodaj osobę”
  i zaznacz współpracowników. Wszystkie przypisane osoby widać na liście; zadanie
  jest dostępne w „Moich zadaniach” każdej z nich i w filtrach zespołu. Pozostaje
  jednym zadaniem ze wspólnym statusem. Podzadania również obsługują kilka osób.
  Raport według osób uwzględnia zadanie przy każdej przypisanej osobie, a licznik
  wszystkich zadań liczy je raz. Przy wykonaniu zapisuje się skład odpowiedzialnych
  z tej chwili oraz osoba oznaczająca wykonanie. Starsze pojedyncze przypisania
  pozostają zgodne; migracja bazy nie jest wymagana.

- **Rozbij zadanie** — opcja w formularzu nowego i istniejącego zadania.
  Dodaje wiersze podzadań z nazwą, osobą, terminem i statusem. Przycisk zapisu
  zapisuje zadanie główne i nowe kroki razem; anulowanie nie tworzy zadań.
  Podzadania dziedziczą projekt i źródłowe maile, a w starszym CRM powiązanie
  z kontaktem i szansą sprzedaży. Widać je w zadaniach zespołu, własnych i projektu.
  Zadanie główne pokazuje liczbę wykonanych kroków; jego status zmieniasz osobno.
  Działa także dla podzadania, gdy wymaga dalszego podziału. Zapis serwera
  jest atomowy i objęty dotychczasową historią, kopią oraz kontrolą konfliktów.

- **Propozycje zadań** — kliknięcie kafelka na przeglądzie otwiera zadania zespołu
  ze statusem „Propozycja”. Przycisk przy projekcie ogranicza tę listę do projektu.
  Kafelki liczby projektów i statusów do potwierdzenia również otwierają właściwe listy.
- **Zadania zespołu** — pokazuje odpowiedzialnego, aktualny status i termin.
  Filtry: osoba (także nieprzypisane), status, projekt oraz wyszukiwanie po zadaniu
  i projekcie. „Moje zadania” pokazuje przypisania wybranej osoby, domyślnie otwarte;
  filtr pozwala wyświetlić też zrobione. Zmiana osoby w filtrze zespołu nie zmienia
  autora wpisów. Kliknięcie nazwy zadania otwiera edycję, a zapis od razu aktualizuje listę.
- **Zadania w głównym menu** — otwiera tę samą wspólną listę ze wszystkimi filtrami
  wyczyszczonymi. Obejmuje zadania projektowe z serwera oraz wcześniejsze zadania
  kontaktów i sprzedaży z IndexedDB. Zapis odbywa się w dotychczasowym miejscu,
  z zachowaniem powiązań; lista nie tworzy kopii danych. Edycja starszego zadania
  otwiera jego formularz CRM z osobą, terminem i statusem. „Moje zadania” oraz
  „Zrobione dzisiaj” również uwzględniają oba źródła. Datę zakończenia starszych
  zadań zapisujemy od tej zmiany, bez przypisywania nieznanych dat do dawnych wpisów.
- **Pobierz nowe maile** — odczytuje ponownie znane wątki danego projektu i szuka
  nowych, również według dodatkowej pisowni nazw. Pokazuje datę sprawdzenia, wynik
  i odnośniki do nowych wiadomości. Kolejne pobranie nie duplikuje wiadomości.
  Treść maila nie zamyka samodzielnie zadania ani nie nadpisuje podsumowania.
- **Odśwież widok** — wczytuje aktualne zadania i korekty z lokalnego serwera.
  Widok odświeża się też co 30 sekund i po powrocie do okna. Otwarte formularze
  pozostają zachowane; konflikt zapisu wymaga ponownego sprawdzenia zmiany.
- **Zrobione dzisiaj** — lista całego zespołu w menu i na przeglądzie firmy.
  Pokazuje zadanie, projekt, odpowiedzialnego w chwili zakończenia oraz kto i kiedy
  zaznaczył „Zrobione”. Dzień liczony według Europe/Warsaw. Edycja komentarza nie
  przestawia daty wykonania; ponowne otwarcie zadania usuwa je z listy wykonanych,
  a wcześniejsze zmiany pozostają w historii. Selektor autora nadal nie jest logowaniem.

Pobieranie działa w tle. Błąd pozostawia poprzedni import; dopiero kompletna nowa
migawka jest publikowana. Pobieranie nie blokuje edycji zadań. Jednocześnie może
trwać jedno pobranie. Import obejmuje wyłącznie wiadomości obecne w skrzynce biura;
odpowiedź z prywatnej skrzynki bez kopii do biura nie będzie w nim widoczna.
Nowe załączniki mają metadane i link do Gmaila; pliki PDF już pobrane nadal są lokalnie.

Dane i kopie poczty są w ignorowanym przez Git `crm/data/`. Korekty zapisują się
atomowo w `corrections.json`; przed kolejnymi zmianami powstają kopie
`backups/corrections-rN.json`. Odtworzenie: zatrzymaj serwer, zachowaj bieżący plik,
skopiuj wybraną kopię do `corrections.json` i uruchom serwer. Te kopie są na tym
samym dysku; wspólny backup poza komputerem pozostaje etapem wdrożenia zespołowego.
Ponowne zbudowanie `pilot.json` nie nadpisuje korekt. Konflikt zapisu między kartami
wymaga ponowienia po odświeżeniu danych. Oddzielne zobowiązania mogą korzystać z tego
samego maila; nie ma jeszcze automatycznego rozpoznawania nowych zobowiązań.

Importer `sync_biuro.py` korzysta z istniejącego połączenia Gmail biura i wykonuje
wyłącznie odczyt. `extend_biuro.py` uzupełnia pisownię nazw i wybrane PDF-y.
`build_pilot.py` buduje widok z lokalnego importu i zweryfikowanej `data/curation.json`.
Po nowym imporcie trzeba przejrzeć podsumowania przed przebudowaniem widoku.
Żadna operacja w tym pilotażu nie wysyła wiadomości ani nie zmienia Gmaila.

Testy: `python -B -X utf8 crm/test_centrum.py` — trwałość zapisu, historia,
kopie, konflikt wersji, zakończenia zadań, walidacja i granice API.
`python -B -X utf8 crm/test_refresh_mail.py` — nowe odpowiedzi, nowe wątki,
brak duplikatów, zachowanie korekt i nieudane pobranie. Test przeglądarki jest w
`tmp/crm_centre_20261005/check_pilot.cjs` i pracuje na izolowanej kopii danych.
Opcja `--template` sprawdza też główny `index.html` przez `file://`, nawigację,
oba motywy, zachowanie IndexedDB, formularz na telefonie oraz zapis wewnątrz CRM.

## 05.10.2026 — projekt centrum pracy dla czterech osób

**Docelowy projekt wersji zespołowej; zakres działającego pilotażu opisano powyżej.**
Pierwotna makieta została zastąpiona działającym modułem w `index.html` i usunięta
podczas porządkowania 05.10.2026. Aktualny zakres działania opisano powyżej.

### Zespół i obieg spraw

Ustalenie Daniela: cztery osoby, Gmail, biuro obsługiwane przez Basię jako główny
punkt komunikacji i rozdzielania spraw. Projektujemy profile: Daniel, Basia,
Wiesław i Paweł. Baza kontaktów potwierdza `wklimczak.sportmanager@gmail.com`
jako Wiesława oraz `galiszpawel@gmail.com` jako Pawła; „wklimczak sportmanager”
to jedna skrzynka. Basia obsługuje biuro, a zgodnie z doprecyzowaniem Daniela
cała czwórka ma jednakowe uprawnienia do organizowania pracy w CRM.

**Wspólne uprawnienia operacyjne:** każdy może tworzyć i edytować projekty,
obsługiwać kolejkę „Do przypisania”, tworzyć zadania, przypisywać je sobie lub
innym, zmieniać terminy i statusy oraz dodawać komentarze i dokumenty.
Wspólna kolejka pokazuje, kto i kiedy przypisał sprawę. Zapis przypisania jest
atomowy: równoczesna obsługa tej samej wiadomości przez dwie osoby nie tworzy
dwóch zadań; druga osoba otrzymuje odnośnik do już utworzonego zadania.
Każdy pracuje na swoim koncie, a historia zmian wskazuje autora działania.
To ustalenie uprawnień w CRM; dostęp do skrzynek Gmail pozostaje zgodny
z osobno skonfigurowanymi połączeniami i udostępnioną korespondencją.

Obieg: wiadomość w biuro → kolejka „Do przypisania” → wybór projektu → jedna
osoba odpowiedzialna + termin → realizacja i komentarze → zakończenie zadania.
Każdy członek zespołu może obsłużyć kolejkę lub utworzyć zadanie bezpośrednio.
Nowe odpowiedzi w tym samym wątku trafiają do istniejącej sprawy. Nowe zobowiązanie
może dostać osobne zadanie; ponowny import tej samej wiadomości nie tworzy duplikatu.

### Układ aplikacji

1. **Moje zadania** — start dla pracownika: zaległe, dziś, najbliższe, czekające;
   przy zadaniu projekt, termin i możliwość otwarcia ustaleń.
2. **Projekty** — aktywne realizacje; prowadzący, etap, termin umowny, blokada,
   następny krok. W środku: Zadania / Pliki / Korespondencja / Ustalenia.
3. **Przegląd firmy** — bieżące projekty, opóźnienia, blokady i decyzje do podjęcia.
   Sygnalizacja ryzyka na podstawie terminów i blokad; procent ukończonych zadań
   jest informacyjny, nie zastępuje rzeczywistego postępu realizacji.
4. **Do przypisania** — wspólna kolejka całego zespołu: nowe sprawy z biura,
   propozycja projektu, osoba i termin. Widoczna informacja, kto już obsłużył mail.
5. Dotychczasowe kontakty, sprzedaż i radar przetargów jako dalsze moduły.

Wygrana sprzedaż/przetarg otrzymuje akcję **„Rozpocznij realizację”**. Projekt
zachowuje powiązanie z klientem, ofertą i przetargiem, ale ma własne etapy:
Umowa → Dokumentacja → Zakupy → Realizacja → Odbiór → Rozliczenie → Gwarancja.
Szablony osobno dla kortów, lodowisk, nawierzchni i dostaw sprzętu. Przykładowe
zadania: sprawdź termin umowny, przygotuj wnioski materiałowe, zamów dostawę,
potwierdź transport, uzgodnij montaż, zbierz protokoły, wystaw fakturę.
Każdy projekt ma prowadzącego; każde zadanie jednego odpowiedzialnego oraz
opcjonalnych obserwatorów. Statusy: Do zrobienia / W toku / Czeka / Zrobione.
„Czeka” wymaga opisu blokady i terminu ponownego sprawdzenia.

### Maile i pliki

- Start od biuro.gamak i wybranych bieżących projektów. Pierwsza wersja może
  korzystać z ręcznego przekazania maila lub powiązania wątku; pełna synchronizacja
  Gmail jest osobnym etapem. Podłączenie pozostałych skrzynek po pilotażu.
- Powiązana wiadomość zachowuje nadawcę, datę, temat, identyfikator wątku oraz
  załączniki. Kolejna wiadomość nie nadpisuje poprzedniej. Link do Gmaila jest
  pomocniczy: członek zespołu bez dostępu do skrzynki nie odczyta go automatycznie.
- Dostęp do kopii maila i załączników zgodny z dostępem do projektu. Prywatne
  skrzynki nie są automatycznie publikowane całemu zespołowi. Wysyłkę odpowiedzi
  uruchamia człowiek; samo przydzielenie zadania niczego nie wysyła.
- Jeden wspólny folder na projekt, np. Umowa / Dokumentacja / Dostawcy /
  Realizacja / Odbiory / Rozliczenie. CRM wskazuje dokument i aktualną wersję.
  Korzystamy z istniejącej usługi plików, zamiast budować własny edytor dokumentów.
- Zwykłe konta Gmail mogą współdzielić foldery Drive. Dyski współdzielone Google
  Workspace zapewniają własność zespołową; ich dostępność zależy od planu.
  Nie zakładamy, że firma ma już Workspace. Nie przenosimy poczty w pierwszym etapie.

### Co technicznie blokuje udostępnienie obecnego CRM zespołowi

Kod `app.js` przechowuje CRM w IndexedDB danej przeglądarki (`gamak-crm`, v4).
Zadania nie mają pola użytkownika odpowiedzialnego. `local_server.py` obsługuje
lokalny radar i serwuje katalog projektu; nie stanowi serwera współdzielonego CRM
z logowaniem. Samo opublikowanie HTML nie zapewni wspólnej pracy.

Własna wersja zespołowa wymaga: hostowanej aplikacji, wspólnej bazy, czterech
kont, kontroli dostępu do projektów po stronie serwera, historii zmian, obsługi
jednoczesnych edycji, kopii zapasowych i sprawdzonego odtworzenia. Dane obejmują
użytkowników, projekty, członkostwa, zadania, komentarze, wątki/wiadomości,
odnośniki do dokumentów i historię zmian. Kalendarz oraz powiadomienia bazują na
zadaniach, aby nie tworzyć drugiej listy terminów. Stary plan AWS/Bedrock z sekcji
poniżej jest historyczny; dostawca nowego wdrożenia nie został wybrany.

### Kolejność wdrożenia i kryterium gotowości

1. Wybrać 2 aktywne realizacje pilotażowe i potwierdzić listę otwartych zadań.
2. Uruchomić cztery konta, projekty, odpowiedzialność, terminy, komentarze i foldery.
3. Przejść wspólnie jeden rzeczywisty obieg: mail → przypisanie → wykonanie → odbiór.
4. Po pilotażu dodać integrację biura, szablony realizacji i kolejne projekty.
5. Automatyczne propozycje z AI i rozszerzone raporty dopiero po ustabilizowaniu danych.

Gotowość zespołowa: dwie różne osoby na dwóch urządzeniach widzą tę samą zmianę;
nieuprawnione konto nie odczyta projektu; wiadomość nie duplikuje zadania;
załącznik otwiera się właściwej osobie; zmiana terminu zostaje w historii;
kopię danych można odtworzyć. Import obecnego CRM wymaga eksportu z używanej
przeglądarki, nie tylko skopiowania plików aplikacji.

**Wariant szybkiego startu:** gotowe Nozbe do projektów/zadań + foldery Drive,
a obecny CRM nadal do sprzedaży i radaru. Przekazywanie maili do Nozbe jest
funkcją udokumentowaną; nie oznacza pełnej synchronizacji Gmaila. Pozwala
przetestować proces przed budową własnego systemu. Wybór i zakup usługi,
zaproszenia pracowników, hosting i import firmowych maili nie zostały wykonane.

Źródła funkcji: [Nozbe](https://nozbe.com/guide/),
[zadania z maili](https://nozbe.help/taskcommunication/email-tasks/),
[dyski współdzielone Google](https://support.google.com/a/users/answer/7212025?hl=pl).

---

## Co dodane 27.05.2026 — v0.3 redesign (Linear / Vercel DNA)

- Pełen redesign UI: dark mode default, cyan→violet gradient (brand GAMAK + akcent CRM), Inter + JetBrains Mono.
- **Sidebar 248px** lewy, zawsze ciemny: brand z gradient logo, 3 grupy z labelkami (PRACA / CRM / SYGNAŁY) + ikony SVG przy każdym tabie, search globalny, user profile DK na dole.
- **Sticky topbar** w main area: breadcrumb `GAMAK CRM › View`, bell z licznikiem sygnałów, szybkie nowe zadanie, theme toggle, skróty, avatar DK.
- **Bento 12-col layout** dla widoków Dashboard + Dzisiaj: stat cards z gradient big numbers, trend pills, progress bars.
- **Pipeline value chart** (Chart.js area, gradient cyan→violet) + **Win rate** progress bars (Wygrane / Przegrane / W toku).
- **Pipeline kanban inline** na Dashboard: 5 kolumn aktywnego pipeline z 4 dealami per stage + link "więcej".
- **Wartość per etap** bar chart (kolory gradient cyan→violet across stages).
- **Top kontakty do ruszenia** jako 3-col grid tiles z avatarami, scorem i reason chips.
- Default `darkMode: true` dla fresh start.
- Stare kopie sprzed przebudowy i podgląd z przykładowymi danymi usunięto z CRM
  05.10.2026. Zachowano jedno archiwum ZIP w `gamak/backup/`.

## Jak sprawdzać najnowsze przetargi

Do samego oglądania przetargów wystarczy zwykły serwer `python -m http.server`.
Do przycisku **Przetargi -> Pobierz najnowsze** uruchom CRM przez lokalny serwer:

```bash
cd C:\Users\klimc\Desktop\Asystenci\gamak
python .\crm\local_server.py 8010
# Otwórz: http://localhost:8010/crm/
```

Przycisk wywołuje lokalny endpoint `POST /api/tenders/refresh?days=7&min_score=55`, odpala skrypt BZP, dopisuje nowe ogłoszenia do `projekty/autofirma/przetargi/data/notices_2026.jsonl` i odświeża zakładkę **Przetargi** w CRM.

W zakładce **Przetargi** domyślny widok pokazuje najnowsze publikacje jako pierwsze.
Można filtrować po tekście, segmencie, nawierzchni, statusie CRM, dacie publikacji,
terminie ofert i minimalnym score. Kliknięcie nagłówków `Score`, `Publikacja`,
`Termin ofert` lub `Zamawiający` zmienia sortowanie.

## Co dodane 22.05.2026

- Zakładka **Przetargi**: import lokalnej bazy BZP z `projekty/autofirma/przetargi/data/notices_2026.jsonl`.
- IndexedDB v4: nowy store `tenders` z indeksami `objectId`, `score`, `publicationDate`, `submittingOffersDate`, `crmStatus`.
- Filtry przetargów: tekst, segment, nawierzchnia, status CRM, minimalny score.
- KPI przetargów: wszystkie, pilne 80+, aktywne, odrzucone materiałowo.
- Akcje per przetarg: PDF, Sprawdź, Odrzuć, Deal.
- Akcja **Deal** tworzy deal w odpowiednim pipeline i podpina PDF ogłoszenia jako dokument.
- Skrót klawiszowy: `g b` otwiera zakładkę Przetargi.

Lokalny CRM dla GAMAK. Single-page web app, IndexedDB, zero deploy, zero kosztów.

## Co dodane 21.05.2026

- Widok **Dzisiaj**: zaległe zadania, zadania na dziś, zadania na 7 dni, deale bez next action i terminy dealów do 14 dni.
- Zakładka **Sygnały**: lokalna kolejka decyzji pod AUTOFIRMA / MAIL / Cloud CSO / Notification Hub, z akcjami: utwórz zadanie, utwórz deal, dodaj aktywność, odrzuć.
- Lista **Top kontakty do ruszenia**: prosty scoring kontaktów na bazie kategorii, statusu, maili, otwartych dealów, świeżości i braku następnego zadania.
- Panel **Następne akcje** na dashboardzie: pokazuje najbliższe otwarte zadania z kontaktem, dealem, firmą i terminem.
- Karty w Pipeline pokazują następne zadanie dla deala albo przycisk **+ Dodaj następny krok**.
- Pipeline ma filtr **Bez next action**, który pokazuje tylko otwarte deale bez następnego kroku.
- Szybkie akcje w kontakcie/dealu: **Telefon**, **Email**, **Spotkanie**, **Oferta** tworzą aktywność i następne zadanie.
- W modalach kontaktu i deala można od razu dodać powiązane zadanie, bez przechodzenia do zakładki Zadania.
- Modal zadania pokazuje powiązany deal, jeśli zadanie zostało utworzone z deala.

## Co nowego w V0.2 (vs V0.1)

✅ **Activity timeline per kontakt/deal** — log call/email/meeting/visit/note/tender z timeline
✅ **Linked records** — tabs w modal: Info | Activities | Deals | Tasks (per kontakt) i Info | Activities | Tasks | Documents (per deal)
✅ **Multi-pipeline** — 5 pipelines GAMAK: 🏒 Lodowiska, 🎾 Padel Raze, 🏟 Nawierzchnie, 🚜 Rolby Engo, 📦 Inne. Każdy ma własne stages.
✅ **Saved views** — sidebar w Kontaktach: zapisz current filter jako named view, kliknij żeby zastosować
✅ **Bulk actions** — checkbox na każdym kontakcie, masowe Tag/Category/Status/Delete
✅ **Inline editing** — klik w komórkę Category/Status w tabeli → dropdown bez modala
✅ **Custom fields** — Settings → Custom fields → dodaj pole (text/number/date/select), pojawia się w modal kontakt/deal
✅ **Reports tab** — 4 charts (Chart.js): pipeline value bar, win rate doughnut, kontakty per kategoria horizontal bar, deals over time line
✅ **Documents/attachments** — w Deal modal tab Dokumenty: dodaj URL/ścieżkę pliku (oferty PDF, PFU, ...)
✅ **Keyboard shortcuts** — Ctrl+K search, N nowy, ? help, Esc close, vim-style g+litera (g d/c/p/t/r/f/s)
✅ **Dark mode** — przycisk 🌙/☀️ w topbarze, persist w settings

## Co działa (V0.1 + V0.2)

- ✅ Dashboard — KPIs, urgent tasks, pipeline (per active pipeline), recent contacts
- ✅ Kontakty — 1348 importowanych, search/filter/sort/pagination/saved views/bulk/inline edit
- ✅ Pipeline — multi-pipeline kanban z drag-and-drop, wartość per stage
- ✅ Tasks — dueDate, priority, deadline reminders
- ✅ Companies — manual CRUD
- ✅ Activities — timeline per kontakt/deal (6 typów: 📝📞✉️🤝🚗📋)
- ✅ Reports — 4 charts
- ✅ Documents per deal — link do plików
- ✅ Tagi + Notes
- ✅ Import/Export — CSV per encja + JSON full backup
- ✅ Custom fields
- ✅ Saved views, Bulk actions, Inline edit
- ✅ Keyboard shortcuts, Dark mode
- ✅ Global search w topbar

## Czego NIE ma (V0.3 / V0.4 roadmap)

❌ Email sync z Gmail biuro.gamak (auto-import każdego maila do activity log)
❌ AI assistance (Bedrock Haiku 4.5 — draft emaila, summarize notes, lead scoring)
❌ Multi-user / współdzielenie (Cognito + DynamoDB sync)
❌ PWA install (manifest + service worker)
❌ Mobile native
❌ Recurring tasks
❌ Reports per pipeline / per produkt / per region (konfigurowalne)
❌ Calendar integration (Google Calendar)
❌ Email tracking (open/click rates)
❌ Forecast / quotas
❌ Marketing automation
❌ BZP/UZP integration (auto-fetch przetargi)

## Jak uruchomić

### Opcja A — przez `python -m http.server` (zalecane, auto-import działa)

```bash
cd ~/Desktop/Asystenci/gamak
python -m http.server 8000
# Otwórz: http://localhost:8000/crm/
```

CRM auto-zaimportuje 1348 kontaktów z `gamak/dane/crm/kontakty.csv` przy pierwszym uruchomieniu.

### Opcja B — bez serwera (file://)

Otwórz `gamak/crm/index.html` bezpośrednio w Chrome/Edge.

⚠️ Auto-import nie zadziała przez CORS. Zaimportuj ręcznie:
1. Settings → "Import z pliku" → wybierz `gamak/dane/crm/kontakty.csv`

## Stack techniczny

- **Frontend:** Vanilla HTML + Alpine.js 3.13 + Tailwind CSS + Chart.js 4.4 (wszystkie przez CDN, zero build step)
- **Storage:** IndexedDB v2 (browser local DB)
- **Files:** 
  - `index.html` (886 linii) — struktura SPA + szablony Alpine + 4 modale + tabs
  - `app.js` (1204 linie) — logika (DB wrapper + Alpine component, IndexedDB v2, Chart.js renderers, keyboard shortcuts)
  - `style.css` (21 linii) — minimalny custom CSS
  - `README.md`

**Rozmiar:** ~85 KB total (bez CDN). Zero build step.

## Schema IndexedDB v2

```
contacts: { id, email, firstName, lastName, fullName, phones[], position, company,
            location, category, status, tags[], notes, customFields, msgCount, ... }
companies: { id, name, type, region, website, address, notes, contactIds[] }
deals: { id, name, pipelineId, stage, status, value, dueDate, contactIds[],
         companyName, tags[], notes, documents[], customFields }
tasks: { id, title, dueDate, priority, status, contactId, dealId, notes }
activities: { id, type, contactId, dealId, date, content }
pipelines: { id, name, icon, order, stages[{id, name, color}] }
savedViews: { id, name, filter, sort }
customFields: { id, entity, name, type, options[] }
settings: { key, value }
```

## Pipelines (V0.2)

🏒 **Lodowiska** — Lead → Qualified → Wizyta → PFU → Oferta → Negocjacje → Przetarg → Won/Lost
🎾 **Padel Raze** — Lead → Qualified → Wizyta → Specyfikacja → Oferta → Zamówienie → Wysyłka/Montaż → Won/Lost
🏟 **Nawierzchnie** — Lead → Qualified → Próbki → Oferta → Przetarg → Won/Lost
🚜 **Rolby Engo** — Lead → Qualified → Demo → Oferta → Przetarg → Won/Lost
📦 **Inne** — Lead → Qualified → Oferta → Won/Lost

## Activity types

📝 Notatka · 📞 Telefon · ✉️ Email · 🤝 Spotkanie · 🚗 Wizyta · 📋 Przetarg

## Skróty klawiszowe

| Skrót | Akcja |
|---|---|
| `Ctrl+K` | Globalne szukanie |
| `N` | Nowy (kontekstowy) |
| `Esc` | Zamknij modal/help |
| `?` | Pomoc skrótów |
| `g d` | Dashboard |
| `g c` | Kontakty |
| `g p` | Pipeline |
| `g t` | Zadania |
| `g r` | Reports |
| `g f` | Firmy |
| `g s` | Settings |

## Roadmap

**V0.3** (cloud + multi-user):
- AWS Lambda + DynamoDB sync (jak ai-rekomendator template)
- Cognito auth (2-5 users z różnymi rolami)
- Hosting `crm.bizneszai.pl` lub `crm.gamak.eu`
- PWA install (manifest + service worker)
- Email sync z Gmail biuro.gamak (Gmail API + Pub/Sub)

**V0.4** (AI + automatyzacje):
- AI draft emaila (Bedrock Haiku 4.5) z kontekstu notes/activities
- AI summarize długiej korespondencji
- AI lead scoring (heurystyczne + Bedrock)
- Recurring tasks (cron-like)
- Calendar integration (Google Calendar)
- Email tracking (pixel + UTM)

**V0.5** (przetargi):
- BZP/UZP scraper (auto-fetch po słowach kluczowych)
- Auto-create deal z dopasowanego przetargu
- Telegram alerts deadlinów
- Document storage S3 (zamiast linki)
- Reports advanced (per pipeline/produkt/region)

## Bezpieczeństwo

- Dane TYLKO lokalnie (IndexedDB w przeglądarce)
- Backup: Settings → Export wszystko (JSON) — zalecane raz w tygodniu
- Reset: Settings → "Wyczyść WSZYSTKO" lub DevTools → Application → IndexedDB → delete
- Po wyczyszczeniu cache przeglądarki — UTRATA WSZYSTKICH DANYCH (V0.3 cloud sync rozwiązuje)

## Co testować w V0.2 (5-10 min)

1. **Otwórz** http://localhost:8000/crm/
2. **Dark mode** (🌙 w topbarze)
3. **Kontakty** → wyszukaj `ottka` → kliknij → tab **Activities** → kliknij `📞 Telefon` → wpisz "Rozmowa o lodowisku 30x60" → Zapisz
4. Sprawdź tab **Deals** w tym samym modalu — pusto. Tab **Tasks** — pusto.
5. Zamknij modal. **Pipeline** → dropdown wybierz `🏒 Lodowiska` → `+ Nowy deal` → "Lodowisko Toruń 30x60", contactEmails `maciej.ottka@mosir.torun.pl`, value 280000, dueDate za 60 dni → tab **Dokumenty** → dodaj URL → tab **Activities** → email z notatką → Zapisz
6. Wróć do Kontaktów → kliknij Maciej Ottka → **Deals** tab — teraz pojawił się nowy deal
7. **Pipeline** → przeciągnij deal z `Qualified` do `Wizyta na obiekcie`
8. **Pipeline** → zmień dropdown na `🎾 Padel Raze` — inne stages, inne deals
9. **Kontakty** → ustaw filter `category: B2B` + `status: lead` → klik **+ Zapisz** w sidebarze → nazwa "B2B leads" → zobacz w sidebarze
10. **Kontakty** → zaznacz checkboxem 5 wierszy → kliknij `+ Tag` w bulk bar → "lodowiska-2026" → wszystkie 5 dostały tag
11. **Kontakty** → klik bezpośrednio w kolumnę `Category` → dropdown inline → zmień bez otwierania modala
12. **Reports** → zobacz 4 charts (jak nie ma deals to puste)
13. **Settings** → Custom fields → `+ Dodaj pole` → entity `deal`, name "Numer BZP", type `text` → wróć do Pipeline → edytuj deal → na dole jest pole "Numer BZP (custom)"
14. Klawiatura: `Ctrl+K` → focus search. `?` → help. `g r` → Reports. `g c` → Kontakty.

Daj znać co działa, co trzeba poprawić, co dodać do V0.3.
