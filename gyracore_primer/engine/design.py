#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
================================================================================
 gyracore_primer/engine/design.py — the RT-qPCR primer design engine (batch mode)
================================================================================
Two strategies (chosen at startup: --mode, or in the program window):

  --mode pan   (VERSION 1, revised) — PAN-ISOFORM primers: they measure the
               TOTAL expression of the gene. A product must appear (of the same
               length) on EVERY coding target variant. gDNA protection: a primer
               on a SHARED exon-exon junction (preferred) and, when that is
               impossible, primers in different exons (the amplicon spans an
               intron) [2, 5]; as a last resort a pair without a junction, with
               a warning (a -RT / DNase control is then mandatory).
  --mode main  (FINAL VERSION) — primers for the MAIN VARIANT ONLY (MANE
               Select) with a MANDATORY primer on an exon-exon junction.

SHARED METHODOLOGY — every rule has a source; heuristics are named as such
--------------------------------------------------------------------------------
 1. Main variant / reference = MANE Select [1] -> RefSeq Select ->
    "transcript variant 1" -> the longest coding NM_ (or one chosen by hand).
 2. Design: Primer3 [3], SantaLucia 1998 thermodynamics [4] with the SantaLucia
    salt correction (PRIMER_SALT_CORRECTIONS=1), recommended for Mg2+ in the
    range typical of PCR [11]; design conditions = the Primer3 2.x defaults
    (50 mM K+, 1.5 mM Mg2+, 0.6 mM dNTP, 50 nM primer).
 3. Exon-exon junction [2, 2b, 3]: 4-8 nt on the 3' side of the junction
    ("Max 3' match" = 8 nt, NCBI [2b]) and >= 12 nt on the 5' side.
    Primer3/Primer-BLAST ask for only >= 7 nt there; the program requires 20 nt
    (a typical primer length) minus the maximum on the 3' side, so that the 3'
    side fits within "Max 3' match". This is stricter than the default and is
    sometimes why no candidate is found (docs/BENCHMARK.md). The number comes
    from eej_min_5p_eff().
 4. Specificity — the Primer-BLAST rule [2]: a primer does NOT bind a target
    when it has >= 2 mismatches, including >= 2 in the last 5 nt of the 3' end;
    targets with >= 6 mismatches are ignored; products up to 4000 bp; all primer
    combinations (F/R, F/F, R/R), both strands.
      a) variants of the same gene — the full RefSeq sequences (exactly),
      b) other genes — a local blastn (blastn-short, word 7, E 30000; with no
         low-complexity masking, so that binding sites are not hidden)
         + full mismatch counting along the primer,
      c) optionally the genome — gDNA, processed pseudogenes included.
 5. Secondary structures in REACTION CONDITIONS (Mg2+, dNTP, primer from the
    master-mix card; the Mg2+/dNTP correction [7, 11]). The thresholds of the
    strict profile (40/40/30 °C) are deliberately stricter than the Primer3
    defaults (47 °C [6]). Laboratory heuristics (not a standard): <= 3
    contiguous Watson-Crick pairs at the 3' end, the accessibility of the
    binding site in the template structure (ViennaRNA [10]). Repeats: poly-X
    <= 4, dinucleotide <= 3x (stricter than Primer3 [6, 9]).
 6. Reporting after MIQE / MIQE 2.0 [5]; laboratory validation is REQUIRED.

 SOURCES
  [1]  Morales J. et al. Nature 2022;604:310-315 (MANE).
  [2]  Ye J. et al. Primer-BLAST. BMC Bioinformatics 2012;13:134.
  [2b] NCBI Insights (2020-04-24): "Max 3' match" in Primer-BLAST (8 nt).
  [3]  Untergasser A. et al. Primer3 — new capabilities and interfaces.
       Nucleic Acids Res 2012;40:e115.
  [4]  SantaLucia J. PNAS 1998;95:1460-1465.
  [5]  Bustin SA et al. MIQE. Clin Chem 2009;55:611-622; MIQE 2.0.
       Clin Chem 2025;71(6):634-651.
  [6]  Primer3 2.x — the default values (libprimer3): *_TH = 47 °C,
       PRIMER_MAX_POLY_X = 5, PRIMER_MIN_TM = 57 °C.
  [7]  von Ahsen N, Wittwer CT, Schutz E. Clin Chem 2001;47:1956-1961.
  [8]  Chou Q. et al. Nucleic Acids Res 1992;20:1717-1723 (hot-start).
  [9]  Dieffenbach CW, Lowe TM, Dveksler GS. PCR Methods Appl 1993;3:S30-S37.
  [10] Lorenz R. et al. ViennaRNA Package 2.0. Algorithms Mol Biol 2011;6:26.
  [11] von Ahsen N, Wittwer CT, Schutz E. Primer3 salt corrections.
       Brief Bioinform 2011;12(5):514-517.

USAGE:
  python3 -m gyracore_primer.engine.design genes.txt --mode main --blast-db GRCh38_latest_rna
  python3 -m gyracore_primer.engine.design genes.txt --mode pan  --blast-db GRCh38_latest_rna
  The program window: python3 main.py (GyraCore Primer Design)

INPUT (genes.txt), one gene per line:
  259266                 <- an NCBI Gene ID
  BIRC5                  <- a gene symbol (an exact match only)
  BRCA1   NM_007294      <- a symbol + a main variant/reference chosen by hand

REQUIREMENTS:
  pip install primer3-py biopython numpy openpyxl ViennaRNA
  BLAST+ (sudo apt install ncbi-blast+) + a local RefSeq RNA database (recommended)
