# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/organisms.py — organisms: the RefSeq reference genome with
its annotation.

The program designs primers for any organism that has a genome with a
transcript annotation in NCBI RefSeq (the NCBI Eukaryotic Genome Annotation
Pipeline). For such a genome NCBI publishes the same files in one FTP
directory:

    <GCF>_<assembly>_rna.gbff.gz      RefSeq transcripts (GenBank, with exons)
    <GCF>_<assembly>_rna.fna.gz       RefSeq transcripts (FASTA, the RNA BLAST
                                      database)
    <GCF>_<assembly>_genomic.gff.gz   the genome annotation (the exon structure)
    <GCF>_<assembly>_genomic.fna.gz   the genome (an optional gDNA BLAST
                                      database)

The search: name → taxid (NCBI Datasets / E-utilities taxonomy) → the RefSeq
reference genome with an annotation (NCBI Datasets; E-utilities assembly as a
fallback) → a check that the files exist on the server.

Human uses the GRCh38_latest directory (as in earlier versions), so that
existing data and databases stay valid.
"""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request
from typing import Callable, Dict, List, Optional

NCBI_FTP = "https://ftp.ncbi.nlm.nih.gov"
DATASETS = "https://api.ncbi.nlm.nih.gov/datasets/v2"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
#: how the program introduces itself to the NCBI servers — the program name
#: alone,
#: with no user data (NCBI asks for a "tool" parameter in E-utilities)
TOOL = "GyraCorePrimerDesign"
UA = {"User-Agent": "GyraCore-PrimerDesign"}

_H_DIR = f"{NCBI_FTP}/refseq/H_sapiens/annotation/GRCh38_latest/refseq_identifiers"
RELEASES = f"{NCBI_FTP}/genomes/all/annotation_releases"
# Human before a particular release is chosen: the "GRCh38_latest" directory
# (NCBI swaps
# the files in it at every release) — when downloading, the program first works
# out which
# release that is (pin_release) and stores the data in that version's folder.
HUMAN = {
    "name": "Homo sapiens", "taxid": 9606, "common": "",
    "assembly": "GCF_000001405.40", "assembly_name": "GRCh38",
    "source": "ncbi", "species": "Homo_sapiens", "release": "latest", "release_date": "",
    "slug": "Homo_sapiens/GRCh38_latest",
    "urls": {"rna_gbff": f"{_H_DIR}/GRCh38_latest_rna.gbff.gz",
             "rna_fna": f"{_H_DIR}/GRCh38_latest_rna.fna.gz",
             "genomic_fna": f"{_H_DIR}/GRCh38_latest_genomic.fna.gz",
             "genomic_gff": f"{_H_DIR}/GRCh38_latest_genomic.gff.gz"},
    "rna_db": "GRCh38_latest_rna", "genome_db": "GRCh38_latest_genomic",
    "mrna_prot": f"{NCBI_FTP}/refseq/H_sapiens/mRNA_Prot",
    "annotation": "NCBI RefSeq (GRCh38_latest)",
}

# Species for quick selection (NCBI Taxonomy taxids). The genome and the
# annotation are looked up live, so the list needs no updating at new releases.
PRESETS = [
    ("Homo sapiens", 9606, "człowiek", "human"),
    ("Mus musculus", 10090, "mysz", "mouse"),
    ("Rattus norvegicus", 10116, "szczur", "rat"),
    ("Danio rerio", 7955, "danio pręgowany", "zebrafish"),
    ("Gallus gallus", 9031, "kura", "chicken"),
    ("Sus scrofa", 9823, "świnia", "pig"),
    ("Bos taurus", 9913, "bydło", "cattle"),
    ("Ovis aries", 9940, "owca", "sheep"),
    ("Canis lupus familiaris", 9615, "pies", "dog"),
    ("Macaca mulatta", 9544, "makak rezus", "rhesus macaque"),
    ("Oryctolagus cuniculus", 9986, "królik", "rabbit"),
    ("Xenopus tropicalis", 8364, "żaba szponiasta", "western clawed frog"),
    ("Drosophila melanogaster", 7227, "muszka owocowa", "fruit fly"),
    ("Caenorhabditis elegans", 6239, "nicień C. elegans", "C. elegans"),
    ("Arabidopsis thaliana", 3702, "rzodkiewnik", "thale cress"),
]

# The further groups of the list: (name, taxid, PL, EN, source). Reference
# strains of bacteria
# and viruses have their own taxid (the RefSeq reference genome belongs to the
# strain).
PRESET_GROUPS = [
    ("Zwierzęta i rośliny — NCBI RefSeq", "Animals and plants — NCBI RefSeq", [
        (n, t, pl, en, "ncbi") for n, t, pl, en in PRESETS]),
    ("Bakterie — bez intronów", "Bacteria — no introns", [
        ("Escherichia coli K-12 MG1655", 511145, "pałeczka okrężnicy", "E. coli", "ncbi"),
        ("Staphylococcus aureus NCTC 8325", 93061, "gronkowiec złocisty",
         "Staphylococcus aureus", "ncbi"),
        ("Pseudomonas aeruginosa PAO1", 208964, "pałeczka ropy błękitnej",
         "Pseudomonas aeruginosa", "ncbi"),
        ("Mycobacterium tuberculosis H37Rv", 83332, "prątek gruźlicy", "tubercle bacillus",
         "ncbi"),
        ("Salmonella Typhimurium LT2", 99287, "pałeczka Salmonella", "Salmonella", "ncbi"),
        ("Bacillus subtilis 168", 224308, "laseczka sienna", "hay bacillus", "ncbi"),
        ("Listeria monocytogenes EGD-e", 169963, "listeria", "Listeria", "ncbi")]),
    ("Wirusy — bez intronów", "Viruses — no introns", [
        ("SARS-CoV-2", 2697049, "koronawirus SARS-CoV-2", "SARS-CoV-2", "ncbi"),
        ("HIV-1", 11676, "ludzki wirus niedoboru odporności", "human immunodeficiency virus",
         "ncbi"),
        ("Hepatitis B virus", 10407, "wirus zapalenia wątroby typu B", "hepatitis B virus",
         "ncbi"),
        ("Influenza A virus (A/Puerto Rico/8/1934 H1N1)", 211044, "wirus grypy A",
         "influenza A virus", "ncbi"),
        ("Human papillomavirus 16", 333760, "wirus brodawczaka HPV16", "HPV16", "ncbi"),
        ("Human cytomegalovirus", 10359, "cytomegalowirus", "cytomegalovirus", "ncbi")]),
    ("Grzyby i pierwotniaki", "Fungi and protists", [
        ("Saccharomyces cerevisiae S288C", 559292, "drożdże piekarnicze", "baker's yeast",
         "ncbi"),
        ("Candida albicans SC5314", 237561, "Candida albicans", "Candida albicans", "ncbi"),
        ("Aspergillus fumigatus Af293", 330879, "kropidlak popielaty", "Aspergillus fumigatus",
         "ncbi"),
        ("Plasmodium falciparum 3D7", 36329, "zarodziec sierpowy", "malaria parasite",
         "ncbi")]),
    ("Rośliny — Ensembl Plants", "Plants — Ensembl Plants", [
        ("Oryza sativa", 39947, "ryż", "rice", "ensembl"),
        ("Zea mays", 4577, "kukurydza", "maize", "ensembl"),
        ("Solanum lycopersicum", 4081, "pomidor", "tomato", "ensembl"),
        ("Triticum aestivum", 4565, "pszenica", "bread wheat", "ensembl")]),
]
PRESETS = PRESETS + [(n, t, pl, en) for _g, _ge, lst in PRESET_GROUPS[1:]
                     for n, t, pl, en, _s in lst]
PRESET_SOURCE = {t: s_ for _g, _ge, lst in PRESET_GROUPS for _n, t, _pl, _en, s_ in lst}
PRESET_NAME = {t: n for n, t, _pl, _en in PRESETS}

# The choice of the main variant depends on which sets of reference transcripts
# exist for the organism.
SELECT_SETS = {9606: "MANE Select", 10090: "RefSeq Select"}


def select_basis(taxid: int) -> str:
    """The strongest basis for choosing the main variant of an organism."""
    return SELECT_SETS.get(int(taxid or 0), "heurystyka")


def lineage(taxid: int) -> str:
    """Linia taksonomiczna z NCBI Taxonomy (np. „cellular organisms; Bacteria; …”)."""
    p = {"db": "taxonomy", "id": str(int(taxid)), "tool": TOOL}
    xml = _open(f"{EUTILS}/efetch.fcgi?" + urllib.parse.urlencode(p)).decode("utf-8", "replace")
    m = re.search(r"<Lineage>([^<]*)</Lineage>", xml)
    return m.group(1) if m else ""


def intronless_taxon(taxid: int) -> bool:
    """Bacteria, archaea and viruses — intronless genes (primers without a
    junction)."""
    try:
        lin = lineage(taxid)
    except Exception:                                        # noqa: BLE001
        return False
    parts = {x.strip() for x in lin.split(";")}
    return bool(parts & {"Bacteria", "Archaea", "Viruses"})


def species_slug(name: str) -> str:
    """Folder gatunku: data/organisms/<Gatunek>/<wersja>."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "").strip()).strip("_") or "organism"


