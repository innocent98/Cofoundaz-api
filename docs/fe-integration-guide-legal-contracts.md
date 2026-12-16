# FE integration guide: Legal contracts and AI Contract Review (API L3-B)

Module 13 Legal & Compliance, slice 3, PRD 13.3. API slice **L3-B** (`feature/legal-s3-contracts`, migration
`0115_legal_contracts`). Design: FE repo `docs/superpowers/specs/2026-12-16-legal-slice3-design.md` (D-LEG-19 to
D-LEG-33, accepted 2026-12-16).

**Every body below is pasted verbatim from a live run** against a running API on a scratch stack:
`e2e/test_legal_contracts.py::test_contract_review_journey`, captures in `e2e/_captures/legal_contracts/` (one run,
2026-12-16; the file name carries the HTTP status). §12 adds a run with the **real model**
(`e2e/_captures/legal_contracts_real/`). Ids and timestamps are from those runs; party names are placeholders.

Read these labels as you go:

- **CANNED MODEL.** In the main journey the review job was drained in the test process with a canned model
  (`tests/contract_helpers.py::CannedContractLLM`), so finding text and the `tokens` figure (3900) are the fake's. The
  API, queue, runner, PDF/DOCX extraction, excerpt guard, counts and notification are real. §12 shows real-model output.
