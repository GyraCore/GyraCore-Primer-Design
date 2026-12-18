# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/system/net.py — secure HTTPS connections even behind a program
that intercepts HTTPS traffic (an antivirus with HTTPS scanning, a university or
company network).

Such a program substitutes its own certificate, which Windows (and the browsers)
trust but Python and Linux in WSL do not — hence the error
"CERTIFICATE_VERIFY_FAILED: self-signed certificate in certificate chain". The
solution (without turning certificate checking off):

* Windows: verification as in a browser — the Windows certificate store (the
  truststore package; without it — the certificates exported from Windows);
* Windows: the program exports the system's trusted certificates to a PEM file
  and trusts them alongside Python's own;
* when the intercepting program's certificate is not in Windows (or Python
  cannot see it): the user may — deliberately, after looking at the issuer name
  and the SHA-256 fingerprint — add THAT ONE certificate to the ones trusted in
  GyraCore (the file trusted_by_user.pem). The connections are still fully
  verified.
"""

import base64
import hashlib
import os
import re
import shutil
import socket
import ssl
import subprocess

from gyracore_primer.system import proc
import sys
import tempfile
from typing import Dict, List, Optional, Union

IS_WIN = sys.platform == "win32"
CA_NAME = "windows_trusted_roots.pem"
USER_CA_NAME = "trusted_by_user.pem"          # certificates added by the user
TEST_HOST = "api.ncbi.nlm.nih.gov"
_INSTALLED = {"done": False, "how": ""}


def export_windows_roots(path: str) -> int:
    """The trusted Windows certificates (Root and CA, user and machine) -> PEM.
    Returns the number of certificates (0 outside Windows or on an error)."""
    if not IS_WIN:
        return 0
    der = set()
    for store in ("ROOT", "CA"):
        try:
            for cert, enc, _trust in ssl.enum_certificates(store):
                if enc == "x509_asn":
                    der.add(bytes(cert))
        except (OSError, AttributeError):
            pass
    # PowerShell also sees the machine stores and group policy (university/company
    # certificates)
    ps = ("Get-ChildItem Cert:\\CurrentUser\\Root,Cert:\\LocalMachine\\Root,"
          "Cert:\\CurrentUser\\CA,Cert:\\LocalMachine\\CA -ErrorAction SilentlyContinue | "
          "ForEach-Object { [Convert]::ToBase64String($_.RawData) }")
    try:
        out = proc.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                             capture_output=True, text=True, timeout=60,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for line in out.stdout.splitlines():
            line = line.strip()
            if line:
                try:
                    der.add(base64.b64decode(line))
                except ValueError:
                    pass
    except (OSError, subprocess.SubprocessError):
        pass
    if not der:
        return 0
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="ascii") as fh:
            for d in sorted(der):
                fh.write(ssl.DER_cert_to_PEM_cert(d))
    except OSError:
        return 0
    return len(der)


def _reset_opener() -> None:
    """urllib remembers the HTTPS context from the first connection — after the
    trusted certificates change we build it anew."""
    try:
        import urllib.request
        urllib.request.install_opener(None)
    except Exception:                                        # noqa: BLE001
        pass


def _files(ca_files) -> List[str]:
    if isinstance(ca_files, str):
        ca_files = [ca_files]
    return [f for f in (ca_files or [])
            if f and os.path.isfile(f) and os.path.getsize(f) > 0]


def public_bundle() -> Optional[str]:
    """The list of public certificate authorities (Mozilla, the certifi package),
    when it is there. Windows fetches root certificates only "on demand" (when a
    browser needs them), so Python may not yet see e.g. the NCBI certificate."""
    try:
        import certifi
        path = certifi.where()
        return path if os.path.isfile(path) else None
    except Exception:                                        # noqa: BLE001
        return None


_PUBLIC_FP: Dict[str, set] = {}


def is_public_ca(der: bytes) -> bool:
    """Whether a certificate is on a public trusted list (certifi or the Linux
    system store) — if so, the connection is NOT being intercepted."""
    fp = hashlib.sha256(der).hexdigest()
    srcs = [p for p in (public_bundle(), "/etc/ssl/certs/ca-certificates.crt",
                        "/etc/pki/tls/certs/ca-bundle.crt") if p and os.path.isfile(p)]
    for src in srcs:
        if src not in _PUBLIC_FP:
            try:
                with open(src, encoding="ascii", errors="ignore") as fh:
                    pems = re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----",
                                      fh.read(), re.S)
                _PUBLIC_FP[src] = {hashlib.sha256(ssl.PEM_cert_to_DER_cert(p)).hexdigest()
                                   for p in pems}
            except (OSError, ValueError):
                _PUBLIC_FP[src] = set()
        if fp in _PUBLIC_FP[src]:
            return True
    return False


def install(ca_files: Union[str, List[str], None] = None) -> str:
    """Sets the default HTTPS context for the whole program (urllib, downloading
    data from NCBI and Ensembl). ca_files — extra PEM files (certificates
    exported from Windows, certificates added by the user). Returns a
    description of the method used."""
    files = _files(ca_files)
    user = [f for f in files if os.path.basename(f) == USER_CA_NAME]
    pub = public_bundle() if IS_WIN else None
    if pub:
        files.append(pub)
    if IS_WIN and not user:
        try:
            import truststore
            truststore.inject_into_ssl()
            _reset_opener()
            _INSTALLED.update(done=True, how="truststore (Windows)")
            return _INSTALLED["how"]
        except Exception:                                    # noqa: BLE001
            pass
    if IS_WIN and user and _INSTALLED["how"].startswith("truststore"):
        try:                                     # a user certificate: an OpenSSL context
            import truststore
            truststore.extract_from_ssl()
        except Exception:                                    # noqa: BLE001
            pass
    if not files:
        ssl._create_default_https_context = ssl.create_default_context   # noqa: SLF001
        _reset_opener()
        _INSTALLED.update(done=True, how="system")
        return "system"
    cache = {}

    def ctx_factory(*_a, **_k):
        ctx = cache.get("ctx")
        if ctx is None:
            # Windows: create_default_context also loads the Windows certificate store
            ctx = ssl.create_default_context()
            for f in files:
                try:
                    ctx.load_verify_locations(cafile=f)
                except (OSError, ssl.SSLError):
                    _load_one_by_one(ctx, f)
            if user and hasattr(ssl, "VERIFY_X509_PARTIAL_CHAIN"):
                # a trusted intermediate certificate (not a root one) also ends the chain
                ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
            if user and hasattr(ssl, "VERIFY_X509_STRICT"):
                # Python ≥ 3.13 rejects CA certificates without the
                # "key usage" extension by default — the certificates of some antivirus
                # programs and company networks are like that. The trust (signature,
                # validity, server name) is still checked in full, as in Python ≤ 3.12
                # and in the browsers.
                ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
            cache["ctx"] = ctx
        return ctx
    ssl._create_default_https_context = ctx_factory          # noqa: SLF001
    _reset_opener()
    _INSTALLED.update(done=True, how="system + " + ", ".join(os.path.basename(f)
                                                             for f in files))
    return _INSTALLED["how"]


def _load_one_by_one(ctx, path: str) -> None:
    """A PEM file with a certificate OpenSSL will not accept does not block the
    others — every certificate is loaded separately."""
    try:
        with open(path, encoding="ascii", errors="ignore") as fh:
            pems = re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----",
                              fh.read(), re.S)
    except OSError:
        return
    for pem in pems:
        try:
            ctx.load_verify_locations(cadata=pem)
        except (ssl.SSLError, ValueError):
            pass


# ══════════════════════════════════════════════════════════════════════════════
#  THE INTERCEPTING PROGRAM'S CERTIFICATE — reading it and trusting it knowingly
# ══════════════════════════════════════════════════════════════════════════════
def inspect_context() -> ssl.SSLContext:
    """A TLS connection made to LOOK at the certificate the other side presents.

    It cannot verify that certificate - that is the point: the program shows
    what it found and lets the user decide. The protocol version is a different
    matter. A bare SSLContext also offers TLS 1.0 and 1.1, which are broken, and
    refusing them weakens nothing here. The default differs between Python
    versions and builds, so this says it itself instead of relying on one
    (CodeQL py/insecure-protocol).
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def fetch_chain(host: str = TEST_HOST, port: int = 443, timeout: float = 10.0) -> List[bytes]:
    """The certificates the server (or an intercepting program) presents on a
    connection — to SHOW to the user. The connection serves only to read the
    certificates: nothing is sent or downloaded, and the program's normal
    connections are still fully verified. Returns a list of DER (from the
    leaf)."""
    # 1) Python ≥ 3.13: the full chain straight from TLS
    try:
        ctx = inspect_context()
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as tls:
                if hasattr(tls, "get_unverified_chain"):
                    chain = [c if isinstance(c, bytes) else c.public_bytes()
                             for c in (tls.get_unverified_chain() or [])]
                    if chain:
                        return chain
                leaf = tls.getpeercert(binary_form=True)
    except (OSError, ssl.SSLError, AttributeError):
        leaf = None
    # 2) openssl s_client (Linux/WSL, Git for Windows)
    exe = shutil.which("openssl")
    if exe:
        try:
            out = proc.run([exe, "s_client", "-connect", f"{host}:{port}",
                                  "-servername", host, "-showcerts"], input="",
                                 capture_output=True, text=True, timeout=timeout + 5,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            pems = re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----",
                              out.stdout, re.S)
            chain = [ssl.PEM_cert_to_DER_cert(p) for p in pems]
            if chain:
                return chain
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return [leaf] if leaf else []


