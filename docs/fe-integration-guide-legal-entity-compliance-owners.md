# FE integration guide: Legal entity card, compliance owners and linked documents (API L3-D)

Module 13 Legal & Compliance, slice 3, the slice-1 fold-ins (gap rows 8 and 22). API slice **L3-D**
(`feature/legal-s3-foldins`, migration `0116_legal_foldins`). Design: FE repo
`docs/superpowers/specs/2026-12-16-legal-slice3-design.md` section 9 (D-LEG-31, D-LEG-32, D-LEG-33, accepted
2026-12-16). Rows 9, 15 and 21 stay deferred (D-LEG-33).

**Every body below is pasted verbatim from a live run** against a running API on a scratch stack:
`e2e/test_legal_foldins.py::test_legal_foldins_journey`, captures in `e2e/_captures/legal_foldins/` (one run,
2026-12-17; the file name carries the HTTP status). Ids, timestamps and the due date are from that run; names are
placeholders. Nothing was canned and nothing was set in the database: every state came from a real route. What the
run did not exercise is listed in the table at the end.

## 1. What this is, in FE terms

- **Entity card.** On `/legal`, once Formation is complete (or whenever the founder wants), a card shows the company's
  legal entity: name, type, registration number, formed date, jurisdiction. The founder edits it in place. The same
  data fills `governing_law`, entity name and registration number into contract templates (section 5).
- **Owner on a filing.** Each compliance item can have one owner, a founder or team member. Show the owner on the row,
  filter the calendar by owner, and let a writer change or clear it. A new owner gets a notification.
- **Linked documents on a filing.** Each item can have documents and uploaded files from Documents attached (the filing
  receipt, the resolution). Show them on the item, let a writer add and remove them.

## 2. Roles

| Role | Entity: read | Entity: save | Items: read (owner, links) | Owner, links: write |
|---|---|---|---|---|
| founder, team member | yes | yes | yes, full | yes |
| legal advisor | yes | **403** | yes, but a link shows only that it exists (section 4.4) | **403** |
| mentor, accountant, consultant, investor | **403** | **403** | **403** | **403** |

Another workspace's item or link id is a **404**, never a 403.

## 3. Entity card

### 3.1 `GET /api/v1/legal/entity`

Before anything is saved, `entity` is `null` (present, not absent). `options` always carries both dropdown lists, so
hard-code neither. Send `code` back, render `name` or `label`.

```json
{
  "data": {
    "entity": null,
    "options": {
      "jurisdictions": [
        {
          "code": "NG",
          "name": "Nigeria"
        },
        {
          "code": "US-DE",
          "name": "Delaware, USA"
        }
      ],
      "entity_types": [
        {
          "code": "private_limited",
          "label": "Private limited company"
        },
        {
          "code": "public_limited",
          "label": "Public limited company"
        },
        {
          "code": "business_name",
          "label": "Registered business name"
        },
        {
          "code": "llp",
          "label": "Limited liability partnership"
        },
        {
          "code": "incorporated_trustees",
          "label": "Incorporated trustees"
        },
        {
          "code": "c_corp",
          "label": "C corporation"
        },
        {
          "code": "llc",
          "label": "Limited liability company"
        },
        {
          "code": "other",
          "label": "Other"
        }
      ]
    }
  },
  "meta": null
}
```

### 3.2 `PUT /api/v1/legal/entity`

Writers only. **PUT replaces the whole card**: send every field the form shows; an optional field you omit is
**cleared**. The first PUT creates the card, later ones replace it. Request:

```json
{
  "jurisdiction": "NG",
  "entity_type": "private_limited",
  "name": "Placeholder Startup Ltd",
  "reg_no": "RC 0000000",
  "formed_on": "2025-03-14"
}
```

Response 200 (the same body is returned by the following `GET`):

