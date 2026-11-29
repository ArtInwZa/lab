import psycopg

from humanica_pipeline.models import DatabaseServerSettings


def connect_to_database(server_settings: DatabaseServerSettings, database_name: str, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(
        host=server_settings.host,
        port=server_settings.port,
        dbname=database_name,
        user=server_settings.user,
        password=server_settings.password,
        autocommit=autocommit,
    )
