# FE Integration Guide — Legal Advisor Requests (Module 13, Slice 2)

> **Provenance.** Every response body here is pasted verbatim from a live capture
> (`e2e/test_legal_advisor_requests.py` → `e2e/_captures/legal_advisor_requests/`, run 2026-12-14
> against a real uvicorn server on an isolated `cofoundaz_e2e` database migrated from zero to
> `0113_legal_advisor_requests`, which now follows `0114_idea_brief_push_stage`). IDs, names and timestamps are **placeholders from that run**.
> Behaviour the live run did not exercise is labelled inline and listed in §10.

Base path: `/api/v1/legal`. Every route needs a Bearer access token and an `X-Workspace-Id`
header (`GET /auth/me` → `data.active_workspace_id`). There are **no public routes**.

**Access — and this module has two response shapes, not one:**

| Role | List | Read one, document, thread | Create, cancel | Return a draft |
|---|---|---|---|---|
| founder, team_member | ✅ **every** request, full shape | ✅ | ✅ | **403** |
| **legal_advisor** | ✅ **only requests naming them**, narrow shape | ✅ **only requests naming them** | **403** | ✅ |
| mentor, accountant, business_consultant, investor | **403** | **404** | **403** | **404** |

**One request is a 404 for anyone it does not concern** (D-LEG-16). On any route that names a
request id (read one, `/document`, `/comments` GET and POST, `/reviewed-draft`), a role outside
Legal, a member who has left the workspace, and a user who is not in the workspace named by
`X-Workspace-Id` all get the same **404** as an unknown id, never a **403**. The 403s above are
for routes with no request id (list, create) and for cancel, which is writers-only.
A founder or team member on `/reviewed-draft` still gets **403**: they can see the request, and
returning a draft is not their action.

Unauthenticated → **401**. Unverified email → **403** `EMAIL_NOT_VERIFIED`.

> The advisor's list is **scoped**, not filtered by the client. A second advisor in the same
> workspace sees an empty list, not someone else's requests. Do not build a client-side filter
> and assume the server sent everything.

---

## 0. Seven things the mock prototype will mislead you about

The prototype at `app/(dashboard)/legal/requests/` is a mock: seeded `useState`, no network, and
"New request" only fires a toast.

**1. A request needs a document and an advisor. The mock asks for neither.** Its dialog collects
a title and a description. The API requires `advisor_user_id` **and** exactly one of
`document_id` / `file_id`. There is no way to raise a request without a real document.

**2. `title` and `subtitle` are `subject` and `note`.** `note` is optional and nullable.

**3. Status values are lowercase with underscores.** `requested` · `in_review` · `returned` ·
`cancelled`. Not `"In review"`. Map to display text yourself.

**4. There is a fourth status the mock has no design for: `cancelled`.**

**5. `statusBg` does not exist.** Colour is a front-end decision.

**6. Nothing in the mock reflects who is looking.** The same endpoint returns a **different
shape** to a founder and to an advisor (§3). Write two renderers, or one that tolerates both.

**7. A member with no profile name reads as `"A team member"`, never as `null`.** Both the
request serializer and the comment thread substitute that label, so `author.name` and
`requested_by.name` are always strings. This was not true before 2026-12-07: the comment thread
returned the raw value and could be `null`, so an older draft of this guide told you to render
your own fallback. You no longer need one. The one place a bare `null` still reaches you is
`GET /team/members` in §1, which is Team's own route and unchanged.

---

## 1. Finding the advisors

There is no legal-specific endpoint for this. Use the members list, which carries each role:

### `GET /api/v1/team/members` → **200**

Founder and team member only — exactly who raises a request. `data` is a **bare list**, not an
object.

