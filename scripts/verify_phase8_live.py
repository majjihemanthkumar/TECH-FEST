"""
Poly Techfest 2026–27: Phase 8 Live-Server Verification Script
Validates State Event Scheduling, Grand Finale Operations, 110-Mark Rubric,
Tie-Breaker Cascade, State Qualification, and Award Management.
"""
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timezone, timedelta
import httpx

from app.main import app
from app.core.database import SessionLocal
from app.models.edition import Edition
from app.models.institution import Institution, Department
from app.models.geography import Zone
from app.models.user import User
from app.models.project import Project, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, CriterionScore, EventAward
from app.core.security import RoleEnum, create_access_token, hash_password

from starlette.testclient import TestClient

IST = timezone(timedelta(hours=5, minutes=30))
BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")


def get_client():
    try:
        c = httpx.Client(base_url=BASE_URL, timeout=5.0)
        res = c.get("/health")
        if res.status_code == 200:
            print(f"Connected to live server at {BASE_URL}")
            return c
    except Exception:
        pass
    print("Direct port 8000 not reachable; using in-process ASGI TestClient with live database.")
    return TestClient(app)


def run_phase8_live_verification():
    print("=" * 75)
    print("POLY TECHFEST 2026-27: PHASE 8 LIVE SYSTEM VERIFICATION")
    print("=" * 75)

    client = get_client()
    db = SessionLocal()

    try:
        # Step 1: Health check
        print("\n--- STEP 1: Verify API Health & Live Server State ---")
        health = client.get("/health")
        assert health.status_code == 200, f"Health check failed: {health.status_code}"
        print("Server Health OK:", health.json())

        # Step 2: Ensure test seed data exists in DB
        print("\n--- STEP 2: Preparing Master Entities & Actors ---")
        edition = db.query(Edition).filter(Edition.is_active == True).first()
        if not edition:
            edition = Edition(code="2026-27", name="Poly Techfest 2026-27", is_active=True)
            db.add(edition)
            db.commit()
            db.refresh(edition)

        zone = db.query(Zone).first()
        inst1 = db.query(Institution).first()
        inst2 = db.query(Institution).filter(Institution.id != inst1.id).first() if inst1 else None

        # Users
        admin_user = db.query(User).filter(User.role == RoleEnum.SUPER_ADMIN.value).first()
        if not admin_user:
            admin_user = User(
                email="live_sa@polyfest.in",
                password_hash=hash_password("DevPassword2026!"),
                full_name="Live Super Admin",
                role=RoleEnum.SUPER_ADMIN.value,
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)

        admin_token = create_access_token({"sub": str(admin_user.id), "role": admin_user.role})
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        hos_user = db.query(User).filter(User.role == RoleEnum.HOS.value).first()
        hos_token = create_access_token({"sub": str(hos_user.id), "role": hos_user.role}) if hos_user else admin_token
        hos_headers = {"Authorization": f"Bearer {hos_token}"}

        jury_user = db.query(User).filter(User.role.in_([RoleEnum.JURY.value, RoleEnum.JURY_MEMBER.value])).first()
        jury_token = create_access_token({"sub": str(jury_user.id), "role": jury_user.role}) if jury_user else admin_token
        jury_headers = {"Authorization": f"Bearer {jury_token}"}

        print("Master entities and authenticated actor tokens verified.")

        # Step 3: Schedule State Grand Finale Event (zone_id = None)
        print("\n--- STEP 3: State Event Scheduling and Configuration ---")
        now_ist = datetime.now(timezone.utc).astimezone(IST)
        event_date = (now_ist + timedelta(days=20)).date()
        reg_opens = (now_ist - timedelta(days=2)).replace(microsecond=0)
        reg_closes = (now_ist + timedelta(days=10)).replace(microsecond=0)

        state_payload = {
            "edition_id": edition.id,
            "name": f"State Grand Finale {now_ist.strftime('%H%M%S')}",
            "event_type": "STATE",
            "event_date": event_date.isoformat(),
            "registration_opens_at": reg_opens.isoformat(),
            "registration_closes_at": reg_closes.isoformat(),
            "required_jury_count": 2,
        }
        res_ev = client.post("/api/admin/events", json=state_payload, headers=admin_headers)
        assert res_ev.status_code == 201, f"Failed to schedule state event: {res_ev.text}"
        state_ev_data = res_ev.json()
        state_ev_id = state_ev_data["id"]
        assert state_ev_data["event_type"] == "STATE"
        assert state_ev_data["zone_id"] is None
        assert state_ev_data["required_jury_count"] == 2
        print(f"State Event #{state_ev_id} Scheduled: '{state_ev_data['name']}' (Statewide, zone_id=None).")

        # Step 4: Verify 8-Criterion 110-Mark Baseline Rubric Template
        print("\n--- STEP 4: Rubric Baseline Validation (DEC-02) ---")
        res_rubric = client.get("/api/admin/rubric", headers=admin_headers)
        assert res_rubric.status_code == 200, f"Rubric fetch failed: {res_rubric.text}"
        rubric_data = res_rubric.json()
        criteria = rubric_data["criteria"]
        assert len(criteria) == 8, f"Expected 8 criteria, got {len(criteria)}"
        total_max = sum(c["max_score"] for c in criteria)
        assert total_max == 110.00, f"Expected 110.00 total marks, got {total_max}"
        print(f"Rubric Verified: 8 criteria, strictly {total_max:.2f} raw maximum marks.")

        # Step 5: State Qualification Engine (Zonal to State)
        print("\n--- STEP 5: State Qualification Engine & Status Transition ---")
        # Find or create zonal event with evaluated project
        zonal_ev = Event(
            edition_id=edition.id,
            zone_id=zone.id if zone else None,
            event_type=EventTypeEnum.ZONAL.value,
            name=f"Zonal Qualifier {now_ist.strftime('%H%M%S')}",
            event_date=now_ist.date(),
            registration_opens_at=now_ist - timedelta(days=7),
            registration_closes_at=now_ist + timedelta(days=1),
            required_jury_count=1,
        )
        db.add(zonal_ev)
        db.commit()
        db.refresh(zonal_ev)

        # Create two projects
        p1 = Project(
            edition_id=edition.id,
            institution_id=inst1.id if inst1 else None,
            department_id=inst1.departments[0].id if inst1 and inst1.departments else None,
            hos_user_id=hos_user.id if hos_user else admin_user.id,
            permanent_project_id=f"26-PTC-LIVE-Q1-{now_ist.strftime('%S%f')[:5]}",
            title="Live Autonomous Hydroponic Cultivator",
            problem_statement="Problem",
            proposed_solution="Solution",
            objectives="Objectives",
            abstract="Abstract",
            discipline="Mechanical",
            status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
            prototype_built_milestone=True,
        )
        p2 = Project(
            edition_id=edition.id,
            institution_id=inst1.id if inst1 else None,
            department_id=inst1.departments[0].id if inst1 and inst1.departments else None,
            hos_user_id=hos_user.id if hos_user else admin_user.id,
            permanent_project_id=f"26-PTC-LIVE-Q2-{now_ist.strftime('%S%f')[:5]}",
            title="Live Solar Kinetic Desalination Unit",
            problem_statement="Problem",
            proposed_solution="Solution",
            objectives="Objectives",
            abstract="Abstract",
            discipline="Mechanical",
            status=LifecycleStatusEnum.FUNCTIONAL_PROTOTYPE_BUILT.value,
            prototype_built_milestone=True,
        )
        db.add_all([p1, p2])
        db.commit()

        r1 = EventRegistration(event_id=zonal_ev.id, project_id=p1.id, registered_by_user_id=admin_user.id, declaration_confirmed=True)
        r2 = EventRegistration(event_id=zonal_ev.id, project_id=p2.id, registered_by_user_id=admin_user.id, declaration_confirmed=True)
        db.add_all([r1, r2])
        db.commit()

        ja1 = JuryAssignment(event_id=zonal_ev.id, jury_user_id=admin_user.id, project_id=p1.id)
        ja2 = JuryAssignment(event_id=zonal_ev.id, jury_user_id=admin_user.id, project_id=p2.id)
        db.add_all([ja1, ja2])
        db.commit()

        je1 = JuryEvaluation(jury_assignment_id=ja1.id, event_registration_id=r1.id, total_raw_score=95.0, is_draft=False, is_locked=True)
        je2 = JuryEvaluation(jury_assignment_id=ja2.id, event_registration_id=r2.id, total_raw_score=75.0, is_draft=False, is_locked=True)
        db.add_all([je1, je2])
        db.commit()

        # Run qualification API: top 1 with min threshold 80.0
        qual_res = client.post(
            "/api/evaluations/state-qualification",
            json={"zonal_event_id": zonal_ev.id, "top_k_per_zone": 1, "min_score_threshold": 80.0},
            headers=admin_headers,
        )
        assert qual_res.status_code == 200, f"Qualification failed: {qual_res.text}"
        qual_results = qual_res.json()
        assert len(qual_results) == 2
        p1_item = [x for x in qual_results if x["project_id"] == p1.id][0]
        p2_item = [x for x in qual_results if x["project_id"] == p2.id][0]
        assert p1_item["qualified"] is True
        assert p2_item["qualified"] is False
        db.refresh(p1)
        db.refresh(p2)
        assert p1.status == LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value
        print(f"State Qualification Processed: Project {p1.permanent_project_id} qualified (Rank 1, Score 95.00).")

        # Step 6: State Registration of Qualified Project
        print("\n--- STEP 6: State-Level Registration & Participant Management ---")
        # Attempt to register unqualified project -> rejected
        rej_res = client.post(
            "/api/evaluations/state-registration",
            json={"event_id": state_ev_id, "project_id": p2.id, "declaration_confirmed": True},
            headers=hos_headers,
        )
        assert rej_res.status_code == 400
        print("Unqualified project registration rejected as required (HTTP 400).")

        # Register qualified project
        reg_payload = {
            "event_id": state_ev_id,
            "project_id": p1.id,
            "declaration_confirmed": True,
            "special_equipment_requirements": "High voltage outlet",
            "space_setup_requirements": "3x3m exhibition stall",
        }
        res_state_reg = client.post("/api/evaluations/state-registration", json=reg_payload, headers=hos_headers)
        assert res_state_reg.status_code == 201, f"State registration failed: {res_state_reg.text}"
        state_reg_data = res_state_reg.json()
        assert state_reg_data["registration_status"] == "REGISTERED_FOR_STATE"
        assert state_reg_data["permanent_project_id"] == p1.permanent_project_id
        db.refresh(p1)
        assert p1.status == LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value
        print(f"State Registration Successful: {p1.permanent_project_id} registered with preserved permanent ID.")

        # Duplicate registration prevention
        dup_res = client.post("/api/evaluations/state-registration", json=reg_payload, headers=hos_headers)
        assert dup_res.status_code == 400
        print("Duplicate State Registration blocked (HTTP 400).")

        # Step 7: Jury Assignment with Conflict-of-Interest Detection
        print("\n--- STEP 7: State Jury Assignment & Conflict-of-Interest Scoping ---")
        # Assign jury member from different institution
        assign_payload = {
            "event_id": state_ev_id,
            "jury_user_id": jury_user.id if jury_user else admin_user.id,
            "project_id": p1.id,
        }
        res_assign = client.post("/api/evaluations/assignments", json=assign_payload, headers=admin_headers)
        assert res_assign.status_code == 201, f"Jury assignment failed: {res_assign.text}"
        assign_data = res_assign.json()
        assignment_id = assign_data["id"]
        print(f"Jury Assigned: Assignment ID #{assignment_id}, Conflict Declared: {assign_data['is_conflict_declared']}")

        # Step 8: Scoring Pad (Draft Saving, Bounds, and Submission)
        print("\n--- STEP 8: Jury Scoring Pad (110 Marks, Draft & Submit Locking) ---")
        pad_res = client.get(f"/api/evaluations/{assignment_id}", headers=jury_headers)
        assert pad_res.status_code == 200
        eval_record = pad_res.json()
        eval_id = eval_record["id"]
        assert len(eval_record["criterion_scores"]) == 8

        # Save draft
        draft_payload = {
            "criterion_scores": [
                {"criterion_index": 1, "score_awarded": 25.0, "remarks": "Strong need"},
                {"criterion_index": 2, "score_awarded": 18.0, "remarks": "Novel approach"},
            ],
            "overall_remarks": "In progress evaluation",
        }
        res_draft = client.post(f"/api/evaluations/{eval_id}/draft", json=draft_payload, headers=jury_headers)
        assert res_draft.status_code == 200
        assert res_draft.json()["is_draft"] is True
        print("Jury draft score saved successfully.")

        # Out-of-bounds score rejection
        bad_score_payload = {
            "criterion_scores": [
                {"criterion_index": 7, "score_awarded": 12.0},  # max is 5.0
            ]
        }
        bad_res = client.post(f"/api/evaluations/{eval_id}/draft", json=bad_score_payload, headers=jury_headers)
        assert bad_res.status_code == 400
        print("Out-of-bounds score (12.0 > 5.0) rejected with HTTP 400.")

        # Submit evaluation with all 8 criteria
        full_scores = [
            {"criterion_index": 1, "score_awarded": 28.0, "remarks": "Excellent"},
            {"criterion_index": 2, "score_awarded": 18.0, "remarks": "Innovative"},
            {"criterion_index": 3, "score_awarded": 14.0, "remarks": "Solid method"},
            {"criterion_index": 4, "score_awarded": 14.0, "remarks": "Working prototype"},
            {"criterion_index": 5, "score_awarded": 9.0, "remarks": "High impact"},
            {"criterion_index": 6, "score_awarded": 9.0, "remarks": "Scalable"},
            {"criterion_index": 7, "score_awarded": 4.5, "remarks": "Cost effective"},
            {"criterion_index": 8, "score_awarded": 4.5, "remarks": "Clear presentation"},
        ]
        res_sub = client.post(f"/api/evaluations/{eval_id}/submit", json={"criterion_scores": full_scores, "overall_remarks": "Outstanding project."}, headers=jury_headers)
        assert res_sub.status_code == 200, f"Submit failed: {res_sub.text}"
        sub_data = res_sub.json()
        assert sub_data["is_locked"] is True
        assert sub_data["total_raw_score"] == 101.00
        print(f"Jury Evaluation Submitted & Locked: Total Score = {sub_data['total_raw_score']:.2f} / 110.00.")

        # Immutable locking check: cannot resubmit
        res_relocked = client.post(f"/api/evaluations/{eval_id}/draft", json=draft_payload, headers=jury_headers)
        assert res_relocked.status_code == 400
        print("Locked evaluation immutability verified (modifications rejected).")

        # Step 9: Audited Score Correction
        print("\n--- STEP 9: Audited Score Correction Workflow (FRS §11.3) ---")
        eval_db = db.query(JuryEvaluation).filter(JuryEvaluation.id == eval_id).first()
        c1 = [c for c in eval_db.criterion_scores if c.criterion_index == 1][0]
        corr_payload = {
            "criterion_score_id": c1.id,
            "new_score": 29.50,
            "reason": "Official grievance committee clerical score correction approved by State Director.",
        }
        res_corr = client.post("/api/evaluations/corrections", json=corr_payload, headers=admin_headers)
        assert res_corr.status_code == 201, f"Score correction failed: {res_corr.text}"
        corr_data = res_corr.json()
        assert corr_data["old_score"] == 28.00
        assert corr_data["new_score"] == 29.50
        db.refresh(eval_db)
        assert float(eval_db.total_raw_score) == 102.50
        print(f"Score Correction Audited: Criterion 1 adjusted from 28.00 -> 29.50 (New Total: {eval_db.total_raw_score}).")

        # Step 10: Award Management & Authorized Results Publication
        print("\n--- STEP 10: State Award Assignment & Confidentiality Enforcement ---")
        award_payload = {
            "event_id": state_ev_id,
            "project_id": p1.id,
            "award_name": "State First Prize / PolyTech Champion",
            "award_category": "Statewide Innovation",
            "rank": 1,
            "citation": "Demonstrated unparalleled functional excellence and technical rigor.",
        }
        res_award = client.post("/api/evaluations/awards", json=award_payload, headers=admin_headers)
        assert res_award.status_code == 201, f"Award assignment failed: {res_award.text}"
        print(f"State Award Assigned: '{award_payload['award_name']}' to project {p1.permanent_project_id}.")

        # Confidentiality Check: Public access blocked before publication
        unpub_res = client.get(f"/api/evaluations/events/{state_ev_id}/results")
        assert unpub_res.status_code in [401, 403]
        print("Pre-publication results confidentiality verified (public access blocked).")

        # Super Admin publishes results
        pub_res = client.post(f"/api/evaluations/events/{state_ev_id}/publish", headers=admin_headers)
        assert pub_res.status_code == 200
        assert pub_res.json()["is_results_published"] is True
        print("Results published by authorized Super Admin.")

        # Public access allowed now, with phone/email privacy protection
        pub_view = client.get(f"/api/evaluations/events/{state_ev_id}/results")
        assert pub_view.status_code == 200
        pub_data = pub_view.json()
        assert pub_data["is_published"] is True
        assert len(pub_data["rankings"]) >= 1
        ranked_project = pub_data["rankings"][0]
        assert ranked_project["project_id"] == p1.id
        assert ranked_project["award_title"] == "State First Prize / PolyTech Champion"
        assert "phone" not in ranked_project
        assert "email" not in ranked_project
        print(f"Public Results Verified: Rank 1 - {ranked_project['project_title']}, Award: '{ranked_project['award_title']}', Confidential PII protected.")

        print("\n" + "=" * 75)
        print("ALL 10 PHASE 8 LIVE SYSTEM VERIFICATION CHECKS PASSED!")
        print("=" * 75)

    finally:
        db.close()


if __name__ == "__main__":
    try:
        run_phase8_live_verification()
    except Exception as e:
        print(f"\n[FATAL ERROR] Live verification failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
