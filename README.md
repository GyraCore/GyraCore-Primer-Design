# GyraCore Primer Design

*English version. Wersja polska: [`README.pl.md`](README.pl.md).*

A program for designing RT-qPCR primers: a desktop window, a results preview and
an **HTML** report you print to **PDF**.

> **Research use only.** This program is not a medical device and not a diagnostic
> tool. Its results are **in silico** — proposals to be tested, not a guarantee that
> a primer will work. Every assay must be validated experimentally (MIQE / dMIQE).
> The author accepts no liability for the results or for decisions based on them —
> see [`docs/DISCLAIMER.md`](docs/DISCLAIMER.md) (PL: [`docs/DISCLAIMER.pl.md`](docs/DISCLAIMER.pl.md)).

> **Release status.** The program is in testing — please report bugs and comments.

> **No money is collected.** The program is free of charge and asks for no
> payments. No page collecting money is connected with it. The only official
> source of the program is the repository linked below.

Publisher: **GyraCore** · Licence: **GNU GPL v3.0 or later** ([`LICENSE`](LICENSE)) ·
Citation: [`CITATION.cff`](CITATION.cff) · Issues and contributions:
[`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md)

Source code and releases: <https://github.com/GyraCore/GyraCore-Primer-Design>

| Strategy | What it measures | Condition for a pair | gDNA protection |
|---|---|---|---|
| **Pan-isoform** | total expression of the gene | a product of the same length on **every** coding variant | a junction shared by all variants → primers in different exons → (warning) none |
| **Main variant** (MANE Select) | the main variant only | a product on the main variant **only** | a primer on an exon–exon junction is **mandatory** |

---

## 1. Installation and start

### The simplest way: one file to download

Ready-made files are in the **Releases** tab of the repository — no need to install
Python or any packages.

- **Windows:** download `GyraCore_Primer_Design-<version>-setup.exe` and double-click
  it. A wizard takes you through the installation (licence → folder → shortcuts).
  **No administrator rights are needed**; the program is installed in your user
  folder, with a Start-menu shortcut and (optionally) one on the desktop.
  Windows shows a SmartScreen warning (“Windows protected your PC”) because the
  file is not signed with a certificate — click **More info → Run anyway**.
  (Signing requires a paid publisher certificate.)
- **Linux:** download `GyraCore_Primer_Design-<version>-x86_64.AppImage`, make it
  executable (`chmod +x`, or in the file properties dialog) and click it. Nothing
  is installed — it is a single file.

### Checking that you downloaded what GitHub built

Every release carries `SHA256SUMS.txt` — the checksums of the `.exe` and the
`.AppImage`. Compare the file you downloaded with the line for it:

```powershell
Get-FileHash .\GyraCore_Primer_Design-<version>-setup.exe -Algorithm SHA256
```

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
```

The packages also carry a GitHub build attestation, which says which workflow,
in which repository and from which commit produced the file. With
[GitHub CLI](https://cli.github.com) installed:

```bash
gh attestation verify GyraCore_Primer_Design-<version>-setup.exe --repo GyraCore/GyraCore-Primer-Design
```

Neither replaces a publisher certificate: Windows will still warn that it cannot
verify who created the file, because signing requires a paid certificate. What
they do give is proof that the file came from this repository's public build and
has not been altered on the way to you.

Projects, results and downloaded organism data go to your user folder
(Windows: `%LOCALAPPDATA%\GyraCore Primer Design`, Linux:
`~/.local/share/gyracore-primer-design`), settings to `~/.config/gyracore_primer`.
**Uninstalling the program does not delete them**, and a new version installs over
the old one leaving everything in place.

The specificity check needs BLAST+ (NCBI) — the program downloads it for you on the
“Environment” page, also without administrator rights.

The ready-made packages do not contain ViennaRNA. Its license forbids redistributing it
for a fee, while the GPL gives everyone who receives this program the right to pass it on
for a fee — so the two cannot travel in one package, whatever this program costs (nothing).
Without it the program works and skips the template accessibility test. The
“Environment” page has a button that fetches it from PyPI into your own folder (no
administrator rights needed), and installed from source `pip` installs it along with the
other packages. Either way the two meet on the user's own machine and nothing is being
redistributed.

### From source (for people who develop the program)

A copy of the repository plus Python 3.12 or newer — described below. Installed this way the
program updates itself (`git pull`, after you agree); installed from a package, by
downloading the new installer.

### Building the packages yourself

Everything needed is in `packaging/`:

- `build_windows.ps1` — the `.exe` installer (needs Python and Inno Setup 6);
- `build_linux.sh` — the AppImage;
- `gyracore_primer.spec` — the PyInstaller recipe (shared by both);
- `.github/workflows/release.yml` — GitHub builds both files itself when a version
  gets a tag (`git tag v4.6.4 && git push origin v4.6.4`) and attaches them to the
  release together with the changelog entry.

The Windows file can only be built **on Windows** and the AppImage **on Linux** —
PyInstaller does not cross-build. That is why it is easiest to leave this to GitHub.

## 2. Running from source

### Windows

In PowerShell, in the program folder:

```powershell
py main.py
```

You can also double-click **`GyraCore Primer Design.bat`**. A desktop shortcut with
the icon is created by `Create desktop shortcut.bat`.

**The program does not need administrator rights.** All you need is Python for
Windows (python.org, 3.12 or newer); the program installs the rest itself on the
**Environment** page:

1. **Python packages** (customtkinter, primer3-py, biopython, numpy, openpyxl,
   optionally ViennaRNA) — the **Install** button;
2. **BLAST+** — the **Download BLAST+** button fetches the official package from the
   NCBI server (`ftp.ncbi.nlm.nih.gov/blast/executables/blast+/LATEST`), checks its
   md5 checksum and unpacks it into your user folder
   (`%LOCALAPPDATA%\GyraCore Primer Design\blast`). If you already have BLAST+
   (e.g. from the NCBI installer), click **Choose folder…**;
3. On the **Data and databases** page set the data source and the BLAST database.

**Whether an analysis can start is decided by the tool**, not by the data page. The
“Environment” page warns about the environment only (Python, libraries, BLAST+);
missing downloaded data is reported by the tool that needs it: primer design disables
its button and says what is missing, while cloning and SNP say it in the “Data for
this analysis” card. Tools that use no reference data (methylation, oligo analyser,
dPCR) always work and show no warnings.

**Every tool has its own requirements** — there is no single “preview mode” for the
whole program:

| Tool | What it needs |
|---|---|
| Project, Results and preview | nothing — you can always create a project and look at it |
| dPCR (concentration, dilution plan) | nothing (enzyme choice for digestion: biopython) |
| Oligo analyser, SNP genotyping, Methylation | primer3-py |
| Cloning | primer3-py, biopython |
| Primer design | primer3-py, biopython, numpy, BLAST+ |

**WSL is not needed for anything.** Every analysis runs in the system the program is
installed in. Every package it needs (primer3-py, biopython, numpy, openpyxl,
ViennaRNA) has releases for Windows and for Linux — ViennaRNA for the same Python
versions on both — and BLAST+ has official NCBI packages for both systems, which the
program downloads itself. Started inside WSL it is simply the Linux version.

### Linux

```bash
./scripts/gyracore_primer.sh
```

On first start the script creates a Python environment in
`~/.local/share/gyracore-primer/venv`, installs the packages and opens the window.
Under WSL it works the same way (the window through WSLg).

**BLAST+ without `sudo`:** if you have no administrator rights (a university server,
for example), click **Download BLAST+** on the **Environment** page — the program
downloads the NCBI package into `~/.local/share/gyracore-primer/blast` and uses it
from there. With administrator rights `sudo apt install ncbi-blast+` also works.

## 3. Environment check (the “Environment” page)

At start the program checks every component. **Design stays blocked as long as
anything required is missing.** Missing items are at the top of the list, each with a
button:

- **Install** — for Python packages (`pip`) and system packages (`apt`; the program
  asks for the sudo password and stores it nowhere),
- **Set** — for data (the sequence index, BLAST databases); takes you to the
  “Data and databases” page.

What is checked:
- Python ≥ 3.12 and tkinter,
- packages: customtkinter, Pillow (with ImageTk), primer3-py, biopython, numpy,
  openpyxl, ViennaRNA, and on Windows also truststore and certifi (HTTPS certificates),
- BLAST+: `blastn`, `makeblastdb`, `blastdbcmd`,
- the sequence source: the local sequence database (the index of downloaded data),
- the RNA BLAST database (checked for `-parse_seqids`),
- the genome database (optional).

## 4. Data and databases (the “Data and databases” page)

**The program designs primers only from data stored on disk.** It downloads no
sequence while computing — so the same project can be repeated on the same annotation
release (release, dates and SHA-256 checksums go into the report), and specificity can
be checked with BLAST+ against the whole transcriptome, not just the variants of one
gene. No e-mail address and no NCBI API key are needed for anything.

There are two ways to get that data:

| Way | What you do | When to choose it |
|---|---|---|
| **Download data** | one button: the program downloads the RefSeq data of the chosen organism into `data/organisms/<species>/<release>/`, builds the index and the BLAST database | ordinary work |
| **Choose folder** | you point to a folder with files downloaded earlier (`*.rna.gbff.gz`, `*_rna.fna.gz`, BLAST databases, an index); the program recognises what is there and builds whatever is missing | data kept on a shared team drive |

BLAST databases can be downloaded and built with one button, or you can point to
ready-made ones. A download can be interrupted and is resumed on the next attempt.

Without downloaded data you can still compute everything that needs no annotation:
your own sequences (FASTA) and the tools that work from pasted sequence — the oligo
analyser, methylation, dPCR, cloning from a pasted ORF.

**Exon structure.** The program takes exon–exon junctions from the GenBank RNA files.
If they are not there, it downloads the genome annotation
`GRCh38_latest_genomic.gff.gz` (about 60 MB) and reads the exons from the
transcript-to-genome alignments (`cDNA_match`, coordinates within the transcript
itself). The **Data status** card shows how many transcripts have exon structure.

Rough sizes:
- GenBank RNA: 0.5–1 GB to download, index about 0.3 GB,
- FASTA RNA: about 0.1 GB, BLAST database about 0.5 GB,
- genome (optional): about 1 GB, BLAST database 3–4 GB.

### Organism

At the top of the “Data and databases” page you choose the organism: from the list
(human, mouse, rat, zebrafish, chicken, pig, cattle, sheep, dog, macaque, rabbit,
Xenopus, Drosophila, C. elegans, Arabidopsis) or by typing a Latin name or a taxid.
The program finds the RefSeq reference genome with transcript annotation in NCBI —
only for such organisms can gene variants be checked and a primer placed on an
exon–exon junction. Every organism and every version of its data has its own folder
(`data/organisms/<Species>/<version>`) and its own BLAST databases.

Main variant: MANE Select (human only), RefSeq Select (human and mouse), for the rest
a heuristic (“transcript variant 1” or the longest coding one) — the report says so,
and the variant can be set by hand (`GENE NM_xxxxx`).

**Data versions and the “My organisms” window.** Every data version of an organism has its
own folder `data/organisms/<Species>/<assembly>_<release>/` (e.g.
`Mus_musculus/GRCm39_RS_2024_02`) — a new RefSeq annotation release never overwrites
an old one. The “My organisms” window (the “Manage organisms…” button; a compact list with a
search box) shows
the versions on disk and the releases available in NCBI; each can be downloaded,
selected for design, or deleted. The “Organism” card reports a newer release, and the
project and the report record the data version (for the methods section of a paper).

The window also shows **exactly what this organism will be computed with**, in three
sections:

- **Set for this organism** — the sequence index, the RNA BLAST database and the
  genome BLAST database: what is set and which data version it comes from. This is
  what the tools will use when you select this organism. A component you have not
  chosen by hand is found by the program in the default version's folder, and it says
  so.
- **Sequence index — available** and **BLAST databases — available** — everything on
  disk across *all* data versions of this organism, with a “Set as default” /
  “Set as RNA” / “Set as genomic” button. So you can, for instance, keep the index
  from a new release and take the BLAST database from a ready-made NCBI one. When the
  components come from different releases the window says so plainly — and the project
  and the report record what was actually used anyway.

A BLAST database **has no release of its own**: it is built from the FASTA file of a
particular annotation release and lives in that release's folder, so its version is
that release.

**What an organism cannot have, the program does not ask about.** The genome-database
field, the “Download and build the genome database” button and the “Genome as well…”
option are disabled, with the reason given, when the organism has no genome file
(added from a transcriptome only, an Ensembl release with no DNA file). The same on
the “Project data” page.

**Ensembl and Ensembl Genomes.** In this window “Add from Ensembl” (or “Look for this
organism in Ensembl” for an organism from NCBI) adds an organism from Ensembl
(vertebrates) or Ensembl Genomes (plants, invertebrates, fungi, protists). The program
downloads the transcripts (cDNA + ncRNA), the GTF annotation and optionally the
genome; the last 6 releases are listed and can be kept side by side, also next to
RefSeq versions. Main variant: MANE Select / Ensembl canonical.

**Bacteria, archaea and viruses.** Type the name or the taxid (e.g. *Escherichia
coli*, 2697049 for SARS-CoV-2): the program downloads the genome and the GFF3
annotation from NCBI RefSeq and builds gene transcripts from them. Genes have no
introns, so pairs are made without an exon–exon junction (DNase and a −RT control are
mandatory); the gDNA test skips the gene's own locus and looks for other copies.
The **host check** (“Design” → “5. Parameters”) tests whether the pair gives a product
in the host (human, for example).

**Your own organism from files** (a button in this window) accepts:

- **a genome (FASTA) + an annotation (GTF or GFF3)** — from Ensembl, GENCODE,
  FlyBase, WormBase or your own assembly; transcripts are spliced from exons, so
  junction primers and variant checking work. Main variant: MANE Select / RefSeq
  Select / Ensembl canonical, if the annotation marks them;
- **a transcriptome (FASTA)** — Ensembl cDNA or Trinity, for example; without exon
  boundaries (no gDNA protection — DNase and a −RT control are mandatory).

The program builds the same index and BLAST databases from them as for RefSeq
(`data/organisms/<Species>/custom_<version>`); the source files stay where they are.
A custom organism works entirely from local data.

**Data record (for publication).** Every data version has a `data_provenance.json`
file (source, release, addresses, download date, SHA-256 checksums of the files, tool
versions), and a project has `data_sources.json` with the versions it used. The project
report shows them in the “Methods and sources” part together with a ready-made sentence
for the methods section. For a custom organism the “Keep a copy of the files” option
leaves a copy of the source files in the program's folder, so the data can be rebuilt
without the originals.

## 5. Gene list, your own primers, target region and material

In the **2. Genes** field each line is one gene (symbol or Gene ID), optionally
followed by:

| Entry | Meaning |
|---|---|
| `BRCA1 NM_007294` | main variant / reference set by hand (e.g. designing for a variant other than MANE) |
| `TP53 ex4-8` | target region: primers and amplicon only in exons 4–8 of the reference |
| `TP53 500-900` | target region: nucleotides 500–900 of the reference (from 1) |
| `GAPDH FORWARD REVERSE` | **check your own pair** (15–60 nt, 5′→3′) — the program does not design it, it evaluates it |
| `GAPDH FORWARD REVERSE PROBE` | as above, with a TaqMan probe |

Several lines with the same gene and different primers mean several pairs to check. A
user pair is evaluated exactly like the program's own pairs (Primer3 `check_primers`,
position on the variants, junction/intron, structures under reaction conditions, the
Primer-BLAST binding rule, off-target and gDNA, SNPs, amplicon, melt curve). Values
beyond the profile thresholds appear as **notes** in the pair's card and rule out
recommendation. The program recognises a reversed F/R order by itself.

**Your own sequences** — the switch above the “Genes” field: instead of RefSeq genes
you paste transcript sequences (an organism without RefSeq, a construct, a virus, a
bacterium). **Pasting the bare sequence is enough** — no header is needed, and an
empty line separates consecutive sequences:

```
GCTAAAGACAATTACATAACATACGGGCTTACGGATCCAAGTGCAACGCATAGTC
gtaagtttccctaacttgcag                 (lower case = intron)
CCTGGAAATTTCCGGAAGCTTAGCCATGAGTCCAGG
```

- **exons in upper case, introns in lower case** — this is how Ensembl and UCSC export
  sequence; the program cuts the introns out and remembers the exon boundaries.
  Instead of that you can put a `|` at the boundary. Digits and spaces (GenBank
  numbering) are ignored;
- variants of one gene are joined by a `>name gene=MYGENE` header (an official symbol
  is best — then BLAST recognises hits in the same gene); `main` marks the main
  variant, `region=ex3-5` limits the region; lines starting with `;` are comments;
- without exon boundaries a pair gives no gDNA protection (the program says so under
  the field); the **“Sequences without introns”** option (bacteria, RNA viruses, cDNA
  constructs) then allows a pair to be recommended, but DNase and a −RT control are
  mandatory;
- specificity across variants is computed on the sequences you gave; off-target on the
  BLAST database of the selected organism (when there is one); SNPs are not checked;
  NCBI/RefSeq data is not needed.

**Probe type** (when a TaqMan probe is ticked):
- **Standard** — 18–30 nt, Tm 7–11 °C above the primers;
- **Double-quenched** (ZEN/TAO) — 20–36 nt, Tm 5–10 °C above; the background stays low
  also for longer probes (IDT data).

MGB probes are not designed: the MGB group raises Tm strongly (Kutyavin 2000) and only
the manufacturer's paid software models it — the result could not be checked free of
charge.

**Material and reverse transcription** (the **5. Parameters** field):
- **Standard** — amplicon 70–150 bp anywhere in the transcript;
- **FFPE / degraded RNA** — amplicon 60–100 bp, not extended when the criteria are
  relaxed (Antonov 2005);
- **oligo(dT) RT** — the amplicon first in the last 1500 nt of the transcript (closer
  to the poly(A) tail; Ståhlberg 2004, Nolan 2006). When there is no pair meeting the
  criterion there, the program designs on the whole transcript and says so in the
  notes.

### Standalone tools and their result sets

Cloning, SNP genotyping, methylation, dPCR and the oligo analyser **need no project** —
they compute from whatever you paste into them. The right-hand column of each of these
tools has three parts:

| Card | What is in it |
|---|---|
| **Set** | the set name, “New”, “Previous results”, “Delete set”, the project selector and a line saying where the next computation will go |
| **Analysis** | the status message, the big button (“▶ Design”, “▶ Analyse”) and “Stop” |
| **Results** | tiles of the analyses in the current set (clicking one puts it back into the form) and the result of the last computation |

An analysis saves itself to `results/<tool>/<set name>/` (e.g.
`results/methylation/Test/`). The name is optional — an empty field gives a name from
the date (`2026-12-02_0830`), so that “paste and compute” stays quick.

- **New** — the next analysis goes into a new set instead of being added to the
  current one.
- **Previous results** — a list of **all** the tool's sets, each with the number of
  analyses and a date. “Load” puts a saved analysis back into the form (with its input
  and settings), “Append here” directs further analyses to that set, “Delete” removes
  the whole set.
- **Delete set** in the “Set” card removes the one you are working on.
- **Set report ⤓** saves `report.html` in the set's folder: a tree of its analyses, a
  PL/EN switch inside the report and printing on a white page — **the PDF is made from
  that file with the “Print” button**, exactly like the project report. When the set is
  linked to a project, the cover page records it.
- **For a reviewer ⤓** saves `reviewer_pack.html` — a package about **what** this
  result was computed with (see below).

#### The reviewer pack (what it was computed with)

Reviewers sometimes ask not about the result but about the computation. The **“For a
reviewer ⤓”** button — in the set card of every tool and in the project's “Results and
preview” (for primer design) — saves a single HTML file; the PDF is made from it with
the “Print” button, as with the other reports. Inside:

- **What was computed** — the input and settings of every analysis in the set.
- **How to repeat it** — the Python call with **the same** arguments, ready to paste
  (the sequence in full, not shortened). For primer design, also the `blastn` command
  line with the specificity-check parameters.
- **Thresholds and criteria** — read from the module's constants at the moment the pack
  is created (for primer design: from the argument set of the chosen profile), so they
  always match the code.
- **The code that computed it** — fragments read from the running program (the
  `inspect` module), with file names and line numbers. The GPL-3.0-or-later licence
  allows copying and publishing them.
- **Methods and sources** — the method description from the module (formulas, criteria,
  source numbers) and the full citations. The program **does not reproduce** the
  content of publications — it cites the source, because the text of an article belongs
  to its publisher.

The pack takes everything from the program itself, so it cannot drift away from what
actually produced the result. The test `tests/test_audit.py` additionally checks that
the call from the pack, run again, gives **the same** result the analysis saved.

dPCR has no “Analysis” card: it is three independent computations on one page
(concentration, dilution plan, enzyme choice), each with its own button next to its own
card.

#### Result versions

**Overwriting keeps the previous result if the new one differs from it; when the result
is the same, nothing is added.** The same rule applies everywhere:

- **in a tool's set** — computing the same input again overwrites the record, and the
  previous one lands in `<set>/versions/`. In the “Previous results” window every
  analysis has its versions underneath it (“⤷ previous version”, date, program
  version) — they can be loaded or deleted one by one. The tile in the card shows `·N`
  when an analysis has earlier versions.
- **in a project, for each gene** — computing the same gene again overwrites
  `primers.json`, and the previous one goes to `<GENE>/versions/`. The gene's card gets
  a “Previous versions of the result (N)” line: **“What changed”** (the list of fields
  that differ), **“Download ⤓”** and **“Delete”**.

Versions do not count as separate analyses (lists and counters do not see them), and
deleting a version never touches the result itself. Timestamps are not a difference —
saving the same content again leaves no version.

#### Linking a set to a project

In the “Set” card you can (optionally) point to **the project this analysis belongs
to**. This is **a reference only**: it is saved in the set (`run.json`) and in each of
its analyses (`.gcres.json`) as the project name and **its creation date** — nothing is
added to the project. Thanks to that:

- the project shows **“Linked analyses (outside the project)”** in “Results and
  preview” and lists them in its HTML report — it finds them by looking through the set
  descriptions;
- **deleting a project does not take the analyses with it.** The program says plainly
  how many sets will remain on disk, and offers — as a choice that is off by default —
  to delete them as well. The other way round all the more so: deleting a set does not
  touch the project.
- a set whose project has been deleted shows it as “(project deleted)” with the date —
  because that is still the truth about that analysis.

A project is identified by **the name and the creation date together**: the date alone
has a resolution of one minute (two projects from the same minute would look like one),
and the name alone does not distinguish a deleted project from one created again under
the same name.

The cost of this design: since it is a reference and not a copy, **copying the project
folder alone to another computer leaves those analyses behind** — the project will know
about them only where their folders are.

The tool folder names (`oligo`, `cloning`, `sanger`, `snp`, `methylation`, `dpcr`) are
reserved: a project cannot be called that, because it would sit in the same place.

Only **Project data**, **Primers** (primer design) and **Results and preview** require a
project — a project collects the genes, the settings, the data version and the report.
In the menu all three stand **under “Project”**, in an indented branch (visible also on
the collapsed icon bar), and are dimmed as long as no project is open.

### Data: the program's library versus the project's data

Data exists on two levels, and the distinction is deliberate:

| Where | What it is | When available |
|---|---|---|
| **Data and databases** | the library of the whole computer: **adding** organisms (from the built-in list, by name/taxid, or by hand — from files on disk **or from a download address you give**), downloading their data and building BLAST databases. **It blocks nothing and never turns red** — not having downloaded something is not a fault. Deleting and correcting what you added: the “My organisms” window (the “Manage organisms…” button) | always |
| **Project data** (under “Project”) | the organism, release and files **this** project computes with | only with a project open |
| **Data for this analysis** (a tool's card) | the organism **this** analysis will use, and a line saying what will come out of it | in tools that use reference data |

**Primer design needs organism data most of all** (transcripts, exons, off-target), so
the choice belongs to the project, not to the program — otherwise the same project
would be computed once on mouse, once on human, depending on what happened to be set.
On the **“Project data”** page you choose the organism from the library (the list says
whether the data of that release is complete) and the files (the program fills them in
from the organism's profile); **“Apply to the project”** saves the choice in
`project.json` and switches the program to it. What is not in the library cannot be
chosen — the page sends you to “Data and databases”, because that is where you download
it.

The choice has two steps. The **organism** field holds the same catalogue as “Data and
databases”: first **My organisms** (including the ones added by hand), then the built-in
groups (animals and plants, bacteria, viruses, fungi, plants from Ensembl) with common
names. **Any** of them can be chosen — if nothing has been downloaded for it, the
program says so plainly (“No data has been downloaded yet for *Mus musculus*”) instead
of pretending the organism does not exist. The **release** field holds **only data that
is on disk**; when there is none, the **“Open ‘Data and databases’” button turns red**.

The **cloning** and **SNP genotyping** cards have their own organism selector taken from
the library. It applies to that tool only — it changes nothing in the program. When a
set is **linked to a project**, the choice is **filled in from the project and locked**,
with a note saying so; unlocking requires a deliberate **“Change anyway”** and warns
that the result will not be directly comparable with the rest of the project. What it
was computed on is saved **in the analysis envelope and in the set description**, and
the set report prints it on the cover.

**Opening a project switches the program to its data without asking** and says so in a
message. A question appears only when the choice cannot be honoured — because those
files are no longer on disk; the “This project's data” card then turns red and offers
**“Download this release”**.

### Cloning (primers for an ORF)

The **“Cloning”** page designs primers for cloning an open reading frame (from ATG to
the stop codon) into a vector:

- **the ORF comes from the CDS annotation** (a GenBank record or a GTF/GFF3 file stored
  in the index) — the program does not guess the reading frame from the sequence. You
  can also paste the ORF itself.
- **5′ tail**: a restriction site (named as in REBASE, e.g. `EcoRI`) with protective
  bases (6 by default) or your own overlap with the vector (Gibson / In-Fusion).
- **The annealing part** is 18–30 nt with Tm ≥ 60 °C under reaction conditions; the
  annealing temperature is chosen from it, not from the whole primer.
- **Checks**: whether the enzyme cuts inside the insert, whether the stop codon stays
  (protein without a C-terminal tag), whether the tail is a multiple of 3 (N-terminal
  fusion), hairpins and dimers of the whole primer, the Tm difference of the annealing
  parts.
- **Sanger sequencing** (card 4): a plan for checking the construct — how many reactions
  and which primers are needed to read the whole product, covering both strands. A
  primer sits 50–300 nt before the region to be read and must match in only one place
  in the sequence; the edges of the insert are left to vector primers (M13, T7, SP6,
  CMV). The usable read is set to 300–900 bases (700 by default).

An index built by an older version of the program has no CDS position — “Data and
databases” then shows “no ORF (CDS) position” and the “Download / complete in the chosen
folder” button rebuilds the index from the downloaded files (2–3 min, without
downloading again).

### SNP genotyping

The **“SNP genotyping”** page designs an assay for one variant. You give the variant by
its **rs** number (alleles and position from Ensembl, sequence from the downloaded
genome or from Ensembl) or paste your own sequence with the SNP marked:
`ACGT[A/G]TTCA` (IUPAC codes work too: R, Y, S, W, K, M).

| Assay | What you get |
|---|---|
| **ARMS** (two reactions) | for each allele a primer with its 3′ end on the SNP and a deliberate second mismatch, plus a common primer |
| **tetra-ARMS** (one reaction) | two outer primers (a control band) and two inner ones; three bands on the gel |
| **HRM** | a short amplicon with the SNP, the predicted Tm of both homozygotes and the difference between them |

The program chooses the mismatch by computing **the stability of the primer's 3′ end on
the template of each allele** — that is what decides extension. HRM also gives the
**SNP class**: changes between the A::T and G::C pairs give a Tm difference of
0.8–1.4 °C, while changes that keep the pair (C/G, A/T) give under 0.4 °C and require
spiking with 15 % of a known homozygote.

Every assay must be validated on samples of known genotype; with ARMS every reaction
must contain an internal control.

### Methylation

The **“Methylation”** page designs assays on bisulfite-converted DNA. You paste the
**genomic sequence, before conversion** (a promoter, a CpG island) — the program does
the conversion itself.

| Assay | What you get |
|---|---|
| **BSP** | a pair without CpG in the primers: it amplifies both templates equally, methylation is read from the sequence of the product |
| **MSP** | a separate pair for the methylated and the unmethylated template, both in the same place |
| **MS-HRM** | a short amplicon and the predicted Tm difference between the methylated and the unmethylated product |

After conversion the two strands are no longer complementary, so you choose one (the
“Strand” switch). BSP primers must contain converted cytosines — they are the control of
complete conversion; the program makes sure at least one is close to the 3′ end. In MSP
the CpG should lie in the last 3 nt of the 3′ end, and the program measures the
discrimination between templates by the stability of the 3′ end on both.

The program also shows CpG islands (window, G+C, observed/expected CpG) — the thresholds
are a setting of the program, not a standard.

### dPCR (digital PCR)

In the **5. Parameters** card the **“dPCR”** detection limits the amplicon to 200 bp and
switches the melt curve off (the readout is an end-point one). A separate **“dPCR”** page
computes what digital PCR requires:

- **concentration from the Poisson distribution**: λ = −ln(1 − p), concentration =
  λ / partition volume, the 95 % confidence interval and the CV of the estimate. Zero
  positive partitions gives only an upper bound (“below the limit of detection”), all
  positive — a note about saturation;
- **dilution plan**: a table of λ, expected positive partitions and CV for successive
  dilutions, with a hint which one lands closest to λ ≈ 1.59, where the CV is smallest;
- **genomic DNA digestion**: after pasting the amplicon the program shows the enzymes
  that do not cut inside it — such an enzyme is used to digest gDNA and separate copies
  lying close together.

You give the partition volume and the number of partitions yourself — the program does
not know the parameters of individual instruments. For publication, dMIQE2020 requires
among other things the number of partitions analysed and total, the partition volume,
how the threshold was set, and the concentration with its confidence interval.

## 6. Projects, results and export

**The project's HTML report** (`project_report.html` in the project folder,
`index.html` in the strategy folder, the “Combined HTML” button) is interactive: a
strategy switch, a searchable gene list, a summary and gene details in tabs. It is a
single file — you can send it by e-mail.

**A project** is a named set of genes computed with the same settings. On the
**Design** page, in the **1. Project** field:
- type a new name and the program creates the project (a folder in the “projects
  folder”, `results/` by default),
- in the **3. Design strategy** field you can tick one or both strategies. Each has its
  own subfolder in the project (`pan-isoform/`, `main-variant/`),
- or choose an existing project from the list. The program loads its settings and
  **adds** the genes you typed to the project (a gene already there is recomputed).
  The **Recompute all genes of the project** option computes the whole project afresh.
  When the settings differ from the project's settings, the program asks whether to
  recompute everything, so that all genes are computed the same way.

The **Reference genes…** button (the **2. Genes** field) lists candidate reference
genes from the literature for the chosen organism (human, mouse, rat, yeast,
Arabidopsis, zebrafish) and adds the ticked ones to the list. These are candidates, not
a ready-made choice: MIQE requires at least two reference genes whose stability has
been verified in your own samples (geNorm, NormFinder).

The **2. Genes → DNA region** field — a DNA target (ChIP-qPCR, a promoter, a genome
region). One region per line; the program accepts the notations you can copy from a
genome browser or a spreadsheet:

```
chr1:1,000,000-1,000,400 PROMOTER      (also 1:1000000..1000400, without “chr”)
chr1  1000000  1000400  PROMOTER       (columns: spaces, tabs, semicolons)
```

Numbering from 1, both ends inclusive, at most 20 000 nt. Instead of coordinates you
can paste the DNA sequence itself (an empty line separates consecutive ones).
Specificity is computed on the genome (places other than your own region) — a
downloaded genome is needed (the “Data and databases” page).

The **Oligo analyser** page: paste any primer or probe (and optionally a second oligo)
and the program gives the Tm (under reaction conditions and Primer3), GC, hairpin,
homodimer, 3′-end dimers, the heterodimer with its structure, and an assessment against
the same thresholds as in design.

**Reference data belongs to the project.** Every run saves in the project the organism,
the data release (e.g. `NCBI RefSeq GRCh38_latest`) and the paths to the index and the
BLAST databases; the run history notes the data version separately for each run. When
you open an older project after downloading newer data, the program shows both versions
and asks whether to compute it **on the project's data** or **on the current data** (it
notes the change in the project and in the report). Choosing “on the project's data”
switches the organism, the data folder, the index and the BLAST databases, so
specificity too is computed on what the project stood on — data is kept by release
(`data/organisms/<Species>/<release>`), so downloading a newer RefSeq does not delete
an older one. If the project's files are gone, the program says so plainly and offers to
download that release again.

The **Results and preview** page.

**Tool results save themselves.** A finished analysis goes straight into the project —
there is no “save” button on the tool pages, because all results belong to the project
anyway and are viewed here. Repeating the same computation (the same input and the same
settings) overwrites the previous record; computing something different starts a new
analysis.

The page holds:

- the project selector at the top and, below it, the project card: strategies, number
  of genes, dates, settings, folder and actions (combined report, folder, **Delete
  project**),
- the gene list with a colour status, the laboratory card and all the pairs,
- **a bar of tool icons** under the project card: primer design, oligo analyser,
  cloning, SNP genotyping, methylation and dPCR, each with a count of analyses.
  Clicking one shows that tool's analyses — what went in, with which settings, when
  they were made and in which version of the program. Each has **Download ⤓**,
  **Load into the tool** and **Recompute**; in the header, **Load an analysis ⤒** opens
  a `.gcres.json` file from disk, and **Download everything ⤓** packs the whole project
  into one ZIP file. A project made up only of additional analyses (without primer
  design) also has a full preview.
- **Download the report** for a gene and **Project report** for the whole project — both
  as a single HTML file. **The PDF is made from the report** with the “Print” button: it
  comes out on a white page, in the language the report is currently set to (PL/EN), and
  covers exactly what that file contains — the whole project or one gene,
- **For a reviewer ⤓** — a pack about **what** the primers in this project were computed
  with: the code, the call with the parameters used, the `blastn` command line, the full
  list of profile thresholds, the methods and the citations (described above, under
  “Standalone tools”),
- **Oligo order** — an Excel/CSV sheet for ordering primers and probes: the best pair of
  each gene, all recommended ones, or all pairs; names (`GENE_F`, `GENE_R`, `GENE_P`),
  sequences, scale, purification, probe dye and quencher, plus an “IDT bulk” tab with
  the IDT modification notation (e.g. `/56-FAM/…/ZEN/…/3IABkFQ/`). Modification codes
  differ between suppliers — check them before ordering,
- **Validation sheet** — an Excel file for testing the pairs in the laboratory: a
  standard curve with formulas (slope, efficiency, R²), NTC and −RT controls, a melt
  curve with the predicted Tm; you enter only the Cq values and the sheet evaluates the
  criteria (the thresholds are editable),
- **Primer compatibility** — the project report opened on the gene × gene matrix:
  dimers and 3′-end dimers between the primers (and probes) of DIFFERENT genes under
  the project's master-mix conditions; important in multiplex and with a shared master
  mix (Elnifro 2000); the **SYBR multiplex** section checks whether the products of the
  genes differ in melting Tm (≥ 3 °C) and proposes a set of recommended pairs with the
  largest spacing,
- next to each gene, links to databases of ready-made pairs: **PrimerBank** (human,
  mouse) and **qPrimerDB 2.0** (1172 organisms); enter a pair you find in “Genes” as
  `GENE F R` and the program will check it,
- **Open from disk…** opens a results folder outside the projects folder (it works
  without the computation part).

Colours: green = recommended, amber = meets the strategy's criterion but off-target or
gDNA were not checked or were detected, red = does not meet the criterion.

The project folder:
```
project.json              name, settings, reference data (organism and release),
                          gene list, run history, program version
project_report.html       project report: a tree of results, PL/EN, printing to PDF
tools/                    analyses of the additional tools (<tool>/*.gcres.json)
main-variant/             results of the “main variant” strategy (if chosen)
  index.html, summary.tsv, miqe_primers.xlsx, miqe_primers.tsv
  <GENE>/report.html, primers.xlsx, primers.tsv, primers.json
pan-isoform/              results of the pan-isoform strategy (if chosen) — as above
```

## 7. Command line (without the window)

```bash
.venv/bin/python -m gyracore_primer.engine.design genes.txt --mode pan --local-db data/organisms/Homo_sapiens/GRCh38.p14_RS_2026_11/refseq_rna.sqlite --blast-db data/organisms/Homo_sapiens/GRCh38.p14_RS_2026_11/blast/GCF_000001405.40_GRCh38.p14_rna
```

The sequences must be on disk: `--local-db <the index of the downloaded data>`, your own
sequences in a FASTA file (noted in `genes.txt`) or one gene from a GenBank file
(`--gb`). The engine does not connect to NCBI for sequences.

The `genes.txt` file uses the same notation as the “Genes” field (region, own primers).
Material: `--material standard|ffpe|oligodt`. An organism without introns:
`--intronless`; host: `--host-blast-db <the host's RNA database> [--host-genome-db …]
--host-name "Homo sapiens"`.

## 8. Methods and sources

| Element | Criterion | Source |
|---|---|---|
| Main variant / reference | MANE Select → RefSeq Select → Ensembl canonical → “variant 1” → longest coding | Morales 2022; Ensembl |
| Data sources | only data downloaded to disk: NCBI RefSeq (RS_… annotation releases), Ensembl / Ensembl Genomes (releases), user files (GTF/GFF3), bacteria and viruses: genome + GFF3 (PGAP) | O'Leary 2016; Dyer 2025; Yates 2022; Tatusova 2016; GFF3 |
| Genes without introns | a pair without a junction, specific for the variant; the gDNA test skips the gene's own locus; DNase and −RT mandatory | Ye 2012; Bustin 2009 |
| Host check | BLAST against the host's transcripts (and genome), the same binding rule | Ye 2012; Camacho 2009 |
| Data versions and the data record | a folder per version, SHA-256 checksums, a sentence for the methods section | FIPS 180-4; Wilkinson 2016 (FAIR) |
| Tm, structures | Primer3 + SantaLucia 1998; SantaLucia salt correction with Mg²⁺ conversion | Untergasser 2012; von Ahsen 2011 |
| Exon–exon junction | ≥ 12 nt on the 5′ side, 4–8 nt on the 3′ side (“Max 3′ match” = 8). Primer-BLAST asks for ≥ 7 nt on the 5′ side; the program requires more so the 3′ side fits the “Max 3′ match” limit — stricter than the default | Primer3/Primer-BLAST; NCBI 2020 |
| Specificity | ≥ 2 mismatches, including ≥ 2 in the last 5 nt of the 3′ end; targets with ≥ 6 ignored; products ≤ 4000 bp | Ye 2012 |
| BLAST | blastn-short, word 7, E 30000, no low-complexity masking | as in Primer-BLAST |
| Structures under reaction conditions | Mg²⁺/dNTP/primer from the master mix | von Ahsen 2001 |
| Heuristics (not a standard) | ≤ 3 contiguous Watson–Crick pairs at the 3′ end, template accessibility — folded on the amplicon segment, not the whole transcript (ViennaRNA) | laboratory practice; the PrimerBank benchmark |
| Primer GC | 40–60 %, fallback step 30–70 % (within the Primer3 range 20–80 %) | Untergasser 2012 |
| SNPs in the binding sites | Ensembl REST (dbSNP), MAF ≥ 1 %; a SNP in the last 5 nt of the 3′ end rules out recommendation | Lefever 2013 |
| Amplicon structure | ViennaRNA at Ta, the binding sites | Bustin & Huggett 2017 |
| Melt curve | a Poland–Scheraga type model (NN SantaLucia 1998, loops σ = 1.26·10⁻⁵, c = 1.8, strand dissociation): the −dθ/dT curve (what HRM shows as −dF/dT), Tm, number of peaks, melting map. Not calibrated against measurements or uMELT — use it for the number and spacing of peaks | SantaLucia 1998; Blake 1999 (MELTSIM); Blossey & Carlon 2003; Poland 1974; Dwight 2011 (uMELT) |
| TaqMan probe (option) | Primer3 internal oligo, Tm +7–11 °C, no G at the 5′ end | Primer Express; Primer3 |
| Report | MIQE / MIQE 2.0 (+ the `miqe_primers.xlsx` table) | Bustin 2009, 2025 |
| Your own primers | Primer3 `check_primers` + the same checks as in design | Untergasser 2012; Ye 2012 |
| FFPE / degraded RNA | amplicon ≤ 100 bp | Antonov 2005 |
| Standard / double-quenched probe | 18–30 nt, Tm +7–11 °C / 20–36 nt, Tm +5–10 °C (MGB — no, because its Tm is only in paid software) | Primer Express (guidelines); IDT; Kutyavin 2000 |
| Primer compatibility in a project | heterodimers and 3′ dimers between genes, profile thresholds | Untergasser 2012; Elnifro 2000 |
| Ready-made pairs | PrimerBank, qPrimerDB 2.0 (links) | Wang 2012; Li 2025 |
| Cloning primers | ORF from the CDS annotation; annealing part Tm ≥ 60 °C; 6 bases before the restriction site; check for sites inside the insert | Addgene; MIT OCW 7.15; REBASE |
| Sanger sequencing | a read of 300–900 bases (700 by default), a primer 50–300 nt before the target, unique in the sequence, the edges covered by vector primers | Addgene; MIT OCW 7.15 |
| SNP genotyping | ARMS (3′ end on the SNP + a deliberate second mismatch), tetra-ARMS, HRM (SNP class, ΔTm of the homozygotes) | Newton 1989; Ye 2001; Kwok 1990; Liew 2004 |
| Methylation | bisulfite conversion, CpG islands, BSP (no CpG + conversion control), MSP (CpG near the 3′ end), MS-HRM (ΔTm of the products) | Herman 1996; Clark 1994; Li 2002; Wojdacz 2007 |
| dPCR | λ = −ln(1 − p), concentration = λ / partition volume, CI from the Wilson interval, CV smallest at λ ≈ 1.59; gDNA digestion with an enzyme that does not cut the amplicon | dMIQE2020; Dube 2008 |
| oligo(dT) RT | the amplicon in the last 1500 nt of the transcript where possible | Ståhlberg 2004; Nolan 2006 |

In silico results need validation: a standard curve, a melt curve with a single peak, an
NTC without a peak, a −RT control.

**Benchmark** ([`docs/BENCHMARK.md`](docs/BENCHMARK.md), PL:
[`docs/BENCHMARK.pl.md`](docs/BENCHMARK.pl.md)): 294 mouse pairs from PrimerBank, 255 of them with
a sequencing result for the product plus design for 50 random genes. The
specificity check separates pairs that worked from pairs that did not (93 % vs 81 %
successful); the structure warnings and the notes from the Primer3 rules do not; the 3′
end rule of the restrictive profile turned out to be too strict. The methods were
changed on that basis (2.0.0) and the whole benchmark was repeated (part 3): the share
of genes with a recommended pair rose from 14 % to 36 % (main variant) and from 46 % to
68 % (pan-isoform), with no gene losing anything (McNemar's test, *p* ≤ 0.001), at the
cost of design taking about three times longer. The limitations are described as well.

## 9. Appearance, version, privacy

The program and the HTML reports use a dark theme with purple accents; printing (PDF)
switches to a white page with black text. The icon (`assets/primer_design_icon.*`: SVG,
PNG, ICO) shows a DNA helix with the arrows of the F primer (above the helix) and the R
primer (below it).

The version number is in `gyracore_primer/version.py`; it is shown in the sidebar, in
the reports and in `primers.json`. The changes are described in `CHANGELOG.md`. The
privacy policy, the disclaimer and the rules for using the name and the logos open from
the program's footer (full texts: [`docs/PRIVACY_POLICY.md`](docs/PRIVACY_POLICY.md),
[`docs/DISCLAIMER.md`](docs/DISCLAIMER.md), [`docs/TRADEMARKS.md`](docs/TRADEMARKS.md)).

**Updates.** The program checks by itself whether the repository it came from has a
newer version — once a day at start, and on demand with the “Check for updates” button
in “About”. When there is a newer one, it shows a window with the version numbers and
the changelog entry; the update (`git pull --ff-only` in the program folder) starts only
after you click “Update now”. The new version runs after a restart, and the program
offers it.

- **A change of the first number of the version is a change of the methods** — the
  window then says plainly that the results may differ from the previous ones. The
  version number is saved in every result, so older ones stay readable.
- **Local changes to the code hold the update back.** The program overwrites nothing
  you have changed: the window lists the files that stand in the way, the main button
  becomes “Open the program folder” instead of the update button, and merging the new
  version with your own fixes stays on your side (version-control tools).
- A copy unpacked from an archive (without `.git`) cannot be updated this way; the
  button is then disabled with an explanation.
- The check at start can be switched off (“About” → “Updates”). It is the only request
  the program makes on its own: a download of the file with the version number, with no
  gene data and no user identifier.

**Language (PL / EN).** The switch at the bottom of the sidebar changes the language of
the window, the messages, the computation log, the HTML reports and the legal documents
(`PRIVACY_POLICY.md`, `DISCLAIMER.md`). The choice is remembered. From the command line:
`--lang en`.

## 10. Project layout

```
main.py                      start the program:  py main.py  /  python3 main.py
gyracore_primer/           the program's code (the package name is spelled out in
    __init__.py              full so that programs of the GyraCore family do not
    version.py  paths.py     take each other's namespace)
    i18n.py  report.py  methods.py  audit.py (the reviewer pack)
    gui/        app.py (the window), starter.py (start-up, window package check)
    engine/     design.py (the engine), assay.py, melt.py, compat.py
    assays/     cloning, sanger, snp, methyl, dpcr, oligo, dna, refgenes,
                validation, order, results
    data/       datasets (downloads, index, BLAST databases), organisms, custom,
                ensembl, provenance, migrate, projects, runs
    system/     env, bridge, blast, net, update (new-version check)
scripts/        gyracore_primer.sh, start_gyracore.ps1, .bat files
tests/          the automatic tests (pytest)
packaging/      the PyInstaller recipe, the Windows wizard, the AppImage
.github/        contributing, security policy, issue templates, release workflow
docs/           privacy, disclaimer, trademarks, library licences,
                benchmark (PL and EN)
assets/         icons and graphics
bench/          the benchmark on PrimerBank pairs (scripts and raw results)
examples/       an example report (HTML)
data/  results/  created by the program (not in the repository)
                results/<project>/ — projects, results/<tool>/<set>/
                — analyses of the standalone tools
```

| File / folder | Role |
|---|---|
| `main.py` | start: `py main.py` (Windows) or `python3 main.py` |
| `scripts/GyraCore Primer Design.bat`, `scripts/start_gyracore.ps1` | start on Windows by double-click / shortcut |
| `scripts/gyracore_primer.sh` | start the window on Linux (creates the Python environment) |
| `gyracore_primer/gui/starter.py` | checks the window libraries and starts the program |
| `gyracore_primer/gui/app.py` | the program window |
| `gyracore_primer/engine/design.py` | the design engine (both strategies) |
| `gyracore_primer/engine/assay.py` | SNPs (Ensembl), amplicon structure, melt curve |
| `gyracore_primer/engine/melt.py` | the predicted melt curve (Poland–Scheraga model) |
| `gyracore_primer/engine/compat.py` | compatibility of primers of different genes (multiplex, plate) |
| `gyracore_primer/assays/…` | cloning, Sanger sequencing, SNP, methylation, dPCR, oligo analyser, DNA target, reference genes, validation sheet, oligo order |
| `gyracore_primer/data/datasets.py` | NCBI, data download, the local index, BLAST databases |
| `gyracore_primer/data/organisms.py` | organism choice, reference genome with annotation |
| `gyracore_primer/data/custom.py` | your own organism from files (genome + GTF/GFF3 or a transcriptome) |
| `gyracore_primer/data/ensembl.py` | the Ensembl / Ensembl Genomes source |
| `gyracore_primer/data/provenance.py` | the data record: source, release, SHA-256 checksums |
| `gyracore_primer/data/projects.py` | projects (name, settings, adding genes) |
| `gyracore_primer/data/runs.py` | named result sets of the standalone tools |
| `gyracore_primer/data/migrate.py` | one-off renaming of folders from before 1.18.0 |
| `gyracore_primer/system/env.py` | environment check and installation |
| `gyracore_primer/system/blast.py` | BLAST+ without administrator rights: finding and downloading the NCBI package |
| `gyracore_primer/system/bridge.py` | the bridge: window → computation part |
| `gyracore_primer/system/net.py` | HTTPS certificates (antivirus, university network) |
| `gyracore_primer/system/update.py` | the new-version check and the update |
| `gyracore_primer/report.py` | HTML reports (the PDF is printed from them) |
| `gyracore_primer/methods.py` | the method description and the sources (the “About” page) |
| `gyracore_primer/i18n.py` | PL/EN translations |
| `gyracore_primer/paths.py` | the program's paths (assets, docs, settings) |
| `gyracore_primer/version.py`, `CHANGELOG.md` | version number and change history |
| `requirements.txt`, `requirements-engine.txt`, `requirements-preview.txt` | packages: everything / computation / the window alone |
| `LICENSE`, `docs/THIRD_PARTY_LICENSES.md`, `CITATION.cff` | the GPL-3.0 licence, library licences, citation |
| `NOTICE` | the additional GPL 7(e) term: the GyraCore name and logos are not covered by the licence (PL + EN) |
| `docs/TRADEMARKS.md` (PL: `docs/TRADEMARKS.pl.md`) | the rules for using the GyraCore names and logos |
| `README.md` (EN), `README.pl.md` (PL) | the program's manual — English and Polish |
| `assets/README.md` | which graphics files are a trademark and which are part of the program |
| `docs/PRIVACY_POLICY.md`, `docs/DISCLAIMER.md` (+ PL) | privacy and disclaimer |
| `docs/BENCHMARK.md` (PL: `docs/BENCHMARK.pl.md`), `bench/` | the benchmark on PrimerBank pairs |
| `packaging/` | the PyInstaller recipe, the Windows wizard (Inno Setup) and the AppImage |

## Licence and citation

GyraCore Primer Design is **free software** published by **GyraCore** under the
**GNU GPL v3.0 or later** (`LICENSE`, SPDX: `GPL-3.0-or-later`). You may use, copy,
modify and distribute it, including in a modified form. When you distribute the program
or a modified version of it, you must make its source code available under the same
licence and keep the author notices. The program is provided with no warranty of any
kind (see also `DISCLAIMER.md`).

Libraries installed separately (Primer3, BLAST+, ViennaRNA, Biopython and others) have
their own licences — the list is in `docs/THIRD_PARTY_LICENSES.md`. How to cite the
program: `CITATION.cff`.

**GyraCore marks.** The GPL lets anyone read the code, fix it and develop it — provided
that a modified version is distributed with its source code under the same licence. The
reservation concerns the **name and the logos** only.

The GPL covers neither names nor logos — under its section 7(e) no rights to them are
granted (the additional term is written down in the `NOTICE` file). “GyraCore”, the
names of the programs of the GyraCore family (e.g. “GyraCore Primer Design”), **the main
logo and the logos made for an individual program** are marks of their owner; the files
`assets/primer_design_icon.*` are not covered by the GPL. The unmodified program may be
distributed under its name and with its logo. A modified version must use a different
name and its own icons, but it may state that it is “based on GyraCore Primer Design”.
The full rules and the checklist for a fork: [`docs/TRADEMARKS.md`](docs/TRADEMARKS.md)
(PL: [`docs/TRADEMARKS.pl.md`](docs/TRADEMARKS.pl.md)); in the program: “About” →
“Trademarks”, or the link in the window's footer.

## Sources

[1] Morales J. et al. A joint NCBI and EMBL-EBI transcript set for clinical genomics and research (MANE). Nature 2022;604:310–315.

[2] Ye J. et al. Primer-BLAST: a tool to design target-specific primers for polymerase chain reaction. BMC Bioinformatics 2012;13:134.

[2b] NCBI Insights, 24.04.2020: „New feature added to Primer-BLAST to better design primers for expression assays” — „Max 3′ match” (the provided setting is 8) for primers spanning an exon–exon junction. ncbiinsights.ncbi.nlm.nih.gov/2020/04/24/primer-blast-3-match/

[3] Untergasser A. et al. Primer3 — new capabilities and interfaces. Nucleic Acids Res 2012;40:e115.

[4] SantaLucia J. A unified view of polymer, dumbbell, and oligonucleotide DNA nearest-neighbor thermodynamics. PNAS 1998;95:1460–1465.

[5] Bustin SA et al. The MIQE guidelines. Clin Chem 2009;55(4):611–622; Bustin SA, Ruijter JM, van den Hoff MJB et al. MIQE 2.0. Clin Chem 2025;71(6):634–651.

[6] Primer3 2.x (libprimer3) manual: default structure thresholds 47 °C, PRIMER_MAX_POLY_X, PRIMER_MIN_GC / PRIMER_MAX_GC (20 / 80 %), exon–exon junction parameters.

[7] von Ahsen N, Wittwer CT, Schütz E. Oligonucleotide melting temperatures under PCR conditions. Clin Chem 2001;47:1956–1961.

[8] Chou Q. et al. Prevention of pre-PCR mis-priming and primer dimerization improves low-copy-number amplifications. Nucleic Acids Res 1992;20:1717–1723.

[9] Dieffenbach CW, Lowe TM, Dveksler GS. General concepts for PCR primer design. PCR Methods Appl 1993;3:S30–S37.

[10] Lorenz R. et al. ViennaRNA Package 2.0. Algorithms Mol Biol 2011;6:26.

[11] von Ahsen N, Wittwer CT, Schütz E. Monovalent and divalent salt correction algorithms for Tm prediction — recommendations for Primer3. Brief Bioinform 2011;12(5):514–517.

[12] O'Leary NA et al. Reference sequence (RefSeq) database at NCBI: current status, taxonomic expansion, and functional annotation. Nucleic Acids Res 2016;44(D1):D733–D745.

[13] Bustin SA, Huggett JF. qPCR primer design revisited. Biomol Detect Quantif 2017;14:19–28.

[14] Lefever S. et al. Single-nucleotide polymorphisms and other mismatches reduce performance of quantitative PCR assays. Clin Chem 2013;59:1470–1480.

[15] Camacho C. et al. BLAST+: architecture and applications. BMC Bioinformatics 2009;10:421.

[16] Taylor SC et al. The ultimate qPCR experiment: producing publication quality, reproducible data the first time. Trends Biotechnol 2019;37:761–774.

[17] Applied Biosystems. Primer Express Software v3.0 — TaqMan probe and primer design guidelines; Primer3 manual (internal oligo). Manufacturer material, not peer-reviewed; the link could not be confirmed (checked 2026-11-27). The rules taken from it are backed by peer-reviewed sources: [66, 67] (dual-labelled probe, probe Tm above the primers’) and [68, 69] (no G at the 5′ end).

[18] Dwight Z, Palais R, Wittwer CT. uMELT: prediction of high-resolution melting curves and dynamic melting profiles of PCR products. Bioinformatics 2011;27:1019–1020.

[19] Marmur J, Doty P. Determination of the base composition of deoxyribonucleic acid from its thermal denaturation temperature. J Mol Biol 1962;5:109–118.

[20] Martin FJ et al. Ensembl 2023. Nucleic Acids Res 2023;51(D1):D933–D941.

[21] NCBI. RefSeq Select (human and mouse) — www.ncbi.nlm.nih.gov/refseq/refseq_select; NCBI Eukaryotic Genome Annotation Pipeline (annotated RefSeq genomes).

[22] Ståhlberg A, Håkansson J, Xian X, Semb H, Kubista M. Properties of the reverse transcription reaction in mRNA quantification. Clin Chem 2004;50:509–515.

[23] Nolan T, Hands RE, Bustin SA. Quantification of mRNA using real-time RT-PCR. Nat Protoc 2006;1:1559–1582.

[24] Antonov J. et al. Reliable gene expression measurements from degraded RNA by quantitative real-time PCR depend on short amplicons and a proper normalization. Lab Invest 2005;85:1040–1050.

[25] Kutyavin IV et al. 3′-minor groove binder-DNA probes increase sequence specificity at PCR extension temperatures. Nucleic Acids Res 2000;28:655–661.

[26] Integrated DNA Technologies. Two quenchers are better than one — double-quenched probes decrease background fluorescence. IDT DECODED. Manufacturer material, not peer-reviewed; the link could not be confirmed (checked 2026-11-27). The mechanism is described in peer-reviewed work: quenching falls off with fluorophore–quencher distance [70], so a second, internal quencher helps in longer probes.

[27] Elnifro EM, Ashshi AM, Cooper RJ, Klapper PE. Multiplex PCR: optimization and application in diagnostic virology. Clin Microbiol Rev 2000;13:559–570.

[28] Wang X, Spandidos A, Wang H, Seed B. PrimerBank: a PCR primer database for quantitative gene expression analysis, 2012 update. Nucleic Acids Res 2012;40:D1144–D1149.

[29] Li X. et al. qPrimerDB 2.0: an updated comprehensive gene-specific qPCR primer database for 1172 organisms. Nucleic Acids Res 2025;53(D1):D205–D210.

[30] Blake RD et al. Statistical mechanical simulation of polymeric DNA melting with MELTSIM. Bioinformatics 1999;15:370–375.

[31] Blossey R, Carlon E. Reparametrizing loop entropy weights: Effect on DNA melting curves. Phys Rev E 2003;68:061911. doi:10.1103/PhysRevE.68.061911.

[32] Poland D. Recursion relation generation of probability profiles for specific-sequence macromolecules with long-range correlations. Biopolymers 1974;13:1859–1871; Tøstesen E. et al. Speed-up of DNA melting algorithm with complete nearest neighbor properties. Biopolymers 2003;70:364–376.

[33] Dyer SC et al. Ensembl 2025. Nucleic Acids Res 2025;53(D1):D948–D957.

[34] Yates AD et al. Ensembl Genomes 2022: an expanding genome resource for non-vertebrates. Nucleic Acids Res 2022;50(D1):D996–D1003.

[35] Tatusova T et al. NCBI prokaryotic genome annotation pipeline. Nucleic Acids Res 2016;44(14):6614–6624.

[36] The Sequence Ontology Project. Generic Feature Format Version 3 (GFF3) specification — github.com/The-Sequence-Ontology/Specifications/blob/master/gff3.md.

[37] Ensembl. Ensembl Canonical transcript — www.ensembl.org/info/genome/genebuild/canonical.html.

[38] NIST. Secure Hash Standard (SHS), FIPS PUB 180-4. Gaithersburg (MD): National Institute of Standards and Technology; 2015. doi:10.6028/NIST.FIPS.180-4.

[39] Wilkinson MD et al. The FAIR Guiding Principles for scientific data management and stewardship. Sci Data 2016;3:160018.

[40] Vandesompele J et al. Accurate normalization of real-time quantitative RT-PCR data by geometric averaging of multiple internal control genes. Genome Biol 2002;3(7):research0034.

[41] Andersen CL, Jensen JL, Ørntoft TF. Normalization of real-time quantitative reverse transcription-PCR data: a model-based variance estimation approach to identify genes suited for normalization, applied to bladder and colon cancer data sets. Cancer Res 2004;64(15):5245–5250.

[42] Teste MA et al. Validation of reference genes for quantitative expression analysis by real-time RT-PCR in Saccharomyces cerevisiae. BMC Mol Biol 2009;10:99.

[43] Czechowski T et al. Genome-wide identification and testing of superior reference genes for transcript normalization in Arabidopsis. Plant Physiol 2005;139(1):5–17.

[44] McCurley AT, Callard GV. Characterization of housekeeping genes in zebrafish: male-female differences and effects of tissue type, developmental stage and chemical treatment. BMC Mol Biol 2008;9:102.

[45] Ririe KM, Rasmussen RP, Wittwer CT. Product differentiation by analysis of DNA melting curves during the polymerase chain reaction. Anal Biochem 1997;245(2):154–160.

[46] Giglio S, Monis PT, Saint CP. Demonstration of preferential binding of SYBR Green I to specific DNA fragments in real-time multiplex PCR. Nucleic Acids Res 2003;31(22):e136.

[47] Addgene: Plasmid Cloning by PCR (with Protocols). addgene.org/protocols/pcr-cloning/ (18–21 bp of annealing sequence; 3–6 bases before the restriction site; the enzyme must not cut inside the insert; annealing temperature from the Tm of the annealing part). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).

