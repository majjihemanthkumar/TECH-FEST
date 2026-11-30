from datetime import datetime, timezone
from sqlalchemy import String, Text, Boolean, DateTime, ForeignKey, Integer, Numeric, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class JuryAssignment(TimestampMixin, Base):
    __tablename__ = "jury_assignments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    jury_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    is_conflict_declared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("event_id", "jury_user_id", "project_id", name="uq_jury_assignment"),
    )

    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="jury_assignments")
    jury_user: Mapped["User"] = relationship("User", back_populates="jury_assignments")
    project: Mapped["Project"] = relationship("Project")
    evaluation: Mapped["JuryEvaluation | None"] = relationship("JuryEvaluation", back_populates="jury_assignment", uselist=False)


class JuryEvaluation(TimestampMixin, Base):
    __tablename__ = "jury_evaluations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    jury_assignment_id: Mapped[int] = mapped_column(ForeignKey("jury_assignments.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    event_registration_id: Mapped[int] = mapped_column(ForeignKey("event_registrations.id", ondelete="CASCADE"), nullable=False, index=True)

    is_draft: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    overall_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Total Raw Score (Max 110.00 across the 8 criteria)
    total_raw_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    jury_assignment: Mapped["JuryAssignment"] = relationship("JuryAssignment", back_populates="evaluation")
    event_registration: Mapped["EventRegistration"] = relationship("EventRegistration", back_populates="evaluations")
    criterion_scores: Mapped[list["CriterionScore"]] = relationship(
        "CriterionScore", back_populates="jury_evaluation", cascade="all, delete-orphan", order_by="CriterionScore.criterion_index"
    )
    score_corrections: Mapped[list["ScoreCorrection"]] = relationship("ScoreCorrection", back_populates="jury_evaluation")


class CriterionScore(TimestampMixin, Base):
    __tablename__ = "criterion_scores"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    jury_evaluation_id: Mapped[int] = mapped_column(ForeignKey("jury_evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    criterion_index: Mapped[int] = mapped_column(Integer, nullable=False)
    criterion_name: Mapped[str] = mapped_column(String(100), nullable=False)
    score_awarded: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    max_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("jury_evaluation_id", "criterion_index", name="uq_eval_criterion_idx"),
        CheckConstraint("score_awarded >= 0.00 AND score_awarded <= max_score", name="chk_score_bounds"),
    )

    jury_evaluation: Mapped["JuryEvaluation"] = relationship("JuryEvaluation", back_populates="criterion_scores")
    corrections: Mapped[list["ScoreCorrection"]] = relationship("ScoreCorrection", back_populates="criterion_score")


class ScoreCorrection(TimestampMixin, Base):
    __tablename__ = "score_corrections"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    jury_evaluation_id: Mapped[int] = mapped_column(ForeignKey("jury_evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    criterion_score_id: Mapped[int] = mapped_column(ForeignKey("criterion_scores.id", ondelete="CASCADE"), nullable=False, index=True)

    old_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    new_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    approved_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    corrected_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    jury_evaluation: Mapped["JuryEvaluation"] = relationship("JuryEvaluation", back_populates="score_corrections")
    criterion_score: Mapped["CriterionScore"] = relationship("CriterionScore", back_populates="corrections")
    requested_by_user: Mapped["User"] = relationship("User", foreign_keys=[requested_by_user_id])
    approved_by_user: Mapped["User"] = relationship("User", foreign_keys=[approved_by_user_id])


class ScoreCorrectionRequest(TimestampMixin, Base):
    """
    Persisted Score Correction Request (DEC-017).
    Enforces that requester identity is immutably captured from authenticated user,
    preventing requester-ID spoofing and self-approval.
    """
    __tablename__ = "score_correction_requests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    jury_evaluation_id: Mapped[int] = mapped_column(ForeignKey("jury_evaluations.id", ondelete="CASCADE"), nullable=False, index=True)
    criterion_score_id: Mapped[int] = mapped_column(ForeignKey("criterion_scores.id", ondelete="CASCADE"), nullable=False, index=True)

    old_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    new_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)  # PENDING, APPROVED, REJECTED
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    jury_evaluation: Mapped["JuryEvaluation"] = relationship("JuryEvaluation")
    criterion_score: Mapped["CriterionScore"] = relationship("CriterionScore")
    requested_by_user: Mapped["User"] = relationship("User", foreign_keys=[requested_by_user_id])
    reviewed_by_user: Mapped["User | None"] = relationship("User", foreign_keys=[reviewed_by_user_id])


class EventAward(TimestampMixin, Base):
    __tablename__ = "event_awards"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    award_name: Mapped[str] = mapped_column(String(150), nullable=False)
    award_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    citation: Mapped[str | None] = mapped_column(Text, nullable=True)
    certificate_issued: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    __table_args__ = (
        UniqueConstraint("event_id", "project_id", "award_name", name="uq_event_project_award"),
    )

    event: Mapped["Event"] = relationship("Event", back_populates="awards")
    project: Mapped["Project"] = relationship("Project")
    assigned_by_user: Mapped["User"] = relationship("User")


class JuryZone(TimestampMixin, Base):
    """
    Many-to-many junction mapping Jury Members (users) to one or multiple administrative Zones.
    Enforces zone-specific jury appointment and evaluation scoping (Report v1.2 §7.4, §12.4).
    """
    __tablename__ = "jury_zones"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True)
    is_temporary_floating: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    authorized_by_admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("user_id", "zone_id", name="uq_jury_zone"),
    )

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], back_populates="jury_zone_mappings")
    zone: Mapped["Zone"] = relationship("Zone", foreign_keys=[zone_id], back_populates="jury_zone_mappings")
    authorized_by_admin: Mapped["User | None"] = relationship("User", foreign_keys=[authorized_by_admin_id])

