const $ = (id) => document.getElementById(id);
const state = { running: true };

function formatTime(value) {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleTimeString([], { hour12: false });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c]));
}

async function jsonFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return response.json();
}

async function loadStatus() {
  const data = await jsonFetch("/api/status");
  state.running = data.running;
  $("connectionBadge").textContent = data.running ? "FIELD LIVE" : "FIELD STOPPED";
  $("connectionBadge").className = `badge ${data.running ? "badge-ok" : "badge-warn"}`;
  $("runtimeState").textContent = data.running ? "RUNNING" : "STOPPED";
  $("sourceName").textContent = data.source;
  $("detectorName").textContent = `detector ${data.detector}`;
  $("activeCount").textContent = data.counts.active_entities;
  $("entityCount").textContent = data.counts.entities;
  $("eventCount").textContent = data.counts.events;
  $("frameCount").textContent = data.frames_processed;
  $("engineButton").textContent = data.running ? "STOP FIELD" : "START FIELD";
}

async function loadEvents() {
  const events = await jsonFetch("/api/events?limit=60");
  const target = $("timeline");
  if (!events.length) { target.innerHTML = '<div class="empty">No transitions recorded.</div>'; return; }
  target.innerHTML = events.map((event) => `
    <div class="timeline-item">
      <div class="timeline-time">${formatTime(event.timestamp)}</div>
      <div class="timeline-dot ${escapeHtml(event.event_type)}"></div>
      <div class="timeline-summary">${escapeHtml(event.summary)}<div class="entity-id">${escapeHtml(event.entity_id || "system")} · confidence ${Number(event.confidence).toFixed(2)}</div></div>
      <div class="timeline-type">${escapeHtml(event.event_type)}</div>
    </div>`).join("");
}

async function loadEntities() {
  const entities = await jsonFetch("/api/entities?limit=60");
  const target = $("entities");
  if (!entities.length) { target.innerHTML = '<div class="empty">No persistent entities yet.</div>'; return; }
  target.innerHTML = entities.map((entity) => `
    <div class="entity-row" data-id="${escapeHtml(entity.id)}">
      <div><div class="entity-title">${escapeHtml(entity.label)}</div><div class="entity-id">${escapeHtml(entity.id)}</div></div>
      <div class="entity-meta"><span class="status-${escapeHtml(entity.status)}">${escapeHtml(entity.status).toUpperCase()}</span><br>${escapeHtml(entity.zone || "unassigned")} · ${Number(entity.confidence).toFixed(2)}</div>
    </div>`).join("");
  target.querySelectorAll(".entity-row").forEach((row) => row.addEventListener("click", () => openEntity(row.dataset.id)));
}

async function openEntity(id) {
  const data = await jsonFetch(`/api/entities/${encodeURIComponent(id)}`);
  const e = data.entity;
  $("dialogContent").innerHTML = `
    <span class="eyebrow">ENTITY MEMORY</span>
    <h2>${escapeHtml(e.label)}</h2>
    <p class="entity-id">${escapeHtml(e.id)}</p>
    <p>Status: <strong>${escapeHtml(e.status)}</strong> · Zone: <strong>${escapeHtml(e.zone || "unassigned")}</strong> · Confidence: <strong>${Number(e.confidence).toFixed(2)}</strong></p>
    <p>First seen: ${escapeHtml(new Date(e.first_seen).toLocaleString())}<br>Last seen: ${escapeHtml(new Date(e.last_seen).toLocaleString())}</p>
    <div class="dialog-history">${data.history.length ? data.history.map(h => `<div>${formatTime(h.timestamp)} — ${escapeHtml(h.summary)}</div>`).join("") : "<div>No transitions retained.</div>"}</div>`;
  $("entityDialog").showModal();
}

async function refreshAll() {
  try {
    await Promise.all([loadStatus(), loadEvents(), loadEntities()]);
  } catch (error) {
    $("connectionBadge").textContent = "OFFLINE";
    $("connectionBadge").className = "badge badge-error";
    console.error(error);
  }
}

$("queryForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = $("queryInput").value.trim();
  if (!question) return;
  $("queryAnswer").textContent = "Querying retained state…";
  try {
    const data = await jsonFetch("/api/query", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) });
    $("queryAnswer").textContent = `${data.answer}\n\nconfidence ${Number(data.confidence).toFixed(2)} · evidence ${data.evidence.length}`;
    $("queryAnswer").classList.remove("muted");
  } catch (error) { $("queryAnswer").textContent = `Query failed: ${error.message}`; }
});

$("engineButton").addEventListener("click", async () => {
  await jsonFetch(state.running ? "/api/engine/stop" : "/api/engine/start", { method: "POST" });
  setTimeout(refreshAll, 300);
});
$("refreshEvents").addEventListener("click", refreshAll);
$("dialogClose").addEventListener("click", () => $("entityDialog").close());

function connectWebSocket() {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${protocol}://${location.host}/api/ws`);
  socket.onmessage = (event) => {
    const payload = JSON.parse(event.data);
    if (payload.type === "transition") refreshAll();
  };
  socket.onclose = () => setTimeout(connectWebSocket, 2000);
}

refreshAll();
connectWebSocket();
setInterval(loadStatus, 3000);
