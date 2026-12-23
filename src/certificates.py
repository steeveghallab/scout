"""The certificate file Scout's requests are checked with on Windows: certifi's certificates and those Windows trusts
(a company proxy's included), in `cache/certificates/`, a folder only Scout writes. A file is named after its content
and appears complete, so no process reads one half written. Elsewhere certifi's own file is used."""

import hashlib
import os
import ssl
import sys
from pathlib import Path

import certifi

CERTIFICATES_DIR = Path(__file__).parent.parent / "cache" / "certificates"
STORES = ("CA", "ROOT")                                  # the Windows stores of trusted authorities
SERVER_AUTH = ssl.Purpose.SERVER_AUTH.oid
ENV_NAMES = ("REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")     # read by requests, and by curl_cffi (JobSpy)


def _windows_certificates() -> list[str]:
    """The certificates Windows trusts to identify a website, as PEM text, always in the same order."""
    found = {der for store in STORES for der, encoding, trust in ssl.enum_certificates(store)
             if encoding == "x509_asn" and (trust is True or SERVER_AUTH in trust)}
    return [ssl.DER_cert_to_PEM_cert(der) for der in sorted(found)]


def use_own_certificates(folder: Path = CERTIFICATES_DIR) -> Path | None:
    """On Windows: write Scout's certificate file in `folder` when it is not there yet, and have every request of this
    process and of the ones it starts use it. Returns the file; None elsewhere. Called before the first request."""
    if sys.platform != "win32":
        return None
    # certifi's own file, not certifi.where(): another package can make it answer with a file other projects write
    text = "\n".join([(Path(certifi.__file__).parent / "cacert.pem").read_text(encoding="utf-8"),
                      *_windows_certificates()])
    path = folder / f"cacert-{hashlib.sha256(text.encode()).hexdigest()[:16]}.pem"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(text, encoding="utf-8")
        try:
            tmp.replace(path)
        except PermissionError:      # another process wrote the same file first and it is being read
            tmp.unlink()
            if not path.exists():
                raise
    for name in ENV_NAMES:
        os.environ[name] = str(path)
    return path
