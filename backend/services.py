"""CSV parsing, validation, unit conversion, and report readiness rules."""

import csv
import io
import math
import re
from datetime import date
from typing import Any

from pydantic import ValidationError

from entities import LabSampleEntity

CSV_COLUMNS = {
    "client_code", "full_name", "phone", "dob", "sex", "sample_date",
    "albumin", "albumin_unit", "creatinine", "creatinine_unit",
    "glucose", "glucose_unit", "crp", "crp_unit", "lymph_pct", "mcv_fl",
    "rdw_pct", "alp_u_l", "wbc_10e3_ul",
}

ANALYTE_LABELS = {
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

RANGES = {
    "albumin": (20, 60, "g/L"),
    "creatinine": (20, 1000, "µmol/L"),
    "glucose": (2, 30, "mmol/L"),
    "crp": (0.1, 300, "mg/L"),
    "lymph_pct": (1, 80, "%"),
    "mcv_fl": (50, 130, "fL"),
    "rdw_pct": (9, 30, "%"),
    "alp_u_l": (10, 1000, "U/L"),
    "wbc_10e3_ul": (1, 50, "10³/µL"),
}


def _normalize_unit(unit: str) -> str:
    return re.sub(r"\s+", "", unit.strip().lower()).replace("µ", "u").replace("μ", "u")


def _convert_measurement(name: str, value: float, unit: str) -> tuple[float, str] | None:
    normalized = _normalize_unit(unit)
    conversions = {
        "albumin": {"g/l": (1, "g/L"), "g/dl": (10, "g/L")},
        "creatinine": {"umol/l": (1, "µmol/L"), "mg/dl": (88.42, "µmol/L")},
        "glucose": {"mmol/l": (1, "mmol/L"), "mg/dl": (1 / 18.016, "mmol/L")},
        "crp": {"mg/l": (1, "mg/L"), "mg/dl": (10, "mg/L")},
        "lymph_pct": {"%": (1, "%")},
        "mcv_fl": {"fl": (1, "fL")},
        "rdw_pct": {"%": (1, "%")},
        "alp_u_l": {"u/l": (1, "U/L")},
        "wbc_10e3_ul": {"10e3/ul": (1, "10³/µL"), "10^3/ul": (1, "10³/µL")},
    }
    conversion = conversions[name].get(normalized)
    if conversion is None:
        return None
    factor, standard_unit = conversion
    return value * factor, standard_unit


def _sample_to_dict(sample: LabSampleEntity) -> dict[str, Any]:
    return sample.model_dump(mode="json")


def _calculate_biological_age(sample: LabSampleEntity, values: dict[str, float]) -> float:
    age_years = (sample.sample_date - sample.patient.dob).days / 365.25
    xb = (
        -19.9067
        - 0.0336 * values["albumin"]
        + 0.0095 * values["creatinine"]
        + 0.1953 * values["glucose"]
        + 0.0954 * math.log(values["crp"] / 10)
        - 0.0120 * values["lymph_pct"]
        + 0.0268 * values["mcv_fl"]
        + 0.3306 * values["rdw_pct"]
        + 0.00188 * values["alp_u_l"]
        + 0.0554 * values["wbc_10e3_ul"]
        + 0.0804 * age_years
    )
    mortality = 1 - math.exp(-math.exp(xb) * (math.exp(120 * 0.0076927) - 1) / 0.0076927)
    return 141.50225 + math.log(-0.00553 * math.log(1 - mortality)) / 0.090165


def _classify(sample: LabSampleEntity) -> dict[str, Any]:
    results = sample.results
    values: dict[str, float] = {}
    missing: list[str] = []
    issues: list[str] = []

    for name, label in ANALYTE_LABELS.items():
        raw = getattr(results, name)
        if raw is None:
            missing.append(label)
            continue

        if name in ("albumin", "creatinine", "glucose", "crp"):
            converted = _convert_measurement(name, raw.value, raw.unit)
            if converted is None:
                issues.append(f"{label}: đơn vị '{raw.unit}' không được hỗ trợ.")
                continue
            value, unit = converted
            if raw.comparator != "=":
                issues.append(
                    f"{label}: kết quả ghi '{raw.comparator}{raw.value:g}' {raw.unit}; "
                    "không thể coi là giá trị chính xác để tính tuổi sinh học."
                )
                continue
        else:
            value, unit = float(raw), RANGES[name][2]

        low, high, standard_unit = RANGES[name]
        values[name] = value
        if not math.isfinite(value):
            issues.append(f"{label}: giá trị không phải số hữu hạn.")
        elif value < low or value > high:
            issues.append(
                f"{label}: {value:g} {unit} nằm ngoài miền hợp lý "
                f"{low:g}–{high:g} {standard_unit}."
            )

    if sample.patient.dob > sample.sample_date:
        issues.append("Ngày sinh sau ngày lấy mẫu.")

    status = "Cần kiểm tra lại" if issues else ("Thiếu dữ liệu" if missing else "Sẵn sàng")
    biological_age = None
    if status == "Sẵn sàng":
        try:
            biological_age = round(_calculate_biological_age(sample, values), 1)
            if not math.isfinite(biological_age):
                raise ValueError("Kết quả tuổi sinh học không hữu hạn.")
        except (ValueError, OverflowError, ZeroDivisionError):
            status = "Cần kiểm tra lại"
            issues.append("Không thể tính tuổi sinh học từ các giá trị xét nghiệm này.")
            biological_age = None

    return {
        "patient": {
            "client_code": sample.patient.client_code,
            "full_name": sample.patient.full_name,
            "phone": sample.patient.phone,
            "dob": sample.patient.dob.isoformat(),
            "sex": sample.patient.sex,
        },
        "sample_date": sample.sample_date.isoformat(),
        "results": _sample_to_dict(sample)["results"],
        "status": status,
        "missing": missing,
        "issues": issues,
        "biological_age": biological_age,
        "standard_values": values if status == "Sẵn sàng" else None,
        "standard_units": {name: RANGES[name][2] for name in values} if status == "Sẵn sàng" else None,
    }


def _invalid_row(row: dict[str, str], row_number: int, reason: str) -> dict[str, Any]:
    return {
        "row_number": row_number,
        "patient": {
            "client_code": (row.get("client_code") or "").strip() or None,
            "full_name": (row.get("full_name") or "").strip() or None,
        },
        "sample_date": (row.get("sample_date") or "").strip() or None,
        "status": "Cần kiểm tra lại",
        "missing": [],
        "issues": [reason],
        "biological_age": None,
        "results": None,
    }


def process_csv(content: bytes) -> dict[str, Any]:
    """Validate a CSV payload and return classified results for every data row."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV phải được mã hóa UTF-8.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV không có dòng tiêu đề.")
    headers = {header.strip() for header in reader.fieldnames if header}
    missing_columns = sorted(CSV_COLUMNS - headers)
    if missing_columns:
        raise ValueError("Thiếu cột: " + ", ".join(missing_columns))

    records = []
    for row_number, raw_row in enumerate(reader, start=2):
        if raw_row is None or not any(
            isinstance(value, str) and value.strip() for value in raw_row.values()
        ):
            continue
        row = {(key or "").strip(): value or "" for key, value in raw_row.items() if key is not None}
        if None in raw_row:
            records.append(_invalid_row(row, row_number, "Dòng có nhiều giá trị hơn số cột trong tiêu đề."))
            continue
        try:
            sample = LabSampleEntity.from_csv_row(row)
            record = _classify(sample)
            record["row_number"] = row_number
            records.append(record)
        except (ValidationError, ValueError, KeyError, TypeError) as exc:
            reason = str(exc).splitlines()[0]
            records.append(_invalid_row(row, row_number, f"Dữ liệu dòng không hợp lệ: {reason}"))

    if not records:
        raise ValueError("CSV không có dòng dữ liệu.")

    counts = {status: sum(record["status"] == status for record in records)
              for status in ("Sẵn sàng", "Thiếu dữ liệu", "Cần kiểm tra lại")}
    return {"total": len(records), "counts": counts, "records": records}
