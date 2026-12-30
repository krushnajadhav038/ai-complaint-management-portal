import json

import pytest

from app.models.complaint import ComplaintCategory, ComplaintPriority
from app.services.analysis import parse_analysis_payload
from app.services.transcription import AIProviderError


def test_parse_valid_json_payload():
    raw = json.dumps(
        {
            "product": "AeroChair Pro X2",
            "category": "Assembling Issue",
            "summary": "The chair arrived missing four armrest screws and the manual steps did not match.",
            "priority": "Medium",
            "priority_reason": "Customer cannot complete assembly without replacement screws.",
        }
    )
    result = parse_analysis_payload(raw)
    assert result.product == "AeroChair Pro X2"
    assert result.category == ComplaintCategory.ASSEMBLING_ISSUE
    assert result.priority == ComplaintPriority.MEDIUM


def test_parse_markdown_fenced_and_case_normalized():
    raw = """```json
    {
      "product": "  SmartHub v4  ",
      "category": "product bug",
      "summary": "Firmware crashes repeatedly when pairing Bluetooth sensors.",
      "priority": "high",
      "priority_reason": "Device is unusable."
    }
    ```"""
    result = parse_analysis_payload(raw)
    assert result.product == "SmartHub v4"
    assert result.category == ComplaintCategory.PRODUCT_BUG
    assert result.priority == ComplaintPriority.HIGH


def test_parse_rejects_invalid_category():
    raw = json.dumps(
        {
            "product": "Widget",
            "category": "Rude Staff",
            "summary": "Something unrelated happened during the call.",
            "priority": "Low",
        }
    )
    with pytest.raises(AIProviderError):
        parse_analysis_payload(raw)


def test_parse_rejects_non_json():
    with pytest.raises(AIProviderError):
        parse_analysis_payload("Sorry, I cannot process that request.")
