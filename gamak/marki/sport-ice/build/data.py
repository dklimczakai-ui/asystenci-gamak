# -*- coding: utf-8 -*-
"""Treść strony sportice.pl v3 (19.10.2026).
Źródła liczb: materialy/SportIce_160_248_348_Generics_v1.0.pdf (karta producenta 2026),
materialy/Poland_dealer_price_list_2026.pdf (lista opcji i konfiguracja standardowa dla PL, bez cen),
dotychczasowa strona (Ice Edger, treści poradnikowe), gamak.eu (dane firmy, fraza o MSiT).
"""

SITE = "https://sportice.pl"
BRAND = "Sport Ice Polska"
MAIL = "biuro@sportice.pl"
PHONE = "+48 534 550 590"
PHONE_TEL = "+48534550590"
COMPANY = "GAMAK Sp. z o.o."
ADDRESS = "ul. Towarowa 9, 44-337 Jastrzębie-Zdrój"
VER = "20261019"
TODAY = "2026-10-19"

SVG = {
    "arrow": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 5l7 7-7 7"/></svg>',
    "check": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    "bolt": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
    "wrench": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a4 4 0 0 0 5 5l-9.4 9.4a2.1 2.1 0 0 1-3-3l9.4-9.4z"/><path d="M14.7 6.3 18 3l3 3-3.3 3.3"/></svg>',
    "shield": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    "doc": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8M10 9H8"/></svg>',
    "truck": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>',
    "snow": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2v20M2 12h20M4.9 4.9l14.2 14.2M19.1 4.9 4.9 19.1"/></svg>',
    "gauge": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 14l4-6"/><path d="M3.3 17a9 9 0 1 1 17.4 0"/></svg>',
    "leaf": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z"/><path d="M2 21c0-3 1.9-5.5 3.5-6.5"/></svg>',
}

