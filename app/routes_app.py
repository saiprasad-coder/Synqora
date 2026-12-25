import io
import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

import pandas as pd
import psycopg
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.auth_db import serialize_json
from app.security import (
    SESSION_COOKIE_NAME,
    decrypt_secret,
    delete_other_sessions,
    encrypt_secret,
    hash_password,
    require_current_user,
    validate_password_strength,
    verify_password,
)
from database.db import DB_HOST, DB_NAME, DB_PORT, engine

router = APIRouter(prefix="/api", tags=["Application"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
PRODUCTION_EXPECTED_COLUMNS = {"plant_id", "product_type", "quantity_tons", "produced_at"}


def _clean_number(val):
    if isinstance(val, Decimal):
        return float(val)
    return val


# ── Dashboard Overview (Real PostgreSQL Data) ────────────────────────────────
@router.get("/dashboard/overview")
def dashboard_overview(user: dict = Depends(require_current_user)):
    org_id = user["organization_id"]
    db_connected = False
    db_error = None

    total_production = 0.0
    total_plants = 0
    total_regions = 0
    total_records = 0
    by_product = []
    by_region = []
    monthly_trends = []
    top_plants = []
    recent_queries = []

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_connected = True

            kpis = conn.execute(
                text(
                    """
                    SELECT
                        COALESCE((SELECT SUM(quantity_tons) FROM production), 0) AS total_production,
                        (SELECT COUNT(*) FROM plants) AS total_plants,
                        (SELECT COUNT(*) FROM regions) AS total_regions,
                        (SELECT COUNT(*) FROM production) AS total_records
                    """
                )
            ).mappings().first()

            if kpis:
                total_production = float(_clean_number(kpis["total_production"]))
                total_plants = int(kpis["total_plants"])
                total_regions = int(kpis["total_regions"])
                total_records = int(kpis["total_records"])

            by_product = [
                {
                    "product_type": r["product_type"],
                    "total_tons": float(_clean_number(r["total_tons"])),
                    "records": int(r["records"]),
                }
                for r in conn.execute(
                    text(
                        """
                        SELECT product_type, SUM(quantity_tons) AS total_tons, COUNT(*) AS records
                        FROM production
                        GROUP BY product_type
                        ORDER BY total_tons DESC
                        """
                    )
                ).mappings().all()
            ]

            by_region = [
                {
                    "region_name": r["region_name"],
                    "total_tons": float(_clean_number(r["total_tons"])),
                }
                for r in conn.execute(
                    text(
                        """
                        SELECT r.region_name, COALESCE(SUM(p.quantity_tons), 0) AS total_tons
                        FROM regions r
                        LEFT JOIN plants pl ON pl.region_id = r.region_id
                        LEFT JOIN production p ON p.plant_id = pl.plant_id
                        GROUP BY r.region_name
                        ORDER BY total_tons DESC
                        """
                    )
                ).mappings().all()
            ]

            monthly_trends = [
                {
                    "month": r["month_label"],
                    "total_tons": float(_clean_number(r["total_tons"])),
                }
                for r in conn.execute(
                    text(
                        """
                        SELECT
                            TO_CHAR(DATE_TRUNC('month', produced_at), 'Mon YYYY') AS month_label,
                            DATE_TRUNC('month', produced_at) AS month_sort,
                            SUM(quantity_tons) AS total_tons
                        FROM production
                        GROUP BY month_label, month_sort
                        ORDER BY month_sort ASC
                        """
                    )
                ).mappings().all()
            ]

            top_plants = [
                {
                    "plant_name": r["plant_name"],
                    "region_name": r["region_name"],
                    "location": r["location"],
                    "total_tons": float(_clean_number(r["total_tons"])),
                }
                for r in conn.execute(
                    text(
                        """
                        SELECT
                            pl.plant_name,
                            r.region_name,
                            pl.location,
                            COALESCE(SUM(p.quantity_tons), 0) AS total_tons
                        FROM plants pl
                        JOIN regions r ON r.region_id = pl.region_id
                        LEFT JOIN production p ON p.plant_id = pl.plant_id
                        GROUP BY pl.plant_id, pl.plant_name, r.region_name, pl.location
                        ORDER BY total_tons DESC
                        LIMIT 5
                        """
                    )
                ).mappings().all()
            ]

            recent_queries = [
                {
                    "id": r["id"],
                    "question": r["question"],
                    "status": r["status"],
                    "row_count": r["row_count"],
                    "execution_ms": r["execution_ms"],
                    "user_name": r["user_name"] or "Team Member",
                    "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                }
                for r in conn.execute(
                    text(
                        """
                        SELECT
                            q.id,
                            q.question,
                            q.status,
                            q.row_count,
                            q.execution_ms,
                            q.created_at,
                            u.full_name AS user_name
                        FROM query_history q
                        LEFT JOIN users u ON u.id = q.user_id
                        WHERE q.organization_id = :org_id
                        ORDER BY q.created_at DESC
                        LIMIT 8
                        """
                    ),
                    {"org_id": org_id},
                ).mappings().all()
            ]
    except SQLAlchemyError:
        db_connected = False
        db_error = "Unable to retrieve analytics from the database."

    return {
        "status": "success",
        "organization_name": user["organization_name"],
        "database": {
            "connected": db_connected,
            "status_label": "Connected" if db_connected else "Connection Failed",
            "host": DB_HOST,
            "port": int(DB_PORT),
            "database_name": DB_NAME,
            "error": db_error,
        },
        "kpis": {
            "total_production": total_production,
            "total_plants": total_plants,
            "total_regions": total_regions,
            "total_records": total_records,
        },
        "charts": {
            "by_product": by_product,
            "by_region": by_region,
            "monthly_trends": monthly_trends,
            "top_plants": top_plants,
        },
        "recent_queries": recent_queries,
    }


# ── Query History (Tenant-Isolated) ──────────────────────────────────────────
@router.get("/history")
def list_history(user: dict = Depends(require_current_user), limit: int = 50):
    safe_limit = max(1, min(limit, 200))
    org_id = user["organization_id"]

    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    q.id,
                    q.question,
                    q.generated_sql,
                    q.status,
                    q.row_count,
                    q.execution_ms,
                    q.error_message,
                    q.created_at,
                    u.full_name AS user_name
                FROM query_history q
                LEFT JOIN users u ON u.id = q.user_id
                WHERE q.organization_id = :org_id
                ORDER BY q.created_at DESC
                LIMIT :limit
                """
            ),
            {"org_id": org_id, "limit": safe_limit},
        ).mappings().all()

    return {
        "status": "success",
        "items": [
            {
                **dict(r),
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ],
    }


@router.delete("/history/{history_id}")
def delete_history_item(history_id: int, user: dict = Depends(require_current_user)):
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                DELETE FROM query_history
                WHERE id = :hid AND organization_id = :org_id
                """
            ),
            {"hid": history_id, "org_id": user["organization_id"]},
        )
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="History record not found.")
    return {"status": "success", "message": "Query history item deleted."}


