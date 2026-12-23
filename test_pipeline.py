from ai_engine.sql_generator import generate_sql
from ai_engine.sql_validator import validate_sql
from database.executor import execute_query

questions = [
    "Which region produced the most paper?",
    "What is the total production in tons?",
    "Show production by product type.",
    "Show the top 5 plants by production.",
    "Compare production across all regions."
]

for question in questions:

    print("\n" + "=" * 60)
    print("QUESTION:", question)

    try:
        # Step 1: Generate SQL
        sql = generate_sql(question)

        if not sql:
            print("\nSQL GENERATION FAILED")
            continue

        print("\nGENERATED SQL:\n", sql)

        # Step 2: Validate SQL
        validation_result = validate_sql(sql)

        is_valid = validation_result[0]
        message = validation_result[1]

        print("\nVALIDATION:", message)

        if not is_valid:
            print("REJECTED - Query not executed")
            continue

        # Get sanitized SQL
        sanitized_sql = validation_result[2]

        print("\nSANITIZED SQL:\n", sanitized_sql)

        # Step 3: Execute validated SQL
        result = execute_query(sanitized_sql)

        if result["success"]:
            print("\nDATABASE RESULTS:")
            print("Rows:", result["row_count"])
            print("Columns:", result["columns"])

            for row in result["data"]:
                print(row)

        else:
            print("\nEXECUTION FAILED:", result["error"])

    except Exception as error:
        print("\nERROR:", error)