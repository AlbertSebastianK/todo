import logging

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import Database

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger("app")


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(request: Request, db: Database) -> dict[str, str]:
    try:
        version = db.scalar(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError:
        logger.warning("readiness check could not query the database")
        raise HTTPException(503, "The database is unavailable.") from None
    if version != request.app.state.schema_head:
        raise HTTPException(503, "The database schema is not up to date.")
    return {"status": "ok"}
