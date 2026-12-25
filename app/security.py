import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request, Response
from sqlalchemy import text

from database.db import engine

BASE_DIR = Path(__file__).resolve().parent.parent
KEY_FILE = BASE_DIR / ".synqora_secret_key"

SESSION_COOKIE_NAME = "synqora_session"
SESSION_HOURS_DEFAULT = 12
SESSION_DAYS_REMEMBER = 30

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)


def _load_or_create_fernet_key() -> bytes:
    """Load encryption key from env or a local gitignored key file."""
    env_key = os.getenv("SYNQORA_SECRET_KEY", "").strip()
    if env_key:
        # Derive a valid Fernet key deterministically from any strong env secret
        digest = hashlib.sha256(env_key.encode("utf-8")).digest()
        import base64
        return base64.urlsafe_b64encode(digest)

    if KEY_FILE.exists():
        stored = KEY_FILE.read_bytes().strip()
        if stored:
            return stored

    generated = Fernet.generate_key()
    KEY_FILE.write_bytes(generated)
    try:
        os.chmod(KEY_FILE, 0o600)
    except OSError:
        pass
    return generated


_fernet = Fernet(_load_or_create_fernet_key())


# ── Password Hashing (Argon2id) ──────────────────────────────────────────────
def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except Exception:
        return False


def validate_password_strength(password: str) -> Optional[str]:
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must include at least one letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    return None


# ── Credential Encryption (Fernet AES-128-CBC + HMAC-SHA256) ─────────────────
def encrypt_secret(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise RuntimeError("Stored credentials could not be decrypted.") from exc


# ── Session Tokens & Cookies ─────────────────────────────────────────────────
def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def session_expiry(remember_me: bool) -> datetime:
    now = datetime.now(timezone.utc)
    if remember_me:
        return now + timedelta(days=SESSION_DAYS_REMEMBER)
    return now + timedelta(hours=SESSION_HOURS_DEFAULT)


def _should_use_secure_cookie(request: Request) -> bool:
    env_flag = os.getenv("SYNQORA_COOKIE_SECURE", "").strip().lower()
    if env_flag in ("true", "1", "yes"):
        return True
    if env_flag in ("false", "0", "no"):
        return False
    forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
    return request.url.scheme == "https" or forwarded_proto == "https"


def set_session_cookie(
    response: Response,
    request: Request,
    raw_token: str,
    remember_me: bool,
) -> None:
    max_age = (
        SESSION_DAYS_REMEMBER * 86400
        if remember_me
        else SESSION_HOURS_DEFAULT * 3600
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=_should_use_secure_cookie(request),
        path="/",
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=_should_use_secure_cookie(request),
        path="/",
    )


def create_session(user_id: int, remember_me: bool) -> str:
    raw_token = generate_opaque_token()
    token_hash = hash_token(raw_token)
    expires_at = session_expiry(remember_me)

    with engine.begin() as conn:
        # Opportunistically clean expired sessions
        conn.execute(
            text("DELETE FROM user_sessions WHERE expires_at <= NOW()")
        )
        conn.execute(
            text(
                """
                INSERT INTO user_sessions (user_id, token_hash, remember_me, expires_at)
                VALUES (:user_id, :token_hash, :remember_me, :expires_at)
                """
            ),
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "remember_me": remember_me,
                "expires_at": expires_at,
            },
        )
    return raw_token


def delete_session_by_token(raw_token: str) -> None:
    token_hash = hash_token(raw_token)
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM user_sessions WHERE token_hash = :token_hash"),
            {"token_hash": token_hash},
        )


def delete_other_sessions(user_id: int, keep_raw_token: Optional[str]) -> None:
    with engine.begin() as conn:
        if keep_raw_token:
            conn.execute(
                text(
                    """
                    DELETE FROM user_sessions
                    WHERE user_id = :user_id AND token_hash != :keep_hash
                    """
                ),
                {"user_id": user_id, "keep_hash": hash_token(keep_raw_token)},
            )
        else:
            conn.execute(
                text("DELETE FROM user_sessions WHERE user_id = :user_id"),
                {"user_id": user_id},
            )


def get_current_user(request: Request) -> Optional[dict]:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        return None

    token_hash = hash_token(raw_token)
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT
                    u.id AS user_id,
                    u.organization_id,
                    u.full_name,
                    u.email,
                    u.role,
                    u.is_active,
                    u.created_at,
                    u.last_login_at,
                    o.name AS organization_name,
                    o.slug AS organization_slug,
                    s.remember_me,
                    s.expires_at AS session_expires_at
                FROM user_sessions s
                JOIN users u ON u.id = s.user_id
                JOIN organizations o ON o.id = u.organization_id
                WHERE s.token_hash = :token_hash
                  AND s.expires_at > NOW()
                  AND u.is_active = TRUE
                """
            ),
            {"token_hash": token_hash},
        ).mappings().first()

    if not row:
        return None

    return dict(row)


def require_current_user(request: Request) -> dict:
    user = get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please sign in.",
        )
    return user


def slugify_org_name(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    base = slug[:48] or "org"
    suffix = secrets.token_hex(3)
    return f"{base}-{suffix}"
