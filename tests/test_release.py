# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The things that decide whether a release can be repeated and whether it is
honest: the record of the tools used, the pinned versions, the consistency of the
version number, the RUO mark.
"""

import os
import re
import sys

import pytest

from gyracore_primer import version
from gyracore_primer.engine import design as eng

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── the record of the tools that computed the result ────────────────────────
def test_the_toolchain_names_the_computing_tools():
    """The version of the program alone is not enough: the Tm and the specificity
    are computed by libraries whose change shifts the result."""
    t = eng.toolchain()
    for key_ in ("program", "python", "system", "primer3-py", "biopython", "numpy",
                  "ViennaRNA", "blast+"):
        assert key_ in t, f"brak pola {key_}"
    assert version.VERSION in t["program"]
    assert re.match(r"\d+\.\d+", t["primer3-py"]), "wersja primer3-py wygląda podejrzanie"


def test_a_missing_library_is_an_empty_field_and_not_an_exception():
    """ViennaRNA is optional — its absence must not break the saving of a result."""
    t = eng.toolchain()
    assert all(isinstance(v, str) for v in t.values())


def test_the_toolchain_goes_into_the_result():
    from gyracore_primer.engine.design import GeneResult, gene_to_dict
    g = GeneResult(query="TEST", symbol="TEST", gene_id="1", mode="main")
    d = gene_to_dict(g)
    assert "toolchain" in d and d["toolchain"]["program"]


# ── wersje ──────────────────────────────────────────────────────────────────
def test_the_version_number_matches_in_citation():
    with open(os.path.join(BASE, "CITATION.cff"), encoding="utf-8") as fh:
        cff = fh.read()
    m = re.search(r'^version:\s*"([^"]+)"', cff, re.M)
    assert m and m.group(1) == version.VERSION, \
        "CITATION.cff ma inną wersję niż version.py"


def _release_workflow():
    with open(os.path.join(BASE, ".github", "workflows", "release.yml"),
              encoding="utf-8") as fh:
        return fh.read()


def _tag_check_script(wf):
    """The python the "version" job runs, taken out of its heredoc.

    Read as text, not through a YAML library: PyYAML is not a dependency of this
    program, and a test must not need one the users do not have.
    """
    import textwrap
    head = wf.index("Compare the tag with gyracore_primer/version.py")
    body = wf[wf.index("<<'PY'", head) + len("<<'PY'"):]
    lines = []
    for line in body.splitlines()[1:]:
        if line.strip() == "PY":
            break
        lines.append(line)
    return textwrap.dedent("\n".join(lines))


def test_the_build_refuses_a_tag_that_does_not_match_the_version():
    """A tag set before the version bump was merged built the OLD code under the
    NEW number: v4.8.5 came out with 4.8.4 files, v4.8.6 with 4.8.5 ones. A
    published tag cannot be moved and a published release cannot be rebuilt, so
    the build has to refuse such a pair instead."""
    import subprocess
    import sys
    import tempfile
    wf = _release_workflow()
    assert re.search(r"^  version:$", wf, re.M), "no job comparing the tag with version.py"
    for name in ("windows", "linux"):
        job = wf[wf.index(f"\n  {name}:"):]
        job = job[:job.index("\n    steps:")]
        assert re.search(r"^    needs: version$", job, re.M), \
            f"{name} builds without waiting for the version check"

    script = os.path.join(tempfile.mkdtemp(), "check.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(_tag_check_script(wf))

    def verdict(ref, ver):
        work = tempfile.mkdtemp()
        os.makedirs(os.path.join(work, "gyracore_primer"))
        with open(os.path.join(work, "gyracore_primer", "version.py"), "w") as fh:
            fh.write(f'VERSION = "{ver}"\n')
        return subprocess.run([sys.executable, script], cwd=work, capture_output=True,
                              text=True, env=dict(os.environ, REF_NAME=ref)).returncode

    assert verdict("v4.8.6", "4.8.5") != 0, "it would build v4.8.6 out of 4.8.5 again"
    assert verdict("v4.8.5", "4.8.4") != 0, "it would build v4.8.5 out of 4.8.4 again"
    assert verdict(f"v{version.VERSION}", version.VERSION) == 0, \
        "it stops a tag that does match the version"
    assert verdict("main", version.VERSION) == 0, "a build by hand has no tag to compare"


def test_the_version_is_described_in_the_changelog():
    with open(os.path.join(BASE, "CHANGELOG.md"), encoding="utf-8") as fh:
        ch = fh.read()
    assert f"## {version.VERSION} " in ch, \
        f"brak wpisu dla wersji {version.VERSION} w CHANGELOG.md"


def test_the_version_looks_like_a_number():
    assert re.fullmatch(r"\d+\.\d+\.\d+", version.VERSION)


# ── the dependencies ────────────────────────────────────────────────────────
def _packages(path):
    out = {}
    with open(os.path.join(BASE, path), encoding="utf-8") as fh:
        for line in fh:
            line = line.split("#")[0].strip()
            if not line:
                continue
            m = re.match(r"([A-Za-z0-9_.\-]+)\s*([<>=!~]+)\s*([^;]+)", line)
            if m:
                out[m.group(1).lower()] = (m.group(2), m.group(3).strip())
    return out


def test_the_file_with_pinned_versions_exists():
    assert os.path.exists(os.path.join(BASE, "requirements-lock.txt"))


def test_every_dependency_has_a_pinned_version():
    lock = _packages("requirements-lock.txt")
    assert lock, "plik z przypiętymi wersjami jest pusty"
    for name, (op, _ver) in lock.items():
        assert op == "==", f"{name}: w pliku lock wersja nie jest przypięta ({op})"


def test_the_lock_covers_every_ordinary_dependency():
    loose, lock = _packages("requirements.txt"), _packages("requirements-lock.txt")
    missing = sorted(set(loose) - set(lock))
    assert not missing, f"brak przypiętej wersji dla: {missing}"


def test_pyproject_matches_requirements():
    import tomllib
    with open(os.path.join(BASE, "pyproject.toml"), "rb") as fh:
        cfg = tomllib.load(fh)
    deps = {re.split(r"[<>=!~;\s]", d)[0].lower() for d in cfg["project"]["dependencies"]}
    loose = set(_packages("requirements.txt"))
    missing = sorted(loose - deps - {"viennarna"})     # ViennaRNA jest opcjonalna
    assert not missing, f"pyproject.toml nie wymienia: {missing}"
    assert cfg["project"]["license"].startswith("GPL-3.0")


def test_pyproject_lists_every_subpackage():
    try:
        import tomllib
    except ModuleNotFoundError:
        pytest.skip("tomllib dopiero od Pythona 3.11")
    with open(os.path.join(BASE, "pyproject.toml"), "rb") as fh:
        cfg = tomllib.load(fh)
    listed = set(cfg["tool"]["setuptools"]["packages"])
    on_disk = {"gyracore_primer"} | {
        f"gyracore_primer.{d}" for d in os.listdir(os.path.join(BASE, "gyracore_primer"))
        if os.path.isdir(os.path.join(BASE, "gyracore_primer", d)) and not d.startswith("__")}
    assert on_disk <= listed, f"pyproject.toml pomija podpakiety: {sorted(on_disk - listed)}"


# ── the "research use only" mark ────────────────────────────────────────────
def _demo_report():
    from gyracore_primer import report
    d = {"symbol": "TEST", "mode": "main", "mode_label": "wariant główny", "gene_id": "1",
         "source": "test", "organism": "Homo sapiens", "profile": "restrykcyjny",
         "main_accession": "NM_000000.1", "main_label": "MANE Select", "main_length": 1000,
         "n_transcripts": 1, "status": "ok", "pairs": []}
    return report.interactive_html({"main": [d]}, "Projekt testowy")


def test_the_disclaimer_is_on_the_report_cover():
    """A report goes outside the program, so the disclaimer has to be on the first
    page of the printout, not only in small print in the footer."""
    html = _demo_report()
    assert 'class="cover"' in html
    cover = html[html.index('class="cover"'):html.index('<div class="app"')]
    assert "nie ponosi odpowiedzialności" in cover
    assert "walidacji laboratoryjnej" in cover


def test_the_disclaimer_is_in_both_languages_in_one_file():
    """The PL/EN switch changes the version on the fly, so both have to be in the file."""
    html = _demo_report()
    assert "nie ponosi odpowiedzialności" in html
    assert "accepts no liability" in html


def test_the_ruo_banner_is_in_both_languages():
    """The text of the banner has to exist in Polish and in English — a report with
    a Polish disclaimer in an English paper tells nobody anything."""
    from gyracore_primer import i18n
    try:
        i18n.set_lang("pl")
        assert i18n.L("TYLKO DO BADAŃ", "RESEARCH USE ONLY") == "TYLKO DO BADAŃ"
        i18n.set_lang("en")
        assert i18n.L("TYLKO DO BADAŃ", "RESEARCH USE ONLY") == "RESEARCH USE ONLY"
    finally:
        i18n.set_lang("pl")


def test_the_printout_is_on_a_white_sheet():
    """The PDF is made from the report, and a printed copy of a dark page is unreadable."""
    from gyracore_primer import report
    css = report.PRINT_CSS
    assert "@media print" in css
    assert "--bg:#fff" in css.replace(" ", "")
    for hidden in (".side", ".top", ".langsw"):
        assert hidden in css, f"wydruk musi chować {hidden}"
    assert ".view.hide" in css, "wydruk ma obejmować cały raport, nie tylko widoczny widok"


def test_the_cover_is_for_printing_only():
    """On the screen a title page would only be in the way."""
    from gyracore_primer import report
    assert ".cover{display:none}" in report.APP_CSS.replace("\n", "")
    assert "display:block!important" in report.PRINT_CSS


def test_the_program_does_not_make_pdfs():
    """The PDF is made from the HTML report — the program no longer holds either a
    generator or a dependency on a PDF library."""
    from gyracore_primer import report
    assert not hasattr(report, "gene_pdf") and not hasattr(report, "index_pdf")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("requirements.txt", "pyproject.toml", "requirements-lock.txt"):
        txt = open(os.path.join(root, name), encoding="utf-8").read().lower()
        assert "reportlab" not in txt, f"{name} nadal wymaga reportlab"


# ── dokumenty wydania ───────────────────────────────────────────────────────
@pytest.mark.parametrize("name", [".github/SECURITY.md", ".github/CONTRIBUTING.md",
                                  ".github/ISSUE_TEMPLATE/bug.md",
                                  ".github/ISSUE_TEMPLATE/methodology.md",
                                  "docs/DISCLAIMER.pl.md", "docs/DISCLAIMER.md",
                                  "docs/PRIVACY_POLICY.pl.md", "docs/PRIVACY_POLICY.md",
                                  "docs/TRADEMARKS.pl.md", "docs/TRADEMARKS.md",
                                  "assets/README.md",
                                  "LICENSE", "NOTICE", "CITATION.cff"])
def test_the_release_document_exists_and_is_not_empty(name):
    p = os.path.join(BASE, name)
    assert os.path.exists(p), f"brak pliku {name}"
    assert os.path.getsize(p) > 200, f"{name} jest podejrzanie krótki"


# ── the requirements of the individual tools ────────────────────────────────
def test_dpcr_and_the_preview_work_without_the_libraries():
    """There is no single "preview mode" any more: the tools with no requirements always compute."""
    from gyracore_primer.system import env
    assert env.TOOL_NEEDS["dpcr"] == ()
    assert env.TOOL_NEEDS["results"] == ()
    assert env.TOOL_NEEDS["project"] == ()


def test_every_tool_requires_only_what_it_really_needs():
    """A missing BLAST+ is to block primer design, not the oligo analyser."""
    from gyracore_primer.system import env
    need = {t: {p for _m, p in v} for t, v in env.TOOL_NEEDS.items()}
    assert "BLAST+" in need["design"]
    assert "BLAST+" not in need["oligo"]
    assert need["oligo"] == {"primer3-py"}
    assert "biopython" in need["cloning"]          # Bio.Restriction


def test_a_missing_library_is_reported_under_its_install_name(monkeypatch):
    from gyracore_primer.system import env
    monkeypatch.setitem(env.TOOL_NEEDS, "test", (("nie_ma_takiego_modulu", "paczka-x"),))
    assert env.tool_missing("test") == ["paczka-x"]


def test_an_unknown_tool_requires_nothing():
    from gyracore_primer.system import env
    assert env.tool_missing("czegoś-takiego-nie-ma") == []


def test_there_is_no_preview_mode_any_more():
    """A preview mode made no sense once the program computes in the user's own system."""
    from gyracore_primer.system import env
    info = env.platform_info()
    assert not hasattr(info, "mode")
    assert info.engine in ("native", "none")


