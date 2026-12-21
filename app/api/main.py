from __future__ import annotations

from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import UnidentifiedImageError

from app.config import settings
from app.core.card_renderer import render_vehicle_card_bytes
from app.core.normalizer import normalize_plate_value
from app.core.pipeline import extract_only, run_audit
from app.core.vlm_extractor import check_ollama_health
from app.schemas import (
    AuditResponse,
    CardGenerateRequest,
    DeclaredPolicyForm,
    ExtractResponse,
    PlateParts,
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(
    title="Sodor-Yar Pre-Issuance Audit API",
    description=(
        "Offline-first motor insurance pre-issuance audit sidecar combining local "
        "Qwen2.5-VL extraction with a deterministic rule engine."
    ),
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
async def serve_web_app() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


async def _read_image_bytes(upload: UploadFile) -> bytes:
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    return data


@app.get("/health", tags=["system"])
async def health() -> dict:
    ollama_status = await check_ollama_health()
    ready = bool(ollama_status.get("reachable") and ollama_status.get("model_available"))
    return {
        "status": "ok" if ready else "degraded",
        "service": "sodor-yar",
        "current_jalali_year": settings.current_jalali_year,
        "ollama": ollama_status,
    }


@app.post("/v1/generate-card", tags=["generator"])
async def generate_vehicle_card(payload: CardGenerateRequest) -> Response:
    normalized_plate = normalize_plate_value(payload.plate)
    if not normalized_plate.is_complete():
        raise HTTPException(
            status_code=400,
            detail="Plate must include 2 left digits, 1 Persian letter, 3 middle digits, and a 2-digit Iran code.",
        )

    card_dict = {
        "plate": normalized_plate.model_dump(),
        "vehicle_type": payload.vehicle_type,
        "brand_model": payload.brand_model,
        "usage": payload.usage,
        "model_year": payload.model_year,
        "color": payload.color,
        "vin": payload.vin.strip().upper(),
        "engine_number": payload.engine_number.strip(),
        "chassis_number": payload.chassis_number.strip().upper(),
    }
    effects = {
        "occlude_usage": payload.occlude_usage,
        "heavy_blur": payload.heavy_blur,
    }
    jpeg_bytes = render_vehicle_card_bytes(card_dict, effects=effects)
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@app.post("/v1/extract", response_model=ExtractResponse, tags=["audit"])
async def extract_vehicle_card(
    image: UploadFile = File(..., description="Iranian vehicle registration card image (JPEG/PNG)."),
) -> ExtractResponse:
    image_bytes = await _read_image_bytes(image)
    try:
        card, timing = await extract_only(image_bytes)
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.") from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="VLM extraction timed out.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail=f"VLM service error: {exc}") from exc

    return ExtractResponse(extracted_card=card, timing=timing)


@app.post("/v1/audit", response_model=AuditResponse, tags=["audit"])
async def audit_pre_issuance(
    image: UploadFile = File(..., description="Iranian vehicle registration card image (JPEG/PNG)."),
    declared_plate_two_digits: str = Form(..., description="Left 2 digits of the plate (e.g. '12')."),
    declared_plate_letter: str = Form(..., description="Single Persian plate letter (e.g. 'ب', 'ت', 'ع')."),
    declared_plate_three_digits: str = Form(..., description="Middle 3 digits of the plate (e.g. '345')."),
    declared_plate_iran_code: str = Form(..., description="Right 2-digit Iran region code (e.g. '66')."),
    declared_usage: str = Form(..., description="Vehicle usage declared by applicant (e.g. 'شخصی' or 'personal')."),
    declared_model_year: int = Form(..., description="4-digit Jalali model year declared by applicant."),
    declared_vehicle_type: str = Form(..., description="Vehicle type declared by applicant (e.g. 'سواری' or 'sedan')."),
    declared_discount_years: int = Form(..., ge=0, le=30, description="Declared no-claim discount years."),
    declared_discount_percent: int = Form(..., ge=0, le=100, description="Declared no-claim discount percentage."),
    has_previous_policy_transfer: bool = Form(
        False,
        description="Whether applicant claims discount transfer from a previous policy.",
    ),
) -> AuditResponse:
    image_bytes = await _read_image_bytes(image)
    form = DeclaredPolicyForm(
        declared_plate=PlateParts(
            two_digits=declared_plate_two_digits,
            letter=declared_plate_letter,
            three_digits=declared_plate_three_digits,
            iran_code=declared_plate_iran_code,
        ),
        declared_usage=declared_usage,
        declared_model_year=declared_model_year,
        declared_vehicle_type=declared_vehicle_type,
        declared_discount_years=declared_discount_years,
        declared_discount_percent=declared_discount_percent,
        has_previous_policy_transfer=has_previous_policy_transfer,
    )

    try:
        return await run_audit(image_bytes, form)
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=400, detail="Invalid or corrupted image file.") from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="VLM extraction timed out.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail=f"VLM service error: {exc}") from exc
