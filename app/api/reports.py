from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_active_user
from app.models.user import User
from app.schemas.reporting import (
    StatewideReportResponse,
    ZonalReportResponse,
    InstitutionalReportResponse,
)
from app.services.reporting_service import ReportingService
from app.services.export_excel_service import ExportExcelService
from app.services.export_pdf_service import ExportPdfService

router = APIRouter(prefix="/api/reports", tags=["Analytical Reports & Exports"])


# =============================================================================
# Analytical Reports (JSON)
# =============================================================================

@router.get("/statewide", response_model=StatewideReportResponse)
def get_statewide_report(
    edition_id: Optional[int] = Query(None, description="Competition edition ID"),
    zone_id: Optional[int] = Query(None, description="Optional zone filter"),
    department_id: Optional[int] = Query(None, description="Optional department filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Returns statewide analytical metrics. Restricted to Super Admin, State Director, Admin.
    """
    return ReportingService.get_statewide_report(
        db=db,
        user=current_user,
        edition_id=edition_id,
        zone_id=zone_id,
        department_id=department_id,
    )


@router.get("/zonal/{zone_id}", response_model=ZonalReportResponse)
def get_zonal_report(
    zone_id: int,
    edition_id: Optional[int] = Query(None, description="Competition edition ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Returns zonal analytical metrics. Restricted to Zonal Hosting Principal (own zone) and Admins.
    """
    return ReportingService.get_zonal_report(
        db=db,
        user=current_user,
        zone_id=zone_id,
        edition_id=edition_id,
    )


@router.get("/institutional/{institution_id}", response_model=InstitutionalReportResponse)
def get_institutional_report(
    institution_id: int,
    edition_id: Optional[int] = Query(None, description="Competition edition ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Returns institutional analytical metrics. Restricted to Principal (own college) and Admins.
    """
    return ReportingService.get_institutional_report(
        db=db,
        user=current_user,
        institution_id=institution_id,
        edition_id=edition_id,
    )


# =============================================================================
# Excel Exports (.xlsx)
# =============================================================================

@router.get("/export/excel/jury-scoring/{event_id}")
def export_jury_scoring_pad_excel(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads structured Jury Scoring Pad Excel sheet.
    """
    bio = ExportExcelService.export_jury_scoring_pads(db, event_id, current_user)
    filename = f"jury_scoring_pad_event_{event_id}.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel/master-roster/{event_id}")
def export_participant_master_roster_excel(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads participant master roster Excel sheet.
    """
    bio = ExportExcelService.export_participant_master_roster(db, event_id, current_user)
    filename = f"participant_roster_event_{event_id}.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel/ranked-results/{event_id}")
def export_ranked_results_excel(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads official ranked results with 110-mark rubric and tie-breakers.
    Confidential until officially published.
    """
    bio = ExportExcelService.export_ranked_results(db, event_id, current_user)
    filename = f"ranked_results_event_{event_id}.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel/statewide")
def export_statewide_summary_excel(
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads statewide summary report Excel workbook (Super Admin / Admin only).
    """
    bio = ExportExcelService.export_statewide_summary(db, current_user, edition_id)
    filename = f"statewide_summary_report.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel/zonal/{zone_id}")
def export_zonal_performance_excel(
    zone_id: int,
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads zonal performance report Excel workbook.
    """
    bio = ExportExcelService.export_zonal_performance(db, current_user, zone_id, edition_id)
    filename = f"zonal_performance_zone_{zone_id}.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/excel/institutional/{institution_id}")
def export_institutional_report_excel(
    institution_id: int,
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Downloads institutional report Excel workbook.
    """
    bio = ExportExcelService.export_institutional_report(db, current_user, institution_id, edition_id)
    filename = f"institutional_report_{institution_id}.xlsx"
    return StreamingResponse(
        bio,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# =============================================================================
# PDF Exports (.pdf)
# =============================================================================

@router.get("/export/pdf/statewide")
def export_statewide_summary_pdf(
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generates and downloads printable administrative statewide summary PDF.
    """
    bio = ExportPdfService.generate_statewide_summary_pdf(db, current_user, edition_id)
    filename = "statewide_summary_report.pdf"
    return StreamingResponse(
        bio,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf/zonal/{zone_id}")
def export_zonal_performance_pdf(
    zone_id: int,
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generates and downloads printable administrative zonal performance PDF.
    """
    bio = ExportPdfService.generate_zonal_performance_pdf(db, current_user, zone_id, edition_id)
    filename = f"zonal_performance_zone_{zone_id}.pdf"
    return StreamingResponse(
        bio,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf/institutional/{institution_id}")
def export_institutional_summary_pdf(
    institution_id: int,
    edition_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generates and downloads printable institutional summary PDF.
    """
    bio = ExportPdfService.generate_institutional_summary_pdf(db, current_user, institution_id, edition_id)
    filename = f"institutional_report_{institution_id}.pdf"
    return StreamingResponse(
        bio,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf/state-finale-manifest")
def export_state_finale_manifest_pdf(
    edition_id: Optional[int] = Query(None, description="Competition edition ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generates and downloads official Government-Formatted State Grand Finale Manifest PDF.
    Restricted to Super Admin, State Director, and Admin.
    """
    bio = ExportPdfService.generate_state_finale_manifest_pdf(db, current_user, edition_id)
    filename = "state_grand_finale_manifest.pdf"
    return StreamingResponse(
        bio,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf/zonal-ledger/{event_id}")
def export_zonal_evaluation_ledger_pdf(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generates and downloads official Government-Formatted Zonal Evaluation Ledger PDF.
    Restricted to Zonal Principal (assigned hosting institution) and State Directorate.
    """
    bio = ExportPdfService.generate_zonal_evaluation_ledger_pdf(db, current_user, event_id)
    filename = f"zonal_evaluation_ledger_event_{event_id}.pdf"
    return StreamingResponse(
        bio,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
