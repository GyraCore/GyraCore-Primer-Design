# Polityka prywatności — GyraCore Primer Design

Wersja polityki: 2.1 · obowiązuje od 8 grudnia 2026 r. (program w wersji 4.5.3
i nowszych, do czasu zmiany tej polityki). Każda zmiana polityki jest opisana
w `CHANGELOG.md`.

## 1. Zasada ogólna
GyraCore Primer Design działa **lokalnie** na Twoim komputerze (Windows
lub Linux). Program nie ma konta użytkownika, nie wysyła statystyk użycia,
telemetrii ani raportów o błędach i nie zawiera reklam ani narzędzi śledzących.

## 2. Jakie dane przetwarza program
- **Symbole genów, Gene ID i akcesje wariantów** wpisane przez Ciebie.
- **Ustawienia projektowania** (warunki reakcji, profil, wersja programu).
- **Dane referencyjne** wybranego organizmu, pobrane z NCBI RefSeq albo Ensembl
  lub wskazane z własnych plików (sekwencje transkryptów, adnotacja genomu,
  bazy BLAST).
- **Wyniki** (startery, raporty HTML, arkusze Excel oraz analizy narzędzi dodatkowych
  w plikach `.gcres.json`), zapisywane w folderze projektów.

Program nie jest przeznaczony do danych pacjentów ani innych danych osobowych.
Nie wpisuj ich do nazw projektów ani list genów.

**Dane osobowe i RODO.** Twórca programu nie zbiera żadnych danych osobowych
użytkowników, nie prowadzi ich zbioru i nie ma do nich dostępu — nie jest więc
ich administratorem w rozumieniu RODO. Wszystko, co wpiszesz do programu, zostaje
na Twoim komputerze. Jeżeli mimo powyższego zalecenia umieścisz w projekcie dane
osobowe (np. w nazwie projektu), administratorem tych danych jesteś Ty albo Twoja
instytucja.

## 3. Co i kiedy wysyłane jest poza komputer
| Kiedy | Dokąd | Co jest wysyłane |
|---|---|---|
| Dodanie organizmu (wyszukanie genomu po nazwie albo taxid) | NCBI Datasets i E-utilities (api.ncbi.nlm.nih.gov, eutils.ncbi.nlm.nih.gov) albo Ensembl (rest.ensembl.org) | wpisana nazwa organizmu albo taxid i nazwa programu (`tool=GyraCorePrimerDesign`) — **bez adresu e-mail i bez klucza API** |
| „Pobierz dane…” | serwer FTP/HTTPS NCBI (ftp.ncbi.nlm.nih.gov) albo Ensembl | zwykłe żądania pobrania plików (bez danych o genach) |
| Kontrola SNP w miejscach wiązania i narzędzie SNP | Ensembl REST (rest.ensembl.org) | numer rs albo symbol genu |
| Instalacja pakietów | PyPI (pypi.org) i repozytoria Ubuntu | zwykłe żądania pobrania pakietów |
| Pobranie BLAST+ („Środowisko” → „Pobierz BLAST+”) | serwer NCBI (ftp.ncbi.nlm.nih.gov) | zwykłe żądanie pobrania paczki programu |
| Sprawdzanie aktualizacji (raz dziennie przy starcie i przyciskiem w „O programie”) | serwer repozytorium, z którego pochodzi ta kopia (np. raw.githubusercontent.com) | zwykłe żądanie pobrania pliku z numerem wersji i historii zmian — bez danych o genach i bez identyfikatora użytkownika; można to wyłączyć w „O programie” |
| Aktualizacja programu (`git pull`, po Twojej zgodzie) | GitHub | zgodnie z polityką GitHub |
| Kliknięcie odnośnika w programie (PrimerBank, qPrimerDB, strona wydań) | przeglądarka domyślna i wskazana strona | sam adres strony — program nie dołącza do niego żadnych danych o Tobie ani o genach; dalej obowiązuje polityka prywatności tej strony |

Kontrola specyficzności (BLAST) i całe projektowanie odbywają się **lokalnie**
— sekwencje starterów nie są nigdzie wysyłane. Startery projektowane są
wyłącznie na danych pobranych wcześniej na dysk, więc w czasie samego
projektowania program nie łączy się z internetem (poza opcjonalną kontrolą SNP
w Ensembl, którą można wyłączyć).

Program **nie prosi o adres e-mail ani o klucz API NCBI** i nigdzie ich nie
wysyła. Serwerom NCBI przedstawia się samą nazwą programu.

Program nie prosi o pieniądze. Nie ma przycisku do wpłat, nie obsługuje
płatności i nie ma konta w żadnym serwisie płatniczym.

Przetwarzanie danych przez NCBI, Ensembl, PyPI, Ubuntu i GitHub podlega ich
własnym politykom prywatności.

## 4. Co program zapisuje na dysku
- **Ustawienia:** `~/.config/gyracore_primer/settings.json` (w Windows:
  `C:\Users\<użytkownik>\.config\gyracore_primer\settings.json`) — ścieżki do
  danych i baz, lista dodanych organizmów, ostatnia lista genów, parametry, nazwa
  projektu, język. Żadnych danych kontaktowych: adres e-mail i klucz API NCBI,
  zapisywane przez wersje do 3.28.0, program usuwa z tego pliku przy pierwszym
  uruchomieniu wersji 4.0.0.
- **Projekty i wyniki:** folder projektów — w wersji zainstalowanej z pakietu
  `%LOCALAPPDATA%\GyraCore Primer Design\results` (Windows) albo
  `~/.local/share/gyracore-primer-design/results` (Linux), a w kopii
  z repozytorium `results/` w folderze programu.
- **Dane referencyjne:** folder danych (`data/` obok folderu projektów).

Program nie zapisuje haseł. W Windows instalacja pakietów nie wymaga uprawnień
administratora. W Linuksie hasło sudo jest przekazywane
wyłącznie do polecenia `sudo` i nie jest nigdzie zapisywane.

## 5. Twoja kontrola nad danymi
- Usunięcie ustawień: skasuj folder `~/.config/gyracore_primer`.
- Usunięcie projektów: w „Wynikach i podglądzie” użyj **Usuń projekt** albo skasuj
  podfolder projektu.
- Usunięcie danych referencyjnych: skasuj folder `data/` albo pojedyncze wydanie
  w oknie „Moje organizmy” („Usuń dane”).
- Praca bez połączenia z siecią: po pobraniu danych organizmu program liczy
  wyłącznie z dysku. Do sieci sięgają wtedy jeszcze tylko dwie rzeczy, obie
  wyłączalne: kontrola SNP w miejscach wiązania starterów („Projektowanie” →
  „5. Parametry”) i codzienne sprawdzanie wersji („O programie” → „Aktualizacje”).

## 6. Kod źródłowy i licencja
Program jest wolnym oprogramowaniem na licencji GNU GPL v3.0 lub późniejszej
(plik `LICENSE`); kod źródłowy jest rozpowszechniany razem z programem i dostępny
w jego repozytorium. Zastrzeżenie nazwy i logo opisuje plik `NOTICE`
i `docs/TRADEMARKS.pl.md`.

## 7. Kontakt
Pytania dotyczące programu i tej polityki kieruj przez repozytorium programu
(zgłoszenie w zakładce Issues).
