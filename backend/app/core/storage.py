import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import Settings

ALLOWED_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".webm",
    ".flac",
    ".mp4",
    ".mpeg",
    ".mpga",
}

EXTENSION_MIME_MAP = {
    ".mp3": "audio/mpeg",
    ".mpga": "audio/mpeg",
    ".mpeg": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
}


@dataclass(frozen=True)
class SavedAudio:
    original_filename: str
    stored_filename: str
    content_type: str
    file_size_bytes: int
    file_path: Path


def _sanitize_extension(filename: str, content_type: str | None) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext in ALLOWED_EXTENSIONS:
        return ext
    if content_type:
        base_mime = content_type.split(";", 1)[0].strip().lower()
        for candidate_ext, candidate_mime in EXTENSION_MIME_MAP.items():
            if base_mime == candidate_mime:
                return candidate_ext
        guessed = mimetypes.guess_extension(base_mime)
        if guessed and guessed.lower() in ALLOWED_EXTENSIONS:
            return guessed.lower()
    return ""


async def save_uploaded_audio(file: UploadFile, settings: Settings) -> SavedAudio:
    original_name = Path(file.filename or "recording").name
    ext = _sanitize_extension(original_name, file.content_type)
    if not ext:
        allowed_list = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format. Allowed extensions: {allowed_list}",
        )

    stored_filename = f"{uuid.uuid4().hex}{ext}"
    upload_root = settings.upload_path.resolve()
    target_path = (upload_root / stored_filename).resolve()
    if target_path.parent != upload_root:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload destination path.",
        )

    total_bytes = 0
    max_bytes = settings.max_upload_bytes
    chunk_size = 1024 * 1024  # 1 MB chunks

    try:
        with target_path.open("wb") as out_file:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=(
                            f"Audio file exceeds the maximum allowed size of "
                            f"{settings.max_upload_size_mb} MB."
                        ),
                    )
                out_file.write(chunk)
    except HTTPException:
        target_path.unlink(missing_ok=True)
        raise
    except OSError as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded audio file.",
        ) from exc

    if total_bytes == 0:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )

    resolved_mime = (
        EXTENSION_MIME_MAP.get(ext)
        or (file.content_type.split(";", 1)[0].strip() if file.content_type else None)
        or "application/octet-stream"
    )

    return SavedAudio(
        original_filename=original_name,
        stored_filename=stored_filename,
        content_type=resolved_mime,
        file_size_bytes=total_bytes,
        file_path=target_path,
    )


def resolve_audio_path(stored_filename: str, settings: Settings) -> Path:
    safe_name = Path(stored_filename).name
    upload_root = settings.upload_path.resolve()
    target_path = (upload_root / safe_name).resolve()
    if target_path.parent != upload_root or not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio recording file not found.",
        )
    return target_path


def delete_audio_file(stored_filename: str, settings: Settings) -> None:
    safe_name = Path(stored_filename).name
    upload_root = settings.upload_path.resolve()
    target_path = (upload_root / safe_name).resolve()
    if target_path.parent == upload_root:
        target_path.unlink(missing_ok=True)
