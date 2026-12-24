def validate_semantic_config(config):
    errors = []

    metrics = config.get("metrics", {})
    dimensions = config.get("dimensions", {})
    schema = config.get("schema", {})
    tables = schema.get("tables", {})

    if not metrics:
        errors.append("No metrics defined.")

    if not dimensions:
        errors.append("No dimensions defined.")

    if not tables:
        errors.append("No database tables defined.")

    for metric_name, metric in metrics.items():
        table_name = metric.get("table")
        expression = metric.get("expression", "")

        if table_name not in tables:
            errors.append(
                f"Metric '{metric_name}' references unknown table '{table_name}'."
            )

        if not expression:
            errors.append(
                f"Metric '{metric_name}' has no expression."
            )

    for dimension_name, dimension in dimensions.items():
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

    if errors:
        return False, errors

    return True, ["Semantic configuration validation successful."]
