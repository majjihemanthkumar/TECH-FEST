from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_active_user, get_optional_current_user
from app.models.user import User
from app.services.certificate_service import CertificateService
from app.schemas.certificate import (
    CertificateCreate,
    CertificateBulkIssue,
    CertificateRevoke,
    CertificateResponse,
    CertificatePublicVerifyResponse,
    PublicShowcaseResponse,
)

router = APIRouter(prefix="/api/certificates", tags=["Certificates & Showcase"])
public_showcase_router = APIRouter(prefix="/api/showcase", tags=["Public Showcase"])


def _to_certificate_response(c, db: Optional[Session] = None) -> CertificateResponse:
    p = c.project
    inst = p.institution if p else None
    dept = p.department if p else None
    ev = c.event
    geo = CertificateService.get_certificate_geography(db, p) if (db and p) else {
        "district_name": None, "zone_name": None, "zone_code": None
    }
    return CertificateResponse(
        id=c.id,
        certificate_number=c.certificate_number,
        event_id=c.event_id,
        event_name=ev.name if ev else None,
        project_id=c.project_id,
        project_title=p.title if p else "Unknown",
        permanent_project_id=p.permanent_project_id if p else "Unknown",
        institution_name=inst.name if inst else None,
        department_name=dept.name if dept else None,
        district_name=geo.get("district_name"),
        zone_name=geo.get("zone_name"),
        zone_code=geo.get("zone_code"),
        recipient_type=c.recipient_type,
        recipient_name=c.recipient_name,
        certificate_type=c.certificate_type,
        title=c.title,
        award_title=c.award_title,
        citation=c.citation,
        qr_code_url=c.qr_code_url,
        verification_url=c.verification_url,
        issued_at=c.issued_at,
        is_revoked=c.is_revoked,
        revoked_at=c.revoked_at,
        revoked_reason=c.revoked_reason,
    )


# -------------------------------------------------------------
# 1. Certificate Issuance & Management
# -------------------------------------------------------------
@router.post("/issue", response_model=CertificateResponse, status_code=status.HTTP_201_CREATED)
def issue_certificate(
    data: CertificateCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    base_url = str(request.base_url).rstrip("/")
    cert = CertificateService.issue_certificate(
        db=db,
        data=data,
        actor_user=current_user,
        base_url=base_url,
        client_ip=request.client.host if request.client else None,
    )
    return _to_certificate_response(cert, db=db)


@router.post("/bulk-issue", response_model=List[CertificateResponse], status_code=status.HTTP_201_CREATED)
def bulk_issue_certificates(
    data: CertificateBulkIssue,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    base_url = str(request.base_url).rstrip("/")
    certs = CertificateService.bulk_issue_certificates(
        db=db,
        data=data,
        actor_user=current_user,
        base_url=base_url,
        client_ip=request.client.host if request.client else None,
    )
    return [_to_certificate_response(c, db=db) for c in certs]


@router.post("/{certificate_id}/revoke", response_model=CertificateResponse)
def revoke_certificate(
    certificate_id: int,
    data: CertificateRevoke,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    cert = CertificateService.revoke_certificate(
        db=db,
        certificate_id=certificate_id,
        data=data,
        actor_user=current_user,
        client_ip=request.client.host if request.client else None,
    )
    return _to_certificate_response(cert, db=db)


@router.get("", response_model=List[CertificateResponse])
def list_certificates(
    event_id: Optional[int] = None,
    project_id: Optional[int] = None,
    recipient_type: Optional[str] = None,
    certificate_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    certs = CertificateService.list_certificates(
        db=db,
        event_id=event_id,
        project_id=project_id,
        recipient_type=recipient_type,
        certificate_type=certificate_type,
        user=current_user,
    )
    return [_to_certificate_response(c, db=db) for c in certs]


@router.get("/{certificate_number}", response_model=CertificateResponse)
def get_certificate_details(
    certificate_number: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    cert = CertificateService.get_certificate_by_number(db, certificate_number)
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    return _to_certificate_response(cert, db=db)


# -------------------------------------------------------------
# 2. Public Verification Endpoint (Unauthenticated & Rate Limited)
# -------------------------------------------------------------
@router.get("/verify/{certificate_number}", response_model=CertificatePublicVerifyResponse)
def verify_certificate_json(
    certificate_number: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public unauthenticated endpoint to verify certificate authenticity.
    Strictly omits student/mentor phone numbers and email addresses.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    from app.core.rate_limiter import RateLimiter
    RateLimiter.check_public_rate_limit(client_ip)
    return CertificateService.verify_certificate_public(db, certificate_number)


# -------------------------------------------------------------
# 3. Public Project Showcase Directory API (Unauthenticated & Rate Limited)
# -------------------------------------------------------------
@public_showcase_router.get("", response_model=PublicShowcaseResponse)
def public_showcase_api(
    request: Request,
    edition_id: Optional[int] = None,
    zone_id: Optional[int] = None,
    discipline: Optional[str] = None,
    search: Optional[str] = None,
    awards_only: bool = False,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "127.0.0.1"
    from app.core.rate_limiter import RateLimiter
    RateLimiter.check_public_rate_limit(client_ip)
    return CertificateService.get_public_showcase_projects(
        db=db,
        edition_id=edition_id,
        zone_id=zone_id,
        discipline=discipline,
        search=search,
        awards_only=awards_only,
        limit=min(limit, 100),
        offset=offset,
    )
