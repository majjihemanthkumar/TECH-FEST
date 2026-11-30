"""
POLYTECHFEST 2026–27 — PHASE 4 VALIDATION TEST SUITE
Tab 2: Super Admin Edition Management & Lifecycle Verification
Verifies:
1. Super Admin view rendering at /admin/editions (catalog, active season highlight, action buttons, modals).
2. Strict server-side role gating (Super Admin 200 vs Admin 403 vs HoS 403 vs Unauthenticated 302).
3. Active Edition vs. Viewing Edition separation (viewing edition query param NEVER changes active state in DB).
4. Edition Creation with single active invariant enforcement and duplicate code rejection.
5. Edition Metadata Update.
6. Complete Lifecycle Transitions (Activate, Deactivate, Freeze, Archive).
7. Archived Edition Immutability (cannot reactivate archived season).
8. Edition Details & Statistics API (/api/admin/editions/{id}).
9. Edition Audit History API (/api/admin/editions/{id}/history).
10. Strict API Role Authorization (Non-Super-Admin callers receive 403 Forbidden).
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, RoleEnum
from app.models.edition import Edition
from app.models.geography import District, Zone, DistrictZoneMapping
from app.models.institution import Institution
from app.models.project import Project, LifecycleStatusEnum
from app.models.audit import AuditLog


def _set_auth_cookie(client: TestClient, user):
    """Helper to set authenticated session cookie on test client."""
    token = create_access_token({
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "full_name": user.full_name,
    })
    client.cookies.set(settings.COOKIE_NAME, token)
    return token


def test_super_admin_editions_view_renders_catalog_and_modals(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 1: Verify Super Admin access to /admin/editions renders the catalog,
    active season highlight card, all 5 modals, action buttons, and client scripts.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    res = client.get("/admin/editions")
    assert res.status_code == 200
    html = res.text

    # Shell elements
    assert "admin-shell-container" in html
    assert "Competition Seasons &amp; Lifecycle Management" in html
    assert 'data-nav-id="editions"' in html
    assert 'class="admin-nav-item active" data-nav-id="editions"' in html

    # Active season card
    edition = seeded_data["edition"]
    assert edition.name in html
    assert edition.code in html
    assert "Current Active Competition Season" in html

    # Table catalog
    assert "table-editions-catalog" in html
    assert f"edition-row-{edition.id}" in html

    # Modal IDs
    assert 'id="modal-create-edition"' in html
    assert 'id="modal-edit-edition"' in html
    assert 'id="modal-confirm-action"' in html
    assert 'id="modal-details-edition"' in html
    assert 'id="modal-history-edition"' in html

    # Script linkage
    assert "/static/js/administration/super_admin/editions.js" in html


def test_super_admin_editions_strict_role_gating(client: TestClient, seeded_data: dict):
    """
    Test 2: Verify strict server-side authorization:
    - Unauthenticated -> 302/307 Redirect to /login
    - Operational Admin (RoleEnum.ADMIN) -> 403 Forbidden
    - Head of Section (RoleEnum.HEAD_OF_SECTION) -> 403 Forbidden
    """
    # 1. Unauthenticated
    client.cookies.clear()
    res = client.get("/admin/editions", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert "/login" in res.headers.get("location", "")

    # 2. Operational Admin
    admin_user = seeded_data["admin"]
    _set_auth_cookie(client, admin_user)
    res = client.get("/admin/editions")
    assert res.status_code == 403
    assert "Super Admin governance only" in res.text

    # 3. HoS User
    hos_user = seeded_data["hos_cs_1"]
    _set_auth_cookie(client, hos_user)
    res = client.get("/admin/editions")
    assert res.status_code == 403


def test_active_edition_vs_viewing_edition_separation(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 3: Selecting a Viewing Edition (?edition_id=X) must NEVER mutate active state in DB.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    active_ed = seeded_data["edition"]
    assert active_ed.is_active is True

    # Create a secondary inactive edition
    inactive_ed = Edition(code="2025-26", name="Poly Techfest 2025-26", is_active=False)
    db_session.add(inactive_ed)
    db_session.commit()
    db_session.refresh(inactive_ed)

    # Browse /admin/editions with ?edition_id={inactive_ed.id}
    res = client.get(f"/admin/editions?edition_id={inactive_ed.id}")
    assert res.status_code == 200

    # Verify active edition in database is UNCHANGED
    db_session.refresh(active_ed)
    db_session.refresh(inactive_ed)
    assert active_ed.is_active is True
    assert inactive_ed.is_active is False

    # Clean up
    db_session.delete(inactive_ed)
    db_session.commit()


def test_edition_crud_and_single_active_invariant(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 4: Verify Edition Creation via POST /api/admin/editions,
    single active edition invariant, and duplicate code validation.
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    active_ed = seeded_data["edition"]

    # 1. Create new inactive edition
    res = client.post("/api/admin/editions", json={
        "code": "2028-29",
        "name": "Poly Techfest 2028–29",
        "is_active": False,
    })
    assert res.status_code == 201
    new_ed_data = res.json()
    new_ed_id = new_ed_data["id"]
    assert new_ed_data["code"] == "2028-29"
    assert new_ed_data["is_active"] is False

    # Active edition remains unchanged
    db_session.refresh(active_ed)
    assert active_ed.is_active is True

    # 2. Reject duplicate edition code
    dup_res = client.post("/api/admin/editions", json={
        "code": "2028-29",
        "name": "Duplicate Season",
        "is_active": False,
    })
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # 3. Create a new ACTIVE edition -> automatically deactivates previous active edition
    res2 = client.post("/api/admin/editions", json={
        "code": "2029-30",
        "name": "Poly Techfest 2029–30",
        "is_active": True,
    })
    assert res2.status_code == 201
    active_ed2_data = res2.json()
    active_ed2_id = active_ed2_data["id"]

    db_session.refresh(active_ed)
    assert active_ed.is_active is False  # Automatically deactivated!

    # 4. Update edition name/code via PUT /api/admin/editions/{id}
    put_res = client.put(f"/api/admin/editions/{new_ed_id}", json={
        "name": "Poly Techfest 2028–29 Revised",
    })
    assert put_res.status_code == 200
    assert put_res.json()["name"] == "Poly Techfest 2028–29 Revised"

    # Restore original active edition and clean up
    client.post(f"/api/admin/editions/{active_ed.id}/activate")
    db_session.refresh(active_ed)
    assert active_ed.is_active is True

    # Cleanup created editions
    db_session.query(Edition).filter(Edition.id.in_([new_ed_id, active_ed2_id])).delete(synchronize_session=False)
    db_session.commit()


def test_edition_lifecycle_transitions(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 5: Verify lifecycle transitions:
    - Deactivate
    - Activate
    - Freeze
    - Archive
    - Immutability of Archived editions (cannot activate)
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)

    target_ed = Edition(code="2031-32", name="Poly Techfest 2031-32", is_active=False)
    db_session.add(target_ed)
    db_session.commit()
    db_session.refresh(target_ed)
    ed_id = target_ed.id

    try:
        # 1. Activate
        res_act = client.post(f"/api/admin/editions/{ed_id}/activate")
        assert res_act.status_code == 200
        assert res_act.json()["is_active"] is True

        # 2. Freeze
        res_frz = client.post(f"/api/admin/editions/{ed_id}/freeze")
        assert res_frz.status_code == 200

        # 3. Deactivate
        res_deact = client.post(f"/api/admin/editions/{ed_id}/deactivate")
        assert res_deact.status_code == 200
        assert res_deact.json()["is_active"] is False

        # 4. Archive
        res_arc = client.post(f"/api/admin/editions/{ed_id}/archive")
        assert res_arc.status_code == 200
        arc_data = res_arc.json()
        assert arc_data["archived_at"] is not None
        assert arc_data["is_active"] is False

        # 5. Archived Edition Immutability: Attempting to activate an archived edition fails
        res_fail = client.post(f"/api/admin/editions/{ed_id}/activate")
        assert res_fail.status_code == 400
        assert "Cannot activate archived edition" in res_fail.json()["detail"]

    finally:
        # Clean up
        db_session.query(Edition).filter(Edition.id == ed_id).delete(synchronize_session=False)
        db_session.commit()
        # Ensure default active edition is restored
        orig_ed = seeded_data["edition"]
        client.post(f"/api/admin/editions/{orig_ed.id}/activate")


def test_edition_details_and_history_apis(client: TestClient, seeded_data: dict, db_session: Session):
    """
    Test 6: Verify details inspection (/api/admin/editions/{id})
    and audit history inspection (/api/admin/editions/{id}/history).
    """
    sa_user = seeded_data["super_admin"]
    _set_auth_cookie(client, sa_user)
    edition = seeded_data["edition"]

    # 1. Details endpoint
    res_det = client.get(f"/api/admin/editions/{edition.id}")
    assert res_det.status_code == 200
    details = res_det.json()
    assert details["id"] == edition.id
    assert details["code"] == edition.code
    assert details["name"] == edition.name
    assert "zones_count" in details
    assert "institutions_count" in details
    assert "projects_count" in details
    assert "events_count" in details

    # 2. Seed an audit log for this edition
    audit_entry = AuditLog(
        user_id=sa_user.id,
        action="UPDATE_EDITION_CONFIG",
        target_table="editions",
        target_record_id=edition.id,
        before_state={"code": edition.code},
        after_state={"code": edition.code, "note": "Verified by test"},
    )
    db_session.add(audit_entry)
    db_session.commit()

    # 3. History endpoint
    res_hist = client.get(f"/api/admin/editions/{edition.id}/history")
    assert res_hist.status_code == 200
    history = res_hist.json()
    assert isinstance(history, list)
    assert len(history) >= 1
    assert any(log["action"] == "UPDATE_EDITION_CONFIG" for log in history)


def test_edition_apis_strict_authorization(client: TestClient, seeded_data: dict):
    """
    Test 7: Verify that operational Admin or unauthenticated users
    cannot access Edition CRUD or lifecycle APIs.
    """
    edition = seeded_data["edition"]
    admin_user = seeded_data["admin"]

    # Unauthenticated
    client.cookies.clear()
    assert client.get("/api/admin/editions").status_code == 401
    assert client.post("/api/admin/editions", json={"code": "9999", "name": "Hack"}).status_code == 401

    # Operational Admin
    _set_auth_cookie(client, admin_user)
    assert client.get("/api/admin/editions").status_code == 403
    assert client.post("/api/admin/editions", json={"code": "9999", "name": "Hack"}).status_code == 403
    assert client.post(f"/api/admin/editions/{edition.id}/activate").status_code == 403
    assert client.post(f"/api/admin/editions/{edition.id}/freeze").status_code == 403
    assert client.post(f"/api/admin/editions/{edition.id}/archive").status_code == 403
