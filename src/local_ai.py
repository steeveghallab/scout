"""The small AI that runs on the GitHub machine itself, with no account and no daily limit: llama.cpp's server
(https://github.com/ggml-org/llama.cpp/tree/master/tools/server), which answers in the same form as the online services.

The first question of a run downloads its program and its models (`program_url`, `model_url` of the service in `place_ai`
of config/settings.yaml) into cache/local_ai/ and starts one server per model; they stop with the run."""

import atexit
import os
import subprocess
import tarfile
import threading
import time
from pathlib import Path

import requests

_FOLDER = Path(__file__).parent.parent / "cache/local_ai"
ONLY_THERE = "runs only on the GitHub machine"
_FIRST_PORT = 8093    # each model started takes the next one
_lock = threading.Lock()
_started: dict[str, str | Exception] = {}   # model -> its address, or why it did not start


def _download(url: str, timeout: int) -> Path:
    file = _FOLDER / url.rsplit("/", 1)[-1]
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        part = file.with_name(file.name + ".part")
        with requests.get(url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            with part.open("wb") as f:
                for chunk in resp.iter_content(1 << 20):
                    f.write(chunk)
        part.replace(file)      # a download cut short is never taken for the whole file
    return file


def _unpacked(archive: Path) -> Path:
    """The server's program, unpacked once: a program that runs cannot be overwritten."""
    folder = archive.with_name(archive.name.removesuffix(".tar.gz"))
    if not folder.exists():
        part = folder.with_name(folder.name + ".part")
        with tarfile.open(archive) as tar:
            tar.extractall(part, filter="data")
        part.replace(folder)
    return next(folder.rglob("llama-server"))


def _start(service: dict) -> str:
    """Downloads what is missing, starts the server and returns its address once it is ready."""
    program = _download(service["program_url"], service["timeout_seconds"])
    model = _download(service["model_url"], service["timeout_seconds"])
    server = _unpacked(program)
    port = _FIRST_PORT + len(_started)
    address = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [str(server), "--model", str(model), "--host", "127.0.0.1", "--port", str(port),
         "--ctx-size", str(service["context_tokens"]), "--parallel", "1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    atexit.register(process.kill)
    end = time.monotonic() + service["start_seconds"]
    while time.monotonic() < end and process.poll() is None:
        try:
            if requests.get(f"{address}/health", timeout=service["ready_check_seconds"]).ok:
                return address
        except requests.RequestException:
            pass
        time.sleep(service["ready_check_seconds"])
    process.kill()
    raise RuntimeError("the small AI does not start")


def runs_here() -> bool:
    return bool(os.environ.get("GITHUB_ACTIONS"))


def address(service: dict) -> str:
    """The address of the small AI, started when it is not yet; raises RuntimeError when it cannot run. One that did not
    start is not tried again in the same run."""
    if not runs_here():
        raise RuntimeError(ONLY_THERE)
    with _lock:
        if service["model"] not in _started:
            try:
                _started[service["model"]] = _start(service)
            except (OSError, RuntimeError, StopIteration, tarfile.TarError) as e:   # requests' errors are OSError
                _started[service["model"]] = e
        found = _started[service["model"]]
    if isinstance(found, Exception):
        raise RuntimeError(f"{type(found).__name__} {found}")
    return found
