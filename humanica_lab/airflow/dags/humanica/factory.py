from datetime import date, datetime, timedelta
from enum import StrEnum

from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import DAG, get_current_context, task, task_group
from pydantic import BaseModel

from humanica.pod import build_pipeline_pod_task
from humanica.settings import PLATFORM_CONNECTION_ID


class Dataset(StrEnum):
    operational = "operational"
    financial = "financial"


class PipelineCommand(StrEnum):
    run = "run"
    generate_insights = "generate-insights"


class PipelineDagSettings(BaseModel):
    dag_id: str
    dataset: Dataset
    schedule: str
    description: str


def business_date_for_run(dataset: Dataset, run_after: datetime) -> date:
    """The 02:00 daily run loads yesterday. The monthly run on day 1 loads the month before."""
    match dataset:
        case Dataset.operational:
            return (run_after - timedelta(days=1)).date()
        case Dataset.financial:
            return (run_after.replace(day=1) - timedelta(days=1)).date().replace(day=1)


def build_pipeline_dag(dag_settings: PipelineDagSettings) -> DAG:
    with DAG(
        dag_id=dag_settings.dag_id,
        description=dag_settings.description,
        schedule=dag_settings.schedule,
        start_date=datetime(2026, 11, 1),
        catchup=False,
        max_active_runs=1,
        tags=["humanica", dag_settings.dataset],
    ) as dag:

        @task
        def list_active_tenants() -> list[str]:
            rows = PostgresHook(postgres_conn_id=PLATFORM_CONNECTION_ID).get_records(
                "SELECT tenant_code FROM tenants WHERE is_active ORDER BY tenant_code"
            )
            if not rows:
                raise ValueError("No active tenants in platform.tenants. Run `make onboard TENANT=<code>` first.")
            return [row[0] for row in rows]

        @task
        def build_pod_arguments(tenant_code: str, command: PipelineCommand) -> list[str]:
            business_date = business_date_for_run(dag_settings.dataset, get_current_context()["dag_run"].run_after)
            return [
                command,
                "--tenant",
                tenant_code,
                "--dataset",
                dag_settings.dataset,
                "--business-date",
                business_date.isoformat(),
            ]

        # A mapped task group: Airflow makes one copy of this group per tenant.
        # Inside one copy, generate_insights waits only for run_pipeline of the same tenant,
        # so one failed tenant does not stop the others.
        @task_group(group_id="tenant")
        def process_tenant(tenant_code: str) -> None:
            pipeline_arguments = build_pod_arguments.override(task_id="pipeline_arguments")(tenant_code, PipelineCommand.run)
            insight_arguments = build_pod_arguments.override(task_id="insight_arguments")(tenant_code, PipelineCommand.generate_insights)

            run_pipeline = build_pipeline_pod_task("run_pipeline", pipeline_arguments)
            generate_insights = build_pipeline_pod_task("generate_insights", insight_arguments)

            run_pipeline >> generate_insights

        process_tenant.expand(tenant_code=list_active_tenants())

    return dag
