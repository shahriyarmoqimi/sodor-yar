from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.card_renderer import render_vehicle_card_pair, resolve_font_path

BASE_DIR = Path(__file__).resolve().parent
CARDS_DIR = BASE_DIR / "cards"
GOLDEN_SET_PATH = BASE_DIR / "golden_set.json"

GOLDEN_CASES: list[dict[str, Any]] = [
    {
        "case_id": "CASE_01_CLEAN",
        "description": "Clean two-sided smart card application; front/back and declared policy form match.",
        "card": {
            "plate": {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"},
            "vin": "NAAP03EE4HJ505980",
            "vehicle_type": "سواری-هاچ بک",
            "system": "پژو",
            "tip": "206TU3",
            "model_year": 1401,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "سفید روغنی",
            "engine_number": "165A0135456",
            "chassis_number": "NAAP03EE4HJ505980",
            "cabin_number": "-",
            "serial_number": "61069180246",
            "owner_name": "علیرضا صادقی اصفهانی",
            "national_id": "0012345678",
            "father_name": "محمد",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"},
            "declared_usage": "شخصی",
            "declared_model_year": 1401,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 3,
            "declared_discount_percent": 15,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "PASS",
        "expected_error_codes": [],
        "effects": {},
    },
    {
        "case_id": "CASE_02_TAXI_USAGE",
        "description": "Taxi card (yellow plate with letter ت on front) declared as personal.",
        "card": {
            "plate": {"two_digits": "44", "letter": "ت", "three_digits": "210", "iran_code": "11"},
            "vin": "NAZ91123456789034",
            "vehicle_type": "سواری",
            "system": "ایران خودرو",
            "tip": "SAMAND SOREN",
            "model_year": 1400,
            "capacity": "جمعا ۵ نفر",
            "fuel": "دوگانه سوز",
            "color": "زرد",
            "engine_number": "14800112233",
            "chassis_number": "NAZ91123456789034",
            "cabin_number": "-",
            "serial_number": "61069180247",
            "owner_name": "مهدی رضایی",
            "national_id": "0023456789",
            "father_name": "حسین",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "44", "letter": "ت", "three_digits": "210", "iran_code": "11"},
            "declared_usage": "شخصی",
            "declared_model_year": 1400,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 2,
            "declared_discount_percent": 10,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "REJECT",
        "expected_error_codes": ["ERR_PLATE_USAGE_CONFLICT"],
        "effects": {},
    },
    {
        "case_id": "CASE_03_HIDDEN_PUBLIC",
        "description": "Public plate letter ع on front contradicts personal declaration (no usage field exists on real cards).",
        "card": {
            "plate": {"two_digits": "22", "letter": "ع", "three_digits": "555", "iran_code": "77"},
            "vin": "NAZ77123456789056",
            "vehicle_type": "سواری",
            "system": "پژو",
            "tip": "405GLX",
            "model_year": 1399,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "نقره‌ای",
            "engine_number": "11900445566",
            "chassis_number": "NAZ77123456789056",
            "cabin_number": "-",
            "serial_number": "61069180248",
            "owner_name": "سعید کریمی",
            "national_id": "0034567891",
            "father_name": "اکبر",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "22", "letter": "ع", "three_digits": "555", "iran_code": "77"},
            "declared_usage": "شخصی",
            "declared_model_year": 1399,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 4,
            "declared_discount_percent": 20,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "REJECT",
        "expected_error_codes": ["ERR_PLATE_USAGE_CONFLICT"],
        "effects": {},
    },
    {
        "case_id": "CASE_04_IMPOSSIBLE_DISCOUNT",
        "description": "Model year 1404 vehicle claiming 6 discount years (30%) without policy transfer.",
        "card": {
            "plate": {"two_digits": "31", "letter": "ب", "three_digits": "712", "iran_code": "10"},
            "vin": "NAZ44123456789078",
            "vehicle_type": "سواری-هاچ بک",
            "system": "پژو",
            "tip": "207AT",
            "model_year": 1404,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "مشکی",
            "engine_number": "19404112200",
            "chassis_number": "NAZ44123456789078",
            "cabin_number": "-",
            "serial_number": "61069180249",
            "owner_name": "امیرحسین مرادی",
            "national_id": "0045678912",
            "father_name": "رضا",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "31", "letter": "ب", "three_digits": "712", "iran_code": "10"},
            "declared_usage": "شخصی",
            "declared_model_year": 1404,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 6,
            "declared_discount_percent": 30,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "REJECT",
        "expected_error_codes": ["ERR_DISCOUNT_EXCEEDS_AGE"],
        "effects": {},
    },
    {
        "case_id": "CASE_05_TRANSFER_HITL",
        "description": "Model year 1404 vehicle claiming 7 discount years with previous policy transfer flagged (HITL).",
        "card": {
            "plate": {"two_digits": "51", "letter": "ب", "three_digits": "812", "iran_code": "20"},
            "vin": "NAZ55123456789090",
            "vehicle_type": "سواری",
            "system": "ایران خودرو",
            "tip": "DENA PLUS",
            "model_year": 1404,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "تیتانیوم",
            "engine_number": "18404998877",
            "chassis_number": "NAZ55123456789090",
            "cabin_number": "-",
            "serial_number": "61069180250",
            "owner_name": "مریم حسینی",
            "national_id": "0056789123",
            "father_name": "حسن",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "51", "letter": "ب", "three_digits": "812", "iran_code": "20"},
            "declared_usage": "شخصی",
            "declared_model_year": 1404,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 7,
            "declared_discount_percent": 35,
            "has_previous_policy_transfer": True,
        },
        "expected_verdict": "FLAG_FOR_REVIEW",
        "expected_error_codes": ["ERR_DISCOUNT_TRANSFER_VERIFY"],
        "effects": {},
    },
    {
        "case_id": "CASE_06_PLATE_AND_CLASS",
        "description": "Pickup truck on back card declared as sedan with mismatched license plate on front card.",
        "card": {
            "plate": {"two_digits": "12", "letter": "ج", "three_digits": "345", "iran_code": "66"},
            "vin": "NAS66123456789011",
            "vehicle_type": "وانت",
            "system": "زامیاد",
            "tip": "Z24",
            "model_year": 1398,
            "capacity": "۲ نفر و بار",
            "fuel": "دوگانه سوز",
            "color": "آبی",
            "engine_number": "13980776655",
            "chassis_number": "NAS66123456789011",
            "cabin_number": "-",
            "serial_number": "61069180251",
            "owner_name": "عباس جعفری",
            "national_id": "0067891234",
            "father_name": "قاسم",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "98", "letter": "ب", "three_digits": "765", "iran_code": "11"},
            "declared_usage": "باری",
            "declared_model_year": 1398,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 3,
            "declared_discount_percent": 15,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "REJECT",
        "expected_error_codes": ["ERR_PLATE_MISMATCH", "ERR_VEHICLE_CLASS_CONFLICT"],
        "effects": {},
    },
    {
        "case_id": "CASE_07_BLURRY_CARD",
        "description": "Heavily blurred and overexposed front/back cards; must trigger unreadable readability gate.",
        "card": {
            "plate": {"two_digits": "63", "letter": "س", "three_digits": "901", "iran_code": "33"},
            "vin": "NAS33123456789022",
            "vehicle_type": "سواری-هاچ بک",
            "system": "سایپا",
            "tip": "QUICK-R",
            "model_year": 1402,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "سفید",
            "engine_number": "14020332211",
            "chassis_number": "NAS33123456789022",
            "cabin_number": "-",
            "serial_number": "61069180252",
            "owner_name": "حمید محمدی",
            "national_id": "0078912345",
            "father_name": "احمد",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "63", "letter": "س", "three_digits": "901", "iran_code": "33"},
            "declared_usage": "شخصی",
            "declared_model_year": 1402,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 2,
            "declared_discount_percent": 10,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "FLAG_FOR_REVIEW",
        "expected_error_codes": ["UNREADABLE_IMAGE"],
        "effects": {"heavy_blur_front": True, "heavy_blur_back": True},
    },
    {
        "case_id": "CASE_08_VIN_CHASSIS_MISMATCH",
        "description": "Front card VIN does not match back card chassis number; possible mismatched or tampered card images.",
        "card": {
            "plate": {"two_digits": "75", "letter": "ج", "three_digits": "894", "iran_code": "77"},
            "vin": "NAAP03EE4HJ505980",
            "vehicle_type": "سواری-هاچ بک",
            "system": "پژو",
            "tip": "206TU3",
            "model_year": 1396,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "سفید روغنی",
            "engine_number": "165A0135456",
            "chassis_number": "NAS99999999999999",
            "cabin_number": "-",
            "serial_number": "61069180253",
            "owner_name": "علیرضا صادقی اصفهانی",
            "national_id": "0012345678",
            "father_name": "محمد",
        },
        "declared_form": {
            "declared_plate": {"two_digits": "75", "letter": "ج", "three_digits": "894", "iran_code": "77"},
            "declared_usage": "شخصی",
            "declared_model_year": 1396,
            "declared_vehicle_type": "سواری",
            "declared_discount_years": 5,
            "declared_discount_percent": 25,
            "has_previous_policy_transfer": False,
        },
        "expected_verdict": "REJECT",
        "expected_error_codes": ["ERR_VIN_CHASSIS_MISMATCH"],
        "effects": {},
    },
]


def build_golden_set() -> list[dict[str, Any]]:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    # Remove any legacy single-sided JPGs or stale files before generating fresh pairs
    for old_file in CARDS_DIR.glob("*.jpg"):
        old_file.unlink()

    manifest = []
    for item in GOLDEN_CASES:
        front_rel = f"synthetic_data/cards/{item['case_id']}_front.jpg"
        back_rel = f"synthetic_data/cards/{item['case_id']}_back.jpg"
        render_vehicle_card_pair(
            item["card"],
            BASE_DIR.parent / front_rel,
            BASE_DIR.parent / back_rel,
            effects=item.get("effects"),
        )
        manifest.append(
            {
                "case_id": item["case_id"],
                "description": item["description"],
                "front_image": front_rel,
                "back_image": back_rel,
                "ground_truth_card": item["card"],
                "declared_form": item["declared_form"],
                "expected_verdict": item["expected_verdict"],
                "expected_error_codes": item["expected_error_codes"],
            }
        )

    GOLDEN_SET_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    active_font = resolve_font_path(bold=False)
    print(f"Using font: {active_font or 'Pillow default'}")
    data = build_golden_set()
    print(f"Generated {len(data)} two-sided synthetic vehicle card pairs ({len(data) * 2} files) in {CARDS_DIR}")
    print(f"Saved golden set manifest to {GOLDEN_SET_PATH}")