# ------------------------------------------------------------------ MODELE
MODELS = [
    {
        "slug": "bumblebee", "name": "Bumblebee 160", "short": "Bumblebee", "code": "Sport Ice 160",
        "tag": "Kompakt", "tag_cls": "",
        "range": "do 400 m²", "range_long": "lodowiska do 400 m²",
        "seg": "lodowiska sezonowe, rekreacyjne, szkolne i tafle o nietypowym kształcie",
        "img": "bumblebee-1", "gallery": ["bumblebee-1", "bumblebee-2"],
        "alt": "Sport Ice Bumblebee 160, kompaktowa rolba elektryczna na krytym lodowisku",
        "title": "Bumblebee 160 — kompaktowa rolba elektryczna do lodowisk do 400 m²",
        "desc": "Sport Ice Bumblebee 160: rolba elektryczna 48V LiFePO4 200 Ah do małych i sezonowych lodowisk. Ostrze 1524 mm, zbiornik wody 228 l, śniegu 0,5 m³, masa 1012 kg. Wyłączny dystrybutor w Polsce.",
        "lead": "Najmniejsza rolba w rodzinie Sport Ice. Zwrotna, w pełni elektryczna, zaprojektowana do małych tafli, na których duża maszyna nie ma jak zawrócić.",
        "kpis": [("1524", "mm", "ostrze"), ("228", "l", "zbiornik wody"), ("0,5", "m³", "zbiornik śniegu"), ("48V", "200 Ah", "LiFePO4"), ("16", "km/h", "prędkość maks."), ("1012", "kg", "masa bez wody")],
        "card_specs": [("1524 mm", "ostrze"), ("228 l", "woda"), ("200 Ah", "48V LiFePO4")],
        "intro": [
            "Bumblebee 160 powstał z myślą o lodowiskach do 400 m²: sezonowych taflach miejskich, szkolnych, hotelowych i obiektach o nietypowym obrysie. Konstrukcja ma 2240 mm długości i 1256 mm szerokości korpusu, więc manewruje tam, gdzie większe rolby zostawiają niewyrównane pasy przy bandach.",
            "Napęd jest w pełni elektryczny: bateria 48V LiFePO4 o pojemności 200 Ah z systemem zarządzania BMS i inteligentną ładowarką na 110 lub 220 V. Maszyna pracuje w hali krytej bez spalin i bez instalacji odprowadzającej, a ładuje się ze zwykłego gniazda w nocy.",
            "Układ hydrauliczny ma pasywny wymiennik ciepła: zbiornik oleju otacza obudowę pionowego ślimaka, więc przepływający śnieg chłodzi olej, a olej ogrzewa ślimak i ogranicza zamarzanie śniegu w kanale. Zbiornik śniegu otwiera się ręcznie ze wspomaganiem sprężyn gazowych i opróżnia grawitacyjnie.",
        ],
        "features": [
            ("Promień skrętu i zwarta bryła", "Rozstaw osi 970 mm i korpus 1256 mm pozwalają zawracać na małej tafli i dojeżdżać do narożników bez wielokrotnego cofania."),
            ("48V LiFePO4 200 Ah", "Chemia litowo-żelazowo-fosforanowa bez kobaltu, BMS w zestawie, ładowarka 110/220 V. Zero spalin w hali."),
            ("Pasywne chłodzenie oleju", "Zbiornik oleju hydraulicznego otacza pionowy ślimak: śnieg chłodzi olej, olej ogrzewa kanał śniegowy."),
            ("Sterownik Curtis z diagnostyką", "Półprzewodnikowy sterownik trakcji z kodami błędów na wyświetlaczu, licznikiem motogodzin i wskaźnikiem rozładowania."),
        ],
        "specs": [
            ("Wymiary i masa", [("Długość całkowita", "2240 mm"), ("Szerokość kondycjonera / ostrza", "1610 mm / 1524 mm"), ("Szerokość korpusu", "1256 mm"), ("Wysokość", "1560 mm"), ("Rozstaw osi", "970 mm"), ("Rozstaw kół przód / tył", "973 / 1012 mm"), ("Masa bez wody / z wodą", "1012 kg / 1270 kg")]),
            ("Zasilanie i sterowanie", [("Bateria", "48V LiFePO4 200 Ah, BMS"), ("Ładowarka", "48V smart charger, 110 lub 220 V AC"), ("Sterownik trakcji", "Curtis, półprzewodnikowy, diagnostyka pokładowa"), ("Wyświetlacz", "cyfrowy: rozładowanie baterii, kody błędów, motogodziny"), ("Instalacja", "złącza Deutsch, wiązki w peszlach")]),
            ("Kondycjoner i ślimaki", [("Ostrze skrawające", "1524 mm, regulacja głębokości pokrętłem"), ("Ślimak poziomy", "203 mm (8\"), podwójny zwój w strefie przerzutu"), ("Ślimak pionowy", "152,4 mm (6\") w rurze stalowej, rzutnik 330 mm"), ("Napęd ślimaków", "silniki hydrauliczne, przekładnie łańcuchowe"), ("Zalewanie", "rura rozdzielcza wody, ręcznik aluminiowy z tkaniną")]),
            ("Zbiorniki i hydraulika", [("Zbiornik wody", "228 l, aluminium, wskaźnik poziomu, zawór grawitacyjny"), ("Zbiornik śniegu", "0,50 m³, stal, klapa ręczna ze sprężynami gazowymi, zrzut grawitacyjny"), ("Zbiornik oleju", "28 l, filtracja powrotu 10 µm, pasywny wymiennik ciepła"), ("Rozdzielacz", "2 sekcje: belka ostrza i silniki ślimaków"), ("Belka ostrza", "hydrauliczna, docisk regulowany, blokada zaworem P.O.")]),
            ("Jazda i stanowisko", [("Prędkość maks.", "16 km/h"), ("Oś tylna", "Graziano z hamulcami, silnik trakcyjny na osi"), ("Kierownica", "hydrauliczna OSPM, koło 356 mm"), ("Opony", "18 × 8.00-12.5, kolcowane"), ("Fotel", "całoroczny, z podłokietnikami")]),
            ("Gwarancja", [("Maszyna", "24 miesiące lub 2000 motogodzin"), ("Szkolenie", "zalecana wizyta inżyniera producenta na obiekcie")]),
        ],
        "options": ["Pakiet Pro: szczotka band, wieża ostrza, dodatkowe ostrze", "Skrócony kondycjoner", "Zbiorniki wody ze stali nierdzewnej", "Kondycjoner ze stali nierdzewnej", "Podgrzewany fotel", "Automatycznie podnoszona pokrywa zbiornika śniegu", "System mycia opon", "Pług śnieżny", "Dodatkowe ostrza", "Port 12 V", "Alarm cofania", "Zapasowe koło kolcowane", "Oświetlenie LED podwozia", "Zapasowa ładowarka", "Kolor i grafika na zamówienie"],
        "cta_h": "Bumblebee 160 na Twoje lodowisko?",
    },
    {
        "slug": "bronco", "name": "Bronco 248", "short": "Bronco", "code": "Sport Ice 248 Li",
        "tag": "Klasa średnia", "tag_cls": "",
        "range": "700–1400 m²", "range_long": "lodowiska 700–1400 m²",
        "seg": "lodowiska klubowe, treningowe i mniejsze hale",
        "img": "bronco-2", "gallery": ["bronco-2", "bronco-1", "bronco-3"],
        "alt": "Sport Ice Bronco 248, rolba elektryczna z boczną szczotką band na tafli hokejowej",
        "title": "Bronco 248 — rolba elektryczna do lodowisk klubowych 700–1400 m²",
        "desc": "Sport Ice Bronco 248: rolba elektryczna 48V LiFePO4 230 Ah do tafli 700–1400 m². Szerokość robocza 1600 mm, zbiornik wody 500 l, śniegu 1,3 m³ z hydraulicznym zrzutem, wyświetlacz Topcon IP67. Wyłączny dystrybutor w Polsce.",
        "lead": "Rolba do codziennej pracy na lodowisku klubowym. Hydrauliczny zrzut śniegu, 500 litrów wody na jeden przejazd i wyświetlacz, który pokazuje stan baterii, kody błędów i interwały serwisowe.",
        "kpis": [("1600", "mm", "szerokość robocza"), ("500", "l", "zbiornik wody"), ("1,3", "m³", "zbiornik śniegu"), ("48V", "230 Ah", "LiFePO4"), ("16", "km/h", "prędkość maks."), ("1370", "kg", "masa bez wody")],
        "card_specs": [("1600 mm", "szer. robocza"), ("500 l", "woda"), ("230 Ah", "48V LiFePO4")],
        "intro": [
            "Bronco 248 obsługuje tafle od 700 do 1400 m², czyli typowe lodowiska klubowe, treningowe i miejskie hale bez pełnego wymiaru hokejowego. Dla tafli NHL (61 × 26 m, 1586 m²) i olimpijskiej (60 × 30 m, 1800 m²) właściwym modelem jest Kodiak 348.",
            "Zasilanie to bateria 48V LiFePO4 230 Ah z BMS i inteligentną ładowarką 110/220 V. Stanowisko operatora ma wyświetlacz Topcon w obudowie IP67: pokazuje parametry baterii litowej, dane sterownika AC po magistrali CAN, kody diagnostyczne i terminy przeglądów. Ta sama konsola pracuje w modelu Kodiak.",
            "Zbiornik śniegu o pojemności 1,3 m³ ma hydraulicznie otwieraną pokrywę i hydrauliczny zrzut, więc opróżnienie między sesjami zajmuje chwilę i nie wymaga siły operatora. Napęd 2WD w standardzie, 4WD jako opcja fabryczna. Dla obiektów otwartych producent oferuje także wersję z silnikiem LPG lub benzynowym.",
        ],
        "features": [
            ("Hydrauliczny zrzut śniegu", "Pokrywa i wywrót zbiornika 1,3 m³ sterowane hydraulicznie z fotela operatora. Szybsze opróżnianie, mniej przerw."),
            ("Wyświetlacz Topcon IP67", "Parametry baterii litowej, dane sterownika AC po CAN-bus, kody błędów i interwały serwisowe na jednej wodoodpornej konsoli."),
            ("2WD lub 4WD", "Napęd na tylną oś w standardzie, 4WD w opcji dla mokrego lub miękkiego lodu. Opony 185/65 R14 z kolcami z węglika wolframu."),
            ("Pasywny wymiennik ciepła", "Zbiornik oleju 30 l otacza pionowy ślimak, przez co śnieg chłodzi olej, a kanał śniegowy nie zamarza."),
        ],
        "specs": [
            ("Wymiary i masa", [("Długość całkowita", "3000 mm"), ("Szerokość kondycjonera / korpusu", "1610 mm / 1280 mm"), ("Wysokość (zbiornik zamknięty)", "1920 mm"), ("Rozstaw osi", "1524 mm"), ("Rozstaw kół przód / tył", "1093 / 1012 mm"), ("Masa bez wody / z wodą", "1370 kg / 1875 kg")]),
            ("Zasilanie i sterowanie", [("Bateria", "48V LiFePO4 230 Ah, BMS"), ("Ładowarka", "48V smart charger, 110 lub 220 V AC, wyjście 24/100/200 A w opcji"), ("Sterownik trakcji", "Curtis, półprzewodnikowy, diagnostyka pokładowa"), ("Wyświetlacz", "Topcon IP67: bateria, CAN-bus, kody błędów, interwały serwisowe, motogodziny"), ("Instalacja", "złącza Deutsch, wiązki w peszlach"), ("Napęd alternatywny", "silnik LPG / benzynowy na zamówienie")]),
            ("Kondycjoner i ślimaki", [("Szerokość robocza / ostrze", "1600 mm / 1524 mm (60\")"), ("Ślimak poziomy", "203 mm (8\"), podwójny zwój, sprężyny docisku"), ("Ślimak pionowy", "152,4 mm (6\") w rurze stalowej, rzutnik 330 mm"), ("Łamacz śniegu", "ręczny w standardzie, automatyczny w opcji"), ("Regulacja głębokości", "pokrętło operatora, listwy ślizgowe z tworzywa")]),
            ("Zbiorniki i hydraulika", [("Zbiornik wody", "500 l, aluminium, zawór grawitacyjny, wskaźnik poziomu"), ("Zbiornik śniegu", "1,3 m³, stal, pokrywa i zrzut hydrauliczne"), ("Zbiornik oleju", "30 l, filtracja powrotu 10 µm, pasywny wymiennik ciepła"), ("Rozdzielacz", "3 sekcje: belka ostrza, ślimaki, wywrót zbiornika"), ("Awaryjnie", "ręczna pompa hydrauliczna")]),
            ("Jazda i stanowisko", [("Napęd", "2WD w standardzie, 4WD w opcji"), ("Prędkość maks.", "16 km/h"), ("Oś tylna", "Graziano z hamulcami, silnik trakcyjny na osi"), ("Kierownica", "hydrauliczna OSPM, koło 356 mm"), ("Opony", "185/65 R14 90T XL, kolce z węglika wolframu"), ("Fotel", "całoroczny, z podłokietnikami, uchwyt na kubek")]),
            ("Gwarancja", [("Maszyna", "24 miesiące lub 2000 motogodzin"), ("Szkolenie", "zalecana wizyta inżyniera producenta na obiekcie")]),
        ],
        "options": ["Napęd 4WD", "Silnik LPG / benzynowy", "Szczotka band", "Automatyczny łamacz śniegu", "System podbioru wody", "Skrócony kondycjoner", "Zbiorniki wody ze stali nierdzewnej", "Kondycjoner ze stali nierdzewnej", "Podgrzewany fotel", "Oświetlenie zbiornika śniegu", "Port 12 V", "System mycia opon", "Pług śnieżny", "Dodatkowe ostrza", "Alarm cofania", "Zapasowe koło kolcowane", "Oświetlenie LED podwozia", "Zapasowa ładowarka", "Kolor i grafika na zamówienie"],
        "cta_h": "Bronco 248 do Waszego klubu?",
    },
    {
        "slug": "kodiak", "name": "Kodiak 348", "short": "Kodiak", "code": "Sport Ice 348 Li",
        "tag": "Flagowiec", "tag_cls": "model__tag--red",
        "range": "1500–2000+ m²", "range_long": "tafle 1500–2000+ m²",
        "seg": "pełnowymiarowe tafle NHL i olimpijskie, hale widowiskowo-sportowe",
        "img": "kodiak-1", "gallery": ["kodiak-1", "kodiak-2", "kodiak-3"],
        "alt": "Sport Ice Kodiak 348, flagowa rolba elektryczna 4WD na lodowisku zewnętrznym",
        "title": "Kodiak 348 — flagowa rolba elektryczna 4WD do tafli 1500–2000+ m²",
        "desc": "Sport Ice Kodiak 348: rolba 4WD do pełnowymiarowych lodowisk. Ostrze 2200 mm, 1000 l wody na lód i 160 l do mycia, zbiornik śniegu 3,15 m³, bateria LiFePO4 80V 460 Ah z 5-letnią gwarancją, gwarancja maszyny 36 miesięcy. Wyłączny dystrybutor w Polsce.",
        "lead": "Rolba do największych tafli i najdłuższych dni pracy. Napęd 4WD, dwa zbiorniki wody, stanowisko drugiego operatora i bateria LiFePO4 objęta pięcioletnią gwarancją producenta.",
        "kpis": [("2200", "mm", "ostrze"), ("1000", "+160 l", "woda na lód + mycie"), ("3,15", "m³", "zbiornik śniegu"), ("80V", "460 Ah", "LiFePO4"), ("4WD", "", "napęd"), ("5", "lat", "gwarancji baterii")],
        "card_specs": [("2200 mm", "ostrze"), ("1000 l", "woda na lód"), ("4WD", "napęd")],
        "intro": [
            "Kodiak 348 to flagowy model Sport Ice, zaprojektowany do tafli NHL (1586 m²) i olimpijskich (1800 m²) oraz większych obiektów wielofunkcyjnych. Szerokość ostrza 2200 mm skraca liczbę przejazdów, a napęd 4WD z oponami 235/70 R16 na kolcach z węglika wolframu trzyma tor jazdy również na miękkim i mokrym lodzie.",
            "Maszyna ma dwa zbiorniki wody: 1000 litrów na lód i 160 litrów do mycia tafli, oba aluminiowe z opcją stali nierdzewnej. Zbiornik śniegu mieści 3,15 m³ (3,89 m³ po zagęszczeniu) i jest opróżniany hydraulicznie. Automatyczny łamacz śniegu w pionowym ślimaku jest w standardzie.",
            "Zasilanie dla rynku polskiego to bateria LiFePO4 80V 460 Ah z pięcioletnią gwarancją producenta i ładowarką 8,96 kWh. Producent oferuje też konfiguracje 280 Ah i 560 Ah, napięcie 48V oraz wersję z silnikiem LPG lub benzynowym dla obiektów otwartych. Sterownik Sevcon Gen 4 i wyświetlacz Topcon IP67 pokazują pełną telemetrię maszyny. Każdy Kodiak jest dostarczany ze szkoleniem fabrycznym na obiekcie klienta.",
        ],
        "features": [
            ("5 lat gwarancji na baterię", "Bateria LiFePO4 objęta pięcioletnią gwarancją producenta. Maszyna: 36 miesięcy lub 3000 motogodzin."),
            ("Napęd 4WD w standardzie", "Osie 2 t, hamulce na osi tylnej, koła 16\" i opony śniegowe 235/70 R16 z kolcami z węglika wolframu."),
            ("Dwa zbiorniki wody", "1000 l na lód i 160 l do mycia. Układ myjący w standardzie, rura rozdzielcza ze stali nierdzewnej."),
            ("Stanowisko drugiego operatora", "Zintegrowane miejsce pilota z amortyzowanym fotelem, przydatne przy szkoleniu i pracy w hali widowiskowej."),
            ("Wyświetlacz Topcon IP67", "Telemetria baterii, sterownika AC po CAN-bus, kody błędów i interwały serwisowe na jednej konsoli."),
            ("Szkolenie fabryczne w cenie", "Wizyta inżyniera producenta na obiekcie: obsługa, procedury zalewania, konserwacja i prowadzenie lodowiska."),
        ],
        "specs": [
            ("Wymiary i masa", [("Długość całkowita", "3800 mm"), ("Szerokość kondycjonera / korpusu", "2300 mm / 1800 mm"), ("Wysokość (zbiornik zamknięty)", "2200 mm"), ("Rozstaw osi", "2000 mm"), ("Promień skrętu", "4,5 m"), ("Masa bez wody / z wodą", "2800 kg / 4000 kg")]),
            ("Zasilanie i sterowanie", [("Bateria (konfiguracja PL)", "LiFePO4 80V 460 Ah"), ("Inne konfiguracje", "280 Ah, 560 Ah; 48V; silnik LPG / benzynowy"), ("Ładowarka", "48/80V HF smart charger 8,96 kWh"), ("Sterowniki", "Sevcon Gen 4 trakcja i pompa, przetwornica AC/AC 300 W"), ("Wyświetlacz", "Topcon IP67: bateria, CAN-bus, kody błędów, interwały serwisowe"), ("Instalacja", "złącza Deutsch, wiązki w peszlach")]),
            ("Kondycjoner i ślimaki", [("Szerokość kondycjonera / ostrze", "2300 mm / 2200 mm"), ("Ślimak poziomy", "240 mm, podwójny zwój, sprężyny docisku"), ("Ślimak pionowy", "240 mm w rurze stalowej, rzutnik z podwójnym zwojem"), ("Łamacz śniegu", "automatyczny w standardzie"), ("Zalewanie i mycie", "rura rozdzielcza ze stali nierdzewnej, układ myjący w standardzie")]),
            ("Zbiorniki i hydraulika", [("Woda na lód", "1000 l, aluminium, opcja stal nierdzewna"), ("Woda do mycia", "160 l"), ("Zbiornik śniegu", "3,15 m³ (3,89 m³ po zagęszczeniu), stal, pokrywa i zrzut hydrauliczne"), ("Zbiornik oleju", "94 l, filtracja powrotu 10 µm, pasywny wymiennik ciepła"), ("Rozdzielacz", "3 sekcje, 4 sekcje przy szczotce band")]),
            ("Jazda i stanowisko", [("Napęd", "4WD, osie 2 t, hamulce na osi tylnej, hamulec postojowy"), ("Prędkość maks.", "16 km/h"), ("Koła i opony", "16\" Black Mag, 235/70 R16 śniegowe, kolce z węglika wolframu"), ("Stanowiska", "operator + pilot, fotele całoroczne z amortyzacją i regulacją"), ("Wyposażenie", "odłącznik baterii, gniazdo ładowania, uchwyt na kubek")]),
            ("Gwarancja i szkolenie", [("Maszyna", "36 miesięcy lub 3000 motogodzin"), ("Bateria LiFePO4", "5 lat gwarancji producenta"), ("Szkolenie fabryczne", "w zestawie: wizyta inżyniera producenta na obiekcie")]),
        ],
        "options": ["Bateria 280 Ah lub 560 Ah", "Wersja 48V", "Silnik LPG / benzynowy", "Ogrzewana kabina całoroczna", "Zbiorniki wody ze stali nierdzewnej", "Kondycjoner ze stali nierdzewnej", "Skrócony kondycjoner", "Boczna krawędziarka", "Laserowe poziomowanie ostrza", "System szybkiej wymiany ostrza", "Natryskowy układ wody do lodu", "Zaawansowany układ uzdatniania wody", "Płukanie ślimaka", "Podgrzewany fotel", "Port 12 V", "System mycia opon", "Pług śnieżny", "Dodatkowe ostrza", "Alarm cofania", "Zapasowe koło kolcowane", "Oświetlenie LED podwozia", "Zapasowa ładowarka", "Pakiety wyglądu: grafika, lakier, LED, felgi chromowane"],
        "cta_h": "Kodiak 348 dla Waszej hali?",
    },
    {
        "slug": "edger", "name": "Ice Edger", "short": "Ice Edger", "code": "Sport Ice Ice Edger",
        "tag": "Krawędziarka", "tag_cls": "",
        "range": "każda tafla", "range_long": "krawędzie tafli przy bandach",
        "seg": "wyrównywanie lodu przy bandach i w narożnikach, gdzie rolba nie dojeżdża",
        "img": "edger-1", "gallery": ["edger-1", "edger-2", "edger-3"],
        "alt": "Sport Ice Ice Edger, akumulatorowa krawędziarka do lodu przy bandach",
        "title": "Ice Edger — akumulatorowa krawędziarka do lodu przy bandach",
        "desc": "Sport Ice Ice Edger: według producenta pierwsza na świecie krawędziarka do lodu na baterii litowo-jonowej LFP. Silnik 48V 8 kW, 9 noży z węglika, tarcza 450 mm, głębokość cięcia 10 mm, ponad 4500 cykli ładowania. Wyłączny dystrybutor w Polsce.",
        "lead": "Maszyna do pasa lodu przy bandach, którego rolba nie wyrówna. Napęd z baterii LFP zamiast silnika spalinowego: cicha praca obok użytkowników i zero spalin w hali.",
        "kpis": [("8", "kW", "silnik 48V DC"), ("9", "noży", "węglik spiekany"), ("450", "mm", "tarcza tnąca"), ("10", "mm", "głębokość cięcia"), ("4500+", "cykli", "żywotność baterii"), ("LFP", "48V", "bateria bez kobaltu")],
        "card_specs": [("8 kW", "silnik"), ("450 mm", "tarcza"), ("4500+", "cykli LFP")],
        "intro": [
            "Krawędź tafli przy bandzie to miejsce, w którym po kilku dniach lód narasta i tworzy próg. Rolba nie dojeżdża do samej bandy, dlatego profesjonalne obiekty używają krawędziarki. Sport Ice Ice Edger, zaprezentowany 19 lipca 2024, jest według producenta pierwszą na świecie krawędziarką zasilaną baterią litowo-jonową.",
            "Zastosowana chemia LFP (litowo-żelazowo-fosforanowa) nie zawiera kobaltu i według danych producenta wytrzymuje ponad 4500 cykli ładowania przy rozładowaniu do 85%. Silnik DC 48V o mocy 8 kW napędza tarczę 450 mm z dziewięcioma wymiennymi nożami z węglika. Głębokość cięcia do 10 mm reguluje się przyciskiem, bez narzędzi.",
            "Elektroniczny sterownik daje płynną regulację prędkości i pełne hamowanie elektryczne, a wbudowany hamulec ręczny zabezpiecza maszynę na postoju. Nylonowe koła ułatwiają zjazd z tafli. Ładowarka pracuje z siecią 110, 220 i 380 V przy 50 lub 60 Hz, więc podłączysz ją w każdej hali.",
        ],
        "features": [
            ("Bateria LFP bez kobaltu", "Stabilna termicznie chemia o deklarowanej żywotności ponad 4500 cykli. Bez spalin, bez tankowania."),
            ("Tarcza 450 mm, 9 noży z węglika", "Szeroki pas cięcia i wymienne noże: równa krawędź bez zadziorów przy mniejszej liczbie przejazdów."),
            ("Głębokość cięcia przyciskiem", "Regulacja do 10 mm bez narzędzi i bez demontażu, bezpośrednio na stanowisku operatora."),
            ("Ładowanie 110 / 220 / 380 V", "Ładowarka obsługuje sieć jedno- i trójfazową, 50 i 60 Hz."),
        ],
        "specs": [
            ("Zasilanie", [("Silnik", "48V DC, 8 kW"), ("Bateria", "48V LFP (litowo-żelazowo-fosforanowa), bez kobaltu"), ("Żywotność baterii", "ponad 4500 cykli przy 85% głębokości rozładowania"), ("Ładowarka", "110 / 220 / 380 V, 50 / 60 Hz")]),
            ("Układ tnący", [("Noże", "9 wymiennych, z węglika spiekanego"), ("Tarcza", "450 mm"), ("Głębokość cięcia", "do 10 mm, regulacja przyciskiem")]),
            ("Wymiary i prowadzenie", [("Długość × szerokość × wysokość", "1200 × 600 × 1000 mm"), ("Koła", "nylonowe, 4 szt., do przejazdu poza taflą"), ("Hamulce", "elektroniczne hamowanie silnikiem + hamulec ręczny"), ("Sterowanie", "elektroniczna regulacja prędkości")]),
            ("Zastosowanie", [("Tafle", "wszystkie rozmiary, obiekty kryte i otwarte"), ("Praca", "wyrównanie krawędzi przy bandach i w narożnikach, uzupełnienie pracy rolby")]),
        ],
        "options": ["Dodatkowe noże", "Zapasowa ładowarka", "Kolor i grafika na zamówienie"],
        "cta_h": "Ice Edger do Waszego obiektu?",
    },
]

