from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db.models.audit_log import AuditLog
from app.db.models.enums import UserRole
from app.db.models.user import User
from app.dependencies import get_db, require_role
from app.services import export_service, report_service

router = APIRouter(prefix="/reports", tags=["export"])

REVIEWER_ROLES = (UserRole.reviewer, UserRole.admin)

MEDIA_TYPES = {
    "json": "application/json",
    "csv": "text/csv",
    "pdf": "application/pdf",
}


@router.get("/{report_id}/export")
def export_report(
    report_id: UUID,
    format: str = Query(default="json"),
    db: Session = Depends(get_db),
    _: User = Depends(require_role(*REVIEWER_ROLES)),
) -> Response:
    report_service.get_report_or_404(db, report_id)
    if format not in MEDIA_TYPES:
        raise HTTPException(status_code=400, detail="format must be one of: json, csv, pdf")

    if format == "json":
        content = export_service.export_json(db, report_id)
    elif format == "csv":
        content = export_service.export_csv(db, report_id)
    else:
        content = export_service.export_pdf(db, report_id)

    db.add(AuditLog(report_id=report_id, action="export", actor="reviewer", after_value={"format": format}))
    db.commit()

    return Response(
        content=content,
        media_type=MEDIA_TYPES[format],
        headers={"Content-Disposition": f'attachment; filename="report_{report_id}.{format}"'},
    )
