# Disclaimer — GyraCore Primer Design

Applies to GyraCore Primer Design — all versions.

## 0. Release status
The program is in testing. No laboratory validation of the primers designed by this
program has been carried out; everything below applies in full.

## 1. Nature of the results
The program designs and checks oligonucleotides **in silico** — based on reference
sequences, thermodynamic models and database searches. This applies to all of its
parts: RT-qPCR primers and probes, primers for classical PCR and cloning, Sanger
sequencing plans, SNP genotyping (ARMS, tetra-ARMS, HRM), methylation assays
(MSP, BSP, MS-HRM), dPCR, design on a DNA target (ChIP-qPCR, a promoter, a genome
region), candidate reference genes and the oligonucleotide analyser. Every result is a
**proposal to be tested**, not a guarantee that an oligonucleotide will work in a
reaction.

## 2. Validation is mandatory
Before use in research every set must be tested experimentally:

- **RT-qPCR:** standard curve (efficiency and linearity), melt curve with a single
  peak, no-template control (NTC) and no-reverse-transcription control (−RT) — per
  MIQE / MIQE 2.0.
- **dPCR:** number of analysed and total partitions, partition volume, how the
  threshold was set, and the concentration with a confidence interval — per dMIQE2020.
- **SNP genotyping:** every genotype confirmed by an independent method (Sanger
  sequencing or samples of known genotype) — the Tm difference and allele-specific
  discrimination are predictions, not measurements.
- **Methylation:** fully methylated and fully unmethylated DNA controls, plus a
  check that bisulfite conversion was complete.
- **Cloning and Sanger:** vector map and reading frame checked before ordering
  primers; the construct confirmed by sequencing.

## 3. Limitations
- The specificity check (BLAST) may miss targets with several scattered mismatches.
- The check for polymorphisms (SNPs) at primer binding sites covers only variants
  present in Ensembl/dbSNP for the given organism, above the chosen MAF threshold,
  and requires a network connection. Rare, undescribed, population-specific or
  cell-line-specific variants are not detected. For organisms without a variant
  database the check does not work at all.
- Results depend on the version and completeness of the reference data (RefSeq,
  Ensembl, the user's own files) and on the reaction conditions entered. The
  program records data provenance (`data_provenance.json`, SHA-256 checksums) but
  does not verify that the reference data itself is correct.
- Predictions of secondary structures, melting temperatures and Tm differences are
  models (Primer3/SantaLucia, Poland–Scheraga, ViennaRNA) and may differ from
  behaviour in a particular master mix. The uncertainty of a predicted product Tm
  is of the order of a few degrees.
- dPCR calculations assume a Poisson distribution with perfect mixing and a
  correctly set threshold; the limit of detection is not derived from these
  formulas but determined experimentally from no-template controls.
- The program does not check patents, licences or rights to sequences and is no
  substitute for a legal assessment of the planned work.
- The program has not been validated by an independent body. The only known check
  of its rules against experimental outcomes is described in `docs/BENCHMARK.md`
  — one organism (mouse), one reference version, one profile.

## 4. No warranty and no liability
The program is provided **free of charge and “as is”**, without any warranty,
express or implied, including without limitation the warranties of
merchantability, fitness for a particular purpose and non-infringement. The full
warranty and liability disclaimer is in **sections 15, 16 and 17 of the GNU GPL
v3** (file `LICENSE`) and forms part of the terms of use.

To the extent permitted by law, the author accepts no liability for:

- errors in calculations, predictions and results, including primers that do not
  work, work non-specifically, or give a false-positive or false-negative result;
- decisions taken on the basis of the program's results;
- the cost of oligonucleotide synthesis, reagents, labour or time;
- loss of data, samples or results, or the consequences of delayed research;
- indirect or consequential damages and lost profits;
- the behaviour, correctness or availability of third-party data and tools (NCBI
  RefSeq, Ensembl, BLAST+, Primer3/primer3-py, ViennaRNA, Biopython).

Responsibility for experimental design, the choice and validation of
oligonucleotides, controls and the interpretation of results lies **solely with
the user**, who is required to check the results before relying on them.

There is no obligation of support: the author does not undertake to answer
reports, fix defects or publish further versions.

## 5. Not for diagnostic or clinical use
The program is for **research use only**. It is not a medical device or an in
vitro diagnostic medical device within the meaning of Regulations (EU) 2017/745
(MDR) and 2017/746 (IVDR), it has undergone no conformity assessment and bears no
CE mark. It must not be used for diagnosis, screening, treatment selection,
research on human subjects, or for any clinical, veterinary, forensic or food
safety decision.

## 6. User data
The program runs locally and sends no sequences or user data to the author.
Network connections go only to the public servers named in the program (NCBI,
Ensembl, PyPI, the system's package repositories, the program's own repository)
and only when the user starts a download, a variant check or the installation of
a missing tool.

The only connection the program makes by itself is the **check for a newer
version** — once a day at start, by downloading the file with the version number
and the changelog entry, with no gene data and no user identifier. It can be
turned off in “About” → “Updates”. The program asks for no money, handles no
payments and has no donation button. Details: `docs/PRIVACY_POLICY.md`.

## 7. Changes of methodology
The rules for assessing oligonucleotides may change between versions — a change of
methodology raises the first number of the version and is described in
`CHANGELOG.md`. Results obtained with different versions may differ; the program
version and the data version are recorded in every result (`primers.json`) and in
the reports.
