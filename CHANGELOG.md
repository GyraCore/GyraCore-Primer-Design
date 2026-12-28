# Historia zmian — GyraCore Primer Design

Numeracja wersji: `MAJOR.MINOR.PATCH` (zmiana metodyki / nowe funkcje / poprawki).
Numer wersji jest w `gyracore_primer/version.py`; widać go w programie, w raportach HTML
oraz w pliku `primers.json` każdego wyniku.

## 4.9.2 — 2026-12-28
**Rozwijane menu jest gotowe, zanim okno się pokaże.** To było zwykłe złe
ustawienie kolejności: menu jest osobnym oknem, trzymanym w pogotowiu poza
ekranem, a przygotowywano je **200 ms po** odsłonięciu okna programu. Przez te
dwie dziesiąte sekundy pierwsze kliknięcia trafiały w menu, które jeszcze się
nie załadowało — dokładnie tak, jak to opisałaś. Teraz przygotowuje się przed
pokazaniem okna (i tak rysuje się niewidocznie), a późniejsza próba została
jako zapasowa. Zmierzone na starcie: gotowe w 3032 ms zamiast 3854 ms, czyli
**przed** odsłonięciem, a nie po.

**Układ ma ostatnie słowo, zanim cokolwiek widać.** Zawijanie tekstu do
szerokości jest celowo odroczone (`fitwrap`), żeby ciągnięcie krawędzi okna nie
przeliczało go na każdy piksel. Przy starcie ten odroczony przelicznik mógł
wypaść już po pokazaniu okna — a gdy tekst przełamie się z dwóch linii na
jedną, wszystko pod nim przeskakuje. Przed odsłonięciem okna program wymusza
teraz dokończenie układu i stosuje wszystkie czekające przeliczenia
(`_settle_layout`, `_flush_wraps`), więc nie ma już czego dopowiadać na widoku.

Uczciwe zastrzeżenie: **drugiej rzeczy nie udało mi się odtworzyć u siebie**.
Na wirtualnym ekranie, na którym testuję, elementy dostają prawdziwe rozmiary
dopiero przy mapowaniu okna — to artefakt tego środowiska, nie Windowsa.
Poprawka trafia dokładnie w moment, w którym u Ciebie okno się odsłania, ale
potwierdzić ją może dopiero Twój komputer.

## 4.9.1 — 2026-12-28
**Po przełączeniu języka znikały projekty.** Zgłoszenie brzmiało jak rozdzielenie
danych na polskie i angielskie — i dobrze, że zabrzmiało, bo pod spodem siedziało
co innego. Sprawdzone: projekty leżą w jednym folderze `results` niezależnie od
języka, a lista czyta po prostu dysk. Nic nie jest rozdzielone.

Winowajcą było przyspieszenie rysowania. Lista projektów przerysowuje się tylko
wtedy, gdy jej treść się zmieniła — porównuje „podpis" zawartości. Ten podpis
trzymany był **przy oknie**, a nie przy karcie. Po przebudowie okna (czyli przy
zmianie języka) karta była nowa i pusta, ale podpis zostawał stary, więc
przerysowanie uznawano za zbędne i karta zostawała pusta **na zawsze**. Projekt
był przez cały czas otwarty — i właśnie dlatego dało się wejść w etapy, które bez
projektu są zablokowane. To nie była niespójność, tylko jedna rzecz źle narysowana.

Podpis mieszka teraz **przy karcie**: nowa karta nie ma żadnego podpisu, więc
zawsze się wypełnia. Przy okazji lista projektów odświeża się po przebudowie
zawsze, a nie tylko wtedy, gdy akurat były wczytane wyniki. Ta sama pułapka
w „Danych i bazach" była już zabezpieczona — dopisałam tam komentarz i test, żeby
nikt tego zabezpieczenia nie usunął jako zbędnego.

**A raporty już są dwujęzyczne** — i to od dawna. Każdy raport powstaje z wersją
polską i angielską naraz, w jednym pliku, z przełącznikiem w środku; pokazuje
się ta, która pasuje do języka programu. Czyli dokładnie to, co proponowałaś:
nikt nie musi nic przeliczać, żeby zajrzeć do projektu zrobionego przez kogoś
w drugim języku.

## 4.9.0 — 2026-12-25
**Program dostosowuje się teraz do maszyny, na której jest otwarty.** Na
laptopie odłączonym od ładowarki procesor sam się zwalnia — tego żaden program
nie przeskoczy. Może natomiast robić **mniej roboty**, kiedy widzi, że komputer
nie nadąża.

I widzi to **z pomiaru**, nie z nazwy sprzętu. Przy każdym przewijaniu program
mierzy czas własnych klatek. Jeśli mediana przekroczy 22 ms (czyli mniej niż
45 klatek na sekundę — oko widzi to jako szarpanie), animacja ustępuje miejsca
**jednemu skokowi na kliknięcie kółkiem**, dokładnie tak jak przy pulpicie
zdalnym. Gdy pojedyncze skoki znów idą poniżej 12 ms, animacja wraca. Bez tej
drogi powrotnej tryb oszczędny byłby pułapką bez wyjścia, bo sam niczego nie
mierzy.

Bateria jest drugą, niezależną przesłanką: na Windows program pyta system
(`GetSystemPowerStatus`), na Linuksie czyta `/sys/class/power_supply`. Przy
pracy na baterii program dodatkowo **nie podkręca zegara systemowego do 1 ms** —
to kosztowało prąd, a przy braku animacji nic nie dawało.

Zapis pomiarów (`GYRACORE_SCROLL_DEBUG=1`) mówi teraz, która z trzech przesłanek
zadziałała: pulpit zdalny, bateria czy zmierzona wolność maszyny.

Cała ta logika mieszka w `gyracore_primer/system/display.py`, a nie w pliku
okna — to pytanie o maszynę, nie o widżety. Dzięki temu sprawdzają ją testy
także tam, gdzie nie ma w ogóle ekranu (na przykład w CI).

Ciekawostka z testów: wirtualny ekran, na którym chodzą testy okna, sam jest
na tyle wolny, że program **wykrył to i przeszedł w tryb oszczędny z własnej
woli** — przez co pierwsze podejście do testu porównawczego się posypało. To
najlepszy dowód, że mechanizm działa na nieprzewidzianej maszynie, a nie tylko
tam, gdzie go wpisano.

## 4.8.11 — 2026-12-25
**Zgłoszenie bezpieczeństwa w Pillow: tego programu nie dotyczy — i jest to
teraz pilnowane testami.** GitHub zgłosił lukę w Pillow (`ImageMath`:
`INT32_MIN` dzielone lub modulo przez −1 przepełnia się i proces ginie na
`SIGFPE`). Poprawionej wersji **nie ma** — zgłoszenie obejmuje wszystkie wydania
do 13.0.0 włącznie — więc nie ma czego podbić w `requirements.txt`.

Żeby ta luka cokolwiek zrobiła, potrzebne są dwie rzeczy naraz: obraz
z niepewnego źródła i `ImageMath` liczące na jego pikselach. Ten program nie
robi ani jednego, ani drugiego. Sprawdzone w kodzie: `ImageMath` nie występuje
nigdzie, a **każdy** otwierany obraz to własna ikona PNG programu, jadąca
w paczce (`assets/`). Nie ma ścieżki, którą trafiłby tu plik wybrany przez
użytkownika, ani TIFF, ani żadnej arytmetyki na pikselach.

To była prawda w dniu zgłoszenia. Żeby została prawdą, dwa testy czytają teraz
kod: pierwszy pada, gdy `ImageMath` pojawi się gdziekolwiek, drugi — gdy
program otworzy obraz spoza własnych zasobów. Wtedy trzeba będzie tę ocenę
zrobić od nowa, zamiast polegać na tym, co kiedyś sprawdziłam.

To wydanie nie zmienia działania programu — nie ma potrzeby go instalować, jeśli
masz 4.8.10.

## 4.8.10 — 2026-12-21
**Przerwanie pobierania to nie błąd.** Kliknięcie „Przerwij" kończyło się
okienkiem z czerwonym krzyżykiem i napisem `CancelledError: przerwano
pobieranie`. To była decyzja użytkownika, a nie usterka — i w dodatku nic nie
mówiła o tym, co się stało z już pobranymi megabajtami.

Teraz program pisze pod folderem danych: **„Pobieranie przerwane. To, co już
się pobrało, zostaje — następnym razem program ruszy od tego miejsca"**, i daje
krótkie potwierdzenie w rogu. Żadnego okna do odklikania, bo nie ma czego
potwierdzać.

I to nie jest obietnica na wyrost: pobrany fragment zostaje w pliku `.part`,
a kolejna próba dociąga resztę nagłówkiem `Range`, po sprawdzeniu, że fragment
pochodzi z tego samego pliku (`data/datasets.py`). Wszystkie cztery wątki, które
pobierają dane, rozróżniają teraz przerwanie od awarii, zanim cokolwiek trafi
na ekran. Cztery testy tego pilnują — w tym jeden na działającym oknie, że przy
przerwaniu nie pojawia się żadne okno błędu ani ostrzeżenia.

Projektowanie starterów przerywa się poprawnie od dawna (zapisuje raport dla
już policzonych genów), więc zmiana dotyczy wyłącznie pobierania danych.

## 4.8.9 — 2026-12-18
**Program na pulpicie zdalnym rysuje teraz dużo mniej.** Zgłoszenie brzmiało
nietypowo: na laptopie chodzi dobrze, a na serwerze „tysiąc razy lepszym" —
nie. Okazało się, że do serwera idzie połączenie **pulpitem zdalnym**, a wtedy
moc tamtej maszyny nie ma nic do rzeczy: każde przerysowanie okna leci przez
sieć. Płynne przewijanie prosiło o nową klatkę tak często, jak pozwalała pętla
zdarzeń, więc jedno kliknięcie kółkiem zamieniało się w dziesiątki osobnych
aktualizacji ekranu do wysłania.

Przy ekranie zdalnym kółko przesuwa treść **jednym skokiem**, jak w zwykłym
programie, a kręciołki ładowania obracają się czterokrotnie wolniej. Zmierzone
na działającym oknie, to samo przewinięcie o 600 px (pięć kliknięć):

| tryb | aktualizacji ekranu |
|---|---|
| lokalny | 104 |
| zdalny | **5** |

**Menu nie zmienia już szerokości przy zmianie języka.** Szerokość liczyła się
z pozycji w bieżącym języku, więc po przełączeniu PL↔EN okno zmieniałoby
szerokość paska. Teraz mierzone są oba języki naraz i wychodzi jedna szerokość
— zgodnie z zasadą, że okno nie ma podskakiwać.

Wykrywanie: na Windows `SM_REMOTESESSION` (to samo, czym mierzy się sesję
pulpitu zdalnego), na Linuksie `SSH_CONNECTION` albo `DISPLAY` wskazujący na
inną maszynę. Można to wymusić w obie strony zmienną `GYRACORE_REMOTE=1` lub
`=0` — i tak właśnie oba tryby da się porównać na jednym komputerze. Zapis
pomiarów (`GYRACORE_SCROLL_DEBUG=1`) mówi teraz również, w którym trybie
powstał.

## 4.8.8 — 2026-12-18
**Połączenie, które tylko ogląda certyfikat, nie będzie już proponować
zepsutych protokołów.** Gdy program trafi na błąd certyfikatu (antywirus, sieć
uczelni), otwiera połączenie wyłącznie po to, żeby **odczytać** przedstawiony
certyfikat i pokazać Ci, kto go podpisał. Takie połączenie z założenia niczego
nie weryfikuje — i to zostaje, bo o to w nim chodzi. Ale sam kontekst TLS
dopuszczał też TLS 1.0 i 1.1, które są złamane; odmowa nic tu nie psuje.
Minimum jest teraz zapisane wprost (TLS 1.2), zamiast polegać na domyślnej
wartości, która zależy od wersji Pythona. Zgłoszone przez CodeQL
(`py/insecure-protocol`) na `system/net.py`.

Kontekst dostał własną nazwę (`inspect_context`), więc widać, do czego służy,
i trzy testy pilnują: że minimum to TLS 1.2, że **nadal** niczego nie
weryfikuje (inaczej przechwycone połączenie wywalałoby się zamiast pokazać
certyfikat), i że `fetch_chain` nie buduje sobie kontekstu po swojemu.
Sprawdzone na żywym połączeniu: łańcuch z pypi.org nadal czyta się w całości
(3 certyfikaty).

## 4.8.7 — 2026-12-18
**Numer na wydaniu nie zgadzał się z numerem w plikach — i już się nie zgodzi
po cichu.** Tag postawiony **przed** zmergowaniem podbicia wersji budował stary
kod: strona wydania pokazywała nowy numer, a pliki w środku miały stary. Tak
powstały dwa wydania o przesuniętym numerze:

| wydanie | pliki w środku | co faktycznie niesie |
|---|---|---|
| v4.8.5 | 4.8.4 | to samo co v4.8.4 (ten sam commit) |
| v4.8.6 | 4.8.5 | **ma** poprawkę pobierania danych z 4.8.5 |

Opublikowanego tagu nie da się przesunąć, a wydania przebudować, więc tamte dwa
zostają takie, jakie są — **v4.8.6 działa i niesie poprawkę pobierania**, tylko
pliki w nim nazywają się 4.8.5. Numer 4.8.6 jest zajęty, dlatego to wydanie jest
4.8.7: tag, `version.py`, `CITATION.cff` i nazwy plików mówią to samo.

Żeby to się nie powtórzyło, budowa wydania zaczyna się teraz od sprawdzenia,
czy tag zgadza się z `gyracore_primer/version.py`. Jeśli nie — **nic się nie
buduje**, a komunikat mówi, co podbić i co zrobić po kolei. Sprawdzone na obu
prawdziwych przypadkach: `v4.8.6` + wersja `4.8.5` oraz `v4.8.5` + wersja
`4.8.4` zostają zatrzymane, a zgodna para przechodzi.

**Kolejność przy wydawaniu** (ta sama, która zawiodła): najpierw podbij wersję
i zmerguj, **potem** pobierz zmergowany `main` i dopiero na nim postaw tag.

## 4.8.5 — 2026-12-16
**Pobieranie danych nie ruszało — mój błąd z 4.8.3.** Okno postępu brało
przyciemnienie programu, zanim samo powstało (`dim_for(self)` przed
`super().__init__()`), więc nie miało się do czego podpiąć i jego budowa
kończyła się wyjątkiem. Skutek na ekranie: kliknięcie „Pobierz" nie pokazywało
nic, wątek pobierania nigdy nie startował, a program zostawał oznaczony jako
zajęty — przy drugim kliknięciu wyskakiwało tylko „Trwa: przygotowanie danych"
i nic się nie działo. Dotyczyło 4.8.3 i 4.8.4. Teraz okno powstaje pierwsze,
a przyciemnienie po nim. Dołożone dwa zabezpieczenia: `dim_for` oddaje
przyciemnienie od razu, gdy nie ma się do czego podpiąć, a awaria okna postępu
nie zatrzymuje już samej operacji — praca jest ważniejsza niż okienko, które ją
pokazuje. Test otwiera teraz każde okno programu i sprawdza, że widać je na
ekranie; tego testu wcześniej nie było i dlatego nikt tego nie złapał.

**Zamiast wykładu — do czego to służy.** Przy brakujących pakietach na stronie
„Środowisko” stał akapit tłumaczący, czym jest dana biblioteka. Teraz jest
jedna linia z tym, co faktycznie przydatne: **„Potrzebne do: Startery,
Genotypowanie SNP”** — czyli których analiz brak dotyczy. Lista bierze się
z wymagań narzędzi, więc nie rozjedzie się z kodem.

**„Genotypowanie SNP” nie mieści się w menu.** Rozwinięte menu miało na sztywno
250 px i ucinało najdłuższą pozycję w połowie. Szerokość wylicza się teraz
z samych pozycji, więc nowa pozycja ani dłuższe tłumaczenie też się nie utną.
Test mierzy prawdziwe widżety w obu językach.

## 4.8.4 — 2026-12-16
**Czego zabrakło w 4.8.3** — wydanie 4.8.3 było już zbudowane, zanim te
poprawki powstały.

**ViennaRNA da się wreszcie pobrać przyciskiem — też z zainstalowanej paczki.**
Zainstalowana kopia niesie własnego Pythona i nie ma pipa, więc dotąd przy tej
pozycji stał tylko napis „uruchom program z kodu źródłowego”. To nie jest
odpowiedź dla kogoś, kto zainstalował program kreatorem. Teraz jest przycisk
„Zainstaluj”: program pobiera plik zbudowany dokładnie pod swojego Pythona
i swój system, sprawdza sumę kontrolną z indeksu i rozpakowuje do folderu
użytkownika — bez uprawnień administratora, tak samo jak pobiera BLAST+.
Licencyjnie nic się nie zmienia: paczka programu **nadal nie niesie** ViennaRNA,
bo jej nie wolno rozpowszechniać razem z programem; pobranie jej z własnego
indeksu na własny komputer to nie jest rozpowszechnianie — dokładnie to samo
dzieje się przy instalacji z kodu źródłowego. Sprawdzone na zbudowanej paczce:
przed pobraniem `ViennaRNA: not installed`, po pobraniu
`ViennaRNA 2.8.0 (from ~/.local/share/gyracore-primer-design/packages)`,
a sama biblioteka liczy strukturę: `(((...(((...)))...))) −7,00 kcal/mol`.

**Wyjaśnienia przy pozycjach środowiska były po polsku także w wersji
angielskiej.** Tekst obok pozycji szedł na ekran bez tłumaczenia. Teraz idzie
przez `tr()`, a wiersz z przyciskiem też pokazuje swoje wyjaśnienie — wcześniej
widać je było tylko tam, gdzie przycisku nie było.

**Polskie znaki w notce wydania.** Sekcja o sprawdzaniu pobranego pliku
poszła na stronę wydania bez ogonków („kazdego”, „poswiadczenie”) — pisałem
ją ASCII, kiedy naprawiałem przepływ pracy, i tak zostało. Treść jest
UTF-8, więc nic tego nie wymuszało.

## 4.8.3 — 2026-12-15
**Cztery usterki wersji z instalatora — każda potwierdzona na zbudowanej paczce.**

**Kod wrócił do Dokumentacji i do paczki dla recenzenta.** Obu dokumentom
brakowało fragmentów kodu w obu językach, choć z kodu źródłowego powstawały
kompletne. `inspect.getsourcelines()` potrzebuje plików `.py`, a paczka
PyInstallera niesie wyłącznie skompilowane moduły — każdy fragment był po cichu
pomijany. Zmierzone na paczce: **0 fragmentów przed poprawką, 6 po**. Przepis
dołącza teraz pliki źródłowe, a samokontrola `--self-test` sprawdza ten punkt,
więc paczka bez kodu nie wyjdzie z budowania. Przy okazji: GPL i tak zachęca,
żeby kod jechał razem z programem.

**Program nie miga już czarnymi okienkami.** Na 19 wywołań innych programów
(BLAST+, git, powershell) tylko 2 ukrywały konsolę — reszta otwierała czarne
okno na czas działania. Wszystkie idą teraz przez `system/proc.py`, który na
Windows dokłada `CREATE_NO_WINDOW`.

**„Środowisko" przestało kłamać, że BLAST+ działa.** Kontrola sprawdzała tylko,
czy pliki istnieją, i nigdy nie próbowała ich uruchomić — stąd sprzeczność:
„Środowisko" meldowało komplet, a „Dane i bazy" nie potrafiły nic policzyć.
Teraz `blast.works()` uruchamia `blastn -version` i jest jednym źródłem prawdy
dla wszystkich miejsc, które o to pytają.

**Brakująca biblioteka Microsoftu nazwana po imieniu.** Binaria BLAST+ od NCBI
wymagają pakietu Microsoft Visual C++ Redistributable, którego Windows nie ma
domyślnie; bez niego `blastn.exe` ginie na brakującym `MSVCP140.dll`. Zamiast
systemowego okienka o brakującym DLL-u program pisze, czego brakuje i skąd to
wziąć.

**Opcjonalne pakiety są wreszcie opcjonalne.** Przycisk „Zainstaluj wszystkie
brakujące" zabierał też ViennaRNA i inne składniki opisane jako opcjonalne,
mimo że napis „Brakuje: …" ich nie liczył. Teraz przy każdym z nich jest
kwadrat „razem z resztą": odznaczony — przycisk zbiorczy go pomija, zaznaczony —
instaluje razem z potrzebnymi. Własny przycisk „Zainstaluj" przy pozycji działa
jak dotąd. Przy opcjonalnym brakującym pakiecie widać „nie zainstalowano"
zamiast surowego `ModuleNotFoundError`.

**Ciemna zasłona, której nie dało się kliknąć.** Przyciemnienie okna pod
oknami dialogowymi oddawało każde okno swoją własną metodą zamykania. Okno
zamknięte inaczej — krzyżykiem bez własnej obsługi, błędem w trakcie budowania,
`destroy()` z innego miejsca — zostawiało licznik podniesiony, a półprzezroczysta
zasłona zostawała nad programem i łykała wszystkie kliknięcia. Teraz
przyciemnienie jest związane z istnieniem okna (`dim_for`), więc wraca przy
każdym sposobie zamknięcia, a sama zasłona ma ostatnie zabezpieczenie: jeśli
przez ~1,8 s nie ma czego przyciemniać, znika sama. Sprawdzone na działającym
oknie: zasłona trzyma się przy otwartym dialogu, znika po `destroy()` bez
obsługi i znika sama, gdy nikt jej nie oddał.

**Dokumentacja jedzie gotowa w paczce.** Opis „co program liczy, jak i na
jakiej podstawie" powstaje z kodu samego programu, więc dla każdego, kto ma tę
wersję, jest identyczny — nie ma powodu, żeby budował się na każdym komputerze
i przy każdym kliknięciu. Buduje go teraz **budowa paczki**, raz, i wędruje
razem z resztą dokumentów w `docs/`; przycisk tylko go otwiera. Samokontrola
`--self-test` pyta paczkę, czy go ma i czy jest z tej wersji, więc paczka bez
dokumentacji nie wyjdzie z budowania. Sprawdzone na zbudowanej paczce:
`documentation: 0,5 MB, version 4.8.3`, a trzy kliknięcia to **zero** budowań
i trzy otwarcia. Przy instalacji z kodu źródłowego pliku nie ma, więc pierwsze
kliknięcie buduje go pod zasłoną wczytywania i od razu otwiera — też bez
okienka z pytaniem, które trzeba odklikać. Ścieżka do pliku jest pod
przyciskiem.

