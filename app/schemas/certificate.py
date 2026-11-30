from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class CertificateCreate(BaseModel):
    event_id: Optional[int] = None
    project_id: int
    award_id: Optional[int] = None
    recipient_type: str = Field(..., pattern="^(STUDENT|MENTOR|INSTITUTION)$")
    recipient_name: str
    recipient_student_id: Optional[int] = None
    recipient_mentor_id: Optional[int] = None
    certificate_type: str = Field(..., pattern="^(STATE_WINNER|ZONAL_WINNER|PARTICIPATION|MERIT)$")
    title: Optional[str] = None
    award_title: Optional[str] = None
    citation: Optional[str] = None


class CertificateBulkIssue(BaseModel):
    event_id: Optional[int] = None
    project_id: Optional[int] = None
    certificate_type: str = Field(..., pattern="^(STATE_WINNER|ZONAL_WINNER|PARTICIPATION|MERIT)$")
    include_students: bool = True
    include_mentors: bool = True


class CertificateRevoke(BaseModel):
    reason: str = Field(..., min_length=5, max_length=255)


class CertificateResponse(BaseModel):
    id: int
    certificate_number: str
    event_id: Optional[int] = None
    event_name: Optional[str] = None
    project_id: int
    project_title: str
    permanent_project_id: str
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    district_name: Optional[str] = None
    zone_name: Optional[str] = None
    zone_code: Optional[str] = None
    recipient_type: str
    recipient_name: str
    certificate_type: str
    title: str
    award_title: Optional[str] = None
    citation: Optional[str] = None
    qr_code_url: Optional[str] = None
    verification_url: Optional[str] = None
    issued_at: datetime
    is_revoked: bool
    revoked_at: Optional[datetime] = None
    revoked_reason: Optional[str] = None

    class Config:
        from_attributes = True


class CertificatePublicVerifyResponse(BaseModel):
    is_valid: bool
    status: str  # VERIFIED, REVOKED, NOT_FOUND
    certificate_number: str
    title: Optional[str] = None
    recipient_name: Optional[str] = None
    recipient_type: Optional[str] = None
    award_title: Optional[str] = None
    project_title: Optional[str] = None
    permanent_project_id: Optional[str] = None
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    district_name: Optional[str] = None
    zone_name: Optional[str] = None
    zone_code: Optional[str] = None
    event_name: Optional[str] = None
    edition_name: Optional[str] = None
    issued_at: Optional[datetime] = None
    citation: Optional[str] = None
    qr_code_url: Optional[str] = None
    verification_url: Optional[str] = None
    revocation_details: Optional[str] = None


class PublicShowcaseItem(BaseModel):
    project_id: int
    permanent_project_id: str
    title: str
    abstract: str
    discipline: str
    institution_name: str
    department_name: Optional[str] = None
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    status: str
    prototype_built_milestone: bool
    student_names: List[str] = []
    mentor_name: Optional[str] = None
    mentor_designation: Optional[str] = None
    award_title: Optional[str] = None
    has_presentation_deck: bool = False
    qr_code_url: Optional[str] = None
    verification_page_url: str


class PublicShowcaseResponse(BaseModel):
    total_projects: int
    projects: List[PublicShowcaseItem] = []
    filters_applied: dict = {}
