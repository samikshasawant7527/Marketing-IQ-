"""Read-only database connector for Neon PostgreSQL and MongoDB Atlas.

Loads credentials exclusively from environment variables (.env) or Streamlit
secrets when available. Never hardcodes credentials and never performs write
operations against existing tables or collections.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent


def _load_env() -> None:
    """Load .env from the project root without overriding active env vars."""
    env_path = BASE_DIR / ".env"
    if env_path.is_file():
        load_dotenv(dotenv_path=env_path, override=False)


def _get_secret(key: str, default: str | None = None) -> str | None:
    """Resolve a configuration value from env vars first, then st.secrets."""
    _load_env()
    val = os.getenv(key)
    if val and val.strip():
        return val.strip()
    try:
        secret_val = st.secrets.get(key)
        if isinstance(secret_val, str) and secret_val.strip():
            return secret_val.strip()
    except Exception:
        pass
    return default


def _mask_host(uri: str | None) -> str:
    """Return only scheme + hostname for safe UI diagnostics (never credentials)."""
    if not uri:
        return "Not configured"
    try:
        parsed = urlparse(uri)
        host = parsed.hostname or "configured"
        return f"{parsed.scheme}://***@{host}"
    except Exception:
        return "Configured (masked)"


def get_credential_status() -> dict[str, dict[str, Any]]:
    """Return safe credential status without exposing passwords or tokens."""
    pg_url = _get_secret("DATABASE_URL")
    mongo_url = _get_secret("MONGO_URL")
    mongo_db = _get_secret("MONGO_DB_NAME", "digital_marketing_db")
    return {
        "postgres": {
            "configured": bool(pg_url),
            "target": _mask_host(pg_url),
            "tables": ["campaign_performance", "orders", "refunds"],
        },
        "mongodb": {
            "configured": bool(mongo_url),
            "target": _mask_host(mongo_url),
            "database": mongo_db,
            "collections": ["sessions", "touchpoints"],
        },
    }


def _normalize_pg_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def check_postgres_health() -> dict[str, Any]:
    """Verify Neon PostgreSQL connectivity and read existing table counts."""
    pg_url = _get_secret("DATABASE_URL")
    if not pg_url:
        return {
            "ok": False,
            "status": "Missing credentials",
            "detail": "Set DATABASE_URL in a local .env file to enable live Neon PostgreSQL checks.",
            "counts": {},
        }
    try:
        from sqlalchemy import create_engine, text

        engine = create_engine(
            _normalize_pg_url(pg_url),
            connect_args={"sslmode": "require", "connect_timeout": 8},
            pool_pre_ping=True,
        )
        counts: dict[str, int] = {}
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                for tbl in ("campaign_performance", "orders", "refunds"):
                    exists = conn.execute(
                        text(
                            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                            "WHERE table_schema = 'public' AND table_name = :t)"
                        ),
                        {"t": tbl},
                    ).scalar()
                    if exists:
                        cnt = conn.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar()
                        counts[tbl] = int(cnt or 0)
                    else:
                        counts[tbl] = -1
        finally:
            engine.dispose()
        return {
            "ok": True,
            "status": "Connected (read-only)",
            "detail": f"Verified PostgreSQL host ({_mask_host(pg_url)}).",
            "counts": counts,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status": "Connection failed",
            "detail": f"PostgreSQL check failed: {type(exc).__name__}",
            "counts": {},
        }


def check_mongodb_health() -> dict[str, Any]:
    """Verify MongoDB Atlas connectivity and read existing collection counts."""
    mongo_url = _get_secret("MONGO_URL")
    mongo_db_name = _get_secret("MONGO_DB_NAME", "digital_marketing_db") or "digital_marketing_db"
    if not mongo_url:
        return {
            "ok": False,
            "status": "Missing credentials",
            "detail": "Set MONGO_URL in a local .env file to enable live MongoDB Atlas checks.",
            "counts": {},
        }
    client = None
    try:
        from pymongo import MongoClient

        client = MongoClient(mongo_url, serverSelectionTimeoutMS=8000, connectTimeoutMS=8000)
        client.admin.command("ping")
        db = client[mongo_db_name]
        counts = {
            col: int(db[col].count_documents({}))
            for col in ("sessions", "touchpoints")
        }
        return {
            "ok": True,
            "status": "Connected (read-only)",
            "detail": f"Verified MongoDB database '{mongo_db_name}' ({_mask_host(mongo_url)}).",
            "counts": counts,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status": "Connection failed",
            "detail": f"MongoDB check failed: {type(exc).__name__}",
            "counts": {},
        }
    finally:
        if client is not None:
            client.close()


def _normalize_loaded_columns(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Normalize PostgreSQL/MongoDB column casing to match the app's canonical schema."""
    out = {k: v.copy() for k, v in frames.items()}
    if "Campaigns" in out:
        rename_camp = {
            "campaign": "Campaign",
            "platform": "Platform",
            "spend": "Spend",
            "impressions": "Impressions",
            "clicks": "Clicks",
            "ctr": "CTR",
            "cpc": "CPC",
            "orders": "Orders",
            "revenue": "Revenue",
            "cpa": "CPA",
            "roas": "ROAS",
        }
        out["Campaigns"] = out["Campaigns"].rename(columns=rename_camp)
        if "campaign_id" in out["Campaigns"].columns:
            out["Campaigns"] = out["Campaigns"].drop(columns=["campaign_id"])
    if "Orders" in out:
        out["Orders"] = out["Orders"].rename(columns={
            "Order_ID": "order_id",
            "Customer_ID": "customer_id",
            "Order_Date": "order_date",
            "Order_Amount": "order_amount",
        })
    if "Refunds" in out:
        out["Refunds"] = out["Refunds"].rename(columns={
            "Refund_ID": "refund_id",
            "Order_ID": "order_id",
            "Refund_Amount": "refund_amount",
            "Refund_Date": "refund_date",
        })
    return out