================================================================================
"""

import argparse
import copy
import datetime

import json
import os
import re
import sys
import time
import textwrap
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

# ──────────────────────────────────────────────────────────────────────────────
#  STARTUP PARAMETERS (organism — human by default; changed ONLY at startup)
# ──────────────────────────────────────────────────────────────────────────────
DEFAULT_ORGANISM = "Homo sapiens"
DEFAULT_TAXID = 9606

# Sequences come only from files on disk: the organism's downloaded data
# (--local-db), your own FASTA sequences or a GenBank file (--gb). The program
# does not compute from sequences fetched during design — a result has to be
# reproducible on the same data release, and the specificity check (BLAST)
# works on the local database only.


REFERENCES = [
    ("[1]", "Morales J. et al. A joint NCBI and EMBL-EBI transcript set for clinical "
            "genomics and research (MANE). Nature 2022;604:310-315."),
    ("[2]", "Ye J. et al. Primer-BLAST: a tool to design target-specific primers for "
            "polymerase chain reaction. BMC Bioinformatics 2012;13:134."),
    ("[2b]", "NCBI Insights, 24.04.2020: „New feature added to Primer-BLAST to better "
             "design primers for expression assays” — opcja 'Max 3′ match' (podana "
             "wartość 8) dla starterów na złączu ekson–ekson. "
             "ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/"),
    ("[3]", "Untergasser A. et al. Primer3 — new capabilities and interfaces. "
            "Nucleic Acids Res 2012;40:e115."),
    ("[4]", "SantaLucia J. A unified view of polymer, dumbbell, and oligonucleotide "
            "DNA nearest-neighbor thermodynamics. PNAS 1998;95:1460-1465."),
    ("[5]", "Bustin SA et al. The MIQE guidelines. Clin Chem 2009;55:611-622; "
            "Bustin SA et al. MIQE 2.0. Clin Chem 2025;71(6):634-651."),
    ("[6]", "Primer3 2.x, wartości domyślne (libprimer3): PRIMER_MAX_SELF_ANY_TH / "
            "_SELF_END_TH / _HAIRPIN_TH / PRIMER_PAIR_MAX_COMPL_*_TH = 47 °C "
            "(10 °C poniżej domyślnej PRIMER_MIN_TM = 57 °C); PRIMER_MAX_POLY_X = 5; "
            "złącze: 5′ ≥ 7 nt, 3′ ≥ 4 nt."),
    ("[7]", "von Ahsen N, Wittwer CT, Schütz E. Oligonucleotide melting temperatures "
            "under PCR conditions. Clin Chem 2001;47:1956-1961."),
    ("[8]", "Chou Q. et al. Prevention of pre-PCR mis-priming and primer dimerization "
            "improves low-copy-number amplifications. Nucleic Acids Res 1992;20:1717-1723."),
    ("[9]", "Dieffenbach CW, Lowe TM, Dveksler GS. General concepts for PCR primer "
            "design. PCR Methods Appl 1993;3:S30-S37."),
    ("[10]", "Lorenz R. et al. ViennaRNA Package 2.0. Algorithms Mol Biol 2011;6:26 "
             "(parametry DNA: dna_mathews2004)."),
    ("[13]", "Bustin SA, Huggett JF. qPCR primer design revisited. Biomol Detect Quantif "
             "2017;14:19-28."),
    ("[14]", "Lefever S. et al. Single-nucleotide polymorphisms and other mismatches reduce "
             "performance of quantitative PCR assays. Clin Chem 2013;59:1470-1480."),
    ("[17]", "Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer "
             "design guidelines; Primer3 manual (internal oligo). Materiał producenta, nierecenzowany; linku nie udało się potwierdzić (sprawdzane 2026-11-27). Reguły, które z tej pozycji wynikają, są podparte pracami recenzowanymi: [66, 67] (sonda podwójnie znakowana, Tm wyższa niż starterów) i [68, 69] (zakaz G na końcu 5′)."),
    ("[18]", "Dwight Z, Palais R, Wittwer CT. uMELT: prediction of high-resolution melting "
             "curves and dynamic melting profiles of PCR products. Bioinformatics "
             "2011;27:1019-1020."),
    ("[20]", "Martin FJ et al. Ensembl 2023. Nucleic Acids Res 2023;51:D933-D941 "
             "(Ensembl REST: transkrypty, warianty dbSNP)."),
    ("[19]", "Marmur J, Doty P. Determination of the base composition of deoxyribonucleic "
             "acid from its thermal denaturation temperature. J Mol Biol 1962;5:109-118."),
    ("[22]", "Ståhlberg A, Håkansson J, Xian X, Semb H, Kubista M. Properties of the reverse "
             "transcription reaction in mRNA quantification. Clin Chem 2004;50:509-515."),
    ("[23]", "Nolan T, Hands RE, Bustin SA. Quantification of mRNA using real-time RT-PCR. "
             "Nat Protoc 2006;1:1559-1582."),
    ("[24]", "Antonov J. et al. Reliable gene expression measurements from degraded RNA by "
             "quantitative real-time PCR depend on short amplicons and a proper normalization. "
             "Lab Invest 2005;85:1040-1050."),
    ("[25]", "Kutyavin IV et al. 3′-minor groove binder-DNA probes increase sequence "
             "specificity at PCR extension temperatures. Nucleic Acids Res 2000;28:655-661."),
    ("[26]", "Integrated DNA Technologies. Two quenchers are better than one — sondy "
             "podwójnie wygaszane dają niższe tło. IDT DECODED. Materiał producenta, "
             "nierecenzowany; linku nie udało się potwierdzić (sprawdzane 2026-11-27). Mechanizm "
             "opisują prace recenzowane: wygaszanie słabnie z odległością fluorofor–wygaszacz "
             "[70], więc drugi, wewnętrzny wygaszacz pomaga w dłuższych sondach."),
    ("[27]", "Elnifro EM, Ashshi AM, Cooper RJ, Klapper PE. Multiplex PCR: optimization and "
             "application in diagnostic virology. Clin Microbiol Rev 2000;13:559-570."),
    ("[28]", "Wang X, Spandidos A, Wang H, Seed B. PrimerBank: a PCR primer database for "
             "quantitative gene expression analysis, 2012 update. Nucleic Acids Res "
             "2012;40:D1144-D1149."),
    ("[29]", "Li X. et al. qPrimerDB 2.0: an updated comprehensive gene-specific qPCR primer "
             "database for 1172 organisms. Nucleic Acids Res 2025;53(D1):D205."),
    ("[30]", "Blake RD et al. Statistical mechanical simulation of polymeric DNA melting with "
             "MELTSIM. Bioinformatics 1999;15:370-375."),
    ("[31]", "Blossey R, Carlon E. Reparametrizing loop entropy weights: Effect on DNA "
             "melting curves. Phys Rev E 2003;68:061911. doi:10.1103/PhysRevE.68.061911."),
    ("[32]", "Poland D. Recursion relation generation of probability profiles for specific-"
             "sequence macromolecules with long-range correlations. Biopolymers 1974;13:1859-"
             "1871; Tøstesen E. et al. Speed-up of DNA melting algorithm with complete nearest "
             "neighbor properties. Biopolymers 2003;70:364-376."),
    ("[11]", "von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction "
             "algorithms for Tm prediction — recommendations for Primer3. "
             "Brief Bioinform 2011;12(5):514-517 (poprawka SantaLucia z przeliczeniem "
             "dwuwartościowych na jednowartościowe jest najlepsza w typowym zakresie PCR)."),
]

REFERENCES += [
    ("[66]", "Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with "
             "fluorescent dyes at opposite ends provide a quenched probe system useful for "
             "detecting PCR product and nucleic acid hybridization. PCR Methods Appl "
             "1995;4(6):357–362 (sonda podwójnie znakowana — pierwowzór sondy hydrolizującej)."),
    ("[67]", "Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res "
             "1996;6(10):986–994 (metoda z sondą hydrolizującą: sonda musi związać matrycę, "
             "zanim dojdzie do niej polimeraza — stąd Tm sondy wyższa niż starterów)."),
    ("[68]", "Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: "
             "using the inherent quenching of deoxyguanosine nucleotides. Anal Biochem "
             "2001;290(1):89–97 (deoksyguanozyna wygasza fluoresceinę — stąd zakaz G na końcu "
             "5′ sondy)."),
    ("[69]", "Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of "
             "primary and secondary structure of oligodeoxyribonucleotides on the fluorescent "
             "properties of conjugated dyes. Nucleic Acids Res 2002;30(9):2089. "
             "doi:10.1093/nar/30.9.2089 (wpływ "
             "sąsiedztwa G i struktury oligonukleotydu na sygnał barwnika)."),
    ("[70]", "Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy "
             "transfer and contact-mediated quenching in oligonucleotide probes. Nucleic Acids "
             "Res 2002;30(21):e122 (wygaszanie słabnie z odległością fluorofor–wygaszacz; stąd "
             "sens wygaszacza wewnętrznego w dłuższych sondach)."),
]

REFERENCES.sort(key=lambda r: (int(re.sub(r"\D", "", r[0]) or 0), r[0]))

MODE_LABELS = {
    "pan": "Pan-izoformowa — łączna ekspresja genu",
    "main": "Wariant główny — MANE Select, starter na złączu E-E",
}
MODE_LABELS_EN = {
    "pan": "Pan-isoform — total gene expression",
    "main": "Main variant — MANE Select, primer on the E-E junction",
}

# ── Log redirection and cancelling (used by the program window) ─────────────
_LOG_CALLBACK = None


def set_log_callback(cb) -> None:
    """cb(str) receives every log line (e.g. for the program window). None = stdout."""
    global _LOG_CALLBACK
    _LOG_CALLBACK = cb


class Cancelled(Exception):
    """The run was cancelled by the user."""

# ── Dependencies ───────────────────────────────────────────────────────────
try:
    import numpy as np
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False

try:
    import primer3
    HAVE_PRIMER3 = True
except ImportError:
    HAVE_PRIMER3 = False

try:
    from Bio import SeqIO
    from Bio.SeqRecord import SeqRecord
    HAVE_BIOPYTHON = True
except ImportError:
    HAVE_BIOPYTHON = False

try:
    import RNA  # ViennaRNA (optional): amplicon structure / site accessibility
    HAVE_VIENNA = True
except ImportError:
    HAVE_VIENNA = False

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    HAVE_OPENPYXL = True
except ImportError:
    HAVE_OPENPYXL = False


# ══════════════════════════════════════════════════════════════════════════════
#  STRUKTURY DANYCH
# ══════════════════════════════════════════════════════════════════════════════
@dataclass
class Transcript:
    accession: str
    sequence: str
    description: str = ""
    is_coding: bool = True
    is_nmd: bool = False
    exon_junctions: List[int] = field(default_factory=list)  # 0-based: the 1st base of the next exon
    exon_count: int = 0
    is_mane: bool = False
    is_refseq_select: bool = False
    is_canonical: bool = False          # Ensembl canonical (adnotacje Ensembl / GENCODE)
    # the ORF from the annotation (0-based, half-open) — for cloning; cds_partial:
    # an incomplete CDS
    cds_start: int = -1
    cds_end: int = -1
    cds_partial: bool = False

    @property
    def length(self) -> int:
        return len(self.sequence)

    @property
    def is_predicted(self) -> bool:
        return self.accession.startswith(("XM_", "XR_"))


@dataclass
class PrimerPair:
    rank: int
    left_seq: str
    right_seq: str
    left_start: int
    left_len: int
    right_start: int
    right_len: int
    left_tm: float
    right_tm: float
    left_gc: float
    right_gc: float
    product_size: int
    penalty: float
    design_step: str = ""
    mode: str = "main"                    # "main" lub "pan"
    # ── gDNA protection: "EEJ" (a primer on the junction), "intron" (primers
    #    in different exons), "brak" (both primers in one exon) ──
    junction_kind: str = "EEJ"
    # ── exon-exon junction (Primer-BLAST: >=7 nt 5', 4..8 nt 3') ──
    eej_primer: str = ""                  # "F", "R" lub "F+R"
    junction_pos: Optional[int] = None    # 0-based, the 1st base of the exon after the junction
    junction_5p_nt: int = 0
    junction_3p_nt: int = 0
    junction_unique: bool = False         # a junction absent from the other variants
    # ── secondary structures ──
    left_hairpin_tm: float = 0.0
    right_hairpin_tm: float = 0.0
    left_homodimer_tm: float = 0.0
    right_homodimer_tm: float = 0.0
    heterodimer_tm: float = 0.0
    homodimer3_left: int = 0
    homodimer3_right: int = 0
    heterodimer3: int = 0
    structure_note: str = ""
    end_dimer_tm: float = 0.0             # max Tm dimeru zakotwiczonego na 3' (F/F,R/R,F/R,R/F)
    end_dimer_detail: str = ""
    left_tm_lab: float = 0.0              # Tm w warunkach reakcji (Mg2+, starter nM)
    right_tm_lab: float = 0.0
    product_tm: float = 0.0               # Tm amplikonu (Primer3, orientacyjnie)
    left_exons: str = ""                  # the location by exons (MIQE)
    right_exons: str = ""
    site_pair_prob_f: Optional[float] = None   # P(sparowania) miejsca 3' startera F w matrycy
    site_pair_prob_r: Optional[float] = None
    # ── specificity across the gene's variants (the Primer-BLAST rule) ──
    variant_products: Dict[str, List[str]] = field(default_factory=dict)
    main_specific: bool = False
    # ── pan mode: a product of the same length on EVERY target variant ──
    pan_isoform: bool = False
    covered_variants: List[str] = field(default_factory=list)
    missed_variants: List[str] = field(default_factory=list)
    # ── off-target: inne geny (transkryptom) i gDNA (genom) ──
    offtarget_status: str = "not_run"
    offtargets: List[str] = field(default_factory=list)
    gdna_status: str = "not_run"
    gdna_hits: List[str] = field(default_factory=list)
    # ── host (e.g. a bacterium / virus in human tissue): a product on its RNA / genome ──
    host_status: str = "not_run"
    host_hits: List[str] = field(default_factory=list)
    # ── SNPs in the binding sites (Ensembl / dbSNP) [14] ──
    snp_status: str = "not_run"
    snps: List[str] = field(default_factory=list)
    # ── the amplicon: sequence, structure at Ta [13], approximate melting profile [18] ──
    amplicon_seq: str = ""
    amp_dg: Optional[float] = None
    amp_site_f: Optional[float] = None
    amp_site_r: Optional[float] = None
    melt_gc_a: Optional[int] = None        # GC % of the 5' / 3' stretch (the domain split)
    melt_gc_b: Optional[int] = None
    melt_delta: Optional[float] = None
    # ── the full melt curve (a Poland-Scheraga model, engine/melt.py) [18, 30-32] ──
    melt_tm: Optional[float] = None       # the main peak of -dθ/dT [°C]
    melt_peaks: List[dict] = field(default_factory=list)   # [{"t", "h"}], h wzgl. max
    melt_curve: List[list] = field(default_factory=list)   # [[T, -dθ/dT znorm.]]
    melt_map: List[Optional[float]] = field(default_factory=list)  # the T50 of every position
    # ── hydrolysis probe (TaqMan), optional [17] ──
    probe_seq: str = ""
    probe_start: int = -1
    probe_len: int = 0
    probe_tm: float = 0.0
    probe_gc: float = 0.0
    probe_type: str = ""                   # standard | mgb | dq
    probe_dimer_tm: float = 0.0            # heterodimer sonda–starter (F/R), °C
    probe_end_dimer_tm: float = 0.0        # the primer's 3′ end on the probe (extendable), °C
    probe_dimer_detail: str = ""
    # ── a pair given by the user (checking mode) ──
    user_pair: bool = False
    user_name: str = ""
    user_notes: List[str] = field(default_factory=list)    # problems (they block a recommendation)
    # warnings (since 2.0.0): structures, Primer3 rules, the 3' end, the amplicon
    # range —
    # shown, but they do not remove a recommendation (in the PrimerBank benchmark
    # they did not separate
    # udanych od nieudanych: BENCHMARK.md)
    user_warnings: List[str] = field(default_factory=list)
    user_info: List[str] = field(default_factory=list)     # informacje
    template_acc: str = ""                 # the transcript the pair's positions are on
    gdna_exempt: bool = False              # an intronless target (FASTA): gDNA protection impossible
    dna_target: bool = False               # a DNA target (a genome region): specificity against the genome

    @property
    def spec_ok(self) -> bool:
        """The main criterion of the strategy: the main variant only (main) or all
        target variants (pan)."""
        return self.pan_isoform if self.mode == "pan" else self.main_specific

    @property
    def recommended(self) -> bool:
        return (self.spec_ok
                and (self.junction_kind in ("EEJ", "intron") or self.gdna_exempt)
                and self.offtarget_status == "ok"
                and not self.gdna_status.startswith("gDNA")
                and not self.host_status.startswith("host")
                and not self.snp_status.startswith("snp3")
                and not (self.user_pair and self.user_notes))


@dataclass
class GeneResult:
    query: str
    gene_id: str = "?"
    symbol: str = ""
    n_transcripts: int = 0
    n_coding: int = 0
    main_accession: str = ""
    main_label: str = ""
    main_description: str = ""
    main_length: int = 0
    n_junctions: int = 0
    n_unique_junctions: int = 0
    pairs: List[PrimerPair] = field(default_factory=list)
    n_specific: int = 0
    n_recommended: int = 0
    mode: str = "main"
    n_targets: int = 0                    # pan: the number of target variants
    target_accessions: List[str] = field(default_factory=list)
    common_nt: int = 0                    # pan: nt shared by all the targets
    n_common_junctions: int = 0
    eff_max3: int = 2
    status: str = "ok"
    note: str = ""
    region_label: str = ""                # a custom target region / material preference
    target_kind: str = "rna"              # rna | dna (region genomu)
    dna_locus: str = ""                   # akcesja:start-koniec celu DNA (gdy podano)
    checked: bool = False                 # checking the user's pairs (no design)


# ══════════════════════════════════════════════════════════════════════════════
#  LOG
# ══════════════════════════════════════════════════════════════════════════════
def log(msg: str, level: str = "INFO") -> None:
    try:
        from gyracore_primer import i18n
        msg = i18n.tr_log(msg)
    except Exception:                                        # noqa: BLE001
        pass
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] [{level}] {msg}"
    if _LOG_CALLBACK is not None:
        try:
            _LOG_CALLBACK(line)
            return
        except Exception:
            pass
    print(line, flush=True)


# ══════════════════════════════════════════════════════════════════════════════
#  GENBANK -> TRANSCRIPT
# ══════════════════════════════════════════════════════════════════════════════

def parse_record_to_transcript(rec: "SeqRecord") -> Transcript:
    """GenBank -> Transcript. The junctions = the starts of exons 2..n (0-based).
    MANE Select / RefSeq Select from the KEYWORDS field of the RefSeq record."""
    seq = str(rec.seq).upper()
    desc = rec.description
    is_nmd = bool(re.search(r"nonsense.mediated|NMD", desc, re.I))
    is_coding = any(f.type == "CDS" for f in rec.features)
    kws = [str(k).lower() for k in (rec.annotations.get("keywords") or []) if k]
    exons = sorted((f for f in rec.features if f.type == "exon"),
                   key=lambda f: int(f.location.start))
    L = len(seq)
    junctions = sorted({int(f.location.start) for f in exons[1:]
                        if 0 < int(f.location.start) < L})
    return Transcript(accession=rec.id, sequence=seq, description=desc,
                      is_coding=is_coding, is_nmd=is_nmd,
                      exon_junctions=junctions, exon_count=len(exons),
                      is_mane=any("mane select" in k for k in kws),
                      is_refseq_select=any("refseq select" in k for k in kws))


def load_local_genbank(gb_path: str) -> List[Transcript]:
    log(f"GenBank lokalnie: {gb_path}")
    return [parse_record_to_transcript(r) for r in SeqIO.parse(gb_path, "genbank")]


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN VARIANT
# ══════════════════════════════════════════════════════════════════════════════
def _norm_acc(s: str) -> str:
    """'ref|NM_001234.5|' -> 'NM_001234'."""
    s = s.strip()
    if "|" in s:
        parts = [x for x in s.split("|") if x]
        s = parts[-1] if parts else s
    return re.sub(r"\.\d+$", "", s)


def choose_main_transcript(transcripts: List[Transcript],
                           forced: Optional[str] = None) -> Tuple[Transcript, str]:
    """(0) chosen by hand, (1) MANE Select [1], (2) RefSeq Select,
    (3) 'transcript variant 1', (4) the longest coding NM_ (non-NMD)."""
    if forced:
        f = _norm_acc(forced)
        for t in transcripts:
            if _norm_acc(t.accession) == f:
                return t, "wskazany ręcznie"
        # The accession given does not belong to this gene (a typo, another gene,
        # another data release). We have to say so, because the result then concerns
        # a different variant from the one the user typed.
        log(f"  Wskazany wariant {forced} nie nalezy do genu — wybieram automatycznie",
            "WARN")
    if len(transcripts) == 1:                   # np. gen bakterii / wirusa — nie ma wyboru
        return transcripts[0], "jedyny wariant"
    coding = [t for t in transcripts if t.is_coding and not t.is_nmd]
    pool = coding if coding else transcripts
    nm = [t for t in pool if t.accession.startswith("NM_")]
    refseq = bool(nm)
    nm = nm or pool
    for t in nm:
        if t.is_mane:
            return t, "MANE Select"
    for t in nm:
        if t.is_refseq_select:
            return t, "RefSeq Select"
    for t in nm:
        if t.is_canonical:
            return t, "Ensembl canonical"
    for t in nm:
        if re.search(r"transcript variant 1\b", t.description, re.I):
            return t, "transcript variant 1"
    if not refseq:          # an annotation from outside RefSeq (a custom organism, Ensembl)
        return max(nm, key=lambda t: t.length), "najdłuższy kodujący"
    return max(nm, key=lambda t: t.length), "najdłuższy kodujący NM_"


def find_unique_junctions(main: Transcript, others: List[Transcript], flank: int) -> List[int]:
    """The junctions of the main variant whose context (±flank nt) appears in no
    other variant of the gene."""
    out = []
    for j in main.exon_junctions:
        if j - flank < 0 or j + flank > main.length:
            continue
        w = main.sequence[j - flank:j + flank]
        if not any(w in t.sequence for t in others):
            out.append(j)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  PRIMER3 — design with a FORCED E-E junction
# ══════════════════════════════════════════════════════════════════════════════
def _global_args(a) -> dict:
    return {
        "PRIMER_TASK": "generic",
        "PRIMER_PICK_LEFT_PRIMER": 1,
        "PRIMER_PICK_RIGHT_PRIMER": 1,
        "PRIMER_PICK_INTERNAL_OLIGO": 0,
        "PRIMER_NUM_RETURN": a.num_return,
        "PRIMER_OPT_SIZE": 20, "PRIMER_MIN_SIZE": 18, "PRIMER_MAX_SIZE": 25,
        "PRIMER_OPT_TM": a.tm_opt, "PRIMER_MIN_TM": a.tm_min, "PRIMER_MAX_TM": a.tm_max,
        "PRIMER_PAIR_MAX_DIFF_TM": a.tm_diff,
        "PRIMER_MIN_GC": getattr(a, "gc_min", GC_RANGE[0]),
        "PRIMER_MAX_GC": getattr(a, "gc_max", GC_RANGE[1]),
        "PRIMER_PRODUCT_SIZE_RANGE": [[a.amplicon_min, a.amplicon_max]],
        "PRIMER_MAX_POLY_X": 4,
        "PRIMER_GC_CLAMP": a.gc_clamp,
        "PRIMER_MAX_END_GC": a.max_end_gc,
        "PRIMER_MAX_END_STABILITY": 9.0,
        # SantaLucia 1998 thermodynamics [4] — explicitly (the default in Primer3 >= 2.0)
        "PRIMER_TM_FORMULA": 1, "PRIMER_SALT_CORRECTIONS": 1,
        "PRIMER_THERMODYNAMIC_OLIGO_ALIGNMENT": 1,
        "PRIMER_SALT_MONOVALENT": a.mv, "PRIMER_SALT_DIVALENT": a.dv,
        "PRIMER_DNTP_CONC": a.dntp, "PRIMER_DNA_CONC": a.dna_conc,
        # secondary structures (Tm thresholds, °C)
        "PRIMER_MAX_SELF_ANY_TH": a.max_dimer_tm,
        "PRIMER_MAX_SELF_END_TH": a.max_dimer_tm - 10,
        "PRIMER_MAX_HAIRPIN_TH": a.max_hairpin_tm,
        "PRIMER_PAIR_MAX_COMPL_ANY_TH": a.max_dimer_tm,
        "PRIMER_PAIR_MAX_COMPL_END_TH": a.max_dimer_tm - 10,
        # E-E junction: on the 5' side we require more than the Primer3 default 7 nt,
        # so that the part on the 3' side fits within 'Max 3' match' <= 8 [2b] —
        # ta sama liczba, co w kontroli po projektowaniu (eej_min_5p_eff).
        "PRIMER_MIN_5_PRIME_OVERLAP_OF_JUNCTION": eej_min_5p_eff(a),
        "PRIMER_MIN_3_PRIME_OVERLAP_OF_JUNCTION": a.eej_min_3p,
    }


PROBE_TYPES = {
    # A dual-labelled probe (fluorophore 5', quencher 3') [66, 67]. Its Tm is higher
    # than
    # that of the primers, because the probe has to bind the template before the
    # polymerase reaches it [67];
    # the 7-11 °C difference used here (68-70 °C with primers at 58-60 °C) comes
    # from the guidelines
    # producenta [17] i jest zgodna z opisem metody.
    "standard": dict(size=(18, 24, 30), tm=(7, 9, 11)),
    # The program does not design MGB probes: the MGB group raises the Tm a lot and
    # only the manufacturer's paid software models it [25]; the old "mgb" setting ->
    # a standard probe.
    # A double-quenched probe (an extra internal quencher closer to the fluorophore):
    # quenching weakens with the fluorophore-quencher distance [70], so in a long probe
    # the 3' quencher alone is no longer enough — which is why we allow longer probes
    # (easier to reach the Tm in GC-poor regions). The particular chemistry (ZEN) is
    # producenta [26]; mechanizm jest opisany w pracach recenzowanych [70].
    "dq": dict(size=(20, 26, 36), tm=(5, 8, 10)),
}


def _probe_args(a) -> dict:
    """A hydrolysis probe: the type follows a.probe_type (PROBE_TYPES). Always GC
    30-80 %, no G at the 5' end and single-nucleotide runs <= 3.

    The ban on G at the 5' end is not a convention: deoxyguanosine quenches a
    fluorescein next to it in an oligonucleotide [68], and the dye signal
    depends on the neighbouring bases and on the probe structure [69]. The rest
    of the settings follow [17].
    """
    t = PROBE_TYPES.get(getattr(a, "probe_type", "standard"), PROBE_TYPES["standard"])
    (smin, sopt, smax), (tlo, topt, thi) = t["size"], t["tm"]
    return {
        "PRIMER_PICK_INTERNAL_OLIGO": 1,
        "PRIMER_INTERNAL_OPT_SIZE": sopt, "PRIMER_INTERNAL_MIN_SIZE": smin,
        "PRIMER_INTERNAL_MAX_SIZE": smax,
        "PRIMER_INTERNAL_OPT_TM": a.tm_opt + topt, "PRIMER_INTERNAL_MIN_TM": a.tm_opt + tlo,
        "PRIMER_INTERNAL_MAX_TM": a.tm_opt + thi,
        "PRIMER_INTERNAL_MIN_GC": 30.0, "PRIMER_INTERNAL_MAX_GC": 80.0,
        "PRIMER_INTERNAL_MAX_POLY_X": 3,
        "PRIMER_INTERNAL_MUST_MATCH_FIVE_PRIME": "hnnnn",      # h = A/C/T (bez G)
        "PRIMER_INTERNAL_SALT_MONOVALENT": a.mv, "PRIMER_INTERNAL_SALT_DIVALENT": a.dv,
        "PRIMER_INTERNAL_DNTP_CONC": a.dntp, "PRIMER_INTERNAL_DNA_CONC": 250.0,
        "PRIMER_INTERNAL_MAX_SELF_ANY_TH": a.tm_opt + topt - 10,
        "PRIMER_INTERNAL_MAX_SELF_END_TH": a.tm_opt + topt - 10,
        "PRIMER_INTERNAL_MAX_HAIRPIN_TH": a.tm_opt + topt - 10,
    }


def design_on_junctions(main: Transcript, junctions: Optional[List[int]], a, step: str,
                        ok_regions: Optional[List[List[int]]] = None,
                        mode: str = "main") -> List[PrimerPair]:
    """Primer3 on the main variant/reference. In Primer3 the junction of
    'position i' is the gap TO THE RIGHT of base i (libprimer3:
    start+min5-1 <= i < start+len-min3) -> our j (the 1st base of the exon after
    the junction, 0-based) is passed as j-1. junctions=None -> no junction is
    forced (pan mode, the 'intron'/'none' step). ok_regions ->
    SEQUENCE_PRIMER_PAIR_OK_REGION_LIST (pan mode: both primers and the whole
    amplicon inside the region shared by all variants)."""
    if junctions is not None and not junctions:
        return []
    if ok_regions is not None and not ok_regions:
        return []
    seq_args = {
        "SEQUENCE_ID": main.accession,
        "SEQUENCE_TEMPLATE": main.sequence,
    }
    gargs = _global_args(a)
    if getattr(a, "probe", False):
        gargs.update(_probe_args(a))
    if junctions is not None:
        seq_args["SEQUENCE_OVERLAP_JUNCTION_LIST"] = [j - 1 for j in junctions if j > 0]
    else:
        for k in ("PRIMER_MIN_5_PRIME_OVERLAP_OF_JUNCTION",
                  "PRIMER_MIN_3_PRIME_OVERLAP_OF_JUNCTION"):
            gargs.pop(k, None)
    if ok_regions:
        seq_args["SEQUENCE_PRIMER_PAIR_OK_REGION_LIST"] = ok_regions
    inc = getattr(a, "included_region", None)
    if inc:
        seq_args["SEQUENCE_INCLUDED_REGION"] = list(inc)
    try:
        res = primer3.bindings.design_primers(seq_args, gargs)
    except Exception as e:
        log(f"    Primer3 blad: {type(e).__name__}: {e}", "WARN")
        return []
    pairs: List[PrimerPair] = []
    for i in range(res.get("PRIMER_PAIR_NUM_RETURNED", 0)):
        lc = res[f"PRIMER_LEFT_{i}"]; rc = res[f"PRIMER_RIGHT_{i}"]
        pairs.append(PrimerPair(
            rank=i + 1,
            left_seq=res[f"PRIMER_LEFT_{i}_SEQUENCE"],
            right_seq=res[f"PRIMER_RIGHT_{i}_SEQUENCE"],
            left_start=lc[0], left_len=lc[1], right_start=rc[0], right_len=rc[1],
            left_tm=round(res[f"PRIMER_LEFT_{i}_TM"], 2),
            right_tm=round(res[f"PRIMER_RIGHT_{i}_TM"], 2),
            left_gc=round(res[f"PRIMER_LEFT_{i}_GC_PERCENT"], 1),
            right_gc=round(res[f"PRIMER_RIGHT_{i}_GC_PERCENT"], 1),
            product_size=res[f"PRIMER_PAIR_{i}_PRODUCT_SIZE"],
            penalty=round(res[f"PRIMER_PAIR_{i}_PENALTY"], 3),
            design_step=step, mode=mode,
            product_tm=round(res.get(f"PRIMER_PAIR_{i}_PRODUCT_TM", 0.0), 1),
        ))
        if f"PRIMER_INTERNAL_{i}_SEQUENCE" in res:
            pp = pairs[-1]
            pp.probe_seq = res[f"PRIMER_INTERNAL_{i}_SEQUENCE"]
            pp.probe_start, pp.probe_len = res[f"PRIMER_INTERNAL_{i}"]
            pp.probe_tm = round(res[f"PRIMER_INTERNAL_{i}_TM"], 1)
            pp.probe_gc = round(res[f"PRIMER_INTERNAL_{i}_GC_PERCENT"], 1)
            pp.probe_type = (getattr(a, "probe_type", "standard")
                             if getattr(a, "probe_type", "standard") in PROBE_TYPES else "standard")
    return pairs


def design_pairs(ref: Transcript, junctions: Optional[List[int]], a, step: str,
                 ok_regions: Optional[List[List[int]]] = None,
                 mode: str = "main") -> List[PrimerPair]:
    """Primer3 SEPARATELY for every junction (PRIMER_NUM_RETURN per junction),
    the results merged without duplicates. In one call for all junctions Primer3
    returns the N best pairs, which cluster around 1-2 junctions — pairs that
    are specific at other junctions never reached the evaluation at all."""
    if not junctions or len(junctions) == 1:
        return design_on_junctions(ref, junctions, a, step, ok_regions, mode)
    seen, out = set(), []
    for j in junctions:
        for p in design_on_junctions(ref, [j], a, step, ok_regions, mode):
            key = (p.left_seq, p.right_seq, p.left_start, p.right_start)
            if key not in seen:
                seen.add(key)
                out.append(p)
    return out


def eej_min_5p_eff(a) -> int:
    """How many nt on the 5′ side of the junction the program really requires.

    Primer-BLAST asks for ≥ 7 nt on the 5′ side and 4–8 nt on the 3′ side of the
    junction. So that the part on the 3′ side fits within "Max 3′ match" ≤ 8
    [2b], we require more on the 5′ side: 20 nt (a typical primer length) minus
    the maximum on the 3′ side. With the default values that gives 12 nt, a
    criterion stricter than Primer-BLAST — and sometimes exactly why no
    candidate is found (docs/BENCHMARK.md). Primer3 gets the same number as the
    check after design, so the described methodology and the program's behaviour
    agree.
    """
    return max(a.eej_min_5p, 20 - a.eej_max_3p)


def annotate_eej(pairs: List[PrimerPair], main: Transcript, unique: List[int],
                 a, allowed: Optional[List[int]] = None) -> List[PrimerPair]:
    """A HARD requirement: >= 1 primer on a junction with >= eej_min_5p_eff(a) nt
    on the 5' side and eej_min_3p..eej_max_3p nt on the 3' side (Primer-BLAST
    [2], 'Max 3' match' [2b]).
    Forward: [ls, ls+len) — 5' = j-ls, 3' = ls+len-j.
    Reverse on the template: [rs-len+1, rs], the primer's 3' end on the LEFT —
    3' = j-r_lo, 5' = rs+1-j."""
    uniq = set(unique)
    min5 = eej_min_5p_eff(a)
    kept = []
    for p in pairs:
        hits = []  # (primer, j, n5, n3)
        ls, le = p.left_start, p.left_start + p.left_len
        r_lo, r_end = p.right_start - p.right_len + 1, p.right_start + 1
        for j in (main.exon_junctions if allowed is None else allowed):
            n5, n3 = j - ls, le - j
            if n5 >= min5 and a.eej_min_3p <= n3 <= a.eej_max_3p:
                hits.append(("F", j, n5, n3))
            n5, n3 = r_end - j, j - r_lo
            if n5 >= min5 and a.eej_min_3p <= n3 <= a.eej_max_3p:
                hits.append(("R", j, n5, n3))
        if not hits:
            continue
        hits.sort(key=lambda h: (h[1] not in uniq, h[0]))
        best = hits[0]
        p.eej_primer = "+".join(sorted({h[0] for h in hits}))
        p.junction_pos, p.junction_5p_nt, p.junction_3p_nt = best[1], best[2], best[3]
        p.junction_unique = best[1] in uniq
        p.junction_kind = "EEJ"
        p.left_exons = exon_span(main.exon_junctions, ls, le - 1)
        p.right_exons = exon_span(main.exon_junctions, r_lo, r_end - 1)
        kept.append(p)
    return kept


def annotate_intron_spanning(pairs: List[PrimerPair], main: Transcript,
                             allowed: List[int], require: bool) -> List[PrimerPair]:
    """Pan mode, when a primer on a junction is impossible: primers in DIFFERENT
    exons, i.e. with a (shared) junction between them — a product from gDNA is
    longer by the intron (MIQE [5]; Primer-BLAST 'intron inclusion' [2]).
    require=False -> pairs without such a junction are kept, marked 'none'."""
    kept = []
    for p in pairs:
        ls, le = p.left_start, p.left_start + p.left_len
        r_lo, r_end = p.right_start - p.right_len + 1, p.right_start + 1
        inside = [j for j in allowed if le <= j <= r_lo]
        p.left_exons = exon_span(main.exon_junctions, ls, le - 1)
        p.right_exons = exon_span(main.exon_junctions, r_lo, r_end - 1)
        p.eej_primer = ""
        if inside:
            p.junction_kind = "intron"
            p.junction_pos = inside[0]
        else:
            if require:
                continue
            p.junction_kind = "brak"
            p.junction_pos = None
        kept.append(p)
    return kept


def junction_label(j: Optional[int]) -> str:
    """The junction in 1-based numbering (like the amplicon positions): 'X|X+1',
    i.e. between the last base of an exon (X) and the first base of the next one
    (X+1). Internally j = the 0-based index of the 1st base of the next exon, so
    X = j."""
    return "—" if j is None else f"{j}|{j + 1}"


def exon_span(junctions: List[int], lo: int, hi: int) -> str:
    """The (1-based) numbers of the exons covered by the stretch [lo, hi] — MIQE:
    'location of each primer by exon'."""
    first = 1 + sum(1 for j in junctions if j <= lo)
    last = 1 + sum(1 for j in junctions if j <= hi)
    return f"ex{first}" if first == last else f"ex{first}/ex{last}"


# ══════════════════════════════════════════════════════════════════════════════
#  SECONDARY STRUCTURES + THE 3' END RULE
# ══════════════════════════════════════════════════════════════════════════════
def revcomp(seq: str) -> str:
    comp = {"A": "T", "T": "A", "G": "C", "C": "G"}
    return "".join(comp.get(b, "N") for b in reversed(seq.upper()))


_WC = {("A", "T"), ("T", "A"), ("G", "C"), ("C", "G")}
_WOBBLE = {("G", "T"), ("T", "G")}


SHORT_AMPLICON = 100          # bp — a warning when checking pairs (BENCHMARK.md)


def three_prime_complement_run(a: str, b: str, wobble: bool = False) -> int:
    """The longest CONTIGUOUS run of base pairs between a and b (antiparallel)
    that touches the 3' end of either primer (a == b -> self-3').
    a[i] pairs with b[m-1-k]; the 3' end of a <=> i == n-1, the 3' end of b
    <=> k == m-1. wobble=True also counts G·T pairs (more cautiously: a G·T at
    the 3' end is sometimes extended by the polymerase)."""
    a, b = a.upper(), b.upper()
    n, m = len(a), len(b)
    ok_pairs = _WC | _WOBBLE if wobble else _WC
    best = 0
    # the diagonals: a[i] against b[m-1-(i-off)] = b[m-1-k], k = i - off
    for off in range(-(m - 1), n):
        run = 0
        touches3 = False
        for i in range(n + 1):
            k = i - off
            paired = (i < n and 0 <= k < m and (a[i], b[m - 1 - k]) in ok_pairs)
            if paired:
                run += 1
                if i == n - 1 or k == 0:
                    touches3 = True
            else:
                if run > 0 and touches3:
                    best = max(best, run)
                run = 0
                touches3 = False
    return best


def max_repeat_units(seq: str) -> Tuple[int, int]:
    """(the longest run of one base, the largest number of dinucleotide repeats)."""
    s = seq.upper()
    mono = max((len(m.group(0)) for m in re.finditer(r"(.)\1*", s)), default=0)
    di = 1
    for i in range(len(s) - 1):
        unit = s[i:i + 2]
        if unit[0] == unit[1]:
            continue
        c = 1
        while s[i + 2 * c:i + 2 * c + 2] == unit:
            c += 1
        di = max(di, c)
    return mono, di


def _thermo_funcs():
    hp = getattr(primer3, "calc_hairpin", None) or getattr(primer3, "calcHairpin", None)
    ho = getattr(primer3, "calc_homodimer", None) or getattr(primer3, "calcHomodimer", None)
    he = getattr(primer3, "calc_heterodimer", None) or getattr(primer3, "calcHeterodimer", None)
    en = getattr(primer3, "calc_end_stability", None) or getattr(primer3, "calcEndStability", None)
    tm = getattr(primer3, "calc_tm", None) or getattr(primer3, "calcTm", None)
    return hp, ho, he, en, tm


def lab_kw(a) -> dict:
    """The REACTION conditions (the master mix) the structures are judged in."""
    return dict(mv_conc=a.lab_mv, dv_conc=a.lab_mg, dntp_conc=a.lab_dntp,
                dna_conc=a.lab_primer_nm)


def evaluate_structures(pairs: List[PrimerPair], a, max3: int) -> List[PrimerPair]:
    """Secondary structures in reaction conditions + the 3' rule + repeats.
    A computation error = the pair is rejected (we do not let unchecked pairs
    through)."""
    hp, ho, he, en, tmf = _thermo_funcs()
    kw = lab_kw(a) if a.eval_at_lab else dict(mv_conc=a.mv, dv_conc=a.dv,
                                               dntp_conc=a.dntp, dna_conc=a.dna_conc)
    kept = []
    for p in pairs:
        problems = []
        F, R = p.left_seq, p.right_seq
        # (c) the 3' end rule
        p.homodimer3_left = three_prime_complement_run(F, F, a.count_wobble)
        p.homodimer3_right = three_prime_complement_run(R, R, a.count_wobble)
        p.heterodimer3 = three_prime_complement_run(F, R, a.count_wobble)
        if max(p.homodimer3_left, p.homodimer3_right, p.heterodimer3) > max3:
            problems.append(f"parowanie 3' > {max3} nt")
        # (d) repeats
        for lab, sq in (("F", F), ("R", R)):
            mono, di = max_repeat_units(sq)
            if mono > a.max_poly_x:
                problems.append(f"{lab}: poly-X {mono}")
            if di > a.max_dinuc_repeats:
                problems.append(f"{lab}: powtorzenie dinukleotydu x{di}")
        # (a,b) termodynamika w warunkach reakcji
        try:
            p.left_hairpin_tm = round(hp(F, **kw).tm, 1)
            p.right_hairpin_tm = round(hp(R, **kw).tm, 1)
            p.left_homodimer_tm = round(ho(F, **kw).tm, 1)
            p.right_homodimer_tm = round(ho(R, **kw).tm, 1)
            p.heterodimer_tm = round(he(F, R, **kw).tm, 1)
            ends = {"F/F": en(F, F, **kw).tm, "R/R": en(R, R, **kw).tm,
                    "F→R": en(F, R, **kw).tm, "R→F": en(R, F, **kw).tm}
            worst = max(ends, key=ends.get)
            p.end_dimer_tm = round(max(0.0, ends[worst]), 1)
            p.end_dimer_detail = worst
            lk = lab_kw(a)
            p.left_tm_lab = round(tmf(F, **lk), 1)
            p.right_tm_lab = round(tmf(R, **lk), 1)
            # the probe (TaqMan): dimers with the primers of the same pair — a signal in
            # the NTC
            # and a drop in efficiency; the probe's 3′ end is blocked, so the only thing
            # that can be extended
            # is a primer on the probe (the primer's 3′ end) [3, 17]
            if p.probe_seq:
                P = p.probe_seq
                hd = {"sonda/F": he(P, F, **kw).tm, "sonda/R": he(P, R, **kw).tm}
                ed = {"F→sonda": en(F, P, **kw).tm, "R→sonda": en(R, P, **kw).tm}
                wh = max(hd, key=hd.get)
                we = max(ed, key=ed.get)
                p.probe_dimer_tm = round(max(0.0, hd[wh]), 1)
                p.probe_end_dimer_tm = round(max(0.0, ed[we]), 1)
                p.probe_dimer_detail = (wh if p.probe_dimer_tm - a.max_dimer_tm >=
                                        p.probe_end_dimer_tm - a.max_end_dimer_tm else we)
        except Exception as e:
            problems.append(f"blad obliczen termodynamicznych ({type(e).__name__})")
        else:
            if max(p.left_hairpin_tm, p.right_hairpin_tm) > a.max_hairpin_tm:
                problems.append(f"spinka {max(p.left_hairpin_tm, p.right_hairpin_tm):.0f}°C")
            if max(p.left_homodimer_tm, p.right_homodimer_tm,
                   p.heterodimer_tm) > a.max_dimer_tm:
                problems.append("dimer")
            if p.end_dimer_tm > a.max_end_dimer_tm:
                problems.append(f"dimer 3' {p.end_dimer_detail} {p.end_dimer_tm:.0f}°C")
            if p.probe_seq and p.probe_dimer_tm > a.max_dimer_tm:
                problems.append(f"dimer sonda–starter {p.probe_dimer_tm:.0f}°C")
            if p.probe_seq and p.probe_end_dimer_tm > a.max_end_dimer_tm:
                problems.append(f"dimer 3' starter→sonda {p.probe_end_dimer_tm:.0f}°C")
        p.structure_note = "; ".join(problems) if problems else "OK"
        if not problems:
            kept.append(p)
    return kept


def template_accessibility(pairs: List[PrimerPair], main: Transcript, a) -> List[PrimerPair]:
    """The structure of the single-stranded amplicon at the annealing temperature
    (ViennaRNA, DNA parameters, the Na+ equivalent salt after von Ahsen 2001:
    Na + 120*sqrt(Mg - dNTP)). F binds the antisense strand, R the sense one. It
    computes the mean P(paired) of the 5 nt of the template opposite the
    primer's 3' end. The filter: <= a.max_site_pair_prob."""
    if not HAVE_VIENNA or a.max_site_pair_prob >= 1.0 or \
            getattr(a, "detection", "qpcr") == "gel":
        return pairs
    RNA.params_load_DNA_Mathews2004()
    md = RNA.md()
    md.temperature = a.lab_ta
    na_eq = a.lab_mv + 120.0 * max(0.0, a.lab_mg - a.lab_dntp) ** 0.5   # mM
    if hasattr(md, "salt"):
        md.salt = na_eq / 1000.0

    def pair_probs(seq: str) -> List[float]:
        fc = RNA.fold_compound(seq, md)
        _, mfe = fc.mfe()
        fc.exp_params_rescale(mfe)
        fc.pf()
        bpp = fc.bpp()
        n = len(seq)
        pr = [0.0] * n
        for i in range(1, n + 1):
            row = bpp[i]
            for j in range(i + 1, n + 1):
                v = row[j]
                if v:
                    pr[i - 1] += v
                    pr[j - 1] += v
        return pr

    kept = []
    for p in pairs:
        amp = main.sequence[p.left_start:p.right_start + 1]
        n = len(amp)
        try:
            anti = revcomp(amp)
            pa = pair_probs(anti)      # the strand bound by F
            ps = pair_probs(amp)       # the strand bound by R
            Lf, Lr = p.left_len, p.right_len
            f_idx = range(n - Lf, n - Lf + 5)     # opposite the 5 nt of the F 3' end
            r_idx = range(n - Lr, n - Lr + 5)     # opposite the 5 nt of the R 3' end
            p.site_pair_prob_f = round(sum(pa[i] for i in f_idx) / 5, 2)
            p.site_pair_prob_r = round(sum(ps[i] for i in r_idx) / 5, 2)
        except Exception as e:
            p.structure_note = f"blad ViennaRNA ({type(e).__name__})"
            continue
        if max(p.site_pair_prob_f, p.site_pair_prob_r) > a.max_site_pair_prob:
            p.structure_note = (f"miejsce wiazania w strukturze matrycy "
                                f"(P={max(p.site_pair_prob_f, p.site_pair_prob_r):.2f})")
            continue
        kept.append(p)
    return kept


# ══════════════════════════════════════════════════════════════════════════════
#  SPECIFICITY — the Primer-BLAST rule [2]
# ══════════════════════════════════════════════════════════════════════════════
def primer_binds(total_mm: int, mm_3p: int, a) -> bool:
    """A primer binds a target unless it has (>= spec_total_mm in total AND
    >= spec_3p_mm in the last spec_3p_window nt of the 3' end) and has
    < ignore_mm mismatches."""
    if total_mm >= a.ignore_mm:
        return False
    return not (total_mm >= a.spec_total_mm and mm_3p >= a.spec_3p_mm)


def _encode(s: str):
    return np.frombuffer(s.encode("ascii", "replace"), dtype=np.uint8)


class SiteFinder:
    """The binding sites of a primer on the full sequences (both strands), with
    mismatches counted as in Primer-BLAST. Vectorized (numpy), with a cache."""

    def __init__(self, transcripts: List[Transcript], a):
        self.a = a
        self.arr = {t.accession: _encode(t.sequence) for t in transcripts}
        self.cache: Dict[Tuple[str, str], List[Tuple[str, int, int]]] = {}

    def sites(self, acc: str, primer: str) -> List[Tuple[str, int, int]]:
        """[(orient, lo, hi)]: '+' = the primer is extended to the right, '-' to the
        left. lo/hi 0-based, inclusive."""
        key = (acc, primer)
        if key in self.cache:
            return self.cache[key]
        seq = self.arr[acc]
        L = len(primer)
        out: List[Tuple[str, int, int]] = []
        if len(seq) >= L:
            win = np.lib.stride_tricks.sliding_window_view(seq, L)
            w = min(self.a.spec_3p_window, L)
            for orient, site in (("+", primer.upper()), ("-", revcomp(primer))):
                mm = win != _encode(site)
                total = mm.sum(axis=1)
                last = mm[:, L - w:].sum(axis=1) if orient == "+" else mm[:, :w].sum(axis=1)
                ok = (total < self.a.ignore_mm) & ~((total >= self.a.spec_total_mm)
                                                    & (last >= self.a.spec_3p_mm))
                for st in np.nonzero(ok)[0]:
                    out.append((orient, int(st), int(st) + L - 1))
        self.cache[key] = out
        return out


def products_from_sites(sites: List[Tuple[str, str, int, int]],
                        max_size: int) -> List[Tuple[int, str]]:
    """sites: [(label, orient, lo, hi)] -> [(size, 'F/R')] for every '+' primer
    and '-' primer facing each other (all combinations)."""
    plus = [(lo, lab) for lab, o, lo, hi in sites if o == "+"]
    minus = [(hi, lab) for lab, o, lo, hi in sites if o == "-"]
    prods = set()
    for lo, la in plus:
        for hi, lb in minus:
            size = hi - lo + 1
            if hi > lo and 0 < size <= max_size:
                prods.add((size, f"{la}/{lb}"))
    return sorted(prods)


def classify_variant_specificity(pairs: List[PrimerPair], finder: SiteFinder,
                                 pool: List[Transcript], main_acc: str, a) -> None:
    """Specific for the main variant <=> on the main variant the only product is
    the designed F/R amplicon, and the other variants give no product at all
    (the Primer-BLAST rule, all primer combinations)."""
    for p in pairs:
        vp: Dict[str, List[str]] = {}
        main_prods: List[Tuple[int, str]] = []
        for t in pool:
            sites = ([("F",) + s for s in finder.sites(t.accession, p.left_seq)]
                     + [("R",) + s for s in finder.sites(t.accession, p.right_seq)])
            prods = products_from_sites(sites, a.max_target_size)
            if t.accession == main_acc:
                main_prods = prods
            if prods:
                vp[t.accession] = [f"{s} bp {k}" for s, k in prods]
        p.variant_products = vp
        expected_only = (len(main_prods) == 1 and main_prods[0] == (p.product_size, "F/R"))
        p.main_specific = expected_only and set(vp) == {main_acc}


def classify_pan_isoform(pairs: List[PrimerPair], finder: SiteFinder,
                         pool: List[Transcript], targets: List[str], a) -> None:
    """Pan-isoform <=> on EVERY target variant the only product is the F/R
    amplicon of the length designed on the reference (one product = one peak on
    the melt curve). The same binding rule as Primer-BLAST [2]. Products on
    non-target variants (NMD, ncRNA) are reported."""
    tset = set(targets)
    for p in pairs:
        vp: Dict[str, List[str]] = {}
        covered, missed = [], []
        for t in pool:
            sites = ([("F",) + s for s in finder.sites(t.accession, p.left_seq)]
                     + [("R",) + s for s in finder.sites(t.accession, p.right_seq)])
            prods = products_from_sites(sites, a.max_target_size)
            if prods:
                vp[t.accession] = [f"{s} bp {k}" for s, k in prods]
            if t.accession in tset:
                if prods == [(p.product_size, "F/R")]:
                    covered.append(t.accession)
                else:
                    missed.append(t.accession)
        p.variant_products = vp
        p.covered_variants, p.missed_variants = covered, missed
        p.pan_isoform = bool(covered) and not missed


def common_regions(ref: Transcript, others: List[Transcript], k: int,
                   min_block: int) -> List[Tuple[int, int]]:
    """The blocks [s, e) of the reference in which EVERY k-mer occurs EXACTLY in
    all the other target variants (sequence identity, not merely the absence of
    gaps as in MSA v1). The final verification: classify_pan_isoform."""
    L = ref.length
    if not others:
        return [(0, L)] if L >= min_block else []
    kmer_sets = [{t.sequence[i:i + k] for i in range(len(t.sequence) - k + 1)}
                 for t in others]
    covered = [False] * L
    for i in range(L - k + 1):
        km = ref.sequence[i:i + k]
        if all(km in ks for ks in kmer_sets):
            for x in range(i, i + k):
                covered[x] = True
    blocks, start = [], None
    for i, c in enumerate(covered + [False]):
        if c and start is None:
            start = i
        elif not c and start is not None:
            if i - start >= min_block:
                blocks.append((start, i))
            start = None
    return blocks


def common_junctions(ref: Transcript, others: List[Transcript], flank: int,
                     blocks: List[Tuple[int, int]]) -> List[int]:
    """The junctions of the reference whose context (±flank nt) occurs in ALL
    target variants and lies inside the shared region."""
    out = []
    for j in ref.exon_junctions:
        if j - flank < 0 or j + flank > ref.length:
            continue
        if not any(s <= j - flank and j + flank <= e for s, e in blocks):
            continue
        w = ref.sequence[j - flank:j + flank]
        if all(w in t.sequence for t in others):
            out.append(j)
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  OFF-TARGET — a local blastn with the Primer-BLAST rule (transcriptome and genome)
# ══════════════════════════════════════════════════════════════════════════════
def _hsp_mismatches(qstart: int, qend: int, qlen: int, qseq: str, sseq: str,
                    window: int) -> Tuple[int, int]:
    """Mismatches along the WHOLE length of the primer (as in the global
    alignment of Primer-BLAST): unaligned ends + mismatches + gaps.
    Returns (in total, in the last 'window' nt of the 3' end)."""
    positions = list(range(1, qstart)) + list(range(qend + 1, qlen + 1))
    qpos = qstart
    for qc, sc in zip(qseq.upper(), sseq.upper()):
        if qc == "-":
            positions.append(min(qpos, qlen))
            continue
        if sc == "-" or qc != sc:
            positions.append(qpos)
        qpos += 1
    total = len(positions)
    last = sum(1 for x in positions if x > qlen - window)
    return total, last


def _title_symbol(title: str) -> str:
    groups = re.findall(r"\(([^()\s]+)\)", title or "")
    return groups[-1] if groups else ""


def _blast_db_exists(db: str) -> bool:
    """A nucleotide BLAST database: the files <db>.nin/.nsq or a multi-part
    <db>.nal."""
    return any(os.path.isfile(db + ext) for ext in (".nal", ".nin", ".nsq", ".00.nin"))


def run_blast_sites(primers: Dict[str, str], db: str, a, timeout: Optional[int] = None):
    """blastn-short (word 7, E 30000 — as in Primer-BLAST [2]), with NO
    low-complexity masking (-dust no -soft_masking false): masking could hide a
    primer's binding sites. The output is written to a file and read as a stream
    (a genomic database produces very large output).
    Returns (sites[primer_id][subject] = [(orient, lo, hi)], the titles, an
    error). The same sequence (e.g. a primer shared by several pairs) is
    searched once."""
    canon: Dict[str, str] = {}                     # sekwencja -> pierwszy identyfikator
    alias: Dict[str, str] = {}                     # identyfikator -> identyfikator szukany
    for pid, sq in primers.items():
        alias[pid] = canon.setdefault(sq.upper(), pid)
    if len(canon) < len(primers):
        uniq = {pid: primers[pid] for pid in canon.values()}
        sites, titles, err = run_blast_sites(uniq, db, a, timeout)
        if not err:
            sites = {pid: sites[alias[pid]] for pid in primers if alias[pid] in sites}
        return sites, titles, err
    import shutil, tempfile

    from gyracore_primer.system import proc
    if shutil.which("blastn") is None:
        return {}, {}, "skipped_no_blastn (sudo apt install ncbi-blast+)"
    if not _blast_db_exists(db):
        return {}, {}, f"blastn_error:brak bazy '{db}' (podaj sciezke BEZ rozszerzenia)"
    # The files go next to the database and only their bare names reach blastn,
    # with that folder as the working directory: NCBI's programs on Windows do
    # not cope with a space in an argument, and the program's data folder has one
    # ("GyraCore Primer Design"). See system/blast.py local().
    from gyracore_primer.system import blast
    where, db_name = blast.local(db)
    qfa = tempfile.NamedTemporaryFile("w", suffix=".fa", delete=False, dir=where or None)
    out = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, dir=where or None)
    out.close()
    try:
        for pid, s in primers.items():
            qfa.write(f">{pid}\n{s}\n")
        qfa.close()
        outfmt = "6 qseqid sseqid qstart qend qlen sstart send qseq sseq stitle"
        cmd = ["blastn", "-task", "blastn-short", "-db", db_name,
               "-query", os.path.basename(qfa.name),
               "-outfmt", outfmt, "-out", os.path.basename(out.name),
               "-word_size", str(a.blast_word_size),
               "-evalue", str(a.blast_evalue),
               "-dust", "no", "-soft_masking", "false",
               "-max_target_seqs", str(a.blast_max_targets),
               "-num_threads", str(a.blast_threads)]
        try:
            res = proc.run(cmd, capture_output=True, text=True, cwd=where or None,
                                 timeout=timeout or a.blast_timeout)
        except proc.TimeoutExpired:
            return {}, {}, "timeout"
        if res.returncode != 0:
            err = (res.stderr.strip().splitlines() or ["blastn_error"])[-1]
            return {}, {}, f"blastn_error:{err[:60]}"
        return _parse_blast_file(out.name, a)
    finally:
        for fn in (qfa.name, out.name):
            try:
                os.unlink(fn)
            except OSError:
                pass


