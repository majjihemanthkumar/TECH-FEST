from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class Edition(TimestampMixin, Base):
    __tablename__ = "editions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    __table_args__ = (
        Index(
            "uq_single_active_edition",
            "is_active",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active = true"),
        ),
    )

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="edition", cascade="all, delete-orphan")
    projects: Mapped[list["Project"]] = relationship("Project", back_populates="edition", cascade="all, delete-orphan")
    events: Mapped[list["Event"]] = relationship("Event", back_populates="edition", cascade="all, delete-orphan")
    district_zone_mappings: Mapped[list["DistrictZoneMapping"]] = relationship(
        "DistrictZoneMapping",
        back_populates="edition",
        cascade="save-update, merge",
        passive_deletes="all",
    )
