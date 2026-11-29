from datetime import timedelta

from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from airflow.sdk import XComArg
from kubernetes.client import models as kubernetes_models

from humanica.settings import (
    DATABASE_HOST,
    DATABASE_SECRET_KEY,
    DATABASE_SECRET_NAME,
    PIPELINE_IMAGE,
    PIPELINE_NAMESPACE,
    PIPELINE_SERVICE_ACCOUNT,
    TENANT_POOL,
)


def build_pipeline_pod_task(task_id: str, pod_arguments: XComArg) -> KubernetesPodOperator:
    """One Airflow task = one pod of the pipeline image, in the pipeline namespace."""
    return KubernetesPodOperator(
        task_id=task_id,
        name=task_id.replace("_", "-"),
        namespace=PIPELINE_NAMESPACE,
        service_account_name=PIPELINE_SERVICE_ACCOUNT,
        image=PIPELINE_IMAGE,
        image_pull_policy="IfNotPresent",
        arguments=pod_arguments,
        env_vars=[
            kubernetes_models.V1EnvVar(name="PIPELINE_DATABASE_HOST", value=DATABASE_HOST),
            kubernetes_models.V1EnvVar(
                name="PIPELINE_DATABASE_PASSWORD",
                value_from=kubernetes_models.V1EnvVarSource(
                    secret_key_ref=kubernetes_models.V1SecretKeySelector(name=DATABASE_SECRET_NAME, key=DATABASE_SECRET_KEY)
                ),
            ),
        ],
        container_resources=kubernetes_models.V1ResourceRequirements(
            requests={"cpu": "100m", "memory": "128Mi"},
            limits={"cpu": "500m", "memory": "256Mi"},
        ),
        pool=TENANT_POOL,
        get_logs=True,
        on_finish_action="delete_pod",
        in_cluster=True,
        startup_timeout_seconds=300,
        retries=1,
        retry_delay=timedelta(seconds=30),
    )
