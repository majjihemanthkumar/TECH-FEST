from datetime import datetime, date
from typing import Optional, List
import re
from pydantic import BaseModel, EmailStr, Field, field_validator


# -------------------------------------------------------------
# Edition Schemas
# -------------------------------------------------------------
class EditionBase(BaseModel):
    code: str = Field(..., max_length=30, description="Academic year code, e.g. '2026-27'")
    name: str = Field(..., max_length=100, description="Display name, e.g. 'Poly Techfest 2026-27'")
    is_active: bool = True


class EditionCreate(EditionBase):
    pass


class EditionUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=30)
    name: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


class EditionResponse(EditionBase):
    id: int
    archived_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class EditionDetailResponse(EditionResponse):
    zones_count: int = 0
    institutions_count: int = 0
    projects_count: int = 0
    events_count: int = 0


# -------------------------------------------------------------
# Geography (Zone & District) Schemas
# -------------------------------------------------------------
class ZoneBase(BaseModel):
    code: str = Field(..., max_length=20, description="Zone code, e.g. 'BC', 'NZ'")
    name: str = Field(..., max_length=100, description="Display name, e.g. 'Vijayawada Central Zone'")
    hosting_institution_id: Optional[int] = None


class ZoneCreate(ZoneBase):
    edition_id: Optional[int] = Field(None, description="Legacy expand-phase field; optional for global zones")


class ZoneUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=20)
    name: Optional[str] = Field(None, max_length=100)
    hosting_institution_id: Optional[int] = None


class DistrictBase(BaseModel):
    name: str = Field(..., max_length=100, description="District name, e.g. 'NTR / Krishna'")
    state: str = Field(default="Andhra Pradesh", max_length=50)
    is_active: bool = True


class DistrictCreate(DistrictBase):
    zone_id: Optional[int] = Field(None, description="Legacy expand-phase field; optional for global districts")


class DistrictUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None


class DistrictReassignRequest(BaseModel):
    new_zone_id: int
    reason: str = Field(..., min_length=5, description="Audited justification for reassigning district zone")


class DistrictResponse(DistrictBase):
    id: int
    zone_id: Optional[int] = None
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    edition_id: Optional[int] = None

    class Config:
        from_attributes = True


class ZoneResponse(ZoneBase):
    id: int
    edition_id: Optional[int] = None
    districts: List[DistrictResponse] = []

    class Config:
        from_attributes = True


class DistrictMappingComparisonItem(BaseModel):
    district_name: str
    edition_1_zone_code: Optional[str] = None
    edition_1_zone_name: Optional[str] = None
    edition_2_zone_code: Optional[str] = None
    edition_2_zone_name: Optional[str] = None
    is_changed: bool = False


# -------------------------------------------------------------
# District Zone Allocation Schemas (ADR-01, ADR-02, ADR-09)
# -------------------------------------------------------------
class DistrictAllocationCreate(BaseModel):
    district_id: int = Field(..., description="ID of global district to allocate")
    zone_id: int = Field(..., description="ID of global zone to allocate district into")


class DistrictAllocationUpdate(BaseModel):
    zone_id: int = Field(..., description="New global zone ID")
    reason: Optional[str] = Field(None, description="Audited justification for reallocation")


class DistrictAllocationResponse(BaseModel):
    id: int
    edition_id: int
    district_id: int
    district_name: Optional[str] = None
    zone_id: int
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DistrictAllocationCopyRequest(BaseModel):
    source_edition_id: int = Field(..., description="Edition ID from which to copy district-zone allocations")


# -------------------------------------------------------------
# Institution & Department Schemas
# -------------------------------------------------------------
class DepartmentBase(BaseModel):
    code: str = Field(..., max_length=20, description="Department code, e.g. 'CS', 'ME'")
    name: str = Field(..., max_length=100, description="Department name, e.g. 'Computer Science & Engineering'")
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    institution_id: int


class DepartmentUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=20)
    name: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


class DepartmentStatusUpdate(BaseModel):
    is_active: bool


class DepartmentArchiveRequest(BaseModel):
    reason: str = Field(..., min_length=5)


class DepartmentResponse(DepartmentBase):
    id: int
    institution_id: int

    class Config:
        from_attributes = True


