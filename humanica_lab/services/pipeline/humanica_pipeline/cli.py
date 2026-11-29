import argparse
import sys
from datetime import date

import psycopg
from loguru import logger

from humanica_pipeline.models import Dataset
from humanica_pipeline.onboarding import onboard_tenant
from humanica_pipeline.pipelines import generate_insights, load_financial_data, load_operational_data
from humanica_pipeline.settings import (
    load_admin_server_settings,
    load_database_names,
    load_insight_rule_settings,
    load_mock_data_settings,
    load_pipeline_server_settings,
    settings,
)
from humanica_pipeline.tenants import validate_tenant_code


def business_date_for(dataset: Dataset, business_date: date) -> date:
    """Financial data is monthly, so any date in a month means that month."""
    match dataset:
        case Dataset.operational:
            return business_date
        case Dataset.financial:
            return business_date.replace(day=1)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="humanica-pipeline", description="Per-tenant ETL for the Humanica executive data layer.")
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="Extract, transform, check, and publish one dataset for one tenant.")
    generate_insights_parser = commands.add_parser("generate-insights", help="Apply the insight rules to the published data.")
    for command_parser in (run_parser, generate_insights_parser):
        command_parser.add_argument("--tenant", required=True, type=validate_tenant_code, help="Tenant code, for example acme.")
        command_parser.add_argument("--dataset", required=True, type=Dataset, choices=list(Dataset))
        command_parser.add_argument(
            "--business-date",
            required=True,
            type=date.fromisoformat,
            help="The date to load. For the financial dataset, the month of this date.",
        )
    run_parser.add_argument("--dry-run", action="store_true", help="Run every step except the write to the database.")

    onboard_parser = commands.add_parser("onboard-tenant", help="Create the tenant database and tables, and register the tenant.")
    onboard_parser.add_argument("--tenant", required=True, type=validate_tenant_code)
    onboard_parser.add_argument("--name", required=True, help="Display name of the tenant.")
    return parser


def run_command(arguments: argparse.Namespace) -> None:
    database_names = load_database_names()

    match arguments.command:
        case "run":
            business_date = business_date_for(arguments.dataset, arguments.business_date)
            server_settings = load_pipeline_server_settings()
            match arguments.dataset:
                case Dataset.operational:
                    load_data = load_operational_data
                case Dataset.financial:
                    load_data = load_financial_data
            table_count, row_count = load_data(
                arguments.tenant, business_date, load_mock_data_settings(), server_settings, database_names, arguments.dry_run
            )
            logger.info("Tenant {}: loaded {} rows into {} table for {}", arguments.tenant, row_count, table_count, business_date)
        case "generate-insights":
            business_date = business_date_for(arguments.dataset, arguments.business_date)
            card_count = generate_insights(
                arguments.tenant,
                arguments.dataset,
                business_date,
                load_insight_rule_settings(),
                load_pipeline_server_settings(),
                database_names,
            )
            logger.info("Tenant {}: saved {} insight cards for {} {}", arguments.tenant, card_count, arguments.dataset, business_date)
        case "onboard-tenant":
            onboard_tenant(arguments.tenant, arguments.name, load_admin_server_settings(), database_names, settings.get("database_user"))


def main() -> int:
    arguments = build_argument_parser().parse_args()
    try:
        run_command(arguments)
    except (ValueError, psycopg.Error) as error:
        logger.error("Command {} failed: {}", arguments.command, error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
