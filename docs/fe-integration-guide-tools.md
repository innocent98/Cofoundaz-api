# FE integration guide: Tools directory (API slice A)

Design: FE repo `docs/superpowers/specs/2026-12-18-tools-directory-design.md` (D-TOOL-1..7, accepted 2026-12-18).
SOP: `docs/sop/2026-12-18-tools-directory-api.md`.

**Every body below is copied from a live capture** taken by `e2e/test_tools.py::test_tools_journey` against a real
server (captures in `e2e/_captures/tools/`, one file per response, named in each heading). Long lists are trimmed
(marked `…`); no field was retyped or tidied. IDs and timestamps are from a throwaway local run: treat them as
placeholders. Gaps that could not be exercised live are marked **Not live-verified** where they appear.

## 1. What the feature is

**Tools** is one page listing tools a startup needs: logo, name, one-liner, category, a price label and a **Visit**
link. Listing is free. Tools made by people on our team are **Featured** at the top. Since migration `0121` (2026-12-18) none of the seeded tools carries a maker line; staff can still set one.
Paystack and Flutterwave also get a **Connect** button that opens `/finance/integrations`. Staff keep the list in
**Admin › Tools**.

- Every signed-in user sees the same list, in every role (founder, team member, mentor, investor, accountant, legal
  advisor, business consultant) and with no workspace at all. **No `X-Workspace-Id` header is needed.**
- The API never redirects. The FE opens the stored `url` itself, in a new tab, with `rel="noopener noreferrer"`.
- Seeded at launch (migration `0119_tools`, staff can change all of it): Luran AI and Note Taker (Featured),
  GitHub, Paystack and Flutterwave (both with Connect).

**Renamed 2026-12-18 (migration `0120_tools_note_taker_name`):** the seeded "Beyric Note Taker" is now **"Note Taker"**. Its slug stays `beyric-note-taker`.

**Seeded logos 2026-12-18 (migration `0122_tools_seed_logos`):** Luran AI, Note Taker, GitHub and Flutterwave have `logo_url` set to `/tools/logos/<slug>.png`, a path on the FE's own origin (files in the FE repo's `public/tools/logos/`). Paystack's is still `null` (initials). A logo staff upload later replaces the path with an absolute URL.

**Maker line removed 2026-12-18 (migration `0121_tools_drop_maker_line`):** Luran AI and Note Taker no longer carry "by Beyric"; `maker` is `null` on both, like every other seeded tool. Both stay `featured: true`. The list captures were refreshed after this change.

## 2. Founder side

### `GET /api/v1/tools?category=&q=`

Auth: any signed-in user (Bearer). Optional `category` (a key from `categories`) and `q` (≤80 chars, matches name,
one-liner or description, case-insensitive; `%` and `_` are literal). Order: **featured first, then staff's order,
then name**. At most 200 tools; there is no pagination. Hidden tools never appear.

`categories` comes back on every call: use it to draw the chips, in that order, with `label` as the text.

`list_founder.json` (trimmed to 2 of 5 tools and 2 of 14 categories):

```json
{
  "data": {
    "tools": [
      {
        "id": "1b749dfc-7514-4f3b-be33-4ffa7bee907a",
        "slug": "luran-ai",
        "name": "Luran AI",
        "one_liner": "AI customer support agent that answers your customers on WhatsApp and web chat.",
        "description": null,
        "category": "customer_support",
        "category_label": "Customer support",
        "price": "paid",
        "url": "https://www.luranai.com",
        "logo_url": "/tools/logos/luran-ai.png",
        "featured": true,
        "maker": null,
        "connect_route": null,
        "earns_commission": false
      },
      {
        "id": "e5ca5f31-dd1a-4d0b-a741-c8ded72ce86a",
        "slug": "beyric-note-taker",
        "name": "Note Taker",
        "one_liner": "Joins your Google Meet and Zoom calls and writes clear notes.",
        "description": null,
        "category": "meetings_notes",
        "category_label": "Meetings & notes",
        "price": "paid",
        "url": "https://notes.beyrictech.com",
        "logo_url": "/tools/logos/beyric-note-taker.png",
        "featured": true,
        "maker": null,
        "connect_route": null,
        "earns_commission": false
      }
    ],
    "categories": [
      {
        "key": "accounting_finance",
        "label": "Accounting & finance"
      },
      {
        "key": "payments",
        "label": "Payments"
      }
    ]
  },
  "meta": null
}
```

