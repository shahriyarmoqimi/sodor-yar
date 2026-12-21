# Sodor-Yar

**Offline-First Motor Insurance Pre-Issuance Audit Sidecar**

Sodor-Yar cross-references Iranian vehicle registration card images against applicant-declared policy forms before policy issuance. It strictly separates **perception** (local `Qwen2.5-VL` via Ollama with JSON-schema constrained decoding) from **decision-making** (a deterministic 9-rule Python engine) so every `PASS`, `FLAG_FOR_REVIEW`, or `REJECT` verdict is auditable, reproducible, and runs 100% on-premises with zero external API calls.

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
[Vehicle Card Image]                                         [Applicant Policy Form]
  1. Preprocessor (EXIF fix, max 840px JPEG)                   4-part PlateParts +
  2. VLM Extractor (local Ollama qwen2.5vl:7b)                 Usage, Year, Type,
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

* **100% Offline & On-Premises:** Runs locally via Ollama (`qwen2.5vl:7b`) with no PII leaving the insurer's network.
* **Structured 4-Part Iranian License Plate Model:** Enforces `[2 digits] [plate letter] [3 digits] [Iran region code]` consistently across VLM extraction, normalization, REST API, MCP tools, and the visual plate widget.
* **9 Deterministic Pre-Issuance Rules:**
  1. **Readability Gate (`UNREADABLE_IMAGE`):** Flags heavily blurred/glared images instead of guessing.
  2. **License Plate Match (`ERR_PLATE_MISMATCH`, `UNREADABLE_PLATE`, `ERR_DECLARED_PLATE_FORMAT`):** Exact 4-part comparison.
  3. **Direct Usage Mismatch (`ERR_USAGE_MISMATCH`):** Compares printed card usage against declared usage.
  4. **Restricted Plate Category Fallback (`ERR_PLATE_USAGE_CONFLICT`):** Catches restricted taxi, public, agricultural, and government plate categories declared as personal — even when the printed usage field is occluded.
  5. **Vehicle Class Conflict (`ERR_VEHICLE_CLASS_CONFLICT`):** Sedan vs. pickup/truck/bus/motorcycle.
  6. **Model Year Mismatch (`ERR_YEAR_MISMATCH`):** Compares 4-digit Jalali production year.
  7. **Discount Years vs. Vehicle Age (`ERR_DISCOUNT_EXCEEDS_AGE` / `ERR_DISCOUNT_TRANSFER_VERIFY`):** Rejects impossible no-claim years or routes claimed policy transfers to Human-in-the-Loop (`FLAG_FOR_REVIEW`).
  8. **Discount Schedule Check (`ERR_DISCOUNT_PERCENT_TABLE`):** Enforces 5% per year capped at 70%.
  9. **VIN Format Validation (`ERR_VIN_FORMAT`):** Checks standard 17-character alphanumeric VIN excluding `I`, `O`, `Q`.
* **Dark-Themed 3-Tab Web Workspace (`/`):**
  * **Card Generator:** Renders realistic synthetic Iranian vehicle cards (with presets, usage occlusion, and blur toggles) and sends them directly to Extract or Audit.
  * **Extract:** Drag-and-drop card OCR rendered as a visual Iranian plate and structured vehicle profile.
  * **Audit:** Side-by-side image upload and applicant form with live color-coded verdicts and field-level discrepancy cards.
* **Dual Integration Surface:** REST API (`FastAPI`) for enterprise backends and `MCPServer` (`stdio`) for AI agent workflows.

---

## Golden Set Benchmark Results

Evaluated end-to-end (`python -m tests.benchmark_golden_set`) on an **NVIDIA RTX 5060 (8 GB VRAM)** running `qwen2.5vl:7b` at **100% GPU** (`5.3 GB` VRAM, warm model):

| Case ID | Expected Verdict | Actual Verdict | VLM (ms) | Total (ms) | Status |
| :--- | :--- | :--- | ---: | ---: | :---: |
| `CASE_01_CLEAN` | `PASS` | `PASS` | 3367.6 | 3381.9 | PASS |
| `CASE_02_TAXI_USAGE` | `REJECT` | `REJECT` | 3431.2 | 3445.5 | PASS |
| `CASE_03_HIDDEN_PUBLIC` | `REJECT` | `REJECT` | 3395.7 | 3410.0 | PASS |
| `CASE_04_IMPOSSIBLE_DISCOUNT` | `REJECT` | `REJECT` | 4947.2 | 4962.4 | PASS |
| `CASE_05_TRANSFER_HITL` | `FLAG_FOR_REVIEW` | `FLAG_FOR_REVIEW` | 4831.5 | 4846.6 | PASS |
| `CASE_06_PLATE_AND_CLASS` | `REJECT` | `REJECT` | 4734.1 | 4747.4 | PASS |
| `CASE_07_BLURRY_CARD` | `FLAG_FOR_REVIEW` | `FLAG_FOR_REVIEW` | 3425.3 | 3439.4 | PASS |

* **End-to-End Accuracy:** **7/7 (100.0%)** matching both final verdict and exact expected discrepancy codes.
* **Latency (Warm):** Average **4.03s** (median **3.43s**); preprocessing + 9-rule engine take **~14ms**.

---

## Quick Start

### 1. Start Local Ollama (GPU)

```bash
docker compose up -d
docker exec sodor_yar_ollama ollama pull qwen2.5vl:7b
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
  -F "image=@synthetic_data/cards/CASE_02_TAXI_USAGE.jpg" \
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
form.Add(new ByteArrayContent(cardImageBytes), "image", "card.jpg");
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
* `extract_vehicle_card(image_path)`
* `audit_pre_issuance(image_path, declared_plate_two_digits, ...)`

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
│   │   └── vlm_extractor.py    # Local Ollama Qwen2.5-VL JSON-schema client
│   ├── mcp/server.py           # MCPServer (stdio) for AI agent tool calling
│   ├── web/                    # Offline dark-themed 3-tab HTML/CSS/JS dashboard
│   ├── config.py               # Environment-backed settings
│   └── schemas.py              # Pydantic request/response & PlateParts models
├── synthetic_data/             # Synthetic golden set generator, fonts, manifest & cards
├── tests/                      # Unit tests (core, API, MCP) & live GPU benchmark
├── docker-compose.yml          # GPU-enabled Ollama container
└── requirements.txt
```