"""The company's legal entity (D-LEG-31): one row per workspace, for the summary card on `/legal`
and for template auto-fill. Written by hand; nothing infers it."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.legal import LegalEntity
from app.schemas.legal import LegalEntityPut
from app.services.legal.catalog import JURISDICTIONS
from app.services.legal.errors import _validation

# Closed list, so the card never shows a free-text type the templates cannot reason about.
# Labels are the FE's dropdown copy; the codes are what is stored.
ENTITY_TYPES: dict[str, str] = {
    "private_limited": "Private limited company",
    "public_limited": "Public limited company",
    "business_name": "Registered business name",
    "llp": "Limited liability partnership",
    "incorporated_trustees": "Incorporated trustees",
    "c_corp": "C corporation",
    "llc": "Limited liability company",
    "other": "Other",
}


def options() -> dict[str, Any]:
    return {
        "jurisdictions": [{"code": c, "name": n} for c, n in JURISDICTIONS.items()],
        "entity_types": [{"code": c, "label": n} for c, n in ENTITY_TYPES.items()],
    }


def get_entity(db: Session, startup_id: uuid.UUID) -> LegalEntity | None:
    return db.query(LegalEntity).filter_by(startup_id=startup_id).one_or_none()


def serialize(row: LegalEntity | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "jurisdiction": row.jurisdiction,
        "jurisdiction_name": JURISDICTIONS.get(row.jurisdiction, row.jurisdiction),
        "entity_type": row.entity_type,
        "entity_type_label": ENTITY_TYPES.get(row.entity_type, row.entity_type),
        "name": row.name,
        "reg_no": row.reg_no,
        "formed_on": row.formed_on.isoformat() if row.formed_on else None,
        "updated_at": row.updated_at.isoformat(),
    }


def put_entity(
    db: Session, *, startup_id: uuid.UUID, user_id: uuid.UUID, data: LegalEntityPut
) -> LegalEntity:
    if data.jurisdiction not in JURISDICTIONS:
        raise _validation("jurisdiction", "That jurisdiction isn't supported.")
    if data.entity_type not in ENTITY_TYPES:
        raise _validation("entity_type", "That entity type isn't one we offer.")
    # A company cannot have been formed tomorrow. UTC, the same clock the compliance badges use.
    if data.formed_on is not None and data.formed_on > datetime.now(UTC).date():
        raise _validation("formed_on", "The formation date can't be in the future.")
    values = {
        "jurisdiction": data.jurisdiction,
        "entity_type": data.entity_type,
        "name": data.name,
        "reg_no": data.reg_no,
        "formed_on": data.formed_on,
        "updated_by": user_id,
    }
    row = get_entity(db, startup_id)
    if row is None:
        try:
            # SAVEPOINT: two first saves can race to the unique `startup_id`. The loser falls
            # through and replaces the winner's row, which is what a second PUT means anyway.
            with db.begin_nested():
                row = LegalEntity(startup_id=startup_id, **values)
                db.add(row)
                db.flush()
            db.refresh(row)
            return row
        except IntegrityError:
            row = get_entity(db, startup_id)
            if row is None:
                raise
    for key, value in values.items():
        setattr(row, key, value)
    db.flush()
    db.refresh(row)
    return row