def _parse_blast_file(path: str, a):
    sites: Dict[str, Dict[str, List[Tuple[str, int, int]]]] = {}
    titles: Dict[str, str] = {}
    seen = set()
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:          # as a stream — without reading the whole file
            _parse_blast_line(line, a, sites, titles, seen)
    return sites, titles, ""


def _parse_blast_line(line: str, a, sites, titles, seen) -> None:
    f = line.rstrip("\n").split("\t")
    if len(f) < 9:
        return
    try:
        pid, sid = f[0], f[1]
        qstart, qend, qlen = int(f[2]), int(f[3]), int(f[4])
        sstart, send = int(f[5]), int(f[6])
        qseq, sseq = f[7], f[8]
    except (ValueError, IndexError):
        return
    total, last = _hsp_mismatches(qstart, qend, qlen, qseq, sseq, a.spec_3p_window)
    if not primer_binds(total, last, a):
        return
    sacc = _norm_acc(sid)
    if len(f) > 9 and sacc not in titles:
        titles[sacc] = f[9]
    if sstart <= send:        # a primer matching the (+) strand -> extended to the right
        lo, hi, orient = sstart - (qstart - 1), send + (qlen - qend), "+"
    else:                     # a primer matching the (-) strand -> extended to the left
        lo, hi, orient = send - (qlen - qend), sstart + (qstart - 1), "-"
    key = (pid, sacc, orient, lo)
    if key in seen:
        return
    seen.add(key)
    sites.setdefault(pid, {}).setdefault(sacc, []).append((orient, lo, hi))


ANTISENSE_TAG = " — orientacja przeciwna (transkrypt antysensowny?)"


def _offtarget_dna(to_check: List[PrimerPair], a, primers: Dict[str, str],
                   pair_products) -> None:
    """A DNA target: products on the genome outside its own region = off-target.
    Its own region: a product of the amplicon length on the region sequence
    (when coordinates were given) or the first such product (a pasted
    sequence). The transcriptome and gDNA do not apply to a DNA target."""
    for p in to_check:
        p.dna_target = True
        p.gdna_status = "nie dotyczy (cel DNA)"
        p.gdna_hits = []
    if a.no_blast or not a.blast_genome_db:
        for p in to_check:
            p.offtarget_status = ("not_run (--no-blast)" if a.no_blast
                                  else "not_run (brak bazy genomu)")
        return
    loc = getattr(a, "dna_locus", None)
    log(f"  Specyficzność celu DNA: blastn na {a.blast_genome_db} dla {len(to_check)} par")
    sites, _titles, err = run_blast_sites(primers, a.blast_genome_db, a,
                                          timeout=a.blast_genome_timeout)
    for i, p in enumerate(to_check):
        if err:
            p.offtarget_status = err
            continue
        hits, own = [], None
        for subj, prods in pair_products(i, sites).items():
            for sz, k in prods[:5]:
                mine = sz == p.product_size and k in ("F/R", "R/F") and (
                    loc is None or _norm_acc(subj) == _norm_acc(loc[0]))
                if own is None and mine:
                    own = f"{subj}: {sz} bp {k}"
                    continue
                hits.append(f"{subj}: {sz} bp {k}")
        p.offtargets = hits + ([f"{own} — region docelowy (oczekiwany)"] if own else [])
        if own is None:
            p.offtargets.append("produkt w regionie docelowym nie znaleziony w genomie — "
                                "sprawdź wersję genomu i sekwencję")
        p.offtarget_status = (f"offtarget:{len(hits)}" if hits else
                              "ok" if own else "brak produktu w regionie (genom)")
        log(f"    [#{p.rank}] genom: {p.offtarget_status}")


def offtarget_check(pairs: List[PrimerPair], gene: GeneResult,
                    transcripts: List[Transcript], a) -> None:
    """(b) inne geny na bazie RNA; (c) opcjonalnie gDNA na bazie genomowej."""
    top = a.blast_top if a.blast_top > 0 else len(pairs)
    to_check = pairs[:top]
    for p in pairs[top:]:
        p.offtarget_status = "not_run (poza top)"
        if a.blast_genome_db:
            p.gdna_status = "not_run (poza top)"
    if not to_check:
        return
    primers: Dict[str, str] = {}
    for i, p in enumerate(to_check):
        primers[f"{i}_F"] = p.left_seq
        primers[f"{i}_R"] = p.right_seq
    gene_accs = {_norm_acc(t.accession) for t in transcripts}

    def pair_products(i: int, sites: dict) -> Dict[str, List[Tuple[int, str]]]:
        by_subj: Dict[str, list] = {}
        for lab in ("F", "R"):
            for subj, ss in sites.get(f"{i}_{lab}", {}).items():
                by_subj.setdefault(subj, []).extend((lab,) + s for s in ss)
        out = {}
        for subj, ss in by_subj.items():
            prods = products_from_sites(ss, a.max_target_size)
            if prods:
                out[subj] = prods
        return out

    if getattr(a, "dna_target", False):
        _offtarget_dna(to_check, a, primers, pair_products)
        return

    # (b) transkryptom — inne geny
    if a.no_blast or not a.blast_db:
        for p in to_check:
            p.offtarget_status = ("not_run (--no-blast)" if a.no_blast
                                  else "not_run (brak --blast-db)")
    else:
        log(f"  Off-target (RNA): blastn na {a.blast_db} dla {len(to_check)} par")
        sites, titles, err = run_blast_sites(primers, a.blast_db, a)
        for i, p in enumerate(to_check):
            if err:
                p.offtarget_status = err
                continue
            known = {_norm_acc(k) for k in p.variant_products}
            offs = []
            for subj, prods in pair_products(i, sites).items():
                sym = _title_symbol(titles.get(subj, ""))
                if subj in gene_accs or (sym and sym.upper() == gene.symbol.upper()):
                    # a variant of THE SAME gene — that is not off-target. Judging the variants
                    # belongs to the exact test (the full sequences from the downloaded data).
                    # Here we only add variants from the BLAST database that are not in that
                    # data or have a different accession.
                    if subj in known:
                        continue
                    if a.ignore_predicted and subj.startswith(("XM_", "XR_")):
                        continue      # the user excluded predicted variants
                    p.variant_products[f"{subj} (baza BLAST)"] = [
                        f"{s} bp {k}" for s, k in prods]
                    if p.mode == "main":
                        p.main_specific = False
                    continue
                label = subj + (f" ({sym})" if sym else "")
                line = f"{label}: " + ", ".join(f"{s} bp {k}" for s, k in prods[:3])
                if any(k == "R/F" for _s, k in prods):
                    # starter R na nici (+) transkryptu, F na (−): transkrypt o orientacji
                    # opposite to the target (e.g. an antisense lncRNA). Its cDNA is made by
                    # RT with random primers / oligo(dT); RT with the R primer alone — no.
                    line += ANTISENSE_TAG
                offs.append(line)
            p.offtargets = sorted(offs)
            p.offtarget_status = "ok" if not offs else f"offtarget:{len(offs)}"
            log(f"    [#{p.rank}] RNA: {p.offtarget_status}")

    # (c) genom — gDNA / pseudogeny przetworzone
    if a.blast_genome_db and not a.no_blast:
        log(f"  gDNA/pseudogeny: blastn na {a.blast_genome_db} dla {len(to_check)} par")
        sites, _titles, err = run_blast_sites(primers, a.blast_genome_db, a,
                                              timeout=a.blast_genome_timeout)
        for i, p in enumerate(to_check):
            if err:
                p.gdna_status = err
                continue
            hits = []
            own = None
            for subj, prods in pair_products(i, sites).items():
                for s, k in prods[:5]:
                    if p.gdna_exempt and own is None and s == p.product_size:
                        # an intronless target (a bacterium, a virus): a product from the gene's own
                        # locus in the genome is expected — only OTHER places count
                        own = f"{subj}: {s} bp {k}"
                        continue
                    hits.append(f"{subj}: {s} bp {k}")
            p.gdna_hits = hits + ([f"{own} — " + "locus genu docelowego (oczekiwany)"]
                                  if own else [])
            p.gdna_status = "ok" if not hits else f"gDNA:{len(hits)}"
            log(f"    [#{p.rank}] gDNA: {p.gdna_status}")

    # (d) the host — no product on the host's transcriptome (and genome)
    host_dbs = [d for d in (getattr(a, "host_blast_db", None),
                            getattr(a, "host_genome_db", None)) if d]
    if host_dbs and not a.no_blast:
        hname = getattr(a, "host_name", "") or "gospodarz"
        log(f"  Gospodarz ({hname}): blastn na {len(host_dbs)} bazie/bazach dla "
            f"{len(to_check)} par")
        per = {i: [] for i in range(len(to_check))}
        err = ""
        for db in host_dbs:
            sites, titles, e = run_blast_sites(primers, db, a,
                                               timeout=a.blast_genome_timeout)
            if e:
                err = err or e
                continue
            for i in per:
                for subj, prods in pair_products(i, sites).items():
                    sym = _title_symbol(titles.get(subj, ""))
                    for s_, k in prods[:3]:
                        per[i].append(f"{subj}" + (f" ({sym})" if sym else "")
                                      + f": {s_} bp {k}")
        for i, p in enumerate(to_check):
            if err and not per[i]:
                p.host_status = err
                continue
            p.host_hits = per[i][:10]
            p.host_status = "ok" if not per[i] else f"host:{len(per[i])}"
            log(f"    [#{p.rank}] gospodarz: {p.host_status}")


