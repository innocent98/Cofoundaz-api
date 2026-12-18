# Tools directory, API slice A: list, clicks, Admin › Tools

## What shipped

A free, staff-curated directory of tools startups need. Every signed-in user reads the active list (search, category
filter, featured first) and their Visit / Connect clicks are counted. Staff with the `moderation` scope (or a Super
Admin) add, edit, hide, show, reorder and give each tool a logo in Admin › Tools, with a reason on every write.
Migration `0119_tools` creates `tools` and `tool_clicks` and seeds five tools. Branch `feature/tools-api`, PR to
`develop`.

Design: FE repo `docs/superpowers/specs/2026-12-18-tools-directory-design.md` (D-TOOL-1..7, accepted 2026-12-18, with
D-TOOL-4 corrected the same day), sections 3, 4, 5 and 8.1. FE guide: `docs/fe-integration-guide-tools.md`.

## Why

Founders don't know which tools to use for accounting, payments, code or meetings. The hidden Marketplace had a
hard-coded mock tools page with no API. This gives one real catalogue that staff can change without a deploy. The FE
slice (`/tools`, Admin › Tools, removing the Marketplace mock) comes next, in its own PR in the FE repo.

## How

| Decision | Choice | Why |
|---|---|---|
| Tenancy | Platform data: no `startup_id` on a tool; `GET /tools` uses `get_current_user` and needs no workspace header | D-TOOL-5: every role sees it, and it holds no company data |
| Order | `featured DESC, sort_order, lower(name)`; capped at 200 | Design §5; featured always wins over staff's order |
| Category | `ToolCategory` StrEnum (14 keys), `native_enum=False`; the labels live in `app/services/tools.py` and come back as `categories` on both lists | One source for the chips; no DB enum to migrate when the list changes |
| Names | unique index on `lower(name)`; slug unique; service pre-checks give 409 `TOOL_NAME_TAKEN` / `TOOL_SLUG_TAKEN`; the flush runs in a savepoint so a race is a 409, not a 500 | Design §5; memory: add inside `begin_nested` |
| Slug | optional on create; derived from the name, `-2`, `-3` on a clash | Staff shouldn't have to invent one |
| URL | `https://` only, no credentials, no IP that isn't globally routable, no `localhost` / `.local` / `.internal` / `.lan` / `.home` / `.corp` / `.test`, a dotted host; no DNS lookup | Design §5 "public host"; staff-only input, and the API never redirects (the FE opens it), so no SSRF surface |
| Connect | `connect_route` must be in `CONNECT_ROUTES` = (`/finance/integrations`,) | D-TOOL-7: chosen from a list, never free text |
| Maker | free text ≤60, but may not contain "cofoundaz" | D-TOOL-4 correction: never "built by Cofoundaz"; seeds said "by Beyric" until `0121` removed it |
| Field errors | `PydanticCustomError`, so the FE gets the message as written (no "Value error, " prefix) | Same as `PATCH /workspace` |
| Clicks | `POST /tools/{id}/click` → 204; 60/min per user (slowapi, keyed on the user); hidden or unknown tool 404; `connect` on a tool without Connect 422; optional `X-Workspace-Id` recorded only when the caller is a member | Design §5; the FE fires and forgets |
| Counts | one grouped query, `count(CASE WHEN at >= now-7d)` etc.; Visit and Connect together; never per user | Design §4: counts only |
| Staff guard | `require_staff("moderation")`: non-staff get the hidden 404 `{"detail": "Not Found"}`, an Admin without the scope 403, Super Admin passes | Same guard as the rest of Admin. The brief said "non-staff 403"; the shared guard answers 404 by design (it hides the console), and tests pin that |
| Audit | `tools.tool.created`, `.updated` (details: changed fields), `.hidden`, `.shown`, `.logo_updated`, `tools.order.updated` (details: ids); all with the reason, actor, IP and user agent | "Every write asks for a reason" (design §6) |
| Reason | `Reason` from `app/schemas/staff.py` (10-500 chars); on the multipart logo route it is a form field validated the same way | Same rule as the rest of Admin; no step-up code, because nothing here is destructive |
| Reorder | `PUT /admin/tools/order` takes every id once (hidden included) or 422 `TOOL_ORDER_MISMATCH`; positions 0..n-1 under `FOR UPDATE` | A partial list is ambiguous; a stale page refetches |
| Logo | PNG / JPEG / WebP by declared type and magic bytes (WebP also checks `WEBP` at byte 8), ≤1 MB streamed, `get_storage().save("tools/{id}/{hex}.ext")` with the id taken from the stored row, not the URL; no SVG | Copy of `POST /workspace/logo`, stricter; 1 MB stays under nginx's limit |
| Local storage containment | `LocalStorage.save` and `delete` resolve `base_dir / key` and raise `ValueError` for anything outside the root (`../`, absolute, symlink out, the root itself). `save` still returns `base_dir/key` unresolved | Defence in depth for every caller; clears CodeQL `py/path-injection` (alerts 339, 340). The return form is unchanged so stored local URLs keep their shape |

