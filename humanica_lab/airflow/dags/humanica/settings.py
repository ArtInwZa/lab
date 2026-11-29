import os
from typing import Final

# The Airflow image gets the pipeline image name at build time (see airflow/Dockerfile),
# so both images always come from the same `make images` run.
PIPELINE_IMAGE: Final = os.environ["HUMANICA_PIPELINE_IMAGE"]

PIPELINE_NAMESPACE: Final = os.environ.get("HUMANICA_PIPELINE_NAMESPACE", "humanica-pipeline")
PIPELINE_SERVICE_ACCOUNT: Final = os.environ.get("HUMANICA_PIPELINE_SERVICE_ACCOUNT", "humanica-pipeline")
DATABASE_HOST: Final = os.environ.get("HUMANICA_DATABASE_HOST", "postgres.humanica-data.svc.cluster.local")
DATABASE_SECRET_NAME: Final = "pipeline-database"
DATABASE_SECRET_KEY: Final = "password"

PLATFORM_CONNECTION_ID: Final = "platform_db"
TENANT_POOL: Final = "tenant_pipeline"