# ── 4.0.0: koniec liczenia wprost z NCBI ────────────────────────────────────
def test_the_engine_has_no_online_mode_any_more():
    """The sequences have to come from files on the disk: otherwise the result
    cannot be repeated on the same release, nor checked with BLAST against the
    whole transcriptome."""
    for name_ in ("configure_entrez", "entrez_call", "resolve_gene",
                  "fetch_refseq_accessions", "fetch_genbank_records", "_default_email"):
        assert not hasattr(eng, name_), f"{name_} powinno zniknąć razem z trybem online"
    a = eng.parse_args([])
    for option in ("email", "api_key", "offline"):
        assert not hasattr(a, option), f"--{option} powinno zniknąć z linii poleceń"
    assert hasattr(a, "local_db") and hasattr(a, "gb")


def test_without_a_sequence_source_the_engine_says_so_plainly():
    """Instead of quietly reaching for the network — a readable error."""
    a = eng.default_args(outdir="", local_db=None, gb=None)
    with pytest.raises(ValueError) as e:
        eng.run_batch([("GAPDH", None)], a)
    assert "local-db" in str(e.value)


def test_the_environment_checks_do_not_ask_for_an_email():
    from gyracore_primer.system import env
    checks = env.run_checks({}, env.platform_info())
    keys_ = {c.key.split(":", 1)[-1] for c in checks}
    assert "email" not in keys_ and "ncbi" not in keys_
    assert "local_index" in keys_


