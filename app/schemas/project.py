from datetime import datetime
from typing import Optional, List, Union
from pydantic import BaseModel, Field, EmailStr, model_validator, field_validator


# -------------------------------------------------------------
# Student & Mentor Schemas
# -------------------------------------------------------------
class StudentMemberCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150, description="Full legal name of the student")
    enrollment_no: Optional[str] = Field(None, max_length=50, description="Official polytechnic roll/registration number")
    semester: Optional[str] = Field(None, max_length=20, description="Semester of study (e.g., '5th Sem', '6th Sem')")
    email: Optional[EmailStr] = Field(None, description="Confidential email address")
    phone: Optional[str] = Field(None, max_length=30, description="Confidential contact phone number")
    sequence_order: int = Field(default=1, ge=1, le=5, description="Team member sequence number 1 to 5")

    @field_validator("enrollment_no", "semester", "email", "phone", mode="before")
    @classmethod
    def empty_str_to_none_student(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v


class StudentMemberResponse(BaseModel):
    id: int
    full_name: str
    enrollment_no: Optional[str] = None
    semester: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    sequence_order: int

    class Config:
        from_attributes = True


class MentorCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150, description="Full name of the faculty mentor")
    designation: Optional[str] = Field(None, max_length=100, description="e.g. Lecturer, Senior Lecturer, Selection Grade")
    department: Optional[str] = Field(None, max_length=100, description="Faculty department name")
    email: Optional[EmailStr] = Field(None, description="Confidential mentor email")
    phone: Optional[str] = Field(None, max_length=30, description="Confidential mentor phone")

    @field_validator("designation", "department", "email", "phone", mode="before")
    @classmethod
    def empty_str_to_none_mentor(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v


class MentorResponse(BaseModel):
    id: int
    full_name: str
    designation: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# Project Creation & Update Schemas
# -------------------------------------------------------------
class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=255, description="Title of the project")
    problem_statement: str = Field(..., min_length=20, description="Clear description of the real-world problem or need addressed")
    proposed_solution: str = Field(..., min_length=20, description="Proposed technical solution or methodology")
    objectives: str = Field(..., min_length=10, description="Key measurable objectives")
    abstract: str = Field(..., min_length=20, description="Executive project summary")
    discipline: str = Field(..., min_length=2, max_length=100, description="Academic branch, e.g. Computer Science, Mechanical Eng")
    is_declaration_accepted: bool = Field(default=False, description="HoS declaration of original academic work")

    students: List[StudentMemberCreate] = Field(..., description="Student team members (strictly 3 to 5 members)")
    mentor: MentorCreate = Field(..., description="Single designated faculty mentor")

    @model_validator(mode="after")
    def validate_team_bounds(self):
        # Strict FRS rule: minimum 3 and maximum 5 students per team
        if len(self.students) < 3 or len(self.students) > 5:
            raise ValueError(f"Team must consist of between 3 and 5 student members. Provided: {len(self.students)}")
        return self


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=5, max_length=255)
    problem_statement: Optional[str] = Field(None, min_length=20)
    proposed_solution: Optional[str] = Field(None, min_length=20)
    objectives: Optional[str] = Field(None, min_length=10)
    abstract: Optional[str] = Field(None, min_length=20)
    discipline: Optional[str] = Field(None, min_length=2, max_length=100)
    is_declaration_accepted: Optional[bool] = None

    students: Optional[List[StudentMemberCreate]] = None
    mentor: Optional[MentorCreate] = None

    @model_validator(mode="after")
    def validate_team_bounds(self):
        if self.students is not None:
            if len(self.students) < 3 or len(self.students) > 5:
                raise ValueError(f"Team must consist of between 3 and 5 student members. Provided: {len(self.students)}")
        return self


# -------------------------------------------------------------
# Principal Institutional Review Schema
# -------------------------------------------------------------
class PrincipalReviewRequest(BaseModel):
    action: str = Field(..., description="'APPROVE' or 'RETURN_FOR_CORRECTION'")
    remarks: Optional[str] = Field(None, description="Remarks or feedback from the Principal")

    @model_validator(mode="after")
    def validate_action_and_remarks(self):
        act = self.action.strip().upper()
        if act not in ["APPROVE", "RETURN_FOR_CORRECTION", "REJECT"]:
            raise ValueError("Review action must be 'APPROVE' or 'RETURN_FOR_CORRECTION'.")
        if act == "RETURN_FOR_CORRECTION" and (not self.remarks or not self.remarks.strip()):
            raise ValueError("Mandatory remarks/reason must be provided when returning a project for correction.")
        return self


