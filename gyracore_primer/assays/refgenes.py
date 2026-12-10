# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/refgenes.py — candidate reference genes for RT-qPCR
normalization, taken from the literature.

This is NOT a ready choice: MIQE requires normalization to at least two
reference genes whose stability has been checked in the samples of the given
experiment (e.g. geNorm [40], NormFinder [41]). The lists come from the papers
cited; the symbols and Gene IDs were checked in NCBI Gene (2026-11). The source
numbers [n] are shared with hf_methods.REFERENCES.

The module imports neither the engine nor the GUI (it works on Windows and on
Linux).
"""

# The panel of Vandesompele et al. 2002 (geNorm) — studied in human tissues and
# cell lines.
_VANDESOMPELE = [
    ("ACTB", "aktyna β", "actin beta"),
    ("B2M", "β2-mikroglobulina", "beta-2-microglobulin"),
    ("GAPDH", "dehydrogenaza aldehydu 3-fosfoglicerynowego",
     "glyceraldehyde-3-phosphate dehydrogenase"),
    ("HMBS", "syntaza hydroksymetylobilanu", "hydroxymethylbilane synthase"),
    ("HPRT1", "fosforybozylotransferaza hipoksantynowa 1",
     "hypoxanthine phosphoribosyltransferase 1"),
    ("RPL13A", "białko rybosomowe L13a", "ribosomal protein L13a"),
    ("SDHA", "dehydrogenaza bursztynianowa, podjednostka A",
     "succinate dehydrogenase complex subunit A"),
    ("TBP", "białko wiążące kasetę TATA", "TATA-box binding protein"),
    ("UBC", "ubikwityna C", "ubiquitin C"),
    ("YWHAZ", "białko 14-3-3 ζ", "14-3-3 protein zeta"),
]

# Orthologue symbols (NCBI Gene): mouse Hprt → Hprt1 (Gene ID 15452).
_MOUSE = {"ACTB": "Actb", "B2M": "B2m", "GAPDH": "Gapdh", "HMBS": "Hmbs", "HPRT1": "Hprt1",
          "RPL13A": "Rpl13a", "SDHA": "Sdha", "TBP": "Tbp", "UBC": "Ubc", "YWHAZ": "Ywhaz"}

# key: genus + species (the first two words of the organism name, lowercase)
PANELS = {
    "homo sapiens": {
        "source": "[40]",
        "pl": "Panel 10 genów, dla którego Vandesompele i in. (2002) opracowali metodę geNorm "
              "(różne tkanki człowieka). Jeden gen referencyjny dawał duże błędy w znacznej "
              "części próbek — autorzy zalecają średnią geometryczną kilku starannie wybranych, "
              "najstabilniejszych w danym materiale genów.",
        "en": "The 10-gene panel on which Vandesompele et al. (2002) developed the geNorm method "
              "(various human tissues). A single reference gene gave large errors in a "
              "significant proportion of samples — the authors recommend the geometric mean of "
              "several carefully selected genes that are most stable in the given material.",
        "genes": [(s, pl, en, "") for s, pl, en in _VANDESOMPELE],
        "avoid": [],
    },
    "mus musculus": {
        "source": "[40]",
        "pl": "Ortologi panelu Vandesompele i in. (2002). Panel badano u człowieka — źródło "
              "nie potwierdza stabilności tych genów u myszy; sprawdź ją w swoich próbkach.",
        "en": "Orthologs of the Vandesompele et al. (2002) panel. The panel was tested in human "
              "— the source does not confirm the stability of these genes in mouse; check it "
              "in your samples.",
        "genes": [(_MOUSE[s], pl, en, "") for s, pl, en in _VANDESOMPELE],
        "avoid": [],
    },
    "rattus norvegicus": {
        "source": "[40]",
        "pl": "Ortologi panelu Vandesompele i in. (2002). Panel badano u człowieka — źródło "
              "nie potwierdza stabilności tych genów u szczura; sprawdź ją w swoich próbkach.",
        "en": "Orthologs of the Vandesompele et al. (2002) panel. The panel was tested in human "
              "— the source does not confirm the stability of these genes in rat; check it in "
              "your samples.",
        "genes": [(_MOUSE[s], pl, en, "") for s, pl, en in _VANDESOMPELE],
        "avoid": [],
    },
    "saccharomyces cerevisiae": {
        "source": "[42]",
        "pl": "Teste i in. (2009), analiza geNorm: ekspresja stabilna niezależnie od warunków "
              "hodowli i szczepu. Autorzy odradzają często używane ACT1, PDA1, TDH3 i RDN18.",
        "en": "Teste et al. (2009), geNorm analysis: expression stable regardless of growth "
              "conditions and strain. The authors discourage the commonly used ACT1, PDA1, TDH3 "
              "and RDN18.",
        "genes": [("ALG9", "mannozylotransferaza", "mannosyltransferase", ""),
                  ("TAF10", "podjednostka TFIID", "TFIID subunit", ""),
                  ("TFC1", "podjednostka TFIIIC", "TFIIIC subunit", ""),
                  ("UBC6", "enzym sprzęgający ubikwitynę", "ubiquitin-conjugating enzyme", "")],
        "avoid": ["ACT1", "PDA1", "TDH3", "RDN18"],
    },
    "arabidopsis thaliana": {
        "source": "[43]",
        "pl": "Geny ze stabilniejszą ekspresją niż tradycyjne geny referencyjne w rozwoju "
              "i w różnych warunkach (Czechowski i in. 2005); wyrażane na niższym poziomie "
              "niż tradycyjne geny referencyjne.",
        "en": "Genes with more stable expression than traditional reference genes across "
              "development and conditions (Czechowski et al. 2005); expressed at lower levels "
              "than traditional reference genes.",
        "genes": [("PP2AA3", "fosfataza białkowa 2A, podjednostka A3 (AT1G13320)",
                   "protein phosphatase 2A subunit A3 (AT1G13320)", ""),
                  ("PEX4", "enzym sprzęgający ubikwitynę UBC21 (AT5G25760)",
                   "ubiquitin-conjugating enzyme UBC21 (AT5G25760)", ""),
                  ("AT4G34270", "białko podobne do TIP41", "TIP41-like protein", "")],
        "avoid": [],
    },
    "danio rerio": {
        "source": "[44]",
        "pl": "McCurley i Callard (2008), analiza geNorm: kolejność stabilności zależała od "
              "warunków — wybierz geny pasujące do swojego doświadczenia. 18S rRNA (stabilny "
              "w rozwoju i tkankach) nie ma ogona poly(A) i nie jest transkryptem RefSeq mRNA, "
              "więc nie ma go na liście.",
        "en": "McCurley and Callard (2008), geNorm analysis: the stability ranking depended on "
              "the conditions — choose the genes that match your experiment. 18S rRNA (stable "
              "in development and tissues) has no poly(A) tail and is not a RefSeq mRNA, so it "
              "is not listed.",
        "genes": [("eef1a1l1", "czynnik elongacji 1α (ef1a)", "elongation factor 1 alpha (ef1a)",
                   "rozwój, tkanki i substancje chemiczne|development, tissues and chemicals"),
                  ("b2m", "β2-mikroglobulina", "beta-2-microglobulin",
                   "rozwój i tkanki (niestabilny po substancjach chemicznych)|development and "
                   "tissues (unstable after chemicals)"),
                  ("actb1", "aktyna β1 (bactin1)", "actin beta 1 (bactin1)",
                   "substancje chemiczne|chemicals"),
                  ("tuba1b", "tubulina α1b (tuba1)", "tubulin alpha 1b (tuba1)",
                   "substancje chemiczne (zmienny w rozwoju i tkankach)|chemicals (variable in "
                   "development and tissues)")],
        "avoid": ["gapdh", "tbp"],
    },
}

WARNING_PL = ("MIQE: normalizuj do co najmniej dwóch genów referencyjnych i sprawdź ich "
              "stabilność w swoich próbkach (np. geNorm [40] albo NormFinder [41]) — każdy "
              "gen może być niestabilny w danej tkance lub po danym traktowaniu. To lista "
              "kandydatów z literatury, nie gotowy wybór [5].")
WARNING_EN = ("MIQE: normalize to at least two reference genes and check their stability in "
              "your samples (e.g. geNorm [40] or NormFinder [41]) — any gene can be unstable "
              "in a given tissue or treatment. This is a list of literature candidates, not a "
              "ready choice [5].")


def panel_key(org) -> str:
    """Rodzaj + gatunek z profilu organizmu („Saccharomyces cerevisiae S288C” → klucz)."""
    name = (org or {}).get("name") or ""
    if (org or {}).get("species"):
        name = str(org["species"]).replace("_", " ")
    return " ".join(name.lower().split()[:2])


def panel_for(org):
    """The candidate list for an organism, or None (no list)."""
    return PANELS.get(panel_key(org))


def gene_condition(cond: str, en: bool) -> str:
    if not cond:
        return ""
    pl, _, eng = cond.partition("|")
    return (eng or pl) if en else pl


def add_to_text(text: str, symbols) -> tuple:
    """Appends symbols at the end of the gene list (no duplicates; the comparison
    ignores case and looks at the first word of each line). Returns (new text,
    number appended)."""
    have = set()
    for line in (text or "").splitlines():
        s = line.split("#", 1)[0].strip().replace(",", " ").replace(";", " ")
        if s:
            have.add(s.split()[0].upper())
    new = [s for s in symbols if s.upper() not in have]
    if not new:
        return text, 0
    base = (text or "").rstrip("\n")
    return (base + "\n" if base else "") + "\n".join(new), len(new)


REFERENCES = [
    ("[40]", "Vandesompele J et al. Accurate normalization of real-time quantitative RT-PCR "
             "data by geometric averaging of multiple internal control genes. Genome Biol "
             "2002;3(7):research0034."),
    ("[41]", "Andersen CL, Jensen JL, Ørntoft TF. Normalization of real-time quantitative "
             "reverse transcription-PCR data: a model-based variance estimation approach to "
             "identify genes suited for normalization, applied to bladder and colon cancer data "
             "sets. Cancer Res 2004;64(15):5245–5250."),
    ("[42]", "Teste MA et al. Validation of reference genes for quantitative expression "
             "analysis by real-time RT-PCR in Saccharomyces cerevisiae. BMC Mol Biol "
             "2009;10:99."),
    ("[43]", "Czechowski T et al. Genome-wide identification and testing of superior reference "
             "genes for transcript normalization in Arabidopsis. Plant Physiol "
             "2005;139(1):5–17."),
    ("[44]", "McCurley AT, Callard GV. Characterization of housekeeping genes in zebrafish: "
             "male-female differences and effects of tissue type, developmental stage and "
             "chemical treatment. BMC Mol Biol 2008;9:102."),
]
