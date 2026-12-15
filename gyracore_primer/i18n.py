# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/i18n.py — the language of the program (Polish / English).

  LANG     — the current language: "pl" or "en"
  L(pl,en) — a text in the current language (for texts assembled in the code)
  tr(s)    — the translation of a ready Polish text: a dictionary of exact
             texts, then patterns with numbers/names, then translation piece by
             piece (sentences separated by "; ", lines). Used automatically by
             the program window for every label.
Polish is the source language; an untranslated text stays Polish, and in check
mode (HF_I18N_DEBUG=1) it lands in the MISSING list.
"""

import os
import re

LANG = "pl"
LANGS = ("pl", "en")
MISSING = set()
_DEBUG = os.environ.get("HF_I18N_DEBUG") == "1"
_PL_CHARS = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
#: common Polish words without diacritics — without this list "Pobierz ⤓"
#: stayed Polish in the English window and nothing reported it
_PL_WORDS = re.compile(
    r"\b(?:pobierz|pobieranie|zapisz|zapisano|wczytaj|wczytano|otworz|usun|dodaj|anuluj|"
    r"zamknij|wybierz|sprawdz|policz|przelicz|uruchom|projekt|projekty|projektu|wynik|"
    r"wyniki|dane|plik|pliki|brak|nowy|nowa|tak|nie|sekwencja|startery|narzedzie)\b",
    re.IGNORECASE)


def _tag_lang(tag: str) -> str:
    """The language alone from the system setting: "pl_PL.UTF-8" → "pl". The
    region is ignored — "en_PL" is an English Windows in Poland, not a Polish
    program."""
    first = re.split(r"[:,;]", tag.strip(), maxsplit=1)[0]   # LANGUAGE is sometimes a list, "pl:en"
    return re.split(r"[_\-.@]", first, maxsplit=1)[0].lower()


def system_lang() -> str:
    """The system language — used on the first run, before the user picks
    anything. Polish for a Polish setting, English otherwise: the program is
    bilingual, and English is understood by more people."""
    tags = [os.environ.get(v, "") for v in
            ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE")]
    for get in ("getlocale", "getdefaultlocale"):
        try:
            import locale
            got = getattr(locale, get)()
            if got and got[0]:
                tags.append(got[0])
        except (ImportError, ValueError, TypeError, AttributeError):
            pass
    if not any(tags) and os.name == "nt":            # Windows bez zmiennych LANG
        try:
            import ctypes
            if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x15:
                return "pl"                          # LANG_POLISH
        except Exception:                            # noqa: BLE001
            pass
    return "pl" if any(_tag_lang(t) in ("pl", "pol", "polish", "polski")
                       for t in tags if t) else "en"


def set_lang(lang: str) -> None:
    global LANG
    LANG = lang if lang in LANGS else "pl"


def L(pl: str, en: str) -> str:
    return en if LANG == "en" else pl


# ══════════════════════════════════════════════════════════════════════════════
#  THE DICTIONARY: exact texts
# ══════════════════════════════════════════════════════════════════════════════
EN = {
    # ── pasek boczny, strony, stopka ──
    "Projektowanie": "Design",
    "Wyniki i podgląd": "Results & preview",
    "Dane i bazy": "Data & databases",
    "Środowisko": "Environment",
    "O programie": "About",
    "STATUS": "STATUS",
    "Sprawdzam…": "Checking…",
    "Gotowy do pracy": "Ready",
    "Tryb podglądowy": "Preview mode",
    "Brakuje elementów": "Items missing",
    "Polityka prywatności": "Privacy policy",
    "Wyłączenie odpowiedzialności": "Disclaimer",
    "Prywatność i zastrzeżenia": "Privacy & disclaimer",
    "Język": "Language",
    # ── projektowanie ──
    "Projektowanie starterów": "Primer design",
    "1. Projekt": "1. Project",
    "Nazwij nowy projekt albo wybierz istniejący, żeby dopisać do niego geny.":
        "Name a new project or choose an existing one to add genes to it.",
    "Folder projektów:": "Projects folder:",
    "Folder projektów": "Projects folder",
    "Przelicz wszystkie geny projektu (np. po zmianie ustawień)":
        "Recalculate all genes in the project (e.g. after changing settings)",
    "Tej nazwy nie da się zapisać jako folder — dodaj literę lub cyfrę.":
        "This name cannot be used as a folder — add a letter or a digit.",
    "Wpisz nazwę nowego projektu albo wybierz istniejący z listy.":
        "Enter a name for a new project or choose an existing one from the list.",
    "2. Geny": "2. Genes",
    "Jeden gen w linii: Gene ID lub symbol; opcjonalnie akcesja wariantu, np.  BRCA1 NM_007294. "
    "W istniejącym projekcie: geny do dopisania lub ponownego przeliczenia.":
        "One gene per line: Gene ID or symbol; optionally a variant accession, e.g.  BRCA1 "
        "NM_007294. In an existing project: genes to add or recalculate.",
    "Wczytaj z pliku…": "Load from file…",
    "Przykład": "Example",
    "Wyczyść": "Clear",
    "3. Wersja programu": "3. Program version",
    "Możesz zaznaczyć obie — każda wersja ma w projekcie własne wyniki i raporty.":
        "You can select both — each version has its own results and reports in the project.",
    "Pan-izoformowa": "Pan-isoform",
    "Wariant główny": "Main variant",
    "Wersja 1. Łączna ekspresja genu: produkt tej samej długości na KAŻDYM kodującym wariancie. "
    "Ochrona gDNA: złącze wspólne → startery w różnych egzonach.":
        "Version 1. Total gene expression: a product of the same length on EVERY coding variant. "
        "gDNA protection: shared junction → primers in different exons.",
    "MANE Select. Produkt TYLKO na wariancie głównym. Starter na złączu ekson–ekson obowiązkowo "
    "(≥ 12 nt 5′, 4–8 nt 3′).":
        "MANE Select. Product ONLY on the main variant. A primer on an exon–exon junction is "
        "mandatory (≥ 12 nt 5′, 4–8 nt 3′).",
    "4. Warunki reakcji": "4. Reaction conditions",
    "Wartości z karty mastermiksu — dimery i spinki liczone są w tych warunkach.":
        "Values from the master mix datasheet — dimers and hairpins are calculated for these "
        "conditions.",
    "Mg²⁺ [mM]": "Mg²⁺ [mM]",
    "Starter [nM]": "Primer [nM]",
    "dNTP [mM]": "dNTP [mM]",
    "K⁺/Na⁺ [mM]": "K⁺/Na⁺ [mM]",
    "Ta [°C]": "Ta [°C]",
    "5. Parametry": "5. Parameters",
    "Profil": "Profile",
    "restrykcyjny": "restrictive",
    "standard": "standard",
    "Amplikon min [bp]": "Amplicon min [bp]",
    "Amplikon max [bp]": "Amplicon max [bp]",
    "Par w raporcie": "Pairs in report",
    "Pomijaj warianty przewidywane (XM_/XR_)": "Skip predicted variants (XM_/XR_)",
    "Pokazuj tylko pary spełniające kryterium wersji":
        "Show only pairs meeting the version criterion",
    "▶  Projektuj startery": "▶  Design primers",
    "▶  Aktualizuj projekt": "▶  Update project",
    "▶  Przelicz cały projekt": "▶  Recalculate whole project",
    "Przerwij": "Stop",
    "Przebieg": "Log",
    "Gotowy.": "Ready.",
    "Gotowe.": "Done.",
    "Skopiowano do schowka.": "Copied to clipboard.",
    "Skopiowano do schowka": "Copied to clipboard",
    "Przerywam po bieżącym kroku…": "Stopping after the current step…",
    "Błąd — zobacz przebieg": "Error — see the log",
    "Środowisko sprawdzone — wszystkie narzędzia i dane są na miejscu.":
        "Environment checked — all tools and data are in place.",
    "Sprawdzam środowisko…": "Checking environment…",
    "Warunki reakcji i parametry muszą być liczbami.":
        "Reaction conditions and parameters must be numbers.",
    "Sprawdź warunki reakcji (Mg²⁺ 0–20 mM, starter 10–5000 nM, Ta 40–75 °C).":
        "Check the reaction conditions (Mg²⁺ 0–20 mM, primer 10–5000 nM, Ta 40–75 °C).",
    "Amplikon: min ≥ 50 i min < max.": "Amplicon: min ≥ 50 and min < max.",
    "Zaznacz co najmniej jedną wersję programu (pole „3. Wersja”).":
        "Select at least one program version (field “3. Program version”).",
    "Podaj nazwę projektu (pole „1. Projekt”).": "Enter a project name (field “1. Project”).",
    "Anulowano. Przywróć ustawienia projektu (wybierz go ponownie z listy) albo zaznacz „Przelicz "
    "wszystkie geny”.":
        "Cancelled. Restore the project settings (select it again from the list) or tick "
        "“Recalculate all genes”.",
    "Plik z genami": "Gene list file",
    # ── wyniki ──
    "Wybierz…": "Choose…",
    "Projekt": "Project",
    "Otwórz z dysku…": "Open from disk…",
    "Brak wczytanych wyników — wybierz projekt z listy powyżej.":
        "No results loaded — choose a project from the list above.",
    "wybierz projekt…": "choose a project…",
    "— brak projektów —": "— no projects —",
    "GENY": "GENES",
    "UTWORZONO": "CREATED",
    "OSTATNIA ZMIANA": "LAST CHANGE",
    "WERSJA PROGRAMU": "PROGRAM VERSION",
    "Geny": "Genes",
    "Ustawienia": "Settings",
    "Folder": "Folder",
    "Raport projektu ⤓": "Project report ⤓",
    "Zbiorczy HTML ⤓": "Summary HTML ⤓",
    "Otwórz folder": "Open folder",
    "Usuń projekt": "Delete project",
    "Wyniki wersji:": "Results of version:",
    "Pobierz raport ⤓": "Download report ⤓",
    "Zapisz raport projektu": "Save the project report",
    "Zapisz paczkę dla recenzenta": "Save the reviewer pack",
    "Pobierz HTML ⤓": "Download HTML ⤓",
    "Otwórz raport": "Open report",
    "Excel": "Excel",
    "Referencja": "Reference",
    "Warianty": "Variants",
    "Docelowe": "Targets",
    "Złącza wspólne": "Shared junctions",
    "Pan-izoformowe": "Pan-isoform",
    "Złącza unikalne": "Unique junctions",
    "Tylko wariant gł.": "Main variant only",
    "Rekomendowane": "Recommended",
    "REKOMENDOWANA": "RECOMMENDED",
    "niepełna weryfikacja": "incomplete verification",
    "kopiuj": "copy",
    "Amplikon": "Amplicon",
    "Ochrona przed gDNA": "gDNA protection",
    "Kryterium wersji": "Version criterion",
    "Off-target (RNA) / gDNA": "Off-target (RNA) / gDNA",
    "Tm w warunkach reakcji": "Tm in reaction conditions",
    "Temperatura przyłączania": "Annealing temperature",
    "Kontrole": "Controls",
    "NTC z krzywą topnienia · −RT · krzywa standardowa · hot-start":
        "NTC with melt curve · −RT · standard curve · hot-start",
    "Wszystkie pary starterów": "All primer pairs",
    "Kliknij parę, aby zobaczyć jej kartę laboratoryjną powyżej.":
        "Click a pair to see its lab card above.",
    "Forward / Reverse 5′→3′": "Forward / Reverse 5′→3′",
    "bp · Tm": "bp · Tm",
    "gDNA": "gDNA",
    "Kryterium": "Criterion",
    "Off-target / gDNA": "Off-target / gDNA",
    "★ rekomendowana": "★ recommended",
    "kryterium spełnione, off-target/gDNA niesprawdzone lub wykryte":
        "criterion met, off-target/gDNA not checked or detected",
    "kryterium niespełnione": "criterion not met",
    "tylko wariant\ngłówny": "main variant\nonly",
    "także inne\nwarianty": "also other\nvariants",
    "BRAK": "NONE",
    "Uruchom projektowanie albo otwórz zapisane wyniki (folder z raportem index.html).":
        "Run a design or open saved results (a folder with an index.html report).",
    "Projekt usunięty. Wybierz inny projekt z listy.":
        "Project deleted. Choose another project from the list.",
    "Najpierw wybierz projekt.": "Choose a project first.",
    "Najpierw uruchom projektowanie albo otwórz wyniki.": "Run a design or open results first.",
    "Zapisz raport": "Save report",
    "Zapisz raport zbiorczy": "Save summary report",
    "Folder z wynikami (zawiera index.html / summary.tsv)":
        "Results folder (contains index.html / summary.tsv)",
    "W tym folderze nie ma wyników GyraCore Primer Design (brak plików primers.json).":
        "This folder has no GyraCore Primer Design results (no primers.json files).",
    # ── dane ──
    "Stan danych": "Data status",
    "komplet": "complete",
    "sprawdzam…": "checking…",
    "odświeżam…": "refreshing…",
    "nie można sprawdzić": "cannot check",
    "Dodaj egzony (GFF)": "Add exons (GFF)",
    "Źródło sekwencji transkryptów": "Transcript sequence source",
    "Program potrzebuje sekwencji wszystkich wariantów genu z anotacją egzonów (RefSeq). Wybierz, "
    "skąd mają pochodzić.":
        "The program needs the sequences of all gene variants with exon annotation (RefSeq). "
        "Choose where they come from.",
    "Zapisz": "Save",
    "Folder z danymi (indeks RefSeq, pliki GenBank/FASTA, bazy BLAST)":
        "Data folder (RefSeq index, GenBank/FASTA files, BLAST databases)",
    "Folder z danymi": "Data folder",
    "Wybierz folder…": "Choose folder…",
    "Pobierz dane do folderu programu": "Download data to the program folder",
    "Pobierz / uzupełnij w wybranym folderze": "Download / complete in the chosen folder",
    "Zbuduj tylko z plików w folderze": "Build only from files in the folder",
    "Bazy BLAST": "BLAST databases",
    "ścieżka bez rozszerzenia": "path without extension",
    "Wskaż plik bazy…": "Select database file…",
    "Wskaż dowolny plik bazy BLAST (.nsq/.nin/.nal)": "Select any BLAST database file (.nsq/.nin/.nal)",
    "Zapisz bazy": "Save databases",
    "Pobierz i zbuduj bazę RNA": "Download & build RNA database",
    "Pobierz i zbuduj bazę genomową": "Download & build genome database",
    "Postęp operacji na danych": "Data operation progress",
    "Sprawdzam zawartość folderu…": "Checking folder contents…",
    "Sprawdzono folder.": "Folder checked.",
    "Przerywam…": "Stopping…",
    "Brak BLAST+ (makeblastdb). Zainstaluj go na stronie „Środowisko”.":
        "BLAST+ (makeblastdb) is missing. Install it on the “Environment” page.",
    "Dane są gotowe.": "Data is ready.",
    "Operacja zakończona, ale czegoś brakuje.": "Operation finished, but something is missing.",
    "Indeks sekwencji RefSeq": "RefSeq sequence index",
    "Baza BLAST RNA": "RNA BLAST database",
    "Baza BLAST genomowa": "Genome BLAST database",
    "brak (opcjonalna)": "missing (optional)",
    "baza nieczytelna dla blastdbcmd": "database unreadable by blastdbcmd",
    # ── environment ──
    "Zainstaluj wszystkie brakujące": "Install all missing",
    "Sprawdź ponownie": "Check again",
    "Dziennik instalacji": "Installation log",
    "Do uzupełnienia": "To complete",
    "System": "System",
    "Python": "Python",
    "Narzędzia": "Tools",
    "Dane": "Data",
    "Zainstaluj": "Install",
    "Ustaw": "Set",
    "wszystko na miejscu": "all in place",
    "Python ≥ 3.12": "Python ≥ 3.12",
    "nie zainstalowano": "not installed",
    "Plik": "File",
    "ViennaRNA nie jedzie w paczce programu (nie wolno jej rozpowszechniać "
    "razem z nim), ale program pobierze ją dla Ciebie z PyPI do Twojego "
    "folderu — bez uprawnień administratora. Bez niej program liczy wszystko "
    "poza testem dostępności matrycy.":
        "ViennaRNA does not travel inside the program's package (it may not be "
        "distributed together with it), but the program will fetch it for you "
        "from PyPI into your own folder - no administrator rights needed. "
        "Without it the program computes everything but the template "
        "accessibility test.",
    "Napraw w „Środowisku”": "Fix it in “Environment”",
    "Pobierz dane organizmu": "Download this organism's data",
    "brakuje BLAST+ — bez niego bazy nie da się zbudować":
        "BLAST+ is missing - without it the database cannot be built",
    "razem z resztą": "with the rest",
    "tkinter (okna)": "tkinter (windows)",
    "Lokalna baza sekwencji RefSeq": "Local RefSeq sequence database",
    "Baza BLAST RNA (off-target)": "RNA BLAST database (off-target)",
    "Baza BLAST genomowa (gDNA, pseudogeny)": "Genome BLAST database (gDNA, pseudogenes)",
    "pip — instalator pakietów Pythona": "pip — Python package installer",
    "ViennaRNA nie wchodzi do wersji instalowanej z paczki — program liczy bez niej "
    "i pomija test dostępności matrycy. Żeby go mieć, uruchom program z kodu źródłowego.":
        "ViennaRNA is not part of the version installed from a package — the program works "
        "without it and skips the template accessibility test. To have it, run the program "
        "from source.",
    "W wersji instalowanej z paczki pakiety są w środku programu — brak któregoś znaczy "
    "uszkodzoną instalację. Zainstaluj program jeszcze raz.":
        "In the version installed from a package the libraries are inside the program — one "
        "missing means a damaged installation. Install the program again.",
    "nie wskazano": "not set",
    "nie wskazano — test gDNA pominięty": "not set — gDNA test skipped",
    "odpowiada": "responds",
    "brak": "missing",
    "dostępny": "available",
    "brak — potrzebny do doinstalowania pakietów": "missing — needed to install packages",
    "za stara wersja (wymagane primer3-py ≥ 2.0)": "version too old (primer3-py ≥ 2.0 required)",
    "baza bez -parse_seqids (raport pokazałby wewnętrzne numery zamiast NM_) — zbuduj ponownie":
        "database without -parse_seqids (reports would show internal IDs instead of NM_) — rebuild",
    "Zainstaluj Python 3.12+": "Install Python 3.12+",
    "Python z python.org": "Python from python.org",
    "Pobierz i zbuduj w „Dane i bazy”": "Download and build in “Data & databases”",
    "Opcjonalnie w „Dane i bazy”": "Optional, in “Data & databases”",
    "Ustaw w „Dane i bazy”": "Set in “Data & databases”",
    "Pobierz dane lub wskaż folder w „Dane i bazy”":
        "Download data or select a folder in “Data & databases”",
    "Brak sieci? Użyj danych lokalnych": "No network? Use local data",
    "Natywny Linux — OK": "Native Linux — OK",
    "Pakiety są zainstalowane. Brakujące dane ustaw na stronie „Dane i bazy”.":
        "Packages are installed. Set the missing data on the “Data & databases” page.",
    "Wszystko jest na miejscu.": "Everything is in place.",
    "Instalacja zakończona.": "Installation finished.",
    "Instalacja nie powiodła się — zobacz dziennik.": "Installation failed — see the log.",
    "Hasło administratora": "Administrator password",
    "Instalacja pakietów systemowych": "Installing system packages",
    "Instaluj": "Install",
    "Anuluj": "Cancel",
    "Tryb podglądowy (wymuszony)": "Preview mode (forced)",
    # ── o programie ──
    "Folder programu": "Program folder",
    "Plik ustawień": "Settings file",
    "Historia zmian": "Changelog",
    "README": "README",
    "Dwie wersje: pan-izoformowa (łączna ekspresja genu) oraz wariant główny (MANE Select, starter "
    "na złączu ekson–ekson).\n\nMetodyka: MANE Select (Morales 2022), Primer3 + SantaLucia 1998 "
    "(Untergasser 2012), reguła specyficzności i złącza Primer-BLAST (Ye 2012; NCBI 2020), korekta "
    "Mg²⁺/dNTP (von Ahsen 2001, 2011), raportowanie wg MIQE / MIQE 2.0 (Bustin 2009, 2025).\n\n"
    "Wyniki in silico wymagają walidacji: krzywa standardowa, krzywa topnienia z jednym pikiem, "
    "NTC bez piku, kontrola −RT.":
        "Two versions: pan-isoform (total gene expression) and main variant (MANE Select, primer "
        "on an exon–exon junction).\n\nMethods: MANE Select (Morales 2022), Primer3 + SantaLucia "
        "1998 (Untergasser 2012), Primer-BLAST specificity and junction rules (Ye 2012; NCBI "
        "2020), Mg²⁺/dNTP correction (von Ahsen 2001, 2011), reporting per MIQE / MIQE 2.0 "
        "(Bustin 2009, 2025).\n\nIn silico results require validation: standard curve, melt "
        "curve with a single peak, NTC without a peak, −RT control.",
    # ── wersje programu / statusy ──
    "tylko wariant główny": "main variant only",
    "także inne warianty": "also other variants",
    "wariant główny": "main variant",
    "pan-izoformowa": "pan-isoform",
    "specyficzna": "specific",
    "Uruchamiam…": "Starting…",
    "Wczytywanie…": "Loading…",
    "Tak": "Yes",
    "Informacja": "Information",
    "Uwaga": "Warning",
    "Błąd": "Error",
    "Potwierdzenie": "Confirmation",
    "Nie": "No",
    "3. Strategia projektowania": "3. Design strategy",
    "Co ma mierzyć para starterów. Możesz zaznaczyć obie strategie — każda ma w projekcie własne "
    "wyniki i raporty.":
        "What the primer pair should measure. You can select both strategies — each has its own "
        "results and reports in the project.",
    "Łączna ekspresja genu: jedna para daje produkt tej samej długości na KAŻDYM kodującym "
    "wariancie. Ochrona gDNA: złącze wspólne → startery w różnych egzonach.":
        "Total gene expression: one pair gives a product of the same length on EVERY coding "
        "variant. gDNA protection: shared junction → primers in different exons.",
    "Ekspresja jednego, głównego transkryptu (MANE Select): produkt TYLKO na nim. Starter na złączu "
    "ekson–ekson obowiązkowo (≥ 12 nt 5′, 4–8 nt 3′).":
        "Expression of a single, main transcript (MANE Select): a product ONLY on it. A primer on "
        "an exon–exon junction is mandatory (≥ 12 nt 5′, 4–8 nt 3′).",
    "Pokazuj tylko pary spełniające kryterium strategii": "Show only pairs meeting the strategy criterion",
    "Zaznacz co najmniej jedną strategię (pole „3. Strategia projektowania”).":
        "Select at least one strategy (field “3. Design strategy”).",
    "Strategia:": "Strategy:",
    "Kryterium strategii": "Strategy criterion",
    "Pan-izoformowa — łączna ekspresja genu": "Pan-isoform — total gene expression",
    "Wariant główny — MANE Select, starter na złączu E-E":
        "Main variant — MANE Select, primer on the E-E junction",
    "Organizm": "Organism",
    "Startery można projektować dla każdego organizmu, który ma w NCBI RefSeq genom z adnotacją "
    "transkryptów. Każdy organizm ma własny folder danych i bazy BLAST.":
        "Primers can be designed for any organism that has an NCBI RefSeq genome with transcript "
        "annotation. Each organism has its own data folder and BLAST databases.",
    "Wybierz organizm": "Select organism",
    "Możesz wybrać z listy albo wpisać nazwę łacińską lub taxid (np. Felis catus, 9685).":
        "Pick from the list or type a Latin name or taxid (e.g. Felis catus, 9685).",
    "organizm": "organism",
    "wariant główny wybrany heurystycznie (brak MANE Select / RefSeq Select dla tego genu lub "
    "organizmu) — sprawdź go albo wskaż akcesję ręcznie":
        "main variant chosen heuristically (no MANE Select / RefSeq Select for this gene or "
        "organism) — check it or enter the accession manually",
    "wariant główny jest transkryptem przewidywanym (XM_/XR_)":
        "the main variant is a predicted transcript (XM_/XR_)",
    "Sprawdzaj SNP w miejscach wiązania starterów (Ensembl / dbSNP, wymaga internetu)":
        "Check SNPs in primer binding sites (Ensembl / dbSNP, needs internet)",
    "Zaprojektuj także sondę hydrolizującą (TaqMan)": "Also design a hydrolysis probe (TaqMan)",
    "Sprawdzaj SNP w miejscach wiązania": "Check SNPs in binding sites",
    "Ensembl / dbSNP — wymaga internetu": "Ensembl / dbSNP — needs internet",
    "Struktura amplikonu": "Amplicon structure",
    "Krzywa topnienia (przybliżenie)": "Melt curve (approximation)",
    "Sonda (TaqMan) 5′→3′": "Probe (TaqMan) 5′→3′",
    "Sekwencja amplikonu": "Amplicon sequence",
    "kontrola SNP": "SNP check",
    "sonda TaqMan": "TaqMan probe",
    "wersja": "version",
    "Przygotowuję okno…": "Preparing the window…",
    "Sprawdzam dane i bazy…": "Checking data and databases…",
    "Gotowe": "Ready",
    "Zwiń menu": "Collapse menu",
    "Rozwiń menu": "Expand menu",
    "Przygotowanie danych": "Preparing data",
    "Budowa bazy BLAST": "Building the BLAST database",
    "Program jest zablokowany do zakończenia operacji.":
        "The program is locked until the operation finishes.",
    "Przerwać operację? Pobieranie zostanie wznowione przy następnej próbie.":
        "Stop the operation? The download will resume on the next attempt.",
    "dane lokalne": "local data",
    "źródło": "source",
    "źródło:": "source:",
    "NCBI Insights, 24.04.2020: „New feature added to Primer-BLAST to better design primers for "
    "expression assays” — opcja 'Max 3′ match' (podana wartość 8) dla starterów na złączu "
    "ekson–ekson. ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/":
        "NCBI Insights, 24 Apr 2020: “New feature added to Primer-BLAST to better design primers "
        "for expression assays” — the 'Max 3′ match' option (the provided setting is 8) for "
        "primers on an exon–exon junction. "
        "ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/",
    "jedna partycja dodatnia to najmniejszy możliwy sygnał — granicę wykrycia wyznacza się "
    "doświadczalnie z kontroli bez matrycy, nie z tego wzoru [62]":
        "one positive partition is the smallest possible signal — the limit of detection is "
        "determined experimentally from no-template controls, not from this formula [62]",
    "jedna partycja dodatnia to najmniejszy możliwy sygnał":
        "one positive partition is the smallest possible signal",
    "granicę wykrycia wyznacza się doświadczalnie z kontroli bez matrycy, nie z tego wzoru [62]":
        "the limit of detection is determined experimentally from no-template controls, not from "
        "this formula [62]",
    "podaj co najmniej jedną sekwencję": "give at least one sequence",
    "brak projektu": "no project",
    "Nowy projekt": "New project",
    "Nazwa powinna mówić, czego projekt dotyczy — pojawi się w raportach i w nazwie folderu.":
        "The name should say what the project is about — it appears in reports and in the "
        "folder name.",
    "np. Ekspresja GAPDH w wątrobie": "e.g. GAPDH expression in liver",
    "Utwórz": "Create",
    "Wpisz nazwę projektu.": "Enter a project name.",
    "Tu powstają foldery projektów z wynikami i raportami.":
        "This is where project folders with results and reports are created.",
    "Otwórz projekt": "Open project",
    "Kliknij projekt, żeby go otworzyć. Liczby mówią, ile jest w nim genów i analiz.":
        "Click a project to open it. The numbers say how many genes and analyses it holds.",
    "Nie ma jeszcze żadnego projektu — nazwij pierwszy po lewej stronie.":
        "There is no project yet — name your first one on the left.",
    "Najpierw utwórz projekt albo otwórz istniejący — analizy zapisują się w projekcie.":
        "Create a project or open an existing one first — analyses are saved in a project.",
    "Otwórz": "Open",
    "otwarty": "open",
    "genów": "genes",
    "analiz": "analyses",
    "pusty": "empty",
    "utworzony": "created",
    "zmieniony": "changed",
    "Utworzono projekt ": "Created project ",
    "Otwarto projekt ": "Opened project ",
    "Zapisano w projekcie ": "Saved in project ",
    "projekt o tej nazwie już istnieje": "a project with this name already exists",
    "projekt o tej nazwie jest w trakcie usuwania":
        "a project with this name is being deleted",
    "podaj nazwę projektu": "give the project a name",
    "Wczytaj do narzędzia": "Load into the tool",
    "Pobierz ⤓": "Download ⤓",
    "Pobierz wszystko ⤓": "Download all ⤓",
    "Pobierz wynik": "Download result",
    "Pobierz wszystkie wyniki": "Download all results",
    "To narzędzie nie wczytuje zapisanych wyników.":
        "This tool does not load saved results.",
    "Przelicz ponownie": "Recompute",
    "Wczytaj analizę ⤒": "Load analysis ⤒",
    "Otwórz zapisaną analizę": "Open a saved analysis",
    "Wczytaj wynik": "Load result",
    "Wynik programu": "Program result",
    "Wszystkie pliki": "All files",
    "Najpierw policz wynik — nie ma czego zapisać.":
        "Compute a result first — there is nothing to save.",
    "Najpierw wczytaj zapisany wynik.": "Load a saved result first.",
    "Nie udało się zapisać": "Could not save",
    "Nie udało się wczytać": "Could not load",
    "Zapisano": "Saved",
    "Zapisano: ": "Saved: ",
    "Wczytano wynik z ": "Loaded a result from ",
    "„Przelicz ponownie” sprawdzi, czy wychodzi to samo.":
        "“Recompute” will check whether the same result comes out.",
    "to nie jest zapisany wynik programu": "this is not a saved program result",
    "plik zapisano nowszą wersją programu — zaktualizuj program":
        "the file was saved by a newer version of the program — update the program",
    "sekwencja użytkownika": "user sequence",
    "lokalna baza RefSeq (CDS z adnotacji)": "local RefSeq database (CDS from the annotation)",
    "Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer design "
    "guidelines; Primer3 manual (internal oligo). Materiał producenta, nierecenzowany; "
    "linku nie udało się potwierdzić (sprawdzane 2026-11-27). Reguły, które z tej pozycji "
    "wynikają, są podparte pracami recenzowanymi: [66, 67] (sonda podwójnie znakowana, Tm "
    "wyższa niż starterów) i [68, 69] (zakaz G na końcu 5′).":
        "Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer design "
        "guidelines; Primer3 manual (internal oligo). **Manufacturer material, not "
        "peer-reviewed**; the link could not be confirmed (checked 2026-11-27). The rules taken "
        "from it are backed by peer-reviewed sources: [66, 67] (dual-labelled probe, probe Tm "
        "above the primers’) and [68, 69] (no G at the 5′ end).",
    "Integrated DNA Technologies. Two quenchers are better than one — sondy podwójnie "
    "wygaszane dają niższe tło. IDT DECODED. Materiał producenta, nierecenzowany; linku "
    "nie udało się potwierdzić (sprawdzane 2026-11-27). Mechanizm opisują prace "
    "recenzowane: wygaszanie słabnie z odległością fluorofor–wygaszacz [70], więc drugi, "
    "wewnętrzny wygaszacz pomaga w dłuższych sondach.":
        "Integrated DNA Technologies. Two quenchers are better than one — double-quenched "
        "probes decrease background fluorescence. IDT DECODED. **Manufacturer material, not "
        "peer-reviewed**; the link could not be confirmed (checked 2026-11-27). The mechanism "
        "is described in peer-reviewed work: quenching falls off with fluorophore–quencher "
        "distance [70], so a second, internal quencher helps in longer probes.",
    "Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with fluorescent "
    "dyes at opposite ends provide a quenched probe system useful for detecting PCR product "
    "and nucleic acid hybridization. PCR Methods Appl 1995;4(6):357–362 (sonda podwójnie "
    "znakowana — pierwowzór sondy hydrolizującej).":
        "Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with fluorescent "
        "dyes at opposite ends provide a quenched probe system useful for detecting PCR product "
        "and nucleic acid hybridization. PCR Methods Appl 1995;4(6):357–362 (dual-labelled "
        "probe — the original hydrolysis probe).",
    "Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res "
    "1996;6(10):986–994 (metoda z sondą hydrolizującą: sonda musi związać matrycę, zanim "
    "dojdzie do niej polimeraza — stąd Tm sondy wyższa niż starterów).":
        "Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res "
        "1996;6(10):986–994 (the hydrolysis-probe method: the probe must bind the template "
        "before the polymerase reaches it — hence a probe Tm above the primers').",
    "Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: using "
    "the inherent quenching of deoxyguanosine nucleotides. Anal Biochem 2001;290(1):89–97 "
    "(deoksyguanozyna wygasza fluoresceinę — stąd zakaz G na końcu 5′ sondy).":
        "Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: using "
        "the inherent quenching of deoxyguanosine nucleotides. Anal Biochem 2001;290(1):89–97 "
        "(deoxyguanosine quenches fluorescein — hence no G at the probe's 5′ end).",
    "Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of primary "
    "and secondary structure of oligodeoxyribonucleotides on the fluorescent properties of "
    "conjugated dyes. Nucleic Acids Res 2002;30(9):2089. doi:10.1093/nar/30.9.2089 "
    "(wpływ sąsiedztwa G i struktury oligonukleotydu na sygnał barwnika).":
        "Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of primary "
        "and secondary structure of oligodeoxyribonucleotides on the fluorescent properties of "
        "conjugated dyes. Nucleic Acids Res 2002;30(9):2089. doi:10.1093/nar/30.9.2089 "
        "(how neighbouring G and oligonucleotide structure affect the dye signal).",
    "Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy transfer "
    "and contact-mediated quenching in oligonucleotide probes. Nucleic Acids Res "
    "2002;30(21):e122 (wygaszanie słabnie z odległością fluorofor–wygaszacz; stąd sens "
    "wygaszacza wewnętrznego w dłuższych sondach).":
        "Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy transfer "
        "and contact-mediated quenching in oligonucleotide probes. Nucleic Acids Res "
        "2002;30(21):e122 (quenching falls off with fluorophore–quencher distance; hence an "
        "internal quencher makes sense in longer probes).",
    "von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction algorithms for "
    "Tm prediction — recommendations for Primer3. Brief Bioinform 2011;12(5):514-517 (poprawka "
    "SantaLucia z przeliczeniem dwuwartościowych na jednowartościowe jest najlepsza w typowym "
    "zakresie PCR).":
        "von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction algorithms "
        "for Tm prediction — recommendations for Primer3. Brief Bioinform 2011;12(5):514-517 "
        "(the SantaLucia correction with divalent-to-monovalent conversion is best in the "
        "typical PCR range).",
    "Primer3 2.x, wartości domyślne (libprimer3): PRIMER_MAX_SELF_ANY_TH / _SELF_END_TH / "
    "_HAIRPIN_TH / PRIMER_PAIR_MAX_COMPL_*_TH = 47 °C (10 °C poniżej domyślnej PRIMER_MIN_TM = "
    "57 °C); PRIMER_MAX_POLY_X = 5; złącze: 5′ ≥ 7 nt, 3′ ≥ 4 nt.":
        "Primer3 2.x, default values (libprimer3): PRIMER_MAX_SELF_ANY_TH / _SELF_END_TH / "
        "_HAIRPIN_TH / PRIMER_PAIR_MAX_COMPL_*_TH = 47 °C (10 °C below the default PRIMER_MIN_TM = "
        "57 °C); PRIMER_MAX_POLY_X = 5; junction: 5′ ≥ 7 nt, 3′ ≥ 4 nt.",
    "z G·T": "with G·T",
    "nie sprawdzano": "not checked",
    "nie sprawdzano (poza top)": "not checked (outside top)",
    "brak blastn": "blastn missing",
    "przekroczony czas": "timed out",
    "błąd BLAST": "BLAST error",
    "ok": "ok",
    "brak sekwencji": "no sequence",
    "brak zlacz": "no junctions",
    "brak par": "no pairs",
    "blad": "error",
    "kodujący": "coding",
    # ── values written by the engine (the reports) ──
    "Wersja 1 — pan-izoformowa (łączna ekspresja genu)": "Version 1 — pan-isoform (total gene expression)",
    "Wariant główny (MANE Select, starter na złączu E-E)": "Main variant (MANE Select, primer on the E-E junction)",
    "BRAK — oba startery w jednym egzonie (ryzyko gDNA)": "NONE — both primers in one exon (gDNA risk)",
    "lokalna baza RefSeq": "local RefSeq database",
}

# ══════════════════════════════════════════════════════════════════════════════
#  WZORCE: teksty z liczbami / nazwami (regex -> szablon angielski)
# ══════════════════════════════════════════════════════════════════════════════
_P = [
    (r"(\d+) gen\(ów\)", "{0} gene(s)"),
    (r"brakuje: (\d+)", "missing: {0}"),
    (r"wersja (.+) \((.+)\) · projektowanie starterów RT-qPCR",
     "version {0} ({1}) · RT-qPCR primer design"),
    (r"wersja (.+)", "version {0}"),
    (r"źródło: (.*)", "source: {0}"),
    (r"sprawdzono (.+)", "checked {0}"),
    (r"Nowy projekt — folder: (.+)", "New project — folder: {0}"),
    (r"Istniejący projekt · (\d+) gen\(ów\): (.*)\nStrategia: (.*) · utworzono: (.*?) · "
     r"ostatnia modyfikacja: (.*?)( · program .*)?",
     "Existing project · {0} gene(s): {1}\nStrategy: {2} · created: {3} · last modified: {4}{5}"),
    (r"Projekt „(.+)”", "Project “{0}”"),
    (r"(\d+)/(\d+) · zakończono (.+)", "{0}/{1} · finished {2}"),
    (r"Gotowe · projekt „(.*)” · (.*)", "Done · project “{0}” · {1}"),
    (r"Start: (\d+) obliczeń · (.*) · obliczenia: (.*)", "Start: {0} calculations · {1} · computing: {2}"),
    (r"Trwa: (.+)\. Zamknąć\?", "In progress: {0}. Close?"),
    (r"Trwa: (.+)", "In progress: {0}"),
    (r"Projektowanie zablokowane — brakuje: (.+)\. Zobacz stronę „Dane i bazy”\.",
     "Design blocked — missing: {0}. See the “Data & databases” page."),
    (r"Projektowanie zablokowane — brakuje: (.+)\. Zobacz stronę „Środowisko”\.",
     "Design blocked — missing: {0}. See the “Environment” page."),
    (r"Środowisko obliczeniowe w (.+)", "Computing environment in {0}"),
    (r"(\S+) — interfejs programu", "{0} — program interface"),
    (r"(\S+) — grafika interfejsu \(PIL \+ ImageTk\)", "{0} — interface graphics (PIL + ImageTk)"),
    (r"(\S+) — Primer3 — projektowanie i termodynamika", "{0} — Primer3 — design and thermodynamics"),
    (r"(\S+) — pliki GenBank i FASTA", "{0} — GenBank and FASTA files"),
    (r"^Baza RNA \((.+)\)$", "RNA database ({0})"),
    (r"^Baza genomowa — opcjonalna \((.+)\)$", "Genome database — optional ({0})"),
    (r"(\S+) — test specyficzności", "{0} — specificity test"),
    (r"(\S+) — raport Excel", "{0} — Excel report"),
    (r"(\S+) — struktura matrycy \(profil restrykcyjny\)",
     "{0} — template structure (restrictive profile)"),
    (r"(\S+) — BLAST\+ — kontrola off-target", "{0} — BLAST+ — off-target check"),
    (r"(\S+) — BLAST\+ — budowa baz", "{0} — BLAST+ — database building"),
    (r"(\S+) — BLAST\+ — kontrola baz", "{0} — BLAST+ — database check"),
    (r"(.+)  \(opcjonalne\)", "{0}  (optional)"),
    (r"(.+)  \(opcjonalna\)", "{0}  (optional)"),
    (r"([\d ]+) transkryptów · ze strukturą egzonów: ([\d ]+) \((\d+)%\)( z GFF)? · zbudowano (.+?)"
     r"( · BRAK struktury egzonów — .*)?",
     "{0} transcripts · with exon structure: {1} ({2}%){3} · built {4}{5}"),
    (r"([\d ]+) transkryptów · zbudowano (.+)", "{0} transcripts · built {1}"),
    (r"([\d ]+) transkryptów · z genomu i adnotacji \((\S+)\) · wieloegzonowych: ([\d ]+) · "
     r"zbudowano (.+)",
     "{0} transcripts · from the genome and annotation ({1}) · multi-exon: {2} · built {3}"),
    (r"([\d ]+) transkryptów · transkryptom bez granic egzonów — brak ochrony przed gDNA · "
     r"zbudowano (.+)",
     "{0} transcripts · transcriptome without exon boundaries — no gDNA protection · built {1}"),
    (r"Adnotacja: ([\d ]+) linii \((\d+) s\)", "Annotation: {0} lines ({1} s)"),
    (r"Transkrypty z genomu: ([\d ]+) \((.+), (\d+) s\)", "Transcripts from the genome: {0} ({1}, {2} s)"),
    (r"Transkrypty: ([\d ]+) \((\d+) s\)", "Transcripts: {0} ({1} s)"),
    (r"BRAK struktury egzonów — kliknij „Pobierz / uzupełnij w wybranym folderze” "
     r"\(pobierze adnotację GFF, ok\. 60 MB\)",
     "NO exon structure — click “Download / complete in the selected folder” "
     "(downloads the GFF annotation, approx. 60 MB)"),
    (r"BRAK struktury egzonów — (.+)", "NO exon structure — {0}"),
    (r"([\d ]+) transkrypt(?:ów|y|)", "{0} transcript(s)"),
    (r"wariant główny \+ pan-izoformowa", "main variant + pan-isoform"),
    (r"amplikon (\S+) bp", "amplicon {0} bp"),
    (r"organizm: (.+)", "organism: {0}"),
    (r"wszystkie warianty \((\d+)/(\d+)\)", "all variants ({0}/{1})"),
    (r"brak na (\d+)/(\d+) wariantach", "missing on {0}/{1} variants"),
    (r"ze strukturą egzonów: (.+)", "with exon structure: {0}"),
    (r"zbudowano (.+)", "built {0}"),
    (r"Projekt „(.+)” dotyczy organizmu (.+), a wybrany jest (.+)\. Zmień organizm na stronie "
     r"„Dane i bazy” albo nazwij nowy projekt\.",
     "Project “{0}” is for {1}, but {2} is selected. Change the organism on the “Data & "
     "databases” page or name a new project."),
    (r"profil (\S+)", "profile {0}"),
    (r"wszystkie warianty docelowe \((\d+)/(\d+)\)", "all target variants ({0}/{1})"),
    (r"brak/niewłaściwy produkt na (\d+)/(\d+): (.*)", "no/wrong product on {0}/{1}: {2}"),
    (r"(\S+) na złączu (\S+) \((\d+) nt 5′ / (\d+) nt 3′\)", "{0} on junction {1} ({2} nt 5′ / {3} nt 3′)"),
    (r"startery w różnych egzonach \(złącze (\S+)\)", "primers in different exons (junction {0})"),
    (r"([\d ]+) sekwencji · ([\d.]+) Gb( · BRAK akcesji .*)?", "{0} sequences · {1} Gb{2}"),
    (r"([\d ,]+) sekwencji", "{0} sequences"),
    (r"plik uszkodzony lub niekompletny: (.+)", "file damaged or incomplete: {0}"),
    (r"indeks nieczytelny: (.+)", "index unreadable: {0}"),
    (r"Pliki źródłowe w folderze danych: (.+)", "Source files in the data folder: {0}"),
    (r"Wolne miejsce na dysku z danymi: (.+) GB", "Free space on the data disk: {0} GB"),
    (r"Wolne miejsce: (.+) GB, zalecane ≥ (\d+) GB\. Kontynuować\?",
     "Free space: {0} GB, recommended ≥ {1} GB. Continue?"),
    (r"Zapisano:\n(.+)\n\nOtworzyć teraz\?", "Saved:\n{0}\n\nOpen now?"),
    (r"Nie można odczytać wyników: (.+)", "Cannot read results: {0}"),
    (r"Nie udało się usunąć projektu: (.+)", "Could not delete the project: {0}"),
    (r"Nie udało się zapisać: (.+)", "Could not save: {0}"),
    (r"Nie znaleziono bazy BLAST: (.+)", "BLAST database not found: {0}"),
    (r"Brak pliku: (.+)", "File not found: {0}"),
    (r"Usunięto projekt „(.+)”\.", "Project “{0}” deleted."),
    (r"brak połączenia: (.+)", "no connection: {0}"),
    (r"Błąd: (.+)", "Error: {0}"),
    (r"Uwagi: (.+)", "Notes: {0}"),
    (r"Status: (.+?)\. (.*)", "Status: {0}. {1}"),
    (r"Karta laboratoryjna — para #(\d+)", "Lab card — pair #{0}"),
    (r"(\d+) bp na (\S+) \(poz\. (\d+)–(\d+)\); Tm ≈ (.+) °C",
     "{0} bp on {1} (pos. {2}–{3}); Tm ≈ {4} °C"),
    (r"F (.+) °C · R (.+) °C \(Mg²⁺ (.+) mM, starter (.+) nM\)",
     "F {0} °C · R {1} °C (Mg²⁺ {2} mM, primer {3} nM)"),
    (r"gradient ok\. (.+)–(.+) °C", "gradient approx. {0}–{1} °C"),
    (r"(\d+) nt · GC (.+)% · Tm (.+) °C · (.*)", "{0} nt · GC {1}% · Tm {2} °C · {3}"),
    (r"   Gene ID (.+) · (.+)", "   Gene ID {0} · {1}"),
    (r"([\d.]+) bp\n(.+)/(.+) °C", "{0} bp\n{1}/{2} °C"),
    (r"wszystkie\nwarianty \((\d+)/(\d+)\)", "all\nvariants ({0}/{1})"),
    (r"brak na\n(\d+)/(\d+) wariantach", "missing on\n{0}/{1} variants"),
    (r"EEJ · (.+)\n(.+)", "EEJ · {0}\n{1}"),
    (r"intron\n(.+)", "intron\n{0}"),
    (r"(\d+) bp · (.+)", "{0} bp · {1}"),
    (r"profil (\S+)", "profile {0}"),
    (r"starter (.+) nM", "primer {0} nM"),
    (r"amplikon (.+)–(.+) bp", "amplicon {0}–{1} bp"),
    (r"Przygotowanie (.+) — instalacja pakietów systemowych \(root\)…",
     "Preparing {0} — installing system packages (root)…"),
    (r"→ kod wyjścia (-?\d+)", "→ exit code {0}"),
    (r"→ apt-get zakończony kodem (-?\d+)", "→ apt-get finished with code {0}"),
    (r"Nie znaleziono genu '(.+)' w lokalnej bazie(.*)", "Gene '{0}' not found in the local database{1}"),
    (r" — symbol jest synonimem: (.+)\. Podaj oficjalny symbol lub Gene ID\.",
     " — the symbol is a synonym of: {0}. Use the official symbol or Gene ID."),
    (r"Pobieranie (.+): (.+) MB \((.+) MB/s\)", "Downloading {0}: {1} MB ({2} MB/s)"),
    (r"Buduję bazę BLAST (.+) …", "Building BLAST database {0} …"),
    (r"Baza BLAST gotowa: (.+)", "BLAST database ready: {0}"),
    (r"Indeks RefSeq: (.+) transkryptów \((.+) s\)", "RefSeq index: {0} transcripts ({1} s)"),
    (r"Indeks gotowy: (.+) transkryptów", "Index ready: {0} transcripts"),
    (r"Struktura egzonów \(GFF\): (.+) linii \((.+) s\)", "Exon structure (GFF): {0} lines ({1} s)"),
    (r"Struktura egzonów: (.+) transkryptów", "Exon structure: {0} transcripts"),
    (r"Część (\d+)/(\d+)", "Part {0}/{1}"),
    (r"(.+) \((.+) MB, NIEDOKOŃCZONY\)", "{0} ({1} MB, INCOMPLETE)"),
    (r"(.+) \((.+) MB\)", "{0} ({1} MB)"),
    (r"! Niedokończone pobieranie: (.+)", "! Incomplete download: {0}"),
    (r"([✓✕!]) (.+?): (.*)", None),     # summary lines: translated piece by piece
    (r"Ustawienia różnią się od ustawień projektu „(.+)”:", "Settings differ from project “{0}”:"),
    (r"• (.+): (.+) → (.+)", None),
    (r"Wpisz co najmniej jeden gen do dopisania \(albo zaznacz „Przelicz wszystkie geny "
     r"projektu”\)\.", "Enter at least one gene to add (or tick “Recalculate all genes in the "
     "project”)."),
    (r"Wpisz co najmniej jeden gen\.", "Enter at least one gene."),
    (r"Nie zapisano project\.json: (.+)", "project.json not saved: {0}"),
    (r"Rozmiary: GenBank RNA — (.+) · FASTA RNA — (.+)\. Pobieranie można przerwać i wznowić\.",
     "Sizes: GenBank RNA — {0} · FASTA RNA — {1}. Downloads can be stopped and resumed."),
    (r"Także genom GRCh38 do testu gDNA / pseudogenów \((.+)\)",
     "Also the GRCh38 genome for the gDNA / pseudogene test ({0})"),
    (r"ok\. (.+) GB do pobrania, indeks ok\. (.+) GB", "approx. {0} GB download, index approx. {1} GB"),
    (r"ok\. (.+) GB do pobrania, baza BLAST ok\. (.+) GB \(opcjonalna\)",
     "approx. {0} GB download, BLAST database approx. {1} GB (optional)"),
    (r"ok\. (.+) GB do pobrania, baza BLAST ok\. (.+) GB",
     "approx. {0} GB download, BLAST database approx. {1} GB"),
    (r"© (\d+) (.+)  ·  Wyniki in silico — wymagają walidacji laboratoryjnej; twórca programu nie "
     r"ponosi odpowiedzialności za wyniki eksperymentów\.",
     "© {0} {1}  ·  In silico results — laboratory validation required; the program author "
     "accepts no liability for experimental results."),
    (r"(.+) — (.+)", None),   # "A — B": translated piece by piece
]
PATTERNS = [(re.compile(p, re.S), t) for p, t in _P]

EN_NOTES = [
    # engine notes (gene.note), translated sentence by sentence
    (r"użyto kroku luzowania: (.+)", "relaxation step used: {0}"),
    (r"reguła końca 3′ poluzowana do ≤ (\d+) \(profil standard\)",
     "3′-end rule relaxed to ≤ {0} (standard profile)"),
    (r"wariant główny nie ma złącza E-E unikalnego względem innych wariantów",
     "the main variant has no E-E junction unique among the other variants"),
    (r"BRAK pary specyficznej wyłącznie dla wariantu głównego — pokazane pary \(ze starterem na "
     r"złączu E-E\) dają produkt także na innych wariantach",
     "NO pair specific to the main variant only — the pairs shown (with a primer on an E-E "
     "junction) also give a product on other variants"),
    (r"brak pary ze starterem na wspólnym złączu — startery w różnych egzonach \(produkt z gDNA "
     r"dłuższy o intron; sprawdź długość intronu lub użyj bazy genomowej\)",
     "no pair with a primer on a shared junction — primers in different exons (the gDNA product "
     "is longer by the intron; check the intron length or use the genome database)"),
    (r"UWAGA: oba startery w jednym egzonie — brak ochrony przed gDNA; obowiązkowo DNaza i "
     r"kontrola −RT \[5\]",
     "WARNING: both primers in one exon — no gDNA protection; DNase and a −RT control are "
     "mandatory [5]"),
    (r"BRAK pary obejmującej wszystkie warianty docelowe — pokazane pary pomijają część wariantów "
     r"\(kolumna „Kryterium (?:wersji|strategii)”\)",
     "NO pair covering all target variants — the pairs shown miss some variants (column "
     "“Strategy criterion”)"),
    (r"Wariant główny nie ma złączy ekson–ekson \(gen jednoegzonowy lub brak anotacji egzonów\)\. "
     r"Startery na złączu są niemożliwe — ta (?:wersja|strategia) nie projektuje par bez złącza "
     r"\(użyj (?:wersji|strategii) pan-izoformowej\)\.",
     "The main variant has no exon–exon junctions (single-exon gene or no exon annotation). "
     "Junction primers are impossible — this strategy does not design pairs without a junction "
     "(use the pan-isoform strategy)."),
    (r"Warianty docelowe nie mają wspólnego regionu wystarczającego na amplikon — para "
     r"pan-izoformowa nie istnieje\. Rozważ pominięcie wariantów przewidywanych \(XM_/XR_\) lub "
     r"osobne pary dla grup wariantów\.",
     "The target variants share no region long enough for an amplicon — no pan-isoform pair "
     "exists. Consider skipping predicted variants (XM_/XR_) or separate pairs for variant "
     "groups."),
    (r"Brak par ze starterem na złączu E-E spełniających kryteria profilu „(.+)”.*",
     "No pairs with a primer on an E-E junction meet the criteria of the “{0}” profile "
     "(Primer-BLAST junction, structures in reaction conditions, 3′-end rule, template "
     "accessibility). Consider more candidates; the “standard” profile increases the risk of "
     "dimers in practice."),
    (r"Brak par w regionach wspólnych spełniających kryteria profilu „(.+)”.*",
     "No pairs in the shared regions meet the criteria of the “{0}” profile. Consider more "
     "candidates or skipping predicted variants."),
    (r"Brak danych z NCBI / z lokalnej bazy i brak pliku --gb",
     "No data from NCBI / the local database and no --gb file"),
    (r"starter na wspólnym złączu(.*)", "primer on a shared junction{0}"),
    (r"startery w różnych egzonach(.*)", "primers in different exons{0}"),
    (r"bez złącza \(ryzyko gDNA\)(.*)", "no junction (gDNA risk){0}"),
    (r"bez złącza(, .*)?$", "no junction{0}"),
    (r"złącza unikalne(.*)", "unique junctions{0}"),
    (r"wszystkie złącza(.*)", "all junctions{0}"),
    (r", amplikon (\d+)–(\d+)", ", amplicon {0}–{1}"),
    (r", Tm 57–63", ", Tm 57–63"),
]

# ── 1.19.0: custom primers, the target region, the material, the oligo order ──
EN.update({
    "Materiał i odwrotna transkrypcja": "Material and reverse transcription",
    "Standardowy": "Standard",
    "FFPE / zdegradowane RNA": "FFPE / degraded RNA",
    "RT z oligo(dT)": "Oligo(dT)-primed RT",
    "Amplikon 70–150 bp w dowolnym miejscu transkryptu.":
        "Amplicon 70–150 bp anywhere in the transcript.",
    "Krótkie amplikony 60–100 bp — RNA z tkanek utrwalanych w formalinie lub częściowo "
    "zdegradowane (Antonov i in. 2005).":
        "Short amplicons 60–100 bp — RNA from formalin-fixed tissue or partially degraded "
        "RNA (Antonov et al. 2005).",
    "Amplikon w ostatnich 1500 nt transkryptu (bliżej ogona poly(A)), gdy to możliwe — "
    "wydajność RT z oligo(dT) maleje z odległością od końca 3′.":
        "Amplicon within the last 1500 nt of the transcript (closer to the poly(A) tail) when "
        "possible — oligo(dT)-primed RT yield decreases with distance from the 3′ end.",
    "Jeden gen w linii: Gene ID lub symbol, a po nim opcjonalnie: akcesja wariantu (BRCA1 "
    "NM_007294), region docelowy (TP53 ex4-8 albo TP53 500-900) albo własne startery do "
    "sprawdzenia: GEN FORWARD REVERSE [SONDA] — program ich nie projektuje, tylko ocenia. "
    "W istniejącym projekcie: geny do dopisania lub ponownego przeliczenia.":
        "One gene per line: Gene ID or symbol, optionally followed by: a variant accession "
        "(BRCA1 NM_007294), a target region (TP53 ex4-8 or TP53 500-900) or your own primers "
        "to check: GENE FORWARD REVERSE [PROBE] — the program does not design them, it "
        "evaluates them. In an existing project: genes to add or recompute.",
    "Uwagi do pary": "Issues with the pair",
    "Informacje": "Information",
    "Ostrzeżenia": "Warnings",
    "para użytkownika": "user pair",
    "materiał / RT": "material / RT",
    "Zamówienie oligonukleotydów": "Oligonucleotide order",
    "Arkusz z nazwami, sekwencjami, skalą i oczyszczaniem — do wklejenia w formularz "
    "zamówienia (Excel lub CSV, z zakładką w formacie IDT).":
        "A sheet with names, sequences, scale and purification — to paste into an order form "
        "(Excel or CSV, with a tab in IDT format).",
    "Które pary": "Which pairs",
    "Najlepsza para genu": "Best pair per gene",
    "Wszystkie rekomendowane": "All recommended",
    "Wszystkie pary": "All pairs",
    "Skala syntezy": "Synthesis scale",
    "Oczyszczanie starterów": "Primer purification",
    "Oczyszczanie sondy": "Probe purification",
    "odsalanie": "desalting",
    "Barwnik sondy (5′)": "Probe dye (5′)",
    "Wygaszacz sondy": "Probe quencher",
    "Kody modyfikacji sond różnią się między dostawcami — sprawdź je w formularzu dostawcy.":
        "Probe modification codes differ between suppliers — check them in the supplier's "
        "order form.",
    "Zapisz arkusz…": "Save sheet…",
    "Geny referencyjne": "Reference genes",
    "Arkusz walidacji": "Validation worksheet",
    "Arkusz walidacji ⤓": "Validation sheet ⤓",
    "Punkty krzywej": "Curve points",
    "Powtórzenia": "Replicates",
    "Zapisz arkusz walidacji": "Save validation worksheet",
    "Arkusz Excel do sprawdzenia par w laboratorium: krzywa standardowa z formułami (nachylenie, "
    "wydajność, R²), kontrole NTC i −RT oraz krzywa topnienia z przewidywaną Tm. Wpisujesz tylko "
    "Cq — arkusz ocenia resztę.": "An Excel worksheet for checking the pairs in the lab: standard "
    "curve with formulas (slope, efficiency, R²), NTC and −RT controls and the melt curve with the "
    "predicted Tm. You enter only Cq values — the sheet assesses the rest.",
    "Progi akceptacji (domyślnie wydajność 90–110 %, R² ≥ 0,98) i krotność rozcieńczenia zmienisz "
    "w arkuszu „Kryteria”.": "Acceptance thresholds (default efficiency 90–110%, R² ≥ 0.98) and "
    "the dilution fold can be changed in the “Criteria” sheet.",
    "Brak par do walidacji (żadna para nie spełnia wybranego warunku).": "No pairs to validate "
    "(no pair meets the selected condition).",
    "Geny referencyjne…": "Reference genes…",
    "Dodaj zaznaczone": "Add selected",
    "Zaznacz wszystkie": "Select all",
    "Geny referencyjne dopisuje się do listy genów z bazy — przełącz pole na „Geny z bazy "
    "RefSeq”.": "Reference genes are added to the database gene list — switch the field to "
                "“Genes from RefSeq”.",
    "Zamówienie oligo ⤓": "Oligo order ⤓",
    "Zapisz arkusz zamówienia": "Save the order sheet",
    "Brak par do zamówienia (żadna para nie spełnia wybranego warunku).":
        "No pairs to order (no pair meets the selected condition).",
    "Sprawdzenie par podanych przez użytkownika (program ich nie projektował). Uwagi do "
    "każdej pary — w karcie pary.":
        "Check of pairs supplied by the user (not designed by the program). Issues for each "
        "pair — in the pair card.",
    "para nie daje produktu na żadnym wariancie genu (sprawdź sekwencje, orientację i gen)":
        "the pair gives no product on any variant of the gene (check the sequences, "
        "orientation and gene)",
    "startery nie pasują dokładnie do sekwencji (niedopasowania) — położenie wg reguły "
    "wiązania Primer-BLAST":
        "the primers do not match the sequence exactly (mismatches) — position by the "
        "Primer-BLAST binding rule",
    "zamieniono kolejność: podany „forward” jest starterem reverse":
        "order swapped: the given “forward” is the reverse primer",
    "sonda nie leży w amplikonie (brak dokładnego dopasowania)":
        "the probe is not within the amplicon (no exact match)",
    "sonda: G na końcu 5′ (wygasza fluorofor)": "probe: G at the 5′ end (quenches the dye)",
    "oba startery w jednym egzonie — brak ochrony przed gDNA (obowiązkowo DNaza i kontrola −RT)":
        "both primers in one exon — no gDNA protection (DNase and a −RT control are mandatory)",
    "sonda": "probe",
    "Tm za niska": "Tm too low", "Tm za wysoka": "Tm too high",
    "za mało GC": "GC too low", "za dużo GC": "GC too high",
    "brak G/C na końcu 3′ (GC clamp)": "no G/C at the 3′ end (GC clamp)",
    "brak G/C na końcu 3′": "no G/C at the 3′ end",
    "za dużo G/C w ostatnich 5 nt końca 3′": "too many G/C in the last 5 nt of the 3′ end",
    "spinka": "hairpin",
    "podobieństwo do innej sekwencji": "similarity to another sequence",
    "powtórzenie jednego nukleotydu": "single-nucleotide run",
    "zbyt długie powtórzenie jednego nukleotydu": "single-nucleotide run too long",
    "starter za krótki": "primer too short", "starter za długi": "primer too long",
    "samokomplementarność": "self-complementarity",
    "samokomplementarność końca 3′": "3′ self-complementarity",
    "samokomplementarność (dimer)": "self-complementarity (dimer)",
    "samokomplementarność końca 3′ (dimer 3′)": "3′ self-complementarity (3′ dimer)",
    "zbyt stabilny koniec 3′": "3′ end too stable",
    "niedozwolone znaki (N)": "invalid characters (N)",
    "wiązanie w innym miejscu matrycy": "binding elsewhere on the template",
    "brak produktu na wariantach genu": "no product on the gene's variants",
})
EN.update({
    "Standardowa": "Standard",
    "MGB (krótka)": "MGB (short)",
    "Podwójnie wygaszana": "Double-quenched",
    "Gotowe pary w bazach:": "Ready-made pairs in databases:",
    "Zgodność starterów": "Primer compatibility",
    "rodzaj sondy": "probe type",
    "sonda TaqMan MGB": "TaqMan MGB probe",
})
EN.update({
    "Krzywa topnienia": "Melt curve",
    "Przewidziana krzywa topnienia (−dF/dT)": "Predicted melt curve (−dF/dT)",
    "Liczy się liczba i rozstaw pików; położenie zależy od buforu i barwnika (±2–3 °C). "
    "Model Polanda–Scheragi.":
        "What matters is the number and spacing of peaks; the position depends on buffer and "
        "dye (±2–3 °C). Poland–Scheraga model.",
})
EN.update({
    "Połączenie HTTPS jest przechwytywane przez inny program (np. antywirus ze skanowaniem "
    "HTTPS albo sieć uczelni/firmy), który podstawia własny certyfikat. Program ufa "
    "certyfikatom zaufanym przez Windows — jeśli błąd się powtarza, zainstaluj pakiet "
    "truststore (strona „Środowisko”) albo poproś administratora o dodanie certyfikatu do "
    "zaufanych w Windows. Sprawdzanie certyfikatów nie jest wyłączane — to chroni pobierane "
    "dane.":
        "The HTTPS connection is intercepted by another program (e.g. an antivirus with HTTPS "
        "scanning or a university/company network) that substitutes its own certificate. The "
        "program trusts certificates trusted by Windows — if the error persists, install the "
        "truststore package (“Environment” page) or ask the administrator to add the "
        "certificate to the trusted ones in Windows. Certificate checking is not disabled — "
        "it protects the downloaded data.",
    "truststore — certyfikaty HTTPS z Windows (antywirus, sieć uczelni)":
        "truststore — HTTPS certificates from Windows (antivirus, university network)",
})
EN_NOTES += [
    (r"(.+) \(Primer3\)", "{0} (Primer3)"),
    (r"różnica Tm F/R (.+) °C \(> (.+) °C\)", "F/R Tm difference {0} °C (> {1} °C)"),
    (r"amplikon (\d+) bp poza zakresem (\d+)–(\d+) bp",
     "amplicon {0} bp outside the range {1}–{2} bp"),
    (r"spinka (.+) °C \(> (.+) °C, profil „(.+)”\)", "hairpin {0} °C (> {1} °C, “{2}” profile)"),
    (r"dimer (\d+) °C \(> (.+) °C\)", "dimer {0} °C (> {1} °C)"),
    (r"dimer końca 3′ (\S+) (.+) °C \(> (.+) °C\)", "3′-end dimer {0} {1} °C (> {2} °C)"),
    (r"dimer sonda–starter (.+) °C \(> (.+) °C\)", "probe–primer dimer {0} °C (> {1} °C)"),
    (r"koniec 3′ startera na sondzie (.+) °C \(> (.+) °C\)",
     "primer 3′ end on the probe {0} °C (> {1} °C)"),
    (r"parowanie końców 3′ (\d+) nt \(> (\d+)\)", "3′-end pairing {0} nt (> {1})"),
    (r"powtórzenie jednego nukleotydu ×(\d+)", "single-nucleotide run ×{0}"),
    (r"powtórzenie dinukleotydu ×(\d+)", "dinucleotide repeat ×{0}"),
    (r"miejsce wiązania w strukturze matrycy \(P = (.+)\)",
     "binding site within template structure (P = {0})"),
    (r"brak produktu na referencji (\S+) — położenie podane na (\S+)",
     "no product on the reference {0} — position given on {1}"),
    (r"RT z oligo\(dT\): brak pary spełniającej kryterium w ostatnich (\d+) nt transkryptu — "
     r"pary z całego transkryptu; przy RT z oligo\(dT\) rozważ starter losowy lub mieszaninę "
     r"starterów",
     "oligo(dT)-primed RT: no pair meeting the criterion within the last {0} nt of the "
     "transcript — pairs from the whole transcript; with oligo(dT) RT consider random primers "
     "or a primer mix"),
    (r"region docelowy: (.+)", "target region: {0}"),
    (r"egzony (\d+)–(\d+) \((.+)\)", "exons {0}–{1} ({2})"),
    (r"egzon (\d+) \((.+)\)", "exon {0} ({1})"),
    (r"ostatnie (\d+) nt \(RT z oligo\(dT\)\)", "last {0} nt (oligo(dT) RT)"),
    (r"Region docelowy: region (.+): (\S+) ma (\d+) egzon\(ów\)",
     "Target region: region {0}: {1} has {2} exon(s)"),
    (r"Region docelowy: region (.+): poza transkryptem (\S+) \((\d+) nt\)",
     "Target region: region {0}: outside the transcript {1} ({2} nt)"),
    (r"W regionie docelowym \((.+)\) warianty docelowe nie mają wspólnego odcinka "
     r"wystarczającego na amplikon\.",
     "In the target region ({0}) the target variants have no shared stretch long enough for "
     "an amplicon."),
    (r"(.+) Region docelowy: (.+)\.", "{0} Target region: {1}."),
    (r"uwagi: (\d+)", "issues: {0}"),
]
EN.update({
    "Geny z bazy RefSeq": "Genes from RefSeq",
    "Własne sekwencje (FASTA)": "Own sequences (FASTA)",
    "własne sekwencje (FASTA)": "own sequences (FASTA)",
    "Sekwencje bez intronów (bakterie, wirusy RNA, konstrukty cDNA)":
        "Sequences without introns (bacteria, RNA viruses, cDNA constructs)",
    "Własne sekwencje transkryptów (np. organizm bez RefSeq, konstrukt, wirus): jeden rekord "
    "FASTA na wariant. Granice egzonów zaznacz znakiem „|” w sekwencji — bez nich nie ma "
    "ochrony przed gDNA. W nagłówku opcjonalnie: gene=NAZWA (warianty jednego genu; najlepiej "
    "oficjalny symbol, żeby BLAST rozpoznał ten sam gen), main (wariant główny), region=ex3-5. "
    "SNP nie są sprawdzane; off-target — gdy jest baza BLAST wybranego organizmu.":
        "Your own transcript sequences (e.g. an organism without RefSeq, a construct, a virus): "
        "one FASTA record per variant. Mark exon boundaries with “|” in the sequence — without "
        "them there is no gDNA protection. Optional header tags: gene=NAME (variants of one "
        "gene; preferably the official symbol so that BLAST recognises the same gene), main "
        "(main variant), region=ex3-5. SNPs are not checked; off-target — when the selected "
        "organism has a BLAST database.",
    "Gotowe do projektowania z własnych sekwencji.": "Ready to design from your own sequences.",
    "Gotowe do projektowania z własnych sekwencji — bez bazy BLAST RNA kontrola off-target nie "
    "zostanie wykonana.":
        "Ready to design from your own sequences — without an RNA BLAST database the "
        "off-target check will not be run.",
    "rekord FASTA": "FASTA record",
    "własne sekwencje (FASTA) — SNP nie sprawdzano": "own sequences (FASTA) — SNPs not checked",
    "w sekwencjach nie zaznaczono granic egzonów („|”) — brak ochrony przed gDNA; zaznacz egzony "
    "albo oznacz sekwencje jako pozbawione intronów":
        "no exon boundaries (“|”) marked in the sequences — no gDNA protection; mark the exons "
        "or flag the sequences as intronless",
    "cel bez intronów (np. bakterie, wirusy RNA, konstrukty cDNA): starter na złączu niemożliwy "
    "— obowiązkowo DNaza i kontrola −RT":
        "target without introns (e.g. bacteria, RNA viruses, cDNA constructs): a primer on a "
        "junction is impossible — DNase and a −RT control are mandatory",
    "Plik FASTA": "FASTA file",
})
EN_NOTES += [
    (r"rekord (\S+): niedozwolone znaki (\S+) \(dozwolone: A C G T U N i „\|” na granicy egzonów\)",
     "record {0}: invalid characters {1} (allowed: A C G T U N and “|” at exon boundaries)"),
    (r"rekord (\S+): (\d+) nt — za długi \(max (\d+)\)", "record {0}: {1} nt — too long (max {2})"),
    (r"Sekwencje FASTA: (.+)", "FASTA sequences: {0}"),
]
NOTE_PATTERNS = [(re.compile(p, re.S), t) for p, t in EN_NOTES]


def _sub_steps(s: str) -> str:
    return re.sub(r"amplikon (\d+)–(\d+)", r"amplicon \1–\2", s)


def _from_patterns(s, patterns):
    for rx, tpl in patterns:
        m = rx.fullmatch(s)
        if m:
            if tpl is None:
                return None
            groups = [tr(g) if g is not None else "" for g in m.groups()]
            return tpl.format(*groups)
    return None


_UPPER = {}


def _upper_map():
    if not _UPPER:
        for k, v in EN.items():
            _UPPER.setdefault(k.upper(), v.upper())
    return _UPPER


def tr(s):
    """The translation of a ready Polish text (when LANG == "en")."""
    if LANG != "en" or not isinstance(s, str) or not s.strip():
        return s
    if s in EN:
        return EN[s]
    stripped = s.strip()
    if stripped != s and stripped in EN:
        return s.replace(stripped, EN[stripped])
    if stripped != s:
        inner = tr(stripped)
        if inner != stripped:
            return s.replace(stripped, inner)
    if s.isupper():
        up = _upper_map().get(s)
        if up:
            return up
    for lead in (" · ", " — ", "; ", "✓ ", "✕ ", "! ", "• ", "▶  ", "▶ "):
        if s.startswith(lead) and len(s) > len(lead):
            return lead + tr(s[len(lead):])
    out = _from_patterns(s, PATTERNS)
    if out is not None:
        return out
    out = _from_patterns(s, NOTE_PATTERNS)
    if out is not None:
        return _sub_steps(out)
    # fragmentami: linie, zdania „; ”, „ · ”, „ — ”, „: ”
    for sep in ("\n", "; ", " · ", " — ", ": "):
        if sep in s:
            parts = s.split(sep)
            res = sep.join(tr(p) for p in parts)
            if res != s:
                return res
    if _DEBUG and (_PL_CHARS.search(s) or _PL_WORDS.search(s)):
        MISSING.add(s)
    return s


# ══════════════════════════════════════════════════════════════════════════════
#  LOG SILNIKA (komunikaty w oknie „Przebieg”)
# ══════════════════════════════════════════════════════════════════════════════
_LOG = [
    (r"Tryb: (.+)", "Mode: {0}"),
    (r"Zrodlo sekwencji: pobrane dane organizmu \((.+)\)",
     "Sequence source: downloaded organism data ({0})"),
    (r"Zrodlo sekwencji: plik GenBank \((.+)\)", "Sequence source: GenBank file ({0})"),
    (r"Zrodlo sekwencji: cel DNA — wklejona sekwencja regionu albo wspolrzedne "
     r"w bazie genomu",
     "Sequence source: DNA target — a pasted region sequence or coordinates in the "
     "genome database"),
    (r"Profil: (\S+) \| struktury oceniane w warunkach REAKCJI: Mg2\+ (.+) mM, dNTP (.+) mM, "
     r"starter (.+) nM \| progi: spinka <= (.+), dimer <= (.+), dimer 3' <= (.+) °C, koniec 3' "
     r"<= (\d+) \((.+)\)",
     "Profile: {0} | structures evaluated in REACTION conditions: Mg2+ {1} mM, dNTP {2} mM, "
     "primer {3} nM | thresholds: hairpin <= {4}, dimer <= {5}, 3' dimer <= {6} °C, 3' end <= "
     "{7} ({8})"),
    (r"Profil: (\S+) \| struktury oceniane w warunkach domyslnych Primer3 \| (.+)",
     "Profile: {0} | structures evaluated in default Primer3 conditions | {1}"),
    (r"Do przetworzenia: (\d+) genow -> (.+)", "To process: {0} genes -> {1}"),
    (r"Zrodlo sekwencji: wlasne sekwencje \(FASTA\)",
     "Sequence source: own sequences (FASTA)"),
    (r"Brak zrodla sekwencji: wskaz pobrane dane \(--local-db\), wlasna sekwencje \(FASTA\) "
     r"albo plik GenBank \(--gb\)",
     "No sequence source: point to downloaded data (--local-db), your own sequence (FASTA) "
     "or a GenBank file (--gb)"),
    (r"Własne sekwencje \(FASTA\): (\d+) rekord\(ów\)(.*)",
     "Own sequences (FASTA): {0} record(s){1}"),
    (r"Region docelowy: (.+) — pozycje (\d+)–(\d+)", "Target region: {0} — positions {1}–{2}"),
    (r"Region docelowy: (.+)", "Target region: {0}"),
    (r"Sprawdzanie (\d+) par\(y\) uzytkownika; referencja: (\S+) \((.+)\)",
     "Checking {0} user pair(s); reference: {1} ({2})"),
    (r"Brak pary spelniajacej kryterium w ostatnich (\d+) nt — projektuje na calym transkrypcie",
     "No pair meeting the criterion within the last {0} nt — designing on the whole transcript"),
    (r"GEN: (.+?)(  \(wariant glowny wskazany: (.+)\))?",
     "GENE: {0}{1}"),
    (r"Dane lokalne: Gene ID (.+) \((.+)\), (\d+) wariantow",
     "Local data: Gene ID {0} ({1}), {2} variants"),
    (r"Dane lokalne: (.+)", "Local data: {0}"),
    (r"(\S+)\s+(\d+) nt\s+(\d+) ex \[(\S+)\](.*)", None),     # linia wariantu — bez zmian
    (r"Wariant glowny: (\S+) \((.+)\), (\d+) nt, (\d+) zlacz E-E",
     "Main variant: {0} ({1}), {2} nt, {3} E-E junctions"),
    (r"Zlacza unikalne dla wariantu glownego: (\d+)/(\d+) \(wzgledem (\d+) wariantow\)",
     "Junctions unique to the main variant: {0}/{1} (vs {2} variants)"),
    (r"Referencja: (\S+) \((.+)\); warianty docelowe \(kodujace, nie-NMD\): (\d+)",
     "Reference: {0} ({1}); target variants (coding, non-NMD): {2}"),
    (r"Regiony wspolne: (\d+) blokow / (\d+) nt; zlacza wspolne: (\d+)/(\d+)",
     "Shared regions: {0} blocks / {1} nt; shared junctions: {2}/{3}"),
    (r"\[(.+); koniec 3' <= (\d+)\] Primer3: (\d+) -> EEJ: (\d+) -> struktury: (\d+) -> "
     r"matryca: (\d+) -> tylko wariant glowny: (\d+)",
     "[{0}; 3' end <= {1}] Primer3: {2} -> EEJ: {3} -> structures: {4} -> template: {5} -> "
     "main variant only: {6}"),
    (r"\[(.+); koniec 3' <= (\d+)\] Primer3: (\d+) -> ochrona gDNA: (\d+) -> struktury: (\d+) -> "
     r"matryca: (\d+) -> wszystkie warianty: (\d+)",
     "[{0}; 3' end <= {1}] Primer3: {2} -> gDNA protection: {3} -> structures: {4} -> "
     "template: {5} -> all variants: {6}"),
    (r"Off-target \(RNA\): blastn na (.+) dla (\d+) par", "Off-target (RNA): blastn on {0} for {1} pairs"),
    (r"gDNA/pseudogeny: blastn na (.+) dla (\d+) par", "gDNA/pseudogenes: blastn on {0} for {1} pairs"),
    (r"\[#(\d+)\] RNA: (.+)", "[#{0}] RNA: {1}"),
    (r"\[#(\d+)\] gDNA: (.+)", "[#{0}] gDNA: {1}"),
    (r"Zapisano: (.+) \(report\.html, report\.pdf, primers\.xlsx/\.tsv/\.json\) \[status: (.+)\]",
     "Saved: {0} (report.html, report.pdf, primers.xlsx/.tsv/.json) [status: {1}]"),
    (r"GOTOWE\. Geny z parami: (\d+)/(\d+) \| z para (specyficzna|pan-izoformowa): (\d+) \| "
     r"z rekomendowana: (\d+)",
     "DONE. Genes with pairs: {0}/{1} | with {2} pair: {3} | with recommended: {4}"),
    (r"Otworz: (.+)", "Open: {0}"),
    (r"^Zapisano: (\S+)$", "Saved: {0}"),
    (r"SNP \(Ensembl/dbSNP, MAF >= (.+)\) dla (\d+) par",
     "SNP (Ensembl/dbSNP, MAF >= {0}) for {1} pairs"),
    (r"\[#(\d+)\] SNP: (.+)", "[#{0}] SNP: {1}"),
    (r"SNP: brak polaczenia z Ensembl \((.+)\) — kontrola pominieta",
     "SNP: no connection to Ensembl ({0}) — check skipped"),
    (r"SNP: blad Ensembl \((.+)\) — kontrola pominieta", "SNP: Ensembl error ({0}) — check skipped"),
    (r"Struktura amplikonu: blad \((.+)\)", "Amplicon structure: error ({0})"),
    (r"SNP: Ensembl nie ma danych o wariantach dla (.+) — pominieto",
     "SNP: Ensembl has no variant data for {0} — skipped"),
    (r"PRZERWANO — zapisuje raport dla genow juz przetworzonych",
     "STOPPED — saving the report for genes already processed"),
    (r"Brak bazy BLAST RNA: kontrola innych genow NIE zostanie wykonana \(zalecane: (.+)\)",
     "No RNA BLAST database: other genes will NOT be checked (recommended: {0})"),
    (r"Brak ViennaRNA — test dostepnosci matrycy POMINIETY \(pip install ViennaRNA\)",
     "ViennaRNA missing — template accessibility test SKIPPED (pip install ViennaRNA)"),
    (r"ESearch: rozwiazuje symbol '(.+)' -> Gene ID \(taxid (\d+)\)",
     "ESearch: resolving symbol '{0}' -> Gene ID (taxid {1})"),
    (r"-> Gene ID (\d+) \(oficjalny symbol: (.+)\) \[zweryfikowano\]",
     "-> Gene ID {0} (official symbol: {1}) [verified]"),
    (r"ELink: szukam RNA RefSeq dla Gene ID (\d+)", "ELink: searching RefSeq RNA for Gene ID {0}"),
    (r"-> (\d+) rekordow nuccore", "-> {0} nuccore records"),
    (r"EFetch: pobieram (\d+) rekordow GenBank", "EFetch: downloading {0} GenBank records"),
    (r"NCBI proba (\d+)/(\d+) nieudana \((.+)\); ponawiam za (.+)",
     "NCBI attempt {0}/{1} failed ({2}); retrying in {3}"),
    (r"Blad przetwarzania '(.+)': (.+)", "Processing error '{0}': {1}"),
    (r"Raport HTML nieudany: (.+)", "HTML report failed: {0}"),
    (r"Raport zbiorczy HTML nieudany: (.+)", "Summary HTML report failed: {0}"),
    (r"Nie zapisano JSON dla (.+): (.+)", "JSON not saved for {0}: {1}"),
    (r"Wskazany wariant (.+) nie nalezy do genu — wybieram automatycznie",
     "The specified variant {0} does not belong to the gene — choosing automatically"),
    (r"Primer3 blad: (.+)", "Primer3 error: {0}"),
    (r"Uzywam lokalnego GenBank \(pojedynczy gen\)", "Using a local GenBank file (single gene)"),
    (r"GenBank lokalnie: (.+)", "Local GenBank: {0}"),
    (r"Brak openpyxl — pomijam Excel", "openpyxl missing — skipping Excel"),
]
LOG_PATTERNS = [(re.compile(p, re.S), t) for p, t in _LOG]


def tr_log(msg: str) -> str:
    """An engine message in the current language (keeping the indentation)."""
    if LANG != "en":
        return msg
    body = msg.lstrip()
    indent = msg[:len(msg) - len(body)]
    for rx, tpl in LOG_PATTERNS:
        m = rx.fullmatch(body)
        if m:
            if tpl is None:
                return msg
            return indent + tpl.format(*[tr(g) if g else "" for g in m.groups()])
    out = tr(body)                 # np. uwagi genu (gene.note)
    return indent + out

# ── a custom organism from files, "My organisms" ────────────────────────────
EN.update({
    "Startery można projektować dla każdego organizmu, który ma w NCBI RefSeq genom z adnotacją "
    "transkryptów, albo dla własnego organizmu z plików (genom + GTF/GFF3 lub transkryptom). "
    "Każdy organizm ma własny folder danych i bazy BLAST.":
        "Primers can be designed for any organism that has an NCBI RefSeq genome with transcript "
        "annotation, or for your own organism from files (genome + GTF/GFF3 or a "
        "transcriptome). Each organism has its own data folder and BLAST databases.",
    "Moje organizmy": "My organisms",
    "Dodaj własny organizm z plików…": "Add your own organism from files…",
    "Organizmy wybrane wcześniej z NCBI i dodane z własnych plików (genom + GTF/GFF3 albo "
    "transkryptom). Usunięcie organizmu usuwa też jego dane z folderu programu.":
        "Organisms chosen earlier from NCBI and added from your own files (genome + GTF/GFF3 or "
        "a transcriptome). Removing an organism also deletes its data from the program folder.",
    "Wybierz": "Select",
    "Usuń": "Remove",
    "Własny organizm z plików": "Own organism from files",
    "Dla organizmu spoza NCBI RefSeq albo z inną adnotacją (Ensembl, GENCODE, FlyBase, WormBase, "
    "własne złożenie genomu). Program zbuduje z plików indeks transkryptów i bazy BLAST — dalej "
    "wszystko działa jak dla organizmów z NCBI.":
        "For an organism outside NCBI RefSeq or with a different annotation (Ensembl, GENCODE, "
        "FlyBase, WormBase, your own genome assembly). The program builds a transcript index and "
        "BLAST databases from the files — after that everything works as for organisms from "
        "NCBI.",
    "Nazwa organizmu": "Organism name",
    "np. Nothobranchius furzeri": "e.g. Nothobranchius furzeri",
    "Wersja genomu / adnotacji": "Genome / annotation version",
    "opcjonalnie, np. GRCz11, Ensembl 113": "optional, e.g. GRCz11, Ensembl 113",
    "Pliki": "Files",
    "Genom + adnotacja": "Genome + annotation",
    "Transkryptom": "Transcriptome",
    "Genom (FASTA)": "Genome (FASTA)",
    "Adnotacja (GTF / GFF3)": "Annotation (GTF / GFF3)",
    "Transkrypty (FASTA)": "Transcripts (FASTA)",
    "Wybierz plik…": "Choose file…",
    "Dodaj organizm": "Add organism",
    "Transkryptom (np. Ensembl cDNA, Trinity): gen rozpoznawany z nagłówków (gene:…, "
    "gene_symbol:…, gene=…, Trinity …_g1_i1). Bez genomu nie ma granic egzonów — startery nie "
    "będą chronione przed gDNA (DNaza i kontrola −RT obowiązkowo), a strategia „wariant główny” "
    "wymaga złączy — użyj pan-izoformowej.":
        "Transcriptome (e.g. Ensembl cDNA, Trinity): the gene is recognised from the headers "
        "(gene:…, gene_symbol:…, gene=…, Trinity …_g1_i1). Without a genome there are no exon "
        "boundaries — primers will not be protected against gDNA (DNase and a −RT control are "
        "mandatory), and the “main variant” strategy needs junctions — use pan-isoform.",
    "Nazwy sekwencji w adnotacji muszą odpowiadać nagłówkom genomu (np. 1 / chr1) — pliki z tego "
    "samego złożenia i wydania. Pliki mogą być spakowane (.gz). Duży genom: budowa trwa "
    "kilkanaście minut.":
        "Sequence names in the annotation must match the genome headers (e.g. 1 / chr1) — files "
        "from the same assembly and release. Files may be compressed (.gz). Large genome: "
        "building takes a dozen or so minutes.",
    "Podaj nazwę organizmu.": "Enter the organism name.",
    "Podaj nazwę organizmu": "Enter the organism name",
    "Wskaż istniejący plik: ": "Choose an existing file: ",
    "genom (FASTA)": "genome (FASTA)",
    "adnotacja (GTF / GFF3)": "annotation (GTF / GFF3)",
    "transkrypty (FASTA)": "transcripts (FASTA)",
    "To nie jest plik FASTA (brak „>” w pierwszej linii): ":
        "This is not a FASTA file (no “>” in the first line): ",
    "Organizm o tej nazwie i wersji jest już na liście „Moje organizmy” — usuń go albo podaj inną "
    "wersję.":
        "An organism with this name and version is already in “My organisms” — remove it or enter "
        "another version.",
    "Nie rozpoznano formatu adnotacji (oczekiwany GTF albo GFF3, 9 kolumn rozdzielonych "
    "tabulatorem)":
        "Annotation format not recognised (GTF or GFF3 expected, 9 tab-separated columns)",
    "Ten organizm nie ma pliku genomu — dodano go z samego transkryptomu.":
        "This organism has no genome file — it was added from a transcriptome only.",
    "Zbuduj dane z plików organizmu": "Build data from the organism's files",
    "Zbuduj bazę RNA z plików organizmu": "Build the RNA database from the organism's files",
    "Zbuduj bazę genomową z pliku genomu": "Build the genome database from the genome file",
    "Czytam adnotację …": "Reading the annotation …",
    "Indeks sekwencji": "Sequence index",
    "transkryptom bez granic egzonów — brak ochrony przed gDNA":
        "transcriptome without exon boundaries — no gDNA protection",
    "Ensembl canonical": "Ensembl canonical",
    "najdłuższy kodujący": "longest coding",
    "własne pliki": "own files",
})

# ── the certificate of a program intercepting HTTPS ─────────────────────────
EN.update({
    "Certyfikaty HTTPS zaufane w GyraCore": "HTTPS certificates trusted in GyraCore",
})
_P_CERT = [(r"(.+) — dodane po błędzie certyfikatu \(antywirus / sieć uczelni\)",
            "{0} — added after a certificate error (antivirus / university network)")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_CERT]

# ── organism data versions, the "My organisms" window ───────────────────────
EN.update({
    "Zarządzaj organizmami…": "Manage organisms…",
    "Wybierz z listy albo wpisz nazwę łacińską lub taxid (np. Felis catus, 9685). Wersje danych, "
    "aktualizacje i własne organizmy z plików — „Zarządzaj organizmami…”.":
        "Pick from the list or type a Latin name or taxid (e.g. Felis catus, 9685). Data versions, "
        "updates and your own organisms from files — “Manage organisms…”.",
    "Każda wersja danych ma własny folder (data/organisms/<gatunek>/<wersja>) — nowa nigdy nie "
    "nadpisuje starej. Projekt i raport zapisują, na której wersji powstały startery.":
        "Each data version has its own folder (data/organisms/<species>/<version>) — a new one "
        "never overwrites an old one. The project and the report record which version the "
        "primers were designed on.",
    "Usuń organizm (wszystkie wersje)": "Remove organism (all versions)",
    "Używaj": "Use",
    "Pobierz": "Download",
    "Zbuduj": "Build",
    "Zamknij": "Close",
    "Szukaj…": "Search…",
    "Dodaj z NCBI": "Add from NCBI",
    "nazwa łacińska albo taxid": "Latin name or taxid",
    "organizm w użyciu — najpierw wybierz inny": "organism in use — select another one first",
    "Dodaj nową wersję z plików…": "Add a new version from files…",
    "Sprawdź ponownie": "Check again",
    "Sprawdzam wydania adnotacji w NCBI…": "Checking annotation releases in NCBI…",
    "Nie udało się pobrać listy wydań z NCBI (brak sieci?) — pobrane wersje działają normalnie.":
        "Could not get the list of releases from NCBI (no network?) — downloaded versions work "
        "normally.",
    "Masz wszystkie wydania dostępne w NCBI.": "You have all releases available in NCBI.",
    "Brak organizmów pasujących do wyszukiwania.": "No organisms match the search.",
    "Wybierz organizm z listy po lewej.": "Select an organism from the list on the left.",
    "Szukam w NCBI…": "Searching NCBI…",
    "Ta wersja tego organizmu jest już na liście „Moje organizmy” — usuń ją albo podaj inną "
    "wersję.":
        "This version of the organism is already in “My organisms” — remove it or enter another "
        "version.",
    "wersja danych": "data version",
    "Dane sekwencji (wersja)": "Sequence data (version)",
    "najnowsze w NCBI": "newest in NCBI",
    "własne pliki": "own files",
    "transkryptom": "transcriptome",
})
_P_VER = [
    (r"pobrane (\d{4}-\d{2}-\d{2}) \(wydanie nieznane\)", "downloaded {0} (release unknown)"),
    (r"(.+): własne pliki \((.*)\)", "{0}: own files ({1})"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_VER]
EN.update({"Sprawdzam stan danych…": "Checking the data status…"})
EN.update({"indeks transkryptów": "transcript index", "struktura egzonów": "exon structure",
           "baza BLAST RNA": "RNA BLAST database", "baza BLAST genomowa": "genome BLAST database"})
_P_STEP = [(r"Krok (\d+)/(\d+) — (.+?) …", "Step {0}/{1} — {2} …"),
           (r"Krok (\d+)/(\d+) — (.+?): (.+)", "Step {0}/{1} — {2}: {3}")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_STEP]
EN.update({"pobieranie danych GenBank RNA": "downloading GenBank RNA data",
           "budowa indeksu transkryptów": "building the transcript index",
           "pobieranie FASTA": "downloading FASTA", "budowa bazy BLAST": "building the BLAST database",
           "indeks transkryptów z plików": "transcript index from files", "Gotowe": "Done"})

# ── the data record, a copy of the files ────────────────────────────────────
EN.update({
    "Zachowaj kopię plików": "Keep a copy of the files",
    "w folderze programu — do odtworzenia danych (adnotacja: zawsze)":
        "in the program folder — to rebuild the data (annotation: always)",
    "kopia plików źródłowych": "copy of the source files",
    "metryczka danych (SHA-256)": "data record (SHA-256)",
    "transkrypty (GenBank)": "transcripts (GenBank)", "transkrypty (FASTA)": "transcripts (FASTA)",
    "adnotacja genomu": "genome annotation", "genom (FASTA)": "genome (FASTA)",
    "plik źródłowy": "source file",
})
_P_PROV = [(r"Kopiuję (.+)", "Copying {0}"), (r"SHA-256: (.+)", "SHA-256: {0}")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_PROV]
EN.update({"Czytam adnotację": "Reading the annotation"})
_P_MISC = [(r"Buduję bazę BLAST (\S+)( …)?", "Building the BLAST database {0}{1}"),
           (r"z genomu i adnotacji \((\S+)\)", "from the genome and annotation ({0})"),
           (r"wieloegzonowych: ([\d ]+)", "multi-exon: {0}")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_MISC]
EN.update({"Usuń dane": "Delete data",
           "Organizm wbudowany — usunąć można tylko pobrane dane jego wersji.":
               "Built-in organism — only the downloaded data of its versions can be deleted."})

# ── Ensembl ────────────────────────────────────────────────────────────────────
EN.update({
    "Dodaj z Ensembl": "Add from Ensembl",
    "Szukaj tego organizmu w Ensembl": "Search this organism in Ensembl",
    "inna adnotacja (np. Ensembl canonical) i jej wydania":
        "a different annotation (e.g. Ensembl canonical) and its releases",
    "Sprawdzam wydania w Ensembl…": "Checking releases in Ensembl…",
    "Szukam w Ensembl…": "Searching Ensembl…",
    "Masz wszystkie wydania dostępne w Ensembl.": "You have all releases available in Ensembl.",
    "Nie udało się pobrać listy wydań z serwera (brak sieci?) — pobrane wersje działają normalnie.":
        "Could not get the list of releases from the server (no network?) — downloaded versions "
        "work normally.",
    "pobieranie transkryptów i adnotacji Ensembl": "downloading Ensembl transcripts and annotation",
})
EN.update({"jedyny wariant": "only variant",
           "cel bez intronów (bakterie, archeony, większość wirusów): starter na złączu niemożliwy — obowiązkowo DNaza i kontrola −RT":
               "target without introns (bacteria, archaea, most viruses): a primer on a junction is impossible — DNase and a −RT control are mandatory",
           "brak struktury egzonów (transkryptom bez genomu) — pary bez ochrony przed gDNA; obowiązkowo DNaza i kontrola −RT":
               "no exon structure (transcriptome without a genome) — pairs without gDNA protection; DNase and a −RT control are mandatory",
           "locus genu docelowego (oczekiwany)": "target gene locus (expected)"})

# ── bakterie, wirusy, gospodarz ────────────────────────────────────────────────
EN.update({
    "Kontrola gospodarza": "Host check",
    "brak": "none",
    "np. człowiek dla bakterii lub wirusa: para nie może dawać produktu na transkryptach (i "
    "genomie) gospodarza — dane gospodarza z „Moje organizmy”":
        "e.g. human for a bacterium or virus: the pair must not give a product on the host's "
        "transcripts (and genome) — host data from “My organisms”",
    "Gospodarz": "Host",
    "gospodarz": "host",
    "Gospodarz (specyficzność)": "Host (specificity)",
    "pobieranie genomu i adnotacji": "downloading the genome and annotation",
    "transkrypty z genomu": "transcripts from the genome",
})
_P_HOST = [(r"(.+): żaden produkt na transkryptomie( i genomie)? gospodarza \(ta sama reguła "
            r"wiązania, BLAST\) — inaczej para nie jest rekomendowana",
            "{0}: no product on the host transcriptome{1} (same binding rule, BLAST) — "
            "otherwise the pair is not recommended"),
           (r" i genomie", " and genome")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_HOST]
EN.update({"Organizm bez intronów": "Organism without introns",
           "bakterie, archeony, większość wirusów — pary bez złącza":
               "bacteria, archaea, most viruses — pairs without a junction"})
EN.update({"Zwierzęta i rośliny — NCBI RefSeq": "Animals and plants — NCBI RefSeq",
           "Bakterie — bez intronów": "Bacteria — no introns", "Wirusy — bez intronów": "Viruses — no introns",
           "Grzyby i pierwotniaki": "Fungi and protists", "Rośliny — Ensembl Plants": "Plants — Ensembl Plants"})
EN.update({"Zwierzęta i rośliny — NCBI RefSeq": "Animals and plants — NCBI RefSeq",
           "Bakterie — bez intronów": "Bacteria — no introns", "Wirusy — bez intronów": "Viruses — no introns",
           "Grzyby i pierwotniaki": "Fungi and protists", "Rośliny — Ensembl Plants": "Plants — Ensembl Plants"})
EN.update({
    "Startery można projektować dla organizmów z NCBI RefSeq (zwierzęta, rośliny, grzyby, "
    "pierwotniaki, bakterie, wirusy), z Ensembl / Ensembl Genomes albo dla własnego organizmu "
    "z plików. Każda wersja danych organizmu ma własny folder i bazy BLAST.":
        "Primers can be designed for organisms from NCBI RefSeq (animals, plants, fungi, "
        "protists, bacteria, viruses), from Ensembl / Ensembl Genomes, or for your own organism "
        "from files. Each data version of an organism has its own folder and BLAST databases.",
    "Moje organizmy": "My organisms",
})
EN.update({"Pokaż starsze wydania": "Show older releases",
           "numerowane wydania sprzed 2023 (np. AR109) — sprawdzanie trwa dłużej":
               "numbered releases before 2023 (e.g. AR109) — checking takes longer",
           "starsze wydanie": "older release"})
EN.update({
    "np. człowiek dla bakterii lub wirusa albo mysz przy ksenoprzeszczepie ludzkiego guza: para "
    "nie może dawać produktu na transkryptach (i genomie) gospodarza — dane gospodarza z „Moje "
    "organizmy”":
        "e.g. human for a bacterium or virus, or mouse for a human tumour xenograft: the pair must "
        "not give a product on the host's transcripts (and genome) — host data from “My "
        "organisms”",
    "sonda–starter": "probe–primer",
})

# ── a transcript in the opposite orientation (antisense) in the off-target list ──
_P_ANTI = [
    (r"(.+) — orientacja przeciwna \(transkrypt antysensowny\?\)",
     "{0} — opposite orientation (antisense transcript?)"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_ANTI]

# ── analizator oligo ──
EN.update({
    "Analizator oligo": "Oligo analyzer",
    "Licencja": "License",
    "Sekwencje": "Sequences",
    "Wklej starter, sondę albo dowolny oligonukleotyd (5′→3′, 8–60 nt). Drugie oligo jest "
    "opcjonalne — wtedy program liczy też dimery między nimi.":
        "Paste a primer, a probe or any oligonucleotide (5′→3′, 8–60 nt). The second oligo is "
        "optional — then the program also computes the dimers between them.",
    "Oligo 1": "Oligo 1",
    "Oligo 2 (opcjonalnie)": "Oligo 2 (optional)",
    "Starter": "Primer",
    "Sonda": "Probe",
    "Analizuj": "Analyze",
    "Warunki i progi": "Conditions and thresholds",
    "Tm i struktury liczone modelem termodynamicznym Primer3 (SantaLucia) w warunkach z karty "
    "„4. Warunki reakcji” na stronie projektowania; progi i reguły jak przy projektowaniu.":
        "Tm and structures computed with the Primer3 thermodynamic model (SantaLucia) in the "
        "conditions from the “4. Reaction conditions” card on the design page; thresholds and "
        "rules as in design.",
    "Wynik": "Result",
    "Wklej sekwencję i kliknij „Analizuj”.": "Paste a sequence and click “Analyze”.",
    "pusta sekwencja": "empty sequence",
})
_P_OLIGO = [
    (r"niedozwolone znaki: (.+) \(tylko A, C, G, T/U\)",
     "invalid characters: {0} (only A, C, G, T/U)"),
    (r"długość (\d+) nt — dozwolone (\d+)–(\d+) nt", "length {0} nt — allowed {1}–{2} nt"),
    (r"spinka (.+) °C \(> (.+) °C\)", "hairpin {0} °C (> {1} °C)"),
    (r"homodimer (.+) °C \(> (.+) °C\)", "homodimer {0} °C (> {1} °C)"),
    (r"heterodimer (.+) °C \(> (.+) °C\)", "heterodimer {0} °C (> {1} °C)"),
    (r"dimer końca 3′ (.*?)(\S+) °C \(> (.+) °C\)", "3′-end dimer {0}{1} °C (> {2} °C)"),
    (r"parowanie końca 3′ (\d+) nt \(> (\d+)\)", "3′-end pairing {0} nt (> {1})"),
    (r"parowanie końców 3′ (\d+) nt \(> (\d+)\)", "3′-end pairing {0} nt (> {1})"),
    (r"poly-X (\d+) \(> (\d+)\)", "poly-X {0} (> {1})"),
    (r"powtórzenie dinukleotydu ×(\d+) \(> (\d+)\)", "dinucleotide repeat ×{0} (> {1})"),
    (r"różnica Tm (.+) °C \(> (.+) °C\)", "Tm difference {0} °C (> {1} °C)"),
    (r"długość (\d+) nt \(program: (.+)\)", "length {0} nt (program: {1})"),
    (r"GC (.+) % \(program: (.+) %\)", "GC {0}% (program: {1}%)"),
    (r"Tm (.+) °C \(program: (.+) °C, warunki Primer3\)",
     "Tm {0} °C (program: {1} °C, Primer3 conditions)"),
    (r"brak G/C na końcu 3′ \(program: ≥ (\d+)\)", "no G/C at the 3′ end (program: ≥ {0})"),
    (r"G/C w 5 ostatnich nt: (\d+) \(program: ≤ (\d+)\)",
     "G/C in the last 5 nt: {0} (program: ≤ {1})"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_OLIGO]

# ── cel DNA (region genomu) ──
EN.update({
    "Region DNA": "DNA region",
    "region DNA": "DNA region",
    "Pary": "Pairs",
    "cel DNA (region genomu) — specyficzność liczona na genomie: inne miejsca niż własny "
    "region; kontrola transkryptów i ochrona przed gDNA nie dotyczą celu DNA; SNP nie "
    "sprawdzano": "DNA target (genomic region) — specificity computed on the genome: sites "
                  "other than the own region; the transcript check and gDNA protection do not "
                  "apply to a DNA target; SNPs not checked",
    "brak bazy BLAST genomu — specyficzność NIE sprawdzona (pobierz genom w „Dane i bazy”)":
        "no genome BLAST database — specificity NOT checked (download the genome in “Data & "
        "databases”)",
    "współrzędne wymagają pobranego genomu (baza BLAST genomu; „Dane i bazy” → „Pobierz też "
    "genom”) — albo wklej sekwencję regionu (FASTA)":
        "coordinates require the downloaded genome (genome BLAST database; “Data & databases” → "
        "“Also download the genome”) — or paste the region sequence (FASTA)",
    "nie dotyczy — cel DNA (region genomu)": "not applicable — DNA target (genomic region)",
    "nie dotyczy (cel DNA)": "not applicable (DNA target)",
    "not_run (brak bazy genomu)": "not run (no genome database)",
    "brak produktu w regionie (genom)": "no product in the region (genome)",
    "produkt w regionie docelowym nie znaleziony w genomie — sprawdź wersję genomu i sekwencję":
        "product in the target region not found in the genome — check the genome version and "
        "the sequence",
    "Cel DNA (ChIP-qPCR, promotor, region genomu): jeden region w linii — współrzędne w pobranym "
    "genomie (chr1:1000000-1000400 NAZWA; numeracja od 1, max 20 000 nt) albo rekord FASTA "
    "z sekwencją DNA. Opcjonalnie region=100-300 (pozycje w regionie). Specyficzność liczona na "
    "genomie wybranego organizmu (inne miejsca niż własny region) — wymaga pobranego genomu; "
    "strategia projektowania nie dotyczy celu DNA.":
        "DNA target (ChIP-qPCR, promoter, genomic region): one region per line — coordinates in "
        "the downloaded genome (chr1:1000000-1000400 NAME; 1-based, max 20,000 nt) or a FASTA "
        "record with a DNA sequence. Optionally region=100-300 (positions within the region). "
        "Specificity is computed on the genome of the selected organism (sites other than the "
        "own region) — requires the downloaded genome; the design strategy does not apply to a "
        "DNA target.",
})
_P_DNA = [
    (r"(.+) — region docelowy \(oczekiwany\)", "{0} — target region (expected)"),
    (r"nie znaleziono sekwencji (\S+) w bazie genomu(.*) — sprawdź nazwę chromosomu i wersję "
     r"genomu", "sequence {0} not found in the genome database{1} — check the chromosome name "
                "and genome version"),
    (r"(\S+): niepoprawny zakres współrzędnych", "{0}: invalid coordinate range"),
    (r"(\S+): region (\d+) nt — za długi \(max (\d+) nt\)",
     "{0}: region {1} nt — too long (max {2} nt)"),
    (r"nie rozpoznano linii: (.+) \(oczekiwane chr:start-koniec albo rekord FASTA\)",
     "line not recognized: {0} (expected chr:start-end or a FASTA record)"),
    (r"powtórzone nazwy regionów: (.+)", "repeated region names: {0}"),
    (r"(\d+) region\(ów\) DNA", "{0} DNA region(s)"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_DNA]

# ── detekcja produktu (qPCR / PCR klasyczny) ──
EN.update({
    "Detekcja produktu": "Product detection",
    "PCR klasyczny (żel)": "Conventional PCR (gel)",
    "Pomiar w czasie rzeczywistym: krótkie amplikony, krzywa topnienia, opcjonalnie sonda.":
        "Real-time measurement: short amplicons, melt curve, optional probe.",
    "PCR klasyczny / RT-PCR z detekcją na żelu: dłuższe amplikony (domyślnie 200–800 bp, max "
    "3000 bp); bez krzywej topnienia, struktury amplikonu i dostępności matrycy; bez sondy.":
        "Conventional PCR / RT-PCR with gel detection: longer amplicons (default 200–800 bp, max "
        "3000 bp); no melt curve, amplicon structure or template accessibility; no probe.",
    "PCR klasyczny (żel): krzywa topnienia, struktura amplikonu i dostępność matrycy nie są "
    "liczone — sprawdź na żelu jeden prążek oczekiwanej długości":
        "conventional PCR (gel): melt curve, amplicon structure and template accessibility are "
        "not computed — check for a single band of the expected size on a gel",
    "detekcja produktu": "product detection",
})
_P_DET = [(r"Amplikon: min ≥ 50, min < max, max ≤ (\d+) bp\.",
           "Amplicon: min ≥ 50, min < max, max ≤ {0} bp.")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_DET]

# ── an exon structure to refresh (1.36.1) ──
EN.update({
    " · struktura egzonów do odświeżenia (część transkryptów z ogonem poly(A) była bez "
    "egzonów) — kliknij „Pobierz / uzupełnij w wybranym folderze” (ok. 1–2 min)":
        " · exon structure needs a refresh (some transcripts with a poly(A) tail had no exons) — "
        "click “Download / complete in the selected folder” (about 1–2 min)",
    "z GFF": "from GFF",
})
_P_GFFR = [(r"([\d ]+) transkryptów · ze strukturą egzonów: ([\d ]+) \((\d+)%\)( z GFF)? · "
            r"zbudowano (\S+)( · struktura egzonów do odświeżenia .*)",
            "{0} transcripts · with exon structure: {1} ({2}%){3} · built {4}{5}")]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_GFFR]

# ── methodology 2.0.0: warnings in checking mode, the GC 30–70 % step ──
EN.update({
    "Ostrzeżenia (nie zdejmują rekomendacji)": "Warnings (do not remove the recommendation)",
    "GC starterów 30–70 % (krok awaryjny; zwykle 40–60 %) — transkrypt bogaty lub ubogi w GC w "
    "miejscu złącza; zakres mieści się w domyślnym zakresie Primer3 (20–80 %)":
        "primer GC 30–70 % (fallback step; normally 40–60 %) — GC-rich or AT-rich transcript at "
        "the junction; the range is within the Primer3 default range (20–80 %)",
})
_P_V2 = [
    # the general pattern "amplikon ...–... bp" (PATTERNS) shadowed this note — a
    # more exact pattern
    # has to be checked earlier
    (r"amplikon (\d+) bp poza zakresem (\d+)–(\d+) bp",
     "amplicon {0} bp outside the range {1}–{2} bp"),
    (r"krótki amplikon (\d+) bp \(< (\d+) bp\) — w benchmarku PrimerBank produkty < 100 bp "
     r"częściej nie były oczekiwanym genem; potwierdź produkt \(sekwencjonowanie\)",
     "short amplicon {0} bp (< {1} bp) — in the PrimerBank benchmark products < 100 bp more "
     "often were not the expected gene; confirm the product (sequencing)"),
    (r"ostrzeżenia: (\d+)", "warnings: {0}"),
    (r"ostrz\.: (\d+)", "warn.: {0}"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_V2]

# ── 2.1.0: strona „Klonowanie” (startery do klonowania ORF) ──
EN.update({
    "Klonowanie": "Cloning",
    "1. Co klonujemy": "1. What to clone",
    "Symbol genu albo akcesja wariantu — ORF (od ATG do kodonu stop) program bierze z adnotacji "
    "CDS, nie zgaduje ramki odczytu. Możesz też wkleić sam ORF.":
        "A gene symbol or a variant accession — the ORF (from ATG to the stop codon) comes from "
        "the CDS annotation; the program does not guess the reading frame. You can also paste "
        "the ORF itself.",
    "np. Gapdh albo NM_008084.4": "e.g. Gapdh or NM_008084.4",
    "albo wklej sekwencję ORF (ATG…stop)": "or paste an ORF sequence (ATG…stop)",
    "2. Ogony starterów": "2. Primer tails",
    "Miejsce restrykcyjne (nazwa jak w REBASE, np. EcoRI) albo własna nakładka na wektor "
    "(Gibson / In-Fusion). Puste pole = bez ogonu.":
        "A restriction site (a REBASE name, e.g. EcoRI) or a custom overlap with the vector "
        "(Gibson / In-Fusion). An empty field means no tail.",
    "Starter F (5′ ORF)": "Forward primer (5′ of ORF)",
    "Starter R (3′ ORF)": "Reverse primer (3′ of ORF)",
    "enzym": "enzyme",
    "własny ogon 5′ (opcjonalnie)": "custom 5′ tail (optional)",
    "3. Białko i ramka odczytu": "3. Protein and reading frame",
    "Kodon stop": "Stop codon",
    "Zostaw kodon stop": "Keep the stop codon",
    "Pomiń (znacznik C)": "Omit (C-terminal tag)",
    "Zachowaj ramkę odczytu (fuzja N-końcowa)": "Keep the reading frame (N-terminal fusion)",
    "Zasady ochronne przed miejscem:": "Protective bases before the site:",
    "Projektuj": "Design",
    "Startery": "Primers",
    "Podaj gen i kliknij „Projektuj”.": "Enter a gene and click “Design”.",
    "Projektuję…": "Designing…",
    "Podaj symbol genu albo wklej sekwencję ORF.":
        "Enter a gene symbol or paste an ORF sequence.",
    "Liczba zasad ochronnych: podaj liczbę 0–20.": "Protective bases: enter a number 0–20.",
    "Uwagi": "Notes",
    "ochronne": "protective",
    "ramka": "frame",
    "własny ogon": "own tail",
    "część wiążąca": "annealing part",
    "kopiuj": "copy",
})
_P_CLON = [
    (r"Częste: (.+)", "Common: {0}"),
    (r"(F|R): nie znam enzymu „(.+)”", "{0}: unknown enzyme “{1}”"),
    (r"(F|R): (\S+) ([ACGTN]+) · (.+)", "{0}: {1} {2} · {3}"),
    (r"koniec 5′ wystający", "5′ overhang"),
    (r"koniec 3′ wystający", "3′ overhang"),
    (r"tępe końce", "blunt ends"),
    (r"(.+) · (.+) · uwagi: (\d+)", "{0} · {1} · notes: {2}"),
    (r"(.+) · (.+) — bez uwag", "{0} · {1} — no notes"),
    # uwagi silnika klonowania
    (r"CDS w adnotacji jest niepełny \(nie jest wielokrotnością 3\) — sprawdź ramkę odczytu "
     r"w rekordzie źródłowym",
     "the annotated CDS is incomplete (not a multiple of 3) — check the reading frame in the "
     "source record"),
    (r"CDS nie zaczyna się od ATG \(jest (\S+)\) — tak jest w adnotacji",
     "the CDS does not start with ATG (it is {0}) — that is what the annotation says"),
    (r"CDS nie kończy się kodonem stop — w adnotacji RefSeq kodon stop zwykle należy do CDS; "
     r"sprawdź rekord",
     "the CDS does not end with a stop codon — in RefSeq the stop codon usually belongs to the "
     "CDS; check the record"),
    (r"kodon stop wewnątrz ramki \(pozycja (\d+) w ORF\) — sprawdź wariant transkryptu",
     "stop codon inside the frame (position {0} in the ORF) — check the transcript variant"),
    (r"w adnotacji nie ma kodonu stop — do produktu nie dodano żadnego; przy białku bez "
     r"znacznika C-końcowego dopisz kodon stop \(zalecany TAA\)",
     "the annotation has no stop codon and none was added; for a protein without a C-terminal "
     "tag add a stop codon (TAA is recommended)"),
    (r"kodon stop pominięty \(fuzja z C-końcowym znacznikiem\) — sprawdź, czy ORF jest w jednej "
     r"ramce ze znacznikiem w wektorze",
     "stop codon omitted (fusion with a C-terminal tag) — check that the ORF is in frame with "
     "the tag in the vector"),
    (r"część wiążąca (\d+) nt ma Tm < (\S+) °C — ORF ubogi w G/C; wydłuż starter ręcznie albo "
     r"obniż temperaturę przyłączania",
     "the {0} nt annealing part has Tm < {1} °C — the ORF is GC-poor; lengthen the primer by "
     "hand or lower the annealing temperature"),
    (r"Tm części wiążącej < (\S+) °C", "the annealing part has Tm < {0} °C"),
    (r"ramka odczytu \(fuzja N-końcowa\): od początku (.+) do ATG jest (\d+) zasad"
     r"(?: \(dodano (\d+)\))? — wielokrotność 3\. SPRAWDŹ w mapie wektora, w której ramce "
     r"kończy się znacznik N-końcowy",
     "reading frame (N-terminal fusion): from the start of {0} to the ATG there are {1} bases"
     "{2} — a multiple of 3. CHECK in the vector map which frame the N-terminal tag ends in"),
    (r"miejsca restrykcyjnego", "the restriction site"),
    (r"własnego ogonu", "the custom tail"),
    (r"starter (F|R): spinka (\d+) °C / homodimer (\d+) °C \(> (\S+) °C\) — liczone dla CAŁEGO "
     r"startera z ogonem; w pierwszych cyklach wiąże się tylko część pasująca do matrycy, ale "
     r"przy słabej reakcji zmień zasady ochronne",
     "primer {0}: hairpin {1} °C / homodimer {2} °C (> {3} °C) — computed for the WHOLE primer "
     "including the tail; in the first cycles only the part matching the template binds, but if "
     "the reaction is weak, change the protective bases"),
    (r"heterodimer F–R (\d+) °C \(> (\S+) °C\) — przy ogonach z tym samym enzymem to normalne; "
     r"sprawdź produkt na żelu",
     "F–R heterodimer {0} °C (> {1} °C) — normal when both tails carry the same enzyme; check "
     "the product on a gel"),
    (r"różnica Tm części wiążących (\S+) °C \(> (\S+) °C\)",
     "difference in annealing-part Tm {0} °C (> {1} °C)"),
    (r"miejsce (\S+) \(([ACGT]+)\) zawiera ATG — w wektorach ekspresyjnych zwykle to ono jest "
     r"kodonem startu; wtedy usuń ATG z części wiążącej startera F \(program go nie usuwa, bo "
     r"zależy to od wektora\)",
     "the {0} site ({1}) contains ATG — in expression vectors it is usually the start codon; "
     "then remove the ATG from the annealing part of primer F (the program does not remove it, "
     "because it depends on the vector)"),
    (r"(\S+) tnie wewnątrz insertu \((\d+) ×, np\. pozycja (\d+)\) — wybierz inny enzym \[47\]",
     "{0} cuts inside the insert ({1} ×, e.g. position {2}) — choose another enzyme [47]"),
    (r"ten sam enzym po obu stronach — insert może się wstawić w odwrotnej orientacji; wektor "
     r"trzeba defosforylować",
     "the same enzyme on both sides — the insert may go in the opposite orientation; the vector "
     "must be dephosphorylated"),
    (r"nie znam enzymu „(.+)” \(nazwa jak w REBASE, np\. EcoRI\)",
     "unknown enzyme “{0}” (a REBASE name, e.g. EcoRI)"),
    (r"(\S+): miejsce ([ACGTN]+) nie jest jednoznaczną sekwencją — wybierz inny enzym",
     "{0}: the site {1} is not an unambiguous sequence — choose another enzyme"),
    (r"własny ogon ma (\d+) nt \(max (\d+)\)", "the custom tail is {0} nt long (max {1})"),
    (r"nie znaleziono wariantów genu „(.+)” w lokalnej bazie",
     "no variants of gene “{0}” found in the local database"),
    (r"lokalny indeks nie zawiera położenia ORF \(CDS\) — zbudowano go wcześniejszą wersją "
     r"programu\. Kliknij „Pobierz / uzupełnij w wybranym folderze” na stronie „Dane i bazy” "
     r"\(indeks zostanie przebudowany z pobranych plików\), albo wklej sekwencję ORF w polu obok",
     "the local index has no ORF (CDS) positions — it was built by an earlier version of the "
     "program. Click “Download / complete in the selected folder” on the “Data and databases” "
     "page (the index will be rebuilt from the downloaded files), or paste an ORF sequence in "
     "the field next to it"),
    (r"(\S+): adnotacja nie ma CDS \(wariant niekodujący\?\) — wybierz inny wariant albo wklej "
     r"sekwencję ORF",
     "{0}: the annotation has no CDS (a non-coding variant?) — choose another variant or paste "
     "an ORF sequence"),
    (r"sekwencja ma mniej niż 60 nt — wklej ORF \(ATG…stop\) albo transkrypt z zakresem ORF",
     "the sequence is shorter than 60 nt — paste an ORF (ATG…stop) or a transcript with the ORF "
     "range"),
    (r"wklejona sekwencja nie jest ORF \(oczekiwane: ATG na początku, kodon stop na końcu, "
     r"długość podzielna przez 3\)\. Podaj zakres ORF albo wklej sam ORF — program nie zgaduje "
     r"ramki odczytu",
     "the pasted sequence is not an ORF (expected: ATG at the start, a stop codon at the end, "
     "length divisible by 3). Give the ORF range or paste the ORF itself — the program does not "
     "guess the reading frame"),
    (r"położenie ORF z adnotacji wykracza poza sekwencję",
     "the annotated ORF position lies outside the sequence"),
    (r" · bez położenia ORF \(CDS\) — strona „Klonowanie” potrzebuje odświeżenia: kliknij "
     r"„Pobierz / uzupełnij w wybranym folderze” \(ok\. 2–3 min, bez ponownego pobierania\)",
     " · no ORF (CDS) positions — the “Cloning” page needs a refresh: click “Download / "
     "complete in the selected folder” (about 2–3 min, without downloading again)"),
    (r"Indeks bez położenia ORF \(CDS\) — buduję od nowa",
     "Index without ORF (CDS) positions — rebuilding"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_CLON]

# ── 2.2.0: sekwencjonowanie Sangera (plan sprawdzenia konstruktu) ──
EN.update({
    "4. Sekwencjonowanie (Sanger)": "4. Sequencing (Sanger)",
    "Plan sprawdzenia konstruktu: ile reakcji i jakimi starterami odczytać cały produkt. "
    "Brzegi wstawki zwykle czyta się starterami z wektora.":
        "A plan for verifying the construct: how many reactions and which primers read the "
        "whole product. The ends of the insert are usually read with vector primers.",
    "Zaplanuj sekwencjonowanie produktu": "Plan sequencing of the product",
    "Użyteczny odczyt (zasad):": "Usable read (bases):",
    "Odczyt z obu nici": "Read both strands",
    "Użyteczny odczyt: podaj liczbę zasad (300–900).":
        "Usable read: enter a number of bases (300–900).",
})
_P_SANG = [
    (r"brzegi wstawki odczytaj starterami z wektora \(np\. M13, T7, SP6, CMV\) — program nie "
     r"zna sekwencji wektora, więc ich nie dobiera; przyjęto ostrożnie (\d+) zasad odczytu "
     r"w głąb wstawki \[51\]",
     "read the ends of the insert with vector primers (e.g. M13, T7, SP6, CMV) — the program "
     "does not know the vector sequence, so it does not choose them; a conservative {0} bases "
     "of read into the insert were assumed [51]"),
    (r"koniec odcinka odczytaj starterem z wektora po drugiej stronie miejsca klonowania \[51\]",
     "read the end of the region with a vector primer on the other side of the cloning site "
     "[51]"),
    (r"brak startera na nici „(.)” przed pozycją (\d+) \(miejsce wiązania powtarza się albo ma "
     r"złe GC\) — zaplanuj odczyt ręcznie",
     "no primer on the “{0}” strand before position {1} (the binding site repeats or has poor "
     "GC) — plan this read by hand"),
    (r"brak startera na nici „(.)” za pozycją (\d+) \(miejsce wiązania powtarza się albo ma "
     r"złe GC\) — zaplanuj odczyt ręcznie",
     "no primer on the “{0}” strand after position {1} (the binding site repeats or has poor "
     "GC) — plan this read by hand"),
    (r"plan nie posuwa się dalej — sprawdź sekwencję",
     "the plan cannot advance — check the sequence"),
    (r"przerwano po (\d+) reakcjach — odcinek jest bardzo długi",
     "stopped after {0} reactions — the region is very long"),
    (r"odcinki bez odczytu \(1-based\): (.+)", "stretches with no read (1-based): {0}"),
    (r"obie nici pokrywają (\d+) z (\d+) zasad — resztę potwierdź dodatkową reakcją, jeśli "
     r"wynik ma być rozstrzygający",
     "both strands cover {0} of {1} bases — confirm the rest with another reaction if the "
     "result has to be conclusive"),
    (r"sekwencja ma mniej niż 100 nt — sekwencjonowanie Sangera planuje się dla dłuższych "
     r"odcinków",
     "the sequence is shorter than 100 nt — Sanger sequencing is planned for longer regions"),
    (r"sekwencjonowanie: (.+)", "sequencing: {0}"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_SANG]

# ── 2.3.0: genotypowanie SNP (ARMS, tetra-ARMS, HRM) ──
EN.update({
    "Genotypowanie SNP": "SNP genotyping",
    "1. Wariant": "1. Variant",
    "Numer rs (allele i położenie z Ensembl, sekwencja z pobranego genomu) albo własna "
    "sekwencja z zaznaczonym SNP: ACGT[A/G]TTCA (można też kodem IUPAC: R, Y, S, W, K, M).":
        "An rs number (alleles and position from Ensembl, sequence from the downloaded genome) "
        "or your own sequence with the SNP marked: ACGT[A/G]TTCA (an IUPAC code also works: "
        "R, Y, S, W, K, M).",
    "np. rs1801133": "e.g. rs1801133",
    "albo wklej sekwencję z SNP": "or paste a sequence with the SNP",
    "2. Oznaczenia": "2. Assays",
    "ARMS (dwie reakcje)": "ARMS (two reactions)",
    "tetra-ARMS (jedna reakcja)": "tetra-ARMS (one reaction)",
    "HRM (krzywa topnienia)": "HRM (melt curve)",
    "3. Ustawienia": "3. Settings",
    "Celowe drugie niedopasowanie (ARMS)": "Deliberate second mismatch (ARMS)",
    "Produkt ARMS (bp)": "ARMS product (bp)",
    "Amplikon HRM (bp)": "HRM amplicon (bp)",
    "Podaj numer rs albo wklej sekwencję i kliknij „Projektuj”.":
        "Enter an rs number or paste a sequence, then click “Design”.",
    "Podaj numer rs albo wklej sekwencję z SNP.":
        "Enter an rs number or paste a sequence with the SNP.",
    "Zaznacz co najmniej jedno oznaczenie.": "Select at least one assay.",
    "Zakresy długości: podaj liczby.": "Size ranges: enter numbers.",
    "Zakresy długości: min ≥ 40 i min < max.": "Size ranges: min ≥ 40 and min < max.",
    "Wariant": "Variant",
})
_P_SNP = [
    (r"w sekwencji jest kilka miejsc zmiennych — zostaw jedno \(np\. \[A/G\]\) albo jeden kod "
     r"IUPAC",
     "the sequence has several variable positions — leave one (e.g. [A/G]) or a single IUPAC "
     "code"),
    (r"nie znalazłam SNP w sekwencji — zaznacz go jako \[A/G\] albo kodem IUPAC "
     r"\(R, Y, S, W, K, M\)",
     "no SNP found in the sequence — mark it as [A/G] or with an IUPAC code (R, Y, S, W, K, M)"),
    (r"pozycja SNP wykracza poza sekwencję", "the SNP position lies outside the sequence"),
    (r"nie znalazłam wariantu (\S+) dla gatunku (.+) w Ensembl",
     "variant {0} for species {1} was not found in Ensembl"),
    (r"(\S+): wariant bez położenia na genomie", "{0}: variant without a genome position"),
    (r"(\S+): allele „(.+)” nie są pojedynczymi zasadami — program genotypuje SNP "
     r"\(nie insercje i delecje\)",
     "{0}: the alleles “{1}” are not single bases — the program genotypes SNPs (not insertions "
     "or deletions)"),
    (r"nie udało się pobrać sekwencji wokół wariantu \(brak lokalnej bazy genomu i brak "
     r"odpowiedzi Ensembl\)",
     "could not obtain the sequence around the variant (no local genome database and no "
     "response from Ensembl)"),
    (r"nie udało się dobrać starterów allelospecyficznych — sekwencja wokół SNP jest "
     r"powtarzalna albo skrajnie uboga/bogata w GC",
     "could not choose allele-specific primers — the sequence around the SNP is repetitive or "
     "extremely GC-poor/GC-rich"),
    (r"nie znalazłam startera wspólnego dla produktu (\d+)–(\d+) bp — podaj dłuższą sekwencję "
     r"wokół SNP albo zmień zakres produktu",
     "no common primer found for a {0}–{1} bp product — give a longer sequence around the SNP "
     "or change the product range"),
    (r"nie udało się dobrać startera allelospecyficznego na nici (.+) \(Tm, GC albo spinka "
     r"w tym miejscu\) — tetra-ARMS wymaga startera na KAŻDEJ nici, więc bywa niemożliwy tam, "
     r"gdzie zwykły ARMS \(dwie reakcje\) działa",
     "no allele-specific primer could be chosen on the {0} strand (Tm, GC or a hairpin here) — "
     "tetra-ARMS needs a primer on EACH strand, so it is sometimes impossible where plain ARMS "
     "(two reactions) works"),
    (r"nie znalazłam starterów zewnętrznych — podaj dłuższą sekwencję wokół SNP "
     r"\(potrzeba ok\. 600 nt\)",
     "no outer primers found — give a longer sequence around the SNP (about 600 nt are needed)"),
    (r"nie znalazłam pary starterów dla amplikonu (\d+)–(\d+) bp wokół SNP — podaj dłuższą "
     r"sekwencję albo zmień zakres",
     "no primer pair found for a {0}–{1} bp amplicon around the SNP — give a longer sequence or "
     "change the range"),
    (r"allel (\S+): trwałość końca 3′ różni się między allelami tylko o (\S+) °C — dobierz "
     r"temperaturę przyłączania doświadczalnie \(gradient\)(.*)",
     "allele {0}: the 3′-end stability differs between alleles by only {1} °C — find the "
     "annealing temperature experimentally (gradient){2}"),
    (r"allel (\S+): na drugim allelu koniec 3′ nie tworzy trwałego dupleksu — to najlepszy "
     r"możliwy wynik różnicowania",
     "allele {0}: on the other allele the 3′ end forms no stable duplex — the best possible "
     "discrimination"),
    (r"allel (\S+): otoczenie SNP jest bogate lub ubogie w GC — starter krótszy \(od 15 nt\) "
     r"albo o wyższej Tm(.*)",
     "allele {0}: the SNP context is GC-rich or GC-poor — a shorter primer (from 15 nt) or a "
     "higher Tm{1}"),
    (r"allel (\S+): bez celowego drugiego niedopasowania — żaden wariant nie spełnił kryteriów "
     r"\(specyficzność może być słabsza\) \[52, 54\]",
     "allele {0}: without a deliberate second mismatch — no variant met the criteria "
     "(specificity may be weaker) [52, 54]"),
    (r"; dopuszczono GC 20–80 % i silniejszą spinkę/dimer \(≤ 52 °C\)",
     "; GC 20–80 % and a stronger hairpin/dimer (≤ 52 °C) were allowed"),
    (r"; obniżony próg trwałości końca 3′", "; the 3′-end stability threshold was lowered"),
    (r"każda reakcja ma kontrolę wewnętrzną \(druga para starterów na inny odcinek\) — inaczej "
     r"brak prążka jest nie do odróżnienia od nieudanej reakcji \[52\]",
     "every reaction needs an internal control (a second primer pair for another region) — "
     "otherwise a missing band cannot be told from a failed reaction [52]"),
    (r"produkty allelowe różnią się o (\d+) bp — na żelu agarozowym mogą być nie do "
     r"rozróżnienia; przesuń startery zewnętrzne \[53\]",
     "the allele products differ by {0} bp — they may be indistinguishable on an agarose gel; "
     "move the outer primers [53]"),
    (r"prążek kontrolny \(startery zewnętrzne\) musi być widoczny w każdej reakcji — "
     r"potwierdza, że reakcja zadziałała \[53\]",
     "the control band (outer primers) must be visible in every reaction — it shows that the "
     "reaction worked [53]"),
    (r"SNP klasy (\d) \((\S)/(\S)\) — zamiana zachowuje parę zasad, więc homozygoty różnią się "
     r"Tm o mniej niż 0,4 °C\. Heterozygotę widać po kształcie krzywej \(heterodupleksy\); do "
     r"rozróżnienia homozygot dodaj do próbki 15 % znanej homozygoty \[55\]",
     "class {0} SNP ({1}/{2}) — the exchange preserves the base pair, so the homozygotes differ "
     "in Tm by less than 0.4 °C. The heterozygote shows up in the curve shape (heteroduplexes); "
     "to tell the homozygotes apart, add 15 % of a known homozygote to the sample [55]"),
    (r"SNP klasy (\d) \((\S)/(\S)\) — zamiana między parami A::T i G::C; homozygoty zwykle "
     r"różnią się o 0,8–1,4 °C \[55\]",
     "class {0} SNP ({1}/{2}) — an exchange between A::T and G::C pairs; the homozygotes "
     "usually differ by 0.8–1.4 °C [55]"),
    (r"przewidywana różnica Tm homozygot (\S+) °C — za mała, żeby rozróżnić je samą Tm; "
     r"zaplanuj dodanie znanej homozygoty \[55\]",
     "predicted Tm difference between homozygotes {0} °C — too small to tell them apart by Tm "
     "alone; plan to add a known homozygote [55]"),
    (r"amplikon (\d+) bp — im krótszy \(≤ 50–100 bp\), tym wyraźniejsza różnica między "
     r"genotypami \[55\]",
     "amplicon {0} bp — the shorter it is (≤ 50–100 bp), the clearer the difference between "
     "genotypes [55]"),
    (r"HRM wymaga barwnika nasycającego \(np\. LCGreen, EvaGreen\) i aparatu o wysokiej "
     r"rozdzielczości topnienia; SYBR Green I w stężeniu do qPCR nie wystarcza \[55, 56\]",
     "HRM needs a saturating dye (e.g. LCGreen, EvaGreen) and an instrument with high melting "
     "resolution; SYBR Green I at qPCR concentrations is not enough [55, 56]"),
]
_P_SNP += [
    (r"nie rozumiem zaznaczenia (.+?) — allele podaj jako \[A/G\] \(tylko A, C, G, T\)",
     "cannot read the marker {0} — give the alleles as [A/G] (A, C, G, T only)"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_SNP]

# ── 2.4.0: metylacja (BSP, MSP, MS-HRM) ──
EN.update({
    "Metylacja": "Methylation",
    "1. Sekwencja (przed konwersją)": "1. Sequence (before conversion)",
    "Wklej odcinek genomowy — promotor albo wyspę CpG, co najmniej 120 nt. Konwersję "
    "wodorosiarczynem program liczy sam; po niej obie nici przestają być komplementarne, "
    "więc wybiera się jedną.":
        "Paste a genomic region — a promoter or a CpG island, at least 120 nt. The program "
        "computes the bisulfite conversion itself; after it the two strands are no longer "
        "complementary, so one of them is chosen.",
    "BSP (sekwencjonowanie)": "BSP (sequencing)",
    "MSP (dwie pary)": "MSP (two pairs)",
    "MS-HRM (krzywa topnienia)": "MS-HRM (melt curve)",
    "Nić": "Strand",
    "Nić górna": "Top strand",
    "Nić dolna": "Bottom strand",
    "Amplikon BSP (bp)": "BSP amplicon (bp)",
    "Amplikon MSP (bp)": "MSP amplicon (bp)",
    "Amplikon MS-HRM (bp)": "MS-HRM amplicon (bp)",
    "Wklej sekwencję i kliknij „Projektuj”.": "Paste a sequence and click “Design”.",
    "Wklej sekwencję genomową (przed konwersją).":
        "Paste a genomic sequence (before conversion).",
    "Zakresy długości: min ≥ 50 i min < max.": "Size ranges: min ≥ 50 and min < max.",
    "sekwencja": "sequence",
})
_P_METH = [
    (r"sekwencja ma mniej niż 120 nt — podaj dłuższy odcinek \(promotor, wyspa CpG\)",
     "the sequence is shorter than 120 nt — give a longer region (a promoter, a CpG island)"),
    (r"nie znalazłam pary BSP \((\d+)–(\d+) bp\) bez CpG w starterach — podaj dłuższą "
     r"sekwencję albo zmień zakres amplikonu",
     "no BSP pair ({0}–{1} bp) with CpG-free primers was found — give a longer sequence or "
     "change the amplicon range"),
    (r"nie znalazłam pary MSP dla matrycy (zmetylowanej|niezmetylowanej) \((\d+)–(\d+) bp\) — "
     r"w tym odcinku brakuje CpG w miejscach wiązania; podaj dłuższą sekwencję albo zmień zakres",
     "no MSP pair for the {0} template ({1}–{2} bp) was found — this region lacks CpG at the "
     "binding sites; give a longer sequence or change the range"),
    (r"zmetylowanej", "methylated"),
    (r"niezmetylowanej", "unmethylated"),
    (r"poszerzone kryteria \(20–32 nt, Tm 48–64 °C\) — DNA po konwersji jest ubogie w GC",
     "widened criteria (20–32 nt, Tm 48–64 °C) — DNA after conversion is GC-poor"),
    (r"poszerzone kryteria; starter ma tylko jedną zamienioną cytozynę — słabsza kontrola "
     r"pełnej konwersji \[58\]",
     "widened criteria; the primer has only one converted cytosine — weaker control of complete "
     "conversion [58]"),
    (r"amplikon obejmuje tylko (\d+) CpG — przesuń region albo wydłuż amplikon, żeby odczyt "
     r"metylacji miał sens",
     "the amplicon covers only {0} CpG — move the region or lengthen the amplicon so that the "
     "methylation readout is meaningful"),
    (r"starter (F|R): w ostatnich 5 nt końca 3′ nie ma zamienionej cytozyny — słabsza kontrola "
     r"pełnej konwersji \(DNA niezkonwertowane może się namnożyć\) \[58, 59\]",
     "primer {0}: there is no converted cytosine in the last 5 nt of the 3′ end — weaker "
     "control of complete conversion (unconverted DNA may be amplified) [58, 59]"),
    (r"startery nie zawierają CpG, więc amplifikują matrycę zmetylowaną i niezmetylowaną tak "
     r"samo — metylację odczytuje się dopiero z sekwencji produktu \[58\]",
     "the primers contain no CpG, so they amplify the methylated and unmethylated template "
     "equally — methylation is read only from the sequence of the product [58]"),
    (r"para (M|U), starter (F|R): CpG nie leży w ostatnich 3 nt końca 3′ — różnicowanie matryc "
     r"będzie słabsze \[57\]",
     "pair {0}, primer {1}: the CpG does not lie in the last 3 nt of the 3′ end — "
     "discrimination between templates will be weaker [57]"),
    (r"para (M|U), starter (F|R): trwałość końca 3′ różni się między matrycami tylko o (\S+) °C "
     r"— dobierz temperaturę przyłączania doświadczalnie",
     "pair {0}, primer {1}: the 3′-end stability differs between templates by only {2} °C — "
     "find the annealing temperature experimentally"),
    (r"MSP wymaga kontroli: DNA w pełni zmetylowane, DNA niezmetylowane \(np\. po amplifikacji "
     r"całego genomu\) i kontrola bez matrycy; obie pary trzeba sprawdzić na tych wzorcach \[57\]",
     "MSP needs controls: fully methylated DNA, unmethylated DNA (e.g. after whole-genome "
     "amplification) and a no-template control; both pairs must be checked on these standards "
     "[57]"),
    (r"startery MSP pasują tylko do DNA po konwersji — na DNA niezkonwertowanym nie dają "
     r"produktu; brak produktu w obu parach oznacza nieudaną konwersję \[57\]",
     "MSP primers match only converted DNA — they give no product on unconverted DNA; no "
     "product with either pair means the conversion failed [57]"),
    (r"przewidywana różnica Tm produktów (\S+) °C — mała; wydłuż amplikon albo przesuń go tak, "
     r"by obejmował więcej CpG \[60\]",
     "predicted Tm difference between the products {0} °C — small; lengthen the amplicon or "
     "move it so that it covers more CpG [60]"),
    (r"poziom metylacji ocenia się przez porównanie krzywej próbki z krzywymi wzorców o znanym "
     r"stosunku DNA zmetylowanego do niezmetylowanego \(np\. 0, 1, 10, 50, 100 %\) \[60\]",
     "the methylation level is read by comparing the sample's curve with curves of standards "
     "with a known ratio of methylated to unmethylated DNA (e.g. 0, 1, 10, 50, 100 %) [60]"),
    (r"HRM wymaga barwnika nasycającego i aparatu o wysokiej rozdzielczości topnienia \[55, 60\]",
     "HRM needs a saturating dye and an instrument with high melting resolution [55, 60]"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_METH]

# ── 2.5.0: simpler pasting of sequences and DNA regions ──
EN.update({
    "Własne sekwencje": "Own sequences",
    "Wklej sekwencje transkryptów (organizm bez RefSeq, konstrukt, wirus) — kolejne oddziel "
    "pustą linią. Nagłówek nie jest konieczny.\n"
    "Kopiujesz z przeglądarki genomu? Zostaw egzony WIELKIMI literami, a introny małymi — "
    "program wytnie introny i zapamięta granice egzonów (bez nich nie ma ochrony przed gDNA). "
    "Można też wstawić „|” na granicy.\n"
    "Warianty jednego genu: dopisz w nagłówku gene=SYMBOL (opcjonalnie main, region=ex3-5). "
    "Kliknij „Przykład”, żeby zobaczyć gotowy wzór.":
        "Paste transcript sequences (an organism without RefSeq, a construct, a virus) — "
        "separate them with a blank line. A header is not required.\n"
        "Copying from a genome browser? Leave exons in UPPERCASE and introns in lowercase — "
        "the program removes the introns and remembers the exon boundaries (without them there "
        "is no gDNA protection). You can also put “|” at a boundary.\n"
        "Variants of one gene: add gene=SYMBOL to the header (optionally main, region=ex3-5). "
        "Click “Example” to see a ready pattern.",
    "Cel DNA (ChIP-qPCR, promotor, region genomu). Wklej współrzędne z przeglądarki genomu — "
    "chr1:1 000 000-1 000 400 NAZWA — albo kolumny: chr1 1000000 1000400 NAZWA. Numeracja od 1, "
    "oba końce włącznie, max 20 000 nt.\n"
    "Zamiast współrzędnych możesz wkleić samą sekwencję DNA (kolejne oddziel pustą linią).\n"
    "Specyficzność liczona na genomie wybranego organizmu — wymaga pobranego genomu.":
        "A DNA target (ChIP-qPCR, promoter, genome region). Paste coordinates from a genome "
        "browser — chr1:1,000,000-1,000,400 NAME — or columns: chr1 1000000 1000400 NAME. "
        "Numbering starts at 1, both ends included, max 20,000 nt.\n"
        "Instead of coordinates you can paste a DNA sequence (separate them with a blank "
        "line).\n"
        "Specificity is checked against the selected organism's genome — the downloaded genome "
        "is required.",
    "współrzędne skopiowane z przeglądarki genomu (sprawdź wersję genomu) — nazwa jest "
    "opcjonalna:": "coordinates copied from a genome browser (check the genome version) — the "
                   "name is optional:",
    "albo sama sekwencja DNA (tu syntetyczna):": "or just a DNA sequence (synthetic here):",
    "przykład — sekwencje syntetyczne. Egzony WIELKIMI literami, introny małymi: program "
    "wytnie introny i zapamięta granice egzonów.":
        "example — synthetic sequences. Exons in UPPERCASE, introns in lowercase: the program "
        "removes the introns and remembers the exon boundaries.",
    "gene=… łączy warianty jednego genu, main = wariant główny.":
        "gene=… groups variants of one gene, main = the main variant.",
})
_P_PASTE = [
    (r"(\d+) region\(ów\) DNA · (\d+) ze współrzędnych, (\d+) z sekwencji",
     "{0} DNA region(s) · {1} from coordinates, {2} from sequences"),
    (r"(\d+) region\(ów\) DNA · (\d+) ze współrzędnych",
     "{0} DNA region(s) · {1} from coordinates"),
    (r"(\d+) region\(ów\) DNA · (\d+) z sekwencji", "{0} DNA region(s) · {1} from sequences"),
    (r"(\d+) region\(ów\) DNA", "{0} DNA region(s)"),
    (r"(\d+) gen\(ów\) · (\d+) sekwencji · (\d+) złącz\(y\) \(z wielkości liter\)",
     "{0} gene(s) · {1} sequence(s) · {2} junction(s) (from letter case)"),
    (r"(\d+) gen\(ów\) · (\d+) sekwencji · (\d+) złącz\(y\)",
     "{0} gene(s) · {1} sequence(s) · {2} junction(s)"),
    (r"(\d+) gen\(ów\) · (\d+) sekwencji · bez złączy — brak ochrony przed gDNA",
     "{0} gene(s) · {1} sequence(s) · no junctions — no gDNA protection"),
    (r"nie rozpoznano linii: (.+) — oczekiwane współrzędne \(chr1:1000-2000 albo "
     r"chr1 1000 2000\) albo sekwencja DNA",
     "line not recognised: {0} — expected coordinates (chr1:1000-2000 or chr1 1000 2000) or a "
     "DNA sequence"),
    (r"rekord (\S+): niedozwolone znaki (\S+) \(dozwolone: A C G T U N, „\|” na granicy "
     r"egzonów, cyfry i spacje\)",
     "record {0}: invalid characters {1} (allowed: A C G T U N, “|” at an exon boundary, "
     "digits and spaces)"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_PASTE]
EN.update({
    "współrzędne z przeglądarki genomu, nazwa opcjonalna:":
        "coordinates from a genome browser, name optional:",
    "przykład (sekwencje syntetyczne): egzony WIELKIMI literami,":
        "example (synthetic sequences): exons in UPPERCASE,",
    "introny małymi — program sam wytnie introny.":
        "introns in lowercase — the program removes the introns.",
    "gene=… łączy warianty genu, main = wariant główny.":
        "gene=… groups variants, main = the main variant.",
})

# ── 2.6.0: dPCR (the Poisson concentration, the dilution plan, digestion) ──
EN.update({
    "1. Aparat": "1. Instrument",
    "Objętość partycji i liczba partycji — weź je z instrukcji swojego aparatu; program nie "
    "zna parametrów urządzeń.":
        "Partition volume and partition count — take them from your instrument's manual; the "
        "program does not know instrument specifications.",
    "Objętość partycji (nL)": "Partition volume (nL)",
    "Partycje analizowane": "Partitions analysed",
    "2. Policz stężenie": "2. Calculate the concentration",
    "Z liczby partycji dodatnich: λ = −ln(1 − p), stężenie = λ / objętość partycji.":
        "From the number of positive partitions: λ = −ln(1 − p), concentration = λ / partition "
        "volume.",
    "Partycje dodatnie": "Positive partitions",
    "Rozcieńczenie próbki (×)": "Sample dilution (×)",
    "Próbka w reakcji (µL, opcjonalnie)": "Sample in the reaction (µL, optional)",
    "Policz": "Calculate",
    "3. Zaplanuj rozcieńczenie": "3. Plan the dilution",
    "Jeśli znasz przybliżone stężenie próbki, program poda, które rozcieńczenie trafia "
    "w zakres o najmniejszej niepewności.":
        "If you know the approximate concentration, the program says which dilution lands in "
        "the range with the smallest uncertainty.",
    "Spodziewane stężenie (kopie/µL)": "Expected concentration (copies/µL)",
    "Próbka w reakcji (µL)": "Sample in the reaction (µL)",
    "Zaplanuj": "Plan",
    "4. Trawienie DNA genomowego": "4. Digesting genomic DNA",
    "Wklej sekwencję amplikonu — program pokaże enzymy, które NIE tną w środku (takim "
    "enzymem trawi się DNA genomowe przed dPCR).":
        "Paste the amplicon sequence — the program lists enzymes that do NOT cut inside it "
        "(such an enzyme is used to digest genomic DNA before dPCR).",
    "Sprawdź enzymy": "Check enzymes",
    "Podaj dane aparatu i kliknij „Policz”.": "Enter the instrument data and click “Calculate”.",
    "Sprawdź wpisane liczby.": "Check the numbers you entered.",
    "Stężenie": "Concentration",
    "Rozcieńczenia": "Dilutions",
    "rozc.": "dil.",
    "dodatnie": "positives",
    "Enzymy, które NIE tną w amplikonie": "Enzymes that do NOT cut inside the amplicon",
    "Tną w amplikonie (nie używaj):": "Cut inside the amplicon (do not use):",
    "— brak w sprawdzanej liście": "— none in the checked list",
    "dPCR": "dPCR",
    "Cyfrowy PCR: krótkie amplikony (domyślnie 70–150 bp, max 200 bp), odczyt końcowy — bez "
    "krzywej topnienia. Stężenie i trawienie DNA genomowego policzysz na stronie „dPCR”.":
        "Digital PCR: short amplicons (70–150 bp by default, max 200 bp), end-point reading — "
        "no melt curve. Concentration and genomic-DNA digestion are on the “dPCR” page.",
})
_P_DPCR = [
    (r"(\d+) z (\d+) partycji dodatnich \((\S+) %\)",
     "{0} of {1} partitions positive ({2} %)"),
    (r"λ bez rozcieńczenia: (\S+) kopii na partycję",
     "λ without dilution: {0} copies per partition"),
    (r"amplikon (\d+) bp · enzymy bez cięcia: (\d+)",
     "amplicon {0} bp · enzymes that do not cut: {1}"),
    (r"liczba partycji musi być większa od zera", "the number of partitions must be above zero"),
    (r"partycji dodatnich nie może być więcej niż analizowanych",
     "there cannot be more positive partitions than analysed ones"),
    (r"objętość partycji musi być większa od zera", "the partition volume must be above zero"),
    (r"stężenie musi być większe od zera", "the concentration must be above zero"),
    (r"liczba partycji i objętość partycji muszą być większe od zera",
     "the partition count and the partition volume must be above zero"),
    (r"podaj sekwencję amplikonu \(co najmniej 40 nt\)",
     "paste the amplicon sequence (at least 40 nt)"),
    (r"zero partycji dodatnich — podana wartość to tylko górna granica \(z przedziału "
     r"ufności\); wynik oznacz jako „poniżej granicy wykrycia”",
     "no positive partitions — the value shown is only an upper bound (from the confidence "
     "interval); report the result as “below the limit of detection”"),
    (r"wszystkie partycje dodatnie — stężenia nie da się policzyć \(nasycenie\); rozcieńcz "
     r"próbkę i powtórz",
     "all partitions positive — the concentration cannot be computed (saturation); dilute the "
     "sample and repeat"),
    (r"λ = (\S+) kopii na partycję — mało; przy tak małym stężeniu wynik ma dużą niepewność "
     r"\(CV ≈ (\S+) %\)\. Daj więcej próbki albo zwiększ liczbę partycji \[64\]",
     "λ = {0} copies per partition — low; at such a low concentration the result is very "
     "uncertain (CV ≈ {1} %). Use more sample or increase the number of partitions [64]"),
    (r"λ = (\S+) kopii na partycję — dużo; blisko nasycenia rośnie wpływ błędu progu\. "
     r"Rozcieńcz próbkę \(najlepiej tak, by λ było w okolicach (\S+)\) \[64\]",
     "λ = {0} copies per partition — high; near saturation the threshold error matters more. "
     "Dilute the sample (ideally so that λ is around {1}) [64]"),
    (r"do publikacji podaj liczbę partycji analizowanych i całkowitych, objętość partycji, "
     r"sposób ustawienia progu i stężenie z przedziałem ufności \(dMIQE2020\) \[62\]",
     "for publication report the number of analysed and total partitions, the partition "
     "volume, how the threshold was set and the concentration with its confidence interval "
     "(dMIQE2020) [62]"),
    (r"najbliżej optimum \(λ ≈ (\S+)\) jest rozcieńczenie (\d+)× — λ = (\S+), oczekiwane "
     r"(\d+) partycji dodatnich, CV ≈ (\S+) %",
     "closest to the optimum (λ ≈ {0}) is a {1}× dilution — λ = {2}, {3} positive partitions "
     "expected, CV ≈ {4} %"),
    (r"reakcja o (\d+) partycjach po (\S+) nL to (\S+) µL w partycjach — sprawdź w instrukcji "
     r"aparatu, ile z objętości reakcji faktycznie trafia do partycji",
     "a reaction with {0} partitions of {1} nL each holds {2} µL in partitions — check in the "
     "instrument's manual how much of the reaction volume actually reaches the partitions"),
    (r"trawienie DNA genomowego enzymem, który NIE tnie w amplikonie, rozdziela kopie leżące "
     r"blisko siebie i zmniejsza lepkość próbki — bez tego kopie w jednej cząsteczce trafiają "
     r"do jednej partycji i stężenie wychodzi zaniżone",
     "digesting genomic DNA with an enzyme that does NOT cut inside the amplicon separates "
     "copies lying close together and lowers the sample's viscosity — without it copies on one "
     "molecule land in the same partition and the concentration comes out too low"),
    (r"sprawdź też, czy enzym tnie wystarczająco często w całym genomie \(miejsce 4-zasadowe "
     r"tnie gęściej niż 6-zasadowe\) i czy bufor pasuje do mieszaniny dPCR",
     "also check that the enzyme cuts often enough across the genome (a 4-base site cuts more "
     "densely than a 6-base one) and that its buffer suits the dPCR mix"),
    (r"przy RNA \(RT-dPCR\) trawienie nie jest potrzebne",
     "with RNA (RT-dPCR) digestion is not needed"),
    (r"cyfrowy PCR: odczyt końcowy, bez krzywej standardowej; przy DNA genomowym potraw "
     r"próbkę enzymem, który nie tnie w amplikonie \(strona „dPCR”\), a stężenie ustaw tak, "
     r"by λ było w okolicach 1,6 kopii na partycję \[62, 64\]",
     "digital PCR: end-point reading, no standard curve; with genomic DNA digest the sample "
     "with an enzyme that does not cut inside the amplicon (the “dPCR” page) and set the "
     "concentration so that λ is around 1.6 copies per partition [62, 64]"),
    (r"cyfrowy PCR: krótkie amplikony \(max 200 bp\), odczyt końcowy, bez krzywej topnienia",
     "digital PCR: short amplicons (max 200 bp), end-point reading, no melt curve"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_DPCR]

# ── 2.7.0: working on the user's system, BLAST+ from the NCBI server ──
EN.update({
    "Gdzie liczyć": "Where to compute",
    "Automatycznie": "Automatically",
    "W Windows": "In Windows",
    "Obliczenia: ": "Computing: ",
    "Pobierz BLAST+": "Download BLAST+",
    "Wskaż folder…": "Choose folder…",
    "Folder z programami BLAST+ (bin)": "Folder with the BLAST+ programs (bin)",
    "W tym folderze nie ma programów BLAST+ (blastn, makeblastdb, blastdbcmd). Wskaż folder "
    "„bin” z paczki NCBI.":
        "This folder has no BLAST+ programs (blastn, makeblastdb, blastdbcmd). Choose the "
        "“bin” folder from the NCBI package.",
    "Znaleziono BLAST+": "BLAST+ found",
    "BLAST+ z serwera NCBI (ok. 150–300 MB) do folderu użytkownika — bez uprawnień "
    "administratora":
        "BLAST+ from the NCBI server (about 150–300 MB) into the user's folder — no "
        "administrator rights needed",
    "Część obliczeniowa jest już gotowa w tym systemie — program działa w pełnym trybie. "
    "Jeśli coś nie działa, uruchom go ponownie.":
        "The computing part is now ready in this system — the program runs in full mode. If "
        "something does not work, restart it.",
})
_P_NOWSL = [
    (r"(\S+): brakuje części obliczeniowej \((.+)\) — program może ją doinstalować sam "
     r"\(strona „Środowisko”\), bez uprawnień administratora",
     "{0}: the computing part is missing ({1}) — the program can install it itself (the "
     "“Environment” page), with no administrator rights"),
    (r"(\S+) — okno i obliczenia w tym systemie", "{0} — window and computing in this system"),
    (r"Linux w WSL \((.+)\)", "Linux in WSL ({0})"),
    (r"Linux \((.+)\) — brakuje: (.+)", "Linux ({0}) — missing: {1}"),
    (r"pobierz BLAST\+ z serwera NCBI \(bez administratora\); albo: sudo apt install (.+)",
     "download BLAST+ from the NCBI server (no administrator); or: sudo apt install {0}"),
    (r"pobierz BLAST\+ z serwera NCBI \(bez administratora\)",
     "download BLAST+ from the NCBI server (no administrator)"),
    (r"BLAST\+: pobieram (\S+) z serwera NCBI", "BLAST+: downloading {0} from the NCBI server"),
    (r"BLAST\+: sprawdzam sumę kontrolną", "BLAST+: checking the checksum"),
    (r"BLAST\+: suma kontrolna zgodna", "BLAST+: checksum matches"),
    (r"BLAST\+: rozpakowuję", "BLAST+: unpacking"),
    (r"BLAST\+ gotowy: (.+) \(wersja (.+)\)", "BLAST+ ready: {0} (version {1})"),
    (r"BLAST\+: nie udało się pobrać sumy kontrolnej \((.+)\)",
     "BLAST+: could not download the checksum ({0})"),
    (r"suma kontrolna pobranej paczki BLAST\+ się nie zgadza — pobieranie przerwane \(plik "
     r"usunięty\); spróbuj ponownie",
     "the checksum of the downloaded BLAST+ package does not match — the download was stopped "
     "(the file was removed); try again"),
    (r"na serwerze NCBI nie ma paczki BLAST\+ dla tego systemu \((.+)\) — zainstaluj BLAST\+ "
     r"ręcznie i wskaż folder w „Środowisku”",
     "the NCBI server has no BLAST+ package for this system ({0}) — install BLAST+ yourself "
     "and point to its folder in “Environment”"),
    (r"w rozpakowanej paczce nie znalazłam programów BLAST\+ \((.+)\)",
     "the unpacked package does not contain the BLAST+ programs ({0})"),
    (r"paczka zawiera ścieżkę poza folderem: (.+)",
     "the package contains a path outside the folder: {0}"),
    (r"paczka zawiera dowiązanie poza folderem: (.+)",
     "the package contains a link outside the folder: {0}"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_NOWSL]

# ── 3.11.0: one way of computing (Windows or Linux), no WSL ──
EN.update({
    "Obliczenia: w tym systemie.": "Computing: in this system.",
    "Narzędzia bez wymagań działają zawsze.": "Tools without requirements always work.",
    "Kontrola środowiska": "Environment check",
    "Kliknij „Sprawdź ponownie”": "Click “Check again”",
    "Przejdź do „Środowiska”": "Go to “Environment”",
    "Tryb podglądowy — brakuje części obliczeniowej. Program pobierze ją na stronie "
    "„Środowisko”. Na razie możesz przeglądać i eksportować zapisane wyniki.":
        "Preview mode — the computing part is missing. The program will download it on the "
        "“Environment” page. For now you can browse and export saved results.",
    "Instalacja zakończona. Jeśli doinstalowano pakiety Pythona, uruchom program ponownie.":
        "Installation finished. If Python packages were installed, restart the program.",
    "sudo apt-get install ": "sudo apt-get install ",
    "Podaj hasło użytkownika (nie jest zapisywane).":
        "Enter the user password (it is not saved).",
})
EN.update({
    "w PATH": "in PATH",
})
_P_BLASTROW = [
    (r"BLAST\+ — (.+)", "BLAST+ — {0}"),
    (r"brak: (.+)", "missing: {0}"),
]
PATTERNS[:0] = [(re.compile(p, re.S), t) for p, t in _P_BLASTROW]

# ── 2.8.0: dokumenty przeniesione do docs/ ──
EN.update({
    "Licencje bibliotek: docs/THIRD_PARTY_LICENSES.md; cytowanie: CITATION.cff. Nazwa i logo "
    "GyraCore są znakami programu — zmieniona wersja musi mieć własną nazwę i logo "
    "(docs/TRADEMARKS.pl.md).":
        "Third-party licences: docs/THIRD_PARTY_LICENSES.md; citation: CITATION.cff. The "
        "GyraCore name and logo are marks of the program — a modified version must use its "
        "own name and logo (docs/TRADEMARKS.md).",
})

# ── 3.14.0: the standalone tools — named result sets ──
EN.update({
    "Zestaw": "Set",
    "nazwa (opcjonalna)": "name (optional)",
    "Nowy": "New",
    "Poprzednie wyniki": "Previous results",
    "Dopisuj tutaj": "Append here",
    "Wczytaj": "Load",
    "Usunąć zestaw": "Delete the set",
    "Zapisane w nim analizy przepadną.": "The analyses saved in it will be lost.",
    "Nie udało się usunąć wszystkiego: ": "Could not delete everything: ",
    "ta nazwa jest zajęta przez folder narzędzia":
        "this name is taken by a tool folder",
})

# ── 3.16.0: the tool card — the set, the analysis console, the results ──
EN.update({
    "Analiza": "Analysis",
    "Wyniki": "Results",
    "Usuń zestaw": "Delete set",
    "W tym zestawie:": "In this set:",
})

# ── 3.17.0: a set linked to a project (a reference only) ──
EN.update({
    "— bez projektu —": "— no project —",
    "Powiązane analizy (poza projektem):": "Linked analyses (outside the project):",
    "Usuń projekt": "Delete project",
    "Anuluj": "Cancel",
})

# ── 3.18.0: the report of a tool set ──
EN.update({
    "Raport zestawu ⤓": "Set report ⤓",
    "Dla recenzenta ⤓": "For the reviewer ⤓",
})

# ── 3.19.0: result versions ──
EN.update({
    "Usunąć tę wersję wyniku?": "Delete this version of the result?",
    "Nie udało się usunąć tej wersji.": "Could not delete this version.",
})

# ── 3.19.0: describing the differences between result versions ──
_P_DIFF = [
    (r"(.+): pojawiło się", "{0}: appeared"),
    (r"(.+): zniknęło", "{0}: disappeared"),
    (r"(.+): liczba pozycji (\d+) → (\d+)", "{0}: item count {1} → {2}"),
]
PATTERNS[:0] = [(re.compile(p_, re.S), t) for p_, t in _P_DIFF]

EN.update({
    "Co się zmieniło": "What changed",
    "Ta wersja niczym się nie różni od obecnego wyniku.":
        "This version is no different from the current result.",
    "Plik JSON": "JSON file",
})

# ── 3.21.0: "Project data" as a stage in the project tree ──
EN.update({
    "Dane projektu": "Project data",
    "— brak pobranych organizmów —": "— no organisms downloaded —",
    "Zastosuj do projektu": "Apply to the project",
    "Pobierz to wydanie": "Download this release",
    "Dane tego projektu": "This project’s data",
    "Co to zmienia": "What this changes",
    "1. Organizm i wydanie": "1. Organism and release",
    "2. Pliki": "2. Files",
    "3. Źródło sekwencji": "3. Sequence source",
    "Folder danych organizmu": "Organism data folder",
    "Indeks sekwencji (plik .sqlite)": "Sequence index (.sqlite file)",
    "Baza BLAST RNA (off-target)": "BLAST RNA database (off-target)",
    "Baza genomowa (region DNA, SNP)": "Genome database (DNA region, SNP)",
    "Wskaż…": "Choose…",
    "Wskaż folder danych": "Choose the data folder",
    "Wskaż plik indeksu": "Choose the index file",
    "niepełne": "incomplete",
    "nie pobrane": "not downloaded",
    "brak projektu": "no project",
    "Otwórz „Dane i bazy”": "Open “Data and databases”",
    "Do wyboru są organizmy pobrane na tym komputerze. Wydanie danych jest częścią wyniku "
    "— projekt policzony na innym wydaniu nie jest wprost porównywalny z poprzednim.":
        "The choice covers organisms downloaded on this computer. The data release is part "
        "of the result — a project computed on another release is not directly comparable "
        "with the previous one.",
    "Program wypełnia je z profilu organizmu. Zmieniaj tylko wtedy, gdy trzymasz dane "
    "gdzie indziej.":
        "The program fills them in from the organism profile. Change them only if you keep "
        "the data elsewhere.",
})

# ── 3.22.0: choosing the data in the tool card ──
EN.update({
    "Dane do tej analizy": "Data for this analysis",
    "Zmień mimo to": "Change anyway",
    "Organizm z biblioteki programu. Wybór dotyczy tylko tego narzędzia — niczego "
    "w programie nie przestawia.":
        "An organism from the program library. The choice applies to this tool only — "
        "it changes nothing in the program.",
})

# ── the SNP engine notes (until now they leaked in Polish into the English window) ──
EN.update({
    "podaj dłuższą sekwencję albo zmień zakres":
        "enter a longer sequence or change the range",
    "podaj dłuższą sekwencję wokół SNP albo zmień zakres produktu":
        "enter a longer sequence around the SNP or change the product range",
})
_P_SNP_NOTES = [
    (r"ARMS: nie znalazłam startera wspólnego dla produktu (\d+)–(\d+) bp",
     "ARMS: could not find a common primer for a {0}–{1} bp product"),
    (r"HRM: nie znalazłam pary starterów dla amplikonu (\d+)–(\d+) bp wokół SNP",
     "HRM: could not find a primer pair for a {0}–{1} bp amplicon around the SNP"),
    (r"nie znalazłam pary starterów dla amplikonu (\d+)–(\d+) bp wokół SNP",
     "could not find a primer pair for a {0}–{1} bp amplicon around the SNP"),
    (r"nie znalazłam startera wspólnego dla produktu (\d+)–(\d+) bp",
     "could not find a common primer for a {0}–{1} bp product"),
]
PATTERNS[:0] = [(re.compile(p_, re.S), t) for p_, t in _P_SNP_NOTES]

# ── 3.23.0: choosing an organism narrows the list of releases; an empty library ──
EN.update({
    "— dowolny organizm —": "— any organism —",
    "— brak pobranych danych —": "— no data downloaded —",
})

# ── 3.25.0: "Data and databases" as a library — adding organisms ──
EN.update({
    "1. Dodaj organizm": "1. Add an organism",
    "2. Pobierz dane tego organizmu": "2. Download this organism’s data",
    "3. Bazy BLAST": "3. BLAST databases",
    "Dodaj ręcznie z plików…": "Add manually from files…",
    "Co jest na dysku": "What is on disk",
    "Z wbudowanej listy (zwierzęta, rośliny, grzyby, pierwotniaki, bakterie, wirusy), "
    "po nazwie łacińskiej albo taxid — program znajdzie genom referencyjny i weźmie "
    "najnowsze wydanie. Starsze wydania i własne organizmy z plików: "
    "„Zarządzaj organizmami…”.":
        "From the built-in list (animals, plants, fungi, protists, bacteria, viruses), by "
        "Latin name or taxid — the program finds the reference genome and takes the newest "
        "release. Older releases and your own organisms from files: “Manage organisms…”.",
    "Transkrypty z adnotacją egzonów i (opcjonalnie) genom. Każde wydanie ma własny "
    "folder, więc pobranie nowszego nie kasuje starszego.":
        "Transcripts with exon annotation and (optionally) the genome. Every release has "
        "its own folder, so downloading a newer one does not delete the older one.",
    "Baza RNA jest potrzebna, żeby wykluczyć produkty na innych genach; baza genomowa "
    "jest opcjonalna.":
        "The RNA database is needed to rule out products on other genes; the genome "
        "database is optional.",
})

# ── 3.26.0: the "default" version instead of "in use"; the organism catalogue in the tools ──
EN.update({
    "domyślne": "default",
    "Ustaw domyślne": "Set as default",
    "organizm domyślny — najpierw ustaw inny": "default organism — set another one first",
})


# ── 3.27.0: a custom organism from a download address as well ──
EN.update({
    "ścieżka do pliku albo adres http(s)/ftp": "file path or an http(s)/ftp address",
    "Pobieram: ": "Downloading: ",
    "Nie udało się pobrać: ": "Could not download: ",
})


# ── 4.0.0: the end of the "NCBI online" mode — design on downloaded data only ──
EN.update({
    "Program nie pobiera już transkryptów wprost z NCBI w trakcie projektowania (tryb "
    "„NCBI online”). Startery projektuje się teraz tylko na danych pobranych na dysk — "
    "dzięki temu wynik da się powtórzyć na tym samym wydaniu adnotacji, a specyficzność "
    "sprawdzić programem BLAST+ względem całego transkryptomu.\n\nPobierz organizm na "
    "stronie „Dane i bazy” (przycisk „Pobierz dane”). Adres e-mail i klucz API NCBI nie są "
    "już potrzebne — program usunął je z ustawień.":
        "The program no longer fetches transcripts straight from NCBI while designing (the "
        "“NCBI online” mode). Primers are now designed only on data downloaded to disk — so "
        "the result can be repeated on the same annotation release, and specificity can be "
        "checked with BLAST+ against the whole transcriptome.\n\nDownload an organism on "
        "the “Data and databases” page (the “Download data” button). An e-mail address and "
        "an NCBI API key are no longer needed — the program has removed them from the "
        "settings.",
    "dane lokalne": "local data",
    "brak — pobierz dane organizmu": "missing — download the organism data",
    "NCBI online (projekt policzony przed wersją 4.0.0)":
        "NCBI online (project computed before version 4.0.0)",
})


# ── 4.1.0: the parts of an organism's data (set / index / BLAST databases) ──
EN.update({
    "Baza genomowa": "Genome database",
    "niedostępna": "not available",
    "organizm dodany z samego transkryptomu, bez pliku genomu":
        "organism added from a transcriptome only, with no genome file",
    "to wydanie Ensembl nie udostępnia pliku genomu (DNA toplevel)":
        "this Ensembl release provides no genome file (DNA toplevel)",
    "ten organizm nie ma pliku genomu": "this organism has no genome file",
    "Ustaw domyślny": "Set as default",
    "Ustaw jako RNA": "Use as the RNA database",
    "Ustaw jako genomową": "Use as the genome database",
})


# ── 4.2.0: the rules for using the name and the logo, visible in the program ──
EN.update({
    "Znaki towarowe": "Trademarks",
    "Prywatność, zastrzeżenia i znaki": "Privacy, disclaimer and marks",
})


# ── 4.3.0: the program checks for a newer version by itself ──
EN.update({
    "Sprawdź aktualizacje": "Check for updates",
    "Sprawdzaj raz dziennie przy starcie": "Check once a day at start-up",
    "Aktualizacja programu": "Program update",
    "Sprawdzam…": "Checking…",
    "Aktualizacja nie powiodła się:": "The update failed:",
    "Nie udało się uruchomić ponownie: ": "Could not restart: ",
})


# ── 4.5.0: dobrowolne wsparcie autora ──
EN.update({
})