Rejected: DNS resolution in the URL check (slow, flaky, and the API never fetches the URL); a native Postgres enum
(a migration per new category); a separate table for categories (the design fixes the list); step-up codes on these
writes (not destructive, unlike unlist or remove).

## What's involved

| Area | Path |
|---|---|
| Migration | `alembic/versions/0119_tools.py` (tables, `uq_tools_name_lower`, `ix_tools_listing`, `ix_tool_clicks_tool_at`, five seed rows) |
| Models | `app/db/models/tool.py` (`Tool`, `ToolClick`); `app/db/models/enums.py` (`ToolCategory`, `ToolPrice`, `ToolClickKind`); registered in `app/db/models/__init__.py` |
| Bodies and checks | `app/schemas/tools.py` (`CONNECT_ROUTES`, `check_public_https_url`) |
| Service | `app/services/tools.py` |
| Storage | `app/platform/storage.py` (`LocalStorage._contained`); tests in `tests/platform/test_storage.py` |
| Routes | `app/api/v1/endpoints/tools.py` (`/tools`), `app/api/v1/endpoints/admin_tools.py` (`/admin/tools`, not in the schema); registered in `app/api/v1/api.py` |
| Tests | `tests/api/test_tools.py` (63), `tests/test_tools_migration.py` (2) |
| Live journey | `e2e/test_tools.py::test_tools_journey`, captures `e2e/_captures/tools/*.json` |
| FE guide | `docs/fe-integration-guide-tools.md` |

Seed rows (staff can change all of them):

| Tool | Category | Price | Featured / maker | Connect |
|---|---|---|---|---|
| Luran AI | customer_support | paid (Adebayo to confirm) | yes (maker line removed by `0121`) | no |
| Note Taker (seeded as "Beyric Note Taker"; renamed by `0120`) | meetings_notes | paid (Adebayo to confirm) | yes (maker line removed by `0121`) | no |
| GitHub | code_development | free_plan | no | no |
| Paystack | payments | paid | no | `/finance/integrations` |
| Flutterwave | payments | paid | no | `/finance/integrations` |

## Verification

- Migration on a scratch Postgres 17: one head (`0119_tools`), `upgrade head`, `alembic check` (no drift),
  `downgrade 0118_finance_imports` (both tables gone), `upgrade head` again (5 seed rows). Also pinned by
  `tests/test_tools_migration.py`.
- `tests/api/test_tools.py`: every `MembershipRole` reads with no workspace header (mentor and investor included); a
  user with no workspace reads; signed out 401; non-staff hidden 404 on five admin routes; an Admin with `support` +
  `billing` gets 403 on five; moderation Admin and Super Admin list; order (featured, sort order, case-insensitive
  name); hidden left out; category, search, literal `%`; the 200 cap; clicks tied to the caller's workspace only;
  click refusals; 60/min per user with the limiter on; 7/30/all windows with back-dated clicks; create audit with
  the reason; derived slug; name/slug uniqueness incl. case and a usable session after refusals; 23 validation
  cases; PATCH nulls and audit details; hide/show; reorder and three mismatch shapes; PNG/JPEG/WebP upload; SVG,
  HTML-as-PNG, WAV-as-WebP, over 1 MB and GIF refused; logo reason and unknown tool.
