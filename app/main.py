from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ai_engine.sql_generator import generate_sql
from ai_engine.sql_validator import validate_sql

app = FastAPI(
    title="Synqora API",
    description="Natural Language to SQL Analytics Assistant",
    version="1.0"
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)


@app.get("/")
def home():
    return {"message": "Welcome to Synqora API"}


@app.post("/ask")
def ask_question(request: QuestionRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    try:
        # Generate SQL
        sql = generate_sql(question)

        if not sql:
            raise HTTPException(
                status_code=500,
                detail="SQL generation returned an empty result."
            )

        # Validate SQL
        is_valid, message = validate_sql(sql)

        if not is_valid:
            return {
                "question": question,
                "generated_sql": sql,
                "is_valid": False,
                "status": "rejected",
                "validation_message": message
            }

        return {
            "question": question,
            "generated_sql": sql,
            "is_valid": True,
            "status": "validated",
            "validation_message": message
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"SQL generation failed: {str(e)}"
        )