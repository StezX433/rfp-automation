"""
backend/pdf_generator.py
─────────────────────────────────────────────────────────────────────────────
Professional PDF generator for Indian Bank RFP documents.
Styled to closely match the SBI reference RFP documents in the data/ folder.
─────────────────────────────────────────────────────────────────────────────
"""

import os
import hashlib
from datetime import datetime
from typing import Optional

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm, mm
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, PageBreak, KeepTogether
    )
    from reportlab.platypus.tableofcontents import TableOfContents
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./output")


# ── Colour Palette (matching Indian bank blue-and-gold identity) ─────────────

NAVY        = colors.HexColor("#0a1628")
DARK_BLUE   = colors.HexColor("#1a3461")
MEDIUM_BLUE = colors.HexColor("#2c5f8a")
GOLD        = colors.HexColor("#c8942a")
LIGHT_GOLD  = colors.HexColor("#e8c060")
LIGHT_GREY  = colors.HexColor("#f4f6f9")
MID_GREY    = colors.HexColor("#8a9bb0")
TEXT_DARK   = colors.HexColor("#1a1a2e")
GREEN_PASS  = colors.HexColor("#0d6e3a")
RED_FAIL    = colors.HexColor("#8b1a1a")
AMBER       = colors.HexColor("#8b5e00")


# ── Page number / header canvas callback ────────────────────────────────────

class _HeaderFooterCanvas(canvas.Canvas):
    """Adds running header and footer to every page."""

    def __init__(self, *args, session_id="", officer_name="", **kwargs):
        super().__init__(*args, **kwargs)
        self._session_id   = session_id
        self._officer_name = officer_name
        self._pages        = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._pages)
        for page_dict in self._pages:
            self.__dict__.update(page_dict)
            self._draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def _draw_header_footer(self, total_pages):
        w, h = A4
        self.saveState()

        # ── Top border bar ──────────────────────────────────────────────────
        self.setFillColor(NAVY)
        self.rect(0, h - 1.5*cm, w, 1.5*cm, fill=1, stroke=0)

        # ── Header text ─────────────────────────────────────────────────────
        self.setFillColor(colors.white)
        self.setFont("Helvetica-Bold", 8)
        self.drawString(1.5*cm, h - 0.9*cm,
                        "INDIAN BANK — PROCUREMENT DEPARTMENT")
        self.setFont("Helvetica", 7)
        self.drawRightString(w - 1.5*cm, h - 0.9*cm,
                             "CONFIDENTIAL — FOR OFFICIAL USE ONLY")

        # ── Gold underline ───────────────────────────────────────────────────
        self.setStrokeColor(GOLD)
        self.setLineWidth(2)
        self.line(1.5*cm, h - 1.55*cm, w - 1.5*cm, h - 1.55*cm)

        # ── Bottom border ────────────────────────────────────────────────────
        self.setStrokeColor(NAVY)
        self.setLineWidth(0.5)
        self.line(1.5*cm, 1.5*cm, w - 1.5*cm, 1.5*cm)

        # ── Footer text ──────────────────────────────────────────────────────
        self.setFillColor(MID_GREY)
        self.setFont("Helvetica", 7)
        page_no = self._pageNumber
        self.drawString(1.5*cm, 1.0*cm,
                        f"Session: {self._session_id}  |  Generated: {datetime.now().strftime('%d %b %Y')}")
        self.drawCentredString(w/2, 1.0*cm, f"Page {page_no} of {total_pages}")
        self.drawRightString(w - 1.5*cm, 1.0*cm,
                             f"Approved by: {self._officer_name}")
        self.restoreState()


def _make_canvas_maker(session_id: str, officer_name: str):
    """Factory to inject session/officer into canvas constructor."""
    def maker(*args, **kwargs):
        return _HeaderFooterCanvas(
            *args, session_id=session_id, officer_name=officer_name, **kwargs
        )
    return maker


# ── Style definitions ────────────────────────────────────────────────────────