def safe_part(s: str) -> str:
    """A piece of a folder name: only characters that are safe on every system.

    One place for the whole program — `data/migrate.py` and `data/custom.py`
    have to compute this name in exactly the same way, otherwise after a
    migration the program would look for the data in a differently named folder.
    """
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s or "").strip("_")


_safe = safe_part                        # a short name for use inside this module


#: the parts of an organism's data the program computes with — the keys are the
#: same as
#: w ustawieniach i w opisie danych projektu
ASSETS = ("local_index", "blast_db", "genome_db")

ASSET_LABELS = {
    "local_index": "Indeks sekwencji",
    "blast_db": "Baza BLAST RNA",
    "genome_db": "Baza BLAST genomowa",
}


def has_genome(o: Optional[Dict]) -> bool:
    """Whether this organism has anywhere to take a genome sequence from.

    Without it the genomic database cannot be built (the gDNA and pseudogene
    test, design on a DNA region, SNPs from coordinates) — and there is no point
    asking for it.
    """
    o = o or {}
    if o.get("source") == "custom":
        return bool((o.get("files") or {}).get("genome"))
    if "urls" in o:
        return bool((o.get("urls") or {}).get("genomic_fna"))
    return True                      # profil sprzed 1.26.0: nie wiadomo, nie blokujemy


