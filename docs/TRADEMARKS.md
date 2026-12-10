# GyraCore trademarks — usage policy

Polish version: `TRADEMARKS.pl.md`.

## Which marks this covers

The "GyraCore marks" are:

- the name **GyraCore™**;
- the names of all programs in the GyraCore family, i.e. every name beginning with
  "GyraCore" (e.g. **GyraCore Primer Design™**), including abbreviated or differently
  spelled forms (e.g. "Gyra Core", "GyraCore SD");
- the **GyraCore logo** and the logos and icons of **every** program in the family —
  both the main mark and the marks made for a particular program — including the files
  `assets/primer_design_icon*` (PNG, ICO, SVG) and their appearance (the helix-and-arrows
  drawing on a purple background);
- the branding of pages and reports ("GyraCore Primer Design", the mark in report headers).

The marks belong to the author of the program, who goes by the name GyraCore. They are
not registered — the ™ symbol indicates that they are used to identify these programs.

## The program license and the marks

The program code is licensed under the GNU GPL v3.0 or later (`LICENSE`). The GPL **does not
grant trademark rights** — under its section 7(e), rights to the GyraCore names and marks
are not granted by it; that additional term is stated in the `NOTICE` file in the repository
root. **The program's logo and icon files are not covered by the GPL**; they are included
with the program only for use in copies that follow the rules below. The remaining interface
graphics (the menu icons in `assets/nav/`) are part of the program and are under the GPL.

The GPL lets specialists read the code, fix it and build on it — provided that a changed
version is distributed with its source code under the same license. The reservation
covers only the **name and the logo**: after changes, the program must be recognisable
as somebody else's version rather than the original.

## What you may do without asking

- Distribute the **unmodified** program (e.g. from the official repository) under its name
  and with its logo.
- Write truthfully about the program: in publications, methods sections, reviews, courses,
  websites and comparisons (e.g. "primers were designed with GyraCore Primer Design
  4.6.4").
- State that your own version is **based on** the program, e.g. "based on GyraCore Primer
  Design" — as long as it is clear that it is a different program.
- Use the logo, unaltered, when citing or describing the original program.

## What you may not do without the owner's permission

- Call a **modified version** (fork) "GyraCore", a name beginning with "GyraCore", or a
  confusingly similar name.
- Use the GyraCore logos and icons (neither the main one nor those made for a particular
  program) in a modified version. Before distributing a modified version, rename the
  program, its window, reports and executables, and replace the logos and icons with your
  own.
- Suggest that a modified version, service, product or company is official, approved,
  supported or checked by GyraCore.
- Use the GyraCore marks in the names of other programs, services, domains, social media
  accounts or in advertising where this may mislead about origin.
- Alter the logo (colors, shape) and use it as the mark of your own product.

## Author notices in modified versions

The GPL requires keeping author and license notices. A modified version should keep the
file headers and the `LICENSE` file and may state: "Based on GyraCore Primer Design
(© GyraCore, GPL-3.0-or-later)". Such a notice does not violate these rules.

## What to change in a fork (checklist)

1. `gyracore_primer/version.py` — `APP_NAME` (the name in the window, reports and footer).
2. The package name `gyracore_primer/` and the scripts in `scripts/`.
3. `assets/primer_design_icon.*` — your own icons (window, taskbar, installer).
4. The report header and footer (`gyracore_primer/report.py`), `CITATION.cff`, `README.md` and `README.pl.md`.
5. Keep `LICENSE`, the SPDX headers in the files, and a note on what the version is based on.

## Trademarks of other companies

The program names assay formats, dyes and tools that belong to other companies. Those
names are used **descriptively** — to say what the program computes or what the result is
compatible with — and not as a sign of this program's origin. The program is not
affiliated with, sponsored or endorsed by any of them.

| Name | Owner (as known to the author) |
|---|---|
| TaqMan | Roche Molecular Systems, Inc. |
| SYBR | Thermo Fisher Scientific (Molecular Probes) |
| EvaGreen | Biotium, Inc. |
| ZEN, TAO | Integrated DNA Technologies, Inc. |
| MGB (minor groove binder probes) | Thermo Fisher Scientific / Applied Biosystems |
| Primer Express | Applied Biosystems (Thermo Fisher Scientific) |
| LCGreen | BioFire Diagnostics, LLC |
| Gibson Assembly | New England Biolabs, Inc. |
| In-Fusion | Takara Bio Inc. |
| BLAST | National Library of Medicine (NCBI) |
| Excel, Windows | Microsoft Corporation |
| Linux | Linus Torvalds |

Each mark belongs to its owner, also where the ™ or ® sign is not printed next to it.
If an owner considers any use of their name here to be wrong, an issue in the program's
repository is enough — it will be looked at and, where the objection is justified, the
wording changed in a later version.

## Contact

To ask for permission for other uses, contact the owner through the program's repository
(an issue in the Issues tab).

These rules do not restrict the rights the GPL grants for the program code, nor uses
permitted by law (e.g. quotation). They are not legal advice.

The marks are not registered with a trademark office — registration is a separate matter and
gives stronger protection. Independently of it, using someone else's sign in a way that
misleads about the origin of a program is prohibited by unfair-competition law.
