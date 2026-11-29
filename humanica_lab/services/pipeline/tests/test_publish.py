"""Checks the safe publish against a real Postgres.

Run it with `make test-database`. That target forwards the cluster Postgres to localhost and sets
PIPELINE_DATABASE_PASSWORD. Without the password, these tests are skipped.
"""

import os
from collections.abc import Iterator
from datetime import date

import psycopg
import pytest

from humanica_pipeline.database import connect_to_database
from humanica_pipeline.models import DepartmentPayroll, PublishTarget
from humanica_pipeline.publish import publish_rows
from humanica_pipeline.settings import load_pipeline_server_settings

pytestmark = [
    pytest.mark.database,
    pytest.mark.skipif(not os.environ.get("PIPELINE_DATABASE_PASSWORD"), reason="PIPELINE_DATABASE_PASSWORD is not set"),
]

TEST_TARGET = PublishTarget(table_name="publish_test_payroll", business_date_column="period_month")
AUGUST = date(2026, 8, 1)


def payroll_row(period_month: date, payroll_cost: float, department: str = "Sales") -> DepartmentPayroll:
    return DepartmentPayroll(period_month=period_month, department=department, headcount=10, payroll_cost=payroll_cost)


@pytest.fixture
def connection() -> Iterator[psycopg.Connection]:
    test_database = os.environ.get("PIPELINE_TEST_DATABASE_NAME", "tenant_acme")
    connection = connect_to_database(load_pipeline_server_settings(), test_database)
    try:
        connection.execute(
            "CREATE TEMPORARY TABLE publish_test_payroll "
            "(period_month DATE NOT NULL, department TEXT NOT NULL, headcount INTEGER NOT NULL, payroll_cost NUMERIC(14, 2) NOT NULL)"
        )
        connection.commit()
        yield connection
    finally:
        connection.close()


def read_costs(connection: psycopg.Connection) -> list[float]:
    rows = connection.execute("SELECT payroll_cost FROM publish_test_payroll ORDER BY department").fetchall()
    return [float(row[0]) for row in rows]


def test_publish_replaces_the_rows_of_the_date(connection: psycopg.Connection) -> None:
    publish_rows(connection, TEST_TARGET, AUGUST, [payroll_row(AUGUST, 100)])
    publish_rows(connection, TEST_TARGET, AUGUST, [payroll_row(AUGUST, 200)])

    assert read_costs(connection) == [200.0]


def test_failed_publish_keeps_the_previous_data(connection: psycopg.Connection) -> None:
    publish_rows(connection, TEST_TARGET, AUGUST, [payroll_row(AUGUST, 100)])

    rows_with_wrong_date = [payroll_row(AUGUST, 999, "Finance"), payroll_row(date(2026, 9, 1), 999, "Sales")]
    with pytest.raises(ValueError, match="Staging check failed"):
        publish_rows(connection, TEST_TARGET, AUGUST, rows_with_wrong_date)

    assert read_costs(connection) == [100.0]