- **`DB:`** a few states have no L3-B route that produces them, so the journey set them in the database and then read
  the API's real answer: an unscanned file (the scanner is stubbed `clean` locally), a request linked to a contract
  (L3-C's `send-to-advisor` will do this), a day's AI allowance already spent, and a lost job. Each is marked where used.

## 1. What this is, in FE terms

The founder has a contract, often written by the other side, and wants to know what they are agreeing to. They upload a
PDF or DOCX (or pick a file or a rich document from Documents), the API extracts the text and queues an AI review, and a
minute later the review screen shows: a two to three sentence overview, findings sorted by severity (high, caution,
fyi) each with a plain-language explanation, a suggested ask, and where possible the exact clause quoted from the
contract, plus the contract text itself so the FE can highlight those quotes.

It is a second pair of eyes, **not legal advice** (D-LEG-29). Every review response carries the `disclaimer` string;
show it under the findings, every time.

Not in this slice (later API slices): generating a contract from a template (L3-C, `POST /legal/templates/{key}/generate`),
"Send to my legal advisor" and "Accept & continue to signature" (L3-C), the template catalogue (L3-A).

## 2. Roles

| Role | List / read / history | Create, re-run, rename, archive, delete |
|---|---|---|
| founder, team member | everything in the workspace | yes |
| legal advisor | **only contracts linked to a live advisor request naming them** (D-LEG-25). Everything else: empty list, 404 on the id | 403 |
| mentor, accountant, consultant, investor | 403 | 403 |
| another workspace | 404 on any id, empty list in their own | 404 |

A contract whose file or document is in the Documents **trash** disappears from the list and 404s for everyone until it
is restored. The advisor's shape is the same minus `created_by` and `accepted_by` (no member user ids, D-LEG-15).

## 3. Endpoints (all under `/api/v1`, headers `Authorization` + `X-Workspace-Id`)

| Method and path | Who | Success | Notes |
|---|---|---|---|
| `POST /legal/contracts` | F, TM | **201** new; **200** + `deduplicated: true` | body `{file_id}` or `{document_id}`, optional `title`, `counterparty`, `source` (`upload`/`library`). 20/hour per workspace (shared with re-run) |
| `GET /legal/contracts` | F, TM, LA (scoped) | 200 | `?include_archived=true` to include archived. Newest first |
| `GET /legal/contracts/{id}` | F, TM, LA (scoped) | 200 | contract + `latest_review` in full (findings, extracted text, disclaimer) |
| `PATCH /legal/contracts/{id}` | F, TM | 200 | `title`, `counterparty` (`""` clears it), `status: "archived" \| "open"` |
| `DELETE /legal/contracts/{id}` | F, TM | 200 | removes the contract and its reviews; the Documents file or document stays |
| `POST /legal/contracts/{id}/reviews` | F, TM | **202** queued; **200** + `deduplicated: true` | re-review the CURRENT text. 20/hour per workspace (shared with create) |
| `GET /legal/contracts/{id}/reviews` | F, TM, LA (scoped) | 200 | history, newest first, summaries only |
| `GET /jobs/{job_id}` | any member | 200 | the job behind a review (existing route) |

## 4. Create a contract (upload, then review)

Upload first through the existing Documents route (`POST /documents/files`, multipart, 15 MB cap, magic-byte sniff,
virus scan), then send its `id`:

```http
POST /api/v1/legal/contracts
{"file_id": "<the uploaded file id>", "counterparty": "Example Partner Inc"}
```

**201** (`create_201.json`):

```json
{
  "data": {
    "contract": {
      "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
      "title": "partner-nda",
      "counterparty": "Example Partner Inc",
      "contract_type": null,
      "source": "upload",
      "template_key": null,
      "status": "open",
      "target": {
        "kind": "file",
        "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
        "name": "partner-nda.pdf"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "updated_at": "2026-12-16T11:24:06.023640+00:00",
      "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
      "accepted_by": null,
      "latest_review": {
        "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
        "status": "queued",
        "error": null,
        "counts": null,
        "document_version": null,
        "char_count": 659,
        "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "reviewed_at": null
      }
    },
    "review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": null,
      "char_count": 659,
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": null
    },
    "deduplicated": false
  },
  "meta": null
}
```

`title` defaults to the file name without its extension (or the document's title). `latest_review` on the contract and
the top-level `review` are the same object here.

The same file again (here by the team member, `{"file_id": ...}` only) returns the same contract and review and spends
nothing. **200** (`create_deduplicated_200.json`):

```json
{
  "data": {
    "contract": {
      "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
      "title": "partner-nda",
      "counterparty": "Example Partner Inc",
      "contract_type": null,
      "source": "upload",
      "template_key": null,
      "status": "open",
      "target": {
        "kind": "file",
        "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
        "name": "partner-nda.pdf"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "updated_at": "2026-12-16T11:24:06.023640+00:00",
      "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
      "accepted_by": null,
      "latest_review": {
        "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
        "status": "queued",
        "error": null,
        "counts": null,
        "document_version": null,
        "char_count": 659,
        "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "reviewed_at": null
      }
    },
    "review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": null,
      "char_count": 659,
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": null
    },
    "deduplicated": true
  },
  "meta": null
}
```

A DOCX works the same way. **201** (`create_docx_201.json`, sent with `"title": "Supplier agreement"`):

```json
{
  "data": {
    "contract": {
      "id": "6211e052-17aa-4dc2-93d4-5aedacb6887c",
      "title": "Supplier agreement",
      "counterparty": null,
      "contract_type": null,
      "source": "upload",
      "template_key": null,
      "status": "open",
      "target": {
        "kind": "file",
        "id": "e0d6c35c-b820-404d-a9c2-3030de3a3abc",
        "name": "supplier-agreement.docx"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "created_at": "2026-12-16T11:24:06.560781+00:00",
      "updated_at": "2026-12-16T11:24:06.560781+00:00",
      "created_by": "663b031e-23f7-42d6-9f44-aee6c0597935",
      "accepted_by": null,
      "latest_review": {
        "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
        "status": "queued",
        "error": null,
        "counts": null,
        "document_version": null,
        "char_count": 704,
        "job_id": "76ab4ea8-91d6-481a-97b8-636ded93d2f8",
        "created_at": "2026-12-16T11:24:06.560781+00:00",
        "reviewed_at": null
      }
    },
    "review": {
      "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": null,
      "char_count": 704,
      "job_id": "76ab4ea8-91d6-481a-97b8-636ded93d2f8",
      "created_at": "2026-12-16T11:24:06.560781+00:00",
      "reviewed_at": null
    },
    "deduplicated": false
  },
  "meta": null
}
```

A rich document from Documents: send `document_id`. `source` defaults to `library` and `document_version` is set.
**201** (`create_document_201.json`):

```json
{
  "data": {
    "contract": {
      "id": "128bb6b2-9028-427b-817b-c6544af9e647",
      "title": "Pilot NDA",
      "counterparty": null,
      "contract_type": null,
      "source": "library",
      "template_key": null,
      "status": "open",
      "target": {
        "kind": "document",
        "id": "236ab414-f2c0-4ed9-b109-d51ee86908ea",
        "name": "Pilot NDA"
      },
      "advisor_request_id": null,
      "accepted_at": null,
      "created_at": "2026-12-16T11:24:06.660934+00:00",
      "updated_at": "2026-12-16T11:24:06.660934+00:00",
      "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
      "accepted_by": null,
      "latest_review": {
        "id": "035a7a97-f02a-4c6f-ac09-4ae0aa1b53ea",
        "status": "queued",
        "error": null,
        "counts": null,
        "document_version": 1,
        "char_count": 2298,
        "job_id": "843b5e9a-f105-48ff-b924-9c0a2c3cd76f",
        "created_at": "2026-12-16T11:24:06.660934+00:00",
        "reviewed_at": null
      }
    },
    "review": {
      "id": "035a7a97-f02a-4c6f-ac09-4ae0aa1b53ea",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": 1,
      "char_count": 2298,
      "job_id": "843b5e9a-f105-48ff-b924-9c0a2c3cd76f",
      "created_at": "2026-12-16T11:24:06.660934+00:00",
      "reviewed_at": null
    },
    "deduplicated": false
  },
  "meta": null
}
```

## 5. Polling and the review states

After a 201/202, poll `GET /legal/contracts/{id}` (or `GET /jobs/{job_id}`) **every 2 s for up to 90 s**, then show
"Still working. We will notify you when it is done." The `legal.contract.flagged` notification (§9) brings the founder
back when the review has something to say.

`latest_review.status`:

| Status | Meaning | FE |
|---|---|---|
| `queued` | waiting for the worker | "Reading the contract. This usually takes under a minute." Keep polling |
| `running` | the model is reading it | same |
| `ready` | done (even with zero findings) | show overview, findings, counts, disclaimer |
| `failed` | `error` says why: `job_failed` (the job died), `generation_failed` (the model kept failing), `over_budget` (the day's AI allowance ran down between queuing and running), `output_truncated` (the model's answer hit its length limit; not retried automatically, see the note below) | show the error and a **Run review** button (`POST .../reviews`) |
| `skipped_budget` | **not produced by L3-B.** L3-C's generate creates the draft even over budget and stores this, `error: "over_budget"` | "Run review" button |

The job while queued (`job_queued_200.json`):

```json
{
  "data": {
    "id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
    "type": "ai.legal.contract_review",
    "status": "queued",
    "result": null,
    "error": null
  },
  "meta": null
}
```

The contract while queued (`detail_queued_200.json`):

```json
{
  "data": {
    "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
    "title": "partner-nda",
    "counterparty": "Example Partner Inc",
    "contract_type": null,
    "source": "upload",
    "template_key": null,
    "status": "open",
    "target": {
      "kind": "file",
      "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
      "name": "partner-nda.pdf"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "created_at": "2026-12-16T11:24:06.023640+00:00",
    "updated_at": "2026-12-16T11:24:06.023640+00:00",
    "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
    "accepted_by": null,
    "latest_review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": null,
      "char_count": 659,
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": null,
      "overview": null,
      "governing_law": null,
      "findings": [],
      "extracted_text": "MUTUAL NON-DISCLOSURE AGREEMENT\nThis agreement is made between Placeholder Startup Ltd (the Company) and Example Partner\nInc (the Partner).\n1. Purpose. The parties will share information to evaluate a possible pilot.\n2. Term. The obligations in this agreement survive in perpetuity and may not be terminated\nby the Company.\n3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising\nfrom any disclosure, without limit.\n4. Non-solicitation. The Company shall not hire any person who has worked with the Partner\nfor five years after this agreement ends.\n5. Governing law. This agreement is governed by the laws of England and Wales.",
      "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
    }
  },
  "meta": null
}
```

The job when done. `result.tokens` is what the review cost (canned figure here; see §12 for real ones)
(`job_succeeded_200.json`):

```json
{
  "data": {
    "id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
    "type": "ai.legal.contract_review",
    "status": "succeeded",
    "result": {
      "status": "ready",
      "tokens": 3900,
      "review_id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
      "contract_id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8"
    },
    "error": null
  },
  "meta": null
}
```

## 6. The ready review

`GET /api/v1/legal/contracts/{id}`, read by the team member. **200** (`detail_ready_200.json`):

```json
{
  "data": {
    "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
    "title": "partner-nda",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "upload",
    "template_key": null,
    "status": "open",
    "target": {
      "kind": "file",
      "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
      "name": "partner-nda.pdf"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "created_at": "2026-12-16T11:24:06.023640+00:00",
    "updated_at": "2026-12-16T11:24:06.321340+00:00",
    "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
    "accepted_by": null,
    "latest_review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": "2026-12-16T11:24:06.334031+00:00",
      "overview": "A mutual NDA for a pilot - with an uncapped indemnity on the Company.",
      "governing_law": "England and Wales",
      "findings": [
        {
          "title": "Uncapped indemnity",
          "excerpt": "The Company shall indemnify the Partner for all losses of any kind arising from any disclosure, without limit.",
          "category": "indemnity",
          "severity": "high",
          "clause_ref": "Clause 3",
          "explanation": "Your company pays for every loss with no ceiling - even small leaks.",
          "suggested_action": "Cap the indemnity at a fixed amount and make it mutual.",
          "excerpt_unverified": false
        },
        {
          "title": "Never ends",
          "excerpt": "The obligations in this agreement survive in perpetuity and may not be terminated by the Company.",
          "category": "term",
          "severity": "caution",
          "clause_ref": "Clause 2",
          "explanation": "The confidentiality duty has no end date.",
          "suggested_action": "Ask for a two or three year term.",
          "excerpt_unverified": false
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
          "excerpt": "This agreement is governed by the laws of England and Wales.",
          "category": "governing_law",
          "severity": "fyi",
          "clause_ref": "Clause 5",
          "explanation": "Disputes would be decided under English law.",
          "suggested_action": "Ask for Nigerian law if you are based in Nigeria.",
          "excerpt_unverified": false
        }
      ],
      "extracted_text": "MUTUAL NON-DISCLOSURE AGREEMENT\nThis agreement is made between Placeholder Startup Ltd (the Company) and Example Partner\nInc (the Partner).\n1. Purpose. The parties will share information to evaluate a possible pilot.\n2. Term. The obligations in this agreement survive in perpetuity and may not be terminated\nby the Company.\n3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising\nfrom any disclosure, without limit.\n4. Non-solicitation. The Company shall not hire any person who has worked with the Partner\nfor five years after this agreement ends.\n5. Governing law. This agreement is governed by the laws of England and Wales.",
      "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
    }
  },
  "meta": null
}
```

How to render it:

- **Footer**: "{n} findings · {high} high risk." from `counts` (singular for 1). Counts are computed by the server from
  the stored findings; never count client-side differently.
- **Findings** come sorted high, caution, fyi, at most 20. `category` is one of `term`, `termination`, `payment`,
  `liability`, `indemnity`, `ip`, `confidentiality`, `non_compete`, `equity`, `governing_law`, `dispute`,
  `missing_clause`, `other`. `clause_ref` may be `null`.
- **Highlighting**: `excerpt` is an exact quote of the contract **after whitespace is collapsed**. To highlight, collapse
  runs of whitespace (spaces and line breaks) in `extracted_text` to single spaces and search for `excerpt` there, then
  map back. `excerpt` is `null` for a missing clause, and also when the model quoted text the contract does not contain:
  then `excerpt_unverified` is `true` ("Invented quote" above). **Never highlight anything when `excerpt` is null**; you
  may show "We could not find this text in the contract" for `excerpt_unverified: true`.
- **Zero findings** is a valid `ready` review (`counts.n == 0`, `findings: []`). Show: "No issues flagged. That does not
  mean this contract is safe to sign: the review only covers what it can read, and it is not a lawyer." Never show
  "all clear".
- **`disclaimer`** comes with every full review. Show it under the findings.
- `contract_type` and `counterparty` on the contract are filled by the review **only when the founder left them empty**.
  `governing_law` is on the review (what the model read), not on the contract.
- The model's own prose never contains em or en dashes (replaced by `-`). Quotes (`excerpt`) are left exactly as the
  contract wrote them.

A DOCX table reads as one line per row with cells joined by ` | `, so an excerpt can quote a row
(`detail_docx_ready_200.json`, `latest_review.extracted_text` only, verbatim):

```json
"MUTUAL NON-DISCLOSURE AGREEMENT\nThis agreement is made between Placeholder Startup Ltd (the Company) and Example Partner Inc (the Partner).\n1. Purpose. The parties will share information to evaluate a possible pilot.\n2. Term. The obligations in this agreement survive in perpetuity and may not be terminated by the Company.\n3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising from any disclosure, without limit.\n4. Non-solicitation. The Company shall not hire any person who has worked with the Partner for five years after this agreement ends.\n5. Governing law. This agreement is governed by the laws of England and Wales.\nFee | NGN 500,000 per month\nPayment | Net 60"
```

## 7. List, history, re-run

List (`list_one_200.json`). `latest_review` here is the **summary** (no findings, no text):

```json
{
  "data": {
    "contracts": [
      {
        "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
        "title": "partner-nda",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "upload",
        "template_key": null,
        "status": "open",
        "target": {
          "kind": "file",
          "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
          "name": "partner-nda.pdf"
        },
        "advisor_request_id": null,
        "accepted_at": null,
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "updated_at": "2026-12-16T11:24:06.321340+00:00",
        "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
        "accepted_by": null,
        "latest_review": {
          "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
          "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
          "created_at": "2026-12-16T11:24:06.023640+00:00",
          "reviewed_at": "2026-12-16T11:24:06.334031+00:00"
        }
      }
    ]
  },
  "meta": null
}
```

Empty (`list_empty_200.json`): show "Never sign blind again." and a "Review a contract" CTA.

```json
{
  "data": {
    "contracts": []
  },
  "meta": null
}
```

History (`reviews_history_200.json`):

```json
{
  "data": {
    "reviews": [
      {
        "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
        "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "reviewed_at": "2026-12-16T11:24:06.334031+00:00"
      }
    ]
  },
  "meta": null
}
```

**Re-run** (`POST /legal/contracts/{id}/reviews`, no body). Same text as a review that is queued, running or ready:
**200**, `deduplicated: true`, that review back (`rerun_same_text_200.json`):

```json
{
  "data": {
    "review": {
      "id": "035a7a97-f02a-4c6f-ac09-4ae0aa1b53ea",
      "status": "ready",
      "error": null,
      "counts": {
        "n": 4,
        "fyi": 1,
        "high": 1,
        "caution": 2
      },
      "document_version": 1,
      "char_count": 2298,
      "job_id": "843b5e9a-f105-48ff-b924-9c0a2c3cd76f",
      "created_at": "2026-12-16T11:24:06.660934+00:00",
      "reviewed_at": "2026-12-16T11:24:06.695748+00:00"
    },
    "deduplicated": true
  },
  "meta": null
}
```

After the document was edited in Documents (new version): **202**, a new review of version 2
(`rerun_new_version_202.json`):

```json
{
  "data": {
    "review": {
      "id": "cc98b9fd-ffbb-4c6b-a717-48741756e14e",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": 2,
      "char_count": 2449,
      "job_id": "ead6aac2-3c19-4483-8a60-752eaf848624",
      "created_at": "2026-12-16T11:24:06.796012+00:00",
      "reviewed_at": null
    },
    "deduplicated": false
  },
  "meta": null
}
```

History then holds both, newest first (`reviews_history_two_versions_200.json`):

```json
{
  "data": {
    "reviews": [
      {
        "id": "cc98b9fd-ffbb-4c6b-a717-48741756e14e",
        "status": "ready",
        "error": null,
        "counts": {
          "n": 4,
          "fyi": 1,
          "high": 1,
          "caution": 2
        },
        "document_version": 2,
        "char_count": 2449,
        "job_id": "ead6aac2-3c19-4483-8a60-752eaf848624",
        "created_at": "2026-12-16T11:24:06.796012+00:00",
        "reviewed_at": "2026-12-16T11:24:06.821907+00:00"
      },
      {
        "id": "035a7a97-f02a-4c6f-ac09-4ae0aa1b53ea",
        "status": "ready",
        "error": null,
        "counts": {
          "n": 4,
          "fyi": 1,
          "high": 1,
          "caution": 2
        },
        "document_version": 1,
        "char_count": 2298,
        "job_id": "843b5e9a-f105-48ff-b924-9c0a2c3cd76f",
        "created_at": "2026-12-16T11:24:06.660934+00:00",
        "reviewed_at": "2026-12-16T11:24:06.695748+00:00"
      }
    ]
  },
  "meta": null
}
```

After a failure, a re-run of the same text **re-queues the same review row** (same `id`, new `job_id`), **202**. Here
the review had been reconciled to `failed` because its job was lost (**`DB:`** status set back to `queued` and the job
row deleted, as if the worker died). The read (`detail_reconciled_failed_200.json`, `latest_review` only):

```json
{
  "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
  "status": "failed",
  "error": "job_failed",
  "counts": null,
  "document_version": null,
  "char_count": 704,
  "job_id": "76ab4ea8-91d6-481a-97b8-636ded93d2f8",
  "created_at": "2026-12-16T11:24:06.560781+00:00",
  "reviewed_at": "2026-12-16T11:24:07.306423+00:00",
  "overview": null,
  "governing_law": null,
  "findings": [],
  "extracted_text": "MUTUAL NON-DISCLOSURE AGREEMENT\nThis agreement is made between Placeholder Startup Ltd (the Company) and Example Partner Inc (the Partner).\n1. Purpose. The parties will share information to evaluate a possible pilot.\n2. Term. The obligations in this agreement survive in perpetuity and may not be terminated by the Company.\n3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising from any disclosure, without limit.\n4. Non-solicitation. The Company shall not hire any person who has worked with the Partner for five years after this agreement ends.\n5. Governing law. This agreement is governed by the laws of England and Wales.\nFee | NGN 500,000 per month\nPayment | Net 60",
  "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
}
```

The re-run (`rerun_after_failure_202.json`):

```json
{
  "data": {
    "review": {
      "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
      "status": "queued",
      "error": null,
      "counts": null,
      "document_version": null,
      "char_count": 704,
      "job_id": "1dc4feb6-7e07-42be-a83e-66728435f702",
      "created_at": "2026-12-16T11:24:07.321414+00:00",
      "reviewed_at": null
    },
    "deduplicated": false
  },
  "meta": null
}
```

## 8. Rename, archive, delete

`PATCH {"title": "Partner NDA (pilot)"}` by the team member (`patch_rename_200.json`):

```json
{
  "data": {
    "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
    "title": "Partner NDA (pilot)",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "upload",
    "template_key": null,
    "status": "open",
    "target": {
      "kind": "file",
      "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
      "name": "partner-nda.pdf"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "created_at": "2026-12-16T11:24:06.023640+00:00",
    "updated_at": "2026-12-16T11:24:07.221050+00:00",
    "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
    "accepted_by": null,
    "latest_review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": "2026-12-16T11:24:06.334031+00:00"
    }
  },
  "meta": null
}
```

`PATCH {"status": "archived"}` (`patch_archive_200.json`). Archived contracts leave the default list; `GET
/legal/contracts?include_archived=true` brings them back. `PATCH {"status": "open"}` un-archives (to `accepted` again
if it had been accepted, once L3-C exists).

```json
{
  "data": {
    "id": "6211e052-17aa-4dc2-93d4-5aedacb6887c",
    "title": "Supplier agreement",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "upload",
    "template_key": null,
    "status": "archived",
    "target": {
      "kind": "file",
      "id": "e0d6c35c-b820-404d-a9c2-3030de3a3abc",
      "name": "supplier-agreement.docx"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "created_at": "2026-12-16T11:24:06.560781+00:00",
    "updated_at": "2026-12-16T11:24:07.240115+00:00",
    "created_by": "663b031e-23f7-42d6-9f44-aee6c0597935",
    "accepted_by": null,
    "latest_review": {
      "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
      "status": "ready",
      "error": null,
      "counts": {
        "n": 4,
        "fyi": 1,
        "high": 1,
        "caution": 2
      },
      "document_version": null,
      "char_count": 704,
      "job_id": "76ab4ea8-91d6-481a-97b8-636ded93d2f8",
      "created_at": "2026-12-16T11:24:06.560781+00:00",
      "reviewed_at": "2026-12-16T11:24:06.598681+00:00"
    }
  },
  "meta": null
}
```

`GET /legal/contracts?include_archived=true` (`list_include_archived_200.json`):

```json
{
  "data": {
    "contracts": [
      {
        "id": "128bb6b2-9028-427b-817b-c6544af9e647",
        "title": "Pilot NDA",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "library",
        "template_key": null,
        "status": "open",
        "target": {
          "kind": "document",
          "id": "236ab414-f2c0-4ed9-b109-d51ee86908ea",
          "name": "Pilot NDA"
        },
        "advisor_request_id": null,
        "accepted_at": null,
        "created_at": "2026-12-16T11:24:06.660934+00:00",
        "updated_at": "2026-12-16T11:24:06.686497+00:00",
        "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
        "accepted_by": null,
        "latest_review": {
          "id": "cc98b9fd-ffbb-4c6b-a717-48741756e14e",
          "status": "ready",
          "error": null,
          "counts": {
            "n": 4,
            "fyi": 1,
            "high": 1,
            "caution": 2
          },
          "document_version": 2,
          "char_count": 2449,
          "job_id": "ead6aac2-3c19-4483-8a60-752eaf848624",
          "created_at": "2026-12-16T11:24:06.796012+00:00",
          "reviewed_at": "2026-12-16T11:24:06.821907+00:00"
        }
      },
      {
        "id": "6211e052-17aa-4dc2-93d4-5aedacb6887c",
        "title": "Supplier agreement",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "upload",
        "template_key": null,
        "status": "archived",
        "target": {
          "kind": "file",
          "id": "e0d6c35c-b820-404d-a9c2-3030de3a3abc",
          "name": "supplier-agreement.docx"
        },
        "advisor_request_id": null,
        "accepted_at": null,
        "created_at": "2026-12-16T11:24:06.560781+00:00",
        "updated_at": "2026-12-16T11:24:07.240115+00:00",
        "created_by": "663b031e-23f7-42d6-9f44-aee6c0597935",
        "accepted_by": null,
        "latest_review": {
          "id": "79fde9ca-5381-4b53-8fae-e640ea8c243a",
          "status": "ready",
          "error": null,
          "counts": {
            "n": 4,
            "fyi": 1,
            "high": 1,
            "caution": 2
          },
          "document_version": null,
          "char_count": 704,
          "job_id": "76ab4ea8-91d6-481a-97b8-636ded93d2f8",
          "created_at": "2026-12-16T11:24:06.560781+00:00",
          "reviewed_at": "2026-12-16T11:24:06.598681+00:00"
        }
      },
      {
        "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
        "title": "Partner NDA (pilot)",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "upload",
        "template_key": null,
        "status": "open",
        "target": {
          "kind": "file",
          "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
          "name": "partner-nda.pdf"
        },
        "advisor_request_id": null,
        "accepted_at": null,
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "updated_at": "2026-12-16T11:24:07.221050+00:00",
        "created_by": "572cc018-eaca-4f89-b6c9-9631ba781d85",
        "accepted_by": null,
        "latest_review": {
          "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
          "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
          "created_at": "2026-12-16T11:24:06.023640+00:00",
          "reviewed_at": "2026-12-16T11:24:06.334031+00:00"
        }
      }
    ]
  },
  "meta": null
}
```

`DELETE` (`delete_200.json`). The Documents file or document is **not** deleted; say so in the confirm dialog
("This removes the review. The file stays in Documents."). The id then 404s (`detail_after_delete_404.json`).

```json
{
  "data": {
    "id": "128bb6b2-9028-427b-817b-c6544af9e647",
    "deleted": true
  },
  "meta": null
}
```

## 9. Notification `legal.contract.flagged`

Sent to **founders and team members** (never the legal advisor or other roles) when a review finishes with at least one
`high` or `caution` finding (`fyi` alone sends nothing). Category `legal`, **in-app only**: never emailed, not even in a digest, whatever the founder's Legal email switch
says (D-LEG-28: a contract's title and its findings count never leave the product by email). Not critical. The Legal
in-app switch still applies. **Do not** describe this alert in the email settings copy.
Title, PRD copy: "Contract review flagged {n} issues in {title}" (singular "1 issue"); `n` counts all findings. Body is the
CTA label; open `data.href`. From `GET /api/v1/notifications` for the founder (`notifications_founder_200.json`,
filtered to this item, verbatim):

```json
[
  {
    "id": "9f6f30d6-2aa6-49e0-bb69-415931bddb2f",
    "type": "legal.contract.flagged",
    "title": "Contract review flagged 4 issues in partner-nda",
    "body": "See findings",
    "data": {
      "n": 4,
      "high": 1,
      "href": "/legal/review/769357b9-5586-495b-a6e0-ea1dbd43a4b8",
      "title": "partner-nda",
      "review_id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
      "startup_id": "69be917d-6ce7-4fc1-b4a3-2e5f32cae538",
      "contract_id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8"
    },
    "read": false,
    "archived": false,
    "priority": "normal",
    "module": "legal",
    "created_at": "2026-12-16T11:24:06.321340+00:00"
  }
]
```

## 10. Errors the FE must handle

All are refused **before anything is written** (no contract, no review, no job).

| When | Status | `code` | FE |
|---|---|---|---|
| file still being scanned | 409 | `FILE_NOT_CLEAN` | "Still checking this file for viruses. Try again in a moment." and retry |
| image-only / scanned PDF | 422 | `CONTRACT_NO_TEXT` | show the message; suggest the original PDF or a DOCX |
| over 48,000 characters (about 25 pages) | 422 | `CONTRACT_TOO_LONG` | show the message. **Never** offer to "review the first part": the review refuses rather than truncates (D-LEG-24) |
| not a PDF or DOCX (CSV, image, XLSX...) | 422 | `CONTRACT_UNSUPPORTED_TYPE` | restrict the picker to PDF and DOCX |
| damaged or password-protected file | 422 | `CONTRACT_UNREADABLE` | show the message (unit-tested; not captured live) |
| both or neither of `file_id`/`document_id`, unknown key, bad `source`/`status` | 422 | `VALIDATION_ERROR` | a form bug |
| unknown, trashed or other workspace's id | 404 | `NOT_FOUND` | |
| AI allowance for today too low for this review | 429 | `AI_BUDGET_EXHAUSTED` | the shared low-budget message the other AI features use. Fires when the allowance left is below a worst-case review of this contract (characters / 4 + about 13k tokens), so it can appear before the meter reads 100% |
| more than 20 review requests in an hour, per workspace | 429 | `RATE_LIMITED` | "Too many requests. Slow down a moment." |
| role not allowed | 403 | `FORBIDDEN` | hide the controls for these roles |

`create_file_not_clean_409.json` (**`DB:`** the file's scan status set to `pending`):

```json
{
  "error": {
    "code": "FILE_NOT_CLEAN",
    "message": "This file hasn't passed the virus scan yet, so it can't be reviewed. Try again in a moment.",
    "field_errors": []
  }
}
```

`create_no_text_422.json`:

```json
{
  "error": {
    "code": "CONTRACT_NO_TEXT",
    "message": "We could not read any text in this PDF. It may be a scan. Upload the original PDF or a DOCX.",
    "field_errors": []
  }
}
```

`create_too_long_422.json`:

```json
{
  "error": {
    "code": "CONTRACT_TOO_LONG",
    "message": "This contract is too long to review in one go (the limit is about 25 pages). Review the main agreement on its own, or ask a lawyer to read it in full.",
    "field_errors": []
  }
}
```

`create_unsupported_type_422.json`:

```json
{
  "error": {
    "code": "CONTRACT_UNSUPPORTED_TYPE",
    "message": "A contract review needs a PDF or a DOCX.",
    "field_errors": []
  }
}
```

`create_both_targets_422.json` (note `field_errors[0].field` is `""`: this is a whole-body rule, not one field):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "",
        "message": "Value error, Send exactly one of document_id or file_id"
      }
    ]
  }
}
```

`patch_bad_status_422.json`:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "status",
        "message": "Input should be 'open' or 'archived'"
      }
    ]
  }
}
```

