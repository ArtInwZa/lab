from datetime import date, datetime

import pytest
from airflow.models.dagbag import DagBag

from humanica.factory import Dataset, business_date_for_run

EXPECTED_DAG_IDS = {"humanica_operational_daily", "humanica_financial_monthly"}
EXPECTED_TASK_IDS = {
    "list_active_tenants",
    "tenant.pipeline_arguments",
    "tenant.insight_arguments",
    "tenant.run_pipeline",
    "tenant.generate_insights",
}


@pytest.fixture(scope="module")
def dag_bag() -> DagBag:
    return DagBag(dag_folder="dags", include_examples=False)


def test_dags_import_without_errors(dag_bag: DagBag) -> None:
    assert dag_bag.import_errors == {}


def test_expected_dags_exist(dag_bag: DagBag) -> None:
    assert set(dag_bag.dag_ids) == EXPECTED_DAG_IDS


@pytest.mark.parametrize("dag_id", sorted(EXPECTED_DAG_IDS))
def test_each_dag_has_the_tenant_flow(dag_bag: DagBag, dag_id: str) -> None:
    dag = dag_bag.get_dag(dag_id)
    assert dag is not None
    assert set(dag.task_ids) == EXPECTED_TASK_IDS
    assert dag.get_task("tenant.generate_insights").upstream_task_ids >= {"tenant.run_pipeline"}
    assert dag.get_task("tenant.run_pipeline").pool == "tenant_pipeline"


def test_operational_run_loads_yesterday() -> None:
    assert business_date_for_run(Dataset.operational, datetime(2026, 11, 13, 2)) == date(2026, 11, 12)


def test_financial_run_loads_last_month() -> None:
    assert business_date_for_run(Dataset.financial, datetime(2026, 1, 1, 3)) == date(2025, 12, 1)
