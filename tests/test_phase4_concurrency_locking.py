import os
import tempfile
import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi import HTTPException

from app.core.database import Base
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.project import Project, LifecycleStatusEnum
from app.models.user import User
from app.services.master_service import MasterService


@pytest.fixture(scope="function")
def file_db():
    """Creates a temporary file-based SQLite database with a short timeout to test real multi-connection concurrency."""
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_concurrency.db")
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"timeout": 0.5})
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    
    yield SessionFactory
    
    engine.dispose()
    try:
        os.remove(db_path)
        os.rmdir(temp_dir)
    except Exception:
        pass


def test_allocation_vs_edition_archival_concurrency(file_db):
    """
    1. Allocation versus edition archival:
    When Session 1 begins an allocation mutation by acquiring the edition lock via BEGIN IMMEDIATE,
    concurrent Session 2 attempting to archive the same edition is blocked by SQLite's write lock.
    """
    s_init = file_db()
    edition = Edition(code="ED-LOCK-1", name="Locking Test Edition 1", is_active=True)
    s_init.add(edition)
    s_init.flush()

    zone = Zone(edition_id=edition.id, code="Z-L1", name="Lock Zone 1")
    district = District(zone_id=1, name="Lock District 1", state="AP")
    s_init.add_all([zone, district])
    s_init.commit()
    ed_id = edition.id
    z_id = zone.id
    d_id = district.id
    s_init.close()

    s1 = file_db()
    s2 = file_db()

    try:
        # Session 1 acquires edition lock via BEGIN IMMEDIATE
        locked_edition = MasterService._acquire_edition_lock(s1, ed_id)
        MasterService._check_edition_not_archived(locked_edition)
        assert locked_edition.id == ed_id

        # Session 2 tries to archive the edition while Session 1 holds the write lock
        with pytest.raises(Exception) as exc_info:
            MasterService.archive_edition(s2, ed_id)
        
        # Verify SQLite blocked the concurrent write
        err_msg = str(exc_info.value).lower()
        assert "locked" in err_msg or "busy" in err_msg

        # Session 1 completes allocation successfully
        mapping = DistrictZoneMapping(edition_id=ed_id, district_id=d_id, zone_id=z_id)
        s1.add(mapping)
        s1.commit()

        # Verify mapping was created in database
        s_verify = file_db()
        m = s_verify.query(DistrictZoneMapping).filter_by(edition_id=ed_id, district_id=d_id).first()
        assert m is not None
        assert m.zone_id == z_id
        s_verify.close()

    finally:
        s1.rollback()
        s2.rollback()
        s1.close()
        s2.close()


def test_two_simultaneous_allocation_attempts_same_district(file_db):
    """
    2. Two simultaneous allocation attempts for the same district and edition:
    The first session acquires the write lock and writes; the second session either waits/blocks
    or, once the first commits, rejects the duplicate allocation cleanly.
    """
    s_init = file_db()
    edition = Edition(code="ED-SIMUL", name="Simultaneous Edition", is_active=True)
    s_init.add(edition)
    s_init.flush()

    zone_a = Zone(edition_id=edition.id, code="Z-SA", name="Zone Simultaneous A")
    zone_b = Zone(edition_id=edition.id, code="Z-SB", name="Zone Simultaneous B")
    district = District(zone_id=1, name="District Simultaneous", state="AP")
    s_init.add_all([zone_a, zone_b, district])
    s_init.commit()
    ed_id = edition.id
    za_id = zone_a.id
    zb_id = zone_b.id
    d_id = district.id
    s_init.close()

    s1 = file_db()
    s2 = file_db()

    try:
        # Session 1 allocates district -> Zone A
        m1 = MasterService.allocate_district_to_zone(s1, ed_id, d_id, za_id)
        assert m1.id is not None

        # Session 2 attempts to allocate the same district -> Zone B
        with pytest.raises(HTTPException) as exc:
            MasterService.allocate_district_to_zone(s2, ed_id, d_id, zb_id)
        assert exc.value.status_code == 400
        assert "already allocated" in exc.value.detail

    finally:
        s1.close()
        s2.close()