- Live: `e2e/test_tools.py` against a real uvicorn on a freshly migrated DB (founder, team member, mentor and
  investor; Super Admin; moderation Admin; support-only Admin). 30 captures.
- Local checks as CI runs them: black, isort, ruff, mypy (clean); pylint on the new files 9.74.

## Operate / roll back

- Deploy: the normal `migrate` step runs `0119_tools`; nothing else to configure. Logos go to the configured storage
  backend (Cloudinary on staging and production).
- Roll back: `alembic downgrade 0118_finance_imports` drops both tables (seeds, staff edits and clicks go with them),
  then revert the PR.

## Follow-ups

- FE slice A (FE repo): `/tools`, sidebar item, Admin › Tools, remove the Marketplace mock.
- Adebayo to confirm the price labels for Luran AI and Note Taker (seeded `paid`).
- No way to remove a logo once set (replace only); add `DELETE /admin/tools/{id}/logo` if staff ask.
- The old logo file is not deleted from storage when replaced (same as the workspace logo).
- Link checking for stale URLs (design §7) is a later slice.

## Rename: "Note Taker" (2026-12-18)

Adebayo asked to rename "Beyric Note Taker" to **"Note Taker"**. Migration `0120_tools_note_taker_name` (`alembic/versions/0120_tools_note_taker_name.py`) renames the seeded row (slug `beyric-note-taker`, kept as an identifier) with bound parameters. It only renames while the row still has the seeded name and no other tool is called "Note Taker", so a name staff already chose in Admin › Tools is kept. The downgrade reverses it. The maker line stays "by Beyric" (D-TOOL-4). Tests: `tests/test_tools_note_taker_name_migration.py` (round trip, staff name kept); the e2e journey `e2e/test_tools.py` expects the new name; the list captures were refreshed.

**Why a migration, not an Admin edit:** the seed comes from `0119`, so only a migration renames it on every environment, fresh databases included.

## Maker line removed (2026-12-18)

Adebayo asked to remove "by Beyric" from Luran AI and Note Taker, "just like every other tool". Migration `0121_tools_drop_maker_line` (`alembic/versions/0121_tools_drop_maker_line.py`) sets `maker` to null on those two seeded rows, only while they still say "by Beyric", so a maker line staff typed later is kept. The downgrade puts "by Beyric" back where the line is still empty. Both tools stay Featured (pinned first). The `maker` field, its "no Cofoundaz" validation and the Admin form field are unchanged. The FE already hides the line when `maker` is null, so no FE change was needed.

Tests: `tests/test_tools_drop_maker_line_migration.py` (round trip, staff maker kept); `tests/test_tools_migration.py` and the e2e journey now expect `maker` null on both; the list captures were refreshed. The 0120 test now checks the history rather than "is the head", so later migrations don't break it.

## Seeded logos (2026-12-18)

Adebayo asked for the tools' real logos. FE PR 323 ships four PNGs in `public/tools/logos/<slug>.png`, downloaded with his OK from each tool's own site. Migration `0122_tools_seed_logos` (`alembic/versions/0122_tools_seed_logos.py`) sets `logo_url` to `/tools/logos/<slug>.png` for Luran AI, Note Taker, GitHub and Flutterwave, only where `logo_url` is still null, so an uploaded logo is kept. The downgrade clears only the paths it set.

| Decision | Why |
|---|---|
| Same-origin static path, not a storage upload | Works on www, stage, local and fresh databases with no storage service or staff login; the FE renders `logo_url` as the `<img src>` as is |
| Paystack left out | Its site answers automated requests with 403; it keeps initials until staff upload one in Admin › Tools |
| Luran AI from its 48 px favicon | The only square image the site serves; soft on high-DPI screens until a bigger file replaces it |

Tests: `tests/test_tools_seed_logos_migration.py` (round trip, uploaded logo kept); the e2e journey checks the Luran path and Paystack's null; list captures refreshed. FE guide notes the two `logo_url` forms.

