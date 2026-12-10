# Security policy

## What this program does with your data

GyraCore Primer Design runs locally. It sends no sequences, file paths or settings to the
author. Traffic to the public databases (NCBI, Ensembl) happens only when the user starts a
download, a variant check or a BLAST+ installation; installing Python packages reaches PyPI
and the system's repositories.

The only connection the program makes by itself is a once-a-day check for a newer version:
it downloads the version file and the changelog entry from the repository this copy came
from, with no gene data and no user identifier. It can be turned off in “About” →
“Updates”. See `docs/PRIVACY_POLICY.md`.

## Reporting a vulnerability

Report security problems **privately**, not as a public issue:

- GitHub → the repository → **Security** → **Report a vulnerability** (private advisory).

That private advisory is the only channel. The author publishes no e-mail address, so
please do not look for one — a public issue about a security problem is exactly what this
policy asks you to avoid.

Please include what an attacker could do, how to reproduce it, and the `toolchain` block
from a `primers.json` (program and library versions).

There is no bug bounty and no guaranteed response time — this is a free program maintained
by one person. Reports are read when time allows and, where the problem is real, fixed in a new version
with a note in `CHANGELOG.md` — that is an intention, not a commitment.

## What counts

The program downloads reference data and BLAST+ from NCBI over HTTPS, builds local
databases and runs BLAST+ as a subprocess. Of interest, for example:

- anything that makes the program execute a file it downloaded, outside the expected
  BLAST+ binaries;
- path traversal when unpacking downloaded archives;
- certificate verification being skipped or weakened;
- a crafted FASTA, GenBank or GFF file that leads to code execution rather than an error.

Wrong primers, wrong Tm or a bad design are **not** security issues — report those as
ordinary bugs or as a methodology question.

## Supported versions

Only the newest version. There are no backports.
