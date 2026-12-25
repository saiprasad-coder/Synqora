from semantic.semantic_loader import load_semantic_config
from semantic.semantic_validator import validate_semantic_config


def test_semantic_config_loads():
    config = load_semantic_config()

    assert "metrics" in config
    assert "dimensions" in config
    assert "schema" in config


def test_semantic_config_validation_passes():
    config = load_semantic_config()

    is_valid, messages = validate_semantic_config(config)

    assert is_valid is True
    assert "Semantic configuration validation successful." in messages


def test_semantic_config_contains_expected_items():
    config = load_semantic_config()

    assert len(config["metrics"]) == 3
    assert len(config["dimensions"]) == 4

    tables = config["schema"]["tables"]
    assert set(tables.keys()) == {"regions", "plants", "production"}


def test_invalid_metric_table_is_rejected():
    config = load_semantic_config()

    config["metrics"]["invalid_metric"] = {
        "label": "Invalid Metric",
        "table": "unknown_table",
        "expression": "SUM(quantity_tons)"
    }

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unknown_table" in error for error in errors)


def test_invalid_dimension_column_is_rejected():
    config = load_semantic_config()

    config["dimensions"]["invalid_dimension"] = {
        "label": "Invalid Dimension",
        "table": "production",
        "column": "unknown_column"
    }

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unknown_column" in error for error in errors)

def test_invalid_primary_key_is_rejected():
    config = load_semantic_config()
    config["schema"]["tables"]["plants"]["primary_key"] = "wrong_id"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("primary key" in error.lower() for error in errors)


def test_invalid_foreign_key_is_rejected():
    config = load_semantic_config()
    config["schema"]["tables"]["plants"]["foreign_keys"][0]["references"] = "unknown.id"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unknown table" in error.lower() for error in errors)


def test_invalid_join_path_is_rejected():
    config = load_semantic_config()
    config["dimensions"]["region"]["join_path"] = [
        "production.wrong_id = plants.plant_id"
    ]

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unknown join column" in error.lower() for error in errors)

def test_invalid_foreign_keys_structure_is_rejected():
    config = load_semantic_config()

    config["schema"]["tables"]["plants"]["foreign_keys"] = "invalid"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert len(errors) > 0


def test_invalid_foreign_key_entry_is_rejected():
    config = load_semantic_config()

    config["schema"]["tables"]["plants"]["foreign_keys"] = ["invalid"]

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert len(errors) > 0


def test_invalid_schema_relationships_structure_is_rejected():
    config = load_semantic_config()

    config["schema"]["relationships"] = None

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert len(errors) > 0  

def test_empty_metrics_are_rejected():
    config = load_semantic_config()
    config["metrics"] = {}

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("No metrics defined" in error for error in errors)


def test_empty_dimensions_are_rejected():
    config = load_semantic_config()
    config["dimensions"] = {}

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("No dimensions defined" in error for error in errors)


def test_empty_table_columns_are_rejected():
    config = load_semantic_config()
    config["schema"]["tables"]["plants"]["columns"] = []

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("columns list" in error.lower() for error in errors)


def test_missing_primary_key_is_rejected():
    config = load_semantic_config()
    del config["schema"]["tables"]["plants"]["primary_key"]

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("primary key" in error.lower() for error in errors)


def test_unknown_metric_column_is_rejected():
    config = load_semantic_config()
    config["metrics"]["total_production_tons"]["expression"] = "SUM(unknown_column)"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unknown_column" in error for error in errors)


def test_unsupported_metric_expression_is_rejected():
    config = load_semantic_config()
    config["metrics"]["total_production_tons"]["expression"] = "DROP TABLE production"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("unsupported expression" in error.lower() for error in errors)


def test_invalid_business_rules_structure_is_rejected():
    config = load_semantic_config()
    config["schema"]["business_rules"] = "invalid"

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("business_rules" in error for error in errors)


def test_invalid_business_rule_item_is_rejected():
    config = load_semantic_config()
    config["schema"]["business_rules"] = ["Valid business rule", ""]

    is_valid, errors = validate_semantic_config(config)

    assert is_valid is False
    assert any("business rule" in error.lower() for error in errors)