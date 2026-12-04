from pathlib import Path

import pytest

from services import process_csv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = PROJECT_ROOT / "lab_batch.csv"


@pytest.fixture(scope="module")
def batch_result():
    return process_csv(SAMPLE_CSV.read_bytes())


def records_for(batch_result, client_code):
    return [
        record
        for record in batch_result["records"]
        if record.get("patient", {}).get("client_code") == client_code
    ]


@pytest.mark.parametrize(
    ("client_code", "expected_age"),
    [("BGT-001", 48.4), ("BGT-002", 70.4)],
)
def test_biological_age_matches_assignment_reference(batch_result, client_code, expected_age):
    record = records_for(batch_result, client_code)[0]

    assert record["status"] == "Sẵn sàng"
    assert record["biological_age"] == pytest.approx(expected_age, abs=0.05)


def test_mixed_units_are_converted_before_calculation(batch_result):
    record = records_for(batch_result, "BGT-002")[0]
    values = record["standard_values"]

    # CSV uses g/dL, mg/dL, and mg/dL for these three results.
    assert values["albumin"] == pytest.approx(41.0)
    assert values["creatinine"] == pytest.approx(1.1 * 88.42)
    assert values["glucose"] == pytest.approx(112 / 18.016)
    assert record["biological_age"] == pytest.approx(70.4, abs=0.05)


def test_complete_in_range_record_is_ready_and_has_biological_age(batch_result):
    record = records_for(batch_result, "BGT-001")[0]

    assert record["status"] == "Sẵn sàng"
    assert record["missing"] == []
    assert record["issues"] == []
    assert record["biological_age"] is not None


def test_missing_measurement_is_classified_and_named(batch_result):
    record = records_for(batch_result, "BGT-006")[0]

    assert record["status"] == "Thiếu dữ liệu"
    assert record["missing"] == ["RDW %"]
    assert record["biological_age"] is None


def test_out_of_range_measurement_requires_review(batch_result):
    record = records_for(batch_result, "BGT-007")[0]

    assert record["status"] == "Cần kiểm tra lại"
    assert any("Glucose" in issue and "ngoài miền hợp lý" in issue for issue in record["issues"])
    assert record["biological_age"] is None


def test_censored_result_requires_review_instead_of_using_as_exact_value(batch_result):
    record = records_for(batch_result, "BGT-005")[0]

    assert record["status"] == "Cần kiểm tra lại"
    assert any("CRP" in issue and "không thể coi là giá trị chính xác" in issue for issue in record["issues"])
    assert record["biological_age"] is None


def test_unsupported_unit_requires_review():
    csv_content = SAMPLE_CSV.read_text(encoding="utf-8")
    changed_csv = csv_content.replace("44,g/L", "44,unknown", 1)
    result = process_csv(changed_csv.encode("utf-8"))
    record = records_for(result, "BGT-001")[0]

    assert record["status"] == "Cần kiểm tra lại"
    assert any("đơn vị 'unknown' không được hỗ trợ" in issue for issue in record["issues"])
    assert record["biological_age"] is None


def test_batch_summary_counts_all_three_statuses(batch_result):
    assert batch_result["total"] == 8
    assert batch_result["counts"] == {
        "Sẵn sàng": 5,
        "Thiếu dữ liệu": 1,
        "Cần kiểm tra lại": 2,
    }


def test_csv_without_required_header_is_rejected():
    header = SAMPLE_CSV.read_text(encoding="utf-8").splitlines()[0]
    incomplete_header = ",".join(column for column in header.split(",") if column != "rdw_pct")

    with pytest.raises(ValueError, match="Thiếu cột: rdw_pct"):
        process_csv((incomplete_header + "\n").encode("utf-8"))