def _build_styles():
    base = getSampleStyleSheet()

    cover_title = ParagraphStyle(
        "CoverTitle",
        fontSize=22, leading=28, alignment=TA_CENTER,
        textColor=colors.white, fontName="Helvetica-Bold", spaceAfter=6,
    )
    cover_sub = ParagraphStyle(
        "CoverSub",
        fontSize=13, leading=18, alignment=TA_CENTER,
        textColor=LIGHT_GOLD, fontName="Helvetica", spaceAfter=4,
    )
    cover_meta = ParagraphStyle(
        "CoverMeta",
        fontSize=9, leading=13, alignment=TA_CENTER,
        textColor=colors.white, fontName="Helvetica",
    )
    section_head = ParagraphStyle(
        "SectionHead",
        fontSize=12, leading=16, alignment=TA_LEFT,
        textColor=NAVY, fontName="Helvetica-Bold",
        spaceAfter=6, spaceBefore=14,
        borderPad=(0, 0, 3, 0),
    )
    sub_head = ParagraphStyle(
        "SubHead",
        fontSize=10, leading=14, alignment=TA_LEFT,
        textColor=DARK_BLUE, fontName="Helvetica-Bold",
        spaceAfter=4, spaceBefore=8,
    )
    body = ParagraphStyle(
        "Body",
        fontSize=9.5, leading=14, alignment=TA_JUSTIFY,
        textColor=TEXT_DARK, fontName="Helvetica",
        spaceAfter=5,
    )
    bullet = ParagraphStyle(
        "Bullet",
        fontSize=9.5, leading=14, alignment=TA_LEFT,
        textColor=TEXT_DARK, fontName="Helvetica",
        leftIndent=16, firstLineIndent=-8, spaceAfter=3,
    )
    caption = ParagraphStyle(
        "Caption",
        fontSize=8, leading=11, alignment=TA_RIGHT,
        textColor=MID_GREY, fontName="Helvetica-Oblique",
    )
    label_pass = ParagraphStyle(
        "LabelPass",
        fontSize=8.5, alignment=TA_CENTER,
        textColor=colors.white, fontName="Helvetica-Bold",
    )
    label_fail = ParagraphStyle(
        "LabelFail",
        fontSize=8.5, alignment=TA_CENTER,
        textColor=colors.white, fontName="Helvetica-Bold",
    )

    return {
        "cover_title": cover_title, "cover_sub": cover_sub,
        "cover_meta": cover_meta, "section_head": section_head,
        "sub_head": sub_head, "body": body, "bullet": bullet,
        "caption": caption, "label_pass": label_pass, "label_fail": label_fail,
    }


# ── Cover page ───────────────────────────────────────────────────────────────

def _cover_page(story, styles, title, session_id, rfp_ref, category):
    w, h = A4

    # Full-bleed navy block (simulated via wide table)
    cover_table_data = [[""]]
    cover_table = Table(cover_table_data, colWidths=[w - 4*cm], rowHeights=[7*cm])
    cover_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), NAVY),
        ("ROWPADDING", (0,0), (-1,-1), 24),
    ]))
    story.append(Spacer(1, 1*cm))
    story.append(cover_table)

    # Bank name inside (overlay via separate paragraph on top of spacer)
    # We reset and add text directly
    story.pop()   # remove the table
    story.pop()   # remove the spacer

    # Use a background-coloured table for the cover banner
    banner_rows = [
        [Paragraph("INDIAN BANK", styles["cover_title"])],
        [Paragraph("Procurement &amp; Vendor Management Division", styles["cover_sub"])],
        [Spacer(1, 0.3*cm)],
        [HRFlowable(width="100%", thickness=1, color=GOLD, spaceAfter=6, spaceBefore=6)],
        [Paragraph(title, styles["cover_title"])],
        [Spacer(1, 0.2*cm)],
        [Paragraph(f"Category: {category}", styles["cover_sub"])],
        [Spacer(1, 0.4*cm)],
        [Paragraph(f"RFP Reference: {rfp_ref}", styles["cover_meta"])],
        [Paragraph(f"Session: {session_id}", styles["cover_meta"])],
        [Paragraph(f"Date: {datetime.now().strftime('%d %B %Y')}", styles["cover_meta"])],
        [Spacer(1, 0.5*cm)],
        [Paragraph("CLASSIFICATION: RESTRICTED — PROCUREMENT SENSITIVE", styles["cover_meta"])],
    ]
    banner = Table(banner_rows, colWidths=[w - 4*cm])
    banner.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,-1), NAVY),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("TOPPADDING",  (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0), (-1,-1), 4),
        ("LEFTPADDING", (0,0), (-1,-1), 24),
        ("RIGHTPADDING",(0,0), (-1,-1), 24),
    ]))
    story.append(Spacer(1, 1.5*cm))
    story.append(banner)
    story.append(Spacer(1, 0.8*cm))

    # Disclaimer box
    disc_text = (
        "This document is issued by Indian Bank for procurement purposes only. "
        "Recipients are bound by confidentiality obligations. Unauthorised disclosure "
        "is prohibited under the Official Secrets Act and Reserve Bank of India guidelines."
    )
    disc_table = Table([[Paragraph(disc_text, styles["body"])]],
                       colWidths=[w - 4*cm])
    disc_table.setStyle(TableStyle([
        ("BOX",         (0,0), (-1,-1), 0.5, MEDIUM_BLUE),
        ("BACKGROUND",  (0,0), (-1,-1), LIGHT_GREY),
        ("TOPPADDING",  (0,0), (-1,-1), 10),
        ("BOTTOMPADDING",(0,0), (-1,-1), 10),
        ("LEFTPADDING", (0,0), (-1,-1), 14),
        ("RIGHTPADDING",(0,0), (-1,-1), 14),
    ]))
    story.append(disc_table)
    story.append(PageBreak())


