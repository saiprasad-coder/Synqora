import re
import sqlglot
from sqlglot import exp


ALLOWED_TABLES = {
    "production",
    "plants",
    "regions"
}

UNSUPPORTED_KEYWORDS = {
    "customer",
    "customers",
    "order",
    "orders",
    "payment",
    "payments",
    "invoice",
    "invoices"
}

DANGEROUS_FUNCTIONS = {
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "pg_sleep",
    "lo_import",
    "lo_export",
    "dblink",
    "dblink_exec"
}

MAX_LIMIT = 1000


def validate_sql(sql: str):

    try:
        if not sql or not sql.strip():
            return False, "SQL query cannot be empty."

        # Reject SQL comments
        if "--" in sql or "/*" in sql or "*/" in sql:
            return False, "SQL comments are not allowed."

        # Parse PostgreSQL SQL
        statements = sqlglot.parse(sql, read="postgres")

        if len(statements) != 1 or statements[0] is None:
            return False, "Only one SQL statement is allowed."

        tree = statements[0]

        # Allow only SELECT queries
        if not isinstance(tree, exp.Query):
            return False, "Only SELECT queries are allowed."

        # Reject SELECT INTO
        if tree.find(exp.Into):
            return False, "SELECT INTO is not allowed."

        # Reject dangerous AST operations
        forbidden_nodes = (
            exp.Insert,
            exp.Update,
            exp.Delete,
            exp.Drop,
            exp.Alter,
            exp.Create,
            exp.Command
        )

        for node in tree.walk():
            if isinstance(node, forbidden_nodes):
                return False, "Prohibited SQL operation detected."

            # Reject dangerous functions
            if isinstance(node, exp.Anonymous):
                if node.name.lower() in DANGEROUS_FUNCTIONS:
                    return False, "Dangerous SQL function detected."

        # Validate table names
        for table in tree.find_all(exp.Table):
            if table.name.lower() not in ALLOWED_TABLES:
                return False, f"Unauthorized table: {table.name}"

        # Enforce maximum result limit
        limit_clause = tree.args.get("limit")

        if limit_clause is None:
            tree = tree.limit(MAX_LIMIT)
        else:
            limit_value = limit_clause.expression

            if not isinstance(limit_value, exp.Literal) or not limit_value.is_int:
                return False, "LIMIT must be a numeric constant."

            if int(limit_value.this) > MAX_LIMIT:
                limit_clause.set(
                    "expression",
                    exp.Literal.number(MAX_LIMIT)
                )

        # Store sanitized SQL for the orchestrator
        sanitized_sql = tree.sql(dialect="postgres")

        return True, "SQL validation successful.", sanitized_sql

    except Exception as error:
        return False, f"Invalid SQL: {str(error)}"


def validate_question(question: str):

    question_lower = question.lower()

    for keyword in UNSUPPORTED_KEYWORDS:
        pattern = r"\b" + re.escape(keyword) + r"\b"

        if re.search(pattern, question_lower):
            return False, (
                f"Unsupported request: '{keyword}' "
                "is not available in Synqora database."
            )

    return True, "Question validation successful."
