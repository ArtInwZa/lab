from collections.abc import Sequence
from datetime import date

import psycopg
from loguru import logger
from psycopg import sql
from pydantic import BaseModel

from humanica_pipeline.models import PublishTarget


def count_staged_rows(connection: psycopg.Connection, query: sql.Composed, parameters: tuple[date, ...] = ()) -> int:
    result = connection.execute(query, parameters).fetchone()
    if result is None:
        raise RuntimeError("COUNT query on the staging table returned no row.")
    return result[0]


def publish_rows(connection: psycopg.Connection, target: PublishTarget, business_date: date, rows: Sequence[BaseModel]) -> int:
    """Replace the rows of one business date in the live table, or change nothing.

    The rows go to a staging table first. The staging table is checked. Only then, in the same
    transaction, the old rows of that date are deleted and the new rows are copied in.
    If any step fails, the transaction rolls back and the live table keeps its previous data.
    """
    if not rows:
        raise ValueError(f"No rows to publish into {target.table_name} for {business_date}: the transform step returned zero rows.")

    columns = list(rows[0].model_dump().keys())
    live_table = sql.Identifier(target.table_name)
    staging_table = sql.Identifier(f"{target.table_name}_staging")
    date_column = sql.Identifier(target.business_date_column)
    column_list = sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    value_list = sql.SQL(", ").join(sql.Placeholder(column) for column in columns)

    with connection.transaction():
        connection.execute(
            sql.SQL("CREATE TEMPORARY TABLE {staging} (LIKE {live} INCLUDING DEFAULTS) ON COMMIT DROP").format(
                staging=staging_table, live=live_table
            )
        )
        with connection.cursor() as cursor:
            cursor.executemany(
                sql.SQL("INSERT INTO {staging} ({columns}) VALUES ({values})").format(
                    staging=staging_table, columns=column_list, values=value_list
                ),
                [row.model_dump() for row in rows],
            )

        staged_row_count = count_staged_rows(connection, sql.SQL("SELECT COUNT(*) FROM {staging}").format(staging=staging_table))
        if staged_row_count != len(rows):
            raise ValueError(f"Staging check failed for {target.table_name}: staged {staged_row_count} rows, expected {len(rows)}.")

        rows_with_other_date = count_staged_rows(
            connection,
            sql.SQL("SELECT COUNT(*) FROM {staging} WHERE {date_column} <> %s").format(staging=staging_table, date_column=date_column),
            (business_date,),
        )
        if rows_with_other_date:
            raise ValueError(
                f"Staging check failed for {target.table_name}: {rows_with_other_date} rows are not for business date {business_date}."
            )

        deleted = connection.execute(
            sql.SQL("DELETE FROM {live} WHERE {date_column} = %s").format(live=live_table, date_column=date_column),
            (business_date,),
        ).rowcount
        connection.execute(
            sql.SQL("INSERT INTO {live} ({columns}) SELECT {columns} FROM {staging}").format(
                live=live_table, columns=column_list, staging=staging_table
            )
        )

    logger.info("Published {} rows into {} for {} (replaced {} old rows)", len(rows), target.table_name, business_date, deleted)
    return len(rows)
