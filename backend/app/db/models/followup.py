import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.enums import FollowUpStatus


class FollowUp(Base):
    __tablename__ = "followups"

    followup_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reports.report_id"), nullable=False)
    missing_field: Mapped[str] = mapped_column(String(100), nullable=False)
    question_asked: Mapped[str] = mapped_column(Text, nullable=False)
    response_received: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[FollowUpStatus] = mapped_column(
        Enum(FollowUpStatus, name="followup_status"), nullable=False, default=FollowUpStatus.pending
    )
    date_requested: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    date_completed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
