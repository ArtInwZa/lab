from airflow.sdk import DAG

from humanica.factory import Dataset, PipelineDagSettings, build_pipeline_dag

dag: DAG = build_pipeline_dag(
    PipelineDagSettings(
        dag_id="humanica_operational_daily",
        dataset=Dataset.operational,
        schedule="0 2 * * *",
        description="Every day at 02:00: load yesterday's attendance for every active tenant, then generate insights.",
    )
)