def has_asset(o: Optional[Dict], key: str) -> bool:
    """Whether an organism CAN have a given part of the data (not: whether it has
    it on disk)."""
    return has_genome(o) if key == "genome_db" else key in ASSETS


def asset_reason(o: Optional[Dict], key: str) -> str:
    """Why that part cannot be had — an empty string when it can."""
    if has_asset(o, key):
        return ""
    o = o or {}
    if o.get("source") == "custom":
        return "organizm dodany z samego transkryptomu, bez pliku genomu"
    if o.get("source") == "ensembl":
        return "to wydanie Ensembl nie udostępnia pliku genomu (DNA toplevel)"
    return "ten organizm nie ma pliku genomu"


def species_key(o: Dict) -> str:
    """Klucz gatunku (grupuje wersje danych jednego organizmu)."""
    return o.get("species") or species_slug(o.get("name", ""))


def version_label(o: Dict) -> str:
    """A short description of the data version, e.g. "GRCm39 · RS_2024_02
    (2024-02)"."""
    if o.get("source") == "custom":
        return f"{o.get('assembly_name', '')} · " + ("transkryptom" if o.get("kind") ==
                                                       "transcriptome" else "własne pliki")
    if o.get("source") == "ensembl":
        return f"{o.get('assembly_name', '')} · {o.get('release', '')}"
    rel = o.get("release") or ""
    if rel == "latest":
        rel = "najnowsze w NCBI"
    elif rel.startswith("downloaded_"):
        rel = "pobrane " + rel[len("downloaded_"):] + " (wydanie nieznane)"
    date = o.get("release_date") or ""
    return " · ".join(x for x in (o.get("assembly_name", ""),
                                  rel + (f" ({date})" if date and date not in rel else ""))
                      if x)


