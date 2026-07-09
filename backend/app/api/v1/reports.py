from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.models.enums import UserRole
from app.db.models.user import User
from app.dependencies import get_db, require_role
from app.schemas.report import ReportDetail, ReportListItem, ReportPatchRequest
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])

REVIEWER_ROLES = (UserRole.reviewer, UserRole.admin)


@router.get("", response_model=list[ReportListItem])
def list_reports(
    queue: str = Query(default="new"),
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    _: User = Depends(require_role(*REVIEWER_ROLES)),
) -> list:
    return report_service.get_queue(db, queue, page=page)


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(
    report_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(*REVIEWER_ROLES)),
) -> ReportDetail:
    bundle = report_service.get_report_detail_bundle(db, report_id)
    report = bundle["report"]
    return ReportDetail(
        **{c.name: getattr(report, c.name) for c in report.__table__.columns},
        patient=bundle["patient"],
        products=bundle["products"],
        events=bundle["events"],
        followups=bundle["followups"],
        messages=bundle["messages"],
    )


@router.patch("/{report_id}", response_model=ReportDetail)
def patch_report(
    report_id: UUID,
    payload: ReportPatchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REVIEWER_ROLES)),
) -> ReportDetail:
    report_service.patch_report(db, report_id, payload.model_dump(exclude_none=True), actor=str(user.user_id))
    bundle = report_service.get_report_detail_bundle(db, report_id)
    report = bundle["report"]
    return ReportDetail(
        **{c.name: getattr(report, c.name) for c in report.__table__.columns},
        patient=bundle["patient"],
        products=bundle["products"],
        events=bundle["events"],
        followups=bundle["followups"],
        messages=bundle["messages"],
    )


@router.post("/{report_id}/reprocess")
def reprocess_report(
    report_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_role(*REVIEWER_ROLES)),
) -> dict:
    from app.workers.chains import build_intake_pipeline

    build_intake_pipeline(str(report_id)).apply_async()
    return {"status": "reprocessing_queued"}
