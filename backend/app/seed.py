"""Seed script: `python -m app.seed`. Creates an admin, a reviewer, a couple of
sample reporter users, and a few demo reports at different pipeline stages so the
dashboard has content on first login."""

from app.db.base import Base, SessionLocal, engine
from app.db.models.enums import (
    CompletenessBand,
    ReporterType,
    ReportStatus,
    SeriousnessFlag,
    SourceChannel,
    UserRole,
)
from app.db.models.event import Event
from app.db.models.patient import Patient
from app.db.models.product import Product
from app.db.models.report import Report
from app.db.models.user import User
from app.security import hash_password


def upsert_user(db, email: str, name: str, role: UserRole, password: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    user = User(email=email, name=name, role=role, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = upsert_user(db, "admin@safesignal.ai", "Admin User", UserRole.admin, "changeme123")
        reviewer = upsert_user(db, "reviewer@safesignal.ai", "PV Reviewer", UserRole.reviewer, "changeme123")
        caregiver = upsert_user(db, "caregiver@example.com", "Jane Caregiver", UserRole.caregiver, "changeme123")
        print(f"Seeded users: {admin.email}, {reviewer.email}, {caregiver.email}")

        if db.query(Report).count() > 0:
            print("Reports already seeded, skipping demo report creation.")
            return

        # Demo report 1: ready for review, non-serious
        r1 = Report(
            reporter_type=ReporterType.caregiver,
            source_channel=SourceChannel.chat,
            original_text=(
                "My mother started a new diabetes medicine last week and now she has swelling and "
                "dizziness. She visited urgent care yesterday."
            ),
            status=ReportStatus.ready_for_review,
            seriousness_flag=SeriousnessFlag.non_serious,
            triage_categories=["non_serious"],
            completeness_score=85,
            completeness_band=CompletenessBand.minor_followup,
            reported_by_user_id=caregiver.user_id,
            generated_narrative=(
                "A patient reportedly experienced dizziness and swelling approximately one week after "
                "starting a new diabetes medicine. The event was reported by the patient's daughter. The "
                "patient visited urgent care. Outcome is ongoing."
            ),
        )
        db.add(r1)
        db.flush()
        db.add(Patient(report_id=r1.report_id, initials="M.K.", age=68, sex="female", identifiable_patient_flag=True))
        db.add(
            Product(
                report_id=r1.report_id,
                product_name="Metformin",
                dose="500 mg twice daily",
                indication="Diabetes",
                suspect_flag=True,
            )
        )
        db.add(
            Event(
                report_id=r1.report_id,
                event_term="Dizziness and swelling",
                event_description="Dizziness and facial swelling that worsened overnight.",
                hospitalized=False,
            )
        )

        # Demo report 2: serious, new
        r2 = Report(
            reporter_type=ReporterType.patient,
            source_channel=SourceChannel.chat,
            original_text="I started a new blood pressure pill and had trouble breathing and my throat felt tight.",
            status=ReportStatus.submitted,
            seriousness_flag=SeriousnessFlag.serious,
            triage_categories=["serious", "urgent_medical_concern"],
            completeness_score=55,
            completeness_band=CompletenessBand.incomplete_usable,
            show_emergency_warning=True,
        )
        db.add(r2)
        db.flush()
        db.add(Patient(report_id=r2.report_id, initials="A.B.", age=45, sex="male"))
        db.add(Product(report_id=r2.report_id, product_name="Lisinopril", suspect_flag=True))
        db.add(
            Event(
                report_id=r2.report_id,
                event_term="Difficulty breathing",
                event_description="Trouble breathing and throat tightness shortly after taking the medicine.",
                hospitalized=True,
                seriousness_criteria=["life_threatening"],
            )
        )

        # Demo report 3: needs follow-up
        r3 = Report(
            reporter_type=ReporterType.healthcare_professional,
            source_channel=SourceChannel.manual_form,
            original_text="Patient on new antibiotic developed a rash.",
            status=ReportStatus.needs_followup,
            completeness_score=35,
            completeness_band=CompletenessBand.needs_major_followup,
            follow_up_required=True,
        )
        db.add(r3)
        db.flush()
        db.add(Product(report_id=r3.report_id, product_name="Amoxicillin", suspect_flag=True))
        db.add(Event(report_id=r3.report_id, event_term="Rash", event_description="Skin rash after starting antibiotic."))

        db.commit()
        print(f"Seeded demo reports: {r1.report_id}, {r2.report_id}, {r3.report_id}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
