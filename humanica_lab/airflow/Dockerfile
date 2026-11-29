# The official Airflow image plus our DAGs. Every Airflow pod (scheduler, api-server,
# dag-processor) runs this image, so they all see the same DAG code.

FROM apache/airflow:3.2.2 AS runtime
ARG PIPELINE_IMAGE
ENV HUMANICA_PIPELINE_IMAGE=${PIPELINE_IMAGE}
COPY --chown=airflow:root dags/ /opt/airflow/dags/

# `make test-dags` builds this stage. The tests run inside the real Airflow image,
# so they use the same Airflow and provider versions as the cluster.
FROM runtime AS test
RUN pip install --no-cache-dir pytest==9.2.0
COPY --chown=airflow:root tests/ /opt/airflow/tests/
WORKDIR /opt/airflow
ENV PYTHONPATH=/opt/airflow/dags
# Airflow 3 needs a metadata database even to parse DAGs. The test stage uses a throwaway SQLite file.
RUN airflow db migrate >/dev/null && python -m pytest -q -p no:cacheprovider tests

FROM runtime