```json
{
  "data": {
    "entity": {
      "jurisdiction": "NG",
      "jurisdiction_name": "Nigeria",
      "entity_type": "private_limited",
      "entity_type_label": "Private limited company",
      "name": "Placeholder Startup Ltd",
      "reg_no": "RC 0000000",
      "formed_on": "2025-03-14",
      "updated_at": "2026-12-17T11:36:58.659763+00:00"
    },
    "options": {
      "jurisdictions": [
        {
          "code": "NG",
          "name": "Nigeria"
        },
        {
          "code": "US-DE",
          "name": "Delaware, USA"
        }
      ],
      "entity_types": [
        {
          "code": "private_limited",
          "label": "Private limited company"
        },
        {
          "code": "public_limited",
          "label": "Public limited company"
        },
        {
          "code": "business_name",
          "label": "Registered business name"
        },
        {
          "code": "llp",
          "label": "Limited liability partnership"
        },
        {
          "code": "incorporated_trustees",
          "label": "Incorporated trustees"
        },
        {
          "code": "c_corp",
          "label": "C corporation"
        },
        {
          "code": "llc",
          "label": "Limited liability company"
        },
        {
          "code": "other",
          "label": "Other"
        }
      ]
    }
  },
  "meta": null
}
```

Omitting the optional fields (request `{"jurisdiction": "US-DE", "entity_type": "c_corp", "name": "Placeholder Inc"}`):

```json
{
  "data": {
    "entity": {
      "jurisdiction": "US-DE",
      "jurisdiction_name": "Delaware, USA",
      "entity_type": "c_corp",
      "entity_type_label": "C corporation",
      "name": "Placeholder Inc",
      "reg_no": null,
      "formed_on": null,
      "updated_at": "2026-12-17T11:36:59.025359+00:00"
    },
    "options": {
      "jurisdictions": [
        {
          "code": "NG",
          "name": "Nigeria"
        },
        {
          "code": "US-DE",
          "name": "Delaware, USA"
        }
      ],
      "entity_types": [
        {
          "code": "private_limited",
          "label": "Private limited company"
        },
        {
          "code": "public_limited",
          "label": "Public limited company"
        },
        {
          "code": "business_name",
          "label": "Registered business name"
        },
        {
          "code": "llp",
          "label": "Limited liability partnership"
        },
        {
          "code": "incorporated_trustees",
          "label": "Incorporated trustees"
        },
        {
          "code": "c_corp",
          "label": "C corporation"
        },
        {
          "code": "llc",
          "label": "Limited liability company"
        },
        {
          "code": "other",
          "label": "Other"
        }
      ]
    }
  },
  "meta": null
}
```

| Field | Rule |
|---|---|
| `jurisdiction` | required, one of `options.jurisdictions[].code` |
| `entity_type` | required, one of `options.entity_types[].code` |
| `name` | required, trimmed, 1 to 200 characters |
| `reg_no` | optional, trimmed, 1 to 60 characters, `null` clears |
| `formed_on` | optional ISO date, **not in the future** (UTC today is allowed), `null` clears |

`jurisdiction` is the entity's own and is independent of the Formation checklist's jurisdiction.

### 3.3 Errors (all 422, shape `error.field_errors[]`)

Unsupported jurisdiction (`FR`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "That jurisdiction isn't supported.",
    "field_errors": [
      {
        "field": "jurisdiction",
        "message": "That jurisdiction isn't supported."
      }
    ]
  }
}
```

Unknown type (`cooperative`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "That entity type isn't one we offer.",
    "field_errors": [
      {
        "field": "entity_type",
        "message": "That entity type isn't one we offer."
      }
    ]
  }
}
```

Future date:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The formation date can't be in the future.",
    "field_errors": [
      {
        "field": "formed_on",
        "message": "The formation date can't be in the future."
      }
    ]
  }
}
```

Blank name (`"   "`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "name",
        "message": "String should have at least 1 character"
      }
    ]
  }
}
```

