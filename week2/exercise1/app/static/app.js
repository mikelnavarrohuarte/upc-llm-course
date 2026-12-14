// EASY-ASSISTANT frontend — vanilla JS.
// The browser owns the conversation as BARE turns (what the user typed and saw). The server adds
// the system prompt and fills the template with the whole document on every call, then discards it.
"use strict";

const $ = (id) => document.getElementById(id);
const convo = [];        // [{role, content}] — bare turns, re-sent every call
const usageRows = [];    // one usage record per call
let pendingImage = null; // data: URI of an attached image, sent with the next message
let assistants = [];     // [{id, name, filename, document_chars, ...}] (no document text)

// ---------- rendering ----------
const md = (text) => DOMPurify.sanitize(marked.parse(text || ""));

function addBubble(role, { text = "", image = null } = {}) {
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  if (image) {
    const img = document.createElement("img");
    img.src = image;
    el.appendChild(img);
  }
  const body = document.createElement("div");
  if (role === "assistant") body.innerHTML = md(text);
  else body.textContent = text;
  el.appendChild(body);
  $("messages").appendChild(el);
  scrollDown();
  return { el, body };
}

function scrollDown() { $("messages").scrollTop = $("messages").scrollHeight; }

function setThinking(el, text) {
  let d = el.querySelector("details.thinking");
  if (!d) {
    d = document.createElement("details");
    d.className = "thinking";
    d.innerHTML = "<summary>thinking…</summary><div></div>";
    el.prepend(d);
  }
  d.querySelector("div").textContent = text;
}

function addMeta(el, info) {
  const m = document.createElement("div");
  m.className = "meta";
  const u = info.usage;
  m.textContent = [info.model, u && `${u.prompt_tokens} in / ${u.completion_tokens} out`,
    info.finish_reason && `finish: ${info.finish_reason}`].filter(Boolean).join(" · ");
  el.appendChild(m);
}

// ---------- context view ----------
function showRequest(payload) {
  const json = JSON.stringify(payload, (k, v) =>
    typeof v === "string" && v.startsWith("data:") && v.length > 120
      ? `${v.slice(0, 60)}… [${v.length.toLocaleString()} chars of base64]` : v, 2);
  $("request").textContent = json;
  $("reqsize").textContent = `· ${payload.messages.length} messages · ${JSON.stringify(payload).length.toLocaleString()} bytes`;
}

function showRag(rag) {
  if (!rag) {
    $("filled").textContent = "(no assistant selected — plain chat, nothing injected)";
    $("filled-size").textContent = "";
    return;
  }
  $("filled").textContent = rag.filled_prompt;
  $("filled-size").textContent = `· ${rag.filled_prompt.length.toLocaleString()} chars, of which ` +
    `${rag.document_chars.toLocaleString()} are ${rag.filename}`;
}

function recordUsage(usage, finish) {
  if (!usage) return;
  usageRows.push({ ...usage, finish });
  const tr = document.createElement("tr");
  tr.innerHTML = `<td>${usageRows.length}</td><td>${usage.prompt_tokens}</td>` +
    `<td>${usage.completion_tokens}</td><td>${usage.total_tokens}</td><td>${finish ?? ""}</td>`;
  document.querySelector("#usage tbody").appendChild(tr);
  const max = Math.max(...usageRows.map((r) => r.prompt_tokens));
  $("bars").innerHTML = usageRows.map((r, i) =>
    `<div style="height:${Math.max(4, (r.prompt_tokens / max) * 100)}%" title="call ${i + 1}: ${r.prompt_tokens} prompt tokens"><span>${r.prompt_tokens}</span></div>`).join("");
}

function clearContextView() {
  usageRows.length = 0;
  document.querySelector("#usage tbody").innerHTML = "";
  $("bars").innerHTML = "";
  $("request").textContent = "(nothing sent yet)"; $("reqsize").textContent = "";
  $("filled").textContent = "(nothing sent yet)"; $("filled-size").textContent = "";
}

// ---------- assistants ----------
async function loadAssistants(selectId = $("assistant").value) {
  assistants = await (await fetch("/api/assistants")).json();
  const sel = $("assistant");
  sel.innerHTML = '<option value="">— none (plain chat) —</option>' + assistants.map((a) =>
    `<option value="${a.id}">${escapeHtml(a.name)} · ${escapeHtml(a.filename)}</option>`).join("");
  sel.value = assistants.some((a) => a.id === selectId) ? selectId : "";
  await showAssistant();
}

async function showAssistant() {
  const id = $("assistant").value;
  $("delete-assistant").disabled = !id;
  if (!id) { $("assistant-info").hidden = true; return; }
  const a = await (await fetch(`/api/assistants/${id}`)).json();
  $("ai-name").textContent = a.name;
  $("ai-doc").textContent = `${a.filename} — ${a.document_chars.toLocaleString()} characters, sent in full every turn`;
  $("ai-system").textContent = a.system_prompt;
  $("ai-template").textContent = a.prompt_template;
  $("assistant-info").hidden = false;
}

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

$("assistant").addEventListener("change", () => { resetChat(); showAssistant(); });

