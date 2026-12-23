from ai_engine.sql_validator import validate_sql


def test_valid_production_query():
    result = validate_sql("SELECT * FROM production;")
    assert result[0] is True


def test_valid_plants_query():
    result = validate_sql("SELECT * FROM plants;")
    assert result[0] is True


def test_valid_regions_query():
    result = validate_sql("SELECT * FROM regions;")
    assert result[0] is True


def test_unauthorized_table_rejected():
    result = validate_sql("SELECT * FROM customers;")
    assert result[0] is False


def test_delete_rejected():
    result = validate_sql("DELETE FROM production;")
    assert result[0] is False


def test_update_rejected():
    result = validate_sql("UPDATE production SET quantity_tons = 0;")
    assert result[0] is False


def test_drop_rejected():
    result = validate_sql("DROP TABLE production;")
    assert result[0] is False


def test_limit_reduced_to_1000():
    result = validate_sql("SELECT * FROM production LIMIT 2000;")
    assert result[0] is True
    assert "LIMIT 1000" in result[2].upper()