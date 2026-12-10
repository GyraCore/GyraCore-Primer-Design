# GyraCore Primer Design — benchmark on PrimerBank pairs (mouse)

Polish version: `BENCHMARK.pl.md`. Scripts and raw results: `bench/`.

Program version: 1.37.0 (data index rebuilt with the 1.36.1 exon-structure fix).
Date: 2026-11-24. Organism: *Mus musculus*, RefSeq GRCm39 (annotation RS_2024_02),
local transcript index and BLAST database built by the program ("Data and databases").
Profile: **restrictive**, SNP check off, no probe, qPCR detection.

## Why this benchmark

Most primer-design programs publish no test of their rules against experimental results.
PrimerBank [28] is a public database of mouse and human qPCR primer pairs, many of which
were tested experimentally. For each tested pair the PrimerBank result page shows whether the
sequenced PCR product matched the expected gene ("Match position of the expected
sequence … 1 of N"). This gives an independent label for a pair: **success** (the product is
the expected gene) or **failure** (it is not). Read the label for what it is: it says the
expected gene was not the first BLAST hit of the sequenced product, which is not the same as
"the primers do not work" — with a second hit it can be an artefact of the alignment, and a
short product matches several genes more easily. The whole of part 1 rests on this label.

The benchmark answers two questions:

1. Do GyraCore's warnings, when it checks an existing pair, separate pairs that worked
   from pairs that failed?
2. How often does GyraCore design a recommended pair for a random gene, and how long
   does it take?

## Sample

- 300 protein-coding mouse genes drawn at random (seed 2026) from the local index
  (`bench/sample300.txt`).
- PrimerBank had experimentally tested pairs for 206 of them: **294 pairs**.
  - **225 successes** — the sequenced product was the first BLAST match;
  - **30 failures** — the expected gene was match 2 or lower (2nd: 18, 3rd: 7, 4th: 4,
    169th: 1);
  - 39 pairs without a sequencing result (not used in the comparison).
- Design: the first 50 genes of the sample, both strategies (main variant and pan-isoform).

## Part 1 — checking the PrimerBank pairs

Each pair was entered in the "check my primers" mode (pan-isoform target set). The table
gives the share of pairs with each warning; *p* is a two-sided Fisher exact test
(success vs failure).

| GyraCore warning | successes (n = 225) | failures (n = 30) | p |
|---|---|---|---|
| 3′-end pairing > 2 nt (restrictive rule, G·T counted) | 89 % | 93 % | 0.75 |
| 3′-end pairing ≥ 4 nt | 61 % | 70 % | 0.43 |
| hairpin > 40 °C (reaction conditions) | 57 % | 60 % | 0.85 |
| any Primer3 rule note (GC clamp, end GC, GC %, runs…) | 95 % | 93 % | 0.67 |
| no G/C at the 3′ end | 74 % | 73 % | 1.0 |
| mononucleotide run | 8 % | 13 % | 0.29 |
| primer site inside template structure | 51 % | 33 % | 0.08 |
| both primers in one exon (no gDNA protection) | 46 % | 30 % | 0.12 |
| off-target product (transcriptome) | 4 % | 3 % | 1.0 |
| product missing on some target variants | 33 % | 57 % | **0.015** |
| amplicon < 100 bp | 7 % | 37 % | **< 0.001** |
| **passes specificity and product checks** ¹ | 61 % | 33 % | **0.005** |

¹ product on all target variants, no off-target product, a product exists and the primers
match the sequence.

Among pairs that pass the specificity and product checks, **93 %** worked (138 of 148);
among the other pairs, 81 % worked (87 of 107).

Continuous measures (median for successes vs failures; AUC = probability that a failed pair
has a higher value than a successful one, 0.5 = no separation): longest 3′-end pairing 4 vs
4 nt (AUC 0.54); hairpin Tm 42.3 vs 42.1 °C (0.53); dimer Tm 10.0 vs 15.6 °C (0.62); amplicon
134 vs 101 bp (0.36).

### What this shows

- **Specificity checks are useful.** Pairs that pass them work more often, and
  "product missing on some variants" is the only *primer-property* warning that differs
  significantly between the groups (33 % vs 57 %, *p* = 0.015). One more row in the table
  differs, and more strongly: `amplicon < 100 bp` (7 % vs 37 %, *p* < 0.001). It is not a
  property of the primer pair but of the product length, and the label itself may explain
  part of it (see "Short amplicons fail more often" below), which is why it stayed a warning
  and does not remove the recommendation.
- **Structure warnings and Primer3 rule notes do not separate the groups.** They appear
  almost as often on pairs that worked as on pairs that failed.
- **The restrictive 3′-end rule (≤ 2 nt, G·T counted) is too strict for checking pairs:** it
  flags 9 of 10 pairs that worked in the experiment. The rule counts the longest run of base
  pairs that includes the 3′ end of either primer, at any offset; for random 20-mers a run of
  3–4 such pairs is common.
