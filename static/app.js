/* ── NL Compiler — app.js ─────────────────────────────────────────────────── */

const STAGES = [
  { key: "intent",   label: "intent",   endpoint: "/pipeline/intent",   body: (input, _)      => ({ input }) },
  { key: "design",   label: "design",   endpoint: "/pipeline/design",   body: (_, runId)      => ({ run_id: runId }) },
  { key: "schema",   label: "schema",   endpoint: "/pipeline/schema",   body: (_, runId)      => ({ run_id: runId }) },
  { key: "validate", label: "validate", endpoint: "/pipeline/validate", body: (_, runId)      => ({ run_id: runId }) },
  { key: "repair",   label: "repair",   endpoint: "/pipeline/repair",   body: (_, runId)      => ({ run_id: runId }) },
  { key: "simulate", label: "simulate", endpoint: "/pipeline/simulate", body: (_, runId)      => ({ run_id: runId }) },
];

// ── State ─────────────────────────────────────────────────────────────────────
let state = { running: false, runId: null, completed: 0 };

// ── DOM refs ──────────────────────────────────────────────────────────────────
const $ = (id) => document.getElementById(id);
const runBtn       = $("run-btn");
const resetBtn     = $("reset-btn");
const nlInput      = $("nl-input");
const statusBadge  = $("status-badge");
const runIdDisplay = $("run-id-display");
const summaryBar   = $("summary-bar");

// ── JSON Syntax Highlight ─────────────────────────────────────────────────────
function highlight(json) {
  return JSON.stringify(json, null, 2)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, (match) => {
      if (/^"/.test(match)) {
        return /:$/.test(match)
          ? `<span class="j-key">${match}</span>`
          : `<span class="j-str">${match}</span>`;
      }
      if (/true|false/.test(match)) return `<span class="j-bool">${match}</span>`;
      if (/null/.test(match))       return `<span class="j-null">${match}</span>`;
      return `<span class="j-num">${match}</span>`;
    });
}

// ── Track helpers ─────────────────────────────────────────────────────────────
function setTrackStage(key, status) {          // status: active | done | error
  const el = document.querySelector(`.track-stage[data-stage="${key}"]`);
  if (!el) return;
  el.classList.remove("active", "done", "error");
  if (status) el.classList.add(status);

  // Fill connector to the left of this stage when done
  if (status === "done") {
    const allStages = [...document.querySelectorAll(".track-stage")];
    const idx = allStages.indexOf(el);
    if (idx > 0) {
      const connectors = document.querySelectorAll(".track-connector");
      if (connectors[idx - 1]) connectors[idx - 1].classList.add("done");
    }
  }
}

// ── Card helpers ──────────────────────────────────────────────────────────────
function setCardActive(key) {
  const card = $(`card-${key}`);
  card.classList.remove("done", "error");
  card.classList.add("active");
  $(`loading-${key}`).classList.add("visible");
  $(`output-${key}`).classList.remove("visible");
}

function setCardDone(key, data, statusText, statusClass) {
  const card    = $(`card-${key}`);
  const loading = $(`loading-${key}`);
  const output  = $(`output-${key}`);
  const status  = $(`status-${key}`);

  loading.classList.remove("visible");
  output.innerHTML = highlight(data);
  output.classList.add("visible");
  card.classList.remove("active");
  card.classList.add("done");
  status.textContent = statusText;
  status.className = `card-status ${statusClass}`;
}

function setCardError(key, message) {
  const card    = $(`card-${key}`);
  const loading = $(`loading-${key}`);
  const output  = $(`output-${key}`);
  const status  = $(`status-${key}`);

  loading.classList.remove("visible");
  output.innerHTML = highlight({ error: message });
  output.classList.add("visible");
  card.classList.remove("active");
  card.classList.add("error");
  status.textContent = "ERROR";
  status.className = "card-status fail";
}

// ── Global status ─────────────────────────────────────────────────────────────
function setBadge(text, cls) {
  statusBadge.textContent = text;
  statusBadge.className = `badge ${cls}`;
}