def test_the_organism_requests_identify_themselves_with_the_program_name_alone():
    """NCBI asks for a "tool" parameter; we do not send the user's email address."""
    import inspect
    from gyracore_primer.data import organisms
    assert organisms.TOOL and "@" not in organisms.TOOL
    for fn in (organisms.resolve, organisms.find_taxid, organisms.lineage):
        p = inspect.signature(fn).parameters
        assert "email" not in p and "api_key" not in p, f"{fn.__name__} nadal bierze e-mail"


def test_the_old_online_mode_settings_disappear_at_startup(tmp_path):
    """Whoever had the online mode selected gets the program switched to local data
    and without their email address in the settings file."""
    import json
    from gyracore_primer.data import migrate
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"source": "online", "email": "kto@gdzies.pl",
                             "api_key": "TAJNE", "remember_api_key": True,
                             "lang": "pl"}), encoding="utf-8")
    assert migrate._drop_online_mode(str(p), []) is True
    cfg = json.loads(p.read_text(encoding="utf-8"))
    assert cfg == {"lang": "pl"}
    # the second run has nothing left to remove and reports no change
    assert migrate._drop_online_mode(str(p), []) is False


def test_cleaning_the_settings_touches_nothing_else(tmp_path):
    import json
    from gyracore_primer.data import migrate
    p = tmp_path / "settings.json"
    cfg = {"local_index": "/dane/index.sqlite", "blast_db": "/dane/rna", "lang": "en"}
    p.write_text(json.dumps(cfg), encoding="utf-8")
    assert migrate._drop_online_mode(str(p), []) is False
    assert json.loads(p.read_text(encoding="utf-8")) == cfg