_RDN = {"commonName": "CN", "organizationName": "O", "organizationalUnitName": "OU",
        "countryName": "C"}


def _name(seq) -> str:
    return ", ".join(f"{_RDN[k]}={v}" for rdn in seq or () for k, v in rdn if k in _RDN)


def describe(der: bytes) -> Dict[str, str]:
    """The issuer, the subject, the validity and the SHA-256 fingerprint of a
    certificate (DER)."""
    fp = hashlib.sha256(der).hexdigest().upper()
    info = {"sha256": ":".join(fp[i:i + 2] for i in range(0, len(fp), 2)),
            "subject": "", "issuer": "", "not_after": "", "self_signed": False}
    fd, path = tempfile.mkstemp(suffix=".pem")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as fh:
            fh.write(ssl.DER_cert_to_PEM_cert(der))
        d = ssl._ssl._test_decode_cert(path)                  # noqa: SLF001
        info.update(subject=_name(d.get("subject")), issuer=_name(d.get("issuer")),
                    not_after=d.get("notAfter", ""),
                    self_signed=d.get("subject") == d.get("issuer"))
    except Exception:                                        # noqa: BLE001
        pass
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    return info


def pick_root(chain: List[bytes]) -> Optional[bytes]:
    """The certificate to trust: the self-signed (root) one from the chain and,
    when there is none, the highest one presented (the issuer of the rest)."""
    if not chain:
        return None
    for der in reversed(chain):
        if describe(der)["self_signed"]:
            return der
    return chain[-1] if len(chain) > 1 else None