MODEL_BY = {m["slug"]: m for m in MODELS}

COMPARE_ROWS = [
    ("Zastosowanie", ["do 400 m²", "700–1400 m²", "1500–2000+ m²", "krawędzie każdej tafli"]),
    ("Ostrze / szerokość robocza", ["1524 mm", "1524 mm / 1600 mm", "2200 mm", "tarcza 450 mm, 9 noży"]),
    ("Zbiornik wody", ["228 l", "500 l", "1000 l + 160 l mycie", "—"]),
    ("Zbiornik śniegu", ["0,5 m³", "1,3 m³", "3,15 m³", "—"]),
    ("Bateria", ["48V LiFePO4 200 Ah", "48V LiFePO4 230 Ah", "80V LiFePO4 460 Ah", "48V LFP"]),
    ("Napęd", ["2WD", "2WD, opcja 4WD", "4WD", "ręcznie prowadzona"]),
    ("Zrzut śniegu", ["grawitacyjny", "hydrauliczny", "hydrauliczny", "—"]),
    ("Masa bez wody", ["1012 kg", "1370 kg", "2800 kg", "—"]),
    ("Prędkość maks.", ["16 km/h", "16 km/h", "16 km/h", "—"]),
    ("Gwarancja maszyny", ["24 mies. / 2000 mth", "24 mies. / 2000 mth", "36 mies. / 3000 mth", "wg karty producenta"]),
    ("Gwarancja baterii", ["wg karty producenta", "wg karty producenta", "5 lat", "wg karty producenta"]),
]

