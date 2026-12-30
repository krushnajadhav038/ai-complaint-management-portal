import asyncio
import base64
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import httpx
from openai import AsyncOpenAI

from app.core.config import Settings

logger = logging.getLogger(__name__)

_whisper_cache_lock = threading.Lock()
_whisper_models: dict[tuple[str, str, str], object] = {}


class AIProviderError(Exception):
    """Base error for AI/STT pipeline failures."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ProviderNotConfiguredError(AIProviderError):
    def __init__(self, message: str):
        super().__init__(message, status_code=503)


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    detected_language: str | None
    provider: str


def _get_local_whisper_model(model_size: str, device: str, compute_type: str):
    key = (model_size, device, compute_type)
    cached = _whisper_models.get(key)
    if cached is not None:
        return cached

    with _whisper_cache_lock:
        cached = _whisper_models.get(key)
        if cached is not None:
            return cached

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ProviderNotConfiguredError(
                "Local Whisper selected but 'faster-whisper' is not installed. "
                "Install backend/requirements-local-whisper.txt or switch STT_PROVIDER."
            ) from exc

        logger.info(
            "Loading offline Whisper model size=%s device=%s compute_type=%s",
            model_size,
            device,
            compute_type,
        )
        model = WhisperModel(model_size, device=device, compute_type=compute_type)
        _whisper_models[key] = model
        return model


async def _transcribe_openai_compatible(
    audio_path: Path,
    api_key: str,
    model: str,
    base_url: str | None,
    provider_label: str,
) -> TranscriptionResult:
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=120.0)
    try:
        with audio_path.open("rb") as audio_file:
            response = await client.audio.transcriptions.create(
                model=model,
                file=(audio_path.name, audio_file),
                response_format="verbose_json",
            )
    except Exception as exc:
        logger.exception("Transcription failed for provider %s", provider_label)
        raise AIProviderError(
            f"Speech-to-text transcription failed ({provider_label}): {exc}",
            status_code=502,
        ) from exc

    text = (getattr(response, "text", None) or "").strip()
    language = getattr(response, "language", None)
    if not text:
        raise AIProviderError(
            "No speech could be transcribed from the uploaded audio recording.",
            status_code=422,
        )

    return TranscriptionResult(
        text=text,
        detected_language=str(language) if language else None,
        provider=f"{provider_label}:{model}",
    )


async def _transcribe_gemini(
    audio_path: Path,
    content_type: str,
    api_key: str,
    model: str,
) -> TranscriptionResult:
    audio_bytes = audio_path.read_bytes()
    encoded_audio = base64.b64encode(audio_bytes).decode("ascii")
    mime_type = content_type.split(";", 1)[0].strip() or "audio/mpeg"

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Transcribe the following customer complaint audio recording "
                            "verbatim. Return only the transcript text with no extra "
                            "commentary, timestamps, or markdown formatting."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": encoded_audio,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                url,
                params={"key": api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.exception("Gemini transcription failed")
        raise AIProviderError(
            f"Speech-to-text transcription failed (gemini): {exc}",
            status_code=502,
        ) from exc

    candidates = data.get("candidates") or []
    parts = (
        candidates[0].get("content", {}).get("parts", []) if candidates else []
    )
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise AIProviderError(
            "No speech could be transcribed from the uploaded audio recording.",
            status_code=422,
        )

    return TranscriptionResult(
        text=text,
        detected_language=None,
        provider=f"gemini:{model}",
    )


def _run_local_whisper(
    audio_path: Path, model_size: str, device: str, compute_type: str
) -> TranscriptionResult:
    model = _get_local_whisper_model(model_size, device, compute_type)
    segments, info = model.transcribe(str(audio_path), beam_size=5, vad_filter=True)
    text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
    if not text:
        # Retry once without VAD in case a quiet/short recording was filtered out
        segments, info = model.transcribe(str(audio_path), beam_size=5, vad_filter=False)
        text = " ".join(
            segment.text.strip() for segment in segments if segment.text.strip()
        )
    if not text:
        raise AIProviderError(
            "No speech could be transcribed from the uploaded audio recording.",
            status_code=422,
        )
    return TranscriptionResult(
        text=text,
        detected_language=getattr(info, "language", None),
        provider=f"local_whisper:{model_size}",
    )


async def transcribe_audio(
    audio_path: Path, content_type: str, settings: Settings
) -> TranscriptionResult:
    configured, detail = settings.is_stt_configured()
    if not configured:
        raise ProviderNotConfiguredError(
            f"Speech-to-Text provider '{settings.stt_provider}' is not ready: {detail}."
        )

    if settings.stt_provider == "local_whisper":
        try:
            return await asyncio.to_thread(
                _run_local_whisper,
                audio_path,
                settings.whisper_model_size,
                settings.whisper_device,
                settings.whisper_compute_type,
            )
        except AIProviderError:
            raise
        except Exception as exc:
            logger.exception("Local faster-whisper transcription failed")
            raise AIProviderError(
                f"Local Whisper transcription failed: {exc}",
                status_code=502,
            ) from exc

    if settings.stt_provider == "openai":
        return await _transcribe_openai_compatible(
            audio_path=audio_path,
            api_key=settings.openai_api_key.strip(),
            model=settings.openai_stt_model,
            base_url=None,
            provider_label="openai",
        )

    if settings.stt_provider == "groq":
        return await _transcribe_openai_compatible(
            audio_path=audio_path,
            api_key=settings.groq_api_key.strip(),
            model=settings.groq_stt_model,
            base_url="https://api.groq.com/openai/v1",
            provider_label="groq",
        )

    if settings.stt_provider == "gemini":
        return await _transcribe_gemini(
            audio_path=audio_path,
            content_type=content_type,
            api_key=settings.gemini_api_key.strip(),
            model=settings.gemini_stt_model,
        )

    raise ProviderNotConfiguredError(
        f"Unsupported STT provider: {settings.stt_provider}"
    )
