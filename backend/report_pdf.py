"""One-page A4 customer report PDF renderer."""

import io
import math
import re
import subprocess
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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


class AgeComparisonBars(Flowable):
    """Draw two age values as horizontal bars on a shared scale."""

    def __init__(self, chronological_age: float, biological_age: float):
        super().__init__()
        self.chronological_age = chronological_age
        self.biological_age = biological_age
        self.height = 25 * mm

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        self.width = available_width
        return self.width, self.height

    def draw(self) -> None:
        canvas = self.canv
        label_width = 53 * mm
        value_width = 20 * mm
        bar_width = self.width - label_width - value_width - 3 * mm
        maximum = max(100, math.ceil(max(self.chronological_age, self.biological_age) / 10) * 10)
        rows = [
            ("Tuổi theo năm sinh", self.chronological_age, BLUE),
            ("Tuổi sinh học ước tính", self.biological_age, colors.HexColor("#268179")),
        ]

        for index, (label, value, color) in enumerate(rows):
            y = self.height - (index + 1) * 11 * mm + 2 * mm
            canvas.setFont("ReportSans", 12)
            canvas.setFillColor(DARK)
            canvas.drawString(0, y + 0.5 * mm, label)

            canvas.setFillColor(PALE_BLUE)
            canvas.roundRect(label_width, y, bar_width, 4 * mm, 2 * mm, fill=1, stroke=0)
            canvas.setFillColor(color)
            filled_width = bar_width * max(0, value) / maximum
            canvas.roundRect(label_width, y, filled_width, 4 * mm, 2 * mm, fill=1, stroke=0)

            canvas.setFont("ReportSans-Bold", 12)
            canvas.setFillColor(DARK)
            canvas.drawString(label_width + bar_width + 2 * mm, y + 0.5 * mm, f"{value:.1f}")


def _age_comparison(record: dict) -> tuple[float, float, float]:
    dob = date.fromisoformat(record["patient"]["dob"])
    sample_date = date.fromisoformat(record["sample_date"])
    chronological_age = round((sample_date - dob).days / 365.25, 1)
    biological_age = round(float(record["biological_age"]), 1)
    difference = round(biological_age - chronological_age, 1)
    return chronological_age, biological_age, difference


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
    age_metric_label = ParagraphStyle(
        "AgeMetricLabel", parent=body, alignment=TA_CENTER, textColor=BLUE,
    )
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
    chronological_age, biological_age, age_difference = _age_comparison(record)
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
        _paragraph("So sánh tuổi", section),
        Table(
            [
                [
                    _paragraph("Tuổi theo năm sinh", age_metric_label),
                    _paragraph("Tuổi sinh học ước tính", age_metric_label),
                    _paragraph("Chênh lệch", age_metric_label),
                ],
                [
                    _paragraph(f"{chronological_age:.1f} tuổi", age_style),
                    _paragraph(f"{biological_age:.1f} tuổi", age_style),
                    _paragraph(f"{age_difference:+.1f} tuổi", age_style),
                ],
            ],
            colWidths=[doc.width / 3] * 3,
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), PALE_BLUE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5 * mm),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.white),
            ]),
        ),
        Spacer(1, 2 * mm),
        AgeComparisonBars(chronological_age, biological_age),
        _paragraph(
            "Tuổi theo năm sinh được tính tại ngày lấy mẫu. Chênh lệch = tuổi sinh học ước tính - tuổi theo năm sinh. Hai thanh dùng cùng thang tuổi bắt đầu từ 0.",
            note,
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
