"""
Tests for HoS Project Proposal Wizard route resolution and access control.
Ensures /projects/create resolves to the HoS proposal creation form and is not
shadowed by the public /projects/{permanent_project_id} route.
"""
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.user import User


def test_projects_create_route_resolution_and_access(client: TestClient, seeded_data: dict):
    # 1. Unauthenticated request redirects to /login
    client.cookies.clear()
    res_unauth = client.get("/projects/create", follow_redirects=False)
    assert res_unauth.status_code == 302
    assert "/login" in res_unauth.headers.get("location", "")

    # 2. HoS authenticated user receives the project proposal wizard
    hos_user = seeded_data["hos_cs_1"]
    hos_token = create_access_token({"sub": str(hos_user.id), "role": hos_user.role, "email": hos_user.email})
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_hos = client.get("/projects/create")
    assert res_hos.status_code == 200
    assert "Formulate &amp; Propose Project Idea" in res_hos.text or "Formulate" in res_hos.text
    assert "project-form" in res_hos.text
    assert "Core Project Details" in res_hos.text

    # 3. Non-HoS authenticated user (e.g., Principal) is redirected to /dashboard
    prin_user = seeded_data["principal_1"]
    prin_token = create_access_token({"sub": str(prin_user.id), "role": prin_user.role, "email": prin_user.email})
    client.cookies.set(settings.COOKIE_NAME, prin_token)
    res_prin = client.get("/projects/create", follow_redirects=False)
    assert res_prin.status_code == 302
    assert "/dashboard" in res_prin.headers.get("location", "")


def test_draft_project_hidden_from_principal_dashboard_and_roster(client: TestClient, seeded_data: dict):
    """
    Verify that draft projects created by HoS are NOT visible to the Principal
    on /dashboard, /dashboard/projects, or via API until formally submitted.
    """
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token({"sub": str(hos.id), "role": hos.role, "email": hos.email})
    prin_token = create_access_token({"sub": str(principal.id), "role": principal.role, "email": principal.email})

    # 1. HoS creates a draft project
    payload = {
        "title": "Secret Unsubmitted Bill Board System",
        "discipline": "Computer Science & Engineering",
        "problem_statement": "Need automatic bill due date reminder notifications.",
        "proposed_solution": "Web application with alarm system and automated SMS alerts.",
        "objectives": "1. Build dashboard; 2. Dispatch notifications.",
        "abstract": "An innovative smart reminder system for utilities.",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Veerababu",
            "designation": "Lecturer",
            "department": "CME",
            "email": "veera@example.com",
            "phone": "09987612345",
        },
        "students": [
            {"full_name": "Student A", "enrollment_no": "24010-CM-101", "semester": "5TH SEM", "sequence_order": 1},
            {"full_name": "Student B", "enrollment_no": "24010-CM-102", "semester": "5TH SEM", "sequence_order": 2},
            {"full_name": "Student C", "enrollment_no": "24010-CM-103", "semester": "5TH SEM", "sequence_order": 3},
        ],
    }

    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_create = client.post("/api/projects", json=payload)
    assert res_create.status_code == 201
    proj_id = res_create.json()["id"]

    # 2. HoS can see the draft in their project list
    res_hos_list = client.get("/api/projects")
    assert res_hos_list.status_code == 200
    hos_proj_ids = [p["id"] for p in res_hos_list.json()]
    assert proj_id in hos_proj_ids

    # 3. Principal MUST NOT see the draft project in API list
    client.cookies.set(settings.COOKIE_NAME, prin_token)
    res_prin_list = client.get("/api/projects")
    assert res_prin_list.status_code == 200
    prin_proj_ids = [p["id"] for p in res_prin_list.json()]
    assert proj_id not in prin_proj_ids

    # 4. Principal MUST NOT see the draft project in the Projects Roster HTML UI
    res_prin_roster = client.get("/dashboard/projects")
    assert res_prin_roster.status_code == 200
    assert "Secret Unsubmitted Bill Board System" not in res_prin_roster.text

    # 5. Principal attempting to view the draft project detail is blocked with HTTP 403
    res_prin_detail = client.get(f"/api/projects/{proj_id}")
    assert res_prin_detail.status_code == 403
    assert "still in draft by HoS" in res_prin_detail.json()["detail"]

    # 6. Principal visiting HTML page for draft project is redirected to /dashboard
    res_prin_html_detail = client.get(f"/dashboard/projects/{proj_id}", follow_redirects=False)
    assert res_prin_html_detail.status_code == 302
    assert "/dashboard" in res_prin_html_detail.headers.get("location", "")

    # 7. When HoS submits the draft for review, Principal can now see it
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_sub = client.post(f"/api/projects/{proj_id}/submit")
    assert res_sub.status_code == 200
    assert res_sub.json()["status"] == "Under Review"

    client.cookies.set(settings.COOKIE_NAME, prin_token)
    res_prin_list_after = client.get("/api/projects")
    assert res_prin_list_after.status_code == 200
    prin_proj_ids_after = [p["id"] for p in res_prin_list_after.json()]
    assert proj_id in prin_proj_ids_after