# ══════════════════════════════════════════════════════════════════════════════
#  PRZETWARZANIE GENU
# ══════════════════════════════════════════════════════════════════════════════
def safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def _check_cancel(a) -> None:
    ev = getattr(a, "cancel_event", None)
    if ev is not None and ev.is_set():
        raise Cancelled("przerwano przez uzytkownika")


GC_RANGE = (40.0, 60.0)       # GC startera, % (zalecenie typowe)
GC_WIDE = (30.0, 70.0)        # krok awaryjny (od 2.0.0) — w granicach Primer3 (20–80 %) [6]
GC_STEP = "GC 30–70"


def _gc_steps(steps: list, label_at: int = 0, ov_at: int = -1) -> list:
    """Appends a GC 30–70 % fallback step after the last step of every group (a
    group = the steps whose label starts the same way). A step: the label at
    position label_at, the dict of changes at position ov_at."""
    out = []
    for i, st in enumerate(steps):
        out.append(st)
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        base = st[label_at].split(",")[0]
        if nxt is None or nxt[label_at].split(",")[0] != base:
            gc = list(st)
            gc[label_at] = st[label_at] + f", {GC_STEP}"
            gc[ov_at] = {**st[ov_at], "gc_min": GC_WIDE[0], "gc_max": GC_WIDE[1]}
            out.append(tuple(gc))
    return out


def _gc_note(step_label: str) -> List[str]:
    if GC_STEP not in step_label:
        return []
    return [f"GC starterów {GC_WIDE[0]:.0f}–{GC_WIDE[1]:.0f} % (krok awaryjny; zwykle "
            f"{GC_RANGE[0]:.0f}–{GC_RANGE[1]:.0f} %) — transkrypt bogaty lub ubogi w GC w "
            "miejscu złącza; zakres mieści się w domyślnym zakresie Primer3 (20–80 %)"]


def _relax_steps(a) -> Tuple[dict, dict]:
    """Relaxation ONLY within the Primer3/Primer-BLAST defaults (Tm 57-63, Tm
    difference 3, GC 30-70 as the last step — _gc_steps) and a short qPCR
    amplicon (up to 200 bp)."""
    if getattr(a, "material", "standard") == "ffpe":
        # degraded RNA (FFPE): no stretching of the amplicon beyond the given maximum [24]
        amp_wide = {"amplicon_min": min(50, a.amplicon_min), "amplicon_max": a.amplicon_max}
    else:
        amp_wide = {"amplicon_min": min(60, a.amplicon_min),
                    "amplicon_max": max(200, a.amplicon_max)}
    tm_wide = {"tm_min": min(57.0, a.tm_min), "tm_max": max(63.0, a.tm_max),
               "tm_diff": max(3.0, a.tm_diff)}
    return amp_wide, tm_wide


def _with(a, ov: dict):
    a2 = copy.copy(a)
    for k, v in ov.items():
        setattr(a2, k, v)
    return a2


def struct_margin(p: PrimerPair) -> float:
    return max(p.end_dimer_tm, p.left_homodimer_tm, p.right_homodimer_tm,
               p.heterodimer_tm, p.left_hairpin_tm, p.right_hairpin_tm)


_JK_ORDER = {"EEJ": 0, "intron": 1, "brak": 2}


def _finalize(gene: GeneResult, pairs: List[PrimerPair], transcripts: List[Transcript],
              a, notes: List[str]) -> None:
    """Ranking -> off-target (BLAST) -> the final ranking -> the gene statistics.
    The ranking: the strategy criterion, gDNA protection (EEJ > intron > none),
    the LARGEST safety margin of the structures (the lowest Tm of dimers and
    hairpins in the reaction), the Primer3 penalty."""
    pairs.sort(key=lambda p: (not p.spec_ok, _JK_ORDER.get(p.junction_kind, 3),
                              not p.junction_unique, round(struct_margin(p) / 5),
                              p.penalty))
    pairs = pairs[:a.max_report]
    for i, p in enumerate(pairs):
        p.rank = i + 1
    if getattr(a, "intronless", False):
        for p in pairs:
            p.gdna_exempt = True
    if getattr(a, "dna_target", False):
        for p in pairs:
            p.dna_target = True
            p.gdna_status = "nie dotyczy (cel DNA)"
    _check_cancel(a)
    offtarget_check(pairs, gene, transcripts, a)
    _check_cancel(a)
    assay_checks(pairs, gene, transcripts, a)
    pairs.sort(key=lambda p: (not p.recommended, not p.spec_ok,
                              _JK_ORDER.get(p.junction_kind, 3),
                              p.offtarget_status.startswith("offtarget"),
                              p.gdna_status.startswith("gDNA"),
                              p.host_status.startswith("host"),
                              round(struct_margin(p) / 5), p.penalty))
    for i, p in enumerate(pairs):
        p.rank = i + 1
    gene.pairs = pairs
    gene.n_specific = sum(1 for p in pairs if p.spec_ok)
    gene.n_recommended = sum(1 for p in pairs if p.recommended)
    gene.status = "ok"
    if gene.region_label:
        notes.insert(0, f"region docelowy: {gene.region_label}")
    if gene.mode == "main" and gene.main_label in ("transcript variant 1",
                                                   "najdłuższy kodujący NM_",
                                                   "najdłuższy kodujący"):
        notes.insert(0, "wariant główny wybrany heurystycznie (brak MANE Select / RefSeq Select "
                        "dla tego genu lub organizmu) — sprawdź go albo wskaż akcesję ręcznie")
    if gene.mode == "main" and gene.main_accession.startswith(("XM_", "XR_")):
        notes.insert(0, "wariant główny jest transkryptem przewidywanym (XM_/XR_)")
    gene.note = "; ".join(notes)


def assay_checks(pairs: List[PrimerPair], gene: GeneResult, transcripts: List[Transcript],
                 a) -> None:
    """Whole-assay checks for the pairs in the report: the amplicon sequence, the
    amplicon structure at Ta [13], the approximate melting profile [18], SNPs
    [14]."""
    from gyracore_primer.engine import assay
    ref = next((t for t in transcripts if t.accession == gene.main_accession), None)
    for p in pairs:
        if ref is not None and not p.amplicon_seq and not p.user_pair:
            p.amplicon_seq = ref.sequence[p.left_start:p.right_start + 1]
        amp = p.amplicon_seq
        if not amp or getattr(a, "detection", "qpcr") == "gel":
            continue                 # conventional PCR: the product is judged on a gel
        try:
            st = assay.amplicon_structure(amp, p.left_len, p.right_len, a.lab_ta,
                                             a.lab_mv, a.lab_mg, a.lab_dntp)
            if st:
                p.amp_dg, p.amp_site_f, p.amp_site_r = st["dg"], st["site_paired_f"], \
                    st["site_paired_r"]
        except Exception as e:                               # noqa: BLE001
            log(f"    Struktura amplikonu: blad ({type(e).__name__})", "WARN")
        if getattr(a, "detection", "qpcr") == "dpcr":
            continue                 # digital PCR: an end-point reading, no melt curve
        mp = assay.melt_profile(amp)
        if mp:
            p.melt_gc_a, p.melt_gc_b, p.melt_delta = mp["gc_a"], mp["gc_b"], mp["domain_delta"]
        try:
            from gyracore_primer.engine import melt
            ms = melt.summary(amp, a.lab_mv, a.lab_mg, a.lab_dntp)
        except Exception as e:                               # noqa: BLE001
            ms = None
            log(f"    Krzywa topnienia: blad ({type(e).__name__})", "WARN")
        if ms:
            p.melt_tm, p.melt_peaks = ms["tm"], ms["peaks"]
            p.melt_curve, p.melt_map = ms["curve"], ms["map"]
    if getattr(a, "snp_check", True) and gene.symbol and pairs:
        log(f"  SNP (Ensembl/dbSNP, MAF >= {a.snp_maf:g}) dla {len(pairs)} par")
        assay.snp_check_pairs(pairs, gene.symbol, a.organism, a.snp_maf, log=log)
        for p in pairs:
            log(f"    [#{p.rank}] SNP: {p.snp_status}")
    else:
        for p in pairs:
            p.snp_status = "not_run"


def _filter_candidates(cands: List[PrimerPair], ref: Transcript, a, max3: int):
    n0 = len(cands)
    cands = evaluate_structures(cands, a, max3)
    n1 = len(cands)
    cands = template_accessibility(cands, ref, a)
    return cands, n0, n1


OLIGODT_WINDOW = 1500      # nt from the 3' end of the transcript (RT with oligo(dT)).
# [22, 23] justify the direction of the dependence (RT yield falls with the
# distance from the poly(A) tail); the figure 1500 itself is a program setting,
# not a value from the sources.


def exon_bounds(t: Transcript) -> List[Tuple[int, int]]:
    """The exons of a transcript as [(start, end)) 0-based, in order."""
    cuts = [0] + [j for j in t.exon_junctions if 0 < j < t.length] + [t.length]
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def resolve_region(t: Transcript, spec: Optional[str]) -> Optional[Tuple[int, int, str]]:
    """The target region on the reference transcript -> (start, end), a label.
    'ex3-5' / 'ex7' — exons; '500-900' — nt positions (1-based, inclusive);
    '3end' — the last OLIGODT_WINDOW nt (RT with oligo(dT))."""
    if not spec:
        return None
    if spec == "3end":
        lo = max(0, t.length - OLIGODT_WINDOW)
        return lo, t.length, f"ostatnie {t.length - lo} nt (RT z oligo(dT))"
    m = _REGION_RX.match(spec)
    if not m:
        raise ValueError(f"nieznany region: {spec}")
    if m.group(2):
        ex = exon_bounds(t)
        a_, b_ = int(m.group(2)), int(m.group(3) or m.group(2))
        a_, b_ = min(a_, b_), max(a_, b_)
        if a_ < 1 or b_ > len(ex):
            raise ValueError(f"region {spec}: {t.accession} ma {len(ex)} egzon(ów)")
        lab = f"egzon {a_}" if a_ == b_ else f"egzony {a_}–{b_}"
        return ex[a_ - 1][0], ex[b_ - 1][1], f"{lab} ({t.accession})"
    lo, hi = int(m.group(4)), int(m.group(5))
    lo, hi = min(lo, hi), max(lo, hi)
    if lo < 1 or hi > t.length:
        raise ValueError(f"region {spec}: poza transkryptem {t.accession} ({t.length} nt)")
    return lo - 1, hi, f"nt {lo}–{hi} ({t.accession})"


def _apply_region(gene: GeneResult, ref: Transcript, a):
    """(a z SEQUENCE_INCLUDED_REGION, (start, koniec)) albo (a, None)."""
    try:
        reg = resolve_region(ref, getattr(a, "region", None))
    except ValueError as e:
        gene.status = "blad"
        gene.note = f"Region docelowy: {e}"
        log(f"  {gene.note}", "WARN")
        return a, False
    if reg is None:
        return a, None
    lo, hi, lab = reg
    gene.region_label = lab
    log(f"  Region docelowy: {lab} — pozycje {lo + 1}–{hi}")
    return _with(a, {"included_region": [lo, hi - lo]}), (lo, hi)


def design_for_gene_main(gene: GeneResult, transcripts: List[Transcript],
                         forced_acc: Optional[str], a) -> None:
    """MAIN mode: the main variant only, a primer on an E-E junction is
    mandatory."""
    main_t, label = choose_main_transcript(transcripts, forced_acc)
    forced_missed = bool(forced_acc) and label != "wskazany ręcznie"
    gene.main_accession, gene.main_label = main_t.accession, label
    gene.main_description, gene.main_length = main_t.description, main_t.length
    gene.n_junctions = len(main_t.exon_junctions)
    log(f"  Wariant glowny: {main_t.accession} ({label}), {main_t.length} nt, "
        f"{gene.n_junctions} zlacz E-E")

    a, reg = _apply_region(gene, main_t, a)
    if reg is False:
        return

    if not main_t.exon_junctions and (getattr(a, "intronless", False)
                                      or not any(t.exon_junctions for t in transcripts)):
        _design_main_no_junction(gene, main_t, transcripts, a, reg)
        return

    if not main_t.exon_junctions:
        gene.status = "brak_zlacz"
        gene.note = ("Wariant główny nie ma złączy ekson–ekson (gen jednoegzonowy lub brak "
                     "anotacji egzonów). Startery na złączu są niemożliwe — ta strategia nie "
                     "projektuje par bez złącza (użyj strategii pan-izoformowej).")
        log(f"  {gene.note}", "WARN")
        return

    pool = [main_t] + [t for t in transcripts if t.accession != main_t.accession
                       and not (a.ignore_predicted and t.is_predicted)]
    others = pool[1:]
    unique = find_unique_junctions(main_t, others, a.unique_flank)
    gene.n_unique_junctions = len(unique)
    gene.target_accessions = [main_t.accession]
    gene.n_targets = 1
    log(f"  Zlacza unikalne dla wariantu glownego: {len(unique)}/{gene.n_junctions} "
        f"(wzgledem {len(others)} wariantow)")

    if reg:
        unique = [j for j in unique if reg[0] < j < reg[1]]
    amp_wide, tm_wide = _relax_steps(a)
    aw = f"amplikon {amp_wide['amplicon_min']}–{amp_wide['amplicon_max']}"
    steps: List[Tuple[str, List[int], dict]] = []
    if unique:
        steps += [("złącza unikalne", unique, {}),
                  (f"złącza unikalne, {aw}", unique, amp_wide),
                  (f"złącza unikalne, {aw}, Tm 57–63", unique,
                   {**amp_wide, **tm_wide})]
    all_j = [j for j in main_t.exon_junctions if not reg or reg[0] < j < reg[1]]
    if all_j and set(all_j) != set(unique):
        steps += [("wszystkie złącza", all_j, {}),
                  (f"wszystkie złącza, {aw}", all_j, amp_wide),
                  (f"wszystkie złącza, {aw}, Tm 57–63", all_j,
                   {**amp_wide, **tm_wide})]
    steps = _gc_steps(steps)

    finder = SiteFinder(pool, a)
    max3_levels = [a.max_3prime_pairs] + (
        [3] if (a.allow_relax_3p and a.max_3prime_pairs < 3) else [])
    chosen = fallback = None
    eff_max3 = a.max_3prime_pairs
    for max3 in max3_levels:
        for label_s, juncs, ov in steps:
            _check_cancel(a)
            cands = design_pairs(main_t, juncs, _with(a, ov), label_s, mode="main")
            n_raw = len(cands)
            cands = annotate_eej(cands, main_t, unique, a)
            n_eej = len(cands)
            cands, _, n_str = _filter_candidates(cands, main_t, a, max3)
            if cands:
                classify_variant_specificity(cands, finder, pool, main_t.accession, a)
            n_spec = sum(1 for p in cands if p.main_specific)
            log(f"    [{label_s}; koniec 3' <= {max3}] Primer3: {n_raw} -> EEJ: {n_eej} -> "
                f"struktury: {n_str} -> matryca: {len(cands)} -> "
                f"tylko wariant glowny: {n_spec}")
            if a.require_main_specific:
                cands = [p for p in cands if p.main_specific]
            if not cands:
                continue
            if n_spec:
                chosen = (label_s, cands)
                break
            if fallback is None:
                fallback = (label_s, cands)
        if chosen or fallback:
            eff_max3 = max3
            break

    pick = chosen or fallback
    if pick is None:
        gene.status = "brak_par"
        gene.note = ("Brak par ze starterem na złączu E-E spełniających kryteria "
                     f"profilu „{a.profile}” (złącze wg Primer-BLAST, struktury w warunkach "
                     "reakcji, reguła końca 3′, dostępność matrycy)"
                     + (" oraz specyficzności dla wariantu głównego"
                        if a.require_main_specific else "")
                     + ". Rozważ większą liczbę kandydatów; profil „standard” "
                     "zwiększa ryzyko dimerów w praktyce.")
        if reg:
            gene.note += f" Region docelowy: {gene.region_label}."
        log(f"  {gene.note}", "WARN")
        return

    step_label, pairs = pick
    notes = []
    if forced_missed:
        # without this note the result would concern a different variant from the one
        # the user typed
        notes.append(f"wskazany wariant {forced_acc} nie należy do tego genu — "
                     f"wariant główny wybrany automatycznie: {main_t.accession} ({label})")
    if step_label not in ("złącza unikalne", "wszystkie złącza"):
        notes.append(f"użyto kroku luzowania: {step_label}")
    notes += _gc_note(step_label)
    if eff_max3 != a.max_3prime_pairs:
        notes.append(f"reguła końca 3′ poluzowana do ≤ {eff_max3} (profil standard)")
    if not unique:
        notes.append("wariant główny nie ma złącza E-E unikalnego względem innych wariantów")
    if chosen is None:
        notes.append("BRAK pary specyficznej wyłącznie dla wariantu głównego — pokazane pary "
                     "(ze starterem na złączu E-E) dają produkt także na innych wariantach")
    gene.eff_max3 = eff_max3
    _finalize(gene, pairs, transcripts, a, notes)


def _design_main_no_junction(gene: GeneResult, main_t: Transcript,
                             transcripts: List[Transcript], a, reg) -> None:
    """The main variant when there are no junctions and cannot be: intronless
    genes (bacteria, archaea, most viruses) or a transcriptome with no exon
    structure. A pair anywhere on the transcript, specific for the main variant
    (the Primer-BLAST rule), with the full checks of structures, off-target,
    gDNA and the host."""
    intronless = bool(getattr(a, "intronless", False))
    pool = [main_t] + [t for t in transcripts if t.accession != main_t.accession
                       and not (a.ignore_predicted and t.is_predicted)]
    gene.target_accessions = [main_t.accession]
    gene.n_targets = 1
    amp_wide, tm_wide = _relax_steps(a)
    aw = f"amplikon {amp_wide['amplicon_min']}–{amp_wide['amplicon_max']}"
    steps = _gc_steps([("bez złącza", {}), (f"bez złącza, {aw}", amp_wide),
                       (f"bez złącza, {aw}, Tm 57–63", {**amp_wide, **tm_wide})])
    finder = SiteFinder(pool, a)
    max3_levels = [a.max_3prime_pairs] + (
        [3] if (a.allow_relax_3p and a.max_3prime_pairs < 3) else [])
    chosen = fallback = None
    eff_max3 = a.max_3prime_pairs
    for max3 in max3_levels:
        for label_s, ov in steps:
            _check_cancel(a)
            cands = design_pairs(main_t, None, _with(a, ov), label_s, mode="main")
            n_raw = len(cands)
            cands = annotate_intron_spanning(cands, main_t, [], require=False)
            cands, _, n_str = _filter_candidates(cands, main_t, a, max3)
            if cands:
                classify_variant_specificity(cands, finder, pool, main_t.accession, a)
            n_spec = sum(1 for p in cands if p.main_specific)
            log(f"    [{label_s}; koniec 3' <= {max3}] Primer3: {n_raw} -> struktury: {n_str}"
                f" -> matryca: {len(cands)} -> tylko wariant glowny: {n_spec}")
            if a.require_main_specific:
                cands = [p for p in cands if p.main_specific]
            if not cands:
                continue
            if n_spec:
                chosen = (label_s, cands)
                break
            if fallback is None:
                fallback = (label_s, cands)
        if chosen or fallback:
            eff_max3 = max3
            break
    pick = chosen or fallback
    if pick is None:
        gene.status = "brak_par"
        gene.note = (f"Brak par spełniających kryteria profilu „{a.profile}” (struktury "
                     "w warunkach reakcji, reguła końca 3′, dostępność matrycy).")
        if reg:
            gene.note += f" Region docelowy: {gene.region_label}."
        log(f"  {gene.note}", "WARN")
        return
    step_label, pairs = pick
    notes = []
    if getattr(a, "dna_target", False):
        pass                                   # cel DNA — opis w notatce genu
    elif intronless:
        notes.append("cel bez intronów (bakterie, archeony, większość wirusów): starter na "
                     "złączu niemożliwy — obowiązkowo DNaza i kontrola −RT")
    else:
        notes.append("brak struktury egzonów (transkryptom bez genomu) — pary bez ochrony "
                     "przed gDNA; obowiązkowo DNaza i kontrola −RT")
    if step_label != "bez złącza":
        notes.append(f"użyto kroku luzowania: {step_label}")
    notes += _gc_note(step_label)
    if eff_max3 != a.max_3prime_pairs:
        notes.append(f"reguła końca 3′ poluzowana do ≤ {eff_max3} (profil standard)")
    if chosen is None:
        notes.append("BRAK pary specyficznej wyłącznie dla wariantu głównego — pokazane pary "
                     "dają produkt także na innych wariantach")
    gene.eff_max3 = eff_max3
    _finalize(gene, pairs, transcripts, a, notes)


