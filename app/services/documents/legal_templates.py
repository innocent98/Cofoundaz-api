"""Legal template loader (D-LEG-19): Markdown in ``content/legal_templates/`` -> templates.

One file per template, named ``<key>.md``: front-matter (the card and its form fields), then one
``## Heading`` per section with fixed text and ``{{field}}`` placeholders. The templates go into
the Documents registry (``template_defs.DOCUMENT_TEMPLATES``), so Documents and Legal share one
engine and a lawyer can edit the text without touching Python.

``load_legal_templates`` validates everything and raises ``LegalTemplateError`` listing every
problem. It runs at import, so a bad file fails CI and the boot rather than shipping.
"""

import re
from pathlib import Path
from typing import Any

import yaml

from app.db.models.enums import DocumentKind
from app.services.documents.template_types import (
    DISCLAIMER,
    PLACEHOLDER,
    DocumentTemplate,
    FieldDef,
    SectionDef,
    slug,
)

CONTENT_DIR = Path(__file__).resolve().parents[3] / "content" / "legal_templates"

# The PRD's five groups, in its order: key, label, note (13.2). `none` is a template that stays
# in the Documents gallery only (D-LEG-21).
GROUPS: tuple[tuple[str, str, str | None], ...] = (
    ("ndas", "NDAs", None),
    ("employment", "Employment & Contractors", None),
    (
        "fundraising",
        "Fundraising",
        "Standard instruments only. Anything negotiated belongs with a lawyer.",
    ),
    ("commercial", "Commercial", None),
    ("ip_assignment", "IP Assignment", None),
)
NO_GROUP = "none"
# Already live in Documents before slice 3, so they stay visible while still `draft` (D-LEG-20).
GRANDFATHERED_DRAFTS = frozenset({"nda", "contractor_agreement", "founder_agreement", "safe"})

_GROUP_KEYS = frozenset(key for key, _label, _note in GROUPS) | {NO_GROUP}
_JURISDICTIONS = frozenset({"NG", "US-DE", "GENERAL"})
_REVIEW = frozenset({"draft", "reviewed"})
_FIELD_TYPES = frozenset({"text", "longtext", "date"})
_SOURCES = frozenset(
    {
        "today",
        "user.full_name",
        "profile.name",
        "legal.jurisdiction",
        "legal.entity_name",
        "legal.reg_no",
    }
)
_META_KEYS = frozenset(
    {
        "key",
        "name",
        "one_liner",
        "group",
        "kind",
        "jurisdictions",
        "review_status",
        "reviewed_by",
        "reviewed_on",
        "fields",
        "order",
    }
)
_FIELD_KEYS = frozenset({"key", "label", "type", "required", "source", "default"})
_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,49}$")
# Built from code points so this file itself carries no em or en dash.
_DASHES = (chr(0x2014), chr(0x2013))


class LegalTemplateError(Exception):
    """One or more template files are invalid; ``problems`` lists every one."""

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("\n".join(problems))


def _text(meta: dict[str, Any], key: str, problems: list[str]) -> str:
    value = meta.get(key)
    if not isinstance(value, str) or not value.strip():
        problems.append(f"`{key}` is required (non-empty text)")
        return ""
    return value.strip()


def _fields(meta: dict[str, Any], problems: list[str]) -> tuple[FieldDef, ...]:
    raw = meta.get("fields")
    if not isinstance(raw, list) or not raw or not all(isinstance(f, dict) for f in raw):
        problems.append("`fields` must be a non-empty list of mappings")
        return ()
    out: dict[str, FieldDef] = {}
    for item in raw:
        key = _text(item, "key", problems)
        if extra := sorted(set(item) - _FIELD_KEYS):
            problems.append(f"field {key!r} has unknown setting(s) {extra}")
        label = _text(item, "label", problems)
        ftype = item.get("type", "text")
        if ftype not in _FIELD_TYPES:
            problems.append(f"field {key!r}: `type` must be text, longtext or date")
        source = item.get("source")
        if source is not None and source not in _SOURCES:
            problems.append(f"field {key!r}: unknown `source` {source!r}")
        required = item.get("required", False)
        if not isinstance(required, bool):
            problems.append(f"field {key!r}: `required` must be true or false")
        default = item.get("default")
        if default is not None and not isinstance(default, str):
            problems.append(f"field {key!r}: `default` must be quoted text")
        if key in out:
            problems.append(f"duplicate field {key!r}")
        out[key] = FieldDef(key, label, ftype, bool(required), source, default)
    return tuple(out.values())


