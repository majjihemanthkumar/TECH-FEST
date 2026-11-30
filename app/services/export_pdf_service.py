import os
from io import BytesIO
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.pdfgen import canvas
from reportlab import rl_config

rl_config.pageCompression = 0

from app.core.security import RoleEnum
from app.models.user import User
from app.models.edition import Edition
from app.models.project import Project, LifecycleStatusEnum
from app.models.event import Event, EventRegistration, EventTypeEnum
from app.models.evaluation import JuryAssignment, EventAward
from app.services.reporting_service import ReportingService


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and draw total page numbers
    along with administrative header and footer metadata.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(colors.HexColor("#718096"))

        # Running Top Header
        self.drawString(40, 805, "POLYTECHFEST 2026-27 — ADMINISTRATIVE ANALYTICAL REPORT")
        self.setFont("Helvetica-Oblique", 7)
        self.drawRightString(555, 805, "[PLACEHOLDER ASSETS — PENDING OFFICIAL DTE ENDORSEMENT]")

        # Top border rule
        self.setStrokeColor(colors.HexColor("#CBD5E0"))
        self.setLineWidth(0.5)
        self.line(40, 798, 555, 798)

        # Running Footer
        self.line(40, 45, 555, 45)
        self.setFont("Helvetica", 7)
        self.drawString(40, 32, "Confidential — Generated for Authorized Administrative Use Only")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(555, 32, page_str)

        self.restoreState()