# ── reserving the name and the logo ─────────────────────────────────────────
def test_notice_reserves_the_name_and_the_logo_under_gpl_7e():
    """The additional term under GPL 7(e) has to stand where someone forking will
    look: beside LICENSE, and not only in a document in docs/."""
    txt = open(os.path.join(BASE, "NOTICE"), encoding="utf-8").read()
    for frag in ("7(e)", "GyraCore", "assets/primer_design_icon",
                 "docs/TRADEMARKS.md", "docs/TRADEMARKS.pl.md"):
        assert frag in txt, f"NOTICE nie wspomina: {frag}"
    assert "GPL" in txt and "LICENSE" in txt


def test_the_trademark_rules_cover_the_main_and_the_program_logo():
    for name, word in (("docs/TRADEMARKS.pl.md", "logo GyraCore"),
                        ("docs/TRADEMARKS.md", "GyraCore logo")):
        txt = open(os.path.join(BASE, name), encoding="utf-8").read()
        assert word in txt, f"{name}: brak znaku głównego"
        assert "7(e)" in txt and "NOTICE" in txt


def test_the_trademark_graphic_has_its_description_in_assets():
    txt = open(os.path.join(BASE, "assets", "README.md"), encoding="utf-8").read()
    assert "primer_design_icon" in txt and "GPL" in txt


