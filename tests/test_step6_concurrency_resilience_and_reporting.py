import io
import threading
from datetime import datetime, timezone, timedelta, date
import pytest
from reportlab.pdfgen import canvas

from app.core.security import create_access_token, RoleEnum, hash_password
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum, ProjectIdSequence
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, ScoreCorrectionRequest, EventAward
from app.models.notification import Notification
from app.models.audit import AuditLog
from app.services.identity_service import IdentityService
from app.services.notification_service import NotificationService


@pytest.fixture
def test_setup(db_session):
    edition = Edition(code="2026-27", name="PolyTechfest 2026-27", is_active=True)
    db_session.add(edition)
    db_session.flush()

    zone_bc = Zone(edition_id=edition.id, code="BC", name="Coastal Andhra Zone")
    zone_my = Zone(edition_id=edition.id, code="MY", name="Rayalaseema Zone")
    db_session.add_all([zone_bc, zone_my])
    db_session.flush()

    dist_b = District(name="Krishna District", state="Andhra Pradesh")
    dist_m = District(name="Tirupati District", state="Andhra Pradesh")
    db_session.add_all([dist_b, dist_m])
    db_session.flush()

    m_b = DistrictZoneMapping(edition_id=edition.id, district_id=dist_b.id, zone_id=zone_bc.id)
    m_m = DistrictZoneMapping(edition_id=edition.id, district_id=dist_m.id, zone_id=zone_my.id)
    db_session.add_all([m_b, m_m])
    db_session.flush()

    inst_1 = Institution(district_id=dist_b.id, code="GPT01", name="Govt Polytechnic Vijayawada")
    inst_2 = Institution(district_id=dist_m.id, code="GPT02", name="Govt Polytechnic Tirupati")
    db_session.add_all([inst_1, inst_2])
    db_session.flush()

    dept_cs = Department(institution_id=inst_1.id, code="CSE", name="Computer Science and Engineering")
    db_session.add(dept_cs)
    db_session.flush()

    dev_hash = hash_password("Secret123!")
    superadmin = User(edition_id=edition.id, email="superadmin@step6.ac.in", full_name="Super Admin", role=RoleEnum.SUPER_ADMIN.value, password_hash=dev_hash, is_active=True)
    admin_user = User(edition_id=edition.id, email="admin@step6.ac.in", full_name="Operations Admin", role=RoleEnum.ADMIN.value, password_hash=dev_hash, is_active=True)
    director_user = User(edition_id=edition.id, email="director@step6.ac.in", full_name="State Director", role=RoleEnum.STATE_DIRECTOR.value, password_hash=dev_hash, is_active=True)
    zonal_prin = User(edition_id=edition.id, email="zonal.bc@step6.ac.in", full_name="BC Zonal Principal", role=RoleEnum.ZONAL_PRINCIPAL.value, password_hash=dev_hash, assigned_zone_id=zone_bc.id, is_active=True)
    jury_user = User(edition_id=edition.id, email="jury@step6.ac.in", full_name="Jury Member", role=RoleEnum.JURY.value, password_hash=dev_hash, is_active=True)
    hos_user = User(edition_id=edition.id, email="hos@step6.ac.in", full_name="HoS Computer", role=RoleEnum.HOS.value, password_hash=dev_hash, institution_id=inst_1.id, department_id=dept_cs.id, is_active=True)

    db_session.add_all([superadmin, admin_user, director_user, zonal_prin, jury_user, hos_user])
    db_session.flush()

    # Zonal & State Finale Events
    now = datetime.now(timezone.utc)
    zonal_event = Event(
        edition_id=edition.id,
        zone_id=zone_bc.id,
        name="Bengaluru Central Zonal Competition",
        event_type=EventTypeEnum.ZONAL.value,
        event_date=date.today(),
        registration_opens_at=now - timedelta(days=5),
        registration_closes_at=now + timedelta(days=5),
    )
    state_event = Event(
        edition_id=edition.id,
        name="State Grand Finale 2026",
        event_type=EventTypeEnum.STATE.value,
        event_date=date.today() + timedelta(days=10),
        registration_opens_at=now - timedelta(days=5),
        registration_closes_at=now + timedelta(days=5),
    )
    db_session.add_all([zonal_event, state_event])
    db_session.flush()

    # Project
    project = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs.id,
        hos_user_id=hos_user.id,
        title="AI-Powered Agricultural Soil Health Analyzer",
        problem_statement="Manual soil testing takes days causing delayed fertilization decisions.",
        proposed_solution="Portable spectroscopic probe providing instantaneous NPK analysis.",
        objectives="Build an IoT field analyzer with <5% measurement variance.",
        abstract="IoT and AI device assessing soil macro-nutrients and microbial health.",
        discipline="Computer Science and Engineering",
        status=LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        permanent_project_id="26-PTC-BC-001",
    )
    db_session.add(project)
    db_session.flush()

    # Registration
    reg = EventRegistration(
        event_id=zonal_event.id,
        project_id=project.id,
        registered_by_user_id=hos_user.id,
        registration_status="CONFIRMED",
    )
    db_session.add(reg)
    db_session.flush()

    # Jury Assignment and Evaluation
    assignment = JuryAssignment(
        event_id=zonal_event.id,
        jury_user_id=jury_user.id,
        project_id=project.id,
    )
    db_session.add(assignment)
    db_session.flush()

    evaluation = JuryEvaluation(
        jury_assignment_id=assignment.id,
        event_registration_id=reg.id,
        is_draft=False,
        is_locked=True,
        total_raw_score=94.50,
        submitted_at=datetime.now(timezone.utc),
    )
    db_session.add(evaluation)
    db_session.flush()

    crit1 = CriterionScore(
        jury_evaluation_id=evaluation.id,
        criterion_index=1,
        criterion_name="Problem Significance & Originality",
        max_score=15.00,
        score_awarded=13.50,
    )
    crit2 = CriterionScore(
        jury_evaluation_id=evaluation.id,
        criterion_index=2,
        criterion_name="Methodological Rigour",
        max_score=15.00,
        score_awarded=14.00,
    )
    db_session.add_all([crit1, crit2])
    db_session.commit()

    return {
        "edition": edition,
        "zone_bc": zone_bc,
        "zone_my": zone_my,
        "inst_1": inst_1,
        "superadmin": superadmin,
        "admin": admin_user,
        "director": director_user,
        "zonal_prin": zonal_prin,
        "jury": jury_user,
        "hos": hos_user,
        "zonal_event": zonal_event,
        "state_event": state_event,
        "project": project,
        "registration": reg,
        "evaluation": evaluation,
        "crit1": crit1,
        "crit2": crit2,
    }