# -------------------------------------------------------------
# Weekly Progress Tracking Schemas (Phase 6)
# -------------------------------------------------------------
class ProgressUpdateCreate(BaseModel):
    status_reported: str = Field(..., description="Reported project lifecycle status")
    progress_remarks: Optional[str] = Field(None, description="Weekly progress narrative / summary")
    remarks: Optional[str] = Field(None, description="Alternative field for progress remarks")
    achievements: Optional[str] = Field(None, description="Key achievements this reporting cycle")
    challenges: Optional[str] = Field(None, description="Technical challenges, blockers, or supply delays")
    is_prototype_built: bool = Field(default=False, description="Flag indicating Functional Prototype Built milestone reached")

    @model_validator(mode="after")
    def populate_remarks(self):
        if not self.progress_remarks and self.remarks:
            self.progress_remarks = self.remarks
        if not self.progress_remarks or len(self.progress_remarks.strip()) == 0:
            raise ValueError("Field 'progress_remarks' or 'remarks' is required.")
        return self


class ProgressUpdateResponse(BaseModel):
    id: int
    project_id: int
    submitted_by_user_id: int
    submitted_by_name: Optional[str] = None
    status_reported: str
    progress_remarks: str
    remarks: Optional[str] = None
    achievements: Optional[str] = None
    challenges: Optional[str] = None
    has_attachment: bool = False
    attachment_filename: Optional[str] = None
    attachment_download_url: Optional[str] = None
    attachment_path: Optional[str] = None
    is_prototype_built: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# Dashboard KPI Overview Schema (Phase 6)
# -------------------------------------------------------------
class DashboardMetricsResponse(BaseModel):
    total_projects: int
    draft_count: int
    under_review_count: int
    approved_count: int
    in_development_count: int
    prototype_built_count: int
    ready_exhibition_count: int
    overdue_count: int
    user_role: str
    scope_type: str = "STATE"
    scope_name: str



# -------------------------------------------------------------
# Project Responses
# -------------------------------------------------------------
class ProjectSummaryResponse(BaseModel):
    id: int
    permanent_project_id: Optional[str] = None
    title: str
    discipline: str
    status: str
    institution_id: int
    institution_name: Optional[str] = None
    department_id: int
    department_name: Optional[str] = None
    hos_user_id: int
    hos_name: Optional[str] = None
    student_count: int
    mentor_name: Optional[str] = None
    qr_code_url: Optional[str] = None
    prototype_built_milestone: bool = False
    is_overdue: bool = False
    days_since_last_update: Optional[int] = None
    last_progress_update_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    principal_approved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectDetailResponse(BaseModel):
    id: int
    edition_id: int
    permanent_project_id: Optional[str] = None
    title: str
    problem_statement: str
    proposed_solution: str
    objectives: str
    abstract: str
    discipline: str
    status: str
    qr_code_url: Optional[str] = None
    prototype_built_milestone: bool = False
    prototype_built_at: Optional[datetime] = None
    is_overdue: bool = False
    days_since_last_update: Optional[int] = None
    last_progress_update_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    principal_approved_at: Optional[datetime] = None
    principal_remarks: Optional[str] = None
    assigned_validator_id: Optional[int] = None
    returned_by_stage: Optional[str] = None
    validator_remarks: Optional[str] = None
    validator_approved_at: Optional[datetime] = None

    institution_id: int
    institution_code: Optional[str] = None
    institution_name: Optional[str] = None
    department_id: int
    department_code: Optional[str] = None
    department_name: Optional[str] = None
    zone_code: Optional[str] = None
    zone_name: Optional[str] = None
    district_id: Optional[int] = None
    district_name: Optional[str] = None

    hos_user_id: int
    hos_name: Optional[str] = None

    students: List[StudentMemberResponse] = []
    mentor: Optional[MentorResponse] = None
    progress_updates: List[ProgressUpdateResponse] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# -------------------------------------------------------------
# Public Allowlist Response (STRICT PRIVACY PROTECTION)
# -------------------------------------------------------------
class PublicProjectResponse(BaseModel):
    permanent_project_id: str
    title: str
    abstract: str
    discipline: str
    status: str
    institution_name: str
    department_name: str
    zone_name: str
    qr_code_url: Optional[str] = None
    prototype_built_milestone: bool

    # STRICT PRIVACY INVARIANT: Student and mentor names only!
    # No phone numbers, email addresses, internal remarks, or drafts.
    student_names: List[str]
    mentor_name: Optional[str] = None
    mentor_designation: Optional[str] = None


class MemberSubstitutionRequest(BaseModel):
    old_student_id: int
    new_name: Optional[str] = None
    new_full_name: Optional[str] = None
    new_roll_number: Optional[str] = None
    new_enrollment_no: Optional[str] = None
    new_email: Optional[str] = None
    new_phone: Optional[str] = None
    new_semester: Optional[Union[str, int]] = None
    reason: str

    @model_validator(mode="after")
    def validate_names(self):
        if not self.new_name and not self.new_full_name:
            raise ValueError("Field 'new_name' or 'new_full_name' is required.")
        if not self.new_name:
            self.new_name = self.new_full_name
        if not self.new_roll_number and self.new_enrollment_no:
            self.new_roll_number = self.new_enrollment_no
        return self
