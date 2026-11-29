from typing import Final, LiteralString

from humanica_pipeline.models import PublishTarget

ATTENDANCE_TARGET: Final = PublishTarget(table_name="department_daily_attendance", business_date_column="work_date")
PAYROLL_TARGET: Final = PublishTarget(table_name="department_monthly_payroll", business_date_column="period_month")

TENANT_TABLE_STATEMENTS: Final[list[LiteralString]] = [
    """
    CREATE TABLE IF NOT EXISTS department_daily_attendance (
        work_date             DATE          NOT NULL,
        department            TEXT          NOT NULL,
        headcount             INTEGER       NOT NULL,
        present_count         INTEGER       NOT NULL,
        leave_count           INTEGER       NOT NULL,
        absent_count          INTEGER       NOT NULL,
        overtime_hours_total  NUMERIC(8, 1) NOT NULL,
        attendance_rate       NUMERIC(5, 4) NOT NULL,
        loaded_at             TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
        PRIMARY KEY (work_date, department)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS department_monthly_payroll (
        period_month  DATE           NOT NULL,
        department    TEXT           NOT NULL,
        headcount     INTEGER        NOT NULL,
        payroll_cost  NUMERIC(14, 2) NOT NULL,
        loaded_at     TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
        PRIMARY KEY (period_month, department)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS insight_cards (
        insight_id     BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        dataset        TEXT        NOT NULL,
        business_date  DATE        NOT NULL,
        department     TEXT        NOT NULL,
        rule_name      TEXT        NOT NULL,
        title          TEXT        NOT NULL,
        evidence       TEXT        NOT NULL,
        detail         TEXT        NOT NULL,
        created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
]
