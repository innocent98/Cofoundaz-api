# SOP: Legal & Compliance, Slice 2 (Legal Advisor Requests)

| | |
|---|---|
| **What shipped** | PRD 13.6 / gap rows 41 to 47: a founder or team member asks a named legal advisor to review one document, the advisor reads it through an authenticated route, comments on it, and returns a marked-up draft; the founder can cancel while it is open. Seven routes under `/api/v1/legal/advisor-requests`, one new table, two notifications. Built by Victoria on `feature/legal-advisor-requests` (PR #254, duplicate #265), finished by us on `fix/legal-advisor-requests-finish` (supersedes both); migration `0113_legal_advisor_requests`, chained after `0114_idea_brief_push_stage`. |
| **Date** | 2026-11-22; reviewed and remediated to 2026-12-07 (D-LEG-9..15 accepted 2026-11-18; D-LEG-16..18 accepted 2026-11-19 with two conditions; D-LEG-12 settled 2026-12-04) |
| **Design** | FE repo `docs/checklist/legal-prd-gaps.md` (D-LEG-9..18, rows 41 to 47) · slice 1 SOP `docs/sop/2026-11-13-legal-compliance-slice1.md` |
| **Not in this slice** | 13.2 Contract Templates and 13.3 AI Contract Review (slice 3, rows 27 to 40). Row 39's **API half** is done, see below. |

## Why
Legal had three working surfaces and a mock Requests page. A founder could not get a contract in
front of their lawyer inside the product, and the lawyer had no way to see one document without
being given the run of the workspace.

## How (and decisions)
- **The request IS the permission.** There is no `DocumentGrant` and no share token.
  `GET /advisor-requests/{id}/document` checks the request and streams the attachment, so
  cancelling ends access with nothing to revoke (D-LEG-16). This mirrors the shape accepted for
  slice 1's proof of filing (D-LEG-5), and it covers **both** attachment kinds, which a grant
  cannot: `DocumentGrant` and `DocumentVersion` exist only for rich documents, while an uploaded
  `DocumentFile` has neither.
- **`D-LEG-12`, and this is the single most important thing to know. Read it before changing the
  return path.** The question was whether a reviewed draft becomes a new `DocumentVersion`. It
  went back and forth twice, and the settled answer is **both, depending on the attachment**:
  - A draft returned against a **rich document** DOES write a new `DocumentVersion`, authored by
    **the requester**, not the advisor. `_record_review_version` locks the document row, bumps
    `doc.version`, then calls `snapshot(..., announce=False)`.
  - A draft returned against an **uploaded file** writes **no version at all**, and is simply a
    new `DocumentFile` linked to the request. There is nothing to hang a version from:
    `DocumentVersion` snapshots `sections`, which an uploaded file does not have. File versioning
    does not exist anywhere in Documents.

  The reason the authorship is the requester's and not the advisor's: `ShareAccess` is
  `view | comment` with no edit level, and every document write route is gated on
  `DOCUMENT_ROLES` (founder + team member), so an advisor can author no version by any path. I
  raised that on 2026-11-19 and read it as making a version impossible; the lead first overruled
  me, then on 2026-12-04 accepted the reading in full and asked for the version to be written
  under the requester instead. `announce=False` is deliberate: the workspace already gets
  `legal.advisor_request.returned`, and a second `document.version.created` for the same event
  would be noise.
- **Reads are scoped by role in one place.** `list_requests` and `get_request` take the viewer's
  role: writers see the workspace's requests, an advisor sees only the ones naming them, and an
  advisor asking for someone else's gets the same **404** as a foreign id. A separate
  `/assigned-to-me` route was rejected deliberately: it would have left the main route able to
  expose everything to an advisor if anyone forgot to scope it.
- **Two serializers, side by side.** `serialize_requests` (writers) and `serialize_for_advisor`
  (the advisor) live in the same file so the difference is visible. The narrow one drops `advisor`
  (always the viewer), renames `created_by` to a name-only `requested_by`, and carries **no user
  ids** — copying `documents._external_comment`. Resource ids stay, because the advisor needs them
  to fetch the document. People come from `owner_map`, whose own contract is "never any part of
  their e-mail", which satisfies D-LEG-15 by construction rather than by review.
- **The reviewed draft goes through Documents' upload** (`upload_file`), per the lead's condition
  2: its 15 MB cap, its type allowlist, a magic-byte sniff and the virus scan. That is why a
  lawyer can return a **`.docx`** — slice 1's proof sniff accepted PNG, JPEG and PDF only and
  would have refused the most likely file in the whole feature.
- **`in_review` moves on the advisor's FIRST COMMENT** (D-LEG-17), not on their first read: a
  stray click must not tell the founder their lawyer is working on it, and the status cannot be
  moved back. A founder's own comment never changes it, and a `returned` request is not dragged
  backwards.
- **One thread per request** on the shared `comments` table with `entity_type="advisor_request"`
  (D-LEG-13). No new table; the spare `anchor` column leaves room for per-version threads later
  without a migration.
- **An unclean file is 422 on create and 404 on read**, and the asymmetry is deliberate: on create
  the founder picked the wrong file, so a `field_errors` entry on `file_id` lets the FE point at
  the field they must change, while on read the honest answer is simply that it is not available.
  This was a 409 until the review: `funding.data_room._target_of` uses 409, which is why it was
  written that way, but the lead's point stands that a create refusal the user can fix belongs
  with the other create validations. D-LEG-18's accepted text already said 404 for the read.
- **A `pending` scan is accepted on the return.** The advisor's upload goes through
  `documents.upload_file`, which scans asynchronously, so insisting on `clean` would refuse a
  draft that is merely still in the queue. `blocked` deletes the blob and raises `FileNotClean`;
  `pending` is allowed through and the file carries its own status. The read route is where the
  gate bites, which is the right place: nothing is served until it is clean.
- **Cancel is terminal.** 409 on a second cancel and 409 on a completed review, following
  `documents.signatures.cancel_request`, which refuses anything not still awaiting. There is no
  reopen (D-LEG-14): raise a new request.
- **Row 39 needed no new code.** "Send to my legal advisor" from 13.3 is
  `POST /advisor-requests` with the contract's `document_id` or `file_id`; the FE finds the
  advisors from `GET /team/members`, which carries each role and is founder + team member only. A
  second endpoint would have been the same insert under a different name. Documented as §9 of the
  FE guide instead.
- **The advisor's shape is pinned to its exact key set, not just to the keys it must not have.**
  `serialize_for_advisor` works by SUBTRACTING from the founder's shape, so it fails open: any
  field added to the founder's shape arrives in the advisor's view unless it is named in the
  exclusion list. That is not hypothetical. `comment_count` reached the advisor exactly that way
  during the review and nothing caught it, because the tests asserted that two specific keys were
  absent rather than that the set was right. `test_the_advisors_shape_is_exactly_this_key_set`
  now pins all eleven keys, on both the list and the detail route.
- **Rejected:** a separate advisor route (above); building file versioning in Documents (another
  team's module, and a much larger change).

## What's involved
`app/db/models/legal.py` (`AdvisorRequest`), `AdvisorRequestStatus` in `app/db/models/enums.py`,
`alembic/versions/0113_legal_advisor_requests.py`, `app/services/legal/advisor_requests.py`,
`app/schemas/legal.py` (`AdvisorRequestCreate`, `AdvisorRequestCommentCreate`),
`app/api/v1/endpoints/legal.py` (seven routes), and the notification trio
(`audience.py`, `categories.py`, `registry.py` plus `DIRECT` in
`tests/services/notifications/test_dashboard_audience.py`).

## Verification
- **140 legal tests**, all passing as of 2026-12-07:
  - **89 API tests** (`tests/api/test_legal_advisor_requests.py`): the role matrix on every
    route, tenancy, both serializer shapes **and the advisor's exact key set**, the CHECK
    constraint, the `in_review` transition and its non-transitions, the scan gate at both ends,
    the row lock on the mutating paths, the version path for a rich attachment and its absence
    for a file, and the cancel end-to-end.
  - **29 notification tests** (`tests/api/test_legal_notifications.py`): only the named advisor
    is told, a removed advisor is told nothing, a non-advisor id in the payload is not a
    shortcut, the return reaches the writers and not the advisor who sent it, the comment count
    is singular at one and plural otherwise, a nameless advisor reads "Your legal advisor", and
    no `@` appears in any copy.
  - **22 model and migration tests** (`tests/db/test_legal_models.py`,
    `tests/test_legal_migration.py`), covering both slices' model surface and the upgrade,
    downgrade and re-upgrade round trip.
- **129 notification-subsystem tests** (`tests/services/notifications`,
  `tests/api/test_notifications.py`). Worth running in full for this slice, because the copy fix
  touched `registry.py`, which every module's notifications share.
- **Live e2e** `e2e/test_legal_advisor_requests.py`; **16 captures** in
  `e2e/_captures/legal_advisor_requests/`, regenerated in full on 2026-12-07 against the
  post-review code, and the verbatim source for
  `docs/fe-integration-guide-legal-advisor-requests.md`. Every id and timestamp in that guide
  comes from the one run, so its bodies tell a single consistent story.
- **Local gates**: ruff, black, isort, mypy (567 files), bandit (no findings), pylint 9.84/10.
  `alembic check` reports no new upgrade operations, so the hand-written migration matches the
  models, and the chain applies from an empty database. CI runs the full suite.

### Running the e2e on Windows
The slice 1 recipe still applies (`docs/sop/2026-11-13-legal-compliance-slice1.md`): boot uvicorn
**inside** `cfz-test` against an isolated `cofoundaz_e2e` database, keep `EMAIL_FILE_DIR` on the
container's own filesystem (`/tmp/mail-e2e`), and set `E2E_MAIL_DIR` **inside** the container,
because `docker exec -e` lets Git Bash rewrite `/tmp/...` into a Windows path.

**New failure mode, 2026-11-21.** A server started while the database was mid-migration wedged:
it held port 8010 without serving, so a fresh `uvicorn` failed with `[Errno 98] address already
in use` while every request to it timed out. Migrate the database first, then start the server.

**How to restart the server without restarting the container, 2026-12-07.** The container has no
`ps` and no `pkill`, which is why the note above said `docker restart cfz-test` was the only
cure. It is not. `/proc` is there, so the pids can be found directly, and `kill` is a shell
builtin:

```bash
for d in /proc/[0-9]*; do
  if [ -r "$d/cmdline" ] && tr '\0' ' ' < "$d/cmdline" | grep -q "uvicorn app.main"; then
    echo "${d#/proc/}"
  fi
done
```

This matters because a container restart takes minutes and the server must be restarted after
**every** code change: uvicorn runs without `--reload`, so a stale process silently serves the
old code and the captures come out wrong without anything failing.

**Start the server detached, and check you have exactly one.** `docker exec -i ... &` with a
heredoc does NOT survive: the process is killed when the exec session ends, and the log stops
after poetry's banner with no traceback, which looks like a crash and is not. Use
`docker exec -d`. On 2026-12-07 a first attempt appeared to die, a second was started, and
**both were running**, fighting over port 8010; health checks took 46 seconds instead of 2. The
loop above is the way to confirm one process, and it is worth running every time.

**Pass `/tmp/...` paths on stdin, never as an argument.** Writing the launch script into the
container with a heredoc and then running it keeps Git Bash from rewriting the path, which is the
same class of problem as the `E2E_MAIL_DIR` note above. Issuing the detached start from
PowerShell avoids the rewriting entirely.

## Closing the review (2026-12-14)
The lead's Opus review of the PR found no High issue; its Lows were applied here, on our own branch,
after Adebayo decided to finish outside PRs ourselves.

| Review item | What changed |
|---|---|
| L3 `/document` answered 403 to other roles | A `_legal_request_reader` dependency in `app/api/v1/endpoints/legal.py` answers **404** to a role outside Legal, a member who left, and a non-member naming the workspace. Used on read one, `/document`, `/comments` (GET and POST) and `/reviewed-draft`. List, create and cancel keep the 403 (no request id, or writers-only) |
| L4 ASCII filename kept `\` | The `Content-Disposition` ASCII form drops backslashes |
| L5 row lock held across upload and scan | `return_reviewed_draft` takes `startup_id` and `request_id`, stores and scans the upload first, then re-reads the request under `FOR UPDATE`. `get_request(lock=True)` now uses `populate_existing()`, otherwise the identity map would return the copy loaded before the upload. If the request closed meanwhile the stored object is deleted and the call is a 409 |
| L6 orphan `comments` | `app/services/legal/advisor_cleanup.py` removes the threads before `delete_document`, `purge_expired_documents` and `delete_file` cascade the request away; the 0113 downgrade deletes them too |
| L7 missing tests | removed and re-roled advisor on `/document`, pending-scan file on read, cancel landing during an upload, thread cleanup on all three delete paths |

Not changed, and deliberately: M1 (a draft still `pending` its scan is accepted) and M2 (a re-return
writes another version and notification). Both are documented as intended; revisit when a real
asynchronous scanner lands.

## Operate / roll back
No new env vars. Migration `0113_legal_advisor_requests` is chained on `0114_idea_brief_push_stage` (re-chained
2026-12-14, because Idea Brief slice C merged first and took the slot after `0112`);
develop's numbering is not sequential, so **re-chain against `alembic heads`, never the highest
number**, and re-check immediately before pushing. This migration was re-chained twice while the
branch was open, from `0109_analytics_exports` to `0111_idea_briefs` to `0112_idea_coach_allowance`,
once per Idea Clarity merge. Re-chaining renames the file, which leaves every database stamped at
the old revision unable to migrate ("Can't locate revision identified by ..."): re-stamp the dev
database to the new parent, drop `advisor_requests`, and upgrade. The e2e database is better
dropped and rebuilt from zero, which also proves the whole chain still applies to an empty
database, as it did on 2026-12-07. Roll back:
`alembic downgrade 0114_idea_brief_push_stage` (drops `advisor_requests` and the `comments` threads
that point at it) or revert the branch. A
downgrade does **not** remove attachments or reviewed drafts: those are ordinary Documents rows
and stay in the library.

## Follow-ups
- **`MAX_DRAFT_BYTES` (15 MB) is duplicated** in `app/services/legal/advisor_requests.py` because
  `_MAX_FILE_BYTES` is private to Documents' endpoints module, exactly as `_CHUNK_BYTES` is
  duplicated across four endpoint modules today. A size cap that can drift is a real smell; worth
  promoting to a public constant in `app/services/documents/files.py` rather than copying it a
  third time.
- **CLOSED 2026-12-07 (review Low-7).** `author.name` could be `null` while `requested_by.name`
  could not, because the comment serializer returned `team_svc._names`' raw value while the
  request serializer used `owner_map`'s fallback. `_author_names` now applies the same fallback,
  so a nameless member reads "A team member" in both places. `GET /team/members` still returns a
  raw `null`, which is Team's own route and correct there: it is the one place the FE still needs
  a fallback of its own.
- **The notification copy was wrong in two ways, and only capturing it found them.** The title
  read "with 1 comments", and a nameless advisor read "A team member returned your contract",
  which is a factual error about an external lawyer. Both were fixed on 2026-12-07. The lesson is
  not the bugs: it is that `test_returning_a_draft_tells_the_writers_and_not_the_advisor`
  **asserted `endswith("with 1 comments")`**, so the test endorsed the broken copy and review
  could not see it. An assertion copied from observed output proves only that the output has not
  changed. The e2e now pins the whole title.
- **No collapsing on repeated requests.** A founder raising three requests with the same advisor
  produces three notifications. Correct for this slice, and the lead cared about exactly this on
  IP renewals in slice 1, so it is worth a decision before volume grows.
- Rows deferred from 41 to 47: nothing. Row 44 and the FE halves of 43 and 46 are front-end work.
- Slice 3 (13.2 Contract Templates, 13.3 AI Contract Review, rows 27 to 40) must not start until
  this slice merges.
