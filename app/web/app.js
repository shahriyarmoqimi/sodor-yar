const PLATE_LETTERS = ["ب", "ت", "ج", "د", "س", "ص", "ط", "ع", "ق", "ک", "ل", "م", "ن", "و", "ه", "ی", "الف"];

const FA_TO_EN_TYPE = {
  "سواری-هاچ بک": "sedan",
  "هاچ بک": "sedan",
  "سواری": "sedan",
  "وانت": "pickup",
  "کامیون": "truck",
  "اتوبوس": "bus",
  "موتورسیکلت": "motorcycle",
};

const PLATE_LETTER_TO_USAGE = {
  "ت": "taxi",
  "ع": "public",
  "ک": "agricultural",
  "الف": "government",
};

const PRESETS = {
  clean: {
    plate: ["12", "ب", "345", "66"],
    type: "سواری-هاچ بک", system: "پژو", tip: "206TU3", year: 1401,
    capacity: "جمعا ۵ نفر", fuel: "بنزین", color: "سفید روغنی",
    vin: "NAAP03EE4HJ505980", engine: "165A0135456", chassis: "NAAP03EE4HJ505980",
    cabin: "-", serial: "61069180246", blurFront: false, blurBack: false,
  },
  taxi: {
    plate: ["44", "ت", "210", "11"],
    type: "سواری", system: "ایران خودرو", tip: "SAMAND SOREN", year: 1400,
    capacity: "جمعا ۵ نفر", fuel: "دوگانه سوز", color: "زرد",
    vin: "NAZ91123456789034", engine: "14800112233", chassis: "NAZ91123456789034",
    cabin: "-", serial: "61069180247", blurFront: false, blurBack: false,
  },
  public: {
    plate: ["22", "ع", "555", "77"],
    type: "سواری", system: "پژو", tip: "405GLX", year: 1399,
    capacity: "جمعا ۵ نفر", fuel: "بنزین", color: "نقره‌ای",
    vin: "NAZ77123456789056", engine: "11900445566", chassis: "NAZ77123456789056",
    cabin: "-", serial: "61069180248", blurFront: false, blurBack: false,
  },
  mismatch: {
    plate: ["75", "ج", "894", "77"],
    type: "سواری-هاچ بک", system: "پژو", tip: "206TU3", year: 1400,
    capacity: "جمعا ۵ نفر", fuel: "بنزین", color: "سفید روغنی",
    vin: "NAAP03EE4HJ505980", engine: "165A0135456", chassis: "NAS99999999999999",
    cabin: "-", serial: "61069180251", blurFront: false, blurBack: false,
  },
  blur: {
    plate: ["63", "س", "901", "33"],
    type: "سواری-هاچ بک", system: "سایپا", tip: "QUICK-R", year: 1402,
    capacity: "جمعا ۵ نفر", fuel: "بنزین", color: "سفید",
    vin: "NAS33123456789022", engine: "14020332211", chassis: "NAS33123456789022",
    cabin: "-", serial: "61069180250", blurFront: true, blurBack: true,
  },
};

