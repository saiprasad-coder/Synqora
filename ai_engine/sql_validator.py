import sqlglot
from sqlglot import exp


ALLOWED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items"
}


def validate_sql(sql: str):

    try:
        statements = sqlglot.parse(sql, read="postgres")

        if len(statements) != 1 or statements[0] is None:
            return False, "Only one SQL statement is allowed."

        tree = statements[0]

        if not isinstance(tree, exp.Select):
            return False, "Only SELECT queries are allowed."

        for table in tree.find_all(exp.Table):
            if table.name.lower() not in ALLOWED_TABLES:
                return False, f"Unauthorized table: {table.name}"

        return True, "SQL validation successful."

    except Exception as e:
        return False, f"Invalid SQL: {str(e)}"