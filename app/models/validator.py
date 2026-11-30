from datetime import datetime, timezone
from sqlalchemy import String, Text, Boolean, DateTime, ForeignKey, Integer, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class ValidatorZone(TimestampMixin, Base):
    """
    Many-to-many junction mapping Validators (users) to one or multiple administrative Zones.
    """
    __tablename__ = "validator_zones"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("user_id", "zone_id", name="uq_validator_zone"),
    )

    user: Mapped["User"] = relationship("User", back_populates="validator_zone_mappings")
    zone: Mapped["Zone"] = relationship("Zone", back_populates="validator_zone_mappings")


class ProjectValidatorAssignment(TimestampMixin, Base):
    """
    Tracks Validator assignments for a project, including historical reassignments and review decisions.
    Preserves immutable audit history.
    """
    __tablename__ = "project_validator_assignments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    validator_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    assigned_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Reassignment audit tracking
    reassigned_from_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_validator_assignments.id", ondelete="SET NULL"), nullable=True
    )
    reassignment_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Review Decision (APPROVE, RETURN_FOR_CORRECTION, REJECT)
    decision: Mapped[str | None] = mapped_column(String(30), nullable=True)
    decision_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Atomic Review Claim Lock (Step 3: Atomic Exclusive Review Locks)
    claimed_by_validator_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lock_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="validator_assignments")
    validator_user: Mapped["User"] = relationship("User", foreign_keys=[validator_user_id], back_populates="validator_assignments")
    assigned_by_user: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_by_user_id])
    claimed_by_validator: Mapped["User | None"] = relationship("User", foreign_keys=[claimed_by_validator_id])
    previous_assignment: Mapped["ProjectValidatorAssignment | None"] = relationship(
        "ProjectValidatorAssignment", remote_side=[id], foreign_keys=[reassigned_from_id]
    )

    def is_locked(self, now: datetime | None = None) -> bool:
        if not self.lock_expires_at:
            return False
        if now is None:
            now = datetime.now(timezone.utc)
        # Normalize timezone awareness
        exp = self.lock_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return exp > now

    def is_locked_by_other(self, user_id: int, now: datetime | None = None) -> bool:
        if not self.is_locked(now):
            return False
        return self.claimed_by_validator_id != user_id


class ProjectValidationHistory(TimestampMixin, Base):
    """
    Specialized Immutable Validation Ledger (Report v1.2 §9.4.2 & FRS Analysis §5, §10).
    Records complete historical review trajectory for every project submission version.
    Under no circumstances may a new submission attempt overwrite prior records.
    Preserves immutability: updated_at omits onupdate hook.
    """
    __tablename__ = "project_validation_history"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    submission_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_submission_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    review_cycle_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    validator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)  # APPROVE, RETURN_FOR_CORRECTION, REJECT
    remarks_text: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    client_ip: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Preserved immutability for validation ledger: updated_at does not change
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=None,
        nullable=True,
        doc="Timestamp initialized at creation (equal to created_at); immutable thereafter."
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="validation_history")
    submission_version: Mapped["ProjectSubmissionVersion | None"] = relationship(
        "ProjectSubmissionVersion", back_populates="validation_history"
    )
    validator: Mapped["User"] = relationship("User", foreign_keys=[validator_id])

