"""One-page A4 customer report PDF renderer."""

import io
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

BLUE = colors.HexColor("#293b80")
PALE_BLUE = colors.HexColor("#eef2ff")
DARK = colors.HexColor("#20283b")
MUTED = colors.HexColor("#596579")

EXPLANATIONS = {
    "albumin": "Lượng albumin trong máu.",
    "creatinine": "Chỉ số liên quan đến chuyển hóa cơ.",
    "glucose": "Lượng đường trong máu.",
    "crp": "Chỉ số liên quan đến phản ứng viêm.",
    "lymph_pct": "Tỷ lệ bạch cầu lympho.",
    "mcv_fl": "Thể tích trung bình của hồng cầu.",
    "rdw_pct": "Mức độ khác nhau về kích thước hồng cầu.",
    "alp_u_l": "Hoạt độ men phosphatase kiềm.",
    "wbc_10e3_ul": "Số lượng bạch cầu.",
}
LABELS = {
    "albumin": "Albumin",
    "creatinine": "Creatinine",
    "glucose": "Glucose",
    "crp": "CRP",
    "lymph_pct": "Lymphocyte %",
    "mcv_fl": "MCV",
    "rdw_pct": "RDW %",
    "alp_u_l": "ALP",
    "wbc_10e3_ul": "WBC",
}


def _font_file(style: str) -> str:
    candidates = [
        Path(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if style == 'bold' else ''}.ttf"),
        Path(f"/usr/share/fonts/dejavu/DejaVuSans{'-Bold' if style == 'bold' else ''}.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    family = "DejaVu Sans:style=Bold" if style == "bold" else "DejaVu Sans"
    try:
        resolved = subprocess.run(
            ["fc-match", "-f", "%{file}", family], check=True, capture_output=True, text=True
        ).stdout.strip()
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("Không tìm thấy font DejaVu Sans để xuất tiếng Việt trong PDF.") from exc
    if not resolved or not Path(resolved).is_file():
        raise RuntimeError("Không tìm thấy font DejaVu Sans để xuất tiếng Việt trong PDF.")
    return resolved


def _register_fonts() -> None:
    if "ReportSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("ReportSans", _font_file("regular")))
        pdfmetrics.registerFont(TTFont("ReportSans-Bold", _font_file("bold")))
        pdfmetrics.registerFontFamily(
            "ReportSans", normal="ReportSans", bold="ReportSans-Bold",
            italic="ReportSans", boldItalic="ReportSans-Bold",
        )


def _paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def _doctor_discussions(values: dict[str, float]) -> list[str]:
    advice = []
    if values["albumin"] < 35:
        advice.append("Albumin dưới 35 g/L; Anh/Chị nên trao đổi với bác sĩ.")
    if values["glucose"] >= 7:
        advice.append("Đường huyết từ 7,0 mmol/L trở lên; Anh/Chị nên trao đổi với bác sĩ điều trị.")
    if values["crp"] > 5:
        advice.append("CRP trên 5 mg/L; Anh/Chị có thể trao đổi với bác sĩ về việc kiểm tra lại sau 2–4 tuần.")
    if values["rdw_pct"] >= 14.5:
        advice.append("RDW từ 14,5% trở lên; bác sĩ có thể xem lại công thức máu.")
    return advice


def safe_report_filename(record: dict) -> str:
    patient = record.get("patient") or {}
    code = re.sub(r"[^A-Za-z0-9_-]", "_", patient.get("client_code") or "ho-so")
    sample_date = re.sub(r"[^0-9-]", "", record.get("sample_date") or "")
    return f"{code}_{sample_date or 'ngay-lay-mau'}.pdf"


def render_report_pdf(record: dict) -> bytes:
    """Render an already-validated ready record as a one-page PDF."""
    _register_fonts()
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontName="ReportSans-Bold", fontSize=18,
        leading=22, textColor=BLUE, alignment=TA_LEFT, spaceAfter=3 * mm,
    )
    body = ParagraphStyle(
        "ReportBody", parent=styles["BodyText"], fontName="ReportSans", fontSize=12,
        leading=15, textColor=DARK, spaceAfter=2 * mm,
    )
    body_bold = ParagraphStyle("ReportBodyBold", parent=body, fontName="ReportSans-Bold")
    section = ParagraphStyle(
        "ReportSection", parent=body, fontName="ReportSans-Bold", fontSize=13,
        leading=16, textColor=BLUE, spaceBefore=2 * mm, spaceAfter=2 * mm,
    )
    note = ParagraphStyle("ReportNote", parent=body, fontSize=12, leading=15, textColor=MUTED)
    age_style = ParagraphStyle(
        "AgeSummary", parent=body, fontName="ReportSans-Bold", fontSize=14,
        leading=18, textColor=BLUE,
    )

    patient = record["patient"]
    values = record["standard_values"]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=13 * mm, bottomMargin=12 * mm,
        title="Báo cáo kết quả xét nghiệm máu", author="Health Report",
    )
    story = [
        _paragraph("Báo cáo kết quả xét nghiệm máu", title),
        _paragraph(
            f"<b>Anh/Chị:</b> {escape(patient['full_name'])}"
            f" &nbsp;&nbsp; <b>Mã hồ sơ:</b> {escape(patient['client_code'])}", body
        ),
        _paragraph(f"<b>Ngày lấy mẫu:</b> {escape(record['sample_date'])}", body),
        Spacer(1, 1 * mm),
        _paragraph(
            f"Tuổi sinh học ước tính từ xét nghiệm máu: {record['biological_age']:.1f} tuổi.",
            age_style,
        ),
        _paragraph(
            "Đây là thông tin tham khảo dựa trên các kết quả xét nghiệm trong hồ sơ.", note
        ),
        _paragraph("Kết quả xét nghiệm", section),
    ]

    result_rows = []
    for name, label in LABELS.items():
        value = values[name]
        unit = record["standard_units"][name]
        value_text = f"{value:.1f}"
        result_rows.append([
            _paragraph(escape(label), body_bold),
            _paragraph(f"{value_text} {escape(unit)}", body),
            _paragraph(escape(EXPLANATIONS[name]), body),
        ])
    results_table = Table(result_rows, colWidths=[42 * mm, 40 * mm, 96 * mm], repeatRows=0)
    results_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, PALE_BLUE]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1 * mm),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deec")),
    ]))
    story.append(results_table)
    story.extend([_paragraph("Điều nên trao đổi với bác sĩ", section)])
    advice = _doctor_discussions(values)
    if advice:
        for item in advice:
            story.append(_paragraph(f"• {escape(item)}", body))
    else:
        story.append(_paragraph(
            "Chưa có mục cần trao đổi được phát hiện theo các ngưỡng của bài tập.", body
        ))
    story.extend([
        Spacer(1, 1 * mm),
        _paragraph(
            "Báo cáo này chỉ mang tính tham khảo, không thay thế tư vấn hoặc chẩn đoán của bác sĩ.",
            note,
        ),
    ])
    doc.build(story)
    pdf = buffer.getvalue()
    page_count = len(re.findall(rb"/Type\s*/Page(?!s)\b", pdf))
    if page_count != 1:
        raise ValueError("Báo cáo không vừa một trang A4; chưa thể xuất PDF.")
    return pdf
