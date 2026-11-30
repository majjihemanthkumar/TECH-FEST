from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.audit import AuditLog


def log_audit_event(
    db: Session,
    action: str,
    target_table: Optional[str] = None,
    target_record_id: Optional[int] = None,
    user_id: Optional[int] = None,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    target_entity: Optional[str] = None,
    target_id: Optional[int] = None,
) -> AuditLog:
    """Record an immutable audit event for security-sensitive or privileged operations."""
    table_name = target_table or target_entity or "system"
    record_id = target_record_id if target_record_id is not None else target_id

    audit_entry = AuditLog(
        user_id=user_id,
        action=action,
        target_table=table_name,
        target_record_id=record_id,
        before_state=before_state,
        after_state=after_state,
        ip_address=ip_address,
    )
    db.add(audit_entry)
    db.commit()
    db.refresh(audit_entry)
    return audit_entry
