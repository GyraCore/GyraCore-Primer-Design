# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/system/env.py — the environment check of GyraCore Primer Design.

The program computes on the system it is installed on — on Windows or on Linux
(run inside WSL it simply is Linux).

There is no single "preview mode" for the whole program: every tool has its own
requirements (TOOL_NEEDS). A missing library blocks the computation in the tool
that needs it, while the rest — the project, the result preview, dPCR — work
normally. The program fetches what is missing itself, without administrator
rights.
"""

import importlib
import os
import platform
import shutil
import subprocess

from gyracore_primer.system import proc
import sys
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from gyracore_primer.paths import FROZEN

# Python packages: (module, pip name, description, role)
#   rola "ui" — okno programu; "both" — okno i obliczenia; "engine" — obliczenia
PY_PACKAGES = [
    ("customtkinter", "customtkinter", "interfejs programu", "ui"),
    ("PIL.ImageTk", "Pillow", "grafika interfejsu (PIL + ImageTk)", "ui"),
    ("primer3", "primer3-py", "Primer3 — projektowanie i termodynamika", "engine"),
    ("Bio", "biopython", "pliki GenBank i FASTA", "engine"),
    ("numpy", "numpy", "test specyficzności", "engine"),
    ("openpyxl", "openpyxl", "raport Excel", "engine"),
    ("RNA", "ViennaRNA", "struktura matrycy (profil restrykcyjny)", "engine"),
    # Windows: HTTPS certificates as in a browser (an antivirus, a university or
    # company network)
    ("truststore", "truststore", "certyfikaty HTTPS z Windows (antywirus, sieć uczelni)", "ui"),
    # the list of public certificate authorities (Mozilla) — Windows fetches root
    # certificates only "on demand", so Python may not see them yet
    ("certifi", "certifi", "publiczne certyfikaty HTTPS (lista Mozilli)", "ui"),
]
# programy systemowe: (polecenie, pakiet apt, opis)
SYS_TOOLS = [
    ("blastn", "ncbi-blast+", "BLAST+ — kontrola off-target"),
    ("makeblastdb", "ncbi-blast+", "BLAST+ — budowa baz"),
    ("blastdbcmd", "ncbi-blast+", "BLAST+ — kontrola baz"),
]


@dataclass
class Fix:
    kind: str              # "pip" | "apt" | "wheel" | "blast" | "data" | "info"
    packages: List[str] = field(default_factory=list)
    hint: str = ""

    @property
    def command(self) -> str:
        if self.kind == "pip":
            return f"{sys.executable} -m pip install " + " ".join(self.packages)
        if self.kind == "apt":
            return "sudo apt-get install -y " + " ".join(self.packages)
        if self.kind == "wheel":
            return "GyraCore: pobierz " + " ".join(self.packages) + " z PyPI (bez administratora)"
        if self.kind == "blast":
            return "GyraCore: pobierz BLAST+ z serwera NCBI (bez administratora)"
        return self.hint


@dataclass
class Check:
    key: str
    group: str
    label: str
    ok: bool
    required: bool
    detail: str = ""
    fix: Optional[Fix] = None

    @property
    def state(self) -> str:
        if self.ok:
            return "ok"
        return "error" if self.required else "warn"


# ══════════════════════════════════════════════════════════════════════════════
#  PLATFORMA
# ══════════════════════════════════════════════════════════════════════════════
def is_wsl() -> bool:
    if platform.system() != "Linux":
        return False
    rel = platform.release().lower()
    return ("microsoft" in rel or "wsl" in rel or "WSL_DISTRO_NAME" in os.environ
            or os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop"))


@dataclass
class PlatformInfo:
    system: str
    wsl: bool                       # the program runs inside WSL (i.e. on Linux)
    description: str
    engine: str = "native"          # "native" (the computing part is there) | "none" (it is missing)


#: what every tool needs to compute at all
#: (module, the name to install) — "blast" means the BLAST+ programs
TOOL_NEEDS = {
    "design":  (("primer3", "primer3-py"), ("Bio", "biopython"), ("numpy", "numpy"),
                ("blast", "BLAST+")),
    "oligo":   (("primer3", "primer3-py"),),
    "cloning": (("primer3", "primer3-py"), ("Bio", "biopython")),
    "snp":     (("primer3", "primer3-py"),),
    "methyl":  (("primer3", "primer3-py"),),
    "dpcr":    (),                       # liczy sam Python; enzym do trawienia sprawdza Bio
    "results": (),                       # the result preview needs nothing
    "project": (),
}


#: analyses that USE a package although they can compute without it. ViennaRNA
#: folds the amplicon and the site around the primer: primer design uses it for
#: the restriction profile, SNP genotyping through engine/assay.py.
OPTIONAL_FOR = {"ViennaRNA": ("design", "snp")}


def used_by(package: str) -> List[str]:
    """Which analyses this package is for.

    The Environment page says this instead of explaining what a library is: what
    the user needs to know is whether a missing package concerns the work they
    are doing.
    """
    out = [t for t, needs in TOOL_NEEDS.items() if any(p == package for _m, p in needs)]
    out += [t for t in OPTIONAL_FOR.get(package, ()) if t not in out]
    return out


def tool_missing(tool: str, cfg: Optional[dict] = None) -> List[str]:
    """What is missing to RUN a given tool (empty = it can compute).

    The tools have different requirements: dPCR is computed by Python alone, the
    oligo analyzer needs only Primer3, and primer design needs BLAST+ as well.
    That way a missing library blocks one tool, not the whole program.
    """
    miss = []
    for mod, pkg in TOOL_NEEDS.get(tool, ()):
        if mod == "blast":
            try:
                from gyracore_primer.system import blast
                if not blast.works(cfg or {})[0]:
                    miss.append(pkg)
            except ImportError:
                miss.append(pkg)
            continue
        try:
            m = importlib.import_module(mod)
            if mod == "primer3" and not hasattr(m, "bindings"):
                miss.append(pkg)
        except Exception:                                     # noqa: BLE001
            miss.append(pkg)
    return miss


def engine_here(cfg: Optional[dict] = None) -> Tuple[bool, str]:
    """Whether the computation can run on THIS system: primer3-py and BLAST+ are
    needed. Returns (ready, what is missing)."""
    miss = []
    try:
        import primer3                                        # noqa: F401
        if not hasattr(primer3, "bindings"):
            miss.append("primer3-py ≥ 2.0")
    except ImportError:
        miss.append("primer3-py")
    try:
        from gyracore_primer.system import blast
        if not blast.works(cfg or {})[0]:
            miss.append("BLAST+")
    except ImportError:                                       # pragma: no cover
        miss.append("BLAST+")
    return (not miss), ", ".join(miss)


def platform_info(cfg: Optional[dict] = None) -> PlatformInfo:
    """Where the program computes: always on the system it is installed on.

    What can be run is decided by the requirements of the individual tools
    (`tool_missing`), not by one shared mode.
    """
    system = platform.system()
    ready, missing = engine_here(cfg)
    if system == "Linux":
        dist = os.environ.get("WSL_DISTRO_NAME", "")
        in_wsl = is_wsl()
        desc = (f"Linux w WSL ({dist or platform.release()})" if in_wsl
                else f"Linux ({platform.release()})")
        if not ready:
            desc += " — brakuje: " + missing
        return PlatformInfo(system, in_wsl, desc, "native" if ready else "none")
    if ready:
        return PlatformInfo(system, False, f"{system} — okno i obliczenia w tym systemie",
                            "native")
    return PlatformInfo(system, False,
                        f"{system}: brakuje części obliczeniowej ({missing}) — program może "
                        "ją doinstalować sam (strona „Środowisko”), bez uprawnień "
                        "administratora", "none")


# ══════════════════════════════════════════════════════════════════════════════
#  KONTROLE
# ══════════════════════════════════════════════════════════════════════════════
def _module_ok(mod: str):
    try:
        m = importlib.import_module(mod)
        ver = getattr(m, "__version__", "") or getattr(m, "VERSION", "") or ""
        return True, str(ver)
    except Exception as e:                                   # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


def run_checks(cfg: dict, info: PlatformInfo) -> List[Check]:
    """cfg: ustawienia (local_folder, local_index, blast_db, genome_db)."""
    from gyracore_primer.data import datasets
    checks: List[Check] = []
    ui = True
    # the checks of the computing part are shown in preview mode too — they are
    # exactly what leads out of it
    full = True

    pyok = sys.version_info >= (3, 12)
    checks.append(Check("python", "System", "Python ≥ 3.12", pyok, True,
                        platform.python_version(),
                        None if pyok else Fix("info", hint="Zainstaluj Python 3.12+")))
    if ui:
        tk_ok, tk_v = _module_ok("tkinter")
        checks.append(Check("tkinter", "Python", "tkinter (okna)", tk_ok, True, tk_v,
                            None if tk_ok else (Fix("apt", ["python3-tk"])
                                                if info.system == "Linux" else
                                                Fix("info", hint="Python z python.org"))))

    # certificates the user added to the trusted ones (an antivirus / a university
    # network)
    if ui:
        try:
            from gyracore_primer.system import net as hf_net
            upath = os.path.join(os.path.expanduser("~"), ".config", "gyracore_primer",
                                 hf_net.USER_CA_NAME)
            certs = hf_net.trusted_by_user(upath) if os.path.isfile(upath) else []
            if certs:
                checks.append(Check(
                    "certs_user", "Python", "Certyfikaty HTTPS zaufane w GyraCore", True, True,
                    "; ".join(c["subject"] or c["sha256"][:23] for c in certs)
                    + " — dodane po błędzie certyfikatu (antywirus / sieć uczelni)"))
        except Exception:                                    # noqa: BLE001
            pass

    pip_missing = []
    for mod, pipname, desc, role in PY_PACKAGES:
        if role == "ui" and not ui:
            continue
        if role == "engine" and not full:
            continue
        required = True
        if mod in ("truststore", "certifi"):
            if sys.platform != "win32" or sys.version_info < (3, 10):
                continue
            required = False
        if mod == "RNA":
            # without ViennaRNA the program computes everything but the template
            # accessibility test
            required = False
        ok, ver = _module_ok(mod)
        if mod == "primer3" and ok:
            import primer3
            ok = hasattr(primer3, "bindings") and hasattr(primer3.bindings, "design_primers")
            ver = ver if ok else "za stara wersja (wymagane primer3-py ≥ 2.0)"
        if not ok and required and not FROZEN:
            pip_missing.append(pipname)
        fix = None
        if not ok:
            if not FROZEN:
                fix = Fix("pip", [pipname])
            elif mod == "RNA":
                # The .exe / AppImage do not CARRY ViennaRNA: its licence forbids
                # redistributing it for a fee, while the GPL grants every recipient
                # the right to pass this program on for a fee - the two cannot be in
                # one package. Fetching it onto the user's own computer, from its own
                # index, is something else entirely: nothing is being redistributed,
                # exactly as when it is installed from source. So the installed copy
                # has a button too - see system/pypkg.py.
                fix = Fix("wheel", [pipname])
            else:
                fix = Fix("info", hint="W wersji instalowanej z paczki pakiety są w środku "
                                       "programu — brak któregoś znaczy uszkodzoną "
                                       "instalację. Zainstaluj program jeszcze raz.")
        # A required package that is missing: the raw reason, because that is what
        # tells a broken package apart from one that was never installed - without
        # it the primer3-py fault of 4.7.x and 4.8.x could not be told from the
        # screen. An optional one is EXPECTED to be absent, and ModuleNotFoundError
        # there reads like a fault, so it says so plainly.
        detail = ver if ok else ("nie zainstalowano" if not required else (ver or "brak"))
        checks.append(Check(f"py:{pipname}", "Python", f"{pipname} — {desc}", ok, required,
                            detail, fix))

    if pip_missing:
        try:
            import pip  # noqa: F401
            pip_ok = True
        except ImportError:
            pip_ok = False
        checks.append(Check("pip", "Python", "pip — instalator pakietów Pythona", pip_ok, True,
                            "dostępny" if pip_ok else "brak — potrzebny do doinstalowania pakietów",
                            None if pip_ok else Fix("apt", ["python3-pip", "python3-venv"])))

    if not full:
        return checks

    try:
        from gyracore_primer.system import blast
        blast.forget()                    # the page asks again, not from memory
        bdir = blast.ensure_path(cfg)
        bver = blast.version(bdir) if bdir else ""
    except ImportError:                                       # pragma: no cover
        bdir, bver = "", ""
    missing_tools = [cmd for cmd, _apt, _d in SYS_TOOLS
                     if not (os.path.isfile(os.path.join(bdir, cmd + (".exe" if
                                                                      sys.platform == "win32"
                                                                      else ""))) if bdir
                             else shutil.which(cmd))]
    apt_pkg = SYS_TOOLS[0][1]
    # The files being there is not the same as the programs working: NCBI builds
    # BLAST+ for Windows against the Microsoft C++ runtime, and without it
    # blastn.exe dies on a missing MSVCP140.dll while every file is in place.
    # Reporting that as "everything is fine" is what made this page disagree with
    # "Data and databases", which tries to USE the programs.
    runs, why = (False, "") if missing_tools else blast.works(cfg)
    blast_ok = not missing_tools and runs
    if missing_tools:
        detail = "brak: " + ", ".join(missing_tools)
        fix = Fix("blast", [apt_pkg],
                  hint=("pobierz BLAST+ z serwera NCBI (bez administratora)"
                        + ("" if info.system != "Linux" else f"; albo: sudo apt install {apt_pkg}")))
    elif not runs:
        detail = "pliki są, ale program się nie uruchamia"
        fix = Fix("info", hint=why)
    else:
        detail = f"{bdir} {bver}".strip() if bdir else "w PATH"
        fix = None
    checks.append(Check(
        "tool:blast", "Narzędzia", "BLAST+ — " + ", ".join(c for c, _a, _d in SYS_TOOLS),
        blast_ok, True, detail, fix))

    # ── the source of the sequences: files on disk only ──
    idx = cfg.get("local_index") or ""
    ok = bool(idx) and os.path.isfile(idx)
    det = idx
    if ok:
        try:
            meta = datasets.LocalRefSeq(idx).info()
            det = f"{meta.get('records', '?')} transkryptów · zbudowano {meta.get('built', '?')}"
        except Exception as e:                               # noqa: BLE001
            ok, det = False, f"indeks nieczytelny: {e}"
    checks.append(Check("local_index", "Dane", "Lokalna baza sekwencji RefSeq", ok, True,
                        det or "nie wskazano",
                        None if ok else Fix("data", hint="Pobierz dane lub wskaż folder "
                                            "w „Dane i bazy”")))

    # ── bazy BLAST ──
    db = cfg.get("blast_db") or ""
    ok = datasets.blast_db_exists(db)
    det = db or "nie wskazano"
    if ok and shutil.which("blastdbcmd"):
        inf = datasets.blast_db_info(db)
        if inf is None:
            ok, det = False, "baza nieczytelna dla blastdbcmd"
        else:
            if not datasets.blast_db_has_seqids(db):
                ok, det = False, ("baza bez -parse_seqids (raport pokazałby wewnętrzne "
                                  "numery zamiast NM_) — zbuduj ponownie")
            else:
                det = f"{inf['sequences']:,} sekwencji" if inf.get("sequences") else db
    checks.append(Check("blast_db", "Dane", "Baza BLAST RNA (off-target)", ok, True, det,
                        None if ok else Fix("data", hint="Pobierz i zbuduj w „Dane i bazy”")))
    gdb = cfg.get("genome_db") or ""
    gok = datasets.blast_db_exists(gdb)
    checks.append(Check("genome_db", "Dane", "Baza BLAST genomowa (gDNA, pseudogeny)", gok,
                        False, gdb if gok else "nie wskazano — test gDNA pominięty",
                        None if gok else Fix("data", hint="Opcjonalnie w „Dane i bazy”")))
    return checks


def blocking(checks: List[Check]) -> List[Check]:
    return [c for c in checks if c.required and not c.ok]


# ══════════════════════════════════════════════════════════════════════════════
#  INSTALACJA
# ══════════════════════════════════════════════════════════════════════════════
def in_venv() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def pip_install(packages: List[str], log: Callable[[str], None]) -> bool:
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade"] + packages
    if not in_venv():
        cmd.insert(4, "--user")
        marker = os.path.join(sys.base_prefix if hasattr(sys, "base_prefix") else sys.prefix,
                              "lib", f"python{sys.version_info.major}.{sys.version_info.minor}",
                              "EXTERNALLY-MANAGED")
        if os.path.exists(marker):
            cmd.insert(4, "--break-system-packages")
    return _run_stream(cmd, log)


def sudo_without_password() -> bool:
    if not shutil.which("sudo"):
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return proc.run(["sudo", "-n", "true"], capture_output=True,
                              timeout=10).returncode == 0
    except Exception:                                        # noqa: BLE001
        return False


def apt_install(packages: List[str], password: Optional[str],
                log: Callable[[str], None]) -> bool:
    """apt-get install through sudo. The password is passed only to sudo -S on
    its input and is stored nowhere."""
    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    base = [] if is_root else (["sudo", "-S", "-p", ""] if password is not None else ["sudo", "-n"])
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    for cmd in (base + ["apt-get", "update", "-q"],
                base + ["apt-get", "install", "-y", "-q"] + packages):
        if not _run_stream(cmd, log, stdin_text=(password + "\n") if password else None,
                           env=env):
            return False
    return True


def _run_stream(cmd, log, stdin_text=None, env=None) -> bool:
    shown = " ".join(c for c in cmd if c not in ("-S", "-p", ""))
    log(f"$ {shown}")
    try:
        p = proc.popen(cmd, stdin=subprocess.PIPE if stdin_text else None,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env=env, bufsize=1)
    except FileNotFoundError as e:
        log(f"Nie można uruchomić: {e}")
        return False
    if stdin_text:
        p.stdin.write(stdin_text)
        p.stdin.close()
    for line in p.stdout:
        log(line.rstrip())
    p.wait()
    log(f"→ kod wyjścia {p.returncode}")
    return p.returncode == 0


def open_path(path: str) -> None:
    """Otwiera plik/folder w programie systemowym (Windows, WSL -> Windows, Linux)."""
    import webbrowser
    path = os.path.abspath(path)
    if platform.system() == "Windows":
        os.startfile(path)                                   # noqa: S606
        return
    if is_wsl():
        if shutil.which("wslview"):
            proc.popen(["wslview", path])
            return
        if shutil.which("explorer.exe") and shutil.which("wslpath"):
            win = proc.run(["wslpath", "-w", path], capture_output=True,
                                 text=True).stdout.strip()
            proc.popen(["explorer.exe", win])
            return
    if platform.system() == "Darwin":
        proc.popen(["open", path])
        return
    if shutil.which("xdg-open"):
        proc.popen(["xdg-open", path])
        return
    webbrowser.open("file://" + path)
