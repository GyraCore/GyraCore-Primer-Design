# GyraCore Primer Design

*Wersja polska. English: [`README.md`](README.md).*

Program do projektowania starterów RT-qPCR z oknem,
podglądem wyników oraz raportem **HTML**, z którego drukuje się **PDF**.

> **Tylko do badań (research use only).** Program nie jest wyrobem medycznym ani
> narzędziem diagnostycznym. Wyniki są **in silico** — propozycją do sprawdzenia, nie
> gwarancją, że starter zadziała. Każdy zestaw trzeba zwalidować doświadczalnie
> (MIQE / dMIQE). Twórca nie ponosi odpowiedzialności za wyniki ani za decyzje podjęte
> na ich podstawie — zobacz [`docs/DISCLAIMER.pl.md`](docs/DISCLAIMER.pl.md)
> (EN: [`docs/DISCLAIMER.md`](docs/DISCLAIMER.md)).

> **Status wydania.** Program jest w fazie testów — zgłaszaj błędy i uwagi.

> **Program nie zbiera pieniędzy.** Jest bezpłatny i nie prosi o żadne wpłaty.
> Żadna strona zbierająca pieniądze nie jest z nim powiązana. Jedynym oficjalnym
> źródłem programu jest repozytorium podlinkowane niżej.

