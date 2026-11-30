from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


class ValidatorReviewRequest(BaseModel):
    action: str = Field(..., description="Review decision: 'APPROVE', 'RETURN_FOR_CORRECTION', or 'REJECT'")
    remarks: Optional[str] = Field(None, description="Review remarks or mandatory justification")

    @model_validator(mode="after")
    def validate_action_and_remarks(self):
        act = self.action.strip().upper()
        if act not in ["APPROVE", "RETURN_FOR_CORRECTION", "REJECT"]:
            raise ValueError("Validator review action must be 'APPROVE', 'RETURN_FOR_CORRECTION', or 'REJECT'.")
        self.action = act

        if act in ["RETURN_FOR_CORRECTION", "REJECT"]:
            if not self.remarks or not self.remarks.strip():
                raise ValueError(f"Mandatory remarks/reason must be provided when choosing action '{act}'.")
            self.remarks = self.remarks.strip()
        elif self.remarks:
            self.remarks = self.remarks.strip()

        return self


class ValidatorAssignmentCreate(BaseModel):
    project_id: int
    validator_user_id: int
    reason: Optional[str] = Field(None, description="Reason for assignment or manual reassignment")


class ValidatorZoneMappingRequest(BaseModel):
    zone_ids: List[int] = Field(..., description="List of Zone IDs assigned to this Validator")


class ZoneBrief(BaseModel):
    id: int
    code: str
    name: str

    class Config:
        from_attributes = True


class ValidatorWorkloadItem(BaseModel):
    validator_id: int
    full_name: str
    email: str
    is_active: bool
    assigned_zones: List[ZoneBrief] = []
    active_workload: int
    total_reviewed: int

    class Config:
        from_attributes = True


class ValidatorProjectListItem(BaseModel):
    id: int
    permanent_project_id: Optional[str] = None
    title: str
    discipline: str
    status: str
    institution_id: int
    institution_name: str
    department_id: int
    department_name: str
    zone_id: int
    zone_code: str
    zone_name: str
    assigned_at: datetime
    is_resubmitted: bool = False
    returned_by_stage: Optional[str] = None
    principal_remarks: Optional[str] = None
    submitted_at: Optional[datetime] = None
    principal_approved_at: Optional[datetime] = None

    # Step 3 Additions: Versioning, Atomic Claim Lock, & SLA Queue Aging
    version_number: int = 1
    review_cycle: int = 1
    claimed_by_id: Optional[int] = None
    claimed_by_name: Optional[str] = None
    is_locked: bool = False
    lock_expires_at: Optional[datetime] = None
    hours_in_queue: float = 0.0
    sla_status: str = "FRESH"  # FRESH (<24h), ATTENTION (24-48h), OVERDUE (>48h)

    class Config:
        from_attributes = True


class ValidatorAssignmentResponse(BaseModel):
    id: int
    project_id: int
    validator_user_id: int
    validator_name: Optional[str] = None
    assigned_by_user_id: Optional[int] = None
    assigned_by_name: Optional[str] = None
    assigned_at: datetime
    is_active: bool
    reassigned_from_id: Optional[int] = None
    reassignment_reason: Optional[str] = None
    decision: Optional[str] = None
    decision_at: Optional[datetime] = None
    remarks: Optional[str] = None

    # Step 3 Review lock attributes
    claimed_by_validator_id: Optional[int] = None
    claimed_at: Optional[datetime] = None
    lock_expires_at: Optional[datetime] = None
    is_locked: bool = False

    class Config:
        from_attributes = True


# -----------------------------------------------------------------------------
# Step 3: Submission Versioning, Validation History & SLA Metrics Schemas
# -----------------------------------------------------------------------------

class SubmissionVersionBrief(BaseModel):
    id: int
    version_number: int
    submitted_by_user_id: int
    submitted_by_name: Optional[str] = None
    submitted_at: datetime
    title: str
    discipline: str
    submission_notes: Optional[str] = None
    is_current: bool

    class Config:
        from_attributes = True


class SubmissionVersionDetail(BaseModel):
    id: int
    project_id: int
    version_number: int
    submitted_by_user_id: int
    submitted_by_name: Optional[str] = None
    submitted_at: datetime
    title: str
    problem_statement: str
    proposed_solution: str
    objectives: str
    abstract: str
    discipline: str
    students: List[dict] = []
    mentor: Optional[dict] = None
    submission_notes: Optional[str] = None
    is_current: bool

    class Config:
        from_attributes = True


class ValidationHistoryItem(BaseModel):
    id: int
    project_id: int
    submission_version_id: Optional[int] = None
    version_number: Optional[int] = None
    review_cycle_number: int
    validator_id: int
    validator_name: Optional[str] = None
    decision: str
    remarks_text: str
    decided_at: datetime
    client_ip: Optional[str] = None

    class Config:
        from_attributes = True


class ClaimLockResponse(BaseModel):
    project_id: int
    assignment_id: int
    claimed_by_validator_id: int
    claimed_by_name: Optional[str] = None
    claimed_at: datetime
    lock_expires_at: datetime
    lease_minutes_remaining: float
    is_active: bool
    is_locked: bool = True


class QueueAgingMetricsResponse(BaseModel):
    total_pending: int
    fresh_under_24h: int
    attention_24_to_48h: int
    overdue_over_48h: int
    fresh_count: Optional[int] = None
    attention_count: Optional[int] = None
    overdue_count: Optional[int] = None
    sla_threshold_hours: int = 48
    avg_turnaround_hours: Optional[float] = None
    total_approved: int
    total_returned: int
    total_rejected: int
    zone_distribution: dict = {}

