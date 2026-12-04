"""Idea Clarity slice C (D-IDEA-5): explicit, confirm-first pushes from the brief.

  * Push to a canvas (Lean or Business Model): the brief's area texts are appended to the mapped
    list blocks, append-only with a case- and space-insensitive de-dup (the D-BB-4 rule), written
    through the canvas service so the canvas gets a new version and a snapshot (D-BB-1, source
    `idea_brief`). `alternatives` never goes to `unfair_advantage`: only the founder knows it.
  * Push to Validation: chosen candidate assumptions (and optionally the riskiest-assumption area,
    as a `high` risk) become `Assumption` rows, `untested`, de-duplicated against the workspace's
    existing assumptions.

Both take `dry_run` so the FE can show exactly what will be added in its confirm dialog. Both
return 409 when there is nothing new to add, so a repeated push is visible as such. Both run
under the brief's row lock, so two pushes of the same brief run one after the other.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models.business import BusinessCanvas
from app.db.models.enums import AssumptionStatus, CanvasType, RiskLevel
from app.db.models.startup import Startup
from app.db.models.validation import Assumption
from app.services.business.service import (
    get_or_create_canvas,
    save_canvas,
    serialize_canvas,
)
from app.services.idea_brief.service import lock_brief_for_write
from app.services.validation.service import create_assumption, serialize_assumptions

# area key -> the canvas blocks its text is appended to (design §3.5).
CANVAS_MAP: dict[CanvasType, dict[str, tuple[str, ...]]] = {
    CanvasType.lean: {
        "problem": ("problem",),
        "customer": ("customer_segments",),
        "solution": ("solution", "unique_value_proposition"),
    },
    CanvasType.business_model: {
        "customer": ("customer_segments",),
        "solution": ("value_propositions",),
    },
}
PUSHABLE_CANVASES = tuple(CANVAS_MAP)
CANVAS_SOURCE = "idea_brief"


def _norm(text: str) -> str:
    return " ".join(text.split()).casefold()


def _invalid(field: str, message: str) -> AppError:
    return AppError(
        "VALIDATION_ERROR", message, 422, field_errors=[{"field": field, "message": message}]
    )


def _canvas_additions(brief_areas: dict[str, Any], canvas: BusinessCanvas) -> dict[str, list[str]]:
    """{block: [new items]} for every mapped block that would gain something."""
    out: dict[str, list[str]] = {}
    for area_key, blocks in CANVAS_MAP[canvas.type].items():
        text = " ".join(str((brief_areas.get(area_key) or {}).get("text") or "").split())
        if not text:
            continue
        for block in blocks:
            have = {_norm(i) for i in (canvas.blocks.get(block) or []) if isinstance(i, str)}
            if _norm(text) in have or _norm(text) in {_norm(i) for i in out.get(block, [])}:
                continue
            out.setdefault(block, []).append(text)
    return out


def push_to_canvas(
    db: Session,
    startup: Startup,
    canvas_type: CanvasType,
    *,
    user_id: uuid.UUID,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Append the brief to a canvas. 409 NOTHING_NEW_TO_PUSH when every mapped text is already
    there (or the mapped areas are empty)."""
    if canvas_type not in CANVAS_MAP:
        raise _invalid("canvas_type", "Send the brief to the Lean Canvas or Business Model Canvas.")
    brief = lock_brief_for_write(db, startup)
    canvas = get_or_create_canvas(db, startup, canvas_type)
    canvas = (
        db.query(BusinessCanvas)
        .filter(BusinessCanvas.id == canvas.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    additions = _canvas_additions(brief.areas or {}, canvas)
    if not additions:
        raise AppError(
            "NOTHING_NEW_TO_PUSH",
            "Everything in your idea brief is already on this canvas.",
            409,
        )
    if dry_run:
        return {"dry_run": True, "added": additions, "canvas": serialize_canvas(canvas)}
    blocks = {k: list(v) if isinstance(v, list) else v for k, v in canvas.blocks.items()}
    for block, items in additions.items():
        blocks[block] = list(blocks.get(block) or []) + items
    saved = save_canvas(db, canvas, blocks, canvas.version, user_id=user_id, source=CANVAS_SOURCE)
    return {"dry_run": False, "added": additions, "canvas": serialize_canvas(saved)}


def push_to_assumptions(
    db: Session,
    startup: Startup,
    *,
    statements: list[str],
    include_riskiest: bool,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Create `Assumption` rows from the brief. `statements` must be among the brief's candidate
    assumptions (422 otherwise); a candidate keeps the risk stored on the brief, the riskiest-
    assumption area goes in as `high`. Already-present statements are skipped; 409
    ASSUMPTIONS_ALREADY_ADDED when nothing is left to add."""
    brief = lock_brief_for_write(db, startup)
    candidates = {_norm(str(a.get("statement") or "")): a for a in (brief.assumptions or []) if a}
    wanted: list[tuple[str, RiskLevel]] = []
    seen: set[str] = set()
    for i, raw in enumerate(statements):
        key = _norm(raw)
        hit = candidates.get(key)
        if hit is None:
            raise _invalid(f"statements.{i}", "Pick assumptions from your idea brief.")
        if key in seen:
            continue
        seen.add(key)
        try:
            risk = RiskLevel(hit.get("risk") or RiskLevel.medium)
        except ValueError:
            risk = RiskLevel.medium
        wanted.append((" ".join(str(hit["statement"]).split()), risk))
    if include_riskiest:
        text = " ".join(
            str((brief.areas.get("riskiest_assumption") or {}).get("text") or "").split()
        )
        if not text:
            raise _invalid("include_riskiest", "Your idea brief has no riskiest assumption yet.")
        if _norm(text) in seen:
            wanted = [(s, r) for s, r in wanted if _norm(s) != _norm(text)]
        seen.add(_norm(text))
        wanted.insert(0, (text, RiskLevel.high))
    if not wanted:
        raise _invalid("statements", "Pick at least one assumption to add.")
    existing = {
        _norm(s)
        for (s,) in db.query(Assumption.statement).filter(Assumption.startup_id == startup.id)
    }
    to_add = [(s, r) for s, r in wanted if _norm(s) not in existing]
    skipped = [s for s, _ in wanted if _norm(s) in existing]
    if not to_add:
        raise AppError(
            "ASSUMPTIONS_ALREADY_ADDED",
            "These assumptions are already in Validation.",
            409,
        )
    if dry_run:
        return {
            "dry_run": True,
            "added": [{"statement": s, "risk": r.value} for s, r in to_add],
            "skipped": skipped,
        }
    rows = [
        create_assumption(db, startup.id, statement=s, risk=r, status=AssumptionStatus.untested)
        for s, r in to_add
    ]
    return {
        "dry_run": False,
        "added": serialize_assumptions(db, startup.id, rows),
        "skipped": skipped,
    }
