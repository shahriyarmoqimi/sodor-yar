import asyncio
import json

import httpx

from app.config import settings
from app.core.normalizer import (
    classify_plate_letter,
    normalize_extracted_card,
    normalize_vehicle_type,
    parse_plate_string,
)
from app.core.rule_engine import evaluate_pre_issuance
from app.core.vlm_extractor import _call_vlm, _resolve_front_plate
from app.schemas import DeclaredPolicyForm, ExtractedVehicleCard, PlateParts


def _codes(discrepancies) -> set[str]:
    return {d.code for d in discrepancies}


def _plate(two: str, letter: str, three: str, iran: str) -> PlateParts:
    return PlateParts(two_digits=two, letter=letter, three_digits=three, iran_code=iran)


def test_case_01_clean_pass():
    card = normalize_extracted_card(
        {
            "front_readable": True,
            "back_readable": True,
            "plate": "۱۲ ب ۳۴۵ ایران ۶۶",
            "vin": "NAAP03EE4HJ505980",
            "vehicle_type": "سواری-هاچ بک",
            "system": "پژو",
            "tip": "206TU3",
            "model_year": "۱۴۰۱",
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "سفید روغنی",
            "engine_number": "165A0135456",
            "chassis_number": "NAAP03EE4HJ505980",
            "cabin_number": "-",
            "serial_number": "۶۱۰۶۹۱۸۰۲۴۶",
        }
    )
    assert card.vehicle_type == "sedan"
    assert card.serial_number == "61069180246"
    assert card.chassis_number == "NAAP03EE4HJ505980"

    form = DeclaredPolicyForm(
        declared_plate=_plate("۱۲", "ب", "۳۴۵", "۶۶"),
        declared_usage="شخصی",
        declared_model_year=1401,
        declared_vehicle_type="سواری",
        declared_discount_years=3,
        declared_discount_percent=15,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "PASS"
    assert issues == []


def test_case_02_taxi_usage_reject():
    card = normalize_extracted_card(
        {
            "plate": {"two_digits": "۴۴", "letter": "ت", "three_digits": "۲۱۰", "iran_code": "۱۱"},
            "vin": "NAZ91123456789034",
            "vehicle_type": "سواری",
            "model_year": 1400,
            "chassis_number": "NAZ91123456789034",
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("44", "ت", "210", "11"),
        declared_usage="شخصی",
        declared_model_year=1400,
        declared_vehicle_type="سواری",
        declared_discount_years=2,
        declared_discount_percent=10,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "REJECT"
    assert _codes(issues) == {"ERR_PLATE_USAGE_CONFLICT"}
    conflict = issues[0]
    assert conflict.card_value == "taxi"
    assert conflict.declared_value == "personal"
    assert conflict.message.isascii()


def test_case_03_hidden_public_plate_reject():
    card = normalize_extracted_card(
        {
            "plate": "22 ع 555 ایران 77",
            "vin": "NAZ77123456789056",
            "vehicle_type": "سواری",
            "model_year": 1399,
            "chassis_number": "NAZ77123456789056",
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("22", "ع", "555", "77"),
        declared_usage="شخصی",
        declared_model_year=1399,
        declared_vehicle_type="سواری",
        declared_discount_years=4,
        declared_discount_percent=20,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "REJECT"
    assert "ERR_PLATE_USAGE_CONFLICT" in _codes(issues)
    conflict = next(i for i in issues if i.code == "ERR_PLATE_USAGE_CONFLICT")
    assert conflict.card_value == "public"
    assert conflict.declared_value == "personal"


def test_case_04_impossible_discount_reject():
    card = normalize_extracted_card(
        {
            "plate": "31 ب 712 ایران 10",
            "vehicle_type": "سواری-هاچ بک",
            "model_year": 1404,
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("31", "ب", "712", "10"),
        declared_usage="شخصی",
        declared_model_year=1404,
        declared_vehicle_type="سواری",
        declared_discount_years=6,
        declared_discount_percent=30,
        has_previous_policy_transfer=False,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "REJECT"
    assert "ERR_DISCOUNT_EXCEEDS_AGE" in _codes(issues)


def test_case_05_transfer_hitl_flag():
    card = normalize_extracted_card(
        {
            "plate": "51 ب 812 ایران 20",
            "vehicle_type": "سواری",
            "model_year": 1404,
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("51", "ب", "812", "20"),
        declared_usage="شخصی",
        declared_model_year=1404,
        declared_vehicle_type="سواری",
        declared_discount_years=7,
        declared_discount_percent=35,
        has_previous_policy_transfer=True,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "FLAG_FOR_REVIEW"
    assert "ERR_DISCOUNT_TRANSFER_VERIFY" in _codes(issues)


def test_case_06_plate_and_class_reject():
    card = normalize_extracted_card(
        {
            "plate": "12 ج 345 ایران 66",
            "vehicle_type": "وانت",
            "model_year": 1398,
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("98", "ب", "765", "11"),
        declared_usage="باری",
        declared_model_year=1398,
        declared_vehicle_type="سواری",
        declared_discount_years=3,
        declared_discount_percent=15,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "REJECT"
    assert {"ERR_PLATE_MISMATCH", "ERR_VEHICLE_CLASS_CONFLICT"} <= _codes(issues)


def test_case_07_blurry_card_and_single_side_unreadable_flags():
    form = DeclaredPolicyForm(
        declared_plate=_plate("12", "ب", "345", "66"),
        declared_usage="شخصی",
        declared_model_year=1401,
        declared_vehicle_type="سواری",
        declared_discount_years=2,
        declared_discount_percent=10,
    )

    both = ExtractedVehicleCard(is_readable=False, front_readable=False, back_readable=False)
    v_both, i_both = evaluate_pre_issuance(both, form, current_jalali_year=1405)
    assert v_both == "FLAG_FOR_REVIEW"
    assert _codes(i_both) == {"UNREADABLE_IMAGE"}
    assert i_both[0].card_value == "both_unreadable"

    front_bad = ExtractedVehicleCard(
        is_readable=False,
        front_readable=False,
        back_readable=True,
        vehicle_type="sedan",
        model_year=1401,
    )
    v_f, i_f = evaluate_pre_issuance(front_bad, form, current_jalali_year=1405)
    assert v_f == "FLAG_FOR_REVIEW"
    assert _codes(i_f) == {"UNREADABLE_IMAGE"}
    assert i_f[0].card_value == "front_unreadable"

    back_bad = ExtractedVehicleCard(
        is_readable=False,
        front_readable=True,
        back_readable=False,
        plate=_plate("12", "ب", "345", "66"),
    )
    v_b, i_b = evaluate_pre_issuance(back_bad, form, current_jalali_year=1405)
    assert v_b == "FLAG_FOR_REVIEW"
    assert _codes(i_b) == {"UNREADABLE_IMAGE"}
    assert i_b[0].card_value == "back_unreadable"


def test_case_08_vin_chassis_mismatch_reject():
    card = normalize_extracted_card(
        {
            "front_readable": True,
            "back_readable": True,
            "plate": "75 ج 894 ایران 77",
            "vin": "NAAP03EE4HJ505980",
            "vehicle_type": "سواری-هاچ بک",
            "model_year": 1396,
            "chassis_number": "NAS99999999999999",
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("75", "ج", "894", "77"),
        declared_usage="شخصی",
        declared_model_year=1396,
        declared_vehicle_type="سواری",
        declared_discount_years=5,
        declared_discount_percent=25,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "REJECT"
    assert _codes(issues) == {"ERR_VIN_CHASSIS_MISMATCH"}
    mismatch = issues[0]
    assert mismatch.card_value == "front_vin=NAAP03EE4HJ505980"
    assert mismatch.declared_value == "back_chassis=NAS99999999999999"
    assert mismatch.message.isascii()


def test_hatchback_and_real_body_types_normalize_to_sedan():
    for label in ("سواری-هاچ بک", "هاچ بک", "هاچبک", "سدان", "شاسی بلند", "کراس اوور", "استیشن", "کوپه"):
        assert normalize_vehicle_type(label) == "sedan"


def test_taxi_vehicle_type_normalizes_to_sedan():
    for label in ("تاکسی", "سواری تاکسی", "taxi"):
        assert normalize_vehicle_type(label) == "sedan"


def test_edge_cases_plate_normalization_and_secondary_rules():
    plate = parse_plate_string("۱۲-ت-۳۴۵-ایران-۲۲")
    assert plate == PlateParts(two_digits="12", letter="ت", three_digits="345", iran_code="22")
    assert plate.format_display() == "12-ت-345-IR22"
    assert classify_plate_letter(plate.letter) == "taxi"
    assert classify_plate_letter("ب") is None

    card = normalize_extracted_card(
        {
            "plate": "12 ب 345 ایران 66",
            "vehicle_type": "سواری",
            "model_year": 1400,
            "vin": None,
            "chassis_number": "IOQ123",
        }
    )
    form = DeclaredPolicyForm(
        declared_plate=_plate("1", "ب", "345", "66"),  # invalid 1-digit box
        declared_usage="شخصی",
        declared_model_year=1402,
        declared_vehicle_type="سواری",
        declared_discount_years=3,
        declared_discount_percent=25,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "FLAG_FOR_REVIEW"
    assert {
        "ERR_DECLARED_PLATE_FORMAT",
        "ERR_YEAR_MISMATCH",
        "ERR_DISCOUNT_PERCENT_TABLE",
        "ERR_VIN_FORMAT",
    } <= _codes(issues)
    assert all(i.message.isascii() for i in issues)


def test_resolve_front_plate_recovers_bidi_reversed_transcription():
    reversed_raw = {
        "plate_raw_ltr": "210 ت 44 11",
        "plate": {"two_digits": "21", "letter": "ت", "three_digits": "044", "iran_code": "11"},
    }
    assert _resolve_front_plate(reversed_raw) == {
        "two_digits": "44",
        "letter": "ت",
        "three_digits": "210",
        "iran_code": "11",
    }

    canonical_raw = {
        "plate_raw_ltr": "44 ت 210 11",
        "plate": {"two_digits": "44", "letter": "ت", "three_digits": "210", "iran_code": "11"},
    }
    assert _resolve_front_plate(canonical_raw) == {
        "two_digits": "44",
        "letter": "ت",
        "three_digits": "210",
        "iran_code": "11",
    }

    # Full RTL reversal with ASCII digits must NOT swap two_digits (44) and iran_code (11)
    full_rtl_ascii = {
        "plate_raw_ltr": "11 210 ت 44",
        "plate": {"two_digits": "11", "letter": "ت", "three_digits": "210", "iran_code": "44"},
    }
    assert _resolve_front_plate(full_rtl_ascii) == {
        "two_digits": "44",
        "letter": "ت",
        "three_digits": "210",
        "iran_code": "11",
    }

    # Persian-digit canonical, main-box reversed, full RTL, and Iran-left transcriptions
    expected_fa = {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"}
    for sample in ("۱۲ ب ۳۴۵ ۶۶", "۱۲ ب ۳۴۵ ایران ۶۶", "۳۴۵ ب ۱۲ ۶۶", "۶۶ ۳۴۵ ب ۱۲", "۶۶ ۱۲ ب ۳۴۵"):
        assert _resolve_front_plate({"plate_raw_ltr": sample, "plate": {}}) == expected_fa


def test_call_vlm_sends_think_false_and_retries_without_think_on_400(monkeypatch):
    seen_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append(body)
        if "think" in body:
            return httpx.Response(400, json={"error": "model does not support thinking"})
        return httpx.Response(200, json={"message": {"content": '{"ok": true}'}})

    async def _run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await _call_vlm(
                client,
                "http://localhost:11434/api/chat",
                "dGVzdA==",
                "prompt",
                {"type": "object"},
                num_predict=16,
            )

    monkeypatch.setattr(settings, "vlm_think", False)
    result = asyncio.run(_run())
    assert result == {"ok": True}
    assert len(seen_payloads) == 2
    assert seen_payloads[0]["think"] is False
    assert "think" not in seen_payloads[1]

    # When vlm_think is None, omit "think" from the initial payload
    seen_payloads.clear()
    monkeypatch.setattr(settings, "vlm_think", None)
    assert asyncio.run(_run()) == {"ok": True}
    assert len(seen_payloads) == 1
    assert "think" not in seen_payloads[0]
