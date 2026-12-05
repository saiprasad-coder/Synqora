from ai_engine.sql_validator import validate_sql

queries = [
    "SELECT * FROM customers;",
    "SELECT SUM(quantity * unit_price) FROM order_items;",
    "DELETE FROM customers;",
    "SELECT * FROM employees;",
    "DROP TABLE orders;"
]

for query in queries:

    valid, message = validate_sql(query)

    print("\nSQL:", query)
    print("Valid:", valid)
    print("Message:", message)