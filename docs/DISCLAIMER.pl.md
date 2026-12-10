# Wyłączenie odpowiedzialności — GyraCore Primer Design

Dotyczy programu GyraCore Primer Design — wszystkich wersji.

## 0. Status wydania
Program jest w fazie testów. Walidacji laboratoryjnej starterów zaprojektowanych tym
programem nie przeprowadzono; wszystko poniżej obowiązuje w całości.

## 1. Charakter wyników
Program projektuje i sprawdza oligonukleotydy **in silico** — na podstawie
sekwencji referencyjnych, modeli termodynamicznych i przeszukiwania baz danych.
Dotyczy to wszystkich jego części: starterów RT-qPCR i sond, starterów do
klasycznego PCR i klonowania, planu sekwencjonowania Sangera, genotypowania SNP
(ARMS, tetra-ARMS, HRM), testów metylacji (MSP, BSP, MS-HRM), dPCR, projektowania
na celu DNA (ChIP-qPCR, promotor, region genomu), kandydatów na geny referencyjne
oraz analizatora oligonukleotydów. Każdy wynik jest **propozycją do sprawdzenia**, a
nie gwarancją, że oligonukleotyd zadziała w reakcji.

## 2. Walidacja jest obowiązkowa
Przed użyciem w badaniach każdy zestaw trzeba sprawdzić doświadczalnie:

- **RT-qPCR:** krzywa standardowa (wydajność i liniowość), krzywa topnienia
  z jednym pikiem, kontrola bez matrycy (NTC) i kontrola bez odwrotnej
  transkrypcji (−RT) — zgodnie z MIQE / MIQE 2.0.
- **dPCR:** liczba partycji analizowanych i całkowitych, objętość partycji,
  sposób ustawienia progu i stężenie z przedziałem ufności — zgodnie z dMIQE2020.
- **Genotypowanie SNP:** każdy genotyp potwierdzony niezależną metodą
  (sekwencjonowanie Sangera albo wzorce o znanym genotypie) — różnica Tm i
  specyficzność allelospecyficzna są przewidywaniem, nie pomiarem.
- **Metylacja:** kontrole DNA w pełni zmetylowanego i w pełni niezmetylowanego
  oraz kontrola pełnej konwersji bisulfitowej.
- **Klonowanie i Sanger:** mapa wektora i ramka odczytu sprawdzone przed
  zamówieniem starterów; konstrukt potwierdzony sekwencjonowaniem.

## 3. Ograniczenia
- Kontrola specyficzności (BLAST) może przeoczyć cele z kilkoma rozproszonymi
  niedopasowaniami.
- Kontrola polimorfizmów (SNP) w miejscach wiązania starterów obejmuje tylko
  warianty obecne w Ensembl/dbSNP dla danego organizmu, o częstości powyżej
  ustawionego progu MAF, i wymaga połączenia z siecią. Warianty rzadkie,
  nieopisane, swoiste dla populacji lub dla danej linii komórkowej nie są
  wykrywane. Dla organizmów bez bazy wariantów kontrola nie działa wcale.
- Wyniki zależą od wersji i kompletności danych referencyjnych (RefSeq, Ensembl,
  dane własne użytkownika) oraz od podanych warunków reakcji. Program zapisuje
  metryczkę danych (`data_provenance.json`, sumy SHA-256), ale nie sprawdza, czy
  dane referencyjne są poprawne.
- Przewidywania struktur drugorzędowych, temperatur topnienia i różnic Tm są
  modelami (Primer3/SantaLucia, Poland–Scheraga, ViennaRNA) i mogą różnić się od
  zachowania w konkretnym mastermiksie. Niepewność przewidywanej Tm produktu jest
  rzędu kilku stopni.
- Obliczenia dPCR zakładają rozkład Poissona przy doskonałym mieszaniu i poprawnie
  ustawionym progu; granicy wykrycia nie wyznacza się z tych wzorów, tylko
  doświadczalnie z kontroli bez matrycy.
- Program nie sprawdza patentów, licencji ani praw do sekwencji i nie zastępuje
  oceny prawnej planowanego doświadczenia.