# ── Database Connectivity (Tenant-Isolated, Encrypted Credentials) ───────────
class DbConnectionTestRequest(BaseModel):
    connection_id: Optional[int] = None
    db_type: str = Field(default="postgresql", max_length=40)
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=5432, ge=1, le=65535)
    database_name: Optional[str] = Field(default=None, max_length=120)
    username: Optional[str] = Field(default=None, max_length=120)
    password: Optional[str] = Field(default=None, max_length=256)


class DbConnectionSaveRequest(BaseModel):
    connection_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=120)
    db_type: str = Field(default="postgresql", max_length=40)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=5432, ge=1, le=65535)
    database_name: str = Field(min_length=1, max_length=120)
    username: str = Field(min_length=1, max_length=120)
    password: Optional[str] = Field(default=None, max_length=256)


def _sanitize_pg_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if "password authentication failed" in msg:
        return "Authentication failed. Please check the username and password."
    if "does not exist" in msg and "database" in msg:
        return "The specified database does not exist on the server."
    if "connection refused" in msg:
        return "Connection refused. Verify that PostgreSQL is running and the host/port are correct."
    if "timeout" in msg or "timed out" in msg:
        return "Connection timed out. Check network access, firewall rules, host, and port."
    if "name or service not known" in msg or "could not translate host" in msg:
        return "Could not resolve the database hostname."
    return "Unable to connect to the PostgreSQL database. Verify your connection details."


