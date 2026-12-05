from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from ai_engine.sql_generator import generate_sql
from ai_engine.sql_validator import validate_sql

app = FastAPI(
    title="Synqora API",
    description="Natural Language to SQL Analytics Assistant",
    version="1.0"
)


class QuestionRequest(BaseModel):
    question: str


@app.get("/")
def home():
    return {"message": "Welcome to Synqora API"}


@app.post("/ask")
def ask_question(request: QuestionRequest):

    try:
        # Step 1: Generate SQL
        sql = generate_sql(request.question)

        # Step 2: Validate SQL
        is_valid, message = validate_sql(sql)

        # Step 3: Return response
        return {
            "question": request.question,
            "generated_sql": sql,
            "is_valid": is_valid,
            "validation_message": message
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))