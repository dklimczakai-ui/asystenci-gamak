# Kryteria radaru przetargow GAMAK

## Aktualizacja jakości — 2026-09-06

Poniższe reguły mają pierwszeństwo przed historycznymi opisami v0.3:

- BZP obejmuje roboty, dostawy i usługi (`Works`, `Delivery`, `Services`).
- Nazwy produktów uwzględniają m.in. `padla`, `rolby`, `rolbę`, `lodowisku`.
  Warianty z polskimi znakami i bez nich oraz zawarte w sobie frazy nie nabijają
  wielokrotnie punktów za ten sam sygnał.
- Jednoznaczny padel/rolba/lodowisko w tytule, bez negatywnego kontekstu, ma
  co najmniej 55 punktów. To próg do sprawdzenia przez człowieka, nie dowód
  spełnienia warunków ani opłacalności.
- Materiał oceniamy w kontekście produktu: trawa w padlu lub inna nawierzchnia
  w zamówieniu obejmującym lodowisko nie oznacza odrzucenia całego zamówienia.
  Takie trafienie dostaje `CHECK` i wymaga rozdzielenia zakresu.
- Jednoczesny sygnał PP/modułów i wykluczonej nawierzchni oznacza sprawdzenie
  części zamówienia (`CHECK`). Sama obca nawierzchnia w zakresie NS Pro nadal
  daje `NO-GO`. Ogłoszenia po terminie dostają najpierw `ARCHIVE`.
- Ręczna decyzja właściciela jest zachowana przy ponownym imporcie. Nowa
  rekomendacja automatu pozostaje w danych źródłowych jako osobna informacja.
- Odczyt PFU rozdziela treść i nazwy plików. Pokazuje liczbę dokumentów z tekstem,
  niepełny odczyt i fragmenty z nazwą źródła. Słowo w dokumencie jest sygnałem
  do potwierdzenia, nie samodzielną podstawą ostatecznego GO/NO-GO.

Walidacja: `python -m pytest projekty/autofirma/przetargi/tests/test_radar_quality.py -q`.
Testy używają danych syntetycznych. Nie mamy jeszcze oznaczonego zbioru
pozwalającego wiarygodnie policzyć precyzję i odsetek pominiętych okazji.

## Synteza zespolu

CEO: radar ma budowac fundament sprzedazy do sierpnia 2026. Najwazniejsze sa
postepowania, ktore moga dac referencje, lead do relacji z JST albo realna
sprzedaz infrastruktury sportowej.

CSO: priorytet maja ogloszenia, gdzie mozna szybko ocenic GO/NO-GO i wykonac
akcje sprzedazowa. Samo CPV `45000000-7` jest zbyt szerokie, wiec musi byc
wspierane slowami z branzy sportowej.

Wiesiek: filtr techniczny to typy obiektow i dokumentow: lodowiska, boiska 2w1,
3w1, modernizacje, PFU, projektuj-wybuduj, nawierzchnie polipropylenowe,
rolby i wyposazenie.

## Kategorie

1. `lodowiska` - najwyzszy priorytet.
2. `padel` - wysoki priorytet ze wzgledu na Padel Raze i referencje.
3. `nawierzchnie_sportowe` - wysoki priorytet dla NS Pro, Stilmat i boisk.
4. `pfu_i_projektuj_wybuduj` - srednio-wysoki priorytet, bo moze uruchamiac Wieska.
5. `rentale_i_wyposazenie` - sredni priorytet, raczej szybkie oferty niz duze kontrakty.

## Czerwone flagi

Radar obniza score dla tematow drogowych, kanalizacji, wodociagow, odpadow,
cateringu, ochrony przyrody i ogolnego zarzadzania projektem. Te slowa czesto
wystepuja przy ogolnych CPV budowlanych, ale zwykle nie sa zakresem GAMAK.

PFU i formula "zaprojektuj-wybuduj" przechodza tylko wtedy, gdy ogloszenie ma
kontekst sportowy, rekreacyjny, boiskowy, lodowiskowy albo padelowy. Samo PFU
bez sportu to za szeroki sygnal.

Od v0.3 radar dodatkowo obniża mocno priorytet, jeżeli jedynym dopasowaniem jest
PFU/projektowanie, a ogłoszenie ma czerwony kontekst: drogi, ścieżki rowerowe,
kolej/dworzec, transport autobusowy, kopalnia albo podobny zakres spoza GAMAK.

## Filtr nawierzchni

GAMAK/NS Pro interesuja przede wszystkim nawierzchnie polipropylenowe i modulowe.
Radar oznacza je jako dopasowanie i dodaje punkty.

Jesli w ogloszeniu okreslono sztuczna trawe, poliuretan, EPDM, tartan albo maczke
ceglana, radar pokazuje czerwony znacznik "Odrzucic: okreslono inna nawierzchnie",
obniza score i ustawia akcje na odrzucenie albo szybka weryfikacje, czy zakres ma
cos poza sama nawierzchnia.

Jesli pojawia sie tylko ogolne okreslenie "nawierzchnia syntetyczna" albo
"nawierzchnia bezpieczna", radar daje znacznik ostroznosci, bo trzeba sprawdzic SWZ.

## Decyzja po trafieniu

- `GO` - wysoki score i potwierdzona nawierzchnia polipropylenowa/modułowa.
- `CHECK` - wysoki priorytet albo segment strategiczny; sprawdzić SWZ, zakres i warunki udziału.
- `WATCH` - trafienie powyżej progu, ale bez jednoznacznego sygnału GO.
- `NO-GO` - określono inną nawierzchnię: sztuczna trawa, poliuretan, EPDM, tartan albo mączka.
- `ARCHIVE` - termin składania ofert już minął; zostaje do nauki i analizy rynku.

Progi pomocnicze:

- `80+` - pilnie sprawdzić SWZ i zrobić GO/NO-GO.
- `55-79` - sprawdzić warunki udziału i zakres.
- `30-54` - obserwować lub zostawić do przeglądu tygodniowego.
- `<30` - szum.
