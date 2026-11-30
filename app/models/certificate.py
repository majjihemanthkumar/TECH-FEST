from datetime import datetime, timezone
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from enum import Enum
from app.core.database import Base, TimestampMixin


class CertificateTypeEnum(str, Enum):
    STATE_WINNER = "STATE_WINNER"
    ZONAL_WINNER = "ZONAL_WINNER"
    PARTICIPATION = "PARTICIPATION"
    MERIT = "MERIT"
    APPRECIATION = "APPRECIATION"


class Certificate(TimestampMixin, Base):
    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    certificate_number: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    award_id: Mapped[int | None] = mapped_column(ForeignKey("event_awards.id", ondelete="SET NULL"), nullable=True, index=True)

    recipient_type: Mapped[str] = mapped_column(String(20), nullable=False)  # STUDENT, MENTOR
    recipient_name: Mapped[str] = mapped_column(String(150), nullable=False)
    recipient_student_id: Mapped[int | None] = mapped_column(ForeignKey("student_members.id", ondelete="SET NULL"), nullable=True)
    recipient_mentor_id: Mapped[int | None] = mapped_column(ForeignKey("mentors.id", ondelete="SET NULL"), nullable=True)

    certificate_type: Mapped[str] = mapped_column(String(50), nullable=False)  # STATE_WINNER, ZONAL_WINNER, PARTICIPATION
    title: Mapped[str] = mapped_column(String(150), nullable=False)  # Certificate of Excellence / Certificate of Merit / Certificate of Participation
    award_title: Mapped[str | None] = mapped_column(String(150), nullable=True)  # e.g. State Champion / First Prize
    citation: Mapped[str | None] = mapped_column(Text, nullable=True)

    qr_code_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_url: Mapped[str | None] = mapped_column(String(255), nullable=True)

    issued_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revoked_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)

    __table_args__ = (
        UniqueConstraint("project_id", "recipient_type", "recipient_name", "certificate_type", name="uq_project_recipient_cert_type"),
    )

    event: Mapped["Event | None"] = relationship("Event")
    project: Mapped["Project"] = relationship("Project")
    award: Mapped["EventAward | None"] = relationship("EventAward")
    issued_by_user: Mapped["User"] = relationship("User", foreign_keys=[issued_by_user_id])
    revoked_by_user: Mapped["User | None"] = relationship("User", foreign_keys=[revoked_by_user_id])
    recipient_student: Mapped["StudentMember | None"] = relationship("StudentMember")
    recipient_mentor: Mapped["Mentor | None"] = relationship("Mentor")
