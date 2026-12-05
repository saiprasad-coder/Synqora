from ai_engine.sql_generator import generate_sql

questions = [
    "What is the total revenue?",
    "Show the top 5 customers by revenue.",
    "Which products have generated the highest revenue?",
    "How many orders are there?"
]

for question in questions:

    print("\nQuestion:", question)

    sql = generate_sql(question)

    print("Generated SQL:")
    print(sql)

    print("-" * 50)