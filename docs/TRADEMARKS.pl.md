# Znaki GyraCore — zasady używania

Wersja angielska: `TRADEMARKS.md`.

## Których znaków to dotyczy

„Znaki GyraCore” to:

- nazwa **GyraCore™**;
- nazwy wszystkich programów z rodziny GyraCore, czyli każda nazwa zaczynająca się od
  „GyraCore” (np. **GyraCore Primer Design™**), także w skróconej lub innej pisowni
  (np. „Gyra Core”, „GyraCore SD”);
- **logo GyraCore** oraz logo i ikony **każdego** programu z tej rodziny — zarówno
  znak główny, jak i znaki zrobione pod konkretny program — m.in. pliki
  `assets/primer_design_icon*` (PNG, ICO, SVG) i ich wygląd (rysunek helisy
  i strzałek na fioletowym tle);
- oznaczenia stron i raportów („GyraCore Primer Design”, znak w nagłówku raportów).

Znaki należą do autora programu, występującego pod nazwą GyraCore. Nie są
zarejestrowane — znak ™ oznacza, że są używane jako oznaczenie tych programów.

## Licencja programu a znaki

Kod programu jest udostępniony na licencji GNU GPL v3.0 lub późniejszej (`LICENSE`).
Licencja GPL **nie daje praw do znaków** — zgodnie z jej punktem 7(e) prawa do nazw
i znaków GyraCore nie są nią udzielane; ten warunek dodatkowy jest zapisany w pliku
`NOTICE` w katalogu głównym. **Pliki logo i ikon programu nie są objęte licencją
GPL**; dołączono je do programu wyłącznie do używania w kopiach zgodnych z poniższymi
zasadami. Pozostała grafika interfejsu (ikony pozycji menu w `assets/nav/`) jest
częścią programu i podlega GPL.

Licencja GPL pozwala specjalistom czytać kod, poprawiać go i rozwijać — pod warunkiem,
że zmienioną wersję rozpowszechnia się z kodem źródłowym na tej samej licencji.
Zastrzeżenie dotyczy wyłącznie **nazwy i logo**: po zmianach program ma być
rozpoznawalny jako czyjaś inna wersja, a nie jako oryginał.

## Co wolno bez pytania

- Rozpowszechniać **niezmieniony** program (np. z oficjalnego repozytorium) pod jego
  nazwą i z jego logo.
- Pisać o programie zgodnie z prawdą: w publikacjach, metodach, recenzjach, kursach,
  na stronach i w porównaniach (np. „startery zaprojektowano w GyraCore Primer Design
  4.6.4”).
- Informować, że własna wersja **powstała na podstawie** programu, np. „oparty na
  GyraCore Primer Design” — o ile z tekstu jasno wynika, że to inny program.
- Używać logo przy cytowaniu lub opisywaniu oryginalnego programu, bez zmian w logo.

## Czego nie wolno bez zgody właściciela

- Nazywać **zmienionej wersji** (forka) „GyraCore” ani nazwą zaczynającą się od
  „GyraCore”, ani nazwą łudząco podobną.
- Używać logo i ikon GyraCore (głównych ani tych zrobionych pod konkretny program)
  w zmienionej wersji. Przed rozpowszechnieniem zmienionej wersji zmień nazwę programu,
  okna, raportów i plików uruchamialnych oraz zastąp logo i ikony własnymi.
- Sugerować, że zmieniona wersja, usługa, produkt lub firma jest oficjalna,
  zatwierdzona, wspierana albo sprawdzona przez GyraCore.
- Używać znaków GyraCore w nazwach innych programów, usług, domen, kont w mediach
  społecznościowych ani w reklamie, jeśli może to wprowadzać w błąd co do pochodzenia.
- Zmieniać logo (kolory, kształt) i używać go jako znaku własnego produktu.

## Informacja o autorach w zmienionych wersjach

Licencja GPL wymaga zachowania informacji o autorach i licencji. Zmieniona wersja powinna
zachować nagłówki plików i plik `LICENSE` oraz może podawać: „Oparty na GyraCore Primer
Design (© GyraCore, GPL-3.0-or-later)”. Taka informacja nie narusza tych zasad.

## Co zmienić w forku (lista do odhaczenia)

1. `gyracore_primer/version.py` — `APP_NAME` (nazwa w oknie, raportach i stopce).
2. Nazwa pakietu `gyracore_primer/` i skrypty w `scripts/`.
3. `assets/primer_design_icon.*` — własne ikony (okno, pasek zadań, instalator).
4. Nagłówek i stopka raportów (`gyracore_primer/report.py`), `CITATION.cff`, `README.md` i `README.pl.md`.
5. Zostaw `LICENSE`, nagłówki SPDX w plikach i informację, na czym wersja jest oparta.

## Znaki towarowe innych firm

Program wymienia formaty oznaczeń, barwniki i narzędzia należące do innych firm. Nazwy
te są używane **opisowo** — żeby powiedzieć, co program liczy albo z czym wynik jest
zgodny — a nie jako oznaczenie pochodzenia tego programu. Program nie jest powiązany
z żadną z tych firm, nie jest przez nie sponsorowany ani zatwierdzony.

| Nazwa | Właściciel (wedle wiedzy autora) |
|---|---|
| TaqMan | Roche Molecular Systems, Inc. |
| SYBR | Thermo Fisher Scientific (Molecular Probes) |
| EvaGreen | Biotium, Inc. |
| ZEN, TAO | Integrated DNA Technologies, Inc. |
| MGB (sondy z grupą wiążącą mniejszy rowek) | Thermo Fisher Scientific / Applied Biosystems |
| Primer Express | Applied Biosystems (Thermo Fisher Scientific) |
| LCGreen | BioFire Diagnostics, LLC |
| Gibson Assembly | New England Biolabs, Inc. |
| In-Fusion | Takara Bio Inc. |
| BLAST | National Library of Medicine (NCBI) |
| Excel, Windows | Microsoft Corporation |
| Linux | Linus Torvalds |

Każdy znak należy do swojego właściciela, także tam, gdzie nie postawiono przy nim
symbolu ™ ani ®. Jeśli właściciel uzna któreś użycie swojej nazwy za niewłaściwe,
wystarczy zgłoszenie w repozytorium programu — sprawa zostanie rozpatrzona, a jeśli
zastrzeżenie jest uzasadnione, opis poprawiony w kolejnej wersji.

## Kontakt

O zgodę na inne użycie znaków zapytaj właściciela przez repozytorium programu
(zgłoszenie w zakładce Issues).

Te zasady nie ograniczają praw, które daje licencja GPL do kodu programu, ani używania
dozwolonego przez prawo (np. prawa cytatu). Nie stanowią porady prawnej.

Znaki nie są zarejestrowane w urzędzie patentowym — rejestracja to osobna sprawa i daje
mocniejszą ochronę. Niezależnie od niej używanie cudzego oznaczenia w sposób wprowadzający
w błąd co do pochodzenia programu jest zakazane przez przepisy o zwalczaniu nieuczciwej
konkurencji.
