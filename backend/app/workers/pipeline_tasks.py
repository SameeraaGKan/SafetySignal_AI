from datetime import date

import anthropic

from app.agents import extraction_agent, followup_agent, narrative_agent, triage_agent, validity_agent
from app.db.base import SessionLocal
from app.db.models.audit_log import AuditLog
from app.db.models.enums import (
    AgeUnit,
    CompletenessBand,
    Outcome,
    ReportStatus,
    SeriousnessFlag,
    Sex,
)
from app.db.models.event import Event
from app.db.models.followup import FollowUp
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report
from app.services import completeness_service, duplicate_service
from app.workers.celery_app import celery_app

RETRYABLE_ANTHROPIC_ERRORS = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
    anthropic.InternalServerError,
)


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@celery_app.task(bind=True, autoretry_for=RETRYABLE_ANTHROPIC_ERRORS, retry_backoff=True, max_retries=3)
def extract_task(self, report_id: str) -> str:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        fields = extraction_agent.run(report.original_text)

        # Patient (upsert single row per report for MVP)
        patient = db.query(Patient).filter(Patient.report_id == report_id).first()
        if patient is None:
            patient = Patient(report_id=report_id)
        p = fields.get("patient") or {}
        patient.initials = p.get("initials")
        patient.age = p.get("age")
        patient.age_unit = AgeUnit(p["age_unit"]) if p.get("age_unit") else None
        patient.sex = Sex(p["sex"]) if p.get("sex") else None
        patient.ai_confidence = p.get("confidence")
        patient.identifiable_patient_flag = bool(p.get("initials") or p.get("age"))
        db.add(patient)

        # Products: clear and re-insert for MVP simplicity
        db.query(Product).filter(Product.report_id == report_id).delete()
        for prod in fields.get("products", []):
            db.add(
                Product(
                    report_id=report_id,
                    product_name=prod["product_name"],
                    dose=prod.get("dose"),
                    route=prod.get("route"),
                    frequency=prod.get("frequency"),
                    start_date=_parse_date(prod.get("start_date")),
                    stop_date=_parse_date(prod.get("stop_date")),
                    indication=prod.get("indication"),
                    suspect_flag=prod.get("suspect_flag", True),
                    ai_confidence=prod.get("confidence"),
                )
            )

        # Events: clear and re-insert for MVP simplicity
        db.query(Event).filter(Event.report_id == report_id).delete()
        for ev in fields.get("events", []):
            db.add(
                Event(
                    report_id=report_id,
                    event_term=ev["event_term"],
                    event_description=ev.get("event_description", ""),
                    event_start_date=_parse_date(ev.get("event_start_date")),
                    outcome=Outcome(ev["outcome"]) if ev.get("outcome") else None,
                    hospitalized=ev.get("hospitalized"),
                    ai_confidence=ev.get("confidence"),
                )
            )

        db.add(
            AuditLog(
                report_id=report_id,
                action="field_extracted",
                actor="system:extraction_agent",
                after_value=fields,
            )
        )
        db.commit()
        return report_id
    finally:
        db.close()


@celery_app.task(bind=True, autoretry_for=RETRYABLE_ANTHROPIC_ERRORS, retry_backoff=True, max_retries=3)
def validate_task(self, report_id: str) -> str:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        fields_snapshot = _snapshot_fields(db, report_id)
        result = validity_agent.run(report.original_text, fields_snapshot)

        if not result.get("is_minimum_viable_case", True):
            report.status = ReportStatus.needs_followup
            db.add(report)

        db.add(
            AuditLog(
                report_id=report_id,
                action="validity_checked",
                actor="system:validity_agent",
                after_value=result,
            )
        )
        db.commit()
        return report_id
    finally:
        db.close()


