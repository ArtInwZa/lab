import pytest

from humanica_pipeline.models import (
    AttendanceDropSetting,
    DepartmentSetting,
    InsightRuleSettings,
    MockDataSettings,
    PayrollSpikeSetting,
)


@pytest.fixture
def mock_settings() -> MockDataSettings:
    return MockDataSettings(
        departments=[
            DepartmentSetting(name="Engineering", headcount=40, monthly_salary=65000),
            DepartmentSetting(name="Operations", headcount=35, monthly_salary=30000),
        ],
        leave_rate=0.04,
        absent_rate=0.02,
        maximum_overtime_hours=4.0,
        salary_variation_rate=0.03,
        attendance_drop=AttendanceDropSetting(department="Operations", weekday=2, extra_absent_rate=0.30),
        payroll_spike=PayrollSpikeSetting(department="Engineering", months=[9], extra_rate=0.25),
    )


@pytest.fixture
def rule_settings() -> InsightRuleSettings:
    return InsightRuleSettings(
        attendance_drop_points=0.15,
        attendance_history_days=7,
        attendance_minimum_history_days=3,
        payroll_increase_rate=0.15,
    )