const state = {
  generatedFrontBlob: null,
  generatedBackBlob: null,
  generatedMeta: null,
  generatedFrontUrl: null,
  generatedBackUrl: null,
  extractFrontFile: null,
  extractBackFile: null,
  auditFrontFile: null,
  auditBackFile: null,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function base64ToBlob(b64, mimeType = "image/jpeg") {
  const byteChars = atob(b64);
  const bytes = new Uint8Array(byteChars.length);
  for (let i = 0; i < byteChars.length; i++) {
    bytes[i] = byteChars.charCodeAt(i);
  }
  return new Blob([bytes], { type: mimeType });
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
  const frontOk = card.front_readable !== false;
  const backOk = card.back_readable !== false;
  const readabilityText = `Front: ${frontOk ? "Legible" : "Unreadable"} · Back: ${backOk ? "Legible" : "Unreadable"}`;
  const fields = [
    ["Vehicle Type", formatLabel(card.vehicle_type), false],
    ["System", card.system || "—", false],
    ["Tip", card.tip || "—", true],
    ["Model Year", card.model_year ?? "—", false],
    ["Capacity", card.capacity || "—", false],
    ["Fuel", card.fuel || "—", false],
    ["Color", card.color || "—", false],
    ["Readability", readabilityText, false],
    ["VIN (Front)", card.vin || "—", true],
    ["Chassis No. (Back)", card.chassis_number || "—", true],
    ["Engine No.", card.engine_number || "—", true],
    ["Cabin No.", card.cabin_number || "—", true],
    ["Serial No.", card.serial_number || "—", true],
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

function setupDropzone({ dropzoneId, inputId, placeholderId, thumbId, filenameId, stateKey, onChange }) {
  const dz = $(dropzoneId);
  const input = $(inputId);
  const placeholder = $(placeholderId);
  const thumb = $(thumbId);
  const meta = $(filenameId);

  function setFile(file) {
    if (!file) return;
    if (thumb.dataset.objUrl) URL.revokeObjectURL(thumb.dataset.objUrl);
    state[stateKey] = file;
    const url = URL.createObjectURL(file);
    thumb.dataset.objUrl = url;
    thumb.src = url;
    thumb.classList.remove("hidden");
    placeholder.classList.add("hidden");
    meta.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    meta.classList.remove("hidden");
    if (onChange) onChange();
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
  $("gen-system").value = p.system;
  $("gen-tip").value = p.tip;
  $("gen-color").value = p.color;
  $("gen-year").value = p.year;
  $("gen-capacity").value = p.capacity;
  $("gen-fuel").value = p.fuel;
  $("gen-cabin").value = p.cabin;
  $("gen-vin").value = p.vin;
  $("gen-engine").value = p.engine;
  $("gen-chassis").value = p.chassis;
  $("gen-serial").value = p.serial;
  $("gen-blur-front").checked = p.blurFront;
  $("gen-blur-back").checked = p.blurBack;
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
    system: $("gen-system").value.trim(),
    tip: $("gen-tip").value.trim(),
    model_year: Number($("gen-year").value),
    capacity: $("gen-capacity").value.trim(),
    fuel: $("gen-fuel").value.trim(),
    color: $("gen-color").value.trim(),
    vin: $("gen-vin").value.trim(),
    engine_number: $("gen-engine").value.trim(),
    chassis_number: $("gen-chassis").value.trim(),
    cabin_number: $("gen-cabin").value.trim(),
    serial_number: $("gen-serial").value.trim(),
    heavy_blur_front: $("gen-blur-front").checked,
    heavy_blur_back: $("gen-blur-back").checked,
  };

  try {
    const res = await fetch("/v1/generate-card", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "Failed to generate card pair." }));
      throw new Error(err.detail || "Failed to generate card pair.");
    }

    const data = await res.json();
    const mime = data.mime_type || "image/jpeg";
    const frontBlob = base64ToBlob(data.front_image_base64, mime);
    const backBlob = base64ToBlob(data.back_image_base64, mime);

    if (state.generatedFrontUrl) URL.revokeObjectURL(state.generatedFrontUrl);
    if (state.generatedBackUrl) URL.revokeObjectURL(state.generatedBackUrl);

    state.generatedFrontBlob = frontBlob;
    state.generatedBackBlob = backBlob;
    state.generatedMeta = payload;
    state.generatedFrontUrl = URL.createObjectURL(frontBlob);
    state.generatedBackUrl = URL.createObjectURL(backBlob);

    $("gen-preview-front").src = state.generatedFrontUrl;
    $("gen-preview-back").src = state.generatedBackUrl;
    const baseName = `card_${payload.plate.two_digits}_${payload.plate.three_digits}`;
    $("gen-download-front").href = state.generatedFrontUrl;
    $("gen-download-front").download = `${baseName}_front.jpg`;
    $("gen-download-back").href = state.generatedBackUrl;
    $("gen-download-back").download = `${baseName}_back.jpg`;
    $("gen-preview-empty").classList.add("hidden");
    $("gen-preview-wrap").classList.remove("hidden");
    $("gen-badge").className = "badge badge-pass";
    $("gen-badge").textContent = "Generated";
  } catch (err) {
    errBox.textContent = err.message;
    errBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate Card Pair";
  }
}

