from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict


class DepartmentMetricItem(BaseModel):
    department_id: Optional[int] = None
    department_name: str
    total_projects: int
    approved_projects: int
    prototype_completed: int
    zonal_registered: int
    state_qualified: int


class InstitutionMetricItem(BaseModel):
    institution_id: int
    institution_name: str
    institution_code: Optional[str] = None
    zone_name: Optional[str] = None
    total_projects: int
    approved_projects: int
    prototype_completed: int
    zonal_registered: int
    state_qualified: int
    awards_count: int


class ZoneMetricItem(BaseModel):
    zone_id: int
    zone_code: str
    zone_name: str
    total_institutions: int
    total_projects: int
    approved_projects: int
    prototype_completed: int
    zonal_registered: int
    state_qualified: int


class ScoreBandItem(BaseModel):
    band_name: str  # e.g. "90 - 110 (Exceptional)", "75 - 89 (Distinction)", "50 - 74 (Pass)", "< 50 (Developing)"
    min_score: float
    max_score: float
    count: int
    percentage: float


class AwardMetricItem(BaseModel):
    award_name: str
    award_category: Optional[str] = None
    count: int


class StatewideReportResponse(BaseModel):
    edition_id: int
    edition_name: str
    generated_at: str
    total_proposed_projects: int
    total_approved_projects: int
    total_prototypes_completed: int
    total_zonal_registrations: int
    total_state_finalists: int
    total_awards_conferred: int
    total_institutions_participating: int
    zone_breakdown: List[ZoneMetricItem]
    institution_breakdown: List[InstitutionMetricItem]
    department_breakdown: List[DepartmentMetricItem]
    award_distribution: List[AwardMetricItem]

    model_config = ConfigDict(from_attributes=True)


class ZonalReportResponse(BaseModel):
    edition_id: int
    zone_id: int
    zone_name: str
    zone_code: str
    generated_at: str
    total_institutions: int
    total_projects: int
    approved_projects: int
    prototypes_completed: int
    zonal_registrations: int
    checked_in_participants: int
    state_qualified_count: int
    total_jury_assignments: int
    completed_evaluations: int
    evaluation_completion_rate: float
    scoring_distribution: List[ScoreBandItem]
    institution_breakdown: List[InstitutionMetricItem]
    state_finalists: List[Dict[str, Any]]

    model_config = ConfigDict(from_attributes=True)


class InstitutionalReportResponse(BaseModel):
    edition_id: int
    institution_id: int
    institution_name: str
    institution_code: Optional[str] = None
    zone_name: Optional[str] = None
    generated_at: str
    total_projects_proposed: int
    total_approved_projects: int
    total_returned_projects: int
    total_prototypes_completed: int
    total_zonal_registered: int
    total_state_qualified: int
    total_awards: int
    department_breakdown: List[DepartmentMetricItem]
    milestone_summary: Dict[str, int]
    qualification_summary: Dict[str, Any]

    model_config = ConfigDict(from_attributes=True)
