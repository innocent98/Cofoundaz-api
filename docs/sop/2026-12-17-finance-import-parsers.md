# Finance import IMP-A: statement parsers (API, no endpoints)

## What shipped
Pure, fixture-tested parsers for the Finance spreadsheet import: a bounded stdlib XLSX reader, a bounded CSV reader,
date and amount parsing, skip rules, header-row detection, mapping suggestion and the layout fingerprint. No endpoint,
no migration, nothing touches the database. Branch `feature/finance-import-a`, **stacked on `feature/finance-import-0`
(IMP-0, API #283)**. PR to `develop`, not merged; lead Opus review before IMP-B.

Design: FE repo `docs/superpowers/specs/2026-12-17-finance-spreadsheet-import-design.md` sections 3, 4, 7 and 14.

## Why
IMP-B's upload, mapping and preview endpoints need a grid of cells and every row parsed into a status. Upload parsing is
the security-sensitive part (zip bombs, XML entities, path tricks in a file the founder controls), so it ships alone,
reviewed before any endpoint can reach it.

## How
| Decision | Choice | Why |
|---|---|---|
| XLSX library | none: `zipfile` + `xml.etree.ElementTree.iterparse` | Design 7 / no new package; `openpyxl` parses DTDs safely only with `defusedxml` (not installed) |
| Zip checks | central directory first (≤100 entries, ≤40 MB total, ≤25 MB per part, ratio ≤100:1, no encrypted entries, no duplicate names), then a **running byte count** per part against its declared size and a whole-file budget | Directory sizes can lie; zipfile's own CRC check is a second line |
| Ratio floor | the 100:1 ratio applies to entries over 64 KB | A tiny XML part can compress past 100:1 and cannot be a bomb; refusing those would refuse real files. **Deviation from the spec's wording, flagged for review** |
| DTD | any read part containing `<!DOCTYPE` or `<!ENTITY` refuses the file; UTF-16 BOM or NUL bytes refuse it too | Removes entity expansion and external entities; re-encoding cannot dodge the byte check |
| Parts read | workbook, workbook rels, shared strings, styles, the chosen sheet: nothing else is opened (test spies on `ZipFile.open`) | Macros, external links, pivot caches never touched |
| Rels targets | resolved inside `xl/`; refused: `..`, `\`, `:` (URLs, drive letters), external mode, non-normalised paths. Absolute `/xl/...` **accepted** | openpyxl and pandas write absolute `/xl/` targets; refusing them would refuse common files. **Deviation from "no absolute path", flagged for review** |
| Formulas | never evaluated; cached `<v>` used; none → empty + flag `formula_no_value` | Design 7 |
| Memory | each finished `<row>` cleared and detached; at most 5,030 rows kept, the rest only counted | 5 MB / 5,000-row caps stay flat |
| CSV | UTF-8 (BOM) then cp1252; NUL refused; delimiter sniffed among `, ; tab |`; 10,000-char field cap checked per field | `csv.field_size_limit` is process-global, so not changed |
| Amounts | `Decimal`; text with >2 decimals refused; XLSX numbers rounded half-up to the kobo; cap = `LEDGER_MAX_MINOR`, lowered here from ₦100bn to ₦10bn so a 5,000-row import's totals stay under 2^53 | Design 4.3; IMP-0 removed the ₦21.47m cap |
| Dates | column vote: any first part >12 → day-first, any second part >12 → month-first, both → numeric dates of the column are errors ("mix day/month and month/day"); undecided → day-first, `decided: false` for the FE switch | Design 4.2; month-name and ISO dates still read in a mixed column |
| Header detection | best of the first 30 rows scoring ≥2 header words, where the first of the next 3 rows with a value in the suggested date column parses as a date | The spec says "the next row"; a blank or wrapped line under the header broke that in testing |
| Header words | folded (case, punctuation, spaces) and currency tags dropped (`Debit (NGN)` → debit) | Design 4.1 |
| Row statuses | `ok`, `skipped` (repeated header, summary, zero), `error` (date, amount, currency, too large, type, both sides, no description, no date, no amount); continuation lines fold into the previous ok row | Design 4.4; dedupe statuses come in IMP-B |
| No amount | an error, not a skip | A wrong amount column must be visible, not silently dropped |
| Huge numbers | magnitude checked before any arithmetic; digits capped at 30 + 30, exponents at 3 digits; non-finite refused; decimal places counted on the text | A security review found `int(Decimal("1E999999999"))` would build a billion-digit integer, and `quantize` raised (a 500) past 28 digits |
| Flat memory | `_walk` detaches every finished element (a `<c>` or `<si>` keeps its children until it ends); at most 2,000,000 elements per part; the width check runs before an empty cell is skipped | Opus review M1: a 250 KB upload within the 100:1 ratio could expand to millions of retained elements (0.5-1 GB). Measured: a 3.3 MB part of 300k cells now peaks at 0.8 MB (114 MB kept whole) |
| Kept subtree | a `<c>` or `<si>` held whole may contain at most 4,096 descendants (`MAX_KEPT_DESCENDANTS`), else 422 IMPORT_UNREADABLE | Security review: one kept element with millions of children would defeat the flat walk (bounded only by the 2M element cap). Real cells have 2-3 children; a 1,000-run rich-text string (2,000) still reads |
| Sheets | at most 50; each distinct sheet part read once | Opus review M2: 600k `<sheet>` entries at one part meant 600k parses |
| Long numbers | never truncated; the amount parser refuses what it cannot read in full | Opus review L1: `5.000…0E+10` cut at 40 characters read as 5 |
| Delimiter sniff | `csv.Sniffer` sees at most 20 lines / 4 KB | Its regexes are super-linear on long input (security review) |

## What's involved
| Area | Path |
|---|---|
| Grid, limits, errors | `app/services/finance/sheet_import/cells.py` (`IMPORT_UNREADABLE`, `IMPORT_TOO_MANY_ROWS`, `IMPORT_MAPPING_INVALID`) |
| XLSX reader | `app/services/finance/xlsx_read.py` (beside the writer `xlsx.py`) |
| CSV reader | `app/services/finance/sheet_import/csv_read.py` |
| Dates, amounts, type column | `app/services/finance/sheet_import/values.py` |
| Header words, detection, suggestion, fingerprint | `app/services/finance/sheet_import/header.py` |
| Mapping + row parser | `app/services/finance/sheet_import/rows.py` (`Mapping`, `validate_mapping`, `parse_rows`) |
| Fixture builder | `tests/services/finance/sheet_helpers.py` (bank-shaped and hostile files built byte by byte; no real statements) |
| Tests | `tests/services/finance/test_sheet_values.py`, `test_sheet_readers.py`, `test_sheet_rows.py` |

## Verification
- 221 parser tests pass locally; coverage of the new modules 95-100% (`xlsx_read.py` 99%).
- Fixtures (design 14): GTBank-style XLSX (title rows, split debit/credit, repeated header, wrapped narration, summary
  and total rows), Access-style signed CSV with `dd-MMM-yy`, Zenith-style CSV with a DR/CR column and month-first
  dates, Excel-serial XLSX, 1904 XLSX, formulas with and without cached values.
- Hostile fixtures: ratio bomb, total-size bomb, too many entries, part over the per-part cap, a central directory
  that lies about a part's size, running budget exceeded, DTD / ENTITY / billion laughs in each of the five parts,
  UTF-16 part, `..` / absolute / drive / URL / external / non-normalised rels targets, out-of-range shared string,
  damaged XML, bad cell refs and row numbers, encrypted entries, duplicate names, OLE (`.xls` or password-protected),
  executable renamed `.csv`, NUL bytes, >50 columns, oversized cells, 5,001 data rows.
- `ruff`, `black`, `isort`, `mypy app` clean; pylint 9.91 on the new modules (CI gate 9.5).
- Not live: there is no endpoint in this slice; IMP-B's guide captures the parser's behaviour through the API.

## Operate / roll back
Nothing to deploy or migrate; nothing calls these modules yet. Revert the commit to roll back.

## Follow-ups
- IMP-B: upload (sniff, scan, store, 5 MB streaming cap), batches, preview, dedupe, confirm.
- Review asks (lead): the 64 KB ratio floor and accepting absolute `/xl/` targets (both above).