# ── Section parser ───────────────────────────────────────────────────────────

def _parse_and_build_body(story, styles, text: str):
    """
    Parse markdown-ish content and build ReportLab story elements.
    Handles ## headers, ### sub-headers, bullet points, compliance tables.
    """
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            story.append(Spacer(1, 0.15*cm))
            i += 1
            continue

        if line.startswith("## ") or line.startswith("# "):
            heading = line.lstrip("# ").strip()
            story.append(HRFlowable(width="100%", thickness=0.5,
                                    color=MEDIUM_BLUE, spaceAfter=3, spaceBefore=10))
            story.append(Paragraph(heading, styles["section_head"]))
            i += 1
            continue

        if line.startswith("### "):
            heading = line[4:].strip()
            story.append(Paragraph(heading, styles["sub_head"]))
            i += 1
            continue

        if line.startswith("- ") or line.startswith("* "):
            safe = _safe_html(line[2:].strip())
            story.append(Paragraph(f"• {safe}", styles["bullet"]))
            i += 1
            continue

        if line.startswith("|") and "---" not in line:
            # Build a table from pipe-separated rows
            table_rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                raw = lines[i].strip()
                if "---" in raw:
                    i += 1
                    continue
                cells = [c.strip() for c in raw.strip("|").split("|")]
                table_rows.append(cells)
                i += 1
            if table_rows:
                story.append(_make_table(table_rows, styles))
                story.append(Spacer(1, 0.2*cm))
            continue

        # Plain paragraph
        safe = _safe_html(line.strip())
        if safe:
            story.append(Paragraph(safe, styles["body"]))
        i += 1


def _safe_html(text: str) -> str:
    """Escape HTML entities and convert basic markdown bold."""
    import re
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*",   r"<i>\1</i>", text)
    return text


def _make_table(rows, styles):
    """Build a styled ReportLab table from row data."""
    if not rows:
        return Spacer(1, 0)
    col_count = max(len(r) for r in rows)
    w = A4[0] - 4*cm

    # Pad rows to equal column count
    padded = [r + [""] * (col_count - len(r)) for r in rows]

    # Convert strings to Paragraphs
    body_p = ParagraphStyle("tp", fontSize=8.5, leading=12, fontName="Helvetica",
                             textColor=TEXT_DARK)
    head_p = ParagraphStyle("th", fontSize=8.5, leading=12, fontName="Helvetica-Bold",
                             textColor=colors.white)

    table_data = []
    for ri, row in enumerate(padded):
        style = head_p if ri == 0 else body_p
        table_data.append([Paragraph(_safe_html(c), style) for c in row])

    col_w = w / col_count
    t = Table(table_data, colWidths=[col_w] * col_count, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), NAVY),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [colors.white, LIGHT_GREY]),
        ("BOX",           (0,0), (-1,-1), 0.5, MEDIUM_BLUE),
        ("INNERGRID",     (0,0), (-1,-1), 0.25, MID_GREY),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("RIGHTPADDING",  (0,0), (-1,-1), 6),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
    ]))
    return t


# ── Sign-off page ────────────────────────────────────────────────────────────

