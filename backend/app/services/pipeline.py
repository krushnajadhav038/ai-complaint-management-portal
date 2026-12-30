from fastapi import HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import delete_audio_file, save_uploaded_audio
from app.models.complaint import Complaint, ComplaintStatus
from app.services.analysis import analyze_transcript
from app.services.transcription import (
    AIProviderError,
    ProviderNotConfiguredError,
    transcribe_audio,
)


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


async def process_audio_complaint(
    *,
    db: AsyncSession,
    file: UploadFile,
    settings: Settings,
    customer_name: str | None = None,
    customer_email: str | None = None,
    order_reference: str | None = None,
) -> Complaint:
    # Fail fast before writing to disk if AI/STT providers aren't configured
    stt_ok, stt_detail = settings.is_stt_configured()
    if not stt_ok:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Speech-to-Text provider '{settings.stt_provider}' is not configured: "
                f"{stt_detail}. Please configure backend/.env and restart the server."
            ),
        )

    llm_ok, llm_detail = settings.is_llm_configured()
    if not llm_ok:
        raise HTTPException(
            status_code=503,
            detail=(
                f"LLM provider '{settings.llm_provider}' is not configured: "
                f"{llm_detail}. Please configure backend/.env and restart the server."
            ),
        )

    saved = await save_uploaded_audio(file, settings)

    try:
        transcription = await transcribe_audio(
            audio_path=saved.file_path,
            content_type=saved.content_type,
            settings=settings,
        )
        analysis = await analyze_transcript(
            transcript=transcription.text,
            settings=settings,
        )

        complaint = Complaint(
            customer_name=_clean_optional(customer_name),
            customer_email=_clean_optional(customer_email),
            order_reference=_clean_optional(order_reference),
            original_filename=saved.original_filename,
            stored_filename=saved.stored_filename,
            content_type=saved.content_type,
            file_size_bytes=saved.file_size_bytes,
            transcript=transcription.text,
            detected_language=transcription.detected_language,
            stt_provider=transcription.provider,
            product=analysis.result.product,
            category=analysis.result.category,
            summary=analysis.result.summary,
            priority=analysis.result.priority,
            priority_reason=analysis.result.priority_reason,
            llm_provider=analysis.provider,
            status=ComplaintStatus.PENDING,
        )

        db.add(complaint)
        await db.commit()
        await db.refresh(complaint)
        return complaint

    except (ProviderNotConfiguredError, AIProviderError) as exc:
        await db.rollback()
        delete_audio_file(saved.stored_filename, settings)
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except Exception as exc:
        await db.rollback()
        delete_audio_file(saved.stored_filename, settings)
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while processing the complaint.",
        ) from exc
