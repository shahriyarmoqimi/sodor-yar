import asyncio
from pathlib import Path

import pytest
from PIL import Image

import app.core.pipeline as pipeline_mod
import app.mcp.server as mcp_server


def _write_dummy_card(tmp_path: Path) -> str:
    img_path = tmp_path / "card.jpg"
    Image.new("RGB", (320, 200), color=(255, 255, 255)).save(img_path, format="JPEG")
    return str(img_path)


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
            "configured_model": "qwen2.5vl:7b",
            "model_available": True,
            "installed_models": ["qwen2.5vl:7b"],
        }

    monkeypatch.setattr(mcp_server, "check_ollama_health", _fake_health)
    result = asyncio.run(mcp_server.check_sodor_yar_health())
    assert result["status"] == "ok"
    assert result["ollama"]["model_available"] is True


def test_mcp_extract_tool(monkeypatch, tmp_path):
    async def _fake_extract(_b64: str):
        return (
            {
                "is_readable": True,
                "plate": {"two_digits": "12", "letter": "ب", "three_digits": "345", "iran_code": "66"},
                "vehicle_type": "سواری",
                "usage": "شخصی",
                "model_year": 1401,
                "vin": "NAZ84123456789012",
            },
            12.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_raw", _fake_extract)
    card_path = _write_dummy_card(tmp_path)
    result = asyncio.run(mcp_server.extract_vehicle_card(card_path))

    assert result["extracted_card"]["usage"] == "personal"
    assert result["extracted_card"]["plate"]["letter"] == "ب"
    assert result["timing"]["vlm_ms"] == 12.0


def test_mcp_audit_tool_detects_taxi_mismatch(monkeypatch, tmp_path):
    async def _fake_extract(_b64: str):
        return (
            {
                "is_readable": True,
                "plate": {"two_digits": "44", "letter": "ت", "three_digits": "210", "iran_code": "11"},
                "vehicle_type": "سواری",
                "usage": "تاکسی",
                "model_year": 1400,
                "vin": "NAZ91123456789034",
            },
            18.0,
        )

    monkeypatch.setattr(pipeline_mod, "extract_card_raw", _fake_extract)
    card_path = _write_dummy_card(tmp_path)
    result = asyncio.run(
        mcp_server.audit_pre_issuance(
            image_path=card_path,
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
    assert {"ERR_USAGE_MISMATCH", "ERR_PLATE_USAGE_CONFLICT"} <= codes


def test_mcp_extract_tool_raises_on_missing_image():
    with pytest.raises(FileNotFoundError):
        asyncio.run(mcp_server.extract_vehicle_card("/tmp/does-not-exist-sodor-yar.jpg"))
