# Sodor-Yar

**Offline-First Motor Insurance Pre-Issuance Audit Sidecar**

Sodor-Yar cross-references Iranian vehicle registration card images against applicant-declared policy forms before policy issuance. It strictly separates **perception** (a model-agnostic local Ollama VLM defaulting to `gemma4:12b-it-qat` with JSON-schema constrained decoding) from **decision-making** (a deterministic 9-rule Python engine) so every `PASS`, `FLAG_FOR_REVIEW`, or `REJECT` verdict is auditable, reproducible, and runs 100% on-premises with zero external API calls.

---

## Architecture

```text
                        ┌───────────────────────────────┐
                        │   Clients & Integrations      │
                        │ • Dark Web UI (/)             │
                        │ • Core Insurance Backend REST │
                        │ • AI Agents (MCP stdio)       │
                        └───────────────┬───────────────┘
                                        │
          ┌─────────────────────────────┼─────────────────────────────┐
          ▼                             ▼                             ▼
   FastAPI Web UI               FastAPI REST API                 MCP Server
   (Generator / Extract         (/health, /v1/extract,        (app.mcp.server)
    / Audit)                     /v1/audit, /v1/generate-card)
          └─────────────────────────────┼─────────────────────────────┘
                                        ▼
                      app/core/pipeline.py (Orchestrator)
                                        │
        ┌───────────────────────────────┴───────────────────────────────┐
        ▼                                                               ▼
[Front + Back Vehicle Card Images]                           [Applicant Policy Form]
  1. Preprocessor (EXIF fix, max 840px JPEG, pair)             4-part PlateParts +
  2. VLM Extractor (Ollama VLM, default gemma4:12b-it-qat)     Usage, Year, Type,
  3. Normalizer (digit/glyph cleanup, canonical enums)         No-Claim Discounts
        │                                                               │
        └───────────────────────────────┬───────────────────────────────┘
                                        ▼
                     4. Deterministic Rule Engine (9 Rules)
                                        │
                                        ▼
              Verdict: PASS | FLAG_FOR_REVIEW | REJECT + Discrepancies
```

---

## Key Capabilities

* **100% Offline & On-Premises:** Runs locally via Ollama (default `gemma4:12b-it-qat`, configurable via `VLM_MODEL` / `VLM_THINK`) with no PII leaving the insurer's network.
* **Structured 4-Part Iranian License Plate Model:** Enforces `[2 digits] [plate letter] [3 digits] [Iran region code]` consistently across VLM extraction, normalization, REST API, MCP tools, and the visual plate widget.
* **9 Deterministic Pre-Issuance Rules:**
  1. **Readability Gate (`UNREADABLE_IMAGE`):** Flags heavily blurred/glared front or back card images (`front_unreadable`, `back_unreadable`, or `both_unreadable`) instead of guessing.
  2. **License Plate Match (`ERR_PLATE_MISMATCH`, `UNREADABLE_PLATE`, `ERR_DECLARED_PLATE_FORMAT`):** Exact 4-part comparison from the front card.
  3. **Cross-Side VIN/Chassis Integrity (`ERR_VIN_CHASSIS_MISMATCH`):** Rejects mismatched front-card `VIN` vs. back-card `chassis_number` (possible swapped or tampered card images).
  4. **Restricted Plate Category Check (`ERR_PLATE_USAGE_CONFLICT`):** Primary usage verification on real cards (which carry no printed `usage` field); catches restricted taxi (`ت`), public (`ع`), agricultural (`ک`), and government (`الف`) plates declared as personal.
  5. **Vehicle Class Conflict (`ERR_VEHICLE_CLASS_CONFLICT`):** Sedan (including `سواری-هاچ بک`) vs. pickup/truck/bus/motorcycle from the back card.
  6. **Model Year Mismatch (`ERR_YEAR_MISMATCH`):** Compares 4-digit Jalali production year from the back card.
  7. **Discount Years vs. Vehicle Age (`ERR_DISCOUNT_EXCEEDS_AGE` / `ERR_DISCOUNT_TRANSFER_VERIFY`):** Rejects impossible no-claim years or routes claimed policy transfers to Human-in-the-Loop (`FLAG_FOR_REVIEW`).
  8. **Discount Schedule Check (`ERR_DISCOUNT_PERCENT_TABLE`):** Enforces 5% per year capped at 70%.
  9. **VIN Format Validation (`ERR_VIN_FORMAT`):** Checks standard 17-character alphanumeric VIN (or back-card `chassis_number` fallback) excluding `I`, `O`, `Q`.
