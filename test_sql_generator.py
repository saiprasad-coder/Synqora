
from ai_engine.sql_generator import generate_sql

questions = [
    "Which region produced the most paper?",
    "What is the total production in tons?",
    "Show production by product type.",
    "Show the top 5 plants by production.",
    "Compare production across all regions.",
    "Show monthly production trends."
]

for question in questions:
    print("\nQuestion:", question)

    try:
        sql = generate_sql(question)
        print("Generated SQL:")
        print(sql)
    except Exception as error:
        print("Error:", error)

    print("-" * 60)