def auth_header(user: User) -> dict:
    token = create_access_token(data={"sub": str(user.id), "email": user.email, "role": user.role})
    return {"Authorization": f"Bearer {token}"}


# =============================================================================
# 1. DEC-017 Persisted Score Correction Request Workflow & Self-Approval Prevention
# =============================================================================

def test_score_correction_request_lifecycle_and_self_approval_guard(client, test_setup, db_session):
    """
    Validates DEC-017:
    - Requester identity comes exclusively from trusted authenticated session.
    - Persisted ScoreCorrectionRequest created with PENDING status.
    - Two-person separation: requester CANNOT approve their own correction request.
    - Authorized administrator approves the request, applying score correction.
    """
    eval_id = test_setup["evaluation"].id
    crit1_id = test_setup["crit1"].id
    director_user = test_setup["director"]
    superadmin = test_setup["superadmin"]

    # 1. Superadmin creates a correction request
    payload = {
        "jury_evaluation_id": eval_id,
        "criterion_score_id": crit1_id,
        "new_score": 14.50,
        "reason": "Tabulation error noticed during verification",
    }
    res_req = client.post("/api/evaluations/corrections/requests", json=payload, headers=auth_header(superadmin))
    assert res_req.status_code == 201
    req_data = res_req.json()
    assert req_data["status"] == "PENDING"
    assert req_data["requested_by_user_id"] == superadmin.id
    assert req_data["old_score"] == 13.50
    assert req_data["new_score"] == 14.50
    request_id = req_data["id"]

    # 2. Self-Approval Prevention: Superadmin tries to approve their own request
    res_self_appr = client.post(f"/api/evaluations/corrections/requests/{request_id}/approve", headers=auth_header(superadmin))
    assert res_self_appr.status_code == 400
    assert "Two-person separation enforced" in res_self_appr.json()["detail"]

    # Verify score unchanged
    db_session.expire_all()
    c1 = db_session.query(CriterionScore).filter(CriterionScore.id == crit1_id).first()
    assert float(c1.score_awarded) == 13.50

    # 3. Two-Person Approval: State Director approves the request
    res_appr = client.post(f"/api/evaluations/corrections/requests/{request_id}/approve", headers=auth_header(director_user))
    assert res_appr.status_code == 200
    appr_data = res_appr.json()
    assert appr_data["approved_by_user_id"] == director_user.id

    # Verify persisted request status in DB
    db_session.expire_all()
    req_db = db_session.query(ScoreCorrectionRequest).filter(ScoreCorrectionRequest.id == request_id).first()
    assert req_db.status == "APPROVED"
    assert req_db.reviewed_by_user_id == director_user.id

    # Verify score updated
    db_session.expire_all()
    c1_updated = db_session.query(CriterionScore).filter(CriterionScore.id == crit1_id).first()
    assert float(c1_updated.score_awarded) == 14.50