# ------------------------------------------------------------------ FAQ
FAQ_HOME = [
    ("Jaka rolba do małego lodowiska sezonowego?", "Do tafli do 400 m² pasuje Sport Ice Bumblebee 160: napęd 48V LiFePO4 200 Ah, ostrze 1524 mm, zbiornik wody 228 l, zbiornik śniegu 0,5 m³, masa 1012 kg bez wody. W przedziale 400–700 m² o wyborze między Bumblebee a Bronco decyduje liczba cykli dziennie i miejsce na zawracanie."),
    ("Która rolba do pełnowymiarowej tafli hokejowej?", "Tafla NHL (61 × 26 m, 1586 m²) i olimpijska (60 × 30 m, 1800 m²) to zakres Kodiaka 348: ostrze 2200 mm, napęd 4WD, 1000 l wody na lód i 160 l do mycia, zbiornik śniegu 3,15 m³. Bronco 248 jest przeznaczony do tafli 700–1400 m², czyli lodowisk klubowych i treningowych."),
    ("Rolba elektryczna czy spalinowa?", "Do hal krytych elektryczna: nie emituje spalin, pracuje ciszej i nie wymaga instalacji odprowadzającej. Wszystkie modele Sport Ice są dostępne z napędem LiFePO4. Dla obiektów otwartych Bronco 248 i Kodiak 348 można zamówić z silnikiem LPG lub benzynowym."),
    ("Ile kosztuje rolba Sport Ice?", "Cena zależy od modelu, konfiguracji baterii i wyposażenia opcjonalnego. Orientacyjne widełki rynkowe nowej, profesjonalnej rolby w Polsce to od 200 do 740 tysięcy złotych. Wycenę konkretnej konfiguracji przygotowujemy w ciągu jednego dnia roboczego."),
    ("Jak długo trwa dostawa i uruchomienie?", "Nowa maszyna z fabryki: zwykle 8–16 tygodni od zamówienia. Uruchomienie na obiekcie zajmuje 1–2 dni i obejmuje montaż, kalibrację układu zalewającego, szkolenie operatora oraz próbną jazdę. Maszyna z magazynu dystrybutora może trafić na obiekt w 2–4 tygodnie."),
    ("Jaka jest gwarancja i gdzie jest serwis?", "Bumblebee 160 i Bronco 248: 24 miesiące lub 2000 motogodzin. Kodiak 348: 36 miesięcy lub 3000 motogodzin oraz 5 lat gwarancji producenta na baterię LiFePO4. Serwis prowadzimy w Polsce: ostrzenie noży, kolcowanie opon, płyny i filtry hydrauliczne, diagnostyka baterii, oryginalne części."),
    ("Czy samorząd może dostać dofinansowanie na rolbę?", "Zakup rolby może być częścią zadania zgłaszanego do programów Ministerstwa Sportu i Turystyki. W naborze 2026 dofinansowanie infrastruktury sportowej sięgało 60% wydatków kwalifikowanych. Sprawdzamy z Tobą regulamin aktualnego naboru i przygotowujemy dokumenty techniczne oraz kalkulację."),
    ("Czy mogę zobaczyć maszynę przed zakupem?", "Tak. Organizujemy prezentacje na obiekcie klienta lub pokaz na lodowisku referencyjnym. Udostępniamy też filmy producenta i pełne karty techniczne. Napisz przez formularz albo na biuro@sportice.pl."),
]

FAQ_FULL = {
    "Podstawy": [
        ("Czym jest rolba i do czego służy?", "Rolba to maszyna do pielęgnacji tafli lodu. Nożem skrawa górną, zniszczoną warstwę lodu, ślimakami zbiera śnieg do zbiornika, myje taflę i rozprowadza cienką warstwę wody, która po zamarznięciu daje gładką powierzchnię. Pierwszą rolbę zbudował Frank J. Zamboni w 1949 roku w Kalifornii."),
        ("Jak często trzeba czyścić taflę rolbą?", "Przy intensywnym ruchu taflę wyrównuje się co godzinę, a lodowisko jest wtedy wyłączone na 10–15 minut. Duże hale wykonują kilkanaście do ponad dwudziestu przejazdów dziennie. Zbyt rzadkie czyszczenie zostawia koleiny i pogarsza bezpieczeństwo łyżwiarzy."),
        ("Ile waży rolba?", "Sport Ice Bumblebee 160: 1012 kg bez wody i 1270 kg z wodą. Bronco 248: 1370 / 1875 kg. Kodiak 348: 2800 / 4000 kg. Masa ma znaczenie przy transporcie na lawecie i przy nośności płyty lodowiska."),
        ("Jak długo wytrzymuje rolba?", "Regularnie serwisowana rolba profesjonalna pracuje 15–20 lat. Elementy eksploatacyjne to noże (ostrzenie co 50–100 godzin pracy), opony (kolcowanie co 2–3 sezony) i filtry hydrauliczne (co sezon). Bateria LiFePO4 w Kodiaku jest objęta pięcioletnią gwarancją producenta."),
    ],
    "Ceny i koszty": [
        ("Ile kosztuje rolba w Polsce?", "Orientacyjne widełki rynkowe nowej, profesjonalnej rolby to od 200 do 740 tysięcy złotych, zależnie od klasy maszyny i konfiguracji. Rolby używane zaczynają się od kilkudziesięciu tysięcy złotych. Wycenę Sport Ice dla konkretnej konfiguracji przygotowujemy w ciągu jednego dnia roboczego."),
        ("Jaki jest roczny koszt eksploatacji rolby?", "Dla lodowiska sezonowego pracującego cztery miesiące po osiem godzin dziennie koszt eksploatacji mieści się orientacyjnie w przedziale 15–40 tysięcy złotych rocznie: energia lub paliwo, serwis i części, ostrzenie noży kilka razy w sezonie, drobne naprawy. Napęd elektryczny obniża koszty energii i serwisu w porównaniu ze spalinowym."),
        ("Czy warto kupić rolbę używaną?", "Rynek używanych rolb istnieje, ale przed zakupem trzeba sprawdzić stan noża i ślimaków, szczelność hydrauliki, stan baterii lub silnika, historię serwisową i dostępność części w Polsce. Samorządom rekomendujemy nową maszynę z pełną gwarancją: różnica kilku lat żywotności często równoważy różnicę ceny."),
    ],
    "Dobór modelu": [
        ("Jaka rolba do lodowiska do 400 m²?", "Sport Ice Bumblebee 160: 48V LiFePO4 200 Ah, ostrze 1524 mm, zbiornik wody 228 l, śniegu 0,5 m³, 16 km/h, masa 1012 kg. Do tafli sezonowych, szkolnych, hotelowych i o nietypowym kształcie."),
        ("Jaka rolba do lodowiska klubowego 700–1400 m²?", "Sport Ice Bronco 248: 48V LiFePO4 230 Ah, szerokość robocza 1600 mm, zbiornik wody 500 l, śniegu 1,3 m³ z hydraulicznym zrzutem, wyświetlacz Topcon IP67. Napęd 2WD, opcjonalnie 4WD."),
        ("Jaka rolba do hali 1500–2000 m²?", "Sport Ice Kodiak 348: ostrze 2200 mm, 4WD, 1000 l wody na lód i 160 l do mycia, zbiornik śniegu 3,15 m³, bateria LiFePO4 80V 460 Ah z 5-letnią gwarancją, stanowisko pilota, szkolenie fabryczne w cenie."),
        ("Jak dobrać szerokość ostrza do wielkości tafli?", "Praktyczna reguła: szerokość ostrza to 1/4 do 1/3 szerokości tafli. Do 400 m² wystarcza 1500 mm, dla 700–1400 m² 1600 mm, dla tafli pełnowymiarowych 2200 mm. Poza ostrzem liczą się pojemność zbiornika wody i liczba przejazdów, które maszyna wykona na jednym zalaniu."),
        ("Rolba elektryczna czy spalinowa?", "Do hal krytych elektryczna. Dla obiektów otwartych Bronco 248 i Kodiak 348 są dostępne również z silnikiem LPG lub benzynowym. Szerzej piszemy o tym w artykule o napędzie LiFePO4."),
        ("Czym jest Ice Edger?", "Krawędziarką do lodu: wyrównuje pas przy bandach i w narożnikach, do których rolba nie dojeżdża. Sport Ice Ice Edger ma silnik 48V 8 kW, baterię LFP o żywotności ponad 4500 cykli, 9 noży z węglika na tarczy 450 mm i głębokość cięcia do 10 mm."),
    ],
    "Finansowanie i przetargi": [
        ("Czy samorząd może dostać dofinansowanie na rolbę?", "Zakup rolby może być elementem zadania inwestycyjnego zgłaszanego do programów Ministerstwa Sportu i Turystyki. W naborze 2026 dofinansowanie sięgało 60% wydatków kwalifikowanych. Regulamin każdego naboru sprawdzamy razem i przygotowujemy część techniczną wniosku: opis maszyny, parametry, kalkulację."),
        ("Co powinien zawierać opis przedmiotu zamówienia na rolbę?", "Powierzchnię tafli, rodzaj napędu, minimalną szerokość ostrza, pojemność zbiorników wody i śniegu, sposób zrzutu śniegu, wymagania serwisowe (czas reakcji, części w Polsce), gwarancję, szkolenie operatora, dostawę i uruchomienie. Kryteria pozacenowe warto ustawić na 20–30% wagi oferty."),
    ],
    "Dostawa, gwarancja, serwis": [
        ("Jak długo trwa dostawa i uruchomienie?", "Z fabryki 8–16 tygodni od zamówienia; z magazynu dystrybutora 2–4 tygodnie. Uruchomienie 1–2 dni: montaż, kalibracja układu zalewającego, szkolenie operatora, próbna jazda."),
        ("Jaki jest zakres gwarancji Sport Ice?", "Bumblebee 160 i Bronco 248: 24 miesiące lub 2000 motogodzin. Kodiak 348: 36 miesięcy lub 3000 motogodzin, bateria LiFePO4 5 lat. Gwarancja obejmuje wady materiału i wykonania przy normalnej eksploatacji i udokumentowanych przeglądach."),
        ("Co obejmuje serwis rolby?", "Ostrzenie noży co 50–100 godzin pracy, kolcowanie opon co 2–3 sezony, wymianę oleju i filtrów hydraulicznych co sezon, przegląd ślimaków i układu wodnego, diagnostykę elektryki i baterii. Zalecamy przegląd przed sezonem i po sezonie."),
        ("Czy Sport Ice ma serwis w Polsce?", "Tak. Jesteśmy wyłącznym dystrybutorem marki w Polsce i prowadzimy serwis gwarancyjny oraz pogwarancyjny z oryginalnymi częściami. Serwisujemy także rolby innych marek, w tym przeglądy sezonowe."),
        ("Czy mogę zobaczyć maszynę na żywo?", "Tak. Organizujemy prezentację na obiekcie klienta albo na lodowisku referencyjnym. Udostępniamy też filmy producenta i karty techniczne."),
    ],
}