[48] MIT OpenCourseWare 7.15 Experimental Molecular Genetics, Spring 2015: General guidelines for primer design (MIT7_15S15_Primer_design.pdf; primer 18–22 nt, Tm 55–65 °C, GC 40–60 %; 4–8 extra bases 5′ of the restriction site; start and stop codons; frame match with an N- and C-terminal tag; overlap with Tm ≥ 60 °C). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).


[50] Roberts RJ, Vincze T, Posfai J, Macelis D. REBASE: a database for DNA restriction and modification: enzymes, genes and genomes. Nucleic Acids Res 2023;51(D1):D629–D630 (enzyme recognition sites; data via Biopython Bio.Restriction).

[51] Addgene: Protocol — How to Perform Sequence Analysis. addgene.org/protocols/sequence-analysis/ (the primer must match only once in the whole construct; 50–300 nt from the region to be read; a good reaction gives 300–900 bases of usable read; the start and the end of a read are often unreliable). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09).

[52] Newton CR, Graham A, Heptinstall LE, et al. Analysis of any point mutation in DNA. The amplification refractory mutation system (ARMS). Nucleic Acids Res 1989;17(7):2503–2516.

[53] Ye S, Dhillon S, Ke X, Collins AR, Day IN. An efficient procedure for genotyping single nucleotide polymorphisms. Nucleic Acids Res 2001;29(17):e88.

