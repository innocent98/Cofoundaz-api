"""Request bodies for Legal slice 3 contracts (design §10, API L3-B). Closed models: an unknown
key is a 422, so a typo never silently does nothing."""

import uuid
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Counterparty = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class ContractCreate(BaseModel):
    """`POST /legal/contracts`: a Documents file (PDF or DOCX) or a rich document, never both.

    `source` says how the founder got here, for the list: `upload` (the FE just uploaded it
    through `POST /documents/files`) or `library` (picked from Documents). It defaults to
    `upload` for a file and `library` for a document."""

    model_config = ConfigDict(extra="forbid")

    file_id: uuid.UUID | None = None
    document_id: uuid.UUID | None = None
    title: Title | None = None
    counterparty: Counterparty | None = None
    source: Literal["upload", "library"] | None = None

    @model_validator(mode="after")
    def _exactly_one_target(self) -> "ContractCreate":
        if (self.document_id is None) == (self.file_id is None):
            raise ValueError("Send exactly one of document_id or file_id")
        return self


class ContractUpdate(BaseModel):
    """`PATCH /legal/contracts/{id}`. `status: archived` hides it from the default list;
    `status: open` brings it back (as `accepted` again if it had been accepted). An empty
    `counterparty` clears it."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    counterparty: Counterparty | None = None
    status: Literal["open", "archived"] | None = None


class ContractGenerate(BaseModel):
    """`POST /legal/templates/{key}/generate` (design §3.3): the template's field values plus an
    optional title and counterparty. Values are checked by the Documents generator (unknown
    field, not text, too long are 422 field errors on `values.<key>`)."""

    model_config = ConfigDict(extra="forbid")

    values: dict[str, Any] = Field(default_factory=dict)
    title: Title | None = None
    counterparty: Counterparty | None = None


AdvisorNote = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class ContractSendToAdvisor(BaseModel):
    """`POST /legal/contracts/{id}/send-to-advisor` (design §5.1, D-LEG-30). The subject is set by
    the server ("Review: {contract title}") and the attachment is the contract's own document or
    file, so the founder only chooses who and, optionally, what to say."""

    model_config = ConfigDict(extra="forbid")

    advisor_user_id: uuid.UUID
    note: AdvisorNote | None = None


class ContractAccept(BaseModel):
    """`POST /legal/contracts/{id}/accept` (design §5.2, D-LEG-27). Both flags are about the
    review of the CURRENT text: `acknowledge_high_risk` when it has high risk findings,
    `acknowledge_unreviewed` when the current text has no finished review."""

    model_config = ConfigDict(extra="forbid")

    acknowledge_high_risk: bool = False
    acknowledge_unreviewed: bool = False