**Program startuje szybciej o ~1,4 s.** Zmierzone profilerem na zbudowanym
oknie: strona „O programie" kosztowała **1,08 s** przy każdym uruchomieniu,
mimo że nikt nie włącza programu po to, żeby ją przeczytać. Strony statyczne
(regulamin, „O programie") powstają teraz pod spodem, już po pokazaniu okna —
budowa okna zeszła z 4,10 s do 2,72 s. Kliknięcie w menu buduje taką stronę
natychmiast, więc nic się nie zmienia poza czekaniem na starcie.

**Certyfikaty Windows raz na tydzień, nie przy każdym starcie.** Eksport
zaufanych certyfikatów pyta też PowerShell (tylko tak widać magazyny maszyny
i zasad grupy), a uruchomienie PowerShella kosztuje sekundę–dwie czasu
komputera. Lista zmienia się kilka razy w roku, więc program używa zapisanego
pliku, dopóki nie ma tygodnia.

**Pobrany plik da się sprawdzić.** Do każdego wydania dołączany jest
`SHA256SUMS.txt` z sumami kontrolnymi `.exe` i `.AppImage`, a paczki dostają
poświadczenie budowy GitHuba (`gh attestation verify <plik> --repo
GyraCore/GyraCore-Primer-Design`), które wiąże plik z konkretnym przepływem
pracy, repozytorium i commitem. Nie zastępuje to certyfikatu wydawcy —
ostrzeżenie SmartScreen o niezweryfikowanym autorze zostaje — ale pozwala
każdemu potwierdzić, że pobrał dokładnie to, co zbudował publiczny proces, bez
płacenia i bez ujawniania tożsamości. Opis sprawdzenia jest w notce wydania
i w obu README.

**„Dane i bazy" nie każą już szukać przycisku gdzie indziej.** Strona pisała,
czego brakuje, i na tym kończyła. Teraz przy każdej brakującej pozycji jest
przycisk, który ją pobiera: indeks sekwencji, baza RNA, baza genomowa. A jeśli
czegoś nie da się zbudować, bo nie działa BLAST+, pozycja jest **czerwona** —
także ta opcjonalna — pisze dlaczego i prowadzi do „Środowiska" zamiast
udawać, że wystarczy kliknąć. To ten sam brak spójności, który pokazywał
„Środowisko: komplet" obok „Dane i bazy: nie da się policzyć".

**`makeblastdb` na Windows dostaje plik, nie potok.** Zgłoszenie „BLAST options
error: Please provide a database name using -out" przy `-out` obecnym
i niepustym. Sprawdzone na BLAST+ 2.12: ten komunikat pojawia się **wyłącznie**
wtedy, gdy `-out` nie ma w poleceniu w ogóle — czyli coś między programem
a `makeblastdb` gubiło argumenty. Jedyną różnicą między Twoim Windows a Linuksem
było karmienie `makeblastdb` przez standardowe wejście, więc na Windows program
rozpakowuje teraz FASTA do pliku obok bazy i podaje `-in <plik>`; plik znika po
zbudowaniu, a miejsce na dysku jest sprawdzane wcześniej. Linux i macOS zostają
przy potoku, który tam działa.

**`makeblastdb`: czytelniejszy błąd.** Pusta ścieżka docelowa jest odrzucana
z własnym komunikatem, a do błędu dopisywane jest pełne polecenie — zgłoszenie
„BLAST options error" nie dawało się zdiagnozować ze zrzutu ekranu.

## 4.8.2 — 2026-12-10
**Zainstalowany program naprawdę widzi primer3-py — sprawdzone na zbudowanej paczce.**

4.8.1 dołożyło brakujące pliki z parametrami, ale usterka tylko zmieniła
postać: zamiast „brak" strona „Środowisko" pokazywała „za stara wersja".
Prawdziwy powód znaleziony przez zbudowanie paczki i uruchomienie jej:

    ModuleNotFoundError: No module named 'primer3.p3helpers'

primer3-py to **dwa** skompilowane rozszerzenia, nie jedno. `thermoanalysis`
importuje `p3helpers` przy swojej inicjalizacji, z wnętrza kodu wygenerowanego
przez Cythona — a tego żadna analiza statyczna nie widzi. PyInstaller pakował
`thermoanalysis` samo, import `primer3.bindings` padał, a program meldował
„za stara wersja" mając w środku najnowszą. Przepis używa teraz
`collect_submodules("primer3")` i `collect_dynamic_libs("primer3")`.

**Program sprawdza sam siebie: `--self-test`.** Nowa, bezokienkowa kontrola
tego, czy zbudowana paczka niesie wszystko, czym program liczy — primer3-py
razem z policzeniem Tm, biopython, numpy, openpyxl, Pillow, tkinter oraz
własne pliki (ikony, dokumenty). **Budowanie wydania uruchamia ją na obu
zbudowanych paczkach i przerywa się, gdy czegoś brakuje.** Tego nie było: obie
usterki przeszły przez 444 testy, bo w drzewie źródeł pakiety są kompletne —
dopiero paczka jest niepełna. Od teraz taka paczka nie wyjdzie z budowania.

## 4.8.1 — 2026-12-10
**Poprawka: zainstalowany program nie widział primer3-py.**

W paczkach 4.7.x i 4.8.0 strona „Środowisko" pokazywała `primer3-py` jako
brakujący i radziła zainstalować program jeszcze raz — co nie pomagało, bo wina
nie leżała po stronie instalacji. PyInstaller zabierał z primer3-py tylko
skompilowane rozszerzenie, a nie 46 plików z parametrami termodynamicznymi,
które pakiet niesie w `primer3/src/libprimer3/primer3_config`. Bez nich
biblioteka C wychodzi longjmp-em ze swojej obsługi błędu już przy imporcie
i proces ginie — program widzi to jako „nie ma primer3-py".

Przepis dla PyInstallera zabiera teraz te pliki (`collect_data_files`), a nowy
test pilnuje, żeby nie zniknęły. **Dotyczyło to wyłącznie wersji z instalatora
i AppImage; uruchamiana z kodu źródłowego działała poprawnie** — i dlatego nie
złapały tego testy.

Strona „Środowisko" pokazuje przy nieudanej kontroli powód, a nie samo słowo
„brak" — przy tej usterce widać było tylko „brak" i nie dało się dojść, co się
stało.

**Prawdziwy powód, dla którego ViennaRNA nie wchodzi do paczek.** Teksty mówiły,
że „jej licencja nie pozwala rozpowszechniać jej za opłatą" — co sugerowało, że
chodzi o cenę tego programu. Nie chodzi: program jest i będzie bezpłatny.
Licencja ViennaRNA zabrania rozpowszechniania **jej** za opłatą, a GPL daje
każdemu odbiorcy tego programu prawo przekazać go dalej za opłatą. Tych dwóch
rzeczy nie da się włożyć do jednej paczki, niezależnie od ceny programu.
Poprawione w obu README, w przepisie PyInstallera, w kontroli środowiska
i w zestawieniu licencji.

## 4.8.0 — 2026-12-10
**Program wymaga Pythona 3.12 lub nowszego; paczki budują się na 3.13.**

Deklaracja „3.9 lub nowszy" nie była prawdziwa: wersje bibliotek przypięte
w `requirements-lock.txt`, czyli te, którymi budują się wydania, wymagają
nowszego Pythona — numpy 2.5 wymaga 3.12, pillow 13 wymaga 3.11, biopython 1.88
wymaga 3.10. Instalacja z tego pliku na 3.9 nie mogła się udać.

Próg podniesiony do **3.12** w `pyproject.toml`, w obu plikach README i w
kontroli środowiska w samym programie — strona „Środowisko" sprawdza teraz 3.12.
Znaczniki `python_version >= "3.10"` przy `truststore` zniknęły jako zbędne.

Instalator Windows i AppImage budują się od tego wydania na **Pythonie 3.13**,
czyli to on jest zapakowany w obu plikach. Próg 3.12 dotyczy uruchamiania
z kodu źródłowego; kto pobiera gotową paczkę, nie potrzebuje Pythona wcale.

Testy chodzą na **3.12 i 3.13**.

**Fragmenty kodu wróciły do Dokumentacji po angielsku.** W 4.6.11 zostały z niej
wycięte, bo w kodzie zostają polskie napisy — te, które program pokazuje
użytkownikowi, a które są jednocześnie kluczami słownika tłumaczeń. Zamiast
kodu był spis funkcji z plikiem i numerami wierszy, co osobie sprawdzającej
rachunek nie wystarcza. Kod jest cytatem ze źródła, nie tekstem pisanym do
czytelnika, więc wraca w obu wersjach językowych w całości (91 fragmentów
w każdej). Zasada „po angielsku nic po polsku" nadal obowiązuje wszystko, co
dokument mówi od siebie — pilnują tego testy, które teraz pomijają wyłącznie
bloki z kodem.

Paczka dla recenzenta (`audit_html`) miała pełny kod przez cały czas — tamtej
zmiana z 4.6.11 nie dotyczyła.

## 4.7.3 — 2026-12-10
Budowanie wydania tworzy teraz **szkic**, wgrywa do niego pliki i dopiero potem
go publikuje. Przy włączonej opcji „release immutability" GitHub przyjmuje pliki
wyłącznie przed opublikowaniem wydania, więc dotychczasowa kolejność kończyła się
wydaniem bez plików. Tag trzeba od teraz wypychać poleceniem `git push`, a nie
tworzyć ze strony „Releases".

## 4.7.2 — 2026-12-10
W obu plikach README, na pierwszym ekranie, zdanie o tym, że program jest
bezpłatny, nie prosi o wpłaty i że żadna strona zbierająca pieniądze nie jest
z nim powiązana — jedynym oficjalnym źródłem jest to repozytorium.

## 4.7.1 — 2026-12-10
Poprawki w tekstach dokumentów. Bez zmian w działaniu programu.

## 4.7.0 — 2026-12-10
**Pierwsze publiczne wydanie. Poprawka budowania AppImage.**

Program jest bezpłatny na licencji GNU GPL v3 lub późniejszej.

W 4.6.12 `appimagetool` został przypięty do wydania `13` repozytorium
AppImageKit — a takiego pliku tam nie ma. Budowanie wersji dla Windows przeszło,
budowanie AppImage zatrzymało się na błędzie 404, więc wydanie nie dostało
żadnych plików.

Projekt AppImage publikuje to narzędzie wyłącznie pod ruchomym tagiem
`continuous`; nie ma numerowanego wydania, na które można wskazać. Zamiast tego
plik jest teraz przypięty **po treści**: `APPIMAGETOOL_SHA256` zawiera sumę
kontrolną tej wersji narzędzia, którą zbudowano to wydanie, a inny plik przerywa
budowanie, zamiast zostać uruchomiony.

Gdy projekt AppImage opublikuje nową wersję, budowanie zatrzyma się
z komunikatem „the AppImage project has published a new appimagetool" i wypisze
otrzymaną sumę. To zachowanie zamierzone: najpierw sprawdzić, co się zmieniło,
potem wpisać nową sumę.

Bez zmian w programie.

## 4.6.12 — 2026-12-10
**Kod po angielsku: komentarze, docstringi i nazwy.**

Standardem w programowaniu jest kod po angielsku — żeby mógł go czytać, poprawiać
i rozwijać ktokolwiek, nie tylko osoba mówiąca po polsku. Przed publikacją kod
został przejrzany pod tym kątem w całości:

- **Komentarze i docstringi** we wszystkich 41 modułach pakietu
  `gyracore_primer/`, we wszystkich 27 plikach testów oraz w `bench/`,
  `packaging/`, `scripts/`, `.github/workflows/` i `pyproject.toml` —
  przetłumaczone na angielski bez skrótów: zachowane są uzasadnienia decyzji,
  odnośniki do źródeł `[n]` i opisy pułapek, bo właśnie one są w tych
  komentarzach najcenniejsze.
- **Nazwy** — 378 nazw funkcji testowych i 78 nazw zmiennych pomocniczych
  w testach. Pakiet programu nie miał polskich identyfikatorów.
- **Pliki** — `packaging/przed_instalacja.txt` → `packaging/before_install.txt`
  (zgodnie z zasadą „nazwy plików po angielsku”; treść pliku, którą czyta
  użytkownik w kreatorze instalacji, zostaje po polsku).
- **`CLAUDE.md`** — zasada zapisana wprost: kod po angielsku, polskie zostaje
  tylko to, co program *mówi*.

Co **nie** zostało przetłumaczone, i dlaczego: napisy interfejsu (są jednocześnie
kluczami słownika EN w `i18n.py`), wewnętrzne wartości statusów zapisywane
w plikach wyników (np. `"not_checked:sieć"` — zmiana zepsułaby odczyt starych
wyników) oraz komunikaty skryptów uruchamiających.

Dokumentacja (przycisk „Dokumentacja” w „O programie”) opisuje teraz ten stan
rzeczy dokładnie: kod jest po angielsku, a w wersji angielskiej nie pokazujemy
fragmentów kodu, bo napisy w nich pozostają polskie.

Bez zmian w działaniu programu i w wynikach. Testy: 443 przechodzą, 2 pominięte.

**Budowanie wydań: nic nieprzypiętego.**

Pierwsze publiczne wydanie buduje się w GitHub Actions, więc łańcuch budowania
jest teraz częścią tego, czemu użytkownik ufa, pobierając `.exe`:

- **Akcje przypięte do pełnych SHA** zamiast ruchomych tagów (`@v4`, `@v5`,
  `@v2`). Kto kontroluje repozytorium akcji, może przestawić tag — i build
  wykonałby kod, którego nikt nie przeglądał.
- **`appimagetool` z wydania `13`**, nie z taga `continuous`, który z założenia
  się przesuwa. Skrypt liczy sumę SHA-256 pobranego pliku; dopóki
  `APPIMAGETOOL_SHA256` jest puste, tylko ją wypisuje, żeby dało się ją raz
  wpisać i od tego czasu weryfikować.
- **`.github/workflows/tests.yml`** — testy na każdym pull requeście i przy
  każdym wejściu na `main`. Bez tego żadna zmiana, własna czy cudza, nie była
  automatycznie sprawdzana.
- **`.github/dependabot.yml`** — cotygodniowe pull requesty z aktualizacjami
  pakietów **i akcji**. Bez tego przypięte SHA zostałyby zamrożone na zawsze,
  razem z ich lukami.

## 4.6.11 — 2026-12-09
**Dokumentacja po angielsku jest po angielsku w całości.**

W 4.6.10 zostały trzy miejsca, w których po przełączeniu na EN nadal był polski tekst:

- **Fragmenty kodu.** Program jest napisany po polsku — komentarze, docstringi
  i wewnętrzne napisy (np. `"not_checked:sieć"`). W 249 fragmentach kodu jest 74
  polskich komentarzy i 175 polskich napisów; nie da się ich przetłumaczyć bez
  przepisania programu, a napisów statusowych nie da się ruszyć w ogóle, bo są
  częścią działania. Wersja angielska pokazuje więc to, co z kodu jest językowo
  neutralne i tak samo przydatne: **spis funkcji z plikiem i numerami wierszy**,
  plus zdanie, dlaczego kodu tu nie ma i że pod PL jest w całości. Wersja polska
  bez zmian — pełne fragmenty kodu.
- **Wartość „restrykcyjny” w tabeli progów.** Tabela wypisywała surową wartość
  stałej; teraz idzie przez ten sam słownik, co reszta raportów („strict”).
  Dotyczy to też paczki dla recenzenta.
- **Tytuł w pasku.** „Dokumentacja” zostawało po polsku także po wybraniu EN, bo
  pasek nie przełączał się razem z treścią. Teraz przełącza się jak reszta.

Nowy test sprawdza **cały panel angielski** — z kodem i tabelami — i nie przepuszcza
ani jednego polskiego znaku w tekście widocznym dla czytelnika. Drugi test pilnuje,
że wartości słowne są tłumaczone.

## 4.6.10 — 2026-12-09
**Dokumentacja: angielska wersja bez polskich akapitów, krótszy status, prostsza nazwa.**

- **Wersja angielska nie zawiera już polskiego tekstu.** Wstęp każdego rozdziału brał
  się z docstringu modułu, a docstringi są po polsku — w wersji angielskiej był to
  polski akapit w angielskim dokumencie. Wstępy są teraz pisane osobno w obu językach
  (siedem rozdziałów × 2). Sprawdziłam cały panel angielski: poza fragmentami kodu nie
  ma w nim ani jednego polskiego zdania, a przy kodzie stoi zdanie, że komentarze
  w programie są po polsku. Nowy test pilnuje, że każdy rozdział ma wstęp w obu
  językach i że docstring nie wraca do dokumentu.
- **Przycisk w „O programie”: „Dokumentacja”** (było: „Jak to działa — pełny opis”).
  Tytuł dokumentu i nazwa pliku tak samo: `documentation.html`, podtytuł „co program
  liczy i na jakiej podstawie”.
- **Status programu to teraz jedno zdanie:** „Program jest w fazie testów — zgłaszaj
  błędy i uwagi.” Wcześniej był akapit o testach automatycznych, benchmarku i braku
  walidacji laboratoryjnej — to są szczegóły i wróciły tam, gdzie ich miejsce:
  do `docs/DISCLAIMER` (punkt 0, dwa zdania) i do listy zastrzeżeń. W oknie, w obu
  README i w dokumentacji stoi samo zdanie.

## 4.6.9 — 2026-12-09
**„Podręcznik dla recenzenta” → „Jak to działa”.**

Nazwa z 4.6.8 adresowała dokument do jednej osoby, a opisuje po prostu działanie
programu — czytelny jest tak samo dla recenzenta, współpracownika, studenta i kogoś,
kto chce sprawdzić, skąd się biorą te liczby. Zmienione:
- przycisk na stronie „O programie”: **„Jak to działa — pełny opis”** (było:
  „Podręcznik dla recenzenta (PDF)”), razem z opisem pod nim;
- tytuł dokumentu: **„Jak to działa” / „How it works”**, podtytuł „co program liczy
  i na jakiej podstawie”; w pasku nie dubluje się już nazwa programu;
- nazwa pliku: `how_it_works.html` (było: `reviewer_handbook.html`);
- podtytuł okładki mówi teraz, do czego to służy („Do czytania bez uruchamiania
  czegokolwiek”), zamiast opisywać czego nie wymaga;
- `tests/test_handbook.py` → `tests/test_how_it_works.py`, teksty testów bez
  „recenzenta”.

Bez zmian zostaje **paczka dla recenzenta** w narzędziach — to osobna rzecz: opisuje
jedną policzoną analizę (wejście, wywołania z użytymi parametrami, kod, który dał
ten wynik), i tam nazwa jest trafna.

## 4.6.8 — 2026-12-09
**Podręcznik dla recenzenta, suma kontrolna pobieranych danych, status wydania.**

Podręcznik dla recenzenta (nowość):
- Przycisk **„Podręcznik dla recenzenta (PDF)”** na stronie „O programie”. Powstaje
  jeden plik HTML (PDF zapisuje się z niego przyciskiem „Drukuj”, tak jak z raportów),
  podzielony na rozdziały: siedem narzędzi plus „Czego program nie robi” i „Wszystkie
  źródła”. W każdym rozdziale: czym jest narzędzie (docstring modułu), **jak to jest
  liczone krok po kroku** (kroki metodyki z odsyłaczami do źródeł), progi i kryteria
  (odczytane ze stałych), kod, który to liczy (z plikiem i numerami wierszy) i pełne
  cytowania.
- **Nie wymaga uruchamiania narzędzi ani pobranych danych** — tym różni się od paczki
  dla recenzenta, która opisuje jedną policzoną analizę. Recenzent może przeczytać
  całość, nie instalując danych referencyjnych.
- Wszystko składane z samego programu (`methods.STEPS`, stałe modułów, `inspect`,
  lista cytowań), więc podręcznik nie rozjedzie się z kodem. Test pilnuje, że każdy
  krok metodyki należy do dokładnie jednego rozdziału — nowy krok bez przypisania
  wywali testy.

Status wydania (nowy tekst, jedno miejsce — `methods.STATUS`):
- Program jest w fazie testów funkcjonalnych: reguły i rachunki mają testy automatyczne
  i benchmark in silico, ale walidacji laboratoryjnej zaprojektowanych starterów nie
  przeprowadzono. Widać to teraz na stronie „O programie”, na okładce podręcznika
  i w rozdziale „Czego program nie robi”, w obu README oraz jako punkt 0 w obu wersjach
  `docs/DISCLAIMER`.

Pobieranie danych referencyjnych — ostatni punkt z przeglądu kodu (A8):
- **Suma md5 pobranego pliku jest sprawdzana**, gdy serwer ją publikuje: program czyta
  `md5checksums.txt` z katalogu pliku (katalogi złożeń NCBI), raz na katalog. Niezgodna
  suma usuwa plik i przerywa pobieranie — z uszkodzonego pliku nie powstanie indeks ani
  baza BLAST. Ensembl i skrótowy katalog „GRCh38_latest” takiego pliku nie publikują;
  tam weryfikacji nie ma i metodyka mówi to wprost.
- **Porzucony fragment pobierania (.part) nie jest już dopisywany w ciemno.** Obok
  fragmentu leży teraz mały opis (adres i rozmiar); fragment z innego adresu albo bez
  opisu (z wersji ≤ 4.6.7) jest wyrzucany i pobieranie zaczyna się od początku. Dotąd
  po zmianie wydania danych pod tym samym adresem stary fragment mógł po cichu dać
  uszkodzony plik.
- Paczka BLAST+ ma własny plik `.md5` i sprawdza się jak dotąd — nie pyta katalogu
  drugi raz.
- Siedem nowych testów na własnym serwerze HTTP (bez sieci): zgodna i niezgodna suma,
  brak pliku z sumami, fragment z innego adresu, fragment bez opisu, poprawne wznowienie
  i suma podana z zewnątrz.

## 4.6.7 — 2026-12-09
**Przegląd przedpublikacyjny: audyt merytoryczny — opis metodyki zgodny z kodem.**

Rozbieżności opis ↔ kod (najważniejsze):
- **Złącze ekson–ekson: program wymaga ≥ 12 nt po stronie 5′, nie ≥ 7.** Primer-BLAST
  wymaga tam ≥ 7 nt, ale żeby strona 3′ zmieściła się w „Max 3′ match” ≤ 8, program
  wymusza 20 nt minus maksimum po stronie 3′ — czyli 12 nt przy wartościach domyślnych.
  Metodyka, README i opis trybu mówiły „≥ 7 nt”, a benchmark w tym samym repozytorium
  wyliczał „≥ 12 nt” jako przyczynę braku kandydatów. Liczba jest teraz w jednym miejscu
  (`design.eej_min_5p_eff`), używanym i przez Primer3, i przez kontrolę po projektowaniu,
  i wypisywanym w metodyce przebiegu.
- **Kontrola SNP nie mówi już „ok”, kiedy nie wie.** Nieudane zapytanie o region (dla
  startera na złączu region obejmuje cały intron, więc Ensembl potrafi je odrzucić)
  kończyło się statusem „ok”, bo pusta lista wariantów znaczyła to samo co brak
  odpowiedzi. Teraz jest status „nie sprawdzono (Ensembl odrzucił zapytanie o ten
  region)”. Osobny status dostały też warianty o nieznanej częstości: „warianty
  o nieznanej częstości: N” — Ensembl nie podaje MAF dla wielu wariantów, a „ok” znaczy
  tylko „nie ma wariantu o ZNANEJ częstości ≥ 1 %”. Metodyka mówi to teraz wprost.
- **Co naprawdę blokuje rekomendację.** Opis wymieniał trzy warunki z siedmiu. Dopisane
  są wszystkie, razem z dwiema niespodziankami: bez lokalnej bazy BLAST RNA żadna para
  nie dostanie rekomendacji (status off-target „nie sprawdzono”), a brak bazy genomowej
  rekomendacji NIE blokuje. Opisana jest też pełna kolejność rankingu (siedem kluczy,
  nie trzy).
- **„Dostępność matrycy” liczona jest na amplikonie, nie na matrycy.** Program zwija
  odcinek amplikonu (70–150 nt) i jego odwrotne dopełnienie; struktury pełnego
  transkryptu nie liczy. Dopisany próg (średnie prawdopodobieństwo sparowania 5 nt
  naprzeciw końca 3′ ≤ 0,5) i informacja, że bez ViennaRNA kroku nie ma.
- **Sprzeczność co do amplikonu < 100 bp.** Metodyka wymieniała go wśród ostrzeżeń, które
  „nie odróżniały par udanych od nieudanych”, a benchmark podawał dla niego p < 0,001 —
  najsilniejszy sygnał w tabeli. Teraz oba dokumenty mówią to samo: różnica jest
  najsilniejsza, ale ocena PrimerBank opiera się na BLAST zsekwencjonowanego produktu,
  więc część jej może być artefaktem etykiety — dlatego ostrzeżenie zostaje, a
  rekomendacji nie zdejmuje.
- **Ostrzeżenie o wskazanym wariancie, którego nie ma w genie, było nieosiągalne**
  (stało po `return`). Teraz pojawia się w dzienniku i w nocie genu, z akcesją użytą
  zamiast wskazanej.

Opis uzupełniony o to, co program robi, a czego nie opisywał:
- Krok „wszystkie złącza”: gdy złącz unikalnych nie ma albo nie dają kandydata, program
  projektuje na wszystkich złączach i pokazuje pary dające produkt także na innych
  wariantach — z uwagą i bez rekomendacji.
- Nowy krok „Detekcja produktu”: co wyłącza tryb „PCR klasyczny (żel)” (krzywa topnienia,
  struktura amplikonu, dostępność matrycy, sonda; amplikon do 3000 bp) i tryb „dPCR”.
- Kroki luzowania zmieniają też Tm (57–63 °C, różnica ≤ 3 °C), nie tylko amplikon i GC.
- Tm 58–62 °C dotyczy warunków domyślnych Primer3, nie mastermiksu — Tm w warunkach
  reakcji jest liczona osobno i jest wyższa.
- Reguła powtórzeń dinukleotydów ≤ 3×.
- Multipleks SYBR: odstęp ≥ 3 °C jest progiem kolorowania wyniku, nie warunkiem odrzucenia;
  gdy gen nie ma pary rekomendowanej, do zestawu idą trzy pierwsze pary z rankingu; przy
  więcej niż 8 genach zestaw nie jest dobierany.
- BSP: wymagane są ≥ 2 zamienione cytozyny, cytozyna blisko końca 3′ jest preferowana,
  a nie wymagana; krok awaryjny dopuszcza jedną (z notą).
- Off-target: blastn ma ograniczenie liczby celów, a kontrola obejmuje tylko pary
  trafiające do raportu (domyślnie 15 na gen).
- Przybliżony profil topnienia dla amplikonów ≥ 100 bp (0,41 °C na 1 % różnicy GC,
  próg ΔTm ≥ 10 °C) — dotąd liczony i pokazywany, ale nieopisany; to on uzasadnia [19].
- Liczba 1500 nt przy RT z oligo(dT) jest ustawieniem programu; ze źródeł pochodzi
  kierunek zależności, nie sama liczba (poprawione też w komentarzu w kodzie).

Twierdzenia osłabione do tego, co da się obronić:
- Model topnienia: „pełny model Polanda–Scheragi, jak w uMELT” → „model typu
  Polanda–Scheragi” z listą uproszczeń (kara za koniec A·T, końce bez kary, dysocjacja
  dwustanowa, siatka 60–100 °C). Krzywa to −dθ/dT, a nie −dF/dT — aparat HRM pokazuje
  −dF/dT, zakładając, że fluorescencja jest proporcjonalna do udziału dsDNA.
- Model NIE jest skalibrowany: nie był porównany ani z pomiarem HRM, ani z uMELT, a testy
  sprawdzają tylko własności jakościowe. Usunięta liczba „o ok. 3 °C wyższe niż prosty wzór
  empiryczny”, która nie miała w repozytorium żadnego pomiaru za sobą. Dopisane, że na tej
  Tm opierają się trzy pokazywane wyniki: próg ≥ 3 °C w multipleksie SYBR, klasy SNP i ΔTm
  homozygot w HRM oraz ΔTm w MS-HRM.
- Benchmark: „jedyne ostrzeżenie, które istotnie różni grupy” → jedyne ostrzeżenie
  o właściwościach starterów (amplikon < 100 bp różni je silniej). „52 geny
  z rekomendacją” → 52 wyniki gen × strategia (dwie strategie na tych samych 50 genach).
  Do wniosku „żaden gen niczego nie stracił” dopisane, że McNemar mierzy zgodność
  z własnymi regułami, nie sukces doświadczalny, i że zmianę projektowano na tej samej
  próbce. Ograniczenie etykiety PrimerBank stoi teraz przy jej pierwszym użyciu, nie
  dopiero w „Uczciwych ograniczeniach”.

Osiem nowych pozycji w „Czego program nie robi”:
- ViennaRNA jest opcjonalna — bez niej dwa opisane kroki nie są wykonywane;
- bez bazy BLAST RNA nie ma żadnej rekomendacji, bez bazy genomowej test gDNA nie blokuje;
- kontrola off-target obejmuje tylko pary z raportu;
- czego program nie sprawdza w ogóle (struktura pełnej matrycy, warianty wewnątrz
  amplikonu, paralogi poza regułą wiązania, wydajność i liniowość);
- siatka modelu topnienia 60–100 °C;
- dPCR: CV bez niepewności objętości partycji (dMIQE2020 jej wymaga);
- panel genów referencyjnych myszy i szczura to ortologi panelu badanego u człowieka;
- benchmark wykonano na 1.37.0 i 2.8.0; reguły od 2.0.0 się nie zmieniły, ale nie został
  powtórzony.

Źródła:
- [49] (Untergasser 2012, Primer3) było drugim numerem tej samej pracy co [3] — usunięte,
  odwołania wskazują [3]. Nowy test pilnuje, żeby żadna praca nie miała dwóch numerów.
- [19] (Marmur & Doty) nie miało w opisie żadnego kroku — dopisane przy przybliżonym
  profilu topnienia, który z niego wynika.
- [8] (Chou 1992, hot start) przeniesione z „Walidacji w laboratorium” do „Struktur
  w warunkach reakcji”, gdzie opisuje mispriming i dimery przed PCR.
- [35] (PGAP) usunięte z kroku „Geny bez intronów” — uzasadnia pochodzenie adnotacji,
  nie regułę projektowania.
- [47], [48], [51] (Addgene, MIT OpenCourseWare) oznaczone jako materiał nierecenzowany,
  tak samo jak [17] i [26].

## 4.6.6 — 2026-12-09
**Przegląd przedpublikacyjny: raport z przeglądu kodu i bezpieczeństwa.**

Błędy z realnym skutkiem:
- **Suma kontrolna paczki BLAST+ jest obowiązkowa.** Gdy pliku `.md5` nie udało się
  pobrać z serwera NCBI, program rozpakowywał paczkę bez sprawdzenia sumy, choć
  README i opis instalacji obiecują weryfikację. Teraz adres sumy jest pobierany
  do trzech razy, a bez potwierdzonej sumy paczka zostaje usunięta i instalacja
  kończy się czytelnym błędem (`system/blast.py`).
- **Nazwa projektu nie wyjdzie z folderu projektów.** `projects.create(base, "..")`
  zapisywał `project.json` w folderze wszystkich projektów: sanityzacja obcina
  kropki, więc z „..” zostawała pusta nazwa, a `os.path.join` z pustą nazwą zwraca
  sam folder nadrzędny. `project_dir` zgłasza teraz `ValueError`, a okno mówi
  wprost, że tej nazwy nie da się zapisać jako folder (`data/projects.py`,
  `gui/app.py`).
- **Atrybut GFF3 z `%0A` nie dopisze już rekordów do bazy BLAST.** GFF3 koduje
  znaki procentowo, więc po odkodowaniu `%0A` jest prawdziwym znakiem nowej linii;
  w tytule FASTA nowa linia znaczy „koniec opisu”, więc plik z cudzej adnotacji
  mógł wstrzyknąć do bazy geny, których w adnotacji nie ma. Znaki sterujące są
  usuwane już przy czytaniu atrybutów, a tytuł FASTA jest zawsze jedną linią
  (`data/custom.py`).
- **`Retry-After` w formacie daty.** HTTP pozwala podać tam datę, a nie tylko
  liczbę sekund — `float()` wywalało wtedy `ValueError` z warstwy sieciowej
  zapytań o SNP. Nagłówek jest czytany oba sposoby, a czekanie ma górną granicę
  60 s (`engine/assay.py`).
- **Zestaw „Analizator oligonukleotydów” pomija porzucone liczenie.** Numer
  przebiegu był nadawany, ale nigdy nie sprawdzany, więc starszy wynik mógł
  podmienić nowszy — tak jak w pozostałych narzędziach, teraz sprawdzamy
  (`gui/app.py`).

Ciche awarie zamienione na komunikat:
- Nieudany zapis metryczki danych (`data_provenance.json`) mówił dotąd o sobie
  tylko w pasku postępu albo wcale; brak metryczki znaczy raport bez wydania
  danych i bez sum SHA-256, czyli bez zapisu do metod (`data/datasets.py`,
  `report.py`).
- Nieudane policzenie zgodności par w multipleksie usuwało sekcję z raportu bez
  słowa (`report.py`).
- Nieudane policzenie Tm sondy zostawiało 0 °C bez wyjaśnienia; teraz para dostaje
  ostrzeżenie z powodem (`engine/design.py`).
- Launcher Windows miał `$ErrorActionPreference = 'SilentlyContinue'` na całym
  skrypcie, więc nieudany start nie pokazywał nic. Teraz błąd zatrzymuje skrypt
  i pokazuje okno z przyczyną, a cicho może zawieść tylko szukanie Pythona
  (`scripts/start_gyracore.ps1`).

Testy:
- Sześć testów SNP i test powtarzalności pomijało się (`pytest.skip`), gdy
  projektowanie nie zwróciło oznaczenia. Fikstura jest deterministyczna, więc brak
  oznaczenia to regresja, nie warunek środowiska — teraz to `assert`.
- Nowe testy: obowiązkowa suma md5 paczki BLAST+ (dwa przypadki), nazwa projektu
  wychodząca z folderu projektów (pięć przypadków), atrybuty własnej adnotacji
  i jednolinijkowy tytuł FASTA, `Retry-After` w obu formatach, migracja folderu
  `bez-nazwy` → `unnamed`.
- `eval` w teście paczki dla recenzenta zamienione na `ast.literal_eval`.
- `tests/README.md` opisywał 12 plików z 24 i twierdził, że testy nie wymagają
  ekranu (dwa wymagają i dlatego się pomijają).

Nazwy po angielsku (zasada z `CLAUDE.md`):
- `.github/ISSUE_TEMPLATE/blad.md` → `bug.md`, `metodyka.md` → `methodology.md`.
- Znacznik instalacji pakietów `$VENV/.zainstalowano` → `.installed` (stara nazwa
  jest przenoszona, więc pakiety nie instalują się drugi raz).
- Folder zestawu bez nazwy `bez-nazwy/` → `unnamed/`, z migracją w
  `data/migrate.py` (razem z nazwą zapisaną w `run.json`).

Porządki, które zobaczy recenzent:
- `engine/design.py`: komentarze i docstringi miały polski tekst bez znaków
  diakrytycznych (ok. 130 fragmentów w największym pliku silnika) — poprawione;
  pojedyncze wystąpienia w `data/datasets.py` też.
- Usunięty martwy kod: `report.APP_SHORT`, `report.combined_html`,
  `report.standalone_gene_html`, `blast.NCBI_SOURCE`, `blast.REFERENCES`,
  `env._tool_version`, `bridge._with_lang`, `organisms.slugify`,
  `organisms.ensembl_species`, `custom.is_custom`, `datasets.URLS`.
- Adresy danych człowieka były w dwóch miejscach (`datasets.URLS` i profil
  `organisms.HUMAN`); zostaje profil, a zapasowe źródło mRNA_Prot bierze adres
  z profilu, nie ze stałej modułu.
- Jedna funkcja zamiast dwóch identycznych sanityzatorów nazw folderów
  (`organisms.safe_part`, używana też przez `data/migrate.py`).
- `system/bridge.py` nie importuje już `gui/app.py`: zapis folderu BLAST+
  w ustawieniach podaje wywołujący, więc warstwa systemowa nie zależy od okna.
- Usunięte nieużywane importy (`ruff --select F` przechodzi bez uwag) i osiem
  powtórzonych kluczy w słowniku tłumaczeń (wartości były identyczne, więc żadne
  tłumaczenie nie zginęło).
- `gui/starter.py`: komentarz wyjaśnia, dlaczego ten jeden plik liczy ścieżkę
  z `__file__` (zanim folder trafi do `sys.path`, nie da się zaimportować
  `paths.py`).

## 4.6.5 — 2026-12-09
**Przegląd przedpublikacyjny: poprawki z raportów trzech recenzentów.**

Prywatność i dane osobowe:
- **Imię autorki usunięte z `CHANGELOG.md`.** Wpis 3.3.1, który opisywał usunięcie
  prawdziwej nazwy użytkownika ze skryptu, sam ją cytował. W plikach śledzonych nie
  ma już żadnego takiego śladu. (W historii gita wpis pozostaje — to osobna decyzja.)
- `SECURITY.md` twierdził, że program łączy się z siecią wyłącznie na żądanie
  użytkownika; sprawdzanie aktualizacji działa samo raz dziennie. Poprawione, razem
  z PyPI i repozytoriami systemu.
- Polityka prywatności (PL i EN), punkt „praca bez sieci”: ta sama nieścisłość.

Teksty:
- README wymieniało moduł `system/backend.py`, którego nie ma, i pomijało
  `assays/results.py` oraz katalogi `tests/`, `packaging/` i `.github/`.
- Tabela „System” w obu README przeczyła akapitowi stojącemu osiem wierszy niżej
  („nie ma jednego trybu podglądowego”) — usunięta; wymagania per narzędzie opisuje
  następna tabela.
- Lista w „Wynikach i podglądzie” była przerwana akapitem w połowie, a w wersji
  polskiej punkt kończył się przecinkiem w powietrzu.
- „To jedyne, co program wtedy wysyła” przy wyłączonym sprawdzaniu aktualizacji —
  zdanie przeczyło samo sobie; teraz: „jedyne żądanie, jakie program wysyła
  z własnej inicjatywy”.
- Benchmark: „294 pary sprawdzone doświadczalnie” → „294 pary, z czego 255
  z wynikiem sekwencjonowania” (zgodnie z `docs/BENCHMARK.md`).
- Nagłówek „Metodyka (sprawdzona w źródłach)” → „Metodyka i źródła”.

Strona prawna:
- `TRADEMARKS` obiecywało właścicielom znaków bezwarunkową poprawkę na każde
  zgłoszenie; teraz: sprawa zostanie rozpatrzona, a poprawka wejdzie, jeśli
  zastrzeżenie jest uzasadnione.
- Przykład cytowania podawał wersję 1.35.0; „autorów GyraCore” → „przez GyraCore”.
- Szablon zgłoszenia metodycznego odsyłał do `README.md` sekcja 7 (to linia poleceń)
  zamiast do `README.pl.md` sekcja 8.

Wydanie:
- `release.yml`: prawo zapisu tylko w jobie publikującym (dotąd miały je też joby
  budujące), nazwa tagu przez zmienną środowiskową zamiast wprost w kodzie, i —
  najważniejsze — **job Windows zbiera teraz teksty licencji bibliotek**
  (`collect_licenses.py`). Bez tego instalator `.exe` niósł plik wygenerowany na
  Linuksie, w którym certifi i truststore były opisane jako niedołączone, choć
  w paczce Windows są.

## 4.6.4 — 2026-12-08
**Cofnięty tryb klasyczny przewijania — pogorszył odbiór zamiast go poprawić.**

Przewijanie wraca do jednego, płynnego zachowania na wszystkich stronach.
Wycofane zostało przełączanie trybu zależnie od tempa klatek (4.6.0) i zbieranie
kliknięć kółka (4.6.2): próg przełączania wypadał w środku zakresu, w którym
mieszczą się zwykłe strony, więc ta sama strona raz jechała płynnie, raz skokami
po 60 px, a zbieranie kliknięć opóźniało reakcję na pojedyncze kliknięcie
o tyle, ile wynosi rozdzielczość zegara w Windows.

Zostają poprawki zmierzone i niezmieniające zachowania:
- limit 32 px na klatkę animacji (4.5.6),
- brak czekania na odrysowanie, gdy poprzednia klatka trwała ponad 16 ms (4.5.8),
- zapas celu nad treścią: dwa kliknięcia zamiast sześciu (4.5.9),
- klatka zamawiana po 1 ms (4.5.9),
- suwak bez zbędnego rysowania i bez opróżniania kolejki zdarzeń (4.5.3).

## 4.6.3 — 2026-12-08
**Przegląd tekstów i strony prawnej; metodyka sprawdzona wobec kodu.**

- **Gwiazdki markdown widoczne w liście źródeł.** Pozycje [17] i [26] miały
  `**Materiał producenta…**` — lista źródeł jest zwykłym tekstem, więc gwiazdki
  pokazywały się użytkownikowi. Usunięte we wszystkich trzech miejscach
  (`methods.py`, `engine/design.py`, `i18n.py`) i w obu plikach README.
- **Jedna nazwa okna organizmów.** Okno nazywa się „Moje organizmy”, a otwiera je
  przycisk „Zarządzaj organizmami…”; dotąd oba pliki README, polityka prywatności
  i raport nazywały to okno raz tak, raz tak.
- **Wyłączenie odpowiedzialności zgodne ze stanem programu**: punkt o danych
  użytkownika mówił, że program łączy się z siecią wyłącznie na żądanie —
  a sprawdzanie aktualizacji działa samo raz dziennie. Dopisane, razem
  z przyciskiem kawy i serwerem repozytorium. Lista części programu uzupełniona
  o cel DNA i geny referencyjne.
- **Metodyka sprawdzona wobec kodu** — wszystkie liczby z opisu zgadzają się
  z silnikiem: starter 18–25 nt, Tm 58–62 °C (opt. 60), GC 40–60 %, amplikon
  70–150 bp, FFPE 60–100 bp, oligo(dT) 1500 nt, złącze ≥ 7 nt / 4–8 nt, produkty
  ≤ 4000 bp, profil restrykcyjny 40/40/30 °C i ≤ 3 pary WC, MAF ≥ 1 %, dPCR
  λ ≈ 1,5936 i amplikon ≤ 200 bp, Sanger 300–900 (dom. 700) i 50–300 nt,
  klonowanie 18–30 nt przy Tm ≥ 60 °C z 6 zasadami ochronnymi, sondy 18–30 nt
  (+7–11 °C) i 20–36 nt (+5–10 °C), multipleks SYBR ≥ 3 °C, wyspy CpG 200 nt
  i O/E 0,6.
- **Przegląd tłumaczeń**: przejście po wszystkich stronach i zakładkach prawnych
  po angielsku nie znalazło ani jednego nieprzetłumaczonego napisu; kontrola
  typografii (podwójne spacje, spacje przed kropką, proste cudzysłowy, „...”)
  — czysto.

## 4.6.2 — 2026-12-08
- **Szybkie kręcenie kółkiem w trybie klasycznym: kliknięcia zbierają się
  w jedno przesunięcie.** Dotąd każde kliknięcie kazało przerysować okno
  osobno, a jedno rysowanie na ciężkiej stronie trwa kilkadziesiąt ms — obraz
  zostawał daleko za kółkiem. Teraz kliknięcia z jednej chwili sumują się
  i wykonują jako jeden krok, więc obraz nadąża za ręką.
- Usunięty przełącznik pomiarowy `GYRACORE_FLAT_CARDS`. Odpowiedział na swoje
  pytanie: na płaskich kartach (bez zaokrągleń i obramowania) strona
  „O programie” dalej kosztuje ok. 31 ms na przerysowanie, więc rysowanie
  zaokrągleń **nie** jest przyczyną.

## 4.6.1 — 2026-12-08
- Przełącznik pomiarowy `GYRACORE_FLAT_CARDS=1`: karty bez zaokrągleń
  i obramowania. Sprawdza, ile z kosztu przerysowania bierze się z rysowania
  dużych kart — pomiar z Windows wskazał na stronie „O programie” kartę
  o wysokości 2976 px, a każda karta CustomTkintera to osobne płótno.
  Nie zmienia wyglądu w zwykłym uruchomieniu.

## 4.6.0 — 2026-12-08
**Przewijanie dostosowuje się do komputera: płynne tam, gdzie da się płynnie,
klasyczne tam, gdzie nie.**

Pomiary z Windows (strony nazwane w logu) pokazały, że koszt jednego
przerysowania zależy od tego, **co** jest na stronie, a nie od samej liczby
kontrolek ani od wysokości strony:

| strona | wysokość | kontrolek | jedno przerysowanie |
|---|---|---|---|
| „Klonowanie” | 1280 px | 132 | 4,5 ms |
| „Dane i bazy” | 1350 px | 197 | 15 ms |
| „O programie” | 5674 px | 893 | 33 ms |

Przy 33 ms na przerysowanie płynna animacja przestaje być płynna: klatki trwają
tyle, ile trwa rysowanie, więc treść i tak skacze — tylko większymi krokami
i z opóźnieniem względem kółka.

- **Obszar przewijany sam mierzy swoje tempo** (średnia krocząca czasu klatki).
  Powyżej 22 ms przechodzi na **przewijanie klasyczne**: jedno kliknięcie kółka
  to jeden krok o ok. 60 px, od razu, bez animacji — tak jak w zwykłych
  programach Windows. Poniżej 12 ms wraca do płynnego. Każda strona uczy się
  osobno, więc lekkie strony dalej przewijają się płynnie.
- Pomiar wypisuje, w którym trybie pracuje dany obszar (`tryb: płynny` /
  `klasyczny`), nazwę strony, rodzaje kontrolek i najwyższą z nich.
- Nowy test `tests/test_scroll.py::test_tryb_klasyczny_przewija_w_obie_strony`.

## 4.5.13 — 2026-12-08
- **Usunięty przełącznik pomiarowy `GYRACORE_SHORT_ABOUT`.** Zrobił, co miał
  zrobić (pokazał, że wysokość strony też nie tłumaczy kosztu przewijania),
  a przy okazji psuł wygląd listy źródeł. Lista źródeł jest znów w całości
  widoczna, jedna pozycja pod drugą, bez własnego przewijania.
- Pomiar przewijania podaje teraz **stronę, rodzaje kontrolek i najwyższą
  z nich**. Dotychczasowe pomiary z Windows wykluczyły trzy hipotezy: liczbę
  kontrolek (893 → 80 bez zmiany czasu), podwójne buforowanie okna i wysokość
  treści (dwie strony po ok. 1300 px różnią się piętnastokrotnie: 1,1 ms
  i 16 ms).

## 4.5.12 — 2026-12-08
**Strona „O programie” wraca do kart; nowy trop: okno warstwowe w Windows.**

- **Cofnięta zmiana z 4.5.11.** Przepisanie kroków metodyki na pole tekstowe
  zbiło liczbę kontrolek z 893 do 80 i **nic nie dało** — pomiar z Windows dalej
  pokazał ok. 32 ms na klatkę. Liczba kontrolek nie jest więc przyczyną
  (wcześniejsza korelacja była przypadkowa: lekkie strony są też krótkie).
  Wygląd wrócił do kart, bo nowy nie podobał się użytkowniczce.
- **Zdejmowanie stylu WS_EX_LAYERED.** Okno buduje się niewidoczne
  (`-alpha 0`) i pokazuje gotowe (`-alpha 1`) — Tk zostawia po tym na oknie styl
  „warstwowy”, a każde przerysowanie takiego okna idzie w Windows przez
  menedżera kompozycji. Po pokazaniu okna styl jest zdejmowany
  (`win_drop_layered`). Tego nie da się sprawdzić na Linuksie, bo tam takiego
  stylu nie ma.
- Pomiar dopisuje **wysokość przewijanej treści** (strona „O programie”:
  6445 px), a `GYRACORE_SHORT_ABOUT=1` zostawia listę źródeł niską — do
  sprawdzenia, czy koszt zależy od wysokości strony.

## 4.5.11 — 2026-12-08
**Znaleziona przyczyna skakania: strona zbudowana z setek kontrolek.
Strona „O programie” ma ich teraz 80 zamiast 893.**

Pomiar z Windows, ta sama sesja, trzy strony — koszt klatki przewijania zależy
wprost od liczby kontrolek na stronie:

| kontrolek na stronie | mediana klatki |
|---|---|
| 893 („O programie”) | 29–34 ms |
| 197 | 15–17 ms |
| 132 | **1,1 ms** |

Każda kontrolka CustomTkintera to osobne płótno z rysowanymi zaokrągleniami,
więc Windows przy każdym przesunięciu treści przerysowuje je wszystkie po kolei.
Stąd i skoki, i rozerwany obraz (pasy starej i nowej treści naraz) na nagraniu.

- **Lista kroków metodyki i lista ograniczeń są teraz polami tekstowymi**, tak
  jak od dawna lista źródeł — zamiast 29 kart i 7 wierszy złożonych z ramek,
  napisów i odnośników. Numery źródeł pozostają klikalne i nadal prowadzą do
  pozycji na liście; tekst dodatkowo da się zaznaczyć i skopiować, czego
  w kontrolkach nie było.
- Wspólny budulec `_text_block()` — ten sam wzorzec można teraz zastosować na
  kolejnych ciężkich stronach.
- Zmierzone po zmianie (Linux): klatka 2,5 → **4,9 ms** przy 80 kontrolkach
  zamiast 893; na Windows, według pomiarów z tej samej sesji, powinno zejść
  z ok. 32 ms do ok. 1 ms.

## 4.5.10 — 2026-12-08
- Pomiar przewijania dopisuje liczbę elementów przewijanej treści. Strona
  „O programie” ma ich 893 — przy kosztownym rysowaniu od razu widać, czy chodzi
  o ciężką stronę, czy o coś wspólnego dla całego okna.

## 4.5.9 — 2026-12-08
**Po zatrzymaniu kółka treść staje; klatka proszona najwcześniej, jak się da.**

- **Treść nie jedzie dalej po zatrzymaniu kółka.** Cel animacji mógł wyprzedzać
  treść o sześć kliknięć kółka albo półtora ekranu. Na komputerze, na którym
  klatka trwa kilkadziesiąt ms, kliknięcia zdążą się nazbierać i po puszczeniu
  kółka strona jechała jeszcze sama przez pół dokumentu. Zapas to teraz dwa
  kliknięcia, najwyżej pół widocznej wysokości.
- Kolejna klatka animacji jest zamawiana po 1 ms zamiast po 6 ms — tam, gdzie
  pętla zdarzeń nadąża, ruch jest gęstszy (zmierzone: 7,5 → 2,6 ms na klatkę).
- Pomiar dopisuje, czy okno ma włączone podwójne buforowanie (`bufor okna`),
  bo to ono jest głównym podejrzanym o kosztowne przerysowania w Windows.

## 4.5.8 — 2026-12-08
**Klatka przewijania nie czeka już na odrysowanie, gdy komputer za nim nie nadąża.**

Pomiar z Windows (`GYRACORE_SCROLL_DEBUG=1`) pokazał klatki po **38–42 ms**
(u autora testów na Linuksie: 4 ms), najdłuższe 132 ms — przy takim tempie każda
klatka przesuwała treść o kawał strony i to widać jako skakanie.

- Animacja przesuwa treść i **czeka na odrysowanie tylko wtedy, gdy poprzednia
  klatka zmieściła się w 16 ms**. Powyżej tego progu odrysowanie zostaje zwykłej
  pętli zdarzeń, zamiast zatrzymywać klatkę w środku ruchu.
- Pomiar wypisuje teraz także **rozbicie klatki na części**: ile trwa samo
  przesunięcie treści, a ile odrysowanie okna. Dzięki temu widać, co dokładnie
  kosztuje, zamiast zgadywać.

## 4.5.7 — 2026-12-08
- Pomiar przewijania (`GYRACORE_SCROLL_DEBUG=1`) zapisuje się też do pliku
  `scroll-debug.log` w folderze danych programu. Wersja zainstalowana z paczki
  nie ma okna konsoli, więc sam wydruk na ekran nikomu nic nie pokazywał —
  plik można po prostu wysłać.

## 4.5.6 — 2026-12-08
**Przyciski jednej wielkości, odstęp między sąsiednimi; przewijanie nie
przeskakuje o pół ekranu w jednej klatce.**

- **Jedna wysokość dla wszystkich przycisków z napisem** (34 px). Dotąd przycisk
  główny był o 4 px wyższy od zwykłego, więc każda para obok siebie („Pobierz
  BLAST+” i „Wskaż folder…”, OK i Anuluj w oknach) wyglądała jak z dwóch
  różnych programów. Szerokości są teraz zaokrąglane w górę do siatki 10 px,
  z najmniejszą 90 px (przyciski z samą ikoną zostają małe).
- **Wiersze strony „Środowisko”**: wszystkie przyciski mają jedną szerokość
  (150 px) i stały odstęp 10 px; dotąd dwa przyciski obok siebie stykały się
  bokami, bo oba odstępy wypadały po zewnętrznych stronach pary.
- **Przewijanie: jedna klatka animacji przesuwa treść najwyżej o 32 px**
  (skalowane do ekranu). Gdy klatka trwa dłużej, niż powinna — wolniejszy
  komputer, przerysowanie całego okna — ruch rozkłada się na więcej klatek
  zamiast przeskoczyć o kawał strony. Model ruchu podąża wtedy za tym, co
  naprawdę widać, więc po zwolnieniu nic nie „dogania” skokiem.

## 4.5.5 — 2026-12-08
**Pełna, sprawdzona lista tego, co jest w paczce, z odnośnikami do licencji.**

- `docs/THIRD_PARTY_LICENSES.md` wymienia teraz **wszystko**, co trafia do `.exe`
  i AppImage, z odnośnikiem do tekstu licencji każdej części: doszły bootloader
  PyInstallera (GPL-2 z wyjątkiem pozwalającym wkompilować go w dowolny program),
  OpenSSL w Pythonie (Apache-2.0), OpenBLAS wewnątrz NumPy (BSD-3-Clause),
  biblioteki obrazów wewnątrz Pillow (ich noty są w licencji Pillow), Tcl/Tk,
  kreator Inno Setup i uruchamiacz AppImage. Osobna tabela mówi, czego w paczce
  **nie ma** (BLAST+, ViennaRNA).
- Poprawione: CustomTkinter ma w paczce licencję **MIT** (metryczka pakietu
  wspomina też CC0 — plik LICENSE jest MIT); openpyxl nie dołącza do paczki pliku
  z tekstem licencji, więc podajemy stronę projektu.
- `packaging/collect_licenses.py` zbiera też licencję PyInstallera i wypisuje
  części systemowe (Python, Tcl/Tk, OpenSSL, OpenBLAS, Inno Setup, AppImage)
  wraz z adresami tekstów.
- Wszystkie odnośniki sprawdzone (jeden, do repozytorium openpyxl, jest
  nieosiągalny z tego środowiska — otwiera się w przeglądarce).

## 4.5.4 — 2026-12-08
**ViennaRNA nie wchodzi do gotowych paczek; w paczce jest tylko to, co musi być.**

- Licencja ViennaRNA pozwala używać jej za darmo, ale **zabrania rozpowszechniania
  za opłatą** — a to nie da się pogodzić z licencją GPL, na której wydawany jest
  cały program. Kreator `.exe` i AppImage już jej nie zawierają
  (`excludes=["RNA"]` w przepisie PyInstallera). Program bez niej działa i pomija
  test dostępności matrycy; przy instalacji z kodu źródłowego instaluje ją sam
  użytkownik przez `pip`, wprost od autorów.
- **ViennaRNA jest oznaczona jako opcjonalna** na stronie „Środowisko” (dotąd
  brak tej jednej biblioteki wyglądał na błąd wymagany do usunięcia, choć żadne
  narzędzie jej nie potrzebuje — zgodnie z tym, co pisze dokumentacja).
- W wersji z paczki strona „Środowisko” nie proponuje już `pip install`
  (w paczce nie ma pipa): przy ViennaRNA tłumaczy, czemu jej nie ma, a przy
  pozostałych pakietach mówi, że ich brak znaczy uszkodzoną instalację.
- README i `docs/THIRD_PARTY_LICENSES.md` opisują tę decyzję.

## 4.5.3 — 2026-12-08
**Okna mieszczą się na ekranie, przewijanie bez zacięć, pełne licencje bibliotek
w paczce, znaki towarowe innych firm.**

- **Okna wyskakujące nie wchodzą już pod pasek zadań.** Rozmiar i położenie liczy
  wspólna funkcja `fit_box`: przycina okno do obszaru roboczego **tego monitora**,
  na którym stoi program (Windows: `GetMonitorInfo`; X11: obszar odczytany
  z okna zmaksymalizowanego), zostawia zapas na ramkę okna i stawia je na środku.
  Dotąd okno „Moje organizmy” (1040 × 660, najmniejszy rozmiar 900 × 560) nie
  mieściło się na laptopie 1024 × 600 i wystawało pod pasek. Najmniejsze rozmiary
  okien też są przycinane (`fit_minsize`), a lista rozwijana sprawdza dolną
  krawędź obszaru roboczego zamiast „ekran minus 40 px”. Nowy test
  `tests/test_window_fit.py`.
- **Przewijanie bez zacięć.** CustomTkinter przy każdym ustawieniu suwaka woła
  `update_idletasks()`, czyli opróżnia **całą** kolejkę odłożonych zadań okna
  w środku klatki przewijania — jedna klatka potrafiła trwać wielokrotnie dłużej
  od pozostałych. Teraz rysowanie suwaka tego nie robi, a gdy uchwyt stoi w tym
  samym miejscu, jest pomijane w całości. Najdłuższa klatka przewijania spadła
  z 12,3 ms do 7,3 ms, a budowa okna jest o ok. 0,4 s krótsza.
  Zmienna `GYRACORE_SCROLL_DEBUG=1` wypisuje czasy klatek po każdym przewinięciu.
- **Pełne teksty licencji w paczce.** `packaging/collect_licenses.py` zbiera przy
  budowaniu licencje i noty autorskie wszystkich bibliotek, które pakuje
  PyInstaller, do `docs/THIRD_PARTY_LICENSES_FULL.txt` (wymóg MIT, BSD i podobnych).
  `docs/THIRD_PARTY_LICENSES.md` mówi teraz wprost, co jest w paczce, skąd wziąć
  kod źródłowy każdej części (wymóg GPL dla primer3-py) i na jakich zasadach
  pobierane są dane NCBI i Ensembl.
- **Znaki towarowe innych firm.** `docs/TRADEMARKS.md` i `.pl.md` wymieniają
  TaqMan, SYBR, EvaGreen, ZEN, TAO, MGB, Primer Express, LCGreen, Gibson Assembly,
  In-Fusion, BLAST, Excel i Windows razem z właścicielami i mówią, że program
  używa tych nazw opisowo i nie jest z tymi firmami powiązany.
- **Polityka prywatności 2.1**: wiersz o odnośnikach otwieranych w przeglądarce
  — program nie dołącza do nich żadnych danych.
- Poprawki tekstów: oba pliki README nie wymieniają już pakietu `reportlab`
  (program go nie używa od 2.x) i podają zgodnie Python 3.9 jako najniższą wersję.

## 4.5.2 — 2026-12-08

## 4.5.1 — 2026-12-08
**Adresy dla użytkownika prowadzą do repozytorium publicznego.**

- Kreator instalacji (adres wydawcy, wsparcia i aktualizacji), `CITATION.cff`
  oraz oba pliki README podają `https://github.com/GyraCore/GyraCore-Primer-Design`
  zamiast repozytorium prywatnego, którego użytkownik nie otworzy. Plik `NOTICE`
  odsyła po adres kodu źródłowego do CITATION i README — teraz jest tam prawdziwy
  adres (wymóg GPL). Sprawdzanie aktualizacji w kopii z paczki już wcześniej
  wskazywało ten adres (`DEFAULT_REPO`).
- Repozytorium prywatne zostaje adresem roboczym (`origin`); nic, co widzi
  użytkownik, do niego nie odsyła.

## 4.5.0 — 2026-12-08
**Aktualizacja wstrzymywana przy własnych zmianach, README po angielsku
i po polsku, GyraCore jako wydawca, przegląd źródeł.**

- **Własne zmiany w kodzie wstrzymują aktualizację.** Program sprawdza to, **zanim**
  cokolwiek zaproponuje: okno aktualizacji pisze, że nowa wersja jest, ale
  automatyczna aktualizacja nie wejdzie bez ruszania Twoich poprawek, wymienia
  pliki, które stoją na przeszkodzie, i zamiast „Zaktualizuj teraz” daje
  „Otwórz folder programu”. Scalenie nowej wersji z własnymi zmianami zostaje po
  stronie użytkownika. To samo przy ręcznym „Sprawdź aktualizacje”.
- **README w dwóch wersjach**: `README.md` po angielsku (główna) i
  `README.pl.md` po polsku, wzajemnie podlinkowane. Przycisk „README”
  w „O programie” otwiera wersję w języku okna; obie trafiają do paczek.
- **GyraCore jako wydawca.** Plik `.exe` dostał zasób wersji Windows
  (CompanyName, ProductName, LegalCopyright = GyraCore), kreator instalacji —
  adresy wydawcy, wsparcia i aktualizacji, a AppImage — opis po angielsku
  i po polsku. (Ostrzeżenie SmartScreen bierze się z braku podpisu
  certyfikatem, nie z tych pól.)
- **Przegląd wszystkich źródeł w PubMed** (71 pozycji, zapytania przez NCBI
  E-utilities): poprawione dane bibliograficzne —
  [69] błędna lista autorów (była praca Nazarenko 2002 o starterach
  samowygaszających, a opis dotyczył pracy o wpływie struktury oligo na barwnik;
  jest: Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A, z numerem DOI),
  [50] pełny tytuł REBASE i numer zeszytu, [29] zakres stron qPrimerDB 2.0,
  [12] pełny tytuł RefSeq, [5] i [20] numery zeszytów. Adresy źródeł
  internetowych sprawdzone ponownie.
- **Lista źródeł jest po angielsku w obu wersjach językowych** (dotąd pięć
  pozycji miało uwagi po polsku, które w wersji angielskiej zostawały
  nieprzetłumaczone na stronie „Źródła”). Nowy test pilnuje, żeby listy
  w README i w programie były identyczne.

## 4.4.0 — 2026-12-08
**Instalacja jednym plikiem: kreator `.exe` dla Windows i AppImage dla Linuksa.**
Program nie wymaga już instalowania Pythona ani pakietów.

- **Windows**: `GyraCore_Primer_Design-<wersja>-setup.exe` — kreator z powitaniem,
  licencją GPL, wyborem folderu, skrótem w menu Start i na pulpicie oraz
  odinstalowaniem. **Bez praw administratora** (instalacja w folderze
  użytkownika). Przed instalacją kreator pokazuje, czym program jest, a czym nie
  (`packaging/przed_instalacja.txt`).
- **Linux**: `GyraCore_Primer_Design-<wersja>-x86_64.AppImage` — jeden plik,
  nadaje się prawo uruchamiania i klika.
- **GitHub buduje oba pliki sam**: po oznaczeniu wersji tagiem (`git tag v4.4.0`)
  Windows i Linux budują swoje paczki i wkładają je do wydania razem z opisem
  zmian wziętym z tej historii (`.github/workflows/release.yml`).
- **Dane użytkownika oddzielone od plików programu.** Zainstalowana kopia leży
  w folderze tylko do czytania, więc projekty, wyniki i pobrane genomy idą do
  folderu użytkownika: `%LOCALAPPDATA%\GyraCore Primer Design` (Windows) albo
  `~/.local/share/gyracore-primer-design` (Linux). Odinstalowanie programu ich
  nie kasuje, a nowa wersja instalowana na starej je zastaje. W kopii
  z repozytorium nic się nie zmienia — dane dalej leżą obok programu.
- **Aktualizacje rozpoznają, skąd program pochodzi**: kopia z gita aktualizuje
  się na miejscu, a zainstalowana z pakietu dostaje przycisk „Pobierz nową
  wersję”, który otwiera stronę wydań (nową wersję instaluje się na starej).
- Nowy folder `packaging/` (przepis PyInstallera, skrypt Inno Setup, skrypty
  budowania dla obu systemów) i testy pilnujące, że paczka niesie dokumenty,
  instalator nie żąda praw administratora, a dane nie trafiają do plików programu.

**Uwaga:** plik nie jest podpisany certyfikatem wydawcy, więc Windows pokaże
ostrzeżenie SmartScreen („Więcej informacji → Uruchom mimo to”). Podpisanie
wymaga płatnego certyfikatu.

## 4.3.0 — 2026-12-08
**Program sam sprawdza, czy jest nowsza wersja — i aktualizuje się po Twojej
zgodzie.** Koniec z pilnowaniem repozytorium i wpisywaniem `git pull`.

- **Sprawdzanie**: raz dziennie przy starcie (w tle, bez komunikatu, gdy nic nie
  ma albo nie ma sieci) oraz przyciskiem **„Sprawdź aktualizacje”** w „O programie”.
  Program pyta o numer wersji **to repozytorium, z którego pochodzi ta kopia** —
  adres bierze z `git remote`, więc czyjś fork sprawdza swoją wersję, a nie cudzą.
- **Okno aktualizacji** pokazuje numery wersji, wpis z historii zmian dla nowej
  wersji i trzy wyjścia: „Zaktualizuj teraz”, „Nie teraz”, „Pomiń tę wersję”
  (pominiętej program już nie proponuje sam).
- **Zmiana metodyki jest powiedziana wprost**: gdy zmienia się pierwsza liczba
  wersji, okno pisze, że wyniki policzone nowszą wersją mogą się różnić od
  dotychczasowych, i przypomina, że numer wersji jest zapisany w każdym wyniku.
- **Aktualizacja to `git pull --ff-only`** w folderze programu, uruchamiany
  dopiero po kliknięciu. Gdy w folderze są własne zmiany, program **nic nie
  nadpisuje** — pokazuje, które pliki blokują. Kopia bez `.git` (rozpakowana
  z archiwum) nie da się zaktualizować w ten sposób i przycisk jest nieaktywny
  z wyjaśnieniem.
- **Po aktualizacji** program proponuje uruchomienie się ponownie — nowy kod
  zaczyna działać dopiero wtedy.
- W trakcie liczenia program nie zawraca głowy aktualizacją.
- Sprawdzanie przy starcie da się wyłączyć („O programie” → „Aktualizacje”).
  Wysyłane jest tylko żądanie pobrania pliku z numerem wersji — bez danych
  o genach i bez identyfikatora użytkownika; opisuje to polityka prywatności.
- Przy okazji: listy w dokumentach obsługują **punkt w punkcie** (wcięty
  „- ” dostaje własny znacznik i głębsze wcięcie zamiast wtapiać się w zdanie).
- Nowy moduł `gyracore_primer/system/update.py` i 23 testy w `tests/test_update.py`
  (porównywanie numerów wersji, odczyt historii zmian, odstęp między
  sprawdzeniami, pomijanie wersji, blokady i to, że `git pull` nie rusza, gdy
  coś blokuje).

## 4.2.2 — 2026-12-08
**Przegląd wszystkich tekstów: poprawność, aktualność, dokumenty prawne.**

- **Punkty i numeracja stoją tam, gdzie powinny.** Tabulator po znaczniku trafiał
  w przystanek wypadający na lewo od tekstu, więc pierwszy wiersz zaczynał się
  tuż za kropką, a dalsze dopiero przy wcięciu — i widać było „skok”. Przystanek
  stoi teraz dokładnie tam, gdzie zaczyna się zawinięty wiersz.
- **Polityka prywatności 2.0** (PL/EN), bo poprzednia opisywała program sprzed
  czterech wersji głównych:
  - nowa sekcja **„Dane osobowe i RODO”**: twórca nie zbiera danych osobowych
    i nie jest ich administratorem; dane wpisane do programu zostają na dysku
    użytkownika, a administratorem jest on sam albo jego instytucja;
  - nowa sekcja **„Kod źródłowy i licencja”** (GPL, gdzie szukać kodu, gdzie
    zastrzeżenie nazwy i logo);
  - dane referencyjne to już nie „RefSeq/GRCh38”, tylko dane wybranego organizmu
    z RefSeq, Ensembl albo z własnych plików;
  - dopisane pobieranie BLAST+ z serwera NCBI;
  - usunięte odwołanie do źródła „Dane lokalne”, którego nie ma od 4.0.0 —
    zamiast niego opis, co naprawdę sięga do sieci po pobraniu danych
    (wyłącznie kontrola SNP w Ensembl, do wyłączenia);
  - kontakt przez repozytorium zamiast „zespołu, który udostępnił program”;
    numer i data wejścia w życie polityki.
- **Wyłączenie odpowiedzialności**: połączenia sieciowe opisane zgodnie ze stanem
  programu (także PyPI i repozytoria systemu przy instalacji narzędzi).
- **`NOTICE`** mówi, gdzie jest kod źródłowy — tego wymaga praktyka przy GPL.
- **„O programie”** zaczyna się od noty „© 2026 GyraCore” przy informacji
  o licencji (GPL v3 oczekuje takiej noty w programie z interfejsem).
- **Zasady znaków**: usunięte potoczne zdanie „Program jest do grzebania w nim”,
  treść bez zmian merytorycznych.
- **Sprzątanie po usuniętych funkcjach**: opisy w kodzie i dwa martwe wpisy
  tłumaczeń mówiły jeszcze o „trybie podglądowym” i o kontroli „e-mail”, których
  nie ma; nazwa modułu silnika w opisie raportów była sprzed restrukturyzacji.
- Przegląd tekstów widocznych w programie (tytuły i opisy kart, komunikaty,
  tłumaczenia EN) nie wykazał błędów językowych ani pozostałości po usuniętych
  funkcjach; sprawdzone automatycznie (polskie znaki i polskie słowa po stronie
  angielskiej, napisy nieprzetłumaczone, typografia) i przeczytane.

## 4.2.1 — 2026-12-04
**Punkty i numeracja: znacznik w swojej kolumnie, zawinięty wiersz pod tekstem.**

- **Wcięcie wiszące w dokumentach w programie** (zastrzeżenia, prywatność, znaki
  towarowe oraz okno warunków przy pierwszym uruchomieniu). Dotąd zawinięty wiersz
  punktu zaczynał się pod kropką, a nie pod tekstem — przez co trudno było
  zobaczyć, gdzie kończy się jeden punkt, a zaczyna następny.
- **Numeracja „1.”, „2.”, „3.” stoi jedna pod drugą.** Wcześniej kolejne pozycje
  numerowane były sklejane w jeden akapit (łączenie wierszy traktowało je jak
  dalszy ciąg zdania), więc lista wyglądała jak ciągły tekst.
- **Punkty w kartach narzędzi** (uwagi klonowania i planu Sangera, ostrzeżenia SNP,
  uwagi analizatora oligo, lista uwag w szczegółach pary) też mają znacznik
  w osobnej kolumnie — napis „• …” w jednej etykiecie wyglądał dobrze tylko do
  pierwszego zawinięcia.
- Oba miejsca czytające Markdown (okno warunków i strona „Prywatność
  i zastrzeżenia”) korzystają teraz z jednego kodu (`md_insert`), więc nie da się
  ich rozjechać. Nowe testy w `tests/test_scroll.py`.
- Raporty HTML były w porządku od początku: używają prawdziwych list `<ul>`/`<ol>`,
  a spis źródeł ma własną siatkę z kolumną na numer.

## 4.2.0 — 2026-12-04
**Program otwiera się na cały ekran; zastrzeżenie nazwy i logo widoczne
w programie, a nie tylko w plikach.**

- **Start na pełnym obszarze roboczym ekranu** (bez paska zadań), zamiast okna
  1440 × 900 na środku. Okno jest maksymalizowane po systemowemu — przycisk
  „przywróć” i przyciąganie do krawędzi działają normalnie, a zmniejszenie okna
  zostaje w rękach użytkownika. Stan nadawany jest oknu jeszcze niewidocznemu,
  więc po pokazaniu nic nie przeskakuje.
- **Nowy plik `NOTICE`** (PL + EN) obok `LICENSE`: warunek dodatkowy na podstawie
  punktu **7(e)** licencji GPL-3.0 — licencja nie udziela praw do nazwy GyraCore,
  nazw programów z tej rodziny, **logo głównego ani logo zrobionego pod konkretny
  program**. Pliki `assets/primer_design_icon.*` nie są objęte GPL. To miejsce,
  w które zagląda ktoś, kto bierze kod — dotąd zasady były tylko w `docs/`.
- **Zasady znaków do otwarcia w programie**: strona „Prywatność i zastrzeżenia”
  ma trzecią zakładkę **„Znaki towarowe”** (PL/EN, z tego samego pliku co
  w repozytorium), odnośnik jest w stopce okna i w „O programie”.
- **`assets/README.md`** mówi wprost, które pliki graficzne są znakiem (ikony
  programu — poza GPL), a które są częścią programu (ikony pozycji menu — GPL).
- **Zasady doprecyzowane**: obejmują logo główne i logo każdego programu z rodziny;
  dodana lista „co zmienić w forku” (nazwa, pakiet, ikony, nagłówek raportu,
  cytowanie) i zdanie wprost, że **program jest do grzebania w nim** — GPL pozwala
  czytać kod, poprawiać i rozwijać, pod warunkiem dzielenia się zmianami; zastrzeżona
  jest wyłącznie nazwa i logo. Dopisana uwaga, że znaki nie są zarejestrowane
  w urzędzie patentowym (rejestracja to osobna sprawa) i że niezależnie od niej
  wprowadzanie w błąd co do pochodzenia programu jest zakazane przez przepisy
  o zwalczaniu nieuczciwej konkurencji.

## 4.1.3 — 2026-12-04
**Kreski rozdzielające w menu.**

- Menu ma teraz dwie kreski: pod nagłówkiem (nazwa i wersja programu) oraz nad
  dolną częścią (przełącznik języka i status). Wcześniej pierwszą z nich była
  ciemna linia w kolorze marki, której na granatowym tle prawie nie było widać,
  a drugiej nie było wcale.
- Kreska jest rysowana gradientem: wygaszona na końcach, jaśniejsza pośrodku —
  widać ją, ale nie przecina menu na pół jak linia w jednym kolorze. W wąskim
  pasku ikon jest krótka i wyśrodkowana pod kafelkiem pozycji, w rozwiniętym
  menu idzie przez całą szerokość treści.

## 4.1.2 — 2026-12-04
**Poprawka do 4.1.1: menu nie przewija się razem ze stroną narzędzia.**

- Reguła „pole tekstowe oddaje kółko stronie, gdy nie ma już czego przewijać”
  działała dla **każdej** przewijanej listy w oknie, a nie tylko dla tej, na
  której stoi pole. Przez to kółko nad polem z genami albo z sekwencją
  przewijało jednocześnie stronę narzędzia i menu po lewej — mimo że myszy nad
  menu nie było. Teraz pole oddaje kółko wyłącznie swojej własnej stronie.
- Test `tests/test_scroll.py` pilnuje tego wprost: sąsiednia lista nie dostaje
  kółka od pola stojącego na innej stronie.

## 4.1.1 — 2026-12-04
**Kółko myszy: menu przewija się normalnie, a pole tekstowe nie zabiera
kółka stronie.**

- **Menu przewijało się po kilka pikseli na kliknięcie kółka.** Pasek miał
  własną obsługę kółka (`yview_scroll` o jedną „jednostkę”), a płynne
  przewijanie stron ustawia jednostkę płótna na 1 px — gdy kółko trafiło
  w miejsce bez tej własnej obsługi (np. w ikonę pozycji), jednostka zostawała
  ustawiona i od tej pory menu jechało 1 px na kliknięcie. Teraz menu korzysta
  z tego samego płynnego przewijania co strony, a drugi zestaw pozycji (wąski
  pasek ikon) jedzie razem z nim w każdej klatce ruchu.
- **Pole tekstowe zatrzymywało przewijanie strony.** CustomTkinter oddaje kółko
  polu tekstowemu bezwarunkowo, więc wystarczyło najechać myszą na pole z genami
  albo z sekwencją i strona stawała, dopóki mysz z niego nie zjechała. Teraz pole
  przewija się samo, dopóki ma co przewijać, a na swoim końcu (albo gdy cały tekst
  widać) oddaje kółko stronie — tak jak w przeglądarce. Tak samo kółko nad
  suwakiem tej strony przewija stronę; lista w liście nadal przewija się sama.
- **Szybsza reakcja**: jedno kliknięcie kółka to 120 px (było 100), ruch dojeżdża
  w ok. 0,2 s zamiast 0,3 s i w pierwszych 60 ms pokonuje ok. 75 % drogi.
- Nowe testy `tests/test_scroll.py` (pomijane tam, gdzie nie ma tkintera i ekranu).

## 4.1.0 — 2026-12-04
**Pełna kontrola nad tym, czym liczy dany organizm: ustawione składniki danych,
wybór między wersjami i wyszarzone to, czego organizm mieć nie może.**

- **„Zarządzaj organizmami…” pokazuje składniki danych.** Dla wybranego gatunku
  są trzy nowe sekcje: **Ustawione dla tego organizmu** (indeks sekwencji, baza
  BLAST RNA, baza BLAST genomowa — co jest ustawione i z której wersji danych),
  **Indeks sekwencji — do wyboru** i **Bazy BLAST — do wyboru** (wszystko, co leży
  na dysku we wszystkich wersjach tego organizmu, z przyciskami „Ustaw domyślny”,
  „Ustaw jako RNA”, „Ustaw jako genomową”). Składnik, którego nie wskazano ręcznie,
  program znajduje w folderze wersji domyślnej i tak go opisuje — tak samo, jak
  potem bierze go narzędzie.
- **Składniki są niezależne**: indeks może pochodzić z jednego wydania, a baza
  BLAST z innego (np. z gotowej bazy NCBI). Gdy tak jest, okno mówi to wprost,
  a projekt i raport zapisują, czym naprawdę policzono.
- **Czego organizm mieć nie może, o to program nie pyta.** Pole bazy genomowej,
  przycisk „Wskaż plik bazy…”, „Pobierz i zbuduj bazę genomową” i opcja „Także
  genom…” są nieaktywne z podanym powodem, gdy nie ma pliku genomu (organizm
  z samego transkryptomu, wydanie Ensembl bez pliku DNA). To samo na stronie
  „Dane projektu”. Dotąd było to sprawdzane tylko dla organizmów z własnych plików.
- **Propozycje ścieżek wszędzie, gdzie coś powstaje**: strona „Dane projektu”
  wypełnia pola indeksu i baz miejscem, w które program je zbuduje, gdy jeszcze
  ich nie ma (wcześniej robiła to tylko dla tego, co już leżało na dysku).
- Jedno miejsce w kodzie mówi, co dany organizm może mieć
  (`organisms.has_asset` / `asset_reason`), i jedno, gdzie leży indeks
  (`datasets.index_path`) — razem z `blast_db_path` z 4.0.1. Pilnują tego testy
  w `tests/test_blast_paths.py`.

## 4.0.1 — 2026-12-04
**Bazy BLAST: program pokazuje, gdzie je zbuduje — dla wybranego organizmu,
a nie dla człowieka.**

- **Pola baz BLAST są od razu wypełnione** ścieżką, w którą program sam zbuduje
  bazę wybranego organizmu (`…/<gatunek>/<wydanie>/blast/<nazwa>`). Wcześniej
  pola były puste, dopóki coś nie zostało pobrane, więc po wybraniu np. psa nie
  było widać, dokąd baza trafi. Propozycja idzie za organizmem i za folderem
  danych; ręcznie wskazana ścieżka do istniejącej bazy nie jest ruszana.
- **Nazwa bazy w etykiecie jest nazwą tego organizmu** — np. „Baza RNA
  (GCF_011100685.1_UU_Cfam_GSD_1.0_rna)”. Wcześniej etykieta pisała na sztywno
  `GRCh38_latest_rna`, czyli nazwę bazy człowieka, przy każdym organizmie.
- **„Zapisz bazy” przyjmuje ścieżkę, w której baza dopiero powstanie**, jeśli
  jest to właśnie miejsce, w które program buduje bazy tego organizmu, i mówi
  o tym wprost. Każda inna nieistniejąca ścieżka to nadal błąd — literówki
  w niej nie widać aż do liczenia.
- Ścieżka bazy BLAST ma teraz **jedno miejsce w kodzie**
  (`datasets.blast_db_path`), z którego korzysta i okno, i budowanie baz
  (RefSeq, Ensembl, organizmy z plików) — nie da się ich rozjechać. Pilnuje
  tego nowy plik testów `tests/test_blast_paths.py`.

## 4.0.0 — 2026-12-03
**Koniec trybu „NCBI online”: startery projektuje się wyłącznie na danych
pobranych na dysk.** To zmiana metodyki, stąd nowy numer główny.

- **Usunięty tryb „NCBI online”** — program nie pobiera już transkryptów wprost
  z NCBI Entrez w trakcie projektowania. Powody są dwa i oba dotyczą wyniku,
  a nie wygody:
  - **wynik nie był przypisany do żadnego wydania danych** — sekwencje pobierane
    „na teraz” zmieniają się razem z RefSeq, więc tego samego projektu nie dało
    się powtórzyć ani uczciwie opisać w metodach (metryczka musiała pisać
    „wydanie nieznane”);
  - **nie było kontroli specyficzności** — BLAST działa na lokalnej bazie, więc
    przy źródle online program porównywał startery tylko z wariantami tego
    jednego genu, a nie z całym transkryptomem.
- **Usunięte pole e-mail i klucz API NCBI** razem z kontrolami środowiska
  „E-mail dla NCBI Entrez” i „Połączenie z NCBI Entrez”. Program nie prosi już
  o żadne dane kontaktowe: serwerom NCBI przedstawia się samą nazwą
  (`tool=GyraCorePrimerDesign`). Wyszukiwanie organizmu i pobieranie danych
  działają bez zmian — to kilka zapytań przy dodaniu organizmu, a pliki idą
  przez NCBI Datasets i FTP, które e-maila nie chcą.
- **Stare ustawienia są sprzątane przy starcie**: `source`, `email`, `api_key`
  i `remember_api_key` znikają z `settings.json`, a kto miał wybrany tryb
  online, raz zobaczy wyjaśnienie, co się zmieniło i skąd wziąć dane.
- **Czym można liczyć**: pobrane dane organizmu (RefSeq, Ensembl, własne pliki),
  własne sekwencje FASTA, a w linii poleceń także pojedynczy plik GenBank
  (`--gb`). Narzędzia liczące z wklejonej sekwencji (analizator oligo,
  metylacja, dPCR, klonowanie z ORF) danych referencyjnych nie potrzebowały
  i nic się w nich nie zmienia.
- **Linia poleceń**: zniknęły `--email`, `--api-key` i `--offline`; źródłem jest
  `--local-db`, FASTA w pliku genów albo `--gb`. Brak źródła kończy się
  czytelnym błędem zamiast cichego sięgania do sieci.
- **Projekty policzone wcześniej** czytają się normalnie: ich metryczka nadal
  mówi, że sekwencje pobrano online i że wydanie nie jest znane, a podgląd
  projektu pisze przy ustawieniach „NCBI online (projekt policzony przed
  wersją 4.0.0)”.
- Zaktualizowane: README, metodyka w programie i raportach, polityka
  prywatności (PL/EN) i lista zależności (Biopython czyta pliki GenBank/FASTA,
  nie obsługuje już Entrez).

## 3.28.0 — 2026-12-03
**Paczka dla recenzenta: czym to policzono — kod, wywołania, progi i źródła.**

- **Nowy przycisk „Dla recenzenta ⤓”** w karcie zestawu każdego narzędzia
  (analizator oligo, klonowanie, SNP, metylacja, dPCR) i w „Wynikach i podglądzie”
  projektu dla projektowania starterów. Zapisuje jeden plik HTML, z którego — jak
  z pozostałych raportów — robi się PDF przyciskiem „Drukuj”. W środku:
  - **co policzono**: wejście i ustawienia tej analizy,
  - **jak to powtórzyć**: wywołanie w Pythonie z **tymi samymi** argumentami
    (sekwencja w całości, nie skrócona) — wklejone do Pythona liczy to samo;
    dla projektowania starterów także wiersz polecenia `blastn`,
  - **progi i kryteria** odczytane ze stałych modułu (dla projektowania starterów —
    z zestawu argumentów wybranego profilu), więc nie da się ich przepisać błędnie,
  - **kod, który to policzył** — fragmenty czytane z działającego programu
    (`inspect`), z plikiem i numerami wierszy,
  - **metodyka i źródła** — opis metody z modułu (wzory, kryteria) i pełne
    cytowania; treści publikacji program nie przepisuje, bo należy do wydawcy.
- **Kontrola poprawności obliczeń.** Nowy plik testów `tests/test_formulas.py`
  przelicza każdy wzór drugi raz, niezależnie od kodu programu: λ = −ln(1 − p),
  stężenie λ/objętość partycji, przedział Wilsona, CV = √(e^λ − 1)/(λ√n) i λ
  o najmniejszym CV (dPCR); Tm metodą najbliższych sąsiadów (SantaLucia 1998)
  — zgodna z primer3 co do setnej stopnia; równoważnik Na⁺ (von Ahsen 2001);
  konwersja wodorosiarczynem i obserwowane/oczekiwane CpG; klasy SNP
  (Reed i Wittwer); ramka odczytu ORF i zasady ochronne przed miejscem
  restrykcyjnym; pokrycie wstawki starterami do sekwencjonowania. Nie znalazły
  rozbieżności.
- Osobny test sprawdza, że **wywołanie wypisane w paczce, puszczone jeszcze raz,
  daje dokładnie ten sam wynik**, który zapisała analiza — inaczej recenzent
  dostałby wywołanie liczące co innego.
- Drobne przy okazji: nieaktualna nazwa modułu `hf_melt` w opisach metody
  (teraz `engine/melt.py`), lista źródeł w analizach narzędzi nie rozjeżdża się
  już w raporcie projektu, brakujące tłumaczenie „Zapisano”.

## 3.27.0 — 2026-12-03
**Własny organizm także z adresu do pobrania.**

- W oknie „Własny organizm z plików” w polach genomu, adnotacji i transkryptów można
  teraz podać **adres http(s)/ftp** zamiast ścieżki na dysku. Program pobiera plik do
  `data/downloads/` i dalej postępuje tak samo jak z plikiem wskazanym ręcznie — to
  domyka „dodawanie organizmów”: z wbudowanej listy, po nazwie/taxid, z plików albo
  z linku (Ensembl, GENCODE, własny serwer).
- Pobieranie idzie w wątku i pokazuje postęp w oknie; okno nie zamarza, a po pobraniu
  komunikat znika.

## 3.26.0 — 2026-12-03
**Ten sam katalog organizmów w narzędziach co w bibliotece; „domyślne” zamiast
„w użyciu”.**

- **Pole organizmu w karcie narzędzia i w „Danych projektu” pokazuje pełny katalog** —
  ten sam co na stronie „Dane i bazy”: najpierw **Moje organizmy** (także dopisane
  ręcznie), potem wbudowane grupy z nazwami zwyczajowymi (43 pozycje). Dotąd były tam
  tylko gatunki z pobranymi danymi, więc nie dało się nawet wskazać organizmu, dla
  którego trzeba dopiero pobrać dane.
- **Wybór organizmu bez pobranych danych mówi to wprost**: „Dla organizmu *Mus musculus*
  nie ma jeszcze pobranych danych — pobierz je w «Danych i bazach»”, lista wydań
  wyłączona, przycisk na czerwono. Kliknięcie nagłówka grupy nie jest wyborem.
- **„w użyciu” → „domyślne”** w oknie „Zarządzaj organizmami” (i „Używaj” → „Ustaw
  domyślne”). Ta wersja jest tym, od czego program zaczyna — a nie jedyną, której wolno
  użyć: narzędzie i projekt mogą wybrać inną.
- **Usunięcie otwartego projektu przenosi na stronę „Projekt”** zamiast zostawiać na
  karcie, która właśnie się zablokowała (wyglądało to na zawieszenie programu),
  z komunikatem „Usunięto projekt «…». Wybierz inny albo utwórz nowy.”

## 3.25.0 — 2026-12-03
**„Dane i bazy” to biblioteka: dodaje się tu organizmy i pobiera ich dane.**

Strona przestała wyglądać na miejsce, w którym ustawia się, na czym liczą narzędzia —
bo nim nie jest. Nowy układ i nowy podtytuł mówią to wprost: *„na czym policzy konkretna
analiza, wybierasz w karcie narzędzia, a projekt ma to w «Danych projektu»”*.

- **1. Dodaj organizm** — wbudowana lista, nazwa łacińska albo taxid, plus
  **„Dodaj ręcznie z plików…”**. Obok „Zarządzaj organizmami…”, czyli okno do usuwania
  i poprawiania tego, co już dodane (wbudowanych nie da się zepsuć).
- **2. Pobierz dane tego organizmu** — folder i pobieranie **widoczne zawsze**, a nie
  tylko przy źródle „Dane lokalne”. Pobieranie danych jest sensem tej strony, więc
  chowanie go za przełącznikiem źródła było pomyłką.
- **3. Bazy BLAST**, niżej **„Co jest na dysku”** (sprawozdanie, nie ustawienie)
  i **„NCBI online — ustawienia”** (e-mail i klucz API; dotyczy liczenia bez pobranych
  danych).
- **Koniec z czerwonymi ramkami na tej stronie**: domyślny folder danych nie jest błędem
  — program zakłada go przy pobieraniu. Czerwone zostaje tylko to, co naprawdę jest nie
  tak: e-mail niepasujący do adresu.

## 3.24.0 — 2026-12-03
**O uruchomieniu analizy decyduje narzędzie, nie strona z danymi.**

- **„Dane i bazy” przestaje świecić na czerwono.** To biblioteka: brak pobranego wydania
  nie jest usterką programu, tylko informacją dla narzędzia, które akurat go potrzebuje.
  Dotąd czerwona kropka w menu zapalała się przy każdym braku danych — także wtedy, gdy
  chciało się użyć metylacji albo analizatora oligo, które danych nie dotykają.
- **„Środowisko” alarmuje wyłącznie o środowisku**: Python, biblioteki, BLAST+, certyfikaty.
  Kontrole danych (`email`, `ncbi`, `local_index`, `blast_db`, `genome_db`) zniknęły z jego
  listy i z licznika „brakuje: N” — one należą do biblioteki i do narzędzi.
- **Blokady zostały tam, gdzie są prawdziwe**: projektowanie starterów nadal nie ruszy bez
  indeksu i bazy BLAST (z komunikatem, czego brakuje), klonowanie i SNP mówią to w karcie
  „Dane do tej analizy”, a metylacja, analizator oligo i dPCR działają zawsze.

Sprawdzone na uruchomionym programie bez żadnych pobranych danych: obie kropki w menu
zgaszone, „Środowisko” pokazuje „wszystko na miejscu”, metylacja działa, a projektowanie
jest zablokowane z konkretnym powodem.

## 3.23.0 — 2026-12-03
**Wybór danych: organizm zawęża wydania, a pusta biblioteka mówi to wprost.**

- **Dwa pola zamiast jednego** — „organizm” (opcjonalny) zawęża listę wydań do tego
  organizmu, bez niego widać wszystkie pobrane. Po zawężeniu etykiety są krótsze (samo
  wydanie, bo nazwa stoi obok). Dotyczy tak samo **karty narzędzia** i **„Danych
  projektu”** — to ten sam kod, więc listy się nie rozjadą.
- **Na listach są tylko dane, które są na dysku.** Dotąd pokazywały się też wydania
  „nie pobrane”, czyli takie, którymi nie dało się policzyć — wybór ma obejmować to,
  czym naprawdę można.
- **Pusta biblioteka nie udaje, że coś ma**: oba pola są wyłączone („— brak pobranych
  danych —”), opis mówi, czego brakuje **do tej konkretnej analizy** (indeksu sekwencji
  dla klonowania, bazy genomu dla SNP, danych organizmu dla projektu), a przycisk
  **„Otwórz «Dane i bazy»” jest czerwony**.
- Na stronie „Dane projektu” przy pustej bibliotece i źródle **NCBI online** zapis
  działa dalej — dane online niczego na dysku nie wymagają.

## 3.22.0 — 2026-12-03
**Wybór danych w karcie narzędzia — z blokadą, gdy zestaw należy do projektu.**

- **Karta „Dane do tej analizy”** w klonowaniu i genotypowaniu SNP: organizm z biblioteki
  programu, informacja, czy dane tego wydania są kompletne, i odnośnik do „Danych i baz”,
  gdy czegoś brakuje. **Wybór dotyczy tylko tego narzędzia** — ustawień programu nie
  przestawia, więc policzenie czegoś na innym organizmie nie zmienia tego, na czym liczą
  pozostałe narzędzia.
- **Zestaw powiązany z projektem dostaje dane projektu — i pole jest zablokowane**, z
  dopiskiem „Uzupełniono zgodnie z projektem «…»”. Zdjęcie blokady wymaga świadomego
  **„Zmień mimo to”**, a program wtedy mówi wprost, że wynik nie będzie wprost
  porównywalny z resztą projektu. Bez tej blokady samo pole wyboru robiłoby dokładnie tę
  szkodę, przed którą miało chronić: wyniki jednego projektu z różnych wydań, bez śladu.
- **To, na czym policzono, zapisuje się przy wyniku**: w kopercie analizy (`.gcres.json`,
  nowe pole `data`) i w opisie zestawu (`run.json`), a **raport zestawu wypisuje to na
  okładce** obok projektu i liczby analiz. Dotąd zestawy nie zapisywały danych wcale.
- Poprawka tłumaczeń: uwagi silnika SNP („nie znalazłam startera wspólnego dla produktu
  90–400 bp” i pokrewne) wyciekały po polsku do angielskiego okna.

## 3.21.0 — 2026-12-03
**„Dane projektu” — osobny etap w drzewie projektu.**

Dane są teraz wyraźnie na dwóch poziomach: **biblioteka programu** („Dane i bazy”,
dostępna zawsze — pobieranie organizmów, wydań i baz) oraz **dane tego projektu**
(nowa pozycja pod „Projektem”, niedostępna bez projektu).

- **Nowa strona „Dane projektu”**: wybór organizmu z biblioteki (lista mówi przy każdym
  wydaniu, czy dane są kompletne, niepełne czy nie pobrane), pliki (folder, indeks, baza
  RNA, baza genomu — wypełniane z profilu organizmu) i źródło sekwencji.
  **„Zastosuj do projektu”** zapisuje wybór w `project.json` i przestawia na niego program.
- **Projektowanie starterów potrzebuje danych o organizmie najbardziej**, więc wybór
  należy do projektu, a nie do programu: inaczej ten sam projekt policzyłby się raz na
  myszy, raz na człowieku, zależnie od tego, co akurat było ustawione.
- **Otwarcie projektu przestawia program na jego dane bez pytania** i mówi o tym
  w komunikacie. Okno z pytaniem zostaje tylko dla przypadku, w którym wyboru nie da się
  spełnić — bo tamtych plików nie ma już na dysku. Wtedy karta „Dane tego projektu”
  świeci się na czerwono i daje „Pobierz to wydanie”.
- Czego nie ma w bibliotece, tego nie da się wybrać: strona odsyła do „Danych i baz”,
  bo tam się pobiera. Pobieranie i budowanie baz **nie** przenosi się do projektu — to
  biblioteka wspólna dla wszystkich projektów.

## 3.20.0 — 2026-12-03
**Widać, na czym narzędzie policzy — zanim się policzy.**

- W karcie **„Analiza”** klonowania i genotypowania SNP doszedł wiersz mówiący wprost,
  czego program użyje **przy obecnym trybie wejścia**: „Liczę na danych: Homo sapiens ·
  RefSeq 2025”, „Liczę na danych: Homo sapiens · lokalna baza genomu (GRCh38_genome.fa)”
  albo „Liczę z wklejonej sekwencji — dane referencyjne niepotrzebne”. Wiersz nadąża za
  tym, co wpisujesz, za zmianą danych w programie i za wczytaniem zapisanej analizy.
- **SNP mówi teraz z góry, że bez lokalnej bazy genomu sekwencja wokół wariantu
  pobierze się z Ensembl** (czyli potrzebny jest internet). Dotąd można się było o tym
  przekonać dopiero po nieudanej próbie.
- Klonowanie z symbolem genu bez lokalnej bazy ostrzega **na czerwono od razu**, a nie
  dopiero po kliknięciu „Projektuj”.
- Wiersza **nie ma** tam, gdzie dane referencyjne nie są używane: metylacja, analizator
  oligo i dPCR liczą wyłącznie z tego, co się w nie wklei, a pole „na czym liczę”
  sugerowałoby zależność, której nie ma.
- `organisms.data_release()` — krótka nazwa wydania do jednego wiersza w oknie.
  `data_version()` (pełny opis do projektu i raportu, dla metod publikacji) zostaje
  bez zmian.

## 3.19.2 — 2026-12-02
**Płynna zmiana rozmiaru okna.** Zmierzone na uruchomionym programie, nie na oko:
ciągnięcie krawędzi o 40 kroków trwało **18,75 s** i wywoływało **51 954 zdarzenia
`<Configure>`; teraz to 0,99 s i 2 705 zdarzeń** (19 razy szybciej). Skok rozmiaru
(maksymalizacja): 1,03 s → 0,54 s.

- **Ukryte strony nie rosną razem z oknem.** W oknie jest ponad 2800 widżetów —
  wszystkie jedenaście stron było rozciągniętych na rozmiar kontenera (tylko
  odsuniętych poza jego krawędź), więc jedno pociągnięcie myszką przeliczało układ
  wszystkich naraz. Teraz z kontenerem rośnie tylko strona widoczna, a ukryte mają
  rozmiar stały i dopasowują się przy przejściu na nie — czyli pod zasłoną
  „Wczytywanie…”, która właśnie po to jest.
- **Zawijanie napisów przeliczane po zmianie, nie w jej trakcie**: szerokość
  zaokrąglana w dół do 12 px, a zmiana odkładana o 60 ms ciszy. Każdy piksel
  szerokości zmieniał wcześniej zawijanie, zmiana zawijania wymuszała nowy układ,
  a nowy układ dawał kolejne zdarzenia — lawina. Pierwsze ustawienie nadal dzieje
  się natychmiast, bo okna dialogowe liczą z niego swój rozmiar, zanim się pokażą.
- **Skokowa zmiana rozmiaru (maksymalizacja, przywrócenie, zmiana rozdzielczości)
  chowa obszar kart pod zasłoną**, dopóki układ się nie ustali — tak jak przy zmianie
  strony. Ciągnięcie krawędzi zasłony nie dostaje (granica: skok o ponad 12 %
  szerokości albo wysokości), bo migająca zasłona byłaby gorsza niż samo
  przeliczanie.

## 3.19.1 — 2026-12-02
**Menu: koniec z dziurą w gałęzi i ze skakaniem listy na górę.**

- **Gałąź pod „Projektem” miała 200 px wysokości przy 84 px treści.** Pionowa kreska
  gałęzi to pusta ramka, a pusta ramka CustomTkintera ma domyślnie 200 px — reszta
  rozlewała się po ~58 px nad „Starterami” i pod „Wynikami i podglądem”. Cała lista
  pozycji zeszła z 634 px do 518 px, a odstępy są teraz równe (48 px na pozycję
  nadrzędną, 42 px na podrzędną).
- **Przewinięte menu zostaje tam, gdzie je przewinięto.** Rozwinięte menu i wąski pasek
  to dwa osobne zestawy tych samych pozycji; kółko przewijało tylko ten pod kursorem,
  a przy kolejnym otwarciu menu równało się do paska — czyli po każdym kliknięciu
  pozycji wracało na górę. Teraz przewinięcie jednego przewija oba.

## 3.19.0 — 2026-12-02
**Nadpisanie zachowuje poprzedni wynik, jeśli nowy się od niego różni.**

Jedna zasada dla całego programu — i dopiero ona sprawia, że „przeliczam jeszcze raz”
nie kasuje historii:

- **W zestawie narzędzia**: policzenie tego samego wejścia jeszcze raz nadpisuje zapis,
  a poprzedni ląduje w `<zestaw>/versions/`. **Gdy wychodzi to samo — nic nie przybywa**
  (klikanie w kółko nie mnoży plików). W oknie „Poprzednie wyniki” każda analiza ma pod
  sobą swoje wersje z datą i wersją programu, do wczytania albo usunięcia pojedynczo;
  kafelek w karcie pokazuje `·N`, gdy analiza ma wcześniejsze wersje.
- **W projekcie, dla każdego genu**: ponowne policzenie tego samego genu odkłada
  poprzedni `primers.json` do `<GEN>/versions/`. W karcie genu doszedł wiersz
  „Poprzednie wersje wyniku (N)” z **„Co się zmieniło”** (lista różniących się pól),
  „Pobierz ⤓” i „Usuń”.
- Wersje **nie liczą się jako osobne analizy** — spisy i liczniki ich nie widzą,
  a usunięcie wersji nigdy nie rusza samego wyniku (`delete_version` odmawia skasowania
  czegokolwiek spoza `versions/`).
- Znaczniki czasu nie są różnicą: ponowny zapis tej samej treści nie zostawia wersji.
- Przy okazji: **opis różnic tłumaczy się na angielski** („pojawiło się”, „zniknęło”,
  „liczba pozycji”). Dotąd wyciekał po polsku także w komunikacie „Przelicz ponownie”.

Uwaga do pierwotnego pomysłu: dopisanie zapomnianego genu **niczego nie nadpisywało**
już wcześniej — wyniki leżą osobno dla każdego genu, a `project.json` ma listę uruchomień.
Wersje mają sens dokładnie tam, gdzie coś się nadpisuje, i tylko tam zostały dodane.

## 3.18.0 — 2026-12-02
**Każde narzędzie samodzielne ma własny raport HTML (i PDF z wydruku).**

- **„Raport zestawu ⤓”** w karcie „Zestaw” zapisuje `report.html` **w folderze zestawu**,
  obok analiz, których dotyczy: drzewo analiz po lewej, treść po prawej, przełącznik
  **PL/EN w samym raporcie** i wydruk na białej kartce. PDF robi się z tego pliku
  przyciskiem „Drukuj” — tak samo jak w raporcie projektu, bez żadnej nowej biblioteki.
- Okładka raportu (widoczna w druku) ma nazwę zestawu, narzędzie, liczbę analiz,
  **powiązany projekt**, jeśli jest, i zastrzeżenie o walidacji laboratoryjnej —
  zastrzeżenie musi być na pierwszej stronie każdego raportu, który wychodzi poza program.
- Pusty zestaw nie udaje raportu: program mówi, że nie ma jeszcze żadnej analizy,
  zamiast zapisać pusty plik.
- Wspólna skorupa raportów (`_html_shell`, `_pane_html`) — raport projektu i raport
  zestawu nie rozjadą się wyglądem ani sposobem drukowania, bo to ten sam kod.

## 3.17.0 — 2026-12-02
**Zestaw może należeć do projektu — jako odnośnik, nie jako kopia.**

- **Wybór projektu w karcie „Zestaw”.** Zapisuje się w opisie zestawu (`run.json`)
  i w każdej jego analizie (`.gcres.json`) jako nazwa projektu i data jego utworzenia —
  **w projekcie nie przybywa nic**. Analiza zostaje tam, gdzie była policzona, ale sama
  pamięta, czego dotyczyła, więc wysłany komuś plik mówi to samo co program.
- **„Powiązane analizy (poza projektem)”** w karcie projektu w „Wynikach i podglądzie”:
  kafelek na każdy powiązany zestaw (narzędzie, nazwa, liczba analiz), klik otwiera go
  w jego narzędziu. Raport HTML projektu **wymienia** te analizy, nie wciągając ich
  treści. Projekt znajduje je, przeglądając opisy zestawów — nie trzyma u siebie listy,
  która mogłaby się rozjechać z rzeczywistością.
- **Usunięcie projektu nie zabiera powiązanych analiz.** Okno usuwania mówi wprost,
  które zestawy zostaną na dysku, i ma **wyłączony domyślnie** haczyk „Usuń też powiązane
  zestawy”. W drugą stronę tym bardziej: usunięcie zestawu nie rusza projektu. Zestaw po
  usuniętym projekcie pokazuje go jako „(projekt usunięty)” z datą — to nadal prawda
  o tej analizie.
- Projekt rozpoznawany jest po **nazwie i dacie utworzenia razem**: sama data ma
  rozdzielczość minuty (dwa projekty założone w tej samej minucie wyglądałyby jak jeden),
  a sama nazwa nie odróżnia projektu usuniętego i założonego od nowa pod tą samą nazwą.
- Koperta wyniku (`.gcres.json`) ma nowe, opcjonalne pole `project`; starsze pliki
  wczytują się bez zmian.

## 3.16.0 — 2026-12-02
**Karta narzędzia podzielona na trzy części: zestaw, analiza, wyniki.**

- **Prawa kolumna każdego narzędzia samodzielnego** (klonowanie, SNP, metylacja, dPCR,
  analizator oligo) ma teraz: kartę **„Zestaw”** (nazwa, „Nowy”, „Poprzednie wyniki”,
  „Usuń zestaw”), kartę **„Analiza”** (komunikat, „▶ …”, „Przerwij”) i kartę
  **„Wyniki”**. Pole zestawu przeniosło się z nagłówka strony tam, gdzie jest
  potrzebne — obok przycisku liczenia.
- **Wiersz „dokąd zapis”** pod nazwą zestawu mówi wprost, gdzie wyląduje kolejny
  rachunek (`Zapis: results/methylation/Test · 2 analizy`), a przy pustym polu — że
  nazwa powstanie z daty. Nie trzeba tego zgadywać ani szukać w folderach.
- **Podgląd zestawu w karcie wyników**: kafelki analiz z bieżącego zestawu, od
  najnowszej, z godziną co do sekundy (dwie analizy z tej samej minuty muszą dać się
  odróżnić). Klik wstawia zapisaną analizę z powrotem do formularza. Osobne okno
  „Poprzednie wyniki” zostaje do przeglądania **wszystkich** zestawów narzędzia.
- **„Usuń zestaw”** kasuje ten, nad którym właśnie pracujesz — bez wchodzenia
  w osobne okno.
- dPCR nie dostał karty „Analiza”: to trzy niezależne rachunki na jednej stronie, każdy
  ze swoim przyciskiem przy swojej karcie (tak jak w 3.13.1).

## 3.15.0 — 2026-12-02
**Menu jako drzewo: to, co należy do projektu, stoi pod „Projektem”.**

- **„Startery” i „Wyniki i podgląd” są pozycjami podrzędnymi „Projektu”** — w gałęzi
  z ciągłą kreską po lewej i wciętym, mniejszym kafelkiem. Wcięcie mieści się w wąskim
  pasku ikon (88 px), więc zagnieżdżenie widać także przy zwiniętym menu: ikony dzieci
  stoją o 11 px dalej niż ikona rodzica i nie wychodzą poza pasek.
- **„Projektowanie” nazywa się w menu „Startery”** — pod „Projektem” słowo
  „Projektowanie” powtarzało tylko rodzica. Nagłówek strony nadal brzmi „Projektowanie
  starterów”.
- Kolejność menu: Projekt (Startery, Wyniki i podgląd) → narzędzia samodzielne (oligo,
  klonowanie, SNP, metylacja, dPCR) → Dane i bazy, Środowisko, O programie. „Wyniki
  i podgląd” wróciły spod dPCR do gałęzi projektu, bo tam należą.
- Poprawka z 3.14.0: karta „Przebieg” na stronie projektowania (dziennik liczenia)
  nazywała się przez pomyłkę „Zestaw”.

## 3.14.0 — 2026-12-02
**Narzędzia samodzielne odłączone od projektu — własne, nazwane zestawy wyników.**

- **Projektu wymaga już tylko projektowanie starterów** (i jego „Wyniki i podgląd”).
  Klonowanie, genotypowanie SNP, metylacja, dPCR i analizator oligo liczą z tego, co się
  w nie wklei, więc czekanie na założenie projektu było w nich zbędnym krokiem. Ikony
  tych narzędzi nie są już przygaszone i wchodzi się w nie od razu po uruchomieniu.
- **Pole „Zestaw” w nagłówku każdego z tych narzędzi.** Analiza zapisuje się sama do
  `results/<narzędzie>/<nazwa zestawu>/` (zapis „Test” w metylacji tworzy
  `results/methylation/Test/`). Nazwa jest **opcjonalna** — puste pole daje nazwę z daty
  (`2026-12-02_0830`) i program od razu wpisuje ją w pole, żeby było widać, gdzie wynik
  wylądował; „wklejam i liczę” zostaje tak samo szybkie jak było.
- **„Poprzednie wyniki” w każdym narzędziu** — okno ze spisem zestawów (liczba analiz
  i data): „Wczytaj” wstawia zapisaną analizę z powrotem do formularza razem z wejściem
  i ustawieniami, „Dopisuj tutaj” kieruje do tego zestawu kolejne analizy, „Usuń” kasuje
  cały zestaw. To zastąpiło dawne „Wczytaj wynik” (wybieranie pliku z dysku).
- **Nazwy folderów narzędzi są zarezerwowane** (`oligo`, `cloning`, `sanger`, `snp`,
  `methylation`, `dpcr`): projekt nie może się tak nazywać, bo leżałby w tym samym
  miejscu, a spis projektów te foldery pomija.
- Poprawka przy okazji: zamykane okno dialogowe **przestaje słuchać zmian rozmiaru**,
  zanim zniknie. Bez tego customtkinter dorysowywał jeszcze przewijaną listę po jej
  usunięciu i każde zamknięcie takiego okna zostawiało ślad na konsoli.
- Poprawka tłumaczenia: przyciski liczenia („▶ Projektuj”, „▶ Analizuj”) były po polsku
  także w angielskim oknie — strzałka przed napisem gubiła tłumaczenie.

## 3.13.1 — 2026-12-01
**Narzędzia sterują liczeniem tak samo jak projektowanie starterów.**

- Przycisk liczenia przeniesiony z lewej kolumny do **karty wyniku**, w układzie znanym
  z projektowania: komunikat o stanie, duży przycisk („▶ Analizuj”, „▶ Projektuj”),
  a pod nim **Przerwij**. Lewa kolumna została tym, czym ma być — ustawieniami;
  zostały przy niej „Przykład” i „Wyczyść”.
- **Można porzucić długie liczenie** (wyszukanie genu, BLAST) i zacząć od nowa bez
  czekania: w trakcie przycisk liczenia jest nieaktywny, a „Przerwij” aktywny. Wynik
  porzuconego rachunku jest pomijany — nie podmieni wyniku nowszego ani nie zapisze się
  w projekcie. Sam rachunek dobiega końca w tle; program nie udaje, że go zabija, bo
  biblioteki liczące (Primer3, BLAST+) nie mają po temu żadnego haka.
- dPCR zachowuje trzy przyciski przy swoich kartach: to trzy niezależne rachunki na
  jednej stronie (stężenie, plan rozcieńczeń, dobór enzymu), a każdy liczy się
  natychmiast — jeden wspólny przycisk nie wiedziałby, który z nich uruchomić.

## 3.13.0 — 2026-12-01
**Wyniki narzędzi mieszkają w „Wynikach i podglądzie”** — strony narzędzi służą do
liczenia i oglądania, nie do zarządzania plikami.

- **„Wyniki i podgląd” po dPCR, przed „Danymi i bazami”** — kolejność w menu odpowiada
  przebiegowi pracy: projekt → narzędzia → wyniki → ustawienia.
- **Ze stron narzędzi znikły przyciski „Zapisz wynik”, „Wczytaj wynik” i „Przelicz
  ponownie”.** Policzony wynik **zapisuje się w projekcie sam**: skoro wszystkie analizy
  należą do projektu, osobne klikanie „zapisz” tylko mnożyło kroki.
- **Powtórzenie tego samego rachunku nadpisuje poprzedni zapis** (to samo wejście i te
  same ustawienia), więc klikanie w kółko nie zostawia dziesiątek identycznych plików.
  Policzenie czegoś innego — innej sekwencji albo w innym profilu — zakłada nową analizę.
- **Przeliczanie i wczytywanie przeniesione do podglądu**: przy każdej analizie są
  „Pobierz ⤓”, „Wczytaj do narzędzia” i „Przelicz ponownie”, a w nagłówku „Wczytaj
  analizę ⤒” otwiera plik `.gcres.json` z dysku (np. przysłany przez kogoś).
- Razem **281 testów**.

## 3.12.0 — 2026-12-01
**Koniec z trybem podglądowym** — zamiast jednego trybu dla całego programu każde
narzędzie ma własne wymagania.

- **Projekt można założyć i obejrzeć zawsze**, nawet bez żadnej biblioteki. Podgląd
  projektu, zapisane analizy i raporty nie potrzebują części obliczeniowej.
- **Brak biblioteki blokuje jedno narzędzie, a nie program.** Analizator oligo potrzebuje
  tylko Primer3, klonowanie dodatkowo biopythona, projektowanie starterów także BLAST+,
  a **dPCR liczy sam Python — działa zawsze** (osobno blokowany jest tylko dobór enzymu
  do trawienia, bo ten korzysta z biopythona).
- Strona narzędzia otwiera się zawsze: widać, co narzędzie robi, a wyłączony przycisk
  liczenia tłumaczy, czego brakuje i gdzie to doinstalować.
- Usunięte: pole `mode` z opisu systemu, baner „Tryb podglądowy”, stan „podgląd” na
  kropce statusu i przełącznik `--preview`.
- **Poprawka: menu dawało się „delikatnie ruszać” kółkiem, choć wszystko było widać.**
  Lista bywa wyższa od okienka o kilka pikseli (zaokrąglenia przy skalowaniu ekranu);
  poniżej progu ośmiu pikseli program traktuje to jako „wszystko widać” i nie przewija.
- Razem **276 testów**.

## 3.11.0 — 2026-12-01
**Koniec z WSL.** Program ma od teraz jedną drogę liczenia: ten system, w którym został
zainstalowany — Windows albo Linux. Uruchomiony wewnątrz WSL jest po prostu wersją
linuksową.

Powód: osobna droga „okno w Windows, obliczenia w WSL” niczego nie dodawała, a sugerowała,
że bez WSL program nie policzy. Sprawdziliśmy to wprost: **wszystkie analizy da się
policzyć w samym Windows.** Każdy potrzebny pakiet ma wydania dla Windows — primer3-py,
biopython, numpy, openpyxl, a ViennaRNA dla tych samych wersji Pythona co na Linuksie —
BLAST+ ma oficjalną paczkę NCBI `x64-win64`, którą program pobiera sam, a silnik nie
wywołuje niczego uniksowego.

- Usunięte: most `WslBridge` (372 linie), moduł `backend.py` wołany tylko z WSL (171 linii),
  wykrywanie dystrybucji, przygotowywanie środowiska w WSL, przełącznik **Gdzie liczyć**,
  przycisk „Uruchom pełną wersję w WSL”, naprawy `wslsetup`/`wslapt`/`wslpip`, tłumaczenie
  ścieżek Windows ↔ WSL i obsługa WSL w launcherze PowerShell. Razem **ok. 770 linii mniej**.
- Zostało to, co dotyczy *pracy wewnątrz* Linuksa w WSL: rozpoznanie systemu i otwieranie
  plików w Windows (`wslview`, `explorer.exe`) — bo to zwykła wersja linuksowa.
- Strona „Środowisko” zamiast przełącznika pokazuje zdanie o stanie maszyny: „Obliczenia:
  w tym systemie” albo ostrzeżenie z listą braków i informacją, że program pobierze je sam,
  bez uprawnień administratora.
- Tryb podglądowy nie odsyła już do WSL, tylko na stronę „Środowisko”.
- Razem **271 testów**, 0 brakujących tłumaczeń.

## 3.10.3 — 2026-12-01
- **Koniec z sugerowaniem liczenia tam, gdzie nie ma czym liczyć.** Pasek „Gdzie liczyć”
  pokazywał „W Windows” i „W WSL” na każdym Windowsie z dystrybucją WSL — także wtedy, gdy
  po stronie Windows nie było zainstalowanej części obliczeniowej. Wyglądało to tak, jakby
  wybór już działał. Teraz wiersz mówi prawdę o stanie maszyny:
  - obie drogi gotowe → wybór „Automatycznie / W Windows / W WSL” z dopiskiem, że
    automatycznie znaczy **w Windows**, a WSL nie jest potrzebny,
  - gotowa jedna → zdanie, gdzie program liczy (przy samym WSL: że część obliczeniową
    można doinstalować w Windows i wtedy pojawi się wybór),
  - żadna → ostrzeżenie z listą braków i informacją, że program pobierze je sam,
    **bez uprawnień administratora i bez WSL**.
- Wiersz przeniesiony pod nagłówek, obok przycisku „Zainstaluj wszystkie brakujące”,
  którego dotyczy.

## 3.10.2 — 2026-12-01
- **Pierwsza strona po uruchomieniu zależy od tego, czy są projekty.** Gdy jakiś jest —
  „Projekt”, bo od wyboru projektu zaczyna się praca. Przy pustej liście — „O programie”,
  bo pusta strona projektów niczego nie tłumaczy, a pierwszy kontakt z programem powinien
  zacząć się od tego, co program robi, czego nie robi i na jakich zasadach jest
  udostępniany. Niegotowe środowisko nadal ma pierwszeństwo i kieruje na „Środowisko”.

## 3.10.1 — 2026-12-01
Menu trzyma się góry — zwinięty pasek i rozwinięte menu mają ten sam układ.

- **Nagłówek obu zestawów menu ma tę samą wysokość.** W pasku napis „Primer Design”
  jest przycięty, w menu widać go w całości; przy innych czcionkach systemowych oba
  nagłówki wychodziły różnej wysokości, a wtedy lista pozycji przeskakiwała w pionie
  przy samym najechaniu kursorem. Program bierze wysokość większego z nich, więc nic
  się nie przycina.
- **Obie listy pozycji pokazują to samo miejsce** — otwarcie menu nie przewija już
  listy pod kursorem.
- **Wysokość rozwiniętego menu liczona jest przy każdym pokazaniu**, a nie raz przy
  starcie programu.

## 3.10.0 — 2026-12-01
**Projekt pamięta, na jakich danych referencyjnych powstał** — i daje wybór, gdy dane
w programie zdążyły się zmienić.

- **Każde uruchomienie zapisuje w projekcie dane, na których liczyło**: organizm razem
  z pełnym profilem, wydanie (np. `NCBI RefSeq GRCh38_latest`), źródło oraz ścieżki do
  indeksu i baz BLAST. Historia uruchomień notuje wersję danych osobno dla każdego biegu,
  więc widać, który wynik powstał na czym.
- **Otwarcie starszego projektu po pobraniu nowszych danych kończy się pytaniem,
  a nie cichą zmianą.** Program pokazuje obie wersje i pozwala policzyć projekt
  **na jego danych** albo **na obecnych** — w drugim przypadku odnotowuje zmianę
  w projekcie i w raporcie.
- **Gdy plików projektu już nie ma** (skasowane, żeby odzyskać miejsce), program mówi to
  wprost i proponuje albo obecne dane, albo przejście do „Dane i bazy”, żeby pobrać tamto
  wydanie z powrotem. Nie udaje, że liczy „tak jak wtedy”.
- Wybór „licz na danych projektu” **przestawia cały program**: organizm, folder danych,
  indeks sekwencji i bazy BLAST — specyficzność też jest liczona na tym, na czym projekt
  stał. Dane są trzymane wydaniami (`data/organisms/<Gatunek>/<wydanie>`), więc pobranie
  nowszego RefSeq nie kasuje starszego.
- **Widać to w programie i w raporcie**: karta projektu ma wiersz „Dane” (bursztynowy,
  jeśli plików brakuje), a strona tytułowa wydruku — wiersz „Dane referencyjne”.
  Do metod w publikacji jest to dokładnie ta informacja, której oczekuje recenzent.
- Razem **269 testów**.

## 3.9.1 — 2026-12-01
Poprawki z używania programu na mniejszym ekranie i po usunięciu projektu.

- **Ikony zablokowanych narzędzi są przygaszone razem z napisem.** Wcześniej napis był
  wyszarzony, a ikona świeciła pełnym kolorem — wyglądało to na usterkę, a nie na blokadę.
- **Usunięcie projektu naprawdę go zamyka.** Program trzymał jeszcze jego nazwę
  w ustawieniach i w stanie okna, więc po skasowaniu folderu projekt nadal był „otwarty”:
  narzędzia zostawały odblokowane, a nazwa wracała przy następnym uruchomieniu.
  `project_open()` sprawdza teraz również, czy folder nadal istnieje — to samo dotyczy
  projektu skasowanego poza programem.
- **Menu przewija się na niskich ekranach.** Pozycje od „Projekt” do „O programie” są
  w przewijanym obszarze (kółko myszy działa też nad zwiniętym paskiem), a przełącznik
  języka i kropka stanu mają stałe miejsce na dole i nie dają się już ścisnąć.
- **Pierwsze uruchomienie w języku systemu**: polski przy polskim ustawieniu systemu,
  w każdym innym przypadku angielski. Liczy się sam język, nie region — „en_PL”
  (angielski Windows w Polsce) otwiera program po angielsku. Późniejszy wybór
  użytkownika jest zapamiętywany i ma pierwszeństwo.
- Razem **261 testów**.

## 3.9.0 — 2026-12-01
Czwarty etap przebudowy: **raport jest drzewem projektu, a PDF drukuje się z raportu**.

- **Raport HTML jako drzewo projektu**: „Projektowanie starterów” z wariantem głównym
  i pan-izoformowym jako podpunktami, a pod nimi każde narzędzie dodatkowe ze swoimi
  analizami. Każda analiza ma własną stronę: co weszło, z jakimi ustawieniami, jaki
  wyszedł wynik, w jakich wersjach narzędzi i na jakich źródłach.
- **Przełącznik PL/EN w samym raporcie.** Obie wersje są w jednym pliku, więc raport
  wysłany mailem czyta się w obu językach bez proszenia o drugi plik. Przełącznik zmienia
  też tytuł dokumentu — a z tytułu bierze się domyślna nazwa pliku PDF.
- **PDF powstaje z raportu, przyciskiem „Drukuj”.** Wychodzi na białej kartce z czarnym
  tekstem (nie jako kopia ciemnej strony), ze stroną tytułową i zastrzeżeniem o walidacji
  laboratoryjnej, i jest w tym języku, który jest w raporcie akurat ustawiony.
  „Drukuj całość” daje cały plik — projekt albo jeden gen, zależnie od tego, który
  raport jest otwarty — a „Drukuj tę stronę” tylko oglądany widok.
- **Program nie robi już PDF-ów.** Zniknęły przyciski „Zbiorczy PDF” i „Pobierz PDF”
  (zostały „Raport projektu ⤓” i „Pobierz raport ⤓”), generator PDF (525 linii),
  zależność od `reportlab` i czcionki DejaVu dołączane wyłącznie na jego potrzeby
  (1,8 MB). Po biegu nie powstaje już `summary_report.pdf` ani `report.pdf`; stare
  pliki są kasowane przy zapisie raportu.
- **Zastrzeżenie jest teraz na pierwszej stronie każdego wydruku** — także raportu
  pojedynczego genu, gdzie wcześniej trafiało dopiero do stopki na końcu.
- **Poprawka znaleziona przy renderowaniu raportu, nie przez testy:** razem z generatorem
  PDF zniknęła funkcja `_status_state`, z której korzysta tabela genów w HTML — raport
  projektu przestawał się budować. Doszedł plik `tests/test_report.py`, który renderuje
  cały raport z realistycznych danych i sprawdza, że każdy punkt drzewa ma swój widok.
- Razem **257 testów**.

## 3.8.0 — 2026-11-27
Trzeci etap przebudowy: **podgląd projektu pokazuje wszystkie analizy, a każdą można pobrać**.

- **Pozostałe pięć narzędzi zapisuje wyniki tak samo jak analizator oligo**: klonowanie,
  genotypowanie SNP, metylacja i dPCR mają na stronie wyniku przyciski „Zapisz wynik”,
  „Wczytaj wynik” i „Przelicz ponownie”. Zapisywane jest wejście, ustawienia i wersje
  narzędzi, więc analizę da się później odtworzyć i sprawdzić, czy wychodzi to samo.
  W dPCR zapis obejmuje ten z trzech rachunków, który był ostatnio liczony.
- **Ikony narzędzi w oknie wyników** (nie w menu, jak ustaliliśmy): pasek pod kartą projektu
  pokazuje każde narzędzie z licznikiem analiz, a kliknięcie wyświetla jego analizy —
  co weszło, z jakimi ustawieniami, kiedy i w której wersji programu.
- **Pobieranie każdej analizy osobno i całego projektu zbiorczo** (ZIP z `project.json`
  i wszystkimi wynikami). Z podglądu można też wczytać analizę z powrotem do jej narzędzia.
- **Projekt z samymi analizami dodatkowymi ma pełny podgląd** — wcześniej strona wyników
  wymagała projektowania starterów i kończyła się komunikatem o braku `primers.json`.
- **Poprawka: w angielskim oknie zostawały polskie napisy** („Pobierz ⤓”, „Pobierz
  wszystko ⤓”, „tak/nie” w opisie analizy). Kontrola tłumaczeń zgłaszała tylko napisy
  z polskimi znakami diakrytycznymi, więc nie widziała żadnego z nich; teraz rozpoznaje
  też częste polskie słowa bez tych znaków.
- **Poprawka: „Przelicz ponownie” nie pokazywało wyniku porównania.** Zasłona odracza
  rysowanie o kilkadziesiąt milisekund, więc zdanie „wynik zgadza się z zapisanym” pojawiało
  się przed opisem świeżego wyniku i natychmiast nikło pod nim. Dotyczyło to także
  analizatora oligo z poprzedniej wersji. Teraz porównanie wykonuje się po narysowaniu.
- **Poprawka: nieudane liczenie zostawiało oczekiwanie na porównanie**, więc następny,
  niezwiązany wynik bywał porównywany z wczytaną analizą.
- **Poprawka: komunikaty o zapisie nie pokazywały się na stronach klonowania i metylacji** —
  program szukał pola `cloning_msg` i `methyl_msg`, a w oknie są `clon_msg` i `meth_msg`.
- Razem **242 testy**.

## 3.7.0 — 2026-11-27
Drugi etap przebudowy: **projekt widać w oknie i to on jest wejściem do programu**.

- **Nowa strona „Projekt”** (pierwsza w menu, własna ikona): po lewej nazwa nowego projektu
  i przycisk, po prawej lista projektów do otwarcia. Każdy wpis pokazuje, ile jest w nim
  genów i analiz oraz kiedy powstał i kiedy się zmieniał.
- **Narzędzia są zablokowane do czasu otwarcia projektu** — ich pozycje w menu są przygaszone,
  a kliknięcie kieruje na stronę projektu z wyjaśnieniem. Po utworzeniu albo otwarciu projektu
  program sam przechodzi na stronę, na którą się wcześniej klikało.
- **Analizy zapisują się w projekcie bez pytania o miejsce** (`<projekt>/tools/<narzędzie>/`).
  Projekt odnotowuje, że coś się w nim działo.
- **Poprawka: druga analiza nadpisywała pierwszą.** Nazwa pliku miała rozdzielczość minutową,
  więc dwa sprawdzenia pod rząd trafiały w ten sam plik. Teraz nazwa ma sekundy, a
  `unique_path()` domyka przypadek, gdy i to nie wystarczy — bo „prawie zawsze” nie jest
  dobrym zabezpieczeniem przed utratą cudzej analizy.
- **Poprawka: lista projektów przerysowywała się na oczach użytkownika** i przy okazji rzucała
  `invalid command name`, bo CustomTkinter dorysowywał element, który właśnie zniknął. Teraz
  lista jest przebudowywana tylko, gdy jej treść się zmieniła, pod zasłoną, a elementy
  najpierw znikają z układu, dopiero potem są niszczone.
- `_projects_base()` nie zakłada już, że strona Projektowania istnieje — strona Projekt
  buduje się wcześniej.
- Razem **237 testów**.

> Przy braku gotowego środowiska program nadal otwiera się na stronie „Środowisko” — braki
> trzeba uzupełnić, zanim cokolwiek policzy. Przy sprawnym środowisku wejściem jest „Projekt”.

## 3.6.0 — 2026-11-27
Pierwszy etap przebudowy: **projekt staje się właścicielem wszystkich analiz**, nie tylko
projektowania starterów. Ten etap dotyczy samego modelu danych — okno programu zmieni się
w kolejnych.

- **`projects.create()`** — projekt można założyć, zanim cokolwiek zostanie policzone.
  Nazwę podaje użytkownik; program jej nie wymyśla, żeby po roku dało się poznać, czego
  projekt dotyczył. Pusta nazwa i nazwa zajęta są zgłaszane.
- **Projekt pamięta, kiedy powstał i kiedy coś się w nim działo** — `created` się nie
  zmienia, `updated` i lista `activity` (co i kiedy) rosną przy każdej analizie.
- **`tools/<narzędzie>/`** — podfolder projektu na analizy narzędzi dodatkowych, jedna
  analiza = jeden plik, więc **wiele analiz tego samego rodzaju** w jednym projekcie
  (pięć sprawdzonych oligo to pięć analiz, nie jedna nadpisana). Nazwy folderów po
  angielsku, zgodnie z zasadą z `CLAUDE.md`.
- **Projekt z samymi analizami narzędzi jest projektem.** Dotąd lista pokazywała wyłącznie
  foldery z wynikami projektowania starterów — projekt, w którym sprawdzono tylko oligo,
  był niewidoczny.
- Lista projektów podaje też liczbę analiz i historię zmian.
- 14 nowych testów (`tests/test_projects.py`). Razem **235 testów**.

## 3.5.0 — 2026-11-27
- **Wyniki narzędzi dodatkowych da się zapisać i odtworzyć** — dotąd analizator oligo,
  klonowanie, Sanger, SNP, metylacja i dPCR nie zapisywały niczego: wynik żył na ekranie
  i znikał razem z oknem. Nowy moduł `assays/results.py`: jeden plik = jedna analiza,
  a w kopercie jest wszystko, czego trzeba do powtórzenia — co wpisano (`input`), w jakich
  warunkach liczono (`settings`), co wyszło (`result`) i czym to policzono (`toolchain`:
  wersje primer3-py, ViennaRNA, BLAST+ i reszty).
- **„Przelicz ponownie” zamiast samego przechowywania.** Trzymanie pliku to jeszcze nie
  odtworzenie wyniku. `compare()` zestawia wynik zapisany z policzonym teraz i mówi, co
  się różni; gdy się różni, pokazuje też, które wersje narzędzi się zmieniły — bo tam
  trzeba szukać przyczyny w pierwszej kolejności. Gdy wersje są te same, program mówi
  wprost, że różnica bierze się ze zmiany w samym programie.
- Analizator oligo ma trzy przyciski (zapisz / wczytaj / przelicz) i jest pierwszym
  narzędziem wpiętym w ten mechanizm. Pozostałe dojdą razem z przebudową projektów.
- 21 nowych testów (`tests/test_results.py`), w tym na to, że wczytanie wyniku innego
  narzędzia jest zgłaszane (inaczej formularz Sangera wypełniłby się polami analizatora),
  że znacznik czasu nie jest traktowany jak różnica i że uszkodzony plik nie psuje listy.
  Razem **221 testów**.

> **Uwaga:** zapis „do wskazanego pliku” jest rozwiązaniem przejściowym. Docelowo właścicielem
> analiz będzie projekt — narzędzia będą zapisywać do folderu projektu, a projekt dostanie
> wspólny podgląd wszystkich analiz. Format pliku (`.gcres.json`) się nie zmieni.

## 3.4.0 — 2026-11-27
- **Reguły projektowania sond podparte pracami recenzowanymi.** Dwie pozycje na liście źródeł
  były materiałami producentów, których linków nie udało się potwierdzić — a wynikają z nich
  konkretne liczby, które program stosuje. Dołożone pozycje, wszystkie sprawdzone w PubMed:
  - **[66]** Livak i in. 1995 (PCR Methods Appl 4(6):357–362) — sonda podwójnie znakowana,
    pierwowzór sondy hydrolizującej;
  - **[67]** Heid i in. 1996 (Genome Res 6(10):986–994) — metoda z sondą hydrolizującą; sonda
    musi związać matrycę, zanim dojdzie do niej polimeraza, i **stąd** bierze się wymóg, żeby
    Tm sondy była wyższa niż starterów;
  - **[68]** Crockett i Wittwer 2001 (Anal Biochem 290(1):89–97) — deoksyguanozyna wygasza
    fluoresceinę; **stąd** zakaz G na końcu 5′ sondy, który dotąd wyglądał na konwencję;
  - **[69]** Nazarenko i in. 2002 (Nucleic Acids Res 30(9):2089–2195) — wpływ sąsiedztwa zasad
    i struktury oligonukleotydu na sygnał barwnika;
  - **[70]** Marras i in. 2002 (Nucleic Acids Res 30(21):e122) — wygaszanie słabnie z
    odległością fluorofor–wygaszacz; **stąd** sens drugiego, wewnętrznego wygaszacza
    w dłuższych sondach, czyli podstawa dla dopuszczenia sond 20–36 nt.
- **[17] (Primer Express) i [26] (IDT) zostają, ale oznaczone jako to, czym są:** materiał
  producenta, nierecenzowany, z datą nieudanej próby potwierdzenia linku i odesłaniem do
  pozycji recenzowanych, które podpierają te same reguły. Konkretna chemia (np. ZEN) to dalej
  dane producenta — mechanizm już nie.
- Komentarze przy `PROBE_TYPES` i `_probe_args()` mówią teraz, skąd bierze się każda liczba,
  zamiast odsyłać do jednej pozycji producenta.

## 3.3.2 — 2026-11-26
- **Usunięty katalog `archive/`** (372 KB wcześniejszych prototypów: v1, v2, vFINAL).
  Nic ich nie importowało, a w publicznym repozytorium martwy kod bywa brany za aktualny.
  Przy okazji te pliki miały po zmianie nazwy programu nazwę, której nigdy nie nosiły.
  Historia rozwoju zostaje w historii gita.

## 3.3.1 — 2026-11-26
- **Repozytorium przygotowane tak, jakby już było publiczne.** Przegląd pod kątem tego, co
  nie powinno wyjść na zewnątrz: brak prywatnych adresów e-mail (jedyne w plikach to
  oczywiste przykłady `ty@uczelnia.pl` i licencja czcionek DejaVu), brak kluczy i tokenów,
  brak ścieżek z prawdziwymi nazwami użytkowników. Przykład w `scripts/start_gyracore.ps1`
  zawierał prawdziwą nazwę użytkownika — zamieniony na `/home/uzytkownik/…`, bo
  w publicznym repozytorium nazwa w komentarzu to informacja o autorze, nie przykład.
- **Zastrzeżenie „tylko do badań” na górze `README.md`** — pierwsza rzecz, którą widzi ktoś
  wchodzący na stronę repozytorium, razem z licencją, sposobem cytowania i odnośnikiem do
  zasad zgłaszania.

## 3.3.0 — 2026-11-26
- **Ekran zgody ma przełącznik języka.** Dotąd warunki pokazywały się tylko po polsku —
  nikt nie powinien akceptować warunków, których nie rozumie. Przełącznik PL/EN zmienia
  cały ekran razem z pełną treścią wyłączenia odpowiedzialności i polityki prywatności,
  a wybrany język zostaje językiem programu po zgodzie.
- **Wersje narzędzi w każdym wyniku.** `primers.json` ma teraz pole `toolchain`: wersja
  programu, Pythona, systemu, primer3-py, Biopythona, NumPy, ViennaRNA i BLAST+. Sama
  wersja programu nie wystarcza do odtworzenia liczby — Tm, struktury i specyficzność
  liczą te biblioteki i ich zmiana potrafi przesunąć wynik.
- **„Tylko do badań” na pierwszej stronie raportu PDF.** Raport wychodzi poza program:
  trafia do współpracowników, recenzentów, do szuflady na rok. Zastrzeżenie w stopce
  drobnym drukiem łatwo przeoczyć, więc pierwsza strona mówi wprost: tylko do badań, nie
  do diagnostyki, wyniki wymagają walidacji.
- **`requirements-lock.txt`** — dokładne wersje, na których program był sprawdzony
  (200 testów i benchmark). `requirements.txt` zostaje luźny, bo tak wygodniej instalować;
  z pliku lock instaluje się wtedy, gdy liczby mają się zgadzać co do cyfry.
- **`pyproject.toml`** — program daje się zainstalować przez `pip install .` i dostaje
  polecenie `gyracore-primer-design`.
- **`.github/`** — szablony zgłoszeń (błąd, uwaga do metodyki), `SECURITY.md` (zgłaszanie
  prywatne, zakres, brak gwarantowanego czasu odpowiedzi) i `CONTRIBUTING.md` (jak
  uruchomić testy, zasada dwóch języków, i wymóg, żeby zmiana reguły metodycznej powoływała
  się na źródło albo na dane — sama „większa liczba par” nie jest poprawą).
- **`CITATION.cff`** ma adres repozytorium.
- **24 nowe testy** (`tests/test_release.py`): zapis użytych narzędzi, przypięte wersje,
  zgodność numeru wersji między `version.py`, `CITATION.cff` i `CHANGELOG.md`, obecność
  znacznika RUO na początku raportu, komplet dokumentów wydania. Razem **200 testów**.

## 3.2.0 — 2026-11-26
- **Zestaw testów domknięty: 176 testów w 11 plikach** (`python3 -m pytest tests -q`,
  około 3 minuty). Testy nie wymagają BLAST+, sieci, danych referencyjnych ani ekranu.
  Dołożone w tym wydaniu:
  - `test_sanger.py` — pokrycie odczytami bez luk, zachodzenie sąsiednich odczytów,
    unikalność startera w całym konstrukcie [51], zabezpieczenie `MAX_PRIMERS`;
  - `test_oligo.py` — czyszczenie wklejonego tekstu (5′-, spacje, numery, RNA→DNA),
    kontrola wejścia także poza oknem programu, dwie skale Tm obok siebie, para
    i heterodimer;
  - `test_engine.py` — reguła końca 3′ i progi struktur z benchmarku (≤ 3 pary
    Watsona–Cricka, bez par chwiejnych), krok awaryjny GC 30–70 % z uwagą w wyniku,
    model topnienia (GC topi się wyżej, sól podnosi Tm, dwie domeny = dwa piki);
  - `test_i18n.py` — każdy polski tekst pokazywany użytkownikowi ma wersję angielską:
    źródła, opisy metodyki, komunikaty błędów, uwagi dPCR / metylacji / SNP, opisy
    środowiska. Pierwszy test sprawdza samo wykrywanie braków, żeby reszta nie
    przechodziła przez przypadek;
  - `test_references.py` — każde odwołanie `[n]` w kodzie i w dokumentach benchmarku ma
    pozycję na liście źródeł, numery się nie powtarzają i są uporządkowane, a krótsza
    lista silnika znaczy to samo co pełna;
  - `test_provenance.py` — sumy SHA-256, metryczka dla danych pobranych online (wprost
    zaznaczone, że wydanie adnotacji nie jest znane), zdanie do sekcji „Metody”,
    zapis i odczyt metryczki projektu bez dublowania źródeł.
- Przy pisaniu testów wyszły dwie rzeczy warte zanotowania: ΔTm pary w analizatorze liczy
  się z Tm w warunkach domyślnych Primer3 (bo z nich pochodzi próg, z którym jest
  porównywana), a `enzyme_sites()` zwraca pozycje cięcia w numeracji 1-based wg
  Bio.Restriction, nie początki dopasowania. Jedno i drugie jest teraz opisane w teście.

## 3.1.2 — 2026-11-26
- **Zgoda na warunki przy pierwszym uruchomieniu.** Przed pokazaniem okna programu pojawia
  się ekran z pięcioma punktami (wyniki są propozycją, walidacja obowiązkowa, tylko do badań,
  brak odpowiedzialności, dane zostają lokalnie) i pełną treścią wyłączenia odpowiedzialności
  oraz polityki prywatności. **Bez zgody program się zamyka** (kod wyjścia 1) — nie da się go
  używać obok warunków. Zgoda zapisuje się w ustawieniach razem z odciskiem SHA-256 obu
  dokumentów, więc po ich zmianie program pyta ponownie: zgoda na dawną treść nie jest zgodą
  na nową.
- **Poprawka: w Windows program wybierał WSL, nawet gdy środowisko w WSL nie było
  przygotowane.** Wystarczyła sama obecność dystrybucji WSL, żeby `auto` wybrało liczenie
  w WSL — a potem każda operacja kończyła się błędem „Środowisko WSL nie jest przygotowane”,
  zamiast zaproponować doinstalowanie części obliczeniowej w samym Windows (co program potrafi
  od 2.7.0, bez uprawnień administratora). Teraz WSL jest wybierany tylko wtedy, gdy jego
  środowisko naprawdę działa; przy ustawieniu „licz w WSL” program mówi wprost, że środowisko
  nie jest jeszcze gotowe.
- **Poprawka: nieudane sprawdzenie stanu danych nie zapalało pozycji w menu.** Czerwona ramka
  i „nie można sprawdzić” były widoczne tylko na stronie „Dane i bazy”; ikona w menu i kropka
  statusu zostawały spokojne, bo gałąź z błędem wychodziła z funkcji przed ustawieniem
  znacznika problemu.
- Wyłączenie odpowiedzialności nie odwołuje się już do numeru wersji (program nie był jeszcze
  wydany, więc „od wersji 2.8.3” nie miało sensu).
- Usunięte dwa przykładowe raporty PDF — pochodziły ze starego przebiegu i miały w środku
  dawną nazwę programu. Zostaje przykładowy raport HTML; PDF-y wrócą po pierwszym prawdziwym
  przebiegu.

## 3.1.1 — 2026-11-26
- **Jeden autor: GyraCore** — w `CITATION.cff`, w nagłówkach praw autorskich, jako
  właściciel znaków i jako autor commitów. Nagłówki praw autorskich skrócone do
  `Copyright (C) 2026 GyraCore (see LICENSE)` — powtarzanie nazwy programu obok nazwy
  autora się jąkało.
- **Poprawiony `.gitignore`: brakował cały podpakiet `gyracore_primer/data/`.** Wzorzec
  `data/` bez ukośnika z przodu pasuje na każdym poziomie drzewa, więc wycinał nie tylko
  folder danych programu, ale i siedem modułów pakietu (`datasets`, `ensembl`, `organisms`,
  `projects`, `provenance`, `custom`, `migrate`). Po sklonowaniu program by się nie
  uruchomił. Wzorce katalogów tworzonych przez program są teraz zakotwiczone w katalogu
  głównym (`/data/`, `/results/`, `/dane/`, `/wyniki/`).
- **Poprawiony błąd w oknie programu:** `_place_pages()` przechodziło po słowniku stron,
  a strony dobudowują się w tle, więc słownik mógł urosnąć w trakcie i podnieść
  `RuntimeError`. Teraz iteracja po kopii.

## 3.1.0 — 2026-11-26
- **Nazwa programu: GyraCore Primer Design** (wcześniej „Starter Design”). Nazwa programu
  jest nazwą własną i nie tłumaczy się — ta sama widnieje w polskiej i angielskiej wersji
  okna, w `CITATION.cff` i w cytowaniach. Musi więc działać w obu językach, a „starter”
  po angielsku nie znaczy startera do PCR (to rozrusznik albo przystawka); terminem
  w tej dziedzinie jest wyłącznie *primer*. Po polsku „primer” jest biologom znany
  z literatury, więc zmiana nic nie psuje.
  **Interfejs zostaje bez zmian**: polska wersja dalej mówi „startery”, „Projektowanie
  starterów”, „starter F i R” — zmieniła się nazwa programu, nie polski termin.
- Pakiet `gyracore_starter/` → `gyracore_primer/`; launchery `gyracore_primer.sh`
  i `GyraCore Primer Design.bat`; pliki ikon `assets/primer_design_icon*`.
- Katalog ustawień użytkownika: `~/.config/gyracore_primer`, pamięć podręczna
  `~/.cache/gyracore-primer`.

## 3.0.1 — 2026-11-26
- **Testy automatyczne — pierwsze pięć zestawów (94 testy).** Dotąd nie było ani jednego
  testu na 27 tysięcy linii kodu. Testy nie wymagają BLAST+, sieci, danych referencyjnych
  ani ekranu — każdy pracuje na sekwencji zbudowanej w samym teście
  (`python3 -m pytest tests -q`, około 2,5 minuty):
  - `test_paste.py` — formaty wklejania (własne sekwencje, regiony DNA, zaznaczenie SNP),
    w tym kontrola, czy zły marker `[X/Y]` nie przechodzi po cichu;
  - `test_dpcr.py` — statystyka Poissona, przedział Wilsona i λ optymalne przeliczone
    w teście drugi raz, niezależnie od kodu programu; nasycenie, rozcieńczenie, trawienie;
  - `test_methyl.py` — konwersja bisulfitowa, wyspy CpG wg kryteriów Gardiner-Garden [61],
    współlokalizacja par MSP M i U, brak CpG w starterach BSP;
  - `test_snp.py` — rozróżnianie alleli stabilnością końca 3′ (test upadnie, gdyby ktoś
    wrócił do `calc_heterodimer`, który niedopasowań nie widział), klasy SNP wg Liew [55];
  - `test_cloning.py` — budowa startera (zasady ochronne, miejsce enzymu, część wiążąca),
    ramka odczytu, temperatura liczona z części wiążącej [47], wykrywanie enzymu tnącego
    wewnątrz wstawki, miejsca enzymów z REBASE [50].
- `tests/README.md` opisuje, co pokrywa każdy plik.

## 3.0.0 — 2026-11-26
- **Nazwa i pakiet: GyraCore Primer Design, pakiet `gyracore_primer/`.** Nazwa pochodzi od
  łac. *gyrus* — zwój, obrót. Zmiana nazwy pakietu łamie zgodność importów, stąd podniesiona
  pierwsza liczba wersji. Launchery: `gyracore_primer.sh`, `start_gyracore.ps1`,
  `GyraCore Primer Design.bat`.
- **Nowy system ikon rodziny GyraCore.** Stałe w całej rodzinie są: ta sama pozioma helisa,
  ten sam kafelek z pionowym gradientem i te same dwa akcenty (bursztyn `#FFD166` u góry,
  błękit `#7FE7FF` u dołu). Zmienia się tylko odcień tła i znak programu w pasach nad i pod
  helisą — dla Primer Design są to dwie strzałki (starter F i R). W rozmiarach 32 px
  i mniejszych znak programu znika i zostaje sama helisa, żeby ikona nie zlewała się
  w plamę w pasku zadań.

## 2.8.3 — 2026-11-26
- **Przegląd źródeł: sprawdzone, czy wszystkie cytowane prace i strony istnieją.**
  53 z 54 pozycji z czasopism potwierdzone w PubMed (zgodność tytułu, czasopisma, roku,
  tomu i strony); [31] (Phys Rev E) potwierdzone przez arXiv i DOI — Phys Rev E nie jest
  indeksowane w PubMed. Poprawki:
  - [11] — podany był skrót opisowy zamiast tytułu; prawdziwy tytuł brzmi „Monovalent and
    divalent salt correction algorithms for Tm prediction — recommendations for Primer3”;
  - [31] — tytuł bez „the”: „Reparametrizing loop entropy weights: Effect on DNA melting
    curves”, dopisane doi:10.1103/PhysRevE.68.061911;
  - [2b] — dopisany prawdziwy tytuł wpisu i działający adres
    (`ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/`); wpis mówi
    „the provided setting of 8 base pairs”, więc „domyślnie 8” zamieniono na „podana
    wartość 8”;
  - [48] — wskazany konkretny plik z wytycznymi (`MIT7_15S15_Primer_design.pdf`); wszystkie
    liczby z tej pozycji (18–22 nt, Tm 55–65 °C, GC 40–60 %, 4–8 zasad przed miejscem
    restrykcyjnym, nakładka Tm ≥ 60 °C) sprawdzone w tym pliku;
  - wartości domyślne Primer3 z [6] sprawdzone w podręczniku libprimer3 (47 °C,
    PRIMER_MAX_POLY_X = 5, GC 20–80 %, złącze 5′ ≥ 7 nt / 3′ ≥ 4 nt) — zgadzają się;
  - pozycje [47], [50] i [51] (Addgene, REBASE) sprawdzone co do treści.
  Dwie pozycje producentów ([17] Primer Express, [26] IDT) pozostają niemożliwe do
  sprawdzenia linkiem — są oznaczone jako dane producenta.
- **Numeracja cytowania w benchmarku.** `docs/BENCHMARK*.md` cytowały PrimerBank jako [16],
  a w programie PrimerBank to [28] ([16] to Taylor i in. 2019). Poprawione na [28].
- **Źródła [47]–[51] po angielsku.** Objaśnienia w nawiasach (Addgene, MIT, REBASE, Primer3)
  były tylko po polsku i zostawały po polsku w trybie EN.
- **Cztery brakujące tłumaczenia:** uwagi dPCR o granicy wykrycia, „sekwencja użytkownika”
  i „lokalna baza RefSeq (CDS z adnotacji)”.
- **Błąd: zły marker SNP przechodził po cichu.** „[X/Y]” nie pasowało do wzorca alleli,
  więc nawias był usuwany jak zwykły znak, a litera „Y” (kod IUPAC C/T) brana za SNP w innym
  miejscu — program projektował test dla C/T zamiast zgłosić błąd. Teraz nawias, którego nie
  da się odczytać, kończy się czytelnym komunikatem.
- **Błąd: pusta sekwencja w analizatorze oligo.** `analyze()` wołane z wiersza poleceń albo
  przez backend obliczeniowy (okno programu sprawdzało wejście wcześniej) kończyło się
  surowym wyjątkiem primer3 `b'Empty first sequence'`; teraz sprawdza wejście samo.
- **Wyłączenie odpowiedzialności napisane od nowa** (`docs/DISCLAIMER.pl.md`, EN:
  `docs/DISCLAIMER.md`). Dotąd mówiło, że program **nie** sprawdza SNP w miejscach wiązania
  starterów — a sprawdza (Ensembl/dbSNP, próg MAF), więc opis był nieprawdziwy. Nowa wersja:
  obejmuje wszystkie rodzaje testów (qPCR, sondy, klonowanie, Sanger, SNP, metylacja, dPCR,
  analizator), wymienia walidację wymaganą dla każdego z nich, podaje rzeczywisty zakres
  kontroli SNP, odsyła do sekcji 15–17 licencji GPL v3, wylicza wyłączone rodzaje szkód,
  stwierdza brak obowiązku wsparcia, powołuje się na MDR/IVDR przy „nie do diagnostyki”
  i mówi, że program nie był walidowany przez niezależną jednostkę.
- `chk_summary.json` (wynik benchmarku) nie leży już w katalogu głównym repozytorium —
  `bench/analyze_chk.py` zapisuje go obok pliku wejściowego.

## 2.8.2 — 2026-11-26
- **Benchmark powtórzony na metodyce 2.0.0** — nowa część 3 w `docs/BENCHMARK.pl.md`
  i `docs/BENCHMARK.md`, dane w `bench/runs/v2/`. Ta sama próba (mysz, 50 genów,
  294 pary PrimerBank), ten sam zestaw danych referencyjnych:
  - sprawdzanie par: oznaczenie „rekomendowana” dostaje 29 % par, które zadziałały, i 17 %
    tych, które nie zadziałały (przed zmianą: 0 % i 0 % — oznaczenie nie niosło informacji);
    przy 30 porażkach różnica nie jest istotna (*p* = 0,19);
  - projektowanie, wariant główny: geny z rekomendowaną parą 14 % → 36 %, z jakąkolwiek
    parą 62 % → 88 %;
  - projektowanie, pan-izoformowa: 46 % → 68 % i 82 % → 100 %;
  - porównanie parowane (test McNemara): 13/11/9/11 genów zyskanych, **0 straconych**,
    *p* od 0,00024 do 0,0039;
  - rekomendacji przybyło bez poluzowania warunków twardych — w każdym z 52 genów
    z rekomendacją najlepsza para ma komplet wariantów docelowych i czysty wynik BLAST;
  - koszt: mediana czasu na gen 36–38 s → 114–115 s (kroki awaryjne z szerszym zakresem GC
    posyłają do BLAST więcej kandydatów).
- Akapit o benchmarku w `README.md` i opis katalogu `runs/` w `bench/README.md` opisują teraz
  oba przebiegi.

## 2.8.1 — 2026-11-26
- **Status w menu wrócił do okrągłej kropki.** Po dodaniu czterech nowych pozycji menu
  (klonowanie, SNP, metylacja, dPCR) Tk zabierał miejsce ostatnio spakowanym elementom,
  więc pole statusu spłaszczało się, a znak „●” rozciągał w kreskę. Teraz:
  - język i status pakowane są od dołu (`side="bottom"`) ze stałą wysokością, więc nie
    da się ich ścisnąć, nawet gdy pozycji menu przybędzie;
  - kropka jest rysowana na płótnie (`tk.Canvas`), a nie składana ze znaku — zawsze
    okrągła i tej samej wielkości, niezależnie od czcionki systemu.
- **Czytelniejsza czcionka interfejsu.** Program wybiera pierwszą dostępną rodzinę z listy
  (Segoe UI Variable Text → Segoe UI → Inter → Noto Sans → Source Sans 3 → DejaVu Sans →
  Liberation Sans) zamiast domyślnej czcionki Tk; dla tekstu o stałej szerokości znaku
  Cascadia Mono → Consolas → JetBrains Mono → DejaVu Sans Mono → Liberation Mono.
  Napis statusu jest o stopień większy i bez pogrubienia, a w stanie „brakuje elementów”
  ma jaśniejszy kolor (`#FFD2DE`) — większy kontrast na czerwonym tle.

## 2.8.0 — 2026-11-26
- **Porządek w projekcie: kod w pakiecie `gyracore_primer/`.** Dotąd 33 moduły leżały
  w katalogu głównym. Teraz:
  - `gyracore_primer/` z podfolderami `gui`, `engine`, `assays`, `data`, `system`
    i wspólnymi modułami (`version`, `paths`, `i18n`, `report`, `methods`);
  - `scripts/` — launchery (`gyracore_primer.sh`, `start_gyracore.ps1`, pliki `.bat`);
  - `docs/` — prywatność, zastrzeżenia, znaki towarowe, licencje bibliotek, benchmark;
  - `main.py` zostaje w katalogu głównym, więc `py main.py` i dwuklik działają jak dotąd.
  - Nazwa pakietu jest pełna (nie `gyracore`), żeby programy z rodziny GyraCore nie
    zajmowały sobie nawzajem przestrzeni nazw.
  - Przedrostek `hf_` zniknął z nazw plików (`hf_data.py` → `data/datasets.py`); w kilku
    miejscach, gdzie krótka nazwa kolidowała ze zmienną lokalną, został jako alias importu.
  - Nowy `gyracore_primer/paths.py` — jedno miejsce ze ścieżkami (folder programu,
    `assets/`, `docs/`, ustawienia użytkownika).
  - Część obliczeniowa w WSL uruchamiana jako moduł (`python -m
    gyracore_primer.system.backend`), skrypt wsadowy silnika jako
    `python3 -m gyracore_primer.engine.design`.
  - Pliki przeniesione przez `git mv`, więc historia zmian każdego z nich jest zachowana.
- Ustawienia, dane i wyniki użytkownika zostają bez zmian (`~/.config/gyracore_primer`,
  `data/`, `results/`).

## 2.7.0 — 2026-11-25
- **Praca bez WSL: Windows natywnie, Linux jak dotąd.** Program sprawdza, gdzie mogą działać
  obliczenia, i wybiera: w tym systemie (Windows, Linux, macOS) albo w WSL.
  - **BLAST+ bez administratora** — nowy moduł `hf_blast.py`: szuka programów BLAST+
    (ustawienie użytkownika → PATH → folder programu → typowe miejsca instalacji), a gdy ich
    nie ma, pobiera oficjalną paczkę z serwera NCBI, sprawdza sumę md5 i rozpakowuje do
    folderu użytkownika. Znaleziony folder trafia na początek PATH, więc reszta programu
    działa bez zmian. Dotyczy też Linuksa bez praw administratora.
  - Strona „Środowisko”: jeden wiersz **BLAST+** z przyciskami **Pobierz BLAST+**
    i **Wskaż folder…**; kontrole części obliczeniowej są widoczne także w trybie
    podglądowym — to z nich wychodzi się do pełnego trybu.
  - Windows z WSL: przełącznik **Gdzie liczyć** (automatycznie / w Windows / w WSL).
  - Po instalacji program sam sprawdza stan ponownie i przechodzi do pełnego trybu.
  - Launcher Windows nie wymusza już trybu podglądowego przy braku WSL.
- Komunikaty „Windows bez WSL = tylko podgląd” zastąpione informacją, czego brakuje
  i jak to doinstalować.

## 2.6.0 — 2026-11-25
- **Cyfrowy PCR (dPCR)** — nowa strona „dPCR” i nowa detekcja produktu.
  - **Stężenie z rozkładu Poissona**: z liczby partycji dodatnich program liczy λ = −ln(1 − p),
    stężenie (kopie/µL w reakcji i w próbce po uwzględnieniu rozcieńczenia), 95 % przedział
    ufności (przedział Wilsona dla p przekształcony tym samym wzorem) oraz CV oszacowania.
    Zero partycji dodatnich daje tylko górną granicę, wszystkie dodatnie — komunikat
    o nasyceniu.
  - **Plan rozcieńczenia**: tabela λ, oczekiwanych partycji dodatnich i CV dla kolejnych
    rozcieńczeń, z podpowiedzią, które trafia najbliżej λ ≈ 1,59 (najmniejsze CV).
  - **Trawienie DNA genomowego**: po wklejeniu amplikonu program pokazuje, które enzymy nie
    tną w środku (REBASE przez Biopython) — takim enzymem trawi się gDNA przed dPCR.
  - **Detekcja „dPCR”** w karcie „5. Parametry”: amplikon do 200 bp, bez krzywej topnienia,
    uwaga w wyniku i wiersz w metodach.
  - Objętość partycji i liczbę partycji podaje użytkownik — program nie zna parametrów
    aparatów.
- Źródła [62]–[65] (dMIQE2020, dMIQE 2013, statystyka Poissona w dPCR, multipleks).

## 2.5.0 — 2026-11-25
- **Prostsze wklejanie własnych sekwencji i regionów DNA** — program przyjmuje to, co da się
  skopiować z przeglądarki genomu albo z arkusza, zamiast wymagać konkretnego zapisu.
  - **Własne sekwencje**: wystarczy wkleić samą sekwencję, bez nagłówka; kolejne sekwencje
    oddziela pusta linia. **Egzony wielkimi literami, introny małymi** (tak eksportuje Ensembl
    i UCSC) — program wycina introny i zapamiętuje granice egzonów. Znak „|” nadal działa.
    Cyfry i spacje (numeracja z GenBank) są pomijane.
  - **Region DNA**: współrzędne w zapisie `chr1:1,000,000-1,000,400 NAZWA`, `1:1000000..1000400`
    albo w kolumnach `chr1 1000000 1000400 NAZWA` (spacje, tabulatory, średniki); można też
    wkleić samą sekwencję DNA bez nagłówka.
  - Pod polem widać, co program zrozumiał: „1 gen · 2 sekwencje · 7 złączy (z wielkości liter)”
    albo „3 regiony DNA · 2 ze współrzędnych, 1 z sekwencji”. Brak złączy jest oznaczony na
    pomarańczowo („brak ochrony przed gDNA”).
  - Krótsze opisy pól i nowe przykłady (przycisk „Przykład”) pokazujące wklejanie, nie składnię.
  - Nazwa trybu: „Własne sekwencje (FASTA)” → „Własne sekwencje”.

## 2.4.0 — 2026-11-25
- **Metylacja** — nowa strona „Metylacja”. Wklejasz odcinek genomowy (przed konwersją),
  program sam liczy konwersję wodorosiarczynem i szuka wysp CpG.
  - **BSP**: startery bez CpG, z zamienionymi cytozynami jako kontrolą pełnej konwersji —
    amplifikują matrycę zmetylowaną i niezmetylowaną tak samo.
  - **MSP**: osobna para dla matrycy zmetylowanej i niezmetylowanej; obie pary są szukane
    w tym samym miejscu, żeby obejmowały te same CpG.
  - **MS-HRM**: krótki amplikon, przewidywane krzywe topnienia obu produktów i różnica Tm.
  - Wybór nici (po konwersji nici nie są komplementarne), zakresy długości amplikonów
    i podgląd konwersji od pierwszego CpG.
- Źródła [57]–[61] (MSP, mapowanie wodorosiarczynem, MethPrimer, MS-HRM, wyspy CpG).

## 2.3.0 — 2026-11-25
- **Genotypowanie SNP** — nowa strona „Genotypowanie SNP”. Wariant podaje się numerem rs
  (allele i położenie z Ensembl, sekwencja z pobranego genomu albo z Ensembl) albo wkleja
  sekwencję z zaznaczonym SNP (`ACGT[A/G]TTCA`, działa też kod IUPAC).
  - **ARMS** (dwie reakcje): dla każdego allelu starter z końcem 3′ na SNP i celowym drugim
    niedopasowaniem blisko końca, plus starter wspólny; długość produktu do ustawienia.
  - **tetra-ARMS** (jedna reakcja): dwa startery zewnętrzne (prążek kontrolny) i dwa
    wewnętrzne allelospecyficzne; trzy prążki na żelu, z ostrzeżeniem, gdy produkty allelowe
    różnią się o mniej niż 30 bp.
  - **HRM**: krótki amplikon z SNP, przewidywane krzywe topnienia obu homozygot (model
    Polanda–Scheragi), różnica Tm i klasa SNP.
  - Wariant niedopasowania (pozycja 2 i 3 od końca 3′, trzy zasady) program wybiera, mierząc
    **trwałość końca 3′ startera na matrycy każdego allelu**. `calc_heterodimer` się do tego
    nie nadaje: dla pary „pełne dopasowanie / niedopasowanie terminalne” dawał 62,9 i 62,1 °C,
    a trwałość końca 3′ — 62,9 i 53,2 °C.
  - Kroki awaryjne dla odcinków bogatych w GC (starter od 15 nt, GC 20–80 %) są wypisane
    w uwagach; gdy oznaczenia nie da się zaprojektować, program pisze dlaczego (np. spinka
    na jednej nici uniemożliwia tetra-ARMS).
- Źródła [52]–[56] (ARMS, tetra-ARMS, niedopasowania starter–matryca, HRM małych amplikonów,
  genotypowanie z krzywej topnienia).

## 2.2.0 — 2026-11-25
- **Sekwencjonowanie Sangera** — na stronie „Klonowanie” nowa karta „4. Sekwencjonowanie”:
  plan odczytu całego produktu (ile reakcji, jakimi starterami, co pokrywają).
  - startery dobierane tak, by każda zasada trafiła w użyteczną część odczytu, opcjonalnie
    z obu nici; długość użytecznego odczytu (300–900 zasad, domyślnie 700) można ustawić
    pod swoje laboratorium;
  - starter leży 50–300 nt przed odczytywanym miejscem (pierwsze ok. 50 zasad odczytu jest
    nieczytelne) i musi pasować tylko w jednym miejscu podanej sekwencji;
  - brzegi wstawki zostają dla starterów z wektora (M13, T7, SP6, CMV) — program ich nie
    zna, więc przyjmuje ostrożnie, że odczyt z wektora sięga (odczyt − 300) zasad w głąb;
  - wynik podaje pokrycie, pokrycie obu nici i odcinki bez odczytu.
- Źródło [51] (Addgene: How to Perform Sequence Analysis).

## 2.1.0 — 2026-11-25
- **Klonowanie: startery do ORF** — nowa strona „Klonowanie”. Startery amplifikują otwartą
  ramkę odczytu od ATG do kodonu stop i mają na końcu 5′ ogon:
  - miejsce restrykcyjne (nazwa jak w REBASE, np. EcoRI) z zasadami ochronnymi (domyślnie 6,
    dobierane tak, by nie tworzyły spinki ani dimeru) albo własna nakładka na wektor
    (Gibson / In-Fusion);
  - część wiążąca 18–30 nt o Tm ≥ 60 °C w warunkach reakcji — temperaturę przyłączania
    wybiera się po niej, nie po całym starterze;
  - kontrola, czy enzym nie tnie wewnątrz insertu (miejsca z REBASE przez Biopython);
  - kodon stop zostaje (białko bez znacznika C-końcowego) albo jest pomijany (fuzja C-końcowa);
  - opcja „zachowaj ramkę odczytu” dla fuzji N-końcowej (ogon dopełniany do wielokrotności 3,
    z przypomnieniem o sprawdzeniu ramki w mapie wektora);
  - uwagi: spinka i dimery całego startera, różnica Tm części wiążących, miejsce enzymu
    zawierające ATG (NdeI, NcoI), ten sam enzym po obu stronach.
- **Położenie ORF (CDS) w indeksie danych.** Program czyta je z adnotacji (rekord GenBank
  albo plik GTF/GFF3) i nie zgaduje ramki odczytu z sekwencji. U myszy (RefSeq GRCm39) CDS
  ma 97 320 z 97 326 transkryptów kodujących.
- Indeksy zbudowane wcześniej są oznaczone w „Dane i bazy” jako „bez położenia ORF (CDS)”;
  „Pobierz / uzupełnij w wybranym folderze” przebudowuje indeks z pobranych plików
  (ok. 2–3 min, bez ponownego pobierania).
- Źródła [47]–[50] (Addgene, MIT OpenCourseWare 7.15, Primer3, REBASE).

## 2.0.0 — 2026-11-25

**Zmiana metodyki na podstawie benchmarku** (`BENCHMARK.pl.md`). Wyniki sprzed tej wersji
mogą się różnić — numer wersji jest w raporcie i w `primers.json` każdego wyniku.

- **Reguła końca 3′ w profilu „restrykcyjny”: ≤ 3 ciągłe pary Watsona–Cricka** (było: ≤ 2
  z parami G·T). Stara reguła oznaczała 89 % par z PrimerBank, które zadziałały
  w doświadczeniu, i wykluczała pary dla większości genów. Profil „standard”: ≤ 2 z krokiem
  luzowania do 3 (bez zmian w działaniu).
- **Sprawdzanie własnych starterów: uwagi rozdzielone na blokujące i ostrzeżenia.**
  Rekomendację wykluczają tylko: brak produktu, niedopasowania, produkt poza celem, brak
  produktu na wariantach docelowych i brak ochrony przed gDNA. Struktury, reguły Primer3,
  reguła końca 3′ i zakres amplikonu są teraz ostrzeżeniami (osobna sekcja w karcie pary,
  w raporcie HTML/PDF i w oknie) — w benchmarku nie odróżniały par udanych od nieudanych.
- **Krok awaryjny GC 30–70 %** przy projektowaniu: używany dopiero, gdy wcześniejsze kroki
  nie dały żadnego kandydata (transkrypty bogate lub ubogie w GC, np. Snai1 u myszy:
  0 → 9 rekomendowanych par). Zakres mieści się w domyślnym zakresie Primer3 (20–80 %);
  użycie kroku jest zapisane w uwagach genu i w metodach.
- **Ostrzeżenie o krótkim amplikonie** (< 100 bp) przy sprawdzaniu par — w benchmarku takie
  produkty częściej nie były oczekiwanym genem (nie dotyczy materiału FFPE, gdzie krótki
  amplikon jest zalecany).
- **Szybciej:** ten sam starter występujący w kilku parach jest szukany w BLAST raz
  (dla genu z 15 parami: 134 → 62 s).
- Poprawka tłumaczenia: uwaga „amplikon … bp poza zakresem …” zostawała po polsku
  w raporcie angielskim (ogólniejszy wzorzec ją przesłaniał).

## 1.37.1 — 2026-11-24
- **Benchmark na parach PrimerBank** — `BENCHMARK.pl.md` (EN: `BENCHMARK.md`), skrypty
  i surowe wyniki w `bench/`. Mysz (RefSeq GRCm39), profil restrykcyjny:
  - 294 pary z PrimerBank sprawdzone doświadczalnie (225 udanych, 30 nieudanych wg
    sekwencjonowania produktu) w trybie sprawdzania: pary spełniające warunki
    specyficzności i produktu działały w 93 %, pozostałe w 81 % (p = 0,005); ostrzeżenia
    o strukturach i uwagi z reguł Primer3 nie różnią grup; reguła końca 3′ (≤ 2 nt, z G·T)
    oznacza 89 % par udanych;
  - projektowanie dla 50 losowych genów: rekomendowana para dla 14 % genów (wariant główny)
    i 46 % (pan-izoformowa); przebieg kontrolny z regułą końca 3′ jak w Primer3 podwaja
    liczbę genów z rekomendacją (27 genów);
  - opisane ograniczenia i propozycje zmian metodyki (niewprowadzone).
- Program bez zmian.

## 1.37.0 — 2026-11-24
- **Detekcja produktu: qPCR / PCR klasyczny (żel)** — nowy przełącznik w karcie
  „5. Parametry”. PCR klasyczny / RT-PCR z detekcją na żelu:
  - dłuższe amplikony (domyślnie 200–800 bp, dozwolone do 3000 bp; w qPCR do 1000 bp);
  - bez krzywej topnienia, struktury amplikonu i dostępności matrycy (przy długich
    produktach obliczenia trwały minutami, a produkt i tak ocenia się na żelu);
  - bez sondy hydrolizującej; uwaga w wyniku i wiersz „Detekcja produktu” w metodach.
  Specyficzność, złącza ekson–ekson, struktury starterów i reguły Primer3 — bez zmian.
- Ustawienie zapisywane w projekcie (projekty sprzed tej wersji nie zgłaszają różnicy).
- Tłumaczenie EN opisu indeksu „z GFF”; przyciski wyboru nie zmieniają już „qPCR” na „QPCR”.

## 1.36.1 — 2026-11-24
- **Poprawka danych: struktura egzonów transkryptów z ogonem poly(A).** Gdy transkrypt RefSeq
  jest dłuższy od sumy egzonów w GFF tylko o ogon poly(A) na końcu 3′ (nie ma go w genomie),
  granice egzonów były odrzucane — taki transkrypt nie miał struktury egzonów, więc dla genu
  nie dało się zaprojektować startera na złączu ani sprawdzić ochrony przed gDNA. U myszy
  (GRCm39, RS_2024_02) dotyczyło to 9264 z 59 042 transkryptów NM_/NR_ (16 %), np. Actb;
  po poprawce bez struktury zostaje 1. Wykryte podczas benchmarku na parach PrimerBank.
- Indeksy zbudowane wcześniej są oznaczone w „Dane i bazy” jako „struktura egzonów do
  odświeżenia”; „Pobierz / uzupełnij w wybranym folderze” przebudowuje ją z pobranego GFF
  (ok. 1–2 min, bez ponownego pobierania).

## 1.36.0 — 2026-11-24
- **Cel DNA (region genomu)** — nowy tryb pola „2. Geny”: „Region DNA”, dla ChIP-qPCR,
  promotorów i oznaczeń na DNA genomowym.
  - Region jako współrzędne w pobranym genomie (`chr1:1000000-1000400 NAZWA`, numeracja
    od 1, max 20 000 nt; nazwy chr1 / 1 / akcesja NC_ rozpoznawane z bazy genomu) — fragment
    wycinany z bazy BLAST genomu — albo wklejony rekord FASTA z sekwencją DNA;
    opcjonalnie `region=100-300`.
  - Specyficzność liczona na całym genomie tą samą regułą wiązania: produkt we własnym
    regionie jest oczekiwany, produkt w innym miejscu (np. duplikacja segmentowa) wyklucza
    rekomendację. Kontrola transkryptów i ochrona przed gDNA nie dotyczą celu DNA; bez
    bazy genomu specyficzność nie jest sprawdzana (wyraźna uwaga, brak rekomendacji).
  - Działa też sprawdzanie własnych starterów na regionie (`chr1:… NAZWA` + F R).
  - Wyniki i raporty: „Cel DNA — region genomu”, kafelki region / pary / bez innych miejsc
    w genomie; bez odnośników do baz par dla transkryptów.
- „O programie”: krok „Cel DNA (region genomu)”; README.

## 1.35.1 — 2026-11-24
- **Zasady używania znaków GyraCore** (`TRADEMARKS.pl.md`, EN: `TRADEMARKS.md`): nazwa
  „GyraCore”, nazwy wszystkich programów z rodziny GyraCore oraz ich logo i ikony.
  - Niezmieniony program można rozpowszechniać pod jego nazwą.
  - Zmieniona wersja musi mieć inną nazwę i własne logo, ale może podać, że jest „oparta
    na GyraCore Primer Design”.
  - Zgodnie z punktem 7(e) GPL v3 licencja nie daje praw do znaków; pliki logo i ikon
    nie są objęte GPL.
- README, „O programie” i `THIRD_PARTY_LICENSES.md` odsyłają do tych zasad.

## 1.35.0 — 2026-11-24
- **Licencja: GNU GPL v3.0 lub późniejsza** (`LICENSE`, SPDX `GPL-3.0-or-later`). Program jest
  wolnym oprogramowaniem: wolno go używać, zmieniać i rozpowszechniać, ale zmienione wersje
  trzeba udostępniać z kodem źródłowym na tej samej licencji. Licencja zgodna z Primer3
  (primer3-py: GPL-2.0-or-later).
- Nagłówki SPDX i informacja o prawach autorskich we wszystkich plikach programu.
- `THIRD_PARTY_LICENSES.md` — licencje bibliotek instalowanych osobno (Primer3, BLAST+,
  ViennaRNA, Biopython i in.) i czcionek DejaVu; `CITATION.cff` — jak cytować program.
- „O programie”: przycisk „Licencja” i krótka informacja o licencji i braku gwarancji;
  README: sekcja „Licencja i cytowanie”, nowe moduły i źródła 28–34.

## 1.34.0 — 2026-11-24
- **Nowa strona „Analizator oligo”** (menu boczne): wklejasz starter, sondę albo dowolny
  oligonukleotyd (8–60 nt; „5′-”, „-3′”, spacje i U są akceptowane) i opcjonalnie drugie oligo.
  Program podaje:
  - Tm w warunkach reakcji (karta „4. Warunki reakcji”) i w warunkach domyślnych Primer3
    (w nich program dobiera startery o Tm 58–62 °C), GC i liczbę G/C w 5 nt końca 3′;
  - spinkę, homodimer, dimer końca 3′ i parowanie końca 3′ (Tm, ΔG) ze strukturą
    (nici 5′→3′ / 3′→5′ i pary „|”);
  - dla dwóch oligo: heterodimer, dimery końców 3′ (sonda ma zablokowany koniec 3′),
    parowanie końców 3′ i różnicę Tm;
  - ocenę wobec progów profilu (restrykcyjny / standard) i zasad projektowania starterów
    (długość, GC, Tm, koniec 3′) — tych samych co przy projektowaniu.
  Obliczenia w części obliczeniowej (WSL), gdy w oknie Windows nie ma primer3-py.
- „O programie”: krok „Analizator oligonukleotydów”.

## 1.33.0 — 2026-11-24
- **Multipleks SYBR** w widoku „Zgodność starterów” (raport projektu): czy produkty genów
  da się rozróżnić po krzywej topnienia. Tabela genów posortowana po przewidywanej Tm
  topnienia z odstępem od sąsiada (wymagany ≥ 3 °C; uwzględnia wszystkie przewidywane piki).
  Gdy odstęp jest za mały, program przegląda pary rekomendowane każdego genu (do 5)
  i proponuje zestaw o największym najmniejszym odstępie, bez dimerów między genami
  („Zmień pary: GEN → #n”).
  - Próg 3 °C jest ostrożniejszy niż < 2 °C mierzone przez Ririe i in. 1997, bo
    przewidywana Tm ma niepewność rzędu 2–3 °C.
  - Uczciwe ograniczenia w raporcie: Cq w multipleksie SYBR to suma produktów (wykrywanie,
    nie osobna kwantyfikacja); SYBR Green może wiązać się preferencyjnie z produktem
    o wyższym GC i dłuższym (Giglio i in. 2003); przy parach z sondami sekcja tylko informuje.
- Raport projektu: lista źródeł obejmuje też źródła dodane w nowszych wersjach programu
  ([33]–[46]); kliknięcie numeru źródła w innym widoku przełącza na „Metodyka i źródła”.
- „O programie”: opis w kroku „Zgodność starterów w projekcie”, nowe źródła [45]–[46].

## 1.32.1 — 2026-11-24
- **Transkrypty antysensowne na liście off-target:** gdy produkt powstaje na transkrypcie
  innego genu w orientacji przeciwnej do celu (starter R na nici +, F na nici −; np.
  antysensowny lncRNA „-AS1”), wpis ma dopisek „orientacja przeciwna (transkrypt
  antysensowny?)”. Takie produkty były wykrywane już wcześniej (produkty liczone są w obu
  orientacjach), ale nie było widać dlaczego. cDNA takiego transkryptu powstaje przy RT
  z losowych heksamerów lub oligo(dT); RT wyłącznie ze starterem R go nie tworzy.
  Para nadal nie jest rekomendowana (bezpieczny wybór domyślny).
- Lista off-target w raporcie HTML tłumaczona na EN; opis w „O programie” (krok
  „Off-target i pseudogeny”).

## 1.32.0 — 2026-11-24
- **„Arkusz walidacji ⤓”** na stronie wyników: plik Excel do sprawdzenia par w laboratorium
  (najlepsza para genu, wszystkie rekomendowane albo wszystkie; 5–7 punktów krzywej,
  2–3 powtórzenia). Dla każdej pary osobny arkusz:
  - krzywa standardowa (seria rozcieńczeń) z formułami: średnia i SD Cq, nachylenie,
    punkt przecięcia, R² i wydajność E = 10^(−1/nachylenie) − 1;
  - kontrole NTC i −RT („brak” = brak amplifikacji), krzywa topnienia: liczba pików,
    zmierzona Tm i różnica od Tm przewidywanej przez program;
  - ocena każdego kryterium (OK / POZA ZAKRESEM / SPRAWDŹ) i wynik walidacji.
  Arkusz „Podsumowanie” zbiera wyniki wszystkich par; progi akceptacji (domyślnie
  wydajność 90–110 %, R² ≥ 0,98) i krotność rozcieńczenia można zmienić w arkuszu
  „Kryteria”, z opisem źródeł. Zapis CSV — szablon bez formuł.
- „O programie”: krok „Walidacja w laboratorium” opisuje arkusz.

## 1.31.0 — 2026-11-24
- **„Geny referencyjne…”** na stronie projektowania (karta „2. Geny”): kandydaci z literatury
  dla wybranego organizmu, dopisywani jednym kliknięciem do listy genów (geny już obecne są
  zaznaczone jako „już na liście”). Z wyraźnym ostrzeżeniem MIQE: co najmniej dwa geny
  referencyjne o stabilności sprawdzonej w próbkach doświadczenia (geNorm, NormFinder).
  - człowiek: panel 10 genów z pracy o geNorm (Vandesompele i in. 2002);
  - mysz i szczur: ortologi tego panelu (opisane uczciwie — panel badano u człowieka);
  - drożdże S. cerevisiae: ALG9, TAF10, TFC1, UBC6; odradzane ACT1, PDA1, TDH3, RDN18
    (Teste i in. 2009);
  - rzodkiewnik A. thaliana: PP2AA3, PEX4 (UBC21), AT4G34270 (TIP41-like)
    (Czechowski i in. 2005);
  - danio pręgowany: eef1a1l1, b2m, actb1, tuba1b z warunkami, w których były stabilne;
    odradzane gapdh, tbp (McCurley i Callard 2008).
  Symbole i Gene ID sprawdzone w NCBI Gene. Dla innych organizmów — informacja, jak dobrać
  kandydatów.
- „O programie”: nowy krok „Geny referencyjne” i źródła [40]–[44] (Vandesompele 2002,
  Andersen 2004, Teste 2009, Czechowski 2005, McCurley i Callard 2008).

## 1.30.2 — 2026-11-23
- **Dimery sondy ze starterami tej samej pary:** heterodimer sonda–F / sonda–R i koniec 3′
  startera na sondzie (wydłużany przez polimerazę; koniec 3′ sondy jest zablokowany),
  liczone w warunkach reakcji z progami jak dla dimerów starterów (profil restrykcyjny:
  40 °C / 30 °C). Przy projektowaniu para z takim dimerem odpada; przy sprawdzaniu własnych
  starterów — uwaga wykluczająca rekomendację. Wartości w tabeli par (kolumna struktur)
  i w metodach raportu. Wcześniej sprawdzane były tylko dimery F–R i struktura samej sondy.
- Kontrola gospodarza: opis i podpowiedź obejmują modele ksenoprzeszczepów (np. ludzki guz
  w myszy — startery na gen człowieka nie mogą wykrywać transkryptów myszy).

## 1.30.1 — 2026-11-23
- **„Pokaż starsze wydania”** w oknie „Moje organizmy”: numerowane wydania adnotacji RefSeq
  sprzed 2023 (np. AR109, AR108 dla myszy) — na życzenie, bo ich odczyt trwa dłużej;
  oznaczone „starsze wydanie”. Oznaczenia wydań są pod nazwą (nie zasłaniają jej);
  „najnowsze” tylko dla złożenia genomu, które masz.
- **Wydajność pracy w tle — trwała poprawka:** czcionki, zmienne i obrazy Tk są usuwane
  wyłącznie w wątku okna (usunięcie z wątku roboczego jest odkładane). Wcześniej sprzątanie
  w wątku roboczym musiało czekać na wątek okna i np. wczytywanie listy wydań potrafiło
  się wlec.

## 1.30.0 — 2026-11-23
- **Strona „O programie” — nowe kroki metody** (PL/EN, z klikalnymi numerami źródeł):
  źródła danych (NCBI RefSeq, Ensembl / Ensembl Genomes, pliki użytkownika, bakterie
  i wirusy z genomu + GFF3), wybór transkryptu z Ensembl canonical i „jedynym wariantem”,
  „Geny bez intronów (bakterie, archeony, wirusy)”, „Kontrola gospodarza”, „Wersje danych
  i metryczka”. Zaktualizowane ograniczenia (transkryptom bez egzonów, dane sprzed 1.26.0,
  bakterie spoza Ensembl Bacteria, dane gospodarza).
- **Nowe, sprawdzone źródła [33]–[39]:** Ensembl 2025 (Dyer et al., NAR 2025), Ensembl
  Genomes 2022 (Yates et al., NAR 2022), NCBI PGAP (Tatusova et al., NAR 2016), specyfikacja
  GFF3 (Sequence Ontology), Ensembl Canonical, NIST FIPS 180-4 (SHA-256), zasady FAIR
  (Wilkinson et al., Sci Data 2016).
- README: tabela metodyki, źródła i linia poleceń (`--intronless`, `--host-blast-db`,
  ścieżki wersji danych).
- Testy końcowe: kompilacja wszystkich modułów (Python 3.12 i 3.13), budowa danych z GTF,
  GFF3, adnotacji bakteryjnej i transkryptomu, migracja folderów wersji, certyfikaty HTTPS,
  regresja silnika, pełny test okna (brak uciętych tekstów w obu językach).

## 1.29.4 — 2026-11-23
- Poprawka: po przełączeniu na organizm z kompletem danych czerwone oznaczenia w menu
  („Dane i bazy”) zostawały chwilę, aż skończyło się ponowne sprawdzanie środowiska w WSL —
  wyniki kontroli indeksu i baz BLAST dotyczyły jeszcze poprzedniego organizmu. Przy zmianie
  organizmu te nieaktualne wyniki są od razu usuwane, a oznaczenia w menu wynikają ze stanu
  danych nowego organizmu (zwykle natychmiast, z pamięci wyniku).

## 1.29.3 — 2026-11-23
- Poprawka: po przełączeniu na organizm z kompletem danych (np. z nowej rośliny bez danych
  z powrotem na człowieka) pole folderu w „Źródło sekwencji transkryptów” zostawało
  czerwone do zmiany zakładki. Ramka pola jest teraz odświeżana od razu przy każdej zmianie
  organizmu i folderu oraz po każdym sprawdzeniu stanu danych (np. gdy pobieranie utworzy
  folder).

## 1.29.2 — 2026-11-23
- **Przewijane listy rozwijane o stałej wysokości** (zamiast menu systemowego, które przy
  długiej liście zajmowało cały ekran): wybór organizmu, projekt na stronach
  „Projektowanie” i „Wyniki”, kontrola gospodarza. Lista w stylu programu, z nagłówkami
  grup, zaznaczoną bieżącą pozycją (przewinięta do niej), zamykana kliknięciem obok albo Esc;
  gdy pod polem brakuje miejsca — otwiera się nad nim.

## 1.29.1 — 2026-11-23
- **Lista organizmów do wyboru w grupach**, z nowymi rodzajami organizmów:
  zwierzęta i rośliny (NCBI RefSeq), **bakterie** (E. coli K-12 MG1655, S. aureus NCTC 8325,
  P. aeruginosa PAO1, M. tuberculosis H37Rv, Salmonella Typhimurium LT2, B. subtilis 168,
  L. monocytogenes EGD-e), **wirusy** (SARS-CoV-2, HIV-1, HBV, grypa A PR8 H1N1, HPV16,
  cytomegalowirus), **grzyby i pierwotniaki** (S. cerevisiae S288C, C. albicans SC5314,
  A. fumigatus Af293, P. falciparum 3D7) oraz **rośliny z Ensembl Plants** (ryż, kukurydza,
  pomidor, pszenica). Bakterie i wirusy — szczepy referencyjne z własnym taxid (taxid
  sprawdzone w NCBI Taxonomy). Na górze listy — „Moje organizmy”.
- Organizm wybrany z listy zachowuje znaną nazwę (NCBI nadaje wirusom nowe nazwy gatunkowe
  ICTV, np. „Lentivirus humimdef1” dla HIV-1).
- Opis karty „Organizm” wymienia wszystkie źródła danych.

## 1.29.0 — 2026-11-23
- **Bakterie, archeony i wirusy z NCBI RefSeq.** Gdy genom RefSeq nie ma pliku
  transkryptów (rna.gbff), a ma genom i adnotację GFF3, program buduje transkrypty genów
  z genomu (gen → CDS / egzony; przesunięcia ramki jak w ORF1ab koronawirusów — jeden
  odcinek). Organizm jest rozpoznawany jako „bez intronów” z linii taksonomicznej NCBI
  (Bacteria, Archaea, Viruses). Wyszukiwanie obejmuje genomy referencyjne przypisane
  szczepom (np. E. coli) i genomy wirusów bez oznaczenia „reference”. Baza BLAST genomowa
  jest budowana zawsze (genomy są małe; to test paralogów i innych kopii).
- **Strategia „wariant główny” bez złączy:** dla organizmów bez intronów (i transkryptomów
  bez struktury egzonów) para powstaje w dowolnym miejscu transkryptu, specyficzna dla
  wariantu głównego, z pełną kontrolą struktur, off-target i gDNA — zamiast komunikatu
  „brak złączy”. Uwaga w raporcie: DNaza i kontrola −RT obowiązkowo. Gen z jednym
  transkryptem: wariant główny „jedyny wariant” (bez ostrzeżenia o heurystyce).
- **Test gDNA dla celów bez intronów:** produkt z locus samego genu docelowego w genomie
  jest oczekiwany (opisany w raporcie) — liczą się tylko inne miejsca (paralogi, kopie).
- **Kontrola gospodarza** (strona „Projektowanie” → „5. Parametry” → „Kontrola
  gospodarza”): wybierasz organizm z „Moich organizmów” (np. człowieka dla bakterii lub
  wirusa); każda para jest sprawdzana BLAST-em na transkryptach i genomie gospodarza
  (ta sama reguła wiązania). Produkt u gospodarza wyklucza rekomendację. Wynik w raportach
  (HTML, PDF, okno wyników), w metodach („Gospodarz (specyficzność)”) i w ustawieniach
  projektu.
- Własny organizm z plików: pole „Organizm bez intronów”.
- Organizmy z genomem + GFF (bakterie, wirusy) korzystają z danych lokalnych.
- Zapytania do NCBI ponawiane przy „429 Too Many Requests” (bez klucza API: 3/s).

## 1.28.0 — 2026-11-23
- **Ensembl i Ensembl Genomes jako źródło danych** (nowy moduł `hf_ensembl.py`): kręgowce
  (ftp.ensembl.org) oraz rośliny, bezkręgowce, grzyby i pierwotniaki (Ensembl Genomes).
  W „Moje organizmy”: „Dodaj z Ensembl” (nazwa łacińska albo taxid) i przy organizmie
  z NCBI — „Szukaj tego organizmu w Ensembl”. Program wybiera genom referencyjny gatunku
  (bez szczepów), odnajduje też gatunki w kolekcjach Ensembl Genomes.
- Dane wersji Ensembl: gotowe sekwencje transkryptów (cDNA + ncRNA), struktura egzonów
  z GTF (długości egzonów 5′→3′ sprawdzane z długością sekwencji), gen, biotyp, znaczniki
  MANE Select / Ensembl canonical; opcjonalnie genom (primary_assembly albo toplevel) do
  testu gDNA. Ten sam indeks i bazy BLAST co dla RefSeq — projektowanie, raporty
  i zamówienie działają tak samo.
- **Wersje Ensembl obok siebie:** ostatnie 6 wydań (np. Ensembl 111–116, Ensembl Plants
  58–63) w sekcji „Wydania w Ensembl”; folder wersji `…/<złożenie>_ensembl116`. Jeden
  gatunek może mieć wersje z NCBI RefSeq i z Ensembl (lista pokazuje oba źródła).
  Informacja o nowszym wydaniu Ensembl jak dla RefSeq.
- Metryczka danych i zdanie do metod dla Ensembl („Ensembl 116 (FASTA cDNA i ncRNA,
  adnotacja GTF), złożenie genomu …”).
- Organizm z Ensembl korzysta z danych lokalnych (jak własny organizm).
- **Poprawka wydajności:** po zmianie języka okna pobieranie, budowa danych i projektowanie
  w tle mogły być wielokrotnie wolniejsze (stare elementy okna sprzątane w wątku roboczym
  musiały czekać na wątek okna). Sprzątanie odbywa się teraz w wątku okna — przed startem
  pracy w tle i po przebudowie okna.

## 1.27.1 — 2026-11-23
- **Każde okno wyskakujące przyciemnia i blokuje okno programu** — okna dialogowe
  („Moje organizmy”, własny organizm z plików, zamówienie oligo), komunikaty i okno
  postępu. Jedno wspólne przyciemnienie: przy zamianie jednego okna na drugie nie znika
  ani nie miga; okna wyskakujące są zawsze nad nim.
- **„Anuluj” w oknie własnego organizmu wraca do okna „Moje organizmy”** (z tym samym
  wybranym organizmem), jeśli z niego zostało otwarte.
- **Organizmów wbudowanych (lista programu: człowiek, mysz, szczur…) nie da się usunąć** —
  przy ich wersjach jest tylko „Usuń dane” (pobrane dane znikają, wersja zostaje na liście
  i można ją pobrać ponownie). Usuwać w całości można organizmy dodane ręcznie (z NCBI
  spoza listy i własne z plików).

## 1.27.0 — 2026-11-23
- **Metryczka danych do publikacji i odtworzenia.** Każda wersja danych organizmu ma plik
  `data_provenance.json`: źródło (NCBI RefSeq: akcesja i nazwa złożenia genomu, wydanie
  adnotacji, adresy plików; własny organizm: nazwy i ścieżki plików), data pobrania,
  rozmiar i **suma kontrolna SHA-256** każdego pliku źródłowego, wersje GyraCore i BLAST+,
  data budowy indeksu i liczba transkryptów. Powstaje jako ostatni etap przygotowania
  danych; dla danych sprzed tej wersji — przy pierwszym projektowaniu (sumy liczone raz).
- **Projekt zapisuje użyte dane:** `data_sources.json` w folderze projektu (wszystkie wersje
  danych użyte w projekcie, ze strategiami i datami użycia).
- **Raport projektu — sekcja „Dane źródłowe”** (HTML w „Metodyka i źródła” oraz PDF):
  gotowe zdanie do metod publikacji (PL/EN, z przyciskiem „kopiuj”), tabela plików
  z pełnymi sumami SHA-256, wersje narzędzi; dla danych pobranych przed 1.26.0 — uwaga, że
  wydanie adnotacji nie jest znane.
- **Własny organizm: „Zachowaj kopię plików”** (zaznaczone domyślnie) — kopia genomu /
  transkryptomu w folderze wersji (`sources/`); adnotacja jest kopiowana zawsze (mała).
  Dzięki temu dane można odbudować (albo dobudować bazę genomową), także gdy oryginalne
  pliki zostały przeniesione lub usunięte.

## 1.26.4 — 2026-11-23
- **„Moje organizmy”: przełączanie wersji danych bez znikania okna i bez podwójnego
  wczytywania.** Okno programu zmienia wersję pod swoją zasłoną, a okno „Moje organizmy”
  zostaje nad nią widoczne; wczytywanie pokazuje tylko panel wersji danych (lista
  organizmów — tylko gdy też się zmienia, np. przy zmianie gatunku, wyszukiwaniu,
  usuwaniu). Wcześniej zasłona programu przykrywała to okno, a ono samo przeładowywało się
  dwa razy pod pełną zasłoną.
- Otwarte okna dialogowe są zawsze nad zasłoną „Wczytywanie…” okna programu.
- Okno „Moje organizmy” otwiera się na środku okna programu.

## 1.26.3 — 2026-11-23
- **Pasek w oknie postępu pokazuje postęp całej operacji**, a nie tylko bieżącej czynności:
  etapy (pobieranie GenBank RNA → budowa indeksu → struktura egzonów → baza BLAST RNA →
  opcjonalnie baza genomowa) mają odcinki paska według przybliżonego czasu trwania. Pasek
  jest pełny dopiero po zakończeniu wszystkiego (wcześniej zapełniał się po każdym etapie,
  np. po „Indeks gotowy”, choć program pracował dalej). To samo przy własnym organizmie
  z plików i przy budowie samej bazy BLAST.

## 1.26.2 — 2026-11-23
- **Okno postępu pokazuje etapy przygotowania danych:** „Krok 1/3 — indeks transkryptów”,
  „Krok 2/3 — struktura egzonów”, „Krok 3/3 — baza BLAST RNA” (i „Krok 4/4 — baza BLAST
  genomowa”, gdy zaznaczona). Wcześniej po „Indeks gotowy” okno długo nic nie pisało
  (pełny pasek), choć program dalej pracował — wyglądało to na zakończone.
- Liczba transkryptów ze strukturą egzonów jest zapisywana w indeksie przy jego budowie —
  bez przeszukiwania całego indeksu po budowie i przy sprawdzaniu stanu danych (było to
  wolne zwłaszcza dla danych na dysku Windows czytanych z WSL).

## 1.26.1 — 2026-11-23
- **„Stan danych” bez mylących, starych wyników.** Karta jest pod zasłoną „Sprawdzam stan
  danych…”, dopóki program nie sprawdzi, czego brakuje. Wcześniej odświeżenie zlecone
  w trakcie trwającego sprawdzania (np. tuż po zmianie organizmu lub wersji danych) było
  pomijane i karta mogła pokazywać wynik dla poprzednich ustawień — teraz program
  sprawdza ponownie dla bieżących.
- **Szybciej:** wynik jest zapamiętywany razem z „odciskiem” plików (rozmiar i data zmiany
  indeksu, baz BLAST i plików w folderze danych). Gdy nic się nie zmieniło, stan danych
  pojawia się od razu, bez uruchamiania sprawdzania w WSL. Gotowość środowiska WSL jest
  sprawdzana raz, a nie przy każdym odświeżeniu.
- **Okno postępu (pobieranie, budowa indeksu i baz) blokuje cały program:** okno programu
  jest przyciemnione i nic pod przyciemnieniem nie reaguje na kliknięcia ani przewijanie;
  przyciemnienie podąża za oknem (przesunięcie, minimalizacja), a okno postępu zawsze
  odzyskuje blokadę.

## 1.26.0 — 2026-11-20
- **Wersje danych organizmów obok siebie.** Każda wersja danych ma własny folder
  `data/organisms/<Gatunek>/<złożenie>_<wydanie>/` (np. `Mus_musculus/GRCm39_RS_2024_02`)
  z plikami źródłowymi, indeksem i bazami BLAST — nowa wersja nigdy nie nadpisuje starej.
- Program zna **wydania adnotacji RefSeq** z trwałych katalogów NCBI
  (`genomes/all/annotation_releases/<taxid>/…-RS_RRRR_MM`; dla gatunków bez nich —
  wydania numerowane, np. 106). Przy wyborze organizmu i przy pobieraniu ustala konkretne,
  najnowsze wydanie dla złożenia genomu (zamiast zmiennego katalogu „GRCh38_latest”).
- **Okno „Zarządzaj organizmami…”** zamiast długiej listy na stronie „Dane i bazy”: zwarta,
  przewijana lista gatunków z wyszukiwaniem; dla wybranego gatunku — wersje na dysku
  (stan danych, rozmiar, folder; „Używaj”, „Pobierz/uzupełnij”, „Usuń”) i wydania dostępne
  w NCBI do pobrania (oznaczone „najnowsze” i „inne złożenie genomu”). Dodawanie organizmu
  z NCBI i własnego z plików, nowa wersja własnego organizmu, usuwanie całego organizmu.
- Karta „Organizm” pokazuje **wersję danych** i informuje, gdy w NCBI jest nowsze wydanie
  (dla tego samego złożenia genomu). Wybór gatunku z listy bierze ostatnio używaną wersję.
- **Powtarzalność:** projekt zapisuje wersję danych (zmiana wersji w istniejącym projekcie
  jest wykazana jak inne ustawienia naukowe), a raport ma w metodach wiersz „Dane sekwencji
  (wersja)” — np. „Mus musculus: GCF_000001635.27 GRCm39, NCBI RefSeq RS_2024_02”.
- **Migracja (automatyczna, bez pobierania):** dane człowieka z `data/` →
  `data/organisms/Homo_sapiens/GRCh38_downloaded_<data>/`, innych organizmów
  `data/organisms/<Gatunek_złożenie>/` → `data/organisms/<Gatunek>/<złożenie>_downloaded_<data>/`,
  własnych `custom_<nazwa>_<wersja>` → `<Gatunek>/custom_<wersja>` (wydanie danych pobranych
  przed 1.26.0 nie jest znane, więc wersja nazywa się datą budowy indeksu). Ścieżki
  i profile w ustawieniach są poprawiane.
- Po przełączeniu na wersję, której dane są już na dysku, program sam odczytuje ścieżki
  indeksu i baz BLAST.

## 1.25.2 — 2026-11-20
- **Błąd certyfikatu przy połączeniu z NCBI na Windows — właściwa przyczyna.** Windows
  pobiera certyfikaty główne publicznych urzędów (np. GoDaddy, którym podpisany jest
  serwer NCBI) dopiero „na żądanie”, gdy potrzebuje ich przeglądarka — Python widzi tylko
  te, które już są na dysku. Okno w Windows korzysta teraz także z listy publicznych
  urzędów certyfikacji Mozilli (pakiet `certifi`, dopisany do wymagań i do strony
  „Środowisko” z przyciskiem „Zainstaluj”).
- Pytanie o zaufanie rozróżnia teraz publiczny urząd certyfikacji (połączenie oryginalne,
  nieprzechwytywane — komunikat to mówi wprost) od certyfikatu antywirusa / sieci.
- Złagodzone sprawdzanie Pythona ≥ 3.13 (rozszerzenie „key usage”) tylko wtedy, gdy
  użytkownik sam dodał certyfikat — w pozostałych przypadkach pełne, domyślne.

## 1.25.1 — 2026-11-20
- **Błąd certyfikatu HTTPS — zaufanie do jednego, wskazanego certyfikatu.** Gdy program
  przechwytujący HTTPS (antywirus, sieć uczelni/firmy) podpisuje połączenie certyfikatem,
  którego nie ma w zaufanych Windows ani Pythona, program nie kończy już na komunikacie
  o błędzie: odczytuje certyfikat, którym podpisane jest połączenie, i pokazuje jego nazwę,
  datę ważności i odcisk SHA-256. Po zgodzie użytkownika GyraCore ufa **temu jednemu**
  certyfikatowi (plik `trusted_by_user.pem` w ustawieniach programu; także w części
  obliczeniowej w WSL) i od razu ponawia operację (wybór organizmu). Sprawdzanie
  certyfikatów nie jest wyłączane — każde połączenie jest nadal weryfikowane.
- Odczyt certyfikatu: Python ≥ 3.13 wprost, w pozostałych przypadkach `openssl` (także
  w WSL).
- Strona „Środowisko”: pozycja „Certyfikaty HTTPS zaufane w GyraCore” z przyciskiem
  „Usuń”.
- Python ≥ 3.13 domyślnie odrzucał certyfikaty CA bez rozszerzenia „key usage” (takie mają
  certyfikaty części antywirusów) — przy dodatkowych zaufanych certyfikatach program
  stosuje sprawdzanie jak Python ≤ 3.12 i przeglądarki (podpis, ważność i nazwa serwera
  nadal są sprawdzane).
- Certyfikat w pliku PEM, którego OpenSSL nie przyjmuje, nie blokuje już pozostałych
  (ładowanie po jednym).

## 1.25.0 — 2026-11-20
- **Własny organizm z plików.** Na stronie „Dane i bazy” → „Moje organizmy” →
  „Dodaj własny organizm z plików…” można dodać organizm spoza NCBI RefSeq albo z inną
  adnotacją (Ensembl, GENCODE, FlyBase, WormBase, własne złożenie genomu):
  - **genom (FASTA) + adnotacja (GTF albo GFF3)** — program składa każdy transkrypt
    z egzonów (nić − odwrócona i komplementarna), zapisuje złącza ekson–ekson
    w współrzędnych transkryptu, Gene ID i symbol z atrybutów (gene_id, gene_name, Name,
    gene, Dbxref GeneID), rodzaj (kodujący / ncRNA / NMD) i znaczniki wariantu głównego
    (MANE Select, Ensembl canonical, RefSeq Select). Nazwy sekwencji 1 ↔ chr1 i MT ↔ chrM
    są dopasowywane. Adnotacje prokariotyczne (gen → CDS, bez egzonów) dają transkrypty
    bez intronów;
  - **transkryptom (FASTA)** — np. Ensembl cDNA albo Trinity; gen rozpoznawany
    z nagłówka (gene:…, gene_symbol:…, gene=…, Trinity …_g1_i1 → …_g1). Bez genomu nie
    ma granic egzonów — program to wyraźnie zaznacza (brak ochrony przed gDNA).
  Powstaje ten sam indeks co dla RefSeq i baza BLAST RNA (opcjonalnie genomowa z pliku
  genomu), więc projektowanie, kontrola off-target, raporty i zamówienie działają tak samo.
  Pliki mogą być spakowane (.gz); pliki źródłowe zostają tam, gdzie są (nowy moduł
  `hf_custom.py`).
- **„Moje organizmy”** — lista organizmów wybranych wcześniej z NCBI i dodanych z plików:
  wybór jednym kliknięciem (bez ponownego pytania NCBI) i usuwanie razem z danymi
  w folderze programu (dane człowieka w głównym folderze i pliki źródłowe użytkownika nie
  są usuwane). Własne organizmy są też na liście wyboru organizmu.
- Własny organizm korzysta z danych lokalnych (NCBI online go nie zna) — przy próbie
  przełączenia program wyjaśnia dlaczego.
- Wariant główny dla adnotacji Ensembl/GENCODE: MANE Select → RefSeq Select → **Ensembl
  canonical** → „transcript variant 1” → najdłuższy kodujący (dla akcesji spoza RefSeq bez
  zawężania do NM_). Raporty pokazują znacznik „Ensembl canonical”.
- Lokalny indeks rozpoznaje też Gene ID i akcesje spoza RefSeq (np. ENSG…, ENST…,
  locus_tag, Trinity), z wersją lub bez.
- Kontrola baz BLAST rozpoznaje akcesje spoza RefSeq (zbudowane z `-parse_seqids`).
- Okna dialogowe mają wspólną podstawę (zasłona „Wczytywanie…” przy przełączaniu pól,
  pokazanie gotowego okna na środku).

## 1.24.3 — 2026-11-20
- **Błąd „CERTIFICATE_VERIFY_FAILED: self-signed certificate in certificate chain”**
  (wybór organizmu, pobieranie danych, NCBI, Ensembl) na komputerach, na których ruch
  HTTPS przechwytuje inny program (antywirus ze skanowaniem HTTPS, sieć uczelni/firmy).
  Nowy moduł `hf_net.py`: okno w Windows sprawdza certyfikaty jak przeglądarka —
  magazynem certyfikatów Windows (pakiet `truststore`, a bez niego certyfikaty
  wyeksportowane z Windows), a część obliczeniowa w WSL dostaje ten sam zestaw zaufanych
  certyfikatów. Sprawdzanie certyfikatów NIE jest wyłączane. Przy wyborze organizmu
  program sam ponawia próbę po odświeżeniu certyfikatów; jeśli błąd zostaje, pokazuje
  zrozumiały komunikat zamiast samego kodu błędu.
- Strona „Środowisko” (Windows): opcjonalny pakiet `truststore` z przyciskiem
  „Zainstaluj”; dopisany do `requirements.txt` i `requirements-preview.txt`.

## 1.24.2 — 2026-11-20
- **Nazwa nieistniejącego projektu nie wraca w „Projektowaniu”.** Program zapamiętywał
  w ustawieniach ostatni projekt (np. usunięty w starszej wersji albo ręcznie z dysku)
  i wczytywał go przy starcie i po zmianie języka. Teraz przy każdym odświeżeniu listy
  projektów sprawdza, czy zapamiętany projekt istnieje — jeśli nie, formularz wraca do
  wartości domyślnych (nazwa wpisana przez użytkownika dla nowego projektu zostaje).
- Poprawka: sprzątanie usuniętych projektów w tle nie odczytuje już pola okna z innego
  wątku (błąd „main thread is not in main loop”).

## 1.24.1 — 2026-11-20
- **Usuwanie projektu odporne na zablokowane pliki (Windows).** Gdy plik projektu był
  otwarty w innym programie (np. raport w Excelu, synchronizacja OneDrive, antywirus),
  usuwanie przerywało się w połowie, a resztki folderu wracały na listę jako projekt
  (np. po zmianie języka). Teraz projekt jest najpierw oznaczany jako usunięty (lista
  go pomija), pliki tylko do odczytu są odblokowywane, zablokowane — ponawiane;
  czego nie da się usunąć, program pokazuje i usuwa przy następnym uruchomieniu.
  Formularz „Projektowanie” jest czyszczony także w takim przypadku.

## 1.24.0 — 2026-11-20
- **Program w pełni bezpłatny i weryfikowalny — bez sond MGB.** Usunięty przycisk
  i odnośniki do Primer Express (płatny program) oraz opcja sondy MGB: końcową Tm
  sondy z grupą MGB liczy tylko płatny program producenta, więc wyniku nie dałoby
  się sprawdzić bezpłatnie (ważne przy publikacji). Do wyboru są sondy standardowa
  (TaqMan, 18–30 nt) i podwójnie wygaszana (20–36 nt) — dla obu program podaje pełną
  Tm. Starsze ustawienia „MGB” są traktowane jak sonda standardowa; starsze wyniki
  z sondą MGB nadal się otwierają.
- „O programie”, raporty, README: opis sondy i ograniczenia zaktualizowane (dlaczego
  nie ma MGB); linia poleceń: `--probe-type standard|dq`.

## 1.23.6 — 2026-11-20
- **Usunięcie projektu czyści formularz „Projektowanie”**, jeśli był w nim ustawiony
  ten projekt: nazwa, geny (lista i FASTA) oraz ustawienia wracają do wartości
  domyślnych (profil restrykcyjny, warunki reakcji, amplikon 70–150 bp, materiał
  standardowy, bez sondy, strategia „wariant główny”), także w zapisanych
  ustawieniach — po ponownym uruchomieniu programu usuniętego projektu już nie ma.

## 1.23.5 — 2026-11-20
- **Końcowa Tm sondy MGB — przycisk „Tm sondy MGB — Primer Express ↗”** w karcie
  laboratoryjnej (gdy sonda jest typu MGB): kopiuje sekwencję sondy do schowka
  i otwiera stronę Primer Express (Thermo Fisher), z krótką instrukcją: Primer Probe
  Test Tool → „TaqMan MGB Quantification” → wklej sekwencję; cel ok. 68–70 °C.
  Tm z grupą MGB liczy tylko program producenta (na Windows, z licencją) — nie ma
  darmowego kalkulatora w przeglądarce. W raportach HTML — ten sam odnośnik przy
  sondzie.

## 1.23.4 — 2026-11-20
- Bez napisu „Gotowy.” pod przyciskami projektowania. Pasek postępu ma stałe,
  zarezerwowane miejsce: gdy nic się nie dzieje, jest niewidoczny (w kolorze karty),
  a na czas projektowania tylko się „zapala” — karta nie zmienia rozmiaru i nic
  się nie przebudowuje.

## 1.23.3 — 2026-11-20
- Pasek postępu na stronie Projektowanie jest ukryty, dopóki nie zacznie się
  projektowanie; pojawia się na starcie i znika po zakończeniu, błędzie albo
  przerwaniu (pod zasłoną „Wczytywanie…”, gdy strona jest widoczna).

## 1.23.2 — 2026-11-20
- **Źródła w „O programie” można zaznaczyć myszką i skopiować (Ctrl+C, Ctrl+A —
  wszystko).** Lista jest polem tekstowym tylko do odczytu (bez pisania, wklejania
  i wycinania), z tym samym wyglądem: numer w osobnej kolumnie, zawinięty tekst
  równo z tekstem; wysokość pola dopasowuje się do całego tekstu. Przeskok
  z podświetleniem po kliknięciu numeru działa jak wcześniej.

## 1.23.1 — 2026-11-20
- **Źródła bez otwierania stron:** lista źródeł w „O programie” i w raportach HTML
  wraca do zwykłego tekstu (bez odnośników do DOI/PubMed i bez podświetlania po
  najechaniu); zostaje wyrównanie — numer w osobnej kolumnie.
- **Klik w numer źródła = przeskok zamiast animacji:** okno od razu pokazuje źródło
  (pod zasłoną „Wczytywanie…”, bez skakania), a jego wiersz i numer zostają
  podświetlone, aż klikniesz inny numer albo zmienisz stronę w menu. W raportach
  HTML tak samo: przeskok i podświetlenie do kliknięcia innego numeru albo zmiany
  widoku.

## 1.23.0 — 2026-11-20
- **„O programie” — wcięcia:** punktory i numery źródeł stoją w osobnej kolumnie,
  więc zawinięty tekst zaczyna się równo z tekstem (nie pod punktorem), a punktor
  i numer są na wysokości pierwszej linii.
- **Klikalne numery źródeł:** numery przy krokach metody i przy ograniczeniach
  płynnie przewijają do źródła na liście i na chwilę je podświetlają. To samo
  w raportach HTML (widok „Metodyka i źródła”, metodyka w raportach genów).
- **Klikalne źródła:** każde źródło otwiera swoją stronę — DOI albo strona
  potwierdzona przy dodawaniu źródła, a dla pozostałych artykułów wyszukiwanie
  dokładnego tytułu w PubMed (otwiera artykuł bez ryzyka błędnego DOI); źródła
  z dwiema publikacjami mają dwa odnośniki (↗1, ↗2). Adresy: `hf_methods.REF_URLS`.

## 1.22.3 — 2026-11-20
- Zasłona „Wczytywanie…” także w oknie „Zamówienie oligonukleotydów”: każda zmiana
  (które pary, skala, oczyszczanie, barwnik, wygaszacz) przechodzi przez zasłonę nad
  tym oknem. Każde okno dialogowe może mieć własną zasłonę (`_covered`), a przełączniki
  użyją jej automatycznie.

## 1.22.2 — 2026-11-20
- Zasłona „Wczytywanie…” także dla przełączników „Profil” i „Rodzaj sondy” — teraz
  każdy przełącznik w oknie programu działa pod zasłoną, także ten bez dodatkowej akcji.
  (Przełączniki w oknie zamówienia oligo zostają natychmiastowe — to osobne, małe okno.)

## 1.22.1 — 2026-11-20
- **Każdy przełącznik zmienia okno pod zasłoną „Wczytywanie…”** — także te dodane
  w ostatnich wersjach: geny z bazy ↔ własne sekwencje, materiał, sonda i jej rodzaj,
  źródło danych, strategia w Wynikach, zakładki na stronie Prywatność. Przełącznik
  (PillSeg) robi to sam, więc każdy nowy przełącznik też będzie pod zasłoną. Pod
  zasłoną są też: wybór projektu (Projektowanie i Wyniki), wybór organizmu, wybór pary
  w tabeli i odświeżenie listy na stronie Środowisko (gdy jest widoczna).
- **Start programu:** okno programu pojawia się dokładnie w chwili, gdy znika ekran
  startowy (wcześniej przez ok. 0,15 s były widoczne oba). Położenie okna na środku
  ekranu jest ustawiane przed pokazaniem — bez przeskoku po pojawieniu się okna.
- Zasada „nic nie rysuje się na oczach użytkownika” zapisana w `CLAUDE.md` jako stała
  reguła projektu.

## 1.22.0 — 2026-11-20
- **Projektowanie z własnych sekwencji (FASTA)** — przełącznik nad polem „Geny”:
  „Geny z bazy RefSeq” / „Własne sekwencje (FASTA)” (każdy tryb ma własną treść pola;
  wczytywanie pliku .fa/.fasta/.fna, przykład z syntetycznymi sekwencjami).
  - jeden rekord FASTA na wariant; `gene=` grupuje warianty genu, `main` wskazuje
    wariant główny, `region=ex3-5` ogranicza region, `;` — komentarz;
  - granice egzonów znakiem `|` w sekwencji → obie strategie, startery na złączach
    i ochrona przed gDNA jak dla RefSeq;
  - opcja „Sekwencje bez intronów” (bakterie, wirusy RNA, konstrukty cDNA):
    rekomendacja bez wymogu złącza, z obowiązkową DNazą i kontrolą −RT w uwagach;
  - nie są potrzebne dane NCBI ani lokalna baza RefSeq (projektowanie odblokowane
    także bez nich); off-target, gdy jest baza BLAST wybranego organizmu; SNP nie są
    sprawdzane (Ensembl nie zna pozycji własnej sekwencji) — informacja w uwagach;
  - sekwencje są zapisywane w projekcie, więc przeliczenie projektu działa;
  - czytelne błędy przy niedozwolonych znakach albo zbyt długich rekordach.
- „O programie”: nowy krok metody i zaktualizowane ograniczenie dla organizmów bez
  RefSeq.
- Przebudowa okna (zmiana języka) jest odporna na błąd przy budowie strony: zamiast
  zostawiać ekran ładowania na zawsze, pokazuje komunikat błędu i odsłania okno.

## 1.21.0 — 2026-11-19
- **Pełna krzywa topnienia amplikonu** (nowy moduł `hf_melt.py`) zamiast
  przybliżenia domen GC: model statystyczny Polanda–Scheragi, jak w uMELT
  i MELTSIM — energie najbliższych sąsiadów SantaLucia 1998 z korektą soli
  (Mg²⁺ → równoważnik Na⁺ wg von Ahsena), pętle σ·(l+1)^(−c) (σ = 1,26·10⁻⁵,
  c = 1,8; MELTSIM), dysocjacja nici przy 0,5 µM produktu, dokładna funkcja
  podziału (rekurencje w przód i wstecz, wszystkie temperatury naraz; ułamek
  sekundy na amplikon).
- Wynik dla każdej pary: krzywa −dF/dT (jak w aparacie HRM), Tm szczytu, liczba
  pików (drugi pik ≥ 25 % wysokości → ostrzeżenie o ryzyku dwóch pików; mniejszy
  → „ramię”) i **mapa topnienia** (temperatura 50 % otwarcia każdej pozycji
  amplikonu — widać domeny).
- **Wykresy:** w karcie laboratoryjnej w oknie programu (z odczytem po najechaniu
  kursorem), w raportach HTML (krzywa i mapa topnienia, podpowiedź po najechaniu)
  i w PDF. Dane krzywej zapisywane w `primers.json`; w TSV kolumny z Tm modelu
  i pikami.
- „O programie”: opis modelu, źródła [30]–[32] (Blake 1999 — MELTSIM, Blossey
  i Carlon 2003, Poland 1974 / Tøstesen 2003) i uczciwe ograniczenia (Tm zależy od
  buforu i barwnika, ±2–3 °C; w testach Tm modelu ok. 3 °C wyżej niż prosty wzór
  empiryczny; ważna jest liczba i rozstaw pików). Starsze wyniki bez krzywej
  pokazują dotychczasowe przybliżenie.

## 1.20.0 — 2026-11-19
Druga część nowych funkcji (porównanie z Primer Express, PrimerQuest, Primer-BLAST):
- **Rodzaje sond:** standardowa TaqMan (18–30 nt, Tm +7–11 °C), **MGB** (13–20 nt;
  Tm liczona bez MGB, bo MGB silnie podnosi Tm — Kutyavin 2000; końcowa Tm
  w kalkulatorze producenta, cel 68–70 °C wg Primer Express) i **podwójnie
  wygaszana** (ZEN/TAO, 20–36 nt, Tm +5–10 °C; niskie tło także dla dłuższych
  sond — dane IDT). Rodzaj sondy jest ustawieniem projektu, widać go w raportach;
  arkusz zamówienia dobiera modyfikacje (MGB-NFQ, ZEN + Iowa Black FQ).
- **Zgodność starterów w projekcie** (multipleks / wspólny mastermiks): dla
  najlepszej pary każdego genu heterodimery i dimery końca 3′ między starterami
  (i sondami) różnych genów, w warunkach mastermiksu projektu, z progami profilu.
  Nowy widok w raporcie projektu (macierz gen × gen, lista najsilniejszych
  oddziaływań) i przycisk „Zgodność starterów” w Wynikach. Wynik zapisywany
  w `primer_compatibility.json` (okno w Windows nie potrzebuje primer3).
- **Gotowe pary z baz:** przy każdym genie (okno, raporty HTML) odnośniki do
  PrimerBank (człowiek, mysz) i qPrimerDB 2.0 (1172 organizmy) z instrukcją, jak
  sprawdzić znalezioną parę w programie.
- **„O programie”:** nowe kroki metody (rodzaje sond, zgodność starterów, gotowe
  pary), źródła [25]–[29] (Kutyavin 2000, IDT, Elnifro 2000, PrimerBank 2012,
  qPrimerDB 2.0) i nowe ograniczenia (Tm sondy MGB, zakres analizy multipleksu).
- Linia poleceń: `--probe-type standard|mgb|dq`.

## 1.19.0 — 2026-11-19
Nowe funkcje (porównanie z Primer3, Primer-BLAST, PrimerQuest i Primer Express):
- **Sprawdzanie własnych starterów.** W polu „Geny”: `GEN FORWARD REVERSE [SONDA]`.
  Para jest oceniana tak jak pary programu: Primer3 `check_primers` (te same
  kryteria Tm, GC, końca 3′, spinek i dimerów), położenie na wariantach (dokładnie
  albo wg reguły wiązania Primer-BLAST, także przy odwrotnej kolejności F/R),
  ochrona przed gDNA (złącze / intron), struktury w warunkach reakcji, dostępność
  matrycy, kryterium strategii, off-target i gDNA (BLAST), SNP, struktura amplikonu,
  krzywa topnienia, sonda. Przekroczenia progów są wypisane jako **uwagi** (w oknie,
  w raportach HTML i PDF) i wykluczają rekomendację. Kilka linii z tym samym genem =
  kilka par.
- **Region docelowy:** `GEN ex3-5` (egzony referencji) albo `GEN 500-900`
  (pozycje nt) — startery i amplikon tylko w tym fragmencie, w obu strategiach.
- **Materiał i odwrotna transkrypcja** (pole „Parametry”): standardowy,
  FFPE / zdegradowane RNA (amplikon 60–100 bp, bez wydłużania przy luzowaniu),
  RT z oligo(dT) (amplikon najpierw w ostatnich 1500 nt transkryptu; gdy się nie
  da — cały transkrypt i uwaga w raporcie). Źródła: Ståhlberg 2004, Nolan 2006,
  Antonov 2005 (dodane do „O programie” i raportów).
- **Arkusz zamówienia oligo** (Wyniki → „Zamówienie oligo”): Excel/CSV z nazwami,
  sekwencjami, skalą, oczyszczaniem, barwnikiem i wygaszaczem sondy oraz zakładką
  „IDT bulk” z zapisem modyfikacji IDT; najlepsza para genu, wszystkie
  rekomendowane albo wszystkie pary.
- Opcje genu (akcesja, region, startery do sprawdzenia) są zapisywane w projekcie,
  więc przeliczenie projektu je zachowuje. Materiał jest ustawieniem projektu.
- Linia poleceń: `--material standard|ffpe|oligodt`; plik genów ma ten sam zapis
  co pole „Geny”.

## 1.18.1 — 2026-11-19
- **Przywrócenie okna z paska zadań bez migania (Windows).** Po
  zminimalizowaniu i przywróceniu Windows każe narysować od nowa każdy element
  okna, a Tk robił to po kolei na oczach użytkownika. Teraz okno przy
  minimalizacji staje się całkowicie przezroczyste, po przywróceniu rysuje się
  niewidoczne (ok. 0,2 s) i pokazuje się dopiero w całości narysowane.
  Przezroczystość jest ustawiana bez zdejmowania stylu okna warstwowego, bo to
  wymusiłoby kolejne przerysowanie całego okna.

## 1.18.0 — 2026-11-19
- **Angielskie nazwy plików i folderów** (standard w programach):
  - foldery tworzone przez program: `dane/` → `data/`, `dane/organizmy/` →
    `data/organisms/`, pobrane pliki `zrodla/` → `sources/`, `wyniki/` →
    `results/`, w projekcie `wariant-glowny/` → `main-variant/`,
    `pan-izoformowa/` → `pan-isoform/`;
  - pliki wyników: `raport_projektu.html` → `project_report.html`,
    `raport_zbiorczy.pdf` → `summary_report.pdf`, `miqe_startery.xlsx/.tsv` →
    `miqe_primers.xlsx/.tsv`; proponowane nazwy przy eksporcie:
    `<GEN>_primers`, `GyraCore_primers_<data>`;
  - pliki programu: `archiwum/` → `archive/`, `przyklady/` → `examples/`
    (z angielskimi nazwami raportów), `POLITYKA_PRYWATNOSCI.md` →
    `PRIVACY_POLICY.pl.md`, `WYLACZENIE_ODPOWIEDZIALNOSCI.md` →
    `DISCLAIMER.pl.md`, `Utworz skrot na pulpicie.bat` →
    `Create desktop shortcut.bat`, `requirements-silnik.txt` →
    `requirements-engine.txt`, `requirements-podglad.txt` →
    `requirements-preview.txt`.
- **Automatyczne przeniesienie** (`hf_migrate.py`): przy pierwszym starcie
  istniejące foldery są przemianowywane na miejscu (natychmiast, bez ponownego
  pobierania danych i liczenia), a ścieżki w ustawieniach są poprawiane (także
  w zapisie WSL `/mnt/…`). Starsze pliki w folderach wyników zostają, żeby
  działały linki w ich raportach; nowe przeliczenie zapisuje nazwy angielskie
  i usuwa stare kopie. Gdy folderu nie da się przemianować (np. jest otwarty
  w innym programie), stara nazwa nadal działa, a przeniesienie jest ponawiane
  przy następnym starcie.

## 1.17.6 — 2026-11-19
- **Nowy przełącznik opcji (Profil, źródło danych, strategia, zakładki prawne)**
  zbudowany jak przełącznik języka: pigułka z obwódką, pola równej szerokości,
  napisy wielką literą („Restrykcyjny”, „Standard”). Usuwa pionową kreskę przy
  prawej krawędzi, którą zostawiał przełącznik CustomTkinter przy skalowaniu
  Windows 125 %. Kliknięcie już wybranej opcji niczego nie przeładowuje.
- **Usunięty kafelek „Postęp operacji na danych”** na stronie „Dane i bazy” —
  postęp pobierania i budowy baz (z przyciskiem „Przerwij”) pokazuje okno
  postępu. Wynik sprawdzenia wybranego folderu danych pojawia się pod polem
  folderu, tylko gdy jest co pokazać.

## 1.17.5 — 2026-11-19
- **Zmiana źródła danych pod zasłoną „Wczytywanie…”:** przełączenie
  NCBI online ↔ dane lokalne zasłania obszar kart, przebudowuje formularz
  i listę stanu danych, a zasłona znika, gdy wszystko jest narysowane.
- Lista „Stan danych” jest przebudowywana tylko wtedy, gdy wynik sprawdzenia
  naprawdę się zmienił; gdy zmienia się na widocznej stronie — też pod zasłoną.
  Sprawdzenie w tle po przełączeniu nie rysuje już listy drugi raz.

## 1.17.4 — 2026-11-19
- **Przełączniki (Profil, źródło danych, strategia, zakładki prawne)** w stylu
  przełącznika języka: ciemna pigułka, równe i przestronne pola, wybrane pole
  na fioletowym tle (wcześniej szare, ściśnięte pola biblioteki).
- **Ikona okien dialogowych:** CustomTkinter po 0,2 s podmieniał ikonę okien
  dialogowych na swoją (niebieską). Teraz wszystkie okna mają fioletową ikonę
  programu.
- **Zmiana źródła danych (NCBI online ↔ dane lokalne) sprawdzana od razu:**
  pozycja „Dane i bazy” w menu, lista stanu danych, komunikat na stronie
  Projektowanie i czerwona ramka przy brakującym polu (e-mail dla NCBI albo
  folder danych) zmieniają się natychmiast, a pełne sprawdzenie (z połączeniem
  z NCBI dla trybu online) rusza w tle. Braki dotyczące drugiego źródła nie
  blokują już projektowania.
- **Okna „Przebieg” i „Dziennik instalacji” tylko do odczytu:** nie da się w nich
  pisać, wklejać ani usuwać; tekst można nadal zaznaczyć i skopiować.
- Komunikat „Projektowanie zablokowane — brakuje: …” w wersji angielskiej ma
  przetłumaczone nazwy brakujących elementów.

## 1.17.3 — 2026-11-19
- **Szybkie kręcenie kółkiem bez szarpnięć.** Wcześniej każde kolejne
  kliknięcie kółka w trakcie ruchu skokowo zwiększało prędkość (szarpnięcie).
  Teraz ruch prowadzi „sprężyna” z tłumieniem krytycznym: prędkość narasta
  i maleje płynnie, bez odbicia na końcu. Górna granica prędkości obniżona do
  3000 px/s (mniejsze pasy do dorysowania w jednej klatce), a cel nie ucieka
  dalej niż ok. 1,5 wysokości widoku przed treścią — po puszczeniu kółka ruch
  szybko się kończy.

## 1.17.2 — 2026-11-19
- **Przewijanie bez skakania i „rozjeżdżania się” elementów (Windows).**
  Przyczyna: podwójne buforowanie okna (WS_EX_COMPOSITED) sprawiało, że przy
  każdym kroku przewijania Windows rysował całe okno od nowa, kontrolka po
  kontrolce — część elementów była już w nowym miejscu, a część jeszcze
  w starym. Na czas przewijania buforowanie jest teraz wyłączane, więc obraz
  treści przesuwa się w całości (jak w zwykłych programach); po zatrzymaniu
  (0,4 s) wraca.
- Przesunięcie treści nie ustawia już od nowa obszaru przewijania (to
  wymuszało przerysowanie całego obszaru przy każdym kroku).
- Animacja liczona od upływu czasu, w całych pikselach, z górną granicą
  prędkości; na czas animacji zegar systemowy ma dokładność 1 ms (wcześniej
  kroki przychodziły nierówno co ok. 16 lub 31 ms i ruch szarpał).

## 1.17.1 — 2026-11-19
- **Płynne przewijanie kółkiem myszy** we wszystkich przewijanych obszarach:
  kliknięcie kółka ustawia cel (ok. 110 px, ze skalowaniem ekranu), a treść
  dojeżdża do niego w krótkiej animacji z wyhamowaniem (ok. 80 klatek/s);
  kolejne kliknięcia wydłużają ruch zamiast go przerywać. Przesuwanie co 1 px
  (wcześniej CustomTkinter przesuwał skokowo). Obsługi kółka po usuniętych
  widokach (np. po zmianie języka) są pomijane.

## 1.17.0 — 2026-11-19
- **Ikona na pasku zadań:** program ustawia własny identyfikator aplikacji
  Windows (AppUserModelID), więc pasek zadań pokazuje ikonę programu, a nie
  Pythona; ikona jest też domyślna dla wszystkich okien programu.
- **Okna na środku ekranu:** okno programu, ekran startowy i okna dialogowe
  pojawiają się na środku obszaru roboczego (bez paska zadań), z uwzględnieniem
  skalowania Windows. Okno programu nie jest większe niż ekran (ok. 94 %).
  Okna komunikatów i okno postępu — na środku okna programu.
- **Własne okna komunikatów** zamiast standardowych okien Windows: ciemne,
  w stylu programu, z ikoną rodzaju (informacja, ostrzeżenie, błąd, pytanie),
  nagłówkiem i przyciskami programu; Enter = przycisk domyślny, Esc = anuluj.
  Po zamknięciu komunikatu okno postępu znowu blokuje program.

## 1.16.0 — 2026-11-19
- **Interaktywny raport HTML projektu** (jeden plik, bez zewnętrznych
  bibliotek): przełącznik strategii (wariant główny / pan-izoformowa) w nagłówku,
  menu z podsumowaniem, listą genów z wyszukiwarką, tabelą MIQE i metodyką.
  Podsumowanie: liczby i tabela najlepszych par (kliknięcie otwiera gen),
  kontrole RNA / gDNA / SNP jako znaczniki. Gen: liczby, uwagi i zakładki
  „Karta laboratoryjna | Wszystkie pary | Warianty” — kliknięcie pary pokazuje
  jej kartę. Zmiana strategii zostaje przy tym samym genie, przycisk „wstecz”
  w przeglądarce działa. Zapisywany jako `index.html` w folderze strategii
  i `raport_projektu.html` w folderze projektu; „Zbiorczy HTML” w programie
  zapisuje ten sam raport.
- **„Wersja programu” → „Strategia projektowania”:** pole „3. Strategia
  projektowania” z opisem, co mierzy para; nazwy strategii „Pan-izoformowa —
  łączna ekspresja genu” i „Wariant główny — MANE Select, starter na złączu E-E”
  (bez „Wersja 1”), „Kryterium strategii” w raportach. Starsze wyniki dostają
  nową nazwę automatycznie.
- **Ucięte teksty:** napisy zawijają się do miejsca, które faktycznie dostały
  (z uwzględnieniem skalowania Windows 125/150 % — wcześniej szerokość zawijania
  była mnożona przez skalowanie drugi raz). Tabela par w „Wynikach” jako
  zwarte wiersze (sekwencje + jedna linia szczegółów), zawijające kafelki,
  legenda w liniach, stopka z linkami zawsze widocznymi. Sprawdzone
  automatycznie: wszystkie strony, PL i EN, 100 % i 125 %, minimalne i domyślne
  okno — żaden napis nie jest ucięty.

## 1.15.4 — 2026-11-19
- Wąski pasek: zamiast przycisku języka — sam wskaźnik bieżącego języka
  (globus + kod, bez klikania). Przełącznik EN | PL jest w rozwiniętym menu,
  które otwiera się po najechaniu.

## 1.15.3 — 2026-11-19
- **Poprawka: menu nie reagowało, gdy okno programu nie było aktywne** (np. po
  starcie, przed pierwszym kliknięciem). W Windows położenie kursora i okno pod
  nim są teraz odczytywane bezpośrednio z systemu (GetCursorPos,
  WindowFromPoint), a menu jest pokazywane funkcją SetWindowPos z flagą „nie
  aktywuj” — działa bez klikania w program i nie odbiera mu aktywności.

## 1.15.2 — 2026-11-19
- **Poprawka: pusty ekran po zmianie języka (Windows).** Strony leżały w ramce
  CustomTkinter, która ma własne płótno tła; strona schowana pod spód mogła
  trafić także pod to płótno, a w Windows ponowne wysunięcie nie zawsze
  działało. Teraz strony są w osobnym, zwykłym kontenerze i NIE zależą od
  kolejności warstw: widoczna strona stoi w kontenerze, pozostałe są odsunięte
  poza jego krawędź (pełny rozmiar, bez przeliczania). Zmiana strony to tylko
  przesunięcie.
- Zmiana języka zachowuje cały formularz „Projektowanie”: nazwę projektu, geny,
  wersje, profil, amplikon, warunki reakcji, SNP / sondę i pozostałe opcje.
- Zmiana języka zachowuje wybrany projekt w polu „Projekt” strony wyników
  (wcześniej pokazywało „— brak projektów —”, i to bez tłumaczenia).

## 1.15.1 — 2026-11-19
- Poprawka: po zmianie języka program przeskakiwał na stronę „Projektowanie”
  (Windows). Okna stron powstają w Windows dopiero przy pierwszym wyświetleniu,
  więc wcześniejsze wysunięcie bieżącej strony na wierzch nie działało. Teraz
  kolejność stron jest ustalana po utworzeniu ich okien, a bieżąca strona jest
  ponownie wysuwana po zniknięciu ekranu ładowania i po każdej stronie
  zbudowanej w tle.

## 1.15.0 — 2026-11-19
- **Menu reaguje od razu i niezawodnie:** zamiast zdarzeń ruchu myszy (które
  Windows nie zawsze przekazuje — np. zaraz po starcie albo po przełączeniu
  okien) program co 70 ms sprawdza, nad czym jest kursor. Kursor nad paskiem
  → menu otwiera się po ok. 0,14 s, nawet bez ruszania myszą; kursor poza
  menu → menu chowa się po ok. 0,2 s. Gdy nad programem leży inne okno, menu
  się nie otwiera.
- Menu zostaje otwarte po wyborze strony, dopóki kursor jest nad nim (jak menu
  na stronach internetowych).
- **Zmiana strony i otwieranie wyników pod zasłoną:** obszar kart (bez menu)
  zasłania ekran „Wczytywanie…”; strona zmienia się dopiero pod zasłoną,
  a zasłona znika, gdy karty są przeliczone (zwykle 0,25–0,6 s, najdłużej
  2,5 s). Kliknięcie innej strony w trakcie zostaje wykonane po zasłonie.

## 1.14.6 — 2026-11-19
- **Poprawka: ekran ładowania kręcił się bez końca (Windows).** Program czekał
  na moment bez odrysowywania okna, a przy podwójnym buforowaniu Windows
  odświeża okno bez przerwy — ten moment nie nadchodził, a limit czasu nie
  działał. Teraz liczą się tylko zmiany układu w oknie programu (bez rysowania,
  bez okna menu i samego ekranu ładowania), a ekran znika najpóźniej 4 s po
  zakończeniu przebudowy.

## 1.14.5 — 2026-11-19
- **Szybsza zmiana języka** (pomiar: przebudowa 2,3 s → 1,35 s, całość
  3,4 s → 2,1 s):
  - wyniki projektu wczytywane raz (wcześniej dwa razy, a karta genu rysowana
    trzy razy),
  - strony statyczne („O programie”, „Polityka prywatności”) budują się w tle
    po zniknięciu ekranu ładowania, niewidocznie pod bieżącą stroną; wejście na
    nie wcześniej buduje je od razu,
  - krótszy zapas czasu przed i po przebudowie.

## 1.14.4 — 2026-11-19
- Ekran ładowania przy zmianie języka znika dopiero, gdy okno się „uspokoi”:
  przez 0,35 s żaden element nie zmienia rozmiaru ani nie jest odrysowywany,
  a kolejka zdarzeń jest pusta (wcześniej stały czas 0,3 s — w Windows za
  krótki, strony rysowały się już po zniknięciu ekranu). Najdłużej 10 s.

## 1.14.3 — 2026-11-19
- **Zmiana języka we właściwej kolejności:** po kliknięciu języka najpierw
  pojawia się ekran ładowania (znak programu, kręcące się kółko, „Wczytywanie…”)
  jako OSOBNE okno dokładnie nad oknem programu; przebudowa rusza dopiero, gdy
  jest on narysowany, i nie może go przykryć. Kółko kręci się w trakcie
  przebudowy, a ekran znika dopiero, gdy okno programu i menu są gotowe.

## 1.14.2 — 2026-11-19
- Menu bez strzałki: najechanie kursorem na pasek rozwija menu, zjechanie
  z rozwiniętego menu je chowa, wybór strony je zamyka.

## 1.14.1 — 2026-11-19
- **Poprawka: nieskończone ładowanie przy zmianie języka (Windows).** Przyczyną
  było okno CTkToplevel z CustomTkinter, które przy tworzeniu chowa się
  i wywołuje update() (zmiana koloru paska tytułu) — przy podwójnym buforowaniu
  okna pętla rysowania nie wracała. Menu jest teraz zwykłym oknem Tk; dla okien
  dialogowych ta manipulacja jest wyłączona, a ciemny pasek tytułu program
  ustawia sam (bez update()).
- **Poprawka: strzałka menu nie działała (Windows).** Okno menu jest pokazywane
  poza ekranem po odsłonięciu programu i podnoszone nad okno przy wysunięciu.
- Przebudowa okna odporna na błędy: zasłona „Wczytywanie…” zawsze znika,
  a ewentualny błąd jest pokazywany w komunikacie.
- Brakujące tłumaczenia w podsumowaniu stanu danych.

## 1.14.0 — 2026-11-19
- **Menu narysowane z góry:** rozwinięte menu to osobne okno bez ramki, zbudowane
  i narysowane przy starcie i trzymane poza ekranem. Wysunięcie menu to tylko
  przesunięcie gotowego okna — bez rysowania elementów i bez przeskoków.
  Wysokość menu nadąża za oknem programu (przeliczenie odbywa się poza ekranem).
- **Przełącznik języka bez migania:** wąski pasek ma na stałe globus, a menu na
  stałe pigułkę EN / PL — przy otwieraniu i zamykaniu menu nic nie jest
  podmieniane ani tworzone od nowa.
- Kolory pozycji menu zmieniają się tylko, gdy stan naprawdę się zmienia
  (wcześniej każda zmiana strony przerysowywała wszystkie pozycje).
- Windows: kliknięcie w menu nie przejmuje aktywności okna (pasek tytułu nie
  miga).

## 1.13.0 — 2026-11-19
- **Menu wysuwane jak na stronach internetowych:** na stałe widoczny jest tylko
  wąski pasek ikon (88 px) — treść obok ma stałą szerokość i nigdy się nie
  przelicza ani nie przerysowuje przy otwieraniu menu. Po najechaniu na pasek
  menu rozwija się NAD treścią (nakładka), a po zjechaniu z niego chowa się
  samo (po ok. 0,2 s). Wybór strony zamyka menu. Domyślnie menu jest zwinięte.

## 1.12.0 — 2026-11-18
- **Wybór organizmu** (strona „Dane i bazy”, `hf_organisms.py`): lista
  15 popularnych gatunków albo dowolna nazwa łacińska / taxid. Program znajduje
  genom referencyjny RefSeq z adnotacją transkryptów (NCBI Datasets, zapasowo
  E-utilities) i sprawdza, że pliki są na serwerze NCBI. Organizmy bez takiego
  genomu są odrzucane z wyjaśnieniem.
- **Dane per organizm:** każdy organizm ma własny folder
  (`dane/organizmy/<gatunek_genom>`; człowiek — jak dotąd `dane/`), własny
  indeks i bazy BLAST; ścieżki są zapamiętywane osobno dla każdego organizmu.
  Indeks innego organizmu jest wykrywany w „Stanie danych”.
- **Wariant główny:** MANE Select (człowiek) → RefSeq Select (człowiek, mysz) →
  heurystyka; przy heurystyce i przy transkrypcie przewidywanym (XM_) raport
  pokazuje ostrzeżenie. Karta organizmu mówi, jaka podstawa wyboru obowiązuje.
- **SNP per gatunek:** gdy Ensembl nie ma danych o wariantach dla gatunku,
  status „nie sprawdzono (brak danych o wariantach dla gatunku)”.
- Organizm w projekcie: projekt utworzony dla innego organizmu nie zostanie
  przeliczony z danymi bieżącego organizmu (komunikat z instrukcją).
- Organizm w pasku strony „Projektowanie”, w raportach i tabeli MIQE.

## 1.11.0 — 2026-11-18
- **SNP w miejscach wiązania starterów** (Ensembl REST / dbSNP, `hf_assay.py`):
  startery mapowane na genom przez transkrypty Ensembl; warianty o MAF ≥ 1 %
  w ostatnich 5 nt końca 3′ wykluczają rekomendację, dalej od końca 3′ —
  ostrzeżenie (Lefever 2013). Wymaga internetu; bez sieci status „nie
  sprawdzono”. Opcja na stronie „Projektowanie” i `--no-snp`, `--snp-maf`.
- **Struktura amplikonu** w temperaturze przyłączania (ViennaRNA, parametry DNA):
  ΔG i odsetek sparowanych zasad w miejscach wiązania (Bustin & Huggett 2017).
- **Krzywa topnienia (przybliżenie):** domeny GC ≥ 50 bp, ΔTm ≈ 0,41 °C/1 % GC
  (Marmur & Doty 1962); ΔTm ≥ 10 °C = ryzyko dwóch pików; link do uMELT.
- **Sonda hydrolizująca (TaqMan)**, opcjonalnie: Primer3 internal oligo,
  Tm o 7–11 °C wyższa od starterów, bez G na końcu 5′ (`--probe`).
- **Tabela MIQE:** `miqe_startery.xlsx` / `.tsv` (najlepsza para każdego genu)
  i sekcja w raporcie zbiorczym.
- Raporty HTML/PDF, karta w oknie i plik TSV pokazują nowe kontrole i sekwencję
  amplikonu; kolumna SNP w tabeli par. Opis metody na stronie „O programie”
  uzupełniony (16 kroków, 21 źródeł).
- Poprawka: raporty HTML/PDF nie generowały się w Pythonie starszym niż 3.12
  (WSL z Ubuntu 22.04) — błąd składni z wersji 1.5.0.
- Krótsza stopka PDF (nie nachodzi na numer strony).

## 1.10.0 — 2026-11-18
- **„O programie”: opis metody.** Jedenaście kroków projektowania (sekwencje
  i warianty, wybór transkryptu, region docelowy, Primer3, ochrona przed gDNA,
  struktury w warunkach reakcji, dostępność matrycy, specyficzność, off-target,
  ranking, walidacja) z numerami źródeł, sekcja „Czego program nie sprawdza”
  i pełna lista 17 źródeł. Po polsku i po angielsku (`hf_methods.py`).

## 1.9.0 — 2026-11-18
- **Ekran startowy jak w GyraCore:** znak programu, nazwa, wersja i pasek
  ładowania z opisem etapu (przygotowanie okna, kontrola środowiska, kontrola
  danych). Okno programu pojawia się dopiero, gdy wszystko jest zbudowane,
  narysowane (w Windows w ukryciu, jako przezroczyste) i sprawdzone.
  Najdłużej 45 s — potem okno pokazuje się mimo trwającej kontroli.
- **Pasek boczny:** ta sama ikona programu w obu stanach; strzałka zwijania
  stoi pod ikoną, pod linią i nad pierwszą pozycją menu — w obu stanach w tym
  samym miejscu. Zwinięty pasek ma 88 px (kolumna ikon na środku).

## 1.8.1 — 2026-11-18
- Poprawka: zmiana języka przy zwiniętym menu zawieszała okno na ekranie
  „Wczytywanie…” (Windows). Przebudowa okna rusza teraz dopiero po obsłudze
  kliknięcia i nie czeka w pętli zdarzeń; kolejne kliknięcia w trakcie
  przebudowy są ignorowane.
- Pasek boczny zwija się i rozwija jednym krokiem (bez klatek animacji, które
  przy rysowaniu w Windows dawały szarpanie i miganie).

## 1.8.0 — 2026-11-18
- **Nowa budowa paska bocznego (jak w Operze):** treść paska ma zawsze pełną
  szerokość, a zwijanie tylko ją przycina. Ikony stoją w jednej kolumnie i nie
  zmieniają położenia — napisy chowają się za krawędzią, bez podmiany na
  „zmniejszoną” wersję. Przycisk „Zwiń menu” jest pozycją w tej samej kolumnie.
  Wybrana strona i braki są zaznaczone kafelkiem ikony (fiolet / czerwień).
- **Zmiana strony bez przebudowy:** wszystkie strony są zbudowane przy starcie
  i leżą w jednym miejscu; zmiana strony tylko wysuwa wybraną na wierzch
  (bez przeliczania i rysowania kart od nowa).
- **Windows:** podwójne buforowanie rysowania całego okna (WS_EX_COMPOSITED);
  wyłączenie zmienną środowiskową `HF_NO_COMPOSITED=1`. Usunięto wstrzymywanie
  rysowania i animację na zrzucie ekranu z wersji 1.7.1.
- Szerokości paska uwzględniają skalowanie ekranu Windows (125 %, 150 %).
- Zasłona „Wczytywanie…” zostaje tylko przy zmianie języka (przebudowa okna)
  i przykrywa wtedy całe okno.

## 1.7.1 — 2026-11-18
- **Windows: zmiana strony bez migania.** Na czas przebudowy rysowanie okna
  jest wstrzymane (WM_SETREDRAW); okno pokazuje poprzedni widok, a nowa
  strona pojawia się w całości, jednym odświeżeniem. Dotyczy zmiany strony,
  otwarcia projektu, wyboru genu i zmiany języka. Okno przy starcie pojawia
  się dopiero po narysowaniu.
- **Windows: płynne zwijanie paska.** Animacja działa na obrazie okna
  (przesuwanie i rozciąganie jednego obrazu zamiast przeliczania kart w każdej
  klatce); prawdziwy układ podmienia się raz, na końcu.
- Poprawka błędu „missing 1 required positional argument: '_e'” (Python 3.14).

## 1.7.0 — 2026-11-18
- **Nowy przełącznik języka** w stylu GyraCore: pigułka z globusem i kodami
  EN / PL, wybrany język na fioletowym tle. W zwiniętym pasku: globus z kodem.
- **Strony pojawiają się gotowe:** przy zmianie strony, otwarciu projektu,
  wyborze genu, zmianie języka i przy starcie obszar kart jest zasłonięty do
  czasu pełnego narysowania (bez migania i doczytywania elementów). Gdy
  wczytywanie trwa dłużej niż ok. 0,2 s, pojawia się kółko „Wczytywanie…”.

## 1.6.0 — 2026-11-18
- **Płynne zwijanie paska bocznego:** pasek zmienia szerokość w animacji
  (ok. 0,2 s), a prawa część przesuwa się razem z nim i dopasowuje szerokość
  jeden raz na końcu, więc okno nie miga.
- **Okno postępu operacji na danych:** pobieranie danych i budowa indeksu
  lub baz BLAST otwiera okno z paskiem postępu, opisem kroku, czasem i
  przyciskiem „Przerwij”. Do końca operacji reszta programu jest zablokowana.
- Podgląd projektu na stronie „Projektowanie”: data utworzenia i ostatniej
  modyfikacji.

## 1.5.0 — 2026-11-18
- **Dwie wersje językowe: polska i angielska.** Przełącznik PL | EN na dole
  paska bocznego (w zwiniętym pasku przycisk z kodem języka). Zmiana działa od
  razu i jest zapamiętywana. Tłumaczone są: okno programu, komunikaty, log
  obliczeń, raporty HTML i PDF (także metodyka i źródła) oraz dokumenty prawne.
- Raporty zapisane wcześniej po polsku wyświetlają się i eksportują w bieżącym
  języku (poza metodyką starszych przebiegów, która zostaje po polsku).
- Stopka: „twórca programu nie ponosi odpowiedzialności” (zamiast „program”);
  ta sama informacja w stopce raportów HTML i PDF.
- Nowe dokumenty: `PRIVACY_POLICY.md`, `DISCLAIMER.md` (wersje angielskie).
- Plik Excel pozostaje po polsku.

## 1.4.0 — 2026-11-18
- **Zwijany pasek boczny:** strzałka przy nazwie programu zwija menu do wąskiego
  paska (miniatura ikony programu, ikony stron, kropka statusu), więcej miejsca
  na karty. Po najechaniu na ikonę pojawia się nazwa strony. Stan zwinięcia
  jest zapamiętywany. Czerwone oznaczenia braków działają w obu widokach.
- Ikony stron w menu (także w widoku rozwiniętym).

## 1.3.0 — 2026-11-18
- **Status w pasku bocznym:** tylko „Gotowy do pracy”, „Tryb podglądowy” albo
  „Brakuje elementów”. Przy brakach strona, której dotyczą („Środowisko” lub
  „Dane i bazy”), ma czerwony kafelek w menu, a ramka statusu jest czerwona.
- **Stopka** z informacją o wynikach in silico i linkami: „Polityka prywatności”,
  „Wyłączenie odpowiedzialności” (nowy dokument `WYLACZENIE_ODPOWIEDZIALNOSCI.md`).
- **Wyniki i podgląd:** lista projektów zawiera same nazwy; pod nią karta projektu
  (wersje, liczba genów, daty, wersja programu, ustawienia, folder) z akcjami.
- **Usuwanie projektu** (z potwierdzeniem; tylko projekty w folderze projektów).
- Kopiowanie sekwencji potwierdza krótki komunikat w rogu okna.

## 1.2.0 — 2026-11-18
- **Obie wersje naraz:** na stronie „Projektowanie” można zaznaczyć wersję
  pan-izoformową i wariant główny jednocześnie. Każda wersja ma w projekcie
  własny podfolder (`pan-izoformowa/`, `wariant-glowny/`) z raportami.
  Dodanie drugiej wersji do istniejącego projektu przelicza w niej wszystkie
  geny projektu. W „Wynikach i podglądzie” przełącznik wersji.
- **Stan danych sprawdzany raz, przy starcie programu.** Wyniki kontroli baz BLAST
  i indeksu są zapamiętywane i odświeżane tylko wtedy, gdy zmienią się pliki;
  odświeżanie nie powoduje migania karty. Szybsza kontrola akcesji w bazach.
- Przy indeksie bez struktury egzonów przycisk **Dodaj egzony (GFF)**.
- Strona „Wyniki i podgląd”: nagłówek w dwóch wierszach (wcześniej część
  przycisków nie mieściła się na ekranie).

## 1.1.0 — 2026-11-17
- **Projekty:** nazwa projektu, lista zapisanych projektów, dopisywanie genów
  do istniejącego projektu (z przeliczeniem wszystkich genów lub tylko nowych).
- **Struktura egzonów z adnotacji genomu (GFF RefSeq)**, gdy pliki GenBank RNA
  jej nie zawierają; „Stan danych” pokazuje pokrycie egzonami.
- „Stan danych” na stronie „Dane i bazy” — co faktycznie jest na dysku.
- Okno w Windows (`py main.py`), obliczenia w WSL; „Przygotuj WSL” jednym przyciskiem.
- Tylko ciemny motyw: okno, raporty HTML i PDF.
- Polityka prywatności (strona w programie i `POLITYKA_PRYWATNOSCI.md`).
- Poprawki: układ strony „Projektowanie” przy długim logu, budowa bazy BLAST
  w Pythonie 3.12, skrypty uruchamiane w WSL bez powłoki.

## 1.0.0 — 2026-11-16
- Pierwsza wersja: wersja pan-izoformowa i wariant główny (MANE Select),
  kontrola środowiska, dane lokalne / NCBI, raporty HTML, PDF i Excel.