async function handleExtract() {
  if (!state.extractFrontFile || !state.extractBackFile) return;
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
  formData.append("front_image", state.extractFrontFile);
  formData.append("back_image", state.extractBackFile);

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
    btn.disabled = !(state.extractFrontFile && state.extractBackFile);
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
  if (!state.auditFrontFile || !state.auditBackFile) return;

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
  formData.append("front_image", state.auditFrontFile);
  formData.append("back_image", state.auditBackFile);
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
    btn.disabled = !(state.auditFrontFile && state.auditBackFile);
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

  const syncExtractButtons = () => {
    const ready = Boolean(state.extractFrontFile && state.extractBackFile);
    $("ext-submit").disabled = !ready;
    $("ext-swap").disabled = !ready;
  };
  const syncAuditButtons = () => {
    const ready = Boolean(state.auditFrontFile && state.auditBackFile);
    $("aud-submit").disabled = !ready;
    $("aud-swap").disabled = !ready;
  };

  const setExtractFrontFile = setupDropzone({
    dropzoneId: "ext-front-dropzone", inputId: "ext-front-file", placeholderId: "ext-front-placeholder",
    thumbId: "ext-front-thumb", filenameId: "ext-front-filename", stateKey: "extractFrontFile", onChange: syncExtractButtons,
  });
  const setExtractBackFile = setupDropzone({
    dropzoneId: "ext-back-dropzone", inputId: "ext-back-file", placeholderId: "ext-back-placeholder",
    thumbId: "ext-back-thumb", filenameId: "ext-back-filename", stateKey: "extractBackFile", onChange: syncExtractButtons,
  });
  const setAuditFrontFile = setupDropzone({
    dropzoneId: "aud-front-dropzone", inputId: "aud-front-file", placeholderId: "aud-front-placeholder",
    thumbId: "aud-front-thumb", filenameId: "aud-front-filename", stateKey: "auditFrontFile", onChange: syncAuditButtons,
  });
  const setAuditBackFile = setupDropzone({
    dropzoneId: "aud-back-dropzone", inputId: "aud-back-file", placeholderId: "aud-back-placeholder",
    thumbId: "aud-back-thumb", filenameId: "aud-back-filename", stateKey: "auditBackFile", onChange: syncAuditButtons,
  });

  $("ext-swap").addEventListener("click", () => {
    if (!state.extractFrontFile || !state.extractBackFile) return;
    const prevFront = state.extractFrontFile;
    const prevBack = state.extractBackFile;
    setExtractFrontFile(prevBack);
    setExtractBackFile(prevFront);
  });

  $("aud-swap").addEventListener("click", () => {
    if (!state.auditFrontFile || !state.auditBackFile) return;
    const prevFront = state.auditFrontFile;
    const prevBack = state.auditBackFile;
    setAuditFrontFile(prevBack);
    setAuditBackFile(prevFront);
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
    if (!state.generatedFrontBlob || !state.generatedBackBlob) return;
    setExtractFrontFile(new File([state.generatedFrontBlob], "generated_front.jpg", { type: "image/jpeg" }));
    setExtractBackFile(new File([state.generatedBackBlob], "generated_back.jpg", { type: "image/jpeg" }));
    switchTab("extract");
  });

  $("gen-to-audit").addEventListener("click", () => {
    if (!state.generatedFrontBlob || !state.generatedBackBlob || !state.generatedMeta) return;
    setAuditFrontFile(new File([state.generatedFrontBlob], "generated_front.jpg", { type: "image/jpeg" }));
    setAuditBackFile(new File([state.generatedBackBlob], "generated_back.jpg", { type: "image/jpeg" }));
    const m = state.generatedMeta;
    $("aud-p-two").value = m.plate.two_digits;
    $("aud-p-letter").value = m.plate.letter;
    $("aud-p-three").value = m.plate.three_digits;
    $("aud-p-iran").value = m.plate.iran_code;
    syncPlateWidgetColor($("aud-plate-widget"), m.plate.letter);
    $("aud-type").value = FA_TO_EN_TYPE[m.vehicle_type] || "sedan";
    $("aud-usage").value = PLATE_LETTER_TO_USAGE[m.plate.letter] || "personal";
    $("aud-year").value = m.model_year;
    switchTab("audit");
  });

  checkHealth();
});
