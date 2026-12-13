const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = (v) => String(v ?? "—").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const PROMPT_FILE = "structured-prompt.json";
const CLINICAL_FILE = "prostate-biopsy-decision-clinical-data.json";
const DOCUMENTS = { get_mri_report: "MRI report", get_psa_trend: "PSA history", get_previous_notes: "previous notes",
  get_lab_results: "lab results", get_family_history: "family history" };
const VARIABLES = { age: "Age", psa: "PSA", psad: "PSA density", vol: "Prostate volume", pirads: "PI-RADS", dre: "DRE",
  bx: "Prior biopsy", fh: "Family history", cspca: "csPCa risk", comorbidity: "Comorbidity" };
const LEVEL = { not_used: 0, noted: 1, important: 2, decisive: 3 };
const FILE_ICON = `<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>`;

let attached = null;   // { prompt, clinical, names } once both files of one case are read
let session = 0;       // bumped when the thread changes, so a stale poll stops
const expanded = new Set();
const firstSeen = new Map();
let last = { events: [], phase: "starting" };   // the latest status, to redraw the steps on a toggle

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let message = `${response.status}`;
    try {
      const body = await response.json();
      message = Array.isArray(body.detail)
        ? body.detail.map((d) => d.msg.replace(/^Value error, /, "")).join("; ") : body.detail;
    } catch { /* not JSON: keep the status code */ }
    throw new Error(message);
  }
  return response.json();
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const shortId = (id) => id.replace(/^PT-/, "").slice(-6);

function facts(r) {
  const prior = r.bx === "None" ? "no prior biopsy" : r.bx ? `prior biopsy ${String(r.bx).toLowerCase()}` : null;
  return [r.age && `${r.age} y`, r.psa != null && `PSA ${r.psa}`, r.pirads && `PI-RADS ${r.pirads}`, prior]
    .filter(Boolean).join(" · ");
}

/* Attaching */

async function filesFromDrop(items) {
  const files = [];
  const walk = async (entry) => {
    if (entry.isFile) files.push(await new Promise((ok, fail) => entry.file(ok, fail)));
    else if (entry.isDirectory) {
      const reader = entry.createReader();
      for (;;) {
        const batch = await new Promise((ok, fail) => reader.readEntries(ok, fail));
        if (!batch.length) break;
        for (const child of batch) await walk(child);
      }
    }
  };
  for (const entry of [...items].map((i) => i.webkitGetAsEntry?.()).filter(Boolean)) await walk(entry);
  return files;
}

// Only the two agent-input files are taken from what is attached; answer files in a case folder are ignored.
async function attach(files) {
  const prompts = files.filter((f) => f.name === PROMPT_FILE);
  const clinicals = files.filter((f) => f.name === CLINICAL_FILE);
  try {
    if (prompts.length > 1 || clinicals.length > 1) throw new Error("That is more than one case. Attach one case at a time.");
    if (!prompts.length || !clinicals.length) {
      throw new Error(`A case needs both ${PROMPT_FILE} and ${CLINICAL_FILE}.`);
    }
    const read = async (f) => { try { return JSON.parse(await f.text()); } catch { throw new Error(`${f.name} is not valid JSON.`); } };
    const [prompt, clinical] = await Promise.all([read(prompts[0]), read(clinicals[0])]);
    attached = { prompt, clinical, names: [PROMPT_FILE, CLINICAL_FILE] };
    showAttached();
  } catch (e) {
    attached = null;
    showAttached(e.message);
  }
}

function showAttached(error) {
  const box = $("#attached");
  box.hidden = !attached && !error;
  box.innerHTML = error ? `<span class="chip error">${esc(error)}</span>`
    : attached ? `<span class="chip">${FILE_ICON} Case <b>${esc(shortId(attached.prompt.case_id || "?"))}</b>
        · ${esc(facts(attached.prompt))}<button type="button" id="detach" aria-label="Remove">×</button></span>` : "";
  $("#send").disabled = !attached;
  $("#prompt").textContent = attached ? "Ready. Send to run the agent." : "Attach a patient case: drop a folder or files here";
}

/* Thread */