@st.cache_data(ttl="10m", show_spinner="Fetching read-only snapshot from Neon PostgreSQL & MongoDB Atlas...")
def load_live_databases() -> tuple[dict[str, pd.DataFrame] | None, list[str]]:
    """Attempt read-only retrieval of all 5 datasets from PostgreSQL + MongoDB.

    Returns (frames_or_none, messages). Never raises unhandled exceptions so the
    caller can gracefully fall back to the local CSV exports.
    """
    pg_url = _get_secret("DATABASE_URL")
    mongo_url = _get_secret("MONGO_URL")
    mongo_db_name = _get_secret("MONGO_DB_NAME", "digital_marketing_db") or "digital_marketing_db"

    errors: list[str] = []
    if not pg_url:
        errors.append("DATABASE_URL is not configured in .env.")
    if not mongo_url:
        errors.append("MONGO_URL is not configured in .env.")
    if errors:
        return None, errors

    frames: dict[str, pd.DataFrame] = {}
    try:
        from sqlalchemy import create_engine, text

        engine = create_engine(
            _normalize_pg_url(pg_url),  # type: ignore[arg-type]
            connect_args={"sslmode": "require", "connect_timeout": 8},
            pool_pre_ping=True,
        )
        try:
            with engine.connect() as conn:
                frames["Campaigns"] = pd.read_sql(text("SELECT * FROM campaign_performance"), conn)
                frames["Orders"] = pd.read_sql(text("SELECT * FROM orders"), conn)
                frames["Refunds"] = pd.read_sql(text("SELECT * FROM refunds"), conn)
        finally:
            engine.dispose()
    except Exception as exc:
        errors.append(f"Neon PostgreSQL load failed ({type(exc).__name__}).")
        return None, errors

    client = None
    try:
        from pymongo import MongoClient

        client = MongoClient(mongo_url, serverSelectionTimeoutMS=8000, connectTimeoutMS=8000)
        client.admin.command("ping")
        db = client[mongo_db_name]
        frames["Sessions"] = pd.DataFrame(list(db["sessions"].find({}, {"_id": 0})))
        frames["Touchpoints"] = pd.DataFrame(list(db["touchpoints"].find({}, {"_id": 0})))
    except Exception as exc:
        errors.append(f"MongoDB Atlas load failed ({type(exc).__name__}).")
        return None, errors
    finally:
        if client is not None:
            client.close()

    return _normalize_loaded_columns(frames), []
