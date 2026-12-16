# FE Integration Guide: Contract Templates (Module 13, slice L3-A)

> **Provenance.** Every response body here is inserted from a live capture
> (`e2e/test_legal_templates.py` -> `e2e/_captures/legal-templates/`, run 2026-12-16 against a real
> uvicorn server on a scratch `cofoundaz_e2e` database migrated from zero). It ran twice: with
> `LEGAL_DRAFT_TEMPLATES_VISIBLE` off and on. IDs, names and dates are **placeholders from that run**.
> Anything not exercised live is listed in section 8.

Base path `/api/v1/legal`. Both routes need a Bearer access token and an `X-Workspace-Id` header.
Nothing here writes anything.

| Role | List and detail |
|---|---|
| founder, team_member, legal_advisor | 200 |
| mentor, accountant, business_consultant, investor | 403 |

## 1. Which templates exist, and where (read this first)

| Environment | Listed by `GET /legal/templates` |
|---|---|
| production (flag off) | `nda`, `contractor_agreement`, `safe` (three groups) |
| local and staging (flag on) | nine templates, five groups |

- Six templates are unreviewed drafts and are **hidden in production** until a lawyer has read them.
  There they are a 404 everywhere: Legal detail, Documents detail and Documents instantiate.
- **A group with nothing to show is left out of `groups`.** Do not hard-code five groups.
- `founder_agreement` is in the Documents gallery only. End the Legal gallery with
  "More legal drafts in Documents".
- `review_status` is `"draft"` for **every** template today, including the three production ones.
  A "Draft text, not yet reviewed by a lawyer" chip keyed on `review_status` will therefore show in
  production too.
- The `nda` template is now named **"One-way NDA"** (was "Non-Disclosure Agreement"), also in
  Documents. Its key is unchanged.

## 2. `GET /legal/templates`: the grouped catalogue

Groups come in PRD order. `note` is null except on Fundraising. `disclaimer` belongs on the screen.
`jurisdictions` values are `NG`, `US-DE` and `GENERAL` (no local law).

### Flag on (local, staging)

`200` · capture `list_flag_on.json`

```json
{
  "data": {
    "groups": [
      {
        "key": "ndas",
        "label": "NDAs",
        "note": null,
        "templates": [
          {
            "key": "nda",
            "name": "One-way NDA",
            "one_liner": "A one-way NDA for sharing confidential information with a partner, investor or contractor.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          },
          {
            "key": "mutual_nda",
            "name": "Mutual NDA",
            "one_liner": "Two-way confidentiality for partners and pilots.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "employment",
        "label": "Employment & Contractors",
        "note": null,
        "templates": [
          {
            "key": "contractor_agreement",
            "name": "Contractor Agreement",
            "one_liner": "An independent contractor agreement for freelancers and short engagements.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          },
          {
            "key": "employment_offer",
            "name": "Employment Offer Letter",
            "one_liner": "A written offer of employment with pay, probation and notice terms.",
            "jurisdictions": [
              "NG"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "fundraising",
        "label": "Fundraising",
        "note": "Standard instruments only. Anything negotiated belongs with a lawyer.",
        "templates": [
          {
            "key": "safe",
            "name": "SAFE (Simple Agreement for Future Equity)",
            "one_liner": "A plain-language SAFE-style agreement for an early investment.",
            "jurisdictions": [
              "GENERAL"
            ],
            "review_status": "draft"
          },
          {
            "key": "convertible_note",
            "name": "Convertible Note",
            "one_liner": "A short loan that converts into shares at the next priced round.",
            "jurisdictions": [
              "GENERAL"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "commercial",
        "label": "Commercial",
        "note": null,
        "templates": [
          {
            "key": "services_agreement",
            "name": "Simple Services Agreement",
            "one_liner": "Scope, fee and liability for a service one business provides to another.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "ip_assignment",
        "label": "IP Assignment",
        "note": null,
        "templates": [
          {
            "key": "founder_ip_assignment",
            "name": "Founder IP Assignment",
            "one_liner": "Move a founder's work for the business into the company's ownership.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          },
          {
            "key": "contractor_ip_assignment",
            "name": "Contractor IP Assignment",
            "one_liner": "Confirm the company owns what a contractor made for it.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          }
        ]
      }
    ],
    "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it."
  },
  "meta": null
}
```

