"""Health & database status endpoints."""

from fastapi import APIRouter

from app.config.database import db_manager

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    db_ok = False
    try:
        db_ok = await db_manager.ping()
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": db_manager.db.name if db_manager._db is not None else None,
        "mongodb_connected": db_ok,
        "supports_transactions": db_manager.supports_transactions,
        "supports_change_streams": db_manager.supports_change_streams,
    }