class InstitutionBase(BaseModel):
    code: str = Field(..., max_length=30, description="Unique polytechnic code, e.g. 'GPT01'")
    name: str = Field(..., max_length=200, description="Polytechnic name, e.g. 'Govt Polytechnic Vijayawada'")
    address: Optional[str] = None
    affiliation_details: Optional[str] = None
    principal_name: Optional[str] = None
    principal_designation: Optional[str] = "Principal"
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    is_active: bool = True


class InstitutionCreate(InstitutionBase):
    district_id: int = Field(..., description="Permanent geographic district ID")
    edition_id: Optional[int] = Field(None, description="Legacy expand-phase field; optional for global institutions")


class InstitutionUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=30)
    name: Optional[str] = Field(None, max_length=200)
    address: Optional[str] = None
    district_id: Optional[int] = None
    affiliation_details: Optional[str] = None
    principal_name: Optional[str] = None
    principal_designation: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    is_active: Optional[bool] = None


class InstitutionContactUpdate(BaseModel):
    principal_name: Optional[str] = Field(None, max_length=100)
    principal_designation: Optional[str] = Field(None, max_length=100)
    contact_email: Optional[str] = Field(None, max_length=100)
    contact_phone: Optional[str] = Field(None, max_length=30)
    address: Optional[str] = None


class InstitutionStatusUpdate(BaseModel):
    is_active: bool


class InstitutionArchiveRequest(BaseModel):
    reason: str = Field(..., min_length=5)


class InstitutionResponse(InstitutionBase):
    id: int
    edition_id: Optional[int] = None
    district_id: int
    district_name: Optional[str] = None
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    departments: List[DepartmentResponse] = []

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# User Management & Bulk Schemas
# -------------------------------------------------------------
class UserCreateAdmin(BaseModel):
    edition_id: int
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=150)
    role: str = Field(..., description="RoleEnum string value")
    password: Optional[str] = Field(None, min_length=8)
    institution_id: Optional[int] = None
    department_id: Optional[int] = None
    assigned_zone_id: Optional[int] = None

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("Invalid email address format.")
        return v


class UserResponseAdmin(BaseModel):
    id: int
    edition_id: int
    email: str
    full_name: str
    role: str
    institution_id: Optional[int] = None
    institution_name: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    assigned_zone_id: Optional[int] = None
    assigned_zone_name: Optional[str] = None
    is_active: bool
    last_login: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserPasswordReset(BaseModel):
    new_password: str = Field(..., min_length=8)


class UserRoleUpdate(BaseModel):
    role: str = Field(..., description="Target RoleEnum string value")
    institution_id: Optional[int] = None
    department_id: Optional[int] = None
    assigned_zone_id: Optional[int] = None


class BulkUserRowError(BaseModel):
    row_number: int
    email: Optional[str] = None
    error: str


class BulkUserImportResult(BaseModel):
    total_processed: int
    created_count: int
    skipped_count: int
    errors: List[BulkUserRowError] = []


# -------------------------------------------------------------
# Event & Rubric Schemas
# -------------------------------------------------------------
class EventCreateAdmin(BaseModel):
    edition_id: int
    zone_id: Optional[int] = None
    event_type: str = Field(default="ZONAL", description="ZONAL or STATE")
    name: str = Field(..., max_length=150)
    event_date: date
    registration_opens_at: datetime
    registration_closes_at: datetime
    required_jury_count: int = Field(default=2, ge=1, le=10)


class EventUpdateAdmin(BaseModel):
    name: Optional[str] = Field(None, max_length=150)
    event_date: Optional[date] = None
    registration_opens_at: Optional[datetime] = None
    registration_closes_at: Optional[datetime] = None
    required_jury_count: Optional[int] = Field(None, ge=1, le=10)


class EventResponseAdmin(BaseModel):
    id: int
    edition_id: int
    zone_id: Optional[int] = None
    zone_name: Optional[str] = None
    event_type: str
    name: str
    event_date: date
    registration_opens_at: datetime
    registration_closes_at: datetime
    required_jury_count: int
    is_results_published: bool
    results_published_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RubricCriterionItem(BaseModel):
    criterion_index: int
    name: str
    description: str
    max_score: float


