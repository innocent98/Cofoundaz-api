import re
import uuid
from typing import Any

from app.core.config import settings
from app.core.errors import NotFound
from app.db.models.enums import DocumentKind
from app.services.documents.legal_templates import GRANDFATHERED_DRAFTS, load_legal_templates
from app.services.documents.template_types import (
    DISCLAIMER,
    PLACEHOLDER,
    DocumentTemplate,
    FieldDef,
    SectionDef,
    slug,
)

__all__ = [
    "DISCLAIMER",
    "DOCUMENT_TEMPLATES",
    "DocumentTemplate",
    "FieldDef",
    "SectionDef",
]

CATEGORIES = ("Legal", "Financial", "Pitch", "Operational")


def _s(heading: str, *, fill: tuple[str, ...] = (), ai: bool = False) -> SectionDef:
    return SectionDef(key=slug(heading), heading=heading, autofill=fill, ai=ai)


def _t(
    key: str,
    name: str,
    description: str,
    kind: DocumentKind,
    category: str,
    sections: tuple[SectionDef, ...],
) -> DocumentTemplate:
    assert category in CATEGORIES  # nosec B101 - import-time invariant
    assert len({s.key for s in sections}) == len(sections)  # nosec B101
    return DocumentTemplate(key, name, description, kind, category, sections)


_LEAN = "canvas.lean"

DOCUMENT_TEMPLATES: dict[str, DocumentTemplate] = {
    t.key: t
    for t in (
        _t(
            "business_plan",
            "Business Plan",
            "A full business plan.",
            DocumentKind.business_plan,
            "Pitch",
            (
                _s("Executive Summary", fill=("profile.description",), ai=True),
                _s("Problem", fill=(f"{_LEAN}.problem",), ai=True),
                _s("Solution", fill=(f"{_LEAN}.solution",), ai=True),
                _s(
                    "Market & Customer",
                    fill=(f"{_LEAN}.customer_segments", "record.persona"),
                    ai=True,
                ),
                _s(
                    "Business Model",
                    fill=(f"{_LEAN}.revenue_streams", "record.revenue_stream", "record.pricing"),
                    ai=True,
                ),
                _s("Go-to-Market", fill=(f"{_LEAN}.channels",), ai=True),
                _s("Team"),
                _s("Financials", fill=(f"{_LEAN}.cost_structure",), ai=True),
                _s("The Ask"),
            ),
        ),
        _t(
            "pitch_deck",
            "Pitch Deck",
            "An investor pitch narrative.",
            DocumentKind.pitch_deck,
            "Pitch",
            (
                _s("Hook", fill=("profile.description",), ai=True),
                _s("Problem", fill=(f"{_LEAN}.problem",), ai=True),
                _s("Solution", fill=(f"{_LEAN}.solution",), ai=True),
                _s("Why Now", ai=True),
                _s("Market", fill=(f"{_LEAN}.customer_segments", "record.persona"), ai=True),
                _s("Product", fill=(f"{_LEAN}.unique_value_proposition",), ai=True),
                _s("Team"),
                _s("The Ask"),
            ),
        ),
        _t(
            "financial_model",
            "Financial Model",
            "A lightweight financial narrative.",
            DocumentKind.financial_model,
            "Financial",
            (
                _s("Assumptions", ai=True),
                _s("Revenue", fill=("record.revenue_stream", f"{_LEAN}.revenue_streams"), ai=True),
                _s("Costs", fill=(f"{_LEAN}.cost_structure",), ai=True),
                _s("Runway"),
                _s("Projections"),
            ),
        ),
        _t(
            "meeting_notes",
            "Meeting Notes",
            "Structured meeting notes.",
            DocumentKind.meeting_notes,
            "Operational",
            (
                _s("Attendees"),
                _s("Agenda"),
                _s("Discussion"),
                _s("Decisions"),
                _s("Action Items"),
            ),
        ),
        _t(
            "one_pager",
            "One-Pager",
            "A concise one-page overview.",
            DocumentKind.one_pager,
            "Pitch",
            (
                _s("Overview", fill=("profile.description",), ai=True),
                _s("Problem", fill=(f"{_LEAN}.problem",), ai=True),
                _s("Solution", fill=(f"{_LEAN}.solution",), ai=True),
                _s("Traction"),
                _s("The Ask"),
            ),
        ),
    )
}

# The legal templates are Markdown in `content/legal_templates` (D-LEG-19).
_LEGAL = load_legal_templates()
assert not set(_LEGAL) & set(DOCUMENT_TEMPLATES)  # nosec B101 - import-time invariant
DOCUMENT_TEMPLATES.update(_LEGAL)

_LEGAL_KINDS = {t.kind for t in DOCUMENT_TEMPLATES.values() if t.disclaimer}


def is_visible(tmpl: DocumentTemplate) -> bool:
    """D-LEG-20: unreviewed legal text is served only where the flag is on (local and staging),
    except the four drafts that were already live."""
    return (
        tmpl.review_status != "draft"
        or tmpl.key in GRANDFATHERED_DRAFTS
        or settings.LEGAL_DRAFT_TEMPLATES_VISIBLE
    )


def get_template(template_key: str) -> DocumentTemplate:
    tmpl = DOCUMENT_TEMPLATES.get(template_key)
    if tmpl is None or not is_visible(tmpl):
        raise NotFound()
    return tmpl


def disclaimer_for(template_key: str | None, kind: DocumentKind | None = None) -> str | None:
    """The banner a document must carry: from its template, or from its (legal) kind."""
    tmpl = DOCUMENT_TEMPLATES.get(template_key or "")
    if tmpl is not None:
        return tmpl.disclaimer
    return DISCLAIMER if kind in _LEGAL_KINDS else None


def render_body(tmpl: DocumentTemplate, body: str, values: dict[str, str]) -> str:
    """Fill `{{field}}` placeholders in one pass (so a value that itself looks like a
    placeholder is inserted literally). A field with no value becomes a visible `[Label]`."""
    labels = {f.key: f.label[:1].upper() + f.label[1:] for f in tmpl.fields}

    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        return values.get(key) or f"[{labels.get(key, key)}]"

    return PLACEHOLDER.sub(sub, body)


def instantiate(
    template_key: str, values: dict[str, str] | None = None
) -> tuple[DocumentKind, str, list[dict[str, Any]]]:
    """Blank sections for a template (fixed legal text rendered with `values`, bracketed where a
    value is missing). Auto-fill from the workspace is `generator.build_form`."""
    tmpl = get_template(template_key)
    vals = {f.key: f.default for f in tmpl.fields if f.default}
    vals.update(values or {})
    sections = [
        {"id": str(uuid.uuid4()), "heading": s.heading, "body": render_body(tmpl, s.body, vals)}
        for s in tmpl.sections
    ]
    return tmpl.kind, tmpl.name, sections


def _view(tmpl: DocumentTemplate) -> dict[str, Any]:
    return {
        "key": tmpl.key,
        "name": tmpl.name,
        "description": tmpl.description,
        "kind": tmpl.kind.value,
        "category": tmpl.category,
        "sections": [s.heading for s in tmpl.sections],
        "disclaimer": tmpl.disclaimer,
    }


def catalog() -> list[dict[str, Any]]:
    return [_view(t) for t in DOCUMENT_TEMPLATES.values() if is_visible(t)]


def template_view(template_key: str) -> dict[str, Any]:
    return _view(get_template(template_key))