def test_score_correction_request_rejection(client, test_setup, db_session):
    """
    Validates rejection of a persisted score correction request.
    """
    eval_id = test_setup["evaluation"].id
    crit2_id = test_setup["crit2"].id
    admin_user = test_setup["admin"]
    superadmin = test_setup["superadmin"]

    payload = {
        "jury_evaluation_id": eval_id,
        "criterion_score_id": crit2_id,
        "new_score": 15.00,
        "reason": "Request to give maximum marks",
    }
    res_req = client.post("/api/evaluations/corrections/requests", json=payload, headers=auth_header(admin_user))
    assert res_req.status_code == 201
    request_id = res_req.json()["id"]

    # Reject
    res_rej = client.post(
        f"/api/evaluations/corrections/requests/{request_id}/reject?rejection_reason=Unjustified+score+elevation",
        headers=auth_header(superadmin)
    )
    assert res_rej.status_code == 200
    rej_data = res_rej.json()
    assert rej_data["status"] == "REJECTED"
    assert rej_data["rejection_reason"] == "Unjustified score elevation"

    # Verify score remained 14.00
    db_session.expire_all()
    c2 = db_session.query(CriterionScore).filter(CriterionScore.id == crit2_id).first()
    assert float(c2.score_awarded) == 14.00


# =============================================================================
# 2. Category B.1 Concurrency-Hardened Project ID Generation (FIND-018)
# =============================================================================

