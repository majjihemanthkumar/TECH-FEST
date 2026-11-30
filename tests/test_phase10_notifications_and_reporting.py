import os
import io
import pytest
import openpyxl
from datetime import datetime, timezone, date, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, EventAward
from app.models.notification import Notification
from app.services.notification_service import NotificationService, EmailNotificationProvider, MockSmsNotificationProvider
from app.services.reporting_service import ReportingService
from app.services.export_excel_service import ExportExcelService, sanitize_val
from app.services.export_pdf_service import ExportPdfService


@pytest.fixture
def phase10_fixture(db_session: Session, seeded_data: dict):
    """Seed comprehensive dataset for Phase 10 Notifications, Reporting, and Exports."""
    edition = db_session.query(Edition).filter_by(code="2026-27").first()
    inst_1 = db_session.query(Institution).filter_by(code="GPT01").first()
    inst_2 = db_session.query(Institution).filter_by(code="GPT02").first()
    dept_cs_1 = db_session.query(Department).filter_by(institution_id=inst_1.id, code="CS").first()
    dept_me_1 = db_session.query(Department).filter_by(institution_id=inst_1.id, code="ME").first()
    hos_cs_1 = db_session.query(User).filter_by(email="hos.cs@gpt01.ac.in").first()
    principal_1 = db_session.query(User).filter_by(email="principal@gpt01.ac.in").first()
    admin_user = db_session.query(User).filter_by(email="admin@polytechfest.in").first()
    zonal_principal = db_session.query(User).filter_by(email="zonal.bc@polytechfest.in").first()
    jury_user = db_session.query(User).filter_by(email="jury.verma@polytechfest.in").first()

    principal_2 = User(
        edition_id=edition.id,
        email="principal@gpt02.ac.in",
        full_name="Principal GPT02",
        role=RoleEnum.PRINCIPAL.value,
        password_hash=admin_user.password_hash,
        institution_id=inst_2.id,
        is_active=True,
    )
    db_session.add(principal_2)
    db_session.flush()

    zone_bc = db_session.query(Zone).filter_by(code="BC").first()

    # 1. Project 1 - Functional Prototype Built & Registered
    p1 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_cs_1.id,
        hos_user_id=hos_cs_1.id,
        permanent_project_id="PTC26-BC-GPT01-CS-001",
        title="AI Crop Disease Detector",
        problem_statement="Crop diseases reduce agrarian yield by 35%",
        proposed_solution="Mobile edge AI computer vision model",
        objectives="Train lightweight YOLOv8 on potato blight",
        abstract="Field-deployable diagnostic tool for rural polytechnics.",
        discipline="Computer Science & Engineering",
        status=LifecycleStatusEnum.REGISTERED_FOR_ZONAL_EVENT.value,
        submitted_at=datetime.now(timezone.utc),
        principal_approved_at=datetime.now(timezone.utc),
    )
    db_session.add(p1)
    db_session.flush()

    m1 = Mentor(
        project_id=p1.id,
        full_name="Prof. Ramanathan",
        email="ramanathan@gpt01.ac.in",
        phone="9876543210",
        designation="Senior Lecturer",
    )
    db_session.add(m1)

    s1 = StudentMember(project_id=p1.id, full_name="Aarav Sharma", email="aarav@student.gpt01.ac.in", phone="9123456780", sequence_order=1)
    s2 = StudentMember(project_id=p1.id, full_name="Bhavana Rao", email="bhavana@student.gpt01.ac.in", phone="9123456781", sequence_order=2)
    s3 = StudentMember(project_id=p1.id, full_name="Chetan Kumar", email="chetan@student.gpt01.ac.in", phone="9123456782", sequence_order=3)
    db_session.add_all([s1, s2, s3])

    # 2. Project 2 - Returned for correction
    p2 = Project(
        edition_id=edition.id,
        institution_id=inst_1.id,
        department_id=dept_me_1.id,
        hos_user_id=hos_cs_1.id,
        permanent_project_id=None,
        title="=HYPERLINK('http://malicious.site','Click') Solar Tracker",  # Formula injection test case
        problem_statement="Static panels miss 28% sunlight",
        proposed_solution="Dual-axis automated tracking fixture",
        objectives="Build mechanical frame",
        abstract="Solar tracker with dual axis sensor.",
        discipline="Mechanical Engineering",
        status=LifecycleStatusEnum.RETURNED_FOR_CORRECTION.value,
        principal_remarks="Please expand mechanical specs.",
    )
    db_session.add(p2)
    db_session.flush()

    # 3. Zonal Event & Registration
    today = date.today()
    ev_zonal = Event(
        edition_id=edition.id,
        zone_id=zone_bc.id,
        name="Bengaluru Central Zonal Techfest 2026",
        event_type=EventTypeEnum.ZONAL.value,
        event_date=today + timedelta(days=10),
        registration_opens_at=datetime.now(timezone.utc) - timedelta(days=2),
        registration_closes_at=datetime.now(timezone.utc) + timedelta(days=5),
        required_jury_count=1,
        is_results_published=True,
        results_published_at=datetime.now(timezone.utc),
    )
    db_session.add(ev_zonal)
    db_session.flush()

    reg1 = EventRegistration(
        event_id=ev_zonal.id,
        project_id=p1.id,
        registered_by_user_id=hos_cs_1.id,
        declaration_confirmed=True,
        registration_status="CONFIRMED",
        is_checked_in=True,
        stall_number="STALL-01",
        final_aggregate_score=94.50,
        final_unrounded_score=94.500000,
        final_rank=1,
        is_qualified_for_state=True,
        award_title="Zonal 1st Place Excellence",
    )
    db_session.add(reg1)
    db_session.flush()

    # Jury assignment and evaluation
    j_assign = JuryAssignment(
        event_id=ev_zonal.id,
        project_id=p1.id,
        jury_user_id=jury_user.id,
        is_conflict_declared=False,
    )
    db_session.add(j_assign)
    db_session.flush()

    j_eval = JuryEvaluation(
        jury_assignment_id=j_assign.id,
        event_registration_id=reg1.id,
        total_raw_score=94.50,
        is_locked=True,
        is_draft=False,
    )
    db_session.add(j_eval)
    db_session.flush()

    c1 = CriterionScore(jury_evaluation_id=j_eval.id, criterion_index=1, criterion_name="Problem / Need Relevance", score_awarded=28.0, max_score=30.0)
    c2 = CriterionScore(jury_evaluation_id=j_eval.id, criterion_index=2, criterion_name="Innovation / Novelty", score_awarded=18.0, max_score=20.0)
    c4 = CriterionScore(jury_evaluation_id=j_eval.id, criterion_index=4, criterion_name="Prototype Functionality", score_awarded=14.0, max_score=15.0)
    db_session.add_all([c1, c2, c4])

    award = EventAward(
        event_id=ev_zonal.id,
        project_id=p1.id,
        award_name="Zonal 1st Place Excellence",
        award_category="WINNER",
        rank=1,
        citation="Exceptional innovation in rural agrarian tech",
        assigned_by_user_id=admin_user.id,
    )
    db_session.add(award)
    db_session.commit()

    return {
        "edition": edition,
        "inst_1": inst_1,
        "inst_2": inst_2,
        "p1": p1,
        "p2": p2,
        "hos_1": hos_cs_1,
        "principal_1": principal_1,
        "principal_2": principal_2,
        "admin_user": admin_user,
        "zonal_principal": zonal_principal,
        "jury_user": jury_user,
        "zone_bc": zone_bc,
        "event_zonal": ev_zonal,
        "reg1": reg1,
        "j_assign": j_assign,
        "award": award,
    }