def design_for_gene_pan(gene: GeneResult, transcripts: List[Transcript],
                        forced_acc: Optional[str], a) -> None:
    """PAN mode (version 1, revised): a product of the same length on EVERY
    coding target variant (the total expression of the gene).
    Changes against v1: (1) the shared regions are computed from sequence
    IDENTITY (v1 only checked for the absence of gaps in an MSA), (2)
    verification by the Primer-BLAST rule with the product size (v1: an exact
    find() of the first occurrence), (3) no web Primer-BLAST, (4) structures in
    reaction conditions (v1: Mg2+ = 0), (5) the 3' end rule is not relaxed to 4,
    (6) gDNA protection after MIQE: EEJ > primers in different exons > none
    (with a warning)."""
    ref, label = choose_main_transcript(transcripts, forced_acc)
    gene.main_accession, gene.main_label = ref.accession, label
    gene.main_description, gene.main_length = ref.description, ref.length
    gene.n_junctions = len(ref.exon_junctions)

    targets = [t for t in transcripts if t.is_coding and not t.is_nmd
               and not (a.ignore_predicted and t.is_predicted)]
    if ref.accession not in {t.accession for t in targets}:
        targets.insert(0, ref)
    targets = [ref] + [t for t in targets if t.accession != ref.accession]
    others_t = targets[1:]
    gene.target_accessions = [t.accession for t in targets]
    gene.n_targets = len(targets)
    pool = targets + [t for t in transcripts
                      if t.accession not in set(gene.target_accessions)
                      and not (a.ignore_predicted and t.is_predicted)]
    log(f"  Referencja: {ref.accession} ({label}); warianty docelowe (kodujace, nie-NMD): "
        f"{len(targets)}")

    a, reg = _apply_region(gene, ref, a)
    if reg is False:
        return
    a = _with(a, {"included_region": None})       # pan mode: the region from the shared blocks
    blocks = common_regions(ref, others_t, a.common_kmer, a.amplicon_min)
    if not blocks and a.amplicon_min > 60:
        blocks = common_regions(ref, others_t, a.common_kmer, 60)
    if reg:
        blocks = [(max(s0, reg[0]), min(e0, reg[1])) for s0, e0 in blocks]
        blocks = [(s0, e0) for s0, e0 in blocks if e0 - s0 >= min(60, a.amplicon_min)]
    gene.common_nt = sum(e - s for s, e in blocks)
    cj = common_junctions(ref, others_t, a.unique_flank, blocks)
    if reg:
        cj = [j for j in cj if reg[0] < j < reg[1]]
    gene.n_common_junctions = len(cj)
    gene.n_unique_junctions = 0
    log(f"  Regiony wspolne: {len(blocks)} blokow / {gene.common_nt} nt; "
        f"zlacza wspolne: {len(cj)}/{gene.n_junctions}")
    if not blocks:
        gene.status = "brak_par"
        gene.note = ("Warianty docelowe nie mają wspólnego regionu wystarczającego na "
                     "amplikon — para pan-izoformowa nie istnieje. Rozważ pominięcie wariantów "
                     "przewidywanych (XM_/XR_) lub osobne pary dla grup wariantów.")
        if reg:
            gene.note = ("W regionie docelowym (" + gene.region_label + ") warianty docelowe "
                         "nie mają wspólnego odcinka wystarczającego na amplikon.")
        log(f"  {gene.note}", "WARN")
        return
    ok = [[s, e - s, s, e - s] for s, e in blocks]

    amp_wide, tm_wide = _relax_steps(a)
    aw = f"amplikon {amp_wide['amplicon_min']}–{amp_wide['amplicon_max']}"
    steps = []
    for kind, juncs in (("EEJ", cj), ("intron", None), ("brak", None)):
        if kind == "EEJ" and not cj:
            continue
        if kind == "intron" and not cj:
            continue
        if kind == "brak" and not a.pan_allow_no_junction:
            continue
        nm = {"EEJ": "starter na wspólnym złączu",
              "intron": "startery w różnych egzonach",
              "brak": "bez złącza (ryzyko gDNA)"}[kind]
        steps += _gc_steps([(nm, kind, juncs, {}),
                            (nm + f", {aw}", kind, juncs, amp_wide),
                            (nm + f", {aw}, Tm 57–63", kind, juncs,
                             {**amp_wide, **tm_wide})])

    finder = SiteFinder(pool, a)
    max3_levels = [a.max_3prime_pairs] + (
        [3] if (a.allow_relax_3p and a.max_3prime_pairs < 3) else [])
    chosen = fallback = None
    eff_max3 = a.max_3prime_pairs
    for max3 in max3_levels:
        for label_s, kind, juncs, ov in steps:
            _check_cancel(a)
            a2 = _with(a, ov)
            cands = design_pairs(ref, juncs if kind == "EEJ" else None, a2,
                                 label_s, ok_regions=ok, mode="pan")
            n_raw = len(cands)
            if kind == "EEJ":
                cands = annotate_eej(cands, ref, [], a, allowed=cj)
            else:
                cands = annotate_intron_spanning(cands, ref, cj, require=(kind == "intron"))
            n_j = len(cands)
            cands, _, n_str = _filter_candidates(cands, ref, a, max3)
            if cands:
                classify_pan_isoform(cands, finder, pool, gene.target_accessions, a)
            n_pan = sum(1 for p in cands if p.pan_isoform)
            log(f"    [{label_s}; koniec 3' <= {max3}] Primer3: {n_raw} -> ochrona gDNA: "
                f"{n_j} -> struktury: {n_str} -> matryca: {len(cands)} -> "
                f"wszystkie warianty: {n_pan}")
            if a.require_main_specific:      # in pan mode: require pan-isoform behaviour
                cands = [p for p in cands if p.pan_isoform]
            if not cands:
                continue
            if n_pan:
                chosen = (label_s, kind, cands)
                break
            if fallback is None:
                fallback = (label_s, kind, cands)
        if chosen or fallback:
            eff_max3 = max3
            break

    pick = chosen or fallback
    if pick is None:
        gene.status = "brak_par"
        gene.note = (f"Brak par w regionach wspólnych spełniających kryteria profilu "
                     f"„{a.profile}”. Rozważ większą liczbę kandydatów lub pominięcie "
                     f"wariantów przewidywanych.")
        log(f"  {gene.note}", "WARN")
        return
    step_label, kind, pairs = pick
    notes = []
    if not step_label.endswith(("złączu", "egzonach", "gDNA)")):
        notes.append(f"użyto kroku luzowania: {step_label}")
    notes += _gc_note(step_label)
    if kind == "intron":
        notes.append("brak pary ze starterem na wspólnym złączu — startery w różnych "
                     "egzonach (produkt z gDNA dłuższy o intron; sprawdź długość intronu "
                     "lub użyj bazy genomowej)")
    if kind == "brak" and not getattr(a, "intronless", False):
        notes.append("UWAGA: oba startery w jednym egzonie — brak ochrony przed gDNA; "
                     "obowiązkowo DNaza i kontrola −RT [5]")
    if eff_max3 != a.max_3prime_pairs:
        notes.append(f"reguła końca 3′ poluzowana do ≤ {eff_max3} (profil standard)")
    if chosen is None:
        notes.append("BRAK pary obejmującej wszystkie warianty docelowe — pokazane pary "
                     "pomijają część wariantów (kolumna „Kryterium strategii”)")
    gene.eff_max3 = eff_max3
    _finalize(gene, pairs, transcripts, a, notes)


# ══════════════════════════════════════════════════════════════════════════════
#  CHECKING YOUR OWN PRIMERS (Primer3 check_primers [1] + Primer-BLAST [2])
# ══════════════════════════════════════════════════════════════════════════════
_P3_PROBLEMS = {
    "Temperature too low": "Tm za niska",
    "Temperature too high": "Tm za wysoka",
    "GC content too low": "za mało GC",
    "GC content too high": "za dużo GC",
    "GC clamp failed": "brak G/C na końcu 3′ (GC clamp)",
    "Too many GCs at 3' end": "za dużo G/C w ostatnich 5 nt końca 3′",
    "Hairpin stability too high": "spinka",
    "Similarity to non template sequence too high": "podobieństwo do innej sekwencji",
    "Too many poly-X": "powtórzenie jednego nukleotydu",
    "Length is too short": "starter za krótki",
    "Length is too long": "starter za długi",
    "Self-complementarity too high": "samokomplementarność",
    "3' self-complementarity too high": "samokomplementarność końca 3′",
    "End stability too high": "zbyt stabilny koniec 3′",
    "Similarity to self too high": "samokomplementarność (dimer)",
    "Similary to 3' end of self too high": "samokomplementarność końca 3′ (dimer 3′)",
    "Similarity to 3' end of self too high": "samokomplementarność końca 3′ (dimer 3′)",
    "No 3' GC clamp": "brak G/C na końcu 3′",
    "Contains too-long poly nucleotide tract": "zbyt długie powtórzenie jednego nukleotydu",
    "Too many Ns": "niedozwolone znaki (N)",
    "Template mispriming too high": "wiązanie w innym miejscu matrycy",
}


def _p3_problems(raw) -> List[str]:
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    out = []
    for part in str(raw or "").split(";"):
        t = part.strip()
        if t:
            out.append(_P3_PROBLEMS.get(t, t))
    return out


def _locate_pair(F: str, R: str, transcripts: List[Transcript], prefer: List[str],
                 finder: "SiteFinder", a) -> Optional[Tuple[Transcript, int, int, bool]]:
    """The place of a pair's amplicon: (transcript, F start, R end inclusive,
    exact). First an exact match on the transcripts in the order of `prefer`,
    then binding by the Primer-BLAST rule (with mismatches)."""
    rc_r = revcomp(R)
    order = sorted(transcripts, key=lambda t: (t.accession not in prefer,
                                               prefer.index(t.accession)
                                               if t.accession in prefer else 0))
    for t in order:
        i = t.sequence.find(F)
        j = t.sequence.find(rc_r, max(0, i))
        if i >= 0 and j > i and j + len(R) - i <= a.max_target_size:
            return t, i, j + len(R) - 1, True
    for t in order:
        if t.accession not in finder.arr:
            continue
        sites = ([("F",) + x for x in finder.sites(t.accession, F)]
                 + [("R",) + x for x in finder.sites(t.accession, R)])
        fp = [lo for lab, o, lo, hi in sites if lab == "F" and o == "+"]
        rm = [hi for lab, o, lo, hi in sites if lab == "R" and o == "-"]
        best = None
        for lo in fp:
            for hi in rm:
                if hi > lo and hi - lo + 1 <= a.max_target_size:
                    if best is None or hi - lo < best[1] - best[0]:
                        best = (lo, hi)
        if best:
            return t, best[0], best[1], False
    return None


def check_pairs_for_gene(gene: GeneResult, transcripts: List[Transcript],
                         forced_acc: Optional[str], user_pairs: List[dict], a) -> None:
    """Pairs given by the user, judged like designed pairs: Primer3
    (check_primers: Tm, GC, the 3' end, hairpins, dimers), the position on the
    variants and the junction/intron (gDNA protection), structures in reaction
    conditions, template accessibility, the strategy criterion (the
    Primer-BLAST rule), off-target and gDNA (BLAST), SNPs, the amplicon and the
    melt curve."""
    gene.mode = a.mode
    gene.checked = True
    ref, label = choose_main_transcript(transcripts, forced_acc)
    gene.main_accession, gene.main_label = ref.accession, label
    gene.main_description, gene.main_length = ref.description, ref.length
    gene.n_junctions = len(ref.exon_junctions)
    log(f"  Sprawdzanie {len(user_pairs)} par(y) uzytkownika; referencja: {ref.accession} "
        f"({label})")
    usable = [t for t in transcripts if not (a.ignore_predicted and t.is_predicted)]
    if ref not in usable:
        usable.insert(0, ref)
    if a.mode == "pan":
        targets = [t for t in usable if t.is_coding and not t.is_nmd]
        if ref.accession not in {t.accession for t in targets}:
            targets.insert(0, ref)
        targets = [ref] + [t for t in targets if t.accession != ref.accession]
        gene.target_accessions = [t.accession for t in targets]
        gene.n_targets = len(targets)
        pool = targets + [t for t in usable if t.accession not in set(gene.target_accessions)]
        cj = common_junctions(ref, targets[1:], a.unique_flank,
                              [(0, ref.length)]) if len(targets) > 1 else list(ref.exon_junctions)
        unique: List[int] = []
    else:
        pool = [ref] + [t for t in usable if t.accession != ref.accession]
        unique = find_unique_junctions(ref, pool[1:], a.unique_flank)
        gene.target_accessions = [ref.accession]
        gene.n_targets = 1
        cj = list(ref.exon_junctions)
    gene.n_unique_junctions = len(unique)
    gene.n_common_junctions = len(cj) if a.mode == "pan" else 0
    finder = SiteFinder(pool, a)
    by_acc = {t.accession: t for t in transcripts}
    lax = _with(a, {"max_hairpin_tm": 999.0, "max_dimer_tm": 999.0, "max_end_dimer_tm": 999.0,
                    "max_poly_x": 99, "max_dinuc_repeats": 99, "max_site_pair_prob": 0.999})
    pairs: List[PrimerPair] = []
    for k, up in enumerate(user_pairs, start=1):
        _check_cancel(a)
        F, R, P = up["F"].upper(), up["R"].upper(), (up.get("P") or "").upper()
        name = up.get("name") or f"{gene.query} #{k}"
        notes: List[str] = []        # they block a recommendation
        warns: List[str] = []        # warnings (they do not block)
        info: List[str] = []
        loc = _locate_pair(F, R, pool, [ref.accession], finder, a)
        if loc is None:
            loc2 = _locate_pair(R, F, pool, [ref.accession], finder, a)
            if loc2 is not None:
                F, R = R, F
                loc = loc2
                info.append("zamieniono kolejność: podany „forward” jest starterem reverse")
        if loc is None:
            t, lo, hi, exact = ref, -1, -1, False
            notes.append("para nie daje produktu na żadnym wariancie genu (sprawdź sekwencje, "
                         "orientację i gen)")
        else:
            t, lo, hi, exact = loc
            if t.accession != ref.accession:
                notes.append(f"brak produktu na referencji {ref.accession} — położenie "
                             f"podane na {t.accession}")
            if not exact:
                notes.append("startery nie pasują dokładnie do sekwencji (niedopasowania) — "
                             "położenie wg reguły wiązania Primer-BLAST")
        size = hi - lo + 1 if lo >= 0 else 0
        p = PrimerPair(rank=k, left_seq=F, right_seq=R, left_start=max(lo, 0), left_len=len(F),
                       right_start=max(hi, 0), right_len=len(R), left_tm=0.0, right_tm=0.0,
                       left_gc=round(100.0 * sum(c in "GC" for c in F) / len(F), 1),
                       right_gc=round(100.0 * sum(c in "GC" for c in R) / len(R), 1),
                       product_size=size, penalty=0.0, design_step="para użytkownika",
                       mode=a.mode, user_pair=True, user_name=name, template_acc=t.accession)
        # Primer3: judged by the same criteria as in design
        g = _global_args(a)
        for kk in ("PRIMER_MIN_5_PRIME_OVERLAP_OF_JUNCTION",
                   "PRIMER_MIN_3_PRIME_OVERLAP_OF_JUNCTION"):
            g.pop(kk, None)
        g.update({"PRIMER_TASK": "check_primers", "PRIMER_PICK_ANYWAY": 1,
                  "PRIMER_NUM_RETURN": 1,
                  "PRIMER_PRODUCT_SIZE_RANGE": [[40, max(a.max_target_size, size + 1)]]})
        sq = {"SEQUENCE_ID": name, "SEQUENCE_PRIMER": F, "SEQUENCE_PRIMER_REVCOMP": R}
        if P:
            g.update(_probe_args(a))
            g["PRIMER_INTERNAL_MUST_MATCH_FIVE_PRIME"] = "nnnnn"
            sq["SEQUENCE_INTERNAL_OLIGO"] = P
        if exact:
            sq["SEQUENCE_TEMPLATE"] = t.sequence
        try:
            r3 = primer3.bindings.design_primers(sq, g)
            if r3.get("PRIMER_PAIR_NUM_RETURNED", 0):
                p.left_tm = round(r3["PRIMER_LEFT_0_TM"], 2)
                p.right_tm = round(r3["PRIMER_RIGHT_0_TM"], 2)
                p.penalty = round(r3.get("PRIMER_PAIR_0_PENALTY", 0.0), 3)
                p.product_tm = round(r3.get("PRIMER_PAIR_0_PRODUCT_TM", 0.0), 1)
            for lab_, key in (("F", "PRIMER_LEFT_0_PROBLEMS"), ("R", "PRIMER_RIGHT_0_PROBLEMS"),
                              ("sonda", "PRIMER_INTERNAL_0_PROBLEMS")):
                for pr in _p3_problems(r3.get(key)):
                    warns.append(f"{lab_}: {pr} (Primer3)")
        except Exception as e:                               # noqa: BLE001
            log(f"    Primer3 (sprawdzenie) blad: {type(e).__name__}: {e}", "WARN")
        if not p.left_tm:
            tmf = _thermo_funcs()[4]
            kw = dict(mv_conc=a.mv, dv_conc=a.dv, dntp_conc=a.dntp, dna_conc=a.dna_conc)
            p.left_tm, p.right_tm = round(tmf(F, **kw), 2), round(tmf(R, **kw), 2)
        if abs(p.left_tm - p.right_tm) > a.tm_diff:
            warns.append(f"różnica Tm F/R {abs(p.left_tm - p.right_tm):.1f} °C "
                         f"(> {a.tm_diff:g} °C)")
        if size and not (a.amplicon_min <= size <= a.amplicon_max):
            warns.append(f"amplikon {size} bp poza zakresem {a.amplicon_min}–{a.amplicon_max} bp")
        if size and size < SHORT_AMPLICON and getattr(a, "material", "standard") != "ffpe":
            warns.append(f"krótki amplikon {size} bp (< {SHORT_AMPLICON} bp) — w benchmarku "
                         "PrimerBank produkty < 100 bp częściej nie były oczekiwanym genem; "
                         "potwierdź produkt (sekwencjonowanie)")
        if P:
            p.probe_seq, p.probe_len = P, len(P)
            p.probe_type = (getattr(a, "probe_type", "standard")
                            if getattr(a, "probe_type", "standard") in PROBE_TYPES else "standard")
            amp = t.sequence[lo:hi + 1] if lo >= 0 else ""
            pos = amp.find(P) if amp else -1
            if pos < 0 and amp:
                pos = amp.find(revcomp(P))
            p.probe_start = lo + pos if pos >= 0 else -1
            if amp and pos < 0:
                notes.append("sonda nie leży w amplikonie (brak dokładnego dopasowania)")
            p.probe_gc = round(100.0 * sum(c in "GC" for c in P) / len(P), 1)
            try:
                tmf = _thermo_funcs()[4]
                p.probe_tm = round(tmf(P, mv_conc=a.mv, dv_conc=a.dv, dntp_conc=a.dntp,
                                       dna_conc=250.0), 1)
            except Exception as e:                           # noqa: BLE001
                # Without the probe Tm there is no way to check whether it is 5-10 °C above
                # the primers — the user has to know that, rather than see 0 °C.
                p.probe_tm = 0.0
                warns.append(f"sonda: nie policzyłam Tm ({e})")
            if P.startswith("G"):
                warns.append("sonda: G na końcu 5′ (wygasza fluorofor)")
        # gDNA protection (on a transcript with a position) — not for a DNA target
        if lo >= 0:
            src = by_acc.get(t.accession, t)
            # gDNA protection does not depend on whether the junction is shared/unique
            if getattr(a, "dna_target", False):
                p.junction_kind = "brak"
            elif annotate_eej([p], src, unique if src is ref else [], a,
                            allowed=list(src.exon_junctions)):
                pass
            else:
                annotate_intron_spanning([p], src, list(src.exon_junctions), require=False)
                if p.junction_kind == "brak":
                    notes.append("oba startery w jednym egzonie — brak ochrony przed gDNA "
                                 "(obowiązkowo DNaza i kontrola −RT)")
            # structures and template accessibility (judged without rejecting)
            evaluate_structures([p], lax, 99)
            template_accessibility([p], src, lax)
            amp_seq = src.sequence[lo:hi + 1]
            p.amplicon_seq = amp_seq
        else:
            p.junction_kind = "brak"
            evaluate_structures([p], lax, 99)
        # the profile thresholds — as warnings
        if max(p.left_hairpin_tm, p.right_hairpin_tm) > a.max_hairpin_tm:
            warns.append(f"spinka {max(p.left_hairpin_tm, p.right_hairpin_tm):.0f} °C "
                         f"(> {a.max_hairpin_tm:g} °C, profil „{a.profile}”)")
        if max(p.left_homodimer_tm, p.right_homodimer_tm, p.heterodimer_tm) > a.max_dimer_tm:
            warns.append(f"dimer {max(p.left_homodimer_tm, p.right_homodimer_tm, p.heterodimer_tm):.0f} °C "
                         f"(> {a.max_dimer_tm:g} °C)")
        if p.end_dimer_tm > a.max_end_dimer_tm:
            warns.append(f"dimer końca 3′ {p.end_dimer_detail} {p.end_dimer_tm:.0f} °C "
                         f"(> {a.max_end_dimer_tm:g} °C)")
        if p.probe_seq and p.probe_dimer_tm > a.max_dimer_tm:
            warns.append(f"dimer sonda–starter {p.probe_dimer_tm:.0f} °C "
                         f"(> {a.max_dimer_tm:g} °C)")
        if p.probe_seq and p.probe_end_dimer_tm > a.max_end_dimer_tm:
            warns.append(f"koniec 3′ startera na sondzie {p.probe_end_dimer_tm:.0f} °C "
                         f"(> {a.max_end_dimer_tm:g} °C)")
        m3 = max(p.homodimer3_left, p.homodimer3_right, p.heterodimer3)
        if m3 > a.max_3prime_pairs:
            warns.append(f"parowanie końców 3′ {m3} nt (> {a.max_3prime_pairs})")
        for lab_, sq_ in (("F", F), ("R", R)):
            mono, di = max_repeat_units(sq_)
            if mono > a.max_poly_x:
                warns.append(f"{lab_}: powtórzenie jednego nukleotydu ×{mono}")
            if di > a.max_dinuc_repeats:
                warns.append(f"{lab_}: powtórzenie dinukleotydu ×{di}")
        sp = max(p.site_pair_prob_f or 0, p.site_pair_prob_r or 0)
        if sp > a.max_site_pair_prob:
            warns.append(f"miejsce wiązania w strukturze matrycy (P = {sp:.2f})")
        if getattr(a, "intronless", False):
            p.gdna_exempt = True
        if getattr(a, "dna_target", False):
            p.dna_target = True
            p.gdna_status = "nie dotyczy (cel DNA)"
            notes = [x for x in notes if not x.startswith("oba startery w jednym egzonie")]
        p.user_notes = list(dict.fromkeys(notes))
        p.user_warnings = list(dict.fromkeys(warns))
        p.user_info = info
        p.structure_note = "; ".join(p.user_notes + p.user_warnings) or "OK"
        pairs.append(p)
    # the strategy criterion (the Primer-BLAST rule, all variants)
    for p in pairs:
        if p.template_acc == ref.accession and p.product_size:
            if a.mode == "pan":
                classify_pan_isoform([p], finder, pool, gene.target_accessions, a)
            else:
                classify_variant_specificity([p], finder, pool, ref.accession, a)
        else:
            vp = {}
            for t2 in pool:
                st = ([("F",) + x for x in finder.sites(t2.accession, p.left_seq)]
                      + [("R",) + x for x in finder.sites(t2.accession, p.right_seq)])
                prods = products_from_sites(st, a.max_target_size)
                if prods:
                    vp[t2.accession] = [f"{s_} bp {k_}" for s_, k_ in prods]
            p.variant_products = vp
            if a.mode == "pan":
                p.covered_variants = [x for x in gene.target_accessions if x in vp]
                p.missed_variants = [x for x in gene.target_accessions if x not in vp]
    log("    " + " | ".join(f"{p.user_name}: {p.product_size or '—'} bp, "
                            f"{p.junction_kind}, uwagi: {len(p.user_notes)}, "
                            f"ostrzeżenia: {len(p.user_warnings)}" for p in pairs))
    # off-target, gDNA, SNPs, the amplicon — as for designed pairs
    _check_cancel(a)
    offtarget_check(pairs, gene, transcripts, a)
    _check_cancel(a)
    assay_checks(pairs, gene, transcripts, a)
    for i, p in enumerate(pairs):
        p.rank = i + 1
    gene.pairs = pairs
    gene.n_specific = sum(1 for p in pairs if p.spec_ok)
    gene.n_recommended = sum(1 for p in pairs if p.recommended)
    gene.status = "ok"
    gene.note = ("Sprawdzenie par podanych przez użytkownika (program ich nie projektował). "
                 "Uwagi do każdej pary — w karcie pary.")


def _design_mode(gene: GeneResult, transcripts: List[Transcript],
                 forced_acc: Optional[str], a) -> None:
    if a.mode == "pan":
        design_for_gene_pan(gene, transcripts, forced_acc, a)
    else:
        design_for_gene_main(gene, transcripts, forced_acc, a)


def design_for_gene(gene: GeneResult, transcripts: List[Transcript],
                    forced_acc: Optional[str], a) -> None:
    gene.mode = a.mode
    pref = (getattr(a, "material", "standard") == "oligodt"
            and not getattr(a, "region", None))
    if not pref:
        _design_mode(gene, transcripts, forced_acc, a)
        return
    # RT with oligo(dT): the reverse transcription yield falls with the distance from
    # ogona poly(A) [22, 23] — najpierw amplikon w ostatnich OLIGODT_WINDOW nt
    _design_mode(gene, transcripts, forced_acc, _with(a, {"region": "3end"}))
    if gene.status == "ok" and gene.n_specific:
        return
    log(f"  Brak pary spelniajacej kryterium w ostatnich {OLIGODT_WINDOW} nt — "
        f"projektuje na calym transkrypcie", "WARN")
    first_note = gene.note
    for k in ("pairs", "n_specific", "n_recommended", "status", "note", "region_label"):
        setattr(gene, k, getattr(GeneResult(query=gene.query), k))
    _design_mode(gene, transcripts, forced_acc, a)
    extra = (f"RT z oligo(dT): brak pary spełniającej kryterium w ostatnich {OLIGODT_WINDOW} nt "
             f"transkryptu — pary z całego transkryptu; przy RT z oligo(dT) rozważ "
             f"starter losowy lub mieszaninę starterów")
    gene.note = "; ".join(x for x in (extra, gene.note) if x)
    del first_note


