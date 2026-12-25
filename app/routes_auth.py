import os
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.security import (
    SESSION_COOKIE_NAME,
    clear_session_cookie,
    create_session,
    delete_session_by_token,
    hash_password,
    hash_token,
    needs_rehash,
    require_current_user,
    set_session_cookie,
    slugify_org_name,
    validate_password_strength,
    verify_password,
)
from database.db import engine

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    organization_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


def _public_user(user: dict) -> dict:
    return {
        "id": user["user_id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "organization_id": user["organization_id"],
        "organization_name": user["organization_name"],
        "last_login_at": user["last_login_at"].isoformat() if user.get("last_login_at") else None,
        "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
    }


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request, response: Response):
    full_name = payload.full_name.strip()
    org_name = payload.organization_name.strip()
    email = payload.email.strip().lower()

    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if len(org_name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your organization name.")
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid work email address.")
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    pwd_error = validate_password_strength(payload.password)
    if pwd_error:
        raise HTTPException(status_code=400, detail=pwd_error)

    password_hash = hash_password(payload.password)
    org_slug = slugify_org_name(org_name)

    with engine.begin() as conn:
        existing = conn.execute(
            text("SELECT id FROM users WHERE LOWER(email) = :email"),
            {"email": email},
        ).first()
        if existing:
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists. Please sign in instead.",
            )

        org_id = conn.execute(
            text(
                """
                INSERT INTO organizations (name, slug)
                VALUES (:name, :slug)
                RETURNING id
                """
            ),
            {"name": org_name, "slug": org_slug},
        ).scalar_one()

        user_id = conn.execute(
            text(
                """
                INSERT INTO users (organization_id, full_name, email, password_hash, role, last_login_at)
                VALUES (:org_id, :full_name, :email, :password_hash, 'admin', NOW())
                RETURNING id
                """
            ),
            {
                "org_id": org_id,
                "full_name": full_name,
                "email": email,
                "password_hash": password_hash,
            },
        ).scalar_one()

    raw_token = create_session(user_id=user_id, remember_me=False)
    set_session_cookie(response, request, raw_token, remember_me=False)

    return {
        "status": "success",
        "message": "Account created successfully.",
        "user": {
            "id": user_id,
            "full_name": full_name,
            "email": email,
            "role": "admin",
            "organization_id": org_id,
            "organization_name": org_name,
        },
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response):
    email = payload.email.strip().lower()
    if not email or not payload.password:
        raise HTTPException(status_code=400, detail="Email and password are required.")

    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT
                    u.id AS user_id,
                    u.organization_id,
                    u.full_name,
                    u.email,
                    u.password_hash,
                    u.role,
                    u.is_active,
                    u.created_at,
                    u.last_login_at,
                    o.name AS organization_name
                FROM users u
                JOIN organizations o ON o.id = u.organization_id
                WHERE LOWER(u.email) = :email
                """
            ),
            {"email": email},
        ).mappings().first()

    if not row or not row["is_active"] or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    # Upgrade Argon2 hash parameters transparently if needed & update last_login_at
    with engine.begin() as conn:
        if needs_rehash(row["password_hash"]):
            conn.execute(
                text(
                    """
                    UPDATE users
                    SET password_hash = :new_hash, last_login_at = NOW()
                    WHERE id = :user_id
                    """
                ),
                {"new_hash": hash_password(payload.password), "user_id": row["user_id"]},
            )
        else:
            conn.execute(
                text("UPDATE users SET last_login_at = NOW() WHERE id = :user_id"),
                {"user_id": row["user_id"]},
            )

    raw_token = create_session(user_id=row["user_id"], remember_me=payload.remember_me)
    set_session_cookie(response, request, raw_token, remember_me=payload.remember_me)

    return {
        "status": "success",
        "message": "Signed in successfully.",
        "user": _public_user(dict(row)),
    }


@router.post("/logout")
def logout(request: Request, response: Response):
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if raw_token:
        delete_session_by_token(raw_token)
    clear_session_cookie(response, request)
    return {"status": "success", "message": "Signed out successfully."}


@router.get("/me")
def me(user: dict = Depends(require_current_user)):
    return {"status": "success", "user": _public_user(user)}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    """Honest password recovery check: never simulates email delivery when SMTP is unconfigured."""
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    if not smtp_host:
        raise HTTPException(
            status_code=503,
            detail=(
                "Password reset email delivery is not configured on this server yet. "
                "Please ask your organization administrator to reset your account or "
                "configure SMTP settings in .env to enable automated email recovery."
            ),
        )

    # Real token creation path (ready when SMTP delivery is wired up)
    raise HTTPException(
        status_code=501,
        detail=(
            "SMTP configuration detected, but the email transport integration is not yet enabled. "
            "No password reset email was sent."
        ),
    )


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest):
    """Verify a hashed reset token and rotate the user's password + invalidate active sessions."""
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    pwd_error = validate_password_strength(payload.new_password)
    if pwd_error:
        raise HTTPException(status_code=400, detail=pwd_error)

    token_hash = hash_token(payload.token)
    with engine.begin() as conn:
        row = conn.execute(
            text(
                """
                SELECT id, user_id
                FROM password_reset_tokens
                WHERE token_hash = :token_hash
                  AND used_at IS NULL
                  AND expires_at > NOW()
                """
            ),
            {"token_hash": token_hash},
        ).mappings().first()

        if not row:
            raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

        conn.execute(
            text("UPDATE users SET password_hash = :pwd WHERE id = :uid"),
            {"pwd": hash_password(payload.new_password), "uid": row["user_id"]},
        )
        conn.execute(
            text("UPDATE password_reset_tokens SET used_at = NOW() WHERE id = :rid"),
            {"rid": row["id"]},
        )
        conn.execute(
            text("DELETE FROM user_sessions WHERE user_id = :uid"),
            {"uid": row["user_id"]},
        )

    return {"status": "success", "message": "Password has been reset. Please sign in."}
