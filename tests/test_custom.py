# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""A custom annotation (GTF/GFF3) as input from the user.

The annotation file can come from anywhere, and the program builds a FASTA and a
BLAST database from it. The title of a FASTA record has to stay one line,
because a newline there means "the end of the description": otherwise an
attribute with `%0A` would add records to the database that are not in the
annotation at all.
"""

from gyracore_primer.data import custom as C


def test_gff3_attributes_are_decoded():
    a = C._attrs_gff3("ID=rna-1;gene=TP53;Name=TP53%20alpha;tag=basic,MANE%20Select")
    assert a["ID"] == "rna-1"
    assert a["gene"] == "TP53"
    assert a["Name"] == "TP53 alpha"
    assert a["tag"] == ["basic", "MANE Select"]


def test_a_newline_in_an_attribute_does_not_break_the_fasta():
    """`%0A` w GFF3 to prawdziwy znak nowej linii po odkodowaniu."""
    a = C._attrs_gff3("ID=x;gene=FAKE%0A>podrobiony gen (TP53)%0AACGTACGT")
    assert "\n" not in a["gene"] and "\r" not in a["gene"]
    title = C._fasta_title({"description": a["gene"], "symbol": "FAKE"})
    assert len(title.splitlines()) == 1


def test_control_characters_from_gtf_are_removed_too():
    a = C._attrs_gtf('gene_id "ENSG1"; gene_name "A\tB";')
    assert a["gene_name"] == "A B"


def test_the_fasta_title_ends_with_the_symbol_in_brackets():
    """The BLAST check reads the symbol from the last bracket (as in the RefSeq titles)."""
    assert C._fasta_title({"description": "tumor protein p53", "symbol": "TP53"}) \
        == "tumor protein p53 (TP53)"
