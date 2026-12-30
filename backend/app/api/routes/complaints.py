from datetime import date
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Settings, get_db, get_settings
from app.core.storage import resolve_audio_path
from app.models.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)
from app.schemas.complaint import (
    ComplaintListResponse,
    ComplaintResponse,
    ComplaintStatsResponse,
    ComplaintStatusUpdate,
    SortField,
    SortOrder,
)
from app.services.complaints import (
    delete_complaint,
    get_complaint_by_id,
    get_complaint_stats,
    list_complaints,
    update_complaint_status,
)
from app.services.pipeline import process_audio_complaint

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.post(
    "/upload",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload voice recording, transcribe via Whisper/STT, analyze via LLM, and store complaint",
)
async def upload_complaint_audio(
    file: UploadFile = File(..., description="Customer voice/call recording file"),
    customer_name: str | None = Form(default=None),
    customer_email: str | None = Form(default=None),
    order_reference: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ComplaintResponse:
    complaint = await process_audio_complaint(
        db=db,
        file=file,
        settings=settings,
        customer_name=customer_name,
        customer_email=customer_email,
        order_reference=order_reference,
    )
    return ComplaintResponse.from_orm_with_url(complaint)


@router.get("/stats", response_model=ComplaintStatsResponse)
async def complaint_stats(
    db: AsyncSession = Depends(get_db),
) -> ComplaintStatsResponse:
    return await get_complaint_stats(db)


@router.get("", response_model=ComplaintListResponse)
async def get_complaints(
    product: str | None = Query(default=None),
    category: ComplaintCategory | None = Query(default=None),
    priority: ComplaintPriority | None = Query(default=None),
    status_filter: ComplaintStatus | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: SortField = Query(default="product_category"),
    sort_order: SortOrder = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> ComplaintListResponse:
    rows, total, total_pages = await list_complaints(
        db,
        product=product,
        category=category,
        priority=priority,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return ComplaintListResponse(
        items=[ComplaintResponse.from_orm_with_url(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{complaint_id}", response_model=ComplaintResponse)
async def get_complaint(
    complaint_id: str,
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    complaint = await get_complaint_by_id(db, complaint_id)
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    return ComplaintResponse.from_orm_with_url(complaint)


@router.patch("/{complaint_id}/status", response_model=ComplaintResponse)
async def patch_complaint_status(
    complaint_id: str,
    payload: ComplaintStatusUpdate,
    db: AsyncSession = Depends(get_db),
) -> ComplaintResponse:
    complaint = await get_complaint_by_id(db, complaint_id)
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    updated = await update_complaint_status(db, complaint, payload)
    return ComplaintResponse.from_orm_with_url(updated)


@router.delete("/{complaint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_complaint(
    complaint_id: str,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    complaint = await get_complaint_by_id(db, complaint_id)
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )
    await delete_complaint(db, complaint, settings)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _iter_file_range(file_path: Path, start: int, end: int, chunk_size: int = 64 * 1024):
    with file_path.open("rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            read_size = min(chunk_size, remaining)
            data = f.read(read_size)
            if not data:
                break
            remaining -= len(data)
            yield data


@router.get("/{complaint_id}/audio")
async def stream_complaint_audio(
    complaint_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    complaint = await get_complaint_by_id(db, complaint_id)
    if not complaint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complaint not found.",
        )

    audio_path = resolve_audio_path(complaint.stored_filename, settings)
    file_size = audio_path.stat().st_size
    range_header = request.headers.get("range")

    if not range_header:
        return FileResponse(
            path=audio_path,
            media_type=complaint.content_type,
            filename=complaint.original_filename,
            headers={"Accept-Ranges": "bytes"},
        )

    try:
        units, _, range_spec = range_header.partition("=")
        if units.strip().lower() != "bytes":
            raise ValueError("Unsupported range unit")
        start_str, _, end_str = range_spec.partition("-")
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1
        if start < 0 or end >= file_size or start > end:
            raise ValueError("Invalid range bounds")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            detail="Invalid Range header.",
            headers={"Content-Range": f"bytes */{file_size}"},
        ) from exc

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1),
    }
    return StreamingResponse(
        _iter_file_range(audio_path, start, end),
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        media_type=complaint.content_type,
        headers=headers,
    )