The 14 category keys, in order: `accounting_finance`, `payments`, `banking`, `code_development`, `design`,
`marketing`, `sales_crm`, `customer_support`, `meetings_notes`, `productivity`, `legal_compliance`, `hr_payroll`,
`hosting_cloud`, `ai`.

Other captures: `list_investor.json` (an investor gets the identical list), `list_category_payments.json`
(`?category=payments` → Paystack, Flutterwave, both `"connect_route": "/finance/integrations"`),
`list_search_zoom.json` (`?q=zoom` → Note Taker only). No match (`list_search_empty.json`, categories trimmed): show the empty state and keep the chips.

```json
{
  "data": {
    "tools": [],
    "categories": [
      {
        "key": "accounting_finance",
        "label": "Accounting & finance"
      },
      …
    ]
  },
  "meta": null
}
```

Unknown category, 422 (`list_bad_category_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "query.category",
        "message": "Input should be 'accounting_finance', 'payments', 'banking', 'code_development', 'design', 'marketing', 'sales_crm', 'customer_support', 'meetings_notes', 'productivity', 'legal_compliance', 'hr_payroll', 'hosting_cloud' or 'ai'"
      }
    ]
  }
}
```

Signed out, 401 (`list_signed_out_401.json`):

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Not authenticated.",
    "field_errors": []
  }
}
```

### Drawing a card

| Field | Render |
|---|---|
| `price` | `free` → **Free**, `free_plan` → **Free plan**, `paid` → **Paid** |
| `featured` | `true` → the **Featured** pin and the Featured row |
| `maker` | when not null, show it verbatim as the maker line. No seeded tool has one since `0121`; staff may still set one. Never write "Built by Cofoundaz" anywhere (D-TOOL-4) |
| `connect_route` | when not null, show **Connect**, which navigates in-app to that route. Today it can only be `/finance/integrations` |
| `earns_commission` | `true` → "Cofoundaz may earn a commission" on the card (D-TOOL-6) |
| `logo_url` | `null` → a placeholder (initials). It is either an absolute URL (an Admin upload, Cloudinary on stage/prod) or, for seeded tools since `0122`, a same-origin path such as `/tools/logos/github.png` served from the FE's `public/` folder: use it as the `<img src>` as is. See the logo note in section 3 |
| `description` | optional, may be `null` |

### `POST /api/v1/tools/{id}/click` `{"kind": "visit" | "connect"}`

Auth: any signed-in user. Returns **204 with an empty body**. Rate limit: 60 per minute per user (a 429 beyond it).
Send `X-Workspace-Id` if you have one; a workspace the caller doesn't belong to is ignored, not an error.

**Fire and forget.** Open the link (or navigate for Connect) first, and send the click without awaiting it. A slow or
failed count must never block the visit, and the FE should not show any error for it.

`click_visit_204.json` (the status and body as captured):

```json
{
  "status": 204,
  "body": ""
}
```

Connect on a tool without Connect, 422 (`click_connect_without_route_422.json`):

```json
{
  "error": {
    "code": "TOOL_HAS_NO_CONNECT",
    "message": "This tool has no Connect button.",
    "field_errors": []
  }
}
```

Unknown or hidden tool, 404 (`click_unknown_tool_404.json`; a tool hidden after the page loaded gives the same):

```json
{
  "error": {
    "code": "TOOL_NOT_FOUND",
    "message": "No such tool.",
    "field_errors": []
  }
}
```

Bad `kind`, 422 (`click_bad_kind_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "kind",
        "message": "Input should be 'visit' or 'connect'"
      }
    ]
  }
}
```

**Not live-verified:** the 429 body. It is the app's shared rate-limit error (the same one every limited route
returns); the limit itself is proven by `tests/api/test_tools.py::test_click_is_rate_limited_per_user`.

## 3. Admin › Tools

Base `/api/v1/admin/tools`. Allowed: an **Admin with the `moderation` scope**, or a **Super Admin**. These routes are
not in the OpenAPI schema (like every Admin route).

**Every write needs a `reason`** of 10 to 500 characters (the same rule as the rest of Admin); ask for it in the
drawer or a confirm dialog. Each write leaves an audit row with the reason.

### Who is turned away

Anyone who is not active staff gets the **same 404 as an unknown route** (so the page doesn't reveal itself). This is
not the app's `error` envelope. `admin_list_non_staff_404.json`:

```json
{
  "detail": "Not Found"
}
```

An Admin without `moderation` gets 403 (`admin_list_without_moderation_403.json`):

```json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "You don't have permission to do that.",
    "field_errors": []
  }
}
```

### `GET /admin/tools`

Every tool, hidden ones included (`active: false`), in the founder order, with click counts. Same `categories` as
the founder list. `admin_list.json`, one tool (Paystack, after one visit and one connect click):

```json
{
  "id": "fb537456-c4e0-4d95-a8a8-1de4265caa5b",
  "slug": "paystack",
  "name": "Paystack",
  "one_liner": "Accept card, bank transfer and USSD payments, priced per transaction.",
  "description": null,
  "category": "payments",
  "category_label": "Payments",
  "price": "paid",
  "url": "https://paystack.com",
  "logo_url": null,
  "featured": false,
  "maker": null,
  "connect_route": "/finance/integrations",
  "earns_commission": false,
  "sort_order": 3,
  "active": true,
  "created_at": "2026-12-18T16:26:37.087575+00:00",
  "updated_at": "2026-12-18T16:26:37.087575+00:00",
  "clicks": {
    "last_7_days": 2,
    "last_30_days": 2,
    "all_time": 2
  }
}
```

`clicks` counts Visit and Connect together; there is no per-user view. `updated_at` is the "last edited" date for the
table (design §7).

### `POST /admin/tools` → 201

Body: `name` (≤80), `one_liner` (≤160), `category`, `price`, `url` (≤500), `reason`; optional `slug` (derived from
the name when left out; a clash gets `-2`, `-3`), `description` (≤1,000), `featured`, `maker` (≤60),
`connect_route`, `earns_commission`. Unknown fields are refused. The new tool goes last.

Request sent:

```json
{
  "name": "Linear de2c01",
  "one_liner": "Track issues and plan sprints with your team.",
  "description": "Issue tracking built for small product teams.",
  "category": "productivity",
  "price": "free_plan",
  "url": "https://linear.app",
  "earns_commission": true,
  "reason": "Founders asked for an issue tracker"
}
```

`admin_create_201.json`:

```json
{
  "data": {
    "id": "7c836a0b-713a-4a15-9ac7-94098aa85a31",
    "slug": "linear-de2c01",
    "name": "Linear de2c01",
    "one_liner": "Track issues and plan sprints with your team.",
    "description": "Issue tracking built for small product teams.",
    "category": "productivity",
    "category_label": "Productivity",
    "price": "free_plan",
    "url": "https://linear.app",
    "logo_url": null,
    "featured": false,
    "maker": null,
    "connect_route": null,
    "earns_commission": true,
    "sort_order": 5,
    "active": true,
    "created_at": "2026-12-18T16:27:02.219294+00:00",
    "updated_at": "2026-12-18T16:27:02.219294+00:00",
    "clicks": {
      "last_7_days": 0,
      "last_30_days": 0,
      "all_time": 0
    }
  },
  "meta": null
}
```

(The journey's tool name carries a random suffix so reruns don't clash.)

#### Validation errors (all 422, shown against the field)

| Capture | `field` | `message` |
|---|---|---|
| `admin_create_url_not_https_422.json` | `url` | `The link must start with https://.` |
| `admin_create_url_private_host_422.json` | `url` | `The link must point to a public website.` |
| `admin_create_connect_not_allowed_422.json` | `connect_route` | `Connect can only open one of: /finance/integrations.` |
| `admin_create_maker_names_cofoundaz_422.json` | `maker` | `The maker line can't name Cofoundaz as the maker.` |
| `admin_create_reason_too_short_422.json` | `reason` | `String should have at least 10 characters` |

