import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from io import BytesIO
from datetime import datetime, timezone
from typing import List, Optional, Any, Dict
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.security import RoleEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, JuryEvaluation, EventAward
from app.models.project import Project, StudentMember, Mentor
from app.models.user import User
from app.services.reporting_service import ReportingService
from app.services.evaluation_service import OFFICIAL_RUBRIC

# Style helpers
HEADER_FILL = PatternFill(start_color="1A365D", end_color="1A365D", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
SUBHEADER_FILL = PatternFill(start_color="2B6CB0", end_color="2B6CB0", fill_type="solid")
SUBHEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
UNPUBLISHED_FILL = PatternFill(start_color="FFF5F5", end_color="FFF5F5", fill_type="solid")
UNPUBLISHED_FONT = Font(name="Calibri", size=11, bold=True, color="C53030")
PUBLISHED_FILL = PatternFill(start_color="F0FFF4", end_color="F0FFF4", fill_type="solid")
PUBLISHED_FONT = Font(name="Calibri", size=11, bold=True, color="22543D")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E0"),
    right=Side(style="thin", color="CBD5E0"),
    top=Side(style="thin", color="CBD5E0"),
    bottom=Side(style="thin", color="CBD5E0"),
)


def sanitize_val(val: Any) -> Any:
    """
    Prevents spreadsheet formula injection (CSV/Excel Formula Injection).
    Prefixes values starting with '=', '+', '-', '@', '\t', '\r' with single quote.
    """
    if isinstance(val, str):
        v = val.strip()
        if v.startswith(("=", "+", "-", "@", "\t", "\r")):
            return f"'{val}"
    return val


def auto_fit_columns(ws, min_width=12, max_width=45):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val_str = str(cell.value or "")
            if "\n" in val_str:
                val_str = max(val_str.split("\n"), key=len)
            max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, min_width), max_width)


