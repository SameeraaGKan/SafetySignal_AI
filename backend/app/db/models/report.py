import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.enums import (
    CompletenessBand,
    ReporterType,
    ReportStatus,
    SeriousnessFlag,
    SourceChannel,
)


class Report(Base):
    __tablename__ = "reports"

    report_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reporter_type: Mapped[ReporterType] = mapped_column(Enum(ReporterType, name="reporter_type"), nullable=False)
    source_channel: Mapped[SourceChannel] = mapped_column(Enum(SourceChannel, name="source_channel"), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status"), nullable=False, default=ReportStatus.draft
    )
    seriousness_flag: Mapped[SeriousnessFlag | None] = mapped_column(
        Enum(SeriousnessFlag, name="seriousness_flag"), nullable=True
    )
    triage_categories: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    completeness_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completeness_band: Mapped[CompletenessBand | None] = mapped_column(
        Enum(CompletenessBand, name="completeness_band"), nullable=True
    )
    duplicate_of_report_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reports.report_id"), nullable=True
    )
    reported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=True
    )
    follow_up_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    generated_narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    show_emergency_warning: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
