# FE integration guide: Legal generate and the two hand-offs (API L3-C)

Module 13 Legal & Compliance, slice 3, PRD 13.2 and 13.3. API slice **L3-C** (`feature/legal-s3-handoffs`, no
migration). Design: FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md` §3.3, §5.1, §5.2 (D-LEG-22,
D-LEG-27, D-LEG-30, accepted 2026-12-16). Builds on the contracts guide
`docs/fe-integration-guide-legal-contracts.md` (L3-B): read that first for the review states, polling, the findings
shape and the review errors. This guide only covers what L3-C adds.

**Every body below is pasted verbatim from a live run** against a running API on a scratch stack:
`e2e/test_legal_generate_handoffs.py::test_generate_and_handoffs_journey`, captures in
`e2e/_captures/legal_handoffs/` (one run, 2026-12-16; the file name carries the HTTP status). Long arrays are trimmed
where marked ("trimmed"), never edited. Ids and timestamps are from that run; party names are placeholders.

Read these labels as you go:

- **CANNED MODEL.** Reviews were drained in the test process with the L3-B canned model
  (`tests/contract_helpers.py::CannedContractLLM`): finding text and `tokens` (3900) are the fake's. Its quotes are
  written for the uploaded NDA, so on a generated draft the excerpt guard drops them (`excerpt: null`,
  `excerpt_unverified: true`). A real review of a generated mutual NDA is in the L3-B guide §12.
- **`DB:`** states no route produces were set in the database, then the API's real answer captured: a day's AI
  allowance already spent, and a file whose scan has not finished (the local scanner is a no-op that marks every file
  `clean`). Each is marked where used.
- **Server flag.** The scratch server ran with `LEGAL_DRAFT_TEMPLATES_VISIBLE=true`, as local and staging do. In
  production it is off; see §2.4.

## 1. What this is, in FE terms

Three buttons:

| Button | Where | What happens |
|---|---|---|
| **Generate** | Templates drawer (FE L3-2) | Creates the draft in Documents, a contract for it, and queues one AI review. Route to `/legal/review/{contract.id}` and poll exactly as for an uploaded contract |
| **Send to my legal advisor** | Review screen (FE L3-3) | Opens the slice 2 request drawer with the document fixed. Creates a normal slice 2 advisor request, linked to the contract so the advisor can read the AI review |
| **Accept & continue to signature** | Review screen (FE L3-3) | Confirms high risk findings if any, gets a PDF (exporting a generated draft), then routes to `sign_path` once the PDF has passed the scan |

The contract now also carries **`signature`**: the newest e-signature request on its PDF, read live from Documents,
so the list and the review screen can show "Awaiting signature" or "Signed".

## 2. Generate: `POST /api/v1/legal/templates/{key}/generate`

Founder and team member. Body (closed: an unknown key is a 422):

| Field | Type | Notes |
|---|---|---|
| `values` | object of strings | The template's field keys from `GET /legal/templates/{key}` (`form.fields[].key`). Auto-filled fields can be left out |
| `title` | string, optional, 1 to 200 | Defaults to the template name ("One-way NDA") |
| `counterparty` | string, optional, up to 200 | Shown on the contract list |

Shares the **20 per hour per workspace** limit with `POST /legal/contracts` and re-run (one counter).

### 2.1 Success, 201

Request: `{"values": {"receiving_party": "Example Partner Inc", "purpose": "Evaluate a paid pilot of the payments
product", "governing_law": "Nigeria"}, "title": "Pilot NDA", "counterparty": "Example Partner Inc"}`.
`document.sections` trimmed to the first two of ten.

```json
{
  "data": {
    "contract": {
      "id": "2422913d-1e88-461f-9b55-fd01986d1363",
      "title": "Pilot NDA",
      "counterparty": "Example Partner Inc",
      "contract_type": null,
      "source": "template",
      "template_key": "nda",
      "status": "open",
      "target": {
        "kind": "document",
        "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
        "name": "Pilot NDA"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "signature": null,
      "created_at": "2026-12-16T13:41:59.231732+00:00",
      "updated_at": "2026-12-16T13:41:59.231732+00:00",
      "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
      "accepted_by": null,
      "latest_review": {
        "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
        "status": "queued",
        "error": null,
        "counts": null,
        "document_version": 1,
        "char_count": 2308,
        "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
        "created_at": "2026-12-16T13:41:59.266894+00:00",
        "reviewed_at": null
      }
    },
    "document": {
      "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
      "type": "document",
      "kind": "nda",
      "mime": "application/vnd.cofoundaz.document+json",
      "title": "Pilot NDA",
      "status": "draft",
      "ai_generated": false,
      "folder": null,
      "tags": [],
      "template_key": "nda",
      "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it.",
      "version": 1,
      "owner": {
        "id": "fb710009-92ad-4f06-9582-27183f9cc871",
        "name": "Ada Obi"
      },
      "share_count": 0,
      "updated_at": "2026-12-16T13:41:59.231732+00:00",
      "trashed_at": null,
      "purges_at": null,
      "sections": [
        {
          "id": "241e3ac7-6928-4db0-94e6-e89e8728f887",
          "body": "This Non-Disclosure Agreement is made on 2026-12-16 between Placeholder Startup Ltd (the \"Disclosing Party\") and Example Partner Inc (the \"Receiving Party\").",
          "heading": "Parties"
        },
        {
          "id": "763eddcc-5d81-41a4-89dd-053857154536",
          "body": "The Disclosing Party will share confidential information with the Receiving Party solely for the following purpose: Evaluate a paid pilot of the payments product. The Receiving Party may not use the information for any other purpose.",
          "heading": "Purpose"
        }
      ]
    },
    "review": {
      "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": 1,
      "char_count": 2308,
      "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
      "created_at": "2026-12-16T13:41:59.266894+00:00",
      "reviewed_at": null
    }
  },
  "meta": null
}
```

The FE routes to `/legal/review/{data.contract.id}`. `review.job_id` can be polled with `GET /jobs/{job_id}`; the
contract detail is the better poll because it carries the findings. After the worker ran (CANNED MODEL):

```json
{
  "data": {
    "id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
    "type": "ai.legal.contract_review",
    "status": "succeeded",
    "result": {
      "status": "ready",
      "tokens": 3900,
      "review_id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
      "contract_id": "2422913d-1e88-461f-9b55-fd01986d1363"
    },
    "error": null
  },
  "meta": null
}
```

`GET /legal/contracts/{id}` once ready, `findings` trimmed to the first and `extracted_text` to 120 characters:

```json
{
  "data": {
    "id": "2422913d-1e88-461f-9b55-fd01986d1363",
    "title": "Pilot NDA",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "template",
    "template_key": "nda",
    "status": "open",
    "target": {
      "kind": "document",
      "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
      "name": "Pilot NDA"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "signature": null,
    "created_at": "2026-12-16T13:41:59.231732+00:00",
    "updated_at": "2026-12-16T13:41:59.556092+00:00",
    "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
    "accepted_by": null,
    "latest_review": {
      "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
      "status": "ready",
      "error": null,
      "counts": {
        "n": 4,
        "fyi": 1,
        "high": 1,
        "caution": 2
      },
      "document_version": 1,
      "char_count": 2308,
      "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
      "created_at": "2026-12-16T13:41:59.266894+00:00",
      "reviewed_at": "2026-12-16T13:41:59.582324+00:00",
      "overview": "A mutual NDA for a pilot - with an uncapped indemnity on the Company.",
      "governing_law": "England and Wales",
      "findings": [
        {
          "title": "Uncapped indemnity",
          "excerpt": null,
          "category": "indemnity",
          "severity": "high",
          "clause_ref": "Clause 3",
          "explanation": "Your company pays for every loss with no ceiling - even small leaks.",
          "suggested_action": "Cap the indemnity at a fixed amount and make it mutual.",
          "excerpt_unverified": true
        }
      ],
      "extracted_text": "Parties\nThis Non-Disclosure Agreement is made on 2026-12-16 between Placeholder Startup Ltd (the \"Disclosing Party\") and",
      "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
    }
  },
  "meta": null
}
```

A new draft template (served where drafts are visible) works the same way: `generate_mutual_nda_201.json`.

### 2.2 Over the AI allowance: the draft is still made, 201

`DB:` the workspace's day allowance already spent. The draft and contract are created; the review is
`skipped_budget` with `error: "over_budget"` and **no `job_id`** (nothing to poll). `document.sections` trimmed to the
first two.

```json
{
  "data": {
    "contract": {
      "id": "d40d385c-8f02-416e-9d12-2692ac03f143",
      "title": "One-way NDA",
      "counterparty": null,
      "contract_type": null,
      "source": "template",
      "template_key": "nda",
      "status": "open",
      "target": {
        "kind": "document",
        "id": "52945a76-e71e-4ac4-8112-d4ab590ff195",
        "name": "One-way NDA"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "signature": null,
      "created_at": "2026-12-16T13:42:00.515669+00:00",
      "updated_at": "2026-12-16T13:42:00.515669+00:00",
      "created_by": "7f1f9840-b2af-4b5e-b3fd-58dcd155160d",
      "accepted_by": null,
      "latest_review": {
        "id": "f4d72e5f-139d-4a55-b480-ae49b1a8a48d",
        "status": "skipped_budget",
        "error": "over_budget",
        "counts": null,
        "document_version": 1,
        "char_count": 2304,
        "job_id": null,
        "created_at": "2026-12-16T13:42:00.590507+00:00",
        "reviewed_at": null
      }
    },
    "document": {
      "id": "52945a76-e71e-4ac4-8112-d4ab590ff195",
      "type": "document",
      "kind": "nda",
      "mime": "application/vnd.cofoundaz.document+json",
      "title": "One-way NDA",
      "status": "draft",
      "ai_generated": false,
      "folder": null,
      "tags": [],
      "template_key": "nda",
      "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it.",
      "version": 1,
      "owner": {
        "id": "7f1f9840-b2af-4b5e-b3fd-58dcd155160d",
        "name": "Ada Obi"
      },
      "share_count": 0,
      "updated_at": "2026-12-16T13:42:00.515669+00:00",
      "trashed_at": null,
      "purges_at": null,
      "sections": [
        {
          "id": "ed08534d-b185-4372-af88-9b87dfbf7b90",
          "body": "This Non-Disclosure Agreement is made on 2026-12-16 between Other Placeholder Ltd (the \"Disclosing Party\") and Example Partner Inc (the \"Receiving Party\").",
          "heading": "Parties"
        },
        {
          "id": "9aa25df5-3cb4-4f0a-9291-f05930439428",
          "body": "The Disclosing Party will share confidential information with the Receiving Party solely for the following purpose: Evaluate a paid pilot of the payments product. The Receiving Party may not use the information for any other purpose.",
          "heading": "Purpose"
        }
      ]
    },
    "review": {
      "id": "f4d72e5f-139d-4a55-b480-ae49b1a8a48d",
      "status": "skipped_budget",
      "error": "over_budget",
      "counts": null,
      "document_version": 1,
      "char_count": 2304,
      "job_id": null,
      "created_at": "2026-12-16T13:42:00.590507+00:00",
      "reviewed_at": null
    }
  },
  "meta": null
}
```

Show the shared low-budget message and a **Run review** button (`POST /legal/contracts/{id}/reviews`). Still over
budget, that re-run is the L3-B 429:

```json
{
  "error": {
    "code": "AI_BUDGET_EXHAUSTED",
    "message": "Today's AI allowance for this workspace is used up. Try again tomorrow.",
    "field_errors": []
  }
}
```

### 2.3 Missing required fields, 422

Every field marked `required: true` that is still empty **after auto-fill** is refused, one `field_errors` entry per
field, in form order. The company name (`profile.name`) and today's date fill themselves; `governing_law` fills only
when the founder has a Formation jurisdiction (and from the entity card once L3-D lands). Request `{"values": {}}`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Fill in Receiving party.",
    "field_errors": [
      {
        "field": "values.receiving_party",
        "message": "Fill in Receiving party."
      },
      {
        "field": "values.purpose",
        "message": "Fill in Purpose of sharing."
      },
      {
        "field": "values.governing_law",
        "message": "Fill in Governing law."
      }
    ]
  }
}
```

Map `field` (`values.<key>`) onto the drawer's inputs. Other value errors, same shape:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "That isn't a field on this template.",
    "field_errors": [
      {
        "field": "values.nope",
        "message": "That isn't a field on this template."
      }
    ]
  }
}
```

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Expected text.",
    "field_errors": [
      {
        "field": "values.purpose",
        "message": "Expected text."
      }
    ]
  }
}
```

An unknown key in the body itself (here `folder`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "folder",
        "message": "Extra inputs are not permitted"
      }
    ]
  }
}
```

