# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Where the BLAST databases of a given organism lie.

The program has to point at the same place it builds the database in — otherwise
the window proposes one path, the building writes to another, and the user sees
"no database" despite having downloaded the data. The name of the database comes
from the organism profile: a dog must not be given the human one.
"""

import inspect
import os

from gyracore_primer.data import custom, datasets, ensembl, organisms

DOG = {"name": "Canis lupus familiaris", "taxid": 9615, "source": "ncbi",
        "species": "Canis_lupus_familiaris", "assembly": "GCF_011100685.1",
        "assembly_name": "UU_Cfam_GSD_1.0", "release": "current_2026-12-04",
        "slug": "Canis_lupus_familiaris/UU_Cfam_GSD_1.0_current_2026-12-04",
        "rna_db": "GCF_011100685.1_UU_Cfam_GSD_1.0_rna",
        "genome_db": "GCF_011100685.1_UU_Cfam_GSD_1.0_genomic"}


def test_the_database_name_is_the_name_of_that_organism():
    assert datasets.blast_db_name(DOG) == DOG["rna_db"]
    assert datasets.blast_db_name(DOG, True) == DOG["genome_db"]
    assert "GRCh38" not in datasets.blast_db_name(DOG)


def test_an_ncbi_profile_gets_database_names_from_the_assembly():
    prof = organisms._profile("Canis lupus familiaris", 9615, "GCF_011100685.1",
                              "UU_Cfam_GSD_1.0",
                              "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/011/100/685/"
                              "GCF_011100685.1_UU_Cfam_GSD_1.0", "NCBI RefSeq")
    assert prof["rna_db"] == "GCF_011100685.1_UU_Cfam_GSD_1.0_rna"
    assert prof["genome_db"] == "GCF_011100685.1_UU_Cfam_GSD_1.0_genomic"


def test_an_old_profile_without_database_names_gets_the_human_ones():
    """Profiles from before 1.26.0 did not have these fields — they still have to give a path."""
    assert datasets.blast_db_name({}) == datasets.RNA_DB_NAME
    assert datasets.blast_db_name({}, True) == datasets.GENOME_DB_NAME


def test_the_database_path_lies_in_the_organism_data_folder():
    folder = os.path.join("dane", "organisms", "Canis_lupus_familiaris", "UU_Cfam_GSD_1.0")
    p = datasets.blast_db_path(folder, DOG)
    assert p == os.path.join(folder, "blast", DOG["rna_db"])
    # a BLAST database is a set of files with a shared prefix — the path has no
    # extension (the assembly name has a dot of its own: GCF_011100685.1)
    assert not p.endswith((".nsq", ".nin", ".nal", ".nhr"))


def test_building_the_databases_uses_the_same_function():
    """One source of truth: if the building put the path together itself, the
    window could propose something other than what appears on the disk."""
    for mod in (datasets, custom, ensembl):
        src = inspect.getsource(mod)
        assert '"blast", o["rna_db"]' not in src and '"blast", org["rna_db"]' not in src, \
            f"{mod.__name__} składa ścieżkę bazy BLAST z ręki"
        assert '"blast", o["genome_db"]' not in src and '"blast", org["genome_db"]' not in src, \
            f"{mod.__name__} składa ścieżkę bazy genomowej z ręki"


# ── the data components of an organism: what an organism CAN have ───────────
TRANSCRIPTOME = {"name": "Pstrąg własny", "source": "custom", "kind": "transcriptome",
                "species": "Pstrag_wlasny", "files": {"transcriptome": "/dane/tx.fa"},
                "urls": {}, "rna_db": "Pstrag_rna", "genome_db": "Pstrag_genomic"}
CUSTOM_WITH_GENOME = dict(TRANSCRIPTOME, kind="genome_gff",
                        files={"genome": "/dane/g.fa", "gff": "/dane/g.gff"})
ENSEMBL_NO_GENOME = {"name": "Oryza sativa", "source": "ensembl",
                      "urls": {"cdna": "x", "gtf": "x"}}


def test_a_transcriptome_only_organism_cannot_have_a_genomic_database():
    """Without a genome file there is nothing to build the database from — the
    field is to be dimmed with a reason, not empty and misleading."""
    assert organisms.has_asset(TRANSCRIPTOME, "genome_db") is False
    why = organisms.asset_reason(TRANSCRIPTOME, "genome_db")
    assert "transkryptom" in why
    # the index and the RNA database are always possible
    assert organisms.has_asset(TRANSCRIPTOME, "local_index")
    assert organisms.has_asset(TRANSCRIPTOME, "blast_db")
    assert organisms.asset_reason(TRANSCRIPTOME, "blast_db") == ""


def test_a_custom_organism_with_a_genome_can_have_a_genomic_database():
    assert organisms.has_asset(CUSTOM_WITH_GENOME, "genome_db") is True
    assert organisms.asset_reason(CUSTOM_WITH_GENOME, "genome_db") == ""


def test_an_ensembl_release_without_a_genome_file():
    assert organisms.has_asset(ENSEMBL_NO_GENOME, "genome_db") is False
    assert "Ensembl" in organisms.asset_reason(ENSEMBL_NO_GENOME, "genome_db")


def test_an_ncbi_organism_has_everything():
    for key in organisms.ASSETS:
        assert organisms.has_asset(DOG, key), key


def test_an_old_profile_without_urls_is_not_blocked():
    """Profiles from before 1.26.0 have no "urls" field — it is not known, so we do not block."""
    assert organisms.has_genome({"name": "Homo sapiens"}) is True


def test_the_reasons_for_unavailability_are_translated():
    """The reason goes into the program window — in the English version it must not stay Polish."""
    from gyracore_primer import i18n
    try:
        i18n.set_lang("en")
        for o in (TRANSCRIPTOME, ENSEMBL_NO_GENOME, {"source": "ncbi", "urls": {}}):
            why = organisms.asset_reason(o, "genome_db")
            txt = i18n.tr("Baza genomowa — niedostępna: " + why)
            assert "niedostęp" not in txt and "genomu" not in txt, txt
    finally:
        i18n.set_lang("pl")
