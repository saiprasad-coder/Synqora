import pytest
from ai_engine.sql_generator import generate_sql


@pytest.mark.parametrize("question", [
    "Which region produced the most paper?",
    "What is the total production in tons?",
    "Show production by product type.",
    "Show the top 5 plants by production.",
    "Compare production across all regions.",
    "Show monthly production trends."
])
def test_sql_generation(question):
    sql = generate_sql(question)

    assert isinstance(sql, str)
    assert sql.strip() != ""
    assert "SELECT" in sql.upper()