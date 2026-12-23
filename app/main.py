from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.orchestrator import process_question


BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="SYNQORA API",
    description="Natural Language to SQL Analytics Assistant",
    version="1.3"
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)


# Serve frontend assets
app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/ask.html")
def ask_page():
    return FileResponse(STATIC_DIR / "ask.html")


@app.get("/how-it-works.html")
def how_it_works():
    return FileResponse(STATIC_DIR / "how-it-works.html")


@app.get("/style.css")
def style():
    return FileResponse(STATIC_DIR / "style.css")


@app.get("/script.js")
def script():
    return FileResponse(STATIC_DIR / "script.js")


# Ask API - Orchestrator integration
@app.post("/ask")
def ask_question(request: QuestionRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    result = process_question(question)

    # SQL validation rejected
    if result["status"] == "rejected":
        return {
            "question": question,
            "generated_sql": result["generated_sql"],
            "is_valid": False,
            "status": "rejected",
            "validation_message": result["message"]
        }

    # Pipeline error
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=result["message"]
        )

    # Successful execution
    return {
        "question": question,
        "generated_sql": result["generated_sql"],
        "is_valid": True,
        "status": "success",
        "validation_message": result["validation_message"],
        "row_count": result["row_count"],
        "columns": result["columns"],
        "data": result["data"]
    }