### Flag off (production)

`200` · capture `list_flag_off.json`

```json
{
  "data": {
    "groups": [
      {
        "key": "ndas",
        "label": "NDAs",
        "note": null,
        "templates": [
          {
            "key": "nda",
            "name": "One-way NDA",
            "one_liner": "A one-way NDA for sharing confidential information with a partner, investor or contractor.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "employment",
        "label": "Employment & Contractors",
        "note": null,
        "templates": [
          {
            "key": "contractor_agreement",
            "name": "Contractor Agreement",
            "one_liner": "An independent contractor agreement for freelancers and short engagements.",
            "jurisdictions": [
              "NG",
              "US-DE"
            ],
            "review_status": "draft"
          }
        ]
      },
      {
        "key": "fundraising",
        "label": "Fundraising",
        "note": "Standard instruments only. Anything negotiated belongs with a lawyer.",
        "templates": [
          {
            "key": "safe",
            "name": "SAFE (Simple Agreement for Future Equity)",
            "one_liner": "A plain-language SAFE-style agreement for an early investment.",
            "jurisdictions": [
              "GENERAL"
            ],
            "review_status": "draft"
          }
        ]
      }
    ],
    "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it."
  },
  "meta": null
}
```

## 3. `GET /legal/templates/{key}`: one template with this workspace's form

`data.sections` is a list of **heading strings**. `data.form.sections` is a list of **objects** with
the rendered text. Same name, two levels, two shapes. `disclaimer` also appears at both levels.

`form.fields[].type` is `text`, `longtext` or `date`. A required field with no value is listed in
`form.unfilled_required`; in the rendered text it shows as `[Field label]`.

