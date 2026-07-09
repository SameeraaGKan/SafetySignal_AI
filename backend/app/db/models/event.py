import uuid
from datetime import date

from sqlalchemy import Boolean, Date, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.enums import Outcome


class Event(Base):
    __tablename__ = "events"

    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reports.report_id"), nullable=False)
    event_term: Mapped[str] = mapped_column(String(300), nullable=False)
    event_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    event_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    event_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    outcome: Mapped[Outcome | None] = mapped_column(Enum(Outcome, name="outcome"), nullable=True)
    hospitalized: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    seriousness_criteria: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    ai_confidence: Mapped[float | None] = mapped_column(Numeric, nullable=True)