- **Short amplicons fail more often** (11 of 26 pairs below 100 bp vs 19 of 229 longer
  ones). This may partly reflect the label itself: the PrimerBank label comes from BLAST of a
  sequenced product, and a short sequence is more likely to match several genes.

## Part 2 — designing new pairs (50 genes)

| | main variant | pan-isoform |
|---|---|---|
| genes with any pair | 31 (62 %) | 41 (82 %) |
| genes with a recommended pair | **7 (14 %)** | **23 (46 %)** |
| — single-variant genes (19) | 7 | 7 |
| — multi-variant genes (31) | 0 | 16 |
| genes with no pair at all | 19 | 9 |
| time per gene, median (IQR) | 36 s (3–141 s) | 38 s (20–84 s) |
| total time for 50 genes | 70 min | 47 min |

Recommended pairs were on an exon–exon junction (EEJ) or spanned an intron (1 gene), with a
median amplicon of 94–97 bp. These pairs have **not** been tested experimentally; the
benchmark measures only whether the program finds a pair that meets its own rules.

### Why genes get no recommended pair

- **Main variant, multi-variant genes (0 of 31).** In this strategy the amplicon must be
  specific to the main variant. When variants share exons, such an amplicon often does not
  exist — use the pan-isoform strategy for these genes.
- **Single-exon genes** (olfactory and vomeronasal receptors, e.g. Or1j10, Vmn1r215): no
  junction exists, so cDNA cannot be told from gDNA; the program does not recommend a pair
  and points to DNase treatment and the −RT control. This is intended.
- **No candidate from Primer3 at all** (e.g. Snai1, Tpbg, Rnase13, Mief2): Primer3 returned
  no pair overlapping a junction. In Snai1 (59 % GC) the primer GC limit of 40–60 % removed
  78 % of all candidate primers; together with the required ≥ 12 nt on the 5′ side of the
  junction and Tm 58–62 °C, no primer on either junction passed.
- **The 3′-end rule.** Control run: the same genes, main variant, restrictive profile,
  changing **only** the 3′-end rule to the Primer3-like setting (≤ 3 nt, Watson–Crick pairs
  only). The run stopped after 27 of 50 genes (time limit of the test environment):

  | 27 genes | restrictive rule (≤ 2 nt, G·T) | ≤ 3 nt, Watson–Crick |
  |---|---|---|
  | genes with any pair | 18 | 22 |
  | genes with a recommended pair | 4 | 8 |
  | recommended pairs in total | 24 | 90 |
  | time per gene, median | 39 s | 143 s |

  Relaxing this one rule doubles the number of genes with a recommended pair, but it also
  makes design slower (more candidates pass to BLAST and structure checks).

## Changes made (program 2.0.0)

All four changes below were applied in version 2.0.0; results from earlier versions may
differ. The numbers in parts 1 and 2 come from version 1.37.0, i.e. before the change; a full
rerun with the changed program is **part 3** below (data: `bench/runs/v2/`).

1. **3′-end rule:** in the restrictive profile use ≤ 3 nt with Watson–Crick pairs only (the
   setting the standard profile already falls back to when no pair is found), or replace the count with
   the thermodynamic 3′-end dimer check the program already computes. **Applied:** the
   restrictive profile now uses ≤ 3 Watson–Crick pairs.
2. **Check mode:** structure warnings and Primer3 rule notes are now warnings, shown in a
   separate section of the pair card. The "recommended" mark depends on specificity, product,
   junction / gDNA and off-target results only. Before the change, any note removed the mark,
   so none of the 225 pairs that worked was marked as recommended.
3. **Primer GC range:** a fallback step with GC 30–70 % (within the Primer3 defaults of
   20–80 %) now runs when no candidate was found, with a note in the result. Example: mouse
   Snai1 (59 % GC) went from no pair at all to 9 recommended pairs.
4. **Short amplicons:** a checked pair with a product below 100 bp now gets a warning (not
   for FFPE material, where short amplicons are recommended).

## Part 3 — the benchmark repeated after the changes

Same data (mouse, RefSeq GRCm39), same sample of 50 genes and the same 294 PrimerBank pairs,
program version 2.8.0 (methodology 2.0.0). The run took from 24 to 26 November 2026.

### Checking PrimerBank pairs (part 1 repeated)

| | 1.37.0 | after the changes |
|---|---|---|
| pairs marked "recommended" among those that worked (225) | **0 (0 %)** | **66 (29 %)** |
| pairs marked "recommended" among those that failed (30) | 0 (0 %) | 5 (17 %) |
| *p* (Fisher, two-sided) | — | 0.19 |

