/* ============================================================
   Jarvis Control Panel — front-end logic (vanilla, no deps)
   ============================================================ */
(() => {
  "use strict";

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const api = (p, o) => fetch(p, o).then((r) => r.json());

  // ── state copy for the UI ───────────────────────────────
  const STATE_COPY = {
    idle:        { label: "Idle",         detail: "Standing by — say the wake word to begin.", eyebrow: "Assistant status" },
    listening:   { label: "Listening",    detail: "Capturing your voice…",                      eyebrow: "Recording" },
    transcribing:{ label: "Transcribing", detail: "Turning speech into text…",                  eyebrow: "Speech-to-text" },
    thinking:    { label: "Thinking",     detail: "Reasoning and calling tools…",               eyebrow: "Gemini brain" },
    speaking:    { label: "Speaking",     detail: "Replying out loud.",                          eyebrow: "Text-to-speech" },
    offline:     { label: "Offline",      detail: "The voice loop isn't reporting in right now.",eyebrow: "Assistant status" },
  };

  const state = { name: "Jarvis", startedAt: Date.now() / 1000, seen: new Set() };

  // ── header / hero rendering ─────────────────────────────
  function applyState(s, detail) {
    if (!STATE_COPY[s]) s = "idle";
    document.documentElement.dataset.state = s;
    const c = STATE_COPY[s];
    setText("hero-state", c.label);
    setText("hero-eyebrow", c.eyebrow);
    setText("hero-detail", detail || c.detail);
  }

  function setText(id, v) { const el = document.getElementById(id); if (el) el.textContent = v; }

  function renderStatus(st) {
    if (!st) return;
    state.name = st.name || state.name;
    if (st.started_at) state.startedAt = st.started_at;
    setText("wordmark", (st.name || "Jarvis").toUpperCase());
    setText("mode-label", st.activation_mode || "wakeword");
    setText("meta-model", st.model || "—");
    setText("meta-lang", (st.multilingual ? "multi · " : "") + (st.language || "en"));
    setText("meta-stt", st.stt_engine || "—");
    applyState(st.state || "idle", st.detail);
  }

  // ── uptime ticker ───────────────────────────────────────
  function fmtUptime(sec) {
    sec = Math.max(0, Math.floor(sec));
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    if (h) return `${h}h ${m}m`;
    if (m) return `${m}m ${s}s`;
    return `${s}s`;
  }
  setInterval(() => {
    const up = Date.now() / 1000 - state.startedAt;
    setText("meta-uptime", fmtUptime(up));
    setText("foot-uptime", "up " + fmtUptime(up));
  }, 1000);

  // ── history ─────────────────────────────────────────────
  const listEl = $("#history-list");

  function turnKey(t) { return (t.timestamp || "") + "|" + (t.you_said || ""); }

  function fmtTime(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return "";
    const now = new Date();
    const same = d.toDateString() === now.toDateString();
    const t = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return same ? t : d.toLocaleDateString([], { month: "short", day: "numeric" }) + " · " + t;
  }

  function turnEl(t, fresh) {
    const el = document.createElement("div");
    el.className = "turn" + (fresh ? " fresh" : "");
    el.innerHTML = `
      <div class="turn-head">
        <div class="turn-you"><span class="who">You</span><span>${esc(t.you_said)}</span></div>
        <span class="turn-time">${fmtTime(t.timestamp)}</span>
      </div>
      <div class="turn-reply"><span class="who">${esc(state.name)}</span><span>${esc(t.reply)}</span></div>`;
    return el;
  }

  function renderHistory(items) {
    listEl.innerHTML = "";
    state.seen.clear();
    if (!items.length) { $("#history-empty").hidden = false; return; }
    $("#history-empty").hidden = true;
    items.forEach((t) => { state.seen.add(turnKey(t)); listEl.appendChild(turnEl(t, false)); });
  }

  function prependTurn(t) {
    const k = turnKey(t);
    if (state.seen.has(k)) return;   // dedupe (file-watcher + direct bus)
    state.seen.add(k);
    $("#history-empty").hidden = true;
    if ($("#history-search").value.trim()) return; // don't disturb an active search
    listEl.prepend(turnEl(t, true));
  }

  async function loadHistory(q = "") {
    const data = await api("/api/history?q=" + encodeURIComponent(q));
    renderHistory(data.history || []);
  }

  let searchTimer;
  $("#history-search").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadHistory(e.target.value.trim()), 180);
  });

  // ── capabilities ────────────────────────────────────────
  const ICONS = {
    cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M1 9h3M1 15h3M20 9h3M20 15h3"/>',
    camera: '<path d="M23 19a2 2 0 01-2 2H3a2 2 0 01-2-2V8a2 2 0 012-2h4l2-3h6l2 3h4a2 2 0 012 2z"/><circle cx="12" cy="13" r="4"/>',
    globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 010 20 15 15 0 010-20z"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>',
    folder: '<path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z"/>',
    check: '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>',
    message: '<path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>',
  };

  async function loadSkills() {
    const data = await api("/api/skills");
    setText("skills-count", data.count + " skills");
    const grid = $("#skills-grid");
    grid.innerHTML = "";
    (data.groups || []).forEach((g) => {
      const card = document.createElement("div");
      card.className = "skill-card";
      card.innerHTML = `
        <div class="skill-icon"><svg class="ico" viewBox="0 0 24 24">${ICONS[g.icon] || ICONS.cpu}</svg></div>
        <h3>${esc(g.category)}</h3>
        <ul>${g.skills.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>`;
      grid.appendChild(card);
    });
  }

  // ── settings ────────────────────────────────────────────
  const form = $("#settings-form");

  function bindRange(name, out, fmt = (v) => v) {
    const inp = form.elements[name];
    const el = $("#" + out);
    if (inp && el) inp.addEventListener("input", () => (el.textContent = fmt(inp.value)));
  }
  bindRange("activation.wakeword_threshold", "thr-val");
  bindRange("llm.temperature", "temp-val");
  bindRange("tts.rate", "rate-val");

  let loadedConfig = {};
  async function loadConfig() {
    const cfg = await api("/api/config");
    loadedConfig = cfg;
    setFormFromConfig(cfg);
  }

  function setFormFromConfig(cfg) {
    const get = (sec, key, dflt) => (cfg[sec] && cfg[sec][key] !== undefined ? cfg[sec][key] : dflt);
    setVal("activation.mode", get("activation", "mode", "wakeword"));
    setVal("activation.wakeword_threshold", get("activation", "wakeword_threshold", 0.05));
    setVal("stt.engine", get("stt", "engine", "whisper"));
    setVal("stt.model_size", get("stt", "model_size", "small"));
    setVal("llm.model", get("llm", "model", ""));
    setVal("llm.temperature", get("llm", "temperature", 0.6));
    setVal("tts.rate", get("tts", "rate", 190));
    setCheck("assistant.multilingual", get("assistant", "multilingual", false));
    setCheck("safety.allow_power_control", get("safety", "allow_power_control", false));
    setCheck("safety.allow_file_delete", get("safety", "allow_file_delete", false));
    // refresh range readouts
    setText("thr-val", get("activation", "wakeword_threshold", 0.05));
    setText("temp-val", get("llm", "temperature", 0.6));
    setText("rate-val", get("tts", "rate", 190));
  }

  function setVal(name, v) { const el = form.elements[name]; if (el) el.value = v; }
  function setCheck(name, v) { const el = form.elements[name]; if (el) el.checked = !!v; }

  function collectForm() {
    return {
      assistant: { multilingual: form.elements["assistant.multilingual"].checked },
      activation: {
        mode: form.elements["activation.mode"].value,
        wakeword_threshold: parseFloat(form.elements["activation.wakeword_threshold"].value),
      },
      stt: {
        engine: form.elements["stt.engine"].value,
        model_size: form.elements["stt.model_size"].value,
      },
      llm: {
        model: form.elements["llm.model"].value,
        temperature: parseFloat(form.elements["llm.temperature"].value),
      },
      tts: { rate: parseInt(form.elements["tts.rate"].value, 10) },
      safety: {
        allow_power_control: form.elements["safety.allow_power_control"].checked,
        allow_file_delete: form.elements["safety.allow_file_delete"].checked,
      },
    };
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("#save-btn");
    btn.disabled = true; btn.textContent = "Saving…";
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(collectForm()),
      });
      const data = await res.json();
      if (res.ok && data.ok) {
        toast("success", data.message || "Settings saved.");
        loadConfig().then(refreshStatus);
      } else if (data.errors) {
        toast("error", "Invalid: " + Object.entries(data.errors).map(([k, v]) => `${k} ${v}`).join("; "));
      } else {
        toast("error", data.error || "Could not save settings.");
      }
    } catch (err) {
      toast("error", "Network error saving settings.");
    } finally {
      btn.disabled = false; btn.textContent = "Save changes";
    }
  });

  $("#reset-btn").addEventListener("click", () => { setFormFromConfig(loadedConfig); toast("info", "Reverted to saved values."); });

  // ── simulate ────────────────────────────────────────────
  $("#simulate-btn").addEventListener("click", async () => {
    try { await fetch("/api/simulate", { method: "POST" }); toast("info", "Running a demo turn…"); }
    catch { toast("error", "Could not start the demo."); }
  });

  // ── toasts ──────────────────────────────────────────────
  function toast(kind, msg) {
    const host = $("#toast-host");
    const el = document.createElement("div");
    el.className = "toast " + kind;
    el.innerHTML = `<span class="bar"></span><span class="msg">${esc(msg)}</span>`;
    host.appendChild(el);
    setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 350); }, 4200);
  }

  // ── websocket (live) ────────────────────────────────────
  let ws, reconnectTimer, missed = 0;
  function connect() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);

    ws.onopen = () => { setConn(true); missed = 0; };
    ws.onclose = () => { setConn(false); scheduleReconnect(); };
    ws.onerror = () => { try { ws.close(); } catch {} };
    ws.onmessage = (ev) => {
      let e; try { e = JSON.parse(ev.data); } catch { return; }
      if (e.type === "state") applyState(e.state, e.detail);
      else if (e.type === "history") prependTurn(e.entry);
      else if (e.type === "heartbeat") { /* liveness only */ }
    };
  }
  function scheduleReconnect() {
    clearTimeout(reconnectTimer);
    reconnectTimer = setTimeout(connect, Math.min(1000 + missed++ * 500, 5000));
  }
  function setConn(on) {
    const pill = $("#conn-pill");
    pill.classList.toggle("online", on);
    pill.classList.toggle("offline", !on);
    setText("conn-label", on ? "online" : "reconnecting…");
  }

  // ── util ────────────────────────────────────────────────
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function refreshStatus() {
    try { renderStatus(await api("/api/status")); } catch {}
  }

  // ── boot ────────────────────────────────────────────────
  (async function boot() {
    await Promise.allSettled([refreshStatus(), loadHistory(), loadSkills(), loadConfig()]);
    connect();
  })();
})();
