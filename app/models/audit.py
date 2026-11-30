from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, ForeignKey, JSON, event, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    target_table: Mapped[str] = mapped_column(String(100), nullable=False)
    target_record_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    before_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)

    # Immutability: updated_at set on insert (server_default) but strictly omits onupdate hook
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=None,
        nullable=True,
        doc="Timestamp initialized at creation (equal to created_at); immutable thereafter."
    )

    user: Mapped["User | None"] = relationship("User", back_populates="audit_logs")


# -----------------------------------------------------------------
# STRICT ENFORCEMENT: Application-level Audit Log Immutability
# -----------------------------------------------------------------
@event.listens_for(AuditLog, "before_update")
def block_audit_log_update(mapper, connection, target):
    """Raise RuntimeError to prevent any modification of audit records."""
    raise RuntimeError("AuditLog entries are strictly immutable and cannot be updated.")


@event.listens_for(AuditLog, "before_delete")
def block_audit_log_delete(mapper, connection, target):
    """Raise RuntimeError to prevent any deletion of audit records."""
    raise RuntimeError("AuditLog entries are strictly immutable and cannot be deleted.")
