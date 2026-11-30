from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class Institution(TimestampMixin, Base):
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="RESTRICT"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    affiliation_details: Mapped[str | None] = mapped_column(String(200), nullable=True)
    principal_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    principal_designation: Mapped[str | None] = mapped_column(String(100), nullable=True, default="Principal")
    contact_email: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    district: Mapped["District"] = relationship("District", back_populates="institutions")
    departments: Mapped[list["Department"]] = relationship("Department", back_populates="institution", cascade="all, delete-orphan")
    users: Mapped[list["User"]] = relationship("User", back_populates="institution")
    projects: Mapped[list["Project"]] = relationship("Project", back_populates="institution")

    def __init__(self, *args, **kwargs):
        kwargs.pop("edition_id", None)
        kwargs.pop("edition", None)
        super().__init__(*args, **kwargs)


class Department(TimestampMixin, Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "code", name="uq_department_institution_code"),
    )

    # Relationships
    institution: Mapped["Institution"] = relationship("Institution", back_populates="departments")
    users: Mapped[list["User"]] = relationship("User", back_populates="department")
    projects: Mapped[list["Project"]] = relationship("Project", back_populates="department")
