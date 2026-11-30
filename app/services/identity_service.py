import os
import re
import qrcode
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.models.project import Project, ProjectIdSequence
from app.models.institution import Institution
from app.models.geography import District, Zone, DistrictZoneMapping
from app.models.edition import Edition


import threading

_id_generation_lock = threading.Lock()


class IdentityService:
    @staticmethod
    def get_zone_code_for_institution(db: Session, institution_id: int, edition_id: Optional[int] = None) -> str:
        """Derive zone code from institution -> district -> DistrictZoneMapping (ADR-02)."""
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst or not inst.district_id:
            return "CZ"

        actual_edition_id = edition_id
        if actual_edition_id is None:
            active_ed = db.query(Edition).filter(Edition.is_active == True).first()
            actual_edition_id = active_ed.id if active_ed else 1

        if actual_edition_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == actual_edition_id,
                    DistrictZoneMapping.district_id == inst.district_id,
                )
                .first()
            )
            if mapping and mapping.zone:
                return mapping.zone.code.strip().upper()

        return "CZ"

    @classmethod
    def generate_permanent_project_id(cls, db: Session, project: Project) -> str:
        """
        Generates official permanent Project ID in format: 26-PTC-[ZONECODE]-[SEQUENCE].
        Example: 26-PTC-BC-001.
        Ensures cross-process concurrency safety using database-level sequence locking,
        atomic row-level locking (with_for_update on PostgreSQL), safe simultaneous
        sequence initialization, and database uniqueness constraint verification (FIND-018).
        """
        # Resolve zone code using project.district_id snapshot and project.edition_id (ADR-02)
        district_id = project.district_id
        if not district_id and project.institution_id:
            inst = db.query(Institution).filter(Institution.id == project.institution_id).first()
            district_id = inst.district_id if inst else None

        zone_code = None
        if district_id and project.edition_id:
            mapping = (
                db.query(DistrictZoneMapping)
                .filter(
                    DistrictZoneMapping.edition_id == project.edition_id,
                    DistrictZoneMapping.district_id == district_id,
                )
                .first()
            )
            if mapping and mapping.zone:
                zone_code = mapping.zone.code.strip().upper()

        if not zone_code:
            zone_code = cls.get_zone_code_for_institution(db, project.institution_id, edition_id=project.edition_id)

        prefix = f"26-PTC-{zone_code}-"
        edition_id = project.edition_id

        # Retain in-process thread lock for SQLite in-memory test compatibility
        with _id_generation_lock:
            # 1. PostgreSQL transaction-level lock or dialect check
            is_postgres = False
            try:
                if db.bind and db.bind.dialect.name == "postgresql":
                    is_postgres = True
            except Exception:
                pass

            # 2. Atomic sequence retrieval with row-level locking
            seq_record = None
            try:
                seq_q = (
                    db.query(ProjectIdSequence)
                    .filter(
                        ProjectIdSequence.edition_id == edition_id,
                        ProjectIdSequence.zone_code == zone_code,
                    )
                )
                if is_postgres:
                    seq_q = seq_q.with_for_update()
                seq_record = seq_q.first()

                if not seq_record:
                    # Safe simultaneous sequence initialization across concurrent workers
                    try:
                        with db.begin_nested():
                            new_seq = ProjectIdSequence(
                                edition_id=edition_id,
                                zone_code=zone_code,
                                last_sequence=0,
                            )
                            db.add(new_seq)
                            db.flush()
                            seq_record = new_seq
                    except IntegrityError:
                        # Another worker inserted the initial record simultaneously
                        seq_q = (
                            db.query(ProjectIdSequence)
                            .filter(
                                ProjectIdSequence.edition_id == edition_id,
                                ProjectIdSequence.zone_code == zone_code,
                            )
                        )
                        if is_postgres:
                            seq_q = seq_q.with_for_update()
                        seq_record = seq_q.first()
            except Exception:
                # Fallback if ProjectIdSequence table is not migrated yet in early bootstrap
                seq_record = None

            # 3. Compute baseline sequence from existing projects if sequence is new/behind
            max_existing_seq = 0
            query = (
                db.query(Project.permanent_project_id)
                .filter(
                    Project.edition_id == edition_id,
                    Project.permanent_project_id.like(f"{prefix}%"),
                )
            )
            if is_postgres:
                try:
                    query = query.with_for_update()
                except Exception:
                    pass

            pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
            for (pid,) in query.all():
                if pid:
                    match = pattern.match(pid)
                    if match:
                        num = int(match.group(1))
                        if num > max_existing_seq:
                            max_existing_seq = num

            if seq_record:
                if seq_record.last_sequence < max_existing_seq:
                    seq_record.last_sequence = max_existing_seq
                seq_record.last_sequence += 1
                allocated_seq = seq_record.last_sequence
                db.flush()
            else:
                allocated_seq = max_existing_seq + 1

            candidate_id = f"{prefix}{allocated_seq:03d}"

            # 4. Anti-collision verification against uncommitted collisions
            while db.query(Project.id).filter(Project.permanent_project_id == candidate_id).first() is not None:
                allocated_seq += 1
                candidate_id = f"{prefix}{allocated_seq:03d}"
                if seq_record:
                    seq_record.last_sequence = allocated_seq
                    db.flush()

            return candidate_id

    @staticmethod
    def generate_project_qr_code(
        permanent_project_id: str,
        base_url: str = ""
    ) -> str:
        """
        Generates QR code linking to public verification page.
        Saves PNG in uploads/public/qr_codes/{permanent_project_id}.png.
        Returns the relative URL to the QR image.
        """
        upload_dir = os.path.join(os.getcwd(), "uploads", "public", "qr_codes")
        os.makedirs(upload_dir, exist_ok=True)

        target_url = f"{base_url.rstrip('/')}/projects/{permanent_project_id}" if base_url else f"/projects/{permanent_project_id}"

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(target_url)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        file_name = f"{permanent_project_id}.png"
        file_path = os.path.join(upload_dir, file_name)
        img.save(file_path)

        return f"/uploads/public/qr_codes/{file_name}"

    @staticmethod
    def generate_certificate_qr_code(
        certificate_number: str,
        base_url: str = ""
    ) -> str:
        """
        Generates QR code linking to public certificate verification page.
        Saves PNG in uploads/public/qr_codes/certificates/{certificate_number}.png.
        Returns the relative URL to the QR image.
        """
        upload_dir = os.path.join(os.getcwd(), "uploads", "public", "qr_codes", "certificates")
        os.makedirs(upload_dir, exist_ok=True)

        target_url = (
            f"{base_url.rstrip('/')}/verify-certificate/{certificate_number}"
            if base_url
            else f"/verify-certificate/{certificate_number}"
        )

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(target_url)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        file_name = f"{certificate_number}.png"
        file_path = os.path.join(upload_dir, file_name)
        img.save(file_path)

        return f"/uploads/public/qr_codes/certificates/{file_name}"
