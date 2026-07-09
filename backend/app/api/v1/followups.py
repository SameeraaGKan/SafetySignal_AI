from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db, get_current_user_optional
from app.schemas.report import FollowUpOut
from app.schemas.reviewer import RespondFollowupRequest
from app.services import report_service

router = APIRouter(prefix="/followups", tags=["followups"])


@router.post("/{followup_id}/respond", response_model=FollowUpOut)
def respond(
    followup_id: UUID,
    payload: RespondFollowupRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user_optional),
) -> FollowUpOut:
    actor = str(user.user_id) if user else "reporter"
    followup = report_service.respond_followup(db, followup_id, payload.response_text, actor=actor)
    return FollowUpOut.model_validate(followup)