@celery_app.task
def score_completeness_task(report_id: str) -> str:
    db = SessionLocal()
    try:
        score, band, missing = completeness_service.score_report(db, report_id)
        report = db.get(Report, report_id)
        report.completeness_score = score
        report.completeness_band = band
        db.add(report)
        db.add(
            AuditLog(
                report_id=report_id,
                action="completeness_scored",
                actor="system:completeness_service",
                after_value={"score": score, "band": band.value, "missing_fields": missing},
            )
        )
        db.commit()

        if band in (CompletenessBand.minor_followup, CompletenessBand.incomplete_usable, CompletenessBand.needs_major_followup) and missing:
            descriptions = completeness_service.missing_field_descriptions(missing)
            result = followup_agent.run(descriptions)
            for q in result.get("questions", []):
                db.add(
                    FollowUp(
                        report_id=report_id,
                        missing_field=q["missing_field"],
                        question_asked=q["question_text"],
                    )
                )
            report = db.get(Report, report_id)
            report.follow_up_required = bool(result.get("questions"))
            db.add(report)
            db.commit()
        return report_id
    finally:
        db.close()


@celery_app.task(bind=True, autoretry_for=RETRYABLE_ANTHROPIC_ERRORS, retry_backoff=True, max_retries=3)
def triage_task(self, report_id: str) -> str:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        fields_snapshot = _snapshot_fields(db, report_id)
        result = triage_agent.run(report.original_text, fields_snapshot)

        report.triage_categories = result.get("triage_categories", [])
        report.seriousness_flag = SeriousnessFlag(result["seriousness_flag"])
        report.show_emergency_warning = bool(result.get("show_emergency_warning", False))
        db.add(report)

        for event in db.query(Event).filter(Event.report_id == report_id).all():
            event.seriousness_criteria = result.get("seriousness_criteria_hit", [])
            db.add(event)

        db.add(
            AuditLog(
                report_id=report_id,
                action="triage_classified",
                actor="system:triage_agent",
                after_value=result,
            )
        )
        db.commit()
        return report_id
    finally:
        db.close()


@celery_app.task(bind=True, autoretry_for=RETRYABLE_ANTHROPIC_ERRORS, retry_backoff=True, max_retries=3)
def generate_narrative_task(self, report_id: str) -> str:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        fields_snapshot = _snapshot_fields(db, report_id)
        narrative = narrative_agent.run(report.original_text, fields_snapshot)
        report.generated_narrative = narrative
        db.add(report)
        db.add(
            AuditLog(
                report_id=report_id,
                action="narrative_generated",
                actor="system:narrative_agent",
                after_value={"generated_narrative": narrative},
            )
        )
        db.commit()
        return report_id
    finally:
        db.close()


@celery_app.task
def persist_and_audit_task(report_id: str) -> str:
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        before_status = report.status.value

        if report.status not in (ReportStatus.needs_followup,):
            if report.completeness_band in (CompletenessBand.pv_ready, CompletenessBand.minor_followup):
                report.status = ReportStatus.ready_for_review
            else:
                report.status = ReportStatus.needs_followup
        db.add(report)

        duplicate_ids = duplicate_service.find_candidates(db, report_id)
        if duplicate_ids and "duplicate_report" not in (report.triage_categories or []):
            report.triage_categories = [*report.triage_categories, "duplicate_report"]
            db.add(report)

        db.add(
            AuditLog(
                report_id=report_id,
                action="status_change",
                actor="system:pipeline",
                before_value={"status": before_status},
                after_value={"status": report.status.value, "duplicate_candidates": [str(d) for d in duplicate_ids]},
            )
        )
        db.commit()
        return report_id
    finally:
        db.close()


def _snapshot_fields(db, report_id: str) -> dict:
    patient = db.query(Patient).filter(Patient.report_id == report_id).first()
    products = db.query(Product).filter(Product.report_id == report_id).all()
    events = db.query(Event).filter(Event.report_id == report_id).all()
    return {
        "patient": {
            "initials": patient.initials if patient else None,
            "age": float(patient.age) if patient and patient.age is not None else None,
            "sex": patient.sex.value if patient and patient.sex else None,
        }
        if patient
        else None,
        "products": [
            {"product_name": p.product_name, "dose": p.dose, "suspect_flag": p.suspect_flag} for p in products
        ],
        "events": [
            {
                "event_term": e.event_term,
                "event_description": e.event_description,
                "outcome": e.outcome.value if e.outcome else None,
                "hospitalized": e.hospitalized,
            }
            for e in events
        ],
    }