$("new-assistant").addEventListener("click", () => {
  $("form-error").hidden = true;
  $("dlg").showModal();
});
$("cancel").addEventListener("click", () => $("dlg").close());

$("assistant-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  const el = f.elements; // NOT f.name: on a <form>, .name is the form's own name attribute
  const file = el.doc.files[0];
  const showError = (msg) => { $("form-error").textContent = msg; $("form-error").hidden = false; };
  if (!file) return showError("Choose a document file.");
  const body = {
    name: el.name.value.trim(),
    system_prompt: el.system_prompt.value,
    prompt_template: el.prompt_template.value,
    filename: file.name,
    document: await file.text(), // read as UTF-8 text in the browser, sent as JSON
  };
  const r = await fetch("/api/assistants", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => ({}));
    const detail = Array.isArray(err.detail) ? err.detail.map((d) => d.msg).join("; ") : err.detail;
    return showError(detail || `HTTP ${r.status}`);
  }
  const created = await r.json();
  $("dlg").close();
  f.reset();
  resetChat();
  await loadAssistants(created.id);
});

$("delete-assistant").addEventListener("click", async () => {
  const id = $("assistant").value;
  const a = assistants.find((x) => x.id === id);
  if (!a || !confirm(`Delete assistant "${a.name}"?`)) return;
  await fetch(`/api/assistants/${id}`, { method: "DELETE" });
  resetChat();
  await loadAssistants("");
});

// ---------- calling the server ----------
async function sendBaseline(body, bubble) {
  const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
  showRequest(data.request);
  showRag(data.rag);
  if (data.reasoning) setThinking(bubble.el, data.reasoning);
  bubble.body.innerHTML = md(data.content);
  recordUsage(data.usage, data.finish_reason);
  addMeta(bubble.el, data);
  return data.content;
}

async function sendStreaming(body, bubble) {
  const r = await fetch("/api/chat/stream", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok || !r.body) {
    const err = await r.json().catch(() => ({}));
    throw new Error(typeof err.detail === "string" ? err.detail : `HTTP ${r.status}`);
  }
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "", content = "", reasoning = "", usage = null, done = null;
  bubble.body.classList.add("cursor");
  try {
    for (;;) {
      const { value, done: eof } = await reader.read();
      if (eof) break;
      buf += value;
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {      // one SSE event per blank-line-terminated block
        const block = buf.slice(0, i); buf = buf.slice(i + 2);
        const event = /^event: (.*)$/m.exec(block)?.[1];
        const raw = /^data: (.*)$/m.exec(block)?.[1];
        if (!event || raw === undefined) continue;
        const data = JSON.parse(raw);
        if (event === "request") showRequest(data);
        else if (event === "rag") showRag(data);
        else if (event === "reasoning") { reasoning += data; setThinking(bubble.el, reasoning); }
        else if (event === "delta") { content += data; bubble.body.innerHTML = md(content); }
        else if (event === "usage") usage = data;
        else if (event === "done") done = data;
        else if (event === "error") throw new Error(data);
        scrollDown();
      }
    }
  } finally {
    bubble.body.classList.remove("cursor");
  }
  recordUsage(usage, done?.finish_reason);
  addMeta(bubble.el, { ...done, usage });
  return content;
}

async function send(text) {
  const content = pendingImage
    ? [{ type: "text", text }, { type: "image_url", image_url: { url: pendingImage } }]
    : text;
  addBubble("user", { text, image: pendingImage });
  convo.push({ role: "user", content });
  clearImage();

  const bubble = addBubble("assistant");
  const body = {
    assistant_id: $("assistant").value || null,
    messages: convo,
    temperature: parseFloat($("temp").value) || 0,
  };
  $("send").disabled = true;
  try {
    const answer = $("stream").checked ? await sendStreaming(body, bubble) : await sendBaseline(body, bubble);
    convo.push({ role: "assistant", content: answer }); // bare answer only — the document is not kept
  } catch (e) {
    bubble.el.remove();
    convo.pop(); // drop the failed user turn so the context stays consistent
    addBubble("error", { text: `⚠️ ${e.message}` });
  } finally {
    $("send").disabled = false;
    $("input").focus();
  }
}

// ---------- image attachment (vision) ----------
function clearImage() { pendingImage = null; $("preview").hidden = true; $("file").value = ""; }

$("file").addEventListener("change", () => {
  const f = $("file").files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => { pendingImage = reader.result; $("preview").querySelector("img").src = pendingImage; $("preview").hidden = false; };
  reader.readAsDataURL(f);
});
$("unattach").addEventListener("click", clearImage);

// ---------- wiring ----------
function resetChat() {
  convo.length = 0;
  $("messages").innerHTML = "";
  clearContextView();
  clearImage();
}

$("composer").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("input").value.trim();
  if (!text || $("send").disabled) return;
  $("input").value = "";
  send(text);
});
$("input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("composer").requestSubmit(); }
});
$("reset").addEventListener("click", resetChat);

fetch("/api/config").then((r) => r.json()).then((c) => {
  $("model").textContent = c.model;
  $("model").title = c.endpoint;
}).catch(() => { $("model").textContent = "server unreachable"; });
loadAssistants("");
