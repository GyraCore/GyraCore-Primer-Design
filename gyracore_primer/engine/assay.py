# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/engine/assay.py — extra qPCR assay checks for selected primer
pairs.

1. The secondary structure of the amplicon at the annealing temperature
   (ViennaRNA, DNA parameters): the ΔG of the MFE structure and the share of
   paired bases in the primer binding sites. Amplicon structures can compete
   with the primers for their binding sites (Bustin & Huggett 2017).
2. Approximate melting domains of the amplicon: a split into two stretches of
   ≥ 50 bp with the largest GC difference; the Tm difference ≈ 0.41 °C per 1 %
   of GC (Marmur & Doty 1962). A large difference means a risk of two peaks on
   the melt curve. This is an approximation — uMELT gives the exact profile
   (Dwight et al. 2011).
3. Polymorphisms (SNPs) in the primer binding sites — Ensembl REST (dbSNP): the
   primers are mapped onto the genome through Ensembl transcripts, and the
   variants found are judged by frequency (MAF) and by distance from the 3′ end
   (Lefever et al. 2013).

The module needs no extra packages (urllib from the standard library).
"""

import datetime
import email.utils
import json
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

try:
    import RNA
    HAVE_VIENNA = True
except ImportError:                                          # pragma: no cover
    HAVE_VIENNA = False

try:
    import primer3
    _calc_tm = getattr(primer3, "calc_tm", None) or getattr(primer3, "calcTm", None)
except ImportError:                                          # pragma: no cover
    primer3 = None
    _calc_tm = None

_COMP = str.maketrans("ACGTNacgtn", "TGCANtgcan")


def revcomp(s: str) -> str:
    return s.translate(_COMP)[::-1]


# ══════════════════════════════════════════════════════════════════════════════
#  1. STRUKTURA AMPLIKONU
# ══════════════════════════════════════════════════════════════════════════════
def amplicon_structure(amp: str, left_len: int, right_len: int, ta: float, mv: float,
                       mg: float, dntp: float) -> Optional[dict]:
    """The ΔG (kcal/mol) of the MFE structure of both amplicon strands at the
    annealing temperature, and the share of paired bases in the primer binding
    sites.

    F binds the antisense strand (its 3′ end = the last bases of the reverse
    complement), R binds the sense strand (the last right_len bases of the sense
    strand correspond to the R site read on the sense strand). Salt: the Na⁺
    equivalent after von Ahsen (Na + 120·√(Mg − dNTP))."""
    if not HAVE_VIENNA or not amp:
        return None
    RNA.params_load_DNA_Mathews2004()
    md = RNA.md()
    md.temperature = ta
    na_eq = mv + 120.0 * max(0.0, mg - dntp) ** 0.5
    if hasattr(md, "salt"):
        md.salt = na_eq / 1000.0
    out = {}
    n = len(amp)
    for name, seq, site in (("sense", amp, range(n - right_len, n)),
                            ("anti", revcomp(amp), range(n - left_len, n))):
        fc = RNA.fold_compound(seq, md)
        ss, mfe = fc.mfe()
        paired = sum(1 for i in site if 0 <= i < n and ss[i] != ".")
        out[name] = (round(mfe, 1), paired / max(1, len(site)))
    dg = min(out["sense"][0], out["anti"][0])
    return {"dg": dg,
            "site_paired_f": round(out["anti"][1], 2),     # the F site (antisense strand)
            "site_paired_r": round(out["sense"][1], 2)}    # the R site (sense strand)


# ══════════════════════════════════════════════════════════════════════════════
#  2. APPROXIMATE MELTING PROFILE
# ══════════════════════════════════════════════════════════════════════════════
MELT_SEG = 50          # the shortest melting domain taken into account (bp)
MELT_K = 0.41          # °C na 1 % GC (Marmur & Doty 1962)
MELT_FLAG = 10.0       # ≈ 24 % GC difference between the stretches → risk of two peaks


def melt_profile(amp: str, seg: int = MELT_SEG) -> Optional[dict]:
    """An approximation of the melting domains: the amplicon is split into two
    stretches of ≥ `seg` bp; the split with the largest difference in GC content
    is chosen. The Tm difference of the domains ≈ 0.41 °C × ΔGC % (Marmur & Doty
    1962). Amplicons shorter than 2×seg usually melt as one domain (None). For
    the exact profile: uMELT (Dwight et al. 2011)."""
    n = len(amp)
    if n < 2 * seg:
        return None
    gc = [1 if c in "GCgc" else 0 for c in amp]
    pre = [0]
    for g in gc:
        pre.append(pre[-1] + g)
    best = (0.0, seg, 0.0, 0.0)
    for k in range(seg, n - seg + 1):
        a_ = 100.0 * pre[k] / k
        b_ = 100.0 * (pre[n] - pre[k]) / (n - k)
        if abs(a_ - b_) > best[0]:
            best = (abs(a_ - b_), k, a_, b_)
    d, k, a_, b_ = best
    return {"split": k, "gc_a": round(a_), "gc_b": round(b_),
            "domain_delta": round(MELT_K * d, 1)}


# ══════════════════════════════════════════════════════════════════════════════
#  3. SNP — ENSEMBL REST (dbSNP)
# ══════════════════════════════════════════════════════════════════════════════
ENSEMBL = "https://rest.ensembl.org"
_DOWN = {"until": 0.0, "why": ""}          # no network: do not try again for 10 minutes
_HAS_VARIATION: Dict[str, bool] = {}        # species -> whether Ensembl has variant data for it


class EnsemblError(Exception):
    pass


def _retry_after(value, default: float) -> float:
    """The Retry-After header as a number of seconds to wait.

    HTTP allows a number of seconds **or** a date there, and a server may send
    either. A bad value must not break the SNP query, so an unreadable one is
    replaced by our own delay, and the wait is capped at 60 s — longer than that
    the user would be staring at a frozen progress bar.
    """
    txt = (value or "").strip()
    if not txt:
        return default
    try:
        return max(0.0, min(60.0, float(txt)))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(txt)
    except (TypeError, ValueError):
        return default
    if when is None:
        return default
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    wait = (when - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
    return max(0.0, min(60.0, wait)) if wait > 0 else default


class SnpChecker:
    """Mapping primers onto the genome through Ensembl transcripts and reading
    the variants (dbSNP) with their frequencies. Query results are cached within
    a gene."""

    def __init__(self, organism: str, timeout: float = 12.0, log=None):
        self.species = organism.strip().lower().replace(" ", "_")
        self.timeout = timeout
        self.log = log or (lambda *_a, **_k: None)
        self._t_last = 0.0
        self._cdna: Dict[str, str] = {}
        self._gene: Dict[str, dict] = {}

    # ── HTTP ─────────────────────────────────────────────────────────────────
    def _req(self, path: str, body: Optional[dict] = None):
        wait = 0.07 - (time.time() - self._t_last)          # the Ensembl limit: 15 requests/s
        if wait > 0:
            time.sleep(wait)
        url = ENSEMBL + path
        data = None if body is None else json.dumps(body).encode()
        hdr = {"Content-Type": "application/json", "Accept": "application/json",
               "User-Agent": "GyraCore-Primer-Design"}
        for attempt in range(4):
            self._t_last = time.time()
            try:
                rq = urllib.request.Request(url, data=data, headers=hdr,
                                            method="POST" if data else "GET")
                with urllib.request.urlopen(rq, timeout=self.timeout) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    time.sleep(_retry_after(ra, 1.5 * (attempt + 1)))
                    continue
                if e.code in (400, 404):
                    return None
                raise EnsemblError(f"HTTP {e.code}")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                if attempt >= 1:                    # no network: do not wait long
                    why = str(getattr(e, "reason", e))
                    _DOWN.update(until=time.time() + 600, why=why)
                    raise EnsemblError(why)
                time.sleep(1.0)
        raise EnsemblError("brak odpowiedzi")

    # ── transkrypty genu ─────────────────────────────────────────────────────
    def has_variation(self) -> bool:
        """Whether Ensembl has a variant database for the species (e.g. human,
        mouse, rat, zebrafish, chicken, pig, cow — but not every species)."""
        if self.species not in _HAS_VARIATION:
            d = self._req(f"/info/variation/{self.species}")
            _HAS_VARIATION[self.species] = bool(d)
        return _HAS_VARIATION[self.species]

    def gene(self, symbol: str) -> Optional[dict]:
        if symbol not in self._gene:
            self._gene[symbol] = self._req(
                f"/lookup/symbol/{self.species}/{symbol}?expand=1")
        return self._gene[symbol]

    def cdna(self, tid: str) -> str:
        if tid not in self._cdna:
            d = self._req(f"/sequence/id/{tid}?type=cdna")
            self._cdna[tid] = (d or {}).get("seq", "").upper()
        return self._cdna[tid]

    @staticmethod
    def _cdna_to_genome(exons: List[dict], strand: int, start: int, length: int):
        """Pozycje genomowe (1-based) kolejnych zasad odcinka cDNA [start, start+length)."""
        ex = sorted(exons, key=lambda e: e["start"], reverse=(strand == -1))
        out, acc = [], 0
        want = list(range(start, start + length))
        wi = 0
        for e in ex:
            elen = e["end"] - e["start"] + 1
            while wi < len(want) and want[wi] < acc + elen:
                off = want[wi] - acc
                out.append(e["start"] + off if strand == 1 else e["end"] - off)
                wi += 1
            acc += elen
            if wi >= len(want):
                break
        return out if len(out) == length else None

    def locate(self, symbol: str, primer: str, sense_seq: str):
        """Maps a primer onto the genome. sense_seq = the primer sequence on the
        sense strand (F unchanged, R as the reverse complement). Returns (chrom,
        positions) or None."""
        g = self.gene(symbol)
        if not g:
            return None
        txs = sorted(g.get("Transcript", []),
                     key=lambda t: (not t.get("is_canonical"), t.get("biotype") != "protein_coding"))
        for t in txs[:15]:
            seq = self.cdna(t["id"])
            i = seq.find(sense_seq)
            if i < 0:
                continue
            pos = self._cdna_to_genome(t.get("Exon", []), t.get("strand", g.get("strand", 1)),
                                       i, len(sense_seq))
            if pos:
                return g.get("seq_region_name"), pos
        return None

    def variants(self, chrom: str, positions: List[int]) -> Optional[List[dict]]:
        """The variants in the region, or None when the query failed.

        The distinction matters: an empty list means "there are no variants
        here", None means "I do not know". For a primer on a junction the region
        spans the whole intron, so with large introns Ensembl may refuse the
        query (HTTP 400) — silently turning "I do not know" into "ok" would be
        untrue.
        """
        lo, hi = min(positions), max(positions)
        rows = self._req(f"/overlap/region/{self.species}/{chrom}:{lo}-{hi}?feature=variation")
        return None if rows is None else list(rows)

    def frequencies(self, ids: List[str]) -> Dict[str, Optional[float]]:
        out: Dict[str, Optional[float]] = {}
        ids = [i for i in dict.fromkeys(ids) if i]
        for k in range(0, len(ids), 150):
            d = self._req(f"/variation/{self.species}", {"ids": ids[k:k + 150]}) or {}
            for vid, v in d.items():
                maf = v.get("MAF") if isinstance(v, dict) else None
                try:
                    out[vid] = None if maf is None else float(maf)
                except (TypeError, ValueError):
                    out[vid] = None
        return out


def snp_check_pairs(pairs, symbol: str, organism: str, maf_min: float = 0.01,
                    window3: int = 5, log=None) -> None:
    """Fills in for each pair: snp_status, snps (the description). The status:
    ok — no variant with a KNOWN frequency MAF ≥ maf_min in the binding sites
         (Ensembl gives no MAF for many variants — see snp?);
    snp?:N — N variants of unknown frequency and no common one;
    snp:N — N common variants, none in the last `window3` nt of the 3′ end;
    snp3:N — at least one common variant in the last `window3` nt of the 3′ end;
    not_checked:... — no connection / no data for the species / unknown gene /
         primer not mapped / the region refused by Ensembl (`region`)."""
    if time.time() < _DOWN["until"]:
        for p in pairs:
            p.snp_status = "not_checked:sieć"
        return
    try:
        sc = SnpChecker(organism, log=log)
        if not sc.has_variation():
            for p in pairs:
                p.snp_status = "not_checked:brak danych"
            if log:
                log(f"  SNP: Ensembl nie ma danych o wariantach dla {organism} — pominieto")
            return
        if not sc.gene(symbol):
            for p in pairs:
                p.snp_status = "not_checked:gen"
            return
    except EnsemblError as e:
        for p in pairs:
            p.snp_status = "not_checked:sieć"
        if log:
            log(f"  SNP: brak polaczenia z Ensembl ({e}) — kontrola pominieta", "WARN")
        return
    cache: Dict[str, Tuple[Optional[tuple], List[dict], bool]] = {}

    def scan(primer: str, is_rev: bool):
        if primer in cache:
            return cache[primer]
        sense = revcomp(primer) if is_rev else primer
        loc = sc.locate(symbol, primer, sense)
        hits = []
        asked = True            # whether Ensembl answered the question about this region
        if loc:
            chrom, pos = loc
            index = {gp: k for k, gp in enumerate(pos)}
            rows = sc.variants(chrom, pos)
            if rows is None:
                asked = False
                rows = []
            for v in rows:
                ks = [index[x] for x in range(min(v["start"], v["end"]),
                                              max(v["start"], v["end"]) + 1) if x in index]
                if not ks:
                    continue
                k = ks[0]
                d3 = k if is_rev else len(primer) - 1 - k     # the distance from the primer's 3′ end
                hits.append({"id": v.get("id"), "d3": d3})
        cache[primer] = (loc, hits, asked)
        return cache[primer]

    try:
        all_hits = []
        for p in pairs:
            for seq, rev in ((p.left_seq, False), (p.right_seq, True)):
                all_hits += scan(seq, rev)[1]
        maf = sc.frequencies([h["id"] for h in all_hits])
    except EnsemblError as e:
        for p in pairs:
            p.snp_status = "not_checked:sieć"
        if log:
            log(f"  SNP: blad Ensembl ({e}) — kontrola pominieta", "WARN")
        return

    for p in pairs:
        notes, common, common3, unknown = [], 0, 0, 0
        mapped, asked_all = True, True
        for name, seq, rev in (("F", p.left_seq, False), ("R", p.right_seq, True)):
            loc, hits, asked = scan(seq, rev)
            if not loc:
                mapped = False
                continue
            if not asked:
                asked_all = False
            for h in hits:
                f = maf.get(h["id"])
                if f is None:
                    unknown += 1
                elif f >= maf_min:
                    common += 1
                    if h["d3"] < window3:
                        common3 += 1
                notes.append(f"{name} {h['id']} · MAF {'?' if f is None else f'{f:.3f}'} · "
                             f"{h['d3']} nt od 3′")
        p.snps = notes
        if common3:
            p.snp_status = f"snp3:{common3}"
        elif common:
            p.snp_status = f"snp:{common}"
        elif not mapped:
            p.snp_status = "not_checked:mapowanie"
        elif not asked_all:
            # Ensembl did not answer about the region — "I do not know", not "ok"
            p.snp_status = "not_checked:region"
        elif unknown:
            # a variant without a MAF is no proof that it is rare
            p.snp_status = f"snp?:{unknown}"
        else:
            p.snp_status = "ok"
