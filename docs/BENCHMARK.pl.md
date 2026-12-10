# GyraCore Primer Design — benchmark na parach PrimerBank (mysz)

Wersja angielska: `BENCHMARK.md`. Skrypty i surowe wyniki: `bench/`.

Wersja programu: 1.37.0 (indeks danych przebudowany z poprawką struktury egzonów z 1.36.1).
Data: 2026-11-24. Organizm: *Mus musculus*, RefSeq GRCm39 (anotacja RS_2024_02), lokalny
indeks transkryptów i baza BLAST zbudowane przez program („Dane i bazy”).
Profil: **restrykcyjny**, bez kontroli SNP, bez sondy, detekcja qPCR.

## Po co ten benchmark

Większość programów do projektowania starterów nie publikuje żadnego sprawdzenia swoich
reguł na wynikach doświadczeń. PrimerBank [28] to publiczna baza par starterów qPCR dla myszy
i człowieka; wiele z nich sprawdzono doświadczalnie. Dla każdej sprawdzonej pary strona
wyniku w PrimerBank pokazuje, czy zsekwencjonowany produkt PCR pochodził z oczekiwanego genu
(„Match position of the expected sequence … 1 of N”). To niezależna ocena pary: **sukces**
(produkt to oczekiwany gen) albo **porażka** (nie jest). Tę ocenę trzeba czytać dosłownie:
mówi, że oczekiwany gen nie był pierwszym trafieniem BLAST zsekwencjonowanego produktu,
a to nie to samo co „startery nie działają” — przy drugim trafieniu bywa to artefakt
przyrównania, a krótki produkt łatwiej pasuje do kilku genów. Cała część 1 opiera się
na tej ocenie.

Benchmark odpowiada na dwa pytania:

1. Czy ostrzeżenia GyraCore przy sprawdzaniu gotowej pary odróżniają pary, które zadziałały,
   od par, które nie zadziałały?
2. Jak często GyraCore projektuje rekomendowaną parę dla losowego genu i ile to trwa?

## Próba

- 300 losowych genów kodujących białka myszy (ziarno 2026) z lokalnego indeksu
  (`bench/sample300.txt`).
- W PrimerBank były sprawdzone doświadczalnie pary dla 206 z nich: **294 pary**.
  - **225 sukcesów** — zsekwencjonowany produkt był pierwszym trafieniem BLAST;
  - **30 porażek** — oczekiwany gen był 2. trafieniem lub dalszym (2.: 18, 3.: 7, 4.: 4,
    169.: 1);
  - 39 par bez wyniku sekwencjonowania (pominięte w porównaniu).
- Projektowanie: pierwsze 50 genów z próby, obie strategie (wariant główny
  i pan-izoformowa).

## Część 1 — sprawdzanie par z PrimerBank

Każdą parę wpisano w trybie „sprawdź własne startery” (zbiór wariantów jak w strategii
pan-izoformowej). Tabela podaje odsetek par z danym ostrzeżeniem; *p* to dwustronny dokładny
test Fishera (sukces vs porażka).

| Ostrzeżenie GyraCore | sukcesy (n = 225) | porażki (n = 30) | p |
|---|---|---|---|
| parowanie końców 3′ > 2 nt (reguła restrykcyjna, z parami G·T) | 89 % | 93 % | 0,75 |
| parowanie końców 3′ ≥ 4 nt | 61 % | 70 % | 0,43 |
| spinka > 40 °C (warunki reakcji) | 57 % | 60 % | 0,85 |
| dowolna uwaga z reguł Primer3 (G/C na końcu, GC %, powtórzenia…) | 95 % | 93 % | 0,67 |
| brak G/C na końcu 3′ | 74 % | 73 % | 1,0 |
| powtórzenie jednego nukleotydu | 8 % | 13 % | 0,29 |
| miejsce wiązania w strukturze matrycy | 51 % | 33 % | 0,08 |
| oba startery w jednym egzonie (brak ochrony przed gDNA) | 46 % | 30 % | 0,12 |
| produkt poza celem (transkryptom) | 4 % | 3 % | 1,0 |
| brak produktu na części wariantów docelowych | 33 % | 57 % | **0,015** |
| amplikon < 100 bp | 7 % | 37 % | **< 0,001** |
| **spełnia warunki specyficzności i produktu** ¹ | 61 % | 33 % | **0,005** |

¹ produkt na wszystkich wariantach docelowych, brak produktu poza celem, produkt istnieje,
startery pasują do sekwencji.

Spośród par spełniających warunki specyficzności i produktu zadziałało **93 %** (138 ze 148);
spośród pozostałych — 81 % (87 ze 107).

