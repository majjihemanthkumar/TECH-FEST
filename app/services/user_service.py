import csv
import io
import secrets
from typing import List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.security import RoleEnum, hash_password
from app.core.audit import log_audit_event
from app.models.user import User
from app.models.institution import Institution, Department
from app.models.geography import Zone, DistrictZoneMapping
from app.models.edition import Edition
from app.schemas.master import (
    UserCreateAdmin,
    UserRoleUpdate,
    BulkUserImportResult,
    BulkUserRowError,
)


class UserService:
    # -----------------------------------------------------------------
    # User Queries
    # -----------------------------------------------------------------
    @staticmethod
    def list_users(
        db: Session,
        edition_id: Optional[int] = None,
        role: Optional[str] = None,
        institution_id: Optional[int] = None,
        actor_user: Optional[User] = None,
    ) -> List[User]:
        if actor_user and actor_user.role == RoleEnum.ADMIN.value:
            if role:
                requested_role = role.strip().upper()
                if requested_role in [RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Admins cannot query Admin, Super Admin, or State Director user accounts.",
                    )

        query = db.query(User)
        if edition_id is not None:
            query = query.filter(User.edition_id == edition_id)
        if role:
            query = query.filter(User.role == role.strip().upper())
        elif actor_user and actor_user.role == RoleEnum.ADMIN.value:
            # Exclude platform governance accounts from untargeted listing
            query = query.filter(~User.role.in_([RoleEnum.ADMIN.value, RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]))
        if institution_id is not None:
            query = query.filter(User.institution_id == institution_id)
        return query.order_by(User.full_name.asc()).all()

    @staticmethod
    def get_user(db: Session, user_id: int) -> Optional[User]:
        return db.query(User).filter(User.id == user_id).first()

    # -----------------------------------------------------------------
    # Single User Creation with Scope Validation
    # -----------------------------------------------------------------
    @staticmethod
    def create_user(
        db: Session,
        data: UserCreateAdmin,
        actor_user: Optional[User] = None,
        client_ip: Optional[str] = None,
    ) -> User:
        # Validate edition
        edition = db.query(Edition).filter(Edition.id == data.edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {data.edition_id} not found.",
            )

        # STRICT INVARIANT: Students and Mentors cannot have independent administrative login accounts
        role_str = data.role.strip().upper()
        if role_str in ["STUDENT", "FACULTY_MENTOR"] or role_str not in [r.value for r in RoleEnum]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role '{data.role}'. Students cannot have login accounts; Faculty Mentors cannot have independent administrative login accounts.",
            )

        # Admin operational restrictions: Admins can ONLY provision Validator and Jury accounts
        if actor_user and actor_user.role == RoleEnum.ADMIN.value:
            if role_str == RoleEnum.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot create Admin accounts.",
                )
            if role_str in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot create Super Admin or State Director accounts.",
                )
            if role_str not in [RoleEnum.VALIDATOR.value, RoleEnum.JURY.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Admins cannot create accounts with role '{role_str}'. Admins are strictly restricted to provisioning VALIDATOR and JURY accounts.",
                )

        # Check email uniqueness
        existing_email = db.query(User).filter(User.email == data.email.strip().lower()).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with email '{data.email}' already exists.",
            )

        # Validate Role Scopes
        inst_id = data.institution_id
        dept_id = data.department_id
        zone_id = data.assigned_zone_id

        if role_str == RoleEnum.HOS.value:
            if not inst_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Head of Section (HoS) requires an institution assignment.",
                )
            if not dept_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Head of Section (HoS) requires a department assignment.",
                )
        elif role_str == RoleEnum.PRINCIPAL.value:
            if not inst_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Principal requires an institution assignment.",
                )
            dept_id = None  # Principals have institutional scope across all depts
        elif role_str == RoleEnum.ZONAL_PRINCIPAL.value:
            if not zone_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Zonal Hosting Principal requires an assigned zone.",
                )

        # Verify foreign key existence if supplied
        if inst_id:
            inst = db.query(Institution).filter(Institution.id == inst_id).first()
            if not inst:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Institution ID {inst_id} not found.",
                )
        if dept_id:
            dept = db.query(Department).filter(Department.id == dept_id).first()
            if not dept or (inst_id and dept.institution_id != inst_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Department ID {dept_id} does not belong to Institution ID {inst_id}.",
                )
        if zone_id:
            zone = db.query(Zone).filter(Zone.id == zone_id).first()
            if not zone:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Zone ID {zone_id} not found.",
                )

        # Password handling
        raw_password = data.password if data.password else secrets.token_urlsafe(10)
        password_hash = hash_password(raw_password)

        user = User(
            edition_id=data.edition_id,
            email=data.email.strip().lower(),
            full_name=data.full_name.strip(),
            role=role_str,
            password_hash=password_hash,
            institution_id=inst_id,
            department_id=dept_id,
            assigned_zone_id=zone_id,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        # Audit logging
        if actor_user:
            log_audit_event(
                db=db,
                user_id=actor_user.id,
                action="USER_CREATED",
                target_entity="User",
                target_id=user.id,
                before_state=None,
                after_state={
                    "id": user.id,
                    "email": user.email,
                    "full_name": user.full_name,
                    "role": user.role,
                    "institution_id": user.institution_id,
                    "department_id": user.department_id,
                    "assigned_zone_id": user.assigned_zone_id,
                },
                ip_address=client_ip,
            )

        return user

    # -----------------------------------------------------------------
    # User Status & Password Management
    # -----------------------------------------------------------------
    @staticmethod
    def update_user_status(
        db: Session,
        user_id: int,
        is_active: bool,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> User:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User ID {user_id} not found.",
            )

        if actor_user.id == user.id and not is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Users cannot deactivate their own account.",
            )

        if actor_user.role == RoleEnum.ADMIN.value:
            if user.role == RoleEnum.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot modify Admin accounts.",
                )
            if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot modify Super Admin or State Director accounts.",
                )
            if user.role not in [RoleEnum.VALIDATOR.value, RoleEnum.JURY.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Admins can only manage accounts with role VALIDATOR or JURY. Cannot modify '{user.role}' accounts.",
                )

        old_status = user.is_active
        user.is_active = is_active
        db.commit()
        db.refresh(user)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="USER_STATUS_UPDATED",
            target_entity="User",
            target_id=user.id,
            before_state={"is_active": old_status},
            after_state={"is_active": user.is_active},
            ip_address=client_ip,
        )
        return user

    @staticmethod
    def reset_user_password(
        db: Session,
        user_id: int,
        new_password: str,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> User:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User ID {user_id} not found.",
            )

        if actor_user.role == RoleEnum.ADMIN.value:
            if user.role == RoleEnum.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot reset passwords for Admin accounts.",
                )
            if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot reset passwords for Super Admin or State Director accounts.",
                )
            if user.role not in [RoleEnum.VALIDATOR.value, RoleEnum.JURY.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Admins can only reset passwords for VALIDATOR or JURY accounts. Cannot reset password for '{user.role}' accounts.",
                )

        if len(new_password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password must be at least 8 characters.",
            )

        user.password_hash = hash_password(new_password)
        db.commit()
        db.refresh(user)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="USER_PASSWORD_RESET",
            target_entity="User",
            target_id=user.id,
            before_state=None,
            after_state={"reset_by": actor_user.email},
            ip_address=client_ip,
        )
        return user

    @staticmethod
    def update_user_role(
        db: Session,
        user_id: int,
        data: UserRoleUpdate,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> User:
        """
        Updates a user's role and associated operational scopes.
        Strictly prevents privilege self-escalation and unauthorized administrative promotion.
        """
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User ID {user_id} not found.",
            )

        # Self-role modification barrier
        if actor_user.id == user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Users cannot change their own role.",
            )

        new_role_str = data.role.strip().upper()
        if new_role_str in ["STUDENT", "FACULTY_MENTOR"] or new_role_str not in [r.value for r in RoleEnum]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role '{data.role}'. Cannot assign non-login or unknown roles.",
            )

        # Admin privilege boundaries:
        if actor_user.role == RoleEnum.ADMIN.value:
            if user.role == RoleEnum.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot modify Admin accounts.",
                )
            if user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot modify Super Admin or State Director accounts.",
                )
            if new_role_str in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot promote accounts to Super Admin or State Director.",
                )
            if new_role_str == RoleEnum.ADMIN.value:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Admins cannot promote accounts to Admin.",
                )
            # Admin is strictly restricted to operational roles: VALIDATOR and JURY
            if user.role not in [RoleEnum.VALIDATOR.value, RoleEnum.JURY.value] or new_role_str not in [RoleEnum.VALIDATOR.value, RoleEnum.JURY.value]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Admins cannot modify role for '{user.role}' or assign role '{new_role_str}'. Role modification is restricted to Super Admin, except for operational re-assignment between VALIDATOR and JURY.",
                )

        # Resolve and validate scopes
        inst_id = data.institution_id if data.institution_id is not None else user.institution_id
        dept_id = data.department_id if data.department_id is not None else user.department_id
        zone_id = data.assigned_zone_id if data.assigned_zone_id is not None else user.assigned_zone_id

        if new_role_str == RoleEnum.HOS.value:
            if not inst_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Head of Section (HoS) requires an institution assignment.",
                )
            if not dept_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Head of Section (HoS) requires a department assignment.",
                )
        elif new_role_str == RoleEnum.PRINCIPAL.value:
            if not inst_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Principal requires an institution assignment.",
                )
            dept_id = None
        elif new_role_str == RoleEnum.ZONAL_PRINCIPAL.value:
            if not zone_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Zonal Hosting Principal requires an assigned zone.",
                )

        old_role = user.role
        user.role = new_role_str
        user.institution_id = inst_id
        user.department_id = dept_id
        user.assigned_zone_id = zone_id

        db.commit()
        db.refresh(user)

        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="USER_ROLE_CHANGED",
            target_entity="User",
            target_id=user.id,
            before_state={"role": old_role},
            after_state={
                "role": user.role,
                "institution_id": user.institution_id,
                "department_id": user.department_id,
                "assigned_zone_id": user.assigned_zone_id,
            },
            ip_address=client_ip,
        )
        return user


    # -----------------------------------------------------------------
    # CSV Bulk User Onboarding Engine
    # -----------------------------------------------------------------
    @staticmethod
    def bulk_import_users_csv(
        db: Session,
        edition_id: int,
        csv_text: str,
        actor_user: User,
        client_ip: Optional[str] = None,
    ) -> BulkUserImportResult:
        """
        Parses CSV and creates user accounts with scope validation and duplicate avoidance.
        CSV Columns expected:
        full_name, email, role, institution_code, department_code, zone_code, password
        """
        edition = db.query(Edition).filter(Edition.id == edition_id).first()
        if not edition:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Edition ID {edition_id} not found.",
            )

        # Preload lookups for efficiency (Global Master Data Architecture)
        institutions = {
            inst.code.upper(): inst
            for inst in db.query(Institution).all()
        }
        departments = {
            (dept.institution_id, dept.code.upper()): dept
            for dept in db.query(Department).all()
        }
        all_zones = {
            z.code.upper(): z
            for z in db.query(Zone).all()
        }
        # Resolve valid zones allocated to this edition via DistrictZoneMapping (ADR-02)
        valid_edition_zone_ids = {
            m.zone_id
            for m in db.query(DistrictZoneMapping.zone_id).filter(DistrictZoneMapping.edition_id == edition_id).all()
        }
        existing_emails = {
            u.email.lower() for u in db.query(User.email).all()
        }

        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        if not reader.fieldnames:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty or missing headers.",
            )

        # Normalize field names
        field_map = {fn.strip().lower(): fn for fn in reader.fieldnames}
        for req_field in ["full_name", "email", "role"]:
            if req_field not in field_map:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Missing required CSV column: '{req_field}'. Expected columns: full_name, email, role, institution_code, department_code, zone_code, password",
                )

        total_processed = 0
        created_count = 0
        skipped_count = 0
        errors: List[BulkUserRowError] = []
        batch_emails_seen = set()

        for idx, row in enumerate(reader, start=2):  # row 1 is header
            total_processed += 1
            full_name = row.get(field_map["full_name"], "").strip()
            email = row.get(field_map["email"], "").strip().lower()
            role_raw = row.get(field_map["role"], "").strip().upper()
            inst_code = row.get(field_map.get("institution_code", ""), "").strip().upper()
            dept_code = row.get(field_map.get("department_code", ""), "").strip().upper()
            zone_code = row.get(field_map.get("zone_code", ""), "").strip().upper()
            pwd = row.get(field_map.get("password", ""), "").strip()

            if not email or "@" not in email:
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Invalid or missing email address."))
                continue

            if not full_name:
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Full name is required."))
                continue

            # Invariant: Students and Mentors must NOT have administrative login accounts
            if role_raw == "STUDENT":
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Students cannot have login accounts."))
                continue
            if role_raw == "FACULTY_MENTOR":
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Faculty Mentors cannot have login accounts."))
                continue

            if role_raw not in [r.value for r in RoleEnum]:
                errors.append(
                    BulkUserRowError(
                        row_number=idx,
                        email=email,
                        error=f"Invalid role '{role_raw}'. Must be one of: {[r.value for r in RoleEnum if r.value not in ['STUDENT', 'FACULTY_MENTOR']]}",
                    )
                )
                continue

            # Privilege escalation check: Admins cannot create Super Admin or State Director accounts
            if actor_user and actor_user.role == RoleEnum.ADMIN.value:
                if role_raw in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
                    errors.append(
                        BulkUserRowError(
                            row_number=idx,
                            email=email,
                            error="Admins cannot create Super Admin or State Director accounts via CSV.",
                        )
                    )
                    continue

            # Check email duplication
            if email in existing_emails or email in batch_emails_seen:
                skipped_count += 1
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Duplicate email skipped."))
                continue

            # Scope Resolution
            inst_id = None
            dept_id = None
            zone_id = None

            if inst_code:
                inst = institutions.get(inst_code)
                if not inst:
                    errors.append(BulkUserRowError(row_number=idx, email=email, error=f"Unknown institution code '{inst_code}'."))
                    continue
                inst_id = inst.id

            if dept_code:
                if not inst_id:
                    errors.append(BulkUserRowError(row_number=idx, email=email, error="department_code requires valid institution_code."))
                    continue
                dept = departments.get((inst_id, dept_code))
                if not dept:
                    errors.append(BulkUserRowError(row_number=idx, email=email, error=f"Department code '{dept_code}' not found in institution '{inst_code}'."))
                    continue
                dept_id = dept.id

            if zone_code:
                zone = all_zones.get(zone_code)
                if not zone:
                    errors.append(BulkUserRowError(row_number=idx, email=email, error=f"Unknown zone code '{zone_code}'."))
                    continue
                if zone.id not in valid_edition_zone_ids:
                    errors.append(
                        BulkUserRowError(
                            row_number=idx,
                            email=email,
                            error=f"Zone '{zone_code}' is not allocated to edition ID {edition_id}.",
                        )
                    )
                    continue
                zone_id = zone.id

            # Resolve edition-specific district-zone allocation for institution users if zone not explicitly set
            if not zone_id and inst_id:
                inst_obj = institutions.get(inst_code)
                if inst_obj and inst_obj.district_id:
                    mapping = (
                        db.query(DistrictZoneMapping)
                        .filter(
                            DistrictZoneMapping.edition_id == edition_id,
                            DistrictZoneMapping.district_id == inst_obj.district_id,
                        )
                        .first()
                    )
                    if mapping:
                        zone_id = mapping.zone_id

            # Role Scope Prerequisites
            if role_raw == RoleEnum.HOS.value and (not inst_id or not dept_id):
                errors.append(BulkUserRowError(row_number=idx, email=email, error="HoS requires valid institution_code and department_code."))
                continue
            if role_raw == RoleEnum.PRINCIPAL.value and not inst_id:
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Principal requires valid institution_code."))
                continue
            if role_raw == RoleEnum.ZONAL_PRINCIPAL.value and not zone_id:
                errors.append(BulkUserRowError(row_number=idx, email=email, error="Zonal Principal requires valid zone_code."))
                continue

            # Create User
            user_pwd = pwd if pwd else "PolyFest2026!"
            new_user = User(
                edition_id=edition_id,
                email=email,
                full_name=full_name,
                role=role_raw,
                password_hash=hash_password(user_pwd),
                institution_id=inst_id,
                department_id=dept_id,
                assigned_zone_id=zone_id,
                is_active=True,
            )
            db.add(new_user)
            batch_emails_seen.add(email)
            created_count += 1

        db.commit()

        # Immutable Audit Log
        log_audit_event(
            db=db,
            user_id=actor_user.id,
            action="USER_BULK_IMPORTED",
            target_entity="User",
            target_id=None,
            before_state=None,
            after_state={
                "total_rows": total_processed,
                "created_count": created_count,
                "skipped_count": skipped_count,
                "error_count": len(errors),
            },
            ip_address=client_ip,
        )

        return BulkUserImportResult(
            total_processed=total_processed,
            created_count=created_count,
            skipped_count=skipped_count,
            errors=errors,
        )
