# Scout

Personal Python tool for a job search: job postings and companies to target.

## New laptop

Needs Python 3.11+ and Git.

```bash
pip install -r requirements-dev.txt                    # Scout + pytest
copy config\secrets.example.yaml config\secrets.yaml   # then fill it in (instructions inside)
pip install pre-commit && pre-commit install           # secrets + database-dump hooks
python scripts/db_restore.py                           # build data/scout.db from the dump
```

## Daily use

`python scripts/daily.py --profile <name>`. Every script says how to use it in its docstring.

If results look wrong: stop, don't re-run, ask Claude.