Miary ciągłe (mediana: sukcesy vs porażki; AUC = prawdopodobieństwo, że para nieudana ma
wyższą wartość niż udana, 0,5 = brak rozróżnienia): najdłuższe parowanie końca 3′ 4 vs 4 nt
(AUC 0,54); Tm spinki 42,3 vs 42,1 °C (0,53); Tm dimeru 10,0 vs 15,6 °C (0,62); amplikon
134 vs 101 bp (0,36).

### Co z tego wynika

- **Kontrola specyficzności jest przydatna.** Pary, które ją przechodzą, częściej działają,
  a „brak produktu na części wariantów” to jedyne ostrzeżenie *o właściwościach starterów*,
  które istotnie różni obie grupy (33 % wobec 57 %, *p* = 0,015). W tabeli różni je jeszcze
  jeden wiersz, i to silniej: `amplikon < 100 bp` (7 % wobec 37 %, *p* < 0,001). To nie
  właściwość pary, a długość produktu, i częściowo może to wynikać z samej oceny (zobacz
  „Krótkie amplikony częściej zawodzą” niżej) — dlatego zostało ostrzeżeniem i nie zdejmuje
  rekomendacji.
- **Ostrzeżenia o strukturach i uwagi z reguł Primer3 nie rozróżniają grup.** Występują
  prawie tak samo często przy parach udanych jak przy nieudanych.
- **Reguła końca 3′ w profilu restrykcyjnym (≤ 2 nt, z parami G·T) jest za ostra przy
  sprawdzaniu par:** oznacza 9 na 10 par, które zadziałały w doświadczeniu. Reguła liczy
  najdłuższy ciąg par zasad obejmujący koniec 3′ któregokolwiek startera, w dowolnym
  przesunięciu; dla losowych 20-merów ciąg 3–4 takich par jest częsty.
- **Krótkie amplikony częściej zawodzą** (11 z 26 par poniżej 100 bp wobec 19 z 229
  dłuższych). Częściowo może to wynikać z samej oceny: PrimerBank ocenia produkt przez BLAST
  zsekwencjonowanego odcinka, a krótka sekwencja łatwiej pasuje do kilku genów.

## Część 2 — projektowanie nowych par (50 genów)

| | wariant główny | pan-izoformowa |
|---|---|---|
| geny z jakąkolwiek parą | 31 (62 %) | 41 (82 %) |
| geny z rekomendowaną parą | **7 (14 %)** | **23 (46 %)** |
| — geny z jednym wariantem (19) | 7 | 7 |
| — geny z kilkoma wariantami (31) | 0 | 16 |
| geny bez żadnej pary | 19 | 9 |
| czas na gen, mediana (IQR) | 36 s (3–141 s) | 38 s (20–84 s) |
| czas dla 50 genów | 70 min | 47 min |

Rekomendowane pary leżały na złączu ekson–ekson (EEJ) albo obejmowały intron (1 gen),
mediana amplikonu 94–97 bp. Tych par **nie** sprawdzono w laboratorium; benchmark mierzy
tylko, czy program znajduje parę spełniającą jego własne reguły.

### Dlaczego geny nie dostają rekomendowanej pary

- **Wariant główny, geny z kilkoma wariantami (0 z 31).** W tej strategii amplikon musi być
  specyficzny dla wariantu głównego. Gdy warianty mają wspólne egzony, taki amplikon często
  nie istnieje — dla tych genów użyj strategii pan-izoformowej.
- **Geny jednoegzonowe** (receptory węchowe i lemieszowo-nosowe, np. Or1j10, Vmn1r215): nie
  ma złącza, więc nie da się odróżnić cDNA od gDNA; program nie rekomenduje pary i wskazuje
  DNazę oraz kontrolę −RT. Tak ma być.
- **Primer3 nie zwraca żadnego kandydata** (np. Snai1, Tpbg, Rnase13, Mief2): żadna para nie
  obejmowała złącza. W Snai1 (59 % GC) limit GC startera 40–60 % odrzucił 78 % wszystkich
  kandydatów; razem z wymaganymi ≥ 12 nt po stronie 5′ złącza i Tm 58–62 °C na żadnym
  z dwóch złączy nie został żaden starter.
- **Reguła końca 3′.** Przebieg kontrolny: te same geny, wariant główny, profil
  restrykcyjny, zmieniona **tylko** reguła końca 3′ na ustawienie jak w Primer3 (≤ 3 nt,
  tylko pary Watsona–Cricka). Przebieg zatrzymał się po 27 z 50 genów (limit czasu
  środowiska testowego):

  | 27 genów | reguła restrykcyjna (≤ 2 nt, G·T) | ≤ 3 nt, Watson–Crick |
  |---|---|---|
  | geny z jakąkolwiek parą | 18 | 22 |
  | geny z rekomendowaną parą | 4 | 8 |
  | rekomendowane pary łącznie | 24 | 90 |
  | czas na gen, mediana | 39 s | 143 s |

  Złagodzenie tej jednej reguły podwaja liczbę genów z rekomendowaną parą, ale wydłuża
  projektowanie (więcej kandydatów trafia do BLAST i oceny struktur).

