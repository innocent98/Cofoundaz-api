import datetime as dt
import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.db.models.enums import (
    ComplianceStatus,
    IpAssetStatus,
    IpAssetType,
    Recurrence,
)

# Trimmed first, then length-checked, so "   " is rejected rather than stored as blank.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Jurisdiction = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Authority = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class FormationStepPatch(BaseModel):
    """`PATCH /legal/formation/steps/{step_key}` — the desired state, not a delta.

    The FE sends where it wants the tick to be, so a repeat is idempotent (spec D7).
    """

    jurisdiction: str
    completed: bool


class IpAssetCreate(BaseModel):
    type: IpAssetType
    name: Name
    # A bounded free string, not a closed set: it must hold "Global" and "EU" (spec D10).
    jurisdiction: Jurisdiction
    # Three values only. `expired` is derived from renewal_on and cannot be sent (spec D9).
    status: IpAssetStatus
    renewal_on: dt.date | None = None


class IpAssetUpdate(BaseModel):
    type: IpAssetType | None = None
    name: Name | None = None
    jurisdiction: Jurisdiction | None = None
    status: IpAssetStatus | None = None
    renewal_on: dt.date | None = None

    @model_validator(mode="after")
    def _no_explicit_null_on_required(self) -> "IpAssetUpdate":
        # type/name/jurisdiction/status are NOT NULL on the row, so an explicit null would hit a
        # NOT NULL violation at flush (500); reject it as 422 here instead. `renewal_on` IS
        # nullable, so an explicit null legitimately CLEARS it. Omitting a field is a no-op.
        for field in ("type", "name", "jurisdiction", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} may not be null")
        return self


class ComplianceCreate(BaseModel):
    # The FE calls this `filing`; the rename is stated in the integration guide.
    title: Name
    # Nullable (spec D15): there is no create form yet to confirm it is always supplied, and
    # requiring a field the FE may omit is the wrong risk on a build-ahead shape.
    authority: Authority | None = None
    due_on: dt.date
    recurrence: Recurrence = Recurrence.none
    # A live founder or team member of this workspace (D-LEG-32); checked in the service.
    owner_id: uuid.UUID | None = None
    # `anchor_day` is deliberately absent: it is derived from due_on on create and reset on any
    # PATCH that moves due_on, never set by the caller (spec D24). `status`, `done_at` and the
    # proof fields are absent too - they are reached through their own transitions.


class ComplianceUpdate(BaseModel):
    title: Name | None = None
    authority: Authority | None = None
    due_on: dt.date | None = None
    recurrence: Recurrence | None = None
    status: ComplianceStatus | None = None
    # Nullable: an explicit null CLEARS the owner, omitting the field leaves it alone.
    owner_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _no_explicit_null_on_required(self) -> "ComplianceUpdate":
        # title/due_on/recurrence/status are NOT NULL on the row, so an explicit null would hit a
        # NOT NULL violation at flush (500); reject it as 422 here instead. `authority` IS
        # nullable, so an explicit null legitimately CLEARS it. Omitting a field is a no-op.
        for field in ("title", "due_on", "recurrence", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} may not be null")
        return self


class ComplianceLinkCreate(BaseModel):
    """Exactly one of `document_id` (a rich document) or `file_id` (an uploaded file)."""

    document_id: uuid.UUID | None = None
    file_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> "ComplianceLinkCreate":
        if (self.document_id is None) == (self.file_id is None):
            raise ValueError("send exactly one of document_id or file_id")
        return self


EntityName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
RegNo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class LegalEntityPut(BaseModel):
    """`PUT /legal/entity`: the whole card. Omitted optional fields are cleared, so the body is
    always the full state the founder sees (that is what PUT means here)."""

    jurisdiction: str
    entity_type: str
    name: EntityName
    reg_no: RegNo | None = None
    formed_on: dt.date | None = None


# A note to the advisor is prose, not a title, so it gets its own bound. Trimmed like the rest,
# so a whitespace-only note is rejected rather than stored as blank.
AdvisorNote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class AdvisorRequestCreate(BaseModel):
    """`POST /legal/advisor-requests` (gap row 43): a document from the library plus a note.

    Exactly one of `document_id` / `file_id`, mirroring `ck_advisor_requests_target` and the data
    room's own item shape (D-LEG-16). Checked here so the caller gets a 422 field error instead
    of a database CHECK violation surfacing as a 500.
    """

    subject: Name
    advisor_user_id: uuid.UUID
    document_id: uuid.UUID | None = None
    file_id: uuid.UUID | None = None
    note: AdvisorNote | None = None

    @model_validator(mode="after")
    def _exactly_one_target(self) -> "AdvisorRequestCreate":
        if (self.document_id is None) == (self.file_id is None):
            raise ValueError("Send exactly one of document_id or file_id")
        return self


class AdvisorRequestCommentCreate(BaseModel):
    r"""`POST /legal/advisor-requests/{id}/comments` (gap row 45).

    Same bound and the same `\S` guard as `DocumentCommentCreate`, so a thread on a request
    behaves like a thread on a document and a whitespace-only comment is refused.
    """

    body: str = Field(min_length=1, max_length=5000, pattern=r"\S")