# =============================================================================
# 1. NOTIFICATION SYSTEM TESTS (TRIG-01 to TRIG-10)
# =============================================================================

def test_notification_providers():
    """Verify Email and Mock SMS providers work in dev mode."""
    email_prov = EmailNotificationProvider()
    ok, err = email_prov.send("principal@gpt01.ac.in", "Test Subject", "Test Body Content")
    assert ok is True
    assert err is None

    # Invalid email check
    fail_ok, fail_err = email_prov.send("invalid-address", "Test", "Test")
    assert fail_ok is False
    assert "Invalid email" in fail_err

    # Mock SMS provider (DEC-07)
    sms_prov = MockSmsNotificationProvider()
    sms_ok, sms_msg = sms_prov.send("9876543210", "Test Subject", "Mock SMS Content")
    assert sms_ok is True
    assert sms_msg == "MOCK_SMS_LOGGED"


def test_notification_triggers_01_to_04(db_session: Session, phase10_fixture: dict):
    """Test TRIG-01 (proposal submitted), TRIG-02 (approved), TRIG-03 (returned), TRIG-04 (resubmitted)."""
    p1 = phase10_fixture["p1"]
    p2 = phase10_fixture["p2"]
    principal_1 = phase10_fixture["principal_1"]

    # TRIG-01: HoS submits proposal -> Principal receives
    n1 = NotificationService.trigger_01_proposal_submitted(db_session, p1)
    assert len(n1) == 1
    assert n1[0].event_trigger == "TRIG-01"
    assert n1[0].recipient_email == principal_1.email
    assert n1[0].status == "SENT"

    # TRIG-02: Principal approves -> HoS, Mentor, Students receive
    n2 = NotificationService.trigger_02_principal_approved(db_session, p1)
    assert len(n2) >= 3
    triggers = [n.event_trigger for n in n2]
    assert all(t == "TRIG-02" for t in triggers)
    emails = [n.recipient_email for n in n2 if n.recipient_email]
    assert "hos.cs@gpt01.ac.in" in emails
    assert "ramanathan@gpt01.ac.in" in emails
    assert "aarav@student.gpt01.ac.in" in emails

    # TRIG-03: Principal returns for correction -> HoS receives
    n3 = NotificationService.trigger_03_principal_returned(db_session, p2, "Revise objectives")
    assert len(n3) == 1
    assert n3[0].event_trigger == "TRIG-03"
    assert "Revise objectives" in n3[0].body

    # TRIG-04: HoS resubmits corrected project -> Principal receives
    n4 = NotificationService.trigger_04_proposal_resubmitted(db_session, p2)
    assert len(n4) == 1
    assert n4[0].event_trigger == "TRIG-04"
    assert n4[0].recipient_email == principal_1.email