function startThread(record) {
  session += 1;
  expanded.clear();
  firstSeen.clear();
  $("#welcome")?.remove();
  $("#thread").innerHTML = `
    <div class="msg user"><div class="bubble">
      <div class="file">${FILE_ICON}<span>Case <span class="id">${esc(shortId(record.case_id))}</span></span></div>
      <div class="facts">${esc(facts(record))}</div></div></div>
    <div class="msg agent"><div class="agent-name">CHIMERA agent</div><ul class="steps" id="steps"></ul><div id="answer"></div></div>`;
  return session;
}

function stepList(events) {
  const byId = new Map(), list = [];
  for (const e of events) {
    if (e.type === "tool_start" || e.type === "model_start") {
      const s = { id: e.id, kind: e.type === "tool_start" ? "tool" : "model", tool: e.tool, args: e.args || {}, t0: e.t, done: false };
      byId.set(e.id, s);
      list.push(s);
      if (!firstSeen.has(e.id)) firstSeen.set(e.id, Date.now());
    } else {
      const s = byId.get(e.id);
      if (s) Object.assign(s, { done: true, t1: e.t, preview: e.preview, error: e.error });
    }
  }
  return list;
}

function stepText(s, modelIndex) {
  if (s.kind === "model") {
    if (!s.done) return modelIndex === 0 ? "Reading the case" : "Thinking";
    return `${modelIndex === 0 ? "Read the case" : "Thought"} for ${Math.max(1, Math.round(s.t1 - s.t0))} s`;
  }
  if (s.tool === "search_guidelines") {
    return `${s.done ? "Searched" : "Searching"} the EAU guidelines for “${esc(s.args.query)}”`;
  }
  const doc = DOCUMENTS[s.tool] || s.tool;
  return `${s.done ? "Opened" : "Opening"} the ${esc(doc)}`;
}

function renderSteps(events, phase) {
  last = { events, phase };
  const list = stepList(events);
  let models = 0;
  const rows = list.map((s, i) => {
    const index = s.kind === "model" ? models++ : -1;
    const state = s.error ? "error" : s.done ? "done" : "active";
    const running = !s.done && firstSeen.has(s.id) ? `${Math.round((Date.now() - firstSeen.get(s.id)) / 1000)} s` : "";
    const peek = s.preview ? `<button type="button" class="peek" data-step="${i}">${expanded.has(i) ? "hide" : "show"}</button>` : "";
    return `<li class="step ${state}"><div class="line"><span class="mark"></span><span>${stepText(s, index)}</span>${peek}
      <span class="time">${running}</span></div>${expanded.has(i) && s.preview ? `<pre>${esc(s.preview)}</pre>` : ""}</li>`;
  });
  const waiting = { starting: "Starting the agent",
    connecting: "Waking the model server. After a pause it loads the model first, which takes two to three minutes",
    reasoning: list.length ? "Working" : "Starting the agent" }[phase];
  if (waiting && !list.some((s) => !s.done)) rows.push(`<li class="step active"><div class="line"><span class="mark"></span><span>${waiting}</span></div></li>`);
  $("#steps").innerHTML = rows.join("");
}

function failure(status) {
  const log = status.log || "";
  const known = [
    [/port=11434/.test(log) && /Connection refused/.test(log), "The model server is not reachable",
      "Nothing answers at localhost:11434. Start the forwarder to the Modal server (webapp/README.md) and try again."],
    [/Embedding service failed to start/.test(log), "The guideline search could not start",
      "The EmbeddingGemma weights are missing. Download them as webapp/README.md describes and try again."],
  ].find(([hit]) => hit);
  const last = log.trim().split("\n").filter((l) => /^\w*(Error|Exception)\b/.test(l)).pop();
  const [title, text] = known ? known.slice(1) : ["The run stopped with an error", last || status.error];
  return `<div class="failure"><b>${esc(title)}</b>${esc(text)}
    ${log ? `<details><summary>Technical details</summary><pre>${esc(status.error)}\n\n${esc(log)}</pre></details>` : ""}</div>`;
}

async function follow(run, caseId, mine) {
  for (;;) {
    const status = await api(`/api/live/${run}/${caseId}`);
    if (mine !== session) return;
    renderSteps(status.events, status.phase);
    scrollDown();
    if (status.phase === "failed") { $("#answer").innerHTML = failure(status); break; }
    if (status.phase === "done") {
      const detail = await api(`/api/runs/${run}/cases/${caseId}`);
      if (mine !== session) return;
      $("#answer").innerHTML = answer(detail);
      bindAnswer($("#answer"), detail);
      break;
    }
    await sleep(1000);
  }
  scrollDown();
  loadHistory(run);
}

