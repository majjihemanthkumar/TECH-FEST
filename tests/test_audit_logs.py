import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.core.audit import log_audit_event
from app.models.audit import AuditLog


def test_login_and_logout_creates_immutable_audit_log(client: TestClient, db_session: Session, seeded_data: dict):
    """Verify security-critical login and logout actions are recorded in audit trail."""
    # 1. Successful Login
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "superadmin@polytechfest.in", "password": "SecurePass123!"}
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    login_audit = db_session.query(AuditLog).filter(
        AuditLog.action == "LOGIN_SUCCESS",
        AuditLog.user_id == seeded_data["super_admin"].id
    ).first()
    assert login_audit is not None
    assert login_audit.target_table == "users"
    assert login_audit.after_state["email"] == "superadmin@polytechfest.in"
    assert login_audit.created_at is not None

    # 2. Logout
    logout_resp = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert logout_resp.status_code == 200

    logout_audit = db_session.query(AuditLog).filter(
        AuditLog.action == "LOGOUT",
        AuditLog.user_id == seeded_data["super_admin"].id
    ).first()
    assert logout_audit is not None


def test_failed_login_records_audit_event(client: TestClient, db_session: Session):
    """Verify failed login attempts are logged for security surveillance."""
    resp = client.post(
        "/api/auth/login",
        json={"email": "attacker@hack.com", "password": "BadPassword"}
    )
    assert resp.status_code == 401

    failed_audit = db_session.query(AuditLog).filter(
        AuditLog.action == "LOGIN_FAILED"
    ).order_by(AuditLog.id.desc()).first()
    assert failed_audit is not None
    assert failed_audit.after_state["attempted_email"] == "attacker@hack.com"


def test_audit_event_helper(db_session: Session, seeded_data: dict):
    """Verify log_audit_event helper records before and after state diffs."""
    entry = log_audit_event(
        db=db_session,
        action="SCORE_CORRECTION_APPROVED",
        target_table="criterion_scores",
        target_record_id=14,
        user_id=seeded_data["super_admin"].id,
        before_state={"score": 12.0, "criterion": "Problem Relevance"},
        after_state={"score": 14.5, "criterion": "Problem Relevance", "reason": "Arithmetic typo correction"},
        ip_address="192.168.1.50"
    )

    persisted = db_session.query(AuditLog).filter(AuditLog.id == entry.id).first()
    assert persisted is not None
    assert persisted.action == "SCORE_CORRECTION_APPROVED"
    assert persisted.before_state["score"] == 12.0
    assert persisted.after_state["score"] == 14.5
    assert persisted.ip_address == "192.168.1.50"


def test_audit_log_immutability_enforcement(db_session: Session, seeded_data: dict):
    """Verify runtime immutability: attempting to UPDATE or DELETE an AuditLog raises RuntimeError."""
    entry = log_audit_event(
        db=db_session,
        action="TEST_ACTION",
        target_table="users",
        target_record_id=1,
        user_id=seeded_data["super_admin"].id,
    )

    # 1. Attempt to update audit log entry
    entry.action = "TAMPERED_ACTION"
    with pytest.raises(RuntimeError, match="strictly immutable and cannot be updated"):
        db_session.commit()
    db_session.rollback()

    # 2. Attempt to delete audit log entry
    audit_to_del = db_session.query(AuditLog).filter(AuditLog.id == entry.id).first()
    db_session.delete(audit_to_del)
    with pytest.raises(RuntimeError, match="strictly immutable and cannot be deleted"):
        db_session.commit()
    db_session.rollback()
