from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.db.models.enums import ChatMessageType, ChatSender, ReporterType, SessionStatus, SourceChannel


class CreateSessionRequest(BaseModel):
    reporter_type: ReporterType
    channel: SourceChannel = SourceChannel.chat


class CreateSessionResponse(BaseModel):
    session_id: UUID
    report_id: UUID
    requires_consent: bool = True
    first_question: str | None = None


class ConsentRequest(BaseModel):
    consent_given: bool


class ChatMessageOut(BaseModel):
    message_id: UUID
    sender: ChatSender
    content: str
    message_type: ChatMessageType
    created_at: datetime

    model_config = {"from_attributes": True}


class PostMessageRequest(BaseModel):
    content: str


class PostMessageResponse(BaseModel):
    user_message: ChatMessageOut
    agent_message: ChatMessageOut
    session_status: SessionStatus
    is_complete: bool
    show_emergency_warning: bool = False


class SessionDetailResponse(BaseModel):
    session_id: UUID
    report_id: UUID
    reporter_type: ReporterType
    status: SessionStatus
    current_slot: str | None
    consent_given_at: datetime | None
    messages: list[ChatMessageOut]


class CompleteSessionResponse(BaseModel):
    report_id: UUID
    status: str


class ManualIntakeRequest(BaseModel):
    reporter_type: ReporterType
    pasted_note: str | None = None
    structured_fields: dict | None = None


class ManualIntakeResponse(BaseModel):
    report_id: UUID
    status: str
