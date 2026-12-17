"""Finance spreadsheet import (design `2026-12-17-finance-spreadsheet-import-design.md`).

Slice IMP-A: pure parsing, no database and no endpoints.

  - `cells`    the grid every reader returns (`Cell`, `Row`, `Grid`) and the limits
  - `csv_read` bounded CSV reader
  - `app.services.finance.xlsx_read` bounded, stdlib-only XLSX reader (beside the writer)
  - `values`   dates and amounts
  - `header`   header-row detection, mapping suggestion, layout fingerprint
  - `rows`     the mapping, and every data row parsed into a status (ok, skipped, error)
"""
