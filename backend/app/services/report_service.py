from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.db.models.audit_log import AuditLog
from app.db.models.chat_message import ChatMessage
from app.db.models.enums import FollowUpStatus, ReportStatus
from app.db.models.event import Event
from app.db.models.followup import FollowUp
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report

QUEUE_FILTERS = {
    "new": lambda q: q.filter(Report.status.in_([ReportStatus.submitted, ReportStatus.in_review])),
    "serious_urgent": lambda q: q.filter(Report.seriousness_flag.in_(["serious", "urgent"])),
    "missing_info": lambda q: q.filter(Report.status == ReportStatus.needs_followup),
    "ready_for_review": lambda q: q.filter(Report.status == ReportStatus.ready_for_review),
    "duplicate_check": lambda q: q.filter(Report.triage_categories.contains(["duplicate_report"])),
}


def get_queue(db: Session, queue: str, page: int = 1, page_size: int = 25) -> list[Report]:
    if queue not in QUEUE_FILTERS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown queue: {queue}")
    q = db.query(Report)
    q = QUEUE_FILTERS[queue](q)
    q = q.order_by(Report.created_at.desc())
    return q.offset((page - 1) * page_size).limit(page_size).all()


def get_report_or_404(db: Session, report_id: UUID) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


def get_report_detail_bundle(db: Session, report_id: UUID) -> dict:
    report = get_report_or_404(db, report_id)
    patient = db.query(Patient).filter(Patient.report_id == report_id).first()
    products = db.query(Product).filter(Product.report_id == report_id).order_by(Product.suspect_flag.desc()).all()
    events = db.query(Event).filter(Event.report_id == report_id).all()
    followups = db.query(FollowUp).filter(FollowUp.report_id == report_id).order_by(FollowUp.date_requested.desc()).all()
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.report_id == report_id)
        .order_by(ChatMessage.created_at)
        .all()
    )
    return {
        "report": report,
        "patient": patient,
        "products": products,
        "events": events,
        "followups": followups,
        "messages": messages,
    }


def patch_report(db: Session, report_id: UUID, payload: dict, actor: str) -> Report:
    report = get_report_or_404(db, report_id)

    if "reviewer_notes" in payload and payload["reviewer_notes"] is not None:
        before = report.reviewer_notes
        report.reviewer_notes = payload["reviewer_notes"]
        db.add(AuditLog(report_id=report_id, action="human_edit", actor=actor, before_value={"reviewer_notes": before}, after_value={"reviewer_notes": payload["reviewer_notes"]}))

    if payload.get("patient"):
        patient = db.query(Patient).filter(Patient.report_id == report_id).first()
        if patient:
            before = {c.name: str(getattr(patient, c.name)) for c in patient.__table__.columns}
            for key, value in payload["patient"].items():
                if hasattr(patient, key):
                    setattr(patient, key, value)
            after = {c.name: str(getattr(patient, c.name)) for c in patient.__table__.columns}
            db.add(AuditLog(report_id=report_id, action="human_edit", actor=actor, before_value=before, after_value=after))

    if payload.get("products"):
        for product_update in payload["products"]:
            product_id = product_update.get("product_id")
            if not product_id:
                continue
            product = db.get(Product, UUID(product_id) if isinstance(product_id, str) else product_id)
            if product is None or str(product.report_id) != str(report_id):
                continue
            before = {c.name: str(getattr(product, c.name)) for c in product.__table__.columns}
            for key, value in product_update.items():
                if key != "product_id" and hasattr(product, key):
                    setattr(product, key, value)
            after = {c.name: str(getattr(product, c.name)) for c in product.__table__.columns}
            db.add(AuditLog(report_id=report_id, action="human_edit", actor=actor, before_value=before, after_value=after))

    if payload.get("events"):
        for event_update in payload["events"]:
            event_id = event_update.get("event_id")
            if not event_id:
                continue
            event = db.get(Event, UUID(event_id) if isinstance(event_id, str) else event_id)
            if event is None or str(event.report_id) != str(report_id):
                continue
            before = {c.name: str(getattr(event, c.name)) for c in event.__table__.columns}
            for key, value in event_update.items():
                if key != "event_id" and hasattr(event, key):
                    setattr(event, key, value)
            after = {c.name: str(getattr(event, c.name)) for c in event.__table__.columns}
            db.add(AuditLog(report_id=report_id, action="human_edit", actor=actor, before_value=before, after_value=after))

    db.commit()
    db.refresh(report)
    return report


def approve_report(db: Session, report_id: UUID, reviewer_notes: str | None, actor: str) -> Report:
    report = get_report_or_404(db, report_id)
    before_status = report.status.value
    report.status = ReportStatus.approved
    if reviewer_notes:
        report.reviewer_notes = reviewer_notes
    db.add(report)
    db.add(
        AuditLog(
            report_id=report_id,
            action="status_change",
            actor=actor,
            before_value={"status": before_status},
            after_value={"status": ReportStatus.approved.value},
        )
    )
    db.commit()
    db.refresh(report)
    return report


def request_followup(db: Session, report_id: UUID, missing_field: str, question_text: str, actor: str) -> FollowUp:
    report = get_report_or_404(db, report_id)
    followup = FollowUp(report_id=report_id, missing_field=missing_field, question_asked=question_text)
    db.add(followup)
    before_status = report.status.value
    report.status = ReportStatus.needs_followup
    report.follow_up_required = True
    db.add(report)
    db.add(
        AuditLog(
            report_id=report_id,
            action="followup_requested",
            actor=actor,
            before_value={"status": before_status},
            after_value={"missing_field": missing_field, "question_text": question_text},
        )
    )
    db.commit()
    db.refresh(followup)
    return followup


def respond_followup(db: Session, followup_id: UUID, response_text: str, actor: str) -> FollowUp:
    followup = db.get(FollowUp, followup_id)
    if followup is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found")
    followup.response_received = response_text
    followup.status = FollowUpStatus.answered
    followup.date_completed = datetime.now(timezone.utc)
    db.add(followup)
    db.add(
        AuditLog(
            report_id=followup.report_id,
            action="followup_answered",
            actor=actor,
            after_value={"missing_field": followup.missing_field, "response": response_text},
        )
    )
    db.commit()
    db.refresh(followup)

    report = get_report_or_404(db, followup.report_id)
    report.original_text = f"{report.original_text}\n\nFollow-up ({followup.missing_field}): {response_text}"
    db.add(report)
    db.commit()

    from app.workers.chains import build_intake_pipeline

    build_intake_pipeline(str(report.report_id)).apply_async()
    return followup


def mark_duplicate(db: Session, report_id: UUID, duplicate_of_report_id: UUID, actor: str) -> Report:
    report = get_report_or_404(db, report_id)
    get_report_or_404(db, duplicate_of_report_id)  # 404s if the target doesn't exist
    report.duplicate_of_report_id = duplicate_of_report_id
    db.add(report)
    db.add(
        AuditLog(
            report_id=report_id,
            action="marked_duplicate",
            actor=actor,
            after_value={"duplicate_of_report_id": str(duplicate_of_report_id)},
        )
    )
    db.commit()
    db.refresh(report)
    return report