def trusted_by_user(path: str) -> List[Dict[str, str]]:
    try:
        with open(path, encoding="ascii", errors="ignore") as fh:
            pems = re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----",
                              fh.read(), re.S)
    except OSError:
        return []
    return [describe(ssl.PEM_cert_to_DER_cert(p)) for p in pems]


def trust(der: bytes, path: str) -> bool:
    """Appends a certificate to the user's trusted file (no duplicates)."""
    fp = describe(der)["sha256"]
    if any(c["sha256"] == fp for c in trusted_by_user(path)):
        return True
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="ascii") as fh:
            fh.write(ssl.DER_cert_to_PEM_cert(der))
        return True
    except OSError:
        return False


def is_cert_error(err) -> bool:
    return "CERTIFICATE_VERIFY_FAILED" in str(err) or isinstance(err, ssl.SSLCertVerificationError)


CERT_HELP_PL = ("Połączenie HTTPS jest przechwytywane przez inny program (np. antywirus ze "
                "skanowaniem HTTPS albo sieć uczelni/firmy), który podstawia własny certyfikat. "
                "Program ufa certyfikatom zaufanym przez Windows — jeśli błąd się powtarza, "
                "zainstaluj pakiet truststore (strona „Środowisko”) albo poproś administratora "
                "o dodanie certyfikatu do zaufanych w Windows. Sprawdzanie certyfikatów nie jest "
                "wyłączane — to chroni pobierane dane.")