def test_notification_triggers_05_to_10(db_session: Session, phase10_fixture: dict):
    """Test TRIG-05 to TRIG-10."""
    ev = phase10_fixture["event_zonal"]
    reg1 = phase10_fixture["reg1"]
    j_assign = phase10_fixture["j_assign"]

    # TRIG-05: Zonal window opened
    n5 = NotificationService.trigger_05_zonal_window_opened(db_session, ev)
    assert len(n5) >= 1
    assert any(n.event_trigger == "TRIG-05" for n in n5)

    # TRIG-06: Zonal registration submitted
    n6 = NotificationService.trigger_06_zonal_registered(db_session, reg1)
    assert len(n6) == 1
    assert n6[0].event_trigger == "TRIG-06"
    assert n6[0].status == "SENT"

    # TRIG-07: Jury assigned
    n7 = NotificationService.trigger_07_jury_assigned(db_session, j_assign)
    assert len(n7) == 1
    assert n7[0].event_trigger == "TRIG-07"
    assert n7[0].recipient_email == "jury.verma@polytechfest.in"

    # TRIG-08: State qualified
    n8 = NotificationService.trigger_08_state_qualified(db_session, reg1)
    assert len(n8) >= 2
    assert any(n.event_trigger == "TRIG-08" for n in n8)

    # TRIG-09: State registered
    n9 = NotificationService.trigger_09_state_registered(db_session, reg1)
    assert len(n9) >= 1
    assert any(n.event_trigger == "TRIG-09" for n in n9)

    # TRIG-10: Awards published
    n10 = NotificationService.trigger_10_awards_published(db_session, ev)
    assert len(n10) >= 1
    assert any(n.event_trigger == "TRIG-10" for n in n10)


def test_duplicate_prevention(db_session: Session, phase10_fixture: dict):
    """Ensure duplicate notifications for the same trigger, recipient and reference are suppressed."""
    p1 = phase10_fixture["p1"]
    principal_1 = phase10_fixture["principal_1"]

    n_first = NotificationService.create_and_send_notification(
        db=db_session,
        event_trigger="TRIG-01",
        recipient_email=principal_1.email,
        recipient_phone=None,
        recipient_name=principal_1.full_name,
        recipient_user_id=principal_1.id,
        subject="Duplicate Test",
        body="Body 1",
        reference_id=f"project:{p1.id}:dup_test",
        edition_id=p1.edition_id,
    )
    assert n_first.status == "SENT"

    # Re-dispatch identical notification
    n_second = NotificationService.create_and_send_notification(
        db=db_session,
        event_trigger="TRIG-01",
        recipient_email=principal_1.email,
        recipient_phone=None,
        recipient_name=principal_1.full_name,
        recipient_user_id=principal_1.id,
        subject="Duplicate Test",
        body="Body 1",
        reference_id=f"project:{p1.id}:dup_test",
        edition_id=p1.edition_id,
    )
    # Must return the existing record and not create another row
    assert n_second.id == n_first.id
    count = db_session.query(Notification).filter_by(reference_id=f"project:{p1.id}:dup_test").count()
    assert count == 1


