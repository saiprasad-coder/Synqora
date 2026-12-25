def validate_semantic_config(config):
    errors = []

    if not isinstance(config, dict):
        return False, ["Semantic configuration must be a dictionary."]

    metrics = config.get("metrics", {})
    dimensions = config.get("dimensions", {})
    schema = config.get("schema", {})

    if not isinstance(metrics, dict):
        return False, ["Metrics must be a dictionary."]

    if not isinstance(dimensions, dict):
        return False, ["Dimensions must be a dictionary."]

    if not isinstance(schema, dict):
        return False, ["Schema must be a dictionary."]

    tables = schema.get("tables", {})

    if not isinstance(tables, dict):
        return False, ["Tables must be a dictionary."]

    if not metrics:
        errors.append("No metrics defined.")

    if not dimensions:
        errors.append("No dimensions defined.")

    if not tables:
        errors.append("No database tables defined.")

    # Validate table definitions
    for table_name, table in tables.items():

        if not isinstance(table, dict):
            errors.append(f"Table '{table_name}' must be a dictionary.")
            continue

        columns = table.get("columns", [])

        if not isinstance(columns, list):
            errors.append(f"Table '{table_name}' columns must be a list.")
            continue

        primary_key = table.get("primary_key")

        if primary_key and primary_key not in columns:
            errors.append(
                f"Table '{table_name}' has invalid primary key '{primary_key}'."
            )

        # Validate foreign keys
        foreign_keys = table.get("foreign_keys", [])

        if not isinstance(foreign_keys, list):
            errors.append(
                f"Table '{table_name}' foreign_keys must be a list."
            )
            continue

        for foreign_key in foreign_keys:

            if not isinstance(foreign_key, dict):
                errors.append(
                    f"Table '{table_name}' contains an invalid foreign key entry."
                )
                continue

            column = foreign_key.get("column")
            reference = foreign_key.get("references", "")

            if column not in columns:
                errors.append(
                    f"Table '{table_name}' has invalid foreign key column '{column}'."
                )
                continue

            if not isinstance(reference, str) or "." not in reference:
                errors.append(
                    f"Table '{table_name}' has invalid foreign key reference '{reference}'."
                )
                continue

            referenced_table, referenced_column = reference.split(".", 1)

            if referenced_table not in tables:
                errors.append(
                    f"Foreign key references unknown table '{referenced_table}'."
                )
            elif referenced_column not in tables[referenced_table].get("columns", []):
                errors.append(
                    f"Foreign key references unknown column '{reference}'."
                )

    # Validate metrics
    for metric_name, metric in metrics.items():

        if not isinstance(metric, dict):
            errors.append(f"Metric '{metric_name}' must be a dictionary.")
            continue

        table_name = metric.get("table")
        expression = metric.get("expression", "")

        if table_name not in tables:
            errors.append(
                f"Metric '{metric_name}' references unknown table '{table_name}'."
            )

        if not isinstance(expression, str) or not expression.strip():
            errors.append(
                f"Metric '{metric_name}' has no valid expression."
            )

    # Validate dimensions and join paths
    for dimension_name, dimension in dimensions.items():

        if not isinstance(dimension, dict):
            errors.append(f"Dimension '{dimension_name}' must be a dictionary.")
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

            if not isinstance(relationship, str) or "=" not in relationship:
                errors.append(
                    f"Dimension '{dimension_name}' has an invalid join relationship."
                )
                continue

            left, right = relationship.split("=", 1)

            for reference in (left.strip(), right.strip()):

                if "." not in reference:
                    errors.append(
                        f"Dimension '{dimension_name}' has invalid join reference '{reference}'."
                    )
                    continue

                ref_table, ref_column = reference.split(".", 1)

                if (
                    ref_table not in tables
                    or ref_column not in tables[ref_table].get("columns", [])
                ):
                    errors.append(
                        f"Dimension '{dimension_name}' references unknown join column '{reference}'."
                    )

    # Validate schema relationships
    relationships = schema.get("relationships", [])

    if not isinstance(relationships, list):
        errors.append("Schema relationships must be a list.")
    else:
        for relationship in relationships:

            if not isinstance(relationship, str) or "=" not in relationship:
                errors.append("Schema contains an invalid relationship.")
                continue

            left, right = relationship.split("=", 1)

            for reference in (left.strip(), right.strip()):

                if "." not in reference:
                    errors.append(
                        f"Schema contains invalid relationship reference '{reference}'."
                    )
                    continue

                ref_table, ref_column = reference.split(".", 1)

                if (
                    ref_table not in tables
                    or ref_column not in tables[ref_table].get("columns", [])
                ):
                    errors.append(
                        f"Schema relationship references unknown column '{reference}'."
                    )

    if errors:
        return False, errors

    return True, ["Semantic configuration validation successful."]