def _run_pg_probe(host: str, port: int, dbname: str, user: str, password: str) -> dict:
    try:
        with psycopg.connect(
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            connect_timeout=5,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
                cur.execute(
                    """
                    SELECT COUNT(*)
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                    """
                )
                table_count = int(cur.fetchone()[0])
                cur.execute("SELECT current_database()")
                connected_db = cur.fetchone()[0]
        return {
            "connected": True,
            "status": "Connected Successfully",
            "message": f"Connected to '{connected_db}' ({table_count} public tables found).",
            "table_count": table_count,
        }
    except Exception as exc:
        return {
            "connected": False,
            "status": "Connection Failed",
            "message": _sanitize_pg_error(exc),
            "table_count": None,
        }


@router.get("/db-connections")
def list_db_connections(user: dict = Depends(require_current_user)):
    """Return saved connections for the user's organization (NEVER returns passwords)."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    id, name, db_type, host, port, database_name, username,
                    status, last_tested_at, last_test_message, created_at, updated_at,
                    (encrypted_password IS NOT NULL AND encrypted_password <> '') AS has_password
                FROM database_connections
                WHERE organization_id = :org_id
                ORDER BY updated_at DESC
                """
            ),
            {"org_id": user["organization_id"]},
        ).mappings().all()

    return {
        "status": "success",
        "active_system": {
            "db_type": "PostgreSQL",
            "host": DB_HOST,
            "port": int(DB_PORT),
            "database_name": DB_NAME,
            "source": "Server environment configuration (.env)",
        },
        "connections": [
            {
                **dict(r),
                "last_tested_at": r["last_tested_at"].isoformat() if r["last_tested_at"] else None,
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
            }
            for r in rows
        ],
    }


