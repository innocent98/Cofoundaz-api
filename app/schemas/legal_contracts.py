"""Request bodies for Legal slice 3 contracts (design §10, API L3-B). Closed models: an unknown
key is a 422, so a typo never silently does nothing."""

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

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
