// EASY-CHATGPT frontend — vanilla JS. The browser owns the conversation: `convo` is the
// messages list re-sent to the server (and from there to the LLM) on every turn.
"use strict";

const $ = (id) => document.getElementById(id);
const convo = [];      // [{role, content}] — the context window, kept client-side
const usageRows = [];    // one usage record per call, for the context view
let pendingImage = null; // data: URI of an attached image, sent with the next message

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
  // Shorten base64 images so the JSON stays readable; everything else is shown as sent.
  const json = JSON.stringify(payload, (k, v) =>
    typeof v === "string" && v.startsWith("data:") && v.length > 120
      ? `${v.slice(0, 60)}… [${v.length.toLocaleString()} chars of base64]` : v, 2);
  $("request").textContent = json;
  $("reqsize").textContent = `· ${payload.messages.length} messages · ${JSON.stringify(payload).length.toLocaleString()} bytes`;
}

function recordUsage(usage, finish) {
  if (!usage) return;
  usageRows.push({ ...usage, finish });
  const tr = document.createElement("tr");
  tr.innerHTML = `<td>${usageRows.length}</td><td>${usage.prompt_tokens}</td>` +
    `<td>${usage.completion_tokens}</td><td>${usage.total_tokens}</td><td>${finish ?? ""}</td>`;
  document.querySelector("#usage tbody").appendChild(tr);
  // Bar chart of prompt tokens: watch the input climb as the convo is re-sent each turn.
  const max = Math.max(...usageRows.map((r) => r.prompt_tokens));
  $("bars").innerHTML = usageRows.map((r) =>
    `<div style="height:${Math.max(4, (r.prompt_tokens / max) * 100)}%" title="call ${usageRows.indexOf(r) + 1}: ${r.prompt_tokens} prompt tokens"><span>${r.prompt_tokens}</span></div>`).join("");
}

// ---------- calling the server ----------
async function sendBaseline(body, bubble) {
  const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
  showRequest(data.request);
  if (data.reasoning) setThinking(bubble.el, data.reasoning);
  bubble.body.innerHTML = md(data.content);
  recordUsage(data.usage, data.finish_reason);
  addMeta(bubble.el, data);
  return data.content;
}

async function sendStreaming(body, bubble) {
  const r = await fetch("/api/chat/stream", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`);
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "", content = "", reasoning = "", usage = null, done = null;
  bubble.body.classList.add("cursor");
  for (;;) {
    const { value, done: eof } = await reader.read();
    if (eof) break;
    buf += value;
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {        // one SSE event per blank-line-terminated block
      const block = buf.slice(0, i); buf = buf.slice(i + 2);
      const event = /^event: (.*)$/m.exec(block)?.[1];
      const raw = /^data: (.*)$/m.exec(block)?.[1];
      if (!event || raw === undefined) continue;
      const data = JSON.parse(raw);
      if (event === "request") showRequest(data);
      else if (event === "reasoning") { reasoning += data; setThinking(bubble.el, reasoning); }
      else if (event === "delta") { content += data; bubble.body.innerHTML = md(content); }
      else if (event === "usage") usage = data;
      else if (event === "done") done = data;
      else if (event === "error") throw new Error(data);
      scrollDown();
    }
  }
  bubble.body.classList.remove("cursor");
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
  const body = { messages: convo, temperature: parseFloat($("temp").value) || 0 };
  $("send").disabled = true;
  try {
    const answer = $("stream").checked ? await sendStreaming(body, bubble) : await sendBaseline(body, bubble);
    convo.push({ role: "assistant", content: answer });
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
  reader.readAsDataURL(f); // -> "data:image/png;base64,...", the format the API expects inline
});
$("unattach").addEventListener("click", clearImage);

// ---------- wiring ----------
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
$("reset").addEventListener("click", () => {
  convo.length = 0; usageRows.length = 0;
  $("messages").innerHTML = ""; document.querySelector("#usage tbody").innerHTML = "";
  $("bars").innerHTML = ""; $("request").textContent = "(nothing sent yet)"; $("reqsize").textContent = "";
  clearImage();
});

fetch("/api/config").then((r) => r.json()).then((c) => {
  $("model").textContent = c.model;
  $("model").title = `${c.endpoint}\nsystem: ${c.system_prompt}`;
}).catch(() => { $("model").textContent = "server unreachable"; });