# ------------------------------------------------------------------ JST
JST_STEPS = [
    ("Dobór modelu i kalkulacja", "Ustalamy powierzchnię tafli, liczbę cykli dziennie, warunki hali lub placu i budżet. Dostajesz rekomendację modelu, kartę techniczną i wstępną kalkulację z wariantami wyposażenia."),
    ("Opis przedmiotu zamówienia i wniosek", "Przygotowujemy część techniczną do SWZ lub zapytania ofertowego w trzech klasach powierzchni, proponujemy kryteria pozacenowe i odpowiadamy na pytania wykonawców. Przy naborze MSiT dostarczamy opis i kalkulację do wniosku."),
    ("Dostawa, uruchomienie, szkolenie", "Dostawa 8–16 tygodni z fabryki lub 2–4 tygodnie z magazynu. Uruchomienie 1–2 dni: montaż, kalibracja zalewania, szkolenie operatorów, próbna jazda. Dokumentacja i instrukcja po polsku."),
]
OPZ_CLASSES = [
    ("Klasa A: do 400 m²", "Bumblebee 160", ["napęd elektryczny LiFePO4 48V", "szerokość ostrza min. 1500 mm", "zbiornik wody min. 220 l", "zbiornik śniegu min. 0,5 m³", "masa bez wody do 1100 kg (nośność płyty)"]),
    ("Klasa B: 700–1400 m²", "Bronco 248", ["napęd elektryczny LiFePO4 48V", "szerokość robocza min. 1600 mm", "zbiornik wody min. 450 l", "zbiornik śniegu min. 1,2 m³ z hydraulicznym zrzutem", "wyświetlacz diagnostyczny z kodami błędów"]),
    ("Klasa C: 1500 m² i więcej", "Kodiak 348", ["napęd elektryczny LiFePO4, 4WD", "szerokość ostrza min. 2200 mm", "zbiornik wody na lód min. 1000 l, układ myjący", "zbiornik śniegu min. 3 m³ z hydraulicznym zrzutem", "gwarancja baterii min. 5 lat, szkolenie fabryczne"]),
]
CRITERIA = [
    ("Serwis i wsparcie", [("Autoryzowany serwis na terenie Polski", "15–20%"), ("Czas reakcji serwisu do 48 godzin", "5–10%"), ("Części zamienne z magazynu w Polsce", "5–10%")]),
    ("Jakość i trwałość", [("Gwarancja na maszynę min. 24 miesiące", "5%"), ("Gwarancja na baterię min. 36 miesięcy", "5–10%"), ("Żywotność baterii min. 3000 cykli", "5%")]),
    ("Wdrożenie", [("Termin dostawy do 16 tygodni", "5–10%"), ("Szkolenie operatorów min. 8 godzin na obiekcie", "3–5%"), ("Dokumentacja i instrukcja w języku polskim", "0–5%")]),
    ("Technologia", [("Napęd elektryczny LiFePO4 do hal krytych", "5–15%"), ("Wyświetlacz diagnostyczny z kodami błędów", "0–5%"), ("Hydrauliczny zrzut śniegu (klasy B i C)", "0–5%")]),
]