def data_version(o: Dict) -> str:
    """The full description of the data version for the project and the report
    (for the methods section of a paper)."""
    if o.get("source") == "custom":
        files = ", ".join(os.path.basename(v) for v in (o.get("files") or {}).values())
        return f"{o.get('name')}: własne pliki ({o.get('assembly_name', '')}; {files})"
    if o.get("source") == "ensembl":
        return (f"{o.get('name')}: {o.get('release', '')}, {o.get('assembly_name', '')}"
                + (f" ({o['assembly']})" if o.get("assembly") else "")).strip()
    rel = o.get("release") or ""
    rel_txt = {"latest": "GRCh38_latest"}.get(rel, rel)
    return (f"{o.get('name')}: {o.get('assembly', '')} {o.get('assembly_name', '')}, "
            f"NCBI RefSeq {rel_txt}" + (f" ({o['release_date']})" if o.get("release_date")
                                        else "")).strip()


def data_release(o: Dict) -> str:
    """The release alone — short, for a single line in the program window.

    data_version() describes the release in full (organism, assembly, date) and
    is meant to stay that way in the project and in the report — in the methods
    section of a paper an abbreviation would not do. Here the point is that it
    has to fit next to the organism name.
    """
    if o.get("source") == "custom":
        return "własne pliki"
    if o.get("source") == "ensembl":
        return (o.get("release") or "Ensembl").strip()
    rel = o.get("release") or ""
    return "RefSeq " + {"latest": "GRCh38_latest"}.get(rel, rel or "—")


