from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.enums import RiskLevel


class AreaPatch(BaseModel):
    # Only the text: a client can never set a level, a hint or a source.
    model_config = ConfigDict(extra="forbid")
    text: str


class AssumptionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    statement: str
    risk: RiskLevel = RiskLevel.medium


class BriefPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int  # the brief's CURRENT version (optimistic concurrency)
    areas: dict[str, AreaPatch] | None = None
    assumptions: list[AssumptionIn] | None = None


class BriefRestore(BaseModel):
    version: int  # the brief's CURRENT version, as on PATCH


class PushCanvas(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int  # the brief's CURRENT version, as shown (409 when it changed since)
    canvas_type: Literal["lean", "business_model"]
    dry_run: bool = False  # true: return what would be added, write nothing (the confirm dialog)


class PushAssumptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int  # the brief's CURRENT version, as shown (409 when it changed since)
    # candidate statements from the brief's `assumptions`, as shown
    statements: list[Annotated[str, Field(max_length=400)]] = Field(default=[], max_length=10)
    include_riskiest: bool = False  # also add the "Riskiest assumption" area, as high risk
    dry_run: bool = False
