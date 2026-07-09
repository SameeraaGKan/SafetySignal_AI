from uuid import UUID

from pydantic import BaseModel


class ApproveRequest(BaseModel):
    reviewer_notes: str | None = None


class RequestFollowupRequest(BaseModel):
    missing_field: str
    question_text: str


class MarkDuplicateRequest(BaseModel):
    duplicate_of_report_id: UUID


class RespondFollowupRequest(BaseModel):
    response_text: str
