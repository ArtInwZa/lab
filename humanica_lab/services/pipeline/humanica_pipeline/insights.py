from collections import defaultdict
from datetime import date, timedelta

import psycopg
from loguru import logger
from psycopg.rows import class_row

from humanica_pipeline.models import Dataset, DepartmentAttendance, DepartmentPayroll, InsightCard, InsightRule, InsightRuleSettings


def previous_month_start(period_month: date) -> date:
    return (period_month.replace(day=1) - timedelta(days=1)).replace(day=1)


def find_attendance_drops(
    current_rows: list[DepartmentAttendance],
    history_rows: list[DepartmentAttendance],
    rule_settings: InsightRuleSettings,
) -> list[InsightCard]:
    history_rates_by_department: defaultdict[str, list[float]] = defaultdict(list)
    for row in history_rows:
        history_rates_by_department[row.department].append(row.attendance_rate)

    cards: list[InsightCard] = []
    for row in current_rows:
        history_rates = history_rates_by_department[row.department]
        if len(history_rates) < rule_settings.attendance_minimum_history_days:
            continue
        average_rate = sum(history_rates) / len(history_rates)
        if average_rate - row.attendance_rate <= rule_settings.attendance_drop_points:
            continue
        cards.append(
            InsightCard(
                dataset=Dataset.operational,
                business_date=row.work_date,
                department=row.department,
                rule_name=InsightRule.attendance_drop,
                title=f"{row.department} attendance dropped to {row.attendance_rate:.0%}",
                evidence=(
                    f"{row.attendance_rate:.1%} on {row.work_date} against an average of {average_rate:.1%} "
                    f"over the previous {len(history_rates)} days."
                ),
                detail=f"{row.absent_count} absent and {row.leave_count} on leave, out of {row.headcount} employees.",
            )
        )
    return cards


def find_payroll_increases(
    current_rows: list[DepartmentPayroll],
    previous_rows: list[DepartmentPayroll],
    rule_settings: InsightRuleSettings,
) -> list[InsightCard]:
    previous_cost_by_department = {row.department: row.payroll_cost for row in previous_rows}

    cards: list[InsightCard] = []
    for row in current_rows:
        previous_cost = previous_cost_by_department.get(row.department)
        if not previous_cost:
            continue
        increase_rate = row.payroll_cost / previous_cost - 1
        if increase_rate <= rule_settings.payroll_increase_rate:
            continue
        cards.append(
            InsightCard(
                dataset=Dataset.financial,
                business_date=row.period_month,
                department=row.department,
                rule_name=InsightRule.payroll_increase,
                title=f"{row.department} payroll cost went up {increase_rate:.0%}",
                evidence=f"{row.payroll_cost:,.2f} in {row.period_month:%Y-%m} against {previous_cost:,.2f} the month before.",
                detail=f"{row.headcount} employees. The rule triggers above {rule_settings.payroll_increase_rate:.0%}.",
            )
        )
    return cards


def read_attendance(connection: psycopg.Connection, first_date: date, last_date: date) -> list[DepartmentAttendance]:
    with connection.cursor(row_factory=class_row(DepartmentAttendance)) as cursor:
        cursor.execute(
            """
            SELECT work_date, department, headcount, present_count, leave_count, absent_count, overtime_hours_total, attendance_rate
            FROM department_daily_attendance
            WHERE work_date BETWEEN %s AND %s
            """,
            (first_date, last_date),
        )
        return cursor.fetchall()


def read_payroll(connection: psycopg.Connection, period_month: date) -> list[DepartmentPayroll]:
    with connection.cursor(row_factory=class_row(DepartmentPayroll)) as cursor:
        cursor.execute(
            "SELECT period_month, department, headcount, payroll_cost FROM department_monthly_payroll WHERE period_month = %s",
            (period_month,),
        )
        return cursor.fetchall()


def build_operational_insights(connection: psycopg.Connection, work_date: date, rule_settings: InsightRuleSettings) -> list[InsightCard]:
    current_rows = read_attendance(connection, work_date, work_date)
    if not current_rows:
        raise ValueError(f"No attendance rows for {work_date}. Run the operational pipeline for this date first.")
    history_rows = read_attendance(
        connection, work_date - timedelta(days=rule_settings.attendance_history_days), work_date - timedelta(days=1)
    )
    return find_attendance_drops(current_rows, history_rows, rule_settings)


def build_financial_insights(connection: psycopg.Connection, period_month: date, rule_settings: InsightRuleSettings) -> list[InsightCard]:
    current_rows = read_payroll(connection, period_month)
    if not current_rows:
        raise ValueError(f"No payroll rows for {period_month:%Y-%m}. Run the financial pipeline for this month first.")
    previous_rows = read_payroll(connection, previous_month_start(period_month))
    return find_payroll_increases(current_rows, previous_rows, rule_settings)


def save_insight_cards(connection: psycopg.Connection, dataset: Dataset, business_date: date, cards: list[InsightCard]) -> int:
    with connection.transaction():
        connection.execute("DELETE FROM insight_cards WHERE dataset = %s AND business_date = %s", (dataset, business_date))
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO insight_cards (dataset, business_date, department, rule_name, title, evidence, detail)
                VALUES (%(dataset)s, %(business_date)s, %(department)s, %(rule_name)s, %(title)s, %(evidence)s, %(detail)s)
                """,
                [card.model_dump() for card in cards],
            )
    for card in cards:
        logger.info("Insight card: {} | {}", card.title, card.evidence)
    return len(cards)
