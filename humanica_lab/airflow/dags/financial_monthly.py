from airflow.sdk import DAG

from humanica.factory import Dataset, PipelineDagSettings, build_pipeline_dag

dag: DAG = build_pipeline_dag(
    PipelineDagSettings(
        dag_id="humanica_financial_monthly",
        dataset=Dataset.financial,
        schedule="0 3 1 * *",
        description="On day 1 of each month at 03:00: load last month's payroll for every active tenant, then generate insights.",
    )
)