@router.post("/db-connections/test")
def test_db_connection(payload: DbConnectionTestRequest, user: dict = Depends(require_current_user)):
    if payload.db_type.strip().lower() != "postgresql":
        raise HTTPException(
            status_code=400,
            detail="Only PostgreSQL connections are currently supported.",
        )

    host = (payload.host or "").strip()
    port = payload.port or 5432
    dbname = (payload.database_name or "").strip()
    username = (payload.username or "").strip()
    password = payload.password or ""

    if payload.connection_id is not None:
        with engine.connect() as conn:
            saved = conn.execute(
                text(
                    """
                    SELECT host, port, database_name, username, encrypted_password
                    FROM database_connections
                    WHERE id = :cid AND organization_id = :org_id
                    """
                ),
                {"cid": payload.connection_id, "org_id": user["organization_id"]},
            ).mappings().first()
        if not saved:
            raise HTTPException(status_code=404, detail="Saved connection not found.")
        host = host or saved["host"]
        port = payload.port or saved["port"]
        dbname = dbname or saved["database_name"]
        username = username or saved["username"]
        if not password:
            password = decrypt_secret(saved["encrypted_password"])

    if not host or not dbname or not username or not password:
        raise HTTPException(
            status_code=400,
            detail="Host, database name, username, and password are required to test the connection.",
        )

    result = _run_pg_probe(host, port, dbname, username, password)

    if payload.connection_id is not None:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE database_connections
                    SET status = :status,
                        last_tested_at = NOW(),
                        last_test_message = :msg,
                        updated_at = NOW()
                    WHERE id = :cid AND organization_id = :org_id
                    """
                ),
                {
                    "status": result["status"],
                    "msg": result["message"],
                    "cid": payload.connection_id,
                    "org_id": user["organization_id"],
                },
            )

    return {
        "status": "success" if result["connected"] else "failed",
        "connected": result["connected"],
        "connection_status": result["status"],
        "message": result["message"],
        "table_count": result["table_count"],
        "tested_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/db-connections")
def save_db_connection(payload: DbConnectionSaveRequest, user: dict = Depends(require_current_user)):
    if payload.db_type.strip().lower() != "postgresql":
        raise HTTPException(
            status_code=400,
            detail="Only PostgreSQL connections are currently supported.",
        )

    host = payload.host.strip()
    dbname = payload.database_name.strip()
    username = payload.username.strip()
    name = payload.name.strip()

    if payload.connection_id is not None:
        with engine.begin() as conn:
            existing = conn.execute(
                text(
                    """
                    SELECT id, encrypted_password
                    FROM database_connections
                    WHERE id = :cid AND organization_id = :org_id
                    """
                ),
                {"cid": payload.connection_id, "org_id": user["organization_id"]},
            ).mappings().first()
            if not existing:
                raise HTTPException(status_code=404, detail="Saved connection not found.")

            enc_pwd = (
                encrypt_secret(payload.password)
                if payload.password
                else existing["encrypted_password"]
            )
            conn.execute(
                text(
                    """
                    UPDATE database_connections
                    SET name = :name,
                        host = :host,
                        port = :port,
                        database_name = :dbname,
                        username = :username,
                        encrypted_password = :enc_pwd,
                        updated_at = NOW()
                    WHERE id = :cid AND organization_id = :org_id
                    """
                ),
                {
                    "name": name,
                    "host": host,
                    "port": payload.port,
                    "dbname": dbname,
                    "username": username,
                    "enc_pwd": enc_pwd,
                    "cid": payload.connection_id,
                    "org_id": user["organization_id"],
                },
            )
            return {
                "status": "success",
                "message": "Database connection updated securely.",
                "connection_id": payload.connection_id,
            }

    if not payload.password:
        raise HTTPException(
            status_code=400,
            detail="Password is required when saving a new database connection.",
        )

    # Test real connectivity before saving status
    probe = _run_pg_probe(host, payload.port, dbname, username, payload.password)
    enc_pwd = encrypt_secret(payload.password)

    with engine.begin() as conn:
        new_id = conn.execute(
            text(
                """
                INSERT INTO database_connections (
                    organization_id, name, db_type, host, port, database_name,
                    username, encrypted_password, status, last_tested_at,
                    last_test_message, created_by
                )
                VALUES (
                    :org_id, :name, 'postgresql', :host, :port, :dbname,
                    :username, :enc_pwd, :status, NOW(), :msg, :uid
                )
                RETURNING id
                """
            ),
            {
                "org_id": user["organization_id"],
                "name": name,
                "host": host,
                "port": payload.port,
                "dbname": dbname,
                "username": username,
                "enc_pwd": enc_pwd,
                "status": probe["status"],
                "msg": probe["message"],
                "uid": user["user_id"],
            },
        ).scalar_one()

    return {
        "status": "success",
        "message": f"Connection saved securely. Status: {probe['status']}.",
        "connection_id": new_id,
        "connected": probe["connected"],
        "connection_status": probe["status"],
        "test_message": probe["message"],
    }


@router.delete("/db-connections/{conn_id}")
def delete_db_connection(conn_id: int, user: dict = Depends(require_current_user)):
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                DELETE FROM database_connections
                WHERE id = :cid AND organization_id = :org_id
                """
            ),
            {"cid": conn_id, "org_id": user["organization_id"]},
        )
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Saved connection not found.")
    return {"status": "success", "message": "Database connection removed."}