def test_the_trademark_rules_can_be_opened_from_the_program():
    """A reservation that cannot be seen in the program does no work."""
    src = open(os.path.join(BASE, "gyracore_primer", "gui", "app.py"),
               encoding="utf-8").read()
    assert '"trademarks": ("Znaki towarowe", "TRADEMARKS.pl.md")' in src
    assert '"TRADEMARKS.pl.md": "TRADEMARKS.md"' in src, "brak wersji angielskiej"


# ── 4.4.0: program spakowany do instalatora ─────────────────────────────────
def test_the_user_data_does_not_lie_among_the_program_files(monkeypatch):
    """After the installation the program files are read-only (Program Files, the
    AppImage image), so data/ and results/ have to go into the user's folder."""
    import importlib
    from gyracore_primer import paths as P
    assert P.HOME == os.path.dirname(P.PKG_DIR), "w kopii z gita nic się nie zmienia"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "/tmp/_mei_test", raising=False)
    P2 = importlib.reload(P)
    try:
        assert P2.FROZEN is True
        assert P2.ROOT == "/tmp/_mei_test", "pliki programu z paczki"
        assert P2.HOME != P2.ROOT, "dane nie mogą trafiać do paczki"
        assert os.path.expanduser("~") in P2.HOME
    finally:
        monkeypatch.undo()
        importlib.reload(P)


def test_the_spec_collects_every_primer3_submodule():
    """primer3-py is two compiled extensions, not one.

    `thermoanalysis` imports `p3helpers` while it initialises, from inside
    Cython-generated code that no static analysis can see. Without
    collect_submodules PyInstaller packs thermoanalysis alone, importing
    primer3.bindings then dies with "No module named 'primer3.p3helpers'", and
    the program reports primer3-py as too old in a package that has the newest
    one. That shipped in 4.8.0 and 4.8.1.
    """
    spec = open(os.path.join(BASE, "packaging", "gyracore_primer.spec"),
                encoding="utf-8").read()
    assert 'collect_submodules("primer3")' in spec, \
        "the spec does not collect the primer3 submodules"

    try:
        from PyInstaller.utils.hooks import collect_submodules      # noqa: PLC0415
    except ModuleNotFoundError:                                     # a bare checkout
        pytest.skip("PyInstaller is not installed - only the spec was checked")
    mods = set(collect_submodules("primer3"))
    for needed in ("primer3.bindings", "primer3.thermoanalysis", "primer3.p3helpers"):
        assert needed in mods, f"{needed} is not among the collected submodules"


