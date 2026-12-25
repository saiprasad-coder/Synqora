import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.auth_db import init_app_tables, log_query_history
from app.orchestrator import process_question
from app.routes_app import router as app_router
from app.routes_auth import router as auth_router
from app.security import get_current_user, require_current_user

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_app_tables()
    yield


app = FastAPI(
    title="SYNQORA API",
    description="Natural Language to SQL Analytics Assistant",
    version="2.0",
    lifespan=lifespan,
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)

# Register API routers
app.include_router(auth_router)
app.include_router(app_router)


def _protected_page(request: Request, filename: str):
    """Require a valid authenticated session cookie before serving workspace pages."""
    user = get_current_user(request)
    if not user:
        next_target = quote(request.url.path, safe="/")
        return RedirectResponse(url=f"/login.html?next={next_target}", status_code=302)
    response = FileResponse(STATIC_DIR / filename)
    response.headers["Cache-Control"] = "no-store"
    return response


# ── Public Pages ─────────────────────────────────────────────────────────────
@app.get("/")
def root_entry(request: Request):
    """First page is Login / Sign Up; authenticated users go straight to Dashboard."""
    if get_current_user(request):
        return RedirectResponse(url="/dashboard.html", status_code=302)
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/home.html")
@app.get("/index.html")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/how-it-works.html")
def how_it_works():
    return FileResponse(STATIC_DIR / "how-it-works.html")


@app.get("/login.html")
def login_page(request: Request):
    if get_current_user(request):
        return RedirectResponse(url="/dashboard.html", status_code=302)
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/register.html")
def register_page(request: Request):
    if get_current_user(request):
        return RedirectResponse(url="/dashboard.html", status_code=302)
    return FileResponse(STATIC_DIR / "register.html")


@app.get("/forgot-password.html")
def forgot_password_page():
    return FileResponse(STATIC_DIR / "forgot-password.html")


# ── Protected Workspace Pages ────────────────────────────────────────────────
@app.get("/dashboard.html")
def dashboard_page(request: Request):
    return _protected_page(request, "dashboard.html")


@app.get("/ask.html")
def ask_page(request: Request):
    return _protected_page(request, "ask.html")


@app.get("/database.html")
def database_page(request: Request):
    return _protected_page(request, "database.html")


@app.get("/upload.html")
def upload_page(request: Request):
    return _protected_page(request, "upload.html")


@app.get("/history.html")
def history_page(request: Request):
    return _protected_page(request, "history.html")


@app.get("/reports.html")
def reports_page(request: Request):
    return _protected_page(request, "reports.html")


@app.get("/settings.html")
def settings_page(request: Request):
    return _protected_page(request, "settings.html")


# ── Shared Assets ────────────────────────────────────────────────────────────
@app.get("/style.css")
def style():
    return FileResponse(STATIC_DIR / "style.css")


@app.get("/script.js")
def script():
    return FileResponse(STATIC_DIR / "script.js")


@app.get("/app.js")
def shared_app_js():
    return FileResponse(STATIC_DIR / "app.js")


# ── Ask API — Protected & Tenant Query History Logged ────────────────────────
@app.post("/ask")
def ask_question(
    request: QuestionRequest,
    user: dict = Depends(require_current_user),
):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    started = time.perf_counter()
    result = process_question(question)
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    # SQL validation rejected
    if result["status"] == "rejected":
        log_query_history(
            organization_id=user["organization_id"],
            user_id=user["user_id"],
            question=question,
            generated_sql=result.get("generated_sql"),
            status="rejected",
            row_count=0,
            execution_ms=elapsed_ms,
            error_message=result.get("message"),
        )
        return {
            "question": question,
            "generated_sql": result["generated_sql"],
            "is_valid": False,
            "status": "rejected",
            "validation_message": result["message"],
        }

    # Pipeline error
    if not result["success"]:
        log_query_history(
            organization_id=user["organization_id"],
            user_id=user["user_id"],
            question=question,
            generated_sql=result.get("generated_sql"),
            status="error",
            row_count=0,
            execution_ms=elapsed_ms,
            error_message=result.get("message"),
        )
        raise HTTPException(
            status_code=500,
            detail=result["message"],
        )

    # Successful execution
    log_query_history(
        organization_id=user["organization_id"],
        user_id=user["user_id"],
        question=question,
        generated_sql=result["generated_sql"],
        status="success",
        row_count=result["row_count"],
        execution_ms=elapsed_ms,
    )

    return {
        "question": question,
        "generated_sql": result["generated_sql"],
        "is_valid": True,
        "status": "success",
        "validation_message": result["validation_message"],
        "row_count": result["row_count"],
        "columns": result["columns"],
        "data": result["data"],
    }
