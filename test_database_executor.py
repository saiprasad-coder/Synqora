from database.executor import execute_query


def test_select_query():
    result = execute_query("SELECT 1 AS test_value")

    assert result["success"] is True
    assert result["row_count"] == 1
    assert result["data"][0]["test_value"] == 1


def test_delete_blocked():
    result = execute_query("DELETE FROM production WHERE 1=0")

    assert result["success"] is False
    assert "read-only transaction" in result["error"].lower()


def test_query_timeout():
    result = execute_query("SELECT pg_sleep(6)")

    assert result["success"] is False
    assert "statement timeout" in result["error"].lower()