def process_gene(query: str, forced_acc: Optional[str], a, results_dir: str,
                 opts: Optional[dict] = None) -> GeneResult:
    opts = opts or {}
    log("─" * 70)
    log(f"GEN: {query}" + (f"  (wariant glowny wskazany: {forced_acc})" if forced_acc else ""))
    gene = GeneResult(query=query, symbol=query, mode=a.mode)
    if opts.get("region"):
        a = _with(a, {"region": opts["region"]})
        log(f"  Region docelowy: {opts['region']}")
    _check_cancel(a)

    transcripts: List[Transcript] = []
    if opts.get("dna"):
        # a DNA target (a genome region): coordinates → a sequence from the genome
        # database; design
        # anywhere in the region, specificity against the genome (places other than its own)
        from gyracore_primer.assays import dna
        a = _with(a, {"dna_target": True, "dna_locus": None})
        if opts.get("locus"):
            sid, st, en = opts["locus"]
            if not a.blast_genome_db:
                gene.status = "brak_sekwencji"
                gene.note = ("współrzędne wymagają pobranego genomu (baza BLAST genomu; „Dane "
                             "i bazy” → „Pobierz też genom”) — albo wklej sekwencję regionu "
                             "(FASTA)")
                log(gene.note, "WARN")
                _write_min_json(gene, results_dir, a)
                return gene
            try:
                acc, sq = dna.fetch_locus(a.blast_genome_db, sid, int(st), int(en),
                                             dna.seq_aliases(a.blast_genome_db))
            except Exception as e:
                gene.status = "brak_sekwencji"
                gene.note = str(e)
                log(gene.note, "WARN")
                _write_min_json(gene, results_dir, a)
                return gene
            a = _with(a, {"dna_locus": (acc, int(st), int(en))})
            rid = f"{acc}:{st}-{en}"
            opts = dict(opts, fasta=[{"id": rid, "desc": f"{sid}:{st}-{en} ({acc})",
                                      "seq": sq, "junctions": [], "main": True}])
            log(f"  Region DNA: {sid}:{st}-{en} → {acc}, {len(sq)} nt")
        opts = dict(opts, intronless=True)
    fasta = opts.get("fasta")
    if fasta:
        transcripts = transcripts_from_fasta(fasta)
        gene.gene_id = "—"
        # SNPs are looked up in Ensembl by gene symbol — for a sequence of your own the
        # positions cannot
        # be assigned reliably, so the SNP check is skipped
        a = _with(a, {"snp_check": False, "fasta_input": True,
                      "intronless": bool(opts.get("intronless"))})
        log(f"  Własne sekwencje (FASTA): {len(transcripts)} rekord(ów)"
            + (" — bez intronów" if opts.get("intronless") else ""))
    elif getattr(a, "local_db", None):
        from gyracore_primer.data import datasets
        try:
            gene.gene_id, gene.symbol, transcripts = datasets.LocalRefSeq(
                a.local_db).transcripts_for(query)
            log(f"  Dane lokalne: Gene ID {gene.gene_id} ({gene.symbol}), "
                f"{len(transcripts)} wariantow")
        except Exception as e:
            log(f"Dane lokalne: {e}", "WARN")
            gene.note = str(e)
    if not transcripts and a.gb and os.path.isfile(a.gb):
        log("Uzywam lokalnego GenBank (pojedynczy gen)", "WARN")
        transcripts = load_local_genbank(a.gb)
    if not transcripts and not getattr(a, "local_db", None) and not fasta and not a.gb:
        log("Brak zrodla sekwencji: wskaz pobrane dane (--local-db), wlasna sekwencje "
            "(FASTA) albo plik GenBank (--gb)", "WARN")

    gene.symbol = safe_name(gene.symbol)
    if not transcripts:
        gene.status = "brak_sekwencji"
        gene.note = gene.note or "Brak danych z NCBI / z lokalnej bazy i brak pliku --gb"
        _write_min_json(gene, results_dir, a)
        return gene

    for t in transcripts:
        tag = "NMD" if t.is_nmd else ("CDS" if t.is_coding else "ncRNA")
        star = " *MANE" if t.is_mane else (" *RefSeqSelect" if t.is_refseq_select else
                                            (" *canonical" if t.is_canonical else ""))
        log(f"  {t.accession:18s} {t.length:6d} nt {t.exon_count:3d} ex [{tag}]{star} "
            f"{t.description[:40]}")
    gene.n_transcripts = len(transcripts)
    gene.n_coding = sum(1 for t in transcripts if t.is_coding and not t.is_nmd)

    if opts.get("check"):
        check_pairs_for_gene(gene, transcripts, forced_acc, opts["check"], a)
    else:
        design_for_gene(gene, transcripts, forced_acc, a)
    if opts.get("dna"):
        gene.target_kind = "dna"
        gene.main_label = "region DNA"
        loc = getattr(a, "dna_locus", None)
        extra = ["cel DNA (region genomu) — specyficzność liczona na genomie: inne miejsca niż "
                 "własny region; kontrola transkryptów i ochrona przed gDNA nie dotyczą celu "
                 "DNA; SNP nie sprawdzano"]
        if loc:
            gene.dna_locus = f"{loc[0]}:{loc[1]}-{loc[2]}"
        if not a.blast_genome_db or a.no_blast:
            extra.append("brak bazy BLAST genomu — specyficzność NIE sprawdzona (pobierz "
                         "genom w „Dane i bazy”)")
        gene.note = "; ".join(x for x in extra + [gene.note] if x)
    elif fasta:
        if gene.main_label == "wskazany ręcznie":
            gene.main_label = "rekord FASTA"
        extra = ["własne sekwencje (FASTA) — SNP nie sprawdzano"]
        if not any(t.exon_junctions for t in transcripts) and not opts.get("intronless"):
            extra.append("w sekwencjach nie zaznaczono granic egzonów („|”) — brak ochrony "
                         "przed gDNA; zaznacz egzony albo oznacz sekwencje jako pozbawione "
                         "intronów")
        if opts.get("intronless"):
            extra.append("cel bez intronów (np. bakterie, wirusy RNA, konstrukty cDNA): "
                         "starter na złączu niemożliwy — obowiązkowo DNaza i kontrola −RT")
        gene.note = "; ".join(x for x in extra + [gene.note] if x)

    if getattr(a, "detection", "qpcr") == "gel" and gene.pairs:
        gene.note = "; ".join(x for x in [
            "PCR klasyczny (żel): krzywa topnienia, struktura amplikonu i dostępność matrycy "
            "nie są liczone — sprawdź na żelu jeden prążek oczekiwanej długości", gene.note] if x)
    if getattr(a, "detection", "qpcr") == "dpcr" and gene.pairs:
        gene.note = "; ".join(x for x in [
            "cyfrowy PCR: odczyt końcowy, bez krzywej standardowej; przy DNA genomowym "
            "potraw próbkę enzymem, który nie tnie w amplikonie (strona „dPCR”), a stężenie "
            "ustaw tak, by λ było w okolicach 1,6 kopii na partycję [62, 64]", gene.note] if x)
    gdir = os.path.join(results_dir, gene.symbol)
    os.makedirs(gdir, exist_ok=True)
    main_t = next((t for t in transcripts if t.accession == gene.main_accession), None)
    export_tsv(gene, os.path.join(gdir, "primers.tsv"))
    export_json(gene, os.path.join(gdir, "primers.json"), transcripts, main_t, a)
    export_xlsx(gene, transcripts, a, os.path.join(gdir, "primers.xlsx"))
    try:
        from gyracore_primer import report
        report.write_gene_reports(os.path.join(gdir, "primers.json"))
    except Exception as e:
        log(f"  Raport HTML nieudany: {type(e).__name__}: {e}", "WARN")
    log(f"  Zapisano: {gdir}/ (report.html, report.pdf, primers.xlsx/.tsv/.json) "
        f"[status: {gene.status}]")
    return gene


# ══════════════════════════════════════════════════════════════════════════════
#  EKSPORT — TSV / JSON
# ══════════════════════════════════════════════════════════════════════════════
def spec_text(p: PrimerPair) -> str:
    """A short description of the strategy criterion."""
    if p.mode == "pan":
        n = len(p.covered_variants) + len(p.missed_variants)
        if p.pan_isoform:
            return f"wszystkie warianty docelowe ({len(p.covered_variants)}/{n})"
        return (f"brak/niewłaściwy produkt na {len(p.missed_variants)}/{n}: "
                + ", ".join(p.missed_variants))
    if p.dna_target:
        return "region DNA"
    return "tylko wariant główny" if p.main_specific else "także inne warianty"


def gdna_text(p: PrimerPair) -> str:
    """Protection against gDNA amplification."""
    if p.dna_target:
        return "nie dotyczy — cel DNA (region genomu)"
    if p.junction_kind == "EEJ":
        return (f"{p.eej_primer} na złączu {junction_label(p.junction_pos)} "
                f"({p.junction_5p_nt} nt 5′ / {p.junction_3p_nt} nt 3′)")
    if p.junction_kind == "intron":
        return f"startery w różnych egzonach (złącze {junction_label(p.junction_pos)})"
    return "BRAK — oba startery w jednym egzonie (ryzyko gDNA)"


def spec_header(mode: str) -> str:
    return "Wszystkie warianty docelowe" if mode == "pan" else "Tylko wariant główny"


def _variants_str(p: PrimerPair) -> str:
    return "; ".join(f"{acc}: {', '.join(v)}" for acc, v in p.variant_products.items())


def export_tsv(gene: GeneResult, path: str) -> None:
    cols = ["mode", "rank", "recommended", "left_seq", "right_seq", "product_size",
            "left_tm", "right_tm", "left_gc", "right_gc",
            "junction_kind", "eej_primer", "junction_1based", "junction_5p_nt",
            "junction_3p_nt", "junction_unique", "main_specific", "pan_isoform",
            "covered_variants", "missed_variants", "main_accession", "variant_products",
            "offtarget_status", "offtargets", "gdna_status", "gdna_hits",
            "left_hairpin_tm", "right_hairpin_tm", "left_homodimer_tm",
            "right_homodimer_tm", "heterodimer_tm",
            "homodimer3_left", "homodimer3_right", "heterodimer3",
            "design_step", "penalty", "left_tm_lab", "right_tm_lab", "end_dimer_tm",
            "end_dimer_detail", "left_exons", "right_exons", "site_pair_prob_f",
            "site_pair_prob_r", "product_tm", "snp_status", "snps", "probe_seq", "probe_tm",
            "amp_dg", "melt_delta", "melt_tm_model", "melt_peaks_model", "amplicon_seq"]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for p in gene.pairs:
            fh.write("\t".join(str(x) for x in [
                p.mode, p.rank, int(p.recommended), p.left_seq, p.right_seq,
                p.product_size, p.left_tm, p.right_tm, p.left_gc, p.right_gc,
                p.junction_kind, p.eej_primer, junction_label(p.junction_pos),
                p.junction_5p_nt, p.junction_3p_nt, int(p.junction_unique),
                int(p.main_specific), int(p.pan_isoform),
                ";".join(p.covered_variants), ";".join(p.missed_variants),
                gene.main_accession,
                _variants_str(p), p.offtarget_status, "; ".join(p.offtargets),
                p.gdna_status, "; ".join(p.gdna_hits),
                p.left_hairpin_tm, p.right_hairpin_tm, p.left_homodimer_tm,
                p.right_homodimer_tm, p.heterodimer_tm,
                p.homodimer3_left, p.homodimer3_right, p.heterodimer3,
                p.design_step, p.penalty, p.left_tm_lab, p.right_tm_lab, p.end_dimer_tm,
                p.end_dimer_detail, p.left_exons, p.right_exons,
                _fmt_prob(p.site_pair_prob_f), _fmt_prob(p.site_pair_prob_r),
                p.product_tm, p.snp_status, "; ".join(p.snps), p.probe_seq, p.probe_tm,
                "" if p.amp_dg is None else p.amp_dg,
                "" if p.melt_delta is None else p.melt_delta,
                "" if p.melt_tm is None else p.melt_tm,
                "; ".join(f"{x['t']}" for x in p.melt_peaks), p.amplicon_seq]) + "\n")


def toolchain() -> dict:
    """The versions of the libraries and tools that computed this result.

    The program version alone is not enough to reproduce a number: the Tm, the
    structures and the specificity are computed by primer3-py, ViennaRNA and
    BLAST+, and a change in them can shift the result. Without this record there
    is no way to say later where a particular value came from.
    """
    import platform as _pl
    from gyracore_primer.version import APP_NAME, VERSION
    out = {"program": f"{APP_NAME} {VERSION}", "python": _pl.python_version(),
           "system": f"{_pl.system()} {_pl.release()}"}
    for name, mod in (("primer3-py", "primer3"), ("biopython", "Bio"),
                      ("numpy", "numpy"), ("ViennaRNA", "RNA")):
        try:
            m = __import__(mod)
            out[name] = str(getattr(m, "__version__", "") or "?")
        except Exception:                                    # noqa: BLE001
            out[name] = ""                                   # the library was not there
    try:
        from gyracore_primer.data.provenance import blast_version
        out["blast+"] = blast_version()
    except Exception:                                        # noqa: BLE001
        out["blast+"] = ""
    return out


def gene_to_dict(gene: GeneResult, transcripts: Optional[List[Transcript]] = None,
                 main_t: Optional[Transcript] = None, a=None) -> dict:
    """The full record of a gene's result — the only source for the HTML/PDF
    reports and for the preview (preview mode needs neither the computing engine
    nor a network)."""
    d = asdict(gene)
    for pd, p in zip(d["pairs"], gene.pairs):
        pd["recommended"] = p.recommended
        pd["spec_ok"] = p.spec_ok
        pd["junction_1based"] = junction_label(p.junction_pos)
        pd["spec_text"] = spec_text(p)
        pd["gdna_text"] = gdna_text(p)
        tt = main_t
        if p.template_acc and transcripts and (main_t is None
                                               or p.template_acc != main_t.accession):
            tt = next((t for t in transcripts if t.accession == p.template_acc), main_t)
        pd["junction_context"] = (
            [tt.sequence[max(0, p.junction_pos - 12):p.junction_pos],
             tt.sequence[p.junction_pos:p.junction_pos + 12]]
            if tt is not None and p.junction_pos is not None else None)
    d["mode_label"] = MODE_LABELS.get(gene.mode, gene.mode)
    try:
        from gyracore_primer.version import VERSION
        d["program_version"] = VERSION
    except ImportError:
        pass
    d["generated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if transcripts is not None:
        d["transcripts"] = [{
            "accession": t.accession, "length": t.length, "exons": t.exon_count,
            "type": "NMD" if t.is_nmd else ("kodujący" if t.is_coding else "ncRNA"),
            "mane": t.is_mane, "refseq_select": t.is_refseq_select,
            "canonical": t.is_canonical,
            "predicted": t.is_predicted, "main": t.accession == gene.main_accession,
            "target": t.accession in gene.target_accessions,
            "description": t.description} for t in transcripts]
    if a is not None:
        d["organism"] = a.organism
        d["data_version"] = getattr(a, "data_version", "") or ""
        d["profile"] = a.profile
        d["lab"] = {"mg": a.lab_mg, "primer_nm": a.lab_primer_nm, "dntp": a.lab_dntp,
                    "mv": a.lab_mv, "ta": a.lab_ta}
        d["methods"] = [[k, v] for k, v in _methods_rows(a)]
        d["methods_en"] = [[k, v] for k, v in _methods_rows_en(a)]
        d["mode_label_en"] = MODE_LABELS_EN.get(gene.mode, gene.mode)
        d["references"] = [[t, r] for t, r in REFERENCES]
        d["source"] = ("własne sekwencje (FASTA)" if getattr(a, "fasta_input", False)
                       else "lokalna baza RefSeq" if getattr(a, "local_db", None)
                       else "plik GenBank")
    d["toolchain"] = toolchain()
    return d


def export_json(gene: GeneResult, path: str, transcripts=None, main_t=None, a=None) -> None:
    d = gene_to_dict(gene, transcripts, main_t, a)
    d["_note_positions"] = ("left_start/right_start/junction_pos: 0-based (Primer3); "
                            "junction_1based: 'X|X+1' — numeracja 1-based jak w raportach")
    old = None
    if os.path.exists(path):                 # this gene had been computed before
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            old = None
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2, ensure_ascii=False)
    if old is not None:
        # overwriting keeps the previous result when the new one differs from it;
        # when the same thing comes out, nothing is added
        try:
            from gyracore_primer.assays import results as R
            R.keep_version(path, old, d)
        except Exception as e:                           # noqa: BLE001
            log(f"  Nie odłożono poprzedniej wersji {os.path.basename(path)}: {e}", "WARN")


def _write_min_json(gene: GeneResult, results_dir: str, a) -> None:
    """A gene with no result (no sequence / an error) goes into the summary
    report too."""
    try:
        gdir = os.path.join(results_dir, safe_name(gene.symbol))
        os.makedirs(gdir, exist_ok=True)
        export_json(gene, os.path.join(gdir, "primers.json"), None, None, a)
    except Exception as e:                                   # noqa: BLE001
        log(f"  Nie zapisano JSON dla {gene.symbol}: {e}", "WARN")


def pair_from_dict(pd: dict) -> PrimerPair:
    names = {f.name for f in PrimerPair.__dataclass_fields__.values()}
    return PrimerPair(**{k: v for k, v in pd.items() if k in names})


def gene_from_dict(d: dict) -> GeneResult:
    names = {f.name for f in GeneResult.__dataclass_fields__.values()}
    g = GeneResult(**{k: v for k, v in d.items() if k in names and k != "pairs"})
    g.pairs = [pair_from_dict(p) for p in d.get("pairs", [])]
    return g


def load_results(outdir: str) -> List[Tuple[GeneResult, dict]]:
    """Reads the stored results (the primers.json of every gene) — preview mode."""
    out = []
    order = []
    summ = os.path.join(outdir, "summary.tsv")
    if os.path.isfile(summ):
        with open(summ, encoding="utf-8") as fh:
            head = fh.readline().rstrip("\n").split("\t")
            for line in fh:
                row = dict(zip(head, line.rstrip("\n").split("\t")))
                if row.get("symbol"):
                    order.append(row["symbol"])
    dirs = order + sorted(x for x in os.listdir(outdir)
                          if x not in order and os.path.isdir(os.path.join(outdir, x)))
    for sub in dirs:
        jp = os.path.join(outdir, sub, "primers.json")
        if os.path.isfile(jp):
            with open(jp, encoding="utf-8") as fh:
                d = json.load(fh)
            out.append((gene_from_dict(d), d))
    return out


def export_summary_tsv(genes: List[GeneResult], path: str) -> None:
    cols = ["mode", "query", "gene_id", "symbol", "main_accession", "main_label",
            "n_transcripts", "n_targets", "n_junctions", "n_unique_junctions",
            "n_common_junctions", "n_pairs", "n_spec_ok", "n_recommended",
            "top_forward", "top_reverse", "top_amplicon", "top_gdna_protection",
            "top_spec_ok", "top_offtarget", "top_gdna", "status", "note"]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(cols) + "\n")
        for g in genes:
            t = g.pairs[0] if g.pairs else None
            row = [g.mode, g.query, g.gene_id, g.symbol, g.main_accession, g.main_label,
                   g.n_transcripts, g.n_targets, g.n_junctions, g.n_unique_junctions,
                   g.n_common_junctions, len(g.pairs), g.n_specific, g.n_recommended,
                   t.left_seq if t else "", t.right_seq if t else "",
                   t.product_size if t else "",
                   gdna_text(t) if t else "",
                   int(t.spec_ok) if t else "", t.offtarget_status if t else "",
                   t.gdna_status if t else "", g.status, g.note]
            fh.write("\t".join(str(x) for x in row) + "\n")


# ══════════════════════════════════════════════════════════════════════════════
#  EKSPORT — EXCEL
# ══════════════════════════════════════════════════════════════════════════════
_PROBE_PL = {
    "standard": "TaqMan z wygaszaczem 3′: 18–30 nt, Tm o 7–11 °C wyższa od starterów",
    "mgb": "TaqMan MGB (starsze wyniki): Tm liczona BEZ MGB "
           "(MGB podnosi Tm — 12-mer z MGB ≈ 27-mer bez MGB [25]); ostateczną Tm z MGB oblicz "
           "w kalkulatorze producenta (Primer Express) — cel 68–70 °C [17]",
    "dq": "podwójnie wygaszana (np. ZEN/TAO, wygaszacz 9 nt od fluoroforu): 20–36 nt, Tm o "
          "5–10 °C wyższa od starterów; niskie tło także dla dłuższych sond [26]",
}
_PROBE_EN = {
    "standard": "TaqMan with a 3′ quencher: 18–30 nt, Tm 7–11 °C above the primers",
    "mgb": "TaqMan MGB: 13–20 nt (≥ 13 nt); Tm computed WITHOUT the MGB, range below the primer "
           "Tm (MGB raises Tm — a 12-mer with MGB ≈ a 27-mer without [25]); compute the final "
           "Tm with MGB in the manufacturer's calculator (Primer Express) — target 68–70 °C [17]",
    "dq": "double-quenched (e.g. ZEN/TAO, quencher 9 nt from the dye): 20–36 nt, Tm 5–10 °C "
          "above the primers; low background also for longer probes [26]",
}
_MATERIAL_PL = {
    "standard": "standardowy: amplikon w dowolnym miejscu transkryptu",
    "ffpe": "FFPE / zdegradowane RNA: amplikon ≤ 100 bp (krótkie amplikony [24])",
    "oligodt": f"RT z oligo(dT): amplikon w ostatnich {OLIGODT_WINDOW} nt transkryptu, gdy to "
               "możliwe (wydajność RT maleje z odległością od ogona poly(A) [22, 23])",
}
_MATERIAL_EN = {
    "standard": "standard: amplicon anywhere in the transcript",
    "ffpe": "FFPE / degraded RNA: amplicon ≤ 100 bp (short amplicons [24])",
    "oligodt": f"oligo(dT)-primed RT: amplicon within the last {OLIGODT_WINDOW} nt of the "
               "transcript when possible (RT yield decreases with distance from the poly(A) "
               "tail [22, 23])",
}


_DETECTION_PL = {
    "gel": "PCR klasyczny (żel): bez krzywej topnienia, struktury amplikonu i dostępności "
           "matrycy; bez sondy",
    "dpcr": "cyfrowy PCR: krótkie amplikony (max 200 bp), odczyt końcowy, bez krzywej "
            "topnienia",
    "qpcr": "qPCR",
}


