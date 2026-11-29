from datetime import date

import pytest

from humanica_pipeline.models import AttendanceStatus, MockDataSettings
from humanica_pipeline.operational import (
    generate_attendance_records,
    pick_attendance_status,
    summarize_attendance,
    validate_attendance,
)

TUESDAY = date(2026, 11, 10)
WEDNESDAY = date(2026, 11, 11)


def test_pick_attendance_status_uses_the_rates_in_order() -> None:
    assert pick_attendance_status(0.01, leave_rate=0.1, absent_rate=0.05) == AttendanceStatus.absent
    assert pick_attendance_status(0.10, leave_rate=0.1, absent_rate=0.05) == AttendanceStatus.leave
    assert pick_attendance_status(0.50, leave_rate=0.1, absent_rate=0.05) == AttendanceStatus.present


def test_same_tenant_and_date_give_the_same_records(mock_settings: MockDataSettings) -> None:
    first_run = generate_attendance_records("acme", TUESDAY, mock_settings)
    second_run = generate_attendance_records("acme", TUESDAY, mock_settings)
    assert first_run == second_run


def test_different_tenants_give_different_records(mock_settings: MockDataSettings) -> None:
    assert generate_attendance_records("acme", TUESDAY, mock_settings) != generate_attendance_records("globex", TUESDAY, mock_settings)


def test_summary_covers_every_employee_and_passes_checks(mock_settings: MockDataSettings) -> None:
    records = generate_attendance_records("acme", TUESDAY, mock_settings)
    summaries = summarize_attendance(records)

    validate_attendance(records, summaries)
    assert {summary.department for summary in summaries} == {"Engineering", "Operations"}
    assert sum(summary.headcount for summary in summaries) == 75


def test_attendance_drops_on_the_configured_weekday(mock_settings: MockDataSettings) -> None:
    normal_day = summarize_attendance(generate_attendance_records("acme", TUESDAY, mock_settings))
    drop_day = summarize_attendance(generate_attendance_records("acme", WEDNESDAY, mock_settings))

    normal_rate = next(summary.attendance_rate for summary in normal_day if summary.department == "Operations")
    drop_rate = next(summary.attendance_rate for summary in drop_day if summary.department == "Operations")
    assert normal_rate - drop_rate > 0.15


def test_validation_fails_when_a_summary_loses_employees(mock_settings: MockDataSettings) -> None:
    records = generate_attendance_records("acme", TUESDAY, mock_settings)
    summaries = summarize_attendance(records)
    summaries[0].headcount -= 1

    with pytest.raises(ValueError, match="Reconciliation failed"):
        validate_attendance(records, summaries)


def test_summarize_refuses_empty_input() -> None:
    with pytest.raises(ValueError, match="zero rows"):
        summarize_attendance([])
