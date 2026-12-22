from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from app.config import settings
from app.core.pipeline import extract_only, run_audit
from app.core.vlm_extractor import check_ollama_health
from app.schemas import DeclaredPolicyForm, ExtractResponse, PlateParts

mcp = MCPServer("sodor-yar")


def _load_image_file(image_path: str) -> bytes:
    path = Path(image_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Image file not found: {image_path}")
    data = path.read_bytes()
    if not data:
        raise ValueError(f"Image file is empty: {image_path}")
    return data


@mcp.tool()
async def check_sodor_yar_health() -> dict[str, Any]:
    """Check Sodor-Yar readiness, configured Jalali year, and local Ollama VLM availability."""
    ollama_status = await check_ollama_health()
    ready = bool(ollama_status.get("reachable") and ollama_status.get("model_available"))
    return {
        "status": "ok" if ready else "degraded",
        "service": "sodor-yar",
        "current_jalali_year": settings.current_jalali_year,
        "ollama": ollama_status,
    }


@mcp.tool()
async def extract_vehicle_card(front_image_path: str, back_image_path: str) -> dict[str, Any]:
    """Extract and normalize structured fields from front and back Iranian vehicle registration card images."""
    front_bytes = _load_image_file(front_image_path)
    back_bytes = _load_image_file(back_image_path)
    card, timing = await extract_only(front_bytes, back_bytes)
    return ExtractResponse(extracted_card=card, timing=timing).model_dump()


@mcp.tool()
async def audit_pre_issuance(
    front_image_path: str,
    back_image_path: str,
    declared_plate_two_digits: str,
    declared_plate_letter: str,
    declared_plate_three_digits: str,
    declared_plate_iran_code: str,
    declared_usage: str,
    declared_model_year: int,
    declared_vehicle_type: str,
    declared_discount_years: int,
    declared_discount_percent: int,
    has_previous_policy_transfer: bool = False,
) -> dict[str, Any]:
    """Run a full motor insurance pre-issuance audit comparing front/back vehicle card images against applicant form fields."""
    front_bytes = _load_image_file(front_image_path)
    back_bytes = _load_image_file(back_image_path)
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
    response = await run_audit(front_bytes, back_bytes, form)
    return response.model_dump()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
