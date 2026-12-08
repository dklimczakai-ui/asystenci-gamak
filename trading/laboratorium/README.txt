LABORATORIUM STRATEGII + JEV OBSERVER, 03.10.2026

Panel: PANEL.html. Dzialajacy skaner pozostaje w ../skaner-local.
START.cmd uruchamia obserwator lokalny w tle. STATUS.cmd sprawdza proces
i wiek statusu. STOP.cmd zatrzymuje tylko obserwator. REFRESH_LAB.cmd pobiera
nowy zestaw danych i uruchamia porownanie. TESTS.cmd uruchamia testy.
Programy pracuja podczas dzialania komputera; po restarcie uruchom START.cmd.

Pierwszy eksperyment: 5 istniejacych hipotez x 3 z gory ustalone zestawy
parametrow, 4 kontrakty Gate USDT, swiece 4h, 175 dni plus 240 swiec rozgrzewki.
Podzial wspolnego czasu: 60% trening, 20% walidacja, 20% holdout.
Parametry wybierane tylko na treningu. Warunki awansu: min. 30 transakcji
treningowych i 20 walidacyjnych, dodatnia srednia R i PF >= 1.2 w obu;
walidacja ze zwiekszonym poslizgiem ma min. 20 transakcji i dodatni wynik.
Holdout jest liczony tylko finalistom po zapisaniu selection_before_holdout.json.
Te same progi 20 transakcji / PF / stress obowiazuja na holdout.
To przesiew badawczy, nie test istotnosci statystycznej. Brak automatycznego
awansu do prawdziwych zlecen. Wyniki wszystkich prob sa zachowane w runs/.
Nie poprawiaj parametrow po odczytaniu holdout. Nowe hipotezy wymagaja nowego,
nieogladanego okresu. Codzienne powtarzanie nie daje niezaleznych dowodow.

Koszty: zalozenie 6 pb taker za strone, 3 pb niekorzystnego poslizgu za strone;
stress: 10 pb poslizgu. To jawne zalozenia, nie odczyt prywatnej taryfy konta.
Rzeczywiste publiczne stawki funding Gate (ograniczenie historii 180 dni).
Kwota funding szacowana cena otwarcia swiecy 4h zamiast mark price w chwili
rozliczenia. Przy nieznanej chwili wyjscia intrabar mozliwy debit uwzgledniany,
niepewny credit pomijany. SL wygrywa z TP w tej samej swiecy; luka przez SL
rozliczana po open; luka ponad target dostaje tylko target. Ceny i fill sa
symulacja OHLCV, bez order book, kolejek, likwidacji, ograniczen tick/lot.
Suma R jest suma niezaleznych transakcji, nie procentowym zwrotem portfela.
DD dotyczy zamknietych transakcji i zaczyna sie od zera; to nie drawdown MTM.
Jedna pozycja per symbol/strategia; brak wspolnego limitu kapitalu.

JEV
Domyslnie API wylaczone: tylko oryginalne snapshoty NOWYCH sygnalow paper.
Klucz zapisz samodzielnie w C:\Users\klimc\.config\trading\typesafe.key
(poza repozytorium), jedna linia, bez cudzyslowow. Nie wklejaj do czatu.
Nastepnie uruchom START_JEV_API.cmd: jawnie wlacza platne oceny TypeSafe.
Model przypiety do jev-1.13.0; limit 100 prob/dobe UTC, payload do 12 KB,
timeout 25 s, brak automatycznych ponowien po niepewnej odpowiedzi.
To limit wywolan, nie gwarantowany limit USD; taryfa dostawcy moze sie zmienic.
Nie wysylamy kluczy gieldowych, wyniku transakcji, MFE ani pozniejszych danych.
Oceny do 180 s od sygnalu. Starsze sygnaly nie sa oceniane retrospektywnie.
Porownanie matched baseline vs Jev accept jest obserwacyjne po powstaniu
sygnalu, z opoznieniem. Uzywa cen i kosztow starego paper trackera; nie dowodzi
mozliwej do wykonania poprawy egzekucji. Confidence Jev nie jest win rate.
Klucz jest czytany tylko gdy API zostalo jawnie wlaczone. API nie ma dostepu
do zlecen. Model/prompt hash oraz pelne odpowiedzi strukturalne sa w stanie.

Pierwszy wynik: brak finalistow. Breakout volume mial +8.8683 R / n=34
w walidacji, ale -20.5935 R / n=82 w treningu. Holdout pozostal nieotwarty.
Stare laboratorium skaner/strategy_backtest_lab.py pozostaje archiwalne:
uzywa go drugi stary skrypt. Do nowych badan uzywaj tego katalogu.

Wymagania: Python 3.12, numpy, pandas, requests (obecne w lokalnym Pythonie).
Walidacja: python -B -m unittest -v test_lab. Dane sa publiczne, bez kluczy.
Zrodla: https://docs.typesafe.ai/api
https://www.gate.com/docs/developers/apiv4/en/futures/
Inspiracje: https://x.com/milesdeutscher/status/2104937986869567565
https://x.com/milesdeutscher/status/2101601508714496026

Rollback: STOP.cmd. Laboratorium ma osobny proces i katalog; skaner nie
wymaga restartu ani cofania kodu. Kopia dokumentacji sprzed wdrozenia jest
w ../backup/laboratorium_20261003_<czas>/.

ZESTAW CC (11.11.2026)
python -B lab.py run --zestaw cc  — hipotezy Chart Champions (cc_strategies.py),
sygnal (kierunek, stop strukturalny), siatka CC_GRID, wynik w latest_cc.json.
Cechy z ../narzedzia/cc_snapshot (ten sam kod co snapshot @cctrader, bez lookahead).
Hipotezy rejestrowane z gory w ../dane/strategie/. Testy: python -B -m unittest test_cc_lab.
Pierwszy run (H-CC-SEQ-1 Sequence): brak finalistow, wszystkie proby treningowe ujemne.
Dluga historia: python -B bybit_fetch.py --start 2022-01-01 --end-ts <koniec_s>
potem lab.py run --dataset data/bybit_<start>_<end> --zestaw cc. Okres nie moze
nakladac sie na okres juz uzyty dla tej samej hipotezy.
H-CC-SEQ-2 (Bybit 01.2022-05.2026): Sequence 9 obalony (n~265), 13 bez przewagi.

ORDER FLOW (11.11.2026)
of_archiwum.py: archiwum transakcji Bybit -> data/of/<SYM>/<dzien>.parquet (1m: delta,
duze zlecenia agresora) + oi_5m.parquet. OF_STATUS.cmd = postep, OF_START.cmd = wznowienie.
Testy: python -B -m unittest test_of. Orderbook/DOM nie ma w archiwum (tylko na zywo).

SETUP CC NA ORDER FLOW (11.11.2026)
cc_setup.py: H-CC-SETUP-1 (../dane/strategie/2026-11-11_HIPOTEZA_cc_setup.md).
Uruchomienie dopiero po kompletnym archiwum: python -B cc_setup.py
Wynik w runs/setup_<id>/ (preregistered.json, selection_before_holdout.json, report.json).
Testy: python -B -m pytest -q test_cc_setup.py
