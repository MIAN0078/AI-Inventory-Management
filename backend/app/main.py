from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import auth, companies, dashboard, forecasting, products, purchasing, suppliers
from app.core.config import settings
from app.core.redis import RedisUnavailable, ping_redis
from app.db.session import engine

app = FastAPI(
    title="Stockwise Inventory API",
    description="API foundation for the Stockwise inventory management platform.",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(products.router)
app.include_router(dashboard.router)
app.include_router(forecasting.router)
app.include_router(suppliers.router)
app.include_router(purchasing.router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["system"])
def readiness_check() -> dict[str, str]:
    """Report API, database, and Redis availability."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        ping_redis()
    except (SQLAlchemyError, RedisUnavailable) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="A required service is unavailable",
        ) from exc
    return {"status": "ready", "database": "ok", "redis": "ok"}