# ── Data Upload (Validation, Preview & Confirmation — No Blind Inserts) ───────
def _friendly_dtype(series: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "decimal"
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date/time"
    return "text"


@router.post("/uploads/preview")
async def preview_upload(
    file: UploadFile = File(...),
    user: dict = Depends(require_current_user),
):
    filename = (file.filename or "").strip()
    if not filename:
        raise HTTPException(status_code=400, detail="Please select a file to upload.")

    lower_name = filename.lower()
    ext = ".csv" if lower_name.endswith(".csv") else (".xlsx" if lower_name.endswith(".xlsx") else "")
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload a .csv or .xlsx file.",
        )

    raw_bytes = await file.read()
    size_bytes = len(raw_bytes)
    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if size_bytes > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail="File exceeds the 10 MB maximum upload size.",
        )

    try:
        if ext == ".csv":
            df = pd.read_csv(io.BytesIO(raw_bytes))
        else:
            df = pd.read_excel(io.BytesIO(raw_bytes), engine="openpyxl")
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not parse the file. Ensure it is a valid CSV or Excel (.xlsx) spreadsheet.",
        )

    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file contains no data rows or columns.",
        )

    columns_meta = []
    normalized_cols = {str(c).strip().lower() for c in df.columns}
    validation_notes: List[str] = []

    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        col_info = {
            "name": str(col),
            "dtype": _friendly_dtype(series),
            "null_count": null_count,
            "sample": None,
        }
        non_null = series.dropna()
        if not non_null.empty:
            col_info["sample"] = str(non_null.iloc[0])
        columns_meta.append(col_info)
        if null_count > 0:
            validation_notes.append(f"Column '{col}' contains {null_count} empty value(s).")

    missing_prod_cols = sorted(PRODUCTION_EXPECTED_COLUMNS - normalized_cols)
    if missing_prod_cols:
        validation_status = "schema_review_required"
        validation_notes.append(
            "Schema differs from existing 'production' table. Missing columns: "
            + ", ".join(missing_prod_cols)
            + "."
        )
    else:
        validation_status = "schema_compatible"
        validation_notes.append(
            "Matches expected 'production' table column names (plant_id, product_type, quantity_tons, produced_at)."
        )

    # Preview up to 15 rows safely serialized
    preview_df = df.head(15).copy()
    preview_rows = json.loads(preview_df.to_json(orient="records", date_format="iso"))

    row_count = int(len(df))
    col_count = int(len(df.columns))

    with engine.begin() as conn:
        upload_id = conn.execute(
            text(
                """
                INSERT INTO uploaded_datasets (
                    organization_id, uploaded_by, filename, file_type,
                    file_size_bytes, row_count, column_count,
                    columns_json, preview_json, validation_status,
                    validation_notes_json, status
                )
                VALUES (
                    :org_id, :uid, :filename, :ftype,
                    :size_bytes, :row_count, :col_count,
                    CAST(:cols_json AS jsonb), CAST(:prev_json AS jsonb),
                    :vstatus, CAST(:vnotes AS jsonb), 'previewed'
                )
                RETURNING id
                """
            ),
            {
                "org_id": user["organization_id"],
                "uid": user["user_id"],
                "filename": filename[:255],
                "ftype": ext.lstrip("."),
                "size_bytes": size_bytes,
                "row_count": row_count,
                "col_count": col_count,
                "cols_json": serialize_json(columns_meta),
                "prev_json": serialize_json(preview_rows),
                "vstatus": validation_status,
                "vnotes": serialize_json(validation_notes),
            },
        ).scalar_one()

    return {
        "status": "success",
        "upload_id": upload_id,
        "filename": filename,
        "file_type": ext.lstrip("."),
        "file_size_bytes": size_bytes,
        "row_count": row_count,
        "column_count": col_count,
        "columns": columns_meta,
        "preview_rows": preview_rows,
        "validation_status": validation_status,
        "validation_notes": validation_notes,
        "import_note": (
            "Data has been validated and previewed only. Rows are NOT inserted into the "
            "live 'production' table automatically until target schema mapping and "
            "organization-scoped staging tables are approved."
        ),
    }


@router.post("/uploads/{upload_id}/confirm")
def confirm_upload(upload_id: int, user: dict = Depends(require_current_user)):
    with engine.begin() as conn:
        row = conn.execute(
            text(
                """
                UPDATE uploaded_datasets
                SET status = 'validated_pending_import'
                WHERE id = :uid AND organization_id = :org_id
                RETURNING id, filename, status
                """
            ),
            {"uid": upload_id, "org_id": user["organization_id"]},
        ).mappings().first()

    if not row:
        raise HTTPException(status_code=404, detail="Upload record not found.")

    return {
        "status": "success",
        "upload_id": row["id"],
        "dataset_status": row["status"],
        "message": (
            f"'{row['filename']}' is validated and queued for controlled import. "
            "Live production tables were left untouched."
        ),
    }