function scrollDown() {
  const t = $("#thread");
  if (t.scrollHeight - t.scrollTop - t.clientHeight < 160) t.scrollTop = t.scrollHeight;
}

/* Answer */

function sourceLabel(e) {
  if (e.kind === "prompt") return "Record";
  if (e.kind === "guideline") return e.page != null ? `EAU p. ${e.page}` : "EAU";
  const doc = DOCUMENTS[e.tool] || e.tool;
  return doc.charAt(0).toUpperCase() + doc.slice(1);
}

function sourceText(e) {
  const c = e.content;
  if (typeof c === "string") return c;
  if (Array.isArray(c)) return c.map((item) => item && typeof item === "object"
    ? ("val" in item && "date" in item ? `${item.date}   ${item.val}${item.name ? " " + item.name : " ng/mL"}`
      : item.text ? `${item.date ?? ""} · ${item.author ?? ""}\n${item.text}` : JSON.stringify(item))
    : String(item)).join("\n");
  return JSON.stringify(c, null, 1);
}

function answer(d) {
  const t = d.trace, dec = t.decision, out = d.output;
  const evidence = Object.fromEntries(t.evidence.map((e) => [e.id, e]));
  const yes = dec.biopsy_decision;
  const problems = [
    ...t.checks.missing_citations.map((x) => `Reason ${x.claim + 1} cites sources that do not exist: ${x.ids.join(", ")}`),
    ...t.checks.unsupported_numbers.map((x) => `Reason ${x.claim + 1} has numbers not found in its sources: ${x.numbers.join(", ")}`),
    ...t.checks.ungrounded_weights.map((v) => `${VARIABLES[v] || v} is weighted without its source being opened`),
  ];
  const basis = t.gate ? `Decided by the EAU rule: <b>${esc(t.gate.rule)}</b>.` : "No rule applies, so the model decided.";
  const ref = d.reference;
  const refBlock = ref ? (() => {
    const agrees = ref.decision === (yes ? "yes" : "no");
    const who = ref.source === "clinician" ? "The urologist" : "The pseudo-label (a frontier model, not a clinician)";
    return `<div class="reference">${who} decided <b>${ref.decision === "yes" ? "biopsy" : "no biopsy"}</b>.
      <span class="agree ${agrees ? "" : "no"}">${agrees ? "The agent agrees." : "The agent differs."}</span>
      ${ref.free_text ? `<q>${esc(ref.free_text)}</q>` : ""}</div>`;
  })() : "";
  return `<div class="answer">
    <p class="verdict ${yes ? "yes" : "no"}">${yes ? "Biopsy recommended" : "No biopsy for now"}</p>
    <p class="basis">${basis} Confidence: <b>${esc(dec.confidence)}</b>.</p>
    <ol class="claims">${dec.claims.map((c, i) => `<li>${esc(c.text)}${c.evidence.map((id) =>
      `<button type="button" class="cite" data-claim="${i}" data-id="${esc(id)}" aria-expanded="false">${esc(evidence[id] ? sourceLabel(evidence[id]) : id)}</button>`).join("")}
      <div class="quote" data-claim="${i}"></div></li>`).join("")}</ol>
    <div class="checks ${problems.length ? "bad" : ""}">${problems.length
      ? `Checks found problems:<ul>${problems.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>`
      : "✓ Every reason cites a document the agent opened, and every number in it appears there."}</div>
    ${refBlock}
    <details class="more"><summary>Challenge submission (Task 1 form)</summary>
      <table class="weights">${Object.entries(out.variable_weights).map(([v, w]) => `<tr><td>${esc(VARIABLES[v] || v)}</td>
        <td><span class="level">${[1, 2, 3].map((k) => `<i class="${(LEVEL[w] ?? 0) >= k ? "on" : ""}"></i>`).join("")}</span></td>
        <td>${esc(w.replace("_", " "))}</td></tr>`).join("")}</table>
      <pre>${esc(out.free_text)}</pre>
    </details></div>`;
}

function bindAnswer(root, d) {
  const evidence = Object.fromEntries(d.trace.evidence.map((e) => [e.id, e]));
  $$(".cite", root).forEach((button) => button.addEventListener("click", () => {
    const box = $(`.quote[data-claim="${button.dataset.claim}"]`, root);
    const open = button.getAttribute("aria-expanded") === "true";
    $$(`.cite[data-claim="${button.dataset.claim}"]`, root).forEach((b) => b.setAttribute("aria-expanded", "false"));
    if (open) { box.innerHTML = ""; return; }
    const e = evidence[button.dataset.id];
    button.setAttribute("aria-expanded", "true");
    const where = e.kind === "guideline" ? `EAU guidelines${e.page != null ? `, page ${e.page}` : ""}${e.section ? ` · ${e.section}` : ""}`
      : sourceLabel(e);
    box.innerHTML = `<blockquote class="source"><cite>${esc(where)}</cite><div class="source-text">${esc(sourceText(e))}</div></blockquote>`;
  }));
}

/* Starting and reopening */

async function run(start, record) {
  const mine = startThread(record);
  $("#send").disabled = true;
  renderSteps([], "starting");
  try {
    const job = await start();
    attached = null;
    showAttached();
    await follow(job.run, job.case_id, mine);
  } catch (e) {
    if (mine === session) $("#answer").innerHTML = `<div class="failure"><b>Could not start</b>${esc(e.message)}</div>`;
    $("#steps").innerHTML = "";
    $("#send").disabled = !attached;
  }
}

async function reopen(run, caseId) {
  const detail = await api(`/api/runs/${run}/cases/${caseId}`);
  const mine = startThread({ case_id: caseId, ...detail.card });
  await follow(run, caseId, mine);
}

async function loadHistory(current) {
  const runs = await api("/api/live");
  $("#history").innerHTML = runs.map((r) => `<li><button type="button" data-run="${esc(r.run)}" data-case="${esc(r.case_id)}"
    class="${r.run === current ? "current" : ""}"><span class="dot ${r.decision}"></span><span class="id">${esc(shortId(r.case_id))}</span></button></li>`).join("");
}

async function loadExamples() {
  const box = $("#examples");
  if (!box) return;
  const cases = await api("/api/examples");
  box.innerHTML = cases.map((c) => `<button type="button" class="example" data-case="${esc(c.case_id)}">
    <b>PI-RADS ${esc(c.pirads)}, ${c.bx === "None" ? "no prior biopsy" : `prior biopsy ${esc(String(c.bx).toLowerCase())}`}</b>
    <span>${esc(facts(c))} · case ${esc(shortId(c.case_id))}</span></button>`).join("");
  box.addEventListener("click", (e) => {
    const b = e.target.closest(".example");
    if (!b) return;
    const record = cases.find((c) => c.case_id === b.dataset.case);
    run(() => api(`/api/live/example/${record.case_id}`, { method: "POST" }), record);
  });
}

function newChat() {
  location.reload();
}

/* Wiring */

$("#attach").addEventListener("click", () => $("#files").click());
$("#attach-folder").addEventListener("click", () => $("#folder").click());
$("#files").addEventListener("change", (e) => { attach([...e.target.files]); e.target.value = ""; });
$("#folder").addEventListener("change", (e) => { attach([...e.target.files]); e.target.value = ""; });
$("#attached").addEventListener("click", (e) => { if (e.target.closest("#detach")) { attached = null; showAttached(); } });
$("#composer").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!attached) return;
  const { prompt, clinical } = attached;
  run(() => api("/api/live", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt, clinical }) }), prompt);
});
$("#thread").addEventListener("click", (e) => {
  const b = e.target.closest(".peek");
  if (!b) return;
  const i = Number(b.dataset.step);
  expanded.has(i) ? expanded.delete(i) : expanded.add(i);
  renderSteps(last.events, last.phase);
});
$("#history").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (b) { $$("#history button").forEach((x) => x.classList.toggle("current", x === b)); reopen(b.dataset.run, b.dataset.case); }
});
$("#new-chat").addEventListener("click", newChat);

const drop = $("#drop-target");
let depth = 0;
drop.addEventListener("dragenter", (e) => { e.preventDefault(); depth += 1; $("#drop-hint").hidden = false; });
drop.addEventListener("dragleave", () => { depth -= 1; if (depth <= 0) { depth = 0; $("#drop-hint").hidden = true; } });
drop.addEventListener("dragover", (e) => e.preventDefault());
drop.addEventListener("drop", async (e) => {
  e.preventDefault();
  depth = 0;
  $("#drop-hint").hidden = true;
  attach(await filesFromDrop(e.dataTransfer.items));
});

loadExamples();
loadHistory();
