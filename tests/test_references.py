# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The sources: every reference [n] used is defined and the numbering is consistent.

The program cites scientific works in the methodology descriptions, in the notes
on the pairs and in the reports. A reference to an entry that is not on the list,
or the same work under two numbers, undermines all the rest.
"""

import os
import re

import pytest

from gyracore_primer import methods
from gyracore_primer.engine import design as eng

REF_IN_TEXT = re.compile(r"\[(\d+[a-z]?)(?:\s*,\s*(\d+[a-z]?))*\]")


def _tags(refs):
    return [t.strip("[]") for t, _r in refs]


def test_the_list_of_sources_is_not_empty():
    assert len(methods.REFERENCES) > 50


def test_the_source_numbers_are_unique():
    tags = _tags(methods.REFERENCES)
    dup = {t for t in tags if tags.count(t) > 1}
    assert not dup, f"ten sam numer użyty kilka razy: {sorted(dup)}"


def test_the_source_numbers_are_sorted():
    nums = [int(re.sub(r"\D", "", t) or 0) for t in _tags(methods.REFERENCES)]
    assert nums == sorted(nums), "lista źródeł nie jest uporządkowana numerycznie"


def test_the_engine_list_is_a_subset_of_the_full_list():
    """design.py has its own, shorter list — the numbers have to mean the same."""
    full_list = dict(methods.REFERENCES)
    for tag, ref in eng.REFERENCES:
        assert tag in full_list, f"{tag} jest w silniku, ale nie na pełnej liście"
        # the first authors have to match (the entries are sometimes longer in one of the lists)
        assert ref.split(".")[0][:18] == full_list[tag].split(".")[0][:18], \
            f"{tag} oznacza różne prace w obu listach"


def _used_tags(text, only_strings=False):
    """The references [n] from the text. In Python code we take the strings only —
    otherwise ordinary list indexing (x[0], y[12]) would look like a citation."""
    if only_strings:
        import ast
        try:
            tree = ast.parse(text)
        except SyntaxError:                                  # pragma: no cover
            return set()
        text = "\n".join(n.value for n in ast.walk(tree)
                          if isinstance(n, ast.Constant) and isinstance(n.value, str))
    out = set()
    # a citation stands after a space or at the beginning of a fragment, never right after a name
    for m in re.finditer(r"(?:^|[\s(])\[([0-9][0-9a-z]*(?:\s*,\s*[0-9][0-9a-z]*)*)\]",
                         text, re.M):
        for part in m.group(1).split(","):
            out.add(part.strip())
    return out


@pytest.mark.parametrize("mod", ["methods.py", "engine/design.py", "assays/snp.py",
                                 "assays/methyl.py", "assays/dpcr.py",
                                 "assays/cloning.py", "assays/sanger.py",
                                 "assays/oligo.py", "report.py"])
def test_every_reference_in_the_code_has_an_entry_on_the_list(mod):
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(base, "gyracore_primer", mod)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    known = set(_tags(methods.REFERENCES))
    missing = sorted(t for t in _used_tags(text, only_strings=True) if t not in known)
    assert not missing, f"{mod}: odwołania bez pozycji na liście: {missing}"


def test_the_benchmark_documents_cite_existing_entries():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    known = set(_tags(methods.REFERENCES))
    for name in ("docs/BENCHMARK.pl.md", "docs/BENCHMARK.md"):
        with open(os.path.join(base, name), encoding="utf-8") as fh:
            text = fh.read()
        for tag in _used_tags(text):
            assert tag in known, f"{name}: cytowanie [{tag}] bez pozycji na liście"


def test_the_entries_have_content():
    for tag, ref in methods.REFERENCES:
        assert len(ref) > 25, f"{tag}: opis źródła jest podejrzanie krótki"
        assert not ref.strip().endswith(("—", "-", ",")), f"{tag}: opis urwany"


@pytest.mark.parametrize("name", ["README.md", "README.pl.md"])
def test_the_list_of_sources_in_the_readme_matches_the_program_list(name):
    """Both README versions print the same list as "About" -> "Sources".

    The list in the README is copied from `methods.REFERENCES`; if one of them
    changed and the other did not, the reader would get two different
    bibliographies.
    """
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base, name), encoding="utf-8") as fh:
        text = fh.read()
    head = "## Źródła" if name.endswith(".pl.md") else "## Sources"
    assert head in text, f"{name}: nie ma sekcji ze źródłami"
    part = text.split(head, 1)[1]
    for tag, ref in methods.REFERENCES:
        row_ = f"{tag} {ref}"
        assert row_ in part, f"{name}: brakuje pozycji {tag} albo różni się od listy programu"


def test_both_readme_versions_link_to_each_other():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    en = open(os.path.join(base, "README.md"), encoding="utf-8").read()
    pl = open(os.path.join(base, "README.pl.md"), encoding="utf-8").read()
    assert "README.pl.md" in en and "README.md" in pl


def test_no_work_has_two_numbers():
    """The same work under two numbers undermines the whole bibliography.

    We compare the beginning of the entry (the authors + the title), because that
    is what identifies the work; the rest is sometimes shortened differently in
    different modules.
    """
    seen = {}
    for tag, ref in methods.REFERENCES:
        key = re.sub(r"\s+", " ", ref).strip().lower()[:60]
        assert key not in seen, f"{seen[key]} i {tag} opisują tę samą pracę: {ref[:60]}…"
        seen[key] = tag