def test_notification_retry_handling(db_session: Session):
    """Test manual and batch retries for failed notifications."""
    failed_notif = Notification(
        event_trigger="TRIG-01",
        recipient_email="retry.test@example.com",
        channel="EMAIL",
        subject="Retry Test",
        body="Retry Body",
        status="FAILED",
        retry_count=1,
        max_retries=3,
        error_message="Simulated network failure",
    )
    db_session.add(failed_notif)
    db_session.commit()

    # Retry notification
    success = NotificationService.retry_notification(db_session, failed_notif.id)
    assert success is True
    assert failed_notif.status == "SENT"
    assert failed_notif.error_message is None


# =============================================================================
# 2. ANALYTICAL REPORTING & SCOPING TESTS
# =============================================================================

def test_statewide_report_calculation_and_scoping(db_session: Session, phase10_fixture: dict):
    """Verify Statewide analytical reporting computations and role scoping."""
    admin_user = phase10_fixture["admin_user"]
    principal_1 = phase10_fixture["principal_1"]

    # Authorized admin access
    rep = ReportingService.get_statewide_report(db_session, admin_user)
    assert rep.total_proposed_projects >= 2
    assert rep.total_approved_projects >= 1
    assert rep.total_prototypes_completed >= 1
    assert rep.total_zonal_registrations >= 1
    assert rep.total_state_finalists >= 1
    assert rep.total_awards_conferred >= 1
    assert len(rep.zone_breakdown) >= 1

    # Unauthorized access by Principal (must raise 403 Forbidden)
    with pytest.raises(Exception) as excinfo:
        ReportingService.get_statewide_report(db_session, principal_1)
    assert "403" in str(excinfo.value)


def test_zonal_report_calculation_and_scoping(db_session: Session, phase10_fixture: dict):
    """Verify Zonal report metrics and strict zone isolation."""
    zonal_principal = phase10_fixture["zonal_principal"]
    zone_bc = phase10_fixture["zone_bc"]
    principal_1 = phase10_fixture["principal_1"]

    # Authorized Zonal Principal for own zone
    rep = ReportingService.get_zonal_report(db_session, zonal_principal, zone_bc.id)
    assert rep.zone_code == "BC"
    assert rep.total_projects >= 2
    assert rep.zonal_registrations >= 1
    assert rep.checked_in_participants >= 1
    assert rep.evaluation_completion_rate > 0.0
    assert len(rep.scoring_distribution) == 4

    # Unauthorized Principal access to Zonal report
    with pytest.raises(Exception):
        ReportingService.get_zonal_report(db_session, principal_1, zone_bc.id)


def test_institutional_report_calculation_and_scoping(db_session: Session, phase10_fixture: dict):
    """Verify Institutional report metrics and multi-tenant isolation."""
    principal_1 = phase10_fixture["principal_1"]
    principal_2 = phase10_fixture["principal_2"]
    inst_1 = phase10_fixture["inst_1"]

    # Principal 1 accessing own college
    rep1 = ReportingService.get_institutional_report(db_session, principal_1, inst_1.id)
    assert rep1.institution_name == inst_1.name
    assert rep1.total_projects_proposed >= 2
    assert rep1.total_approved_projects >= 1
    assert len(rep1.department_breakdown) >= 1

    # Cross-tenant breach attempt: Principal 2 trying to read College 1 report
    with pytest.raises(Exception) as excinfo:
        ReportingService.get_institutional_report(db_session, principal_2, inst_1.id)
    assert "403" in str(excinfo.value)


# =============================================================================
# 3. EXCEL & PDF EXPORTS TESTS
# =============================================================================

def test_excel_formula_injection_protection():
    """Verify cells starting with '=', '+', '-', '@' are sanitized with single quote."""
    assert sanitize_val("=SUM(A1:A10)") == "'=SUM(A1:A10)"
    assert sanitize_val("+12345") == "'+12345"
    assert sanitize_val("-50.0") == "'-50.0"
    assert sanitize_val("@mention") == "'@mention"
    assert sanitize_val("Normal String") == "Normal String"


