# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/methods.py — the description of the design method (the "About"
page), in PL and EN.

The content matches what gyracore_primer/engine/design.py actually does (the
default values, the strict profile). The source numbers [n] are shared between
the steps and the list of sources. The module does not import the engine, so it
works in a window started on Windows too.
"""

# (PL title, EN title, PL description, EN description, sources)
STEPS = [
    ("Sekwencje i warianty genu",
     "Gene sequences and variants",
     "Program czyta wszystkie transkrypty genu razem z granicami egzonów z danych "
     "pobranych na dysk: z NCBI RefSeq (GenBank RNA + adnotacja GFF3; NM_/NR_, opcjonalnie "
     "przewidywane XM_/XR_), z Ensembl / Ensembl Genomes (cDNA i ncRNA + adnotacja GTF; "
     "długości egzonów z GTF sprawdzane z długością sekwencji) albo z plików użytkownika "
     "(genom + GTF/GFF3 — transkrypty składane z egzonów, nić − odwrócona i komplementarna — "
     "albo sam transkryptom). Dla bakterii, archeonów i wirusów RefSeq ma genom i adnotację "
     "GFF3 (adnotacja PGAP) bez pliku transkryptów — geny są składane z genomu (gen → CDS).",
     "The program reads all transcripts of the gene with their exon boundaries from data "
     "downloaded to disk: from NCBI RefSeq (GenBank RNA + GFF3 annotation; NM_/NR_, optionally "
     "predicted XM_/XR_), from Ensembl / Ensembl Genomes (cDNA and ncRNA + GTF annotation; exon "
     "lengths from the GTF checked against the sequence length) or from the user's files "
     "(genome + GTF/GFF3 — transcripts spliced from exons, minus strand reverse-complemented — or "
     "a transcriptome only). For bacteria, archaea and viruses RefSeq provides the genome and a "
     "GFF3 annotation (PGAP) without a transcript file — genes are built from the genome "
     "(gene → CDS).",
     "[12] [33] [34] [35] [36]"),
    ("Wybór transkryptu",
     "Transcript choice",
     "Wariant główny / referencja: MANE Select (tylko człowiek) → RefSeq Select (człowiek, "
     "mysz) → Ensembl canonical (adnotacje Ensembl/GENCODE) → „transcript variant 1” → "
     "najdłuższy kodujący (albo wariant wskazany ręcznie); gen z jednym transkryptem — „jedyny "
     "wariant”. Gdy decyduje heurystyka (inne organizmy), raport to zaznacza.",
     "Main variant / reference: MANE Select (human only) → RefSeq Select (human, mouse) → "
     "Ensembl canonical (Ensembl/GENCODE annotations) → “transcript variant 1” → longest coding "
     "(or a manually chosen variant); a gene with one transcript — “only variant”. When a "
     "heuristic decides (other organisms), the report says so.",
     "[1] [21] [37]"),
    ("Region docelowy",
     "Target region",
     "Wariant główny: złącza ekson–ekson występujące tylko w wariancie głównym. Gdy takich "
     "złącz nie ma albo nie dają kandydata, program projektuje na WSZYSTKICH złączach wariantu "
     "głównego i pokazuje też pary dające produkt na innych wariantach — z uwagą i bez "
     "rekomendacji (nie spełniają kryterium strategii). Strategia pan-izoformowa: regiony "
     "wspólne dla wszystkich kodujących wariantów (k-mery 20 nt) i złącza wspólne dla nich "
     "wszystkich.",
     "Main variant: exon–exon junctions present only in the main variant. When there are none, "
     "or they give no candidate, the program designs on ALL junctions of the main variant and "
     "also shows pairs that give a product on other variants — with a note and without a "
     "recommendation (they do not meet the strategy criterion). Pan-isoform strategy: regions "
     "shared by all coding variants (20-nt k-mers) and junctions shared by all of them.",
     "[2]"),
    ("Kandydaci (Primer3)",
     "Candidates (Primer3)",
     "Startery 18–25 nt, Tm 58–62 °C (optimum 60 °C), różnica Tm ≤ 2 °C, GC 40–60 %, "
     "≤ 3 G/C w ostatnich 5 nt końca 3′ i co najmniej jedna G/C na końcu, powtórzenia jednego "
     "nukleotydu ≤ 4 i dinukleotydu ≤ 3× (ostrzej niż Primer3); amplikon 70–150 bp. Podana Tm "
     "dotyczy WARUNKÓW DOMYŚLNYCH Primer3 (50 mM jonów jednowartościowych, 1,5 mM Mg²⁺, "
     "0,6 mM dNTP, 50 nM starter), nie warunków mastermiksu — Tm w warunkach reakcji jest "
     "liczona osobno i podana w raporcie, i jest zauważalnie wyższa. Gdy przy złączu nie ma "
     "żadnego kandydata, program luzuje kryteria krokami: amplikon do 60–200 bp, Tm do "
     "57–63 °C z różnicą ≤ 3 °C, a na końcu GC 30–70 % — wszystko w granicach domyślnych "
     "Primer3 (Tm 57–63 °C, GC 20–80 %). Użyty krok jest wypisany w nocie genu. Tm i energie "
     "z parametrów najbliższych sąsiadów SantaLucia.",
     "Primers 18–25 nt, Tm 58–62 °C (optimum 60 °C), Tm difference ≤ 2 °C, GC 40–60 %, "
     "≤ 3 G/C in the last 5 nt of the 3′ end and at least one G/C at the end, single-nucleotide "
     "runs ≤ 4 and dinucleotide repeats ≤ 3× (stricter than Primer3); amplicon 70–150 bp. The "
     "Tm given here is for the PRIMER3 DEFAULT CONDITIONS (50 mM monovalent ions, 1.5 mM Mg²⁺, "
     "0.6 mM dNTP, 50 nM primer), not for the master mix — the Tm in reaction conditions is "
     "computed separately, reported, and is noticeably higher. When no candidate exists at the "
     "junction, the program relaxes the criteria in steps: amplicon up to 60–200 bp, Tm up to "
     "57–63 °C with a difference ≤ 3 °C, and finally GC 30–70 % — all within the Primer3 "
     "defaults (Tm 57–63 °C, GC 20–80 %). The step used is written in the gene note. Tm and "
     "energies from SantaLucia nearest-neighbour parameters.",
     "[3] [4] [6] [9]"),
    ("Ochrona przed gDNA",
     "gDNA protection",
     "Wariant główny: jeden starter zawsze leży na złączu ekson–ekson (≥ 12 nt po stronie 5′ i "
     "4–8 nt po stronie 3′ złącza). Primer-BLAST wymaga po stronie 5′ tylko ≥ 7 nt; program "
     "wymusza więcej — 20 nt minus maksimum po stronie 3′ — żeby strona 3′ zmieściła się "
     "w „Max 3′ match” ≤ 8. To kryterium ostrzejsze od domyślnego i bywa przyczyną braku "
     "kandydata (zobacz benchmark). Strategia pan-izoformowa: "
     "starter na wspólnym złączu albo startery w różnych egzonach (amplikon obejmuje intron). "
     "Złącze ogranicza, ale nie wyklucza amplifikacji gDNA — kontrola −RT jest obowiązkowa.",
     "Main variant: one primer always spans an exon–exon junction (≥ 12 nt on the 5′ side and "
     "4–8 nt on the 3′ side). Primer-BLAST requires only ≥ 7 nt on the 5′ side; the program "
     "requires more — 20 nt minus the maximum on the 3′ side — so that the 3′ side fits within "
     "“Max 3′ match” ≤ 8. This is stricter than the default and is sometimes why no candidate "
     "is found (see the benchmark). Pan-isoform strategy: a primer "
     "on a shared junction or primers in different exons (the amplicon spans an intron). A "
     "junction limits but does not exclude gDNA amplification — a −RT control is mandatory.",
     "[2] [2b] [6]"),
    ("Struktury w warunkach reakcji",
     "Structures in reaction conditions",
     "Spinki, homo- i heterodimery oraz dimery zakotwiczone na końcu 3′ są liczone przy stężeniach "
     "z mastermiksu (Mg²⁺ 3 mM, dNTP 0,8 mM, starter 500 nM) z korektą Mg²⁺/dNTP. Progi profilu "
     "restrykcyjnego: spinka i dimer ≤ 40 °C, dimer 3′ ≤ 30 °C. Heurystyka: koniec 3′ tworzy "
     "najwyżej 3 ciągłe pary Watsona–Cricka (od wersji 2.0.0; wcześniej ≤ 2 z parami G·T — "
     "w benchmarku na parach PrimerBank ta reguła oznaczała 89 % par, które zadziałały).",
     "Hairpins, homo- and heterodimers and 3′-anchored dimers are calculated at master-mix "
     "concentrations (Mg²⁺ 3 mM, dNTP 0.8 mM, primer 500 nM) with Mg²⁺/dNTP correction. "
     "Restrictive-profile thresholds: hairpin and dimer ≤ 40 °C, 3′ dimer ≤ 30 °C. Heuristic: "
     "the 3′ end forms at most 3 contiguous Watson–Crick pairs (since 2.0.0; before: ≤ 2 incl. "
     "G·T — in the PrimerBank benchmark that rule flagged 89 % of pairs that worked).",
     "[3] [7] [8] [11]"),
    ("Dostępność matrycy",
     "Template accessibility",
     "Heurystyka (ViennaRNA): miejsce wiązania końca 3′ startera nie może być silnie sparowane "
     "w temperaturze przyłączania. Program zwija ODCINEK AMPLIKONU (70–150 nt) i jego odwrotne "
     "dopełnienie — nie cały transkrypt; struktury pełnej matrycy nie liczy. Próg: średnie "
     "prawdopodobieństwo sparowania 5 nt naprzeciw końca 3′ ≤ 0,5 (ustawienie programu, nie "
     "norma). Bez ViennaRNA ten krok nie jest wykonywany i raport to zaznacza.",
     "Heuristic (ViennaRNA): the binding site of the primer 3′ end must not be strongly paired "
     "at the annealing temperature. The program folds THE AMPLICON SEGMENT (70–150 nt) and its "
     "reverse complement — not the whole transcript; the structure of the full template is not "
     "computed. Threshold: the mean pairing probability of the 5 nt opposite the 3′ end ≤ 0.5 "
     "(a program setting, not a standard). Without ViennaRNA this step is not run and the "
     "report says so.",
     "[10] [13]"),
    ("Specyficzność wobec wariantów",
     "Specificity across variants",
     "Reguła wiązania Primer-BLAST: starter „nie wiąże”, gdy ma ≥ 2 niedopasowania, w tym ≥ 2 "
     "w ostatnich 5 nt końca 3′; cele z ≥ 6 niedopasowaniami są pomijane; produkty ≤ 4000 bp. "
     "Wariant główny: produkt tylko na wariancie głównym. Pan-izoformowa: jeden produkt tej samej "
     "długości na każdym wariancie docelowym.",
     "Primer-BLAST binding rule: a primer “does not bind” with ≥ 2 mismatches including ≥ 2 in "
     "the last 5 nt of the 3′ end; targets with ≥ 6 mismatches are ignored; products ≤ 4000 bp. "
     "Main variant: a product on the main variant only. Pan-isoform: a single product of the "
     "same length on every target variant.",
     "[2] [14]"),
    ("Off-target i pseudogeny",
     "Off-target and pseudogenes",
     "Lokalny BLAST (blastn-short, słowo 7, E = 30000, bez maskowania niskiej złożoności) na całej "
     "bazie RNA RefSeq; z tą samą regułą wiązania szukane są produkty z innych genów. Opcjonalnie "
     "to samo na genomie — produkty z gDNA i pseudogenów. Produkty liczone są w obu "
     "orientacjach, więc wykrywane są też transkrypty o orientacji przeciwnej do celu (np. "
     "antysensowne lncRNA) — oznaczone na liście: ich cDNA powstaje przy RT z losowych "
     "heksamerów lub oligo(dT), a nie przy RT wyłącznie ze starterem R. Dwa zastrzeżenia: "
     "blastn dostaje ograniczenie liczby trafień (domyślnie 50 000 celów), a kontrola obejmuje "
     "tylko pary trafiające do raportu (domyślnie 15 najlepszych na gen) — nie wszystkich "
     "kandydatów.",
     "Local BLAST (blastn-short, word 7, E = 30000, no low-complexity masking) against the whole "
     "RefSeq RNA database; the same binding rule is used to find products from other genes. "
     "Optionally the same on the genome — products from gDNA and pseudogenes. Products are "
     "counted in both orientations, so transcripts in the orientation opposite to the target "
     "(e.g. antisense lncRNAs) are also detected — marked in the list: their cDNA is made by RT "
     "with random hexamers or oligo(dT), but not by RT with the R primer alone. Two caveats: "
     "blastn is given a cap on the number of hits (50,000 targets by default), and the check "
     "covers only the pairs that reach the report (by default the best 15 per gene) — not all "
     "candidates.",
     "[2] [15]"),
    ("Geny bez intronów (bakterie, archeony, wirusy)",
     "Genes without introns (bacteria, archaea, viruses)",
     "Starter na złączu ekson–ekson jest niemożliwy, więc w strategii „wariant główny” para "
     "powstaje w dowolnym miejscu transkryptu, specyficzna dla wariantu głównego (ta sama "
     "reguła wiązania), z pełną kontrolą struktur i off-target. Test gDNA pomija produkt "
     "z locus samego genu (oczekiwany) i szuka innych miejsc w genomie (paralogi, kopie). "
     "Rekomendacja wymaga DNazy i kontroli −RT (MIQE).",
     "A primer on an exon–exon junction is impossible, so in the “main variant” strategy the pair "
     "is placed anywhere on the transcript, specific to the main variant (the same binding "
     "rule), with full structure and off-target checks. The gDNA test ignores the product from "
     "the gene's own locus (expected) and looks for other genomic sites (paralogues, copies). "
     "The recommendation requires DNase treatment and a −RT control (MIQE).",
     "[2] [5]"),
    ("Kontrola gospodarza",
     "Host check",
     "Dla patogenu lub symbionta (np. bakteria, wirus w tkance człowieka) i w modelach "
     "ksenoprzeszczepów (np. ludzki guz w myszy: startery na gen człowieka nie mogą wykrywać "
     "transkryptów myszy) każda para jest sprawdzana BLAST-em także na transkryptach i (jeśli "
     "jest) genomie wybranego gospodarza — ta sama reguła wiązania co w kontroli off-target. "
     "Produkt u gospodarza wyklucza rekomendację.",
     "For a pathogen or symbiont (e.g. a bacterium or virus in human tissue) and in xenograft "
     "models (e.g. a human tumour in a mouse: primers for a human gene must not detect mouse "
     "transcripts) every pair is also checked with BLAST against the transcripts and (if "
     "present) the genome of the selected host — the same binding rule as in the off-target "
     "check. A product in the host excludes the recommendation.",
     "[2] [15]"),
    ("SNP w miejscach wiązania",
     "SNPs in binding sites",
     "Startery są mapowane na genom przez transkrypty Ensembl, a warianty (dbSNP i bazy "
     "gatunkowe Ensembl) w miejscach "
     "wiązania oceniane według częstości (MAF ≥ 1 %) i odległości od końca 3′. Częsty wariant "
     "w ostatnich 5 nt końca 3′ wyklucza rekomendację (niedopasowanie przy końcu 3′ najsilniej "
     "obniża wydajność); dalej od końca 3′ — ostrzeżenie. „ok” znaczy dokładnie: nie ma "
     "wariantu o ZNANEJ częstości ≥ 1 %. Ensembl nie podaje MAF dla wielu wariantów, więc gdy "
     "w miejscu wiązania są tylko takie, raport pisze „warianty o nieznanej częstości: N” — nie "
     "„ok”. Gdy Ensembl odrzuci zapytanie o region (dla startera na złączu region obejmuje cały "
     "intron, więc przy dużych intronach to się zdarza), raport pisze „nie sprawdzono” z "
     "powodem. Wymaga internetu; dla gatunków bez danych o wariantach w Ensembl raport pisze "
     "„brak danych”.",
     "Primers are mapped to the genome through Ensembl transcripts and dbSNP variants in the "
     "binding sites are assessed by frequency (MAF ≥ 1 %) and distance from the 3′ end. A common "
     "variant in the last 5 nt of the 3′ end excludes recommendation (a mismatch near the 3′ end "
     "lowers efficiency most); further from the 3′ end — a warning. “ok” means exactly: there "
     "is no variant with a KNOWN frequency ≥ 1 %. Ensembl does not give MAF for many variants, "
     "so when a binding site holds only such variants the report says “variants of unknown "
     "frequency: N” — not “ok”. When Ensembl refuses the region query (for a primer on a "
     "junction the region spans the whole intron, so with large introns this happens), the "
     "report says “not checked” with the reason. Requires internet; for species without "
     "variant data in Ensembl the report says “no data”.",
     "[14] [20]"),
    ("Struktura amplikonu",
     "Amplicon structure",
     "Obie nici amplikonu są zwijane w temperaturze przyłączania (ViennaRNA, parametry DNA, sól "
     "reakcji): ΔG najtrwalszej struktury i odsetek sparowanych zasad w miejscach wiązania "
     "starterów. Struktura obejmująca ≥ 50 % miejsca wiązania jest oznaczana do sprawdzenia.",
     "Both amplicon strands are folded at the annealing temperature (ViennaRNA, DNA parameters, "
     "reaction salt): ΔG of the most stable structure and the share of paired bases in the "
     "primer binding sites. A structure covering ≥ 50 % of a binding site is flagged for review.",
     "[10] [13]"),
    ("Krzywa topnienia (model)",
     "Melt curve (model)",
     "Model statystyczny typu Polanda–Scheragi (jak w MELTSIM i uMELT, z uproszczeniami "
     "wymienionymi niżej): każda para zasad amplikonu jest zamknięta albo otwarta; sąsiednie "
     "zamknięte pary dają energię najbliższych sąsiadów (SantaLucia 1998) z korektą soli "
     "(Mg²⁺ przeliczony na równoważnik Na⁺ wg von Ahsena); wewnętrzne pętle mają wagę "
     "σ·(l+1)^(−c), σ = 1,26·10⁻⁵, c = 1,8 (MELTSIM); dysocjacja nici przy stężeniu produktu "
     "0,5 µM. Funkcja podziału liczona dokładnie (rekurencje w przód i wstecz). Wynik: krzywa "
     "−dθ/dT, czyli pochodna udziału par zamkniętych po temperaturze (to, co aparat HRM "
     "pokazuje jako −dF/dT, zakładając, że fluorescencja jest proporcjonalna do udziału "
     "dsDNA), Tm szczytu, liczba pików (drugi pik ≥ 25 % wysokości = ryzyko dwóch pików) "
     "i mapa topnienia każdej pozycji amplikonu. Gdy pełnej krzywej nie da się policzyć, "
     "a amplikon ma co najmniej 100 bp, program podaje PRZYBLIŻENIE: dzieli amplikon na dwa "
     "odcinki po ≥ 50 bp i wybiera podział o największej różnicy zawartości GC, a różnicę Tm "
     "domen szacuje jako 0,41 °C na każdy 1 % różnicy GC [19]. ΔTm ≥ 10 °C (≈ 24 % różnicy GC) "
     "to ostrzeżenie o ryzyku dwóch pików. Amplikon krótszy niż 100 bp topnieje zwykle jedną "
     "domeną i przybliżenia nie dostaje. Uproszczenia wobec modelu pełnego: kara za "
     "koniec A·T liczona dla końców cząsteczki, nie dla końców każdej helisy; końce rozplatają "
     "się bez kary; dysocjacja nici traktowana dwustanowo (funkcja podziału w roli stałej "
     "równowagi); siatka temperatur 60–100 °C. Model NIE jest skalibrowany na danych "
     "doświadczalnych — służy do liczby i rozstawu pików, nie do bezwzględnej Tm.",
     "A Poland–Scheraga type statistical model (as in MELTSIM and uMELT, with the "
     "approximations listed below): every base pair of the amplicon is closed or open; "
     "neighbouring closed pairs carry nearest-neighbour energies (SantaLucia 1998) with a salt "
     "correction (Mg²⁺ converted to Na⁺ equivalent after von Ahsen); internal loops weigh "
     "σ·(l+1)^(−c), σ = 1.26·10⁻⁵, c = 1.8 (MELTSIM); strand dissociation at a product "
     "concentration of 0.5 µM. The partition function is computed exactly (forward and backward "
     "recursions). Result: the −dθ/dT curve, the derivative of the helix fraction with respect "
     "to temperature (what an HRM instrument shows as −dF/dT, assuming fluorescence is "
     "proportional to the dsDNA fraction), peak Tm, number of peaks (a second peak ≥ 25 % of "
     "the height = risk of two peaks) and a melting map of every amplicon position. When the "
     "full curve cannot be computed and the amplicon is at least 100 bp, the program gives an "
     "APPROXIMATION: it splits the amplicon into two segments of ≥ 50 bp each, picks the split "
     "with the largest difference in GC content, and estimates the Tm difference of the domains "
     "as 0.41 °C per 1 % of GC difference [19]. A ΔTm ≥ 10 °C (≈ 24 % GC difference) is a "
     "warning about the risk of two peaks. An amplicon shorter than 100 bp usually melts as a "
     "single domain and gets no approximation. Approximations against a full model: the A·T end penalty is applied to the ends of the "
     "molecule, not to the ends of each helix; ends unwind without a penalty; strand "
     "dissociation is treated as two-state (the partition function used as an equilibrium "
     "constant); a temperature grid of 60–100 °C. The model is NOT calibrated against "
     "experimental data — use it for the number and spacing of peaks, not for absolute Tm.",
     "[4] [7] [18] [19] [30] [31] [32]"),
    ("Sonda hydrolizująca (opcjonalnie)",
     "Hydrolysis probe (optional)",
     "Primer3 projektuje sondę między starterami; zawsze GC 30–80 %, bez G na końcu 5′ "
     "(wygaszałaby fluorofor), powtórzenia jednego nukleotydu ≤ 3. Rodzaje: standardowa TaqMan — "
     "18–30 nt, Tm o 7–11 °C wyższa od starterów (ok. 68–70 °C); podwójnie wygaszana "
     "(wewnętrzny wygaszacz 9 nt od fluoroforu) — 20–36 nt, Tm o 5–10 °C wyższa, bo tło pozostaje "
     "niskie także dla dłuższych sond (pomaga w regionach ubogich w GC). Dla obu program liczy "
     "pełną Tm sondy i sprawdza dimery sondy ze starterami tej samej pary (heterodimer i koniec 3′ "
     "startera na sondzie — progi jak dla dimerów starterów). Sond MGB program nie projektuje: grupa MGB silnie podnosi Tm (12-mer z MGB "
     "ma Tm jak 27-mer bez niej), a jej model ma tylko płatny program producenta — końcowej Tm "
     "nie dałoby się sprawdzić bezpłatnie.",
     "Primer3 designs a probe between the primers; always GC 30–80 %, no G at the 5′ end (it "
     "would quench the fluorophore), single-nucleotide runs ≤ 3. Types: standard TaqMan — 18–30 "
     "nt, Tm 7–11 °C above the primers (about 68–70 °C); double-quenched (internal quencher 9 nt "
     "from the dye) — 20–36 nt, Tm 5–10 °C higher, because background stays low for longer "
     "probes as well (helps in GC-poor regions). For both the program computes the full probe "
     "Tm and checks probe dimers with the primers of the same pair (heterodimer and the primer's "
     "3′ end on the probe — the same thresholds as for primer dimers). The program does not "
     "design MGB probes: the MGB group strongly raises Tm (a 12-mer "
     "with MGB has the Tm of a 27-mer without it) and only the manufacturer's paid software has "
     "its model — the final Tm could not be checked free of charge.",
     "[3] [17] [25] [26] [66] [67] [68] [69] [70]"),
    ("Ranking i rekomendacja",
     "Ranking and recommendation",
     "Para jest „rekomendowana”, gdy spełnia WSZYSTKIE warunki: kryterium strategii (jedyny "
     "produkt na wariancie głównym albo produkt tej samej długości na każdym wariancie "
     "docelowym); ochrona przed gDNA (starter na złączu albo startery w różnych egzonach — "
     "chyba że cel nie ma intronów); kontrola off-target ze statusem „ok”; brak produktu "
     "z gDNA; brak produktu u gospodarza; brak częstego SNP w ostatnich 5 nt końca 3′; "
     "a dla pary wpisanej przez użytkownika — brak uwag. Dwie rzeczy warto wiedzieć: "
     "(1) bez lokalnej bazy BLAST RNA kontrola off-target ma status „nie sprawdzono”, więc "
     "ŻADNA para nie dostanie rekomendacji; (2) brak bazy genomowej daje „nie sprawdzono” "
     "przy gDNA i rekomendacji NIE blokuje — kontrola −RT jest wtedy tym ważniejsza. "
     "Kolejność par: rekomendacja → kryterium strategii → ochrona przed gDNA (złącze > intron "
     "> brak) → off-target → gDNA → gospodarz → zapas struktur (zaokrąglony do 5 °C) → kara "
     "Primer3. Raport podaje Tm w warunkach reakcji i zakres gradientu temperatury "
     "przyłączania.",
     "A pair is “recommended” when it meets ALL of the following: the strategy criterion (the "
     "only product on the main variant, or a product of the same length on every target "
     "variant); gDNA protection (a primer on a junction or primers in different exons — unless "
     "the target has no introns); the off-target check with status “ok”; no gDNA product; no "
     "product in the host; no common SNP in the last 5 nt of the 3′ end; and, for a pair "
     "entered by the user, no notes. Two things are worth knowing: (1) without a local BLAST "
     "RNA database the off-target check is “not checked”, so NO pair gets a recommendation; "
     "(2) a missing genomic database gives “not checked” for gDNA and does NOT block the "
     "recommendation — the −RT control then matters all the more. Order of pairs: "
     "recommendation → strategy criterion → gDNA protection (junction > intron > none) → "
     "off-target → gDNA → host → structure margin (rounded to 5 °C) → Primer3 penalty. The "
     "report gives Tm in reaction conditions and the annealing-gradient range.",
     "[3] [7]"),
    ("Region docelowy i rodzaj materiału",
     "Target region and type of material",
     "Opcjonalnie startery i amplikon tylko w wybranym fragmencie transkryptu referencyjnego "
     "(egzony, np. ex3-5, albo pozycje nt). Materiał: FFPE / zdegradowane RNA — amplikon ≤ 100 bp, "
     "bo krótkie amplikony dają wiarygodny pomiar na pofragmentowanym RNA; RT z oligo(dT) — "
     "amplikon najpierw w ostatnich 1500 nt transkryptu, bo wydajność odwrotnej transkrypcji "
     "maleje z odległością od ogona poly(A) — kierunek tej zależności jest ze źródeł, sama "
     "liczba 1500 nt jest ustawieniem programu (gdy się nie da — cały transkrypt i uwaga "
     "w raporcie).",
     "Optionally the primers and amplicon only in a chosen part of the reference transcript "
     "(exons, e.g. ex3-5, or nt positions). Material: FFPE / degraded RNA — amplicon ≤ 100 bp, "
     "since short amplicons give reliable measurements on fragmented RNA; oligo(dT)-primed RT — "
     "amplicon first within the last 1500 nt of the transcript, since RT yield decreases with "
     "distance from the poly(A) tail — the direction of that dependence comes from the sources, "
     "the 1500 nt figure itself is a program setting (otherwise the whole transcript, with a "
     "note in the report).",
     "[22] [23] [24]"),
    ("Sprawdzanie własnych starterów",
     "Checking your own primers",
     "Para wpisana przez użytkownika (z publikacji, z bazy, od współpracowników) jest oceniana "
     "tak jak pary programu: Primer3 w trybie check_primers (te same kryteria Tm, GC, końca 3′, "
     "spinek i dimerów), położenie na wariantach i ochrona przed gDNA, struktury w warunkach "
     "reakcji, dostępność matrycy, reguła wiązania Primer-BLAST na wszystkich wariantach, "
     "off-target i gDNA (BLAST), SNP, struktura amplikonu i krzywa topnienia. Rekomendację "
     "wykluczają: brak produktu, niedopasowania, produkt poza celem, brak produktu na "
     "wariantach docelowych i brak ochrony przed gDNA. Struktury, reguły Primer3, reguła "
     "końca 3′ i zakres amplikonu są ostrzeżeniami: w benchmarku na parach PrimerBank nie "
     "odróżniały par udanych od nieudanych (BENCHMARK.pl.md). Amplikon < 100 bp jest "
     "ostrzeżeniem z innego powodu: w tym samym benchmarku różnił obie grupy najsilniej "
     "(7 % par udanych wobec 37 % nieudanych, p < 0,001), ale ocena PrimerBank opiera się na "
     "BLAST zsekwencjonowanego produktu, a krótka sekwencja łatwiej pasuje do kilku genów — "
     "część tej różnicy może więc być artefaktem oceny, nie wadą pary. Dlatego program "
     "ostrzega i radzi potwierdzić taki produkt sekwencjonowaniem, a nie zdejmuje "
     "rekomendacji.",
     "A pair entered by the user (from a publication, a database or colleagues) is evaluated "
     "like the program's pairs: Primer3 in check_primers mode (the same Tm, GC, 3′-end, "
     "hairpin and dimer criteria), position on the variants and gDNA protection, structures in "
     "reaction conditions, template accessibility, the Primer-BLAST binding rule on all "
     "variants, off-target and gDNA (BLAST), SNPs, amplicon structure and melt curve. The "
     "recommendation is excluded by: no product, mismatches, an off-target product, no product "
     "on target variants and no gDNA protection. Structures, Primer3 rules, the 3′-end rule "
     "and the amplicon range are warnings: in the PrimerBank benchmark they did not separate "
     "pairs that worked from pairs that failed (BENCHMARK.md). An amplicon < 100 bp is a "
     "warning for a different reason: in the same benchmark it separated the groups most "
     "strongly (7 % of pairs that worked vs 37 % of those that failed, p < 0.001), but the "
     "PrimerBank label comes from a BLAST of the sequenced product and a short sequence more "
     "easily matches several genes — so part of that difference may be an artefact of the "
     "label rather than a fault of the pair. The program therefore warns and advises "
     "confirming such a product by sequencing instead of removing the recommendation.",
     "[2] [3]"),
    ("Startery do klonowania (ORF)",
     "Cloning primers (ORF)",
     "Strona „Klonowanie”: startery amplifikujące otwartą ramkę odczytu od ATG do kodonu stop, "
     "z ogonem 5′ (miejsce restrykcyjne albo własna nakładka na wektor). Położenie ORF pochodzi "
     "z adnotacji CDS (rekord GenBank albo plik GTF/GFF3 zapisany w indeksie) — program nie "
     "zgaduje ramki odczytu z sekwencji. Część wiążąca ma 18–30 nt i Tm ≥ 60 °C w warunkach "
     "reakcji; temperaturę przyłączania wybiera się po niej, nie po całym starterze. Przed "
     "miejscem restrykcyjnym program dodaje 6 zasad ochronnych (Addgene podaje 3–6, MIT 4–8) "
     "dobranych tak, by nie tworzyły spinki ani dimeru. Sprawdzane jest, czy wybrany enzym nie "
     "tnie wewnątrz insertu (miejsca z bazy REBASE przez Biopython), czy kodon stop zostaje "
     "(białko bez znacznika C-końcowego) i czy ogon jest wielokrotnością 3 (fuzja N-końcowa; "
     "ramkę w wektorze trzeba sprawdzić samodzielnie).",
     "The “Cloning” page: primers that amplify the open reading frame from ATG to the stop "
     "codon, with a 5′ tail (a restriction site or a custom overlap with the vector). The ORF "
     "position comes from the CDS annotation (a GenBank record or the GTF/GFF3 file stored in "
     "the index) — the program does not guess the reading frame from the sequence. The "
     "annealing part is 18–30 nt with Tm ≥ 60 °C in reaction conditions; the annealing "
     "temperature is chosen from it, not from the whole primer. Before the restriction site the "
     "program adds 6 protective bases (Addgene gives 3–6, MIT 4–8), chosen so that they do not "
     "form a hairpin or a dimer. The program checks whether the enzyme cuts inside the insert "
     "(sites from REBASE via Biopython), whether the stop codon is kept (protein without a "
     "C-terminal tag) and whether the tail length is a multiple of 3 (N-terminal fusion; the "
     "frame in the vector must be checked by the user).",
     "[3] [47] [48] [50]"),
    ("Sekwencjonowanie Sangera (sprawdzenie konstruktu)",
     "Sanger sequencing (construct verification)",
     "Plan odczytu całego produktu: program dobiera startery tak, aby każda zasada znalazła się "
     "w użytecznej części odczytu, opcjonalnie z obu nici. Jedna dobra reakcja daje 300–900 "
     "zasad użytecznego odczytu (domyślnie liczone 700; można zmienić pod swoje laboratorium), "
     "a pierwsze ok. 50 zasad za starterem jest zwykle nieczytelne, więc starter leży 50–300 nt "
     "przed odczytywanym miejscem. Każdy starter musi pasować tylko w jednym miejscu podanej "
     "sekwencji (18–26 nt, GC 40–60 %, Tm 55–65 °C, bez spinek i dimerów). Brzegów wstawki "
     "program nie obsadza starterami — czyta się je starterami z wektora (M13, T7, SP6, CMV), "
     "których program nie zna; przyjmuje przy tym ostrożnie, że odczyt z wektora sięga "
     "(odczyt − 300) zasad w głąb wstawki. Wynik podaje pokrycie i odcinki bez odczytu.",
     "A plan for reading the whole product: the program chooses primers so that every base "
     "falls within the usable part of a read, optionally on both strands. A good reaction gives "
     "300–900 bases of usable sequence (700 by default; adjustable to your laboratory), and the "
     "first ~50 bases after the primer are usually unreliable, so the primer sits 50–300 nt "
     "before the region to be read. Each primer must match only one place in the given sequence "
     "(18–26 nt, GC 40–60 %, Tm 55–65 °C, no hairpins or dimers). The program does not place "
     "primers at the ends of the insert — those are read with vector primers (M13, T7, SP6, "
     "CMV), which the program does not know; it conservatively assumes that a vector read "
     "reaches (read − 300) bases into the insert. The result reports coverage and stretches "
     "with no read.",
     "[48] [51]"),
    ("Genotypowanie SNP",
     "SNP genotyping",
     "Strona „Genotypowanie SNP”: oznaczenia dla jednego wariantu — numer rs (allele "
     "i położenie z Ensembl, sekwencja z pobranego genomu albo z Ensembl) lub własna sekwencja "
     "z zaznaczonym SNP. ARMS: dla każdego allelu starter z końcem 3′ na SNP i celowym drugim "
     "niedopasowaniem blisko końca (samo niedopasowanie terminalne bywa wydłużane przez "
     "polimerazę), plus starter wspólny; dwie reakcje i obowiązkowa kontrola wewnętrzna. "
     "tetra-ARMS: dwa startery zewnętrzne (prążek kontrolny) i dwa wewnętrzne allelospecyficzne "
     "w jednej reakcji, produkty różnej długości. Spośród wariantów niedopasowania (pozycja 2 "
     "i 3 od końca 3′, trzy zasady) program wybiera ten, który najmocniej różni allele, mierząc "
     "trwałość końca 3′ startera na matrycy każdego allelu (calc_end_stability). HRM: krótki "
     "amplikon z SNP; program liczy przewidywane krzywe topnienia obu homozygot (model "
     "Polanda–Scheragi) i podaje różnicę Tm oraz klasę SNP — zamiany między parami A::T i G::C "
     "dają 0,8–1,4 °C, zamiany zachowujące parę (C/G, A/T) < 0,4 °C i wymagają dodania 15 % "
     "znanej homozygoty.",
     "The “SNP genotyping” page: assays for a single variant — an rs number (alleles and "
     "position from Ensembl, sequence from the downloaded genome or from Ensembl) or your own "
     "sequence with the SNP marked. ARMS: for each allele a primer whose 3′ end sits on the SNP "
     "with a deliberate second mismatch near the end (a terminal mismatch alone is often "
     "extended by the polymerase), plus a common primer; two reactions and a mandatory internal "
     "control. tetra-ARMS: two outer primers (control band) and two inner allele-specific "
     "primers in one reaction, with products of different sizes. Among the mismatch variants "
     "(positions 2 and 3 from the 3′ end, three bases) the program picks the one that "
     "discriminates the alleles most strongly, measured as the stability of the primer's 3′ end "
     "on each allele's template (calc_end_stability). HRM: a short amplicon containing the SNP; "
     "the program computes predicted melting curves for both homozygotes (Poland–Scheraga "
     "model) and reports the Tm difference and the SNP class — exchanges between A::T and G::C "
     "pairs give 0.8–1.4 °C, exchanges preserving the pair (C/G, A/T) give < 0.4 °C and need "
     "15 % of a known homozygote added.",
     "[52] [53] [54] [55] [56]"),
    ("Metylacja (DNA po konwersji wodorosiarczynem)",
     "Methylation (bisulfite-converted DNA)",
     "Strona „Metylacja”: program sam liczy konwersję podanego odcinka genomowego "
     "(cytozyny niezmetylowane → uracyl czytany jako T, 5-metylocytozyny bez zmian) i szuka "
     "odcinków o wysokiej zawartości G+C i wysokiej częstości CpG. Po konwersji nici nie są "
     "komplementarne, więc oznaczenie projektuje się dla jednej z nich. BSP: startery bez CpG, "
     "z co najmniej dwiema zamienionymi cytozynami jako kontrolą pełnej konwersji — "
     "amplifikują obie matryce tak samo, a metylację odczytuje się z sekwencji produktu. "
     "Cytozyna blisko końca 3′ jest preferowana (lepiej kontroluje konwersję), ale nie jest "
     "wymagana; gdy jej nie ma, para dostaje ostrzeżenie. Krok awaryjny dopuszcza jedną "
     "zamienioną cytozynę — z notą „słabsza kontrola konwersji”. MSP: osobna para dla matrycy zmetylowanej i niezmetylowanej, startery z CpG "
     "(najlepiej w ostatnich 3 nt końca 3′); obie pary program szuka w tym samym miejscu, żeby "
     "obejmowały te same CpG, a różnicowanie matryc mierzy trwałością końca 3′ na obu "
     "matrycach. MS-HRM: para jak w BSP i krótki amplikon; program liczy przewidywane krzywe "
     "topnienia produktu zmetylowanego i niezmetylowanego oraz różnicę Tm. Progi wysp CpG "
     "(okno, G+C, obserwowane/oczekiwane CpG) są ustawieniem programu, nie normą.",
     "The “Methylation” page: the program computes the bisulfite conversion of the given "
     "genomic region itself (unmethylated cytosines → uracil, read as T; 5-methylcytosines "
     "unchanged) and looks for regions with a high G+C content and a high CpG frequency. After "
     "conversion the strands are not complementary, so an assay is designed for one of them. "
     "BSP: CpG-free primers with at least two converted cytosines as a "
     "control of complete conversion — they amplify both templates equally and methylation is "
     "read from the sequence of the product. A cytosine near the 3′ end is preferred (it "
     "controls conversion better) but is not required; when there is none, the pair gets a "
     "warning. A fallback step allows a single converted cytosine — with a note “weaker "
     "conversion control”. MSP: a separate pair for the methylated and the "
     "unmethylated template, with CpG-containing primers (preferably in the last 3 nt of the 3′ "
     "end); the program looks for both pairs in the same place so that they cover the same "
     "CpGs, and measures discrimination as the stability of the 3′ end on both templates. "
     "MS-HRM: a BSP-like pair with a short amplicon; the program computes predicted melting "
     "curves for the methylated and the unmethylated product and their Tm difference. The "
     "CpG-island thresholds (window, G+C, observed/expected CpG) are a program setting, not a "
     "standard.",
     "[57] [58] [59] [60] [61]"),
    ("Detekcja produktu",
     "Product detection",
     "Wybrany sposób detekcji zmienia to, co program liczy. „SYBR / barwnik” — pełny zestaw "
     "kroków, z krzywą topnienia. „Sonda” — dodatkowo projektowana jest sonda hydrolizująca. "
     "„PCR klasyczny (żel)” — produkt rozdziela się na żelu, więc program NIE liczy krzywej "
     "topnienia, struktury amplikonu ani dostępności matrycy i nie projektuje sondy; amplikon "
     "może być dłuższy (do 3000 bp). „dPCR” — odczyt końcowy, więc bez krzywej topnienia, "
     "a amplikon ograniczony do 200 bp. Raport przebiegu wypisuje, który sposób detekcji "
     "obowiązywał, więc z zapisu widać, których kroków nie wykonano.",
     "The chosen detection changes what the program computes. “SYBR / dye” — the full set of "
     "steps, with a melt curve. “Probe” — a hydrolysis probe is designed as well. "
     "“Conventional PCR (gel)” — the product is resolved on a gel, so the program does NOT "
     "compute the melt curve, the amplicon structure or template accessibility, and designs no "
     "probe; the amplicon may be longer (up to 3000 bp). “dPCR” — an end-point reading, so no "
     "melt curve, and the amplicon is limited to 200 bp. The run report states which detection "
     "was in force, so the record shows which steps were not run.",
     "[5] [45]"),
    ("Cyfrowy PCR (dPCR)",
     "Digital PCR (dPCR)",
     "Przy detekcji „dPCR” program ogranicza amplikon do 200 bp i nie liczy krzywej topnienia "
     "(odczyt jest końcowy). Strona „dPCR” liczy stężenie z rozkładu Poissona: przy λ kopii na "
     "partycję udział partycji dodatnich wynosi p = 1 − e^(−λ), więc λ = −ln(1 − p), a stężenie "
     "to λ podzielone przez objętość partycji. Przedział ufności powstaje z przedziału Wilsona "
     "dla p przekształconego tym samym wzorem; niepewność oszacowania opisuje CV = √(e^λ − 1) / "
     "(λ√n), które jest najmniejsze przy λ ≈ 1,59 — dlatego program podpowiada rozcieńczenie "
     "trafiające w ten zakres. Zero partycji dodatnich daje tylko górną granicę, a wszystkie "
     "dodatnie oznaczają nasycenie. Program dobiera też enzym do trawienia DNA genomowego: "
     "pokazuje, które enzymy nie tną w amplikonie (REBASE przez Biopython) — trawienie "
     "rozdziela kopie leżące blisko siebie i zmniejsza lepkość próbki. Objętość partycji "
     "i liczbę partycji podaje użytkownik (z instrukcji aparatu). Raportowanie: dMIQE2020.",
     "With “dPCR” detection the program limits the amplicon to 200 bp and does not compute a "
     "melt curve (the reading is end-point). The “dPCR” page computes the concentration from "
     "Poisson statistics: at λ copies per partition the fraction of positive partitions is "
     "p = 1 − e^(−λ), so λ = −ln(1 − p) and the concentration is λ divided by the partition "
     "volume. The confidence interval comes from the Wilson interval for p transformed by the "
     "same formula; the uncertainty of the estimate is CV = √(e^λ − 1) / (λ√n), which is "
     "smallest at λ ≈ 1.59 — so the program suggests a dilution that lands in that range. Zero "
     "positive partitions gives only an upper bound, and all-positive means saturation. The "
     "program also helps choose an enzyme for digesting genomic DNA: it lists enzymes that do "
     "not cut inside the amplicon (REBASE via Biopython) — digestion separates copies lying "
     "close together and lowers the sample's viscosity. The partition volume and count are "
     "entered by the user (from the instrument's manual). Reporting: dMIQE2020.",
     "[62] [63] [64] [65]"),
    ("Zgodność starterów w projekcie",
     "Primer compatibility in the project",
     "Dla najlepszej pary każdego genu program liczy oddziaływania każdego startera (i sondy) "
     "ze starterami INNYCH genów w warunkach mastermiksu projektu: heterodimer i dimer "
     "zakotwiczony na końcu 3′ (taki, który polimeraza może wydłużyć). Progi jak w profilu. "
     "Ważne przy multipleksie — więcej par starterów to większe ryzyko dimerów i produktów "
     "niespecyficznych — i przy wspólnym mastermiksie na płytce. Wynik: macierz gen × gen "
     "i lista najsilniejszych oddziaływań w raporcie projektu. Multipleks SYBR: produkty "
     "rozróżnia tylko Tm topnienia, więc program porównuje przewidywane piki topnienia genów "
     "(zalecany odstęp ≥ 3 °C — ostrożniej niż < 2 °C mierzone przez Ririe i in., bo "
     "przewidywana Tm ma niepewność; to próg KOLOROWANIA wyniku, program nie odrzuca przez "
     "niego żadnej pary) i dobiera zestaw o największym odstępie bez dimerów między genami. "
     "Zestaw składa z par rekomendowanych, a dla genu, który takiej pary nie ma, bierze trzy "
     "pierwsze pary z rankingu — w raporcie widać, która para pochodzi skąd. Przy więcej niż "
     "8 genach dobór zestawu nie jest wykonywany (kombinacji byłoby za wiele); macierz "
     "zgodności powstaje nadal. Cq w multipleksie SYBR jest sumą "
     "produktów (wykrywanie, nie osobna kwantyfikacja), a barwnik może wiązać się "
     "preferencyjnie z jednym z produktów.",
     "For the best pair of each gene the program computes the interactions of every primer "
     "(and probe) with the primers of OTHER genes in the project master-mix conditions: "
     "heterodimer and 3′-anchored dimer (one the polymerase can extend). Thresholds as in the "
     "profile. Important for multiplexing — more primer pairs mean a higher risk of dimers and "
     "non-specific products — and for a shared master mix on a plate. Result: a gene × gene "
     "matrix and a list of the strongest interactions in the project report. SYBR multiplex: "
     "products are told apart only by melt Tm, so the program compares the genes' predicted "
     "melt peaks (a recommended gap of ≥ 3 °C — more cautious than the < 2 °C measured by Ririe "
     "et al., because the predicted Tm is uncertain; this is the threshold for COLOURING the "
     "result, the program rejects no pair because of it) and picks the set with the largest gap "
     "and no dimers between genes. The set is built from recommended pairs, and for a gene that "
     "has none it takes the first three pairs from the ranking — the report shows which pair "
     "came from where. With more than 8 genes the set is not assembled (too many combinations); "
     "the compatibility matrix is still computed. The Cq in a SYBR multiplex is the sum "
     "of the products (detection, not separate quantification), and the dye can bind "
     "preferentially to one of the products.",
     "[3] [4] [27] [45] [46]"),
    ("Analizator oligonukleotydów",
     "Oligonucleotide analyzer",
     "Osobna strona do sprawdzenia dowolnego startera lub sondy (8–60 nt) i ewentualnie drugiego "
     "oligo: Tm w warunkach reakcji i w warunkach domyślnych Primer3, GC, spinka, homodimer, "
     "dimer końca 3′, parowanie końców 3′, powtórzenia, heterodimer — z tymi samymi modelami, "
     "progami i regułami co przy projektowaniu, oraz strukturą dimerów (Primer3 ntthal).",
     "A separate page for checking any primer or probe (8–60 nt) and optionally a second oligo: "
     "Tm in reaction conditions and in Primer3 default conditions, GC, hairpin, homodimer, 3′-end "
     "dimer, 3′-end pairing, repeats, heterodimer — with the same models, thresholds and rules as "
     "in design, plus the dimer structure (Primer3 ntthal).",
     "[3] [4] [6]"),
    ("Gotowe pary z baz",
     "Ready-made pairs from databases",
     "Przy każdym genie raport podaje odnośniki do baz gotowych par: PrimerBank (człowiek i mysz, "
     "ok. 500 tys. starterów, część sprawdzona doświadczalnie) i qPrimerDB 2.0 (1172 organizmy, "
     "pary specyficzne dla genu wyznaczone obliczeniowo). Parę znalezioną w bazie można wpisać "
     "w polu „Geny” jako „GEN FORWARD REVERSE” — program oceni ją tak jak swoje pary.",
     "For each gene the report links to databases of ready-made pairs: PrimerBank (human and "
     "mouse, about 500 thousand primers, some validated experimentally) and qPrimerDB 2.0 (1172 "
     "organisms, gene-specific pairs determined computationally). A pair found in a database can "
     "be entered in the “Genes” field as “GENE FORWARD REVERSE” — the program evaluates it like "
     "its own pairs.",
     "[28] [29]"),
    ("Własne sekwencje (FASTA)",
     "Own sequences (FASTA)",
     "Dla organizmów bez genomu RefSeq, konstruktów, wirusów i bakterii program projektuje na "
     "sekwencjach podanych przez użytkownika (jeden rekord FASTA na wariant; gene= grupuje "
     "warianty). Granice egzonów zaznacza się znakiem „|” — wtedy działają obie strategie "
     "i ochrona przed gDNA jak dla RefSeq. Bez zaznaczonych egzonów para nie chroni przed gDNA; "
     "dla celów bez intronów (bakterie, wirusy RNA, konstrukty cDNA) można to zaznaczyć — "
     "rekomendacja nie wymaga wtedy złącza, ale DNaza i kontrola −RT są obowiązkowe. "
     "Specyficzność względem wariantów jest liczona na podanych sekwencjach, off-target — na "
     "bazie BLAST wybranego organizmu (gdy jest); SNP nie są sprawdzane.",
     "For organisms without a RefSeq genome, constructs, viruses and bacteria the program "
     "designs on sequences supplied by the user (one FASTA record per variant; gene= groups "
     "variants). Exon boundaries are marked with “|” — then both strategies and the gDNA "
     "protection work as for RefSeq. Without marked exons a pair does not protect against "
     "gDNA; for targets without introns (bacteria, RNA viruses, cDNA constructs) this can be "
     "flagged — recommendation then does not require a junction, but DNase and a −RT control "
     "are mandatory. Variant specificity is computed on the supplied sequences, off-target — on "
     "the BLAST database of the selected organism (when available); SNPs are not checked.",
     "[2] [3] [5]"),
    ("Cel DNA (region genomu)",
     "DNA target (genomic region)",
     "Dla ChIP-qPCR, promotorów i oznaczeń na DNA genomowym: region podany współrzędnymi "
     "(fragment wycinany z pobranego genomu, blastdbcmd) albo wklejona sekwencja DNA. Para "
     "w dowolnym miejscu regionu, z tą samą kontrolą struktur i krzywej topnienia. "
     "Specyficzność liczona na całym genomie tą samą regułą wiązania: produkt we własnym "
     "regionie jest oczekiwany, produkt w każdym innym miejscu wyklucza rekomendację. "
     "Kontrola transkryptów i ochrona przed gDNA nie dotyczą celu DNA; bez bazy genomu "
     "specyficzność nie jest sprawdzana.",
     "For ChIP-qPCR, promoters and assays on genomic DNA: a region given by coordinates "
     "(cut from the downloaded genome, blastdbcmd) or a pasted DNA sequence. The pair can be "
     "anywhere in the region, with the same structure and melt-curve checks. Specificity is "
     "computed on the whole genome with the same binding rule: a product in the own region is "
     "expected, a product anywhere else excludes recommendation. The transcript check and gDNA "
     "protection do not apply to a DNA target; without a genome database specificity is not "
     "checked.",
     "[2] [3] [15]"),
    ("Wersje danych i metryczka",
     "Data versions and data record",
     "Każda wersja danych (np. wydanie adnotacji RefSeq RS_2024_02 albo Ensembl 116) ma własny "
     "folder — nowe wydanie nie nadpisuje starego. Metryczka zapisuje źródło, wydanie, adresy, "
     "datę pobrania, sumy kontrolne SHA-256 plików i wersje narzędzi; projekt i raport podają "
     "użytą wersję danych i gotowe zdanie do metod publikacji (powtarzalność, zasady FAIR). "
     "To zapis do odtworzenia danych, nie kontrola pobrania — tę program robi osobno: gdy "
     "serwer publikuje `md5checksums.txt` (katalogi złożeń NCBI), pobrany plik jest sprawdzany "
     "i niezgodna suma przerywa pobieranie. Ensembl i skrótowy katalog „GRCh38_latest” takiego "
     "pliku nie mają, więc tam weryfikacji nie ma; porzucony fragment pobierania jest w obu "
     "przypadkach wyrzucany, a nie dopisywany.",
     "Each data version (e.g. RefSeq annotation release RS_2024_02 or Ensembl 116) has its own "
     "folder — a new release never overwrites an old one. The data record stores the source, "
     "release, URLs, download date, SHA-256 checksums of the files and tool versions; the project "
     "and report give the data version used and a ready sentence for the methods section "
     "(reproducibility, FAIR principles). That is a record for reproducing the data, not a "
     "check of the download — the program does that separately: where the server publishes "
     "`md5checksums.txt` (NCBI assembly directories) the downloaded file is verified and a "
     "mismatch stops the download. Ensembl and the “GRCh38_latest” shortcut directory have no "
     "such file, so there is no verification there; an abandoned download fragment is discarded "
     "rather than appended to in either case.",
     "[38] [39]"),
    ("Tabela MIQE",
     "MIQE table",
     "Dla najlepszej pary każdego genu program zapisuje tabelę informacji o teście wymaganych do "
     "publikacji: gen i Gene ID, akcesja, lokalizacja, długość i sekwencja amplikonu, sekwencje "
     "starterów i sondy, Tm, wyniki kontroli specyficzności i SNP (miqe_primers.xlsx / .tsv "
     "oraz sekcja w raporcie zbiorczym).",
     "For the best pair of each gene the program writes a table of the assay information "
     "required for publication: gene and Gene ID, accession, location, amplicon length and "
     "sequence, primer and probe sequences, Tm, specificity and SNP results (miqe_primers.xlsx / "
     ".tsv and a section in the summary report).",
     "[5]"),
    ("Geny referencyjne",
     "Reference genes",
     "Przycisk „Geny referencyjne…” podaje kandydatów z literatury dla organizmu (człowiek: "
     "panel 10 genów z pracy o geNorm; mysz i szczur: ortologi tego panelu; drożdże, "
     "rzodkiewnik, danio — geny z prac walidacyjnych dla tych gatunków) i dopisuje wybrane do "
     "listy genów. To kandydaci, nie gotowy wybór: MIQE wymaga co najmniej dwóch genów "
     "referencyjnych o stabilności sprawdzonej w próbkach doświadczenia (geNorm, NormFinder).",
     "The “Reference genes…” button lists literature candidates for the organism (human: the "
     "10-gene panel from the geNorm paper; mouse and rat: orthologs of that panel; yeast, "
     "Arabidopsis, zebrafish — genes from validation studies in those species) and adds the "
     "selected ones to the gene list. These are candidates, not a ready choice: MIQE requires at "
     "least two reference genes whose stability was checked in the experiment's samples "
     "(geNorm, NormFinder).",
     "[5] [40] [41] [42] [43] [44]"),
    ("Walidacja w laboratorium",
     "Laboratory validation",
     "Wynik in silico to propozycja. Wymagane doświadczalnie: krzywa standardowa (wydajność, "
     "liniowość), krzywa topnienia z jednym pikiem, NTC bez piku, kontrola −RT; optymalną "
     "temperaturę przyłączania ustala się gradientem. „Arkusz walidacji” (strona wyników) ma "
     "gotową krzywą standardową z formułami (nachylenie, wydajność E = 10^(−1/nachylenie) − 1, "
     "R²), kontrole NTC i −RT oraz przewidywaną Tm topnienia do porównania; progi akceptacji "
     "(domyślnie 90–110 %, R² ≥ 0,98) są edytowalne.",
     "An in-silico result is a proposal. Required experimentally: standard curve (efficiency, "
     "linearity), melt curve with a single peak, NTC without a peak, −RT control; the optimal "
     "annealing temperature is set with a gradient. The “Validation worksheet” (results page) "
     "has a ready standard curve with formulas (slope, efficiency E = 10^(−1/slope) − 1, R²), "
     "NTC and −RT controls and the predicted melt Tm for comparison; acceptance thresholds "
     "(default 90–110%, R² ≥ 0.98) are editable.",
     "[5] [16]"),
]

REFERENCES = [
    ("[1]", "Morales J. et al. A joint NCBI and EMBL-EBI transcript set for clinical genomics "
            "and research (MANE). Nature 2022;604:310–315."),
    ("[2]", "Ye J. et al. Primer-BLAST: a tool to design target-specific primers for polymerase "
            "chain reaction. BMC Bioinformatics 2012;13:134."),
    ("[2b]", "NCBI Insights, 24.04.2020: „New feature added to Primer-BLAST to better design "
             "primers for expression assays” — „Max 3′ match” (the provided setting is 8) for primers "
             "spanning an exon–exon junction. "
             "ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/"),
    ("[3]", "Untergasser A. et al. Primer3 — new capabilities and interfaces. Nucleic Acids Res "
            "2012;40:e115."),
    ("[4]", "SantaLucia J. A unified view of polymer, dumbbell, and oligonucleotide DNA "
            "nearest-neighbor thermodynamics. PNAS 1998;95:1460–1465."),
    ("[5]", "Bustin SA et al. The MIQE guidelines. Clin Chem 2009;55(4):611–622; Bustin SA, "
            "Ruijter JM, van den Hoff MJB et al. MIQE 2.0. Clin Chem 2025;71(6):634–651."),
    ("[6]", "Primer3 2.x (libprimer3) manual: default structure thresholds 47 °C, "
            "PRIMER_MAX_POLY_X, PRIMER_MIN_GC / PRIMER_MAX_GC (20 / 80 %), exon–exon junction "
            "parameters."),
    ("[7]", "von Ahsen N, Wittwer CT, Schütz E. Oligonucleotide melting temperatures under PCR "
            "conditions. Clin Chem 2001;47:1956–1961."),
    ("[8]", "Chou Q. et al. Prevention of pre-PCR mis-priming and primer dimerization improves "
            "low-copy-number amplifications. Nucleic Acids Res 1992;20:1717–1723."),
    ("[9]", "Dieffenbach CW, Lowe TM, Dveksler GS. General concepts for PCR primer design. "
            "PCR Methods Appl 1993;3:S30–S37."),
    ("[10]", "Lorenz R. et al. ViennaRNA Package 2.0. Algorithms Mol Biol 2011;6:26."),
    ("[11]", "von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction "
             "algorithms for Tm prediction — recommendations for Primer3. Brief Bioinform "
             "2011;12(5):514–517."),
    ("[12]", "O'Leary NA et al. Reference sequence (RefSeq) database at NCBI: current status, "
             "taxonomic expansion, and functional annotation. Nucleic Acids Res 2016;44(D1):D733–D745."),
    ("[13]", "Bustin SA, Huggett JF. qPCR primer design revisited. Biomol Detect Quantif "
             "2017;14:19–28."),
    ("[14]", "Lefever S. et al. Single-nucleotide polymorphisms and other mismatches reduce "
             "performance of quantitative PCR assays. Clin Chem 2013;59:1470–1480."),
    ("[15]", "Camacho C. et al. BLAST+: architecture and applications. BMC Bioinformatics "
             "2009;10:421."),
    ("[17]", "Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer design "
             "guidelines; Primer3 manual (internal oligo). Manufacturer material, not "
             "peer-reviewed; the link could not be confirmed (checked 2026-11-27). The rules taken "
             "from it are backed by peer-reviewed sources: [66, 67] (dual-labelled probe, probe "
             "Tm above the primers\u2019) and [68, 69] (no G at the 5\u2032 end)."),
    ("[18]", "Dwight Z, Palais R, Wittwer CT. uMELT: prediction of high-resolution melting curves "
             "and dynamic melting profiles of PCR products. Bioinformatics 2011;27:1019–1020."),
    ("[19]", "Marmur J, Doty P. Determination of the base composition of deoxyribonucleic acid "
             "from its thermal denaturation temperature. J Mol Biol 1962;5:109–118."),
    ("[20]", "Martin FJ et al. Ensembl 2023. Nucleic Acids Res 2023;51(D1):D933–D941."),
    ("[21]", "NCBI. RefSeq Select (human and mouse) — www.ncbi.nlm.nih.gov/refseq/refseq_select; "
             "NCBI Eukaryotic Genome Annotation Pipeline (annotated RefSeq genomes)."),
    ("[22]", "Ståhlberg A, Håkansson J, Xian X, Semb H, Kubista M. Properties of the reverse "
             "transcription reaction in mRNA quantification. Clin Chem 2004;50:509–515."),
    ("[23]", "Nolan T, Hands RE, Bustin SA. Quantification of mRNA using real-time RT-PCR. "
             "Nat Protoc 2006;1:1559–1582."),
    ("[24]", "Antonov J. et al. Reliable gene expression measurements from degraded RNA by "
             "quantitative real-time PCR depend on short amplicons and a proper normalization. "
             "Lab Invest 2005;85:1040–1050."),
    ("[25]", "Kutyavin IV et al. 3′-minor groove binder-DNA probes increase sequence specificity "
             "at PCR extension temperatures. Nucleic Acids Res 2000;28:655–661."),
    ("[26]", "Integrated DNA Technologies. Two quenchers are better than one \u2014 "
             "double-quenched probes decrease background fluorescence. IDT DECODED. "
             "Manufacturer material, not peer-reviewed; the link could not be confirmed "
             "(checked 2026-11-27). The mechanism is described in peer-reviewed work: quenching falls "
             "off with fluorophore\u2013quencher distance [70], so a second, internal quencher "
             "helps in longer probes."),
    ("[27]", "Elnifro EM, Ashshi AM, Cooper RJ, Klapper PE. Multiplex PCR: optimization and "
             "application in diagnostic virology. Clin Microbiol Rev 2000;13:559–570."),
    ("[28]", "Wang X, Spandidos A, Wang H, Seed B. PrimerBank: a PCR primer database for "
             "quantitative gene expression analysis, 2012 update. Nucleic Acids Res "
             "2012;40:D1144–D1149."),
    ("[29]", "Li X. et al. qPrimerDB 2.0: an updated comprehensive gene-specific qPCR primer "
             "database for 1172 organisms. Nucleic Acids Res 2025;53(D1):D205–D210."),
    ("[30]", "Blake RD et al. Statistical mechanical simulation of polymeric DNA melting with "
             "MELTSIM. Bioinformatics 1999;15:370–375."),
    ("[31]", "Blossey R, Carlon E. Reparametrizing loop entropy weights: Effect on DNA "
             "melting curves. Phys Rev E 2003;68:061911. doi:10.1103/PhysRevE.68.061911."),
    ("[32]", "Poland D. Recursion relation generation of probability profiles for "
             "specific-sequence macromolecules with long-range correlations. Biopolymers "
             "1974;13:1859–1871; Tøstesen E. et al. Speed-up of DNA melting algorithm with complete "
             "nearest neighbor properties. Biopolymers 2003;70:364–376."),
    ("[16]", "Taylor SC et al. The ultimate qPCR experiment: producing publication quality, "
             "reproducible data the first time. Trends Biotechnol 2019;37:761–774."),
]

# What the program does (not yet) check — honest information for the user.
#: One sentence about the state of the program — for the window, the
#: documentation and the README.
#: The user simply has to know that the program is being tested; the details
#: (no laboratory validation) belong where they belong: in the disclaimer.
STATUS = (
    "Program jest w fazie testów — zgłaszaj błędy i uwagi.",
    "The program is in testing — please report bugs and comments.",
)


LIMITS = [
    ("Sondy MGB nie są projektowane — ich Tm liczy tylko płatny program producenta, więc "
     "wyniku nie dałoby się sprawdzić bezpłatnie; do wyboru są sondy standardowa i podwójnie "
     "wygaszana, dla których program podaje pełną Tm [25, 26].",
     "MGB probes are not designed — only the manufacturer's paid software computes their Tm, "
     "so the result could not be checked free of charge; standard and double-quenched probes "
     "are available, for which the program gives the full Tm [25, 26]."),
    ("Zgodność starterów w projekcie dotyczy najlepszej pary każdego genu i oddziaływań "
     "termodynamicznych (dimerów); nie zastępuje sprawdzenia multipleksu w laboratorium "
     "(wydajność każdego testu osobno i razem) [27].",
     "Primer compatibility in the project covers the best pair of each gene and thermodynamic "
     "interactions (dimers); it does not replace testing the multiplex in the lab (efficiency of "
     "each assay alone and together) [27]."),
    ("Kontrola SNP wymaga internetu (Ensembl REST). Bez połączenia raport pokazuje „nie "
     "sprawdzono”, a rekomendacja nie uwzględnia SNP.",
     "The SNP check needs internet (Ensembl REST). Without a connection the report shows “not "
     "checked” and the recommendation does not take SNPs into account."),
    ("Krzywa topnienia to przewidywanie modelu (nie pomiar) i model NIE jest skalibrowany: "
     "program nie był porównany ani z pomiarem HRM, ani z uMELT, a testy automatyczne "
     "sprawdzają tylko własności jakościowe (GC↑ → Tm↑, sól↑ → Tm↑, dwie domeny → dwa piki). "
     "Bezwzględna Tm zależy też od buforu i barwnika (różnice rzędu 2–3 °C), a kształt pików "
     "od parametrów pętli, które nie są znane dokładnie. Dlatego z krzywej korzystaj dla "
     "liczby i rozstawu pików, nie dla bezwzględnej Tm. Dotyczy to także trzech rzeczy, które "
     "na tej Tm się opierają: progu odstępu ≥ 3 °C w multipleksie SYBR, klas SNP i ΔTm "
     "homozygot w HRM oraz ΔTm produktów w MS-HRM. Ostrzeżenie o dwóch pikach nie wyklucza "
     "rekomendacji [18, 30, 31].",
     "The melt curve is a model prediction (not a measurement) and the model is NOT calibrated: "
     "it has not been compared with an HRM measurement or with uMELT, and the automatic tests "
     "check only qualitative properties (GC↑ → Tm↑, salt↑ → Tm↑, two domains → two peaks). The "
     "absolute Tm also depends on the buffer and dye (differences of about 2–3 °C), and the "
     "peak shape on loop parameters that are not precisely known. So use the curve for the "
     "number and spacing of peaks, not for absolute Tm. The same applies to the three things "
     "built on that Tm: the ≥ 3 °C spacing threshold in a SYBR multiplex, SNP classes and "
     "homozygote ΔTm in HRM, and product ΔTm in MS-HRM. A two-peak warning does not exclude "
     "recommendation [18, 30, 31]."),
    ("Organizm dodany z samego transkryptomu nie ma granic egzonów — pary nie mają ochrony "
     "przed gDNA (DNaza i kontrola −RT obowiązkowo). SNP są sprawdzane tylko dla gatunków, które "
     "mają bazę wariantów w Ensembl. Bez MANE Select / RefSeq Select / Ensembl canonical "
     "wariant główny wybiera heurystyka — warto go sprawdzić lub wskazać ręcznie [1, 21, 37].",
     "An organism added from a transcriptome only has no exon boundaries — pairs have no gDNA "
     "protection (DNase and a −RT control are mandatory). SNPs are checked only for species with "
     "a variant database in Ensembl. Without MANE Select / RefSeq Select / Ensembl canonical the "
     "main variant is chosen heuristically — check it or set it manually [1, 21, 37]."),
    ("Dane pobrane przed wersją 1.26.0 nie mają znanego wydania adnotacji — metryczka podaje "
     "datę pobrania i sumy SHA-256; do publikacji najlepiej pobrać konkretne wydanie [38].",
     "Data downloaded before version 1.26.0 has no known annotation release — the data record "
     "gives the download date and SHA-256 checksums; for publication download a specific "
     "release [38]."),
    ("ViennaRNA jest opcjonalna. Bez niej dwa opisane kroki po prostu nie są wykonywane: "
     "dostępność matrycy i struktura amplikonu — raport pisze wtedy „nie liczono (brak "
     "ViennaRNA)”, a rekomendacja tych kroków nie uwzględnia [10, 13].",
     "ViennaRNA is optional. Without it two described steps are simply not run: template "
     "accessibility and amplicon structure — the report then says “not computed (no "
     "ViennaRNA)”, and the recommendation does not take those steps into account [10, 13]."),
    ("Bez lokalnej bazy BLAST RNA kontrola off-target ma status „nie sprawdzono”, a ponieważ "
     "rekomendacja wymaga statusu „ok”, ŻADNA para nie dostanie wtedy rekomendacji. Odwrotnie "
     "z genomem: bez bazy genomowej test gDNA jest niewykonany i rekomendacji NIE blokuje — "
     "kontrola −RT jest wtedy tym ważniejsza [2, 15].",
     "Without a local BLAST RNA database the off-target check is “not checked”, and because the "
     "recommendation requires status “ok”, NO pair will then get a recommendation. The opposite "
     "holds for the genome: without a genomic database the gDNA test is not run and does NOT "
     "block the recommendation — the −RT control then matters all the more [2, 15]."),
    ("Kontrola off-target obejmuje tylko pary trafiające do raportu (domyślnie 15 najlepszych "
     "na gen), nie wszystkich kandydatów [2].",
     "The off-target check covers only the pairs that reach the report (by default the best 15 "
     "per gene), not all candidates [2]."),
    ("Czego program nie sprawdza w ogóle: struktury PEŁNEJ matrycy (liczy tylko odcinek "
     "amplikonu); wariantów i SNP WEWNĄTRZ amplikonu (sprawdzane są tylko miejsca wiązania "
     "starterów) — a to wpływa na przewidywaną Tm, HRM i MS-HRM; paralogów i rodzin "
     "powtarzalnych poza tym, co złapie reguła wiązania na bazie RNA; wydajności i liniowości "
     "testu (to zostaje do walidacji w laboratorium) [5, 14].",
     "What the program does not check at all: the structure of the FULL template (it folds only "
     "the amplicon segment); variants and SNPs INSIDE the amplicon (only the primer binding "
     "sites are checked) — which affects the predicted Tm, HRM and MS-HRM; paralogues and "
     "repeat families beyond what the binding rule on the RNA database catches; assay efficiency "
     "and linearity (left to laboratory validation) [5, 14]."),
    ("Model topnienia liczy na siatce 60–100 °C. Amplikon o Tm poza tym zakresem dostaje Tm "
     "z krańca siatki, a w mapie topnienia mogą być pozycje bez wartości [30, 31].",
     "The melting model works on a 60–100 °C grid. An amplicon with Tm outside that range gets "
     "the Tm of the grid edge, and the melting map may have positions without a value "
     "[30, 31]."),
    ("dPCR: podany CV wynika z samej statystyki Poissona i nie obejmuje niepewności objętości "
     "partycji ani rozrzutu objętości między partycjami — a dMIQE2020 wymaga podania obu. "
     "Domyślna objętość partycji 0,85 nL jest podpowiedzią, nie wartością Twojego aparatu "
     "[63, 64].",
     "dPCR: the CV shown follows from Poisson statistics alone and does not include the "
     "uncertainty of the partition volume or the spread of volumes between partitions — dMIQE2020 "
     "requires both. The default partition volume of 0.85 nL is a hint, not your instrument's "
     "value [63, 64]."),
    ("Panel genów referencyjnych dla myszy i szczura to ORTOLOGI panelu badanego u człowieka — "
     "źródło nie potwierdza ich stabilności u tych gatunków. Każdy panel i tak wymaga "
     "sprawdzenia w Twoim modelu (MIQE) [5, 40–44].",
     "The reference-gene panel for mouse and rat consists of ORTHOLOGUES of a panel studied in "
     "human — the source does not confirm their stability in those species. Every panel needs "
     "checking in your own model anyway (MIQE) [5, 40–44]."),
    ("Benchmark na parach PrimerBank został wykonany na wersjach 1.37.0 i 2.8.0, a program ma "
     "dziś wersję wyższą. Reguły projektowania od 2.0.0 się nie zmieniły (3.0.0 to zmiana nazwy "
     "pakietu, 4.0.0 — usunięcie trybu online), więc wnioski benchmarku nadal dotyczą tych "
     "samych reguł; nie został jednak powtórzony.",
     "The PrimerBank benchmark was run on versions 1.37.0 and 2.8.0, while the program is now "
     "at a higher version. The design rules have not changed since 2.0.0 (3.0.0 renamed the "
     "package, 4.0.0 removed the online mode), so the benchmark's conclusions still concern the "
     "same rules; it has not, however, been repeated."),
    ("Bakterie z Ensembl Bacteria nie są obsługiwane (tysiące szczepów w kolekcjach) — bakterie "
     "pochodzą z NCBI RefSeq (szczep referencyjny albo wskazany taxid). Kontrola gospodarza "
     "wymaga pobranych danych gospodarza (co najmniej baza BLAST RNA) [35].",
     "Bacteria from Ensembl Bacteria are not supported (thousands of strains in collections) — "
     "bacteria come from NCBI RefSeq (the reference strain or a given taxid). The host check "
     "requires the host's downloaded data (at least the RNA BLAST database) [35]."),
]


REFERENCES += [
    ("[33]", "Dyer SC et al. Ensembl 2025. Nucleic Acids Res 2025;53(D1):D948–D957."),
    ("[34]", "Yates AD et al. Ensembl Genomes 2022: an expanding genome resource for "
             "non-vertebrates. Nucleic Acids Res 2022;50(D1):D996–D1003."),
    ("[35]", "Tatusova T et al. NCBI prokaryotic genome annotation pipeline. Nucleic Acids Res "
             "2016;44(14):6614–6624."),
    ("[36]", "The Sequence Ontology Project. Generic Feature Format Version 3 (GFF3) "
             "specification — github.com/The-Sequence-Ontology/Specifications/blob/master/gff3.md."),
    ("[37]", "Ensembl. Ensembl Canonical transcript — "
             "www.ensembl.org/info/genome/genebuild/canonical.html."),
    ("[38]", "NIST. Secure Hash Standard (SHS), FIPS PUB 180-4. Gaithersburg (MD): National "
             "Institute of Standards and Technology; 2015. doi:10.6028/NIST.FIPS.180-4."),
    ("[39]", "Wilkinson MD et al. The FAIR Guiding Principles for scientific data management "
             "and stewardship. Sci Data 2016;3:160018."),
]
REFERENCES += [
    ("[45]", "Ririe KM, Rasmussen RP, Wittwer CT. Product differentiation by analysis of DNA "
             "melting curves during the polymerase chain reaction. Anal Biochem "
             "1997;245(2):154–160."),
    ("[46]", "Giglio S, Monis PT, Saint CP. Demonstration of preferential binding of SYBR Green I "
             "to specific DNA fragments in real-time multiplex PCR. Nucleic Acids Res "
             "2003;31(22):e136."),
]
REFERENCES += [
    ("[66]", "Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with "
             "fluorescent dyes at opposite ends provide a quenched probe system useful for "
             "detecting PCR product and nucleic acid hybridization. PCR Methods Appl "
             "1995;4(6):357–362 (dual-labelled probe — the original hydrolysis probe)."),
    ("[67]", "Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res "
             "1996;6(10):986–994 (the hydrolysis-probe method: the probe must bind the template "
             "before the polymerase reaches it — hence a probe Tm above the primers')."),
    ("[68]", "Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: "
             "using the inherent quenching of deoxyguanosine nucleotides. Anal Biochem "
             "2001;290(1):89–97 (deoxyguanosine quenches fluorescein — hence no G at the probe's "
             "5′ end)."),
    ("[69]", "Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of "
             "primary and secondary structure of oligodeoxyribonucleotides on the fluorescent "
             "properties of conjugated dyes. Nucleic Acids Res 2002;30(9):2089. "
             "doi:10.1093/nar/30.9.2089 (how "
             "neighbouring G and oligonucleotide structure affect the dye signal)."),
    ("[70]", "Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy "
             "transfer and contact-mediated quenching in oligonucleotide probes. Nucleic Acids "
             "Res 2002;30(21):e122 (quenching falls off with fluorophore–quencher distance; "
             "hence an internal quencher makes sense in longer probes)."),
]

try:
    from gyracore_primer.assays.dpcr import REFERENCES as _DP_REFS
except ImportError:                                   # pragma: no cover
    _DP_REFS = []
REFERENCES += _DP_REFS
try:
    from gyracore_primer.assays.methyl import REFERENCES as _ME_REFS
except ImportError:                                   # pragma: no cover
    _ME_REFS = []
REFERENCES += _ME_REFS
try:
    from gyracore_primer.assays.snp import REFERENCES as _SNP_REFS
except ImportError:                                   # pragma: no cover
    _SNP_REFS = []
REFERENCES += _SNP_REFS
try:
    from gyracore_primer.assays.sanger import REFERENCES as _SG_REFS
except ImportError:                                   # pragma: no cover
    _SG_REFS = []
REFERENCES += _SG_REFS
try:
    from gyracore_primer.assays.cloning import REFERENCES as _CL_REFS
except ImportError:                                   # pragma: no cover
    _CL_REFS = []
REFERENCES += _CL_REFS
try:
    from gyracore_primer.assays.refgenes import REFERENCES as _RG_REFS
except ImportError:                                   # pragma: no cover
    _RG_REFS = []
REFERENCES += _RG_REFS
REFERENCES.sort(key=lambda r: (int("".join(c for c in r[0] if c.isdigit()) or 0), r[0]))


# ── the source numbers in the text (clickable in "About" and in the reports) ──
def ref_tags(text: str):
    """The source numbers in a text: "[3] [7]", "[17, 25]", "[30–32]" ->
    ["[3]", "[7]", ...]."""
    import re
    out = []
    for grp in re.findall(r"\[([0-9b,\s–\-]+)\]", text or ""):
        for part in grp.split(","):
            part = part.strip()
            m = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", part)
            if m:
                out += [f"[{i}]" for i in range(int(m.group(1)), int(m.group(2)) + 1)]
            elif part:
                out.append(f"[{part}]")
    return [t for i, t in enumerate(out) if t not in out[:i]]