Wydawca: **GyraCore** · Licencja: **GNU GPL v3.0 lub późniejsza**
([`LICENSE`](LICENSE)) · Cytowanie: [`CITATION.cff`](CITATION.cff) · Zgłoszenia
i wkład: [`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md)

Kod źródłowy i wydania: <https://github.com/GyraCore/GyraCore-Primer-Design>

| Strategia | Co mierzy | Warunek pary | Ochrona przed gDNA |
|---|---|---|---|
| **Pan-izoformowa** | łączną ekspresję genu | produkt tej samej długości na **każdym** kodującym wariancie | złącze wspólne dla wszystkich wariantów → startery w różnych egzonach → (ostrzeżenie) brak |
| **Wariant główny** (MANE Select) | tylko wariant główny | produkt **wyłącznie** na wariancie głównym | starter na złączu ekson–ekson **obowiązkowo** |

---

## 1. Instalacja i uruchomienie

### Najprościej: jeden plik do pobrania

Gotowe pliki są w zakładce **Releases** repozytorium — nie trzeba instalować
Pythona ani żadnych pakietów.

- **Windows:** pobierz `GyraCore_Primer_Design-<wersja>-setup.exe` i kliknij dwa
  razy. Kreator przeprowadzi przez instalację (licencja → folder → skróty).
  Instalacja **nie wymaga praw administratora**; program trafia do folderu
  użytkownika, a skrót do menu Start i (opcjonalnie) na pulpit.
  Windows pokaże ostrzeżenie SmartScreen „Windows ochronił Twój komputer”, bo
  plik nie jest podpisany certyfikatem — kliknij **Więcej informacji → Uruchom
  mimo to**. (Podpisanie wymaga płatnego certyfikatu wydawcy.)
- **Linux:** pobierz `GyraCore_Primer_Design-<wersja>-x86_64.AppImage`, nadaj mu
  prawo uruchamiania (`chmod +x` albo w oknie właściwości pliku) i kliknij.
  Nic się nie instaluje — to jeden plik.

### Sprawdzenie, czy pobrany plik to ten, który zbudował GitHub

Do każdego wydania dołączony jest `SHA256SUMS.txt` — sumy kontrolne `.exe`
i `.AppImage`. Porównaj pobrany plik z odpowiadającą mu linią:

```powershell
Get-FileHash .\GyraCore_Primer_Design-<wersja>-setup.exe -Algorithm SHA256
```

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
```

Paczki mają też poświadczenie budowy GitHuba, które mówi, który przepływ pracy,
w którym repozytorium i z którego commita wyprodukował dany plik. Przy
zainstalowanym [GitHub CLI](https://cli.github.com):

```bash
gh attestation verify GyraCore_Primer_Design-<wersja>-setup.exe --repo GyraCore/GyraCore-Primer-Design
```

Żadne z tych dwóch nie zastępuje certyfikatu wydawcy: Windows nadal ostrzeże, że
nie może zweryfikować, kto utworzył plik, bo podpisanie wymaga płatnego
certyfikatu. Dają natomiast dowód, że plik pochodzi z publicznej budowy tego
repozytorium i nie został po drodze zmieniony.

Projekty, wyniki i pobrane dane organizmów trafiają do folderu użytkownika
(Windows: `%LOCALAPPDATA%\GyraCore Primer Design`, Linux:
`~/.local/share/gyracore-primer-design`), a ustawienia do
`~/.config/gyracore_primer`. **Odinstalowanie programu ich nie kasuje**, a nowa
wersja instaluje się na starej i wszystko zastaje na miejscu.

Do kontroli specyficzności potrzebny jest BLAST+ (NCBI) — program pobierze go
sam na stronie „Środowisko”, też bez praw administratora.

W gotowych paczkach nie ma ViennaRNA. Jej licencja zabrania rozpowszechniania jej
za opłatą, a GPL daje każdemu, kto dostanie ten program, prawo przekazać go dalej
za opłatą — jedno z drugim nie może jechać w tej samej paczce, niezależnie od tego,
ile kosztuje ten program (nic). Bez niej program działa i pomija test dostępności
matrycy. Na stronie „Środowisko” jest przycisk, który pobierze ją z PyPI do folderu
użytkownika (bez uprawnień administratora), a przy instalacji z kodu źródłowego `pip`
instaluje ją razem z pozostałymi pakietami. W obu przypadkach obie rzeczy spotykają się
na komputerze użytkownika i nic nie jest rozpowszechniane.

### Z kodu źródłowego (dla rozwijających program)

Kopia repozytorium plus Python 3.12 lub nowszy — opis niżej. Tak zainstalowany program
aktualizuje się sam (`git pull` po Twojej zgodzie), a z paczki — przez pobranie
nowego instalatora.

### Budowanie paczek samodzielnie

Wszystko, czego do tego trzeba, jest w `packaging/`:

- `build_windows.ps1` — instalator `.exe` (potrzebny Python i Inno Setup 6);
- `build_linux.sh` — AppImage;
- `gyracore_primer.spec` — przepis dla PyInstallera (wspólny dla obu);
- `.github/workflows/release.yml` — GitHub buduje oba pliki sam, gdy wersja
  dostanie tag (`git tag v4.6.4 && git push origin v4.6.4`), i dokłada je do
  wydania razem z opisem zmian.

Plik dla Windows powstaje **tylko na Windows**, a AppImage **tylko na Linuksie** —
PyInstaller nie buduje „w poprzek” systemów. Dlatego najwygodniej zostawić to
GitHubowi.

## 2. Uruchomienie z kodu źródłowego

### Windows

W PowerShell, w folderze programu:

```powershell
py main.py
```

Możesz też kliknąć dwukrotnie **`GyraCore Primer Design.bat`**. Skrót na pulpicie
z ikoną utworzy plik `Create desktop shortcut.bat`.

**Program nie wymaga uprawnień administratora.** Potrzebny jest tylko
Python dla Windows (python.org, 3.12 lub nowszy); resztę program doinstaluje sam
na stronie **Środowisko**:

1. **Pakiety Pythona** (customtkinter, primer3-py, biopython, numpy, openpyxl,
   opcjonalnie ViennaRNA) — przycisk **Zainstaluj**;
2. **BLAST+** — przycisk **Pobierz BLAST+** pobiera oficjalną paczkę z serwera
   NCBI (`ftp.ncbi.nlm.nih.gov/blast/executables/blast+/LATEST`), sprawdza jej
   sumę kontrolną md5 i rozpakowuje do folderu użytkownika
   (`%LOCALAPPDATA%\GyraCore Primer Design\blast`). Jeśli masz już BLAST+
   (np. z instalatora NCBI), kliknij **Wskaż folder…**;
3. Na stronie **Dane i bazy** ustaw źródło danych i bazę BLAST.

**O tym, czy analiza może ruszyć, decyduje narzędzie** — nie strona z danymi. „Środowisko”
alarmuje wyłącznie o środowisku (Python, biblioteki, BLAST+); brak pobranych danych zgłasza
to narzędzie, które ich potrzebuje: projektowanie starterów blokuje przycisk i pisze, czego
brakuje, a klonowanie i SNP mówią to w karcie „Dane do tej analizy”. Narzędzia, które danych
nie używają (metylacja, analizator oligo, dPCR), działają zawsze i nic przy nich nie świeci.

**Każde narzędzie ma własne wymagania** — nie ma jednego „trybu podglądowego” dla całego
programu:

| Narzędzie | Czego potrzebuje |
|---|---|
| Projekt, Wyniki i podgląd | niczego — projekt założysz i obejrzysz zawsze |
| dPCR (stężenie, plan rozcieńczeń) | niczego (dobór enzymu do trawienia: biopython) |
| Analizator oligo, Genotypowanie SNP, Metylacja | primer3-py |
| Klonowanie | primer3-py, biopython |
| Projektowanie starterów | primer3-py, biopython, numpy, BLAST+ |

**WSL nie jest do niczego potrzebny.** Wszystkie analizy liczą się w systemie, w którym
program jest zainstalowany. Każdy potrzebny pakiet (primer3-py, biopython, numpy,
openpyxl, ViennaRNA) ma wydania dla Windows i dla Linuksa — ViennaRNA dla tych samych
wersji Pythona w obu — a BLAST+ ma oficjalne paczki NCBI dla obu systemów, które program
pobiera sam. Uruchomiony wewnątrz WSL jest po prostu wersją linuksową.

### Linux

```bash
./scripts/gyracore_primer.sh
```

Przy pierwszym uruchomieniu skrypt tworzy środowisko Pythona w
`~/.local/share/gyracore-primer/venv`, instaluje pakiety i otwiera okno.
W WSL działa tak samo (okno przez WSLg).

**BLAST+ bez `sudo`:** jeśli nie masz praw administratora (np. serwer uczelni),
na stronie **Środowisko** kliknij **Pobierz BLAST+** — program pobierze paczkę
NCBI do `~/.local/share/gyracore-primer/blast` i będzie jej używał. Z prawami
administratora działa też `sudo apt install ncbi-blast+`.

## 3. Kontrola środowiska (strona „Środowisko”)

Przy starcie program sprawdza wszystkie elementy. **Projektowanie jest
zablokowane, dopóki brakuje czegokolwiek wymaganego.** Brakujące pozycje są na
górze listy, a przy każdej jest przycisk:

- **Zainstaluj** — dla pakietów Pythona (`pip`) i systemowych (`apt`; program
  zapyta o hasło sudo i nigdzie go nie zapisuje),
- **Ustaw** — dla danych (indeks sekwencji, bazy BLAST), przenosi na stronę
  „Dane i bazy”.

Sprawdzane elementy:
- Python ≥ 3.12 i tkinter,
- pakiety: customtkinter, Pillow (z ImageTk), primer3-py, biopython, numpy,
  openpyxl, ViennaRNA, a w Windows także truststore i certifi (certyfikaty HTTPS),
- BLAST+: `blastn`, `makeblastdb`, `blastdbcmd`,
- źródło sekwencji: lokalna baza sekwencji (indeks pobranych danych),
- baza BLAST RNA (z kontrolą `-parse_seqids`),
- baza genomowa (opcjonalna).

## 4. Dane i bazy (strona „Dane i bazy”)

**Program projektuje startery wyłącznie na danych, które leżą na dysku.** Nie
pobiera sekwencji w trakcie liczenia — dzięki temu ten sam projekt można
powtórzyć na tym samym wydaniu adnotacji (wydanie, daty i sumy SHA-256 trafiają
do raportu), a specyficzność sprawdzić programem BLAST+ względem całego
transkryptomu, a nie tylko wariantów jednego genu. Adres e-mail ani klucz API
NCBI nie są do niczego potrzebne.

Są dwa sposoby, żeby mieć te dane:

| Sposób | Co robisz | Kiedy wybrać |
|---|---|---|
| **Pobierz dane** | jeden przycisk: program pobiera dane RefSeq wybranego organizmu do `data/organisms/<gatunek>/<wydanie>/`, buduje indeks i bazę BLAST | zwykła praca |
| **Wskaż folder** | wybierasz folder z pobranymi wcześniej plikami (`*.rna.gbff.gz`, `*_rna.fna.gz`, bazy BLAST, indeks); program sam rozpozna, co w nim jest, i zbuduje brakujące elementy | dane trzymane na wspólnym dysku zespołu |

Bazy BLAST można pobrać i zbudować jednym przyciskiem albo wskazać gotowe.
Pobieranie można przerwać, a przy następnej próbie zostanie wznowione.

Bez pobranych danych da się policzyć to, co nie potrzebuje adnotacji: własne
sekwencje (FASTA) i narzędzia liczące z wklejonej sekwencji — analizator
oligonukleotydów, metylacja, dPCR, klonowanie z wklejonego ORF.

**Struktura egzonów.** Złącza ekson–ekson program bierze z plików GenBank RNA.
Jeśli ich tam nie ma, pobiera adnotację genomu `GRCh38_latest_genomic.gff.gz`
(ok. 60 MB) i odczytuje egzony z dopasowań transkryptów do genomu (`cDNA_match`,
współrzędne w samym transkrypcie). Karta **Stan danych** pokazuje, ile
transkryptów ma strukturę egzonów.

Orientacyjne rozmiary:
- GenBank RNA: 0,5–1 GB do pobrania, indeks ok. 0,3 GB,
- FASTA RNA: ok. 0,1 GB, baza BLAST ok. 0,5 GB,
- genom (opcjonalnie): ok. 1 GB, baza BLAST 3–4 GB.

### Organizm

Na górze strony „Dane i bazy” wybierasz organizm: z listy (człowiek, mysz,
szczur, danio, kura, świnia, bydło, owca, pies, makak, królik, Xenopus,
Drosophila, C. elegans, Arabidopsis) albo wpisując nazwę łacińską lub taxid.
Program znajduje w NCBI genom referencyjny RefSeq z adnotacją transkryptów —
tylko dla takich organizmów da się sprawdzić warianty genu i postawić starter na
złączu ekson–ekson. Każdy organizm i każda wersja jego danych ma własny folder
(`data/organisms/<Gatunek>/<wersja>`) i własne bazy BLAST.

Wariant główny: MANE Select (tylko człowiek), RefSeq Select (człowiek i mysz),
dla pozostałych heurystyka („transcript variant 1” albo najdłuższy kodujący) —
raport to zaznacza, a wariant można wskazać ręcznie (`GEN NM_xxxxx`).

**Wersje danych i okno „Moje organizmy”.** Każda wersja danych organizmu ma
własny folder `data/organisms/<Gatunek>/<złożenie>_<wydanie>/` (np.
`Mus_musculus/GRCm39_RS_2024_02`) — nowe wydanie adnotacji RefSeq nigdy nie
nadpisuje starego. W oknie „Moje organizmy” (przycisk „Zarządzaj organizmami…”; zwarta lista
z wyszukiwaniem)
widać wersje na dysku i wydania dostępne w NCBI; każdą można pobrać, wybrać do
projektowania albo usunąć. Karta „Organizm” informuje o nowszym wydaniu, a projekt
i raport zapisują wersję danych (do metod publikacji).

Okno pokazuje też, **czym dokładnie policzy ten organizm**, w trzech sekcjach:

- **Ustawione dla tego organizmu** — indeks sekwencji, baza BLAST RNA i baza BLAST
  genomowa: co jest ustawione i z której wersji danych pochodzi. Tym policzą
  narzędzia, gdy wybierzesz ten organizm. Składnik, którego nie wskazano ręcznie,
  program znajduje w folderze wersji domyślnej i tak to opisuje.
- **Indeks sekwencji — do wyboru** i **Bazy BLAST — do wyboru** — wszystko, co leży
  na dysku we *wszystkich* wersjach danych tego organizmu, z przyciskiem
  „Ustaw domyślny” / „Ustaw jako RNA” / „Ustaw jako genomową”. Dzięki temu można
  np. zostawić indeks z nowego wydania, a bazę BLAST wziąć z gotowej bazy NCBI.
  Gdy składniki pochodzą z różnych wydań, okno mówi to wprost — a projekt i raport
  i tak zapiszą, czym policzono.

Baza BLAST **nie ma własnego wydania**: jest zbudowana z pliku FASTA konkretnego
wydania adnotacji i leży w jego folderze, więc jej wersją jest to wydanie.

**Czego organizm mieć nie może, o to program nie pyta.** Pole bazy genomowej,
przycisk „Pobierz i zbuduj bazę genomową” i opcja „Także genom…” są nieaktywne
z podanym powodem, gdy organizm nie ma pliku genomu (dodany z samego transkryptomu,
wydanie Ensembl bez pliku DNA). To samo na stronie „Dane projektu”.

**Ensembl i Ensembl Genomes.** W tym oknie „Dodaj z Ensembl” (albo „Szukaj tego
organizmu w Ensembl” przy organizmie z NCBI) dodaje organizm z Ensembl (kręgowce) lub
Ensembl Genomes (rośliny, bezkręgowce, grzyby, pierwotniaki). Program pobiera transkrypty
(cDNA + ncRNA), adnotację GTF i opcjonalnie genom; widać ostatnie 6 wydań, które można
trzymać obok siebie i obok wersji RefSeq. Wariant główny: MANE Select / Ensembl canonical.

**Bakterie, archeony i wirusy.** Wpisz nazwę albo taxid (np. *Escherichia coli*,
2697049 dla SARS-CoV-2): program pobiera genom i adnotację GFF3 z NCBI RefSeq i składa
z nich transkrypty genów. Geny nie mają intronów, więc pary powstają bez złącza
ekson–ekson (DNaza i kontrola −RT obowiązkowo); test gDNA pomija własne locus genu
i szuka innych kopii. **Kontrola gospodarza** („Projektowanie” → „5. Parametry”)
sprawdza, czy para nie daje produktu u gospodarza (np. człowieka).

**Własny organizm z plików** (przycisk w tym oknie) przyjmuje:

- **genom (FASTA) + adnotację (GTF albo GFF3)** — np. Ensembl, GENCODE, FlyBase,
  WormBase albo własne złożenie; transkrypty są składane z egzonów, więc działa
  starter na złączu ekson–ekson i kontrola wariantów. Wariant główny: MANE Select /
  RefSeq Select / Ensembl canonical, jeśli adnotacja je oznacza;
- **transkryptom (FASTA)** — np. Ensembl cDNA albo Trinity; bez granic egzonów
  (brak ochrony przed gDNA — DNaza i kontrola −RT obowiązkowo).

Program buduje z nich ten sam indeks i bazy BLAST co dla RefSeq
(`data/organisms/<Gatunek>/custom_<wersja>`); pliki źródłowe zostają na miejscu.
Własny organizm korzysta z danych lokalnych.

**Metryczka danych (do publikacji).** Każda wersja danych ma plik
`data_provenance.json` (źródło, wydanie, adresy, data pobrania, sumy SHA-256 plików,
wersje narzędzi), a projekt — `data_sources.json` z użytymi wersjami. Raport projektu
pokazuje je w części „Metodyka i źródła” razem z gotowym zdaniem do metod. Przy własnym
organizmie pole „Zachowaj kopię plików” zostawia kopię plików źródłowych w folderze
programu, żeby dało się odbudować dane bez oryginałów.

## 5. Lista genów, własne startery, region i materiał

W polu **2. Geny** każda linia to jeden gen (symbol albo Gene ID), a po nim
opcjonalnie:

| Zapis | Znaczenie |
|---|---|
| `BRCA1 NM_007294` | wariant główny / referencja wskazany ręcznie (np. projektowanie pod inny wariant niż MANE) |
| `TP53 ex4-8` | region docelowy: startery i amplikon tylko w egzonach 4–8 referencji |
| `TP53 500-900` | region docelowy: pozycje nt 500–900 referencji (od 1) |
| `GAPDH FORWARD REVERSE` | **sprawdzenie własnej pary** (15–60 nt, 5′→3′) — program jej nie projektuje, tylko ocenia |
| `GAPDH FORWARD REVERSE SONDA` | jak wyżej, z sondą TaqMan |

Kilka linii z tym samym genem i starterami = kilka par do sprawdzenia. Para
użytkownika jest oceniana tak jak pary programu (Primer3 `check_primers`,
położenie na wariantach, złącze/intron, struktury w warunkach reakcji, reguła
wiązania Primer-BLAST, off-target i gDNA, SNP, amplikon, krzywa topnienia).
Przekroczenia progów profilu pojawiają się jako **uwagi** w karcie pary i
wykluczają rekomendację. Program sam rozpozna odwrotną kolejność F/R.

**Własne sekwencje** — przełącznik nad polem „Geny”: zamiast genów z RefSeq
wklejasz sekwencje transkryptów (organizm bez RefSeq, konstrukt, wirus, bakteria).
**Wystarczy wkleić samą sekwencję** — nagłówek nie jest potrzebny, a kolejne
sekwencje oddziela pusta linia:

```
GCTAAAGACAATTACATAACATACGGGCTTACGGATCCAAGTGCAACGCATAGTC
gtaagtttccctaacttgcag                 (małe litery = intron)
CCTGGAAATTTCCGGAAGCTTAGCCATGAGTCCAGG
```

- **egzony wielkimi literami, introny małymi** — tak eksportuje sekwencję Ensembl
  i UCSC; program wycina introny i zapamiętuje granice egzonów. Zamiast tego można
  wstawić `|` na granicy. Cyfry i spacje (numeracja z GenBank) są pomijane;
- warianty jednego genu łączy nagłówek `>nazwa gene=MOJGEN` (najlepiej oficjalny
  symbol — wtedy BLAST rozpozna trafienia w ten sam gen); `main` wskazuje wariant
  główny, `region=ex3-5` ogranicza region; linie od `;` to komentarze;
- bez granic egzonów para nie chroni przed gDNA (program pisze to pod polem);
  opcja **„Sekwencje bez intronów”** (bakterie, wirusy RNA, konstrukty cDNA)
  pozwala wtedy rekomendować parę, ale DNaza i kontrola −RT są obowiązkowe;
- specyficzność wobec wariantów — na podanych sekwencjach; off-target — na bazie BLAST
  wybranego organizmu (gdy jest); SNP nie są sprawdzane; dane NCBI/RefSeq nie są
  potrzebne.

**Rodzaj sondy** (gdy zaznaczona jest sonda TaqMan):
- **Standardowa** — 18–30 nt, Tm o 7–11 °C wyższa od starterów;
- **Podwójnie wygaszana** (ZEN/TAO) — 20–36 nt, Tm o 5–10 °C wyższa; tło zostaje
  niskie także dla dłuższych sond (dane IDT).

Sond MGB program nie projektuje: grupa MGB silnie podnosi Tm (Kutyavin 2000), a jej
model ma tylko płatny program producenta — wyniku nie dałoby się sprawdzić za darmo.

**Materiał i odwrotna transkrypcja** (pole **5. Parametry**):
- **Standardowy** — amplikon 70–150 bp w dowolnym miejscu transkryptu;
- **FFPE / zdegradowane RNA** — amplikon 60–100 bp, bez wydłużania przy
  luzowaniu kryteriów (Antonov 2005);
- **RT z oligo(dT)** — najpierw amplikon w ostatnich 1500 nt transkryptu (bliżej
  ogona poly(A); Ståhlberg 2004, Nolan 2006). Gdy tam nie ma pary spełniającej
  kryterium, program projektuje na całym transkrypcie i pisze to w uwagach.

### Narzędzia samodzielne i ich zestawy wyników

Klonowanie, genotypowanie SNP, metylacja, dPCR i analizator oligo **nie wymagają
projektu** — liczą z tego, co się w nie wklei. Prawa kolumna każdego z tych narzędzi
jest podzielona na trzy części:

| Karta | Co w niej jest |
|---|---|
| **Zestaw** | nazwa zestawu, „Nowy”, „Poprzednie wyniki”, „Usuń zestaw”, wybór projektu i wiersz mówiący, dokąd trafi kolejny rachunek |
| **Analiza** | komunikat o stanie, duży przycisk („▶ Projektuj”, „▶ Analizuj”) i „Przerwij” |
| **Wyniki** | kafelki analiz z bieżącego zestawu (klik wstawia analizę z powrotem do formularza) i wynik ostatniego rachunku |

Analiza zapisuje się sama do `results/<narzędzie>/<nazwa zestawu>/`
(np. `results/methylation/Test/`). Nazwa jest opcjonalna — puste pole daje nazwę
z daty (`2026-12-02_0830`), żeby „wklejam i liczę” zostało szybkie.

- **Nowy** — kolejna analiza pójdzie do nowego zestawu, zamiast dopisać się do
  obecnego.
- **Poprzednie wyniki** — spis **wszystkich** zestawów narzędzia, każdy z liczbą analiz
  i datą. „Wczytaj” wstawia zapisaną analizę z powrotem do formularza (razem z wejściem
  i ustawieniami), „Dopisuj tutaj” kieruje do tego zestawu kolejne analizy, „Usuń”
  kasuje cały zestaw.
- **Usuń zestaw** w karcie „Zestaw” kasuje ten, nad którym właśnie pracujesz.
- **Raport zestawu ⤓** zapisuje `report.html` w folderze zestawu: drzewo jego analiz,
  przełącznik PL/EN w samym raporcie i wydruk na białej kartce — **PDF robi się
  z tego pliku przyciskiem „Drukuj”**, tak samo jak raport projektu. Gdy zestaw jest
  powiązany z projektem, okładka to odnotowuje.
- **Dla recenzenta ⤓** zapisuje `reviewer_pack.html` — paczkę o tym, **czym** ten wynik
  policzono (patrz niżej).

#### Paczka dla recenzenta (czym to policzono)

Recenzenci pytają czasem nie o wynik, a o rachunek. Przycisk **„Dla recenzenta ⤓”** —
w karcie zestawu każdego narzędzia i w „Wynikach i podglądzie” projektu (dla
projektowania starterów) — zapisuje jeden plik HTML; PDF robi się z niego przyciskiem
„Drukuj”, jak z pozostałych raportów. W środku:

- **Co policzono** — wejście i ustawienia każdej analizy w zestawie.
- **Jak to powtórzyć** — wywołanie w Pythonie z **tymi samymi** argumentami, gotowe do
  wklejenia (sekwencja w całości, nie skrócona). Dla projektowania starterów także
  wiersz polecenia `blastn` z parametrami kontroli specyficzności.
- **Progi i kryteria** — odczytane ze stałych modułu w chwili tworzenia paczki (dla
  projektowania starterów: z zestawu argumentów wybranego profilu), więc zawsze zgodne
  z kodem.
- **Kod, który to policzył** — fragmenty czytane z działającego programu (moduł
  `inspect`), z nazwą pliku i numerami wierszy. Licencja GPL-3.0-or-later pozwala je
  kopiować i publikować.
- **Metodyka i źródła** — opis metody z modułu (wzory, kryteria, numery źródeł) i pełne
  cytowania. Treści publikacji program **nie przepisuje** — cytuje źródło, bo tekst
  artykułu należy do wydawcy.

Paczka bierze wszystko z samego programu, więc nie może rozjechać się z tym, co
naprawdę policzyło wynik. Test `tests/test_audit.py` sprawdza dodatkowo, że wywołanie
z paczki, puszczone jeszcze raz, daje **ten sam** wynik, który zapisała analiza.

dPCR nie ma karty „Analiza”: to trzy niezależne rachunki na jednej stronie (stężenie,
plan rozcieńczeń, dobór enzymu), każdy ze swoim przyciskiem przy swojej karcie.

#### Wersje wyników

**Nadpisanie zachowuje poprzedni wynik, jeśli nowy się od niego różni; gdy wychodzi
to samo — nic nie przybywa.** Ta sama zasada obowiązuje wszędzie:

- **w zestawie narzędzia** — policzenie tego samego wejścia jeszcze raz nadpisuje
  zapis, a poprzedni ląduje w `<zestaw>/versions/`. W oknie „Poprzednie wyniki” każda
  analiza ma pod sobą swoje wersje („⤷ poprzednia wersja”, data, wersja programu) —
  można je wczytać albo usunąć pojedynczo. Kafelek w karcie pokazuje `·N`, gdy analiza
  ma wcześniejsze wersje.
- **w projekcie, dla każdego genu** — ponowne policzenie tego samego genu nadpisuje
  `primers.json`, a poprzedni trafia do `<GEN>/versions/`. W karcie genu pojawia się
  wiersz „Poprzednie wersje wyniku (N)”: **„Co się zmieniło”** (lista różniących się
  pól), **„Pobierz ⤓”** i **„Usuń”**.

Wersje nie liczą się jako osobne analizy (spisy i liczniki ich nie widzą), a usunięcie
wersji nigdy nie rusza samego wyniku. Znaczniki czasu nie są różnicą — sam ponowny zapis
o tej samej treści nie zostawia wersji.

#### Powiązanie zestawu z projektem

W karcie „Zestaw” można (opcjonalnie) wskazać **projekt, którego ta analiza dotyczy**.
To **sam odnośnik**: zapisuje się w zestawie (`run.json`) i w każdej jego analizie
(`.gcres.json`) jako nazwa projektu i **data jego utworzenia** — w projekcie nie
przybywa nic. Dzięki temu:

- projekt pokazuje **„Powiązane analizy (poza projektem)”** w „Wynikach i podglądzie”
  i wymienia je w swoim raporcie HTML — znajduje je, przeglądając opisy zestawów;
- **usunięcie projektu nie zabiera analiz.** Program mówi wprost, ile zestawów zostanie
  na dysku, i daje — jako wyłączony domyślnie wybór — skasowanie ich przy okazji.
  W drugą stronę tym bardziej: usunięcie zestawu nie rusza projektu.
- zestaw po usuniętym projekcie pokazuje go jako „(projekt usunięty)” z datą — bo to
  nadal prawda o tej analizie.

Projekt rozpoznawany jest po **nazwie i dacie utworzenia** razem: sama data ma
rozdzielczość minuty (dwa projekty z tej samej minuty wyglądałyby jak jeden), a sama
nazwa nie odróżnia projektu usuniętego i założonego od nowa pod tą samą nazwą.

Koszt tego rozwiązania: skoro to odniesienie, a nie kopia, **skopiowanie samego folderu
projektu na inny komputer zostawia te analizy na starym komputerze** — projekt będzie o nich wiedział
tylko tam, gdzie leżą ich foldery.

Nazwy folderów narzędzi (`oligo`, `cloning`, `sanger`, `snp`, `methylation`,
`dpcr`) są zarezerwowane: projekt nie może się tak nazywać, bo leżałby w tym
samym miejscu.

Projektu wymagają tylko **Dane projektu**, **Startery** (projektowanie starterów)
i **Wyniki i podgląd** — projekt zbiera geny, ustawienia, wersję danych i raport.
W menu wszystkie trzy stoją **pod „Projektem”**, w gałęzi z wcięciem (widać ją też na
zwiniętym pasku ikon), i są przygaszone, dopóki żaden projekt nie jest otwarty.

### Dane: biblioteka programu a dane projektu

Dane są na dwóch poziomach i to rozróżnienie jest celowe:

| Gdzie | Co to jest | Kiedy dostępne |
|---|---|---|
| **Dane i bazy** | biblioteka całego komputera: **dodawanie** organizmów (z wbudowanej listy, po nazwie/taxid albo ręcznie — z plików na dysku **lub z podanego adresu do pobrania**), pobieranie ich danych i budowanie baz BLAST. **Nie blokuje niczego i nie świeci na czerwono** — brak pobrania to nie usterka programu. Usuwanie i poprawianie dodanych: okno „Moje organizmy” (przycisk „Zarządzaj organizmami…”) | zawsze |
| **Dane projektu** (pod „Projektem”) | organizm, wydanie i pliki, na których liczy **ten** projekt | tylko z otwartym projektem |
| **Dane do tej analizy** (karta narzędzia) | organizm, na którym policzy **ta** analiza, i wiersz z tym, co z niego wyjdzie | w narzędziach, które danych używają |

**Projektowanie starterów potrzebuje danych o organizmie najbardziej** (transkrypty,
egzony, off-target), więc wybór należy do projektu, a nie do programu — inaczej ten sam
projekt policzyłby się raz na myszy, raz na człowieku, zależnie od tego, co akurat było
ustawione. Na stronie **„Dane projektu”** wybiera się organizm z biblioteki (lista mówi,
czy dane tego wydania są kompletne) i pliki (program wypełnia je z profilu
organizmu); **„Zastosuj do projektu”** zapisuje wybór w `project.json` i przestawia
na niego program. Czego nie ma w bibliotece, tego nie da się wybrać — strona odsyła do
„Danych i baz”, bo tam się pobiera.

Wybór jest dwustopniowy. W polu **organizmu** jest ten sam katalog co w „Danych
i bazach”: najpierw **Moje organizmy** (także te dopisane ręcznie), potem wbudowane grupy
(zwierzęta i rośliny, bakterie, wirusy, grzyby, rośliny z Ensembl) z nazwami zwyczajowymi.
Wybrać można **każdy** — jeśli dla niego nic nie jest pobrane, program mówi to wprost
(„Dla organizmu *Mus musculus* nie ma jeszcze pobranych danych”) zamiast udawać, że takiego
organizmu nie ma. W polu **wydania** są **tylko dane, które są na dysku**; gdy nie ma
żadnych, przycisk **„Otwórz «Dane i bazy»” świeci się na czerwono**.

W karcie **klonowania** i **genotypowania SNP** jest własny wybór organizmu z biblioteki.
Dotyczy tylko tego narzędzia — niczego w programie nie przestawia. Gdy zestaw jest
**powiązany z projektem**, wybór jest **uzupełniony z projektu i zablokowany**, z informacją
o tym; zdjęcie blokady wymaga świadomego **„Zmień mimo to”** i ostrzega, że wynik nie będzie
wprost porównywalny z resztą projektu. To, na czym policzono, zapisuje się **w kopercie
analizy i w opisie zestawu**, a raport zestawu wypisuje to na okładce.

**Otwarcie projektu przestawia program na jego dane bez pytania** i mówi o tym w komunikacie.
Pytanie pojawia się tylko wtedy, gdy wyboru nie da się spełnić — bo tamtych plików nie ma
już na dysku; wtedy karta „Dane tego projektu” świeci się na czerwono i daje
**„Pobierz to wydanie”**.

### Klonowanie (startery do ORF)

Strona **„Klonowanie”** projektuje startery do wklonowania otwartej ramki odczytu
(od ATG do kodonu stop) do wektora:

- **ORF pochodzi z adnotacji CDS** (rekord GenBank albo plik GTF/GFF3 zapisany
  w indeksie) — program nie zgaduje ramki odczytu z sekwencji. Można też wkleić
  sam ORF.
- **Ogon 5′**: miejsce restrykcyjne (nazwa jak w REBASE, np. `EcoRI`) z zasadami
  ochronnymi (domyślnie 6) albo własna nakładka na wektor (Gibson / In-Fusion).
- **Część wiążąca** ma 18–30 nt i Tm ≥ 60 °C w warunkach reakcji; temperaturę
  przyłączania wybiera się po niej, nie po całym starterze.
- **Kontrole**: czy enzym nie tnie wewnątrz insertu, czy kodon stop zostaje
  (białko bez znacznika C-końcowego), czy ogon jest wielokrotnością 3 (fuzja
  N-końcowa), spinki i dimery całego startera, różnica Tm części wiążących.
- **Sekwencjonowanie Sangera** (karta 4): plan sprawdzenia konstruktu — ile
  reakcji i jakimi starterami odczytać cały produkt, z pokryciem obu nici.
  Starter leży 50–300 nt przed odczytywanym miejscem i musi pasować tylko
  w jednym miejscu sekwencji; brzegi wstawki zostają dla starterów z wektora
  (M13, T7, SP6, CMV). Użyteczny odczyt ustawia się na 300–900 zasad
  (domyślnie 700).

Indeks zbudowany wcześniejszą wersją programu nie ma położenia CDS — w „Dane
i bazy” pojawia się wtedy informacja „bez położenia ORF (CDS)” i przycisk
„Pobierz / uzupełnij w wybranym folderze” przebudowuje indeks z pobranych
plików (2–3 min, bez ponownego pobierania).

### Genotypowanie SNP

Strona **„Genotypowanie SNP”** projektuje oznaczenie dla jednego wariantu.
Wariant podajesz numerem **rs** (allele i położenie z Ensembl, sekwencja
z pobranego genomu albo z Ensembl) albo wklejasz własną sekwencję z zaznaczonym
SNP: `ACGT[A/G]TTCA` (działa też kod IUPAC: R, Y, S, W, K, M).

| Oznaczenie | Co dostajesz |
|---|---|
| **ARMS** (dwie reakcje) | dla każdego allelu starter z końcem 3′ na SNP i celowym drugim niedopasowaniem, plus starter wspólny |
| **tetra-ARMS** (jedna reakcja) | dwa startery zewnętrzne (prążek kontrolny) i dwa wewnętrzne; trzy prążki na żelu |
| **HRM** | krótki amplikon z SNP, przewidywane Tm obu homozygot i różnica między nimi |

Wariant niedopasowania program wybiera, licząc **trwałość końca 3′ startera na
matrycy każdego allelu** — to ona decyduje o wydłużaniu. HRM podaje też **klasę
SNP**: zamiany między parami A::T i G::C dają różnicę Tm 0,8–1,4 °C, a zamiany
zachowujące parę (C/G, A/T) poniżej 0,4 °C i wymagają dodania 15 % znanej
homozygoty.

Każde oznaczenie wymaga walidacji na próbkach o znanym genotypie; przy ARMS
w każdej reakcji musi być kontrola wewnętrzna.

### Metylacja

Strona **„Metylacja”** projektuje oznaczenia na DNA po konwersji wodorosiarczynem.
Wklejasz odcinek **genomowy, przed konwersją** (promotor, wyspa CpG) — konwersję
program liczy sam.

| Oznaczenie | Co dostajesz |
|---|---|
| **BSP** | para bez CpG w starterach: amplifikuje obie matryce tak samo, metylację odczytuje się z sekwencji produktu |
| **MSP** | osobna para dla matrycy zmetylowanej i niezmetylowanej, obie w tym samym miejscu |
| **MS-HRM** | krótki amplikon i przewidywana różnica Tm między produktem zmetylowanym a niezmetylowanym |

Po konwersji obie nici przestają być komplementarne, więc wybiera się jedną
(przełącznik „Nić”). Startery BSP muszą zawierać zamienione cytozyny — to one są
kontrolą pełnej konwersji; program pilnuje, żeby przynajmniej jedna była blisko
końca 3′. W MSP CpG powinno leżeć w ostatnich 3 nt końca 3′, a różnicowanie
matryc program mierzy trwałością końca 3′ na obu matrycach.

Program pokazuje też wyspy CpG (okno, G+C, obserwowane/oczekiwane CpG) — progi
są ustawieniem programu, nie normą.

### dPCR (cyfrowy PCR)

W karcie **5. Parametry** detekcja **„dPCR”** ogranicza amplikon do 200 bp
i wyłącza krzywą topnienia (odczyt jest końcowy). Osobna strona **„dPCR”**
liczy to, co przy cyfrowym PCR trzeba policzyć:

- **stężenie z rozkładu Poissona**: λ = −ln(1 − p), stężenie = λ / objętość
  partycji, 95 % przedział ufności i CV oszacowania. Zero partycji dodatnich
  daje tylko górną granicę („poniżej granicy wykrycia”), wszystkie dodatnie —
  informację o nasyceniu;
- **plan rozcieńczenia**: tabela λ, oczekiwanych partycji dodatnich i CV dla
  kolejnych rozcieńczeń, z podpowiedzią, które trafia najbliżej λ ≈ 1,59, gdzie
  CV jest najmniejsze;
- **trawienie DNA genomowego**: po wklejeniu amplikonu program pokazuje enzymy,
  które w nim nie tną — takim enzymem trawi się gDNA, żeby rozdzielić kopie
  leżące blisko siebie.

Objętość partycji i liczbę partycji podajesz sama — program nie zna parametrów
aparatów. Do publikacji dMIQE2020 wymaga m.in. liczby partycji analizowanych
i całkowitych, objętości partycji, sposobu ustawienia progu i stężenia
z przedziałem ufności.

## 6. Projekty, wyniki i eksport

**Raport HTML projektu** (`project_report.html` w folderze projektu, `index.html`
w folderze strategii, przycisk „Zbiorczy HTML”) jest interaktywny: przełącznik
strategii, lista genów z wyszukiwarką, podsumowanie i szczegóły genu w zakładkach.
To jeden plik — można go wysłać mailem.

**Projekt** to nazwany zestaw genów policzonych z tymi samymi ustawieniami.
Na stronie **Projektowanie** w polu **1. Projekt**:
- wpisz nową nazwę, a program utworzy projekt (folder w „folderze projektów”,
  domyślnie `results/`),
- w polu **3. Strategia projektowania** możesz zaznaczyć jedną albo obie strategie. Każda
  ma w projekcie własny podfolder (`pan-isoform/`, `main-variant/`),
- albo wybierz istniejący projekt z listy. Program wczyta jego ustawienia, a
  wpisane geny **dopisze** do projektu (gen już obecny zostanie przeliczony).
  Pole **Przelicz wszystkie geny projektu** liczy cały projekt od nowa.
  Gdy ustawienia różnią się od ustawień projektu, program zapyta, czy
  przeliczyć całość, żeby wszystkie geny były policzone tak samo.

Przycisk **Geny referencyjne…** (pole **2. Geny**) podaje kandydatów na geny referencyjne
z literatury dla wybranego organizmu (człowiek, mysz, szczur, drożdże, rzodkiewnik, danio)
i dopisuje zaznaczone do listy. To kandydaci, nie gotowy wybór: MIQE wymaga co najmniej
dwóch genów referencyjnych o stabilności sprawdzonej w twoich próbkach (geNorm, NormFinder).

Pole **2. Geny → Region DNA** — cel DNA (ChIP-qPCR, promotor, region genomu). Jeden
region w linii; program przyjmuje zapisy, które da się skopiować z przeglądarki
genomu albo z arkusza:

```
chr1:1,000,000-1,000,400 PROMOTOR      (także 1:1000000..1000400, bez „chr”)
chr1  1000000  1000400  PROMOTOR       (kolumny: spacje, tabulatory, średniki)
```

Numeracja od 1, oba końce włącznie, max 20 000 nt. Zamiast współrzędnych można
wkleić samą sekwencję DNA (kolejne oddziela pusta linia). Specyficzność liczona
jest na genomie (inne miejsca niż własny region) — potrzebny pobrany genom
(strona „Dane i bazy”).

Strona **Analizator oligo**: wklej dowolny starter lub sondę (i opcjonalnie drugie oligo),
a program poda Tm (w warunkach reakcji i Primer3), GC, spinkę, homodimer, dimery końca 3′,
heterodimer ze strukturą i ocenę według tych samych progów co przy projektowaniu.

**Dane referencyjne należą do projektu.** Każde uruchomienie zapisuje w projekcie
organizm, wydanie danych (np. `NCBI RefSeq GRCh38_latest`) oraz ścieżki do indeksu
i baz BLAST; historia uruchomień notuje wersję danych osobno dla każdego biegu. Gdy
otworzysz starszy projekt po pobraniu nowszych danych, program pokaże obie wersje i zapyta,
czy policzyć go **na danych projektu**, czy **na obecnych** (zmianę odnotuje w projekcie
i w raporcie). Wybór „na danych projektu” przestawia organizm, folder danych, indeks
i bazy BLAST, więc także specyficzność liczy się na tym, na czym projekt stał — dane są
trzymane wydaniami (`data/organisms/<Gatunek>/<wydanie>`), więc pobranie nowszego RefSeq
nie kasuje starszego. Jeśli plików projektu już nie ma, program powie to wprost i zaproponuje
pobranie tamtego wydania z powrotem.

Strona **Wyniki i podgląd**.

**Wyniki narzędzi zapisują się same.** Policzona analiza od razu trafia do projektu —
na stronach narzędzi nie ma przycisku „zapisz”, bo wszystkie wyniki i tak należą do
projektu i ogląda się je tutaj. Powtórzenie tego samego rachunku (to samo wejście i te
same ustawienia) nadpisuje poprzedni zapis; policzenie czegoś innego zakłada nową analizę.

Na stronie są:

- wybór projektu na górze, a pod nim karta projektu: strategie, liczba genów, daty,
  ustawienia, folder oraz akcje (raport zbiorczy, folder, **Usuń projekt**),
- lista genów z kolorowym statusem, karta laboratoryjna i wszystkie pary,
- **pasek ikon narzędzi** pod kartą projektu: projektowanie starterów, analizator oligo,
  klonowanie, genotypowanie SNP, metylacja i dPCR, każde z licznikiem analiz. Kliknięcie
  pokazuje analizy danego narzędzia — co weszło, z jakimi ustawieniami, kiedy powstały
  i w której wersji programu. Przy każdej są **Pobierz ⤓**, **Wczytaj do narzędzia**
  i **Przelicz ponownie**; w nagłówku **Wczytaj analizę ⤒** otwiera plik `.gcres.json`
  z dysku, a **Pobierz wszystko ⤓** pakuje cały projekt do jednego pliku ZIP. Projekt
  złożony z samych analiz dodatkowych (bez projektowania starterów) też ma pełny podgląd.
- **Pobierz raport** dla genu oraz **Raport projektu** dla całego projektu — oba jako
  jeden plik HTML. **PDF robi się z raportu** przyciskiem „Drukuj”: wychodzi na białej
  kartce, w języku, który jest w raporcie akurat ustawiony (PL/EN), i obejmuje dokładnie
  to, co dany plik zawiera — cały projekt albo jeden gen,
- **Dla recenzenta ⤓** — paczka o tym, **czym** policzono startery w tym projekcie:
  kod, wywołanie z użytymi parametrami, wiersz polecenia `blastn`, pełna lista progów
  profilu, metodyka i cytowania (opis wyżej, w „Narzędzia samodzielne”),
- **Zamówienie oligo** — arkusz Excel/CSV do zamówienia starterów i sond:
  najlepsza para każdego genu, wszystkie rekomendowane albo wszystkie pary;
  nazwy (`GEN_F`, `GEN_R`, `GEN_P`), sekwencje, skala, oczyszczanie, barwnik
  i wygaszacz sondy oraz zakładka „IDT bulk” z zapisem modyfikacji IDT
  (np. `/56-FAM/…/ZEN/…/3IABkFQ/`). Kody modyfikacji różnią się między
  dostawcami — sprawdź je przed zamówieniem,
- **Arkusz walidacji** — Excel do sprawdzenia par w laboratorium: krzywa standardowa
  z formułami (nachylenie, wydajność, R²), kontrole NTC i −RT, krzywa topnienia
  z przewidywaną Tm; wpisujesz tylko Cq, a arkusz ocenia kryteria (progi edytowalne),
- **Zgodność starterów** — raport projektu otwarty na macierzy gen × gen:
  dimery i dimery końca 3′ między starterami (i sondami) RÓŻNYCH genów w warunkach
  mastermiksu projektu; ważne przy multipleksie i wspólnym mastermiksie (Elnifro 2000);
  sekcja **Multipleks SYBR** sprawdza, czy produkty genów różnią się Tm topnienia
  (≥ 3 °C) i proponuje zestaw par rekomendowanych o największym odstępie,
- przy każdym genie odnośniki do baz gotowych par: **PrimerBank** (człowiek, mysz)
  i **qPrimerDB 2.0** (1172 organizmy); znalezioną parę wpisz w „Geny” jako
  `GEN F R`, a program ją sprawdzi,
- **Otwórz z dysku…** otwiera folder wyników spoza folderu projektów
  (działa bez części obliczeniowej).

Kolory: zielony = rekomendowana, bursztynowy = spełnia kryterium strategii, ale
off-target lub gDNA nie zostały sprawdzone albo zostały wykryte, czerwony = nie
spełnia kryterium.

Folder projektu:
```
project.json              nazwa, ustawienia, dane referencyjne (organizm i wydanie),
                          lista genów, historia uruchomień, wersja programu
project_report.html       raport projektu: drzewo wyników, PL/EN, wydruk do PDF
tools/                    analizy narzędzi dodatkowych (<narzędzie>/*.gcres.json)
main-variant/             wyniki strategii „wariant główny” (jeśli wybrana)
  index.html, summary.tsv, miqe_primers.xlsx, miqe_primers.tsv
  <GEN>/report.html, primers.xlsx, primers.tsv, primers.json
pan-isoform/              wyniki strategii pan-izoformowej (jeśli wybrana) — jak wyżej
```

## 7. Linia poleceń (bez okna)

```bash
.venv/bin/python -m gyracore_primer.engine.design genes.txt --mode pan --local-db data/organisms/Homo_sapiens/GRCh38.p14_RS_2026_11/refseq_rna.sqlite --blast-db data/organisms/Homo_sapiens/GRCh38.p14_RS_2026_11/blast/GCF_000001405.40_GRCh38.p14_rna
```

Sekwencje muszą być na dysku: `--local-db <indeks pobranych danych>`, własne
sekwencje w pliku FASTA (zapis w `genes.txt`) albo jeden gen z pliku GenBank
(`--gb`). Silnik nie łączy się z NCBI po sekwencje.

Plik `genes.txt` ma ten sam zapis co pole „Geny” (region, własne startery).
Materiał: `--material standard|ffpe|oligodt`. Organizm bez intronów: `--intronless`;
gospodarz: `--host-blast-db <baza RNA gospodarza> [--host-genome-db …] --host-name "Homo sapiens"`.

## 8. Metodyka i źródła

| Element | Kryterium | Źródło |
|---|---|---|
| Wariant główny / referencja | MANE Select → RefSeq Select → Ensembl canonical → „variant 1” → najdłuższy kodujący | Morales 2022; Ensembl |
| Źródła danych | tylko dane pobrane na dysk: NCBI RefSeq (wydania adnotacji RS_…), Ensembl / Ensembl Genomes (wydania), pliki użytkownika (GTF/GFF3), bakterie i wirusy: genom + GFF3 (PGAP) | O'Leary 2016; Dyer 2025; Yates 2022; Tatusova 2016; GFF3 |
| Geny bez intronów | para bez złącza, specyficzna dla wariantu; test gDNA pomija własne locus; DNaza i −RT obowiązkowo | Ye 2012; Bustin 2009 |
| Kontrola gospodarza | BLAST na transkryptach (i genomie) gospodarza, ta sama reguła wiązania | Ye 2012; Camacho 2009 |
| Wersje danych i metryczka | folder na wersję, sumy SHA-256, zdanie do metod | FIPS 180-4; Wilkinson 2016 (FAIR) |
| Tm, struktury | Primer3 + SantaLucia 1998; korekta soli SantaLucia z przeliczeniem Mg²⁺ | Untergasser 2012; von Ahsen 2011 |
| Złącze ekson–ekson | ≥ 12 nt 5′, 4–8 nt 3′ („Max 3′ match” = 8). Primer-BLAST wymaga po stronie 5′ tylko ≥ 7 nt; program wymusza więcej, żeby strona 3′ zmieściła się w „Max 3′ match” — kryterium ostrzejsze od domyślnego | Primer3/Primer-BLAST; NCBI 2020 |
| Specyficzność | ≥ 2 niedopasowania, w tym ≥ 2 w ostatnich 5 nt 3′; cele z ≥ 6 pomijane; produkty ≤ 4000 bp | Ye 2012 |
| BLAST | blastn-short, word 7, E 30000, bez maskowania niskiej złożoności | jak Primer-BLAST |
| Struktury w reakcji | Mg²⁺/dNTP/starter z mastermiksu | von Ahsen 2001 |
| Heurystyki (nie norma) | ≤ 3 ciągłe pary Watsona–Cricka na końcu 3′, dostępność matrycy — zwijany odcinek amplikonu, nie cały transkrypt (ViennaRNA) | praktyka laboratoryjna; benchmark PrimerBank |
| GC startera | 40–60 %, krok awaryjny 30–70 % (w granicach Primer3 20–80 %) | Untergasser 2012 |
| SNP w miejscach wiązania | Ensembl REST (dbSNP), MAF ≥ 1 %; SNP w 5 nt końca 3′ wyklucza rekomendację | Lefever 2013 |
| Struktura amplikonu | ViennaRNA w Ta, miejsca wiązania | Bustin & Huggett 2017 |
| Krzywa topnienia | model typu Polanda–Scheragi (NN SantaLucia 1998, pętle σ = 1,26·10⁻⁵, c = 1,8, dysocjacja nici): krzywa −dθ/dT (to, co HRM pokazuje jako −dF/dT), Tm, liczba pików, mapa topnienia. Model nie jest skalibrowany na pomiarach ani na uMELT — korzystaj z liczby i rozstawu pików | SantaLucia 1998; Blake 1999 (MELTSIM); Blossey & Carlon 2003; Poland 1974; Dwight 2011 (uMELT) |
| Sonda TaqMan (opcja) | Primer3 internal oligo, Tm +7–11 °C, bez G na 5′ | Primer Express; Primer3 |
| Raport | MIQE / MIQE 2.0 (+ tabela `miqe_primers.xlsx`) | Bustin 2009, 2025 |
| Własne startery | Primer3 `check_primers` + te same kontrole co przy projektowaniu | Untergasser 2012; Ye 2012 |
| FFPE / zdegradowane RNA | amplikon ≤ 100 bp | Antonov 2005 |
| Sonda standardowa / podwójnie wygaszana | 18–30 nt, Tm +7–11 °C / 20–36 nt, Tm +5–10 °C (MGB — nie, bo Tm tylko w płatnym programie) | Primer Express (wytyczne); IDT; Kutyavin 2000 |
| Zgodność starterów w projekcie | heterodimery i dimery 3′ między genami, progi profilu | Untergasser 2012; Elnifro 2000 |
| Gotowe pary | PrimerBank, qPrimerDB 2.0 (odnośniki) | Wang 2012; Li 2025 |
| Startery do klonowania | ORF z adnotacji CDS; część wiążąca Tm ≥ 60 °C; 6 zasad przed miejscem restrykcyjnym; kontrola miejsc w insercie | Addgene; MIT OCW 7.15; REBASE |
| Sekwencjonowanie Sangera | odczyt 300–900 zasad (dom. 700), starter 50–300 nt przed celem, niepowtarzalny w sekwencji, brzegi ze starterów wektora | Addgene; MIT OCW 7.15 |
| Genotypowanie SNP | ARMS (koniec 3′ na SNP + celowe drugie niedopasowanie), tetra-ARMS, HRM (klasa SNP, ΔTm homozygot) | Newton 1989; Ye 2001; Kwok 1990; Liew 2004 |
| Metylacja | konwersja wodorosiarczynem, wyspy CpG, BSP (bez CpG + kontrola konwersji), MSP (CpG przy końcu 3′), MS-HRM (ΔTm produktów) | Herman 1996; Clark 1994; Li 2002; Wojdacz 2007 |
| dPCR | λ = −ln(1 − p), stężenie = λ / objętość partycji, CI z przedziału Wilsona, CV najmniejsze przy λ ≈ 1,59; trawienie gDNA enzymem spoza amplikonu | dMIQE2020; Dube 2008 |
| RT z oligo(dT) | amplikon w ostatnich 1500 nt transkryptu, gdy możliwe | Ståhlberg 2004; Nolan 2006 |

Wyniki in silico wymagają walidacji: krzywa standardowa, krzywa topnienia
z jednym pikiem, NTC bez piku, kontrola −RT.

**Benchmark** (`docs/BENCHMARK.pl.md`, EN: `docs/BENCHMARK.md`): 294 pary myszy z PrimerBank, z czego
255 z wynikiem sekwencjonowania produktu oraz projektowanie dla 50 losowych
genów. Kontrola specyficzności odróżnia pary udane od nieudanych (93 % vs 81 % udanych),
ostrzeżenia o strukturach i uwagi z reguł Primer3 — nie; reguła końca 3′ profilu
restrykcyjnego okazała się za ostra. Na tej podstawie zmieniono metodykę (2.0.0), a cały
benchmark powtórzono (część 3): genów z rekomendowaną parą przybyło z 14 % na 36 %
(wariant główny) i z 46 % na 68 % (pan-izoformowa), żaden gen niczego nie stracił
(test McNemara, *p* ≤ 0,001), kosztem około trzykrotnie dłuższego projektowania.
Opisano też ograniczenia.

## 9. Wygląd, wersja, prywatność

Program i raporty HTML mają ciemny motyw i fioletową kolorystykę; wydruk (PDF)
przechodzi na białą kartkę z czarnym tekstem. Ikona (`assets/primer_design_icon.*`:
SVG, PNG, ICO) przedstawia helisę DNA ze strzałkami starterów F (nad helisą) i R
(pod helisą).

Numer wersji jest w `gyracore_primer/version.py`; widać go w pasku bocznym,
w raportach i w `primers.json`. Zmiany opisuje `CHANGELOG.md`. Polityka
prywatności, wyłączenie odpowiedzialności i zasady używania nazwy oraz logo
otwierają się ze stopki programu (pełne teksty: `docs/PRIVACY_POLICY.pl.md`,
`docs/DISCLAIMER.pl.md`, `docs/TRADEMARKS.pl.md`).

**Aktualizacje.** Program sam sprawdza, czy w repozytorium, z którego pochodzi,
jest nowsza wersja — raz dziennie przy starcie, a na żądanie przyciskiem
„Sprawdź aktualizacje” w „O programie”. Gdy jest nowsza, pokazuje okno z numerami
wersji i wpisem z historii zmian; aktualizacja (`git pull --ff-only` w folderze
programu) rusza dopiero po kliknięciu „Zaktualizuj teraz”. Nowa wersja działa po
ponownym uruchomieniu i program to proponuje.

- **Zmiana pierwszej liczby wersji to zmiana metodyki** — okno mówi wtedy wprost,
  że wyniki mogą się różnić od dotychczasowych. Numer wersji jest zapisany
  w każdym wyniku, więc starsze pozostają czytelne.
- **Własne zmiany w kodzie wstrzymują aktualizację.** Program nie nadpisuje
  niczego, co zmieniłaś: okno wypisuje, które pliki stoją na przeszkodzie,
  zamiast przycisku aktualizacji daje „Otwórz folder programu”, a scalenie nowej
  wersji z własnymi poprawkami zostaje po Twojej stronie (narzędzia kontroli
  wersji).
- Kopia rozpakowana z archiwum (bez `.git`) nie da się zaktualizować w ten
  sposób; przycisk jest wtedy nieaktywny z wyjaśnieniem.
- Sprawdzanie przy starcie można wyłączyć („O programie” → „Aktualizacje”).
  Jest to jedyne żądanie, jakie program wysyła z własnej inicjatywy: pobranie pliku
  z numerem wersji, bez danych o genach i bez identyfikatora użytkownika.

**Język (PL / EN).** Przełącznik na dole paska bocznego zmienia język okna,
komunikatów, logu obliczeń, raportów HTML i dokumentów prawnych
(`PRIVACY_POLICY.md`, `DISCLAIMER.md`). Wybór jest zapamiętywany. Z linii
poleceń: `--lang en`.

## 10. Układ projektu

```
main.py                      start programu:  py main.py  /  python3 main.py
gyracore_primer/           kod programu (nazwa pakietu jest pełna, żeby
    __init__.py              programy z rodziny GyraCore nie zajmowały sobie
    version.py  paths.py     nawzajem przestrzeni nazw)
    i18n.py  report.py  methods.py  audit.py (paczka dla recenzenta)
    gui/        app.py (okno), starter.py (uruchamianie, kontrola pakietów okna)
    engine/     design.py (silnik), assay.py, melt.py, compat.py
    assays/     cloning, sanger, snp, methyl, dpcr, oligo, dna, refgenes,
                validation, order, results
    data/       datasets (pobieranie, indeks, bazy BLAST), organisms, custom,
                ensembl, provenance, migrate, projects, runs
    system/     env, bridge, blast, net, update (sprawdzanie nowej wersji)
scripts/        gyracore_primer.sh, start_gyracore.ps1, pliki .bat
tests/          testy automatyczne (pytest)
packaging/      przepis PyInstallera, kreator Windows, AppImage
.github/        zasady wkładu, polityka bezpieczeństwa, szablony zgłoszeń, wydania
docs/           prywatność, zastrzeżenia, znaki towarowe, licencje bibliotek,
                benchmark (PL i EN)
assets/         ikony i grafika
bench/          benchmark na parach PrimerBank (skrypty i surowe wyniki)
examples/       przykładowy raport (HTML)
data/  results/  tworzone przez program (nie w repozytorium)
                results/<projekt>/ — projekty, results/<narzędzie>/<zestaw>/
                — analizy narzędzi samodzielnych
```

| Plik / folder | Rola |
|---|---|
| `main.py` | start: `py main.py` (Windows) albo `python3 main.py` |
| `scripts/GyraCore Primer Design.bat`, `scripts/start_gyracore.ps1` | start w Windows dwuklikiem / skrótem |
| `scripts/gyracore_primer.sh` | start okna w Linuksie (tworzy środowisko Pythona) |
| `gyracore_primer/gui/starter.py` | sprawdza biblioteki okna i uruchamia program |
| `gyracore_primer/gui/app.py` | okno programu |
| `gyracore_primer/engine/design.py` | silnik projektowania (obie strategie) |
| `gyracore_primer/engine/assay.py` | SNP (Ensembl), struktura amplikonu, krzywa topnienia |
| `gyracore_primer/engine/melt.py` | przewidywana krzywa topnienia (model Polanda–Scheragi) |
| `gyracore_primer/engine/compat.py` | zgodność starterów różnych genów (multipleks, płytka) |
| `gyracore_primer/assays/…` | klonowanie, sekwencjonowanie Sangera, SNP, metylacja, dPCR, analizator oligo, cel DNA, geny referencyjne, arkusz walidacji, zamówienie oligo |
| `gyracore_primer/data/datasets.py` | NCBI, pobieranie danych, lokalny indeks, bazy BLAST |
| `gyracore_primer/data/organisms.py` | wybór organizmu, genom referencyjny z adnotacją |
| `gyracore_primer/data/custom.py` | własny organizm z plików (genom + GTF/GFF3 albo transkryptom) |
| `gyracore_primer/data/ensembl.py` | źródło Ensembl / Ensembl Genomes |
| `gyracore_primer/data/provenance.py` | metryczka danych: źródło, wydanie, sumy SHA-256 |
| `gyracore_primer/data/projects.py` | projekty (nazwa, ustawienia, dopisywanie genów) |
| `gyracore_primer/data/runs.py` | nazwane zestawy wyników narzędzi samodzielnych |
| `gyracore_primer/data/migrate.py` | jednorazowa zmiana nazw folderów sprzed 1.18.0 |
| `gyracore_primer/system/env.py` | kontrola środowiska i instalacja |
| `gyracore_primer/system/blast.py` | BLAST+ bez administratora: wyszukiwanie i pobranie paczki NCBI |
| `gyracore_primer/system/bridge.py` | pomost: okno → część obliczeniowa |
| `gyracore_primer/system/net.py` | certyfikaty HTTPS (antywirus, sieć uczelni) |
| `gyracore_primer/report.py` | raporty HTML (PDF drukuje się z nich) |
| `gyracore_primer/methods.py` | opis metody i źródła (strona „O programie”) |
| `gyracore_primer/i18n.py` | tłumaczenia PL/EN |
| `gyracore_primer/paths.py` | ścieżki programu (assets, docs, ustawienia) |
| `gyracore_primer/version.py`, `CHANGELOG.md` | numer wersji i historia zmian |
| `requirements.txt`, `requirements-engine.txt`, `requirements-preview.txt` | pakiety: całość / obliczenia / samo okno |
| `LICENSE`, `docs/THIRD_PARTY_LICENSES.md`, `CITATION.cff` | licencja GPL-3.0, licencje bibliotek, cytowanie |
| `NOTICE` | warunek dodatkowy GPL 7(e): nazwa i logo GyraCore nie są objęte licencją (PL + EN) |
| `docs/TRADEMARKS.pl.md` (EN: `docs/TRADEMARKS.md`) | zasady używania nazw i logo GyraCore |
| `README.md` (EN), `README.pl.md` (PL) | instrukcja programu — wersja angielska i polska |
| `assets/README.md` | które pliki graficzne są znakiem, a które częścią programu |
| `docs/PRIVACY_POLICY.pl.md`, `docs/DISCLAIMER.pl.md` (+ EN) | prywatność i zastrzeżenia |
| `docs/BENCHMARK.pl.md` (EN: `docs/BENCHMARK.md`), `bench/` | benchmark na parach PrimerBank |

## Licencja i cytowanie

GyraCore Primer Design jest **wolnym oprogramowaniem** na licencji **GNU GPL v3.0 lub
późniejszej** (`LICENSE`, SPDX: `GPL-3.0-or-later`). Możesz go używać, kopiować, zmieniać
i rozpowszechniać, także w zmienionej wersji. Rozpowszechniając program albo jego
zmienioną wersję, musisz udostępnić jej kod źródłowy na tej samej licencji i zachować
informacje o autorach. Program jest dostarczany bez jakiejkolwiek gwarancji (zob. też
`DISCLAIMER.pl.md`).

Biblioteki instalowane osobno (Primer3, BLAST+, ViennaRNA, Biopython i inne) mają własne
licencje — lista w `docs/THIRD_PARTY_LICENSES.md`. Jak cytować program: `CITATION.cff`.

**Znaki GyraCore.** Licencja GPL pozwala czytać kod, poprawiać go i rozwijać — pod
warunkiem, że zmienioną wersję rozpowszechnia się z kodem źródłowym na tej samej
licencji. Zastrzeżenie dotyczy wyłącznie **nazwy i logo**.

Licencja GPL nie obejmuje nazw ani logo — zgodnie z jej punktem 7(e) prawa do nich nie są
udzielane (warunek dodatkowy zapisany w pliku `NOTICE`). „GyraCore”, nazwy programów
z rodziny GyraCore (np. „GyraCore Primer Design”), **logo główne i logo zrobione pod
konkretny program** są znakami właściciela; pliki `assets/primer_design_icon.*` nie są
objęte GPL. Niezmieniony program można rozpowszechniać pod jego nazwą i z jego logo.
Zmieniona wersja musi mieć inną nazwę i własne ikony, ale może podać, że jest „oparta na
GyraCore Primer Design”. Pełne zasady i lista rzeczy do zmiany w forku:
`docs/TRADEMARKS.pl.md` (EN: `TRADEMARKS.md`); w programie: „O programie” → „Znaki
towarowe” albo odnośnik w stopce okna.

## Źródła

[1] Morales J. et al. A joint NCBI and EMBL-EBI transcript set for clinical genomics and research (MANE). Nature 2022;604:310–315.

[2] Ye J. et al. Primer-BLAST: a tool to design target-specific primers for polymerase chain reaction. BMC Bioinformatics 2012;13:134.

[2b] NCBI Insights, 24.04.2020: „New feature added to Primer-BLAST to better design primers for expression assays” — „Max 3′ match” (the provided setting is 8) for primers spanning an exon–exon junction. ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/

[3] Untergasser A. et al. Primer3 — new capabilities and interfaces. Nucleic Acids Res 2012;40:e115.

[4] SantaLucia J. A unified view of polymer, dumbbell, and oligonucleotide DNA nearest-neighbor thermodynamics. PNAS 1998;95:1460–1465.

[5] Bustin SA et al. The MIQE guidelines. Clin Chem 2009;55(4):611–622; Bustin SA, Ruijter JM, van den Hoff MJB et al. MIQE 2.0. Clin Chem 2025;71(6):634–651.

[6] Primer3 2.x (libprimer3) manual: default structure thresholds 47 °C, PRIMER_MAX_POLY_X, PRIMER_MIN_GC / PRIMER_MAX_GC (20 / 80 %), exon–exon junction parameters.

[7] von Ahsen N, Wittwer CT, Schütz E. Oligonucleotide melting temperatures under PCR conditions. Clin Chem 2001;47:1956–1961.

[8] Chou Q. et al. Prevention of pre-PCR mis-priming and primer dimerization improves low-copy-number amplifications. Nucleic Acids Res 1992;20:1717–1723.

[9] Dieffenbach CW, Lowe TM, Dveksler GS. General concepts for PCR primer design. PCR Methods Appl 1993;3:S30–S37.

[10] Lorenz R. et al. ViennaRNA Package 2.0. Algorithms Mol Biol 2011;6:26.

[11] von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction algorithms for Tm prediction — recommendations for Primer3. Brief Bioinform 2011;12(5):514–517.

[12] O'Leary NA et al. Reference sequence (RefSeq) database at NCBI: current status, taxonomic expansion, and functional annotation. Nucleic Acids Res 2016;44(D1):D733–D745.

[13] Bustin SA, Huggett JF. qPCR primer design revisited. Biomol Detect Quantif 2017;14:19–28.

[14] Lefever S. et al. Single-nucleotide polymorphisms and other mismatches reduce performance of quantitative PCR assays. Clin Chem 2013;59:1470–1480.

[15] Camacho C. et al. BLAST+: architecture and applications. BMC Bioinformatics 2009;10:421.

[16] Taylor SC et al. The ultimate qPCR experiment: producing publication quality, reproducible data the first time. Trends Biotechnol 2019;37:761–774.

[17] Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer design guidelines; Primer3 manual (internal oligo). Manufacturer material, not peer-reviewed; the link could not be confirmed (checked 2026-11-27). The rules taken from it are backed by peer-reviewed sources: [66, 67] (dual-labelled probe, probe Tm above the primers’) and [68, 69] (no G at the 5′ end).

[18] Dwight Z, Palais R, Wittwer CT. uMELT: prediction of high-resolution melting curves and dynamic melting profiles of PCR products. Bioinformatics 2011;27:1019–1020.

[19] Marmur J, Doty P. Determination of the base composition of deoxyribonucleic acid from its thermal denaturation temperature. J Mol Biol 1962;5:109–118.

[20] Martin FJ et al. Ensembl 2023. Nucleic Acids Res 2023;51(D1):D933–D941.

[21] NCBI. RefSeq Select (human and mouse) — www.ncbi.nlm.nih.gov/refseq/refseq_select; NCBI Eukaryotic Genome Annotation Pipeline (annotated RefSeq genomes).

[22] Ståhlberg A, Håkansson J, Xian X, Semb H, Kubista M. Properties of the reverse transcription reaction in mRNA quantification. Clin Chem 2004;50:509–515.

[23] Nolan T, Hands RE, Bustin SA. Quantification of mRNA using real-time RT-PCR. Nat Protoc 2006;1:1559–1582.

[24] Antonov J. et al. Reliable gene expression measurements from degraded RNA by quantitative real-time PCR depend on short amplicons and a proper normalization. Lab Invest 2005;85:1040–1050.

[25] Kutyavin IV et al. 3′-minor groove binder-DNA probes increase sequence specificity at PCR extension temperatures. Nucleic Acids Res 2000;28:655–661.

[26] Integrated DNA Technologies. Two quenchers are better than one — double-quenched probes decrease background fluorescence. IDT DECODED. Manufacturer material, not peer-reviewed; the link could not be confirmed (checked 2026-11-27). The mechanism is described in peer-reviewed work: quenching falls off with fluorophore–quencher distance [70], so a second, internal quencher helps in longer probes.

[27] Elnifro EM, Ashshi AM, Cooper RJ, Klapper PE. Multiplex PCR: optimization and application in diagnostic virology. Clin Microbiol Rev 2000;13:559–570.

[28] Wang X, Spandidos A, Wang H, Seed B. PrimerBank: a PCR primer database for quantitative gene expression analysis, 2012 update. Nucleic Acids Res 2012;40:D1144–D1149.

[29] Li X. et al. qPrimerDB 2.0: an updated comprehensive gene-specific qPCR primer database for 1172 organisms. Nucleic Acids Res 2025;53(D1):D205–D210.

[30] Blake RD et al. Statistical mechanical simulation of polymeric DNA melting with MELTSIM. Bioinformatics 1999;15:370–375.

[31] Blossey R, Carlon E. Reparametrizing loop entropy weights: Effect on DNA melting curves. Phys Rev E 2003;68:061911. doi:10.1103/PhysRevE.68.061911.

[32] Poland D. Recursion relation generation of probability profiles for specific-sequence macromolecules with long-range correlations. Biopolymers 1974;13:1859–1871; Tøstesen E. et al. Speed-up of DNA melting algorithm with complete nearest neighbor properties. Biopolymers 2003;70:364–376.

[33] Dyer SC et al. Ensembl 2025. Nucleic Acids Res 2025;53(D1):D948–D957.

[34] Yates AD et al. Ensembl Genomes 2022: an expanding genome resource for non-vertebrates. Nucleic Acids Res 2022;50(D1):D996–D1003.

[35] Tatusova T et al. NCBI prokaryotic genome annotation pipeline. Nucleic Acids Res 2016;44(14):6614–6624.

[36] The Sequence Ontology Project. Generic Feature Format Version 3 (GFF3) specification — github.com/The-Sequence-Ontology/Specifications/blob/master/gff3.md.

[37] Ensembl. Ensembl Canonical transcript — www.ensembl.org/info/genome/genebuild/canonical.html.

[38] NIST. Secure Hash Standard (SHS), FIPS PUB 180-4. Gaithersburg (MD): National Institute of Standards and Technology; 2015. doi:10.6028/NIST.FIPS.180-4.

[39] Wilkinson MD et al. The FAIR Guiding Principles for scientific data management and stewardship. Sci Data 2016;3:160018.

[40] Vandesompele J et al. Accurate normalization of real-time quantitative RT-PCR data by geometric averaging of multiple internal control genes. Genome Biol 2002;3(7):research0034.

[41] Andersen CL, Jensen JL, Ørntoft TF. Normalization of real-time quantitative reverse transcription-PCR data: a model-based variance estimation approach to identify genes suited for normalization, applied to bladder and colon cancer data sets. Cancer Res 2004;64(15):5245–5250.

[42] Teste MA et al. Validation of reference genes for quantitative expression analysis by real-time RT-PCR in Saccharomyces cerevisiae. BMC Mol Biol 2009;10:99.

[43] Czechowski T et al. Genome-wide identification and testing of superior reference genes for transcript normalization in Arabidopsis. Plant Physiol 2005;139(1):5–17.

[44] McCurley AT, Callard GV. Characterization of housekeeping genes in zebrafish: male-female differences and effects of tissue type, developmental stage and chemical treatment. BMC Mol Biol 2008;9:102.

[45] Ririe KM, Rasmussen RP, Wittwer CT. Product differentiation by analysis of DNA melting curves during the polymerase chain reaction. Anal Biochem 1997;245(2):154–160.

[46] Giglio S, Monis PT, Saint CP. Demonstration of preferential binding of SYBR Green I to specific DNA fragments in real-time multiplex PCR. Nucleic Acids Res 2003;31(22):e136.

[47] Addgene: Plasmid Cloning by PCR (with Protocols). addgene.org/protocols/pcr-cloning/ (18–21 bp of annealing sequence; 3–6 bases before the restriction site; the enzyme must not cut inside the insert; annealing temperature from the Tm of the annealing part). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).

[48] MIT OpenCourseWare 7.15 Experimental Molecular Genetics, Spring 2015: General guidelines for primer design (MIT7_15S15_Primer_design.pdf; primer 18–22 nt, Tm 55–65 °C, GC 40–60 %; 4–8 extra bases 5′ of the restriction site; start and stop codons; frame match with an N- and C-terminal tag; overlap with Tm ≥ 60 °C). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).


