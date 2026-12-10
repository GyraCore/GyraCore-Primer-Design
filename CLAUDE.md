# Conventions for this repository

- **File and folder names are always in English** (source files, scripts,
  documents, folders created by the program, report files). The program's
  user interface stays bilingual (PL/EN, see `gyracore_primer/i18n.py`); Polish
  versions of documents use the `.pl.md` suffix (e.g. `docs/PRIVACY_POLICY.pl.md`).
- **The code itself is always in English**: identifiers (variables, functions,
  classes, test names), comments and docstrings, in every language of the
  repository (Python, bash, PowerShell, .spec, .iss, workflows). What stays
  Polish is only what the program *says*: the UI strings, which are at the same
  time the keys of the EN dictionary in `gyracore_primer/i18n.py`, the internal
  status values stored in result files (e.g. `"not_checked:sieć"`), and the
  messages of the launcher scripts.
- **Project layout** (see README section 10): program code lives in the package
  `gyracore_primer/` with subpackages `gui`, `engine`, `assays`, `data`,
  `system`; shared modules (`version`, `paths`, `i18n`, `report`, `methods`) sit
  at the package root. Launchers are in `scripts/`, documents in `docs/`,
  graphics in `assets/`. `main.py` stays in the repository root. The package name
  is deliberately full (not `gyracore`) so that programs of the GyraCore family
  do not take each other's namespace.
- Paths to the program's own files come from `gyracore_primer/paths.py`
  (`ROOT`, `HOME`, `ASSETS`, `DOCS`, `CONFIG_DIR`) — do not rebuild them from
  `__file__`. `ROOT` holds the program's own files and is **read-only** in a copy
  installed from a package (.exe / AppImage); anything the program *creates* goes
  under `HOME`, which is the user's data folder there and the repository folder
  in a git copy.
- Folders created by the program (under `HOME`): `data/` (reference data,
  `data/organisms/`, downloads in `sources/`), `results/` (projects with
  `main-variant/` and `pan-isoform/`). Old Polish names are migrated on start by
  `gyracore_primer/data/migrate.py`; when renaming anything the program
  creates, extend that migration.
- Every change: bump `gyracore_primer/version.py` and describe it in
  `CHANGELOG.md` (keep the version in `CITATION.cff` in sync).

# User interface rule (always)

- **Nothing may be drawn in front of the user.** Every action that changes the
  layout of a page — toggles (`PillSeg` — handled automatically), checkboxes that
  show/hide fields, list/combobox selections, tabs, page switches, results loading,
  re-rendered lists — must run under the loading cover: `self._covered(fn)` (any
  visible page) or `self._covered_ui(fn, page=...)` (only when that page is
  visible). The cover drops only after the window settles. New widgets that
  change the layout must follow this rule. Dialog windows (e.g. `OrderDialog`)
  provide their own `_covered(fn)` over the dialog area, so `PillSeg` uses it
  automatically there too.
- Windows must swap instantly (splash ↔ main window, cover ↔ content): show the
  fully drawn target first, then remove the cover in the same step — no overlap,
  no gap, no position jump after showing.
