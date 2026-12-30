import pytest

from app.core.config import Settings
from app.models.complaint import ComplaintCategory, ComplaintPriority
from app.services.analysis import analyze_transcript
from app.services.local_analyzer import analyze_transcript_locally


def test_local_analyzer_late_delivery_high_priority():
    text = (
        "Hi, I ordered the AeroChair Pro X2 for our office launch deadline, "
        "and it is still in transit two weeks late. This shipment never arrived and it is urgent!"
    )
    res = analyze_transcript_locally(text)
    assert res.product == "AeroChair Pro X2"
    assert res.category == ComplaintCategory.LATE_DELIVERY
    assert res.priority == ComplaintPriority.HIGH
    assert len(res.summary) >= 10
    assert res.priority_reason


def test_local_analyzer_product_bug():
    text = (
        "Hello, I am calling about the SmartHub v4. "
        "After the latest firmware update the app keeps crashing during Bluetooth pairing."
    )
    res = analyze_transcript_locally(text)
    assert res.product == "SmartHub v4"
    assert res.category == ComplaintCategory.PRODUCT_BUG
    assert res.priority == ComplaintPriority.MEDIUM


def test_local_analyzer_manufacturing_issue_safety_hazard():
    text = (
        "The ApexHeater 900 came cracked out of the box and started sparking "
        "and emitting smoke when plugged in. It is a major safety hazard."
    )
    res = analyze_transcript_locally(text)
    assert "ApexHeater" in res.product
    assert res.category == ComplaintCategory.MANUFACTURING_ISSUE
    assert res.priority == ComplaintPriority.HIGH


def test_local_analyzer_invoice_issue():
    text = (
        "There is a billing mistake on my invoice for the CloudDesk Mini. "
        "My credit card was double charged with the wrong tax amount and I need a refund."
    )
    res = analyze_transcript_locally(text)
    assert res.product == "CloudDesk Mini"
    assert res.category == ComplaintCategory.INVOICE_ISSUE
    assert res.priority == ComplaintPriority.HIGH


def test_local_analyzer_assembling_issue():
    text = (
        "I bought a Nordic bookshelf and the holes do not align. "
        "It is missing screws and the assembly manual is confusing."
    )
    res = analyze_transcript_locally(text)
    assert res.category == ComplaintCategory.ASSEMBLING_ISSUE
    assert res.priority == ComplaintPriority.MEDIUM
    assert "bookshelf" in res.product.lower() or "nordic" in res.product.lower()


@pytest.mark.asyncio
async def test_analyze_transcript_uses_offline_local_nlp_without_api_key():
    settings = Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        stt_provider="local_whisper",
        llm_provider="local_nlp",
        openai_api_key="",
        groq_api_key="",
        gemini_api_key="",
    )
    ok, _ = settings.is_llm_configured()
    assert ok is True

    envelope = await analyze_transcript(
        "My invoice for the LuminaDesk Pro shows I was overcharged twice.",
        settings,
    )
    assert envelope.provider == "local_nlp:offline-analyzer"
    assert envelope.result.category == ComplaintCategory.INVOICE_ISSUE
    assert envelope.result.priority == ComplaintPriority.HIGH
    assert "LuminaDesk" in envelope.result.product
