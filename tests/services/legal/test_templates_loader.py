"""The legal template files in ``content/legal_templates`` and the rules that guard them."""

from pathlib import Path

import pytest

from app.core.config import Settings, settings
from app.core.errors import NotFound
from app.db.models.enums import DocumentKind
from app.services.documents import template_defs
from app.services.documents.legal_templates import (
    GRANDFATHERED_DRAFTS,
    LegalTemplateError,
    load_legal_templates,
)

LIVE = {"nda", "contractor_agreement", "founder_agreement", "safe"}
NEW_DRAFTS = {
    "mutual_nda",
    "employment_offer",
    "convertible_note",
    "services_agreement",
    "founder_ip_assignment",
    "contractor_ip_assignment",
}

GOOD = """---
key: sample
name: Sample
one_liner: A sample template.
group: ndas
kind: nda
jurisdictions: [NG]
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: party_a, label: Your company, required: true, source: profile.name}
---
## Parties
This is between {{party_a}} and someone else.
"""


def _write(root: Path, text: str, name: str = "sample.md") -> None:
    (root / name).write_text(text, encoding="utf-8")


def _problems(root: Path) -> str:
    with pytest.raises(LegalTemplateError) as err:
        load_legal_templates(root)
    return "\n".join(err.value.problems)


# ---- the shipped files -------------------------------------------------------------------------


def test_the_shipped_files_load_with_ten_templates():
    loaded = load_legal_templates()
    assert set(loaded) == LIVE | NEW_DRAFTS
    assert GRANDFATHERED_DRAFTS == LIVE
    assert all(t.category == "Legal" and t.disclaimer for t in loaded.values())
    # D-LEG-20: nothing has been read by a lawyer yet.
    assert {t.review_status for t in loaded.values()} == {"draft"}


def test_groups_follow_the_prd_and_the_founder_agreement_has_none():
    loaded = load_legal_templates()
    by_group: dict[str, set[str]] = {}
    for t in loaded.values():
        by_group.setdefault(t.group, set()).add(t.key)
    assert by_group == {
        "ndas": {"nda", "mutual_nda"},
        "employment": {"contractor_agreement", "employment_offer"},
        "fundraising": {"safe", "convertible_note"},
        "commercial": {"services_agreement"},
        "ip_assignment": {"founder_ip_assignment", "contractor_ip_assignment"},
        "none": {"founder_agreement"},
    }


def test_the_documents_gallery_keeps_the_order_of_the_live_four():
    keys = [k for k in load_legal_templates() if k in LIVE]
    assert keys == ["nda", "contractor_agreement", "founder_agreement", "safe"]


def test_every_legal_template_autofills_governing_law_from_formation():
    for t in load_legal_templates().values():
        law = next(f for f in t.fields if f.key == "governing_law")
        assert law.required and law.source == "legal.jurisdiction", t.key


def test_every_template_kind_fits_the_column():
    assert all(len(k.value) <= 20 for k in DocumentKind)


# ---- loader rules ------------------------------------------------------------------------------


def test_a_good_file_loads(tmp_path):
    _write(tmp_path, GOOD)
    tmpl = load_legal_templates(tmp_path)["sample"]
    assert tmpl.sections[0].heading == "Parties"
    assert tmpl.sections[0].key == "parties"
    assert tmpl.sections[0].body == "This is between {{party_a}} and someone else."
    assert tmpl.description == "A sample template."


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("group: ndas", "group: misc", "`group`"),
        ("kind: nda", "kind: lease", "`kind`"),
        ("jurisdictions: [NG]", "jurisdictions: [KE]", "`jurisdictions`"),
        ("jurisdictions: [NG]", "jurisdictions: []", "`jurisdictions`"),
        ("review_status: draft", "review_status: maybe", "`review_status`"),
        ("review_status: draft", "review_status: reviewed", "reviewed_by"),
        ("source: profile.name", "source: canvas.lean", "`source`"),
        ("label: Your company", "labl: Your company", "labl"),
        ("key: sample", "key: other", "file name"),
        ("{{party_a}}", "{{party_b}}", "{{party_b}}"),
        ("{{party_a}} and", "our company and", "never used"),
        ("someone else", "someone — else", "dash"),
        ("someone else", "someone – else", "dash"),
        ("## Parties\n", "Intro text.\n## Parties\n", "before the first"),
        ("name: Sample\n", "name: Sample\nnotes: hi\n", "notes"),
        ("fields:\n", "fields:\n  - {key: party_a, label: Again}\n", "duplicate field"),
    ],
)
def test_each_rule_rejects_its_mistake(tmp_path, old, new, message):
    assert old in GOOD
    _write(tmp_path, GOOD.replace(old, new))
    assert message in _problems(tmp_path)


def test_a_reviewed_file_with_a_reviewer_loads(tmp_path):
    text = GOOD.replace("review_status: draft", "review_status: reviewed")
    text = text.replace("reviewed_by: null", "reviewed_by: A. Lawyer")
    text = text.replace("reviewed_on: null", "reviewed_on: 2027-01-05")
    _write(tmp_path, text)
    assert load_legal_templates(tmp_path)["sample"].review_status == "reviewed"


def test_every_problem_in_every_file_is_listed(tmp_path):
    _write(tmp_path, GOOD.replace("group: ndas", "group: misc"))
    _write(tmp_path, GOOD.replace("key: sample", "key: second"), "second.md")
    _write(tmp_path, "no front matter", "third.md")
    text = _problems(tmp_path)
    assert "sample.md" in text and "third.md" in text


def test_duplicate_keys_are_rejected(tmp_path):
    _write(tmp_path, GOOD)
    _write(tmp_path, GOOD, "copy.md")
    assert "duplicate template key" in _problems(tmp_path)


def test_an_empty_folder_is_an_error(tmp_path):
    assert "no template files" in _problems(tmp_path)


# ---- the D-LEG-20 gate -------------------------------------------------------------------------


def test_the_flag_is_off_unless_an_environment_turns_it_on():
    assert Settings.model_fields["LEGAL_DRAFT_TEMPLATES_VISIBLE"].default is False


def test_new_drafts_are_hidden_when_the_flag_is_off(monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", False)
    listed = {t["key"] for t in template_defs.catalog()}
    assert LIVE <= listed and not (NEW_DRAFTS & listed)
    for key in NEW_DRAFTS:
        with pytest.raises(NotFound):
            template_defs.get_template(key)
        with pytest.raises(NotFound):
            template_defs.instantiate(key)


def test_new_drafts_are_served_when_the_flag_is_on(monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", True)
    listed = {t["key"] for t in template_defs.catalog()}
    assert LIVE | NEW_DRAFTS <= listed
    for key in NEW_DRAFTS:
        _kind, title, sections = template_defs.instantiate(key)
        assert title and sections


def test_a_hidden_draft_keeps_its_banner_on_existing_documents(monkeypatch):
    monkeypatch.setattr(settings, "LEGAL_DRAFT_TEMPLATES_VISIBLE", False)
    assert template_defs.disclaimer_for("mutual_nda") == template_defs.DISCLAIMER
