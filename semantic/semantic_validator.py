import re


def _valid_column_reference(reference, tables):
    """Validate table.column references."""
    if not isinstance(reference, str) or reference.count(".") != 1:
        return False

    table_name, column_name = reference.split(".", 1)

    return (
        table_name in tables
        and isinstance(tables[table_name], dict)
        and column_name in tables[table_name].get("columns", [])
    )


def validate_semantic_config(config):
    errors = []

    if not isinstance(config, dict):
        return False, ["Semantic configuration must be a dictionary."]

    metrics = config.get("metrics")
    dimensions = config.get("dimensions")
    schema = config.get("schema")

    if not isinstance(metrics, dict):
        return False, ["Metrics must be a dictionary."]

    if not isinstance(dimensions, dict):
        return False, ["Dimensions must be a dictionary."]

    if not isinstance(schema, dict):
        return False, ["Schema must be a dictionary."]

    tables = schema.get("tables")

    if not isinstance(tables, dict):
        return False, ["Tables must be a dictionary."]

    if not metrics:
        errors.append("No metrics defined.")

    if not dimensions:
        errors.append("No dimensions defined.")

    if not tables:
        errors.append("No database tables defined.")

    # Validate tables
    for table_name, table in tables.items():

        if not isinstance(table, dict):
            errors.append(f"Table '{table_name}' must be a dictionary.")
            continue

        columns = table.get("columns")

        if (
            not isinstance(columns, list)
            or not columns
            or not all(isinstance(c, str) and c.strip() for c in columns)
        ):
            errors.append(
                f"Table '{table_name}' must have a non-empty columns list."
            )
            continue

        if len(columns) != len(set(columns)):
            errors.append(f"Table '{table_name}' has duplicate columns.")

        primary_key = table.get("primary_key")

        if not primary_key or primary_key not in columns:
            errors.append(
                f"Table '{table_name}' has an invalid primary key."
            )

        foreign_keys = table.get("foreign_keys", [])

        if not isinstance(foreign_keys, list):
            errors.append(
                f"Table '{table_name}' foreign_keys must be a list."
            )
            continue

        for foreign_key in foreign_keys:

            if not isinstance(foreign_key, dict):
                errors.append(
                    f"Table '{table_name}' has an invalid foreign key entry."
                )
                continue

            column = foreign_key.get("column")
            reference = foreign_key.get("references")

            if column not in columns:
                errors.append(
                    f"Table '{table_name}' has an invalid foreign key column."
                )

            if not isinstance(reference, str) or reference.count(".") != 1:
                errors.append(
                    f"Table '{table_name}' has invalid foreign key reference '{reference}'."
                )
                continue

            referenced_table, referenced_column = reference.split(".", 1)

            if referenced_table not in tables:
                errors.append(
                    f"Foreign key references unknown table '{referenced_table}'."
                )
            elif (
                not isinstance(tables[referenced_table], dict)
                or referenced_column not in tables[referenced_table].get("columns", [])
            ):
                errors.append(
                    f"Foreign key references unknown column '{reference}'."
                )

    # Validate metrics
    pattern = (
        r"\s*(?:SUM|AVG|COUNT|MIN|MAX)\s*"
        r"\(\s*(?:\*|[a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*"
    )

    for metric_name, metric in metrics.items():

        if not isinstance(metric, dict):
            errors.append(f"Metric '{metric_name}' must be a dictionary.")
            continue

        table_name = metric.get("table")
        expression = metric.get("expression")

        if table_name not in tables:
            errors.append(
                f"Metric '{metric_name}' references unknown table '{table_name}'."
            )
            continue

        if not isinstance(expression, str) or not re.fullmatch(
            pattern, expression, re.IGNORECASE
        ):
            errors.append(
                f"Metric '{metric_name}' has an unsupported expression."
            )
            continue

        column = re.search(
            r"\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)",
            expression
        )

        if column:
            column_name = column.group(1)

            if column_name not in tables[table_name].get("columns", []):
                errors.append(
                    f"Metric '{metric_name}' references unknown column '{column_name}'."
                )

    # Validate dimensions
    for dimension_name, dimension in dimensions.items():

        if not isinstance(dimension, dict):
            errors.append(
                f"Dimension '{dimension_name}' must be a dictionary."
            )
            continue

        table_name = dimension.get("table")
        column_name = dimension.get("column")

        if table_name not in tables:
            errors.append(
                f"Dimension '{dimension_name}' references unknown table '{table_name}'."
            )
            continue

        columns = tables[table_name].get("columns", [])

        if column_name not in columns:
            errors.append(
                f"Dimension '{dimension_name}' references unknown column '{column_name}'."
            )

        join_path = dimension.get("join_path", [])

        if not isinstance(join_path, list):
            errors.append(
                f"Dimension '{dimension_name}' join_path must be a list."
            )
            continue

        for relationship in join_path:

            if not isinstance(relationship, str) or relationship.count("=") != 1:
                errors.append(
                    f"Dimension '{dimension_name}' has an invalid join relationship."
                )
                continue

            left, right = relationship.split("=")

            if (
                not _valid_column_reference(left.strip(), tables)
                or not _valid_column_reference(right.strip(), tables)
            ):
                errors.append(
                    f"Dimension '{dimension_name}' references an unknown join column."
                )

    # Validate schema relationships
    relationships = schema.get("relationships", [])

    if not isinstance(relationships, list):
        errors.append("Schema relationships must be a list.")
    else:
        for relationship in relationships:

            if not isinstance(relationship, str) or relationship.count("=") != 1:
                errors.append("Schema contains an invalid relationship.")
                continue

            left, right = relationship.split("=")

            if (
                not _valid_column_reference(left.strip(), tables)
                or not _valid_column_reference(right.strip(), tables)
            ):
                errors.append(
                    "Schema relationship references an unknown column."
                )

    # Validate business rules
    business_rules = schema.get("business_rules", [])

    if not isinstance(business_rules, list):
        errors.append("Schema business_rules must be a list.")
    elif not all(
        isinstance(rule, str) and rule.strip()
        for rule in business_rules
    ):
        errors.append("Schema contains an invalid business rule.")

    if errors:
        return False, errors

    return True, ["Semantic configuration validation successful."]