# Third-party components and their licenses

GyraCore Primer Design is published by **GyraCore** under the **GNU General Public
License v3.0 or later** (see `LICENSE`). Its source code is at
<https://github.com/GyraCore/GyraCore-Primer-Design>. The GyraCore names, logos and
icons are not covered by the GPL — see `TRADEMARKS.md`.

The components below are **not part of this repository**. They keep their own licenses
and their own authors. The licenses were read from the installed package metadata.

| Component | Used for | License | License text | Source code |
|---|---|---|---|---|
| primer3-py (Primer3) | Tm, hairpins, dimers, primer design | GPL-2.0-or-later | [LICENSE](https://raw.githubusercontent.com/libnano/primer3-py/master/LICENSE) · [GPL-2.0](https://www.gnu.org/licenses/old-licenses/gpl-2.0.txt) | <https://github.com/libnano/primer3-py> |
| Biopython | reading sequence files (GenBank, FASTA), restriction enzymes | Biopython License Agreement (parts also BSD-3-Clause) | [LICENSE.rst](https://raw.githubusercontent.com/biopython/biopython/master/LICENSE.rst) | <https://github.com/biopython/biopython> |
| NumPy | numerical computing | BSD-3-Clause (with 0BSD, MIT, Zlib, CC0-1.0 parts) | [LICENSE.txt](https://raw.githubusercontent.com/numpy/numpy/main/LICENSE.txt) | <https://github.com/numpy/numpy> |
| OpenBLAS (inside the NumPy wheel) | linear algebra | BSD-3-Clause | [LICENSE](https://raw.githubusercontent.com/OpenMathLib/OpenBLAS/develop/LICENSE) | <https://github.com/OpenMathLib/OpenBLAS> |
| openpyxl | Excel files | MIT (declared in the package metadata; the wheel ships no license file) | [project page](https://pypi.org/project/openpyxl/) | <https://foss.heptapod.net/openpyxl/openpyxl> |
| CustomTkinter | window (GUI) | MIT (the package metadata also mentions CC0-1.0; the `LICENSE` file in the package is MIT, © 2023 Tom Schimansky) | [LICENSE](https://raw.githubusercontent.com/TomSchimansky/CustomTkinter/master/LICENSE) | <https://github.com/TomSchimansky/CustomTkinter> |
| Pillow | images | MIT-CMU | [LICENSE](https://raw.githubusercontent.com/python-pillow/Pillow/main/LICENSE) | <https://github.com/python-pillow/Pillow> |
| Image libraries inside the Pillow wheel (libjpeg, libpng, freetype, HarfBuzz, lcms2, libwebp, libtiff, OpenJPEG, Brotli, zlib …) | reading and drawing images | permissive licenses of each project; the notices are inside Pillow's `LICENSE` | [LICENSE](https://raw.githubusercontent.com/python-pillow/Pillow/main/LICENSE) | <https://github.com/python-pillow/Pillow> |
| certifi (Windows) | public CA certificates | MPL-2.0 | [LICENSE](https://raw.githubusercontent.com/certifi/python-certifi/master/LICENSE) | <https://github.com/certifi/python-certifi> |
| truststore (Windows) | Windows certificate store | MIT | [LICENSE](https://raw.githubusercontent.com/sethmlarson/truststore/main/LICENSE) | <https://github.com/sethmlarson/truststore> |
| Python | the language the program is written in | PSF License | [license](https://docs.python.org/3/license.html) | <https://www.python.org> |
| Tcl/Tk | the window toolkit | BSD-style | [license.terms](https://raw.githubusercontent.com/tcltk/tcl/main/license.terms) | <https://www.tcl-lang.org> |
| OpenSSL (inside Python) | HTTPS | Apache-2.0 | [LICENSE.txt](https://raw.githubusercontent.com/openssl/openssl/master/LICENSE.txt) | <https://github.com/openssl/openssl> |
| PyInstaller (bootloader) | starts the packaged program | GPL-2.0-or-later **with the bootloader exception**, which expressly allows embedding it in any program | [COPYING.txt](https://raw.githubusercontent.com/pyinstaller/pyinstaller/develop/COPYING.txt) | <https://github.com/pyinstaller/pyinstaller> |
| Inno Setup (the Windows wizard) | the `setup.exe` wrapper | BSD-style (Jordan Russell) | [license.txt](https://jrsoftware.org/files/is/license.txt) | <https://jrsoftware.org/isinfo.php> |
| AppImage runtime (Linux) | starts the AppImage | MIT | [LICENSE](https://raw.githubusercontent.com/AppImage/type2-runtime/main/LICENSE) | <https://github.com/AppImage/type2-runtime> |

**Not in the package**, used from outside it:

| Component | Used for | License | License text | Source code |
|---|---|---|---|---|
| NCBI BLAST+ | specificity (off-target, gDNA, host) | Public domain (U.S. Government work, NCBI) | [LICENSE](https://www.ncbi.nlm.nih.gov/IEB/ToolBox/CPP_DOC/lxr/source/scripts/projects/blast/LICENSE) | <https://ftp.ncbi.nlm.nih.gov/blast/executables/blast+/> |
| ViennaRNA (optional) | template accessibility | free for research, education and commercial use; **no redistribution for a fee**; credit the authors | `COPYING` in the package | <https://www.tbi.univie.ac.at/RNA/> |

## What the installer and the AppImage contain

Installed from source (a copy of the repository), the program installs these libraries
with `pip` and they stay separate. The ready-made packages are different: the Windows
installer and the Linux AppImage **carry the libraries inside** (PyInstaller), together
with Python and Tcl/Tk.

Because of that, those packages ship `docs/THIRD_PARTY_LICENSES_FULL.txt` — the full
license texts and copyright notices of every bundled library, as required by the MIT,
BSD and similar licenses. The file is generated at build time by
`packaging/collect_licenses.py` from the installed packages, so it describes exactly
what went into that build.

**Source code of the bundled parts.** primer3-py is under the GPL (v2 or later), so the
corresponding source must be available to anyone who gets the binary. The address of
every component's source is in the table above and in
`THIRD_PARTY_LICENSES_FULL.txt`, next to its license text; the source of this program is
at <https://github.com/GyraCore/GyraCore-Primer-Design>. Those addresses are the
directions required by section 6(d) of the GPL.

**BLAST+ is not bundled.** The program downloads the official NCBI package on request
(the “Environment” page) and unpacks it into the user's folder. It is a work of the U.S.
Government in the public domain; some of its own components carry separate licenses,
listed in the package NCBI publishes.

**ViennaRNA is deliberately not bundled.** Its license allows free use and
redistribution but forbids redistributing it for a fee, which does not fit inside a
package otherwise covered by the GPL. The ready-made packages therefore leave it out and
the “Environment” page says so; without it the program works and skips the template
accessibility test. Installed from source, the user installs ViennaRNA themselves with
`pip`, directly from its authors.

## Data downloaded by the program

The program downloads reference data only when the user asks for it:

- **NCBI RefSeq** (genomes, transcripts, GFF3 annotation) — NCBI databases are in the
  public domain in the United States; NCBI makes no warranty about the data and asks
  that it be cited. Downloads go through the public NCBI servers and follow their
  rate limits.
- **Ensembl / Ensembl Genomes** (cDNA, ncRNA, GTF, genomes) — the data is free to use
  without restriction, except for a few third-party datasets described by Ensembl; the
  program downloads whole release files from the public FTP server.
- **Ensembl REST** (dbSNP variants in the SNP check) — public service, used only for the
  variants of the fragment being checked.

The program stores with every data version a record (`data_provenance.json`) with the
source, the release, the download date and SHA-256 checksums, so a result can be traced
back to the exact data it was computed from.

**PrimerBank** and **qPrimerDB** are only linked to (a link opens in the browser); the
program neither downloads nor redistributes their content. Their own terms of use apply
on their sites.

## Trademarks of other companies

Names such as TaqMan, SYBR, EvaGreen, ZEN, TAO, MGB, Primer Express, LCGreen, Gibson
Assembly, In-Fusion, Excel and Windows are trademarks of their owners and are used here
only to say what the program computes or what it is compatible with. See `TRADEMARKS.md`.
