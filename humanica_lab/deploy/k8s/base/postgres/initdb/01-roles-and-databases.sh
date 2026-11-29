#!/usr/bin/env bash
# Runs once, when the Postgres volume is empty. The official Postgres image runs every
# file in /docker-entrypoint-initdb.d on first start. To run it again, delete the volume.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    CREATE ROLE airflow  LOGIN PASSWORD '${AIRFLOW_DATABASE_PASSWORD}';
    CREATE ROLE pipeline LOGIN PASSWORD '${PIPELINE_DATABASE_PASSWORD}';

    CREATE DATABASE airflow  OWNER airflow;
    CREATE DATABASE platform OWNER postgres;
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname platform <<-EOSQL
    CREATE TABLE tenants (
        tenant_code    TEXT        PRIMARY KEY,
        display_name   TEXT        NOT NULL,
        database_name  TEXT        NOT NULL UNIQUE,
        is_active      BOOLEAN     NOT NULL DEFAULT TRUE,
        created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    -- Airflow only needs to know which tenants to run.
    GRANT SELECT ON tenants TO airflow;
EOSQL