class ExportExcelService:
    # -------------------------------------------------------------------------
    # 1. Jury Scoring Pads Export
    # -------------------------------------------------------------------------
    @staticmethod
    def export_jury_scoring_pads(db: Session, event_id: int, user: User) -> BytesIO:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail=f"Event ID {event_id} not found.")

        # Authorization: Admins, Zonal Principal (assigned zone), Juror (own assignments)
        query = db.query(JuryAssignment).filter(JuryAssignment.event_id == event_id)
        if user.role in [RoleEnum.JURY.value, "JURY", "JURY_MEMBER"]:
            query = query.filter(JuryAssignment.jury_user_id == user.id)
        elif user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if event.zone_id != user.assigned_zone_id:
                raise HTTPException(status_code=403, detail="Access denied to event in another zone.")
        elif user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(status_code=403, detail="Unauthorized to export jury scoring pads.")

        assignments = query.order_by(JuryAssignment.assigned_at.asc()).all()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Jury Scoring Pad"

        # Title block
        ws.append([sanitize_val(f"POLYTECHFEST 2026-27 — JURY SCORING PAD: {event.name}")])
        ws.append([sanitize_val(f"Generated at: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Event Type: {event.event_type}")])
        ws.append([])

        headers = [
            "Assignment ID",
            "Juror Name",
            "Project ID",
            "Project Title",
            "Discipline",
            "Institution",
            "Status",
            "Total Score (/110)",
            "C1 Need (30)",
            "C2 Novelty (20)",
            "C3 Tech (15)",
            "C4 Proto (15)",
            "C5 Impact (10)",
            "C6 Scale (10)",
            "C7 Cost (5)",
            "C8 Demo (5)",
            "Conflict Declared",
        ]
        ws.append(headers)

        header_row_idx = 4
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for a in assignments:
            eval_rec = db.query(JuryEvaluation).filter(JuryEvaluation.jury_assignment_id == a.id).first()
            p = a.project
            c_scores = {}
            if eval_rec:
                for cs in eval_rec.criterion_scores:
                    c_scores[cs.criterion_index] = float(cs.score_awarded)

            status_str = "Completed / Locked" if (eval_rec and eval_rec.is_locked) else ("Draft" if eval_rec else "Pending")
            total_sc = float(eval_rec.total_raw_score) if eval_rec else 0.0

            row = [
                a.id,
                sanitize_val(a.jury_user.full_name if a.jury_user else "N/A"),
                sanitize_val(p.permanent_project_id if p else "N/A"),
                sanitize_val(p.title if p else "N/A"),
                sanitize_val(p.discipline if p else "N/A"),
                sanitize_val(p.institution.name if p and p.institution else "N/A"),
                status_str,
                total_sc,
                c_scores.get(1, 0.0),
                c_scores.get(2, 0.0),
                c_scores.get(3, 0.0),
                c_scores.get(4, 0.0),
                c_scores.get(5, 0.0),
                c_scores.get(6, 0.0),
                c_scores.get(7, 0.0),
                c_scores.get(8, 0.0),
                "YES" if a.is_conflict_declared else "NO",
            ]
            ws.append(row)

        auto_fit_columns(ws)
        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 2. Participant Master Roster Export
    # -------------------------------------------------------------------------
    @staticmethod
    def export_participant_master_roster(db: Session, event_id: int, user: User) -> BytesIO:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail=f"Event ID {event_id} not found.")

        # Scoping: Super Admin, State Director, Admin, Zonal Principal (assigned zone), Principal (own college)
        query = db.query(EventRegistration).filter(EventRegistration.event_id == event_id)
        if user.role == RoleEnum.ZONAL_PRINCIPAL.value:
            if event.zone_id != user.assigned_zone_id:
                raise HTTPException(status_code=403, detail="Access denied: event is outside assigned zone.")
        elif user.role == RoleEnum.PRINCIPAL.value:
            subq = db.query(Project.id).filter(Project.institution_id == user.institution_id).subquery()
            query = query.filter(EventRegistration.project_id.in_(subq))
        elif user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.ADMIN.value, RoleEnum.STATE_DIRECTOR.value]:
            raise HTTPException(status_code=403, detail="Unauthorized to export participant master roster.")

        registrations = query.order_by(EventRegistration.stall_number.asc().nullslast(), EventRegistration.registered_at.asc()).all()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Participant Master Roster"

        ws.append([sanitize_val(f"POLYTECHFEST 2026-27 — PARTICIPANT MASTER ROSTER: {event.name}")])
        ws.append([sanitize_val(f"Generated at: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Total Entries: {len(registrations)}")])
        ws.append([])

        headers = [
            "Reg ID",
            "Stall No",
            "Project ID",
            "Project Title",
            "Discipline",
            "Institution",
            "Department",
            "Faculty Mentor",
            "Student Leader (1)",
            "Student Member (2)",
            "Student Member (3)",
            "Student Member (4)",
            "Student Member (5)",
            "Checked In",
            "Registration Status",
        ]
        ws.append(headers)

        header_row_idx = 4
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for r in registrations:
            p = r.project
            mentor = db.query(Mentor).filter(Mentor.project_id == p.id).first() if p else None
            students = db.query(StudentMember).filter(StudentMember.project_id == p.id).order_by(StudentMember.sequence_order.asc()).all() if p else []

            s_names = [sanitize_val(s.full_name) for s in students]
            while len(s_names) < 5:
                s_names.append("-")

            row = [
                r.id,
                sanitize_val(r.stall_number or "UNASSIGNED"),
                sanitize_val(p.permanent_project_id if p else "N/A"),
                sanitize_val(p.title if p else "N/A"),
                sanitize_val(p.discipline if p else "N/A"),
                sanitize_val(p.institution.name if p and p.institution else "N/A"),
                sanitize_val(p.department.name if p and p.department else "N/A"),
                sanitize_val(mentor.full_name if mentor else "N/A"),
                s_names[0],
                s_names[1],
                s_names[2],
                s_names[3],
                s_names[4],
                "YES" if r.is_checked_in else "NO",
                sanitize_val(r.registration_status),
            ]
            ws.append(row)

        auto_fit_columns(ws)
        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 3. Ranked Results Export (Fidelity to 110-mark Rubric & DEC-05 Cascade)
    # -------------------------------------------------------------------------
    @staticmethod
    def export_ranked_results(db: Session, event_id: int, user: User) -> BytesIO:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail=f"Event ID {event_id} not found.")

        # Confidentiality Check: If unpublished, ONLY Super Admin / State Director / Admin can download
        is_admin = user.role in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]
        if not event.is_results_published and not is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Official results for this event have not been published yet. Exports are confidential.",
            )

        registrations = (
            db.query(EventRegistration)
            .filter(EventRegistration.event_id == event_id)
            .order_by(
                EventRegistration.final_rank.asc().nullslast(),
                EventRegistration.final_unrounded_score.desc().nullslast(),
            )
            .all()
        )

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Ranked Results"

        # Watermark/Banner Header
        if event.is_results_published:
            banner_text = "OFFICIAL COMPETITION RESULTS — PUBLISHED"
            banner_fill = PUBLISHED_FILL
            banner_font = PUBLISHED_FONT
        else:
            banner_text = "CONFIDENTIAL INTERNAL DRAFT — UNPUBLISHED RESULTS (RESTRICTED ACCESS)"
            banner_fill = UNPUBLISHED_FILL
            banner_font = UNPUBLISHED_FONT

        ws.append([banner_text])
        ws.append([sanitize_val(f"Event: {event.name} ({event.event_type}) | Published At: {event.results_published_at.strftime('%Y-%m-%d %H:%M UTC') if event.results_published_at else 'UNPUBLISHED'}")])
        ws.append([sanitize_val(f"Report Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Generated By: {user.full_name} ({user.role})")])
        ws.append([])

        banner_cell = ws.cell(row=1, column=1)
        banner_cell.fill = banner_fill
        banner_cell.font = banner_font

        headers = [
            "Rank",
            "Project ID",
            "Project Title",
            "Discipline",
            "Institution",
            "Department",
            "Official Score (/110)",
        ]
        if is_admin:
            headers.extend([
                "Unrounded Score",
                "Tie-Breaker C1",
                "Tie-Breaker C2",
                "Tie-Breaker C4",
            ])
        headers.extend([
            "Award Conferred",
            "State Qualified",
            "Quorum Met",
            "Evaluations Count",
        ])

        ws.append(headers)
        header_row_idx = 5
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for r in registrations:
            p = r.project
            evals = [e for e in r.evaluations if e.is_locked and not e.is_draft]
            q_met = len(evals) >= event.required_jury_count

            # Tie breaker calculations
            c1_scores, c2_scores, c4_scores = [], [], []
            for e in evals:
                for cs in e.criterion_scores:
                    if cs.criterion_index == 1:
                        c1_scores.append(float(cs.score_awarded))
                    elif cs.criterion_index == 2:
                        c2_scores.append(float(cs.score_awarded))
                    elif cs.criterion_index == 4:
                        c4_scores.append(float(cs.score_awarded))

            row = [
                r.final_rank if r.final_rank is not None else "Unranked",
                sanitize_val(p.permanent_project_id if p else "N/A"),
                sanitize_val(p.title if p else "N/A"),
                sanitize_val(p.discipline if p else "N/A"),
                sanitize_val(p.institution.name if p and p.institution else "N/A"),
                sanitize_val(p.department.name if p and p.department else "N/A"),
                float(r.final_aggregate_score) if r.final_aggregate_score is not None else 0.0,
            ]
            if is_admin:
                row.extend([
                    float(r.final_unrounded_score) if r.final_unrounded_score is not None else 0.0,
                    round(sum(c1_scores) / len(c1_scores), 2) if c1_scores else 0.0,
                    round(sum(c2_scores) / len(c2_scores), 2) if c2_scores else 0.0,
                    round(sum(c4_scores) / len(c4_scores), 2) if c4_scores else 0.0,
                ])
            row.extend([
                sanitize_val(r.award_title or "None"),
                "YES" if r.is_qualified_for_state else "NO",
                "YES" if q_met else "NO",
                len(evals),
            ])
            ws.append(row)

        auto_fit_columns(ws)
        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 4. Statewide Summary Export
    # -------------------------------------------------------------------------
    @staticmethod
    def export_statewide_summary(db: Session, user: User, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_statewide_report(db, user, edition_id)

        wb = openpyxl.Workbook()

        # Sheet 1: Executive Summary
        ws1 = wb.active
        ws1.title = "Executive Summary"
        ws1.append([sanitize_val(f"POLYTECHFEST 2026-27 — STATEWIDE EXECUTIVE REPORT")])
        ws1.append([sanitize_val(f"Edition: {report.edition_name} | Generated At: {report.generated_at}")])
        ws1.append([])

        summary_metrics = [
            ("Total Projects Proposed", report.total_proposed_projects),
            ("Total Approved Projects", report.total_approved_projects),
            ("Functional Prototypes Built", report.total_prototypes_completed),
            ("Zonal Registrations", report.total_zonal_registrations),
            ("State Grand Finale Finalists", report.total_state_finalists),
            ("Total Awards Conferred", report.total_awards_conferred),
            ("Participating Institutions", report.total_institutions_participating),
        ]
        ws1.append(["Metric", "Count"])
        for col_idx in [1, 2]:
            cell = ws1.cell(row=4, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT

        for item, count in summary_metrics:
            ws1.append([sanitize_val(item), count])
        auto_fit_columns(ws1)

        # Sheet 2: Zone Breakdown
        ws2 = wb.create_sheet(title="Zone Breakdown")
        ws2.append([sanitize_val("Zone Breakdown")])
        ws2.append([])
        z_headers = ["Zone Code", "Zone Name", "Institutions", "Total Projects", "Approved", "Prototypes Built", "Zonal Registered", "State Finalists"]
        ws2.append(z_headers)
        for col_idx in range(1, len(z_headers) + 1):
            cell = ws2.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for z in report.zone_breakdown:
            ws2.append([sanitize_val(z.zone_code), sanitize_val(z.zone_name), z.total_institutions, z.total_projects, z.approved_projects, z.prototype_completed, z.zonal_registered, z.state_qualified])
        auto_fit_columns(ws2)

        # Sheet 3: Institution Breakdown
        ws3 = wb.create_sheet(title="Institution Breakdown")
        ws3.append([sanitize_val("Institution Breakdown")])
        ws3.append([])
        i_headers = ["Institution Code", "Institution Name", "Zone", "Total Projects", "Approved", "Prototypes", "Zonal Registered", "State Finalists", "Awards"]
        ws3.append(i_headers)
        for col_idx in range(1, len(i_headers) + 1):
            cell = ws3.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for i in report.institution_breakdown:
            ws3.append([sanitize_val(i.institution_code or "N/A"), sanitize_val(i.institution_name), sanitize_val(i.zone_name or "N/A"), i.total_projects, i.approved_projects, i.prototype_completed, i.zonal_registered, i.state_qualified, i.awards_count])
        auto_fit_columns(ws3)

        # Sheet 4: Department Breakdown
        ws4 = wb.create_sheet(title="Department Breakdown")
        ws4.append([sanitize_val("Department Breakdown")])
        ws4.append([])
        d_headers = ["Department Name", "Total Projects", "Approved", "Prototypes Built", "Zonal Registered", "State Finalists"]
        ws4.append(d_headers)
        for col_idx in range(1, len(d_headers) + 1):
            cell = ws4.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for d in report.department_breakdown:
            ws4.append([sanitize_val(d.department_name), d.total_projects, d.approved_projects, d.prototype_completed, d.zonal_registered, d.state_qualified])
        auto_fit_columns(ws4)

        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 5. Zonal Performance Export
    # -------------------------------------------------------------------------
    @staticmethod
    def export_zonal_performance(db: Session, user: User, zone_id: int, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_zonal_report(db, user, zone_id, edition_id)

        wb = openpyxl.Workbook()

        # Sheet 1: Zonal Summary
        ws1 = wb.active
        ws1.title = "Zonal Summary"
        ws1.append([sanitize_val(f"POLYTECHFEST 2026-27 — ZONAL PERFORMANCE: {report.zone_name} ({report.zone_code})")])
        ws1.append([sanitize_val(f"Generated At: {report.generated_at}")])
        ws1.append([])

        z_metrics = [
            ("Total Participating Institutions", report.total_institutions),
            ("Total Projects Proposed", report.total_projects),
            ("Approved for Development", report.approved_projects),
            ("Functional Prototypes Built", report.prototypes_completed),
            ("Zonal Event Registrations", report.zonal_registrations),
            ("Checked In Participants", report.checked_in_participants),
            ("State Qualified Finalists", report.state_qualified_count),
            ("Total Jury Assignments", report.total_jury_assignments),
            ("Completed Jury Evaluations", report.completed_evaluations),
            ("Evaluation Completion Rate (%)", f"{report.evaluation_completion_rate}%"),
        ]
        ws1.append(["Metric", "Value"])
        for col_idx in [1, 2]:
            cell = ws1.cell(row=4, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT

        for k, v in z_metrics:
            ws1.append([sanitize_val(k), sanitize_val(str(v))])
        auto_fit_columns(ws1)

        # Sheet 2: Scoring Distribution
        ws2 = wb.create_sheet(title="Scoring Distribution")
        ws2.append([sanitize_val(f"Scoring Distribution — 110-Point Scale")])
        ws2.append([])
        sd_headers = ["Score Band", "Min Score", "Max Score", "Count", "Percentage (%)"]
        ws2.append(sd_headers)
        for col_idx in range(1, len(sd_headers) + 1):
            cell = ws2.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for b in report.scoring_distribution:
            ws2.append([sanitize_val(b.band_name), b.min_score, b.max_score, b.count, f"{b.percentage}%"])
        auto_fit_columns(ws2)

        # Sheet 3: Institution Performance
        ws3 = wb.create_sheet(title="Institutions")
        ws3.append([sanitize_val("Participating Institutions in Zone")])
        ws3.append([])
        inst_headers = ["Institution Code", "Institution Name", "Projects", "Approved", "Prototypes", "Registered", "Qualified", "Awards"]
        ws3.append(inst_headers)
        for col_idx in range(1, len(inst_headers) + 1):
            cell = ws3.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for i in report.institution_breakdown:
            ws3.append([sanitize_val(i.institution_code or "N/A"), sanitize_val(i.institution_name), i.total_projects, i.approved_projects, i.prototype_completed, i.zonal_registered, i.state_qualified, i.awards_count])
        auto_fit_columns(ws3)

        # Sheet 4: State Finalists
        ws4 = wb.create_sheet(title="State Finalists")
        ws4.append([sanitize_val("Qualified State Finalists from Zone")])
        ws4.append([])
        sf_headers = ["Rank", "Project ID", "Title", "Institution", "Department", "Aggregate Score", "Award"]
        ws4.append(sf_headers)
        for col_idx in range(1, len(sf_headers) + 1):
            cell = ws4.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for sf in report.state_finalists:
            ws4.append([sf.get("rank"), sanitize_val(sf.get("permanent_project_id")), sanitize_val(sf.get("title")), sanitize_val(sf.get("institution")), sanitize_val(sf.get("department")), sf.get("aggregate_score"), sanitize_val(sf.get("award") or "None")])
        auto_fit_columns(ws4)

        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 6. Institutional Report Export
    # -------------------------------------------------------------------------
    @staticmethod
    def export_institutional_report(db: Session, user: User, institution_id: int, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_institutional_report(db, user, institution_id, edition_id)

        wb = openpyxl.Workbook()

        # Sheet 1: Institutional Summary
        ws1 = wb.active
        ws1.title = "Institutional Summary"
        ws1.append([sanitize_val(f"POLYTECHFEST 2026-27 — INSTITUTIONAL REPORT: {report.institution_name}")])
        ws1.append([sanitize_val(f"Code: {report.institution_code or 'N/A'} | Zone: {report.zone_name or 'N/A'} | Generated: {report.generated_at}")])
        ws1.append([])

        i_metrics = [
            ("Total Projects Proposed", report.total_projects_proposed),
            ("Approved for Development", report.total_approved_projects),
            ("Returned for Correction", report.total_returned_projects),
            ("Functional Prototypes Built", report.total_prototypes_completed),
            ("Zonal Event Registered", report.total_zonal_registered),
            ("State Event Qualified", report.total_state_qualified),
            ("Total Awards Won", report.total_awards),
        ]
        ws1.append(["Metric", "Count"])
        for col_idx in [1, 2]:
            cell = ws1.cell(row=4, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT

        for k, v in i_metrics:
            ws1.append([sanitize_val(k), v])
        auto_fit_columns(ws1)

        # Sheet 2: Department Breakdown
        ws2 = wb.create_sheet(title="Departments")
        ws2.append([sanitize_val("Department Breakdown")])
        ws2.append([])
        d_headers = ["Department", "Proposed", "Approved", "Prototypes Built", "Zonal Registered", "State Qualified"]
        ws2.append(d_headers)
        for col_idx in range(1, len(d_headers) + 1):
            cell = ws2.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for d in report.department_breakdown:
            ws2.append([sanitize_val(d.department_name), d.total_projects, d.approved_projects, d.prototype_completed, d.zonal_registered, d.state_qualified])
        auto_fit_columns(ws2)

        # Sheet 3: Lifecycle Milestone Breakdown
        ws3 = wb.create_sheet(title="Milestones")
        ws3.append([sanitize_val("Lifecycle Milestone Stage Breakdown")])
        ws3.append([])
        m_headers = ["Lifecycle Status", "Projects Count"]
        ws3.append(m_headers)
        for col_idx in range(1, len(m_headers) + 1):
            cell = ws3.cell(row=3, column=col_idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        for stage, count in report.milestone_summary.items():
            ws3.append([sanitize_val(stage), count])
        auto_fit_columns(ws3)

        bio = BytesIO()
        wb.save(bio)
        bio.seek(0)
        return bio
