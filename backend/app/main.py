import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import complaints, health, products
from app.core.config import get_settings
from app.core.database import Base, engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    if settings.database_url.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("SQLite local database schema initialized")
    logger.info("Starting %s", settings.app_name)
    logger.info(
        "STT provider=%s (configured=%s) | LLM provider=%s (configured=%s)",
        settings.stt_provider,
        settings.is_stt_configured()[0],
        settings.llm_provider,
        settings.is_llm_configured()[0],
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "End-to-end backend for uploading customer voice/call recordings, "
            "transcribing with Whisper/STT, analyzing complaints with an LLM, "
            "and managing complaints via an Admin Dashboard."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(complaints.router, prefix="/api")
    app.include_router(products.router, prefix="/api")

    @app.get("/", tags=["Root"])
    async def root():
        return {
            "name": settings.app_name,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
