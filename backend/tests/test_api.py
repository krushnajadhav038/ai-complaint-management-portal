from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.models.complaint import ComplaintCategory, ComplaintPriority
from app.schemas.complaint import AIAnalysisResult
from app.services.analysis import AnalysisEnvelope
from app.services.transcription import TranscriptionResult


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["stt"]["configured"] is True
    assert data["llm"]["configured"] is True


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_extension(client: AsyncClient):
    resp = await client.post(
        "/api/complaints/upload",
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert resp.status_code == 400
    assert "Unsupported audio format" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_upload_pipeline_sort_filter_audio_status_delete(client: AsyncClient):
    fake_items = [
        (
            "call_1.wav",
            "ZetaLamp Mini",
            ComplaintCategory.LATE_DELIVERY,
            ComplaintPriority.LOW,
            "My ZetaLamp Mini arrived three days late.",
            "Delivery was delayed by three days.",
        ),
        (
            "call_2.wav",
            "AeroChair Pro",
            ComplaintCategory.MANUFACTURING_ISSUE,
            ComplaintPriority.HIGH,
            "The AeroChair Pro frame came cracked right out of the box.",
            "Frame arrived cracked from factory.",
        ),
        (
            "call_3.wav",
            "AeroChair Pro",
            ComplaintCategory.ASSEMBLING_ISSUE,
            ComplaintPriority.MEDIUM,
            "My AeroChair Pro is missing the mounting bolts.",
            "Missing mounting bolts prevented assembly.",
        ),
    ]

    created_ids: list[str] = []
    for filename, product, category, priority, transcript, summary in fake_items:
        mock_transcription = TranscriptionResult(
            text=transcript,
            detected_language="en",
            provider="openai:whisper-1",
        )
        mock_analysis = AnalysisEnvelope(
            result=AIAnalysisResult(
                product=product,
                category=category,
                summary=summary,
                priority=priority,
                priority_reason="Automated test priority.",
            ),
            provider="openai:gpt-4o-mini",
        )

        with (
            patch(
                "app.services.pipeline.transcribe_audio",
                new=AsyncMock(return_value=mock_transcription),
            ),
            patch(
                "app.services.pipeline.analyze_transcript",
                new=AsyncMock(return_value=mock_analysis),
            ),
        ):
            resp = await client.post(
                "/api/complaints/upload",
                files={"file": (filename, b"RIFF1234WAVEfakebytes", "audio/wav")},
                data={
                    "customer_name": "Jane Doe",
                    "order_reference": "ORD-1001",
                },
            )
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["product"] == product
        assert body["category"] == category.value
        assert body["priority"] == priority.value
        assert body["status"] == "Pending"
        created_ids.append(body["id"])

    # Default sort is product ASC, category ASC
    list_resp = await client.get("/api/complaints")
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert [(i["product"], i["category"]) for i in items] == [
        ("AeroChair Pro", "Assembling Issue"),
        ("AeroChair Pro", "Manufacturing Issue"),
        ("ZetaLamp Mini", "Late Delivery"),
    ]

    # Sort by priority DESC puts High first, Medium second, Low third
    pri_resp = await client.get("/api/complaints?sort_by=priority&sort_order=desc")
    assert pri_resp.status_code == 200
    assert [i["priority"] for i in pri_resp.json()["items"]] == [
        "High",
        "Medium",
        "Low",
    ]

    # Filter by priority & product
    filt_resp = await client.get("/api/complaints?priority=High&product=AeroChair%20Pro")
    assert filt_resp.status_code == 200
    assert filt_resp.json()["total"] == 1
    assert filt_resp.json()["items"][0]["category"] == "Manufacturing Issue"

    # Distinct products endpoint
    prod_resp = await client.get("/api/products")
    assert prod_resp.status_code == 200
    assert prod_resp.json() == ["AeroChair Pro", "ZetaLamp Mini"]

    # Audio playback & HTTP Range header
    target_id = created_ids[1]
    audio_resp = await client.get(f"/api/complaints/{target_id}/audio")
    assert audio_resp.status_code == 200
    assert audio_resp.content == b"RIFF1234WAVEfakebytes"

    range_resp = await client.get(
        f"/api/complaints/{target_id}/audio",
        headers={"Range": "bytes=0-3"},
    )
    assert range_resp.status_code == 206
    assert range_resp.content == b"RIFF"
    assert range_resp.headers["content-range"] == "bytes 0-3/21"

    # Update complaint status
    patch_resp = await client.patch(
        f"/api/complaints/{target_id}/status",
        json={"status": "In Progress", "admin_notes": "Replacement shipped."},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "In Progress"
    assert patch_resp.json()["admin_notes"] == "Replacement shipped."

    # Stats endpoint reflects updated status
    stats_resp = await client.get("/api/complaints/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total"] == 3
    status_counts = {item["label"]: item["count"] for item in stats["by_status"]}
    assert status_counts == {"Pending": 2, "In Progress": 1, "Resolved": 0}

    # Delete complaint removes DB entry and audio
    del_resp = await client.delete(f"/api/complaints/{target_id}")
    assert del_resp.status_code == 204
    missing_resp = await client.get(f"/api/complaints/{target_id}")
    assert missing_resp.status_code == 404
