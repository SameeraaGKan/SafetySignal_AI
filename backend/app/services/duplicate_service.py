from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models.event import Event
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report

DATE_WINDOW_DAYS = 30


def find_candidates(db: Session, report_id: UUID) -> list[UUID]:
    """Naive MVP heuristic: fuzzy product-name match + (same reporter OR same patient
    initials/age/sex signature) + event start dates within DATE_WINDOW_DAYS. Never
    auto-merges — only surfaces candidates for a human reviewer to confirm."""
    report = db.get(Report, report_id)
    if report is None:
        return []

    products = db.query(Product).filter(Product.report_id == report_id, Product.suspect_flag.is_(True)).all()
    if not products:
        return []
    product_names = {p.product_name.strip().lower() for p in products if p.product_name}
    if not product_names:
        return []

    patient = db.query(Patient).filter(Patient.report_id == report_id).first()
    events = db.query(Event).filter(Event.report_id == report_id).all()
    event_dates = [e.event_start_date for e in events if e.event_start_date]

    candidate_ids: set[UUID] = set()

    other_reports = (
        db.query(Report)
        .filter(Report.report_id != report_id, Report.status != "draft")
        .all()
    )
    for other in other_reports:
        other_products = (
            db.query(Product).filter(Product.report_id == other.report_id, Product.suspect_flag.is_(True)).all()
        )
        other_names = {p.product_name.strip().lower() for p in other_products if p.product_name}
        if not (product_names & other_names):
            continue

        same_reporter = (
            report.reported_by_user_id is not None and report.reported_by_user_id == other.reported_by_user_id
        )

        other_patient = db.query(Patient).filter(Patient.report_id == other.report_id).first()
        same_patient_signature = bool(
            patient
            and other_patient
            and patient.initials
            and patient.initials == other_patient.initials
            and patient.age == other_patient.age
            and patient.sex == other_patient.sex
        )

        if not (same_reporter or same_patient_signature):
            continue

        if event_dates:
            other_events = db.query(Event).filter(Event.report_id == other.report_id).all()
            other_dates = [e.event_start_date for e in other_events if e.event_start_date]
            dates_close = any(
                abs((d1 - d2).days) <= DATE_WINDOW_DAYS for d1 in event_dates for d2 in other_dates
            )
            if other_dates and not dates_close:
                continue

        candidate_ids.add(other.report_id)

    return list(candidate_ids)
