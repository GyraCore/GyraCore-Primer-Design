# tests/ — automatic tests

Run from the repository root:

    python3 -m pytest tests -q

The tests need the computation packages (`requirements-engine.txt`): primer3-py,
biopython, numpy. They do **not** need BLAST+, a network connection or reference
data — every test works on sequences built in the test itself. Two tests
(`test_scroll.py`, `test_window_fit.py`) open a window and are skipped where
there is no display, so a run without a screen reports two skips, not failures.

What they cover:

| file | what it checks |
|---|---|
| `test_paste.py` | pasting sequences, DNA regions and SNP markers (the formats users paste) |
| `test_dpcr.py` | Poisson maths, Wilson interval, saturation, gDNA digestion |
| `test_methyl.py` | bisulfite conversion, CpG islands, MSP/BSP/MS-HRM invariants |
| `test_snp.py` | allele discrimination (3′ end stability), ARMS/tetra-ARMS/HRM invariants |
| `test_cloning.py` | primer build-up, reading frame, protective bases, enzyme sites, ORF from the annotation |
| `test_sanger.py` | read coverage without gaps, primer uniqueness |
| `test_oligo.py` | the analyzer and its input checks |
| `test_engine.py` | profiles, GC fallback steps, melting model, amplicon rules |
| `test_i18n.py` | every Polish text the program shows has an English version |
| `test_references.py` | every `[n]` used in the program is defined, and numbering is consistent |
| `test_provenance.py` | SHA-256 metadata, provenance records |
| `test_release.py` | recorded computational stack, pinned versions, version consistency, RUO marking, release documents |
| `test_formulas.py` | the formulas in the methodology against independent reimplementations |
| `test_audit.py` | the reviewer pack: the printed call run again gives byte-identical output |
| `test_custom.py` | own annotation (GTF/GFF3): attributes, one-line FASTA titles |
| `test_blast_install.py` | the BLAST+ download refuses to unpack a package without a confirmed md5 |
| `test_download.py` | reference-data download: md5 check, abandoned `.part` fragments |
| `test_documentation.py` | the built-in documentation covers every tool and every method step, in both languages |
| `test_blast_paths.py` | where an organism's BLAST databases live (window ↔ build) |
| `test_projects.py` | a project as the owner of analyses: creation, dates, list of analyses |
| `test_runs.py` | named tool sets: folders, link to a project, migration of old names |
| `test_results.py` | saving and reading a tool's results, versions of a result |
| `test_report.py` | the HTML/PDF report: structure, thresholds, project tree |
| `test_update.py` | the new-version check (and that it is blocked with local changes) |
| `test_scroll.py` | smooth scrolling (needs a display) |
| `test_window_fit.py` | dialogs fit on the screen and do not go under the taskbar (needs a display) |