## Wprowadzone zmiany (program 2.0.0)

Wszystkie cztery zmiany wprowadzono w wersji 2.0.0; wyniki z wcześniejszych wersji mogą się
różnić. Liczby w częściach 1 i 2 pochodzą z wersji 1.37.0, czyli sprzed zmiany; powtórzenie
całego benchmarku na wersji po zmianie opisuje **część 3** (dane: `bench/runs/v2/`).

1. **Reguła końca 3′:** w profilu restrykcyjnym ≤ 3 nt i tylko pary Watsona–Cricka (do tego
   ustawienia profil standard już przechodzi, gdy nie znajdzie pary) albo zastąpienie
   liczenia par termodynamiczną oceną dimeru końca 3′, którą program już liczy.
   **Wprowadzone:** profil restrykcyjny używa ≤ 3 par Watsona–Cricka.
2. **Tryb sprawdzania:** ostrzeżenia o strukturach i uwagi z reguł Primer3 są teraz
   ostrzeżeniami, w osobnej sekcji karty pary. Oznaczenie „rekomendowana” zależy tylko od
   specyficzności, produktu, złącza / ochrony przed gDNA i produktów poza celem. Przed zmianą
   każda uwaga zdejmowała oznaczenie, więc żadna z 225 par, które zadziałały, nie była
   rekomendowana.
3. **Zakres GC startera:** krok awaryjny z GC 30–70 % (w granicach domyślnych Primer3,
   20–80 %) uruchamia się, gdy wcześniejsze kroki nie dały kandydata, z uwagą w wyniku.
   Przykład: mysi Snai1 (59 % GC) z braku jakiejkolwiek pary → 9 rekomendowanych par.
4. **Krótkie amplikony:** sprawdzana para z produktem poniżej 100 bp dostaje ostrzeżenie
   (nie dotyczy materiału FFPE, gdzie krótkie amplikony są zalecane).

## Część 3 — powtórzenie benchmarku po zmianach

Te same dane (mysz, RefSeq GRCm39), ta sama próba 50 genów i te same 294 pary PrimerBank,
program w wersji 2.8.0 (metodyka 2.0.0). Przebieg trwał od 24 do 26 listopada 2026.

### Sprawdzanie par z PrimerBank (część 1 powtórzona)

| | 1.37.0 | po zmianach |
|---|---|---|
| pary oznaczone „rekomendowana”, które zadziałały (225) | **0 (0 %)** | **66 (29 %)** |
| pary oznaczone „rekomendowana”, które nie zadziałały (30) | 0 (0 %) | 5 (17 %) |
| *p* (Fisher, dwustronny) | — | 0,19 |

Przed zmianą oznaczenie „rekomendowana” nie dostawała **żadna** z 255 ocenionych par, więc
nie niosło żadnej informacji. Po zmianie oznaczenie trafia do 29 % par działających i 17 %
niedziałających — różnica idzie w dobrą stronę, ale przy 30 porażkach nie jest istotna
statystycznie (*p* = 0,19). Ostrzeżenia, które wcześniej zdejmowały oznaczenie prawie każdej
parze (parowanie końców 3′ > 2 nt — 89 % par, spinka > 40 °C — 57 %, uwagi z reguł
Primer3 — 95 %), nie są już warunkiem rekomendacji; zostały jako ostrzeżenia w karcie pary.

Reguły, które w części 1 odróżniały pary działające od niedziałających, zostały bez zmian —
„nie wszystkie warianty docelowe” nadal jest jedyną istotną różnicą wśród ostrzeżeń
o właściwościach starterów (33 % wobec 57 %, *p* = 0,015); `amplikon < 100 bp` różni grupy
jeszcze silniej (*p* < 0,001) i zostaje ostrzeżeniem z powodu podanego w części 1.

### Projektowanie nowych par (część 2 powtórzona)

| | wariant główny | | pan-izoformowa | |
|---|---|---|---|---|
| | 1.37.0 | po zmianach | 1.37.0 | po zmianach |
| geny z jakąkolwiek parą | 31 (62 %) | **44 (88 %)** | 41 (82 %) | **50 (100 %)** |
| geny z rekomendowaną parą | 7 (14 %) | **18 (36 %)** | 23 (46 %) | **34 (68 %)** |
| — geny z jednym wariantem (19) | 7 | 11 | 7 | 13 |
| — geny z kilkoma wariantami (31) | 0 | 7 | 16 | 21 |
| geny bez żadnej pary | 19 | 6 | 9 | 0 |
| mediana rekomendowanych par na gen | 0 | 0 | 0 | 9 |
| mediana amplikonu | 94 bp | 118 bp | 97 bp | 113 bp |
| czas na gen, mediana (IQR) | 36 s (3–141 s) | 114 s (70–205 s) | 38 s (20–84 s) | 115 s (75–148 s) |
| czas dla 50 genów | 70 min | 183 min | 47 min | 101 min |