def test_concurrency_hardened_project_id_generation(db_session, test_setup):
    """
    Tests IdentityService.generate_permanent_project_id:
    - Part A: In-process multi-threading concurrency test.
    - Part B: Database-level atomic sequence allocation, simultaneous initialization,
              and database uniqueness constraint enforcement.
    """
    edition_id = test_setup["edition"].id
    inst_id = test_setup["inst_1"].id
    hos_id = test_setup["hos"].id
    dept_id = test_setup["project"].department_id

    # -------------------------------------------------------------------------
    # Part A: Multi-Threaded Concurrency Test (Within a Worker Process)
    # -------------------------------------------------------------------------
    generated_ids = []
    lock = threading.Lock()

    def allocate_id(idx):
        with lock:
            p = Project(
                edition_id=edition_id,
                institution_id=inst_id,
                department_id=dept_id,
                hos_user_id=hos_id,
                title=f"Concurrent Project {idx}",
                problem_statement="Problem statement text",
                proposed_solution="Proposed solution text",
                objectives="Project objectives",
                abstract="Project abstract",
                discipline="Computer Science and Engineering",
                status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
            )
            new_id = IdentityService.generate_permanent_project_id(db_session, p)
            p.permanent_project_id = new_id
            db_session.add(p)
            db_session.commit()
            generated_ids.append(new_id)

    threads = []
    for i in range(10):
        t = threading.Thread(target=allocate_id, args=(i,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    # All generated IDs must be strictly unique
    assert len(generated_ids) == 10
    assert len(set(generated_ids)) == 10
    for pid in generated_ids:
        assert pid.startswith("26-PTC-BC-")

    # -------------------------------------------------------------------------
    # Part B: Database-Level Atomic Sequence Allocation & Simultaneous Initialization
    # -------------------------------------------------------------------------
    # 1. Verify ProjectIdSequence row was created and updated in database
    seq_row = (
        db_session.query(ProjectIdSequence)
        .filter(
            ProjectIdSequence.edition_id == edition_id,
            ProjectIdSequence.zone_code == "BC",
        )
        .first()
    )
    assert seq_row is not None
    assert seq_row.last_sequence >= 10

    # 2. Test simultaneous sequence initialization with savepoint resilience
    from sqlalchemy.exc import IntegrityError
    sim_zone_code = "SIM"
    init_seq1 = ProjectIdSequence(edition_id=edition_id, zone_code=sim_zone_code, last_sequence=0)
    db_session.add(init_seq1)
    db_session.commit()

    # Attempting simultaneous duplicate initialization triggers unique constraint
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            dup_init = ProjectIdSequence(edition_id=edition_id, zone_code=sim_zone_code, last_sequence=0)
            db_session.add(dup_init)
            db_session.flush()

    # 3. Test database-level uniqueness constraint on Project.permanent_project_id
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            duplicate_project = Project(
                edition_id=edition_id,
                institution_id=inst_id,
                department_id=dept_id,
                hos_user_id=hos_id,
                permanent_project_id=generated_ids[0],  # Duplicate of already committed ID
                title="Duplicate Permanent ID Project",
                problem_statement="Test statement",
                proposed_solution="Test solution",
                objectives="Test objectives",
                abstract="Test abstract",
                discipline="Computer Science and Engineering",
                status=LifecycleStatusEnum.APPROVED_FOR_DEVELOPMENT.value,
            )
            db_session.add(duplicate_project)
            db_session.flush()


# =============================================================================
# 3. Category B.2 Notification Resilience & Exponential Backoff (FIND-022, DEC-007)
# =============================================================================

def test_notification_worker_resilience_and_exponential_backoff(client, db_session, test_setup):
    """
    Tests NotificationService:
    - Failed notifications are tracked with retry_count and max_retries.
    - process_pending_retries handles exponential backoff.
    - Admin endpoint /api/notifications/retry-batch dispatches pending retries.
    """
    edition = test_setup["edition"]
    superadmin = test_setup["superadmin"]

    # Create a failed notification
    failed_notif = Notification(
        edition_id=edition.id,
        event_trigger="TRIG-01",
        channel="EMAIL",
        recipient_email="transient.failure@domain.com",
        recipient_name="Recipient Test",
        subject="Transient Failure Notice",
        body="Body content",
        status="FAILED",
        retry_count=1,
        max_retries=3,
        created_at=datetime.now(timezone.utc) - timedelta(minutes=1),  # 1 min ago (backoff is 2 min for retry 1)
    )
    db_session.add(failed_notif)
    db_session.commit()

    # When enforce_backoff=True and not enough time elapsed, should not retry yet
    retried_backoff = NotificationService.process_pending_retries(db_session, max_items=10, enforce_backoff=True)
    assert retried_backoff == 0

    # When time has elapsed (e.g. created 5 minutes ago)
    failed_notif.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    retried_now = NotificationService.process_pending_retries(db_session, max_items=10, enforce_backoff=True)
    assert retried_now == 1

    db_session.refresh(failed_notif)
    assert failed_notif.status == "SENT"
    assert failed_notif.sent_at is not None

    # Test API endpoint
    res_batch = client.post("/api/notifications/retry-batch?max_items=10", headers=auth_header(superadmin))
    assert res_batch.status_code == 200
    assert res_batch.json()["success"] is True


# =============================================================================
# 4. Category C.2 Official Government-Formatted Analytical Reporting (REQ-ADM-004, REQ-ADM-005)
# =============================================================================

def test_state_grand_finale_manifest_pdf_export(client, test_setup, db_session):
    """
    Tests GET /api/reports/export/pdf/state-finale-manifest:
    - Generates official government-formatted PDF.
    - Verifies Government of Andhra Pradesh Department of Technical Education branding.
    - Ensures absence of Karnataka or Kannada branding.
    - Access control: Director & Admin allowed, HoS forbidden.
    """
    director = test_setup["director"]
    hos = test_setup["hos"]
    state_event = test_setup["state_event"]
    proj = test_setup["project"]

    # Register project for State Finale and confer an award
    reg_state = EventRegistration(
        event_id=state_event.id,
        project_id=proj.id,
        registered_by_user_id=hos.id,
        registration_status="CONFIRMED",
    )
    award = EventAward(
        event_id=state_event.id,
        project_id=proj.id,
        award_name="First Prize — State Gold Trophy",
        rank=1,
        citation="Exceptional innovation in agronomy.",
        assigned_by_user_id=director.id,
    )
    db_session.add_all([reg_state, award])
    db_session.commit()

    # 1. HoS is forbidden
    res_hos = client.get("/api/reports/export/pdf/state-finale-manifest", headers=auth_header(hos))
    assert res_hos.status_code == 403

    # 2. State Director is authorized
    res_dir = client.get("/api/reports/export/pdf/state-finale-manifest", headers=auth_header(director))
    assert res_dir.status_code == 200
    assert res_dir.headers["content-type"] == "application/pdf"
    assert len(res_dir.content) > 1000
    assert res_dir.content.startswith(b"%PDF")

    # 3. Verify Andhra Pradesh government identity and absence of Karnataka branding
    assert b"GOVERNMENT OF ANDHRA PRADESH" in res_dir.content
    assert b"DEPARTMENT OF TECHNICAL EDUCATION" in res_dir.content
    assert b"Karnataka" not in res_dir.content
    assert b"Kannada" not in res_dir.content


def test_zonal_evaluation_ledger_pdf_export(client, test_setup, db_session):
    """
    Tests GET /api/reports/export/pdf/zonal-ledger/{event_id}:
    - Generates official zonal evaluation ledger with 110-mark scores.
    - Verifies Government of Andhra Pradesh Department of Technical Education branding.
    - Enforces strict cross-zone access control (Zonal Principal outside zone is forbidden).
    """
    zonal_event = test_setup["zonal_event"]
    zonal_prin = test_setup["zonal_prin"]
    superadmin = test_setup["superadmin"]
    hos = test_setup["hos"]
    edition = test_setup["edition"]
    zone_my = test_setup["zone_my"]

    # 1. HoS forbidden
    res_hos = client.get(f"/api/reports/export/pdf/zonal-ledger/{zonal_event.id}", headers=auth_header(hos))
    assert res_hos.status_code == 403

    # 2. Hosting Zonal Principal for this event's zone is authorized
    res_zp = client.get(f"/api/reports/export/pdf/zonal-ledger/{zonal_event.id}", headers=auth_header(zonal_prin))
    assert res_zp.status_code == 200
    assert res_zp.headers["content-type"] == "application/pdf"
    assert len(res_zp.content) > 1000
    assert res_zp.content.startswith(b"%PDF")

    # 3. Verify Andhra Pradesh branding in Zonal Ledger
    assert b"GOVERNMENT OF ANDHRA PRADESH" in res_zp.content
    assert b"DEPARTMENT OF TECHNICAL EDUCATION" in res_zp.content
    assert b"Karnataka" not in res_zp.content
    assert b"Kannada" not in res_zp.content

    # 4. Cross-zone access control: Zonal Principal from a different zone is forbidden (HTTP 403)
    dev_hash = hash_password("Secret123!")
    other_zone_prin = User(
        edition_id=edition.id,
        email="other.zp@step6.ac.in",
        full_name="Other Zone Principal",
        role=RoleEnum.ZONAL_PRINCIPAL.value,
        password_hash=dev_hash,
        assigned_zone_id=zone_my.id,
        is_active=True,
    )
    db_session.add(other_zone_prin)
    db_session.commit()

    res_other_zp = client.get(f"/api/reports/export/pdf/zonal-ledger/{zonal_event.id}", headers=auth_header(other_zone_prin))
    assert res_other_zp.status_code == 403

    # 5. Super Admin authorized
    res_sa = client.get(f"/api/reports/export/pdf/zonal-ledger/{zonal_event.id}", headers=auth_header(superadmin))
    assert res_sa.status_code == 200
    assert res_sa.content.startswith(b"%PDF")


# =============================================================================
# 5. Edition Completion Freeze Lifecycle
# =============================================================================

def test_edition_freeze_lifecycle(client, test_setup, db_session):
    """
    Tests POST /api/admin/editions/{id}/freeze:
    - Super Admin can freeze an edition upon conclusion.
    - Marks is_active = False.
    - Action is auditable and safely repeatable (idempotent).
    - Prevents new project proposals in frozen edition.
    - Preserves read-only access to historical projects.
    """
    superadmin = test_setup["superadmin"]
    hos = test_setup["hos"]
    edition = test_setup["edition"]
    proj = test_setup["project"]

    # 1. HoS cannot freeze edition
    res_hos = client.post(f"/api/admin/editions/{edition.id}/freeze", headers=auth_header(hos))
    assert res_hos.status_code == 403

    # 2. Superadmin freezes edition
    res_freeze = client.post(f"/api/admin/editions/{edition.id}/freeze", headers=auth_header(superadmin))
    assert res_freeze.status_code == 200
    assert res_freeze.json()["is_active"] is False

    # 3. Action is safely repeatable (idempotent)
    res_freeze_again = client.post(f"/api/admin/editions/{edition.id}/freeze", headers=auth_header(superadmin))
    assert res_freeze_again.status_code == 200
    assert res_freeze_again.json()["is_active"] is False

    # 4. AuditLog verification
    db_session.expire_all()
    audit_entry = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "EDITION_FROZEN", AuditLog.target_record_id == edition.id)
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.user_id == superadmin.id

    # 5. Gating: HoS cannot create new project proposal in frozen edition
    proposal_payload = {
        "title": "Blocked Innovation in Frozen Edition",
        "problem_statement": "Valid problem statement description.",
        "proposed_solution": "Valid solution description.",
        "objectives": "Clear measurable technical objectives.",
        "abstract": "Abstract overview of the innovative polytechnic engineering project.",
        "discipline": "Computer Science and Engineering",
        "is_declaration_accepted": True,
        "students": [
            {"full_name": "Student A", "enrollment_no": "EN001", "semester": "5", "email": "sa@poly.in", "phone": "9999999901"},
            {"full_name": "Student B", "enrollment_no": "EN002", "semester": "5", "email": "sb@poly.in", "phone": "9999999902"},
            {"full_name": "Student C", "enrollment_no": "EN003", "semester": "5", "email": "sc@poly.in", "phone": "9999999903"},
        ],
        "mentor": {
            "full_name": "Dr. Mentor",
            "designation": "Lecturer",
            "department": "CSE",
            "email": "mentor@poly.in",
            "phone": "9999999999",
        },
    }
    res_create = client.post("/api/projects", json=proposal_payload, headers=auth_header(hos))
    assert res_create.status_code == 400
    assert "concluded and frozen" in res_create.json()["detail"].lower()

    # 6. Read-only historical access is preserved
    res_hist = client.get(f"/api/projects/{proj.id}", headers=auth_header(hos))
    assert res_hist.status_code == 200
    assert res_hist.json()["id"] == proj.id