def test_excel_exports_generation(db_session: Session, phase10_fixture: dict):
    """Test generating all Excel workbooks."""
    admin_user = phase10_fixture["admin_user"]
    ev = phase10_fixture["event_zonal"]
    inst_1 = phase10_fixture["inst_1"]
    zone_bc = phase10_fixture["zone_bc"]

    # 1. Jury scoring pad
    bio1 = ExportExcelService.export_jury_scoring_pads(db_session, ev.id, admin_user)
    wb1 = openpyxl.load_workbook(bio1)
    assert "Jury Scoring Pad" in wb1.sheetnames

    # 2. Participant master roster
    bio2 = ExportExcelService.export_participant_master_roster(db_session, ev.id, admin_user)
    wb2 = openpyxl.load_workbook(bio2)
    assert "Participant Master Roster" in wb2.sheetnames

    # 3. Ranked results
    bio3 = ExportExcelService.export_ranked_results(db_session, ev.id, admin_user)
    wb3 = openpyxl.load_workbook(bio3)
    assert "Ranked Results" in wb3.sheetnames

    # 4. Statewide summary
    bio4 = ExportExcelService.export_statewide_summary(db_session, admin_user)
    wb4 = openpyxl.load_workbook(bio4)
    assert "Executive Summary" in wb4.sheetnames
    assert "Zone Breakdown" in wb4.sheetnames

    # 5. Zonal performance
    bio5 = ExportExcelService.export_zonal_performance(db_session, admin_user, zone_bc.id)
    wb5 = openpyxl.load_workbook(bio5)
    assert "Zonal Summary" in wb5.sheetnames

    # 6. Institutional report
    bio6 = ExportExcelService.export_institutional_report(db_session, admin_user, inst_1.id)
    wb6 = openpyxl.load_workbook(bio6)
    assert "Institutional Summary" in wb6.sheetnames


def test_pdf_exports_generation(db_session: Session, phase10_fixture: dict):
    """Test generating administrative summary PDFs."""
    admin_user = phase10_fixture["admin_user"]
    inst_1 = phase10_fixture["inst_1"]
    zone_bc = phase10_fixture["zone_bc"]

    # Statewide PDF
    pdf1 = ExportPdfService.generate_statewide_summary_pdf(db_session, admin_user)
    assert pdf1.getvalue().startswith(b"%PDF")

    # Zonal PDF
    pdf2 = ExportPdfService.generate_zonal_performance_pdf(db_session, admin_user, zone_bc.id)
    assert pdf2.getvalue().startswith(b"%PDF")

    # Institutional PDF
    pdf3 = ExportPdfService.generate_institutional_summary_pdf(db_session, admin_user, inst_1.id)
    assert pdf3.getvalue().startswith(b"%PDF")


# =============================================================================
# 4. FASTAPI ENDPOINT TESTS & RBAC
# =============================================================================

def test_api_notification_and_report_endpoints(client: TestClient, phase10_fixture: dict):
    """Verify HTTP API endpoints for notifications and reports."""
    admin = phase10_fixture["admin_user"]
    principal_1 = phase10_fixture["principal_1"]
    inst_1 = phase10_fixture["inst_1"]

    admin_token = create_access_token(data={"sub": str(admin.id), "role": admin.role, "email": admin.email})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    p1_token = create_access_token(data={"sub": str(principal_1.id), "role": principal_1.role, "email": principal_1.email})
    p1_headers = {"Authorization": f"Bearer {p1_token}"}

    # 1. GET /api/notifications
    res = client.get("/api/notifications", headers=admin_headers)
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    # 2. GET /api/reports/statewide (Admin succeeds, Principal gets 403)
    res_st_admin = client.get("/api/reports/statewide", headers=admin_headers)
    assert res_st_admin.status_code == 200
    assert res_st_admin.json()["total_proposed_projects"] >= 1

    res_st_p1 = client.get("/api/reports/statewide", headers=p1_headers)
    assert res_st_p1.status_code == 403

    # 3. GET /api/reports/institutional/{id}
    res_inst = client.get(f"/api/reports/institutional/{inst_1.id}", headers=p1_headers)
    assert res_inst.status_code == 200
    assert res_inst.json()["institution_name"] == inst_1.name

    # 4. GET /api/reports/export/excel/statewide
    res_excel = client.get("/api/reports/export/excel/statewide", headers=admin_headers)
    assert res_excel.status_code == 200
    assert "application/vnd.openxmlformats" in res_excel.headers["content-type"]

    # 5. GET /api/reports/export/pdf/statewide
    res_pdf = client.get("/api/reports/export/pdf/statewide", headers=admin_headers)
    assert res_pdf.status_code == 200
    assert "application/pdf" in res_pdf.headers["content-type"]
