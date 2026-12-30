from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.complaint import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
)


class AIAnalysisResult(BaseModel):
    """Structured output contract returned by the LLM analyzer."""

    product: str = Field(
        ...,
        min_length=1,
        max_length=160,
        description="Name or identifier of the product the complaint relates to.",
    )
    category: ComplaintCategory = Field(
        ...,
        description="One of the five canonical complaint categories.",
    )
    summary: str = Field(
        ...,
        min_length=5,
        max_length=600,
        description="Concise 1-3 sentence summary of the customer's issue.",
    )
    priority: ComplaintPriority = Field(
        ...,
        description="Urgency level: Low, Medium, or High.",
    )
    priority_reason: str | None = Field(
        default=None,
        max_length=300,
        description="Brief rationale explaining the assigned priority.",
    )


class ComplaintResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    customer_name: str | None = None
    customer_email: str | None = None
    order_reference: str | None = None

    original_filename: str
    content_type: str
    file_size_bytes: int
    audio_url: str

    transcript: str
    detected_language: str | None = None
    stt_provider: str

    product: str
    category: ComplaintCategory
    summary: str
    priority: ComplaintPriority
    priority_reason: str | None = None
    llm_provider: str

    status: ComplaintStatus
    admin_notes: str | None = None

    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_with_url(cls, complaint) -> "ComplaintResponse":
        return cls(
            id=complaint.id,
            customer_name=complaint.customer_name,
            customer_email=complaint.customer_email,
            order_reference=complaint.order_reference,
            original_filename=complaint.original_filename,
            content_type=complaint.content_type,
            file_size_bytes=complaint.file_size_bytes,
            audio_url=f"/api/complaints/{complaint.id}/audio",
            transcript=complaint.transcript,
            detected_language=complaint.detected_language,
            stt_provider=complaint.stt_provider,
            product=complaint.product,
            category=complaint.category,
            summary=complaint.summary,
            priority=complaint.priority,
            priority_reason=complaint.priority_reason,
            llm_provider=complaint.llm_provider,
            status=complaint.status,
            admin_notes=complaint.admin_notes,
            created_at=complaint.created_at,
            updated_at=complaint.updated_at,
        )


class ComplaintListResponse(BaseModel):
    items: list[ComplaintResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    sort_by: str
    sort_order: str


class ComplaintStatusUpdate(BaseModel):
    status: ComplaintStatus
    admin_notes: str | None = Field(default=None, max_length=2000)


class CountItem(BaseModel):
    label: str
    count: int


class ComplaintStatsResponse(BaseModel):
    total: int
    by_status: list[CountItem]
    by_priority: list[CountItem]
    by_category: list[CountItem]
    by_product: list[CountItem]


class ProviderStatus(BaseModel):
    configured: bool
    provider: str
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["connected", "error"]
    database_error: str | None = None
    stt: ProviderStatus
    llm: ProviderStatus


SortField = Literal[
    "product_category",
    "product",
    "category",
    "priority",
    "created_at",
    "status",
]
SortOrder = Literal["asc", "desc"]
