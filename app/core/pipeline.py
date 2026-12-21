from __future__ import annotations

import time

from app.core.normalizer import normalize_extracted_card
from app.core.preprocessor import preprocess_image
from app.core.rule_engine import evaluate_pre_issuance
from app.core.vlm_extractor import extract_card_raw
from app.schemas import (
    AuditResponse,
    DeclaredPolicyForm,
    ExtractedVehicleCard,
    TimingBreakdown,
)


async def extract_only(image_bytes: bytes) -> tuple[ExtractedVehicleCard, TimingBreakdown]:
    """Preprocess image, extract card fields via VLM, and normalize into canonical schema."""
    t0 = time.perf_counter()
    image_b64, preprocess_ms = preprocess_image(image_bytes)
    raw_card, vlm_ms = await extract_card_raw(image_b64)
    card = normalize_extracted_card(raw_card)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    timing = TimingBreakdown(
        preprocess_ms=preprocess_ms,
        vlm_ms=vlm_ms,
        rules_ms=0.0,
        total_ms=total_ms,
    )
    return card, timing


async def run_audit(image_bytes: bytes, form: DeclaredPolicyForm) -> AuditResponse:
    """Run full pre-issuance audit: preprocess -> VLM extract -> normalize -> deterministic rules."""
    t0 = time.perf_counter()
    image_b64, preprocess_ms = preprocess_image(image_bytes)
    raw_card, vlm_ms = await extract_card_raw(image_b64)

    t_rules = time.perf_counter()
    card = normalize_extracted_card(raw_card)
    verdict, discrepancies = evaluate_pre_issuance(card, form)
    rules_ms = round((time.perf_counter() - t_rules) * 1000.0, 2)

    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return AuditResponse(
        verdict=verdict,
        extracted_card=card,
        discrepancies=discrepancies,
        timing=TimingBreakdown(
            preprocess_ms=preprocess_ms,
            vlm_ms=vlm_ms,
            rules_ms=rules_ms,
            total_ms=total_ms,
        ),
    )
