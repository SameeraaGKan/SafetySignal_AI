from sqlalchemy.orm import Session

from app.db.models.enums import CompletenessBand
from app.db.models.event import Event
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report

# (field_key, weight, human_description) — weights sum to 100.
CHECKLIST = [
    ("reporter_relationship", 10, "who is reporting (patient, caregiver, doctor, etc.)"),
    ("patient_demographics", 10, "basic patient info (age, sex, or initials)"),
    ("suspect_product_name", 20, "the name of the suspected medicine"),
    ("product_dose", 10, "the dose of the medicine"),
    ("event_description", 20, "a description of the reaction"),
    ("event_start_date", 10, "when the reaction started"),
    ("event_outcome", 10, "the outcome of the reaction"),
    ("hospitalization_status", 10, "whether the patient was hospitalized"),
]


def _band_for_score(score: int) -> CompletenessBand:
    if score >= 90:
        return CompletenessBand.pv_ready
    if score >= 70:
        return CompletenessBand.minor_followup
    if score >= 40:
        return CompletenessBand.incomplete_usable
    return CompletenessBand.needs_major_followup


def score_report(db: Session, report_id) -> tuple[int, CompletenessBand, list[str]]:
    report = db.get(Report, report_id)
    patient = db.query(Patient).filter(Patient.report_id == report_id).first()
    products = db.query(Product).filter(Product.report_id == report_id).all()
    events = db.query(Event).filter(Event.report_id == report_id).all()
    suspect_product = next((p for p in products if p.suspect_flag), products[0] if products else None)
    primary_event = events[0] if events else None

    present = {
        "reporter_relationship": bool(report and report.reporter_type),
        "patient_demographics": bool(patient and (patient.initials or patient.age or patient.sex)),
        "suspect_product_name": bool(suspect_product and suspect_product.product_name),
        "product_dose": bool(suspect_product and suspect_product.dose),
        "event_description": bool(primary_event and (primary_event.event_term or primary_event.event_description)),
        "event_start_date": bool(primary_event and primary_event.event_start_date),
        "event_outcome": bool(primary_event and primary_event.outcome),
        "hospitalization_status": bool(primary_event and primary_event.hospitalized is not None),
    }

    score = sum(weight for key, weight, _ in CHECKLIST if present.get(key))
    missing = [key for key, _, _ in CHECKLIST if not present.get(key)]
    band = _band_for_score(score)
    return score, band, missing


def missing_field_descriptions(missing_fields: list[str]) -> list[str]:
    lookup = {key: desc for key, _, desc in CHECKLIST}
    return [lookup[f] for f in missing_fields if f in lookup]