class RubricTemplateResponse(BaseModel):
    total_raw_score: float = 110.0
    criteria: List[RubricCriterionItem]


# -------------------------------------------------------------
# Phase 7: Event Registration Schemas
# -------------------------------------------------------------
class EventEligibilityCheck(BaseModel):
    is_eligible: bool
    reasons: List[str] = []
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    event_id: Optional[int] = None
    event_name: Optional[str] = None
    event_date: Optional[date] = None
    registration_opens_at: Optional[datetime] = None
    registration_closes_at: Optional[datetime] = None
    window_open: bool = False
    window_status_message: str


class EventRegistrationCreate(BaseModel):
    event_id: int
    project_id: int
    special_equipment_requirements: Optional[str] = None
    space_setup_requirements: Optional[str] = None
    declaration_confirmed: bool = Field(..., description="Must confirm declaration")


class EventRegistrationResponse(BaseModel):
    id: int
    event_id: int
    event_name: str
    event_date: date
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    project_id: int
    permanent_project_id: Optional[str] = None
    project_title: str
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    registered_by_user_id: int
    registered_by_name: Optional[str] = None
    registered_at: datetime
    registration_status: str
    special_equipment_requirements: Optional[str] = None
    space_setup_requirements: Optional[str] = None
    declaration_confirmed: bool
    has_presentation_deck: bool = False
    has_nomination_doc: bool = False
    deck_download_url: Optional[str] = None
    nomination_download_url: Optional[str] = None
    is_checked_in: bool = False
    checked_in_at: Optional[datetime] = None
    stall_number: Optional[str] = None
    final_rank: Optional[int] = None
    is_qualified_for_state: bool = False

    class Config:
        from_attributes = True


class CheckInUpdateRequest(BaseModel):
    is_checked_in: bool
    stall_number: Optional[str] = None


# -------------------------------------------------------------
# Phase 8: Jury Assignment, Evaluation, Scoring, and Awards
# -------------------------------------------------------------
class JuryAssignmentCreate(BaseModel):
    event_id: int
    jury_user_id: int
    project_id: int


class JuryAssignmentBulkCreate(BaseModel):
    event_id: int
    jury_user_id: int
    project_ids: List[int]


class JuryAssignmentResponse(BaseModel):
    id: int
    event_id: int
    event_name: str
    jury_user_id: int
    jury_name: str
    project_id: int
    project_title: str
    permanent_project_id: Optional[str] = None
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    is_conflict_declared: bool
    evaluation_status: str  # "PENDING", "DRAFT", "SUBMITTED"
    is_locked: bool = False
    total_raw_score: Optional[float] = None
    assigned_at: datetime

    class Config:
        from_attributes = True


class CriterionScoreInput(BaseModel):
    criterion_index: int
    score_awarded: float
    remarks: Optional[str] = None


class JuryEvaluationSave(BaseModel):
    criterion_scores: List[CriterionScoreInput]
    overall_remarks: Optional[str] = None


class CriterionScoreResponse(BaseModel):
    id: int
    criterion_index: int
    criterion_name: str
    score_awarded: float
    max_score: float
    remarks: Optional[str] = None

    class Config:
        from_attributes = True


class JuryEvaluationResponse(BaseModel):
    id: int
    jury_assignment_id: int
    event_registration_id: int
    project_id: int
    project_title: str
    permanent_project_id: Optional[str] = None
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    is_draft: bool
    is_locked: bool
    overall_remarks: Optional[str] = None
    total_raw_score: Optional[float] = None
    submitted_at: Optional[datetime] = None
    criterion_scores: List[CriterionScoreResponse] = []

    class Config:
        from_attributes = True


class ScoreCorrectionRequestCreate(BaseModel):
    criterion_score_id: int
    new_score: float
    reason: str


class ScoreCorrectionRequestResponse(BaseModel):
    id: int
    jury_evaluation_id: int
    criterion_score_id: int
    old_score: float
    new_score: float
    reason: str
    requested_by_user_id: int
    status: str
    reviewed_by_user_id: Optional[int] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ScoreCorrectionCreate(BaseModel):
    criterion_score_id: Optional[int] = None
    new_score: Optional[float] = None
    reason: Optional[str] = None
    requested_by_user_id: Optional[int] = None
    request_id: Optional[int] = None


