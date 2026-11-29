from datetime import date, timedelta

from humanica_pipeline.insights import find_attendance_drops, find_payroll_increases, previous_month_start
from humanica_pipeline.models import DepartmentAttendance, DepartmentPayroll, InsightRule, InsightRuleSettings

WORK_DATE = date(2026, 11, 11)


def attendance_row(work_date: date, attendance_rate: float, department: str = "Operations") -> DepartmentAttendance:
    present_count = round(attendance_rate * 100)
    return DepartmentAttendance(
        work_date=work_date,
        department=department,
        headcount=100,
        present_count=present_count,
        leave_count=0,
        absent_count=100 - present_count,
        overtime_hours_total=0.0,
        attendance_rate=attendance_rate,
    )


def history(days: int, attendance_rate: float) -> list[DepartmentAttendance]:
    return [attendance_row(WORK_DATE - timedelta(days=offset), attendance_rate) for offset in range(1, days + 1)]


def test_attendance_drop_makes_a_card(rule_settings: InsightRuleSettings) -> None:
    cards = find_attendance_drops([attendance_row(WORK_DATE, 0.60)], history(7, 0.94), rule_settings)

    assert len(cards) == 1
    assert cards[0].rule_name == InsightRule.attendance_drop
    assert cards[0].department == "Operations"
    assert "60%" in cards[0].title


def test_small_change_makes_no_card(rule_settings: InsightRuleSettings) -> None:
    assert find_attendance_drops([attendance_row(WORK_DATE, 0.90)], history(7, 0.94), rule_settings) == []


def test_not_enough_history_makes_no_card(rule_settings: InsightRuleSettings) -> None:
    assert find_attendance_drops([attendance_row(WORK_DATE, 0.50)], history(2, 0.94), rule_settings) == []


def test_payroll_increase_makes_a_card(rule_settings: InsightRuleSettings) -> None:
    previous = [DepartmentPayroll(period_month=date(2026, 8, 1), department="Sales", headcount=30, payroll_cost=1_000_000)]
    current = [DepartmentPayroll(period_month=date(2026, 9, 1), department="Sales", headcount=30, payroll_cost=1_250_000)]

    cards = find_payroll_increases(current, previous, rule_settings)

    assert len(cards) == 1
    assert cards[0].rule_name == InsightRule.payroll_increase


def test_payroll_without_previous_month_makes_no_card(rule_settings: InsightRuleSettings) -> None:
    current = [DepartmentPayroll(period_month=date(2026, 9, 1), department="Sales", headcount=30, payroll_cost=1_250_000)]
    assert find_payroll_increases(current, [], rule_settings) == []


def test_previous_month_start_crosses_the_year() -> None:
    assert previous_month_start(date(2026, 1, 1)) == date(2025, 12, 1)
