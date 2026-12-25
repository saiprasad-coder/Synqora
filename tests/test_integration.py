
from app import orchestrator
from semantic.semantic_loader import load_semantic_config


def test_invalid_semantic_config_stops_sql_generation(monkeypatch):
    config = load_semantic_config()

    # Introduce an invalid metric table
    config["metrics"]["total_production_tons"]["table"] = "unknown_table"

    # Replace semantic loader with invalid configuration
    monkeypatch.setattr(
        orchestrator,
        "load_semantic_config",
        lambda: config
    )

    # SQL generation must not happen
    def unexpected_sql_generation(*args, **kwargs):
        raise AssertionError("SQL generation should not run.")

    monkeypatch.setattr(
        orchestrator,
        "generate_sql",
        unexpected_sql_generation
    )

    result = orchestrator.process_question(
        "What is the total production?"
    )

    assert result["success"] is False
    assert result["status"] == "error"
    assert result["message"] == "Semantic configuration validation failed."
    assert any(
        "unknown_table" in error
        for error in result["details"]
    )

def test_valid_semantic_config_reaches_sql_generation(monkeypatch):
    config = load_semantic_config()

    monkeypatch.setattr(
        orchestrator,
        "load_semantic_config",
        lambda: config
    )

    # Mock SQL generation
    def mock_generate_sql(question, schema):
        assert "metrics" in schema
        assert "dimensions" in schema
        return "SELECT 1 AS test_value"

    monkeypatch.setattr(
        orchestrator,
        "generate_sql",
        mock_generate_sql
    )

    # Mock successful database execution
    monkeypatch.setattr(
        orchestrator,
        "execute_query",
        lambda sql: {
            "success": True,
            "row_count": 1,
            "columns": ["test_value"],
            "data": [{"test_value": 1}]
        }
    )

    result = orchestrator.process_question(
        "What is the total production?"
    )

    assert result["success"] is True
    assert result["status"] == "success"
    assert result["data"] == [{"test_value": 1}]