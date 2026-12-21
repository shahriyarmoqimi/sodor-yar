from app.core.normalizer import (
    classify_plate_letter,
    normalize_extracted_card,
    parse_plate_string,
)
from app.core.rule_engine import evaluate_pre_issuance
from app.schemas import DeclaredPolicyForm, ExtractedVehicleCard, PlateParts


def _codes(discrepancies) -> set[str]:
    return {d.code for d in discrepancies}


def _plate(two: str, letter: str, three: str, iran: str) -> PlateParts:
    return PlateParts(two_digits=two, letter=letter, three_digits=three, iran_code=iran)


def test_case_01_clean_pass():
    card = normalize_extracted_card(
        {
            "is_readable": True,
            "plate": "۱۲ ب ۳۴۵ ایران ۶۶",
            "vehicle_type": "سواری",
            "brand_model": "پژو ۲۰۷",
            "usage": "شخصی",
            "model_year": "۱۴۰۱",
            "vin": "NAZ84123456789012",
        }
    )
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
            "vehicle_type": "سواری",
            "usage": "تاکسی",
            "model_year": 1400,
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
    assert {"ERR_USAGE_MISMATCH", "ERR_PLATE_USAGE_CONFLICT"} <= _codes(issues)
    usage_issue = next(i for i in issues if i.code == "ERR_USAGE_MISMATCH")
    assert usage_issue.card_value == "taxi"
    assert usage_issue.declared_value == "personal"
    assert usage_issue.message.isascii()


def test_case_03_hidden_public_plate_reject():
    card = normalize_extracted_card(
        {
            "plate": "22 ع 555 ایران 77",
            "vehicle_type": "سواری",
            "usage": None,  # usage field occluded on card
            "model_year": 1399,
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
            "vehicle_type": "سواری",
            "usage": "شخصی",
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
            "usage": "شخصی",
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
            "usage": "باری",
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


def test_case_07_blurry_card_flag():
    card = ExtractedVehicleCard(is_readable=False)
    form = DeclaredPolicyForm(
        declared_plate=_plate("12", "ب", "345", "66"),
        declared_usage="شخصی",
        declared_model_year=1401,
        declared_vehicle_type="سواری",
        declared_discount_years=2,
        declared_discount_percent=10,
    )
    verdict, issues = evaluate_pre_issuance(card, form, current_jalali_year=1405)
    assert verdict == "FLAG_FOR_REVIEW"
    assert _codes(issues) == {"UNREADABLE_IMAGE"}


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
            "usage": "شخصی",
            "model_year": 1400,
            "vin": "IOQ123",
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