`create_unknown_file_404.json` (same body as `other_workspace_detail_404.json`, `advisor_detail_unlinked_404.json`,
`detail_after_delete_404.json`):

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

`create_over_budget_429.json` (**`DB:`** the second workspace's allowance for the day set as spent):

```json
{
  "error": {
    "code": "AI_BUDGET_EXHAUSTED",
    "message": "Today's AI allowance for this workspace is used up. Try again tomorrow.",
    "field_errors": []
  }
}
```

`rerun_rate_limited_429.json` (the 21st review request within the hour, across both routes and both writers):

```json
{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Too many requests. Slow down a moment.",
    "field_errors": []
  }
}
```

`mentor_list_403.json` (same body as `advisor_patch_403.json`):

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

## 11. The legal advisor's view (D-LEG-25)

Before any request links a contract, the advisor's list is empty (`advisor_list_unlinked_200.json`) and the id 404s:

```json
{
  "data": {
    "contracts": []
  },
  "meta": null
}
```

After a slice 2 advisor request naming them was linked to the contract (**`DB:`** `advisor_requests.contract_id` set
directly; L3-C's `POST /legal/contracts/{id}/send-to-advisor` does it in one call), they see that contract and only that
one (`advisor_list_linked_200.json`):

```json
{
  "data": {
    "contracts": [
      {
        "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
        "title": "partner-nda",
        "counterparty": "Example Partner Inc",
        "contract_type": "nda",
        "source": "upload",
        "template_key": null,
        "status": "open",
        "target": {
          "kind": "file",
          "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
          "name": "partner-nda.pdf"
        },
        "advisor_request_id": null,
        "accepted_at": null,
        "created_at": "2026-12-16T11:24:06.023640+00:00",
        "updated_at": "2026-12-16T11:24:06.321340+00:00",
        "latest_review": {
          "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
          "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
          "created_at": "2026-12-16T11:24:06.023640+00:00",
          "reviewed_at": "2026-12-16T11:24:06.334031+00:00"
        }
      }
    ]
  },
  "meta": null
}
```

Its detail has no `created_by` / `accepted_by` (`advisor_detail_linked_200.json`, `latest_review.findings` and
`extracted_text` elided here; the full file has them):

```json
{
  "data": {
    "id": "769357b9-5586-495b-a6e0-ea1dbd43a4b8",
    "title": "partner-nda",
    "counterparty": "Example Partner Inc",
    "contract_type": "nda",
    "source": "upload",
    "template_key": null,
    "status": "open",
    "target": {
      "kind": "file",
      "id": "2daf04f6-ac83-4b96-bf54-ab38d629bf86",
      "name": "partner-nda.pdf"
    },
    "advisor_request_id": null,
    "accepted_at": null,
    "created_at": "2026-12-16T11:24:06.023640+00:00",
    "updated_at": "2026-12-16T11:24:06.321340+00:00",
    "latest_review": {
      "id": "b81c2bff-f8cc-44fe-b160-65c93d7ed223",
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
      "job_id": "da5d3085-5624-4830-a952-1cd71fd6bb9e",
      "created_at": "2026-12-16T11:24:06.023640+00:00",
      "reviewed_at": "2026-12-16T11:24:06.334031+00:00",
      "overview": "A mutual NDA for a pilot - with an uncapped indemnity on the Company.",
      "governing_law": "England and Wales",
      "findings": "<4 findings elided>",
      "extracted_text": "<659 characters elided>",
      "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
    }
  },
  "meta": null
}
```

Cancelling the request ends the advisor's access (404 again; unit-tested, not captured). The advisor can never write
(`advisor_patch_403.json`).

## 12. Real model (spent real tokens)

`e2e/test_legal_contracts.py::test_contract_review_real_model`, run once by hand with `E2E_REAL_LLM=1` on 2026-12-16 with
the workspace's configured model (`gpt-5.6-luna`). It never runs in CI. Captures `e2e/_captures/legal_contracts_real/`.

| Contract | Characters | Tokens (`job.result.tokens`) | Findings (high / caution / fyi) | Excerpts dropped by the guard |
|---|---|---|---|---|
| one-sided NDA, PDF | 659 | **1,847** | 8 (2 / 5 / 1) | 0 |
| same NDA + fee table, DOCX | 704 | **2,214** | 12 (3 / 8 / 1) | 0 |
| Documents `nda` template draft (rich document) | 2,298 | **2,575** | 10 (2 / 6 / 2) | 0 |

The design estimated about 4k tokens for a 3-page NDA; these short contracts cost about 2k to 2.6k. At the 48k cap
expect about 16k (the review allows up to 12k completion tokens, reasoning included). The template draft's `governing_law` came back as `[Governing law]` because the template field had not
been filled in: the review quotes what is there.

The PDF review, verbatim (`detail_pdf_200.json`, `latest_review` only):

```json
{
  "id": "a17c3d31-23c5-44e1-a547-41c2c52d2801",
  "status": "ready",
  "error": null,
  "counts": {
    "n": 8,
    "fyi": 1,
    "high": 2,
    "caution": 5
  },
  "document_version": null,
  "char_count": 659,
  "job_id": "f44efe6f-bf35-44b4-a6c5-935c530525a8",
  "created_at": "2026-12-16T11:22:31.814913+00:00",
  "reviewed_at": "2026-12-16T11:22:48.628751+00:00",
  "overview": "This is intended to protect information shared while the parties evaluate a possible pilot. Despite being called mutual, several obligations apply only to Placeholder Startup Ltd and include unlimited indemnity and a broad hiring restriction.",
  "governing_law": "England and Wales",
  "findings": [
    {
      "title": "Unlimited indemnity for all disclosure losses",
      "excerpt": "The Company shall indemnify the Partner for all losses of any kind arising from any disclosure, without limit.",
      "category": "indemnity",
      "severity": "high",
      "clause_ref": "3",
      "explanation": "Placeholder Startup Ltd could have to pay the Partner for any type of loss connected with any disclosure, with no financial cap or stated fault requirement. This could create a large and unpredictable liability.",
      "suggested_action": "Ask to make the obligation mutual or remove it. If an indemnity remains, limit it to proven losses caused by the Company's breach, exclude indirect losses, and add a clear financial cap.",
      "excerpt_unverified": false
    },
    {
      "title": "Broad five year hiring restriction",
      "excerpt": "The Company shall not hire any person who has worked with the Partner for five years after this agreement ends.",
      "category": "non_compete",
      "severity": "high",
      "clause_ref": "4",
      "explanation": "The Company would be unable to hire anyone who has worked with the Partner, even if the person was not involved in the pilot or was not solicited. Five years is unusually long and may restrict recruiting substantially.",
      "suggested_action": "Ask to delete this clause. If a restriction is needed, limit it to active solicitation of people directly involved in the pilot, for a much shorter period, with exceptions for general job advertising and unsolicited applications.",
      "excerpt_unverified": false
    },
    {
      "title": "Confidentiality obligations are indefinite and one sided",
      "excerpt": "The obligations in this agreement survive in perpetuity and may not be terminated by the Company.",
      "category": "confidentiality",
      "severity": "caution",
      "clause_ref": "2",
      "explanation": "The Company may remain bound forever, and the wording does not clearly say that the Partner has the same continuing obligations. Permanent protection can be appropriate for trade secrets, but is broader than usual for ordinary business information.",
      "suggested_action": "Ask for mutual obligations. Use a defined period for ordinary confidential information, such as two to five years, while protecting trade secrets for as long as they remain trade secrets.",
      "excerpt_unverified": false
    },
    {
      "title": "The agreement does not define confidential information",
      "excerpt": null,
      "category": "confidentiality",
      "severity": "caution",
      "clause_ref": null,
      "explanation": "There is no definition of what information is confidential or how information must be identified. This could make it unclear what the Company must protect and what information the Partner must protect.",
      "suggested_action": "Add a mutual definition covering marked information and information that should reasonably be understood as confidential, with a process for confirming oral disclosures.",
      "excerpt_unverified": false
    },
    {
      "title": "Standard exclusions are missing",
      "excerpt": null,
      "category": "confidentiality",
      "severity": "caution",
      "clause_ref": null,
      "explanation": "The agreement does not exclude information that is already known, publicly available, independently developed, or lawfully received from another source. Without these exclusions, the Company could face arguments about information it did not obtain confidentially.",
      "suggested_action": "Add standard exclusions for public information, prior knowledge, independent development, lawful third party receipt, and information that becomes public without breach.",
      "excerpt_unverified": false
    },
    {
      "title": "Required disclosure process is missing",
      "excerpt": null,
      "category": "confidentiality",
      "severity": "caution",
      "clause_ref": null,
      "explanation": "There is no process for handling a subpoena, court order, or other legally required disclosure. The Company may need to disclose information quickly and should have clear rights to notify the Partner and limit the disclosure.",
      "suggested_action": "Add a required disclosure clause allowing notice where legally permitted, cooperation in seeking protective treatment, and disclosure only to the extent legally required.",
      "excerpt_unverified": false
    },
    {
      "title": "Return or destruction of information is missing",
      "excerpt": null,
      "category": "confidentiality",
      "severity": "caution",
      "clause_ref": null,
      "explanation": "The agreement does not say what happens to confidential information when discussions end. It also does not address backups or records that must be retained by law.",
      "suggested_action": "Add a return or destruction process on request or at the end of discussions, with sensible exceptions for legal records and routine backups that remain protected.",
      "excerpt_unverified": false
    },
    {
      "title": "England and Wales law is specified without a forum",
      "excerpt": "This agreement is governed by the laws of England and Wales.",
      "category": "dispute",
      "severity": "fyi",
      "clause_ref": "5",
      "explanation": "The governing law is stated, but the agreement does not say which courts or dispute process will apply. If a dispute arises, the parties may first need to argue about where it should be handled.",
      "suggested_action": "Ask whether the parties want exclusive courts in a named location or a defined arbitration process, and confirm that this choice works for the Company's jurisdiction.",
      "excerpt_unverified": false
    }
  ],
  "extracted_text": "MUTUAL NON-DISCLOSURE AGREEMENT\nThis agreement is made between Placeholder Startup Ltd (the Company) and Example Partner\nInc (the Partner).\n1. Purpose. The parties will share information to evaluate a possible pilot.\n2. Term. The obligations in this agreement survive in perpetuity and may not be terminated\nby the Company.\n3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising\nfrom any disclosure, without limit.\n4. Non-solicitation. The Company shall not hire any person who has worked with the Partner\nfor five years after this agreement ends.\n5. Governing law. This agreement is governed by the laws of England and Wales.",
  "disclaimer": "This is AI-assisted guidance, not legal advice. Cofoundaz is not a law firm, and this review can miss things. For anything non-standard, involve a licensed lawyer before you sign."
}
```

## 13. Field-nesting traps

- `latest_review` is a **summary** on the list and on create/re-run (`review` key), and **full** (adds `overview`,
  `governing_law`, `findings`, `extracted_text`, `disclaimer`) only on `GET /legal/contracts/{id}`.
- Create returns the review twice: `data.review` and `data.contract.latest_review`. Re-run returns only `data.review`.
- `counts` is `null` until the review is `ready`, then always `{n, high, caution, fyi}` (all four keys, zeros included).
- `findings` is `[]` (never `null`) on the full shape, including while queued and after a failure.
- `document_version` is `null` for files, an integer for rich documents.
- `counterparty`: `null` when empty. Sending `""` in a PATCH clears it.
- `excerpt` can be `null` for two different reasons; `excerpt_unverified` tells them apart.
- `governing_law` lives on the review, `contract_type` and `counterparty` on the contract.
- The advisor shape lacks `created_by` and `accepted_by` entirely (absent, not null).
- `target.name` is the file name or the document title at read time.

## 14. UX consequences to surface

- **Not legal advice.** Show `disclaimer` under every result. Never write "safe", "all clear" or "no risk".
- **Never truncated.** A long contract is refused, not half-read. Say so; do not imply partial coverage.
- **Scans are refused.** No OCR in v1. Point the founder at the original PDF or a DOCX.
- **A re-run on unchanged text costs nothing** and returns the existing review; only a changed document or a failed
  review spends tokens again.
- **Deleting removes the review only.** The file stays in Documents.
- **Trashing the file in Documents hides the contract**; restoring brings it back.
- **The AI allowance is per workspace per day.** 429 `AI_BUDGET_EXHAUSTED` uses the shared low-budget message.
  A review reserves room for its worst case up front (a 25-page contract about 25k tokens), so a founder with some
  allowance left can still be refused a long contract. Say "not enough AI allowance left today for this contract",
  not "you have used all your allowance".
- **`output_truncated` is final for that text.** The model's answer hit its length limit; an automatic retry would stop
  in the same place and pay again, so none happens. Show "This contract produced more findings than we can return in
  one review. Try again, or split the contract." with the **Run review** button (a manual re-run does try again).
- **Highlight only verified quotes.**

## 15. Verification

| Behaviour | How verified |
|---|---|
| Create from PDF, DOCX and rich document; dedupe; poll; ready review; list; history | **live** (canned model) |
| Excerpt guard drops an invented quote; counts; sort; dash stripping | **live** (canned) + unit |
| Real-model review of a PDF, a DOCX and a template draft, tokens | **live, real model** (§12) |
| `legal.contract.flagged` to founder + team member only; singular copy; `fyi`-only sends nothing | live (founder/TM/LA/mentor) + unit (singular, fyi-only) |
| Re-run: same text 200, new document version 202, after failure re-queues the same row | **live** |
| Dead job reconciled to `failed` on read | **live** (`DB:` lost job) + unit |
| `generation_failed` after retries, `over_budget` mid-flight (allowance re-checked in the job) | unit, through `runner.run_once` |
| `output_truncated`: one call, no retry, tokens billed | unit, through `runner.run_once`. **Not captured live**: the stub model never hits a length limit and the real NDAs used about 2k tokens. Shape is the same `failed` review as `over_budget`, with this `error` value |
| 429 when allowance left is below the review's worst case (not only at 100%) | unit (one token short refused, exact amount accepted). The live capture is the fully-spent case; same status, code and message |
| `legal.contract.flagged` never emailed with the Legal email switch on | unit (no `email.notification` job; route `skip`) |
| `skipped_budget` | not produced in L3-B (L3-C) |
| 409 `FILE_NOT_CLEAN` | **live** (`DB:` scan status pending) |
| 422 no text, too long, unsupported, bad body; 404 unknown | **live** |
| 422 `CONTRACT_UNREADABLE`, DOCX zip-bomb guard; DOCX body over 10 MB and long PDFs refused as `CONTRACT_TOO_LONG` without reading the whole file | unit only |
| 429 `AI_BUDGET_EXHAUSTED` | **live** (`DB:` allowance spent) |
| 429 `RATE_LIMITED` per workspace, any spelling of the workspace id | live + unit |
| Roles: mentor 403, advisor 403 on writes, other workspace 404 | **live** + unit for every role |
| Advisor scoping: unlinked 404, linked 200, no member ids | **live** (`DB:` link) + unit |
| Advisor scoping after cancel, second advisor | unit |
| Trashed file hides the contract | unit |
| Rename, archive, include archived, delete keeps the file | **live** |
| Real malware-scan timing | not exercisable locally (scanner stubbed `clean`) |
