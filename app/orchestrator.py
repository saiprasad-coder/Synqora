from ai_engine.sql_generator import generate_sql
from ai_engine.sql_validator import validate_sql, validate_question
from database.executor import execute_query


def process_question(question: str):

    question = question.strip()

    if not question:
        return {
            "success": False,
            "status": "error",
            "message": "Question cannot be empty."
        }

    try:
        # Step 1: Validate user question
        question_valid, question_message = validate_question(question)

        if not question_valid:
            return {
                "success": False,
                "status": "rejected",
                "generated_sql": None,
                "message": question_message
            }

        # Step 2: Generate SQL
        sql = generate_sql(question)

        if not sql:
            return {
                "success": False,
                "status": "error",
                "message": "SQL generation failed."
            }

        # Step 3: Validate generated SQL
        validation_result = validate_sql(sql)
        is_valid = validation_result[0]
        message = validation_result[1]

        if not is_valid:
            return {
                "success": False,
                "status": "rejected",
                "generated_sql": sql,
                "message": message
            }

        sanitized_sql = validation_result[2]

        # Step 4: Execute validated SQL
        result = execute_query(sanitized_sql)

        if not result["success"]:
            return {
                "success": False,
                "status": "error",
                "generated_sql": sanitized_sql,
                "message": result["error"]
            }

        # Step 5: Return final result
        return {
            "success": True,
            "status": "success",
            "generated_sql": sanitized_sql,
            "validation_message": message,
            "row_count": result["row_count"],
            "columns": result["columns"],
            "data": result["data"]
        }

    except Exception as error:
        return {
            "success": False,
            "status": "error",
            "message": str(error)
        }