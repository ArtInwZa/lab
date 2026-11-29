from datetime import date

from loguru import logger

from humanica_pipeline.database import connect_to_database
from humanica_pipeline.financial import generate_payroll_records, summarize_payroll, validate_payroll
from humanica_pipeline.insights import build_financial_insights, build_operational_insights, save_insight_cards
from humanica_pipeline.models import DatabaseNames, DatabaseServerSettings, Dataset, InsightRuleSettings, MockDataSettings
from humanica_pipeline.operational import generate_attendance_records, summarize_attendance, validate_attendance
from humanica_pipeline.publish import publish_rows
from humanica_pipeline.schema import ATTENDANCE_TARGET, PAYROLL_TARGET
from humanica_pipeline.tenants import tenant_database_name


def load_operational_data(
    tenant_code: str,
    work_date: date,
    mock_settings: MockDataSettings,
    server_settings: DatabaseServerSettings,
    database_names: DatabaseNames,
    dry_run: bool = False,
) -> tuple[int, int]:
    records = generate_attendance_records(tenant_code, work_date, mock_settings)
    summaries = summarize_attendance(records)
    validate_attendance(records, summaries)
    logger.info(
        "Tenant {}: {} attendance records became {} department rows and passed all checks", tenant_code, len(records), len(summaries)
    )

    if dry_run:
        logger.info("Dry run: skipping the write of {} rows", len(summaries))
        return (1, len(summaries))

    connection = connect_to_database(server_settings, tenant_database_name(tenant_code, database_names.tenant_prefix))
    try:
        row_count = publish_rows(connection, ATTENDANCE_TARGET, work_date, summaries)
    finally:
        connection.close()
    return (1, row_count)


def load_financial_data(
    tenant_code: str,
    period_month: date,
    mock_settings: MockDataSettings,
    server_settings: DatabaseServerSettings,
    database_names: DatabaseNames,
    dry_run: bool = False,
) -> tuple[int, int]:
    records = generate_payroll_records(tenant_code, period_month, mock_settings)
    summaries = summarize_payroll(records)
    validate_payroll(records, summaries)
    logger.info("Tenant {}: {} payroll records became {} department rows and passed all checks", tenant_code, len(records), len(summaries))

    if dry_run:
        logger.info("Dry run: skipping the write of {} rows", len(summaries))
        return (1, len(summaries))

    connection = connect_to_database(server_settings, tenant_database_name(tenant_code, database_names.tenant_prefix))
    try:
        row_count = publish_rows(connection, PAYROLL_TARGET, period_month, summaries)
    finally:
        connection.close()
    return (1, row_count)


def generate_insights(
    tenant_code: str,
    dataset: Dataset,
    business_date: date,
    rule_settings: InsightRuleSettings,
    server_settings: DatabaseServerSettings,
    database_names: DatabaseNames,
) -> int:
    connection = connect_to_database(server_settings, tenant_database_name(tenant_code, database_names.tenant_prefix))
    try:
        match dataset:
            case Dataset.operational:
                cards = build_operational_insights(connection, business_date, rule_settings)
            case Dataset.financial:
                cards = build_financial_insights(connection, business_date, rule_settings)
        return save_insight_cards(connection, dataset, business_date, cards)
    finally:
        connection.close()
