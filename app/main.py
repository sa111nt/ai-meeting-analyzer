import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routers import api_router
from app.config import settings
from app.core.database import engine
from app.core.redis import close_redis_pool, get_redis_pool
from app.core.s3 import s3_client

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Startup phase
    logger.info("%s v%s starting up", settings.app_title, settings.app_version)

    await s3_client.ensure_bucket_exists()
    get_redis_pool()

    logger.info("All infrastructure clients initialized")
    yield
    # Shutdown phase
    await close_redis_pool()
    await engine.dispose()
    logger.info("%s shut down gracefully", settings.app_title)


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=(
        "High-Load Asynchronous ML Inference Engine.\n\n"
        "AI Meeting & Call Analyzer powered by Celery, faster-whisper, and LLMs."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(
    "/health",
    tags=["System"],
    summary="Health check",
    response_description="Service health status and version metadata",
)
async def health_check() -> dict[str, str]:
    logger.debug("Health check endpoint called")
    try:
        # Ping DB
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))

        # Ping Redis
        from app.core.redis import get_redis_client

        redis = get_redis_client()
        await redis.ping()

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Infrastructure dependency unavailable",
        ) from e

    return {
        "status": "ok",
        "service": settings.app_title,
        "version": settings.app_version,
    }


API_V1_PREFIX = "/api/v1"

app.include_router(api_router, prefix=API_V1_PREFIX)