Not a date (`"last year"`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "formed_on",
        "message": "Input should be a valid date or datetime, input is too short"
      }
    ]
  }
}
```

Empty body (note: one entry per missing field, and this is the framework's message, not ours):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "jurisdiction",
        "message": "Field required"
      },
      {
        "field": "entity_type",
        "message": "Field required"
      },
      {
        "field": "name",
        "message": "Field required"
      }
    ]
  }
}
```

Legal advisor save, and mentor read:

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

## 4. Compliance items: owner and linked documents

Every compliance item response (`POST`, `GET` one, `GET` list, `PATCH`, proof upload, and both link routes) now carries
three **additional** fields. All existing fields are unchanged.

| Field | Meaning |
|---|---|
| `owner_id` | uuid string, or `null` when unowned |
| `owner` | `null` when unowned, else `{id, name, active}`. `name` is the profile name, or `"A team member"` when they have none, never an email. `active: false` means the member has since left or changed role: show "Former member" and offer a new owner |
| `links` | array, `[]` when none (never absent) |

**Field-nesting trap:** `owner_id` is a top-level string and also appears as `owner.id`. Use `owner_id` to send,
`owner` to display. `PATCH` takes `owner_id` only.

### 4.1 Create with an owner, and create without

`POST /api/v1/legal/compliance-items` accepts an optional `owner_id`. Unowned:

```json
{
  "data": {
    "id": "475e7789-28eb-4aff-8fe7-568d4e9ca210",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": null,
    "owner": null,
    "links": [],
    "created_at": "2026-12-17T11:37:04.103266+00:00",
    "updated_at": "2026-12-17T11:37:04.103266+00:00"
  },
  "meta": null
}
```

Owned (request adds `"owner_id": "<team member id>"`):

```json
{
  "data": {
    "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
    "owner": {
      "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
      "name": "A team member",
      "active": true
    },
    "links": [],
    "created_at": "2026-12-17T11:37:04.856698+00:00",
    "updated_at": "2026-12-17T11:37:04.856698+00:00"
  },
  "meta": null
}
```

### 4.2 Change and clear the owner (`PATCH /api/v1/legal/compliance-items/{id}`)

- Send `{"owner_id": "<uuid>"}` to assign or change.
- Send `{"owner_id": null}` to **clear**.
- **Omit** the field and the owner is untouched (verified: a title-only PATCH kept the owner).
- Sending the **current** owner again is always accepted, even if they have since left, so an unrelated edit is never
  blocked by a stale owner.

Clear:

```json
{
  "data": {
    "id": "475e7789-28eb-4aff-8fe7-568d4e9ca210",
    "title": "Annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": null,
    "owner": null,
    "links": [],
    "created_at": "2026-12-17T11:37:04.103266+00:00",
    "updated_at": "2026-12-17T11:37:07.475181+00:00"
  },
  "meta": null
}
```

When a recurring item is marked done, the next occurrence **keeps the owner** (verified by a unit test, not in the live
run).

### 4.3 Owner errors (422, `field: "owner_id"`)

The owner must be an **active founder or team member of this workspace**. A legal advisor, a mentor, a member of
another workspace, an unknown id and a removed member all get the same answer, so the message never says who exists.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The owner must be a founder or team member of this workspace.",
    "field_errors": [
      {
        "field": "owner_id",
        "message": "The owner must be a founder or team member of this workspace."
      }
    ]
  }
}
```

The mentor, the unknown id and the removed member returned the identical body (captures `item_owner_mentor_422`,
`item_owner_unknown_422`, `item_owner_removed_member_422`). A malformed id is the framework's 422:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "owner_id",
        "message": "Input should be a valid UUID, invalid character: found `n` at 1"
      }
    ]
  }
}
```

### 4.4 Filter the calendar by owner

`GET /api/v1/legal/compliance-items?owner_id=<uuid>` returns only that member's items (combines with `status`,
`date_from`, `date_to`). There is no "unowned" filter and no `me` shortcut: send the signed-in user's id.