def test_the_program_checks_itself():
    """`--self-test` has to work and to cover what the packages have been missing.

    It is what the release build runs on the program it has just built - the
    only check that looks inside the package rather than at the source tree.
    """
    from gyracore_primer.system import selftest
    names = [n for n, _ in selftest.CHECKS]
    for needed in ("primer3-py", "biopython", "own files"):
        assert needed in names, f"the self-test does not check {needed}"

    ok, detail = True, ""
    try:
        detail = dict(selftest.CHECKS)["primer3-py"]()
    except Exception as e:                                          # noqa: BLE001
        ok, detail = False, str(e)
    assert ok, f"primer3-py does not pass the self-test in the source tree: {detail}"
    assert "calc_tm" in detail

    main = open(os.path.join(BASE, "main.py"), encoding="utf-8").read()
    assert "--self-test" in main, "main.py does not take --self-test"
    wf = open(os.path.join(BASE, ".github", "workflows", "release.yml"),
              encoding="utf-8").read()
    assert wf.count("--self-test") == 2, \
        "the release build does not run the self-test on both packages"


def test_the_packaged_program_carries_the_primer3_parameters():
    """primer3-py is not just its compiled extension.

    libprimer3 reads its thermodynamic parameters from data files that ship
    inside the package (primer3/src/libprimer3/primer3_config). PyInstaller does
    not take them unless it is told to, and without them the C library longjmps
    out of its error handler while primer3 is being imported: the process dies
    with a segmentation fault, and the program then reports primer3-py as
    missing in a package that contains it. That is what 4.7.x did.
    """
    spec = open(os.path.join(BASE, "packaging", "gyracore_primer.spec"),
                encoding="utf-8").read()
    assert 'collect_data_files("primer3")' in spec, \
        "the spec does not collect the primer3 data files"

    import primer3
    cfg = os.path.join(os.path.dirname(primer3.__file__),
                       "src", "libprimer3", "primer3_config")
    assert os.path.isdir(cfg), f"primer3 has no parameters in {cfg}"
    assert len(os.listdir(cfg)) > 10, "the primer3 parameters look incomplete"


@pytest.mark.parametrize("name", ["packaging/gyracore_primer.spec",
                                  "packaging/installer.iss",
                                  "packaging/build_windows.ps1",
                                  "packaging/build_linux.sh",
                                  "packaging/before_install.txt",
                                  ".github/workflows/release.yml"])
def test_the_installer_recipe_is_in_the_repository(name):
    p = os.path.join(BASE, name)
    assert os.path.exists(p) and os.path.getsize(p) > 200, f"brak albo pusty: {name}"


def test_the_installer_does_not_require_administrator_rights():
    iss = open(os.path.join(BASE, "packaging", "installer.iss"), encoding="utf-8").read()
    assert "PrivilegesRequired=lowest" in iss
    assert "LicenseFile=..\\LICENSE" in iss, "kreator musi pokazać licencję GPL"


def test_the_package_carries_the_documents_the_program_shows():
    spec = open(os.path.join(BASE, "packaging", "gyracore_primer.spec"),
                encoding="utf-8").read()
    for frag in ('"assets"', '"docs"', "LICENSE", "NOTICE", "CHANGELOG.md"):
        assert frag in spec, f"spec nie dołącza: {frag}"
