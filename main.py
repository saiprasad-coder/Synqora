"""
main.py – QuerySphere FastAPI backend
Serves static HTML pages and exposes POST /api/ask for NL→SQL queries.
"""

import re
import sqlite3
from pathlib import Path

import requests
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ── Config ────────────────────────────────────────────────────────────────────
DB_PATH    = "company.db"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5-coder:14b"   # change here to swap models

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="QuerySphere")

# ── Helpers ───────────────────────────────────────────────────────────────────
BLOCKED = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|ATTACH|PRAGMA|CREATE|REPLACE|MERGE"
    r"|TRUNCATE|GRANT|REVOKE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)

def get_schema() -> str:
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT sql FROM sqlite_master WHERE type='table'"
    ).fetchall()
    con.close()
    return "\n".join(r[0] for r in rows if r[0])


def ask_ollama(question: str, schema: str) -> str:
    prompt = (
        f"You are a SQL expert. Given this SQLite schema:\n{schema}\n\n"
        f"Write a single SELECT query that answers: {question}\n"
        "Return ONLY the SQL query, no explanation, no markdown fences."
    )
    resp = requests.post(
        OLLAMA_URL,
        json={"model": MODEL_NAME, "prompt": prompt, "stream": False},
        timeout=90,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def clean_sql(raw: str) -> str:
    raw = re.sub(r"```[a-z]*", "", raw, flags=re.IGNORECASE).replace("```", "")
    return raw.strip().rstrip(";")


def is_safe(sql: str) -> tuple[bool, str]:
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    if len(statements) != 1:
        return False, "Only a single SELECT statement is allowed."
    if not statements[0].upper().lstrip().startswith("SELECT"):
        return False, "Only SELECT queries are permitted."
    if BLOCKED.search(sql):
        return False, "Query contains a disallowed keyword."
    return True, ""


def run_query(sql: str) -> tuple[list, list]:
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = con.execute(sql)
    columns = [d[0] for d in cur.description]
    rows = [list(r) for r in cur.fetchall()]
    con.close()
    return columns, rows


# ── API ───────────────────────────────────────────────────────────────────────
class AskRequest(BaseModel):
    question: str


@app.post("/api/ask")
async def api_ask(body: AskRequest):
    question = body.question.strip()
    if not question:
        return JSONResponse({"error": "Please enter a question."}, status_code=400)

    # 1. Schema
    try:
        schema = get_schema()
    except Exception as e:
        return JSONResponse({"error": f"Cannot open database: {e}"}, status_code=500)

    # 2. LLM
    try:
        raw = ask_ollama(question, schema)
    except requests.exceptions.ConnectionError:
        return JSONResponse(
            {"error": "Cannot reach Ollama at http://localhost:11434. "
                      "Make sure Ollama is running (ollama serve) and the model is pulled."},
            status_code=503,
        )
    except Exception as e:
        return JSONResponse({"error": f"LLM error: {e}"}, status_code=500)

    sql = clean_sql(raw)

    # 3. Safety
    ok, reason = is_safe(sql)
    if not ok:
        return JSONResponse({"error": f"Blocked: {reason}", "sql": sql}, status_code=400)

    # 4. Query
    try:
        columns, rows = run_query(sql)
    except Exception as e:
        return JSONResponse({"error": f"Query failed: {e}", "sql": sql}, status_code=400)

    return {"sql": sql, "columns": columns, "rows": rows}


# ── Static files (must come last so /api routes match first) ──────────────────
static_dir = Path(__file__).parent / "static"
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