### 2.4 404: not in the Legal catalogue

Same body for an unknown key, the founder agreement (Documents gallery only, D-LEG-21) and **an unreviewed draft
template in production** (`LEGAL_DRAFT_TEMPLATES_VISIBLE` off: `mutual_nda`, `employment_offer`, `convertible_note`,
`services_agreement`, `founder_ip_assignment`, `contractor_ip_assignment`):

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

`generate_unknown_key_404.json` is identical. **The production 404 was not captured live** (the scratch server had
drafts visible, like staging); it is the same `get_template` 404 as above and is pinned by
`tests/api/test_legal_generate_handoffs.py::test_hidden_draft_is_a_404_in_production_and_writes_nothing`. The FE never
links to it anyway: `GET /legal/templates` does not list hidden drafts.

### 2.5 Roles

Legal advisor (reads the catalogue, cannot generate) and every other role:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

`generate_mentor_403.json` is identical.

## 3. Send to my legal advisor: `POST /api/v1/legal/contracts/{id}/send-to-advisor`

Founder and team member. Body (closed): `advisor_user_id` (required, a live legal advisor of this workspace; list
them with `GET /team/members` filtered to `legal_advisor`), `note` (optional, 1 to 2,000). The **subject is set by the
API**: "Review: {contract title}". The attachment is the contract's own file or document. It is a normal slice 2
request: the advisor gets the slice 2 notification (and e-mail if they turned Legal e-mail on), and every slice 2
screen shows it. Shares slice 2's **30 per hour** create limit and counter.

