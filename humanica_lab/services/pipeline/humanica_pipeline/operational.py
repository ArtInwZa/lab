import math
import random
from collections import Counter, defaultdict
from datetime import date
from typing import Final

from humanica_pipeline.models import AttendanceRecord, AttendanceStatus, DepartmentAttendance, MockDataSettings

OVERTIME_TOLERANCE_HOURS: Final = 0.05


def pick_attendance_status(draw: float, leave_rate: float, absent_rate: float) -> AttendanceStatus:
    if draw < absent_rate:
        return AttendanceStatus.absent
    if draw < absent_rate + leave_rate:
        return AttendanceStatus.leave
    return AttendanceStatus.present


def department_absent_rate(department: str, work_date: date, mock_settings: MockDataSettings) -> float:
    drop = mock_settings.attendance_drop
    if department == drop.department and work_date.weekday() == drop.weekday:
        return mock_settings.absent_rate + drop.extra_absent_rate
    return mock_settings.absent_rate


def generate_attendance_records(tenant_code: str, work_date: date, mock_settings: MockDataSettings) -> list[AttendanceRecord]:
    if not mock_settings.departments:
        raise ValueError("No departments are configured in mock_departments, so no attendance records can be generated.")

    generator = random.Random(f"{tenant_code}:{work_date.isoformat()}")
    records: list[AttendanceRecord] = []
    employee_id = 1

    for department in mock_settings.departments:
        absent_rate = department_absent_rate(department.name, work_date, mock_settings)
        for _ in range(department.headcount):
            status = pick_attendance_status(generator.random(), mock_settings.leave_rate, absent_rate)
            overtime_hours = round(generator.uniform(0, mock_settings.maximum_overtime_hours), 1)
            records.append(
                AttendanceRecord(
                    employee_id=employee_id,
                    department=department.name,
                    work_date=work_date,
                    status=status,
                    overtime_hours=overtime_hours if status == AttendanceStatus.present else 0.0,
                )
            )
            employee_id += 1

    return records


def summarize_attendance(records: list[AttendanceRecord]) -> list[DepartmentAttendance]:
    if not records:
        raise ValueError("No attendance records to summarize: the extract step returned zero rows.")

    records_by_department: defaultdict[str, list[AttendanceRecord]] = defaultdict(list)
    for record in records:
        records_by_department[record.department].append(record)

    summaries: list[DepartmentAttendance] = []
    for department, department_records in records_by_department.items():
        status_counts = Counter(record.status for record in department_records)
        headcount = len(department_records)
        present_count = status_counts[AttendanceStatus.present]
        summaries.append(
            DepartmentAttendance(
                work_date=department_records[0].work_date,
                department=department,
                headcount=headcount,
                present_count=present_count,
                leave_count=status_counts[AttendanceStatus.leave],
                absent_count=status_counts[AttendanceStatus.absent],
                overtime_hours_total=round(sum(record.overtime_hours for record in department_records), 1),
                attendance_rate=round(present_count / headcount, 4),
            )
        )
    return summaries


def validate_attendance(records: list[AttendanceRecord], summaries: list[DepartmentAttendance]) -> None:
    summarized_headcount = sum(summary.headcount for summary in summaries)
    if summarized_headcount != len(records):
        raise ValueError(
            f"Reconciliation failed: summaries cover {summarized_headcount} employees but the extract returned {len(records)} records."
        )

    for summary in summaries:
        counted_employees = summary.present_count + summary.leave_count + summary.absent_count
        if counted_employees != summary.headcount:
            raise ValueError(
                f"Department {summary.department}: present, leave and absent add up to {counted_employees}, expected {summary.headcount}."
            )
        if not 0 <= summary.attendance_rate <= 1:
            raise ValueError(f"Department {summary.department}: attendance rate {summary.attendance_rate} is outside 0 to 1.")

    raw_overtime = sum(record.overtime_hours for record in records)
    summarized_overtime = sum(summary.overtime_hours_total for summary in summaries)
    if not math.isclose(raw_overtime, summarized_overtime, abs_tol=OVERTIME_TOLERANCE_HOURS):
        raise ValueError(f"Reconciliation failed: overtime hours are {summarized_overtime} in summaries but {raw_overtime} in raw records.")
