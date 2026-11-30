from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Institutional & Scope bindings (Server-Side Authorization Invariant)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True, index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    edition: Mapped["Edition"] = relationship("Edition", back_populates="users")
    institution: Mapped["Institution | None"] = relationship("Institution", back_populates="users")
    department: Mapped["Department | None"] = relationship("Department", back_populates="users")
    assigned_zone: Mapped["Zone | None"] = relationship("Zone")
    managed_projects: Mapped[list["Project"]] = relationship("Project", foreign_keys="Project.hos_user_id", back_populates="hos_user")
    jury_assignments: Mapped[list["JuryAssignment"]] = relationship("JuryAssignment", back_populates="jury_user")
    validator_zone_mappings: Mapped[list["ValidatorZone"]] = relationship("ValidatorZone", back_populates="user", cascade="all, delete-orphan")
    jury_zone_mappings: Mapped[list["JuryZone"]] = relationship("JuryZone", foreign_keys="JuryZone.user_id", back_populates="user", cascade="all, delete-orphan")
    validator_assignments: Mapped[list["ProjectValidatorAssignment"]] = relationship("ProjectValidatorAssignment", foreign_keys="ProjectValidatorAssignment.validator_user_id", back_populates="validator_user")
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="user")