[54] Kwok S, Kellogg DE, McKinney N, et al. Effects of primer-template mismatches on the polymerase chain reaction: human immunodeficiency virus type 1 model studies. Nucleic Acids Res 1990;18(4):999–1005.

[55] Liew M, Pryor R, Palais R, et al. Genotyping of single-nucleotide polymorphisms by high-resolution melting of small amplicons. Clin Chem 2004;50(7):1156–1164.

[56] Wittwer CT, Reed GH, Gundry CN, Vandersteen JG, Pryor RJ. High-resolution genotyping by amplicon melting analysis using LCGreen. Clin Chem 2003;49(6 Pt 1):853–860.

[57] Herman JG, Graff JR, Myöhänen S, Nelkin BD, Baylin SB. Methylation-specific PCR: a novel PCR assay for methylation status of CpG islands. Proc Natl Acad Sci USA 1996;93(18):9821–9826.

[58] Clark SJ, Harrison J, Paul CL, Frommer M. High sensitivity mapping of methylated cytosines. Nucleic Acids Res 1994;22(15):2990–2997.

[59] Li LC, Dahiya R. MethPrimer: designing primers for methylation PCRs. Bioinformatics 2002;18(11):1427–1431.

[60] Wojdacz TK, Dobrovic A. Methylation-sensitive high resolution melting (MS-HRM): a new approach for sensitive and high-throughput assessment of methylation. Nucleic Acids Res 2007;35(6):e41.

