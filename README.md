# Scout

Personal Python tool for a job search: job postings and companies to target.

## New laptop

Needs Python 3.11+ and Git.

```bash
pip install -r requirements-dev.txt                    # Scout + pytest
python -m playwright install chromium                  # the browser of the sources that need one
copy config\secrets.example.yaml config\secrets.yaml   # then fill it in (instructions inside)
pip install pre-commit && python -m pre_commit install          # secrets and push-check hooks
```

## Daily use

`python scripts/daily.py --profile <name>`. Every script says how to use it in its docstring.

If results look wrong: stop, don't re-run, ask Claude.
