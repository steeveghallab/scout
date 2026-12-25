"""src/certificates.py: Scout reads a certificate file of its own, complete, that no other project writes."""
import os
import ssl
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

# The text of the scripts is read, they are not run.
pytestmark = pytest.mark.reads_no("docs/backlog")

# What a source's process does: which file requests and curl_cffi check with, and how many certificates it holds.
READER = """
import ssl, sys
from pathlib import Path
from certificates import use_own_certificates
use_own_certificates(Path(sys.argv[1]))
import requests
from curl_cffi import requests as curl
used = requests.Session().merge_environment_settings("https://example.com", {}, None, None, None)["verify"]
assert curl.Session().verify == used
print(used, len(ssl.create_default_context(cafile=used).get_ca_certs()))
"""


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has a certificate file of its own")
def test_processes_started_together_read_a_complete_certificate_file_while_the_shared_one_is_written(tmp_path):
    shared = tmp_path / ".certifi" / "cacert.pem"     # LOCALAPPDATA/.certifi: the file every project shares
    shared.parent.mkdir()
    own = tmp_path / "own"
    env = {**os.environ, "LOCALAPPDATA": str(tmp_path), "PYTHONPATH": str(ROOT / "src")}
    readers = [subprocess.Popen([sys.executable, "-c", READER, str(own)], env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(8)]
    while any(r.poll() is None for r in readers):
        try:
            shared.write_text("-----BEGIN CERTIFICATE-----\nhalf")
        except PermissionError:
            pass
        time.sleep(0.01)
    results = [r.communicate() for r in readers]
    assert [r.returncode for r in readers] == [0] * 8, [err for _, err in results]
    files = list(own.iterdir())
    assert len(files) == 1
    complete = len(ssl.create_default_context(cafile=str(files[0])).get_ca_certs())
    assert complete > 100
    assert {out.strip() for out, _ in results} == {f"{files[0]} {complete}"}


@pytest.mark.parametrize("script", ["run_jobs", "run_companies", "check_source_facts", "pre_push_check"])
def test_a_script_that_sends_requests_uses_scouts_certificates(script):
    assert "    use_own_certificates()\n" in (ROOT / f"scripts/{script}.py").read_text(encoding="utf-8")