Porównanie jest parowane (te same geny przed i po), więc liczy się test McNemara:

| | zyskane | stracone | *p* |
|---|---|---|---|
| wariant główny, jakakolwiek para | 13 | 0 | 0,00024 |
| wariant główny, rekomendowana para | 11 | 0 | 0,00098 |
| pan-izoformowa, jakakolwiek para | 9 | 0 | 0,0039 |
| pan-izoformowa, rekomendowana para | 11 | 0 | 0,00098 |

**Żaden gen niczego nie stracił** — wszystkie zmiany to zyski, we wszystkich czterech
porównaniach istotne statystycznie. Dwie rzeczy, których to zdanie NIE mówi. Test McNemara
mierzy tu, jak często własne reguły programu dają parę, a nie jak często para działa
w laboratorium (zobacz „Uczciwe ograniczenia”). I zmiana była projektowana na tej samej
próbce, więc to nie jest jej niezależna weryfikacja — byłaby nią powtórka na innej próbce.

### Czego zmiana nie poluzowała

Twarde warunki zostały takie same i widać to w wynikach: w każdym z 52 wyników
z rekomendacją (18 + 34 — dwie strategie na tych samych 50 genach, czyli wyniki
gen × strategia, a nie 52 różne geny) najlepsza para obejmuje komplet wariantów docelowych
i ma czysty wynik BLAST —
żadna rekomendowana para nie ma produktu poza celem, tak samo jak przed zmianą. Rekomendacji
przybyło dlatego, że przestały je zdejmować reguły kosmetyczne, a nie dlatego, że program
zaczął przepuszczać pary niespecyficzne.

### Co kosztowała

Projektowanie trwa około trzy razy dłużej (mediana 36–38 s → 114–115 s na gen). To cena
kroków awaryjnych: gdy pierwszy przebieg nie daje kandydata, program powtarza projektowanie
z szerszym zakresem GC, a każdy nowy kandydat idzie do BLAST i do oceny struktur. Dla genów,
które i wcześniej dostawały parę w pierwszym podejściu, czas się nie zmienił.

### Czego nadal nie da się zaprojektować

Po zmianach bez rekomendowanej pary zostaje 16 genów w strategii pan-izoformowej. To w
większości geny jednoegzonowe (Or1j10, Or4d5, Or5h18, Or8b41, Vmn1r215, Scgb1b15) — nie ma
złącza ekson–ekson, więc program z zasady nie rekomenduje pary i wskazuje DNazę oraz
kontrolę −RT. Reszta to geny, dla których po rozluźnieniu zakresu GC nadal nie ma pary
specyficznej dla wszystkich wariantów (np. Pcdh7 — 17 wariantów, Nlrp9b, Ankrd9).

## Ograniczenia

- Jeden organizm (mysz), jedna wersja danych, jeden profil.
- Mało porażek (30), więc małych różnic nie da się wykryć; wartości *p* nie są korygowane na
  wielokrotne porównania.
- Ocena PrimerBank dotyczy tożsamości produktu (sekwencjonowanie), a nie wydajności reakcji,
  krzywej topnienia ani dimerów starterów.
- Pary PrimerBank zaprojektował już algorytm, który filtruje część tych samych cech, więc
  zakres wartości w próbie jest węższy niż dla dowolnych starterów.
- Par zaprojektowanych przez GyraCore w części 2 nie sprawdzono w laboratorium.
- Przebieg kontrolny w części 2 obejmuje 27 z 50 genów.
- Część 3 to ten sam organizm, ta sama próba i te same dane co części 1 i 2 —
  pokazuje, co zmiany dały na tym zbiorze, a nie jak program zachowa się na innym.
- Par zaprojektowanych w części 3 również nie sprawdzono w laboratorium.

## Powtórzenie benchmarku

Zobacz `bench/README.md`. Strony PrimerBank pobiera `bench/pb_fetch.py` (około jedno
zapytanie na sekundę); sekwencje starterów PrimerBank nie są rozpowszechniane w tym
repozytorium.

## Źródło

[28] Wang X, Spandidos A, Wang H, Seed B. PrimerBank, 2012 update. *Nucleic Acids Res*
2012;40:D1144–D1149.
