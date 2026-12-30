import json
import logging
import re
from dataclasses import dataclass

import httpx
from openai import AsyncOpenAI
from pydantic import ValidationError

from app.core.config import Settings
from app.models.complaint import ComplaintCategory, ComplaintPriority
from app.schemas.complaint import AIAnalysisResult
from app.services.local_analyzer import analyze_transcript_locally
from app.services.transcription import AIProviderError, ProviderNotConfiguredError

logger = logging.getLogger(__name__)

VALID_CATEGORIES = [c.value for c in ComplaintCategory]
VALID_PRIORITIES = [p.value for p in ComplaintPriority]

SYSTEM_PROMPT = f"""You are a senior customer support triage analyst for a multi-product company.
Analyze the customer complaint transcript and return ONLY a valid JSON object matching this exact schema:
{{
  "product": "Short, normalized name of the product mentioned (e.g. 'AeroChair Pro X2', 'SmartThermostat v3', or 'Unspecified Product' if truly absent)",
  "category": "EXACTLY one of: {', '.join(repr(c) for c in VALID_CATEGORIES)}",
  "summary": "Brief, objective 1-3 sentence summary of the customer's issue",
  "priority": "EXACTLY one of: {', '.join(repr(p) for p in VALID_PRIORITIES)}",
  "priority_reason": "One concise sentence explaining why this priority was assigned"
}}

Category definitions:
- "Late Delivery": Delayed shipment, missed delivery date, stuck in transit, or partial/missing arrival due to shipping.
- "Product Bug": Software glitch, firmware crash, app error, malfunctioning electronic feature, or digital defect.
- "Manufacturing Issue": Physical defect from factory, cracked casing, faulty hardware, wrong material, bad paint/finish, or dead-on-arrival build quality.
- "Invoice Issue": Billing error, overcharge, duplicate charge, missing receipt/invoice, wrong tax/amount, or refund discrepancy.
- "Assembling Issue": Missing screws/parts needed for setup, misaligned holes, confusing instructions, or difficulty assembling the product.

Priority rubric:
- "High": Safety hazard, completely unusable product, urgent business/deadline impact, severe financial/billing overcharge, or extreme frustration requiring immediate escalation.
- "Medium": Partial malfunction, meaningful inconvenience, notable delay, or missing non-critical parts with a workaround.
- "Low": Minor cosmetic issue, slight delay already resolved, informational billing clarification, or low-impact inconvenience.

Return strictly valid JSON with no markdown fences and no additional keys."""


@dataclass(frozen=True)
class AnalysisEnvelope:
    result: AIAnalysisResult
    provider: str


def _extract_json_object(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def parse_analysis_payload(raw_text: str) -> AIAnalysisResult:
    try:
        data = _extract_json_object(raw_text)
    except json.JSONDecodeError as exc:
        raise AIProviderError(
            f"LLM returned invalid JSON for complaint analysis: {exc}",
            status_code=502,
        ) from exc

    # Normalize casing/whitespace for enum fields while staying strict to allowed values
    if isinstance(data.get("category"), str):
        cat_raw = data["category"].strip().lower()
        for valid_cat in VALID_CATEGORIES:
            if cat_raw == valid_cat.lower():
                data["category"] = valid_cat
                break

    if isinstance(data.get("priority"), str):
        pri_raw = data["priority"].strip().lower()
        for valid_pri in VALID_PRIORITIES:
            if pri_raw == valid_pri.lower():
                data["priority"] = valid_pri
                break

    if isinstance(data.get("product"), str):
        data["product"] = data["product"].strip() or "Unspecified Product"

    try:
        return AIAnalysisResult.model_validate(data)
    except ValidationError as exc:
        raise AIProviderError(
            f"LLM analysis response did not match the required schema: {exc}",
            status_code=502,
        ) from exc


async def _analyze_openai_compatible(
    transcript: str,
    api_key: str,
    model: str,
    base_url: str | None,
    provider_label: str,
) -> AnalysisEnvelope:
    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=90.0)
    try:
        completion = await client.chat.completions.create(
            model=model,
            temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Customer complaint transcript:\n\n{transcript}",
                },
            ],
        )
    except Exception as exc:
        logger.exception("LLM analysis failed for provider %s", provider_label)
        raise AIProviderError(
            f"Complaint analysis failed ({provider_label}): {exc}",
            status_code=502,
        ) from exc

    raw_text = (completion.choices[0].message.content or "").strip()
    if not raw_text:
        raise AIProviderError(
            "LLM returned an empty complaint analysis.", status_code=502
        )

    result = parse_analysis_payload(raw_text)
    return AnalysisEnvelope(result=result, provider=f"{provider_label}:{model}")


async def _analyze_gemini(
    transcript: str, api_key: str, model: str
) -> AnalysisEnvelope:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            f"Customer complaint transcript:\n\n{transcript}"
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.exception("Gemini LLM analysis failed")
        raise AIProviderError(
            f"Complaint analysis failed (gemini): {exc}",
            status_code=502,
        ) from exc

    candidates = data.get("candidates") or []
    parts = (
        candidates[0].get("content", {}).get("parts", []) if candidates else []
    )
    raw_text = "".join(part.get("text", "") for part in parts).strip()
    if not raw_text:
        raise AIProviderError(
            "Gemini returned an empty complaint analysis.", status_code=502
        )

    result = parse_analysis_payload(raw_text)
    return AnalysisEnvelope(result=result, provider=f"gemini:{model}")


async def analyze_transcript(
    transcript: str, settings: Settings
) -> AnalysisEnvelope:
    configured, detail = settings.is_llm_configured()
    if not configured:
        raise ProviderNotConfiguredError(
            f"LLM provider '{settings.llm_provider}' is not ready: {detail}."
        )

    if settings.llm_provider == "local_nlp":
        result = analyze_transcript_locally(transcript)
        return AnalysisEnvelope(result=result, provider="local_nlp:offline-analyzer")

    if settings.llm_provider == "ollama":
        return await _analyze_openai_compatible(
            transcript=transcript,
            api_key="ollama",
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            provider_label="ollama",
        )

    if settings.llm_provider == "openai":
        return await _analyze_openai_compatible(
            transcript=transcript,
            api_key=settings.openai_api_key.strip(),
            model=settings.openai_llm_model,
            base_url=None,
            provider_label="openai",
        )

    if settings.llm_provider == "groq":
        return await _analyze_openai_compatible(
            transcript=transcript,
            api_key=settings.groq_api_key.strip(),
            model=settings.groq_llm_model,
            base_url="https://api.groq.com/openai/v1",
            provider_label="groq",
        )

    if settings.llm_provider == "gemini":
        return await _analyze_gemini(
            transcript=transcript,
            api_key=settings.gemini_api_key.strip(),
            model=settings.gemini_llm_model,
        )

    raise ProviderNotConfiguredError(
        f"Unsupported LLM provider: {settings.llm_provider}"
    )
