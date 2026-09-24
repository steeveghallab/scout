# E25 — Meaning-based matching (optional)

## Goal

Add a meaning-based similarity score next to E19's keyword score, so relevant jobs worded
differently from the keywords (or written in French/Spanish) still rank high. **Only start this if
the user reports that E19's ranking misses relevant jobs.** Everything runs locally — job data must
never be sent to an external API.

Not in scope: changing what is fetched; replacing the E19 keyword score (this adds to it).

## Setup steps

- Requires E19 (relevance score) to be done.
- Before installing anything, check and tell the user: download size of `sentence-transformers`
  plus PyTorch and of the chosen model (from PyPI and the model card), and ask whether their work
  laptop allows installing it.
- Pick a multilingual model that covers English, French and Spanish; show the user its model card
  (languages, size, licence) and wait for approval.
- DB changes on `main`; viewer changes on `dev/job-viewer` after `git rebase main`. Never stage the
  user's uncommitted `data/raw_jobs/` files.

## Exact behaviour

1. **Profile text** — ask the user to write 3–5 sentences describing the roles they want; store it
   in the profile's `relevance` block in `config.yaml`.
2. **Embeddings** — embed the profile text and each job (title + first ~2,000 characters of
   description). Cache job embeddings by `dedup_hash` so only new jobs are embedded each run.
3. **Semantic score** — cosine similarity → `semantic_score` column; combined score = both scores
   normalised and merged (weighted sum or Reciprocal Rank Fusion). Weights are named constants.
4. Viewer shows the combined score; matched keywords stay visible so the ranking stays explainable.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Local model only. No job text leaves the machine.
- Test on a DB copy (root CLAUDE.md rule 16).

## Reference data

- Research summary (2026-09-24): keyword/BM25 matching catches exact terms (Jira, SAFe) but misses
  paraphrases; embeddings catch meaning but can miss exact rare terms; the recommended approach is
  a hybrid of both.

## Output format

`jobs` table gains `semantic_score REAL` (and an embeddings cache file or table).

## What NOT to build

- No external AI API calls, no GPU requirement, no fine-tuning.

## Test

- Show the user 20 jobs that rank much higher with the combined score than with keywords alone,
  and 20 that drop — they judge whether it's better.
- `pytest tests/`.

## Standing rules

- Update: root `CLAUDE.md` ("Database", "Tech stack"), `requirements.txt`, `README.md`; add this
  session to `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/build_jobs_db.py
```
