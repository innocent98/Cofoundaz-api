from pydantic import BaseModel, ConfigDict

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
