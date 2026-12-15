# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/system/bridge.py — the bridge between the window and the engine.

The program always computes on the system it was installed on: Windows or Linux.
Every package it needs (primer3-py, biopython, numpy, openpyxl, ViennaRNA) has
releases for both, and BLAST+ has official NCBI packages for both — the program
downloads them itself, without administrator rights. A separate route, "window
in Windows, computation in WSL", existed up to version 3.10.3 and was removed:
it added nothing and suggested that without WSL the program would not compute.
"""

from gyracore_primer.system import env


class LocalBridge:
    """Okno i obliczenia w tym samym systemie — jedyny tryb pracy programu."""

    kind = "local"
    label = "lokalnie"

    def checks(self, cfg, info):
        return env.run_checks(cfg, info)

    def design(self, queries, overrides, on_log, on_gene, cancel_event):
        from gyracore_primer.engine import design as eng
        a = eng.default_args(**overrides)
        a.cancel_event = cancel_event
        eng.set_log_callback(on_log)
        try:
            eng.run_batch(queries, a, on_gene_done=lambda g, i, n: on_gene(g.symbol, i, n))
        finally:
            eng.set_log_callback(None)
        return a.outdir

    def prepare(self, folder, genome, download, on_prog, cancel_event, org=None):
        from gyracore_primer.data import datasets
        return datasets.prepare_folder(folder, genome, cb=on_prog, cancel=cancel_event,
                                      download_missing=download, org=org)

    def blast_only(self, folder, genome, on_prog, cancel_event, org=None):
        from gyracore_primer.data import datasets
        return datasets.blast_only(folder, genome, on_prog, cancel_event, org)

    def data_status(self, cfg, folder):
        from gyracore_primer.data import datasets
        return datasets.data_status(cfg.get("local_index") or "", cfg.get("blast_db") or "",
                                   cfg.get("genome_db") or "", folder,
                                   (cfg.get("organism") or {}).get("name", ""))

    def scan(self, folder):
        from gyracore_primer.data import datasets
        f = datasets.scan_folder(folder)
        f["free_gb"] = datasets.disk_free_gb(folder)
        return f

    def cert_chain(self, host):
        from gyracore_primer.system import net
        return net.fetch_chain(host)

    def ncbi(self):
        from gyracore_primer.data import datasets
        return datasets.http_ok("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/einfo.fcgi")

    def oligo(self, seqs, kinds, lab, profile):
        from gyracore_primer.assays import oligo as hf_oligo
        return hf_oligo.analyze(seqs, kinds, lab, profile)

    def cloning(self, query, text, local_db, lab, opts):
        from gyracore_primer.assays import cloning as hf_cloning
        return (hf_cloning.for_gene(query, local_db, lab, **opts) if query
                else hf_cloning.for_sequence(text, lab, **opts))

    def cloning_variants(self, query, local_db):
        from gyracore_primer.assays import cloning as hf_cloning
        return hf_cloning.transcript_options(query, local_db)

    def snp(self, rs, text, organism, genome_db, lab, opts):
        from gyracore_primer.assays import snp as hf_snp
        return hf_snp.run(rs, text, organism, genome_db, lab, opts)

    def methyl(self, text, lab, opts):
        from gyracore_primer.assays import methyl as hf_methyl
        return hf_methyl.run(text, lab, opts)

    def needs_password(self, fixes) -> bool:
        return any(f.kind == "apt" for f in fixes) and not env.sudo_without_password()

    def install(self, fixes, password, on_log, on_blast_dir=None) -> bool:
        """`on_blast_dir(folder)` stores the BLAST+ folder in the settings.

        The caller (the program window) provides the save, so that `system/`
        does not have to import `gui/` — otherwise the system layer would
        depend on the window.
        """
        pip = sorted({p for f in fixes if f.kind == "pip" for p in f.packages})
        apt = sorted({p for f in fixes if f.kind == "apt" for p in f.packages})
        ok = True
        if any(f.kind == "blast" for f in fixes):
            ok = install_blast(on_log, on_blast_dir) and ok
        if apt:
            ok = env.apt_install(apt, password, on_log) and ok
        if pip:
            ok = env.pip_install(pip, on_log) and ok
        wheels = sorted({p for f in fixes if f.kind == "wheel" for p in f.packages})
        for name in wheels:
            ok = install_wheel(name, on_log) and ok
        return ok


def install_wheel(name: str, on_log) -> bool:
    """An optional Python package into the user's own folder, with no pip.

    The copy installed from a package carries its own Python and no pip, so this
    is the only way it can take an optional package - see system/pypkg.py.
    """
    from gyracore_primer.system import pypkg
    last = [None]

    def say(text, frac):
        # one line per visible step, not per piece of the file: the download
        # reports after every chunk and the log would be a wall of one sentence
        step = (text, None if frac is None else round(frac * 10))
        if step != last[0]:
            last[0] = step
            on_log(text if frac is None else f"{text} {frac * 100:.0f}%")

    try:
        ver = pypkg.install(name, cb=say)
    except Exception as e:                                   # noqa: BLE001
        on_log(f"{name}: {type(e).__name__}: {e}")
        return False
    on_log(f"{name} {ver}: gotowe — zadziała po ponownym uruchomieniu programu")
    return True


def install_blast(on_log, on_blast_dir=None) -> bool:
    """Downloads BLAST+ from the NCBI server into the user's folder (no admin).

    `on_blast_dir(folder)` stores the folder in the program settings so that it
    is still known after a restart. When that save fails we say so in the log:
    otherwise the program would ask for the installation again on the next run.
    """
    from gyracore_primer.system import blast
    try:
        d = blast.install(cb=lambda m, f: on_log(m if f is None else f"{m}"))
    except Exception as e:                                   # noqa: BLE001
        on_log(f"BLAST+: {type(e).__name__}: {e}")
        return False
    if on_blast_dir is not None:
        try:
            on_blast_dir(d)
        except Exception as e:                               # noqa: BLE001
            on_log(f"BLAST+: nie zapisałam folderu w ustawieniach ({e}) — "
                   f"wskaż go ręcznie: {d}")
    return True


def make(info=None) -> LocalBridge:
    """The program computes where it is installed — Windows or Linux.

    `info` (PlatformInfo) no longer affects the choice: since 3.10.3 there is
    one mode of work. The argument stays because that is how the window calls it.
    """
    return LocalBridge()