class JuryZoneCreate(BaseModel):
    user_id: int
    zone_id: int
    is_temporary_floating: bool = False
    expires_at: Optional[datetime] = None
    reason: Optional[str] = None


class JuryZoneResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    user_email: str
    zone_id: int
    zone_name: str
    zone_code: str
    is_temporary_floating: bool
    authorized_by_admin_id: Optional[int] = None
    expires_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ScoreCorrectionResponse(BaseModel):
    id: int
    jury_evaluation_id: int
    criterion_score_id: int
    old_score: float
    new_score: float
    reason: str
    requested_by_user_id: int
    approved_by_user_id: int
    corrected_at: datetime

    class Config:
        from_attributes = True


class StateQualificationConfig(BaseModel):
    zonal_event_id: int
    top_k_per_zone: int = 2
    min_score_threshold: Optional[float] = None
    by_discipline: bool = False


class StateQualificationResultItem(BaseModel):
    project_id: int
    permanent_project_id: Optional[str] = None
    project_title: str
    institution_name: Optional[str] = None
    zone_code: Optional[str] = None
    zonal_rank: Optional[int] = None
    zonal_score: Optional[float] = None
    qualified: bool
    reason: Optional[str] = None


class StateAutoPipelineRequest(BaseModel):
    zonal_event_id: int
    state_event_id: int


class StateRegistrationEligibility(BaseModel):
    is_eligible: bool
    reasons: List[str] = []
    project_id: int
    state_event_id: Optional[int] = None
    state_event_name: Optional[str] = None
    window_open: bool = False
    window_status_message: str


class EventRankingItem(BaseModel):
    rank: Optional[int] = None
    project_id: int
    permanent_project_id: Optional[str] = None
    project_title: str
    institution_name: Optional[str] = None
    department_name: Optional[str] = None
    aggregate_score: Optional[float] = None
    unrounded_score: Optional[float] = None
    criterion_1_avg: Optional[float] = None  # Problem Relevance (Tie-break Step 1)
    criterion_2_avg: Optional[float] = None  # Innovation (Tie-break Step 2)
    criterion_4_avg: Optional[float] = None  # Prototype Functionality (Tie-break Step 3)
    evaluations_count: int
    quorum_met: bool
    award_title: Optional[str] = None
    is_qualified_for_state: bool = False
    is_checked_in: bool = False
    stall_number: Optional[str] = None


class EventResultsResponse(BaseModel):
    event_id: int
    event_name: str
    event_type: str
    is_published: bool
    results_published_at: Optional[datetime] = None
    required_jury_count: int
    total_registrations: int
    completed_evaluations_count: int
    rankings: List[EventRankingItem] = []


class EventAwardCreate(BaseModel):
    event_id: int
    project_id: int
    award_name: str
    award_category: Optional[str] = None
    rank: Optional[int] = None
    citation: Optional[str] = None


class EventAwardResponse(BaseModel):
    id: int
    event_id: int
    project_id: int
    project_title: str
    permanent_project_id: Optional[str] = None
    institution_name: Optional[str] = None
    award_name: str
    award_category: Optional[str] = None
    rank: Optional[int] = None
    citation: Optional[str] = None
    certificate_issued: bool
    assigned_by_user_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# Super Admin Governance & Emergency Schemas
# -------------------------------------------------------------
class EmergencyStateOverrideRequest(BaseModel):
    project_id: int
    new_status: str
    reason: str = Field(..., min_length=10, description="Mandatory audit justification for emergency override")


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    user_role: Optional[str] = None
    action: str
    target_table: Optional[str] = None
    target_record_id: Optional[int] = None
    before_state: Optional[dict] = None
    after_state: Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PlatformSecurityHealthResponse(BaseModel):
    status: str
    active_edition: Optional[str] = None
    rate_limiting_enforced: bool
    session_timeout_super_admin_minutes: int
    session_timeout_admin_minutes: int
    audit_log_immutability_active: bool
    two_person_dec017_active: bool
    database_engine: str
    database_alembic_head: str


