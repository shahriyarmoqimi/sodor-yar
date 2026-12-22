from __future__ import annotations

import time

from app.core.normalizer import normalize_extracted_card
from app.core.preprocessor import preprocess_card_pair
from app.core.rule_engine import evaluate_pre_issuance
from app.core.vlm_extractor import extract_card_pair_raw
from app.schemas import (
    AuditResponse,
    DeclaredPolicyForm,
    ExtractedVehicleCard,
    TimingBreakdown,
)


async def extract_only(
    front_image_bytes: bytes,
    back_image_bytes: bytes,
) -> tuple[ExtractedVehicleCard, TimingBreakdown]:
    """Preprocess front & back card images, extract fields via VLM, and normalize into canonical schema."""
    t0 = time.perf_counter()
    front_b64, back_b64, preprocess_ms = preprocess_card_pair(front_image_bytes, back_image_bytes)
    raw_card, vlm_ms = await extract_card_pair_raw(front_b64, back_b64)
    card = normalize_extracted_card(raw_card)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    timing = TimingBreakdown(
        preprocess_ms=preprocess_ms,
        vlm_ms=vlm_ms,
        rules_ms=0.0,
        total_ms=total_ms,
    )
    return card, timing


async def run_audit(
    front_image_bytes: bytes,
    back_image_bytes: bytes,
    form: DeclaredPolicyForm,
) -> AuditResponse:
    """Run full pre-issuance audit on two-sided card images: preprocess -> VLM extract -> normalize -> rules."""
    t0 = time.perf_counter()
    front_b64, back_b64, preprocess_ms = preprocess_card_pair(front_image_bytes, back_image_bytes)
    raw_card, vlm_ms = await extract_card_pair_raw(front_b64, back_b64)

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