### 3.1 Success, 201

Request: `{"advisor_user_id": "<the advisor's user id>", "note": "Is clause 3 normal for a pilot NDA?"}`.

```json
{
  "data": {
    "advisor_request": {
      "id": "caff9398-efce-43f0-8f67-353896be088e",
      "subject": "Review: partner-nda",
      "note": "Is clause 3 normal for a pilot NDA?",
      "status": "requested",
      "comment_count": 0,
      "attachment": {
        "kind": "file",
        "id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
        "title": "partner-nda.pdf"
      },
      "contract_id": "34285d0b-7ec7-45fb-9e54-027852d234f4",
      "advisor": {
        "id": "5aec4ca4-e24b-4458-8c07-49fb2ebf4e76",
        "name": "A team member"
      },
      "returned_file": null,
      "returned_at": null,
      "cancelled_at": null,
      "created_by": {
        "id": "fb710009-92ad-4f06-9582-27183f9cc871",
        "name": "Ada Obi"
      },
      "created_at": "2026-12-16T13:42:00.760295+00:00",
      "updated_at": "2026-12-16T13:42:00.760295+00:00"
    },
    "contract": {
      "id": "34285d0b-7ec7-45fb-9e54-027852d234f4",
      "title": "partner-nda",
      "counterparty": "Example Partner Inc",
      "contract_type": "nda",
      "source": "upload",
      "template_key": null,
      "status": "open",
      "target": {
        "kind": "file",
        "id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
        "name": "partner-nda.pdf"
      },
      "advisor_request_id": "caff9398-efce-43f0-8f67-353896be088e",
      "accepted_at": null,
      "signature": null,
      "created_at": "2026-12-16T13:42:00.657526+00:00",
      "updated_at": "2026-12-16T13:42:00.760295+00:00",
      "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
      "accepted_by": null,
      "latest_review": {
        "id": "100428df-6b37-4d77-bc1d-b385717e5fb6",
        "status": "ready",
        "error": null,
        "counts": {
          "n": 4,
          "fyi": 1,
          "high": 1,
          "caution": 2
        },
        "document_version": null,
        "char_count": 659,
        "job_id": "17c230d4-e69e-4389-9d9c-d2627530b111",
        "created_at": "2026-12-16T13:42:00.673822+00:00",
        "reviewed_at": "2026-12-16T13:42:00.721506+00:00"
      }
    }
  },
  "meta": null
}
```