Each has this shape (`admin_create_url_not_https_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please check the highlighted fields.",
    "field_errors": [
      {
        "field": "url",
        "message": "The link must start with https://."
      }
    ]
  }
}
```

Other messages, from the code (the 422 is unit-tested; the text is not captured): `url` can also give `The link can't
carry a username or password.` or `The link needs a website address after https://.`; a bad `slug` gives `Use
lowercase letters, numbers and single hyphens.`
**Connect is a choice, not free text:** draw it as a select with "None" and "/finance/integrations" (Finance ›
Integrations).

Name taken (ignoring case), 409 (`admin_create_duplicate_name_409.json`):

```json
{
  "error": {
    "code": "TOOL_NAME_TAKEN",
    "message": "A tool with that name is already listed.",
    "field_errors": []
  }
}
```

A slug taken gives 409 `TOOL_SLUG_TAKEN` (unit-tested, not captured; message from the code: "That slug is already
used by another tool.").
Show both against the field they name.

### `PATCH /admin/tools/{id}`

Send only what changed, plus `reason`. `description`, `maker` and `connect_route` accept `null` to clear them; a null
for any other field is a 422. Request sent:

```json
{"price": "paid", "maker": "by Linear Orbit", "reason": "Linear dropped its free plan"}
```

`admin_patch_200.json`:

```json
{
  "data": {
    "id": "7c836a0b-713a-4a15-9ac7-94098aa85a31",
    "slug": "linear-de2c01",
    "name": "Linear de2c01",
    "one_liner": "Track issues and plan sprints with your team.",
    "description": "Issue tracking built for small product teams.",
    "category": "productivity",
    "category_label": "Productivity",
    "price": "paid",
    "url": "https://linear.app",
    "logo_url": null,
    "featured": false,
    "maker": "by Linear Orbit",
    "connect_route": null,
    "earns_commission": true,
    "sort_order": 5,
    "active": true,
    "created_at": "2026-12-18T16:27:02.219294+00:00",
    "updated_at": "2026-12-18T16:27:02.266624+00:00",
    "clicks": {
      "last_7_days": 0,
      "last_30_days": 0,
      "all_time": 0
    }
  },
  "meta": null
}
```

Only a reason, 422 (`admin_patch_nothing_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Nothing to update.",
    "field_errors": []
  }
}
```

Unknown id: 404 `TOOL_NOT_FOUND` (same body as the click 404 above).

### `POST /admin/tools/{id}/hide` and `/show` `{"reason": "..."}`

Returns the tool (the same shape as PATCH) with `active` flipped. A hidden tool leaves the founder list at once and its
clicks 404; it stays in the Admin list. Captures: `admin_hide_200.json` (`"active": false`), `admin_show_200.json`
(`"active": true`).

### `PUT /admin/tools/order` `{"ids": [...], "reason": "..."}`

Send **every tool's id exactly once, hidden tools included**, in the new order. Returns `{"tools": [...]}`, the Admin
list in its new order (`admin_order_200.json`; after moving Linear to third place the order was Luran AI, Beyric
Note Taker, Linear, GitHub, Paystack, Flutterwave, `sort_order` 0 to 5).

**Featured still wins:** the founder list and the Admin list put featured tools first whatever their `sort_order`.
Order featured and non-featured tools in two groups in the UI so staff aren't surprised.

Missing, extra or repeated ids, 422 (`admin_order_mismatch_422.json`). Another staff member may have added a tool
since the page loaded: refetch and let them retry.

```json
{
  "error": {
    "code": "TOOL_ORDER_MISMATCH",
    "message": "Send every tool's id exactly once, hidden tools included. Refresh and try again.",
    "field_errors": []
  }
}
```

### `POST /admin/tools/{id}/logo` (multipart)

Form fields: `file` (PNG, JPEG or WebP, at most **1 MB**; the bytes must match the type) and `reason`. **No SVG.**
Returns the tool with `logo_url` set. `admin_logo_200.json` (the `logo_url` field):

```json
    "logo_url": "var/storage/tools/7c836a0b-713a-4a15-9ac7-94098aa85a31/6a745f821a9a411bb8ed2bb5b5d771c6.png",
```

**Not live-verified for its final form:** the e2e server stores files on local disk, so the captured `logo_url` is a
relative path. Staging and production use Cloudinary (`STORAGE_BACKEND=cloudinary`), where `logo_url` is an absolute
`https://res.cloudinary.com/...` URL, the same as the workspace logo. Render it as an image `src` either way.

SVG, 422 (`admin_logo_svg_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Logo must be a PNG, JPG or WebP image.",
    "field_errors": []
  }
}
```

Over 1 MB, 422 (`admin_logo_too_big_422.json`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Logo must be 1 MB or smaller.",
    "field_errors": []
  }
}
```

Bytes that don't match the type give 422, and a reason under 10 characters gives 422 (both unit-tested for the
status, not captured; the messages, from the code, are "That file isn't a valid image." and "Give a reason of 10 to
500 characters."). Check the size in the browser first.

## 4. Field-nesting traps

- **Two response shapes.** Founder tools have 14 fields; Admin tools add `sort_order`, `active`, `created_at`,
  `updated_at` and `clicks`. Don't reuse the Admin type for the founder card.
- **The click endpoint returns no JSON.** 204 with an empty body; don't call `.json()` on it.
- **Non-staff 404 is `{"detail": "Not Found"}`**, not the `error` envelope every other error uses.
- **Present-but-null.** `description`, `logo_url`, `maker` and `connect_route` are always present and `null` when
  unset; never absent.
- **List writes vs item writes.** Create, PATCH, hide, show and logo return one tool in `data`; reorder returns
  `data.tools` (an array).
- **`categories`** sits beside `tools` in `data` on both lists, not inside a tool.

## 5. UX the FE must surface

- Open **Visit** in a new tab with `rel="noopener noreferrer"`; send the click without awaiting it.
- Show "Cofoundaz may earn a commission" when `earns_commission` is true. Make no discount or perk claims.
- Never show "Built by Cofoundaz"; show `maker` only as staff typed it.
- Admin: ask for a reason on every write (create, edit, hide, show, reorder, logo) and show it is recorded.
- Admin: hiding a tool removes it from every founder's page at once; say so in the confirm.

## 6. Verification

| Behaviour | Status |
|---|---|
| Seeded list, featured first, maker line, Connect on Paystack/Flutterwave | Verified live |
| Same list for founder, team member, mentor, investor; no workspace header | Verified live |
| Category filter, search, empty result, bad category 422, signed-out 401 | Verified live |
| Click 204 (visit, connect), connect-without-route 422, unknown 404, bad kind 422, hidden tool 404 | Verified live |
| Click rate limit 60/min per user (429) | Unit test only (429 body not captured) |
| Non-staff 404, Admin without `moderation` 403 | Verified live |
| Admin list with click counts | Verified live (7/30-day windows: unit test with back-dated clicks) |
| Create 201, five validation 422s, duplicate name 409 | Verified live |
| Slug taken 409, other URL messages, bad slug | Unit test only |
| PATCH 200, nothing-to-update 422 | Verified live |
| Hide / show, founder list follows | Verified live |
| Reorder 200, mismatch 422 | Verified live |
| Logo PNG 200, SVG 422, over 1 MB 422 | Verified live (local storage path; Cloudinary URL form not live) |
| Logo JPEG / WebP 200, mismatched bytes 422 | Unit test only |
| Audit row with the reason on every write | Unit test only (audit rows are not exposed by these routes) |
