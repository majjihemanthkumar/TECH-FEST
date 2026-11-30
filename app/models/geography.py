from datetime import datetime, timezone
from sqlalchemy import String, Integer, Boolean, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base, TimestampMixin


class Zone(TimestampMixin, Base):
    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    hosting_institution_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationships
    events: Mapped[list["Event"]] = relationship("Event", back_populates="zone")
    validator_zone_mappings: Mapped[list["ValidatorZone"]] = relationship("ValidatorZone", back_populates="zone", cascade="all, delete-orphan")
    jury_zone_mappings: Mapped[list["JuryZone"]] = relationship("JuryZone", foreign_keys="JuryZone.zone_id", back_populates="zone", cascade="all, delete-orphan")
    district_zone_mappings: Mapped[list["DistrictZoneMapping"]] = relationship(
        "DistrictZoneMapping",
        back_populates="zone",
        cascade="save-update, merge",
        passive_deletes="all",
    )

    def __init__(self, *args, **kwargs):
        kwargs.pop("edition_id", None)
        kwargs.pop("edition", None)
        kwargs.pop("districts", None)
        super().__init__(*args, **kwargs)


class District(TimestampMixin, Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(50), default="Andhra Pradesh", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    institutions: Mapped[list["Institution"]] = relationship("Institution", back_populates="district")
    district_zone_mappings: Mapped[list["DistrictZoneMapping"]] = relationship(
        "DistrictZoneMapping",
        back_populates="district",
        cascade="save-update, merge",
        passive_deletes="all",
    )
    projects: Mapped[list["Project"]] = relationship(
        "Project",
        back_populates="district",
        cascade="save-update, merge",
        passive_deletes="all",
    )

    def __init__(self, *args, **kwargs):
        kwargs.pop("zone_id", None)
        kwargs.pop("zone", None)
        super().__init__(*args, **kwargs)


class DistrictZoneMapping(TimestampMixin, Base):
    """
    Standardized Seasonal Mapping Entity (ADR-02).
    Maps a geographic District to an administrative competition Zone for a specific Edition.
    Preserves database-level ON DELETE RESTRICT by avoiding delete-orphan cascades.
    """
    __tablename__ = "district_zone_mappings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    district_id: Mapped[int] = mapped_column(
        ForeignKey("districts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    zone_id: Mapped[int] = mapped_column(
        ForeignKey("zones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    __table_args__ = (
        UniqueConstraint("edition_id", "district_id", name="uq_district_zone_mapping_edition_district"),
        Index("ix_district_zone_mappings_edition_zone", "edition_id", "zone_id"),
    )

    # Relationships
    edition: Mapped["Edition"] = relationship("Edition", back_populates="district_zone_mappings")
    district: Mapped["District"] = relationship("District", back_populates="district_zone_mappings")
    zone: Mapped["Zone"] = relationship("Zone", back_populates="district_zone_mappings")
