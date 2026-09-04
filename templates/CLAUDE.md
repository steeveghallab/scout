# templates — Outreach Message Templates

## Structure

```
templates/
├── en/    # English templates
├── fr/    # French templates
└── es/    # Spanish templates
```

## File naming

`<type>_<variant>.j2` — examples:
- `email_initial.j2` — first email outreach
- `email_followup.j2` — follow-up after no reply
- `linkedin_initial.j2` — first LinkedIn message
- `linkedin_followup.j2` — follow-up on LinkedIn

Each language folder has the same set of template files. Always create all three language versions when adding a new template.

## Jinja2 rules

- All templates use **StrictUndefined** — every variable must be passed or the render fails.
- Never use default values inside templates (e.g. `{{ name | default('') }}`) — if a variable is missing, it should fail loudly, not silently.
- Keep templates short: email < 200 words, LinkedIn message < 300 characters.

## Required variables (minimum for every template)

```
{{ contact_name }}       # Contact's first name
{{ contact_role }}       # Their job title
{{ company_name }}       # Company name
{{ sender_name }}        # Sender's full name (from config)
{{ profile_summary }}    # One-line pitch from profile config
{{ cv_version }}         # CV version being referenced (if applicable)
```

## Adding a new template

1. Create the `.j2` file in `en/`, `fr/`, and `es/`.
2. Document the required variables at the top of the file as a Jinja2 comment: `{# Required: contact_name, company_name, ... #}`
3. Test with `scout outreach email <id> --test` before using for real.
