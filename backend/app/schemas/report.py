from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel

from app.db.models.enums import (
    AgeUnit,
    CompletenessBand,
    Outcome,
    ReporterType,
    ReportStatus,
    Sex,
    SourceChannel,
)
from app.schemas.intake import ChatMessageOut


class PatientOut(BaseModel):
    initials: str | None
    age: float | None
    age_unit: AgeUnit | None
    sex: Sex | None
    weight_kg: float | None
    country: str | None
    state: str | None
    identifiable_patient_flag: bool
    ai_confidence: float | None

    model_config = {"from_attributes": True}


class ProductOut(BaseModel):
    product_id: UUID
    product_name: str
    dose: str | None
    route: str | None
    frequency: str | None
    start_date: date | None
    stop_date: date | None
    lot_number: str | None
    indication: str | None
    suspect_flag: bool
    ai_confidence: float | None

    model_config = {"from_attributes": True}


class ProductUpdate(BaseModel):
    product_name: str | None = None
    dose: str | None = None
    route: str | None = None
    frequency: str | None = None
    indication: str | None = None
    suspect_flag: bool | None = None


class EventOut(BaseModel):
    event_id: UUID
    event_term: str
    event_description: str
    event_start_date: date | None
    event_end_date: date | None
    outcome: Outcome | None
    hospitalized: bool | None
    seriousness_criteria: list[str]
    ai_confidence: float | None

    model_config = {"from_attributes": True}


class FollowUpOut(BaseModel):
    followup_id: UUID
    missing_field: str
    question_asked: str
    response_received: str | None
    status: str
    date_requested: datetime
    date_completed: datetime | None

    model_config = {"from_attributes": True}


class ReportListItem(BaseModel):
    report_id: UUID
    reporter_type: ReporterType
    status: ReportStatus
    seriousness_flag: str | None
    triage_categories: list[str]
    completeness_score: int | None
    completeness_band: CompletenessBand | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportDetail(BaseModel):
    report_id: UUID
    reporter_type: ReporterType
    source_channel: SourceChannel
    original_text: str
    status: ReportStatus
    seriousness_flag: str | None
    triage_categories: list[str]
    completeness_score: int | None
    completeness_band: CompletenessBand | None
    duplicate_of_report_id: UUID | None
    follow_up_required: bool
    generated_narrative: str | None
    show_emergency_warning: bool
    reviewer_notes: str | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None

    patient: PatientOut | None
    products: list[ProductOut]
    events: list[EventOut]
    followups: list[FollowUpOut]
    messages: list[ChatMessageOut]

    model_config = {"from_attributes": True}


class ReportPatchRequest(BaseModel):
    patient: dict | None = None
    products: list[dict] | None = None
    events: list[dict] | None = None
    reviewer_notes: str | None = None
