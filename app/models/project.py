from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import String, Text, Boolean, DateTime, ForeignKey, Integer, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class LifecycleStatusEnum(str, Enum):
    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    UNDER_REVIEW = "Under Review"
    RETURNED_FOR_CORRECTION = "Returned for Correction"
    PENDING_VALIDATOR_ASSIGNMENT = "Pending Validator Assignment"
    PENDING_VALIDATOR_REVIEW = "Pending Validator Review"
    REJECTED_BY_VALIDATOR = "Rejected by Validator"
    APPROVED_FOR_DEVELOPMENT = "Approved for Development"
    UNDER_PROCESS = "Under Process"
    PROTOTYPE_IN_PROGRESS = "Prototype in Progress"
    FUNCTIONAL_PROTOTYPE_BUILT = "Functional Prototype Built"
    READY_FOR_EXHIBITION = "Ready for Exhibition"
    REGISTERED_FOR_ZONAL_EVENT = "Registered for Zonal Event"
    SELECTED_FOR_STATE_EVENT = "Selected for State Event"
    REGISTERED_FOR_STATE_EVENT = "Registered for State Event"
    COMPLETED = "Completed"
    WITHDRAWN = "Withdrawn"


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    hos_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Historical District Snapshot (ADR-03)
    # Declared nullable during Phase 1 & 2 expand; backfilled in Phase 3; enforced NOT NULL in Phase 7
    district_id: Mapped[int | None] = mapped_column(
        ForeignKey("districts.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        doc="Historical snapshot of institution district at project registration."
    )

    # Permanent Project ID (Unique across edition, generated on submission or approval per DEC-01)
    permanent_project_id: Mapped[str | None] = mapped_column(String(50), unique=True, index=True, nullable=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_solution: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    discipline: Mapped[str] = mapped_column(String(100), nullable=False)

    status: Mapped[str] = mapped_column(String(40), default=LifecycleStatusEnum.DRAFT.value, index=True, nullable=False)
    qr_code_url: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Return tracking (explicitly tracks whether Principal or Validator returned the project)
    returned_by_stage: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Validator assignment and approval tracking
    assigned_validator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    validator_approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    validator_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Milestones & Timestamps
    prototype_built_milestone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    prototype_built_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    principal_approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    principal_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    edition: Mapped["Edition"] = relationship("Edition", back_populates="projects")
    institution: Mapped["Institution"] = relationship("Institution", back_populates="projects")
    department: Mapped["Department"] = relationship("Department", back_populates="projects")
    district: Mapped["District | None"] = relationship("District", foreign_keys=[district_id], back_populates="projects")
    hos_user: Mapped["User"] = relationship("User", foreign_keys=[hos_user_id], back_populates="managed_projects")
    assigned_validator: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_validator_id])
    validator_assignments: Mapped[list["ProjectValidatorAssignment"]] = relationship(
        "ProjectValidatorAssignment", back_populates="project", cascade="all, delete-orphan", order_by="ProjectValidatorAssignment.created_at.desc()"
    )

    students: Mapped[list["StudentMember"]] = relationship(
        "StudentMember", back_populates="project", cascade="all, delete-orphan", order_by="StudentMember.sequence_order"
    )
    mentor: Mapped["Mentor | None"] = relationship("Mentor", back_populates="project", uselist=False, cascade="all, delete-orphan")
    progress_updates: Mapped[list["ProgressUpdate"]] = relationship(
        "ProgressUpdate", back_populates="project", cascade="all, delete-orphan", order_by="ProgressUpdate.created_at.desc()"
    )
    event_registrations: Mapped[list["EventRegistration"]] = relationship("EventRegistration", back_populates="project")
    submission_versions: Mapped[list["ProjectSubmissionVersion"]] = relationship(
        "ProjectSubmissionVersion", back_populates="project", cascade="all, delete-orphan", order_by="ProjectSubmissionVersion.version_number.desc()"
    )
    validation_history: Mapped[list["ProjectValidationHistory"]] = relationship(
        "ProjectValidationHistory", back_populates="project", cascade="all, delete-orphan", order_by="ProjectValidationHistory.decided_at.desc()"
    )


class StudentMember(TimestampMixin, Base):
    __tablename__ = "student_members"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    enrollment_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    semester: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Confidential Contact Information (STRICT ZERO-PUBLIC EXPOSURE INVARIANT)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    sequence_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __table_args__ = (
        UniqueConstraint("project_id", "sequence_order", name="uq_student_project_sequence"),
    )

    project: Mapped["Project"] = relationship("Project", back_populates="students")


class Mentor(TimestampMixin, Base):
    __tablename__ = "mentors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    designation: Mapped[str | None] = mapped_column(String(100), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Confidential Contact Information (STRICT ZERO-PUBLIC EXPOSURE INVARIANT)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="mentor")


class ProgressUpdate(TimestampMixin, Base):
    __tablename__ = "progress_updates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status_reported: Mapped[str] = mapped_column(String(50), nullable=False)
    progress_remarks: Mapped[str] = mapped_column(Text, nullable=False)
    achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    challenges: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_path: Mapped[str | None] = mapped_column(String(255), nullable=True)

    project: Mapped["Project"] = relationship("Project", back_populates="progress_updates")
    submitted_by_user: Mapped["User"] = relationship("User")


class ProjectSubmissionVersion(TimestampMixin, Base):
    """
    Multi-Version Project Snapshot Model (Step 3: Project Validation, Queue Routing & Versioning).
    Captures immutable snapshot of project proposal state upon each submission or resubmission cycle.
    Preserves immutability: updated_at omits onupdate hook.
    """
    __tablename__ = "project_submission_versions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_solution: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False)
    discipline: Mapped[str] = mapped_column(String(100), nullable=False)

    # JSON snapshots of student team roster and mentor
    students_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    mentor_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)

    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Preserved immutability for snapshot ledger: updated_at does not change
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=None,
        nullable=True,
        doc="Timestamp initialized at creation (equal to created_at); immutable thereafter."
    )

    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_project_submission_version"),
    )

    project: Mapped["Project"] = relationship("Project", back_populates="submission_versions")
    submitted_by_user: Mapped["User"] = relationship("User")
    validation_history: Mapped[list["ProjectValidationHistory"]] = relationship(
        "ProjectValidationHistory", back_populates="submission_version"
    )


class ProjectIdSequence(TimestampMixin, Base):
    """
    Persistent atomic sequence tracker for Project ID generation per (edition_id, zone_code).
    Guarantees cross-worker and cross-process concurrency safety (FIND-018)
    backed by database row-level locking (with_for_update) and unique constraint.
    """
    __tablename__ = "project_id_sequences"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    last_sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("edition_id", "zone_code", name="uq_project_id_sequence_edition_zone"),
    )

