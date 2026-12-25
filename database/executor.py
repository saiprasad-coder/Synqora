from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from database.db import engine


def execute_query(sql: str):
    try:
        with engine.connect() as connection:
            with connection.begin():

                # Allow only read-only database operations
                connection.exec_driver_sql(
                    "SET TRANSACTION READ ONLY"
                )

                # Stop queries running longer than 5 seconds
                connection.exec_driver_sql(
                    "SET LOCAL statement_timeout = '5000ms'"
                )

                result = connection.execute(text(sql))

                columns = list(result.keys())
                rows = []

                for row in result.mappings().all():
                    clean_row = {
                        key: float(value)
                        if isinstance(value, Decimal)
                        else value
                        for key, value in row.items()
                    }
                    rows.append(clean_row)

                return {
                    "success": True,
                    "row_count": len(rows),
                    "columns": columns,
                    "data": rows
                }

    except SQLAlchemyError as error:
        return {
            "success": False,
            "error": str(error)
        }