// ── API call ──────────────────────────────────────────────────────────────────
async function callStage(stage, userInput) {
  const body = stage.body(userInput, state.runId);

  const res = await fetch(stage.endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// ── Extract run_id from intent response ───────────────────────────────────────
function extractRunId(data) {
  return data?.run_id || data?.intent?.run_id || null;
}

// ── Derive display status from response ──────────────────────────────────────
function deriveStatus(key, data) {
  if (key === "validate") {
    const valid = data?.result?.valid ?? data?.valid;
    return valid === false
      ? { text: "ISSUES FOUND", cls: "warn" }
      : { text: "PASSED",       cls: "ok" };
  }
  if (key === "repair") {
    const repaired = data?.repaired;
    return repaired
      ? { text: "PATCHED", cls: "warn" }
      : { text: "CLEAN",   cls: "ok" };
  }
  if (key === "simulate") {
    const s = data?.simulations?.summary || data?.summary;
    return s
      ? { text: `${s.success}/${s.total} OK`, cls: s.failed ? "warn" : "ok" }
      : { text: "DONE", cls: "ok" };
  }
  return { text: "DONE", cls: "ok" };
}

// ── Update summary bar ────────────────────────────────────────────────────────
function updateSummary(results) {
  $("sum-stages").textContent = `${state.completed} / 6`;

  const vRes = results.validate;
  if (vRes) {
    const valid = vRes?.result?.valid ?? vRes?.valid;
    $("sum-valid").textContent = valid ? "✓ PASSED" : "⚠ ISSUES";
    $("sum-valid").style.color = valid ? "var(--success)" : "var(--warning)";
  }

  const sRes = results.simulate;
  if (sRes) {
    const s = sRes?.simulations?.summary || sRes?.summary;
    if (s) {
      $("sum-scenarios").textContent = `${s.success} / ${s.total}`;
      $("sum-scenarios").style.color = s.failed ? "var(--warning)" : "var(--success)";
    }
  }

  const rRes = results.repair;
  if (rRes !== undefined) {
    const repaired = rRes?.repaired;
    $("sum-repaired").textContent = repaired ? "YES" : "NO";
    $("sum-repaired").style.color = repaired ? "var(--warning)" : "var(--success)";
  }
}

// ── Main pipeline runner ──────────────────────────────────────────────────────
async function runPipeline() {
  const userInput = nlInput.value.trim();
  if (!userInput) { nlInput.focus(); return; }

  state = { running: true, runId: null, completed: 0 };
  runBtn.disabled = true;
  setBadge("RUNNING", "running");
  summaryBar.classList.remove("visible");

  const results = {};

  for (const stage of STAGES) {
    setTrackStage(stage.key, "active");
    setCardActive(stage.key);

    try {
      const data = await callStage(stage, userInput);
      results[stage.key] = data;

      // Capture run_id from stage 1
      if (stage.key === "intent" && !state.runId) {
        state.runId = extractRunId(data);
        if (state.runId) {
          runIdDisplay.textContent = `run_id: ${state.runId}`;
        }
      }

      const { text, cls } = deriveStatus(stage.key, data);
      setCardDone(stage.key, data, text, cls);
      setTrackStage(stage.key, "done");
      state.completed++;
      updateSummary(results);

    } catch (err) {
      setCardError(stage.key, err.message);
      setTrackStage(stage.key, "error");
      setBadge("ERROR", "error");
      runBtn.disabled = false;
      state.running = false;
      return;
    }
  }

  setBadge("COMPLETE", "done");
  summaryBar.classList.add("visible");
  runBtn.disabled = false;
  state.running = false;
}

// ── Reset ─────────────────────────────────────────────────────────────────────
function resetAll() {
  if (state.running) return;
  state = { running: false, runId: null, completed: 0 };

  setBadge("IDLE", "");
  runIdDisplay.textContent = "run_id: —";
  summaryBar.classList.remove("visible");

  STAGES.forEach(({ key }) => {
    const card    = $(`card-${key}`);
    const loading = $(`loading-${key}`);
    const output  = $(`output-${key}`);
    const status  = $(`status-${key}`);

    card.classList.remove("active", "done", "error");
    loading.classList.remove("visible");
    output.classList.remove("visible");
    output.innerHTML = "";
    status.textContent = "—";
    status.className = "card-status";
    setTrackStage(key, null);
  });

  document.querySelectorAll(".track-connector").forEach(c => c.classList.remove("done"));

  ["sum-stages","sum-valid","sum-scenarios","sum-repaired"].forEach(id => {
    $(id).textContent = id === "sum-stages" ? "0 / 6" : "—";
    $(id).style.color = "";
  });
}

// ── Event listeners ───────────────────────────────────────────────────────────
runBtn.addEventListener("click", runPipeline);
resetBtn.addEventListener("click", resetAll);
nlInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runPipeline();
});