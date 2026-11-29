from loguru import logger
from psycopg import sql

from humanica_pipeline.database import connect_to_database
from humanica_pipeline.models import DatabaseNames, DatabaseServerSettings
from humanica_pipeline.schema import TENANT_TABLE_STATEMENTS
from humanica_pipeline.tenants import tenant_database_name


def create_tenant_database(admin_settings: DatabaseServerSettings, database_names: DatabaseNames, database_name: str, owner: str) -> bool:
    # CREATE DATABASE cannot run inside a transaction, so this connection uses autocommit.
    connection = connect_to_database(admin_settings, database_names.maintenance, autocommit=True)
    try:
        exists = connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database_name,)).fetchone() is not None
        if exists:
            return False
        connection.execute(
            sql.SQL("CREATE DATABASE {database} OWNER {owner}").format(database=sql.Identifier(database_name), owner=sql.Identifier(owner))
        )
        return True
    finally:
        connection.close()


def create_tenant_tables(admin_settings: DatabaseServerSettings, database_name: str, owner: str) -> None:
    connection = connect_to_database(admin_settings, database_name)
    try:
        with connection.transaction():
            # The tables belong to the pipeline user, not to the admin that creates them.
            connection.execute(sql.SQL("SET LOCAL ROLE {owner}").format(owner=sql.Identifier(owner)))
            for statement in TENANT_TABLE_STATEMENTS:
                connection.execute(statement)
    finally:
        connection.close()


def register_tenant(admin_settings: DatabaseServerSettings, database_names: DatabaseNames, tenant_code: str, display_name: str) -> None:
    database_name = tenant_database_name(tenant_code, database_names.tenant_prefix)
    connection = connect_to_database(admin_settings, database_names.platform)
    try:
        with connection.transaction():
            connection.execute(
                """
                INSERT INTO tenants (tenant_code, display_name, database_name, is_active)
                VALUES (%s, %s, %s, TRUE)
                ON CONFLICT (tenant_code) DO UPDATE SET display_name = EXCLUDED.display_name, is_active = TRUE
                """,
                (tenant_code, display_name, database_name),
            )
    finally:
        connection.close()


def onboard_tenant(
    tenant_code: str,
    display_name: str,
    admin_settings: DatabaseServerSettings,
    database_names: DatabaseNames,
    pipeline_user: str,
) -> None:
    database_name = tenant_database_name(tenant_code, database_names.tenant_prefix)

    created = create_tenant_database(admin_settings, database_names, database_name, pipeline_user)
    logger.info("Database {} {}", database_name, "created" if created else "already exists")

    create_tenant_tables(admin_settings, database_name, pipeline_user)
    logger.info("Tables are ready in {}", database_name)

    register_tenant(admin_settings, database_names, tenant_code, display_name)
    logger.info("Tenant {} is registered and active in {}.tenants", tenant_code, database_names.platform)