# ------------------------------------------------------------------ BLOG
POSTS = [
    {
        "slug": "jak-dobrac-rolbe-do-wielkosci-lodowiska",
        "title": "Jak dobrać rolbę do wielkości lodowiska: trzy klasy tafli i cztery pytania",
        "h1": "Jak dobrać rolbę do wielkości lodowiska",
        "desc": "Powierzchnia tafli, liczba przejazdów dziennie, miejsce na zawracanie i nośność płyty. Praktyczny dobór rolby w trzech klasach: do 400 m², 700–1400 m² i 1500–2000+ m².",
        "date": "2026-10-19", "read": "7 min",
        "toc": [("klasy", "Trzy klasy powierzchni"), ("ostrze", "Szerokość ostrza"), ("woda", "Zbiornik wody i liczba przejazdów"), ("manewr", "Miejsce na zawracanie"), ("strefy", "Strefy pośrednie"), ("faq", "Pytania")],
        "body": """
<h2 id="klasy">Trzy klasy powierzchni</h2>
<p>Najprostszy punkt wyjścia to powierzchnia tafli. Producenci rolb projektują maszyny pod konkretne przedziały, a przekroczenie ich w górę kończy się długimi przerwami między sesjami, w dół zaś przepłaceniem za maszynę, której nie wykorzystasz.</p>
<table><thead><tr><th>Tafla</th><th>Typ obiektu</th><th>Klasa maszyny</th><th>Model Sport Ice</th></tr></thead><tbody>
<tr><td>do 400 m²</td><td>lodowisko sezonowe, szkolne, hotelowe</td><td>kompaktowa</td><td>Bumblebee 160</td></tr>
<tr><td>700–1400 m²</td><td>lodowisko klubowe, treningowe, mniejsza hala</td><td>średnia</td><td>Bronco 248</td></tr>
<tr><td>1500–2000+ m²</td><td>tafla NHL lub olimpijska, hala widowiskowa</td><td>pełnowymiarowa</td><td>Kodiak 348</td></tr>
</tbody></table>
<p>Dla porównania: tafla NHL ma 61 × 26 m, czyli 1586 m², a olimpijska 60 × 30 m, czyli 1800 m². Typowe gminne lodowisko sezonowe to 20 × 30 m (600 m²) lub 20 × 40 m (800 m²).</p>

<h2 id="ostrze">Szerokość ostrza</h2>
<p>Szerokość ostrza decyduje o liczbie pasów, jakie maszyna musi przejechać, żeby pokryć taflę. Praktyczna reguła mówi o ostrzu równym 1/4 do 1/3 szerokości tafli. Przy tafli 26 m ostrze 2200 mm daje około 12 pasów z zakładką; ostrze 1524 mm wymagałoby ich około 18, co przy każdym przejeździe wydłuża przerwę o kilka minut.</p>
<ul>
<li>Bumblebee 160: ostrze 1524 mm, kondycjoner 1610 mm.</li>
<li>Bronco 248: ostrze 1524 mm, szerokość robocza 1600 mm.</li>
<li>Kodiak 348: ostrze 2200 mm, kondycjoner 2300 mm.</li>
</ul>

<h2 id="woda">Zbiornik wody i liczba przejazdów</h2>
<p>Drugi parametr to woda. Jedno zalanie tafli zużywa od kilkudziesięciu do kilkuset litrów, zależnie od grubości warstwy i powierzchni. Zbiornik musi wystarczyć na pełny przejazd bez dolewania, inaczej operator przerywa pracę w połowie tafli.</p>
<ul>
<li>228 l w Bumblebee 160 wystarcza na małą taflę.</li>
<li>500 l w Bronco 248 pokrywa lodowisko klubowe na jednym napełnieniu.</li>
<li>Kodiak 348 wozi 1000 l na lód i osobne 160 l do mycia tafli przed zalaniem.</li>
</ul>
<p>Równie ważny jest zbiornik śniegu. Na dużej tafli po treningu hokejowym zbiera się go dużo; Kodiak mieści 3,15 m³ (3,89 m³ po zagęszczeniu), Bronco 1,3 m³, Bumblebee 0,5 m³. Hydrauliczny zrzut w Bronco i Kodiaku skraca opróżnianie do chwili.</p>

<h2 id="manewr">Miejsce na zawracanie</h2>
<p>Rolba musi zawrócić na końcu każdego pasa. Promień skrętu Bumblebee to 2,44 m, Kodiaka 4,5 m. Na tafli 20 × 30 m duża maszyna zostawia niewyrównane łuki w narożnikach, które potem i tak trzeba poprawiać krawędziarką. Sprawdź też bramę wjazdową i miejsce garażowania: Kodiak ma 2300 mm szerokości kondycjonera i 2200 mm wysokości ze złożonym zbiornikiem.</p>
<p>Nośność płyty ma znaczenie przy lodowiskach mobilnych i sezonowych na płycie boiska: Kodiak z wodą waży 4000 kg, Bronco 1875 kg, Bumblebee 1270 kg.</p>

<h2 id="strefy">Strefy pośrednie</h2>
<p>Między klasami są dwie strefy, w których decyduje sposób pracy obiektu, a nie sama powierzchnia:</p>
<ul>
<li><strong>400–700 m²</strong>: przy kilku przejazdach dziennie w sezonie wystarcza Bumblebee, przy pracy od rana do wieczora z zajęciami szkółek i hokeja lepiej sprawdzi się Bronco.</li>
<li><strong>1400–1500 m²</strong>: Bronco poradzi sobie przy umiarkowanej liczbie cykli, ale przy hali z kilkunastoma sesjami dziennie i pełnowymiarowej tafli hokejowej właściwy jest Kodiak.</li>
</ul>
<div class="callout"><b>Skrót:</b> podaj nam powierzchnię tafli, liczbę sesji dziennie, czy obiekt jest kryty oraz szerokość bramy. Na tej podstawie odsyłamy rekomendację modelu i kartę techniczną.</div>
""",
        "faq": [
            ("Czy rolba może być za duża na lodowisko?", "Tak. Zbyt duża maszyna zostawia niewyrównane łuki przy zawracaniu, wymaga szerszej bramy i mocniejszej płyty, a jej cena i masa nie przekładają się na szybszą pracę na małej tafli."),
            ("Co jest ważniejsze: ostrze czy zbiornik wody?", "Na dużej tafli ostrze, bo decyduje o liczbie pasów. Na małej tafli zbiornik wody i promień skrętu, bo maszyna i tak wykonuje niewiele pasów, a musi zawrócić w ciasnym miejscu."),
            ("Czy do lodowiska mobilnego potrzebna jest lżejsza rolba?", "Zwykle tak. Płyta pod lodowiskiem sezonowym ma ograniczoną nośność, dlatego sprawdź masę maszyny z pełnym zbiornikiem wody: Bumblebee 1270 kg, Bronco 1875 kg, Kodiak 4000 kg."),
        ],
    },
    {
        "slug": "rolba-elektryczna-lifepo4-co-warto-wiedziec",
        "title": "Rolba elektryczna z baterią LiFePO4: co warto wiedzieć przed zakupem",
        "h1": "Rolba elektryczna z baterią LiFePO4: co warto wiedzieć",
        "desc": "Dlaczego hale kryte wybierają napęd elektryczny, czym chemia LiFePO4 różni się od innych baterii litowych, jak wygląda ładowanie, zima i gwarancja. Bez marketingu, z liczbami z kart producenta.",
        "date": "2026-10-19", "read": "8 min",
        "toc": [("spaliny", "Spaliny i hałas w hali"), ("chemia", "Czym jest LiFePO4"), ("ladowanie", "Ładowanie i dzień pracy"), ("zima", "Mróz i obiekty otwarte"), ("koszty", "Koszty eksploatacji"), ("gwarancja", "Gwarancja i żywotność"), ("faq", "Pytania")],
        "body": """
<h2 id="spaliny">Spaliny i hałas w hali</h2>
<p>Silnik spalinowy w zamkniętej hali emituje tlenek węgla, tlenki azotu i cząstki stałe. Obiekt musi mieć wydajną wentylację i często monitoring CO, a przerwy na wymianę powietrza wydłużają czas między sesjami. Rolba elektryczna nie ma tego problemu: nie emituje spalin, więc może pracować w hali bez instalacji odprowadzającej.</p>
<p>Druga różnica to hałas. Maszyna elektryczna pracuje w zakresie około 65–75 dB, spalinowa 85–95 dB. W praktyce oznacza to, że trener może prowadzić rozmowę przy bandzie w trakcie zalewania, a maszyna nie przeszkadza widzom.</p>

<h2 id="chemia">Czym jest LiFePO4</h2>
<p>LiFePO4 (LFP) to bateria litowo-żelazowo-fosforanowa. W porównaniu z popularnymi ogniwami litowo-jonowymi z kobaltem jest stabilniejsza termicznie, nie zawiera kobaltu i wytrzymuje więcej cykli ładowania. Producent Sport Ice deklaruje dla baterii Ice Edgera ponad 4500 cykli przy rozładowaniu do 85%; przy jednym ładowaniu dziennie w sezonie to kilkanaście lat pracy.</p>
<p>Każda bateria Sport Ice ma system zarządzania BMS, który pilnuje napięcia ogniw, temperatury i prądu ładowania. W Bronco i Kodiaku dane baterii trafiają na wyświetlacz Topcon IP67 razem z kodami diagnostycznymi sterownika AC, więc operator widzi zasięg i ewentualne błędy bez laptopa serwisowego.</p>
<table><thead><tr><th>Model</th><th>Bateria</th><th>Ładowarka</th></tr></thead><tbody>
<tr><td>Bumblebee 160</td><td>48V LiFePO4 200 Ah</td><td>48V smart charger, 110 / 220 V</td></tr>
<tr><td>Bronco 248</td><td>48V LiFePO4 230 Ah</td><td>48V smart charger, 110 / 220 V</td></tr>
<tr><td>Kodiak 348</td><td>80V LiFePO4 460 Ah (opcje 280 i 560 Ah)</td><td>48/80V HF smart charger 8,96 kWh</td></tr>
<tr><td>Ice Edger</td><td>48V LFP</td><td>110 / 220 / 380 V, 50 / 60 Hz</td></tr>
</tbody></table>

<h2 id="ladowanie">Ładowanie i dzień pracy</h2>
<p>Typowe lodowisko sezonowe wykonuje kilka do kilkunastu zalań dziennie. Przy takim rytmie wystarcza ładowanie nocne ze zwykłego gniazda; ładowarka Bumblebee i Bronco pracuje z sieci 110 lub 220 V. Hale z kilkunastoma sesjami dziennie powinny zaplanować doładowanie w przerwie południowej albo rozważyć większą baterię (Kodiak: 560 Ah) lub drugą maszynę.</p>
<p>Zasada, którą stosujemy przy doborze: policz łączny czas pracy maszyny w najdłuższym dniu sezonu i dodaj 30% zapasu. Jeżeli wynik mieści się w pojemności baterii, ładowanie nocne wystarczy.</p>

<h2 id="zima">Mróz i obiekty otwarte</h2>
<p>Ogniwa litowe tracą część pojemności w niskich temperaturach, zauważalnie poniżej -10 °C. Dla hali krytej nie ma to znaczenia. Na lodowisku otwartym w mroźne dni warto garażować maszynę w ogrzewanym pomieszczeniu i ładować ją tam. Dla obiektów otwartych o dużym obciążeniu Bronco 248 i Kodiak 348 są dostępne również w wersji z silnikiem LPG lub benzynowym.</p>

<h2 id="koszty">Koszty eksploatacji</h2>
<p>Napęd elektryczny eliminuje paliwo, olej silnikowy, filtry, świece i magazyn gazu. Zostają elementy wspólne dla każdej rolby: noże, opony, olej i filtry hydrauliczne. Orientacyjnie jedno zalanie tafli 36 × 18 m kosztuje w energii elektrycznej kilka złotych, a w LPG kilkanaście. Przy kilku zalaniach dziennie przez sezon różnica w kosztach energii i serwisu sięga po kilku latach kilkudziesięciu tysięcy złotych na korzyść napędu elektrycznego. Dokładną kalkulację dla Twojego obiektu przygotujemy na podstawie liczby zalań i taryfy energii.</p>

<h2 id="gwarancja">Gwarancja i żywotność</h2>
<p>Bateria LiFePO4 w Kodiaku 348 ma pięcioletnią gwarancję producenta. Gwarancja na maszynę to 24 miesiące lub 2000 motogodzin dla Bumblebee i Bronco oraz 36 miesięcy lub 3000 motogodzin dla Kodiaka. Warunkiem jest normalna eksploatacja i udokumentowane przeglądy; producent zastrzega sobie prawo wglądu w historię serwisową.</p>
<div class="callout"><b>W przetargu:</b> wpisz do kryteriów pozacenowych gwarancję na baterię (min. 36 miesięcy) i żywotność ogniw (min. 3000 cykli). To odróżnia LiFePO4 od tańszych rozwiązań i chroni przed wymianą baterii po trzech sezonach.</div>
""",
        "faq": [
            ("Czy rolba elektryczna wystarczy na cały dzień pracy?", "Na lodowisku sezonowym z kilkoma zalaniami dziennie tak, z ładowaniem nocnym. W hali z kilkunastoma sesjami zaplanuj doładowanie w ciągu dnia lub większą baterię."),
            ("Czy LiFePO4 wymaga specjalnego ładowania?", "Nie. Ładowarka jest w zestawie i pracuje z sieci 110 lub 220 V (Ice Edger także 380 V). BMS pilnuje parametrów ładowania."),
            ("Czy bateria wytrzyma mróz?", "Poniżej -10 °C ogniwa litowe tracą część pojemności. Na obiekcie otwartym garażuj i ładuj maszynę w ogrzewanym pomieszczeniu; w hali krytej problem nie występuje."),
        ],
    },
    {
        "slug": "przetarg-na-rolbe-opz-i-kryteria-pozacenowe",
        "title": "Przetarg na rolbę: jak napisać OPZ i kryteria pozacenowe, żeby nie kupić najtańszej maszyny",
        "h1": "Przetarg na rolbę: OPZ i kryteria pozacenowe",
        "desc": "Co wpisać do opisu przedmiotu zamówienia na rolbę, jak podzielić wymagania na trzy klasy powierzchni i jakie kryteria pozacenowe chronią samorząd przed zakupem maszyny bez serwisu.",
        "date": "2026-10-19", "read": "6 min",
        "toc": [("opz", "Co zawiera dobry OPZ"), ("klasy", "Wymagania w trzech klasach"), ("kryteria", "Kryteria pozacenowe"), ("bledy", "Najczęstsze błędy"), ("faq", "Pytania")],
        "body": """
<h2 id="opz">Co zawiera dobry opis przedmiotu zamówienia</h2>
<p>Opis przedmiotu zamówienia na rolbę powinien opisywać potrzebę obiektu, a nie konkretny model. Dzięki temu postępowanie jest odporne na zarzut ograniczenia konkurencji, a jednocześnie wyklucza maszyny, które nie poradzą sobie z taflą.</p>
<ol>
<li><strong>Powierzchnia i typ tafli</strong>: wymiary w metrach, obiekt kryty lub otwarty, sezonowy lub całoroczny.</li>
<li><strong>Napęd</strong>: elektryczny z baterią litową (dla hal krytych) albo dopuszczenie LPG/benzyny dla obiektów otwartych.</li>
<li><strong>Parametry robocze</strong>: minimalna szerokość ostrza, pojemność zbiornika wody i śniegu, sposób zrzutu śniegu, prędkość robocza.</li>
<li><strong>Diagnostyka</strong>: wyświetlacz z kodami błędów i licznikiem motogodzin.</li>
<li><strong>Serwis</strong>: autoryzowany serwis w Polsce, czas reakcji, dostępność części.</li>
<li><strong>Gwarancja</strong>: osobno na maszynę i na baterię.</li>
<li><strong>Wdrożenie</strong>: dostawa, uruchomienie, szkolenie operatorów na obiekcie, dokumentacja po polsku.</li>
</ol>

<h2 id="klasy">Wymagania w trzech klasach</h2>
<table><thead><tr><th>Klasa</th><th>Tafla</th><th>Minimalne parametry</th></tr></thead><tbody>
<tr><td>A</td><td>do 400 m²</td><td>ostrze min. 1500 mm, woda min. 220 l, śnieg min. 0,5 m³, masa bez wody do 1100 kg</td></tr>
<tr><td>B</td><td>700–1400 m²</td><td>szerokość robocza min. 1600 mm, woda min. 450 l, śnieg min. 1,2 m³ z hydraulicznym zrzutem</td></tr>
<tr><td>C</td><td>1500 m² i więcej</td><td>ostrze min. 2200 mm, 4WD, woda na lód min. 1000 l i układ myjący, śnieg min. 3 m³, gwarancja baterii min. 5 lat</td></tr>
</tbody></table>
<p>Wartości minimalne ustaw nieco poniżej parametrów maszyny, którą uznajesz za właściwą, żeby nie zamknąć drogi równoważnym rozwiązaniom. Gotowe wzory opisu dla każdej klasy wysyłamy na życzenie.</p>

<h2 id="kryteria">Kryteria pozacenowe</h2>
<p>Przy najniższej cenie jako jedynym kryterium ryzykujesz maszynę bez serwisu w Polsce i z baterią bez gwarancji. Dobrą praktyką jest 20–30% wagi dla kryteriów pozacenowych:</p>
<table><thead><tr><th>Kryterium</th><th>Proponowana waga</th></tr></thead><tbody>
<tr><td>Autoryzowany serwis na terenie Polski</td><td>15–20%</td></tr>
<tr><td>Czas reakcji serwisu do 48 godzin</td><td>5–10%</td></tr>
<tr><td>Części zamienne z magazynu w Polsce</td><td>5–10%</td></tr>
<tr><td>Gwarancja na baterię min. 36 miesięcy</td><td>5–10%</td></tr>
<tr><td>Napęd elektryczny do hal krytych</td><td>5–15%</td></tr>
<tr><td>Termin dostawy do 16 tygodni</td><td>5–10%</td></tr>
<tr><td>Szkolenie operatorów min. 8 godzin</td><td>3–5%</td></tr>
</tbody></table>

<h2 id="bledy">Najczęstsze błędy</h2>
<ul>
<li>Kopiowanie karty katalogowej jednego producenta do OPZ zamiast opisu potrzeby.</li>
<li>Brak wymagania serwisu w Polsce, przez co naprawa gwarancyjna oznacza tygodnie przestoju.</li>
<li>Jedna gwarancja na całość zamiast osobnej na baterię.</li>
<li>Pominięcie szkolenia operatorów i instrukcji w języku polskim.</li>
<li>Brak sprawdzenia bramy wjazdowej, miejsca garażowania i nośności płyty.</li>
</ul>
<div class="callout"><b>Pomoc przy postępowaniu:</b> przygotowujemy część techniczną OPZ, odpowiadamy na pytania wykonawców w trakcie postępowania i dostarczamy dokumenty do wniosku o dofinansowanie.</div>
""",
        "faq": [
            ("Czy mogę wpisać do OPZ konkretny model rolby?", "Bezpieczniej opisać parametry minimalne i dopuścić rozwiązania równoważne. Konkretny model możesz podać jako przykład spełniający wymagania."),
            ("Jaką wagę dać kryteriom pozacenowym?", "W praktyce 20–30%. Najważniejsze są serwis w Polsce, gwarancja na baterię i termin dostawy."),
            ("Czy dofinansowanie MSiT obejmuje rolbę?", "Zakup rolby może być częścią zadania inwestycyjnego zgłaszanego do programów MSiT. Regulamin każdego naboru trzeba sprawdzić; pomagamy w części technicznej wniosku."),
        ],
    },
    {
        "slug": "serwis-rolby-noze-opony-bateria",
        "title": "Serwis rolby: noże, opony, hydraulika i bateria. Harmonogram na sezon",
        "h1": "Serwis rolby: harmonogram na sezon",
        "desc": "Co i jak często serwisować w rolbie: ostrzenie noży co 50–100 godzin, kolcowanie opon co 2–3 sezony, olej i filtry hydrauliczne co sezon, diagnostyka baterii LiFePO4. Lista kontrolna przed sezonem i po sezonie.",
        "date": "2026-10-19", "read": "6 min",
        "toc": [("noze", "Noże"), ("opony", "Opony i kolce"), ("hydraulika", "Hydraulika"), ("bateria", "Bateria i elektryka"), ("sezon", "Przed sezonem i po sezonie"), ("faq", "Pytania")],
        "body": """
<h2 id="noze">Noże</h2>
<p>Nóż skrawający to element, który najszybciej traci właściwości. Tępe ostrze nie zdejmuje równej warstwy, zostawia smugi i zmusza operatora do mocniejszego docisku, co obciąża hydraulikę. Ostrzenie planuj co 50–100 godzin pracy, czyli przy lodowisku sezonowym 3–4 razy w sezonie. Warto mieć drugie ostrze w zapasie i wymieniać je na obiekcie, a ostrzenie zlecać w międzyczasie.</p>

<h2 id="opony">Opony i kolce</h2>
<p>Rolba jeździ na oponach z kolcami z węglika wolframu. Kolce zużywają się stopniowo i po 2–3 sezonach maszyna zaczyna ślizgać się przy ruszaniu i w zakrętach. Kolcowanie wykonuje się w serwisie; przy okazji sprawdza się ciśnienie i stan bieżnika. Zapasowe koło kolcowane jest dostępne jako opcja do każdego modelu.</p>

<h2 id="hydraulika">Hydraulika</h2>
<p>Układ hydrauliczny napędza belkę ostrza, ślimaki i w większych modelach wywrót zbiornika śniegu. Raz w sezonie wymienia się olej i filtr powrotny (10 µm), sprawdza szczelność przewodów i działanie zaworów. Pasywny wymiennik ciepła w maszynach Sport Ice, czyli zbiornik oleju otaczający pionowy ślimak, utrzymuje temperaturę oleju bez dodatkowej chłodnicy, ale nie zwalnia z wymiany.</p>

<h2 id="bateria">Bateria i elektryka</h2>
<p>Bateria LiFePO4 nie wymaga obsługi w sensie uzupełniania elektrolitu, ale wymaga diagnostyki: odczytu stanu ogniw z BMS, sprawdzenia złączy i przewodów oraz ładowarki. W Bronco i Kodiaku wyświetlacz Topcon pokazuje parametry baterii i kody błędów sterownika AC, więc część kontroli operator wykonuje sam. Złącza Deutsch i wiązki w peszlach ograniczają korozję, ale po sezonie warto je obejrzeć.</p>

<h2 id="sezon">Przed sezonem i po sezonie</h2>
<table><thead><tr><th>Kiedy</th><th>Zakres</th></tr></thead><tbody>
<tr><td>Przed sezonem</td><td>ostrze naostrzone lub nowe, kolce, ciśnienie opon, olej i filtr hydrauliczny, próba zalewania, odczyt BMS, kalibracja układu wodnego, test hamulców i oświetlenia</td></tr>
<tr><td>W sezonie</td><td>ostrzenie co 50–100 h, czyszczenie zbiornika śniegu i ręcznika, kontrola szczelności, ładowanie nocne</td></tr>
<tr><td>Po sezonie</td><td>mycie i osuszenie, naładowanie baterii do poziomu magazynowego wg zaleceń producenta, przegląd złączy, zabezpieczenie na przechowanie w suchym pomieszczeniu</td></tr>
</tbody></table>
<div class="callout"><b>Serwis w Polsce:</b> prowadzimy przeglądy sezonowe, ostrzenie, kolcowanie i diagnostykę baterii dla maszyn Sport Ice oraz przeglądy rolb innych marek. Części oryginalne zamawiamy u producenta i trzymamy najczęściej potrzebne pozycje na miejscu.</div>
""",
        "faq": [
            ("Jak często ostrzyć nóż rolby?", "Co 50–100 godzin pracy. Przy lodowisku sezonowym oznacza to 3–4 ostrzenia w sezonie; warto mieć zapasowe ostrze."),
            ("Czy baterię LiFePO4 trzeba serwisować?", "Nie wymaga obsługi elektrolitu, ale raz w sezonie warto odczytać stan ogniw z BMS i sprawdzić złącza oraz ładowarkę."),
            ("Jak przechowywać rolbę po sezonie?", "Umytą i osuszoną, w suchym pomieszczeniu, z baterią naładowaną do poziomu magazynowego zalecanego przez producenta."),
        ],
    },
]

