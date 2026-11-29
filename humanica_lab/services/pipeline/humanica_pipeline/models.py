from datetime import date
from enum import StrEnum

from pydantic import BaseModel


class Dataset(StrEnum):
    operational = "operational"
    financial = "financial"


class AttendanceStatus(StrEnum):
    present = "present"
    leave = "leave"
    absent = "absent"


class InsightRule(StrEnum):
    attendance_drop = "attendance_drop"
    payroll_increase = "payroll_increase"


class AttendanceRecord(BaseModel):
    employee_id: int
    department: str
    work_date: date
    status: AttendanceStatus
    overtime_hours: float


class DepartmentAttendance(BaseModel):
    work_date: date
    department: str
    headcount: int
    present_count: int
    leave_count: int
    absent_count: int
    overtime_hours_total: float
    attendance_rate: float


class PayrollRecord(BaseModel):
    employee_id: int
    department: str
    period_month: date
    payroll_cost: float


class DepartmentPayroll(BaseModel):
    period_month: date
    department: str
    headcount: int
    payroll_cost: float


class InsightCard(BaseModel):
    dataset: Dataset
    business_date: date
    department: str
    rule_name: InsightRule
    title: str
    evidence: str
    detail: str


class PublishTarget(BaseModel):
    table_name: str
    business_date_column: str


class DatabaseServerSettings(BaseModel):
    host: str
    port: int
    user: str
    password: str


class DepartmentSetting(BaseModel):
    name: str
    headcount: int
    monthly_salary: float


class AttendanceDropSetting(BaseModel):
    department: str
    weekday: int
    extra_absent_rate: float


class PayrollSpikeSetting(BaseModel):
    department: str
    months: list[int]
    extra_rate: float


class MockDataSettings(BaseModel):
    departments: list[DepartmentSetting]
    leave_rate: float
    absent_rate: float
    maximum_overtime_hours: float
    salary_variation_rate: float
    attendance_drop: AttendanceDropSetting
    payroll_spike: PayrollSpikeSetting


class InsightRuleSettings(BaseModel):
    attendance_drop_points: float
    attendance_history_days: int
    attendance_minimum_history_days: int
    payroll_increase_rate: float


class DatabaseNames(BaseModel):
    maintenance: str
    platform: str
    tenant_prefix: str