def _open(url: str, timeout: float = 25.0, accept: str = "") -> bytes:
    """A request retried on "429 Too Many Requests" (E-utilities without an API
    key: 3 requests/s) and on temporary server errors."""
    import time
    import urllib.error
    hdr = dict(UA, Accept=accept) if accept else UA
    for attempt in range(5):
        try:
            rq = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(rq, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                ra = e.headers.get("Retry-After") if e.headers else None
                time.sleep(float(ra) if ra and ra.isdigit() else 0.7 * (attempt + 1))
                continue
            raise
    raise RuntimeError("brak odpowiedzi serwera")


def _get_json(url: str, timeout: float = 25.0):
    return json.loads(_open(url, timeout, "application/json").decode("utf-8"))


def _eutils(endpoint: str, params: dict):
    # NCBI asks programs to introduce themselves with a "tool" parameter. The program
    # gives
    # its name only — no user data (no e-mail and no API key): looking up an organism
    # is a few requests, and the files go through NCBI Datasets / FTP.
    p = dict(params, retmode="json", tool=TOOL)
    return _get_json(f"{EUTILS}/{endpoint}.fcgi?" + urllib.parse.urlencode(p))


def _head_ok(url: str, timeout: float = 15.0) -> bool:
    try:
        rq = urllib.request.Request(url, headers=UA, method="HEAD")
        with urllib.request.urlopen(rq, timeout=timeout) as r:
            return r.status < 400
    except Exception:                                        # noqa: BLE001
        return False


# ── nazwa → taxid ─────────────────────────────────────────────────────────────
def find_taxid(query: str) -> Dict:
    """Returns {taxid, name}. Accepts a taxid, a Latin name or a name from the
    list."""
    q = (query or "").strip()
    if not q:
        raise ValueError("Podaj nazwę organizmu albo taxid")
    if q.isdigit():
        return {"taxid": int(q), "name": PRESET_NAME.get(int(q), ""),
                "preset": int(q) in PRESET_NAME}
    for name, tid, pl, en in PRESETS:
        if q.lower() in (name.lower(), pl.lower(), en.lower()):
            return {"taxid": tid, "name": name, "preset": True}
    try:
        d = _get_json(f"{DATASETS}/taxonomy/taxon/{urllib.parse.quote(q)}")
        node = (d.get("taxonomy_nodes") or [{}])[0].get("taxonomy") or {}
        if node.get("tax_id"):
            return {"taxid": int(node["tax_id"]), "name": node.get("organism_name", q)}
    except Exception:                                        # noqa: BLE001
        pass
    d = _eutils("esearch", {"db": "taxonomy", "term": f"{q}[Scientific Name]"})
    ids = d.get("esearchresult", {}).get("idlist", [])
    if not ids:
        d = _eutils("esearch", {"db": "taxonomy", "term": q})
        ids = d.get("esearchresult", {}).get("idlist", [])
    if not ids:
        raise ValueError(f"Nie znaleziono organizmu „{q}” w NCBI Taxonomy")
    return {"taxid": int(ids[0]), "name": q}


# ── taxid → the RefSeq reference genome with an annotation ──────────────────
def ftp_dir(accession: str, assembly_name: str) -> str:
    """Katalog FTP genomu: genomes/all/GCF/000/001/635/GCF_000001635.27_GRCm39."""
    m = re.match(r"(GC[AF])_(\d{3})(\d{3})(\d{3})\.\d+$", accession)
    if not m:
        raise ValueError(f"Nieprawidłowa akcesja genomu: {accession}")
    base = f"{accession}_{re.sub(r'[^A-Za-z0-9._-]+', '_', assembly_name)}"
    return f"{NCBI_FTP}/genomes/all/{m.group(1)}/{m.group(2)}/{m.group(3)}/{m.group(4)}/{base}"


def _profile(name: str, taxid: int, acc: str, asm: str, ftp: str, annotation: str,
             common: str = "", release: str = "", release_date: str = "",
             base: str = "") -> Dict:
    base = base or ftp.rstrip("/").rsplit("/", 1)[-1]
    sp = species_slug(name)
    if not release:          # the current genome directory (without a release name): the date checked
        import datetime
        release = "current_" + datetime.date.today().isoformat()
    return {
        "name": name, "taxid": int(taxid), "common": common,
        "assembly": acc, "assembly_name": asm, "source": "ncbi", "species": sp,
        "release": release, "release_date": release_date,
        "slug": f"{sp}/{_safe(asm)}_{_safe(release)}",
        "urls": {"rna_gbff": f"{ftp}/{base}_rna.gbff.gz",
                 "rna_fna": f"{ftp}/{base}_rna.fna.gz",
                 "genomic_fna": f"{ftp}/{base}_genomic.fna.gz",
                 "genomic_gff": f"{ftp}/{base}_genomic.gff.gz"},
        "rna_db": f"{base}_rna", "genome_db": f"{base}_genomic",
        "annotation": annotation or "NCBI RefSeq",
    }


def _datasets_candidates(taxid: int) -> List[dict]:
    """The RefSeq genomes of a species from NCBI Datasets (reference ones with an
    annotation first)."""
    base = f"{DATASETS}/genome/taxon/{taxid}/dataset_report?"
    tries = [{"filters.reference_only": "true", "filters.assembly_source": "refseq",
              "filters.has_annotation": "true"},
             {"filters.reference_only": "true", "filters.assembly_source": "refseq"},
             {"filters.assembly_source": "refseq", "page_size": "20"}]
    for params in tries:
        try:
            d = _get_json(base + urllib.parse.urlencode(params))
        except Exception:                                    # noqa: BLE001
            continue
        out = []
        for r in d.get("reports") or []:
            acc = r.get("accession") or r.get("current_accession") or ""
            if not acc.startswith("GCF_"):
                continue
            ai = r.get("assembly_info") or {}
            org = r.get("organism") or {}
            ann = r.get("annotation_info") or {}
            out.append({"accession": acc, "assembly_name": ai.get("assembly_name", ""),
                        "name": org.get("organism_name", ""),
                        "common": org.get("common_name", ""),
                        "taxid": org.get("tax_id", taxid),
                        "annotation": " ".join(x for x in (ann.get("name"), ann.get(
                            "release_date")) if x),
                        "annotated": bool(ann),
                        "reference": (ai.get("refseq_category") or "").startswith(
                            ("reference", "representative"))})
        out.sort(key=lambda c: (not c["annotated"], not c["reference"]))
        if out:
            return out
    return []


def _eutils_candidates(taxid: int) -> List[dict]:
    ids = []
    # the species and, when the reference genome belongs to a strain (bacteria, e.g.
    # E. coli
    # K-12 MG1655), the lower taxa as well
    ref = ' AND ("reference genome"[filter] OR "representative genome"[filter])'
    # viruses usually carry no "reference/representative" marking — then RefSeq alone
    for scope, filt in (("noexp", ref), ("exp", ref), ("noexp", ""), ("exp", "")):
        term = f"txid{taxid}[Organism:{scope}] AND latest_refseq[filter]{filt}"
        d = _eutils("esearch", {"db": "assembly", "term": term, "retmax": 10})
        ids = d.get("esearchresult", {}).get("idlist", [])
        if ids:
            break
    if not ids:
        return []
    s = _eutils("esummary", {"db": "assembly", "id": ",".join(ids)})
    res = s.get("result", {})
    out = []
    for uid in res.get("uids", []):
        r = res.get(uid, {})
        acc = r.get("assemblyaccession", "")
        if not acc.startswith("GCF_"):
            continue
        props = r.get("propertylist") or []
        out.append({"accession": acc, "assembly_name": r.get("assemblyname", ""),
                    "name": r.get("speciesname", ""), "common": "",
                    "taxid": int(r.get("taxid") or taxid),
                    "ftp": (r.get("ftppath_refseq") or "").replace("ftp://", "https://"),
                    "annotation": "NCBI RefSeq", "annotated": "has_annotation" in props,
                    "reference": "reference-genome" in props or "representative-genome" in
                    props})
    out.sort(key=lambda c: (not c["annotated"], not c["reference"]))
    return out


def resolve(query: str, log: Optional[Callable[[str], None]] = None) -> Dict:
    """A name / taxid → an organism profile (the RefSeq genome with its
    annotation, the file addresses). Raises ValueError when the organism has no
    RefSeq genome with a transcript annotation."""
    say = log or (lambda _m: None)
    t = find_taxid(query)
    taxid = t["taxid"]
    if taxid == 9606:
        say("Szukam najnowszego wydania adnotacji RefSeq człowieka")
        return pin_release(dict(HUMAN, select=select_basis(9606)))
    say(f"Taxid {taxid} — szukam genomu referencyjnego RefSeq z adnotacją")
    cands = _datasets_candidates(taxid)
    if not cands:
        cands = _eutils_candidates(taxid)
    for c in cands[:5]:
        if not c["assembly_name"]:
            continue
        ftp = c.get("ftp") or ftp_dir(c["accession"], c["assembly_name"])
        # from the program's list: a known name (NCBI gives viruses new ICTV species
        # names,
        # np. „Lentivirus humimdef1” dla HIV-1) i taxid z listy
        nm = t["name"] if t.get("preset") else (c["name"] or t["name"] or query)
        prof = _profile(nm, taxid if t.get("preset") else (c.get("taxid") or taxid),
                        c["accession"], c["assembly_name"], ftp, c["annotation"],
                        c.get("common", ""))
        say(f"Sprawdzam pliki: {c['accession']} ({c['assembly_name']})")
        if _head_ok(prof["urls"]["rna_gbff"]):
            prof["select"] = select_basis(prof["taxid"])
            return pin_release(prof)
        if _head_ok(prof["urls"]["genomic_gff"]) and _head_ok(prof["urls"]["genomic_fna"]):
            # bacteria, archaea, viruses (and some eukaryotes): the genome + the GFF
            # annotation,
            # with no transcript file — the transcripts are assembled from the genome
            intronless = intronless_taxon(prof["taxid"])
            ann = c.get("annotation") or ""
            rel = re.sub(r"[^A-Za-z0-9._-]+", "_", ann).strip("_") \
                if ann and ann != "NCBI RefSeq" else ""
            prof = _profile(prof["name"], prof["taxid"], prof["assembly"], prof["assembly_name"],
                            ftp, ann or "NCBI RefSeq", prof.get("common", ""), release=rel)
            prof.update(kind="genome_gff", intronless=intronless,
                        select="jedyny wariant" if intronless else "heurystyka")
            return prof
    raise ValueError("Ten organizm nie ma w NCBI RefSeq genomu z adnotacją transkryptów "
                     "(albo serwer NCBI jest niedostępny) — nie da się zaprojektować starterów "
                     "z kontrolą wariantów i złącz ekson–ekson.")



# ══════════════════════════════════════════════════════════════════════════════
#  WERSJE DANYCH — wydania adnotacji RefSeq (genomes/all/annotation_releases)
# ══════════════════════════════════════════════════════════════════════════════
# Every NCBI annotation release has a permanent directory, e.g.
#   annotation_releases/10090/GCF_000001635.27-RS_2024_02/   (od 2022: RS_RRRR_MM)
#   annotation_releases/10090/109/GCF_000001635.27_GRCm39/  (starsze: numer wydania)
# with the same files as the current genome (rna.gbff, rna.fna, genomic.gff,
# genomic.fna).
def _listing(url: str, timeout: float = 25.0) -> List[tuple]:
    """The entries of an FTP directory (over HTTPS): [(name, is_dir, date)]."""
    rq = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        html = r.read().decode("utf-8", "replace")
    out = []
    for m in re.finditer(r'<a href="([^"]+)">[^<]*</a>\s*(\d{4}-\d{2}-\d{2})?', html):
        href = m.group(1)
        if href.startswith(("/", "http", "?")):
            continue
        out.append((href.rstrip("/"), href.endswith("/"), m.group(2) or ""))
    return out


def _release_files(url: str):
    """(the directory with the files, the base name GCF_..._<assembly>) or None."""
    try:
        ent = _listing(url)
    except Exception:                                        # noqa: BLE001
        return None
    for n, is_dir, _d in ent:
        if not is_dir and n.endswith("_rna.gbff.gz"):
            return url, n[:-len("_rna.gbff.gz")]
    sub = next((n for n, is_dir, _d in ent if is_dir and n.startswith("GCF_")), None)
    if sub:
        return _release_files(f"{url}{sub}/")
    return None


def _rel_sort(v: Dict):
    if v.get("source") == "ensembl":
        return (2, int(v.get("release_num") or 0), 0, v.get("assembly", ""))
    m = re.match(r"RS_(\d{4})_(\d{2})$", v["release"])
    if m:
        return (1, int(m.group(1)), int(m.group(2)), v["assembly"])
    m = re.match(r"AR(\d+)(?:\.(\d+))?$", v["release"])
    return (0, int(m.group(1)) if m else 0, int(m.group(2) or 0) if m else 0, v["assembly"])


def _asm_name(acc: str) -> str:
    """The assembly name for a GCF accession (from the genomes/all directory),
    e.g. GRCh38.p14."""
    m = re.match(r"(GC[AF])_(\d{3})(\d{3})(\d{3})\.\d+$", acc)
    if not m:
        return ""
    url = f"{NCBI_FTP}/genomes/all/{m.group(1)}/{m.group(2)}/{m.group(3)}/{m.group(4)}/"
    for n, is_dir, _d in _listing(url):
        if is_dir and n.startswith(acc + "_"):
            return n[len(acc) + 1:]
    return ""


def list_versions(taxid: int, name: str = "", common: str = "",
                  log: Optional[Callable[[str], None]] = None,
                  include_old: bool = False) -> List[Dict]:
    """The RefSeq annotation releases available on the NCBI server for a species —
    newest first. Each one as an organism profile (as from resolve) with the
    release and release_date fields. Older numbered releases (e.g. 109) — only
    when the species has no RS_YYYY_MM releases (include_old=True — always; that
    is slower: every older release is a separate directory to read)."""
    say = log or (lambda _m: None)
    url = f"{RELEASES}/{int(taxid)}/"
    say(f"Sprawdzam wydania adnotacji w NCBI ({url})")
    rs, num = [], []
    for n, is_dir, date in _listing(url):
        if not is_dir:
            continue
        m = re.match(r"^(GCF_\d+\.\d+)-(RS_\d{4}_\d{2})$", n)
        if m:
            rel = m.group(2)
            rs.append((n, m.group(1), rel, f"{rel[3:7]}-{rel[8:10]}"))
            continue
        m = re.match(r"^(\d+)(?:\.(\d{4})(\d{2})(\d{2}))?$", n)
        if m:
            d = f"{m.group(2)}-{m.group(3)}-{m.group(4)}" if m.group(2) else date[:7]
            num.append((n, "AR" + n, d))
    nm = name or f"taxid {taxid}"
    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        if rs:
            accs = sorted({c[1] for c in rs})
            asm = dict(zip(accs, ex.map(lambda a: _safe_call(_asm_name, a), accs)))
            for n, acc, rel, date in rs:
                if not asm.get(acc):
                    continue
                base = f"{acc}_{asm[acc]}"
                prof = _profile(nm, taxid, acc, asm[acc], f"{url}{n}", f"NCBI RefSeq {rel}",
                                common, release=rel, release_date=date, base=base)
                prof["select"] = select_basis(taxid)
                out.append(prof)
        if num and (include_old or not rs):
            def one(c):
                n, rel, date = c
                found = _safe_call(_release_files, f"{url}{n}/")
                if not found:
                    return None
                ftp, base = found
                m = re.match(r"^(GCF_\d+\.\d+)_(.+)$", base)
                if not m:
                    return None
                prof = _profile(nm, taxid, m.group(1), m.group(2), ftp.rstrip("/"),
                                f"NCBI RefSeq {rel}", common, release=rel, release_date=date,
                                base=base)
                prof["select"] = select_basis(taxid)
                return prof
            out += [p for p in ex.map(one, num) if p]
    out.sort(key=_rel_sort, reverse=True)
    return out


def _safe_call(fn, *a):
    try:
        return fn(*a)
    except Exception:                                        # noqa: BLE001
        return None


def pin_release(prof: Dict) -> Dict:
    """A "current" profile → the particular, newest annotation release for the
    same genome assembly (a permanent directory on the server). Without a
    network / with no releases — unchanged."""
    try:
        vers = list_versions(prof["taxid"], prof["name"], prof.get("common", ""))
    except Exception:                                        # noqa: BLE001
        return prof
    same = [v for v in vers if v["assembly"] == prof.get("assembly")]
    if not same:
        return prof
    v = same[0]
    for k in ("select", "common"):
        if prof.get(k):
            v[k] = prof[k]
    return v


def newer_than(a: Dict, b: Dict) -> bool:
    """Whether release a is newer than b (the same assembly or any)."""
    try:
        return _rel_sort(a) > _rel_sort(b)
    except Exception:                                        # noqa: BLE001
        return False