def _methods_rows(a) -> List[Tuple[str, str]]:
    cond = (f"warunki REAKCJI: Mg2+ {a.lab_mg} mM, dNTP {a.lab_dntp} mM, K+ {a.lab_mv} mM, "
            f"starter {a.lab_primer_nm} nM (korekta Mg2+/dNTP [7, 11])" if a.eval_at_lab
            else f"warunki domyślne Primer3: Mg2+ {a.dv} mM, starter {a.dna_conc} nM")
    if a.mode == "pan":
        mode_rows = [
            ("Tryb", MODE_LABELS["pan"]),
            ("Referencja", "MANE Select [1] > RefSeq Select > transcript variant 1 > "
                           "najdłuższy kodujący NM_ (lub wskazany ręcznie)"),
            ("Warianty docelowe", "wszystkie kodujące, nie-NMD warianty RefSeq"
             + (" (bez przewidywanych XM_/XR_)" if a.ignore_predicted else
                " (łącznie z przewidywanymi XM_/XR_)")),
            ("Regiony wspólne", f"k-mery {a.common_kmer} nt identyczne we wszystkich "
                                "wariantach docelowych; oba startery i amplikon w regionie"),
            ("Ochrona przed gDNA",
             f"1) starter na złączu wspólnym dla wszystkich wariantów "
             f"(≥ {eej_min_5p_eff(a)} nt 5′, "
             f"{a.eej_min_3p}-{a.eej_max_3p} nt 3′ [2, 2b, 6]); 2) startery w różnych "
             "egzonach (amplikon obejmuje intron [2, 5]); "
             + ("3) bez złącza — tylko z ostrzeżeniem, wymagana DNaza i −RT"
                if a.pan_allow_no_junction else "pary bez złącza wyłączone")),
            ("Pan-izoformowość", "na każdym wariancie docelowym jedyny produkt F/R o tej "
                                 "samej długości (reguła wiązania Primer-BLAST [2])"),
        ]
    else:
        mode_rows = [
            ("Tryb", MODE_LABELS["main"]),
            ("Wariant główny", "MANE Select [1] > RefSeq Select > transcript variant 1 > "
                               "najdłuższy kodujący NM_ (lub wskazany ręcznie)"),
            ("Złącze ekson–ekson (OBOWIĄZKOWE)",
             f"≥ {eej_min_5p_eff(a)} nt po stronie 5′ i {a.eej_min_3p}-{a.eej_max_3p} nt "
             f"po stronie 3′ złącza; Primer-BLAST wymaga ≥ {a.eej_min_5p} nt po stronie 5′, "
             "program wymusza więcej, żeby strona 3′ mieściła się w 'Max 3′ match' ≤ 8 "
             "[2, 2b, 6]; brak trybu bez EEJ"),
        ]
    return [
        ("Profil", f"{a.profile}"),
        *([("Dane sekwencji (wersja)", a.data_version)] if getattr(a, "data_version", "")
          else []),
        *mode_rows,
        ("Projektowanie", f"Primer3 [3], termodynamika SantaLucia 1998 [4]; warunki "
                          f"projektowania: K+ {a.mv} mM, Mg2+ {a.dv} mM, dNTP {a.dntp} mM, "
                          f"starter {a.dna_conc} nM"),
        ("Tm / GC / długość", f"Tm {a.tm_min}-{a.tm_max} °C (opt {a.tm_opt}), ΔTm ≤ {a.tm_diff}; "
                              f"GC 40-60% (krok awaryjny 30-70% [6]); 18-25 nt; ≤ {a.max_end_gc} G/C w 5 nt 3′; "
                              f"poly-X ≤ {a.max_poly_x}; dinukleotyd ≤ {a.max_dinuc_repeats}× [9]"),
        ("Amplikon", f"{a.amplicon_min}-{a.amplicon_max} bp (luzowanie najwyżej 60-200 bp)"),
        ("Struktury II° — warunki", cond),
        ("Struktury II° — progi",
         f"spinka ≤ {a.max_hairpin_tm} °C, dimer dowolny ≤ {a.max_dimer_tm} °C, dimer "
         f"zakotwiczony na 3′ (F/F, R/R, F/R, R/F) ≤ {a.max_end_dimer_tm} °C "
         f"(Primer3 domyślnie 47 °C w warunkach domyślnych [6]); heurystyka: ciągłe "
         f"parowanie końca 3′ ≤ {a.max_3prime_pairs} nt "
         f"({'z parami G·T' if a.count_wobble else 'Watson–Crick'}); "
         f"{'bez luzowania' if not a.allow_relax_3p else 'luzowanie do 3'}"),
        ("Struktura matrycy",
         (f"heurystyka: P(sparowania) 5 nt matrycy naprzeciw końca 3′ ≤ "
          f"{a.max_site_pair_prob} w {a.lab_ta} °C (ViennaRNA, parametry DNA [10])"
          if a.max_site_pair_prob < 1.0 and HAVE_VIENNA else "nie sprawdzano")),
        ("Specyficzność (Primer-BLAST [2])",
         f"brak wiązania = ≥ {a.spec_total_mm} niedopasowań łącznie, w tym ≥ {a.spec_3p_mm} "
         f"w ostatnich {a.spec_3p_window} nt 3′; cele z ≥ {a.ignore_mm} niedopasowaniami "
         f"ignorowane; produkty ≤ {a.max_target_size} bp; wszystkie kombinacje starterów"),
        *([("Gospodarz (specyficzność)",
            f"{a.host_name}: żaden produkt na transkryptomie"
            + (" i genomie" if getattr(a, "host_genome_db", None) else "")
            + " gospodarza (ta sama reguła wiązania, BLAST) — inaczej para nie jest "
              "rekomendowana")] if getattr(a, "host_blast_db", None) else []),
        ("BLAST", f"blastn-short, word {a.blast_word_size}, E {a.blast_evalue:g}, "
                  f"max targets {a.blast_max_targets}, bez maskowania niskiej złożoności "
                  "(-dust no -soft_masking false)"),
        ("SNP w miejscach wiązania [14, 20]",
         (f"Ensembl REST (dbSNP): warianty o MAF ≥ {a.snp_maf:g}; wariant w ostatnich 5 nt "
          "końca 3′ wyklucza rekomendację, dalej od końca 3′ — ostrzeżenie"
          if getattr(a, "snp_check", True) else "nie sprawdzano")),
        ("Struktura amplikonu [13]",
         f"ViennaRNA (parametry DNA) w {a.lab_ta} °C: ΔG struktury MFE obu nici i odsetek "
         "sparowanych zasad w miejscach wiązania starterów (informacja)"),
        ("Krzywa topnienia [18, 30–32]",
         "model Polanda–Scheragi: energie najbliższych sąsiadów SantaLucia 1998 [4] z korektą "
         "soli (równoważnik Na⁺ wg von Ahsena [7]), pętle σ·(l+1)^(−c), σ = 1,26·10⁻⁵, c = 1,8 "
         "(MELTSIM [30, 31]), dysocjacja nici przy 0,5 µM produktu; krzywa −dF/dT, Tm szczytu, "
         "liczba pików (drugi pik ≥ 25 % = ryzyko dwóch pików), mapa topnienia"),
        ("Sonda hydrolizująca [17, 25, 26]",
         (_PROBE_PL.get(getattr(a, "probe_type", "standard") if getattr(a, "probe_type", "standard") in PROBE_TYPES else "standard", _PROBE_PL["standard"])
          + "; zawsze GC 30–80 %, bez G na końcu 5′, powtórzenia ≤ 3 (Primer3 internal oligo); "
            "dimery sonda–starter (heterodimer i koniec 3′ startera na sondzie) w warunkach "
            "reakcji, progi jak dla starterów"
          if getattr(a, "probe", False) else "nie projektowano")),
        ("Materiał / odwrotna transkrypcja",
         _MATERIAL_PL.get(getattr(a, "material", "standard"), "standardowy")),
        ("Detekcja produktu", _DETECTION_PL.get(getattr(a, "detection", "qpcr"), "qPCR")),
        ("Własne startery (sprawdzenie)",
         "pary podane przez użytkownika: Primer3 check_primers [3] (te same kryteria co przy "
         "projektowaniu), położenie na wariantach i ochrona przed gDNA, struktury w warunkach "
         "reakcji, reguła wiązania Primer-BLAST [2], off-target/gDNA, SNP; przekroczenia progów "
         "profilu są wypisane jako uwagi i wykluczają rekomendację"),
        ("Walidacja (MIQE [5])", "WYMAGANA doświadczalnie: krzywa standardowa (wydajność), "
                                 "krzywa topnienia (jeden pik; NTC bez piku), NTC, kontrola −RT; "
                                 "polimeraza hot-start [8]"),
    ]


def _methods_rows_en(a) -> List[Tuple[str, str]]:
    """The same methodology in English (reports in the EN language)."""
    cond = (f"REACTION conditions: Mg2+ {a.lab_mg} mM, dNTP {a.lab_dntp} mM, K+ {a.lab_mv} mM, "
            f"primer {a.lab_primer_nm} nM (Mg2+/dNTP correction [7, 11])" if a.eval_at_lab
            else f"Primer3 default conditions: Mg2+ {a.dv} mM, primer {a.dna_conc} nM")
    pick = ("MANE Select [1] > RefSeq Select > transcript variant 1 > longest coding NM_ "
            "(or chosen manually)")
    if a.mode == "pan":
        mode_rows = [
            ("Mode", MODE_LABELS_EN["pan"]),
            ("Reference", pick),
            ("Target variants", "all coding, non-NMD RefSeq variants"
             + (" (without predicted XM_/XR_)" if a.ignore_predicted else
                " (including predicted XM_/XR_)")),
            ("Shared regions", f"{a.common_kmer}-nt k-mers identical in all target variants; "
                               "both primers and the amplicon inside the region"),
            ("gDNA protection",
             f"1) primer on a junction shared by all variants "
             f"(≥ {eej_min_5p_eff(a)} nt 5′, "
             f"{a.eej_min_3p}-{a.eej_max_3p} nt 3′ [2, 2b, 6]); 2) primers in different exons "
             "(the amplicon spans an intron [2, 5]); "
             + ("3) no junction — only with a warning, DNase and −RT required"
                if a.pan_allow_no_junction else "pairs without a junction disabled")),
            ("Pan-isoform coverage", "on every target variant a single F/R product of the same "
                                     "length (Primer-BLAST binding rule [2])"),
        ]
    else:
        mode_rows = [
            ("Mode", MODE_LABELS_EN["main"]),
            ("Main variant", pick),
            ("Exon–exon junction (REQUIRED)",
             f"≥ {eej_min_5p_eff(a)} nt on the 5′ side and {a.eej_min_3p}-{a.eej_max_3p} nt "
             f"on the 3′ side of the junction; Primer-BLAST requires ≥ {a.eej_min_5p} nt on the "
             "5′ side, the program requires more so that the 3′ side fits within "
             "'Max 3′ match' ≤ 8 [2, 2b, 6]; no non-EEJ mode"),
        ]
    return [
        ("Profile", f"{a.profile}"),
        *([("Sequence data (version)", a.data_version.replace("własne pliki", "own files"))]
          if getattr(a, "data_version", "") else []),
        *mode_rows,
        ("Design", f"Primer3 [3], SantaLucia 1998 thermodynamics [4]; design conditions: "
                   f"K+ {a.mv} mM, Mg2+ {a.dv} mM, dNTP {a.dntp} mM, primer {a.dna_conc} nM"),
        ("Tm / GC / length", f"Tm {a.tm_min}-{a.tm_max} °C (opt {a.tm_opt}), ΔTm ≤ {a.tm_diff}; "
                             f"GC 40-60% (fallback step 30-70% [6]); 18-25 nt; ≤ {a.max_end_gc} G/C in the 3′ 5 nt; "
                             f"poly-X ≤ {a.max_poly_x}; dinucleotide ≤ {a.max_dinuc_repeats}× [9]"),
        ("Amplicon", f"{a.amplicon_min}-{a.amplicon_max} bp (relaxation at most 60-200 bp)"),
        ("Secondary structures — conditions", cond),
        ("Secondary structures — thresholds",
         f"hairpin ≤ {a.max_hairpin_tm} °C, any dimer ≤ {a.max_dimer_tm} °C, 3′-anchored dimer "
         f"(F/F, R/R, F/R, R/F) ≤ {a.max_end_dimer_tm} °C (Primer3 default 47 °C in default "
         f"conditions [6]); heuristic: contiguous 3′-end pairing ≤ {a.max_3prime_pairs} nt "
         f"({'with G·T pairs' if a.count_wobble else 'Watson–Crick'}); "
         f"{'no relaxation' if not a.allow_relax_3p else 'relaxation up to 3'}"),
        ("Template structure",
         (f"heuristic: P(paired) of the 5 template nt opposite the 3′ end ≤ "
          f"{a.max_site_pair_prob} at {a.lab_ta} °C (ViennaRNA, DNA parameters [10])"
          if a.max_site_pair_prob < 1.0 and HAVE_VIENNA else "not checked")),
        ("Specificity (Primer-BLAST [2])",
         f"no binding = ≥ {a.spec_total_mm} mismatches in total, incl. ≥ {a.spec_3p_mm} in the "
         f"last {a.spec_3p_window} 3′ nt; targets with ≥ {a.ignore_mm} mismatches ignored; "
         f"products ≤ {a.max_target_size} bp; all primer combinations"),
        *([("Host (specificity)",
            f"{a.host_name}: no product on the host transcriptome"
            + (" and genome" if getattr(a, "host_genome_db", None) else "")
            + " (same binding rule, BLAST) — otherwise the pair is not recommended")]
          if getattr(a, "host_blast_db", None) else []),
        ("BLAST", f"blastn-short, word {a.blast_word_size}, E {a.blast_evalue:g}, "
                  f"max targets {a.blast_max_targets}, no low-complexity masking "
                  "(-dust no -soft_masking false)"),
        ("SNPs in binding sites [14, 20]",
         (f"Ensembl REST (dbSNP): variants with MAF ≥ {a.snp_maf:g}; a variant in the last 5 nt "
          "of the 3′ end excludes recommendation, further from the 3′ end — warning"
          if getattr(a, "snp_check", True) else "not checked")),
        ("Amplicon structure [13]",
         f"ViennaRNA (DNA parameters) at {a.lab_ta} °C: MFE ΔG of both strands and the share "
         "of paired bases in primer binding sites (information)"),
        ("Melt curve [18, 30–32]",
         "Poland–Scheraga model: SantaLucia 1998 nearest-neighbour energies [4] with a salt "
         "correction (Na⁺ equivalent after von Ahsen [7]), loops σ·(l+1)^(−c), σ = 1.26·10⁻⁵, "
         "c = 1.8 (MELTSIM [30, 31]), strand dissociation at 0.5 µM product; −dF/dT curve, peak "
         "Tm, number of peaks (second peak ≥ 25 % = risk of two peaks), melting map"),
        ("Hydrolysis probe [17, 25, 26]",
         (_PROBE_EN.get(getattr(a, "probe_type", "standard") if getattr(a, "probe_type", "standard") in PROBE_TYPES else "standard", _PROBE_EN["standard"])
          + "; always GC 30–80 %, no G at the 5′ end, runs ≤ 3 (Primer3 internal oligo); "
            "probe–primer dimers (heterodimer and the primer's 3′ end on the probe) in reaction "
            "conditions, the same thresholds as for primers"
          if getattr(a, "probe", False) else "not designed")),
        ("Material / reverse transcription",
         _MATERIAL_EN.get(getattr(a, "material", "standard"), "standard")),
        ("Product detection",
         "conventional PCR (gel): no melt curve, amplicon structure or template accessibility; "
         "no probe" if getattr(a, "detection", "qpcr") == "gel"
         else "digital PCR: short amplicons (max 200 bp), end-point reading, no melt curve"
         if getattr(a, "detection", "qpcr") == "dpcr" else "qPCR"),
        ("Own primers (check)",
         "pairs supplied by the user: Primer3 check_primers [3] (the same criteria as in design), "
         "position on the variants and gDNA protection, structures in reaction conditions, "
         "Primer-BLAST binding rule [2], off-target/gDNA, SNPs; threshold violations are listed "
         "as issues and exclude recommendation"),
        ("Validation (MIQE [5])", "REQUIRED experimentally: standard curve (efficiency), melt "
                                  "curve (single peak; NTC without a peak), NTC, −RT control; "
                                  "hot-start polymerase [8]"),
    ]


def _fmt_prob(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:.2f}"


