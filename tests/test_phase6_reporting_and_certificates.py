import os
import io
import pytest
import openpyxl
from datetime import datetime, timezone, date
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import RoleEnum, create_access_token
from app.models.edition import Edition
from app.models.geography import Zone, District, DistrictZoneMapping
from app.models.institution import Institution, Department
from app.models.user import User
from app.models.project import Project, StudentMember, Mentor, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import EventAward
from app.models.certificate import Certificate, CertificateTypeEnum
from app.services.reporting_service import ReportingService
from app.services.certificate_service import CertificateService
from app.services.master_service import MasterService
from app.schemas.certificate import CertificateCreate, CertificateRevoke


@pytest.fixture
def phase6_setup(db_session: Session, seeded_data: dict):
    """
    Sets up two distinct editions, global institutions, global districts, global zones,
    and edition-specific DistrictZoneMappings to rigorously test cross-edition isolation
    and historical project geography snapshotting.
    """
    super_admin = db_session.query(User).filter_by(email="superadmin@polytechfest.in").first()
    admin_user = db_session.query(User).filter_by(email="admin@polytechfest.in").first()

    # 1. Active Edition 2026-27 (ed1) and Historical Edition 2025-26 (ed2)
    ed1 = db_session.query(Edition).filter_by(code="2026-27").first()
    if not ed1:
        ed1 = Edition(code="2026-27", name="Poly Techfest 2026–27", is_active=True)
        db_session.add(ed1)
        db_session.flush()
    ed1.is_active = True

    ed2 = db_session.query(Edition).filter_by(code="2025-26").first()
    if not ed2:
        ed2 = Edition(code="2025-26", name="Poly Techfest 2025–26", is_active=False)
        db_session.add(ed2)
        db_session.flush()
    ed2.is_active = False
    db_session.commit()

    # 2. Global Zones
    z_north = db_session.query(Zone).filter_by(code="Z-NORTH").first()
    if not z_north:
        z_north = Zone(code="Z-NORTH", name="Northern Engineering Zone")
        db_session.add(z_north)
    z_south = db_session.query(Zone).filter_by(code="Z-SOUTH").first()
    if not z_south:
        z_south = Zone(code="Z-SOUTH", name="Southern Engineering Zone")
        db_session.add(z_south)
    db_session.flush()

    # 3. Global Districts
    d_alpha = db_session.query(District).filter_by(name="District Alpha").first()
    if not d_alpha:
        d_alpha = District(name="District Alpha")
        db_session.add(d_alpha)
    d_beta = db_session.query(District).filter_by(name="District Beta").first()
    if not d_beta:
        d_beta = District(name="District Beta")
        db_session.add(d_beta)
    db_session.flush()

    # 4. Edition Allocations:
    # In Edition 1: Alpha -> North, Beta -> South
    # In Edition 2 (Historical Re-zoning): Alpha -> South, Beta -> North
    db_session.query(DistrictZoneMapping).filter(
        DistrictZoneMapping.edition_id.in_([ed1.id, ed2.id]),
        DistrictZoneMapping.district_id.in_([d_alpha.id, d_beta.id]),
    ).delete(synchronize_session=False)

    m1_a = DistrictZoneMapping(edition_id=ed1.id, district_id=d_alpha.id, zone_id=z_north.id)
    m1_b = DistrictZoneMapping(edition_id=ed1.id, district_id=d_beta.id, zone_id=z_south.id)
    m2_a = DistrictZoneMapping(edition_id=ed2.id, district_id=d_alpha.id, zone_id=z_south.id)
    m2_b = DistrictZoneMapping(edition_id=ed2.id, district_id=d_beta.id, zone_id=z_north.id)
    db_session.add_all([m1_a, m1_b, m2_a, m2_b])
    db_session.flush()

    # 5. Global Institutions
    inst_1 = db_session.query(Institution).filter_by(code="GPT-P6-1").first()
    if not inst_1:
        inst_1 = Institution(name="Govt Poly Alpha", code="GPT-P6-1", district_id=d_alpha.id)
        db_session.add(inst_1)
        db_session.flush()
    dept_1 = db_session.query(Department).filter_by(institution_id=inst_1.id, code="CSE").first()
    if not dept_1:
        dept_1 = Department(institution_id=inst_1.id, name="Computer Engineering", code="CSE")
        db_session.add(dept_1)
        db_session.flush()

    # Principal for inst_1
    principal_user = db_session.query(User).filter_by(email="principal.p6@gptalpha.ac.in").first()
    if not principal_user:
        principal_user = User(
            edition_id=ed1.id,
            email="principal.p6@gptalpha.ac.in",
            full_name="Principal Alpha",
            role=RoleEnum.PRINCIPAL.value,
            password_hash=admin_user.password_hash,
            institution_id=inst_1.id,
            is_active=True,
        )
        db_session.add(principal_user)
        db_session.flush()

    # 6. Projects in Ed 1 and Ed 2 with historical district snapshot
    # Project 1 in Edition 1 (Alpha district -> mapped to North in Ed 1)
    p_ed1 = Project(
        edition_id=ed1.id,
        institution_id=inst_1.id,
        department_id=dept_1.id,
        hos_user_id=principal_user.id,
        district_id=d_alpha.id,  # Snapshot
        permanent_project_id="PTC26-ED1-PROJ-001",
        title="IoT Sensor Network Ed1",
        problem_statement="Problem Statement Ed1",
        proposed_solution="Solution Ed1",
        objectives="Objectives Ed1",
        abstract="Abstract Ed1",
        discipline="Computer Engineering",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(p_ed1)
    db_session.flush()

    # Project 2 in Edition 2 (Alpha district -> mapped to South in Ed 2)
    p_ed2 = Project(
        edition_id=ed2.id,
        institution_id=inst_1.id,
        department_id=dept_1.id,
        hos_user_id=principal_user.id,
        district_id=d_alpha.id,  # Snapshot
        permanent_project_id="PTC25-ED2-PROJ-002",
        title="Smart Solar Tracker Ed2",
        problem_statement="Problem Statement Ed2",
        proposed_solution="Solution Ed2",
        objectives="Objectives Ed2",
        abstract="Abstract Ed2",
        discipline="Computer Engineering",
        status=LifecycleStatusEnum.READY_FOR_EXHIBITION.value,
        prototype_built_milestone=True,
    )
    db_session.add(p_ed2)
    db_session.flush()

    # Events and Awards in both editions
    now = datetime.now(timezone.utc)
    ev_ed1 = Event(
        edition_id=ed1.id,
        zone_id=z_north.id,
        name="North Zone Championship Ed1",
        event_type=EventTypeEnum.ZONAL.value,
        event_date=date(2026, 11, 15),
        registration_opens_at=now,
        registration_closes_at=now,
    )
    ev_ed2 = Event(
        edition_id=ed2.id,
        zone_id=z_south.id,
        name="South Zone Championship Ed2",
        event_type=EventTypeEnum.ZONAL.value,
        event_date=date(2025, 11, 15),
        registration_opens_at=now,
        registration_closes_at=now,
    )
    db_session.add_all([ev_ed1, ev_ed2])
    db_session.flush()

    reg1 = EventRegistration(event_id=ev_ed1.id, project_id=p_ed1.id, registered_by_user_id=principal_user.id, is_qualified_for_state=True)
    reg2 = EventRegistration(event_id=ev_ed2.id, project_id=p_ed2.id, registered_by_user_id=principal_user.id, is_qualified_for_state=True)
    db_session.add_all([reg1, reg2])
    db_session.flush()

    award_ed1 = EventAward(
        event_id=ev_ed1.id,
        project_id=p_ed1.id,
        award_name="Best IoT Innovation 2026",
        award_category="Innovation",
        assigned_by_user_id=admin_user.id,
    )
    award_ed2 = EventAward(
        event_id=ev_ed2.id,
        project_id=p_ed2.id,
        award_name="Best Solar Design 2025",
        award_category="Design",
        assigned_by_user_id=admin_user.id,
    )
    db_session.add_all([award_ed1, award_ed2])
    db_session.commit()

    return {
        "ed1": ed1,
        "ed2": ed2,
        "z_north": z_north,
        "z_south": z_south,
        "d_alpha": d_alpha,
        "d_beta": d_beta,
        "inst_1": inst_1,
        "dept_1": dept_1,
        "principal_user": principal_user,
        "super_admin": super_admin,
        "admin_user": admin_user,
        "p_ed1": p_ed1,
        "p_ed2": p_ed2,
        "ev_ed1": ev_ed1,
        "ev_ed2": ev_ed2,
        "award_ed1": award_ed1,
        "award_ed2": award_ed2,
    }


def test_reporting_edition_isolation_and_cross_edition_leakage_prevention(client: TestClient, db_session: Session, phase6_setup: dict):
    """
    Verifies that Statewide and Institutional reports strictly isolate projects,
    events, and awards to the requested edition, preventing cross-edition leakage.
    """
    admin_user = phase6_setup["admin_user"]
    ed1 = phase6_setup["ed1"]
    ed2 = phase6_setup["ed2"]
    inst_1 = phase6_setup["inst_1"]

    # 1. Statewide report for Edition 1
    rep_ed1 = ReportingService.get_statewide_report(db_session, user=admin_user, edition_id=ed1.id)
    assert rep_ed1.edition_id == ed1.id
    assert rep_ed1.total_proposed_projects == 1
    assert rep_ed1.total_awards_conferred == 1

    # 2. Statewide report for Edition 2
    rep_ed2 = ReportingService.get_statewide_report(db_session, user=admin_user, edition_id=ed2.id)
    assert rep_ed2.edition_id == ed2.id
    assert rep_ed2.total_proposed_projects == 1
    assert rep_ed2.total_awards_conferred == 1

    # 3. Institutional report for inst_1 in Edition 1
    inst_rep_ed1 = ReportingService.get_institutional_report(db_session, user=admin_user, institution_id=inst_1.id, edition_id=ed1.id)
    assert inst_rep_ed1.edition_id == ed1.id
    assert inst_rep_ed1.total_projects_proposed == 1
    assert inst_rep_ed1.total_awards == 1
    # Resolved zone in Ed1 is Northern Zone
    assert inst_rep_ed1.zone_name == "Northern Engineering Zone"

    # 4. Institutional report for inst_1 in Edition 2
    inst_rep_ed2 = ReportingService.get_institutional_report(db_session, user=admin_user, institution_id=inst_1.id, edition_id=ed2.id)
    assert inst_rep_ed2.edition_id == ed2.id
    assert inst_rep_ed2.total_projects_proposed == 1
    assert inst_rep_ed2.total_awards == 1
    # Resolved zone in Ed2 is Southern Zone (re-zoned!)
    assert inst_rep_ed2.zone_name == "Southern Engineering Zone"


def test_zonal_report_historical_geography_and_rezoning(client: TestClient, db_session: Session, phase6_setup: dict):
    """
    Verifies that Zonal reports map projects based on their historical district snapshot
    and the requested edition's DistrictZoneMapping.
    District Alpha was North in Ed1, but South in Ed2.
    """
    admin_user = phase6_setup["admin_user"]
    ed1 = phase6_setup["ed1"]
    ed2 = phase6_setup["ed2"]
    z_north = phase6_setup["z_north"]
    z_south = phase6_setup["z_south"]

    # In Edition 1: Project 1 (District Alpha) belongs to North Zone
    zonal_rep_north_ed1 = ReportingService.get_zonal_report(db_session, user=admin_user, zone_id=z_north.id, edition_id=ed1.id)
    assert zonal_rep_north_ed1.total_projects == 1
    assert zonal_rep_north_ed1.zonal_registrations == 1

    zonal_rep_south_ed1 = ReportingService.get_zonal_report(db_session, user=admin_user, zone_id=z_south.id, edition_id=ed1.id)
    assert zonal_rep_south_ed1.total_projects == 0
    assert zonal_rep_south_ed1.zonal_registrations == 0

    # In Edition 2: Project 2 (District Alpha) belongs to South Zone
    zonal_rep_north_ed2 = ReportingService.get_zonal_report(db_session, user=admin_user, zone_id=z_north.id, edition_id=ed2.id)
    assert zonal_rep_north_ed2.total_projects == 0

    zonal_rep_south_ed2 = ReportingService.get_zonal_report(db_session, user=admin_user, zone_id=z_south.id, edition_id=ed2.id)
    assert zonal_rep_south_ed2.total_projects == 1
    assert zonal_rep_south_ed2.zonal_registrations == 1


def test_reporting_export_excel_and_pdf_endpoints(client: TestClient, phase6_setup: dict):
    """
    Verifies that Excel and PDF reporting export endpoints generate valid binary outputs
    without runtime schema or query errors.
    """
    admin_user = phase6_setup["admin_user"]
    ed1 = phase6_setup["ed1"]
    z_north = phase6_setup["z_north"]
    inst_1 = phase6_setup["inst_1"]

    token = create_access_token(data={"sub": str(admin_user.id), "role": admin_user.role})
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Statewide Excel Export
    res = client.get(f"/api/reports/export/excel/statewide?edition_id={ed1.id}", headers=headers)
    assert res.status_code == 200
    assert "spreadsheetml" in res.headers["content-type"]
    wb = openpyxl.load_workbook(io.BytesIO(res.content))
    assert wb is not None

    # 2. Zonal Performance Excel Export
    res_z = client.get(f"/api/reports/export/excel/zonal/{z_north.id}?edition_id={ed1.id}", headers=headers)
    assert res_z.status_code == 200
    assert "spreadsheetml" in res_z.headers["content-type"]

    # 3. Institutional Report Excel Export
    res_i = client.get(f"/api/reports/export/excel/institutional/{inst_1.id}?edition_id={ed1.id}", headers=headers)
    assert res_i.status_code == 200
    assert "spreadsheetml" in res_z.headers["content-type"]

    # 4. Statewide PDF Export
    res_pdf = client.get(f"/api/reports/export/pdf/statewide?edition_id={ed1.id}", headers=headers)
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF")


def test_certificate_historical_geography_resolution(db_session: Session, phase6_setup: dict):
    """
    Verifies that CertificateService.get_certificate_geography uses Project.district_id
    and DistrictZoneMapping(project.edition_id, project.district_id), and does not rewrite
    historical geography even if the institution's current district changes.
    """
    p_ed1 = phase6_setup["p_ed1"]
    p_ed2 = phase6_setup["p_ed2"]
    inst_1 = phase6_setup["inst_1"]
    d_beta = phase6_setup["d_beta"]

    # In Ed 1: Project 1 has district_id = d_alpha, mapped to North Zone
    geo1 = CertificateService.get_certificate_geography(db_session, p_ed1)
    assert geo1["district_name"] == "District Alpha"
    assert geo1["zone_name"] == "Northern Engineering Zone"
    assert geo1["zone_code"] == "Z-NORTH"

    # In Ed 2: Project 2 has district_id = d_alpha, mapped to South Zone
    geo2 = CertificateService.get_certificate_geography(db_session, p_ed2)
    assert geo2["district_name"] == "District Alpha"
    assert geo2["zone_name"] == "Southern Engineering Zone"
    assert geo2["zone_code"] == "Z-SOUTH"

    # Now change inst_1's current district to District Beta
    old_inst_district = inst_1.district_id
    inst_1.district_id = d_beta.id
    db_session.commit()

    # The historical project certificate geography MUST NOT CHANGE
    geo1_after = CertificateService.get_certificate_geography(db_session, p_ed1)
    assert geo1_after["district_name"] == "District Alpha"
    assert geo1_after["zone_name"] == "Northern Engineering Zone"

    # Revert back
    inst_1.district_id = old_inst_district
    db_session.commit()


def test_certificate_issuance_and_missing_mapping_guard(db_session: Session, phase6_setup: dict):
    """
    Verifies certificate issuance:
    1. Blocks ZONAL_WINNER certificate if project has unmapped district in edition.
    2. Issues certificate successfully when geography is intact.
    3. Blocks duplicate certificate issuance.
    """
    admin_user = phase6_setup["admin_user"]
    p_ed1 = phase6_setup["p_ed1"]
    ed1 = phase6_setup["ed1"]

    # 1. Unmap district for ed1 temporarily
    mapping = db_session.query(DistrictZoneMapping).filter_by(edition_id=ed1.id, district_id=p_ed1.district_id).first()
    old_zone_id = mapping.zone_id
    db_session.delete(mapping)
    db_session.commit()

    # Issuing ZONAL_WINNER must be blocked because zone mapping is missing
    payload_zonal = CertificateCreate(
        project_id=p_ed1.id,
        recipient_type="STUDENT",
        recipient_name="John Doe",
        certificate_type="ZONAL_WINNER",
    )
    with pytest.raises(Exception) as excinfo:
        CertificateService.issue_certificate(db_session, payload_zonal, actor_user=admin_user)
    assert "no valid zonal allocation" in str(excinfo.value.detail).lower()

    # Restore mapping
    restored = DistrictZoneMapping(edition_id=ed1.id, district_id=p_ed1.district_id, zone_id=old_zone_id)
    db_session.add(restored)
    db_session.commit()

    # 2. Issue valid certificate
    cert = CertificateService.issue_certificate(db_session, payload_zonal, actor_user=admin_user)
    assert cert.certificate_number.startswith("PTC26-ZNWIN-")
    assert cert.recipient_name == "John Doe"

    # 3. Duplicate issuance attempt must be blocked
    with pytest.raises(Exception) as excinfo_dup:
        CertificateService.issue_certificate(db_session, payload_zonal, actor_user=admin_user)
    assert "already issued" in str(excinfo_dup.value.detail).lower()


def test_certificate_public_verify_and_html_view(client: TestClient, db_session: Session, phase6_setup: dict):
    """
    Verifies that public certificate verification and HTML certificate rendering
    surface the historical project geography without exposing confidential PII.
    """
    admin_user = phase6_setup["admin_user"]
    p_ed1 = phase6_setup["p_ed1"]

    payload = CertificateCreate(
        project_id=p_ed1.id,
        recipient_type="STUDENT",
        recipient_name="Bob Smith",
        certificate_type="PARTICIPATION",
        citation="Outstanding dedication to renewable energy prototyping.",
    )
    cert = CertificateService.issue_certificate(db_session, payload, actor_user=admin_user)

    # 1. Public JSON Verification endpoint
    res = client.get(f"/api/certificates/verify/{cert.certificate_number}")
    assert res.status_code == 200
    data = res.json()
    assert data["is_valid"] is True
    assert data["status"] == "VERIFIED"
    assert data["recipient_name"] == "Bob Smith"
    assert data["district_name"] == "District Alpha"
    assert data["zone_name"] == "Northern Engineering Zone"
    assert data["zone_code"] == "Z-NORTH"

    # 2. Printable Certificate HTML view
    res_view = client.get(f"/certificates/{cert.certificate_number}/view")
    assert res_view.status_code == 200
    assert "District Alpha" in res_view.text
    assert "Northern Engineering Zone" in res_view.text
    assert cert.certificate_number in res_view.text


def test_certificate_revocation_lifecycle(client: TestClient, db_session: Session, phase6_setup: dict):
    """
    Verifies certificate revocation records audit trails, sets is_revoked,
    and displays revocation status in verification endpoints.
    """
    admin_user = phase6_setup["admin_user"]
    super_admin = phase6_setup["super_admin"]
    p_ed1 = phase6_setup["p_ed1"]

    payload = CertificateCreate(
        project_id=p_ed1.id,
        recipient_type="MENTOR",
        recipient_name="Prof. Sharma",
        certificate_type="MERIT",
    )
    cert = CertificateService.issue_certificate(db_session, payload, actor_user=admin_user)

    # Revoke
    revoke_payload = CertificateRevoke(reason="Issued with incorrect category designation")
    revoked = CertificateService.revoke_certificate(db_session, cert.id, revoke_payload, actor_user=super_admin)
    assert revoked.is_revoked is True
    assert revoked.revoked_reason == "Issued with incorrect category designation"

    # Public verify response indicates REVOKED
    ver = CertificateService.verify_certificate_public(db_session, cert.certificate_number)
    assert ver.is_valid is False
    assert ver.status == "REVOKED"
    assert "incorrect category designation" in ver.revocation_details
