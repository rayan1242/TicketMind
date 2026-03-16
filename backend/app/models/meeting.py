import uuid
from datetime import datetime, timezone

from sqlalchemy import String, DateTime, Text, Integer, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Meeting(Base):
    __tablename__ = "meetings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str] = mapped_column(Text)
    attendees: Mapped[list] = mapped_column(JSON, default=list)
    meeting_date: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD
    project_key: Mapped[str] = mapped_column(String(20))
    zoom_meeting_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(20), default="summary")  # "summary" or "transcript"
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    tickets: Mapped[list["GeneratedTicket"]] = relationship(back_populates="meeting", cascade="all, delete-orphan")


class GeneratedTicket(Base):
    __tablename__ = "generated_tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    meeting_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("meetings.id"))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    acceptance_criteria: Mapped[list] = mapped_column(JSON, default=list)
    issue_type: Mapped[str] = mapped_column(String(20), default="Story")
    due_date: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD
    assignee: Mapped[str | None] = mapped_column(String(200), nullable=True)
    story_points: Mapped[int] = mapped_column(Integer, default=3)
    sp_confidence: Mapped[str] = mapped_column(String(10), default="medium")
    epic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    priority: Mapped[str] = mapped_column(String(10), default="Medium")
    is_duplicate: Mapped[bool] = mapped_column(default=False)
    duplicate_of: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_recurring: Mapped[bool] = mapped_column(default=False)
    recurring_dates: Mapped[list] = mapped_column(JSON, default=list)
    source_quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    jira_key: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending, pushed, discarded
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    meeting: Mapped["Meeting"] = relationship(back_populates="tickets")
    feedback: Mapped[list["TicketFeedback"]] = relationship(back_populates="ticket", cascade="all, delete-orphan")