def test_two_simultaneous_allocation_copy_operations(file_db):
    """
    3. Two simultaneous allocation-copy operations:
    Deterministic locking order (sorted edition IDs) prevents deadlock.
    Once the first copy completes, the second copy rejects overwriting unless overwrite=True.
    """
    s_init = file_db()
    src_ed = Edition(code="ED-SRC-LOCK", name="Source Copy Lock", is_active=True)
    tgt_ed = Edition(code="ED-TGT-LOCK", name="Target Copy Lock", is_active=False)
    s_init.add_all([src_ed, tgt_ed])
    s_init.flush()

    z = Zone(edition_id=src_ed.id, code="Z-CPY", name="Copy Zone")
    d1 = District(zone_id=1, name="Copy Dist Lock 1", state="AP")
    d2 = District(zone_id=1, name="Copy Dist Lock 2", state="AP")
    s_init.add_all([z, d1, d2])
    s_init.flush()

    m1 = DistrictZoneMapping(edition_id=src_ed.id, district_id=d1.id, zone_id=z.id)
    m2 = DistrictZoneMapping(edition_id=src_ed.id, district_id=d2.id, zone_id=z.id)
    s_init.add_all([m1, m2])
    s_init.commit()
    src_id = src_ed.id
    tgt_id = tgt_ed.id
    s_init.close()

    s1 = file_db()
    s2 = file_db()

    try:
        # Session 1 copies allocations
        copied_1 = MasterService.copy_district_allocations(s1, src_id, tgt_id, overwrite=False)
        assert len(copied_1) == 2

        # Session 2 attempts concurrent copy to same target without overwrite -> rejected with conflict
        with pytest.raises(HTTPException) as exc:
            MasterService.copy_district_allocations(s2, src_id, tgt_id, overwrite=False)
        assert exc.value.status_code == 400
        assert "already has" in exc.value.detail

    finally:
        s1.close()
        s2.close()


def test_transaction_rollback_after_failed_allocation(file_db):
    """
    4. Transaction rollback after a failed allocation:
    If an allocation fails midway (e.g. invalid zone ID or duplicate constraint),
    the session rolls back and leaves no partial or orphaned records.
    """
    s_init = file_db()
    edition = Edition(code="ED-RB", name="Rollback Edition", is_active=True)
    s_init.add(edition)
    s_init.flush()

    zone = Zone(edition_id=edition.id, code="Z-RB", name="Rollback Zone")
    district = District(zone_id=1, name="Rollback District", state="AP")
    s_init.add_all([zone, district])
    s_init.commit()
    ed_id = edition.id
    d_id = district.id
    s_init.close()

    s = file_db()
    try:
        # Attempt allocation with non-existent zone ID
        with pytest.raises(HTTPException) as exc:
            MasterService.allocate_district_to_zone(s, ed_id, d_id, zone_id=999999)
        assert exc.value.status_code == 404

        # Verify no partial mapping exists
        s.rollback()
        count = s.query(DistrictZoneMapping).filter_by(edition_id=ed_id, district_id=d_id).count()
        assert count == 0

    finally:
        s.close()


def test_archived_target_edition_rejection(file_db):
    """
    5. Archived target edition rejection:
    Mutations and copy operations targeting an archived edition are strictly rejected.
    """
    s_init = file_db()
    archived_ed = Edition(
        code="ED-TGT-ARCH",
        name="Archived Target",
        is_active=False,
        archived_at=datetime.now(timezone.utc),
    )
    active_ed = Edition(code="ED-SRC-ACT", name="Active Source", is_active=True)
    s_init.add_all([archived_ed, active_ed])
    s_init.flush()

    zone = Zone(edition_id=active_ed.id, code="Z-TA", name="Target Arch Zone")
    district = District(zone_id=1, name="Target Arch Dist", state="AP")
    s_init.add_all([zone, district])
    s_init.flush()

    m = DistrictZoneMapping(edition_id=active_ed.id, district_id=district.id, zone_id=zone.id)
    s_init.add(m)
    s_init.commit()
    arch_id = archived_ed.id
    act_id = active_ed.id
    d_id = district.id
    z_id = zone.id
    s_init.close()

    s = file_db()
    try:
        # 1. Direct allocation mutation on archived edition rejected
        with pytest.raises(HTTPException) as exc1:
            MasterService.allocate_district_to_zone(s, arch_id, d_id, z_id)
        assert exc1.value.status_code == 400
        assert "archived edition" in exc1.value.detail.lower()

        # 2. Copy allocations targeting archived edition rejected
        with pytest.raises(HTTPException) as exc2:
            MasterService.copy_district_allocations(s, act_id, arch_id, overwrite=True)
        assert exc2.value.status_code == 400
        assert "archived edition" in exc2.value.detail.lower()

    finally:
        s.close()
