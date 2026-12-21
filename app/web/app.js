const PLATE_LETTERS = ["ب", "ت", "ج", "د", "س", "ص", "ط", "ع", "ق", "ک", "ل", "م", "ن", "و", "ه", "ی", "الف"];

const FA_TO_EN_USAGE = {
  "شخصی": "personal",
  "تاکسی": "taxi",
  "عمومی": "public",
  "باری": "cargo",
  "کشاورزی": "agricultural",
  "دولتی": "government",
};

const FA_TO_EN_TYPE = {
  "سواری": "sedan",
  "وانت": "pickup",
  "کامیون": "truck",
  "اتوبوس": "bus",
  "موتورسیکلت": "motorcycle",
};

const PRESETS = {
  clean: {
    plate: ["12", "ب", "345", "66"],
    type: "سواری", usage: "شخصی", brand: "پژو ۲۰۷", color: "سفید",
    year: 1401, vin: "NAZ84123456789012", engine: "12401987654", chassis: "NAZ84123456789012",
    occlude: false, blur: false,
  },
  taxi: {
    plate: ["44", "ت", "210", "11"],
    type: "سواری", usage: "تاکسی", brand: "سمند سورن", color: "زرد",
    year: 1400, vin: "NAZ91123456789034", engine: "14800112233", chassis: "NAZ91123456789034",
    occlude: false, blur: false,
  },
  public: {
    plate: ["22", "ع", "555", "77"],
    type: "سواری", usage: "عمومی", brand: "پژو ۴۰۵", color: "نقره‌ای",
    year: 1399, vin: "NAZ77123456789056", engine: "11900445566", chassis: "NAZ77123456789056",
    occlude: true, blur: false,
  },
  blur: {
    plate: ["63", "س", "901", "33"],
    type: "سواری", usage: "شخصی", brand: "کوییک", color: "سفید",
    year: 1402, vin: "NAS33123456789022", engine: "14020332211", chassis: "NAS33123456789022",
    occlude: false, blur: true,
  },
};