* **Dark-Themed 3-Tab Web Workspace (`/`):**
  * **Card Generator:** Renders realistic two-sided Iranian smart vehicle cards (`front` + `back` JPEGs with presets, VIN/chassis mismatch, and independent front/back blur toggles) and sends both sides directly to Extract or Audit.
  * **Extract:** Side-by-side Front & Back dropzones (with swap button) OCR rendered as a visual Iranian plate and structured 13-field vehicle profile.
  * **Audit:** Side-by-side Front & Back uploads plus applicant form with live color-coded verdicts and field-level discrepancy cards.
* **Dual Integration Surface:** REST API (`FastAPI`) for enterprise backends and `MCPServer` (`stdio`) for AI agent workflows.

---

## Golden Set Scenarios (Two-Sided Smart Card)

The synthetic generator (`python -m synthetic_data.generator`) produces 8 paired front/back cases (`<CASE_ID>_front.jpg` and `<CASE_ID>_back.jpg`):

| Case ID | Expected Verdict | Expected Error Codes |
| :--- | :--- | :--- |
| `CASE_01_CLEAN` | `PASS` | `[]` |
| `CASE_02_TAXI_USAGE` | `REJECT` | `["ERR_PLATE_USAGE_CONFLICT"]` |
| `CASE_03_HIDDEN_PUBLIC` | `REJECT` | `["ERR_PLATE_USAGE_CONFLICT"]` |
| `CASE_04_IMPOSSIBLE_DISCOUNT` | `REJECT` | `["ERR_DISCOUNT_EXCEEDS_AGE"]` |
| `CASE_05_TRANSFER_HITL` | `FLAG_FOR_REVIEW` | `["ERR_DISCOUNT_TRANSFER_VERIFY"]` |
| `CASE_06_PLATE_AND_CLASS` | `REJECT` | `["ERR_PLATE_MISMATCH", "ERR_VEHICLE_CLASS_CONFLICT"]` |
| `CASE_07_BLURRY_CARD` | `FLAG_FOR_REVIEW` | `["UNREADABLE_IMAGE"]` |
| `CASE_08_VIN_CHASSIS_MISMATCH` | `REJECT` | `["ERR_VIN_CHASSIS_MISMATCH"]` |

Latest local GPU benchmark (`gemma4:12b-it-qat` via Ollama, pure 2-call extraction, `1%/99% CPU/GPU`, `6.7 GB` VRAM, `python -m tests.benchmark_golden_set`):

* **Accuracy:** `8/8 (100.0%)` (`7/7` exact extracted Persian-numeral plates)
* **Latency:** VLM avg `10411.9ms` (median `10823.2ms`, max `11083.9ms`) | Total avg `10445.3ms`

---

## Quick Start

### 1. Start Local Ollama (GPU)

```bash
docker compose up -d
docker exec sodor_yar_ollama ollama pull gemma4:12b-it-qat
```

To switch to any other vision model installed in Ollama (no code changes needed), set `VLM_MODEL` and optionally `VLM_THINK` in `.env`:

```env
# Default (thinking disabled for fast JSON extraction)
VLM_MODEL=gemma4:12b-it-qat
VLM_THINK=false

# Example: switch to a non-thinking vision model (HTTP 400 "think" errors auto-retry without "think")
# VLM_MODEL=qwen2.5vl:7b
```

### 2. Install Python Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 3. Run the Web UI & REST API

```bash
uvicorn app.api.main:app --host 127.0.0.1 --port 8000 --reload
```

* **Web Dashboard:** `http://127.0.0.1:8000/`
* **Interactive OpenAPI Docs:** `http://127.0.0.1:8000/docs`
* **Health Endpoint:** `http://127.0.0.1:8000/health`

---

## REST API Integration

### Example (`curl`)

