# Privacy policy — GyraCore Primer Design

Policy version: 2.1 · in force from 8 December 2026 (program version 4.5.3 and
later, until this policy is changed). Every change to this policy is described in
`CHANGELOG.md`.

## 1. General principle
GyraCore Primer Design runs **locally** on your computer (Windows or Linux).
The program has no user account and sends no usage statistics, telemetry or crash
reports. It contains no advertising or tracking tools.

## 2. What data the program processes
- **Gene symbols, Gene IDs and variant accessions** that you enter.
- **Design settings** (reaction conditions, profile, program version).
- **Reference data** for the chosen organism, downloaded from NCBI RefSeq or
  Ensembl, or taken from your own files (transcript sequences, genome annotation,
  BLAST databases).
- **Results** (primers, HTML reports, Excel sheets and extra-tool analyses in
  `.gcres.json` files) saved in the projects folder.

The program is not intended for patient data or any other personal data. Do not
enter such data in project names or gene lists.

**Personal data and the GDPR.** The author of the program collects no personal
data about its users, keeps no such records and has no access to them, and is
therefore not a controller of such data within the meaning of the GDPR.
Everything you type into the program stays on your computer. If, despite the
advice above, you put personal data into a project (for example in its name), you
or your institution are the controller of that data.

## 3. What is sent outside your computer, and when
| When | Where | What is sent |
|---|---|---|
| Adding an organism (looking up its genome by name or taxid) | NCBI Datasets and E-utilities (api.ncbi.nlm.nih.gov, eutils.ncbi.nlm.nih.gov) or Ensembl (rest.ensembl.org) | the organism name or taxid you typed and the program's name (`tool=GyraCorePrimerDesign`) — **no e-mail address and no API key** |
| “Download data…” | NCBI FTP/HTTPS server (ftp.ncbi.nlm.nih.gov) or Ensembl | ordinary file download requests (no gene data) |
| SNP check at primer binding sites and the SNP tool | Ensembl REST (rest.ensembl.org) | an rs number or a gene symbol |
| Package installation | PyPI (pypi.org) and Ubuntu repositories | ordinary package download requests |
| Downloading BLAST+ (“Environment” → “Download BLAST+”) | NCBI server (ftp.ncbi.nlm.nih.gov) | an ordinary request to download the package |
| Checking for updates (once a day at start-up and from the button in “About”) | the server of the repository this copy came from (e.g. raw.githubusercontent.com) | an ordinary request for the file with the version number and the change log — no gene data and no user identifier; it can be turned off in “About” |
| Program update (`git pull`, after you agree) | GitHub | according to GitHub's policy |
| Clicking a link in the program (PrimerBank, qPrimerDB, the releases page) | your default browser and that site | the address of the page only — the program adds no data about you or your genes; from there the site's own privacy policy applies |

The specificity check (BLAST) and the whole design run **locally** — primer
sequences are never sent anywhere. Primers are designed only on data downloaded
to disk beforehand, so while designing the program does not connect to the
internet (apart from the optional SNP check in Ensembl, which can be turned off).

The program **does not ask for an e-mail address or an NCBI API key** and never
sends them anywhere. It identifies itself to NCBI servers by the program name
alone.

The program asks for no money. It has no donation button, handles no payments
and holds no account with any payment service.

Processing of data by NCBI, Ensembl, PyPI, Ubuntu and GitHub is subject to
their own privacy policies.

## 4. What the program stores on disk
- **Settings:** `~/.config/gyracore_primer/settings.json` (on Windows:
  `C:\Users\<user>\.config\gyracore_primer\settings.json`) — paths to data and
  databases, the list of organisms you added, last gene list, parameters, project
  name, language. No contact details: the e-mail address and NCBI API key stored
  by versions up to 3.28.0 are removed from this file the first time version
  4.0.0 starts.
- **Projects and results:** the projects folder — in a copy installed from a
  package `%LOCALAPPDATA%\GyraCore Primer Design\results` (Windows) or
  `~/.local/share/gyracore-primer-design/results` (Linux), and in a repository
  copy `results/` in the program folder.
- **Reference data:** the data folder (`data/` next to the projects folder).

The program does not store passwords. On Windows, installing packages needs no
administrator rights. On Linux, the sudo password is
passed only to the `sudo` command and is never stored.

## 5. Your control over the data
- Delete settings: remove the `~/.config/gyracore_primer` folder.
- Delete projects: in “Results & preview” use **Delete project**, or remove the
  project's subfolder.
- Delete reference data: remove the `data/` folder, or a single release in the
  “My organisms” window (“Delete data”).
- Working offline: once an organism's data has been downloaded, the program
  computes from disk only. Two things still reach the network, and both can be
  turned off: the SNP check at primer binding sites (“Design” → “5. Parameters”)
  and the once-a-day version check (“About” → “Updates”).

## 6. Source code and license
The program is free software under the GNU GPL v3.0 or later (the `LICENSE`
file); its source code is distributed with the program and available in its
repository. The reservation of the name and logo is described in `NOTICE` and
`docs/TRADEMARKS.md`.

## 7. Contact
Address questions about the program and this policy through the program's
repository (an issue in the Issues tab).
