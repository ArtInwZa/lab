from datetime import date

import pytest

from humanica_pipeline.financial import generate_payroll_records, summarize_payroll, validate_payroll
from humanica_pipeline.models import MockDataSettings


def test_summary_reconciles_with_raw_records(mock_settings: MockDataSettings) -> None:
    records = generate_payroll_records("acme", date(2026, 8, 1), mock_settings)
    summaries = summarize_payroll(records)

    validate_payroll(records, summaries)
    assert sum(summary.headcount for summary in summaries) == 75


def test_spike_month_costs_more(mock_settings: MockDataSettings) -> None:
    august = summarize_payroll(generate_payroll_records("acme", date(2026, 8, 1), mock_settings))
    september = summarize_payroll(generate_payroll_records("acme", date(2026, 9, 1), mock_settings))

    august_cost = next(summary.payroll_cost for summary in august if summary.department == "Engineering")
    september_cost = next(summary.payroll_cost for summary in september if summary.department == "Engineering")
    assert september_cost / august_cost - 1 > 0.15


def test_period_must_be_first_day_of_month(mock_settings: MockDataSettings) -> None:
    with pytest.raises(ValueError, match="first day of a month"):
        generate_payroll_records("acme", date(2026, 8, 15), mock_settings)


def test_validation_fails_when_costs_do_not_reconcile(mock_settings: MockDataSettings) -> None:
    records = generate_payroll_records("acme", date(2026, 8, 1), mock_settings)
    summaries = summarize_payroll(records)
    summaries[0].payroll_cost *= 1.01

    with pytest.raises(ValueError, match="Reconciliation failed"):
        validate_payroll(records, summaries)