[50] Roberts RJ, Vincze T, Posfai J, Macelis D. REBASE: a database for DNA restriction and modification: enzymes, genes and genomes. Nucleic Acids Res 2023;51(D1):D629–D630 (enzyme recognition sites; data via Biopython Bio.Restriction).

[51] Addgene: Protocol — How to Perform Sequence Analysis. addgene.org/protocols/sequence-analysis/ (the primer must match only once in the whole construct; 50–300 nt from the region to be read; a good reaction gives 300–900 bases of usable read; the start and the end of a read are often unreliable). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).

[52] Newton CR, Graham A, Heptinstall LE, et al. Analysis of any point mutation in DNA. The amplification refractory mutation system (ARMS). Nucleic Acids Res 1989;17(7):2503–2516.

[53] Ye S, Dhillon S, Ke X, Collins AR, Day IN. An efficient procedure for genotyping single nucleotide polymorphisms. Nucleic Acids Res 2001;29(17):e88.

[54] Kwok S, Kellogg DE, McKinney N, et al. Effects of primer-template mismatches on the polymerase chain reaction: human immunodeficiency virus type 1 model studies. Nucleic Acids Res 1990;18(4):999–1005.

[55] Liew M, Pryor R, Palais R, et al. Genotyping of single-nucleotide polymorphisms by high-resolution melting of small amplicons. Clin Chem 2004;50(7):1156–1164.