- Program nie jest poddany walidacji przez niezależną jednostkę. Jedyne znane
  sprawdzenie jego reguł na wynikach doświadczeń opisuje `docs/BENCHMARK.pl.md`
  — dotyczy jednego organizmu (mysz), jednej wersji danych i jednego profilu.

## 4. Brak gwarancji i brak odpowiedzialności
Program jest udostępniany **bezpłatnie i „tak jak jest” (as is)**, bez
jakichkolwiek gwarancji wyraźnych ani dorozumianych, w tym bez gwarancji
przydatności handlowej, przydatności do określonego celu i nienaruszania praw
osób trzecich. Pełna treść wyłączenia gwarancji i odpowiedzialności znajduje się
w sekcjach **15, 16 i 17 licencji GNU GPL v3** (plik `LICENSE`) i jest częścią
warunków korzystania z programu.

W zakresie dozwolonym przez prawo twórca programu nie ponosi odpowiedzialności za:

- błędy w obliczeniach, przewidywaniach i wynikach, w tym za startery, które nie
  działają, działają niespecyficznie albo dają wynik fałszywie dodatni lub
  fałszywie ujemny;
- decyzje podjęte na podstawie wyników programu;
- koszty syntezy oligonukleotydów, odczynników, pracy i czasu;
- utratę danych, próbek, wyników ani skutki opóźnienia badań;
- szkody pośrednie, następcze i utracone korzyści;
- działanie, poprawność ani dostępność danych i narzędzi osób trzecich (NCBI
  RefSeq, Ensembl, BLAST+, Primer3/primer3-py, ViennaRNA, Biopython).

Odpowiedzialność za projekt doświadczenia, dobór i walidację oligonukleotydów,
kontrole oraz interpretację wyników spoczywa **wyłącznie na użytkowniku**.
Użytkownik jest zobowiązany sprawdzić wyniki przed ich wykorzystaniem.

Nie ma obowiązku wsparcia: twórca nie zobowiązuje się do odpowiadania na
zgłoszenia, usuwania błędów ani wydawania kolejnych wersji.

## 5. Nie do celów diagnostycznych ani klinicznych
Program służy **wyłącznie do celów badawczych** (research use only). Nie jest
wyrobem medycznym ani wyrobem medycznym do diagnostyki in vitro w rozumieniu
rozporządzeń (UE) 2017/745 (MDR) i 2017/746 (IVDR), nie przeszedł oceny
zgodności i nie ma znaku CE. Nie wolno go używać do diagnostyki, przesiewu,
doboru leczenia, badań na ludziach ani do jakichkolwiek decyzji klinicznych,
weterynaryjnych, sądowych ani dotyczących bezpieczeństwa żywności.

## 6. Dane użytkownika
Program działa lokalnie i nie wysyła sekwencji ani danych użytkownika do twórcy
programu. Połączenia sieciowe idą wyłącznie do publicznych serwerów wskazanych
w programie (NCBI, Ensembl, PyPI, repozytoria systemu, serwer repozytorium
programu) i tylko wtedy, gdy użytkownik uruchomi pobieranie danych, kontrolę
wariantów albo instalację brakujących narzędzi.

Jedyne połączenie, które program nawiązuje sam, to **sprawdzenie, czy jest nowsza
wersja** — raz dziennie przy starcie, przez pobranie pliku z numerem wersji
i opisem zmian, bez danych o genach i bez identyfikatora użytkownika. Można je
wyłączyć w „O programie” → „Aktualizacje”. Program nie prosi o pieniądze, nie
obsługuje płatności i nie ma przycisku do wpłat. Szczegóły:
`docs/PRIVACY_POLICY.pl.md`.

## 7. Zmiany metodyki
Reguły oceny oligonukleotydów mogą się zmieniać między wersjami programu — zmiana
metodyki podnosi pierwszą liczbę numeru wersji i jest opisana w `CHANGELOG.md`.
Wyniki uzyskane w różnych wersjach mogą się różnić; numer wersji programu i
wersja danych są zapisywane w każdym wyniku (`primers.json`) i w raportach.
