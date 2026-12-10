# Contributing

Thanks for looking. A few things worth knowing before you spend time on a change.

## There is no obligation of support

This is a free program maintained by one person. Issues and pull requests are read, but
there is no promise of a reply, a fix or a release. Nothing here is a commitment.

## Before a pull request

1. **Run the tests.** `python -m pytest tests -q` — about 360 tests, three minutes or so. They
   need no BLAST+, no network, no reference data and no screen.
2. **Keep the window rules.** Every action that changes a page's layout runs under the
   loading cover (`_covered` / `_covered_ui`). Nothing may be drawn in front of the user.
   See `CLAUDE.md`.
3. **Both languages.** Polish is the source language; every text shown to the user needs an
   English version in `gyracore_primer/i18n.py`. `tests/test_i18n.py` checks this.
4. **Bump the version** in `gyracore_primer/version.py`, describe the change in
   `CHANGELOG.md` and keep `CITATION.cff` in sync.

## Changing the methodology — read this first

Rules, thresholds and formulas are not a matter of taste here. They come from the papers
listed in `README.md` (section 8, “Methods”) and were checked against experimental outcomes on
PrimerBank pairs — see `docs/BENCHMARK.md` (PL: `docs/BENCHMARK.pl.md`).

A pull request that changes a rule, a threshold or a formula must say **which source or
which data** it follows. A change that makes more pairs pass is not an improvement by
itself: the benchmark exists because the previous, stricter 3′-end rule removed the
"recommended" mark from 89 % of pairs that worked in the laboratory. Re-run the benchmark
(`bench/README.md`) or say plainly that it was not re-run.

## Reporting instead of fixing

A good bug report is worth more than a rushed patch. Use the issue templates; include the
`toolchain` block from a `primers.json`, and never paste unpublished sequences or patient
data into a public issue.

## Licence

The program is GPL-3.0-or-later. By contributing you agree your change is published under
the same licence. The GyraCore names and icons are not covered by it — see
`docs/TRADEMARKS.md`.