[56] Wittwer CT, Reed GH, Gundry CN, Vandersteen JG, Pryor RJ. High-resolution genotyping by amplicon melting analysis using LCGreen. Clin Chem 2003;49(6 Pt 1):853–860.

[57] Herman JG, Graff JR, Myöhänen S, Nelkin BD, Baylin SB. Methylation-specific PCR: a novel PCR assay for methylation status of CpG islands. Proc Natl Acad Sci USA 1996;93(18):9821–9826.

[58] Clark SJ, Harrison J, Paul CL, Frommer M. High sensitivity mapping of methylated cytosines. Nucleic Acids Res 1994;22(15):2990–2997.

[59] Li LC, Dahiya R. MethPrimer: designing primers for methylation PCRs. Bioinformatics 2002;18(11):1427–1431.

[60] Wojdacz TK, Dobrovic A. Methylation-sensitive high resolution melting (MS-HRM): a new approach for sensitive and high-throughput assessment of methylation. Nucleic Acids Res 2007;35(6):e41.

[61] Gardiner-Garden M, Frommer M. CpG islands in vertebrate genomes. J Mol Biol 1987;196(2):261–282.

[62] dMIQE Group; Huggett JF. The Digital MIQE Guidelines Update: Minimum Information for Publication of Quantitative Digital PCR Experiments for 2020. Clin Chem 2020;66(8):1012–1029.

