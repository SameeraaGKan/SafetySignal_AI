from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models.enums import UserRole
from app.db.models.user import User
from app.dependencies import get_db, require_role
from app.schemas.reviewer import ApproveRequest, MarkDuplicateRequest, RequestFollowupRequest
from app.schemas.report import ReportDetail, FollowUpOut
from app.services import report_service

router = APIRouter(tags=["reviewer"])

REVIEWER_ROLES = (UserRole.reviewer, UserRole.admin)


@router.get("/reviewer/queues")
def get_queues(
    queue: str = "new",
    db: Session = Depends(get_db),
    _: User = Depends(require_role(*REVIEWER_ROLES)),
) -> dict:
    from app.schemas.report import ReportListItem

    reports = report_service.get_queue(db, queue)
    return {"queue": queue, "reports": [ReportListItem.model_validate(r) for r in reports]}


@router.post("/reports/{report_id}/approve", response_model=ReportDetail)
def approve(
    report_id: UUID,
    payload: ApproveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REVIEWER_ROLES)),
) -> ReportDetail:
    report_service.approve_report(db, report_id, payload.reviewer_notes, actor=str(user.user_id))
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


@router.post("/reports/{report_id}/request-followup", response_model=FollowUpOut)
def request_followup(
    report_id: UUID,
    payload: RequestFollowupRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REVIEWER_ROLES)),
) -> FollowUpOut:
    followup = report_service.request_followup(
        db, report_id, payload.missing_field, payload.question_text, actor=str(user.user_id)
    )
    return FollowUpOut.model_validate(followup)


@router.post("/reports/{report_id}/mark-duplicate", response_model=ReportDetail)
def mark_duplicate(
    report_id: UUID,
    payload: MarkDuplicateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REVIEWER_ROLES)),
) -> ReportDetail:
    report_service.mark_duplicate(db, report_id, payload.duplicate_of_report_id, actor=str(user.user_id))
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
