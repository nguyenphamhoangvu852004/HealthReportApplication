"""Domain entities for the lab_batch.csv input format."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Entity(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class PatientEntity(Entity):
    """Person identity fields; one patient may have multiple lab samples."""

    client_code: str = Field(min_length=1)
    full_name: str = Field(min_length=1)
    phone: str = Field(min_length=1)
    dob: date
    sex: Literal["F", "M"]


class MeasurementEntity(Entity):
    """A lab result and its source unit, preserving inequalities such as '<0.2'."""

    value: float
    unit: str = Field(min_length=1)
    comparator: Literal["=", "<", ">"] = "="

    @classmethod
    def from_csv(cls, raw_value: str, unit: str) -> "MeasurementEntity | None":
        raw_value = raw_value.strip()
        unit = unit.strip()
        if not raw_value:
            return None
        if not unit:
            raise ValueError("Thiếu đơn vị đo.")

        comparator = "="
        if raw_value[0] in "<>":
            comparator, raw_value = raw_value[0], raw_value[1:].strip()
        return cls(value=float(raw_value), unit=unit, comparator=comparator)


class LabResultsEntity(Entity):
    """Nine measurements used by the biological-age formula and report."""

    albumin: MeasurementEntity | None = None
    creatinine: MeasurementEntity | None = None
    glucose: MeasurementEntity | None = None
    crp: MeasurementEntity | None = None
    lymph_pct: float | None = None
    mcv_fl: float | None = None
    rdw_pct: float | None = None
    alp_u_l: float | None = None
    wbc_10e3_ul: float | None = None


class LabSampleEntity(Entity):
    """One CSV row: patient identity, sample date, and all lab results."""

    patient: PatientEntity
    sample_date: date
    results: LabResultsEntity

    @classmethod
    def from_csv_row(cls, row: dict[str, str]) -> "LabSampleEntity":
        def optional_number(column: str) -> float | None:
            raw = (row.get(column) or "").strip()
            return float(raw) if raw else None

        patient = PatientEntity(
            client_code=row["client_code"],
            full_name=row["full_name"],
            phone=row["phone"],
            dob=row["dob"],
            sex=row["sex"].strip().upper(),
        )
        results = LabResultsEntity(
            albumin=MeasurementEntity.from_csv(row.get("albumin", ""), row.get("albumin_unit", "")),
            creatinine=MeasurementEntity.from_csv(row.get("creatinine", ""), row.get("creatinine_unit", "")),
            glucose=MeasurementEntity.from_csv(row.get("glucose", ""), row.get("glucose_unit", "")),
            crp=MeasurementEntity.from_csv(row.get("crp", ""), row.get("crp_unit", "")),
            lymph_pct=optional_number("lymph_pct"),
            mcv_fl=optional_number("mcv_fl"),
            rdw_pct=optional_number("rdw_pct"),
            alp_u_l=optional_number("alp_u_l"),
            wbc_10e3_ul=optional_number("wbc_10e3_ul"),
        )
        return cls(patient=patient, sample_date=row["sample_date"], results=results)