`advisor.name` is "A team member" because the advisor in this run never set a name (slice 2's `owner_map` fallback;
never an e-mail address). A generated draft attaches the document (`attachment.kind: "document"`):
`send_generated_draft_201.json`.

### 3.2 The request detail reads the link back

`GET /legal/advisor-requests/{id}` and the list now carry **`contract_id`** (null for a plain slice 2 request and after
the contract is deleted). The founder's shape:

```json
{
  "data": {
    "id": "caff9398-efce-43f0-8f67-353896be088e",
    "subject": "Review: partner-nda",
    "note": "Is clause 3 normal for a pilot NDA?",
    "status": "requested",
    "comment_count": 0,
    "attachment": {
      "kind": "file",
      "id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
      "title": "partner-nda.pdf"
    },
    "contract_id": "34285d0b-7ec7-45fb-9e54-027852d234f4",
    "advisor": {
      "id": "5aec4ca4-e24b-4458-8c07-49fb2ebf4e76",
      "name": "A team member"
    },
    "returned_file": null,
    "returned_at": null,
    "cancelled_at": null,
    "created_by": {
      "id": "fb710009-92ad-4f06-9582-27183f9cc871",
      "name": "Ada Obi"
    },
    "created_at": "2026-12-16T13:42:00.760295+00:00",
    "updated_at": "2026-12-16T13:42:00.760295+00:00"
  },
  "meta": null
}
```

The advisor's (narrower: no user ids):

```json
{
  "data": {
    "id": "caff9398-efce-43f0-8f67-353896be088e",
    "subject": "Review: partner-nda",
    "note": "Is clause 3 normal for a pilot NDA?",
    "status": "requested",
    "attachment": {
      "kind": "file",
      "id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
      "title": "partner-nda.pdf"
    },
    "contract_id": "34285d0b-7ec7-45fb-9e54-027852d234f4",
    "returned_file": null,
    "returned_at": null,
    "cancelled_at": null,
    "created_at": "2026-12-16T13:42:00.760295+00:00",
    "updated_at": "2026-12-16T13:42:00.760295+00:00",
    "requested_by": {
      "name": "Ada Obi"
    }
  },
  "meta": null
}
```

When `contract_id` is set, the request detail shows a read-only **AI review** panel from
`GET /legal/contracts/{contract_id}` (D-LEG-25). Before the request, the advisor gets a 404 for that contract
(`advisor_detail_before_send_404.json`); after it, a 200 with the full review (`advisor_detail_after_send_200.json`,
no `created_by`/`accepted_by`). If the request is cancelled, the contract becomes a 404 for them again: treat that
404 as "no AI review to show", not as an error.

The advisor's notification (other types trimmed):

