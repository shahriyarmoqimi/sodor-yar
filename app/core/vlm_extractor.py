from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.config import settings

CARD_EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "is_readable": {"type": "boolean"},
        "plate": {
            "type": "object",
            "properties": {
                "two_digits": {"type": ["string", "null"]},
                "letter": {"type": ["string", "null"]},
                "three_digits": {"type": ["string", "null"]},
                "iran_code": {"type": ["string", "null"]},
            },
            "required": ["two_digits", "letter", "three_digits", "iran_code"],
        },
        "vehicle_type": {"type": ["string", "null"]},
        "brand_model": {"type": ["string", "null"]},
        "usage": {"type": ["string", "null"]},
        "model_year": {"type": ["integer", "null"]},
        "color": {"type": ["string", "null"]},
        "vin": {"type": ["string", "null"]},
        "engine_number": {"type": ["string", "null"]},
        "chassis_number": {"type": ["string", "null"]},
    },
    "required": [
        "is_readable",
        "plate",
        "vehicle_type",
        "brand_model",
        "usage",
        "model_year",
        "color",
        "vin",
        "engine_number",
        "chassis_number",
    ],
}

EXTRACTION_PROMPT = (
    "Extract structured fields from this Iranian vehicle registration card (کارت مشخصات خودرو) "
    "strictly according to the JSON schema.\n"
    "Rules:\n"
    "1) Read the Iranian license plate from LEFT to RIGHT: "
    "two_digits (left 2 digits), letter (single Persian letter such as ب, ت, ع, ج, س, ک, الف), "
    "three_digits (3 digits right of the letter), and iran_code (2 digits in the right-side ایران box).\n"
    "2) Use ASCII digits (0-9) for all numbers and model_year (4-digit Jalali year like 1401). "
    "Keep Persian text fields (plate.letter, vehicle_type, brand_model, usage, color) in Persian.\n"
    "3) If a specific field (such as usage / کاربری) is covered, smudged, or missing, return null for it. "
    "NEVER infer usage from the plate color or letter.\n"
    "4) If the entire image is too blurry or overexposed to read the license plate and model year reliably, "
    "set is_readable=false and return null for unreadable fields.\n"
    "5) Return valid JSON only."
)


def _parse_json_content(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(line for line in lines if not line.strip().startswith("```")).strip()
    return json.loads(text)


async def extract_card_raw(image_b64: str) -> tuple[dict[str, Any], float]:
    """Call local Ollama VLM API and return (raw_extracted_dict, latency_ms)."""
    payload = {
        "model": settings.vlm_model,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "format": CARD_EXTRACTION_SCHEMA,
        "options": {
            "temperature": 0,
            "num_ctx": 2048,
            "num_predict": 300,
        },
        "messages": [
            {
                "role": "user",
                "content": EXTRACTION_PROMPT,
                "images": [image_b64],
            }
        ],
    }

    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    start = time.perf_counter()
    async with httpx.AsyncClient(timeout=settings.vlm_timeout_seconds) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        body = response.json()

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    content = body.get("message", {}).get("content", "{}")
    return _parse_json_content(content), elapsed_ms


async def check_ollama_health() -> dict[str, Any]:
    """Verify Ollama reachability and whether the configured VLM model is installed."""
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            models = [m.get("name") for m in response.json().get("models", [])]
            return {
                "reachable": True,
                "configured_model": settings.vlm_model,
                "model_available": any(
                    m == settings.vlm_model or (m and m.startswith(f"{settings.vlm_model}:"))
                    for m in models
                ),
                "installed_models": models,
            }
    except Exception as exc:
        return {
            "reachable": False,
            "configured_model": settings.vlm_model,
            "model_available": False,
            "error": str(exc),
        }
