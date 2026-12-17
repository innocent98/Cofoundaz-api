# Legal slice 3, L3-A: contract template catalogue (API)

## What shipped
The contract template catalogue (PRD 13.2): the legal templates are Markdown files, six new drafts
exist behind a flag, and `GET /api/v1/legal/templates` and `/{key}` serve them. Branch
`feature/legal-s3-templates`. No migration.

## Why
The four legal drafts were Python constants that only a developer could edit, with no check for
undeclared placeholders, and there was no Legal templates API (gap rows 27, 28, 30, 32, 48, 49).
Design: FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md`, D-LEG-19..21 and 29.

## How
- **One engine (D-LEG-19).** `content/legal_templates/<key>.md` loads into the existing
  `DOCUMENT_TEMPLATES` registry, so Documents generate, export and disclaimers work unchanged.
- **Loader.** `app/services/documents/legal_templates.py` lists every problem at once and runs at
  import, so a bad file fails CI and the boot. Rules: known group, kind, jurisdiction and field
  source; every `{{placeholder}}` has a field and every field is used; no duplicate keys or fields;
  no unknown front-matter; `reviewed` needs `reviewed_by` and `reviewed_on`; no em or en dashes.
- **The gate (D-LEG-20).** `LEGAL_DRAFT_TEMPLATES_VISIBLE`, default false. It is enforced in
  `template_defs.get_template` and `catalog`, so every Legal and Documents path inherits it. The
  four drafts already live are grandfathered by key. `disclaimer_for` is not gated, so an existing
  document keeps its banner. It is a flag only, with no `ENVIRONMENT` check, because the production
  env template also seeds staging.
- **Move.** The four drafts were written out of the old registry by script and compared: no legal
  text changed. Deliberate differences: `nda` is named "One-way NDA", and `governing_law` now
  auto-fills.
- **Auto-fill.** New spec `legal.jurisdiction`: the jurisdiction of the latest ticked Formation
  step. `legal.entity_name` and `legal.reg_no` arrived with the entity table in L3-D (`docs/sop/2026-12-17-legal-foldins-api.md`).
- **Four new `DocumentKind` values**; the column is a 20 character non-native enum.

## What's involved
`content/legal_templates/` (10 files), `app/services/documents/{legal_templates,template_types,
template_defs,generator}.py`, `app/services/legal/templates.py`, `app/api/v1/endpoints/legal.py`,
`app/core/config.py`, `app/db/models/enums.py`, `.env.example`, `.env.production.example`,
`scripts/e2e_run.sh`.

## Verification
- `tests/services/legal/test_templates_loader.py` (every loader rule, the gate, shipped files).
- `tests/api/test_legal_templates.py` (all seven roles, 404s, auto-fill, Documents paths).
- `e2e/test_legal_templates.py`, run live with the flag off and on; captures in
  `e2e/_captures/legal-templates/`.

## Operate / roll back
- **Staging needs `LEGAL_DRAFT_TEMPLATES_VISIBLE=true` in its env file** to show the six drafts.
  Nothing to set in production.
- After a named lawyer reads a template: set `review_status: reviewed`, `reviewed_by`,
  `reviewed_on` in its file. It is then visible everywhere. No flag change.
- Editing text: change the Markdown file; one paragraph per line.
- Roll back by reverting the PR. Documents already created keep their text; one made from a new
  draft would lose its template link (and its new `kind` would fail to load), so check staging for
  such rows first.

## Follow-ups
- A named lawyer to review all ten templates.
- L3-C: `POST /legal/templates/{key}/generate`. L3-D: entity auto-fill specs.
