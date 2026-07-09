from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models.chat_message import ChatMessage
from app.db.models.enums import ReportStatus, SourceChannel
from app.db.models.report import Report
from app.dependencies import get_current_user_optional, get_db
from app.schemas.intake import (
    ChatMessageOut,
    CompleteSessionResponse,
    ConsentRequest,
    CreateSessionRequest,
    CreateSessionResponse,
    ManualIntakeRequest,
    ManualIntakeResponse,
    PostMessageRequest,
    PostMessageResponse,
    SessionDetailResponse,
)
from app.services import intake_service

router = APIRouter(prefix="/intake", tags=["intake"])


@router.post("/sessions", response_model=CreateSessionResponse, status_code=201)
def create_session(
    payload: CreateSessionRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user_optional),
) -> CreateSessionResponse:
    session, report = intake_service.create_session(
        db, payload.reporter_type, payload.channel, user.user_id if user else None
    )
    return CreateSessionResponse(session_id=session.session_id, report_id=report.report_id, requires_consent=True)


@router.post("/sessions/{session_id}/consent")
def give_consent(session_id: UUID, payload: ConsentRequest, db: Session = Depends(get_db)) -> dict:
    session = intake_service.record_consent(db, session_id, payload.consent_given)
    if payload.consent_given:
        first_question = intake_service.get_first_question(db, session)
        return {"status": "consent_recorded", "first_question": ChatMessageOut.model_validate(first_question)}
    return {"status": "consent_declined"}


@router.post("/sessions/{session_id}/messages", response_model=PostMessageResponse)
def post_message(session_id: UUID, payload: PostMessageRequest, db: Session = Depends(get_db)) -> PostMessageResponse:
    result = intake_service.post_message(db, session_id, payload.content)
    return PostMessageResponse(
        user_message=ChatMessageOut.model_validate(result["user_message"]),
        agent_message=ChatMessageOut.model_validate(result["agent_message"]),
        session_status=result["session_status"],
        is_complete=result["is_complete"],
        show_emergency_warning=result["show_emergency_warning"],
    )


@router.get("/sessions/{session_id}", response_model=SessionDetailResponse)
def get_session(session_id: UUID, db: Session = Depends(get_db)) -> SessionDetailResponse:
    session = intake_service.get_session_detail(db, session_id)
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .all()
    )
    return SessionDetailResponse(
        session_id=session.session_id,
        report_id=session.report_id,
        reporter_type=session.reporter_type,
        status=session.status,
        current_slot=session.current_slot,
        consent_given_at=session.consent_given_at,
        messages=[ChatMessageOut.model_validate(m) for m in messages],
    )


@router.post("/manual", response_model=ManualIntakeResponse, status_code=201)
def manual_intake(
    payload: ManualIntakeRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user_optional),
) -> ManualIntakeResponse:
    report = Report(
        reporter_type=payload.reporter_type,
        source_channel=SourceChannel.manual_form,
        original_text=payload.pasted_note or "",
        status=ReportStatus.submitted,
        reported_by_user_id=user.user_id if user else None,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    from app.workers.chains import build_intake_pipeline

    build_intake_pipeline(str(report.report_id)).apply_async()

    return ManualIntakeResponse(report_id=report.report_id, status=report.status.value)
