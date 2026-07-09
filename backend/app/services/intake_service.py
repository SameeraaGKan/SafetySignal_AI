from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.agents.empathy_agent import detect_emergency_language, generate_next_message
from app.db.models.audit_log import AuditLog
from app.db.models.chat_message import ChatMessage
from app.db.models.enums import (
    ChatMessageType,
    ChatSender,
    ReportStatus,
    SessionStatus,
    SourceChannel,
)
from app.db.models.intake_session import IntakeSession
from app.db.models.report import Report
from app.services.slots import first_slot, next_slot_after

EMERGENCY_WARNING_TEXT = (
    "This tool does not provide medical advice. For emergency symptoms such as difficulty "
    "breathing, chest pain, severe allergic reaction, fainting, or life-threatening symptoms, "
    "call emergency services immediately."
)

DISCLAIMER_TEXT = (
    "Thank you for sharing this. I'll ask a few simple questions so the safety team can "
    "understand what happened. This tool does not provide medical advice or diagnose "
    "conditions — it only collects information for a human reviewer."
)


def _get_session_or_404(db: Session, session_id: UUID) -> IntakeSession:
    session = db.get(IntakeSession, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Intake session not found")
    return session


def create_session(db: Session, reporter_type, channel: SourceChannel, user_id: UUID | None) -> tuple[IntakeSession, Report]:
    report = Report(
        reporter_type=reporter_type,
        source_channel=channel,
        status=ReportStatus.draft,
        reported_by_user_id=user_id,
    )
    db.add(report)
    db.flush()

    session = IntakeSession(
        report_id=report.report_id,
        reporter_type=reporter_type,
        channel=channel,
        status=SessionStatus.awaiting_user,
        current_slot=None,
        slots_filled={},
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    db.refresh(report)

    db.add(
        AuditLog(
            report_id=report.report_id,
            action="session_created",
            actor=str(user_id) if user_id else "anonymous",
            after_value={"reporter_type": reporter_type.value, "channel": channel.value},
        )
    )
    db.commit()
    return session, report


def record_consent(db: Session, session_id: UUID, consent_given: bool) -> IntakeSession:
    session = _get_session_or_404(db, session_id)
    from datetime import datetime, timezone

    if consent_given:
        session.consent_given_at = datetime.now(timezone.utc)
        session.status = SessionStatus.active
    else:
        session.status = SessionStatus.abandoned
    db.add(
        AuditLog(
            report_id=session.report_id,
            action="consent_recorded",
            actor="reporter",
            after_value={"consent_given": consent_given},
        )
    )
    db.commit()
    db.refresh(session)
    return session


def _persist_message(db: Session, session: IntakeSession, sender: ChatSender, content: str, message_type: ChatMessageType) -> ChatMessage:
    msg = ChatMessage(
        session_id=session.session_id,
        report_id=session.report_id,
        sender=sender,
        content=content,
        message_type=message_type,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def _transcript_for_llm(db: Session, session: IntakeSession) -> list[dict]:
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.session_id)
        .order_by(ChatMessage.created_at)
        .all()
    )
    role_map = {ChatSender.user: "user", ChatSender.agent: "assistant"}
    transcript = []
    for m in messages:
        if m.sender not in role_map:
            continue
        transcript.append({"role": role_map[m.sender], "content": m.content})
    return transcript


def get_first_question(db: Session, session: IntakeSession) -> ChatMessage:
    """Persists the disclaimer + the first guided question, called right after consent."""
    _persist_message(db, session, ChatSender.system, DISCLAIMER_TEXT, ChatMessageType.disclaimer)
    slot = first_slot()
    question_text = generate_next_message(
        transcript=[],
        next_slot_name=slot["name"],
        next_slot_description=slot["description"],
        user_just_said="(conversation start)",
    )
    session.current_slot = slot["name"]
    db.add(session)
    db.commit()
    return _persist_message(db, session, ChatSender.agent, question_text, ChatMessageType.question)


def post_message(db: Session, session_id: UUID, content: str) -> dict:
    session = _get_session_or_404(db, session_id)
    if session.status not in (SessionStatus.active, SessionStatus.awaiting_user):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This intake session is no longer active")
    if session.consent_given_at is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Consent is required before chatting")

    user_message = _persist_message(db, session, ChatSender.user, content, ChatMessageType.text)

    show_emergency_warning = detect_emergency_language(content)
    if show_emergency_warning:
        _persist_message(db, session, ChatSender.system, EMERGENCY_WARNING_TEXT, ChatMessageType.emergency_warning)

    # Mark the slot just answered as filled, then advance.
    slots_filled = dict(session.slots_filled or {})
    if session.current_slot:
        slots_filled[session.current_slot] = content
    session.slots_filled = slots_filled

    next_slot = next_slot_after(session.current_slot)

    if next_slot is None:
        session.status = SessionStatus.completed
        session.current_slot = None
        closing_text = (
            "Thank you — that's everything I need for now. A member of the safety team will review "
            "this report. You can review your summary on the next screen before it's submitted."
        )
        agent_message = _persist_message(db, session, ChatSender.agent, closing_text, ChatMessageType.text)
        db.add(session)
        db.commit()
        _finalize_report_text(db, session)
        return {
            "user_message": user_message,
            "agent_message": agent_message,
            "session_status": session.status,
            "is_complete": True,
            "show_emergency_warning": show_emergency_warning,
        }

    transcript = _transcript_for_llm(db, session)
    question_text = generate_next_message(
        transcript=transcript,
        next_slot_name=next_slot["name"],
        next_slot_description=next_slot["description"],
        user_just_said=content,
    )
    session.current_slot = next_slot["name"]
    db.add(session)
    db.commit()
    agent_message = _persist_message(db, session, ChatSender.agent, question_text, ChatMessageType.question)

    return {
        "user_message": user_message,
        "agent_message": agent_message,
        "session_status": session.status,
        "is_complete": False,
        "show_emergency_warning": show_emergency_warning,
    }


def _finalize_report_text(db: Session, session: IntakeSession) -> Report:
    """Concatenate the chat transcript into Report.original_text and enqueue the pipeline."""
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.session_id, ChatMessage.sender == ChatSender.user)
        .order_by(ChatMessage.created_at)
        .all()
    )
    narrative = "\n".join(m.content for m in messages)

    report = db.get(Report, session.report_id)
    report.original_text = narrative
    report.status = ReportStatus.submitted
    from datetime import datetime, timezone

    report.submitted_at = datetime.now(timezone.utc)
    db.add(report)
    db.add(
        AuditLog(
            report_id=report.report_id,
            action="status_change",
            actor="system:intake_service",
            before_value={"status": ReportStatus.draft.value},
            after_value={"status": ReportStatus.submitted.value},
        )
    )
    db.commit()
    db.refresh(report)

    from app.workers.chains import build_intake_pipeline

    build_intake_pipeline(str(report.report_id)).apply_async()
    return report


def get_session_detail(db: Session, session_id: UUID) -> IntakeSession:
    session = _get_session_or_404(db, session_id)
    return session
