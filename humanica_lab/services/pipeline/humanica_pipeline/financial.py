import math
import random
from collections import defaultdict
from datetime import date
from typing import Final

from humanica_pipeline.models import DepartmentPayroll, MockDataSettings, PayrollRecord

# Humanica allows financial numbers to differ from the raw data by 0.1% because of rounding.
PAYROLL_RECONCILIATION_TOLERANCE: Final = 0.001


def department_salary_multiplier(department: str, period_month: date, mock_settings: MockDataSettings) -> float:
    spike = mock_settings.payroll_spike
    if department == spike.department and period_month.month in spike.months:
        return 1 + spike.extra_rate
    return 1.0


def generate_payroll_records(tenant_code: str, period_month: date, mock_settings: MockDataSettings) -> list[PayrollRecord]:
    if not mock_settings.departments:
        raise ValueError("No departments are configured in mock_departments, so no payroll records can be generated.")
    if period_month.day != 1:
        raise ValueError(f"Period month {period_month} must be the first day of a month.")

    generator = random.Random(f"{tenant_code}:{period_month.isoformat()}")
    records: list[PayrollRecord] = []
    employee_id = 1
    variation = mock_settings.salary_variation_rate

    for department in mock_settings.departments:
        multiplier = department_salary_multiplier(department.name, period_month, mock_settings)
        for _ in range(department.headcount):
            payroll_cost = department.monthly_salary * multiplier * generator.uniform(1 - variation, 1 + variation)
            records.append(
                PayrollRecord(
                    employee_id=employee_id,
                    department=department.name,
                    period_month=period_month,
                    payroll_cost=round(payroll_cost, 2),
                )
            )
            employee_id += 1

    return records


def summarize_payroll(records: list[PayrollRecord]) -> list[DepartmentPayroll]:
    if not records:
        raise ValueError("No payroll records to summarize: the extract step returned zero rows.")

    records_by_department: defaultdict[str, list[PayrollRecord]] = defaultdict(list)
    for record in records:
        records_by_department[record.department].append(record)

    return [
        DepartmentPayroll(
            period_month=department_records[0].period_month,
            department=department,
            headcount=len(department_records),
            payroll_cost=round(sum(record.payroll_cost for record in department_records), 2),
        )
        for department, department_records in records_by_department.items()
    ]


def validate_payroll(records: list[PayrollRecord], summaries: list[DepartmentPayroll]) -> None:
    summarized_headcount = sum(summary.headcount for summary in summaries)
    if summarized_headcount != len(records):
        raise ValueError(
            f"Reconciliation failed: payroll summaries cover {summarized_headcount} employees but the extract returned {len(records)}."
        )

    for summary in summaries:
        if summary.payroll_cost <= 0:
            raise ValueError(f"Department {summary.department}: payroll cost {summary.payroll_cost} must be more than zero.")

    raw_cost = sum(record.payroll_cost for record in records)
    summarized_cost = sum(summary.payroll_cost for summary in summaries)
    if not math.isclose(raw_cost, summarized_cost, rel_tol=PAYROLL_RECONCILIATION_TOLERANCE):
        raise ValueError(f"Reconciliation failed: payroll cost is {summarized_cost} in summaries but {raw_cost} in raw records.")
