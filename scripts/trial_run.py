"""Throwaway trial of S83.10 on GitHub: totals only in the log, answers in answers.json.

Usage:
    python scripts/trial_run.py E4B 0 1 3
"""
import contextlib, json, os, sys, time
from pathlib import Path
sys.path[:0] = ["src", "scripts"]
import try_place_ai as t
size, part, parts, limit = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
t.use_own_certificates()
config = t.load_config()
ids = json.loads(Path("scripts/trial_ids.json").read_text())
ids = (ids[:limit] if limit else ids)[part::parts]
conn = t.turso_db.connect(config, target="prod")
rows = {j["id"]: j for j in t.db.jobs_to_check(conn, "colombiana")}
conn.close()
ads = [rows[i] for i in ids if i in rows]
s = next(x for x in config["place_ai"]["services"] if x["name"] == "github_machine")
s["model"] = f"gemma-4-{size}-it-Q4_K_M"
s["model_url"] = f"https://huggingface.co/unsloth/gemma-4-{size}-it-GGUF/resolve/main/{s['model']}.gguf"
start = time.monotonic()
address = t.ask.__globals__["local_ai"].address(s)
print(f"{size}: downloaded and ready in {time.monotonic() - start:.0f} s")
with open("details.txt", "w", encoding="utf-8") as f, contextlib.redirect_stdout(f):
    done = t.ask_missing(ads, s, config, Path("answers.json"))
    if part == 0:   # a wrong Cloudflare token: the next service answers
        config["cloudflare"]["api_token"] = "wrong"
        answer = t.ask(ads[0], config, {})
given = json.loads(Path("answers.json").read_text(encoding="utf-8")).get(s["model"], {}) if Path("answers.json").exists() else {}
sec = sorted(a["seconds"] for a in given.values())
print(f"{len(ads)} ads, {len(given)} answered, {sum(a['towns'] is None for a in given.values())} unreadable")
if sec: print(f"seconds per ad: median {sec[len(sec)//2]}, longest {sec[-1]}")
if part == 0: print(f"wrong Cloudflare token: answered by {answer.service}")