`form.fields[].source` is `profile`, `system`, `template` (a default), `formation`, or `null`
(empty). The Documents generator can also return `account` (the founder's name).

`200` · capture `detail_nda_no_formation.json`

```json
{
  "data": {
    "key": "nda",
    "name": "One-way NDA",
    "one_liner": "A one-way NDA for sharing confidential information with a partner, investor or contractor.",
    "jurisdictions": [
      "NG",
      "US-DE"
    ],
    "review_status": "draft",
    "group": "ndas",
    "kind": "nda",
    "sections": [
      "Parties",
      "Purpose",
      "Confidential Information",
      "Obligations of the Receiving Party",
      "Exclusions",
      "Term",
      "Return or Destruction",
      "Remedies",
      "Governing Law",
      "Signatures"
    ],
    "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it.",
    "form": {
      "template_key": "nda",
      "fields": [
        {
          "key": "disclosing_party",
          "label": "Disclosing party",
          "type": "text",
          "required": true,
          "value": "Cofoundaz Legal Slice 3",
          "state": "filled",
          "source": "profile",
          "ai_draftable": false
        },
        {
          "key": "receiving_party",
          "label": "Receiving party",
          "type": "text",
          "required": true,
          "value": "",
          "state": "empty",
          "source": null,
          "ai_draftable": false
        },
        {
          "key": "effective_date",
          "label": "Effective date",
          "type": "date",
          "required": false,
          "value": "2026-12-16",
          "state": "filled",
          "source": "system",
          "ai_draftable": false
        },
        {
          "key": "purpose",
          "label": "Purpose of sharing",
          "type": "longtext",
          "required": true,
          "value": "",
          "state": "empty",
          "source": null,
          "ai_draftable": false
        },
        {
          "key": "term_years",
          "label": "Confidentiality period (years)",
          "type": "text",
          "required": false,
          "value": "2",
          "state": "filled",
          "source": "template",
          "ai_draftable": false
        },
        {
          "key": "governing_law",
          "label": "Governing law",
          "type": "text",
          "required": true,
          "value": "",
          "state": "empty",
          "source": null,
          "ai_draftable": false
        }
      ],
      "sections": [
        {
          "key": "parties",
          "heading": "Parties",
          "value": "This Non-Disclosure Agreement is made on 2026-12-16 between Cofoundaz Legal Slice 3 (the \"Disclosing Party\") and [Receiving party] (the \"Receiving Party\").",
          "state": "filled",
          "source": "template",
          "ai_draftable": false
        },
        {
          "key": "signatures",
          "heading": "Signatures",
          "value": "Signed for Cofoundaz Legal Slice 3:\n\nName: ______________________\nTitle: ______________________\nSignature: ___________________\nDate: ______________________\n\nSigned for [Receiving party]:\n\nName: ______________________\nTitle: ______________________\nSignature: ___________________\nDate: ______________________",
          "state": "filled",
          "source": "template",
          "ai_draftable": false
        }
      ],
      "unfilled_required": [
        "receiving_party",
        "purpose",
        "governing_law"
      ],
      "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it.",
      "ai_available": false
    }
  },
  "meta": null
}
```

_Trimmed: `data.form.sections` holds all ten sections; only the first and last are shown. The full
body is in the capture._

### `governing_law` fills from Formation

It is the jurisdiction of the formation step ticked most recently: `"Nigeria"` or
`"the State of Delaware, USA"`. With none it is empty and required. The same field after ticking a
Nigerian step (`detail_nda_after_formation.json`; the Delaware wording is covered by a unit test,
not this run):

```json
{
  "key": "governing_law",
  "label": "Governing law",
  "type": "text",
  "required": true,
  "value": "Nigeria",
  "state": "filled",
  "source": "formation",
  "ai_draftable": false
}
```

## 4. Creating the document

There is **no Legal generate endpoint yet** (slice L3-C). Today a draft is created through the
existing Documents route, `POST /documents/templates/{key}/instantiate` with
`{"values": {...}}`; it returns `data.document`, `data.form` and `data.ai` (legal templates have no
AI sections). See `fe-integration-guide-documents-templates-export.md`.

The flag-on run created a Mutual NDA this way (`documents_instantiate_mutual_nda_flag_on.json`):
`201`, `data.document.kind` = `"nda"`, `data.document.template_key` =
`"mutual_nda"`, `data.ai` = `{"status": "not_requested", "job_id": null, "sections": []}`.

Four new `kind` values can now appear on documents: `employment_offer`, `convertible_note`,
`ip_assignment`, `services_agreement`. Give them labels wherever Documents shows a kind.

The Documents catalogue card for the same template (different keys: `description`, not `one_liner`):

```json
{
  "key": "mutual_nda",
  "name": "Mutual NDA",
  "description": "Two-way confidentiality for partners and pilots.",
  "kind": "nda",
  "category": "Legal",
  "sections": [
    "Parties",
    "Purpose",
    "Confidential Information",
    "Obligations of Each Party",
    "Exclusions",
    "No Licence or Commitment",
    "Term",
    "Return or Destruction",
    "Remedies",
    "Governing Law",
    "Signatures"
  ],
  "disclaimer": "This document is a draft template provided for convenience and is not legal advice. Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it."
}
```

## 5. Errors

Hidden draft, flag off:

`404` · capture `detail_mutual_nda_flag_off.json`

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

Unknown key:

`404` · capture `detail_unknown_404.json`

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

`founder_agreement` and non-legal keys such as `business_plan` are the same 404 on the Legal route
(`detail_founder_agreement_404.json`, `detail_business_template_404.json`).

Role outside Legal:

`403` · capture `list_mentor_403.json`

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

No token:

`401` · capture `list_no_token_401.json`

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Not authenticated.",
    "field_errors": []
  }
}
```

A workspace you are not a member of is a **403** here, not a 404, because no resource is named:

`403` · capture `list_foreign_workspace_403.json`

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

## 6. State and polling

None. Both routes are synchronous reads; there are no jobs and no rate limit specific to them.

## 7. What the FE must do

- Show `disclaimer` on the gallery and the generator, and keep the banner on every generated draft.
- Never present a template as lawyer-approved.
- Handle a 404 on a template key that was listed on staging but is hidden in production.
- Show the Fundraising `note` verbatim under that group.

## 8. Verification

| Behaviour | Verified live |
|---|---|
| Catalogue, flag on and off | yes |
| Legal advisor reads the catalogue; mentor 403; no token 401; foreign workspace 403 | yes |
| Detail form, auto-fill from profile and Formation (Nigeria) | yes |
| 404 for hidden, unknown, founder agreement, business template | yes |
| Documents instantiate of a new draft, flag on (201) and off (404) | yes |
| `governing_law` for Delaware | no: unit test `tests/api/test_legal_templates.py` |
| team_member and the accountant, business_consultant, investor roles | no: unit tests |
| Export of a new draft to PDF or DOCX | no: same export path as the four existing drafts |