```bash
curl -X POST http://127.0.0.1:8000/v1/audit \
  -F "front_image=@synthetic_data/cards/CASE_02_TAXI_USAGE_front.jpg" \
  -F "back_image=@synthetic_data/cards/CASE_02_TAXI_USAGE_back.jpg" \
  -F "declared_plate_two_digits=44" \
  -F "declared_plate_letter=<TAXI_PLATE_LETTER>" \
  -F "declared_plate_three_digits=210" \
  -F "declared_plate_iran_code=11" \
  -F "declared_usage=personal" \
  -F "declared_model_year=1400" \
  -F "declared_vehicle_type=sedan" \
  -F "declared_discount_years=2" \
  -F "declared_discount_percent=10" \
  -F "has_previous_policy_transfer=false"
```

### Example (C# / .NET Core Sidecar Client)

```csharp
using var form = new MultipartFormDataContent();
form.Add(new ByteArrayContent(frontImageBytes), "front_image", "card_front.jpg");
form.Add(new ByteArrayContent(backImageBytes), "back_image", "card_back.jpg");
form.Add(new StringContent("44"), "declared_plate_two_digits");
form.Add(new StringContent("<TAXI_PLATE_LETTER>"), "declared_plate_letter");
form.Add(new StringContent("210"), "declared_plate_three_digits");
form.Add(new StringContent("11"), "declared_plate_iran_code");
form.Add(new StringContent("personal"), "declared_usage");
form.Add(new StringContent("1400"), "declared_model_year");
form.Add(new StringContent("sedan"), "declared_vehicle_type");
form.Add(new StringContent("2"), "declared_discount_years");
form.Add(new StringContent("10"), "declared_discount_percent");
form.Add(new StringContent("false"), "has_previous_policy_transfer");

var response = await httpClient.PostAsync("http://127.0.0.1:8000/v1/audit", form);
var auditJson = await response.Content.ReadAsStringAsync();
```

---

## MCP Server Integration (AI Agents)

Sodor-Yar exposes three MCP tools over `stdio` (`mcp>=2.4.0`):

* `check_sodor_yar_health`
* `extract_vehicle_card(front_image_path, back_image_path)`
* `audit_pre_issuance(front_image_path, back_image_path, declared_plate_two_digits, ...)`

Add the following entry to your MCP client configuration (e.g., Claude Desktop or Cursor):

```json
{
  "mcpServers": {
    "sodor-yar": {
      "command": "/path/to/sodor-yar/.venv/bin/python",
      "args": ["-m", "app.mcp.server"],
      "cwd": "/path/to/sodor-yar"
    }
  }
}
```

---

## Testing & Verification

```bash
# Fast unit test suite (no GPU required; VLM mocked)
python -m pytest -v

# Regenerate synthetic golden set cards & manifest
python -m synthetic_data.generator

# Full end-to-end GPU benchmark against local Ollama
python -m tests.benchmark_golden_set
```

---

## Project Structure

```text
sodor-yar/
├── app/
│   ├── api/main.py             # FastAPI REST gateway & Web UI serving
│   ├── core/
│   │   ├── card_renderer.py    # Synthetic Iranian vehicle card renderer
│   │   ├── messages.py         # Discrepancy code catalog
│   │   ├── normalizer.py       # Digit/glyph cleanup & 4-part plate normalization
│   │   ├── pipeline.py         # End-to-end audit & extraction orchestration
│   │   ├── preprocessor.py     # EXIF orientation & JPEG resize pipeline
│   │   ├── rule_engine.py      # 9 deterministic pre-issuance audit rules
│   │   └── vlm_extractor.py    # Model-agnostic local Ollama VLM JSON-schema client
│   ├── mcp/server.py           # MCPServer (stdio) for AI agent tool calling
│   ├── web/                    # Offline dark-themed 3-tab HTML/CSS/JS dashboard
│   ├── config.py               # Environment-backed settings
│   └── schemas.py              # Pydantic request/response & PlateParts models
├── synthetic_data/             # Synthetic golden set generator, fonts, manifest & cards
├── tests/                      # Unit tests (core, API, MCP) & live GPU benchmark
├── docker-compose.yml          # GPU-enabled Ollama container
└── requirements.txt
```