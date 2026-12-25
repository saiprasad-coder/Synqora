import json
from typing import Optional

from sqlalchemy import text

from database.db import engine


def init_app_tables() -> None:
    """Create application tables non-destructively (never touches regions/plants/production)."""
    ddl_statements = [
        """
        CREATE TABLE IF NOT EXISTS organizations (
            id SERIAL PRIMARY KEY,
            name VARCHAR(160) NOT NULL,
            slug VARCHAR(120) UNIQUE NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            full_name VARCHAR(140) NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role VARCHAR(40) NOT NULL DEFAULT 'admin',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            last_login_at TIMESTAMPTZ
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS user_sessions (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash VARCHAR(64) UNIQUE NOT NULL,
            remember_me BOOLEAN NOT NULL DEFAULT FALSE,
            expires_at TIMESTAMPTZ NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id)
        """,
        """
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            token_hash VARCHAR(64) UNIQUE NOT NULL,
            expires_at TIMESTAMPTZ NOT NULL,
            used_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS database_connections (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            name VARCHAR(120) NOT NULL,
            db_type VARCHAR(40) NOT NULL DEFAULT 'postgresql',
            host VARCHAR(255) NOT NULL,
            port INTEGER NOT NULL DEFAULT 5432,
            database_name VARCHAR(120) NOT NULL,
            username VARCHAR(120) NOT NULL,
            encrypted_password TEXT NOT NULL,
            status VARCHAR(40) NOT NULL DEFAULT 'Not Connected',
            last_tested_at TIMESTAMPTZ,
            last_test_message TEXT,
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_db_conn_org_id ON database_connections(organization_id)
        """,
        """
        CREATE TABLE IF NOT EXISTS query_history (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            question TEXT NOT NULL,
            generated_sql TEXT,
            status VARCHAR(32) NOT NULL,
            row_count INTEGER DEFAULT 0,
            execution_ms INTEGER,
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_query_history_org_created
        ON query_history(organization_id, created_at DESC)
        """,
        """
        CREATE TABLE IF NOT EXISTS uploaded_datasets (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            filename VARCHAR(255) NOT NULL,
            file_type VARCHAR(20) NOT NULL,
            file_size_bytes INTEGER NOT NULL,
            row_count INTEGER NOT NULL DEFAULT 0,
            column_count INTEGER NOT NULL DEFAULT 0,
            columns_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            preview_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            validation_status VARCHAR(40) NOT NULL DEFAULT 'validated',
            validation_notes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(40) NOT NULL DEFAULT 'previewed',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_uploaded_datasets_org_created
        ON uploaded_datasets(organization_id, created_at DESC)
        """,
    ]

    with engine.begin() as conn:
        for stmt in ddl_statements:
            conn.execute(text(stmt))


def log_query_history(
    organization_id: int,
    user_id: Optional[int],
    question: str,
    generated_sql: Optional[str],
    status: str,
    row_count: int = 0,
    execution_ms: Optional[int] = None,
    error_message: Optional[str] = None,
) -> None:
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO query_history (
                        organization_id, user_id, question, generated_sql,
                        status, row_count, execution_ms, error_message
                    )
                    VALUES (
                        :organization_id, :user_id, :question, :generated_sql,
                        :status, :row_count, :execution_ms, :error_message
                    )
                    """
                ),
                {
                    "organization_id": organization_id,
                    "user_id": user_id,
                    "question": question,
                    "generated_sql": generated_sql,
                    "status": status,
                    "row_count": row_count,
                    "execution_ms": execution_ms,
                    "error_message": error_message,
                },
            )
    except Exception:
        # Never fail an /ask response purely due to history logging
        pass


def serialize_json(obj) -> str:
    return json.dumps(obj, default=str)