```json
{
  "data": [
    {
      "user_id": "a889ad20-09a1-4083-8c11-69bf55801b3e",
      "name": "Ada Founder",
      "email": "delivered+e2e-5d50fe9fee76@resend.dev",
      "role": "founder",
      "joined_at": "2026-12-14T12:55:58.521673+00:00",
      "last_active_at": "2026-12-14T12:55:58.240518+00:00"
    },
    {
      "user_id": "cbf407d4-ab42-4a47-a786-96938c4bdf81",
      "name": null,
      "email": "delivered+legal_advisor-21a469f9caf3@resend.dev",
      "role": "legal_advisor",
      "joined_at": "2026-12-14T12:55:59.917375+00:00",
      "last_active_at": "2026-12-14T12:55:59.642806+00:00"
    },
    {
      "user_id": "93083972-67bc-405d-8a55-cfb48261aaac",
      "name": null,
      "email": "delivered+legal_advisor-17b10dcb32b1@resend.dev",
      "role": "legal_advisor",
      "joined_at": "2026-12-14T12:55:59.203438+00:00",
      "last_active_at": "2026-12-14T12:55:58.933824+00:00"
    },
    {
      "user_id": "ac8f8d6c-64ed-4a16-bd60-8631a2e3eca1",
      "name": null,
      "email": "delivered+mentor-2db204f9527f@resend.dev",
      "role": "mentor",
      "joined_at": "2026-12-14T12:56:00.492903+00:00",
      "last_active_at": "2026-12-14T12:56:00.229630+00:00"
    }
  ],
  "meta": null
}
```

Note both advisors have `name: null` here, so the picker does need a fallback of its own: the
email, or a placeholder. This route is Team's and returns the raw profile name. It is **not** what
reaches comment authors or `requested_by`, which substitute `"A team member"` (§0, point 7).

Filter to `role === "legal_advisor"` for the picker. Note this list **does** carry email
addresses, which is exactly why it is founder + team member only.

---

## 2. Creating a request

### `POST /api/v1/legal/advisor-requests` → **200**

```json
{
  "subject": "Please check clause 7 before we sign",
  "advisor_user_id": "93083972-67bc-405d-8a55-cfb48261aaac",
  "file_id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9",
  "note": "The non-compete looks far too wide to me."
}
```

`subject` is required (1–200 chars, trimmed). `note` is optional (1–2000, trimmed). Send
**exactly one** of `document_id` or `file_id` — both or neither is a **422**.

```json
{
  "data": {
    "id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
    "subject": "Please check clause 7 before we sign",
    "note": "The non-compete looks far too wide to me.",
    "status": "requested",
    "comment_count": 0,
    "attachment": {
      "kind": "file",
      "id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9",
      "title": "supplier-agreement.pdf"
    },
    "advisor": {
      "id": "93083972-67bc-405d-8a55-cfb48261aaac",
      "name": "A team member"
    },
    "returned_file": null,
    "returned_at": null,
    "cancelled_at": null,
    "created_by": {
      "id": "a889ad20-09a1-4083-8c11-69bf55801b3e",
      "name": "Ada Founder"
    },
    "created_at": "2026-12-14T12:56:00.637522+00:00",
    "updated_at": "2026-12-14T12:56:00.637522+00:00"
  },
  "meta": null
}
```

`attachment.kind` is `"document"` (written in Cofoundaz) or `"file"` (uploaded). Use it instead
of checking which id is null.

### The refusals

| What you sent | Response |
|---|---|
| both `document_id` and `file_id`, or neither | **422** |
| a document or file from another workspace, or a trashed one | **404** |
| a file that has not passed the virus scan | **422** with a field error on `file_id` |
| an `advisor_user_id` who is not a live `legal_advisor` here | **422** on that field |

A refused request **creates nothing** — everything is validated before the insert.

---

## 3. The two list shapes

### `GET /api/v1/legal/advisor-requests` → **200**

Optional `?status=`. Newest first.

**As a founder or team member** — every request, with user ids:

```json
{
  "data": {
    "advisor_requests": [
      {
        "id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
        "subject": "Please check clause 7 before we sign",
        "status": "requested",
        "comment_count": 0,
        "attachment": { "kind": "file", "id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9", "title": "supplier-agreement.pdf" },
        "advisor": { "id": "93083972-67bc-405d-8a55-cfb48261aaac", "name": "A team member" },
        "created_by": { "id": "a889ad20-09a1-4083-8c11-69bf55801b3e", "name": "Ada Founder" }
      }
    ]
  },
  "meta": null
}
```

