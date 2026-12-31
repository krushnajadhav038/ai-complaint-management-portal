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


def test_local_analyzer_respects_not_urgent_invoice_address_fix():
    text = (
        "Hello, I recently purchased a wireless keyboard. I received the product successfully "
        "and it's working perfectly. However, the invoice sent to my email contains an incorrect "
        "billing address. The product price and other details are correct. "
        "This is not urgent, but I would like to get it corrected."
    )
    res = analyze_transcript_locally(text)
    assert res.category == ComplaintCategory.INVOICE_ISSUE
    assert res.priority == ComplaintPriority.LOW
    assert "not urgent" in (res.priority_reason or "").lower()


def test_local_analyzer_late_delivery_over_10_days_is_medium():
    text = (
        "Hi, I placed an order for a Dell Inspiron laptop. It was supposed to be delivered within 5 days. "
        "However, it has been more than 10 days and I still haven't received my laptop. "
        "The tracking page keeps showing that the shipment is in transition. "
        "I tried contacting customer support twice but I haven't received a proper response."
    )
    res = analyze_transcript_locally(text)
    assert res.category == ComplaintCategory.LATE_DELIVERY
    assert res.priority == ComplaintPriority.MEDIUM


def test_local_analyzer_severe_product_bug_and_leaking_machine_are_high():
    phone_text = (
        "Hello, I purchased a new OnePlus smartphone last week. After installing the latest software update, "
        "the phone randomly restarts every 15 minutes and freezes when I open the camera app. "
        "I use this phone for my daily work, so please provide a software fix immediately."
    )
    phone_res = analyze_transcript_locally(phone_text)
    assert phone_res.category == ComplaintCategory.PRODUCT_BUG
    assert phone_res.priority == ComplaintPriority.HIGH

    washer_text = (
        "My Samsung washing machine has been making a loud vibrating noise and water was leaking from the bottom. "
        "This is really frustrating because the machine is practically unusable."
    )
    washer_res = analyze_transcript_locally(washer_text)
    assert washer_res.category == ComplaintCategory.MANUFACTURING_ISSUE
    assert washer_res.priority == ComplaintPriority.HIGH
