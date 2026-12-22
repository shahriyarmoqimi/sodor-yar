import asyncio
from pathlib import Path

import pytest
from PIL import Image

import app.core.pipeline as pipeline_mod
import app.mcp.server as mcp_server


def _write_dummy_card_pair(tmp_path: Path) -> tuple[str, str]:
    front_path = tmp_path / "card_front.jpg"
    back_path = tmp_path / "card_back.jpg"
    Image.new("RGB", (320, 200), color=(255, 255, 255)).save(front_path, format="JPEG")
    Image.new("RGB", (320, 200), color=(240, 245, 240)).save(back_path, format="JPEG")
    return str(front_path), str(back_path)


def test_mcp_registers_expected_tools():
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "check_sodor_yar_health",
        "extract_vehicle_card",
        "audit_pre_issuance",
    }


def test_mcp_health_tool(monkeypatch):
    async def _fake_health():
        return {
            "reachable": True,
            "configured_model": "gemma4:12b-it-qat",
            "model_available": True,
            "installed_models": ["gemma4:12b-it-qat"],
        }

    monkeypatch.setattr(mcp_server, "check_ollama_health", _fake_health)
    result = asyncio.run(mcp_server.check_sodor_yar_health())
    assert result["status"] == "ok"
    assert result["ollama"]["model_available"] is True


def test_mcp_extract_tool(monkeypatch, tmp_path):
    async def _fake_extract_pair(_front_b64: str, _back_b64: str):
        return (
            {
                "front_readable": True,
                "back_readable": True,
                "is_readable": True,
                "plate": {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"},
                "vin": "NAAP03EE4HJ505980",
                "vehicle_type": "سواری-هاچ بک",
                "system": "پژو",
                "tip": "206TU3",
                "model_year": 1401,
                "chassis_number": "NAAP03EE4HJ505980",
            },
            12.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_pair_raw", _fake_extract_pair)
    front_path, back_path = _write_dummy_card_pair(tmp_path)
    result = asyncio.run(mcp_server.extract_vehicle_card(front_path, back_path))

    assert result["extracted_card"]["vehicle_type"] == "sedan"
    assert result["extracted_card"]["plate"]["letter"] == "ب"
    assert result["extracted_card"]["vin"] == "NAAP03EE4HJ505980"
    assert result["timing"]["vlm_ms"] == 12.0


def test_mcp_audit_tool_detects_taxi_mismatch(monkeypatch, tmp_path):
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
                "chassis_number": "NAZ91123456789034",
            },
            18.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_pair_raw", _fake_extract_pair)
    front_path, back_path = _write_dummy_card_pair(tmp_path)
    result = asyncio.run(
        mcp_server.audit_pre_issuance(
            front_image_path=front_path,
            back_image_path=back_path,
            declared_plate_two_digits="44",
            declared_plate_letter="ت",
            declared_plate_three_digits="210",
            declared_plate_iran_code="11",
            declared_usage="شخصی",
            declared_model_year=1400,
            declared_vehicle_type="سواری",
            declared_discount_years=2,
            declared_discount_percent=10,
            has_previous_policy_transfer=False,
        )
    )

    assert result["verdict"] == "REJECT"
    codes = {d["code"] for d in result["discrepancies"]}
    assert "ERR_PLATE_USAGE_CONFLICT" in codes


def test_mcp_extract_tool_raises_on_missing_image():
    with pytest.raises(FileNotFoundError):
        asyncio.run(
            mcp_server.extract_vehicle_card(
                "/tmp/does-not-exist-sodor-yar-front.jpg",
                "/tmp/does-not-exist-sodor-yar-back.jpg",
            )
        )