def _sections(body: str, problems: list[str]) -> tuple[SectionDef, ...]:
    head, *parts = re.split(r"(?m)^## +(.+)$", body)
    if head.strip():
        problems.append("text before the first `## ` heading would be dropped")
    out: list[SectionDef] = []
    for heading, text in zip(parts[::2], parts[1::2], strict=True):
        heading, text = heading.strip(), text.strip()
        if not text:
            problems.append(f"section {heading!r} is empty")
        out.append(SectionDef(key=slug(heading), heading=heading, body=text))
    if not out:
        problems.append("there are no `## ` sections")
    if len({s.key for s in out}) != len(out):
        problems.append("two sections have the same heading")
    return tuple(out)


def _placement(
    meta: dict[str, Any], problems: list[str]
) -> tuple[str, DocumentKind, tuple[str, ...]]:
    """Where the template shows: its group, document kind and jurisdiction tags."""
    group = meta.get("group")
    if group not in _GROUP_KEYS:
        problems.append(f"`group` must be one of {sorted(_GROUP_KEYS)}")
    try:
        kind = DocumentKind(str(meta.get("kind")))
    except ValueError:
        problems.append(f"`kind` {meta.get('kind')!r} is not a document kind")
        kind = DocumentKind.custom
    tags = meta.get("jurisdictions")
    if not isinstance(tags, list) or not tags or not set(map(str, tags)) <= _JURISDICTIONS:
        problems.append(f"`jurisdictions` must be a list from {sorted(_JURISDICTIONS)}")
        tags = []
    return str(group), kind, tuple(map(str, tags))


def _review(meta: dict[str, Any], problems: list[str]) -> tuple[str, int]:
    """The lawyer review state (D-LEG-20) and the card's position in its group."""
    review = meta.get("review_status")
    if review not in _REVIEW:
        problems.append("`review_status` is required (draft or reviewed)")
    if review == "reviewed" and not (meta.get("reviewed_by") and meta.get("reviewed_on")):
        problems.append("a reviewed template needs `reviewed_by` and `reviewed_on`")
    order = meta.get("order", 100)
    if not isinstance(order, int):
        problems.append("`order` must be a whole number")
        order = 100
    return str(review), order


def _load(path: Path, problems: list[str]) -> tuple[int, DocumentTemplate] | None:
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", raw, re.DOTALL)
    if match is None:
        problems.append("missing front-matter block")
        return None
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        problems.append(f"front-matter is not valid YAML: {exc}")
        return None
    if not isinstance(meta, dict):
        problems.append("front-matter must be a mapping")
        return None
    if any(dash in raw for dash in _DASHES):
        problems.append("contains an em or en dash; use a comma, colon or full stop")
    if extra := sorted(set(meta) - _META_KEYS):
        problems.append(f"unknown front-matter setting(s) {extra}")

    key = _text(meta, "key", problems)
    if not _KEY_RE.fullmatch(key) or path.stem != key:
        problems.append(f"`key` {key!r} must be lower_snake_case and match the file name")
    group, kind, jurisdictions = _placement(meta, problems)
    review, order = _review(meta, problems)

    fields = _fields(meta, problems)
    sections = _sections(match.group(2), problems)
    used = {name for s in sections for name in PLACEHOLDER.findall(s.body)}
    declared = {f.key for f in fields}
    for name in sorted(used - declared):
        problems.append(f"{{{{{name}}}}} has no field")
    for name in sorted(declared - used):
        problems.append(f"field {name!r} is never used in the text")

    return order, DocumentTemplate(
        key=key,
        name=_text(meta, "name", problems),
        description=_text(meta, "one_liner", problems),
        kind=kind,
        category="Legal",
        sections=sections,
        fields=fields,
        disclaimer=DISCLAIMER,
        group=group,
        jurisdictions=jurisdictions,
        review_status=review,
    )


def load_legal_templates(root: Path | None = None) -> dict[str, DocumentTemplate]:
    """Parse and validate every file under ``root``, in `order` then key order."""
    base = root or CONTENT_DIR
    files = sorted(base.glob("*.md"))
    problems: list[str] = [] if files else [f"{base}: no template files"]
    loaded: list[tuple[int, DocumentTemplate]] = []
    seen: set[str] = set()
    for path in files:
        own: list[str] = []
        result = _load(path, own)
        if result is not None:
            if result[1].key in seen:
                own.append(f"duplicate template key {result[1].key!r}")
            seen.add(result[1].key)
            loaded.append(result)
        problems.extend(f"{path.name}: {p}" for p in own)
    if problems:
        raise LegalTemplateError(problems)
    loaded.sort(key=lambda item: (item[0], item[1].key))
    return {t.key: t for _order, t in loaded}