# Poradnik (istniejący adres do-czego-sluzy-rolba.html) — treść z 10.05.2026, uporządkowana
GUIDE = {
    "slug": "do-czego-sluzy-rolba",
    "title": "Do czego służy rolba i jak działa maszyna do czyszczenia lodu",
    "h1": "Do czego służy rolba i jak działa maszyna do czyszczenia lodu?",
    "desc": "Rolba skrawa zniszczoną warstwę lodu, zbiera śnieg, myje taflę i nakłada cienką warstwę wody. Proste wyjaśnienie działania, kiedy wyjeżdżać na taflę i jak dobrać maszynę do obiektu.",
    "date": "2026-05-10", "updated": "2026-10-19", "read": "6 min",
    "toc": [("po-co", "Po co używa się rolby"), ("jak-dziala", "Jak działa"), ("kiedy", "Kiedy wyjechać na taflę"), ("dobor", "Jak dobrać rolbę"), ("naped", "Elektryczna czy spalinowa"), ("bledy", "Błędy przy zakupie"), ("faq", "Pytania")],
    "body": """
<p class="lead">Rolba nie jest dodatkiem do lodowiska. To maszyna, która decyduje o jakości tafli, bezpieczeństwie jazdy i tempie pracy obiektu. Poniżej proste wyjaśnienie bez technicznego nadęcia.</p>
<div class="callout"><b>W skrócie:</b> rolba skrawa zniszczoną warstwę lodu, zbiera śnieg, czyści taflę i nakłada cienką warstwę wody. Po chwili woda zamarza i lodowisko znów jest równe, szybkie i bezpieczne.</div>

<h2 id="po-co">Po co używa się rolby?</h2>
<p>Podczas jazdy łyżwy tną taflę. Na lodzie pojawiają się rysy, koleiny, śnieg lodowy i miejscowe nierówności. Im większy ruch na obiekcie, tym szybciej tafla traci jakość.</p>
<p>Rolba przywraca powierzchnię do stanu użytkowego. Lodowisko wygląda lepiej, ale ważniejsze jest co innego: użytkownicy jeżdżą po równym lodzie, a operator utrzymuje przewidywalny rytm pracy obiektu.</p>

<h2 id="jak-dziala">Jak działa maszyna do czyszczenia lodu?</h2>
<ol>
<li><strong>Skrawanie lodu.</strong> Nóż roboczy usuwa cienką, uszkodzoną warstwę tafli. Ten etap niweluje rysy i koleiny.</li>
<li><strong>Zbieranie śniegu lodowego.</strong> Ślimak poziomy zgarnia wióry do środka, ślimak pionowy wyrzuca je do zbiornika. Tafla nie zostaje zasypana resztkami po skrawaniu.</li>
<li><strong>Mycie powierzchni.</strong> Układ wodny wypłukuje drobne zabrudzenia i przygotowuje lód pod nową warstwę.</li>
<li><strong>Zalewanie.</strong> Woda jest rozprowadzana równomiernie ręcznikiem z tkaniny. Po zamarznięciu tworzy gładką taflę gotową do kolejnej sesji.</li>
</ol>

<h2 id="kiedy">Kiedy trzeba wyjechać rolbą na taflę?</h2>
<p>Najczęściej po każdej intensywnej sesji publicznej, po treningu hokejowym, po zajęciach szkółki łyżwiarskiej albo wtedy, gdy tafla jest widocznie zarysowana. Na małym lodowisku sezonowym cykl bywa krótszy i prostszy. W dużej hali rolba pracuje według stałego harmonogramu, często co godzinę.</p>

<h2 id="dobor">Jak dobrać rolbę do obiektu?</h2>
<p>Najważniejsze są: wielkość tafli, liczba cykli dziennie, szerokość przejazdów, miejsce do zawracania, typ obiektu i dostęp do serwisu. Nie każda gmina potrzebuje największej maszyny. Za mała maszyna też będzie problemem, bo wydłuży przerwy między sesjami.</p>
<table><thead><tr><th>Obiekt</th><th>Na co patrzeć</th><th>Kierunek wyboru</th></tr></thead><tbody>
<tr><td>Małe lodowisko sezonowe</td><td>zwrotność, prosta obsługa, mały promień skrętu</td><td>model kompaktowy, klasa Bumblebee 160</td></tr>
<tr><td>Lodowisko miejskie lub klubowe</td><td>regularne cykle, większa pojemność wody i śniegu</td><td>model średni, klasa Bronco 248</td></tr>
<tr><td>Duża hala lodowa</td><td>szerokość robocza, bateria, hydraulika, komfort operatora</td><td>model pełnowymiarowy, klasa Kodiak 348</td></tr>
</tbody></table>
<p>Szczegółowy dobór z liczbami opisaliśmy w artykule <a href="/blog/jak-dobrac-rolbe-do-wielkosci-lodowiska.html">Jak dobrać rolbę do wielkości lodowiska</a>.</p>

<h2 id="naped">Rolba elektryczna czy spalinowa?</h2>
<p>Do obiektów krytych najczęściej wybiera się maszynę elektryczną: brak spalin w hali, cichsza praca i niższe koszty codziennej obsługi. Przy obiektach otwartych decyzja zależy od infrastruktury, budżetu i sposobu pracy lodowiska. Sport Ice stawia na napęd LiFePO4, a dla obiektów otwartych oferuje w Bronco i Kodiaku także silnik LPG lub benzynowy.</p>

<h2 id="bledy">Najczęstsze błędy przy zakupie rolby</h2>
<ul>
<li>wybór maszyny tylko po cenie, bez sprawdzenia cyklu pracy,</li>
<li>brak miejsca na serwis i przechowywanie maszyny,</li>
<li>pominięcie szkolenia operatorów,</li>
<li>niedopasowanie zbiorników do wielkości tafli,</li>
<li>brak planu na noże, części, baterię i przeglądy.</li>
</ul>
""",
    "faq": [
        ("Do czego służy rolba?", "Rolba służy do pielęgnacji tafli lodu. Skrawa zniszczoną górną warstwę lodu, zbiera śnieg lodowy, czyści powierzchnię i rozprowadza cienką warstwę wody, która po zamarznięciu tworzy gładką taflę."),
        ("Czy małe lodowisko też potrzebuje rolby?", "Tak, jeśli obiekt ma działać regularnie i bezpiecznie. Na mniejszych lodowiskach używa się kompaktowej maszyny o mniejszym promieniu skrętu i zbiornikach dopasowanych do krótszych cykli pracy."),
        ("Czy rolba elektryczna nadaje się do hali?", "Tak. Rolba elektryczna jest szczególnie praktyczna w obiektach krytych, bo nie emituje spalin, jest cichsza i ma niższe koszty codziennej eksploatacji niż maszyna spalinowa."),
    ],
}
