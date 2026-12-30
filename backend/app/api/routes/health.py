from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Settings, get_db, get_settings
from app.schemas.complaint import HealthResponse, ProviderStatus

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    db_status = "connected"
    db_error = None
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = "error"
        db_error = str(exc)

    stt_ok, stt_detail = settings.is_stt_configured()
    llm_ok, llm_detail = settings.is_llm_configured()

    overall = "ok" if (db_status == "connected" and stt_ok and llm_ok) else "degraded"

    return HealthResponse(
        status=overall,
        database=db_status,  # type: ignore[arg-type]
        database_error=db_error,
        stt=ProviderStatus(
            configured=stt_ok,
            provider=settings.stt_provider,
            detail=stt_detail,
        ),
        llm=ProviderStatus(
            configured=llm_ok,
            provider=settings.llm_provider,
            detail=llm_detail,
        ),
    )
