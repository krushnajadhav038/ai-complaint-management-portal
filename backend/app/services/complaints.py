import math
from datetime import date, datetime, time, timezone

from sqlalchemy import String, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.storage import delete_audio_file
from app.models.complaint import (
    Complaint,
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)
from app.schemas.complaint import (
    ComplaintStatsResponse,
    ComplaintStatusUpdate,
    CountItem,
    SortField,
    SortOrder,
)


def _priority_rank_expr():
    return case(
        (Complaint.priority == ComplaintPriority.LOW, 1),
        (Complaint.priority == ComplaintPriority.MEDIUM, 2),
        (Complaint.priority == ComplaintPriority.HIGH, 3),
        else_=0,
    )


def _status_rank_expr():
    return case(
        (Complaint.status == ComplaintStatus.PENDING, 1),
        (Complaint.status == ComplaintStatus.IN_PROGRESS, 2),
        (Complaint.status == ComplaintStatus.RESOLVED, 3),
        else_=0,
    )


async def list_complaints(
    db: AsyncSession,
    *,
    product: str | None = None,
    category: ComplaintCategory | None = None,
    priority: ComplaintPriority | None = None,
    status: ComplaintStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    sort_by: SortField = "product_category",
    sort_order: SortOrder = "asc",
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Complaint], int, int]:
    filters = []

    if product and product.strip():
        filters.append(func.lower(Complaint.product) == product.strip().lower())
    if category is not None:
        filters.append(Complaint.category == category)
    if priority is not None:
        filters.append(Complaint.priority == priority)
    if status is not None:
        filters.append(Complaint.status == status)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        filters.append(Complaint.created_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        filters.append(Complaint.created_at <= end_dt)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Complaint.product.ilike(pattern),
                Complaint.summary.ilike(pattern),
                Complaint.transcript.ilike(pattern),
                Complaint.customer_name.ilike(pattern),
                Complaint.order_reference.ilike(pattern),
            )
        )

    count_stmt = select(func.count(Complaint.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    direction = (lambda col: col.desc()) if sort_order == "desc" else (lambda col: col.asc())

    category_text = func.lower(cast(Complaint.category, String))

    if sort_by == "product_category":
        order_clauses = [
            direction(func.lower(Complaint.product)),
            direction(category_text),
            Complaint.created_at.desc(),
        ]
    elif sort_by == "product":
        order_clauses = [
            direction(func.lower(Complaint.product)),
            category_text.asc(),
            Complaint.created_at.desc(),
        ]
    elif sort_by == "category":
        order_clauses = [
            direction(category_text),
            func.lower(Complaint.product).asc(),
            Complaint.created_at.desc(),
        ]
    elif sort_by == "priority":
        order_clauses = [
            direction(_priority_rank_expr()),
            Complaint.created_at.desc(),
        ]
    elif sort_by == "status":
        order_clauses = [
            direction(_status_rank_expr()),
            Complaint.created_at.desc(),
        ]
    else:  # created_at
        order_clauses = [direction(Complaint.created_at)]

    stmt = select(Complaint)
    if filters:
        stmt = stmt.where(*filters)
    stmt = (
        stmt.order_by(*order_clauses)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    rows = list((await db.execute(stmt)).scalars().all())
    return rows, total, total_pages


async def get_complaint_by_id(
    db: AsyncSession, complaint_id: str
) -> Complaint | None:
    stmt = select(Complaint).where(Complaint.id == complaint_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def update_complaint_status(
    db: AsyncSession,
    complaint: Complaint,
    payload: ComplaintStatusUpdate,
) -> Complaint:
    complaint.status = payload.status
    if payload.admin_notes is not None:
        complaint.admin_notes = payload.admin_notes.strip() or None
    complaint.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(complaint)
    return complaint


async def delete_complaint(
    db: AsyncSession, complaint: Complaint, settings: Settings
) -> None:
    stored_filename = complaint.stored_filename
    await db.delete(complaint)
    await db.commit()
    delete_audio_file(stored_filename, settings)


async def get_distinct_products(db: AsyncSession) -> list[str]:
    stmt = (
        select(Complaint.product)
        .distinct()
        .order_by(func.lower(Complaint.product).asc())
    )
    return [row[0] for row in (await db.execute(stmt)).all()]


async def get_complaint_stats(db: AsyncSession) -> ComplaintStatsResponse:
    total = int(
        (await db.execute(select(func.count(Complaint.id)))).scalar_one() or 0
    )

    async def _group_counts(column):
        stmt = select(column, func.count(Complaint.id)).group_by(column)
        return {
            (k.value if hasattr(k, "value") else str(k)): int(v)
            for k, v in (await db.execute(stmt)).all()
        }

    status_map = await _group_counts(Complaint.status)
    priority_map = await _group_counts(Complaint.priority)
    category_map = await _group_counts(Complaint.category)

    product_stmt = (
        select(Complaint.product, func.count(Complaint.id).label("cnt"))
        .group_by(Complaint.product)
        .order_by(func.count(Complaint.id).desc(), func.lower(Complaint.product).asc())
        .limit(10)
    )
    by_product = [
        CountItem(label=str(name), count=int(cnt))
        for name, cnt in (await db.execute(product_stmt)).all()
    ]

    return ComplaintStatsResponse(
        total=total,
        by_status=[
            CountItem(label=s.value, count=status_map.get(s.value, 0))
            for s in ComplaintStatus
        ],
        by_priority=[
            CountItem(label=p.value, count=priority_map.get(p.value, 0))
            for p in ComplaintPriority
        ],
        by_category=[
            CountItem(label=c.value, count=category_map.get(c.value, 0))
            for c in ComplaintCategory
        ],
        by_product=by_product,
    )
