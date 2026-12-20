"""Resumable automatic publication records; originals and edits remain explicit."""

from typing import Literal

from pydantic import Field, field_validator

from editorial_studio.contracts.models import StrictModel
from editorial_studio.creative.models import CreativeSpread, CriticAssessment


class EditorialSection(StrictModel):
    title: str = Field(min_length=1, max_length=180)
    deck: str = Field(min_length=1, max_length=350)
    body: str = Field(min_length=1, max_length=5000)
    image_indices: list[int] = Field(default_factory=list, max_length=20)
    direction: Literal["photographic", "literary", "energetic", "typographic"] = "photographic"

    @field_validator("title", "deck", "body")
    @classmethod
    def meaningful_copy(cls, value):
        if not value.strip():
            raise ValueError("Editorial fields cannot contain only whitespace")
        return value


class EditorialPlan(StrictModel):
    title: str = Field(min_length=1, max_length=180)
    pairing: Literal["quiet-serif", "direct-sans"] = "direct-sans"
    accent: str = Field(default="#b63d26", pattern=r"^#[0-9a-fA-F]{6}$")
    sections: list[EditorialSection] = Field(min_length=1, max_length=64)
    rationale: str


class EditorialCheck(StrictModel):
    accepted: bool
    issues: list[str]


class EditorialRevision(StrictModel):
    id: str
    project_id: str
    original_asset_id: str
    source_start: int
    source_end: int
    plan: EditorialPlan
    model_edited: bool
    check: EditorialCheck | None = None
    findings: list[str] = Field(default_factory=list)


class CopyfitRepair(StrictModel):
    id: str
    project_id: str
    original: EditorialSection
    revised: EditorialSection
    failures: list[str]
    model_edited: bool = False
    check: EditorialCheck | None = None


class ReferenceShortlist(StrictModel):
    id: str
    project_id: str
    story_id: str
    reference_ids: list[str]
    scores: list[float]
    reasons: list[str]


class MagazinePage(StrictModel):
    number: int
    spread_index: int
    side: Literal["left", "right"]


class AutomaticMagazine(StrictModel):
    id: str
    project_id: str
    title: str
    input_fingerprint: str
    original_text_asset_id: str
    original_photo_asset_ids: list[str]
    identity_id: str
    revision_ids: list[str]
    spreads: list[CreativeSpread]
    pages: list[MagazinePage]
    pdf_asset_id: str
    contact_sheet_asset_id: str
    findings: list[str] = Field(default_factory=list)
    selected_program_ids: list[str] = Field(default_factory=list)
    visual_review: CriticAssessment | None = None
    state: Literal["ready_for_review", "ready_with_findings"] = "ready_for_review"


class MagazineProgress(StrictModel):
    id: str
    project_id: str
    phase: str
    detail: str
    completed_spreads: int = 0
    planned_spreads: int = 0