```json
{
  "data": {
    "notifications": [
      {
        "id": "6c40b46f-7f5e-494f-9606-dbc01261fcb3",
        "type": "legal.advisor_request.created",
        "title": "Ada Obi requested your review of partner-nda.pdf",
        "body": "Open request",
        "data": {
          "request_id": "caff9398-efce-43f0-8f67-353896be088e",
          "startup_id": "f4112807-f569-40ee-8587-32875d536343",
          "founder_name": "Ada Obi",
          "document_title": "partner-nda.pdf",
          "advisor_user_id": "5aec4ca4-e24b-4458-8c07-49fb2ebf4e76"
        },
        "read": false,
        "archived": false,
        "priority": "normal",
        "module": "legal",
        "created_at": "2026-12-16T13:42:00.760295+00:00"
      }
    ],
    "next_cursor": null
  },
  "meta": null
}
```

### 3.3 Errors

Not a live legal advisor here (a mentor's id here; an unknown id is the same):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Choose a legal advisor from this workspace.",
    "field_errors": [
      {
        "field": "advisor_user_id",
        "message": "Choose a legal advisor from this workspace."
      }
    ]
  }
}
```

`DB:` the file's scan has not finished. Slice 2's own rule, a 422 on `file_id` (not the 409 `FILE_NOT_CLEAN` of
`POST /legal/contracts`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "That file hasn't passed the virus scan, so it can't be sent for review.",
    "field_errors": [
      {
        "field": "file_id",
        "message": "That file hasn't passed the virus scan, so it can't be sent for review."
      }
    ]
  }
}
```

Archived contract (restore it with `PATCH {"status": "open"}` first):

```json
{
  "error": {
    "code": "CONTRACT_ARCHIVED",
    "message": "This contract is archived. Restore it before you continue.",
    "field_errors": []
  }
}
```

Legal advisor or any other non-writer role (`send_mentor_403.json` identical):

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

Another workspace's contract:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

## 4. Accept & continue to signature: `POST /api/v1/legal/contracts/{id}/accept`

Founder and team member. Body (closed): `acknowledge_high_risk` (boolean, default false).

### 4.1 High risk findings need a confirm first, 422