@router.get("/uploads")
def list_uploads(user: dict = Depends(require_current_user)):
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT
                    d.id, d.filename, d.file_type, d.file_size_bytes,
                    d.row_count, d.column_count, d.validation_status,
                    d.status, d.created_at,
                    u.full_name AS uploaded_by_name
                FROM uploaded_datasets d
                LEFT JOIN users u ON u.id = d.uploaded_by
                WHERE d.organization_id = :org_id
                ORDER BY d.created_at DESC
                LIMIT 25
                """
            ),
            {"org_id": user["organization_id"]},
        ).mappings().all()

    return {
        "status": "success",
        "items": [
            {
                **dict(r),
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in rows
        ],
    }


@router.delete("/uploads/{upload_id}")
def delete_upload(upload_id: int, user: dict = Depends(require_current_user)):
    with engine.begin() as conn:
        result = conn.execute(
            text(
                """
                DELETE FROM uploaded_datasets
                WHERE id = :uid AND organization_id = :org_id
                """
            ),
            {"uid": upload_id, "org_id": user["organization_id"]},
        )
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Upload record not found.")
    return {"status": "success", "message": "Upload record deleted."}


# ── Settings (Profile, Organization, Password) ───────────────────────────────
class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=140)
    organization_name: str = Field(min_length=2, max_length=160)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


@router.get("/settings")
def get_settings(user: dict = Depends(require_current_user)):
    with engine.connect() as conn:
        session_count = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM user_sessions
                WHERE user_id = :uid AND expires_at > NOW()
                """
            ),
            {"uid": user["user_id"]},
        ).scalar_one()

    return {
        "status": "success",
        "profile": {
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"],
            "organization_name": user["organization_name"],
            "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
            "last_login_at": user["last_login_at"].isoformat() if user.get("last_login_at") else None,
        },
        "security": {
            "password_hashing": "Argon2id",
            "active_sessions": int(session_count),
            "credential_encryption": "Fernet (AES-128-CBC + HMAC-SHA256)",
        },
    }


@router.patch("/settings/profile")
def update_profile(payload: ProfileUpdateRequest, user: dict = Depends(require_current_user)):
    full_name = payload.full_name.strip()
    org_name = payload.organization_name.strip()

    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
    if len(org_name) < 2:
        raise HTTPException(status_code=400, detail="Organization name must be at least 2 characters.")

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET full_name = :name WHERE id = :uid"),
            {"name": full_name, "uid": user["user_id"]},
        )
        conn.execute(
            text("UPDATE organizations SET name = :org_name WHERE id = :org_id"),
            {"org_name": org_name, "org_id": user["organization_id"]},
        )

    return {
        "status": "success",
        "message": "Profile and organization settings updated.",
        "full_name": full_name,
        "organization_name": org_name,
    }


@router.post("/settings/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: dict = Depends(require_current_user),
):
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="New passwords do not match.")

    pwd_error = validate_password_strength(payload.new_password)
    if pwd_error:
        raise HTTPException(status_code=400, detail=pwd_error)

    with engine.connect() as conn:
        stored_hash = conn.execute(
            text("SELECT password_hash FROM users WHERE id = :uid"),
            {"uid": user["user_id"]},
        ).scalar_one()

    if not verify_password(payload.current_password, stored_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    with engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET password_hash = :pwd WHERE id = :uid"),
            {"pwd": hash_password(payload.new_password), "uid": user["user_id"]},
        )

    current_token = request.cookies.get(SESSION_COOKIE_NAME)
    delete_other_sessions(user["user_id"], keep_raw_token=current_token)

    return {
        "status": "success",
        "message": "Password changed successfully. Other sessions have been signed out.",
    }