```json
{
  "data": {
    "compliance_items": [
      {
        "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
        "title": "CAC annual return",
        "authority": "CAC",
        "due_on": "2027-01-06",
        "status": "open",
        "derived_status": "upcoming",
        "done_at": null,
        "proof_url": null,
        "recurrence": "none",
        "previous_item_id": null,
        "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
        "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
        "owner": {
          "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
          "name": "A team member",
          "active": true
        },
        "links": [],
        "created_at": "2026-12-17T11:37:04.856698+00:00",
        "updated_at": "2026-12-17T11:37:04.856698+00:00"
      }
    ]
  },
  "meta": null
}
```

### 4.5 Linked documents

`POST /api/v1/legal/compliance-items/{id}/links`, writers only. Body: **exactly one** of `document_id` (a rich
document) or `file_id` (an uploaded file). The response is the **whole item**, so redraw the row from it.

- Linking the same document or file twice is **not an error**: 200, one link (capture
  `link_add_same_document_again_200`).
- Only live items of **this workspace** can be linked. A trashed, foreign or unknown id is a **404**.
- A link is a reference. Trashing the document keeps the link and sets `trashed: true`; restoring it clears that.
  Hard-deleting the document, or deleting the item, removes the link (unit tests).

Link entry fields: `id` (the link's own id, use it to remove), `kind` (`"document"` or `"file"`), `document_id` /
`file_id` (the other is `null`), `name` (document title or file name), `trashed`, `created_at`.

After linking a document, then a file (this is the second response, so both are present):

```json
{
  "data": {
    "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
    "owner": {
      "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
      "name": "A team member",
      "active": true
    },
    "links": [
      {
        "id": "9c953365-5f7b-44ab-838d-300542bb4cac",
        "kind": "document",
        "document_id": "32b79119-1877-40ce-9003-f5fcda66996e",
        "file_id": null,
        "name": "Board resolution",
        "trashed": false,
        "created_at": "2026-12-17T11:37:09.697562+00:00"
      },
      {
        "id": "5390348e-efcf-465a-a771-9f26065e817a",
        "kind": "file",
        "document_id": null,
        "file_id": "850d6a18-d1eb-4a81-8a22-e91f44a6d928",
        "name": "cac-form-7.pdf",
        "trashed": false,
        "created_at": "2026-12-17T11:37:10.474115+00:00"
      }
    ],
    "created_at": "2026-12-17T11:37:04.856698+00:00",
    "updated_at": "2026-12-17T11:37:04.856698+00:00"
  },
  "meta": null
}
```

`DELETE /api/v1/legal/compliance-items/{id}/links/{link_id}`, writers only, returns the whole item:

```json
{
  "data": {
    "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
    "owner": {
      "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
      "name": "A team member",
      "active": true
    },
    "links": [
      {
        "id": "5390348e-efcf-465a-a771-9f26065e817a",
        "kind": "file",
        "document_id": null,
        "file_id": "850d6a18-d1eb-4a81-8a22-e91f44a6d928",
        "name": "cac-form-7.pdf",
        "trashed": false,
        "created_at": "2026-12-17T11:37:10.474115+00:00"
      }
    ],
    "created_at": "2026-12-17T11:37:04.856698+00:00",
    "updated_at": "2026-12-17T11:37:04.856698+00:00"
  },
  "meta": null
}
```

Removing a link that is already gone (or never was) is a 404:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

Errors:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "",
        "message": "Value error, send exactly one of document_id or file_id"
      }
    ]
  }
}
```

(Sending both ids returned the same 422, capture `link_add_both_ids_422`. Note the `field` is an empty string: show the
message at form level.)

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Not found.",
    "field_errors": []
  }
}
```

Another workspace's item returns the same 404 (`link_add_other_workspace_404`); a legal advisor returns 403
(`link_add_legal_advisor_403`).

### 4.6 What a legal advisor sees

An advisor reads the calendar but not the founder's Documents. Their `links` entries keep `id`, `kind` and
`created_at`, and everything else is `null`. Render "1 linked document" without a name or a link:

```json
{
  "data": {
    "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
    "owner": {
      "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
      "name": "A team member",
      "active": true
    },
    "links": [
      {
        "id": "9c953365-5f7b-44ab-838d-300542bb4cac",
        "kind": "document",
        "document_id": null,
        "file_id": null,
        "name": null,
        "trashed": null,
        "created_at": "2026-12-17T11:37:09.697562+00:00"
      },
      {
        "id": "5390348e-efcf-465a-a771-9f26065e817a",
        "kind": "file",
        "document_id": null,
        "file_id": null,
        "name": null,
        "trashed": null,
        "created_at": "2026-12-17T11:37:10.474115+00:00"
      }
    ],
    "created_at": "2026-12-17T11:37:04.856698+00:00",
    "updated_at": "2026-12-17T11:37:04.856698+00:00"
  },
  "meta": null
}
```

### 4.7 A removed owner

After the owner was removed from the workspace the item still reads, with `owner.active` false:

```json
{
  "data": {
    "id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
    "title": "CAC annual return",
    "authority": "CAC",
    "due_on": "2027-01-06",
    "status": "open",
    "derived_status": "upcoming",
    "done_at": null,
    "proof_url": null,
    "recurrence": "none",
    "previous_item_id": null,
    "created_by": "726de4be-ab7f-469f-9cfc-374a98a04178",
    "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
    "owner": {
      "id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
      "name": "A team member",
      "active": false
    },
    "links": [
      {
        "id": "5390348e-efcf-465a-a771-9f26065e817a",
        "kind": "file",
        "document_id": null,
        "file_id": "850d6a18-d1eb-4a81-8a22-e91f44a6d928",
        "name": "cac-form-7.pdf",
        "trashed": false,
        "created_at": "2026-12-17T11:37:10.474115+00:00"
      }
    ],
    "created_at": "2026-12-17T11:37:04.856698+00:00",
    "updated_at": "2026-12-17T11:37:04.856698+00:00"
  },
  "meta": null
}
```

## 5. Template auto-fill (no FE change)

Saving the entity changes what contract templates pre-fill, through the existing `GET /legal/templates/{key}` form
state:

| Template spec | Filled from | `source` returned |
|---|---|---|
| `legal.jurisdiction` (governing law) | the entity's jurisdiction, else the latest ticked Formation step | `"legal_entity"`, else `"formation"` |
| `legal.entity_name` | the entity's `name` | `"legal_entity"` |
| `legal.reg_no` | the entity's `reg_no` | `"legal_entity"` |

The FE should label an auto-filled value by its `source`; add `legal_entity` ("From your company details") to the map
that already handles `formation`. No shipped template uses `legal.entity_name` or `legal.reg_no` yet, so today only the
governing-law field changes.

## 6. Notifications

### 6.1 `legal.compliance.assigned` (new)