*(abridged to the fields that differ; the full shape is §2's body.)*

**As the advisor** — only their own requests, and **no user ids anywhere**:

```json
{
  "data": {
    "advisor_requests": [
      {
        "id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
        "subject": "Please check clause 7 before we sign",
        "note": "The non-compete looks far too wide to me.",
        "status": "requested",
        "attachment": {
          "kind": "file",
          "id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9",
          "title": "supplier-agreement.pdf"
        },
        "returned_file": null,
        "returned_at": null,
        "cancelled_at": null,
        "created_at": "2026-12-14T12:56:00.565088+00:00",
        "updated_at": "2026-12-14T12:56:00.565088+00:00",
        "requested_by": {
          "name": "Ada Founder"
        }
      }
    ]
  },
  "meta": null
}
```

Four differences, all deliberate: **`advisor` is gone** (it is always the viewer), **`created_by`
becomes `requested_by` with a name only**, **`comment_count` is gone**, and **no user id appears
anywhere**. Resource ids stay, because the advisor needs them to fetch the document.

`comment_count` exists to feed the founder's copy in gap row 46 ("returned with *n* comments").
The advisor has no copy that needs it and reads the thread itself, so it is not in their shape.
Do not rely on it being there: the advisor serializer is pinned to exactly the eleven keys above
by a test, precisely because it works by subtraction and would otherwise inherit every field
added to the founder's shape.

A second advisor in the same workspace sees:

```json
{
  "data": {
    "advisor_requests": []
  },
  "meta": null
}
```

### `GET /api/v1/legal/advisor-requests/{id}` → **200**

Same two shapes. An advisor asking for a request that does not name them gets **404**, not 403 —
a 403 would confirm that someone else's request exists.

---

## 4. Reading the attached document

### `GET /api/v1/legal/advisor-requests/{id}/document` → **200**

Streams the attachment. **The request is the permission** — there is no share link and no token.

- an uploaded **file** streams as itself, with its own content type and filename
- a rich **document** has no bytes, so it comes back as a **PDF**, carrying the
  not-legal-advice footer

Headers: `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`,
`Content-Security-Policy: sandbox; default-src 'none'`, and
`Content-Disposition: attachment; filename="…"`.

> **Fetch it with the bearer token and save the blob.** An `<a href>` cannot send the
> `Authorization` or `X-Workspace-Id` headers, so a plain link will 401. Same pattern as Slice 1's
> proof of filing.

**404** for: a request that does not name you (as an advisor), another workspace, a role outside
Legal or a member who has left the workspace (see the access table), a **cancelled** request, a trashed attachment, a file that has stopped being `clean`, or a missing stored object.
Treat a 404 here as "not available", not as "something broke".

---

## 5. The comment thread

### `GET /api/v1/legal/advisor-requests/{id}/comments` → **200**

Oldest first. One thread per request.

**As a founder** — author ids present:

```json
{
  "data": {
    "comments": [
      {
        "id": "e21cf0a3-2acf-4313-93a1-798237b7a8b6",
        "entity_type": "advisor_request",
        "entity_id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
        "anchor": null,
        "author": {
          "id": "93083972-67bc-405d-8a55-cfb48261aaac",
          "name": "A team member"
        },
        "body": "Clause 7 is unenforceable as drafted. Suggest 12 months, Lagos only.",
        "removed_by_moderation": false,
        "mention_user_ids": [],
        "created_at": "2026-12-14T12:56:00.637522+00:00",
        "edited_at": null,
        "resolved_at": null,
        "is_mine": false
      }
    ]
  },
  "meta": null
}
```

Note `author.name` reads **"A team member"** here: this user has no profile name, and the
serializer substitutes the house label rather than handing you `null`. You do not need a fallback
of your own for this field. (§0, point 7.)

### `POST /api/v1/legal/advisor-requests/{id}/comments` → **200**

```json
{ "body": "Clause 7 is unenforceable as drafted. Suggest 12 months, Lagos only." }
```

1–5000 characters and must contain a non-space character; `"   "` is a **422**.

**As the advisor**, the response carries a name without an id, and no `mention_user_ids`:

```json
{
  "data": {
    "id": "e21cf0a3-2acf-4313-93a1-798237b7a8b6",
    "entity_type": "advisor_request",
    "entity_id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
    "anchor": null,
    "body": "Clause 7 is unenforceable as drafted. Suggest 12 months, Lagos only.",
    "removed_by_moderation": false,
    "created_at": "2026-12-14T12:56:00.637522+00:00",
    "edited_at": null,
    "resolved_at": null,
    "is_mine": true,
    "author": {
      "name": "A team member"
    }
  },
  "meta": null
}
```

> **The advisor's first comment moves the request to `in_review`.** Nothing says so in this
> response, so **refetch the request** after the advisor's first comment or the status badge will
> be stale. It only ever moves `requested → in_review`: a founder's comment never changes the
> status, and a `returned` request is not dragged backwards.

---

## 6. Returning the reviewed draft

### `POST /api/v1/legal/advisor-requests/{id}/reviewed-draft` → **200**

`multipart/form-data`, field name **`file`**. **The named advisor only** — a founder or team
member gets a **403** here, and another advisor, or a role outside Legal, gets a **404**.

This goes through Documents' own upload, so it accepts far more than Slice 1's proof did: **PDF,
Word, Excel, PowerPoint, PNG, JPEG, text, CSV and Markdown**, up to **15 MB**. A lawyer returning
a marked-up `.docx` is the normal case.

The request moves to `returned` and `returned_file` is populated:

```json
{
  "data": {
    "id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
    "subject": "Please check clause 7 before we sign",
    "note": "The non-compete looks far too wide to me.",
    "status": "returned",
    "attachment": {
      "kind": "file",
      "id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9",
      "title": "supplier-agreement.pdf"
    },
    "returned_file": {
      "id": "a8436de7-f4ba-4a6f-8a34-0b1707b6aeda",
      "filename": "supplier-agreement-reviewed.docx"
    },
    "returned_at": "2026-12-14T12:56:00.699589+00:00",
    "cancelled_at": null,
    "created_at": "2026-12-14T12:56:00.565088+00:00",
    "updated_at": "2026-12-14T12:56:00.686646+00:00",
    "requested_by": {
      "name": "Ada Founder"
    }
  },
  "meta": null
}
```

**The draft is a new file, not a new version of the original.** An advisor can author no document
version — there is no edit-level share and every document write route is founder + team member —
so the returned draft is an ordinary private file in the Documents library, which the founder
opens through Documents.

A second upload moves the pointer; **earlier drafts are kept**, so nothing the advisor sent is
destroyed.

Refusals: a declared type outside the allowlist, a file over 15 MB, or bytes that contradict the
declared type are all **422**; a draft that fails the virus scan is **409** `FILE_NOT_CLEAN` and
leaves the status alone; a cancelled request is **409** `REQUEST_CANCELLED`.

---

## 7. Cancelling

### `POST /api/v1/legal/advisor-requests/{id}/cancel` → **200**

Founder and team member only. **There is no reopen** — raise a new request instead.

```json
{
  "data": {
    "id": "aa6cdd0d-dfa2-44f9-9464-91a7c70278f7",
    "subject": "Check the NDA too",
    "note": null,
    "status": "cancelled",
    "comment_count": 0,
    "attachment": { "kind": "file", "id": "bb7cafb6-a8a6-46e2-ba87-5c5b95780fd9", "title": "supplier-agreement.pdf" },
    "advisor": { "id": "93083972-67bc-405d-8a55-cfb48261aaac", "name": "A team member" },
    "returned_file": null,
    "returned_at": null,
    "cancelled_at": "2026-12-14T12:56:00.766705+00:00",
    "created_by": { "id": "a889ad20-09a1-4083-8c11-69bf55801b3e", "name": "Ada Founder" },
    "created_at": "2026-12-14T12:56:00.732012+00:00",
    "updated_at": "2026-12-14T12:56:00.763024+00:00"
  },
  "meta": null
}
```

**What cancelling does, all at once:** the advisor's document read starts returning 404, new
comments are refused, a reviewed draft is refused — **and the thread stays readable**, because the
history of a cancelled request is closed, not hidden.

Cancelling twice:

```json
{
  "error": {
    "code": "REQUEST_CANCELLED",
    "message": "This request was cancelled, so it can't take new comments.",
    "field_errors": []
  }
}
```

Cancelling a completed review:

```json
{
  "error": {
    "code": "REQUEST_COMPLETE",
    "message": "This review is already complete, so it can't be cancelled.",
    "field_errors": []
  }
}
```

---

## 8. The two notifications

Both arrive on `GET /api/v1/notifications` in the **`legal`** category and in the `deadlines`
inbox filter. Both carry **names and titles only**: no address appears in either, which is how
D-LEG-15 holds by construction rather than by review.

### `legal.advisor_request.created` goes to the named advisor, and to nobody else

```json
{
  "id": "bf72e6a9-fd62-44d3-bf04-735022585135",
  "type": "legal.advisor_request.created",
  "title": "Ada Founder requested your review of supplier-agreement.pdf",
  "body": "Open request",
  "data": {
    "request_id": "aa6cdd0d-dfa2-44f9-9464-91a7c70278f7",
    "startup_id": "f8ef2cdb-13d5-426d-a2b0-7347093840fb",
    "founder_name": "Ada Founder",
    "document_title": "supplier-agreement.pdf",
    "advisor_user_id": "93083972-67bc-405d-8a55-cfb48261aaac"
  },
  "read": false,
  "archived": false,
  "priority": "normal",
  "module": "legal",
  "created_at": "2026-12-14T12:56:00.732012+00:00"
}
```

The founder who raised it is not told, and neither are the other legal readers: this one is
addressed to a single person (row 47). The recipient is re-checked against a **live
`legal_advisor` membership at delivery**, so an advisor removed between the request and the send
receives nothing.

This is the one notification in the category whose **email is on by default**. Every category
added after the original five starts with email off (rule D-NOT-2), and `legal` does too, but an
external lawyer will not be logging in daily, so this single type overrides it. A member who has
explicitly set their `legal` preference keeps whatever they set.

### `legal.advisor_request.returned` goes to the workspace's writers, not to the advisor

```json
{
  "id": "f88748e1-76ef-4d54-ab9c-c7891efb87a8",
  "type": "legal.advisor_request.returned",
  "title": "Your legal advisor returned supplier-agreement.pdf with 1 comment",
  "body": "Open request",
  "data": {
    "request_id": "d4b57d04-1735-4a24-886c-44ad0462a8a4",
    "startup_id": "f8ef2cdb-13d5-426d-a2b0-7347093840fb",
    "advisor_name": null,
    "comment_count": 1,
    "document_title": "supplier-agreement.pdf"
  },
  "read": false,
  "archived": false,
  "priority": "normal",
  "module": "legal",
  "created_at": "2026-12-14T12:56:00.686646+00:00"
}
```

The advisor who returned the draft is **not** told about their own return, so do not expect this
type in an advisor's inbox.

Two things about the title, both of which the FE will otherwise get wrong:

- It is gap row 46's copy, and the count comes from `data.comment_count`, the same number as the
  founder shape's `comment_count`. **One comment reads "1 comment"**, not "1 comments".
- `data.advisor_name` is `null` above because this advisor never set a name, and the title then
  reads **"Your legal advisor"**. It deliberately does not fall back to the house "A team member"
  label used for comment authors, because an external lawyer is not a team member and the
  sentence would read as a factual error. If you render this title yourself from the payload
  rather than using `title`, reproduce that fallback.

---

## 9. Row 39 — how 13.3 will send a contract to an advisor

**There is no separate endpoint for this, and none is needed.** When AI Contract Review (13.3)
ships, its "Send to my legal advisor" button calls the same
`POST /api/v1/legal/advisor-requests` with the contract under review:

```json
{
  "subject": "Review of Supplier Agreement",
  "advisor_user_id": "<from GET /team/members, role legal_advisor>",
  "file_id": "<the contract being reviewed>",
  "note": "<optional: the findings summary>"
}
```

If the contract is a rich Cofoundaz document, send `document_id` instead. Everything in §2 to §7
then applies unchanged, which is why row 39's API half needed no new code.

---

## 10. Errors and verification

### The two 403 bodies you will see

A mentor, accountant, business consultant or investor on the list or on create, an advisor on
create or cancel, a mentor on cancel, and a founder on reviewed-draft all return:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

### A request that does not concern you → 404, never 403

Another workspace's id, an unknown id, another advisor's request, and a mentor (or any role outside
Legal) asking for one request all return this (the mentor case is `mentor_document_404.json`):

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

### Verification

| Behaviour | Status |
|---|---|
| Create with a file | ✅ verified live |
| Create: both/neither target 422; foreign and trashed 404 | ⚠️ API tests only |
| Create: an unclean file is a 422 on `file_id` | ⚠️ **API tests only** — the e2e cannot reach it, because `NoopScanner` marks every upload `clean` |
| Advisor validation: not an advisor, another workspace's advisor, a removed advisor → 422 | ⚠️ API tests only |
| A refused create leaves no row | ⚠️ API tests only |
| List scoped to the advisor; second advisor sees `[]`; founder sees all | ✅ verified live |
| Advisor shape carries no user ids; founder shape does | ✅ verified live |
| `?status=` filter | ⚠️ API tests only |
| Detail read; another advisor 404 | ✅ 404 live · ⚠️ detail shapes API tests |
| Attachment read: file bytes, safe headers, filename | ✅ verified live |
| Attachment read: a rich document rendered to PDF | ⚠️ API tests only |
| Attachment 404 on cancelled, on a blocked file, on a missing object | ✅ cancelled live · ⚠️ others API tests |
| Thread oldest-first; `entity_type` is `advisor_request` | ✅ verified live |
| Advisor's first comment → `in_review`; founder's comment does not move it | ✅ verified live |
| A `returned` request is not dragged back to `in_review` | ⚠️ API tests only |
| Whitespace-only comment 422 | ⚠️ API tests only |
| Reviewed draft: `.docx` accepted, status `returned`, stored **private** | ✅ verified live |
| Reviewed draft: the virus scan | ⚠️ **not meaningfully verified** — `NoopScanner` returns `clean` for everything, so a live pass proves only that the field is set |
| Reviewed draft: oversized, mismatched bytes, founder 403, another advisor 404 | ⚠️ API tests only |
| A second draft keeps the first | ⚠️ API tests only |
| Cancel from `requested` and `in_review`; 409 twice; 409 after return | ✅ return-then-cancel live · ⚠️ others API tests |
| Cancel ends document access, refuses comments, keeps the thread readable | ✅ verified live |
| Mentor 403 on the list; mentor 404 on one request, its document and its thread; cross-tenant 404 | ✅ verified live |
| A non-member naming this workspace, and an advisor who was removed or re-roled, get 404 on one request | ⚠️ API tests only |
| A file still pending its scan is 404 on read; a backslash in a filename is dropped from the ASCII download name | ⚠️ API tests only |
| A cancel that lands during a draft upload wins (409, stored object removed); deleting a document or file removes its request threads | ⚠️ API tests only |
| Advisor notified per request, copy carries no address | ✅ verified live |
| The workspace is told when a draft returns; the advisor who sent it is not | ✅ verified live |
| Row 46's copy: one comment reads "1 comment", and a nameless advisor reads "Your legal advisor" | ✅ verified live |
| The advisor's shape is exactly its eleven keys, so a new founder field cannot leak in | ⚠️ API tests only |
| Unauthenticated → 401 | ⚠️ the API test accepts 401 **or** 403; handle both |

### Capture map

Every body above comes from `e2e/_captures/legal_advisor_requests/`, regenerated in full on
**2026-12-14** against the code that closes the review. Re-run `e2e/test_legal_advisor_requests.py` against
a live server to regenerate. Every id and timestamp in this guide comes from that one run, so the
bodies tell a single consistent story: the same request id runs through sections 2 to 8.

| Section | Capture |
|---|---|
| `GET /team/members` | `members_with_advisors.json` |
| the contract upload (`POST /documents/files`, Documents' own route) | `contract_uploaded.json` *(evidence only; Documents has its own guide)* |
| `POST /advisor-requests` | `request_created.json` |
| advisor's list | `advisor_list.json` |
| second advisor's empty list | `other_advisor_sees_nothing.json` |
| advisor's comment | `advisor_comment.json` |
| request after the first comment | `request_in_review.json` *(evidence only; identical to §2 with `status: "in_review"`)* |
| founder's thread | `founder_thread.json` |
| reviewed draft returned | `reviewed_draft_returned.json` |
| cancel after return 409 | `cancel_after_return_409.json` |
| cancel | `request_cancelled.json` |
| comment after cancel 409 | `comment_after_cancel_409.json` |
| mentor 403 (list) | `mentor_forbidden.json` |
| mentor 404 (one request's document) | `mentor_document_404.json` |
| cross-tenant 404 | `cross_tenant_404.json` |
| advisor's inbox, `...created` | `advisor_inbox.json` *(pasted in §8)* |
| founder's inbox, `...returned` | `founder_inbox_returned.json` *(pasted in §8)* |