[61] Gardiner-Garden M, Frommer M. CpG islands in vertebrate genomes. J Mol Biol 1987;196(2):261–282.

[62] dMIQE Group; Huggett JF. The Digital MIQE Guidelines Update: Minimum Information for Publication of Quantitative Digital PCR Experiments for 2020. Clin Chem 2020;66(8):1012–1029.

[63] Huggett JF, Foy CA, Benes V, et al. The digital MIQE guidelines: Minimum Information for Publication of Quantitative Digital PCR Experiments. Clin Chem 2013;59(6):892–902.

[64] Dube S, Qin J, Ramakrishnan R. Mathematical analysis of copy number variation in a DNA sample using digital PCR on a nanofluidic device. PLoS One 2008;3(8):e2876.

[65] Whale AS, Huggett JF, Tzonev S. Fundamentals of multiplexing with digital PCR. Biomol Detect Quantif 2016;10:15–23.

[66] Livak KJ, Flood SJA, Marmaro J, Giusti W, Deetz K. Oligonucleotides with fluorescent dyes at opposite ends provide a quenched probe system useful for detecting PCR product and nucleic acid hybridization. PCR Methods Appl 1995;4(6):357–362 (dual-labelled probe — the original hydrolysis probe).

[67] Heid CA, Stevens J, Livak KJ, Williams PM. Real time quantitative PCR. Genome Res 1996;6(10):986–994 (the hydrolysis-probe method: the probe must bind the template before the polymerase reaches it — hence a probe Tm above the primers').

[68] Crockett AO, Wittwer CT. Fluorescein-labeled oligonucleotides for real-time PCR: using the inherent quenching of deoxyguanosine nucleotides. Anal Biochem 2001;290(1):89–97 (deoxyguanosine quenches fluorescein — hence no G at the probe's 5′ end).

[69] Nazarenko I, Pires R, Lowe B, Obaidy M, Rashtchian A. Effect of primary and secondary structure of oligodeoxyribonucleotides on the fluorescent properties of conjugated dyes. Nucleic Acids Res 2002;30(9):2089. doi:10.1093/nar/30.9.2089 (how neighbouring G and oligonucleotide structure affect the dye signal).

[70] Marras SAE, Kramer FR, Tyagi S. Efficiencies of fluorescence resonance energy transfer and contact-mediated quenching in oligonucleotide probes. Nucleic Acids Res 2002;30(21):e122 (quenching falls off with fluorophore–quencher distance; hence an internal quencher makes sense in longer probes).
