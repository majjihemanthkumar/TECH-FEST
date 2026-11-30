"""
POLY TECHFEST 2026-27: PHASE 12 FINAL SECURITY & AUTHORIZATION AUDIT MATRIX
Tests direct HTTP authorization across all roles and verifies security invariants.
"""
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx
from app.core.security import create_access_token, RoleEnum, hash_password
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.user import User

BASE_URL = os.environ.get("POLYFEST_BASE_URL", "http://127.0.0.1:8000")

def make_client_for_role(role: str, user_id: int):
    client = httpx.Client(base_url=BASE_URL, timeout=10.0)
    token = create_access_token({"sub": str(user_id), "role": role})
    client.cookies.set(settings.COOKIE_NAME, token)
    return client

def main():
    print("=" * 80)
    print("PHASE 12: FINAL SECURITY & AUTHORIZATION AUDIT MATRIX")
    print("=" * 80)

    db = SessionLocal()
    # Create temporary student user to test student role RBAC
    from app.models.edition import Edition
    active_ed = db.query(Edition).filter(Edition.is_active == True).first()
    ed_id = active_ed.id if active_ed else 5

    temp_student = User(
        edition_id=ed_id,
        email="temp_student_audit@polytechfest.in",
        full_name="Temporary Student Audit",
        password_hash=hash_password("Pass123!"),
        role=RoleEnum.STUDENT.value,
        is_active=True
    )
    db.add(temp_student)
    db.commit()
    db.refresh(temp_student)
    temp_student_id = temp_student.id
    db.close()

    try:
        # 1. Test unauthenticated access
        unauth_client = httpx.Client(base_url=BASE_URL, timeout=10.0)
        
        super_admin_routes = [
            "/admin/dashboard",
            "/admin/editions",
            "/admin/master-data",
            "/admin/admins",
            "/admin/event-config",
            "/admin/system-settings",
            "/admin/audit-logs",
            "/admin/governance",
            "/admin/master"
        ]
        
        print("\n--- Testing Unauthenticated Access ---")
        for r in super_admin_routes:
            res = unauth_client.get(r, follow_redirects=False)
            assert res.status_code in [302, 307], f"Expected redirect on {r}, got {res.status_code}"
            assert "/login" in res.headers.get("location", ""), f"Expected redirect to /login on {r}"
        print("  [PASS] Unauthenticated access to Super Admin routes correctly redirects to /login (302).")

        res_dash_unauth = unauth_client.get("/dashboard", follow_redirects=False)
        assert res_dash_unauth.status_code in [302, 307]
        assert "/login" in res_dash_unauth.headers.get("location", "")
        print("  [PASS] Unauthenticated access to /dashboard correctly redirects to /login (302).")

        # 2. Test Super Admin Access
        sa_client = make_client_for_role(RoleEnum.SUPER_ADMIN.value, user_id=1)
        print("\n--- Testing SUPER_ADMIN Access ---")
        for r in super_admin_routes:
            res = sa_client.get(r, follow_redirects=True)
            assert res.status_code == 200, f"Super Admin failed to access {r}: {res.status_code}"
        print(f"  [PASS] Super Admin has 200 OK access to all {len(super_admin_routes)} sections.")

        res_sa_dash = sa_client.get("/dashboard")
        assert res_sa_dash.status_code == 200
        assert "Apex System Governance" in res_sa_dash.text
        print("  [PASS] Super Admin accessing /dashboard receives Apex Governance dashboard.")

        # 3. Test ADMIN Access
        adm_client = make_client_for_role(RoleEnum.ADMIN.value, user_id=3)
        print("\n--- Testing ADMIN Access ---")
        for r in super_admin_routes:
            res = adm_client.get(r, follow_redirects=False)
            assert res.status_code == 403, f"Admin was not forbidden on {r}: {res.status_code}"
        print("  [PASS] ADMIN strictly forbidden (403) on all Super Admin routes.")

        admin_op_routes = [
            "/dashboard",
            "/dashboard/projects",
            "/dashboard/registrations",
            "/dashboard/certificates",
            "/dashboard/reports"
        ]
        for r in admin_op_routes:
            res = adm_client.get(r)
            assert res.status_code == 200, f"Admin failed to access operational route {r}: {res.status_code}"
        print(f"  [PASS] ADMIN can access all {len(admin_op_routes)} operational routes.")

        # 4. Test Other Roles on Super Admin Routes
        other_roles = [
            ("STATE_DIRECTOR", RoleEnum.STATE_DIRECTOR.value, 4),
            ("PRINCIPAL", RoleEnum.PRINCIPAL.value, 6),
            ("HOS", RoleEnum.HOS.value, 5),
            ("VALIDATOR", RoleEnum.VALIDATOR.value, 8),
            ("JURY", RoleEnum.JURY.value, 9),
            ("STUDENT", RoleEnum.STUDENT.value, temp_student_id)
        ]
        print("\n--- Testing Non-Administrative Roles Access ---")
        for role_name, role_val, uid in other_roles:
            c = make_client_for_role(role_val, user_id=uid)
            for r in super_admin_routes:
                res = c.get(r, follow_redirects=False)
                assert res.status_code == 403, f"{role_name} was not forbidden on {r}: {res.status_code}"
            print(f"  [PASS] {role_name} strictly forbidden (403) on all Super Admin routes.")

        # 5. Security Invariant: Emergency Override is Super Admin only
        print("\n--- Testing Security Invariants ---")
        res_override_adm = adm_client.post("/api/admin/emergency/project-state-override", json={
            "project_id": 1, "target_status": "APPROVED", "reason": "Unauthorized test"
        })
        assert res_override_adm.status_code == 403
        print("  [PASS] Emergency override rejected (403) for ADMIN.")

        # 6. Security Invariant: DEC-017 Admin cannot approve/reject
        res_approve_adm = adm_client.post("/api/evaluations/corrections/requests/1/approve", json={"notes": "Illegal"})
        assert res_approve_adm.status_code == 403
        res_reject_adm = adm_client.post("/api/evaluations/corrections/requests/1/reject", json={"reason": "Illegal"})
        assert res_reject_adm.status_code == 403
        print("  [PASS] DEC-017 score correction approvals rejected (403) for ADMIN.")

        # 7. Security Invariant: Viewing edition selection is read-only
        from app.models.edition import Edition
        db = SessionLocal()
        active_before = db.query(Edition).filter(Edition.is_active == True).first().id
        sa_client.get("/admin/dashboard?edition_id=999")
        active_after = db.query(Edition).filter(Edition.is_active == True).first().id
        assert active_before == active_after, "Active edition was mutated by viewing edition query parameter!"
        db.close()
        print(f"  [PASS] Viewing edition parameter does not mutate active edition ID ({active_before}).")

        print("\n" + "=" * 80)
        print("FINAL SECURITY & AUTHORIZATION AUDIT: 100% SUCCESS!")
        print("=" * 80)

    finally:
        db = SessionLocal()
        u = db.query(User).filter(User.id == temp_student_id).first()
        if u:
            db.delete(u)
            db.commit()
        db.close()
        print(f"  [CLEANUP] Deleted temporary student user #{temp_student_id}.")

if __name__ == "__main__":
    main()