def export_xlsx(gene: GeneResult, transcripts: List[Transcript], a, path: str) -> None:
    if not HAVE_OPENPYXL:
        log("Brak openpyxl — pomijam Excel", "WARN")
        return
    thin = Side(style="thin", color="D9D9D9")
    BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
    HEAD_FILL = PatternFill("solid", fgColor="1F2A44")
    HEAD_FONT = Font(bold=True, color="FFFFFF", name="Calibri", size=11)
    GREEN = PatternFill("solid", fgColor="C6EFCE")
    AMBER = PatternFill("solid", fgColor="FFEB9C")
    RED = PatternFill("solid", fgColor="FFC7CE")
    NORMAL = Font(name="Calibri", size=11)
    BOLD = Font(name="Calibri", size=11, bold=True)
    CENTER = Alignment(horizontal="center", vertical="center")
    LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

    def header(ws, row, names):
        for c, n in enumerate(names, start=1):
            cell = ws.cell(row=row, column=c, value=n)
            cell.fill = HEAD_FILL; cell.font = HEAD_FONT
            cell.alignment = CENTER; cell.border = BORDER

    wb = Workbook()
    ws = wb.active
    ws.title = "Startery"
    ws["A1"] = (f"Startery RT-qPCR — {MODE_LABELS.get(gene.mode, gene.mode)} — "
                f"{gene.symbol} (Gene ID {gene.gene_id})")
    ws["A1"].font = Font(bold=True, size=14, color="1F2A44")
    if gene.mode == "pan":
        ws["A2"] = (f"Referencja: {gene.main_accession} ({gene.main_label}) | warianty "
                    f"docelowe: {gene.n_targets} | regiony wspólne: {gene.common_nt} nt | "
                    f"złącza wspólne: {gene.n_common_junctions}/{gene.n_junctions} | pary: "
                    f"{len(gene.pairs)}, pan-izoformowe: {gene.n_specific}, rekomendowane: "
                    f"{gene.n_recommended} | status: {gene.status}")
    else:
        ws["A2"] = (f"Wariant główny: {gene.main_accession} ({gene.main_label}) | "
                    f"złącza E-E: {gene.n_junctions} (unikalne: {gene.n_unique_junctions}) | "
                    f"pary: {len(gene.pairs)}, tylko wariant główny: {gene.n_specific}, "
                    f"rekomendowane: {gene.n_recommended} | status: {gene.status}")
    ws["A2"].font = Font(italic=True, size=10, color="595959")
    if gene.note:
        ws["A3"] = f"Uwagi: {gene.note}"
        ws["A3"].font = Font(italic=True, size=10, color="9C5700")

    heads = ["#", "Rekom.", "Forward (5'->3')", "Reverse (5'->3')", "Amplikon [bp]",
             "Tm F", "Tm R", "Tm F/R w reakcji", "GC% F", "GC% R", "Egzony F", "Egzony R",
             "Ochrona gDNA", "Złącze (1-based)", "5'/3' nt", "Złącze unikalne",
             spec_header(gene.mode), "Produkty na wariantach", "Off-target (RNA)", "gDNA",
             "Spinka Tm F/R", "Homodimer Tm F/R", "Heterodimer Tm", "Dimer 3' Tm (max)",
             "Koniec 3' F/R/het", "P(matryca) F/R", "Tm amplikonu", "Krok", "Penalty"]
    header(ws, 5, heads)
    r = 6
    for p in gene.pairs:
        vals = [p.rank, "TAK" if p.recommended else "", p.left_seq, p.right_seq,
                p.product_size, p.left_tm, p.right_tm, f"{p.left_tm_lab}/{p.right_tm_lab}",
                p.left_gc, p.right_gc, p.left_exons, p.right_exons,
                {"EEJ": f"EEJ ({p.eej_primer})", "intron": "intron (różne egzony)",
                 "brak": "BRAK"}.get(p.junction_kind, p.junction_kind),
                junction_label(p.junction_pos),
                f"{p.junction_5p_nt}/{p.junction_3p_nt}" if p.junction_kind == "EEJ" else "—",
                "TAK" if p.junction_unique else "NIE",
                ("TAK" if p.spec_ok else "NIE") + ("" if p.mode == "main"
                                                    else f" ({spec_text(p)})"),
                _variants_str(p),
                p.offtarget_status + (("\n" + "\n".join(p.offtargets)) if p.offtargets else ""),
                p.gdna_status + (("\n" + "\n".join(p.gdna_hits)) if p.gdna_hits else ""),
                f"{p.left_hairpin_tm}/{p.right_hairpin_tm}",
                f"{p.left_homodimer_tm}/{p.right_homodimer_tm}", p.heterodimer_tm,
                f"{p.end_dimer_tm} ({p.end_dimer_detail})",
                f"{p.homodimer3_left}/{p.homodimer3_right}/{p.heterodimer3}",
                f"{_fmt_prob(p.site_pair_prob_f)}/{_fmt_prob(p.site_pair_prob_r)}",
                p.product_tm, p.design_step, p.penalty]
        fill = GREEN if p.recommended else (AMBER if p.spec_ok else RED)
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.border = BORDER; cell.font = NORMAL; cell.fill = fill
            cell.alignment = LEFT if c in (3, 4, 18, 19, 20, 28) else CENTER
        r += 1
    widths = [5, 8, 27, 27, 11, 7, 7, 12, 7, 7, 9, 9, 10, 10, 9, 10, 12, 40, 30, 22,
              13, 15, 12, 14, 14, 12, 10, 30, 8]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A6"
    lr = r + 1
    ws.cell(row=lr, column=1, value="Legenda:").font = BOLD
    crit = ("wszystkie warianty docelowe" if gene.mode == "pan" else "tylko wariant główny")
    for k, (txt, fill) in enumerate([
            (f"zielony — rekomendowana: ochrona gDNA (złącze/intron) + {crit} + "
             "brak off-target", GREEN),
            (f"bursztyn — {crit}, ale off-target/gDNA nie sprawdzone lub wykryte"
             + (" albo brak ochrony gDNA" if gene.mode == "pan" else ""), AMBER),
            ("czerwony — " + ("produkt nie na wszystkich wariantach docelowych"
                              if gene.mode == "pan" else
                              "produkt także na innych wariantach genu"), RED)]):
        c = ws.cell(row=lr + 1 + k, column=1, value=txt)
        c.fill = fill; c.font = NORMAL
        ws.merge_cells(start_row=lr + 1 + k, start_column=1, end_row=lr + 1 + k, end_column=9)

    ws2 = wb.create_sheet("Warianty")
    header(ws2, 1, ["Akcesja", "Długość [nt]", "Egzony", "Typ", "Status", "Opis"])
    for ri, t in enumerate(transcripts, start=2):
        typ = "NMD" if t.is_nmd else ("kodujący" if t.is_coding else "ncRNA")
        flags = []
        if t.accession == gene.main_accession:
            flags.append("REFERENCJA" if gene.mode == "pan" else "WARIANT GŁÓWNY")
        if gene.mode == "pan" and t.accession in gene.target_accessions:
            flags.append("docelowy")
        if t.is_mane:
            flags.append("MANE Select")
        elif t.is_refseq_select:
            flags.append("RefSeq Select")
        elif t.is_canonical:
            flags.append("Ensembl canonical")
        if t.is_predicted:
            flags.append("przewidywany")
        for c, v in enumerate([t.accession, t.length, t.exon_count, typ,
                               ", ".join(flags), t.description], start=1):
            cell = ws2.cell(row=ri, column=c, value=v)
            cell.border = BORDER
            cell.font = BOLD if t.accession == gene.main_accession else NORMAL
            cell.alignment = LEFT if c in (1, 5, 6) else CENTER
            if t.accession == gene.main_accession:
                cell.fill = GREEN
    for i, w in enumerate([18, 12, 9, 12, 32, 80], start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "A2"

    ws3 = wb.create_sheet("Metodyka")
    header(ws3, 1, ["Element", "Kryterium"])
    rr = 2
    for k, v in _methods_rows(a):
        ws3.cell(row=rr, column=1, value=k).font = BOLD
        c = ws3.cell(row=rr, column=2, value=v); c.alignment = LEFT
        rr += 1
    rr += 1
    ws3.cell(row=rr, column=1, value="Źródła").font = BOLD
    for tag, ref in REFERENCES:
        rr += 1
        ws3.cell(row=rr, column=1, value=tag)
        c = ws3.cell(row=rr, column=2, value=ref); c.alignment = LEFT
    ws3.column_dimensions["A"].width = 30
    ws3.column_dimensions["B"].width = 120
    wb.save(path)


# ══════════════════════════════════════════════════════════════════════════════
#  INPUT / CLI
# ══════════════════════════════════════════════════════════════════════════════
_ACC_RX = re.compile(r"^(NM|NR|XM|XR)_\d+(\.\d+)?$", re.I)
_DNA_RX = re.compile(r"^[ACGTU]{15,60}$", re.I)
_REGION_RX = re.compile(r"^(?:(ex|exon|exons|egzon|egzony|e)(\d+)(?:-(\d+))?|(\d+)-(\d+))$",
                        re.I)


def parse_gene_lines(lines) -> List[Tuple[str, Optional[str], dict]]:
    """The lines of a gene list -> [(gene, variant_accession|None, options)].
    A line: GENE [ACCESSION] [REGION] [FORWARD REVERSE [PROBE]]
      ACCESSION  NM_/NR_/XM_/XR_ — the main variant / reference chosen by hand
      REGION     ex3-5 (exons of the reference) or 500-900 (nt positions,
                 1-based) — the primers and the amplicon only inside that region
      FORWARD REVERSE [PROBE] — your own primers (15-60 nt): the program does
                 NOT design them, it only checks them; several lines with the
                 same gene = several pairs to check.
    Returns the options: {"region": "ex3-5"} and/or
    {"check": [{"F","R","P","name"}]}."""
    order: List[str] = []
    found: Dict[str, list] = {}
    for line in lines:
        s = line.split("#", 1)[0].strip().replace(",", " ").replace(";", " ")
        if not s:
            continue
        parts = s.split()
        gene = parts[0]
        key = gene.upper()
        forced, region, dna = None, None, []
        for tok in parts[1:]:
            if _ACC_RX.match(tok):
                forced = tok
            elif _DNA_RX.match(tok):
                dna.append(tok.upper().replace("U", "T"))
            elif _REGION_RX.match(tok):
                region = tok.lower()
        if key not in found:
            order.append(key)
            found[key] = [gene, None, {}]
        item = found[key]
        if forced:
            item[1] = forced
        if region:
            item[2]["region"] = region
        if len(dna) >= 2:
            chk = item[2].setdefault("check", [])
            chk.append({"F": dna[0], "R": dna[1], "P": dna[2] if len(dna) > 2 else "",
                        "name": f"{gene} #{len(chk) + 1}"})
    return [(found[k][0], found[k][1], found[k][2]) for k in order]


MIN_INTRON_CASE = 20      # how many lowercase letters in a row count as an intron (a browser export)
_HDR_TAG = re.compile(r"(\w+)=([^\s;]+)")


def parse_fasta_text(text: str, max_len: int = 200000) -> List[dict]:
    """Pasted sequences -> [{"id", "desc", "seq", "junctions", "gene", "main",
    "region"}].

    It accepts what people really copy:
      • a bare sequence, with no header (a blank line separates them);
      • FASTA records (a header starting with ">"), with any description;
      • a sequence from a genome browser, where the EXONS are in UPPERCASE and
        the introns in lowercase (that is how Ensembl and UCSC export it) — the
        program then cuts the introns out and remembers the exon boundaries;
      • a sequence with "|" at the exon boundaries (a notation for typing by
        hand);
      • digits and spaces (the position numbering from GenBank) — they are
        ignored.
    Optionally in the header: gene=NAME (variants of one gene), main (the main
    variant), region=ex3-5 or region=500-900.
    """
    recs: List[dict] = []
    cur = None

    def start_rec(hdr: Optional[str]):
        n = len(recs) + 1
        if hdr is None:
            r = {"id": f"seq{n}", "desc": "", "raw": [], "gene": None, "region": None,
                 "main": False, "auto": True}
        else:
            parts = hdr.split(None, 1)
            rid = (parts[0] if parts else f"seq{n}")[:60]
            tags = dict(_HDR_TAG.findall(hdr))
            r = {"id": re.sub(r"[^A-Za-z0-9_.:-]", "_", rid), "desc": hdr[:200], "raw": [],
                 "gene": tags.get("gene"), "region": tags.get("region"), "auto": False,
                 "main": bool(re.search(r"(^|\s)main(=1|=yes|=true)?(\s|$)", hdr, re.I))}
        recs.append(r)
        return r

    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith((";", "#")):                      # komentarz
            continue
        if not line:                                         # pusta linia dzieli sekwencje
            if cur is not None and cur.get("auto"):
                cur = None
            continue
        if line.startswith(">"):
            cur = start_rec(line[1:].strip())
        elif cur is not None:
            cur["raw"].append(line)
        elif re.fullmatch(r"[ACGTUNacgtun|\s0-9]+", line):
            cur = start_rec(None)
            cur["raw"].append(line)
    out = []
    for r in recs:
        raw = "".join(r.pop("raw"))
        bad = sorted(set(re.sub(r"[ACGTUNacgtun|0-9\s]", "", raw)))
        if bad:
            raise ValueError(f"rekord {r['id']}: niedozwolone znaki {''.join(bad)} "
                             "(dozwolone: A C G T U N, „|” na granicy egzonów, cyfry i spacje)")
        raw = re.sub(r"[0-9\s]", "", raw)
        # introns written in lowercase (an export from a genome browser)
        case_j = 0
        if "|" not in raw and re.search("[acgtun]", raw) and re.search("[ACGTUN]", raw):
            spliced, juncs, pos = [], [], 0
            for m in re.finditer(r"[A-Z]+|[a-z]+", raw):
                part = m.group(0)
                if part[0].islower():
                    if len(part) >= MIN_INTRON_CASE and pos:
                        juncs.append(pos)                    # the end of an exon = a junction
                    elif len(part) < MIN_INTRON_CASE:
                        spliced.append(part.upper())         # short lowercase stretches: ordinary notation
                        pos += len(part)
                else:
                    spliced.append(part)
                    pos += len(part)
            seq = "".join(spliced).replace("U", "T")
            case_j = len(juncs)
        else:
            raw = raw.upper().replace("U", "T")
            seq, juncs = "", []
            for k, part in enumerate(raw.split("|")):
                if k and seq:
                    juncs.append(len(seq))
                seq += part
        if not seq:
            continue
        if len(seq) > max_len:
            raise ValueError(f"rekord {r['id']}: {len(seq)} nt — za długi (max {max_len})")
        r["seq"] = seq
        r["junctions"] = sorted(set(j for j in juncs if 0 < j < len(seq)))
        r["case_junctions"] = case_j
        out.append(r)
    return out


def fasta_queries(text: str, intronless: bool = False) -> List[Tuple[str, Optional[str], dict]]:
    """FASTA records grouped into genes (gene=...; without that marker every
    record is a separate "gene") -> queries as from a gene list."""
    groups: Dict[str, list] = {}
    order: List[str] = []
    for r in parse_fasta_text(text):
        g = r.get("gene") or r["id"]
        if g not in groups:
            groups[g] = []
            order.append(g)
        groups[g].append(r)
    out = []
    for g in order:
        recs = groups[g]
        main = next((r for r in recs if r.get("main")), recs[0])
        opts = {"fasta": recs, "intronless": bool(intronless)}
        reg = next((r.get("region") for r in recs if r.get("region")), None)
        if reg:
            opts["region"] = reg
        out.append((g, main["id"], opts))
    return out


def transcripts_from_fasta(recs: List[dict]) -> List[Transcript]:
    return [Transcript(accession=r["id"], sequence=r["seq"],
                       description=r.get("desc") or r["id"], is_coding=True, is_nmd=False,
                       exon_junctions=list(r.get("junctions") or []),
                       exon_count=len(r.get("junctions") or []) + 1) for r in recs]


def read_genes_file(path: str) -> List[Tuple[str, Optional[str], dict]]:
    with open(path, encoding="utf-8") as fh:
        return parse_gene_lines(fh.readlines())


def _query3(q) -> Tuple[str, Optional[str], dict]:
    """A query from a project or from the window: (gene, accession) or (gene,
    accession, options)."""
    q = list(q) + [None, None]
    return q[0], q[1], dict(q[2] or {}) if isinstance(q[2], dict) else {}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent("""\
            RT-qPCR primers: --mode main (the MANE main variant, a primer on an
            E-E junction is mandatory) or --mode pan (version 1: the total
            expression of all coding variants). Criteria: Primer-BLAST,
            Primer3/SantaLucia, MIQE. The default organism: Homo sapiens (9606).
        """))
    p.add_argument("genes_positional", nargs="?", metavar="GENES.txt",
                   help="Plik z genami (to samo co --genes-file) — najprostsze uzycie")
    p.add_argument("--mode", choices=["main", "pan"], default="main",
                   help="'main' = tylko wariant glowny (dom.); 'pan' = wersja 1, "
                        "wszystkie warianty kodujace (laczna ekspresja)")
    p.add_argument("--profile", choices=["restrykcyjny", "standard"], default="restrykcyjny",
                   help="'restrykcyjny' (domyslny): struktury w warunkach reakcji, ostre progi, "
                        "koniec 3' <= 3 pary, bez luzowania, dostepnosc matrycy. 'standard': progi Primer3 "
                        "w warunkach domyslnych")
    src = p.add_argument_group("Zrodlo genow")
    src.add_argument("--genes-file", help="Plik: 'GEN' lub 'GEN AKCESJA_WARIANTU' na linie")
    src.add_argument("--gene-id", help="Pojedynczy Gene ID lub symbol")
    src.add_argument("--main-accession", default=None,
                     help="Recznie wskazany wariant glowny dla --gene-id")
    src.add_argument("--gb", help="Plik GenBank z anotacja egzonow (1 gen) — zamiast "
                                  "--local-db")
    src.add_argument("--local-db", default=None,
                     help="Lokalny indeks RefSeq (refseq_rna.sqlite z pobranych danych "
                          "organizmu) — podstawowe zrodlo sekwencji")

    org = p.add_argument_group("Organizm (TYLKO przy starcie)")
    org.add_argument("--organism", default=DEFAULT_ORGANISM)
    org.add_argument("--taxid", type=int, default=DEFAULT_TAXID)
    org.add_argument("--host-blast-db", default=None,
                     help="Baza BLAST RNA gospodarza (np. człowiek dla patogenu)")
    org.add_argument("--host-genome-db", default=None,
                     help="Baza BLAST genomowa gospodarza (opcjonalnie)")
    org.add_argument("--host-name", default="")
    org.add_argument("--intronless", action="store_true",
                     help="Organizm bez intronów (bakterie, wirusy) — pary bez złącza")
    org.add_argument("--data-version", default="",
                     help="Opis wersji danych (genom, wydanie adnotacji) — do raportu")

    prm = p.add_argument_group("Parametry starterow (Primer3)")
    prm.add_argument("--tm-opt", type=float, default=60.0)
    prm.add_argument("--tm-min", type=float, default=58.0)
    prm.add_argument("--tm-max", type=float, default=62.0)
    prm.add_argument("--tm-diff", type=float, default=2.0, help="Max roznica Tm F/R")
    prm.add_argument("--amplicon-min", type=int, default=70)
    prm.add_argument("--amplicon-max", type=int, default=150)
    prm.add_argument("--gc-clamp", type=int, default=1)
    prm.add_argument("--max-end-gc", type=int, default=3,
                     help="Max G/C w ostatnich 5 nt konca 3'")
    prm.add_argument("--num-return", type=int, default=None,
                     help="Kandydaci Primer3 na zlacze i krok (dom.: 100 restrykcyjny / 50 standard)")
    prm.add_argument("--max-report", type=int, default=15, help="Ile par pokazac w raporcie")
    prm.add_argument("--detection", choices=["qpcr", "gel", "dpcr"], default="qpcr",
                     help="Wykrywanie produktu: qpcr (domyślnie), gel = PCR klasyczny "
                          "(dłuższe amplikony; bez krzywej topnienia, struktury amplikonu "
                          "i dostępności matrycy; bez sondy) albo dpcr = cyfrowy PCR "
                          "(krótkie amplikony, odczyt końcowy — bez krzywej topnienia)")
    prm.add_argument("--material", choices=["standard", "ffpe", "oligodt"], default="standard",
                     help="Material / odwrotna transkrypcja: standard; ffpe = zdegradowane RNA "
                          "(amplikon <= 100 bp); oligodt = RT z oligo(dT) (amplikon w ostatnich "
                          "1500 nt transkryptu, gdy to mozliwe)")

    cond = p.add_argument_group("Warunki PROJEKTOWANIA (domyslne Primer3/Primer-BLAST — "
                                "Tm starterow porownywalne z literatura)")
    cond.add_argument("--mv", type=float, default=50.0, help="Kationy jednowartosciowe [mM]")
    cond.add_argument("--dv", type=float, default=1.5, help="Mg2+ [mM]")
    cond.add_argument("--dntp", type=float, default=0.6, help="dNTP [mM]")
    cond.add_argument("--dna-conc", type=float, default=50.0, help="Stezenie startera [nM]")
    lab = p.add_argument_group("Warunki REAKCJI w laboratorium (ocena struktur; wpisz wartosci "
                               "z karty mastermiksu)")
    lab.add_argument("--lab-mg", type=float, default=3.0, help="Mg2+ w reakcji [mM] (dom. 3)")
    lab.add_argument("--lab-mv", type=float, default=50.0, help="K+/Na+ w reakcji [mM]")
    lab.add_argument("--lab-dntp", type=float, default=0.8, help="dNTP w reakcji [mM]")
    lab.add_argument("--lab-primer-nm", type=float, default=500.0,
                     help="Stezenie KAZDEGO startera w reakcji [nM] (dom. 500)")
    lab.add_argument("--lab-ta", type=float, default=60.0,
                     help="Temperatura przylaczania [°C] (struktura matrycy)")

    eej = p.add_argument_group("Zlacze ekson-ekson (OBOWIAZKOWE; Primer-BLAST)")
    eej.add_argument("--eej-min-5p", type=int, default=7, help="Min nt po stronie 5' zlacza")
    eej.add_argument("--eej-min-3p", type=int, default=4, help="Min nt po stronie 3' zlacza")
    eej.add_argument("--eej-max-3p", type=int, default=8,
                     help="Max nt po stronie 3' zlacza ('Max 3' match' Primer-BLAST)")
    eej.add_argument("--unique-flank", type=int, default=12,
                     help="Okno ±nt do testu unikalnosci/wspolnosci zlacza")
    pan = p.add_argument_group("Tryb pan (wersja 1)")
    pan.add_argument("--common-kmer", type=int, default=20,
                     help="Dlugosc k-meru przy wyznaczaniu regionow wspolnych")
    pan.add_argument("--pan-no-junction-off", dest="pan_allow_no_junction",
                     action="store_false",
                     help="Nie pokazuj par bez ochrony gDNA (oba startery w jednym egzonie)")

    st = p.add_argument_group("Struktury drugorzedowe (puste = wartosc z profilu)")
    st.add_argument("--max-hairpin-tm", type=float, default=None)
    st.add_argument("--max-dimer-tm", type=float, default=None)
    st.add_argument("--max-end-dimer-tm", type=float, default=None,
                    help="Max Tm dimeru zakotwiczonego na 3' (F/F, R/R, F/R, R/F)")
    st.add_argument("--max-3prime-pairs", type=int, default=None,
                    help="Max ciaglych par na koncu 3' (dom. wg profilu: restrykcyjny 3, "
                         "standard 2 -> 3)")
    st.add_argument("--max-site-pair-prob", type=float, default=None,
                    help="Max P(sparowania) matrycy naprzeciw konca 3' startera (1.0 = wylacz)")
    st.add_argument("--max-poly-x", type=int, default=4)
    st.add_argument("--max-dinuc-repeats", type=int, default=3)

    sp = p.add_argument_group("Specyficznosc (regula Primer-BLAST)")
    sp.add_argument("--spec-total-mm", type=int, default=2)
    sp.add_argument("--spec-3p-mm", type=int, default=2)
    sp.add_argument("--spec-3p-window", type=int, default=5)
    sp.add_argument("--ignore-mm", type=int, default=6)
    sp.add_argument("--max-target-size", type=int, default=4000)
    sp.add_argument("--ignore-predicted", action="store_true",
                    help="Pomijaj warianty przewidywane XM_/XR_ w ocenie specyficznosci")
    sp.add_argument("--require-main-specific", action="store_true",
                    help="Odrzucaj pary dajace produkt na innych wariantach genu")

    bl = p.add_argument_group("Off-target (lokalny blastn)")
    bl.add_argument("--no-blast", action="store_true")
    bl.add_argument("--blast-db", default=None, help="Baza RefSeq RNA (np. GRCh38_latest_rna)")
    bl.add_argument("--blast-genome-db", default=None,
                    help="Opcjonalna baza genomowa — test gDNA / pseudogenow przetworzonych")
    bl.add_argument("--blast-top", type=int, default=0, help="Ile najlepszych par (0 = wszystkie)")
    bl.add_argument("--blast-threads", type=int, default=4)
    bl.add_argument("--blast-word-size", type=int, default=7)
    bl.add_argument("--blast-evalue", type=float, default=30000.0)
    bl.add_argument("--blast-max-targets", type=int, default=50000)
    bl.add_argument("--blast-timeout", type=int, default=3600)
    bl.add_argument("--blast-genome-timeout", type=int, default=7200,
                    help="Limit czasu blastn na bazie genomowej [s]")
    asy = p.add_argument_group("Kontrole testu (SNP, sonda)")
    asy.add_argument("--no-snp", dest="snp_check", action="store_false",
                     help="Bez kontroli SNP (Ensembl REST, wymaga internetu)")
    asy.add_argument("--snp-maf", type=float, default=0.01,
                     help="Minimalna czestosc (MAF) wariantu uznawanego za czesty")
    asy.add_argument("--probe-type", choices=["standard", "dq"], default="standard",
                     help="Rodzaj sondy: standard (TaqMan), dq (podwojnie "
                          "wygaszana)")
    asy.add_argument("--probe", action="store_true",
                     help="Zaprojektuj takze sonde hydrolizujaca (TaqMan)")
    p.add_argument("--outdir", default="results")
    p.add_argument("--lang", choices=["pl", "en"], default="pl",
                   help="Język logu i raportów (pl/en)")
    return p


def parse_args(argv=None):
    return build_parser().parse_args(argv)


def default_args(**overrides):
    """The default arguments (as from a command line with no options) +
    overrides — for the program window."""
    a = parse_args([])
    for k, v in overrides.items():
        setattr(a, k, v)
    return a


PROFILES = {
    # structures in reaction conditions; thresholds stricter than the Primer3
    # defaults [6]
    # the 3' end rule: <= 3 contiguous Watson-Crick pairs (since 2.0.0; before that
    # <= 2 with G·T —
    # in the PrimerBank benchmark that flagged 89 % of the pairs that worked:
    # BENCHMARK.md)
    "restrykcyjny": dict(eval_at_lab=True, max_hairpin_tm=40.0, max_dimer_tm=40.0,
                         max_end_dimer_tm=30.0, count_wobble=False, max_3prime_pairs=3,
                         allow_relax_3p=False,
                         max_site_pair_prob=0.5, num_return=100),
    # thresholds close to the Primer3 defaults, in the Primer3 default conditions
    "standard": dict(eval_at_lab=False, max_hairpin_tm=45.0, max_dimer_tm=45.0,
                     max_end_dimer_tm=35.0, count_wobble=False, max_3prime_pairs=2,
                     allow_relax_3p=True,
                     max_site_pair_prob=1.0, num_return=50),
}


def apply_profile(a) -> None:
    try:                  # BLAST+ from the program's folder (when it is not on PATH)
        from gyracore_primer.system import blast
        blast.ensure_path(getattr(a, "cfg", None))
    except Exception:                                        # noqa: BLE001
        pass
    for k, v in PROFILES[a.profile].items():
        if getattr(a, k, None) is None:
            setattr(a, k, v)
    if getattr(a, "genes_positional", None) and not a.genes_file:
        a.genes_file = a.genes_positional
    if getattr(a, "detection", "qpcr") == "gel":
        a.probe = False                  # conventional PCR — no hydrolysis probe
    if getattr(a, "detection", "qpcr") == "dpcr":
        # digital PCR: an end-point reading, so a short amplicon (better efficiency in a
        # partition)
        a.amplicon_max = min(a.amplicon_max, 200)
    if getattr(a, "material", "standard") == "ffpe":
        # degraded RNA (FFPE): short amplicons [24]
        a.amplicon_max = min(a.amplicon_max, 100)
        a.amplicon_min = min(a.amplicon_min, 60)
    if a.max_3prime_pairs > 3:
        log("--max-3prime-pairs > 3 przekracza wartosc domyslna Primer3 — ustawiam 3", "WARN")
        a.max_3prime_pairs = 3
    if not hasattr(a, "local_db"):
        a.local_db = None


def check_dependencies() -> List[str]:
    return [n for n, ok in (("biopython", HAVE_BIOPYTHON), ("primer3-py", HAVE_PRIMER3),
                            ("numpy", HAVE_NUMPY)) if not ok]


def parse_genes_text(text: str) -> List[Tuple[str, Optional[str], dict]]:
    """Like read_genes_file, but from text (the field in the program window)."""
    return parse_gene_lines(text.splitlines())


def run_batch(queries: List[Tuple[str, Optional[str]]], a,
              on_gene_done=None) -> List[GeneResult]:
    """Processes the gene list and writes the reports. on_gene_done(GeneResult,
    i, n) is called after every gene. a.cancel_event (threading.Event)
    cancels."""
    apply_profile(a)
    try:
        from gyracore_primer import i18n
        i18n.set_lang(getattr(a, "lang", "pl"))
    except ImportError:
        pass
    queries = [_query3(q) for q in queries]
    # sequences come only from files on disk; a missing source ends with a
    # readable error, not with a silent download in the middle of the computation
    all_fasta = bool(queries) and all(q[2].get("fasta") for q in queries)
    all_dna = bool(queries) and all(q[2].get("dna") for q in queries)
    if all_fasta:
        log("Zrodlo sekwencji: wlasne sekwencje (FASTA)")
    elif all_dna:
        log("Zrodlo sekwencji: cel DNA — wklejona sekwencja regionu albo wspolrzedne "
            "w bazie genomu")
    elif a.local_db:
        log(f"Zrodlo sekwencji: pobrane dane organizmu ({a.local_db})")
    elif a.gb:
        log(f"Zrodlo sekwencji: plik GenBank ({a.gb})")
    else:
        raise ValueError("Nie wskazano zrodla sekwencji: pobrane dane organizmu "
                         "(--local-db), wlasne sekwencje (FASTA), region DNA albo plik "
                         "GenBank (--gb)")
    log(f"Tryb: {MODE_LABELS[a.mode]}")   # tr_log -> EN
    log(f"Profil: {a.profile} | struktury oceniane w warunkach "
        + (f"REAKCJI: Mg2+ {a.lab_mg} mM, dNTP {a.lab_dntp} mM, starter {a.lab_primer_nm} nM"
           if a.eval_at_lab else "domyslnych Primer3")
        + f" | progi: spinka <= {a.max_hairpin_tm}, dimer <= {a.max_dimer_tm}, "
          f"dimer 3' <= {a.max_end_dimer_tm} °C, koniec 3' <= {a.max_3prime_pairs} "
          f"({'z G·T' if a.count_wobble else 'Watson-Crick'})")
    if a.max_site_pair_prob < 1.0 and not HAVE_VIENNA:
        log("Brak ViennaRNA — test dostepnosci matrycy POMINIETY (pip install ViennaRNA)",
            "WARN")
    if not a.blast_db and not a.no_blast:
        log("Brak bazy BLAST RNA: kontrola innych genow NIE zostanie wykonana "
            "(zalecane: GRCh38_latest_rna)", "WARN")
    log(f"Do przetworzenia: {len(queries)} genow -> {[q[0] for q in queries]}")
    os.makedirs(a.outdir, exist_ok=True)
    results: List[GeneResult] = []
    try:
        for i, (q, forced, opts) in enumerate(queries, start=1):
            try:
                g = process_gene(q, forced, a, a.outdir, opts)
            except Cancelled:
                raise
            except Exception as e:
                log(f"Blad przetwarzania '{q}': {type(e).__name__}: {e}", "ERROR")
                g = GeneResult(query=q, symbol=safe_name(q), status="blad", note=str(e),
                               mode=a.mode)
                _write_min_json(g, a.outdir, a)
            results.append(g)
            if on_gene_done:
                on_gene_done(g, i, len(queries))
    except Cancelled:
        log("PRZERWANO — zapisuje raport dla genow juz przetworzonych", "WARN")
    # the summary covers ALL the genes in the folder (a project may have had genes
    # computed earlier) — the order: the existing ones, then the new ones
    try:
        done = {g.symbol for g in results}
        earlier = [g for g, _d in load_results(a.outdir) if g.symbol not in done]
    except Exception:                                        # noqa: BLE001
        earlier = []
    export_summary_tsv(earlier + results, os.path.join(a.outdir, "summary.tsv"))
    # the data record (source, release, SHA-256 sums) — in the project folder and
    # in the report
    try:
        from gyracore_primer.data import provenance
        if getattr(a, "local_db", None):
            dfolder = os.path.dirname(a.local_db)
            org = getattr(a, "data_org", None) or {}
            rec = provenance.load(dfolder)
            if org:
                from gyracore_primer.data import organisms
                if rec is None or rec.get("data_version") != organisms.data_version(org):
                    log("Metryczka danych: sumy SHA-256 plików źródłowych (liczone raz)…")
                    rec = provenance.record(dfolder, org)
            if rec:
                provenance.add_to_project(a.outdir, rec, a.mode)
    except Exception as e:                                   # noqa: BLE001
        log(f"Metryczka danych nieudana: {type(e).__name__}: {e}", "WARN")
    try:
        from gyracore_primer import report
        report.write_index(a.outdir, run_info={
            "mode": a.mode, "mode_label": MODE_LABELS[a.mode], "organism": a.organism,
            "profile": a.profile, "n_queries": len(queries)})
    except Exception as e:
        log(f"Raport zbiorczy HTML nieudany: {type(e).__name__}: {e}", "WARN")
    log("═" * 70)
    crit = "pan-izoformowa" if a.mode == "pan" else "specyficzna"
    log(f"GOTOWE. Geny z parami: {sum(1 for g in results if g.status == 'ok')}/"
        f"{len(results)} | z para {crit}: {sum(1 for g in results if g.n_specific)}"
        f" | z rekomendowana: {sum(1 for g in results if g.n_recommended)}")
    log(f"Otworz: {os.path.join(a.outdir, 'index.html')}")
    return results


def main():
    a = parse_args()
    missing = check_dependencies()
    if missing:
        log(f"BRAK pakietow: {', '.join(missing)} (pip install {' '.join(missing)})", "ERROR")
        sys.exit(3)
    if not HAVE_OPENPYXL:
        log("BRAK openpyxl — Excel zostanie pominiety", "WARN")
    if a.genes_positional and not a.genes_file:
        a.genes_file = a.genes_positional
    if a.genes_file:
        if not os.path.isfile(a.genes_file):
            log(f"Plik nie istnieje: {a.genes_file}", "ERROR"); sys.exit(2)
        queries = read_genes_file(a.genes_file)
    elif a.gene_id:
        queries = [(a.gene_id, a.main_accession)]
    else:
        log("Podaj plik z genami, --genes-file LUB --gene-id", "ERROR"); sys.exit(2)
    if not queries:
        log("Lista genow jest pusta", "ERROR"); sys.exit(2)
    try:
        run_batch(queries, a)
    except ValueError as e:
        log(str(e), "ERROR")
        sys.exit(2)


if __name__ == "__main__":
    main()