Before the change **none** of the 255 labelled pairs was marked as recommended, so the mark
carried no information at all. After the change it goes to 29 % of the pairs that worked and
17 % of those that failed — the difference points the right way, but with 30 failures it is
not statistically significant (*p* = 0.19). The warnings that used to remove the mark from
almost every pair (3′-end pairing > 2 nt — 89 % of pairs, hairpin > 40 °C — 57 %, Primer3
rule notes — 95 %) are no longer a condition for the mark; they stayed as warnings on the
pair card.

The rules that did separate working from failing pairs in part 1 are unchanged — "not all
target variants" is still the only significant difference among the primer-property warnings
(33 % vs 57 %, *p* = 0.015); `amplicon < 100 bp` differs more strongly still (*p* < 0.001)
and remains a warning for the reason given in part 1.

### Designing new pairs (part 2 repeated)

| | main variant | | pan-isoform | |
|---|---|---|---|---|
| | 1.37.0 | after | 1.37.0 | after |
| genes with any pair | 31 (62 %) | **44 (88 %)** | 41 (82 %) | **50 (100 %)** |
| genes with a recommended pair | 7 (14 %) | **18 (36 %)** | 23 (46 %) | **34 (68 %)** |
| — single-variant genes (19) | 7 | 11 | 7 | 13 |
| — multi-variant genes (31) | 0 | 7 | 16 | 21 |
| genes with no pair at all | 19 | 6 | 9 | 0 |
| median recommended pairs per gene | 0 | 0 | 0 | 9 |
| median amplicon | 94 bp | 118 bp | 97 bp | 113 bp |
| time per gene, median (IQR) | 36 s (3–141 s) | 114 s (70–205 s) | 38 s (20–84 s) | 115 s (75–148 s) |
| time for 50 genes | 70 min | 183 min | 47 min | 101 min |

The comparison is paired (the same genes before and after), so McNemar's test applies:

| | gained | lost | *p* |
|---|---|---|---|
| main variant, any pair | 13 | 0 | 0.00024 |
| main variant, recommended pair | 11 | 0 | 0.00098 |
| pan-isoform, any pair | 9 | 0 | 0.0039 |
| pan-isoform, recommended pair | 11 | 0 | 0.00098 |

**No gene lost anything** — every change is a gain, and all four comparisons are
statistically significant. Two things this does not say. McNemar here measures how often the
program's own rules give a pair, not how often a pair works in the laboratory (see
"Honest limits"). And the change was designed on this very sample, so this is not an
independent verification of it — a repeat on a different sample would be.

### What the change did not relax

The hard conditions stayed the same, and the results show it: in each of the 52 results with
a recommendation (18 + 34 — the two strategies on the same 50 genes, so these are gene ×
strategy results, not 52 distinct genes) the best pair covers every target variant and has a
clean BLAST result — no recommended pair has an off-target product, exactly as before the change. There
are more recommendations because cosmetic rules stopped removing them, not because the
program started letting non-specific pairs through.

### What it cost

Design takes about three times longer (median 36–38 s → 114–115 s per gene). That is the
price of the fallback steps: when the first pass returns no candidate, the program repeats
the design with a wider GC range, and every new candidate goes to BLAST and to the structure
checks. For genes that already got a pair on the first pass the time did not change.

### What still cannot be designed

After the changes 16 genes are left without a recommended pair in the pan-isoform strategy.
Most of them are single-exon genes (Or1j10, Or4d5, Or5h18, Or8b41, Vmn1r215, Scgb1b15) —
there is no exon–exon junction, so the program will not recommend a pair and points to DNase
and a −RT control instead. The rest are genes where, even with the relaxed GC range, no pair
is specific for all variants (e.g. Pcdh7 — 17 variants, Nlrp9b, Ankrd9).

## Limits

- One organism (mouse), one reference version, one profile.
- Few failures (30), so small differences cannot be detected; *p*-values are not corrected
  for multiple comparisons.
- The PrimerBank label measures product identity (sequencing), not amplification
  efficiency, specificity of the melt curve or primer-dimer formation.
- PrimerBank pairs were already designed by an algorithm that filters some of the same
  features, so the range of values in the sample is narrower than for arbitrary primers.
- Pairs designed by GyraCore in part 2 were not tested in the laboratory.
- The control run in part 2 covers 27 of 50 genes.
- Part 3 uses the same organism, the same sample and the same data as parts 1 and 2 —
  it shows what the changes did on this set, not how the program behaves on another.
- The pairs designed in part 3 were not tested in the laboratory either.

## Reproducing

See `bench/README.md`. The PrimerBank pages are downloaded by `bench/pb_fetch.py` (about one
request per second); PrimerBank primer sequences are not redistributed in this repository.

## Reference

[28] Wang X, Spandidos A, Wang H, Seed B. PrimerBank, 2012 update. *Nucleic Acids Res*
2012;40:D1144–D1149.
