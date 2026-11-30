from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc, text, select
from fastapi import HTTPException, status

from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project
from app.models.user import User
from app.models.audit import AuditLog
from app.core.audit import log_audit_event
from app.schemas.master import (
    EditionCreate,
    EditionUpdate,
    EditionResponse,
    EditionDetailResponse,
    ZoneCreate,
    ZoneUpdate,
    DistrictCreate,
    DistrictUpdate,
    DistrictReassignRequest,
    DistrictMappingComparisonItem,
    InstitutionCreate,
    InstitutionUpdate,
    InstitutionContactUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    RubricTemplateResponse,
    RubricCriterionItem,
)


class MasterService:
    # -----------------------------------------------------------------
    # 1. Edition / Season Management
    # -----------------------------------------------------------------
    @staticmethod
    def list_editions(db: Session) -> List[Edition]:
        return db.query(Edition).order_by(Edition.id.desc()).all()

    @staticmethod
    def get_edition(db: Session, edition_id: int) -> Optional[Edition]:
        return db.query(Edition).filter(Edition.id == edition_id).first()

    @staticmethod
    def get_edition_details(db: Session, edition_id: int) -> Dict[str, Any]:
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )
        zones_count = (
            db.query(DistrictZoneMapping.zone_id)
            .filter(DistrictZoneMapping.edition_id == edition_id)
            .distinct()
            .count()
        )
        institutions_count = (
            db.query(Institution.id)
            .join(DistrictZoneMapping, DistrictZoneMapping.district_id == Institution.district_id)
            .filter(DistrictZoneMapping.edition_id == edition_id)
            .distinct()
            .count()
        )
        return {
            "id": edition.id,
            "code": edition.code,
            "name": edition.name,
            "is_active": edition.is_active,
            "archived_at": edition.archived_at,
            "created_at": edition.created_at,
            "zones_count": zones_count,
            "institutions_count": institutions_count,
            "projects_count": len(edition.projects),
            "events_count": len(edition.events),
        }

    @staticmethod
    def get_active_edition(db: Session) -> Optional[Edition]:
        return db.query(Edition).filter(Edition.is_active == True).first()

    @staticmethod
    def create_edition(db: Session, data: EditionCreate, actor_user: Optional[User] = None) -> Edition:
        existing = db.query(Edition).filter(Edition.code == data.code.strip()).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Edition with code '{data.code}' already exists.",
            )

        # Strict Single Active Season Invariant: Deactivate any other active edition
        if data.is_active:
            db.query(Edition).filter(Edition.is_active == True).update({Edition.is_active: False})

        edition = Edition(
            code=data.code.strip(),
            name=data.name.strip(),
            is_active=data.is_active,
        )
        db.add(edition)
        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_CREATED",
            target_table="editions",
            target_record_id=edition.id,
            before_state=None,
            after_state={"id": edition.id, "code": edition.code, "name": edition.name, "is_active": edition.is_active},
        )
        return edition

    @staticmethod
    def update_edition(
        db: Session, edition_id: int, data: EditionUpdate, actor_user: Optional[User] = None
    ) -> Edition:
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )

        before_state = {
            "code": edition.code,
            "name": edition.name,
            "is_active": edition.is_active,
            "archived_at": edition.archived_at.isoformat() if edition.archived_at else None,
        }

        if data.code is not None and data.code.strip() != edition.code:
            dup = db.query(Edition).filter(Edition.code == data.code.strip(), Edition.id != edition_id).first()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Edition with code '{data.code}' already exists.",
                )
            edition.code = data.code.strip()

        if data.name is not None and data.name.strip():
            edition.name = data.name.strip()

        if data.is_active is not None:
            if data.is_active and not edition.is_active:
                # Deactivate all others first to preserve single active season invariant
                db.query(Edition).filter(Edition.id != edition_id, Edition.is_active == True).update({Edition.is_active: False})
            edition.is_active = data.is_active

        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_UPDATED",
            target_table="editions",
            target_record_id=edition.id,
            before_state=before_state,
            after_state={"code": edition.code, "name": edition.name, "is_active": edition.is_active},
        )
        return edition

    @staticmethod
    def activate_edition(db: Session, edition_id: int, actor_user: Optional[User] = None) -> Edition:
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )

        if edition.archived_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot activate archived edition ID {edition_id}. Archived seasons are immutable.",
            )

        was_active = bool(edition.is_active)
        # Transaction-safe deactivation of all active seasons
        db.query(Edition).filter(Edition.id != edition_id, Edition.is_active == True).update({Edition.is_active: False})
        edition.is_active = True
        edition.archived_at = None
        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_ACTIVATED",
            target_table="editions",
            target_record_id=edition.id,
            before_state={"is_active": was_active},
            after_state={"is_active": True},
        )
        return edition

    @staticmethod
    def deactivate_edition(db: Session, edition_id: int, actor_user: Optional[User] = None) -> Edition:
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )

        was_active = bool(edition.is_active)
        edition.is_active = False
        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_DEACTIVATED",
            target_table="editions",
            target_record_id=edition.id,
            before_state={"is_active": was_active},
            after_state={"is_active": False},
        )
        return edition

    @staticmethod
    def _acquire_edition_lock(db: Session, edition_id: int) -> Edition:
        """
        Acquires an edition lock with dialect-aware concurrency protection (ADR-09).
        
        - For SQLite: Acquires a write lock via BEGIN IMMEDIATE before reading to serialize
          concurrent write transactions (preventing race conditions between allocation mutations
          and edition archival).
        - For PostgreSQL: Uses row-level locking via SELECT ... FOR UPDATE.
        """
        dialect_name = db.bind.dialect.name if db.bind else "sqlite"
        if dialect_name == "sqlite":
            try:
                db.execute(text("BEGIN IMMEDIATE"))
            except Exception:
                # If transaction has already begun or doesn't support nested BEGIN IMMEDIATE, pass
                pass
            edition = db.query(Edition).filter(Edition.id == edition_id).first()
        else:
            edition = db.query(Edition).filter(Edition.id == edition_id).with_for_update().first()

        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )
        return edition

    @staticmethod
    def _check_edition_not_archived(edition: Edition) -> None:
        """Enforces that an edition's allocations cannot be modified once archived."""
        if edition.archived_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot modify district allocations for archived edition '{edition.name}'. Allocations are permanently immutable.",
            )

    @staticmethod
    def archive_edition(db: Session, edition_id: int, actor_user: Optional[User] = None) -> Edition:
        edition = MasterService._acquire_edition_lock(db, edition_id)

        was_active = bool(edition.is_active)
        edition.is_active = False
        edition.archived_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_ARCHIVED",
            target_table="editions",
            target_record_id=edition.id,
            before_state={"is_active": was_active},
            after_state={"is_active": False, "archived_at": edition.archived_at.isoformat()},
        )
        return edition

    @staticmethod
    def freeze_edition(db: Session, edition_id: int, actor_user: Optional[User] = None) -> Edition:
        """
        Freezes a competition edition upon conclusion, locking all associated records against changes.
        """
        edition = MasterService._acquire_edition_lock(db, edition_id)

        was_active = bool(edition.is_active)
        edition.is_active = False
        edition.archived_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(edition)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="EDITION_FROZEN",
            target_table="editions",
            target_record_id=edition.id,
            before_state={"is_active": was_active},
            after_state={"is_active": False},
        )
        return edition

    # -----------------------------------------------------------------
    # 2. Zone Management
    # -----------------------------------------------------------------
    @staticmethod
    def list_zones(db: Session, edition_id: Optional[int] = None) -> List[Zone]:
        """
        Lists competition zones (ADR-01).
        Zones are global master records; all zones are returned.
        """
        return db.query(Zone).order_by(Zone.code.asc()).all()

    @staticmethod
    def get_zone(db: Session, zone_id: int) -> Optional[Zone]:
        return db.query(Zone).filter(Zone.id == zone_id).first()

    @staticmethod
    def _get_fallback_edition_id(db: Session) -> int:
        active_ed = MasterService.get_active_edition(db)
        if active_ed:
            return active_ed.id
        first_ed = db.query(Edition).first()
        if first_ed:
            return first_ed.id
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create master record: at least one edition must exist in the database during the expand phase.",
        )

    @staticmethod
    def _get_fallback_zone_id(db: Session) -> int:
        first_zone = db.query(Zone).first()
        if first_zone:
            return first_zone.id
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create district: at least one zone must exist in the database during the expand phase.",
        )

    @staticmethod
    def create_zone(db: Session, data: Any, actor_user: Optional[User] = None) -> Zone:
        """
        Creates a global administrative competition zone (ADR-01).
        Enforces global code uniqueness.
        """
        if isinstance(data, dict):
            code = data.get("code", "")
            name = data.get("name", "")
            edition_id = data.get("edition_id")
            hosting_institution_id = data.get("hosting_institution_id")
        else:
            code = getattr(data, "code", "")
            name = getattr(data, "name", "")
            edition_id = getattr(data, "edition_id", None)
            hosting_institution_id = getattr(data, "hosting_institution_id", None)

        code_clean = code.strip().upper()
        if not code_clean:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Zone code is required.")
        if not name or not name.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Zone name is required.")

        # Global master zone uniqueness by code
        existing = db.query(Zone).filter(Zone.code == code_clean).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Zone with code '{code_clean}' already exists.",
            )

        zone = Zone(
            code=code_clean,
            name=name.strip(),
            hosting_institution_id=hosting_institution_id,
        )
        db.add(zone)
        db.commit()
        db.refresh(zone)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="ZONE_CREATED",
            target_table="zones",
            target_record_id=zone.id,
            before_state=None,
            after_state={"id": zone.id, "code": zone.code, "name": zone.name},
        )
        return zone

    @staticmethod
    def update_zone(
        db: Session, zone_id: int, data: ZoneUpdate, actor_user: Optional[User] = None
    ) -> Zone:
        zone = db.query(Zone).filter(Zone.id == zone_id).first()
        if not zone:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone ID {zone_id} not found.",
            )

        before_state = {
            "code": zone.code,
            "name": zone.name,
            "hosting_institution_id": zone.hosting_institution_id,
        }

        if data.code is not None and data.code.strip().upper() != zone.code:
            new_code = data.code.strip().upper()
            dup = db.query(Zone).filter(Zone.code == new_code, Zone.id != zone_id).first()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Zone with code '{new_code}' already exists.",
                )
            zone.code = new_code

        if data.name is not None and data.name.strip():
            zone.name = data.name.strip()

        if data.hosting_institution_id is not None:
            zone.hosting_institution_id = data.hosting_institution_id

        db.commit()
        db.refresh(zone)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="ZONE_UPDATED",
            target_table="zones",
            target_record_id=zone.id,
            before_state=before_state,
            after_state={"code": zone.code, "name": zone.name, "hosting_institution_id": zone.hosting_institution_id},
        )
        return zone

    # -----------------------------------------------------------------
    # 3. District Master & Season-Wise Zonal Mapping
    # -----------------------------------------------------------------
    @staticmethod
    def list_districts(
        db: Session,
        zone_id: Optional[int] = None,
        edition_id: Optional[int] = None,
        search: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> List[District]:
        query = db.query(District)

        if edition_id is not None:
            query = query.join(
                DistrictZoneMapping,
                District.id == DistrictZoneMapping.district_id,
            ).filter(DistrictZoneMapping.edition_id == edition_id)
            if zone_id is not None:
                query = query.filter(DistrictZoneMapping.zone_id == zone_id)
        elif zone_id is not None:
            query = query.join(
                DistrictZoneMapping,
                District.id == DistrictZoneMapping.district_id,
            ).filter(DistrictZoneMapping.zone_id == zone_id)

        if search:
            query = query.filter(District.name.ilike(f"%{search.strip()}%"))

        if is_active is not None:
            query = query.filter(District.is_active == is_active)

        return query.distinct().order_by(District.name.asc()).all()

    @staticmethod
    def get_district(db: Session, district_id: int) -> Optional[District]:
        return db.query(District).filter(District.id == district_id).first()

    @staticmethod
    def create_district(
        db: Session, data: Any, actor_user: Optional[User] = None
    ) -> District:
        """
        Creates a global district (ADR-01) without a required zone relationship.
        Enforces statewide district name uniqueness.
        If zone_id is provided (legacy API compatibility), synchronizes the legacy column
        and creates a DistrictZoneMapping for the active edition.
        """
        if isinstance(data, dict):
            name = data.get("name", "")
            state = data.get("state", "Andhra Pradesh")
            zone_id = data.get("zone_id")
            edition_id = data.get("edition_id")
        else:
            name = getattr(data, "name", "")
            state = getattr(data, "state", "Andhra Pradesh")
            zone_id = getattr(data, "zone_id", None)
            edition_id = getattr(data, "edition_id", None)

        dist_name = name.strip() if name else ""
        if not dist_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="District name is required.",
            )

        # Global statewide uniqueness
        existing = db.query(District).filter(District.name.ilike(dist_name)).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"District with name '{dist_name}' already exists.",
            )

        district = District(
            name=dist_name,
            state=state.strip() if state else "Andhra Pradesh",
            is_active=True,
        )
        db.add(district)
        db.flush()

        # If zone_id was explicitly provided, allocate in DistrictZoneMapping
        if zone_id is not None:
            zone = db.query(Zone).filter(Zone.id == zone_id).first()
            if not zone:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Zone ID {zone_id} not found.",
                )
            if edition_id is None:
                active_ed = MasterService.get_active_edition(db)
                edition_id = active_ed.id if active_ed else 1
            mapping = DistrictZoneMapping(
                edition_id=edition_id,
                district_id=district.id,
                zone_id=zone_id,
            )
            db.add(mapping)

        db.commit()
        db.refresh(district)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_CREATED",
            target_table="districts",
            target_record_id=district.id,
            before_state=None,
            after_state={"id": district.id, "name": district.name, "state": district.state},
        )
        return district

    @staticmethod
    def update_district(
        db: Session, district_id: int, data: DistrictUpdate, actor_user: Optional[User] = None
    ) -> District:
        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        before_state = {
            "name": district.name,
            "state": district.state,
            "is_active": district.is_active,
        }

        if data.name is not None and data.name.strip() != district.name:
            new_name = data.name.strip()
            # Verify global uniqueness
            dup = (
                db.query(District)
                .filter(District.name.ilike(new_name), District.id != district_id)
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"District name '{new_name}' already exists.",
                )
            district.name = new_name

        if data.state is not None:
            district.state = data.state.strip()

        if data.is_active is not None:
            district.is_active = data.is_active

        db.commit()
        db.refresh(district)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_UPDATED",
            target_table="districts",
            target_record_id=district.id,
            before_state=before_state,
            after_state={"name": district.name, "state": district.state, "is_active": district.is_active},
        )
        return district

    @staticmethod
    def allocate_district_to_zone(
        db: Session,
        edition_id: int,
        district_id: int,
        zone_id: int,
        actor_user: Optional[User] = None,
    ) -> DistrictZoneMapping:
        """
        Allocates a global district to a zone for a specific edition (ADR-02).
        Enforces one mapping per (edition_id, district_id).
        Protects against modifications to archived editions.
        """
        edition = MasterService._acquire_edition_lock(db, edition_id)
        MasterService._check_edition_not_archived(edition)

        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        zone = db.query(Zone).filter(Zone.id == zone_id).first()
        if not zone:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone ID {zone_id} not found.",
            )

        existing = (
            db.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == edition_id,
                DistrictZoneMapping.district_id == district_id,
            )
            .first()
        )
        if existing:
            if existing.zone_id == zone_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"District '{district.name}' is already allocated to zone '{zone.code}' in edition '{edition.name}'.",
                )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"District '{district.name}' is already allocated to zone ID {existing.zone_id} in edition '{edition.name}'. Use reassign_district_zone to reallocate.",
            )

        mapping = DistrictZoneMapping(
            edition_id=edition_id,
            district_id=district_id,
            zone_id=zone_id,
        )
        db.add(mapping)

        db.commit()
        db.refresh(mapping)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_ZONE_ALLOCATED",
            target_table="district_zone_mappings",
            target_record_id=mapping.id,
            before_state=None,
            after_state={
                "edition_id": edition_id,
                "district_id": district_id,
                "zone_id": zone_id,
            },
        )
        return mapping

    @staticmethod
    def reassign_district_zone(
        db: Session,
        edition_id: Optional[int] = None,
        district_id: Optional[int] = None,
        new_zone_id: Optional[int] = None,
        reason: Optional[str] = None,
        actor_user: Optional[User] = None,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """
        Reassigns a district's zone mapping for an edition (ADR-02).
        Supports both new signature (edition_id, district_id, new_zone_id, reason)
        and legacy signature (district_id, new_zone_id, reason) for Phase 5 backward compatibility.
        """
        if reason is None and isinstance(new_zone_id, str):
            actual_reason = new_zone_id
            actual_new_zone_id = district_id
            actual_district_id = edition_id
            actual_edition_id = kwargs.get("edition_id")
            is_legacy_call = True
        elif edition_id is not None and district_id is not None and new_zone_id is not None and isinstance(reason, str):
            actual_edition_id = edition_id
            actual_district_id = district_id
            actual_new_zone_id = new_zone_id
            actual_reason = reason
            is_legacy_call = False
        else:
            actual_edition_id = edition_id or kwargs.get("edition_id")
            actual_district_id = district_id or kwargs.get("district_id")
            actual_new_zone_id = new_zone_id or kwargs.get("new_zone_id")
            actual_reason = reason or kwargs.get("reason", "")
            is_legacy_call = (edition_id is None and "edition_id" not in kwargs)

        if not actual_reason or len(actual_reason.strip()) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A valid justification reason (at least 5 characters) is mandatory for reassigning district zone mapping.",
            )

        new_zone = db.query(Zone).filter(Zone.id == actual_new_zone_id).first()
        if not new_zone:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target Zone ID {actual_new_zone_id} not found.",
            )

        if actual_edition_id is None:
            actual_edition_id = new_zone.edition_id
            if actual_edition_id is None:
                active_ed = MasterService.get_active_edition(db)
                actual_edition_id = active_ed.id if active_ed else 1

        edition = MasterService._acquire_edition_lock(db, actual_edition_id)
        MasterService._check_edition_not_archived(edition)

        district = db.query(District).filter(District.id == actual_district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {actual_district_id} not found.",
            )

        mapping = (
            db.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == actual_edition_id,
                DistrictZoneMapping.district_id == actual_district_id,
            )
            .first()
        )

        old_zone_id = mapping.zone_id if mapping else None

        if mapping:
            if mapping.zone_id == actual_new_zone_id:
                return district if is_legacy_call else mapping
            mapping.zone_id = actual_new_zone_id
        else:
            mapping = DistrictZoneMapping(
                edition_id=actual_edition_id,
                district_id=actual_district_id,
                zone_id=actual_new_zone_id,
            )
            db.add(mapping)

        db.commit()
        db.refresh(mapping)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_ZONE_REASSIGNED",
            target_table="districts" if is_legacy_call else "district_zone_mappings",
            target_record_id=actual_district_id if is_legacy_call else mapping.id,
            before_state={"zone_id": old_zone_id},
            after_state={"zone_id": actual_new_zone_id, "edition_id": actual_edition_id, "reason": actual_reason.strip()},
        )

        return district if is_legacy_call else mapping

    @staticmethod
    def unassign_district_from_zone(
        db: Session,
        edition_id: int,
        district_id: int,
        actor_user: Optional[User] = None,
    ) -> bool:
        """
        Unassigns a district from its zone allocation for an edition.
        Enforces that districts with registered projects in that edition cannot be unassigned.
        Protects against modifications to archived editions.
        """
        edition = MasterService._acquire_edition_lock(db, edition_id)
        MasterService._check_edition_not_archived(edition)

        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        mapping = (
            db.query(DistrictZoneMapping)
            .filter(
                DistrictZoneMapping.edition_id == edition_id,
                DistrictZoneMapping.district_id == district_id,
            )
            .first()
        )
        if not mapping:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District '{district.name}' is not allocated to any zone in edition '{edition.name}'.",
            )

        has_projects = (
            db.query(Project)
            .filter(
                Project.edition_id == edition_id,
                Project.district_id == district_id,
            )
            .first()
        )
        if has_projects:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot unassign district '{district.name}' because it has existing projects in edition '{edition.name}'.",
            )

        old_zone_id = mapping.zone_id
        db.delete(mapping)
        db.commit()

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_ZONE_UNASSIGNED",
            target_table="district_zone_mappings",
            target_record_id=mapping.id,
            before_state={"edition_id": edition_id, "district_id": district_id, "zone_id": old_zone_id},
            after_state=None,
        )
        return True

    @staticmethod
    def copy_district_allocations(
        db: Session,
        source_edition_id: int,
        target_edition_id: int,
        overwrite: bool = False,
        actor_user: Optional[User] = None,
    ) -> List[DistrictZoneMapping]:
        """
        Copies all district-zone allocations from a source edition to a target edition.
        - Uses deterministic locking order (sorted edition IDs) to prevent deadlocks.
        - Rejects copying into an archived target edition.
        - Reading from an archived source edition is permitted.
        - Rejects copying if target edition already has allocations unless overwrite=True.
        """
        if source_edition_id == target_edition_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source and target editions must be different.",
            )

        # Deterministic locking order by edition ID to prevent deadlocks
        lock_order = sorted([source_edition_id, target_edition_id])
        ed_first = MasterService._acquire_edition_lock(db, lock_order[0])
        ed_second = MasterService._acquire_edition_lock(db, lock_order[1])

        source_edition = ed_first if source_edition_id == lock_order[0] else ed_second
        target_edition = ed_second if target_edition_id == lock_order[1] else ed_first

        # Reject mutation of archived target edition
        MasterService._check_edition_not_archived(target_edition)

        source_mappings = (
            db.query(DistrictZoneMapping)
            .filter(DistrictZoneMapping.edition_id == source_edition_id)
            .all()
        )
        if not source_mappings:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Source edition '{source_edition.name}' has no district allocations to copy.",
            )

        target_mappings = (
            db.query(DistrictZoneMapping)
            .filter(DistrictZoneMapping.edition_id == target_edition_id)
            .all()
        )
        if target_mappings:
            if not overwrite:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Target edition '{target_edition.name}' already has {len(target_mappings)} district allocation(s). Specify overwrite=True to replace.",
                )
            # Check if target edition has projects referencing districts that would be deleted
            target_projects = (
                db.query(Project.district_id)
                .filter(Project.edition_id == target_edition_id)
                .all()
            )
            target_project_districts = {p[0] for p in target_projects if p[0] is not None}
            source_districts = {sm.district_id for sm in source_mappings}
            missing_districts = target_project_districts - source_districts
            if missing_districts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot overwrite allocations: target edition has projects in districts not present in source allocations.",
                )
            for tm in target_mappings:
                db.delete(tm)
            db.flush()

        new_mappings: List[DistrictZoneMapping] = []
        for sm in source_mappings:
            new_m = DistrictZoneMapping(
                edition_id=target_edition_id,
                district_id=sm.district_id,
                zone_id=sm.zone_id,
            )
            db.add(new_m)
            new_mappings.append(new_m)

        db.commit()
        for m in new_mappings:
            db.refresh(m)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_ALLOCATIONS_COPIED",
            target_table="district_zone_mappings",
            target_record_id=target_edition_id,
            before_state={"count": len(target_mappings)},
            after_state={"source_edition_id": source_edition_id, "target_edition_id": target_edition_id, "count": len(new_mappings)},
        )
        return new_mappings

    @staticmethod
    def get_district_allocations_for_edition(
        db: Session, edition_id: int
    ) -> List[DistrictZoneMapping]:
        """Returns all district allocations for a given competition edition."""
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )
        return (
            db.query(DistrictZoneMapping)
            .filter(DistrictZoneMapping.edition_id == edition_id)
            .order_by(DistrictZoneMapping.district_id.asc())
            .all()
        )

    @staticmethod
    def update_district_status(
        db: Session, district_id: int, is_active: bool, actor_user: Optional[User] = None
    ) -> District:
        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        was_active = district.is_active
        district.is_active = is_active
        db.commit()
        db.refresh(district)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_STATUS_UPDATED",
            target_table="districts",
            target_record_id=district.id,
            before_state={"is_active": was_active},
            after_state={"is_active": is_active},
        )
        return district

    @staticmethod
    def delete_district(db: Session, district_id: int, actor_user: Optional[User] = None) -> bool:
        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        if len(district.institutions) > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete district referenced by institutions. Deactivate or reassign instead to protect historical references.",
            )

        has_mappings = (
            db.query(DistrictZoneMapping)
            .filter(DistrictZoneMapping.district_id == district_id)
            .first()
        )
        if has_mappings:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete district with active zone allocations. Unassign district allocations first.",
            )

        has_projects = (
            db.query(Project)
            .filter(Project.district_id == district_id)
            .first()
        )
        if has_projects:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete district referenced by historical projects.",
            )

        db.delete(district)
        db.commit()

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DISTRICT_DELETED",
            target_table="districts",
            target_record_id=district_id,
            before_state={"name": district.name, "state": district.state},
            after_state=None,
        )
        return True

    @staticmethod
    def compare_edition_zone_mappings(
        db: Session, edition_id_1: int, edition_id_2: int
    ) -> List[Dict[str, Any]]:
        mappings_ed1 = (
            db.query(DistrictZoneMapping)
            .join(District, DistrictZoneMapping.district_id == District.id)
            .join(Zone, DistrictZoneMapping.zone_id == Zone.id)
            .filter(DistrictZoneMapping.edition_id == edition_id_1)
            .all()
        )
        mappings_ed2 = (
            db.query(DistrictZoneMapping)
            .join(District, DistrictZoneMapping.district_id == District.id)
            .join(Zone, DistrictZoneMapping.zone_id == Zone.id)
            .filter(DistrictZoneMapping.edition_id == edition_id_2)
            .all()
        )

        map1 = {m.district.name.strip(): m for m in mappings_ed1 if m.district}
        map2 = {m.district.name.strip(): m for m in mappings_ed2 if m.district}

        all_names = sorted(set(list(map1.keys()) + list(map2.keys())))
        results = []

        for name in all_names:
            m1 = map1.get(name)
            m2 = map2.get(name)

            z1_code = m1.zone.code if m1 and m1.zone else None
            z1_name = m1.zone.name if m1 and m1.zone else None
            z2_code = m2.zone.code if m2 and m2.zone else None
            z2_name = m2.zone.name if m2 and m2.zone else None

            is_changed = (z1_code != z2_code)

            results.append({
                "district_name": name,
                "edition_1_zone_code": z1_code,
                "edition_1_zone_name": z1_name,
                "edition_2_zone_code": z2_code,
                "edition_2_zone_name": z2_name,
                "is_changed": is_changed,
            })

        return results

    # -----------------------------------------------------------------
    # 4. Institution (Polytechnic) Master Management
    # -----------------------------------------------------------------
    @staticmethod
    def list_institutions(
        db: Session,
        edition_id: Optional[int] = None,
        district_id: Optional[int] = None,
        search: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> List[Institution]:
        query = db.query(Institution)

        if edition_id is not None:
            subq = (
                select(DistrictZoneMapping.district_id)
                .filter(DistrictZoneMapping.edition_id == edition_id)
            )
            query = query.filter(Institution.district_id.in_(subq))

        if district_id is not None:
            query = query.filter(Institution.district_id == district_id)

        if search:
            s = f"%{search.strip()}%"
            query = query.filter(or_(Institution.name.ilike(s), Institution.code.ilike(s)))

        if is_active is not None:
            query = query.filter(Institution.is_active == is_active)

        return query.order_by(Institution.name.asc()).all()

    @staticmethod
    def get_institution(db: Session, institution_id: int) -> Optional[Institution]:
        return db.query(Institution).filter(Institution.id == institution_id).first()

    @staticmethod
    def get_institution_profile(db: Session, institution_id: int) -> Dict[str, Any]:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        active_ed = MasterService.get_active_edition(db)
        target_edition_id = active_ed.id if active_ed else inst.edition_id
        mapping = None
        if inst.district_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == target_edition_id,
                    DistrictZoneMapping.district_id == inst.district_id,
                )
                .first()
            )

        return {
            "id": inst.id,
            "edition_id": None,
            "edition_name": None,
            "district_id": inst.district_id,
            "district_name": inst.district.name if inst.district else None,
            "zone_code": mapping.zone.code if mapping and mapping.zone else None,
            "zone_name": mapping.zone.name if mapping and mapping.zone else None,
            "code": inst.code,
            "name": inst.name,
            "address": inst.address,
            "affiliation_details": inst.affiliation_details,
            "principal_name": inst.principal_name,
            "principal_designation": inst.principal_designation,
            "contact_email": inst.contact_email,
            "contact_phone": inst.contact_phone,
            "is_active": inst.is_active,
            "created_at": inst.created_at,
            "departments": [
                {"id": d.id, "code": d.code, "name": d.name, "is_active": d.is_active}
                for d in inst.departments
            ],
            "projects_count": len(inst.projects),
            "users_count": len(inst.users),
        }

    @staticmethod
    def create_institution(
        db: Session, data: Any, actor_user: Optional[User] = None
    ) -> Institution:
        """
        Creates a global institution (ADR-01) permanently linked to its geographic district.
        Enforces global institution code uniqueness.
        """
        if isinstance(data, dict):
            code = data.get("code", "")
            name = data.get("name", "")
            district_id = data.get("district_id")
            edition_id = data.get("edition_id")
            address = data.get("address")
            affiliation_details = data.get("affiliation_details")
            principal_name = data.get("principal_name")
            principal_designation = data.get("principal_designation", "Principal")
            contact_email = data.get("contact_email")
            contact_phone = data.get("contact_phone")
            is_active = data.get("is_active", True)
        else:
            code = getattr(data, "code", "")
            name = getattr(data, "name", "")
            district_id = getattr(data, "district_id", None)
            edition_id = getattr(data, "edition_id", None)
            address = getattr(data, "address", None)
            affiliation_details = getattr(data, "affiliation_details", None)
            principal_name = getattr(data, "principal_name", None)
            principal_designation = getattr(data, "principal_designation", "Principal")
            contact_email = getattr(data, "contact_email", None)
            contact_phone = getattr(data, "contact_phone", None)
            is_active = getattr(data, "is_active", True)

        code_clean = code.strip().upper() if code else ""
        if not code_clean:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Institution code is required.",
            )
        if not name or not name.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Institution name is required.",
            )
        if district_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="District ID is required for institution creation.",
            )

        district = db.query(District).filter(District.id == district_id).first()
        if not district:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District ID {district_id} not found.",
            )

        existing = (
            db.query(Institution)
            .filter(Institution.code == code_clean)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Institution with code '{code_clean}' already exists.",
            )

        inst = Institution(
            district_id=district_id,
            code=code_clean,
            name=name.strip(),
            address=address.strip() if address else None,
            affiliation_details=affiliation_details.strip() if affiliation_details else None,
            principal_name=principal_name.strip() if principal_name else None,
            principal_designation=principal_designation.strip() if principal_designation else "Principal",
            contact_email=contact_email.strip().lower() if contact_email else None,
            contact_phone=contact_phone.strip() if contact_phone else None,
            is_active=is_active,
        )
        db.add(inst)
        db.commit()
        db.refresh(inst)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_CREATED",
            target_table="institutions",
            target_record_id=inst.id,
            before_state=None,
            after_state={"id": inst.id, "code": inst.code, "name": inst.name, "district_id": inst.district_id},
        )
        return inst

    @staticmethod
    def update_institution(
        db: Session, institution_id: int, data: InstitutionUpdate, actor_user: Optional[User] = None
    ) -> Institution:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        before_state = {
            "code": inst.code,
            "name": inst.name,
            "district_id": inst.district_id,
            "address": inst.address,
            "principal_name": inst.principal_name,
            "is_active": inst.is_active,
        }

        if data.code is not None and data.code.strip().upper() != inst.code:
            new_code = data.code.strip().upper()
            dup = db.query(Institution).filter(Institution.code == new_code, Institution.id != institution_id).first()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Institution with code '{new_code}' already exists.",
                )
            inst.code = new_code

        if data.name is not None and data.name.strip():
            inst.name = data.name.strip()

        if data.district_id is not None:
            dist = db.query(District).filter(District.id == data.district_id).first()
            if not dist:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"District ID {data.district_id} not found.",
                )
            inst.district_id = data.district_id

        if data.address is not None:
            inst.address = data.address.strip() if data.address else None

        if data.affiliation_details is not None:
            inst.affiliation_details = data.affiliation_details.strip() if data.affiliation_details else None

        if data.principal_name is not None:
            inst.principal_name = data.principal_name.strip() if data.principal_name else None

        if data.principal_designation is not None:
            inst.principal_designation = data.principal_designation.strip() if data.principal_designation else "Principal"

        if data.contact_email is not None:
            inst.contact_email = data.contact_email.strip().lower() if data.contact_email else None

        if data.contact_phone is not None:
            inst.contact_phone = data.contact_phone.strip() if data.contact_phone else None

        if data.is_active is not None:
            inst.is_active = data.is_active

        db.commit()
        db.refresh(inst)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_UPDATED",
            target_table="institutions",
            target_record_id=inst.id,
            before_state=before_state,
            after_state={"code": inst.code, "name": inst.name, "district_id": inst.district_id, "is_active": inst.is_active},
        )
        return inst

    @staticmethod
    def update_institution_contacts(
        db: Session, institution_id: int, data: InstitutionContactUpdate, actor_user: Optional[User] = None
    ) -> Institution:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        before_state = {
            "principal_name": inst.principal_name,
            "principal_designation": inst.principal_designation,
            "contact_email": inst.contact_email,
            "contact_phone": inst.contact_phone,
            "address": inst.address,
        }

        if data.principal_name is not None:
            inst.principal_name = data.principal_name.strip() if data.principal_name else None

        if data.principal_designation is not None:
            inst.principal_designation = data.principal_designation.strip() if data.principal_designation else "Principal"

        if data.contact_email is not None:
            inst.contact_email = data.contact_email.strip().lower() if data.contact_email else None

        if data.contact_phone is not None:
            inst.contact_phone = data.contact_phone.strip() if data.contact_phone else None

        if data.address is not None:
            inst.address = data.address.strip() if data.address else None

        db.commit()
        db.refresh(inst)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_CONTACTS_UPDATED",
            target_table="institutions",
            target_record_id=inst.id,
            before_state=before_state,
            after_state={
                "principal_name": inst.principal_name,
                "contact_email": inst.contact_email,
                "contact_phone": inst.contact_phone,
                "address": inst.address,
            },
        )
        return inst

    @staticmethod
    def update_institution_status(
        db: Session, institution_id: int, is_active: bool, actor_user: Optional[User] = None
    ) -> Institution:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        was_active = inst.is_active
        inst.is_active = is_active
        db.commit()
        db.refresh(inst)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_STATUS_UPDATED",
            target_table="institutions",
            target_record_id=inst.id,
            before_state={"is_active": was_active},
            after_state={"is_active": is_active},
        )
        return inst

    @staticmethod
    def archive_institution(
        db: Session, institution_id: int, reason: str, actor_user: Optional[User] = None
    ) -> Institution:
        if not reason or len(reason.strip()) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A valid reason (at least 5 characters) is required to archive an institution.",
            )

        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        was_active = inst.is_active
        inst.is_active = False
        db.commit()
        db.refresh(inst)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_ARCHIVED",
            target_table="institutions",
            target_record_id=inst.id,
            before_state={"is_active": was_active},
            after_state={"is_active": False, "reason": reason.strip()},
        )
        return inst

    @staticmethod
    def delete_institution(db: Session, institution_id: int, actor_user: Optional[User] = None) -> bool:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {institution_id} not found.",
            )

        if len(inst.projects) > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete institution with existing registered projects. Use deactivate or archive instead.",
            )

        db.delete(inst)
        db.commit()

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="INSTITUTION_DELETED",
            target_table="institutions",
            target_record_id=institution_id,
            before_state={"code": inst.code, "name": inst.name},
            after_state=None,
        )
        return True

    # -----------------------------------------------------------------
    # 5. Department / Branch Management
    # -----------------------------------------------------------------
    @staticmethod
    def list_departments(
        db: Session, institution_id: Optional[int] = None, is_active: Optional[bool] = None
    ) -> List[Department]:
        query = db.query(Department)
        if institution_id is not None:
            query = query.filter(Department.institution_id == institution_id)
        if is_active is not None:
            query = query.filter(Department.is_active == is_active)
        return query.order_by(Department.name.asc()).all()

    @staticmethod
    def get_department(db: Session, department_id: int) -> Optional[Department]:
        return db.query(Department).filter(Department.id == department_id).first()

    @staticmethod
    def create_department(
        db: Session, data: DepartmentCreate, actor_user: Optional[User] = None
    ) -> Department:
        institution = db.query(Institution).filter(Institution.id == data.institution_id).first()
        if not institution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Institution ID {data.institution_id} not found.",
            )

        existing = (
            db.query(Department)
            .filter(
                Department.institution_id == data.institution_id,
                Department.code == data.code.strip().upper(),
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Department code '{data.code}' already exists in this institution.",
            )

        dept = Department(
            institution_id=data.institution_id,
            code=data.code.strip().upper(),
            name=data.name.strip(),
            is_active=True,
        )
        db.add(dept)
        db.commit()
        db.refresh(dept)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DEPARTMENT_CREATED",
            target_table="departments",
            target_record_id=dept.id,
            before_state=None,
            after_state={"id": dept.id, "institution_id": dept.institution_id, "code": dept.code, "name": dept.name},
        )
        return dept

    @staticmethod
    def update_department(
        db: Session, department_id: int, data: DepartmentUpdate, actor_user: Optional[User] = None
    ) -> Department:
        dept = db.query(Department).filter(Department.id == department_id).first()
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department ID {department_id} not found.",
            )

        before_state = {"code": dept.code, "name": dept.name, "is_active": dept.is_active}

        if data.code is not None and data.code.strip().upper() != dept.code:
            new_code = data.code.strip().upper()
            dup = (
                db.query(Department)
                .filter(Department.institution_id == dept.institution_id, Department.code == new_code, Department.id != department_id)
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Department code '{new_code}' already exists in this institution.",
                )
            dept.code = new_code

        if data.name is not None and data.name.strip():
            dept.name = data.name.strip()

        if data.is_active is not None:
            dept.is_active = data.is_active

        db.commit()
        db.refresh(dept)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DEPARTMENT_UPDATED",
            target_table="departments",
            target_record_id=dept.id,
            before_state=before_state,
            after_state={"code": dept.code, "name": dept.name, "is_active": dept.is_active},
        )
        return dept

    @staticmethod
    def update_department_status(
        db: Session, department_id: int, is_active: bool, actor_user: Optional[User] = None
    ) -> Department:
        dept = db.query(Department).filter(Department.id == department_id).first()
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department ID {department_id} not found.",
            )

        was_active = dept.is_active
        dept.is_active = is_active
        db.commit()
        db.refresh(dept)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DEPARTMENT_STATUS_UPDATED",
            target_table="departments",
            target_record_id=dept.id,
            before_state={"is_active": was_active},
            after_state={"is_active": is_active},
        )
        return dept

    @staticmethod
    def archive_department(
        db: Session, department_id: int, reason: str, actor_user: Optional[User] = None
    ) -> Department:
        if not reason or len(reason.strip()) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A valid justification reason (at least 5 characters) is required to archive a department branch.",
            )

        dept = db.query(Department).filter(Department.id == department_id).first()
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department ID {department_id} not found.",
            )

        was_active = dept.is_active
        dept.is_active = False
        db.commit()
        db.refresh(dept)

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DEPARTMENT_ARCHIVED",
            target_table="departments",
            target_record_id=dept.id,
            before_state={"is_active": was_active},
            after_state={"is_active": False, "reason": reason.strip()},
        )
        return dept

    @staticmethod
    def delete_department(db: Session, department_id: int, actor_user: Optional[User] = None) -> bool:
        dept = db.query(Department).filter(Department.id == department_id).first()
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Department ID {department_id} not found.",
            )

        if len(dept.projects) > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete department branch with associated project proposals. Use deactivate or archive instead.",
            )

        db.delete(dept)
        db.commit()

        log_audit_event(
            db=db,
            user_id=actor_user.id if actor_user else None,
            action="DEPARTMENT_DELETED",
            target_table="departments",
            target_record_id=department_id,
            before_state={"code": dept.code, "name": dept.name},
            after_state=None,
        )
        return True

    # -----------------------------------------------------------------
    # 6. Configuration Audit History
    # -----------------------------------------------------------------
    @staticmethod
    def list_configuration_history(
        db: Session, limit: int = 100, target_table: Optional[str] = None
    ) -> List[AuditLog]:
        valid_tables = ["editions", "zones", "districts", "institutions", "departments"]
        query = db.query(AuditLog)
        if target_table and target_table in valid_tables:
            query = query.filter(AuditLog.target_table == target_table)
        else:
            query = query.filter(AuditLog.target_table.in_(valid_tables))

        return query.order_by(desc(AuditLog.created_at)).limit(limit).all()

    # -----------------------------------------------------------------
    # 7. Rubric Template Configuration
    # -----------------------------------------------------------------
    @staticmethod
    def get_rubric_template() -> RubricTemplateResponse:
        """Returns the baseline 8-criterion 110-point raw rubric."""
        criteria = [
            RubricCriterionItem(
                criterion_index=1,
                name="Problem / Need Relevance",
                description="Clarity of problem formulation, real-world relevance, alignment with societal or industrial priorities.",
                max_score=30.0,
            ),
            RubricCriterionItem(
                criterion_index=2,
                name="Innovation / Novelty",
                description="Uniqueness of proposed solution, creative application of technology, originality of concept.",
                max_score=20.0,
            ),
            RubricCriterionItem(
                criterion_index=3,
                name="Technical Merit",
                description="Soundness of design, engineering rigor, depth of technical implementation, architectural quality.",
                max_score=15.0,
            ),
            RubricCriterionItem(
                criterion_index=4,
                name="Prototype Functionality",
                description="Working status of prototype, demonstration efficacy, robustness, operational feasibility.",
                max_score=15.0,
            ),
            RubricCriterionItem(
                criterion_index=5,
                name="Social / Industrial Impact",
                description="Practical usability, potential for adoption in industry or community, measurable benefits.",
                max_score=10.0,
            ),
            RubricCriterionItem(
                criterion_index=6,
                name="Scalability",
                description="Potential for mass production, broader deployment, economic viability, adaptability.",
                max_score=10.0,
            ),
            RubricCriterionItem(
                criterion_index=7,
                name="Sustainability / Cost Effectiveness",
                description="Resource efficiency, material availability, cost structure, lifecycle sustainability.",
                max_score=5.0,
            ),
            RubricCriterionItem(
                criterion_index=8,
                name="Presentation & Demonstration",
                description="Clarity of pitch, team command over domain, response to jury questioning, presentation quality.",
                max_score=5.0,
            ),
        ]
        total = sum(c.max_score for c in criteria)
        return RubricTemplateResponse(total_raw_score=total, criteria=criteria)