def test_proposal_editing_lifecycle_draft_submitted_correction(client: TestClient, seeded_data: dict):
    """
    Verify complete proposal edit lifecycle:
    - Editable in Draft (PUT succeeds, Edit button in UI).
    - Locked upon submission to Principal (PUT returns 400, Edit button hidden).
    - Re-enabled when Returned for Correction (PUT succeeds, Modify button in banner and cards).
    - Re-locked upon resubmission (PUT returns 400).
    """
    hos = seeded_data["hos_cs_1"]
    principal = seeded_data["principal_1"]

    hos_token = create_access_token({"sub": str(hos.id), "role": hos.role, "email": hos.email})
    prin_token = create_access_token({"sub": str(principal.id), "role": principal.role, "email": principal.email})

    # Step 1: HoS creates Draft project
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    create_payload = {
        "title": "Initial Draft Title Project",
        "discipline": "Computer Science & Engineering",
        "problem_statement": "Initial problem statement that is definitely longer than twenty characters.",
        "proposed_solution": "Initial proposed technical solution that is also longer than twenty chars.",
        "objectives": "Initial objectives list.",
        "abstract": "Initial executive abstract with sufficient character count.",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Dr. Mentor",
            "designation": "Senior Lecturer",
            "department": "CME",
            "email": "mentor@example.com",
            "phone": "9998887770",
        },
        "students": [
            {"full_name": "Student 1", "enrollment_no": "24010-CM-001", "semester": "5TH SEM", "sequence_order": 1},
            {"full_name": "Student 2", "enrollment_no": "24010-CM-002", "semester": "5TH SEM", "sequence_order": 2},
            {"full_name": "Student 3", "enrollment_no": "24010-CM-003", "semester": "5TH SEM", "sequence_order": 3},
        ],
    }
    res_create = client.post("/api/projects", json=create_payload)
    assert res_create.status_code == 201
    proj_id = res_create.json()["id"]

    # Step 2: In Draft mode, HoS can edit proposal
    edit_payload = {
        "title": "Edited Draft Title Project",
        "abstract": "Updated executive abstract modified by HoS while in draft mode.",
        "problem_statement": "Updated problem statement with refined scope and requirements.",
        "proposed_solution": "Updated proposed solution including architecture improvements.",
        "objectives": "Updated key milestones.",
        "discipline": "Computer Science & Engineering",
        "mentor": {
            "full_name": "Dr. Mentor Updated",
            "designation": "Head Lecturer",
            "department": "CME",
            "email": "mentor_updated@example.com",
            "phone": "9998887771",
        },
        "students": [
            {"full_name": "Student 1 Updated", "enrollment_no": "24010-CM-001", "semester": "5TH SEM", "sequence_order": 1},
            {"full_name": "Student 2 Updated", "enrollment_no": "24010-CM-002", "semester": "5TH SEM", "sequence_order": 2},
            {"full_name": "Student 3 Updated", "enrollment_no": "24010-CM-003", "semester": "5TH SEM", "sequence_order": 3},
            {"full_name": "Student 4 Added", "enrollment_no": "24010-CM-004", "semester": "5TH SEM", "sequence_order": 4},
        ],
    }
    res_edit_draft = client.put(f"/api/projects/{proj_id}", json=edit_payload)
    assert res_edit_draft.status_code == 200
    assert res_edit_draft.json()["title"] == "Edited Draft Title Project"
    assert len(res_edit_draft.json()["students"]) == 4

    # Verify Edit button is present in HTML detail view
    res_html_draft = client.get(f"/dashboard/projects/{proj_id}")
    assert res_html_draft.status_code == 200
    assert "Edit Proposal" in res_html_draft.text
    assert '<div id="edit-project-modal"' in res_html_draft.text
    assert '<button type="submit" class="btn btn-primary" id="btn-save-project-edits"' in res_html_draft.text

    # Step 3: HoS submits project to Principal
    res_sub = client.post(f"/api/projects/{proj_id}/submit")
    assert res_sub.status_code == 200
    assert res_sub.json()["status"] == "Under Review"

    # Step 4: When Under Review, edits are strictly forbidden
    res_edit_locked = client.put(f"/api/projects/{proj_id}", json={"title": "Hacked Title While Under Review"})
    assert res_edit_locked.status_code == 400
    assert "cannot be edited" in res_edit_locked.json()["detail"]

    # Verify Edit button and modal DOM are NOT present in HTML detail view while Under Review
    res_html_submitted = client.get(f"/dashboard/projects/{proj_id}")
    assert res_html_submitted.status_code == 200
    assert "Edit Proposal" not in res_html_submitted.text
    assert '<div id="edit-project-modal"' not in res_html_submitted.text
    assert '<button type="submit" class="btn btn-primary" id="btn-save-project-edits"' not in res_html_submitted.text

    # Step 5: Principal returns project for correction
    client.cookies.set(settings.COOKIE_NAME, prin_token)
    res_review = client.post(
        f"/api/projects/{proj_id}/principal-review",
        json={"action": "RETURN_FOR_CORRECTION", "remarks": "Please refine the abstract and verify student roll numbers."},
    )
    assert res_review.status_code == 200
    assert res_review.json()["status"] == "Returned for Correction"

    # Step 6: When Returned for Correction, HoS sees Modify buttons and can edit again
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_html_returned = client.get(f"/dashboard/projects/{proj_id}")
    assert res_html_returned.status_code == 200
    assert "Returned for Correction by Institutional Principal" in res_html_returned.text
    assert "Please refine the abstract and verify student roll numbers." in res_html_returned.text
    assert "Modify Proposal Details &rarr;" in res_html_returned.text
    assert "Edit Proposal" in res_html_returned.text
    assert '<div id="edit-project-modal"' in res_html_returned.text
    assert '<button type="submit" class="btn btn-primary" id="btn-save-project-edits"' in res_html_returned.text

    # Step 7: HoS executes corrections via PUT
    correction_payload = {
        "title": "Refined Bill Board Proposal",
        "abstract": "This is the thoroughly revised and corrected executive abstract addressing principal remarks.",
        "problem_statement": "Refined problem statement clarifying due date management and user alert workflows.",
        "proposed_solution": "Refined solution architecture with reliable cloud scheduling and messaging integration.",
        "objectives": "Refined measurable targets for semester project delivery.",
        "discipline": "Computer Science & Engineering",
        "mentor": {
            "full_name": "Dr. Mentor Updated",
            "designation": "Head Lecturer",
            "department": "CME",
            "email": "mentor_updated@example.com",
            "phone": "9998887771",
        },
        "students": [
            {"full_name": "Student 1 Corrected", "enrollment_no": "24010-CM-001", "semester": "5TH SEM", "sequence_order": 1},
            {"full_name": "Student 2 Corrected", "enrollment_no": "24010-CM-002", "semester": "5TH SEM", "sequence_order": 2},
            {"full_name": "Student 3 Corrected", "enrollment_no": "24010-CM-003", "semester": "5TH SEM", "sequence_order": 3},
        ],
    }
    res_edit_corrected = client.put(f"/api/projects/{proj_id}", json=correction_payload)
    assert res_edit_corrected.status_code == 200
    assert res_edit_corrected.json()["title"] == "Refined Bill Board Proposal"
    assert "thoroughly revised and corrected" in res_edit_corrected.json()["abstract"]
    assert len(res_edit_corrected.json()["students"]) == 3

    # Step 8: HoS resubmits corrected proposal for review
    res_resubmit = client.post(f"/api/projects/{proj_id}/submit")
    assert res_resubmit.status_code == 200
    assert res_resubmit.json()["status"] == "Under Review"

    # Step 9: After resubmission, edits are once again locked
    res_edit_relocked = client.put(f"/api/projects/{proj_id}", json={"title": "Unauthorized Modification"})
    assert res_edit_relocked.status_code == 400
    assert "cannot be edited" in res_edit_relocked.json()["detail"]


