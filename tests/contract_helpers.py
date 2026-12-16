"""Real contract PDFs and DOCX files, and a canned model, for the Legal slice 3 contract review
tests (unit, API and the live e2e journey)."""

import io
import json

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from app.db.models.document import DocumentFile
from app.db.models.enums import ScanStatus
from app.platform.storage import get_storage

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

# Placeholder parties only (obviously fake). The clauses are written to be one-sided so a review
# has something real to point at; the canned answer below quotes them exactly.
NDA_CLAUSES = [
    "MUTUAL NON-DISCLOSURE AGREEMENT",
    "This agreement is made between Placeholder Startup Ltd (the Company) and Example Partner "
    "Inc (the Partner).",
    "1. Purpose. The parties will share information to evaluate a possible pilot.",
    "2. Term. The obligations in this agreement survive in perpetuity and may not be terminated "
    "by the Company.",
    "3. Remedies. The Company shall indemnify the Partner for all losses of any kind arising "
    "from any disclosure, without limit.",
    "4. Non-solicitation. The Company shall not hire any person who has worked with the Partner "
    "for five years after this agreement ends.",
    "5. Governing law. This agreement is governed by the laws of England and Wales.",
]

HIGH_EXCERPT = (
    "The Company shall indemnify the Partner for all losses of any kind arising from any "
    "disclosure, without limit."
)
CAUTION_EXCERPT = (
    "The obligations in this agreement survive in perpetuity and may not be terminated by the "
    "Company."
)


def contract_pdf(lines: list[str] | None = None, *, pages: int = 1) -> bytes:
    """A real text PDF; each line is wrapped at about 90 characters."""
    buf = io.BytesIO()
    canvas = Canvas(buf, pagesize=A4)
    for _ in range(pages):
        y = 800
        for line in lines if lines is not None else NDA_CLAUSES:
            words, row = line.split(), ""
            for w in words:
                if len(row) + len(w) > 90:
                    canvas.drawString(40, y, row)
                    y -= 14
                    row = ""
                row = f"{row} {w}".strip()
            canvas.drawString(40, y, row)
            y -= 20
            if y < 60:
                canvas.showPage()
                y = 800
        canvas.showPage()
    canvas.save()
    return buf.getvalue()


def blank_pdf() -> bytes:
    """A PDF with no text at all: what a scanned contract looks like to pypdf."""
    buf = io.BytesIO()
    canvas = Canvas(buf, pagesize=A4)
    canvas.rect(40, 400, 300, 200)
    canvas.showPage()
    canvas.save()
    return buf.getvalue()


def contract_docx(lines: list[str] | None = None, *, table: list[list[str]] | None = None) -> bytes:
    doc = DocxDocument()
    for line in lines if lines is not None else NDA_CLAUSES:
        doc.add_paragraph(line)
    if table:
        t = doc.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                t.cell(r, c).text = value
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def store_file(
    db,
    startup,
    user,
    content: bytes,
    *,
    content_type: str = PDF,
    name: str = "partner-nda.pdf",
    clean: bool = True,
):
    """A DocumentFile with real bytes in (test) storage."""
    key = f"documents/{startup.id}/{abs(hash((name, len(content))))}-{name}"
    get_storage().save_private(key, content, content_type)
    f = DocumentFile(
        startup_id=startup.id,
        uploaded_by_id=user.id,
        folder="Legal",
        filename=name,
        content_type=content_type,
        size_bytes=len(content),
        storage_key=key,
        is_private=True,
        scan_status=ScanStatus.clean if clean else ScanStatus.pending,
    )
    db.add(f)
    db.flush()
    return f


def canned_review() -> dict:
    """What a model could answer for NDA_CLAUSES: one high, one caution, one fyi, plus a finding
    whose quote is NOT in the contract (the excerpt guard must drop it) and one with an em dash
    in its prose (it must come back as a hyphen)."""
    return {
        "contract_type": "nda",
        "counterparty": "Example Partner Inc",
        "governing_law": "England and Wales",
        "overview": "A mutual NDA for a pilot — with an uncapped indemnity on the Company.",
        "findings": [
            {
                "severity": "fyi",
                "category": "governing_law",
                "title": "Foreign governing law",
                "clause_ref": "Clause 5",
                "excerpt": "This agreement is governed by the laws of England and Wales.",
                "explanation": "Disputes would be decided under English law.",
                "suggested_action": "Ask for Nigerian law if you are based in Nigeria.",
            },
            {
                "severity": "high",
                "category": "indemnity",
                "title": "Uncapped indemnity",
                "clause_ref": "Clause 3",
                "excerpt": HIGH_EXCERPT,
                "explanation": "Your company pays for every loss with no ceiling – even small "
                "leaks.",
                "suggested_action": "Cap the indemnity at a fixed amount and make it mutual.",
            },
            {
                "severity": "caution",
                "category": "term",
                "title": "Never ends",
                "clause_ref": "Clause 2",
                "excerpt": "The obligations in this agreement survive in perpetuity and may "
                "not   be terminated\nby the Company.",
                "explanation": "The confidentiality duty has no end date.",
                "suggested_action": "Ask for a two or three year term.",
            },
            {
                "severity": "caution",
                "category": "non_compete",
                "title": "Invented quote",
                "clause_ref": None,
                "excerpt": "The Company assigns all of its patents to the Partner.",
                "explanation": "This quote is not in the contract and must not be highlighted.",
                "suggested_action": "Check the clause.",
            },
        ],
    }


class CannedContractLLM:
    """Stands in for `get_llm_client()`: a fixed review, the prompt recorded, tokens reported."""

    last_usage_tokens = 3900

    def __init__(self, payload: dict | None = None, *, boom: Exception | None = None):
        self.payload = payload if payload is not None else canned_review()
        self.boom = boom
        self.calls: list[list] = []

    def complete_json(self, messages, *, schema, max_tokens):
        from app.platform.llm import assert_strict_schema

        assert_strict_schema(schema, "contract review schema")
        self.calls.append(messages)
        if self.boom:
            raise self.boom
        return json.loads(json.dumps(self.payload))
