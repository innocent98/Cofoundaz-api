"""The Legal view of the Documents template registry (13.2, D-LEG-21): the grouped catalogue and
one template with this workspace's form state. No second engine: generation stays in Documents."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.db.models.startup import Startup
from app.services.documents.generator import form_for
from app.services.documents.legal_templates import GROUPS
from app.services.documents.template_defs import (
    DISCLAIMER,
    DOCUMENT_TEMPLATES,
    DocumentTemplate,
    get_template,
    is_visible,
    template_view,
)

_GROUP_KEYS = frozenset(key for key, _label, _note in GROUPS)


def _card(tmpl: DocumentTemplate) -> dict[str, Any]:
    return {
        "key": tmpl.key,
        "name": tmpl.name,
        "one_liner": tmpl.description,
        "jurisdictions": list(tmpl.jurisdictions),
        "review_status": tmpl.review_status,
    }


def catalogue() -> dict[str, Any]:
    """Groups in PRD order; a group with nothing visible is left out."""
    visible = [t for t in DOCUMENT_TEMPLATES.values() if t.group and is_visible(t)]
    groups = []
    for key, label, note in GROUPS:
        cards = [_card(t) for t in visible if t.group == key]
        if cards:
            groups.append({"key": key, "label": label, "note": note, "templates": cards})
    return {"groups": groups, "disclaimer": DISCLAIMER}


def get_legal_template(key: str) -> DocumentTemplate:
    """A template of the Legal catalogue, or 404: an unknown key, an unreviewed draft where the
    flag is off (D-LEG-20, so production never serves one), and anything outside the Legal
    groups (the founder agreement stays in the Documents gallery only, D-LEG-21)."""
    tmpl = get_template(key)
    if tmpl.group not in _GROUP_KEYS:
        raise NotFound()
    return tmpl


def detail(db: Session, startup: Startup, user_id: uuid.UUID, key: str) -> dict[str, Any]:
    """404 for an unknown or hidden key, and for anything outside the Legal catalogue."""
    tmpl = get_legal_template(key)
    view = template_view(key)
    return {
        **_card(tmpl),
        "group": tmpl.group,
        "kind": view["kind"],
        "sections": view["sections"],
        "disclaimer": tmpl.disclaimer,
        "form": form_for(db, startup, user_id, key),
    }