Sent to the **new owner only**, when a filing is created with them as owner or reassigned to them. Not sent to the
person who assigned it, when someone assigns themself, when the same owner is re-sent, or when the owner is cleared.
In-app (and email per the member's Legal category switch, like the other Legal reminders). Verbatim from the live run
(`GET /notifications` as the new owner; the other two rows are unrelated team notifications):

```json
{
  "data": {
    "notifications": [
      {
        "id": "06fcb423-6596-4a1d-b435-4d6896d06afb",
        "type": "legal.compliance.assigned",
        "title": "You now own the filing: CAC annual return",
        "body": "Due 2027-01-06",
        "data": {
          "href": "/legal",
          "title": "CAC annual return",
          "due_on": "2027-01-06",
          "item_id": "1f3d84dd-f1fc-4e6e-ae86-00e733e877af",
          "owner_id": "0b796a3d-3a3c-4311-9f9c-b01a5712d6c5",
          "startup_id": "27caa066-a010-40b8-8ba8-dc15d8018f26"
        },
        "read": false,
        "archived": false,
        "priority": "normal",
        "module": "legal",
        "created_at": "2026-12-17T11:37:04.856698+00:00"
      },
      {
        "id": "de55d5b3-a615-4bbd-9176-8d860a3210b7",
        "type": "workspace.member.joined",
        "title": "A new member joined your workspace",
        "body": "",
        "data": {
          "role": "mentor",
          "user_id": "0a20820a-90c4-439d-af84-d0cefe0e7a31",
          "startup_id": "27caa066-a010-40b8-8ba8-dc15d8018f26"
        },
        "read": false,
        "archived": false,
        "priority": "normal",
        "module": "team",
        "created_at": "2026-12-17T11:36:54.454856+00:00"
      },
      {
        "id": "6ade0fcf-4ade-4d0d-9bcf-8d9d937caaa0",
        "type": "workspace.member.joined",
        "title": "A new member joined your workspace",
        "body": "",
        "data": {
          "role": "legal_advisor",
          "user_id": "454ee7ad-4d68-4c17-9d64-16375b0c720c",
          "startup_id": "27caa066-a010-40b8-8ba8-dc15d8018f26"
        },
        "read": false,
        "archived": false,
        "priority": "normal",
        "module": "team",
        "created_at": "2026-12-17T11:36:53.287766+00:00"
      }
    ],
    "next_cursor": null
  },
  "meta": null
}
```

`data.href` is `/legal`. There is no per-item deep link yet.

### 6.2 Due and overdue reminders reach the owner

The existing `legal.compliance.due_soon` and `legal.compliance.overdue` reminders go to **every founder, team member
and legal advisor** of the workspace (unchanged), so the owner already receives them. This slice adds `owner_id` to the
reminder's `data`, so the FE can mark "yours". **Not exercised live**: reminders are produced by the scheduler on a
timer; covered by a unit test that publishes the event and asserts the owner and the payload.

## 7. UX consequences to surface

- **PUT clears what you leave out.** The entity form must always send every field it shows, including the empty ones,
  or a previously saved registration number silently disappears.
- **A reassigned filing notifies the new owner.** Show the owner on the row so the change is visible to everyone else.
- **A former owner is not a blocker.** `owner.active: false` items still save other edits. Prompt for a new owner
  instead of showing an error.
- **Documents can vanish from under a link.** `trashed: true` means the document is in the Documents bin: show it
  struck through or labelled, and keep the remove action.
- **The advisor sees no document names.** Do not render a name placeholder for `name: null`; show a count only.

## 8. Verification table

| Behaviour | How verified |
|---|---|
| Entity GET empty, PUT create, GET, PUT replace clears optional fields | **live** |
| Entity 422s: jurisdiction, type, future date, blank name, bad date, empty body | **live** |
| Entity roles: team member saves, advisor reads and is 403 on save, mentor 403, other workspace sees own empty card | **live** (+ unit for every forbidden role) |
| Entity auto-fill into template form state (`legal_entity` source) | unit only. **Not live**: needs a template that uses the specs; the shape follows the existing `formation` source |
| Item create with and without owner; assign, reassign, clear, omit = unchanged | **live** |
| Owner 422: advisor, mentor, unknown id, bad shape, removed member | **live** (+ unit: stranger from another workspace, suspended member) |
| Filter by `owner_id` | **live** |
| Owner `active: false` after removal; stale owner re-sent is accepted | owner removal **live**; the re-send exception unit only |
| Recurring series keeps its owner | unit only |
| Link add document, add file, repeat is a no-op, remove, remove again 404 | **live** |
| Link 422 (none, both) and 404 (unknown, other workspace); advisor 403 | **live** |
| Advisor's reduced link view | **live** |
| Trashed document keeps its link and reads `trashed: true`; hard delete and item delete drop the link | unit only |
| `legal.compliance.assigned` to the new owner only, not the assigner, not on self-assign or repeat | owner receives, assigner does not: **live**. Self-assign and repeat: unit only |
| Reminders reach the owner and carry `owner_id` | unit only (scheduler timer not run live) |
| Email delivery of `legal.compliance.assigned` | **not verified** (mail backend not exercised for this event) |
