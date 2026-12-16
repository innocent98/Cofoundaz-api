"""The shapes a document template is made of. Kept apart from `template_defs` so the Markdown
loader (`legal_templates`) can build templates without importing the registry that loads them."""

import re
from dataclasses import dataclass

from app.db.models.enums import DocumentKind

# D-DOC-4: the legal drafts ship with this banner. The API returns it (so the FE can show it
# above the editor and the form) and the export prints it, so it travels with the document.
DISCLAIMER = (
    "This document is a draft template provided for convenience and is not legal advice. "
    "Cofoundaz is not a law firm. Have a qualified lawyer review it before you sign or rely on it."
)

PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass(frozen=True)
class FieldDef:
    """An input the founder fills once and the template text reuses (`{{key}}` in a body).

    `source` is an auto-fill spec (see `generator.resolve_spec`); `default` is a fixed starting
    value the founder can overwrite.
    """

    key: str
    label: str
    type: str = "text"  # text | longtext | date
    required: bool = False
    source: str | None = None
    default: str | None = None


@dataclass(frozen=True)
class SectionDef:
    """One section. `body` is fixed text with `{{field}}` placeholders (legal drafts). `autofill`
    lists spec strings joined into the body when there is no fixed text. `ai` means an AI draft
    may fill the section when it is still empty."""

    key: str
    heading: str
    body: str = ""
    autofill: tuple[str, ...] = ()
    ai: bool = False


@dataclass(frozen=True)
class DocumentTemplate:
    """`group`, `jurisdictions` and `review_status` are set only on the legal templates loaded
    from `content/legal_templates`."""

    key: str
    name: str
    description: str
    kind: DocumentKind
    category: str
    sections: tuple[SectionDef, ...]
    fields: tuple[FieldDef, ...] = ()
    disclaimer: str | None = None
    group: str | None = None
    jurisdictions: tuple[str, ...] = ()
    review_status: str | None = None


def slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", heading.lower()).strip("_")