[63] Huggett JF, Foy CA, Benes V, et al. The digital MIQE guidelines: Minimum Information for Publication of Quantitative Digital PCR Experiments. Clin Chem 2013;59(6):892–902.

[64] Dube S, Qin J, Ramakrishnan R. Mathematical analysis of copy number variation in a DNA sample using digital PCR on a nanofluidic device. PLoS One 2008;3(8):e2876.

[65] Whale AS, Huggett JF, Tzonev S. Fundamentals of multiplexing with digital PCR. Biomol Detect Quantif 2016;10:15–23.

[66] Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with fluorescent dyes at opposite ends provide a quenched probe system useful for detecting PCR product and nucleic acid hybridization. PCR Methods Appl 1995;4(6):357–362 (dual-labelled probe — the original hydrolysis probe).

[67] Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res 1996;6(10):986–994 (the hydrolysis-probe method: the probe must bind the template before the polymerase reaches it — hence a probe Tm above the primers').

[68] Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: using the inherent quenching of deoxyguanosine nucleotides. Anal Biochem 2001;290(1):89–97 (deoxyguanosine quenches fluorescein — hence no G at the probe's 5′ end).

[69] Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of primary and secondary structure of oligodeoxyribonucleotides on the fluorescent properties of conjugated dyes. Nucleic Acids Res 2002;30(9):2089. doi:10.1093/nar/30.9.2089 (how neighbouring G and oligonucleotide structure affect the dye signal).

[70] Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy transfer and contact-mediated quenching in oligonucleotide probes. Nucleic Acids Res 2002;30(21):e122 (quenching falls off with fluorophore–quencher distance; hence an internal quencher makes sense in longer probes).