def _sign_off_page(story, styles, officer_name, approval_rec, session_id):
    story.append(PageBreak())
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph("APPROVAL &amp; SIGN-OFF", styles["section_head"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=GOLD,
                            spaceAfter=10, spaceBefore=4))

    rec_color = GREEN_PASS if approval_rec == "YES" else (
        RED_FAIL if approval_rec == "NO" else AMBER
    )
    rec_label = {
        "YES": "APPROVED FOR PUBLICATION",
        "NO": "REJECTED — REQUIRES REVISION",
        "CONDITIONAL": "CONDITIONAL APPROVAL",
    }.get(approval_rec, approval_rec)

    # AI recommendation badge
    badge_data = [[Paragraph(f"AI RECOMMENDATION: {rec_label}", styles["label_pass"])]]
    badge = Table(badge_data, colWidths=[A4[0] - 4*cm])
    badge.setStyle(TableStyle([
        ("BACKGROUND",   (0,0), (-1,-1), rec_color),
        ("TOPPADDING",   (0,0), (-1,-1), 10),
        ("BOTTOMPADDING",(0,0), (-1,-1), 10),
        ("LEFTPADDING",  (0,0), (-1,-1), 14),
        ("RIGHTPADDING", (0,0), (-1,-1), 14),
    ]))
    story.append(badge)
    story.append(Spacer(1, 0.8*cm))

    # Sign-off table
    sign_rows = [
        ["Field", "Value"],
        ["Approving Officer", officer_name],
        ["Session Reference", session_id],
        ["Date of Approval", datetime.now().strftime("%d %B %Y")],
        ["Document Status", rec_label],
        ["Signature", "_" * 40 + "  (Wet / Digital)"],
        ["Designation", "_" * 40],
        ["Date", "_" * 20],
    ]
    story.append(_make_table(sign_rows, styles))
    story.append(Spacer(1, 0.8*cm))
    story.append(Paragraph(
        "This document has been generated by the Indian Bank AI-Assisted RFP System "
        "and is subject to final human review. The AI recommendation above is advisory only. "
        "The approving officer bears full responsibility for the final decision.",
        styles["body"]
    ))


# ── Main entry point ─────────────────────────────────────────────────────────

def generate_pdf(
    text: str,
    title: str = "Indian Bank RFP Draft",
    session_id: str = "SESSION",
    officer_name: str = "OFFICER",
    approval_rec: str = "PENDING",
    category: str = "DRAFT",
    output_dir: str = OUTPUT_DIR,
) -> str:
    """
    Generate a professional-grade RFP PDF.
    Returns the absolute path to the generated file.
    """
    os.makedirs(output_dir, exist_ok=True)
    filename = f"RFP_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(output_dir, filename)

    rfp_ref = f"IB/PROC/{datetime.now().year}/{hashlib.md5(session_id.encode()).hexdigest()[:6].upper()}"

    if not REPORTLAB_AVAILABLE:
        # Minimal fallback
        with open(filepath.replace(".pdf", ".txt"), "w") as f:
            f.write(f"{title}\n\n{text}")
        return filepath.replace(".pdf", ".txt")

    styles = _build_styles()
    story  = []

    # 1. Cover page
    _cover_page(story, styles, title, session_id, rfp_ref, category)

    # 2. Document metadata table
    story.append(Paragraph("DOCUMENT INFORMATION", styles["section_head"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MEDIUM_BLUE,
                            spaceAfter=6, spaceBefore=2))
    meta_rows = [
        ["Attribute", "Details"],
        ["RFP Reference", rfp_ref],
        ["Title", title],
        ["Category", category],
        ["Session ID", session_id],
        ["Generated On", datetime.now().strftime("%d %B %Y, %H:%M IST")],
        ["Issuing Authority", "Indian Bank — IT Procurement Division"],
        ["Classification", "Restricted — Procurement Sensitive"],
    ]
    story.append(_make_table(meta_rows, styles))
    story.append(Spacer(1, 0.5*cm))

    # 3. Body content
    _parse_and_build_body(story, styles, text)

    # 4. Sign-off page
    _sign_off_page(story, styles, officer_name, approval_rec, session_id)

    # 5. Build PDF
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        leftMargin=2*cm,
        rightMargin=2*cm,
        topMargin=2.5*cm,
        bottomMargin=2.2*cm,
        title=title,
        author="Indian Bank AI RFP System",
        subject=f"RFP: {title}",
        creator="Indian Bank — AI-Assisted RFP Lifecycle System",
    )
    doc.build(
        story,
        canvasmaker=_make_canvas_maker(session_id, officer_name),
    )
    return filepath