class ExportPdfService:
    @staticmethod
    def _create_styles():
        styles = getSampleStyleSheet()
        normal = styles["Normal"]

        title_style = ParagraphStyle(
            "ReportTitle",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#1A365D"),
            spaceAfter=6,
        )
        subtitle_style = ParagraphStyle(
            "ReportSubtitle",
            parent=normal,
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#4A5568"),
            spaceAfter=12,
        )
        h2_style = ParagraphStyle(
            "SectionHeader",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#2B6CB0"),
            spaceBefore=12,
            spaceAfter=6,
        )
        cell_style = ParagraphStyle(
            "TableCell",
            parent=normal,
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#2D3748"),
        )
        cell_header_style = ParagraphStyle(
            "TableHeader",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white,
        )
        notice_style = ParagraphStyle(
            "NoticeBox",
            parent=normal,
            fontName="Helvetica-Oblique",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#742A2A"),
        )
        gov_header_1 = ParagraphStyle(
            "GovHeader1",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            alignment=1,
            textColor=colors.HexColor("#1A365D"),
        )
        gov_header_2 = ParagraphStyle(
            "GovHeader2",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            alignment=1,
            textColor=colors.HexColor("#2D3748"),
        )
        gov_title = ParagraphStyle(
            "GovTitle",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            alignment=1,
            textColor=colors.HexColor("#2B6CB0"),
        )
        gov_subtitle = ParagraphStyle(
            "GovSubtitle",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            alignment=1,
            textColor=colors.HexColor("#4A5568"),
        )
        sig_block = ParagraphStyle(
            "SigBlock",
            parent=normal,
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            alignment=1,
            textColor=colors.HexColor("#2D3748"),
        )

        return {
            "title": title_style,
            "subtitle": subtitle_style,
            "h2": h2_style,
            "cell": cell_style,
            "cell_header": cell_header_style,
            "notice": notice_style,
            "gov_header_1": gov_header_1,
            "gov_header_2": gov_header_2,
            "gov_title": gov_title,
            "gov_subtitle": gov_subtitle,
            "sig_block": sig_block,
        }

    # -------------------------------------------------------------------------
    # 1. Statewide Analytical Summary PDF
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_statewide_summary_pdf(db: Session, user: User, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_statewide_report(db, user, edition_id)
        styles = ExportPdfService._create_styles()

        bio = BytesIO()
        doc = SimpleDocTemplate(
            bio,
            pagesize=A4,
            leftMargin=40,
            rightMargin=40,
            topMargin=55,
            bottomMargin=55,
        )
        elements = []

        # Title Block
        elements.append(Paragraph("POLYTECHFEST 2026–27", styles["title"]))
        elements.append(Paragraph(f"Statewide Analytical Executive Report — {report.edition_name}", styles["subtitle"]))
        elements.append(Paragraph(
            f"<b>Generation Timestamp:</b> {report.generated_at} | <b>Generated By:</b> {user.full_name} ({user.role})<br/>"
            f"<b>Scope:</b> All Participating Polytechnic Institutions Across Andhra Pradesh",
            styles["cell"]
        ))
        elements.append(Spacer(1, 10))

        # Notice Box
        notice_data = [[
            Paragraph(
                "<b>Administrative Notice:</b> This document contains verified real-time platform metrics. "
                "Official emblem, department seal and Directorate signatures are pending formal departmental clearance.",
                styles["notice"]
            )
        ]]
        notice_table = Table(notice_data, colWidths=[515])
        notice_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF5F5")),
            ("BORDER", (0, 0), (-1, -1), 0.5, colors.HexColor("#FEB2B2")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        elements.append(notice_table)
        elements.append(Spacer(1, 12))

        # Executive Totals Summary Table
        elements.append(Paragraph("1. Statewide Participation & Milestone Attainment", styles["h2"]))
        summary_data = [
            [Paragraph("Key Performance Indicator", styles["cell_header"]), Paragraph("Count / Metric", styles["cell_header"])],
            [Paragraph("Total Project Proposals Submitted", styles["cell"]), Paragraph(str(report.total_proposed_projects), styles["cell"])],
            [Paragraph("Projects Approved for Active Development", styles["cell"]), Paragraph(str(report.total_approved_projects), styles["cell"])],
            [Paragraph("Functional Prototype Milestone Completed", styles["cell"]), Paragraph(str(report.total_prototypes_completed), styles["cell"])],
            [Paragraph("Total Registrations for Zonal Events", styles["cell"]), Paragraph(str(report.total_zonal_registrations), styles["cell"])],
            [Paragraph("State Grand Finale Finalists Selected", styles["cell"]), Paragraph(str(report.total_state_finalists), styles["cell"])],
            [Paragraph("Total State & Zonal Awards Conferred", styles["cell"]), Paragraph(str(report.total_awards_conferred), styles["cell"])],
            [Paragraph("Total Participating Polytechnic Institutions", styles["cell"]), Paragraph(str(report.total_institutions_participating), styles["cell"])],
        ]
        t1 = Table(summary_data, colWidths=[380, 135])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t1)
        elements.append(Spacer(1, 14))

        # Zone Breakdown Table
        elements.append(Paragraph("2. Competition Zone Distribution", styles["h2"]))
        zone_data = [
            [
                Paragraph("Zone Code", styles["cell_header"]),
                Paragraph("Zone Name", styles["cell_header"]),
                Paragraph("Institutions", styles["cell_header"]),
                Paragraph("Proposed", styles["cell_header"]),
                Paragraph("Approved", styles["cell_header"]),
                Paragraph("Prototypes", styles["cell_header"]),
                Paragraph("Zonal Reg", styles["cell_header"]),
                Paragraph("Finalists", styles["cell_header"]),
            ]
        ]
        for z in report.zone_breakdown:
            zone_data.append([
                Paragraph(z.zone_code, styles["cell"]),
                Paragraph(z.zone_name, styles["cell"]),
                Paragraph(str(z.total_institutions), styles["cell"]),
                Paragraph(str(z.total_projects), styles["cell"]),
                Paragraph(str(z.approved_projects), styles["cell"]),
                Paragraph(str(z.prototype_completed), styles["cell"]),
                Paragraph(str(z.zonal_registered), styles["cell"]),
                Paragraph(str(z.state_qualified), styles["cell"]),
            ])
        t2 = Table(zone_data, colWidths=[55, 110, 60, 55, 55, 60, 60, 60])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(t2)

        doc.build(elements, canvasmaker=NumberedCanvas)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 2. Zonal Performance Summary PDF
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_zonal_performance_pdf(db: Session, user: User, zone_id: int, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_zonal_report(db, user, zone_id, edition_id)
        styles = ExportPdfService._create_styles()

        bio = BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=55, bottomMargin=55)
        elements = []

        elements.append(Paragraph("POLYTECHFEST 2026–27", styles["title"]))
        elements.append(Paragraph(f"Zonal Performance Report — {report.zone_name} ({report.zone_code})", styles["subtitle"]))
        elements.append(Paragraph(
            f"<b>Generated At:</b> {report.generated_at} | <b>Authorizing User:</b> {user.full_name} ({user.role})<br/>"
            f"<b>Total Participating Colleges:</b> {report.total_institutions} | <b>Zonal Registrations:</b> {report.zonal_registrations}",
            styles["cell"]
        ))
        elements.append(Spacer(1, 10))

        # Metrics Table
        z_data = [
            [Paragraph("Zonal Performance Indicator", styles["cell_header"]), Paragraph("Recorded Metric", styles["cell_header"])],
            [Paragraph("Total Projects Proposed in Zone", styles["cell"]), Paragraph(str(report.total_projects), styles["cell"])],
            [Paragraph("Approved for Development", styles["cell"]), Paragraph(str(report.approved_projects), styles["cell"])],
            [Paragraph("Functional Prototypes Built", styles["cell"]), Paragraph(str(report.prototypes_completed), styles["cell"])],
            [Paragraph("Registered for Zonal Competition", styles["cell"]), Paragraph(str(report.zonal_registrations), styles["cell"])],
            [Paragraph("Venue Check-in Completed", styles["cell"]), Paragraph(str(report.checked_in_participants), styles["cell"])],
            [Paragraph("State Grand Finale Finalists", styles["cell"]), Paragraph(str(report.state_qualified_count), styles["cell"])],
            [Paragraph("Jury Evaluations Completed", styles["cell"]), Paragraph(f"{report.completed_evaluations} / {report.total_jury_assignments} ({report.evaluation_completion_rate}%)", styles["cell"])],
        ]
        t1 = Table(z_data, colWidths=[380, 135])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t1)
        elements.append(Spacer(1, 14))

        # Scoring Distribution Table
        elements.append(Paragraph("Scoring Distribution (110-Mark Rubric)", styles["h2"]))
        sd_data = [
            [
                Paragraph("Score Band", styles["cell_header"]),
                Paragraph("Range", styles["cell_header"]),
                Paragraph("Project Count", styles["cell_header"]),
                Paragraph("Percentage", styles["cell_header"]),
            ]
        ]
        for b in report.scoring_distribution:
            sd_data.append([
                Paragraph(b.band_name, styles["cell"]),
                Paragraph(f"{b.min_score} - {b.max_score}", styles["cell"]),
                Paragraph(str(b.count), styles["cell"]),
                Paragraph(f"{b.percentage}%", styles["cell"]),
            ])
        t2 = Table(sd_data, colWidths=[200, 115, 100, 100])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t2)

        doc.build(elements, canvasmaker=NumberedCanvas)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 3. Institutional Summary PDF
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_institutional_summary_pdf(db: Session, user: User, institution_id: int, edition_id: Optional[int] = None) -> BytesIO:
        report = ReportingService.get_institutional_report(db, user, institution_id, edition_id)
        styles = ExportPdfService._create_styles()

        bio = BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=55, bottomMargin=55)
        elements = []

        elements.append(Paragraph("POLYTECHFEST 2026–27", styles["title"]))
        elements.append(Paragraph(f"Institutional Performance Report — {report.institution_name}", styles["subtitle"]))
        elements.append(Paragraph(
            f"<b>Code:</b> {report.institution_code or 'N/A'} | <b>Zone:</b> {report.zone_name or 'N/A'}<br/>"
            f"<b>Generated At:</b> {report.generated_at} | <b>Authorized Scope:</b> Institution-Exclusive",
            styles["cell"]
        ))
        elements.append(Spacer(1, 10))

        # Metrics
        i_data = [
            [Paragraph("Institutional Metric", styles["cell_header"]), Paragraph("Value", styles["cell_header"])],
            [Paragraph("Total Proposals Submitted by HoS", styles["cell"]), Paragraph(str(report.total_projects_proposed), styles["cell"])],
            [Paragraph("Approved by Principal for Development", styles["cell"]), Paragraph(str(report.total_approved_projects), styles["cell"])],
            [Paragraph("Returned for Correction", styles["cell"]), Paragraph(str(report.total_returned_projects), styles["cell"])],
            [Paragraph("Functional Prototypes Completed", styles["cell"]), Paragraph(str(report.total_prototypes_completed), styles["cell"])],
            [Paragraph("Zonal Competition Registrations", styles["cell"]), Paragraph(str(report.total_zonal_registered), styles["cell"])],
            [Paragraph("State Finalists Selected", styles["cell"]), Paragraph(str(report.total_state_qualified), styles["cell"])],
            [Paragraph("Official Awards Conferred", styles["cell"]), Paragraph(str(report.total_awards), styles["cell"])],
        ]
        t1 = Table(i_data, colWidths=[380, 135])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t1)
        elements.append(Spacer(1, 14))

        # Department Table
        elements.append(Paragraph("Department Participation Summary", styles["h2"]))
        d_data = [
            [
                Paragraph("Department", styles["cell_header"]),
                Paragraph("Proposed", styles["cell_header"]),
                Paragraph("Approved", styles["cell_header"]),
                Paragraph("Prototypes", styles["cell_header"]),
                Paragraph("Zonal Reg", styles["cell_header"]),
                Paragraph("Finalists", styles["cell_header"]),
            ]
        ]
        for d in report.department_breakdown:
            d_data.append([
                Paragraph(d.department_name, styles["cell"]),
                Paragraph(str(d.total_projects), styles["cell"]),
                Paragraph(str(d.approved_projects), styles["cell"]),
                Paragraph(str(d.prototype_completed), styles["cell"]),
                Paragraph(str(d.zonal_registered), styles["cell"]),
                Paragraph(str(d.state_qualified), styles["cell"]),
            ])
        t2 = Table(d_data, colWidths=[165, 70, 70, 70, 70, 70])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t2)

        doc.build(elements, canvasmaker=NumberedCanvas)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 4. State Grand Finale Awardees & Finalists Manifest (Government Formatted)
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_state_finale_manifest_pdf(
        db: Session,
        user: User,
        edition_id: Optional[int] = None,
    ) -> BytesIO:
        if user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: State Finale Manifest export is restricted to State Directorate and System Admins.",
            )

        edition = ReportingService._get_active_edition(db, edition_id)
        styles = ExportPdfService._create_styles()

        # Find State Finale event
        state_event = (
            db.query(Event)
            .filter(Event.edition_id == edition.id, Event.event_type.in_([EventTypeEnum.STATE.value, "STATE_FINALE"]))
            .first()
        )

        # Query Awardees
        awards_q = (
            db.query(EventAward)
            .join(Project, EventAward.project_id == Project.id)
            .filter(Project.edition_id == edition.id)
            .order_by(EventAward.rank.asc().nullslast(), EventAward.id.asc())
        )
        if state_event:
            awards_q = awards_q.filter(EventAward.event_id == state_event.id)
        awards = awards_q.all()

        # Query State Finalists
        finalist_regs = []
        if state_event:
            finalist_regs = (
                db.query(EventRegistration)
                .filter(EventRegistration.event_id == state_event.id)
                .all()
            )

        bio = BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=50, bottomMargin=50)
        elements = []

        # Government Directorate Header
        elements.append(Paragraph("<b>GOVERNMENT OF ANDHRA PRADESH</b>", styles["gov_header_1"]))
        elements.append(Paragraph("<b>DEPARTMENT OF TECHNICAL EDUCATION</b>", styles["gov_header_2"]))
        elements.append(Spacer(1, 4))
        elements.append(Paragraph(f"<b>POLYTECHFEST {edition.code} — STATE GRAND FINALE</b>", styles["gov_title"]))
        elements.append(Paragraph("<b>OFFICIAL FINALISTS & CONFERRED AWARDEES MANIFEST</b>", styles["gov_subtitle"]))
        elements.append(Spacer(1, 10))

        # Metadata Box
        generated_at = datetime.now(timezone.utc).strftime("%d-%b-%Y %H:%M UTC")
        officer_info = f"{user.full_name} ({user.role})"
        meta_data = [
            [
                Paragraph(f"<b>Competition Edition:</b> {edition.name} ({edition.code})", styles["cell"]),
                Paragraph(f"<b>Generated At:</b> {generated_at}", styles["cell"]),
            ],
            [
                Paragraph(f"<b>Authorized Signatory:</b> {officer_info}", styles["cell"]),
                Paragraph("<b>Document Classification:</b> Official Government Record", styles["cell"]),
            ],
        ]
        t_meta = Table(meta_data, colWidths=[260, 263])
        t_meta.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF2F7")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t_meta)
        elements.append(Spacer(1, 12))

        # Part I: Conferred Awards
        elements.append(Paragraph("PART I: CONFERRED STATE GRAND FINALE AWARDS", styles["h2"]))
        if awards:
            a_data = [
                [
                    Paragraph("Rank / Award", styles["cell_header"]),
                    Paragraph("Project ID", styles["cell_header"]),
                    Paragraph("Project Title", styles["cell_header"]),
                    Paragraph("Institution", styles["cell_header"]),
                    Paragraph("Citation", styles["cell_header"]),
                ]
            ]
            for a in awards:
                proj = a.project
                inst_name = proj.institution.name if proj and proj.institution else "N/A"
                perm_id = proj.permanent_project_id if proj and proj.permanent_project_id else f"PRJ-{proj.id}"
                proj_title = proj.title if proj else "N/A"
                rank_str = f"Rank {a.rank} — {a.award_name}" if a.rank else a.award_name
                a_data.append([
                    Paragraph(rank_str, styles["cell"]),
                    Paragraph(perm_id, styles["cell"]),
                    Paragraph(proj_title, styles["cell"]),
                    Paragraph(inst_name, styles["cell"]),
                    Paragraph(a.citation or "Conferred at State Finale", styles["cell"]),
                ])
            t_awards = Table(a_data, colWidths=[120, 80, 140, 110, 73])
            t_awards.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            elements.append(t_awards)
        else:
            elements.append(Paragraph("<i>Official state award conferral pending final Grand Finale jury consensus & Directorate ratification.</i>", styles["notice"]))

        elements.append(Spacer(1, 14))

        # Part II: State Finalists
        elements.append(Paragraph("PART II: QUALIFIED STATE GRAND FINALE PARTICIPANTS", styles["h2"]))
        if finalist_regs:
            f_data = [
                [
                    Paragraph("Sl", styles["cell_header"]),
                    Paragraph("Project ID", styles["cell_header"]),
                    Paragraph("Project Title", styles["cell_header"]),
                    Paragraph("Category", styles["cell_header"]),
                    Paragraph("Institution", styles["cell_header"]),
                ]
            ]
            for idx, reg in enumerate(finalist_regs, 1):
                proj = reg.project
                inst_name = proj.institution.name if proj and proj.institution else "N/A"
                perm_id = proj.permanent_project_id if proj and proj.permanent_project_id else f"PRJ-{proj.id}"
                proj_title = proj.title if proj else "N/A"
                cat_name = proj.discipline if proj and proj.discipline else "General"
                f_data.append([
                    Paragraph(str(idx), styles["cell"]),
                    Paragraph(perm_id, styles["cell"]),
                    Paragraph(proj_title, styles["cell"]),
                    Paragraph(cat_name, styles["cell"]),
                    Paragraph(inst_name, styles["cell"]),
                ])
            t_finalists = Table(f_data, colWidths=[30, 85, 178, 90, 140])
            t_finalists.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            elements.append(t_finalists)
        else:
            elements.append(Paragraph("<i>No State Grand Finale participant registrations recorded for this edition.</i>", styles["notice"]))

        elements.append(Spacer(1, 24))

        # Part III: Signatory Blocks
        sig_data = [
            [
                Paragraph("<b>___________________________</b><br/>State Evaluation Jury Chairman<br/>PolyTechfest Board of Assessors", styles["sig_block"]),
                Paragraph("<b>___________________________</b><br/>State Operations Coordinator<br/>Department of Technical Education", styles["sig_block"]),
                Paragraph("<b>___________________________</b><br/>Director of Technical Education<br/>Government of Andhra Pradesh<br/>[Official State Directorate Seal]", styles["sig_block"]),
            ]
        ]
        t_sig = Table(sig_data, colWidths=[174, 174, 175])
        t_sig.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        elements.append(KeepTogether(t_sig))

        doc.build(elements, canvasmaker=NumberedCanvas)
        bio.seek(0)
        return bio

    # -------------------------------------------------------------------------
    # 5. Zonal Event Evaluation Ledger PDF
    # -------------------------------------------------------------------------
    @staticmethod
    def generate_zonal_evaluation_ledger_pdf(
        db: Session,
        user: User,
        event_id: int,
    ) -> BytesIO:
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise HTTPException(status_code=404, detail="Competition event not found.")

        # RBAC: Super Admin, Admin, State Director, or Zonal Principal of this zone
        if user.role not in [RoleEnum.SUPER_ADMIN.value, RoleEnum.STATE_DIRECTOR.value, RoleEnum.ADMIN.value]:
            if user.role != RoleEnum.ZONAL_PRINCIPAL.value or user.assigned_zone_id != event.zone_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Zonal Evaluation Ledger is restricted to the hosting Zonal Principal and State Directorate.",
                )

        styles = ExportPdfService._create_styles()
        registrations = (
            db.query(EventRegistration)
            .filter(EventRegistration.event_id == event.id)
            .all()
        )

        bio = BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=50, bottomMargin=50)
        elements = []

        zone_title = event.zone.name if event.zone else "Statewide"
        elements.append(Paragraph("<b>GOVERNMENT OF ANDHRA PRADESH</b>", styles["gov_header_1"]))
        elements.append(Paragraph("<b>DEPARTMENT OF TECHNICAL EDUCATION</b>", styles["gov_header_2"]))
        elements.append(Spacer(1, 4))
        elements.append(Paragraph(f"<b>POLYTECHFEST 2026–27 — {event.name.upper()}</b>", styles["gov_title"]))
        elements.append(Paragraph(f"<b>OFFICIAL EVALUATION LEDGER & RESULTS MANIFEST ({zone_title.upper()})</b>", styles["gov_subtitle"]))
        elements.append(Spacer(1, 10))

        # Metadata
        meta_data = [
            [
                Paragraph(f"<b>Event:</b> {event.name} ({event.event_type})", styles["cell"]),
                Paragraph(f"<b>Zone:</b> {zone_title}", styles["cell"]),
            ],
            [
                Paragraph(f"<b>Venue / Host:</b> {getattr(event, 'location', None) or 'Zonal Center'}", styles["cell"]),
                Paragraph(f"<b>Total Registered Projects:</b> {len(registrations)}", styles["cell"]),
            ],
        ]
        t_meta = Table(meta_data, colWidths=[260, 263])
        t_meta.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF2F7")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(t_meta)
        elements.append(Spacer(1, 12))

        elements.append(Paragraph("OFFICIAL PROJECT EVALUATION SCORES (110-POINT RUBRIC)", styles["h2"]))

        # Sort registrations by score if evaluated
        reg_rows = []
        for reg in registrations:
            proj = reg.project
            perm_id = proj.permanent_project_id if proj and proj.permanent_project_id else f"PRJ-{proj.id}"
            proj_title = proj.title if proj else "N/A"
            inst_name = proj.institution.name if proj and proj.institution else "N/A"

            # Compute score from completed evaluations
            submitted_evals = [e for e in reg.evaluations if not e.is_draft and e.total_raw_score is not None]
            if submitted_evals:
                avg_score = sum(float(e.total_raw_score) for e in submitted_evals) / len(submitted_evals)
                eval_count = len(submitted_evals)
            else:
                avg_score = 0.0
                eval_count = 0

            is_state_qual = proj.status in [
                LifecycleStatusEnum.SELECTED_FOR_STATE_EVENT.value,
                LifecycleStatusEnum.REGISTERED_FOR_STATE_EVENT.value,
            ]
            result_label = "QUALIFIED FOR STATE FINALE" if is_state_qual else ("Evaluated" if eval_count > 0 else "Registered")

            reg_rows.append({
                "perm_id": perm_id,
                "title": proj_title,
                "institution": inst_name,
                "avg_score": avg_score,
                "eval_count": eval_count,
                "result": result_label,
            })

        # Sort descending by score
        reg_rows.sort(key=lambda x: x["avg_score"], reverse=True)

        ledger_data = [
            [
                Paragraph("Rank", styles["cell_header"]),
                Paragraph("Project ID", styles["cell_header"]),
                Paragraph("Project Title", styles["cell_header"]),
                Paragraph("Institution", styles["cell_header"]),
                Paragraph("Score (/110)", styles["cell_header"]),
                Paragraph("Status / Outcome", styles["cell_header"]),
            ]
        ]
        for rank_idx, r in enumerate(reg_rows, 1):
            score_disp = f"{r['avg_score']:.2f}" if r["eval_count"] > 0 else "—"
            ledger_data.append([
                Paragraph(str(rank_idx) if r["eval_count"] > 0 else "—", styles["cell"]),
                Paragraph(r["perm_id"], styles["cell"]),
                Paragraph(r["title"], styles["cell"]),
                Paragraph(r["institution"], styles["cell"]),
                Paragraph(score_disp, styles["cell"]),
                Paragraph(r["result"], styles["cell"]),
            ])

        t_ledger = Table(ledger_data, colWidths=[35, 80, 150, 118, 55, 85])
        t_ledger.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A365D")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(t_ledger)
        elements.append(Spacer(1, 24))

        # Signatures
        sig_data = [
            [
                Paragraph("<b>___________________________</b><br/>Lead Jury Assessor<br/>Zonal Evaluation Committee", styles["sig_block"]),
                Paragraph("<b>___________________________</b><br/>Zonal Center Principal<br/>Hosting Polytechnic Institution", styles["sig_block"]),
            ]
        ]
        t_sig = Table(sig_data, colWidths=[261, 262])
        t_sig.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        elements.append(KeepTogether(t_sig))

        doc.build(elements, canvasmaker=NumberedCanvas)
        bio.seek(0)
        return bio