When the newest **finished** (`ready`) review has high risk findings and `acknowledge_high_risk` is not true.
`error.high` is the count, for the dialog copy ("This contract has {h} high risk findings. Continue to signature
anyway?" with the checkbox "I have read the high risk findings"):

```json
{
  "error": {
    "code": "HIGH_RISK_NOT_ACKNOWLEDGED",
    "message": "This contract has 1 high risk finding. Confirm you have read it before you continue to signature.",
    "field_errors": [],
    "high": 1
  }
}
```

Nothing changes. Send again with `{"acknowledge_high_risk": true}` after the founder ticks the box. Sending `true`
when there are no high findings is harmless, but only send it after a real confirm.

### 4.2 Uploaded PDF, 200

The uploaded file itself is the one to sign:

```json
{
  "data": {
    "contract": {
      "id": "34285d0b-7ec7-45fb-9e54-027852d234f4",
      "title": "partner-nda",
      "counterparty": "Example Partner Inc",
      "contract_type": "nda",
      "source": "upload",
      "template_key": null,
      "status": "accepted",
      "target": {
        "kind": "file",
        "id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
        "name": "partner-nda.pdf"
      },
      "advisor_request_id": "caff9398-efce-43f0-8f67-353896be088e",
      "accepted_at": "2026-12-16T13:42:01.096774+00:00",
      "signature": null,
      "created_at": "2026-12-16T13:42:00.657526+00:00",
      "updated_at": "2026-12-16T13:42:01.091093+00:00",
      "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
      "accepted_by": "fb710009-92ad-4f06-9582-27183f9cc871",
      "latest_review": {
        "id": "100428df-6b37-4d77-bc1d-b385717e5fb6",
        "status": "ready",
        "error": null,
        "counts": {
          "n": 4,
          "fyi": 1,
          "high": 1,
          "caution": 2
        },
        "document_version": null,
        "char_count": 659,
        "job_id": "17c230d4-e69e-4389-9d9c-d2627530b111",
        "created_at": "2026-12-16T13:42:00.673822+00:00",
        "reviewed_at": "2026-12-16T13:42:00.721506+00:00"
      }
    },
    "file_id": "a30be3d5-113c-4aaa-b8af-f85752273d64",
    "file_scan_status": "clean",
    "sign_path": "/documents/signatures?file=a30be3d5-113c-4aaa-b8af-f85752273d64"
  },
  "meta": null
}
```

### 4.3 Generated draft (or a rich document from Documents), 200

The document is exported to PDF; `file_id` is the new file. Accepting again without editing returns **the same file**
(`accept_generated_again_same_file_200.json`); after an edit it exports the new version.

```json
{
  "data": {
    "contract": {
      "id": "2422913d-1e88-461f-9b55-fd01986d1363",
      "title": "Pilot NDA",
      "counterparty": "Example Partner Inc",
      "contract_type": "nda",
      "source": "template",
      "template_key": "nda",
      "status": "accepted",
      "target": {
        "kind": "document",
        "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
        "name": "Pilot NDA"
      },
      "advisor_request_id": "307f57bc-6d53-4fda-bdfe-3141dbbb1940",
      "accepted_at": "2026-12-16T13:42:01.180482+00:00",
      "signature": null,
      "created_at": "2026-12-16T13:41:59.231732+00:00",
      "updated_at": "2026-12-16T13:42:01.136045+00:00",
      "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
      "accepted_by": "8c59ca73-6b0d-432b-8e74-430bfedd6005",
      "latest_review": {
        "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
        "status": "ready",
        "error": null,
        "counts": {
          "n": 4,
          "fyi": 1,
          "high": 1,
          "caution": 2
        },
        "document_version": 1,
        "char_count": 2308,
        "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
        "created_at": "2026-12-16T13:41:59.266894+00:00",
        "reviewed_at": "2026-12-16T13:41:59.582324+00:00"
      }
    },
    "file_id": "b7b2eb8c-204a-4c28-a8a1-47de00c5f8b6",
    "file_scan_status": "clean",
    "sign_path": "/documents/signatures?file=b7b2eb8c-204a-4c28-a8a1-47de00c5f8b6"
  },
  "meta": null
}
```

### 4.4 Wait for the scan, then route

Open `sign_path` only when `file_scan_status` is `clean`. Otherwise poll `GET /documents/files/{file_id}` every 2 s for
up to 30 s with "Preparing the PDF for signing", then route when `data.scan_status` is `clean`:

```json
{
  "data": {
    "id": "b7b2eb8c-204a-4c28-a8a1-47de00c5f8b6",
    "filename": "Pilot NDA.pdf",
    "content_type": "application/pdf",
    "mime": "application/pdf",
    "type": "file",
    "origin": "export",
    "source_document_id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
    "source_version": 1,
    "size_bytes": 68717,
    "folder": null,
    "tags": [],
    "owner": {
      "id": "8c59ca73-6b0d-432b-8e74-430bfedd6005",
      "name": "A team member"
    },
    "share_count": 0,
    "scan_status": "clean",
    "uploaded_at": "2026-12-16T13:42:01.136045+00:00",
    "trashed_at": null,
    "purges_at": null
  },
  "meta": null
}
```

**Not exercised live:** a real scanner's timing. Locally (and today on staging, whose scanner is the same no-op) an
export is `clean` immediately, so the captures always show `clean`. With a real scanner an export starts `pending`.
If it ends `infected`, do not route; show the file's state.

### 4.5 Errors

A DOCX cannot be e-signed (D-LEG-27):

```json
{
  "error": {
    "code": "CONTRACT_NOT_SIGNABLE",
    "message": "E-signature needs a PDF. Export it as PDF and upload that copy.",
    "field_errors": []
  }
}
```

Archived:

```json
{
  "error": {
    "code": "CONTRACT_ARCHIVED",
    "message": "This contract is archived. Restore it before you continue.",
    "field_errors": []
  }
}
```

Legal advisor (`accept_legal_advisor_403.json`) and other roles: 403 `FORBIDDEN`. Another workspace
(`accept_other_workspace_404.json`): 404 `NOT_FOUND`. Same bodies as §3.3.

### 4.6 What accept changes

`status` becomes `accepted`, `accepted_at` and `accepted_by` are set (accepting again refreshes them). Un-archiving a
previously accepted contract brings it back as `accepted` (L3-B). Accept does **not** send anything for signature; the
founder does that on the Documents signatures page.

## 5. The signed state: `signature` on every contract

On `GET /legal/contracts`, `GET /legal/contracts/{id}` and every contract in an L3-C response. `null` until a signature
request exists on the contract's PDF (for a document contract: any PDF exported from it). Otherwise the newest request:

| Field | Meaning |
|---|---|
| `status` | `awaiting`, `complete` or `cancelled` (the Documents values; note `complete`, not `completed`) |
| `signed_at` | set when `complete`, else null |
| `requested_at` | when it was sent |
| `file_id` | the signed PDF |

Awaiting, on the contract detail, after a real `POST /documents/files/{file_id}/signature-requests` on the exported
PDF:

```json
{
  "data": {
    "id": "2422913d-1e88-461f-9b55-fd01986d1363",
    "title": "Pilot NDA",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "template",
    "template_key": "nda",
    "status": "accepted",
    "target": {
      "kind": "document",
      "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
      "name": "Pilot NDA"
    },
    "advisor_request_id": "307f57bc-6d53-4fda-bdfe-3141dbbb1940",
    "accepted_at": "2026-12-16T13:42:01.208824+00:00",
    "signature": {
      "id": "f7246d56-449a-47a4-9496-06979cf797cc",
      "status": "awaiting",
      "file_id": "b7b2eb8c-204a-4c28-a8a1-47de00c5f8b6",
      "requested_at": "2026-12-16T13:42:01.346291+00:00",
      "signed_at": null
    },
    "created_at": "2026-12-16T13:41:59.231732+00:00",
    "updated_at": "2026-12-16T13:42:01.202658+00:00",
    "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
    "accepted_by": "fb710009-92ad-4f06-9582-27183f9cc871",
    "latest_review": {
      "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
      "status": "ready",
      "error": null,
      "counts": {
        "n": 4,
        "fyi": 1,
        "high": 1,
        "caution": 2
      },
      "document_version": 1,
      "char_count": 2308,
      "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
      "created_at": "2026-12-16T13:41:59.266894+00:00",
      "reviewed_at": "2026-12-16T13:41:59.582324+00:00",
      "overview": "A mutual NDA for a pilot - with an uncapped indemnity on the Company.",
      "governing_law": "England and Wales",
      "findings": [
        {
          "title": "Uncapped indemnity",
          "excerpt": null,
          "category": "indemnity",
          "severity": "high",
          "clause_ref": "Clause 3",
          "explanation": "Your company pays for every loss with no ceiling - even small leaks.",
          "suggested_action": "Cap the indemnity at a fixed amount and make it mutual.",
          "excerpt_unverified": true
        },
        {
          "title": "Never ends",
          "excerpt": null,
          "category": "term",
          "severity": "caution",
          "clause_ref": "Clause 2",
          "explanation": "The confidentiality duty has no end date.",
          "suggested_action": "Ask for a two or three year term.",
          "excerpt_unverified": true
        },
        {
          "title": "Invented quote",
          "excerpt": null,
          "category": "non_compete",
          "severity": "caution",
          "clause_ref": null,
          "explanation": "This quote is not in the contract and must not be highlighted.",
          "suggested_action": "Check the clause.",
          "excerpt_unverified": true
        },
        {
          "title": "Foreign governing law",
          "excerpt": null,
          "category": "governing_law",
          "severity": "fyi",
          "clause_ref": "Clause 5",
          "explanation": "Disputes would be decided under English law.",
          "suggested_action": "Ask for Nigerian law if you are based in Nigeria.",
          "excerpt_unverified": true
        }
      ],
      "extracted_text": "Parties\nThis Non-Disclosure Agreement is made on 2026-12-16 between Placeholder Startup Ltd (the \"Disclosing Party\") and Example Partner Inc (the \"Receiving Party\").\n\nPurpose\nThe Disclosing Party will share confidential information with the Receiving Party solely for the following purpose: Evaluate a paid pilot of the payments product. The Receiving Party may not use the information for any other purpose.\n\nConfidential Information\n\"Confidential Information\" means any non-public information the Disclosing Party shares in any form, including business plans, financials, customer and supplier details, product designs, source code and know-how, whether or not it is marked confidential.\n\nObligations of the Receiving Party\nThe Receiving Party will: keep the Confidential Information secret using at least the care it uses for its own confidential material; share it only with people who need to know it for the purpose above and who are bound by equivalent duties; and not copy it except as the purpose requires.\n\nExclusions\nThese duties do not apply to information that: is or becomes public through no fault of the Receiving Party; was already known to the Receiving Party without a duty of confidence; is received lawfully from a third party; or must be disclosed by law, in which case the Receiving Party will give the Disclosing Party prompt notice where allowed.\n\nTerm\nThis agreement covers information shared from the effective date. The duties of confidentiality continue for 2 years after the effective date.\n\nReturn or Destruction\nOn request, the Receiving Party will promptly return or destroy all Confidential Information and confirm in writing that it has done so.\n\nRemedies\nThe Receiving Party acknowledges that a breach may cause harm that money alone cannot repair, and that the Disclosing Party may seek an injunction in addition to any other remedy.\n\nGoverning Law\nThis agreement is governed by the laws of Nigeria, and its courts have jurisdiction over any dispute.\n\nSignatures\nSigned for Placeholder Startup Ltd:\n\nName: ______________________\nTitle: ______________________\nSignature: ___________________\nDate: ______________________\n\nSigned for Example Partner Inc:\n\nName: ______________________\nTitle: ______________________\nSignature: ___________________\nDate: ______________________",
      "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
    }
  },
  "meta": null
}
```

Signed, after the signer signed through the public `/sign/{token}` route (live), on the list (other contracts
trimmed):

```json
{
  "data": {
    "contracts": [
      {
        "id": "2422913d-1e88-461f-9b55-fd01986d1363",
        "title": "Pilot NDA",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "template",
        "template_key": "nda",
        "status": "accepted",
        "target": {
          "kind": "document",
          "id": "d4f184ce-a5d6-4da3-a14b-2dc3582d9b4c",
          "name": "Pilot NDA"
        },
        "advisor_request_id": "307f57bc-6d53-4fda-bdfe-3141dbbb1940",
        "accepted_at": "2026-12-16T13:42:01.208824+00:00",
        "signature": {
          "id": "f7246d56-449a-47a4-9496-06979cf797cc",
          "status": "complete",
          "file_id": "b7b2eb8c-204a-4c28-a8a1-47de00c5f8b6",
          "requested_at": "2026-12-16T13:42:01.346291+00:00",
          "signed_at": "2026-12-16T13:42:01.393023+00:00"
        },
        "created_at": "2026-12-16T13:41:59.231732+00:00",
        "updated_at": "2026-12-16T13:42:01.202658+00:00",
        "created_by": "fb710009-92ad-4f06-9582-27183f9cc871",
        "accepted_by": "fb710009-92ad-4f06-9582-27183f9cc871",
        "latest_review": {
          "id": "8590147d-74f9-4842-9f05-e5d59b5c5942",
          "status": "ready",
          "error": null,
          "counts": {
            "n": 4,
            "fyi": 1,
            "high": 1,
            "caution": 2
          },
          "document_version": 1,
          "char_count": 2308,
          "job_id": "3a213c08-9360-4ab5-a25d-9f5b656d54bb",
          "created_at": "2026-12-16T13:41:59.266894+00:00",
          "reviewed_at": "2026-12-16T13:41:59.582324+00:00"
        }
      }
    ]
  },
  "meta": null
}
```

Suggested chips: `awaiting` "Awaiting signature", `complete` "Signed {date}", `cancelled` hide the chip.

## 6. Field-nesting traps

- `contract_id` on an advisor request is at the **top level** of the request; `advisor_request_id` on a contract is at
  the top level of the contract. They point at each other; the contract's one is the **newest** request only.
- Accept returns `file_id`, `file_scan_status`, `sign_path` **beside** `contract`, not inside it.
- The exported file's scan state is `scan_status` on `GET /documents/files/{id}`, but `file_scan_status` on accept.
- `signature.status` is `complete` (Documents' value), not `completed`.
- `HIGH_RISK_NOT_ACKNOWLEDGED` carries the count at `error.high`, beside `code` and `message`.
- A `skipped_budget` review has `job_id: null`: do not poll a job.
- `send-to-advisor` fails on an unscanned file with **422 on `file_id`** (slice 2's rule), while
  `POST /legal/contracts` fails the same case with **409 `FILE_NOT_CLEAN`**.

## 7. UX consequences to surface

- **Never route to signature with unconfirmed high risk findings.** Show the confirm dialog first; the API refuses
  otherwise.
- **Generated drafts carry the D-DOC-4 disclaimer** (`document.disclaimer`); it also prints on the exported PDF. Show
  it in the generator and on the draft.
- **Over budget, the draft still exists.** Do not show the generate as failed: route to the review screen, which says
  the review was skipped and offers Run review.
- **Sending to an advisor shares the contract's AI review with them** (D-LEG-25). Say so in the drawer ("Your advisor
  will also see the AI review").
- **Accepting does not sign.** The next step is the Documents signatures page with the file preselected.
- **A DOCX must be re-uploaded as a PDF** to be signed; show the message as given.
- **Missing governing law:** if the founder has not done Formation, `governing_law` is empty and required; the drawer
  must ask for it before Generate.

## 8. Verification

| Behaviour | How verified |
|---|---|
| Generate One-way NDA and Mutual NDA, queued review, job, ready review | **live** (canned model) + unit |
| Generate over budget: draft created, `skipped_budget`, re-run 429 while still over | **live** (`DB:` allowance spent) + unit (re-run after allowance returns reuses the row) |
| Generate 422 missing required, unknown field, not text, unknown body key; nothing written | **live** + unit (row counts) |
| Generate 404 founder agreement, unknown key | **live** |
| Generate 404 for a hidden draft in production; grandfathered `nda` still served | unit only (server ran with drafts visible) |
| Generate roles: F, TM 201; LA and others 403 | live (LA, mentor) + unit (every role) |
| Send to advisor: request created and linked both ways, subject, note, attachment file or document | **live** + unit |
| Request detail `contract_id` for founder and advisor; advisor reads the contract after, 404 before | **live** + unit |
| Slice 2 notification to the advisor | **live** + unit |
| Send 422 not an advisor, 422 unscanned file, 409 archived, 403 roles, 404 other workspace; nothing written | **live** (`DB:` unscanned) + unit |
| Send shares slice 2's 30/hour limit and counter | unit (same scope and limit); not driven to 429 live |
| Accept 422 high risk unconfirmed (count, singular copy), confirmed 200 | **live** + unit |
| Accept uploaded PDF uses the file; generated draft exports once per version | **live** + unit |
| Accept 422 DOCX, 409 archived, 403 roles, 404 other workspace | **live** + unit |
| Real scanner timing (`pending` then `clean`) | **not exercisable locally** (scanner is a no-op) |
| `signature` awaiting then complete, list and detail, document and file contracts | **live** (real signature request, real public signing) + unit |
| `signature.status` `cancelled` | not captured; same field, the value Documents' cancel route stores |
