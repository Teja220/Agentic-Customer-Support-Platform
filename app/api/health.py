"""Liveness/readiness endpoints."""

from fastapi import APIRouter
from sqlalchemy import text

from app.database.connection import engine

router = APIRouter(tags=["health"])


@router.get("/health/live")
def liveness() -> dict:
    return {"status": "ok"}


@router.get("/health/ready")
def readiness() -> dict:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception as exc:  # pragma: no cover - depends on live infra
        return {"status": "error", "database": str(exc)}
