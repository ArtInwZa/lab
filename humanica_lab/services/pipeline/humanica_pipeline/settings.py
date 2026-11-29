from dynaconf import Dynaconf

from humanica_pipeline.models import (
    AttendanceDropSetting,
    DatabaseNames,
    DatabaseServerSettings,
    DepartmentSetting,
    InsightRuleSettings,
    MockDataSettings,
    PayrollSpikeSetting,
)

settings = Dynaconf(
    envvar_prefix="PIPELINE",
    settings_files=["settings.yaml"],
    load_dotenv=True,
)


def read_required_setting(name: str) -> str:
    value = settings.get(name)
    if value is None or value == "":
        raise ValueError(f"Setting {name} is missing. Set the environment variable PIPELINE_{name.upper()}.")
    return value


def load_pipeline_server_settings() -> DatabaseServerSettings:
    return DatabaseServerSettings(
        host=settings.get("database_host"),
        port=settings.get("database_port"),
        user=settings.get("database_user"),
        password=read_required_setting("database_password"),
    )


def load_admin_server_settings() -> DatabaseServerSettings:
    return DatabaseServerSettings(
        host=settings.get("database_host"),
        port=settings.get("database_port"),
        user=settings.get("admin_database_user"),
        password=read_required_setting("admin_database_password"),
    )


def load_database_names() -> DatabaseNames:
    return DatabaseNames(
        maintenance=settings.get("maintenance_database_name"),
        platform=settings.get("platform_database_name"),
        tenant_prefix=settings.get("tenant_database_prefix"),
    )


def load_mock_data_settings() -> MockDataSettings:
    return MockDataSettings(
        departments=[DepartmentSetting.model_validate(department) for department in settings.get("mock_departments")],
        leave_rate=settings.get("mock_leave_rate"),
        absent_rate=settings.get("mock_absent_rate"),
        maximum_overtime_hours=settings.get("mock_maximum_overtime_hours"),
        salary_variation_rate=settings.get("mock_salary_variation_rate"),
        attendance_drop=AttendanceDropSetting.model_validate(settings.get("mock_attendance_drop")),
        payroll_spike=PayrollSpikeSetting.model_validate(settings.get("mock_payroll_spike")),
    )


def load_insight_rule_settings() -> InsightRuleSettings:
    return InsightRuleSettings(
        attendance_drop_points=settings.get("insight_attendance_drop_points"),
        attendance_history_days=settings.get("insight_attendance_history_days"),
        attendance_minimum_history_days=settings.get("insight_attendance_minimum_history_days"),
        payroll_increase_rate=settings.get("insight_payroll_increase_rate"),
    )