def test_branch_dropdown_and_other_custom_name(client: TestClient, seeded_data: dict):
    """
    Verify that the branch selection is a dropdown with standard polytechnic options
    and an 'Other' option enabling custom branch text input on both create and edit views.
    """
    hos = seeded_data["hos_cs_1"]
    hos_token = create_access_token({"sub": str(hos.id), "role": hos.role, "email": hos.email})
    client.cookies.set(settings.COOKIE_NAME, hos_token)

    # 1. GET /projects/create has dropdown and other input
    res_create_page = client.get("/projects/create")
    assert res_create_page.status_code == 200
    assert '<select id="p-discipline-select"' in res_create_page.text
    assert 'value="Computer Science &amp; Engineering"' in res_create_page.text
    assert 'value="Other"' in res_create_page.text
    assert 'id="p-discipline-other"' in res_create_page.text

    # 2. HoS creates project with a custom branch name specified under Other
    custom_branch = "Ceramic & Glass Technology"
    payload = {
        "title": "Solar Powered Ceramic Kiln Controller",
        "discipline": custom_branch,
        "problem_statement": "Kiln temperature regulation causes high power consumption and inconsistent quality.",
        "proposed_solution": "Automated microcontroller-based temperature feedback loop with solar inverter.",
        "objectives": "1. Design solar-powered thermostat; 2. Calibrate ceramic heat curves.",
        "abstract": "Energy-efficient smart ceramic firing technology developed for state polytechnics.",
        "is_declaration_accepted": True,
        "mentor": {
            "full_name": "Prof. Ceramic Expert",
            "designation": "Senior Lecturer",
            "department": "Material Sciences",
            "email": "expert@poly.edu",
            "phone": "9876500000",
        },
        "students": [
            {"full_name": "Student A", "enrollment_no": "24010-CT-101", "semester": "5TH SEM", "sequence_order": 1},
            {"full_name": "Student B", "enrollment_no": "24010-CT-102", "semester": "5TH SEM", "sequence_order": 2},
            {"full_name": "Student C", "enrollment_no": "24010-CT-103", "semester": "5TH SEM", "sequence_order": 3},
        ],
    }

    res_post = client.post("/api/projects", json=payload)
    assert res_post.status_code == 201
    created_id = res_post.json()["id"]
    assert res_post.json()["discipline"] == custom_branch

    # 3. GET /dashboard/projects/{created_id} has edit modal with branch dropdown and other option
    res_detail_page = client.get(f"/dashboard/projects/{created_id}")
    assert res_detail_page.status_code == 200
    assert '<select id="edit-discipline-select"' in res_detail_page.text
    assert 'id="edit-discipline-other"' in res_detail_page.text
    assert ("Ceramic &amp; Glass Technology" in res_detail_page.text) or (custom_branch in res_detail_page.text)


