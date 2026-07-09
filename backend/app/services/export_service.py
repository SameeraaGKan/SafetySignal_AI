import csv
import io
import json
from uuid import UUID

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy.orm import Session

from app.db.models.event import Event
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report


def _report_dict(db: Session, report_id: UUID) -> dict:
    report = db.get(Report, report_id)
    patient = db.query(Patient).filter(Patient.report_id == report_id).first()
    products = db.query(Product).filter(Product.report_id == report_id).all()
    events = db.query(Event).filter(Event.report_id == report_id).all()

    return {
        "report_id": str(report.report_id),
        "reporter_type": report.reporter_type.value,
        "status": report.status.value,
        "seriousness_flag": report.seriousness_flag.value if report.seriousness_flag else None,
        "triage_categories": report.triage_categories,
        "completeness_score": report.completeness_score,
        "completeness_band": report.completeness_band.value if report.completeness_band else None,
        "created_at": report.created_at.isoformat() if report.created_at else None,
        "patient": {
            "initials": patient.initials if patient else None,
            "age": float(patient.age) if patient and patient.age is not None else None,
            "age_unit": patient.age_unit.value if patient and patient.age_unit else None,
            "sex": patient.sex.value if patient and patient.sex else None,
        }
        if patient
        else None,
        "products": [
            {
                "product_name": p.product_name,
                "dose": p.dose,
                "route": p.route,
                "frequency": p.frequency,
                "indication": p.indication,
                "suspect_flag": p.suspect_flag,
            }
            for p in products
        ],
        "events": [
            {
                "event_term": e.event_term,
                "event_description": e.event_description,
                "event_start_date": e.event_start_date.isoformat() if e.event_start_date else None,
                "outcome": e.outcome.value if e.outcome else None,
                "hospitalized": e.hospitalized,
            }
            for e in events
        ],
        "generated_narrative": report.generated_narrative,
        "original_text": report.original_text,
    }


def export_json(db: Session, report_id: UUID) -> bytes:
    data = _report_dict(db, report_id)
    return json.dumps(data, indent=2).encode("utf-8")


def export_csv(db: Session, report_id: UUID) -> bytes:
    data = _report_dict(db, report_id)
    flat = {
        "report_id": data["report_id"],
        "reporter_type": data["reporter_type"],
        "status": data["status"],
        "seriousness_flag": data["seriousness_flag"],
        "triage_categories": ";".join(data["triage_categories"]),
        "completeness_score": data["completeness_score"],
        "completeness_band": data["completeness_band"],
        "patient_initials": (data["patient"] or {}).get("initials"),
        "patient_age": (data["patient"] or {}).get("age"),
        "patient_sex": (data["patient"] or {}).get("sex"),
        "suspect_product": data["products"][0]["product_name"] if data["products"] else None,
        "suspect_dose": data["products"][0]["dose"] if data["products"] else None,
        "event_term": data["events"][0]["event_term"] if data["events"] else None,
        "event_outcome": data["events"][0]["outcome"] if data["events"] else None,
        "generated_narrative": data["generated_narrative"],
    }
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(flat.keys()))
    writer.writeheader()
    writer.writerow(flat)
    return buf.getvalue().encode("utf-8")


def export_pdf(db: Session, report_id: UUID) -> bytes:
    data = _report_dict(db, report_id)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, topMargin=0.75 * inch, bottomMargin=0.75 * inch)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"SafeSignal AI — Case Summary ({data['report_id']})", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"<b>Status:</b> {data['status']}", styles["Normal"]),
        Paragraph(f"<b>Reporter type:</b> {data['reporter_type']}", styles["Normal"]),
        Paragraph(f"<b>Seriousness:</b> {data['seriousness_flag'] or 'not yet triaged'}", styles["Normal"]),
        Paragraph(
            f"<b>Completeness:</b> {data['completeness_score']}% ({data['completeness_band'] or 'n/a'})",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("<b>Narrative</b>", styles["Heading2"]),
        Paragraph(data["generated_narrative"] or "(not yet generated)", styles["Normal"]),
    ]
    if data["products"]:
        story.append(Spacer(1, 12))
        story.append(Paragraph("<b>Suspect Product</b>", styles["Heading2"]))
        p = data["products"][0]
        story.append(Paragraph(f"{p['product_name']} — dose: {p['dose'] or 'unknown'}", styles["Normal"]))
    if data["events"]:
        story.append(Spacer(1, 12))
        story.append(Paragraph("<b>Event</b>", styles["Heading2"]))
        e = data["events"][0]
        story.append(Paragraph(f"{e['event_term']}: {e['event_description']}", styles["Normal"]))
    doc.build(story)
    return buf.getvalue()
