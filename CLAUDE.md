# Job Search CLI — Claude Instructions

## What this project is
A personal Python CLI tool to find and track job opportunities for Steeve Ghallab.
It covers two distinct tracks: passive discovery (job postings) and active outreach (direct contact).

---

## Profile context

**Target roles:** Product Operations, Agile Coach, Scrum Master, RTE, Delivery Manager, Process Improvement
**Key tools/skills:** Jira, EazyBI, SAFe, Scrum, OKR, Kanban, GxP regulated environments
**Location:** Barcelona, Spain — or remote from Spain (willing to travel)
**Languages:** English, French, Spanish (search in all three)
**Salary filter:** €50,000/year minimum (employee) / €70,000/year minimum (independent)
**CV:** stored in `config/cv_versions/` — track which version was sent per application

---

## Architecture

### Two tracks — keep them separated in code and DB

| Track | Trigger | Pipeline |
|---|---|---|
| **Passive** | Job posting found (automated or manual) | Saved → Applied → Interview → Offer → Rejected |
| **Active** | Steeve targets a company/person directly | Target → Outreach sent → Reply received → Meeting → Opportunity |

### Folder structure
```
job-search/
├── CLAUDE.md                        # This file
├── .gitignore
├── config/
│   ├── config.yaml                  # Real config — NOT in git (API keys, email credentials)
│   ├── config.example.yaml          # Template — in git (no real values)
│   └── cv_versions/                 # CV files — in git (private repo)
├── data/
│   └── jobsearch.db                 # SQLite DB — NOT in git (binary + personal data)
├── src/
│   ├── cli.py                       # Main CLI entry point (Click)
│   ├── discovery/                   # Job discovery (Adzuna, scrapers, remote-es)
│   ├── tracker/                     # Job and contact CRUD, pipeline management
│   ├── outreach/                    # Email sending + LinkedIn draft + logging
│   ├── notifications/               # Email alert when new jobs found
│   ├── reminders/                   # Follow-up reminder checker
│   └── export/                      # CSV export
├── templates/                       # Outreach message templates (EN, FR, ES)
└── requirements.txt
```

### Database — 4 tables
- **jobs** — title, company, URL, location, remote, salary, source, track (passive/active), status, language, notes, date_found, date_applied, cv_version_used, follow_up_date
- **pipeline_history** — job_id, from_status, to_status, date, notes
- **contacts** — name, company, role, email, linkedin_url, outreach_status, job_id, notes
- **outreach_log** — contact_id, job_id, channel (email/linkedin), date_sent, date_replied, message_used, notes

### CLI commands
```
job search                        # Pull new jobs from all sources
job list                          # List jobs (filter by status, track, date)
job view <id>                     # Full job detail
job update <id>                   # Change status, notes, CV version
job timeline <contact_id>         # Full interaction history for a contact
job contact add                   # Add a contact
job contact list                  # List contacts + outreach status
job log-reply <contact_id>        # Manually log a received reply
job outreach email <contact_id>   # Write + send email + auto-log
job outreach linkedin <contact_id># Generate draft + open browser + confirm + log
job reminders                     # Show follow-ups due today
job export                        # Export pipeline + contacts to CSV
```

### Data sources
- **Adzuna API** (free tier, ~1,000 calls/month) — primary job board
- **remote-es/remotes** (GitHub) — curated list of remote-friendly companies with Spanish contracts
- **Company career pages** — direct scraping of target companies
- **Wellfound** — Barcelona startups
- **BcnEng Slack #hiring** — Barcelona tech community

### Tech stack
- Language: Python
- CLI: Click
- Database: SQLite + SQLAlchemy
- Email: Gmail SMTP
- Scheduling (auto search + alerts): Windows Task Scheduler
- Config: YAML (`config/config.yaml`)
- Version control: Git + GitHub (private repo)

---

## Standing rules for Claude

1. **Always update this CLAUDE.md** when architecture, features, or CLI commands change
2. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
3. **Always update `config/config.example.yaml`** when new config keys are added
4. **Never build a feature without confirming the approach first** — propose, confirm, then implement
5. **Keep Passive and Active tracks separated** — in the DB (track column), in CLI output, and in logic
6. **Dates matter** — always log date_sent and date_replied on all outreach; log date per pipeline stage in pipeline_history
7. **Never commit to git:** `config/config.yaml`, `data/jobsearch.db`
8. **Reply logging is manual for now** — user logs replies via `job log-reply`, no Gmail inbox monitoring yet
