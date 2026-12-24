import yaml

from ai_engine.sql_generator import generate_sql
from ai_engine.sql_validator import validate_sql, validate_question
from database.executor import execute_query
from semantic.semantic_loader import load_semantic_config
from semantic.semantic_validator import validate_semantic_config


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

        # Step 2: Load semantic configuration
        semantic_config = load_semantic_config()

        # Step 3: Validate semantic configuration
        semantic_valid, semantic_messages = validate_semantic_config(
            semantic_config
        )

        if not semantic_valid:
            return {
                "success": False,
                "status": "error",
                "message": "Semantic configuration validation failed.",
                "details": semantic_messages
            }

        # Step 4: Convert semantic configuration into text
        semantic_context = yaml.safe_dump(
            semantic_config,
            sort_keys=False,
            allow_unicode=True
        )

        # Step 5: Generate SQL using semantic configuration
        sql = generate_sql(question, schema=semantic_context)

        if not sql:
            return {
                "success": False,
                "status": "error",
                "message": "SQL generation failed."
            }

        # Step 6: Validate generated SQL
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

        # Step 7: Execute validated SQL
        result = execute_query(sanitized_sql)

        if not result["success"]:
            return {
                "success": False,
                "status": "error",
                "generated_sql": sanitized_sql,
                "message": result["error"]
            }

        # Step 8: Return final result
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
