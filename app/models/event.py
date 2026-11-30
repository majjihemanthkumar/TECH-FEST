from datetime import datetime, date, timezone
from enum import Enum
from sqlalchemy import String, Text, Boolean, DateTime, Date, ForeignKey, Integer, Numeric, Float, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class EventTypeEnum(str, Enum):
    ZONAL = "ZONAL"
    STATE = "STATE"


class Event(TimestampMixin, Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(20), default=EventTypeEnum.ZONAL.value, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)

    # India Standard Time (IST) Registration Window
    registration_opens_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    registration_closes_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    required_jury_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    is_results_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    results_published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    edition: Mapped["Edition"] = relationship("Edition", back_populates="events")
    zone: Mapped["Zone | None"] = relationship("Zone", back_populates="events")
    registrations: Mapped[list["EventRegistration"]] = relationship("EventRegistration", back_populates="event", cascade="all, delete-orphan")
    jury_assignments: Mapped[list["JuryAssignment"]] = relationship("JuryAssignment", back_populates="event", cascade="all, delete-orphan")
    awards: Mapped[list["EventAward"]] = relationship("EventAward", back_populates="event", cascade="all, delete-orphan")


class EventRegistration(TimestampMixin, Base):
    __tablename__ = "event_registrations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    registered_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    registered_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Phase 7 Registration Fields & Attachments
    presentation_deck_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    nomination_doc_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    special_equipment_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    space_setup_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    declaration_confirmed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Attendance & Check-in (Zonal Hosting Principal Operations / Grand Finale Operations)
    is_checked_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stall_number: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Results & Rankings (Compiled upon evaluation quorum)
    final_aggregate_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    final_unrounded_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_qualified_for_state: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    award_title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registration_status: Mapped[str] = mapped_column(String(30), default="REGISTERED", nullable=False)

    # CRITICAL INVARIANT: Compound Unique Constraint blocks duplicate project registrations for the same event
    __table_args__ = (
        UniqueConstraint("event_id", "project_id", name="uq_event_registration_project"),
    )

    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="registrations")
    project: Mapped["Project"] = relationship("Project", back_populates="event_registrations")
    registered_by_user: Mapped["User"] = relationship("User")
    evaluations: Mapped[list["JuryEvaluation"]] = relationship("JuryEvaluation", back_populates="event_registration")

