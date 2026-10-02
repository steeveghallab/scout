"""run_jobs.py runs each source in its own process: stub processes, no network."""
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


def task(tmp_path, name, code, needs_browser=False, group=None, position=1):
    return rj.SourceTask(name, position, [sys.executable, "-c", code], tmp_path / f"{name}.json",
                         tmp_path / f"{name}.log", needs_browser, group)


def alive(pid: int, wait_seconds: float = 10) -> bool:
    """True when the process still runs after `wait_seconds`: a killed process can take a moment to
    disappear (Windows ends it after taskkill returns; Unix keeps it as a zombie until reaped)."""
    deadline = time.monotonic() + wait_seconds
    while True:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                                 capture_output=True, text=True).stdout
            running = str(pid) in out.split()
        else:
            state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                                   capture_output=True, text=True).stdout.strip()
            running = bool(state) and not state.startswith("Z")
        if not running or time.monotonic() > deadline:
            return running
        time.sleep(0.2)


def run(tasks, max_concurrent=3, max_seconds=30):
    finished = {}
    rj.run_parallel(tasks, max_concurrent, max_seconds, lambda t: None,
                    lambda t, timed_out, s: finished.__setitem__(t.name, (timed_out, t.proc.returncode)))
    return finished


def test_fast_slow_and_crashing_sources(tmp_path):
    child_pid_file = tmp_path / "child.pid"
    slow = ("import subprocess, sys, time; "
            "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
            f"open(r'{child_pid_file}', 'w').write(str(c.pid)); time.sleep(60)")
    tasks = [task(tmp_path, "fast", "print('hello from fast')"),
             task(tmp_path, "slow", slow),
             task(tmp_path, "crash", "import sys; sys.exit(3)")]
    started = time.monotonic()
    finished = run(tasks, max_seconds=3)
    assert time.monotonic() - started < 30
    assert finished["fast"] == (False, 0)
    assert finished["crash"] == (False, 3)
    assert finished["slow"][0] is True
    # the timed-out source and the process it started are both gone
    assert not alive(tasks[1].proc.pid)
    assert not alive(int(child_pid_file.read_text()))
    assert "hello from fast" in (tmp_path / "fast.log").read_text(encoding="utf-8")


def test_limits_on_what_runs_at_the_same_time(tmp_path):
    running, seen = [], []

    def on_start(t):
        running.append(t)
        seen.append((len(running), sum(x.needs_browser for x in running),
                     len([x.group for x in running if x.group]) - len({x.group for x in running if x.group})))

    def on_finish(t, timed_out, s):
        running.remove(t)

    code = "import time; time.sleep(0.6)"
    tasks = [task(tmp_path, f"b{i}", code, needs_browser=True) for i in range(3)]
    tasks += [task(tmp_path, f"indeed_{c}", code, group="indeed") for c in "ab"]
    tasks += [task(tmp_path, f"plain{i}", code) for i in range(4)]
    rj.run_parallel(tasks, 3, 30, on_start, on_finish, poll_seconds=0.05)
    assert len(seen) == 9
    assert max(n for n, _, _ in seen) == 3          # 3 at once, never more
    assert all(b <= 1 for _, b, _ in seen)          # one browser source at a time
    assert all(dup == 0 for _, _, dup in seen)      # never two of the same site


def test_sequential_runs_one_at_a_time(tmp_path):
    running, most = [], [0]

    def on_start(t):
        running.append(t)
        most[0] = max(most[0], len(running))

    tasks = [task(tmp_path, f"s{i}", "import time; time.sleep(0.2)") for i in range(3)]
    rj.run_parallel(tasks, 1, 30, on_start, lambda t, to, s: running.remove(t), poll_seconds=0.05)
    assert most[0] == 1


def test_stopping_the_run_kills_what_is_still_running(tmp_path):
    tasks = [task(tmp_path, "long", "import time; time.sleep(60)"),
             task(tmp_path, "quick", "pass")]

    def on_finish(t, timed_out, s):
        raise KeyboardInterrupt   # the user presses Ctrl+C while "long" is still running

    try:
        rj.run_parallel(tasks, 3, 60, lambda t: None, on_finish, poll_seconds=0.05)
        assert False, "should have stopped"
    except KeyboardInterrupt:
        pass
    assert not alive(tasks[0].proc.pid)


class _Stub:
    def __init__(self, config):
        self.fetch_completed = False
        self.spend_events = []

    def _cache_path(self):
        return Path("nowhere-never-created.json")

    def run(self, profile):
        self.fetch_completed = True
        self.spend_events = [{"service": "apify", "cost_usd": 0.1}]
        return [{"title": "Ops analyst", "since": str(self.since_date)}]


class _Broken(_Stub):
    def run(self, profile):
        raise RuntimeError("site changed")


class _CannotStart:
    def __init__(self, config):
        raise ValueError("no key")


def worker_result(tmp_path, monkeypatch, cls):
    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, cls))
    path = tmp_path / "result.json"
    rj.run_worker("stub", {}, {"_name": "SG"}, "2026-09-28", False, path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_worker_hands_back_jobs_and_run_outcome(tmp_path, monkeypatch):
    result = worker_result(tmp_path, monkeypatch, _Stub)
    assert result["error"] is None
    assert result["jobs"] == [{"title": "Ops analyst", "since": "2026-09-28"}]
    assert result["fetch_completed"] is True
    assert result["spend_events"] == [{"service": "apify", "cost_usd": 0.1}]


def test_worker_reports_a_failing_source(tmp_path, monkeypatch):
    assert worker_result(tmp_path, monkeypatch, _Broken)["error"] == "site changed"
    assert worker_result(tmp_path, monkeypatch, _CannotStart)["error"] == "failed to instantiate -- no key"
