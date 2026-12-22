import base64
import io

from fastapi.testclient import TestClient
from PIL import Image

import app.api.main as api_main
import app.core.pipeline as pipeline_mod

client = TestClient(api_main.app)


def _dummy_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 200), color=(255, 255, 255)).save(buf, format="JPEG")
    return buf.getvalue()


def test_health_endpoint(monkeypatch):
    async def _fake_health():
        return {
            "reachable": True,
            "configured_model": "gemma4:12b-it-qat",
            "model_available": True,
            "installed_models": ["gemma4:12b-it-qat"],
        }

    monkeypatch.setattr(api_main, "check_ollama_health", _fake_health)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ollama"]["model_available"] is True


def test_extract_endpoint_returns_normalized_two_sided_card(monkeypatch):
    async def _fake_extract_pair(_front_b64: str, _back_b64: str):
        return (
            {
                "front_readable": True,
                "back_readable": True,
                "is_readable": True,
                "plate": {"two_digits": "۴۴", "letter": "ت", "three_digits": "۲۱۰", "iran_code": "۱۱"},
                "vin": "NAZ91123456789034",
                "vehicle_type": "سواری-هاچ بک",
                "system": "پژو",
                "tip": "206TU3",
                "model_year": 1400,
                "capacity": "جمعا ۵ نفر",
                "fuel": "بنزین",
                "color": "زرد",
                "engine_number": "165A0135456",
                "chassis_number": "NAZ91123456789034",
                "cabin_number": "-",
                "serial_number": "۶۱۰۶۹۱۸۰۲۴۷",
            },
            15.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_pair_raw", _fake_extract_pair)
    resp = client.post(
        "/v1/extract",
        files={
            "front_image": ("front.jpg", _dummy_jpeg_bytes(), "image/jpeg"),
            "back_image": ("back.jpg", _dummy_jpeg_bytes(), "image/jpeg"),
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    card = body["extracted_card"]
    assert card["plate"]["letter"] == "ت"
    assert card["vehicle_type"] == "sedan"
    assert card["system"] == "پژو"
    assert card["tip"] == "206TU3"
    assert card["serial_number"] == "61069180247"
    assert body["timing"]["vlm_ms"] == 15.0


def test_audit_endpoint_detects_plate_and_vin_chassis_discrepancy(monkeypatch):
    async def _fake_extract_pair(_front_b64: str, _back_b64: str):
        return (
            {
                "front_readable": True,
                "back_readable": True,
                "is_readable": True,
                "plate": {"two_digits": "44", "letter": "ت", "three_digits": "210", "iran_code": "11"},
                "vin": "NAZ91123456789034",
                "vehicle_type": "سواری",
                "model_year": 1400,
                "chassis_number": "NAS99999999999999",
            },
            20.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_pair_raw", _fake_extract_pair)
    resp = client.post(
        "/v1/audit",
        files={
            "front_image": ("front.jpg", _dummy_jpeg_bytes(), "image/jpeg"),
            "back_image": ("back.jpg", _dummy_jpeg_bytes(), "image/jpeg"),
        },
        data={
            "declared_plate_two_digits": "44",
            "declared_plate_letter": "ت",
            "declared_plate_three_digits": "210",
            "declared_plate_iran_code": "11",
            "declared_usage": "شخصی",
            "declared_model_year": "1400",
            "declared_vehicle_type": "سواری",
            "declared_discount_years": "2",
            "declared_discount_percent": "10",
            "has_previous_policy_transfer": "false",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["verdict"] == "REJECT"
    codes = {d["code"] for d in body["discrepancies"]}
    assert {"ERR_VIN_CHASSIS_MISMATCH", "ERR_PLATE_USAGE_CONFLICT"} <= codes


def test_audit_endpoint_rejects_corrupted_image():
    resp = client.post(
        "/v1/audit",
        files={
            "front_image": ("bad.txt", b"not-a-valid-image", "text/plain"),
            "back_image": ("back.jpg", _dummy_jpeg_bytes(), "image/jpeg"),
        },
        data={
            "declared_plate_two_digits": "12",
            "declared_plate_letter": "ب",
            "declared_plate_three_digits": "345",
            "declared_plate_iran_code": "66",
            "declared_usage": "شخصی",
            "declared_model_year": "1401",
            "declared_vehicle_type": "سواری",
            "declared_discount_years": "2",
            "declared_discount_percent": "10",
        },
    )
    assert resp.status_code == 400


def test_generate_card_endpoint_returns_front_and_back_pair():
    resp = client.post(
        "/v1/generate-card",
        json={
            "plate": {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"},
            "vehicle_type": "سواری-هاچ بک",
            "system": "پژو",
            "tip": "206TU3",
            "model_year": 1401,
            "capacity": "جمعا ۵ نفر",
            "fuel": "بنزین",
            "color": "سفید روغنی",
            "vin": "NAAP03EE4HJ505980",
            "engine_number": "165A0135456",
            "chassis_number": "NAAP03EE4HJ505980",
            "cabin_number": "-",
            "serial_number": "61069180246",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mime_type"] == "image/jpeg"
    front_img = Image.open(io.BytesIO(base64.b64decode(body["front_image_base64"])))
    back_img = Image.open(io.BytesIO(base64.b64decode(body["back_image_base64"])))
    assert front_img.size == (1000, 630)
    assert back_img.size == (1000, 630)


def test_generate_card_rejects_incomplete_plate():
    resp = client.post(
        "/v1/generate-card",
        json={"plate": {"two_digits": "1", "letter": "ب", "three_digits": "345", "iran_code": "66"}},
    )
    assert resp.status_code == 400


def test_root_serves_web_ui_and_static_assets():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Sodor-Yar" in resp.text

    css_resp = client.get("/static/styles.css")
    assert css_resp.status_code == 200