const state = {
  generatedBlob: null,
  generatedMeta: null,
  generatedUrl: null,
  extractFile: null,
  auditFile: null,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function plateColorClass(letter) {
  if (["ت", "ع", "ک"].includes(letter)) return "plate-yellow";
  if (letter === "الف") return "plate-red";
  return "plate-white";
}

function syncPlateWidgetColor(widgetEl, letter) {
  widgetEl.classList.remove("plate-white", "plate-yellow", "plate-red");
  widgetEl.classList.add(plateColorClass(letter));
}

function initPlateSelect(selectId, widgetId) {
  const select = $(selectId);
  const widget = $(widgetId);
  select.innerHTML = PLATE_LETTERS.map((l) => `<option value="${l}">${l}</option>`).join("");
  select.addEventListener("change", () => syncPlateWidgetColor(widget, select.value));
  syncPlateWidgetColor(widget, select.value);
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((btn) => {
    const active = btn.dataset.tab === name;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${name}`);
  });
}

async function checkHealth() {
  const pill = $("health-pill");
  const text = $("health-text");
  try {
    const res = await fetch("/health");
    const data = await res.json();
    const ok = data.status === "ok";
    pill.className = `health-pill ${ok ? "ok" : "degraded"}`;
    const model = data.ollama?.configured_model || "VLM";
    text.textContent = ok ? `GPU Ready · ${model}` : "Ollama Offline";
  } catch {
    pill.className = "health-pill degraded";
    text.textContent = "API Unreachable";
  }
}

function renderVisualPlate(plate) {
  if (!plate || (!plate.two_digits && !plate.letter && !plate.three_digits && !plate.iran_code)) {
    return `<div class="spec-item" style="margin-bottom:14px"><div class="spec-label">License Plate</div><div class="spec-value">Unreadable</div></div>`;
  }
  const colorCls = plateColorClass(plate.letter);
  return `
    <div class="plate-widget plate-display ${colorCls}">
      <div class="plate-ir"><span>IR</span></div>
      <div class="plate-cell">${escapeHtml(plate.two_digits || "—")}</div>
      <div class="plate-cell">${escapeHtml(plate.letter || "—")}</div>
      <div class="plate-cell">${escapeHtml(plate.three_digits || "—")}</div>
      <div class="plate-region">
        <span class="plate-region-label">ایران</span>
        <div class="plate-cell" style="font-size:17px">${escapeHtml(plate.iran_code || "—")}</div>
      </div>
    </div>`;
}

function formatLabel(val) {
  if (val === null || val === undefined || val === "") return "—";
  return String(val).charAt(0).toUpperCase() + String(val).slice(1);
}

function renderCardSpecs(card, timing) {
  const fields = [
    ["Vehicle Type", formatLabel(card.vehicle_type), false],
    ["Usage", formatLabel(card.usage), false],
    ["Brand & Model", card.brand_model || "—", false],
    ["Model Year", card.model_year ?? "—", false],
    ["Color", card.color || "—", false],
    ["Readability", card.is_readable ? "Legible" : "Unreadable", false],
    ["VIN", card.vin || "—", true],
    ["Engine No.", card.engine_number || "—", true],
    ["Chassis No.", card.chassis_number || "—", true],
  ];

  const items = fields.map(([label, value, mono]) => `
    <div class="spec-item">
      <div class="spec-label">${escapeHtml(label)}</div>
      <div class="spec-value ${mono ? "mono" : ""}">${escapeHtml(value)}</div>
    </div>
  `).join("");

  const timingHtml = timing ? `
    <div class="timing-bar">
      <span>Total: <strong>${(timing.total_ms / 1000).toFixed(2)}s</strong></span>
      <span>VLM GPU: <strong>${(timing.vlm_ms / 1000).toFixed(2)}s</strong></span>
      <span>Preprocess: <strong>${timing.preprocess_ms.toFixed(1)}ms</strong></span>
      ${timing.rules_ms ? `<span>Rules: <strong>${timing.rules_ms.toFixed(2)}ms</strong></span>` : ""}
    </div>` : "";

  return `${renderVisualPlate(card.plate)}<div class="spec-grid">${items}</div>${timingHtml}`;
}

function setupDropzone({ dropzoneId, inputId, placeholderId, thumbId, filenameId, submitId, stateKey }) {
  const dz = $(dropzoneId);
  const input = $(inputId);
  const placeholder = $(placeholderId);
  const thumb = $(thumbId);
  const meta = $(filenameId);
  const submitBtn = $(submitId);

  function setFile(file) {
    if (!file) return;
    state[stateKey] = file;
    const url = URL.createObjectURL(file);
    thumb.src = url;
    thumb.classList.remove("hidden");
    placeholder.classList.add("hidden");
    meta.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    meta.classList.remove("hidden");
    submitBtn.disabled = false;
  }

  dz.addEventListener("click", () => input.click());
  dz.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") input.click(); });
  input.addEventListener("change", () => setFile(input.files[0]));

  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    setFile(e.dataTransfer.files[0]);
  });

  return setFile;
}

function applyPreset(name) {
  const p = PRESETS[name];
  if (!p) return;
  $("gen-p-two").value = p.plate[0];
  $("gen-p-letter").value = p.plate[1];
  $("gen-p-three").value = p.plate[2];
  $("gen-p-iran").value = p.plate[3];
  syncPlateWidgetColor($("gen-plate-widget"), p.plate[1]);
  $("gen-type").value = p.type;
  $("gen-usage").value = p.usage;
  $("gen-brand").value = p.brand;
  $("gen-color").value = p.color;
  $("gen-year").value = p.year;
  $("gen-vin").value = p.vin;
  $("gen-engine").value = p.engine;
  $("gen-chassis").value = p.chassis;
  $("gen-occlude").checked = p.occlude;
  $("gen-blur").checked = p.blur;
}

async function handleGenerate(e) {
  e.preventDefault();
  const btn = $("gen-submit");
  const errBox = $("gen-error");
  errBox.classList.add("hidden");
  btn.disabled = true;
  btn.textContent = "Generating...";

  const payload = {
    plate: {
      two_digits: $("gen-p-two").value.trim(),
      letter: $("gen-p-letter").value,
      three_digits: $("gen-p-three").value.trim(),
      iran_code: $("gen-p-iran").value.trim(),
    },
    vehicle_type: $("gen-type").value,
    brand_model: $("gen-brand").value.trim(),
    usage: $("gen-usage").value,
    model_year: Number($("gen-year").value),
    color: $("gen-color").value.trim(),
    vin: $("gen-vin").value.trim(),
    engine_number: $("gen-engine").value.trim(),
    chassis_number: $("gen-chassis").value.trim(),
    occlude_usage: $("gen-occlude").checked,
    heavy_blur: $("gen-blur").checked,
  };

  try {
    const res = await fetch("/v1/generate-card", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to generate card." }));
      throw new Error(err.detail || "Failed to generate card.");
    }

    const blob = await res.blob();
    if (state.generatedUrl) URL.revokeObjectURL(state.generatedUrl);
    state.generatedBlob = blob;
    state.generatedMeta = payload;
    state.generatedUrl = URL.createObjectURL(blob);

    $("gen-preview-img").src = state.generatedUrl;
    $("gen-download").href = state.generatedUrl;
    $("gen-download").download = `card_${payload.plate.two_digits}_${payload.plate.three_digits}.jpg`;
    $("gen-preview-empty").classList.add("hidden");
    $("gen-preview-wrap").classList.remove("hidden");
    $("gen-badge").className = "badge badge-pass";
    $("gen-badge").textContent = "Generated";
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate Card Image";
  }
}

async function handleExtract() {
  if (!state.extractFile) return;
  const btn = $("ext-submit");
  const errBox = $("ext-error");
  errBox.classList.add("hidden");
  btn.disabled = true;

  $("ext-empty").classList.add("hidden");
  $("ext-result").classList.add("hidden");
  $("ext-loading").classList.remove("hidden");
  $("ext-status-badge").className = "badge badge-neutral";
  $("ext-status-badge").textContent = "Processing";

  const formData = new FormData();
  formData.append("image", state.extractFile);

  try {
    const res = await fetch("/v1/extract", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Extraction failed.");

    const readable = data.extracted_card.is_readable;
    $("ext-status-badge").className = `badge ${readable ? "badge-pass" : "badge-flag"}`;
    $("ext-status-badge").textContent = readable ? "Extracted" : "Low Quality";
    $("ext-result").innerHTML = renderCardSpecs(data.extracted_card, data.timing);
    $("ext-result").classList.remove("hidden");
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
    $("ext-empty").classList.remove("hidden");
    $("ext-status-badge").className = "badge badge-reject";
    $("ext-status-badge").textContent = "Error";
  } finally {
    $("ext-loading").classList.add("hidden");
    btn.disabled = false;
  }
}

const VERDICT_META = {
  PASS: {
    title: "PASS — Ready for Policy Issuance",
    desc: "All extracted vehicle card details match the applicant's declared form.",
    badgeClass: "badge-pass",
  },
  FLAG_FOR_REVIEW: {
    title: "FLAG FOR REVIEW — Manual Check Required",
    desc: "Non-critical warnings or verification items require an underwriter's review.",
    badgeClass: "badge-flag",
  },
  REJECT: {
    title: "REJECT — Critical Discrepancy Detected",
    desc: "Issuance blocked due to one or more critical mismatches between card and form.",
    badgeClass: "badge-reject",
  },
};

function renderAuditResult(data) {
  const vm = VERDICT_META[data.verdict] || VERDICT_META.FLAG_FOR_REVIEW;
  const issuesHtml = data.discrepancies.length
    ? `<div class="issues-list">${data.discrepancies.map((d) => `
        <div class="issue-card ${escapeHtml(d.severity)}">
          <div class="issue-top">
            <span class="issue-code">${escapeHtml(d.code)}</span>
            <span class="badge ${d.severity === "CRITICAL" ? "badge-reject" : "badge-flag"}">${escapeHtml(d.severity)}</span>
          </div>
          <div class="issue-msg">${escapeHtml(d.message)}</div>
          <div class="issue-compare">
            <span class="compare-pill"><strong>Field:</strong> ${escapeHtml(d.field)}</span>
            ${d.card_value ? `<span class="compare-pill"><strong>Card:</strong> ${escapeHtml(d.card_value)}</span>` : ""}
            ${d.declared_value ? `<span class="compare-pill"><strong>Declared:</strong> ${escapeHtml(d.declared_value)}</span>` : ""}
          </div>
        </div>
      `).join("")}</div>`
    : `<div class="empty-state" style="margin-bottom:16px;padding:16px">No discrepancies detected across all 9 pre-issuance rules.</div>`;

  return `
    <div class="verdict-banner ${escapeHtml(data.verdict)}">
      <div class="verdict-title">${vm.title}</div>
      <div class="verdict-desc">${vm.desc}</div>
    </div>
    ${issuesHtml}
    <h2 style="margin-top:8px">Extracted Card Summary</h2>
    ${renderCardSpecs(data.extracted_card, data.timing)}
  `;
}

async function handleAudit(e) {
  e.preventDefault();
  if (!state.auditFile) return;

  const btn = $("aud-submit");
  const errBox = $("aud-error");
  errBox.classList.add("hidden");
  btn.disabled = true;

  $("aud-empty").classList.add("hidden");
  $("aud-result").classList.add("hidden");
  $("aud-loading").classList.remove("hidden");
  $("aud-status-badge").className = "badge badge-neutral";
  $("aud-status-badge").textContent = "Auditing";

  const formData = new FormData();
  formData.append("image", state.auditFile);
  formData.append("declared_plate_two_digits", $("aud-p-two").value.trim());
  formData.append("declared_plate_letter", $("aud-p-letter").value);
  formData.append("declared_plate_three_digits", $("aud-p-three").value.trim());
  formData.append("declared_plate_iran_code", $("aud-p-iran").value.trim());
  formData.append("declared_vehicle_type", $("aud-type").value);
  formData.append("declared_usage", $("aud-usage").value);
  formData.append("declared_model_year", $("aud-year").value);
  formData.append("declared_discount_years", $("aud-disc-years").value);
  formData.append("declared_discount_percent", $("aud-disc-pct").value);
  formData.append("has_previous_policy_transfer", $("aud-transfer").checked ? "true" : "false");

  try {
    const res = await fetch("/v1/audit", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Audit failed.");

    const vm = VERDICT_META[data.verdict] || VERDICT_META.FLAG_FOR_REVIEW;
    $("aud-status-badge").className = `badge ${vm.badgeClass}`;
    $("aud-status-badge").textContent = data.verdict.replaceAll("_", " ");
    $("aud-result").innerHTML = renderAuditResult(data);
    $("aud-result").classList.remove("hidden");
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
    $("aud-empty").classList.remove("hidden");
    $("aud-status-badge").className = "badge badge-reject";
    $("aud-status-badge").textContent = "Error";
  } finally {
    $("aud-loading").classList.add("hidden");
    btn.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initPlateSelect("gen-p-letter", "gen-plate-widget");
  initPlateSelect("aud-p-letter", "aud-plate-widget");

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll(".chip[data-preset]").forEach((chip) => {
    chip.addEventListener("click", () => applyPreset(chip.dataset.preset));
  });

  const setExtractFile = setupDropzone({
    dropzoneId: "ext-dropzone", inputId: "ext-file", placeholderId: "ext-drop-placeholder",
    thumbId: "ext-thumb", filenameId: "ext-filename", submitId: "ext-submit", stateKey: "extractFile",
  });
  const setAuditFile = setupDropzone({
    dropzoneId: "aud-dropzone", inputId: "aud-file", placeholderId: "aud-drop-placeholder",
    thumbId: "aud-thumb", filenameId: "aud-filename", submitId: "aud-submit", stateKey: "auditFile",
  });

  $("gen-form").addEventListener("submit", handleGenerate);
  $("ext-submit").addEventListener("click", handleExtract);
  $("aud-form").addEventListener("submit", handleAudit);

  // Auto-sync standard 5% per year discount while keeping percent editable for mismatch testing
  $("aud-disc-years").addEventListener("input", (e) => {
    const years = Math.max(0, Number(e.target.value) || 0);
    $("aud-disc-pct").value = Math.min(70, years * 5);
  });

  $("gen-to-extract").addEventListener("click", () => {
    if (!state.generatedBlob) return;
    const file = new File([state.generatedBlob], "generated_card.jpg", { type: "image/jpeg" });
    setExtractFile(file);
    switchTab("extract");
  });

  $("gen-to-audit").addEventListener("click", () => {
    if (!state.generatedBlob || !state.generatedMeta) return;
    const file = new File([state.generatedBlob], "generated_card.jpg", { type: "image/jpeg" });
    setAuditFile(file);
    const m = state.generatedMeta;
    $("aud-p-two").value = m.plate.two_digits;
    $("aud-p-letter").value = m.plate.letter;
    $("aud-p-three").value = m.plate.three_digits;
    $("aud-p-iran").value = m.plate.iran_code;
    syncPlateWidgetColor($("aud-plate-widget"), m.plate.letter);
    $("aud-type").value = FA_TO_EN_TYPE[m.vehicle_type] || "sedan";
    $("aud-usage").value = FA_TO_EN_USAGE[m.usage] || "personal";
    $("aud-year").value = m.model_year;
    switchTab("audit");
  });

  checkHealth();
});