def test_withdrawn_project_lifecycle_metrics_and_roster_isolation(client: TestClient, db_session: Session, seeded_data: dict):
    """
    Regression test verifying:
    1. Withdrawn projects NEVER appear under status_filter=Functional+Prototype+Built.
    2. Withdrawn projects appear strictly under status_filter=Withdrawn.
    3. Withdrawn projects are NOT counted in the 'Prototypes Built' dashboard KPI.
    4. Withdrawn projects do not display '✔ Prototype Built' in roster or detail views.
    5. Withdrawn projects are excluded from Validator 'Assigned Technical Evaluation Workload'.
    """
    from app.models.project import Project
    from app.models.validator import ProjectValidatorAssignment
    from app.services.project_service import ProjectService
    from app.services.validator_service import ValidatorService

    hos_user = seeded_data["hos_cs_1"]
    hos_token = create_access_token(data={"sub": str(hos_user.id), "role": hos_user.role, "email": hos_user.email})

    validator_user = seeded_data["validator_1"]
    val_token = create_access_token(data={"sub": str(validator_user.id), "role": validator_user.role, "email": validator_user.email})

    # Create active prototype project
    p_active = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos_user.id,
        permanent_project_id="26-PTC-BC-099",
        title="Active Solar Microgrid Prototype",
        problem_statement="Problem description text here for unit test.",
        proposed_solution="Solution description text here for unit test.",
        objectives="Objectives description text here for unit test.",
        abstract="Abstract description text here for unit test.",
        discipline="Computer Science & Engineering",
        status="Functional Prototype Built",
        prototype_built_milestone=True,
    )
    # Create withdrawn project
    p_withdrawn = Project(
        edition_id=seeded_data["edition"].id,
        institution_id=seeded_data["inst_1"].id,
        department_id=seeded_data["dept_cs_1"].id,
        hos_user_id=hos_user.id,
        permanent_project_id="26-PTC-BC-098",
        title="Withdrawn Experimental Project",
        problem_statement="Problem description text here for unit test.",
        proposed_solution="Solution description text here for unit test.",
        objectives="Objectives description text here for unit test.",
        abstract="Abstract description text here for unit test.",
        discipline="Computer Science & Engineering",
        status="Withdrawn",
        prototype_built_milestone=False,
    )
    db_session.add_all([p_active, p_withdrawn])
    db_session.flush()

    # Assign validator to withdrawn project (with assignment inactive)
    asg = ProjectValidatorAssignment(
        project_id=p_withdrawn.id,
        validator_user_id=validator_user.id,
        is_active=False,
    )
    db_session.add(asg)
    db_session.commit()

    # 1. HoS view with status_filter=Functional Prototype Built MUST NOT contain the withdrawn project
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_proto = client.get("/dashboard/projects?status_filter=Functional+Prototype+Built")
    assert res_proto.status_code == 200
    assert p_active.title in res_proto.text
    assert p_withdrawn.title not in res_proto.text

    # 2. HoS view with status_filter=Withdrawn MUST contain the withdrawn project
    res_withdrawn = client.get("/dashboard/projects?status_filter=Withdrawn")
    assert res_withdrawn.status_code == 200
    assert p_withdrawn.title in res_withdrawn.text
    assert p_active.title not in res_withdrawn.text
    assert '<span class="badge" style="font-weight: 700; color: #64748b; background: #f1f5f9; border: 1px solid #cbd5e1;">WITHDRAWN</span>' in res_withdrawn.text
    # Must NOT have '✔ Prototype Built' in the table row
    assert "✔ Prototype Built" not in res_withdrawn.text

    # 3. Check dropdown in roster page contains Withdrawn option
    res_roster = client.get("/dashboard/projects")
    assert res_roster.status_code == 200
    assert '<option value="Withdrawn"' in res_roster.text

    # 4. KPI Metrics must not count withdrawn projects in prototype_built_count
    metrics = ProjectService.get_dashboard_metrics(db_session, hos_user)
    assert metrics.prototype_built_count == 1

    # 5. Validator dashboard must exclude withdrawn projects from assigned workload
    client.cookies.set(settings.COOKIE_NAME, val_token)
    res_val_dash = client.get("/dashboard")
    assert res_val_dash.status_code == 200
    assert p_withdrawn.title not in res_val_dash.text
    val_projects = ValidatorService.list_assigned_projects_for_validator(db_session, validator_user)
    assert not any(p.status == "Withdrawn" for p in val_projects)

    # 6. Project detail page for Withdrawn project shows Withdrawn banner, not Prototype Built milestone alert
    client.cookies.set(settings.COOKIE_NAME, hos_token)
    res_detail = client.get(f"/dashboard/projects/{p_withdrawn.id}")
    assert res_detail.status_code == 200
    assert "Project Status: Withdrawn" in res_detail.text
    assert "Key Milestone Achieved: Functional Prototype Built" not in res_detail.text
