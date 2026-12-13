const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = (v) => String(v ?? "—").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MODELS = { "gemma4:e2b-it-q8_0": "Gemma 4 E2B", "gemma4:e4b-it-q8_0": "Gemma 4 E4B", "medgemma2:e4b-q8_0": "MedGemma 2 E4B" };
const SYSTEMS = { agent_v1: "agent v1", agent_v2: "agent v2", agent_v3: "agent v3",
  agent_v3_model_decides: "agent v3, model decides", agent_v3_model_rates: "agent v3, model rates",
  agent_v3_agent_fetches: "agent v3, agent fetches" };
const DOCUMENTS = { get_mri_report: "MRI report", get_psa_trend: "PSA history", get_previous_notes: "Previous notes",
  get_lab_results: "Lab results", get_family_history: "Family history" };
const VARIABLES = { age: "Age", psa: "PSA", psad: "PSA density", vol: "Prostate volume", pirads: "PI-RADS", dre: "DRE",
  bx: "Prior biopsy", fh: "Family history", cspca: "csPCa risk", comorbidity: "Comorbidity" };
const LEVEL = { not_used: 0, noted: 1, important: 2, decisive: 3 };

// Made-up referrals for the demo. Live runs send the case to the model server, so they never use challenge data.
const EXAMPLES = [
  { title: "PI-RADS 4, no prior biopsy", age: 63, family_history: "Yes", medhx: "Hypertension", meds: "amlodipine",
    pirads: "4", vol: 38, dre: "Normal", bx: "None", cspca: 41, months: 1,
    psa: [["Mar", 2024, 4.1], ["Oct", 2024, 5.0], ["Jun", 2025, 6.3]],
    mri_report: "Multiparametric MRI of the prostate, 3 T, without endorectal coil.\nProstate volume 38 mL.\n" +
      "Left peripheral zone, mid gland, posterolateral: 12 mm lenticular lesion, homogeneously hypointense on T2, " +
      "markedly restricted on DWI (ADC about 750), focal early enhancement. PI-RADS 4.\n" +
      "Transition zone: benign hyperplastic nodules. No extraprostatic extension. Seminal vesicles normal. " +
      "No enlarged pelvic lymph nodes.\nConclusion: PI-RADS 4 lesion in the left peripheral zone.",
    previous_note: "GP referral. PSA rising over 15 months, asymptomatic, no urinary symptoms. Father diagnosed with " +
      "prostate cancer at 68. Patient wishes to discuss further investigation." },
  { title: "PI-RADS 2, stable PSA after a negative biopsy", age: 69, family_history: "No",
    medhx: "Benign prostatic hyperplasia", meds: "tamsulosin", pirads: "2", vol: 72, dre: "Normal", bx: "Negative",
    cspca: 9, months: 2, psa: [["Feb", 2024, 6.8], ["Sep", 2024, 6.5], ["May", 2025, 7.0]],
    mri_report: "Multiparametric MRI of the prostate, 3 T.\nProstate volume 72 mL, enlarged transition zone with " +
      "multiple well-circumscribed encapsulated nodules, typical of BPH.\nPeripheral zone: mild diffuse T2 " +
      "hypointensity without a focal lesion, no restricted diffusion. PI-RADS 2.\nNo extraprostatic extension, " +
      "seminal vesicles and lymph nodes normal.\nConclusion: no lesion suspicious for clinically significant cancer.",
    previous_note: "Urology follow-up. 12-core systematic biopsy in 2022 was benign. Lower urinary tract symptoms " +
      "improved on tamsulosin. PSA stable over the last year." },
  { title: "PI-RADS 3, high PSA density", age: 66, family_history: "Unknown", medhx: "Not reported", meds: "None",
    pirads: "3", vol: 32, dre: "Normal", bx: "None", cspca: 22, months: 1,
    psa: [["Jan", 2025, 6.2], ["Nov", 2025, 7.6]],
    mri_report: "Multiparametric MRI of the prostate, 3 T.\nProstate volume 32 mL.\nRight peripheral zone, apex: " +
      "8 mm area of moderate, ill-defined T2 hypointensity, moderately restricted on DWI, no focal early " +
      "enhancement. PI-RADS 3.\nTransition zone unremarkable. No extraprostatic extension. Seminal vesicles " +
      "normal. No lymphadenopathy.\nConclusion: equivocal PI-RADS 3 finding at the right apex.",
    previous_note: "Referred after two raised PSA values. No family history recorded. Patient anxious about " +
      "cancer, would accept a biopsy if recommended." },
];

let recorded = { run: null, cases: [], current: null };
let ticking = null;

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let message = `${response.status}`;
    try {
      const body = await response.json();
      message = Array.isArray(body.detail)
        ? body.detail.map((d) => `${d.loc.slice(1).join(" ")}: ${d.msg.replace(/^Value error, /, "")}`).join("; ")
        : body.detail;
    } catch { /* not JSON: keep the status code */ }
    throw new Error(message);
  }
  return response.json();
}

/* Views */

function showView() {
  const view = location.hash === "#recorded" ? "recorded" : "new";
  $("#view-new").hidden = view !== "new";
  $("#view-recorded").hidden = view !== "recorded";
  $$(".top nav a").forEach((a) => a.classList.toggle("current", a.dataset.view === view));
  if (view === "recorded" && !recorded.run) loadRuns();
}

/* Intake form */

function psaRow([month, year, value] = ["Jan", new Date().getFullYear(), ""]) {
  const row = document.createElement("tr");
  row.innerHTML = `
    <td><select aria-label="Month">${MONTHS.map((m) => `<option${m === month ? " selected" : ""}>${m}</option>`).join("")}</select></td>
    <td><input aria-label="Year" type="number" min="1990" max="2100" value="${esc(year)}"></td>
    <td><input aria-label="PSA in ng/mL" type="number" step="0.01" min="0" value="${value === "" ? "" : esc(value)}"></td>
    <td><button type="button" class="remove" aria-label="Remove measurement">×</button></td>`;
  $("#psa-rows").append(row);
}

function psaPoints() {
  return $$("#psa-rows tr").map((row) => {
    const [month, year, value] = $$("select, input", row).map((el) => el.value);
    return { date: `${month} ${year}`, val: value === "" ? null : Number(value), index: Number(year) * 12 + MONTHS.indexOf(month) };
  });
}

function showDerived() {
  const points = psaPoints().filter((p) => p.val);
  const vol = Number($("[name=vol]").value);
  if (!points.length) { $("#derived").textContent = ""; return; }
  const last = points[points.length - 1], first = points[0];
  const parts = [`Latest PSA <b>${last.val}</b> ng/mL`];
  if (vol) parts.push(`PSA density <b>${(last.val / vol).toFixed(2)}</b> ng/mL²`);
  const years = (last.index - first.index) / 12;
  if (years > 0) parts.push(`velocity <b>${((last.val - first.val) / years).toFixed(2)}</b> ng/mL/yr`);
  $("#derived").innerHTML = `${parts.join(" · ")}. Computed the same way as in the challenge records.`;
}

function fillExample(example) {
  const form = $("#intake");
  for (const key of ["age", "family_history", "medhx", "meds", "vol", "dre", "bx", "cspca", "months", "mri_report", "previous_note"]) {
    form.elements[key].value = example[key];
  }
  $$("[name=pirads]").forEach((r) => { r.checked = r.value === example.pirads; });
  $("#psa-rows").innerHTML = "";
  example.psa.forEach(psaRow);
  $$("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
  $("#form-error").hidden = true;
  showDerived();
}

function collect() {
  const form = $("#intake");
  const missing = [];
  const value = (name) => form.elements[name].value.trim();
  const need = (name, label) => {
    const ok = value(name) !== "";
    form.elements[name].toggleAttribute("aria-invalid", !ok);
    if (!ok) missing.push(label);
  };
  need("age", "age"); need("vol", "prostate volume"); need("months", "months since last PSA");
  need("mri_report", "MRI report"); need("previous_note", "previous note");
  const pirads = $("[name=pirads]:checked");
  if (!pirads) missing.push("PI-RADS");
  const points = psaPoints();
  if (!points.length || points.some((p) => !p.val)) missing.push("a value for every PSA measurement");
  if (missing.length) throw new Error(`Missing: ${missing.join(", ")}.`);
  return {
    age: Number(value("age")), family_history: value("family_history"), medhx: value("medhx") || "Not reported",
    meds: value("meds") || "None", pirads: pirads.value, vol: Number(value("vol")), dre: value("dre"), bx: value("bx"),
    cspca: value("cspca") === "" ? null : Number(value("cspca")) / 100, months: Number(value("months")),
    psa_trend: points.map(({ date, val }) => ({ date, val })),
    mri_report: value("mri_report"), previous_note: value("previous_note"),
  };
}

const PHASES = [
  ["Case record written", "Saved in the challenge's input format: the up-front record and the documents."],
  ["Connecting to the model server", "Gemma 4 E2B on a GPU. After a pause the server loads the model first, about a minute."],
  ["Agent at work", "Opening the documents, searching the EAU guidelines, writing the decision and checking it."],
  ["Report", ""],
];
const PHASE_STEP = { starting: 1, connecting: 1, reasoning: 2, done: 3 };

function renderProgress(target, step, seconds) {
  target.innerHTML = `<div class="progress">
    <h2>Running the agent</h2>
    <p class="clock">${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")} elapsed</p>
    <ol>${PHASES.map(([title, detail], i) => `
      <li class="${i < step ? "done" : i === step ? "active" : ""}"><span class="state"></span>
        <span>${title}${i === step && detail ? `<small>${detail}</small>` : ""}</span></li>`).join("")}</ol></div>`;
}

// Known setup problems get a plain explanation; the worker's log stays one click away for anything else.
const KNOWN_FAILURES = [
  [(log) => /port=11434/.test(log) && /Connection refused/.test(log), "The model server is not reachable",
    "Nothing answers at localhost:11434. Start the forwarder to the Modal server (webapp/README.md) and run the case again."],
  [(log) => /Embedding service failed to start/.test(log), "The guideline search could not start",
    "The EmbeddingGemma weights are missing from external/chimera-agent-baseline/model/embedding_model. Download them as webapp/README.md describes and run the case again."],
];

function failure(status) {
  const log = status.log || "";
  const known = KNOWN_FAILURES.find(([test]) => test(log));
  const last = log.trim().split("\n").filter((l) => /^\w*(Error|Exception)\b/.test(l)).pop();
  const [title, explanation] = known ? known.slice(1) : ["The run stopped with an error", last || status.error];
  return `<div class="progress"><h2>The run failed</h2><div class="failure">
    <p class="failure-title">${esc(title)}</p><p>${esc(explanation)}</p>
    ${log ? `<details><summary>Technical details</summary><p class="hint">${esc(status.error)}</p><pre>${esc(log)}</pre></details>` : ""}
    </div></div>`;
}

async function runCase(event) {
  event.preventDefault();
  const error = $("#form-error");
  error.hidden = true;
  let payload;
  try { payload = collect(); } catch (e) { error.textContent = e.message; error.hidden = false; return; }
  const button = $("#submit");
  button.disabled = true;
  const target = $("#live-result");
  try {
    const job = await api("/api/live", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload) });
    const started = Date.now();
    let step = 1;
    clearInterval(ticking);
    ticking = setInterval(() => renderProgress(target, step, Math.round((Date.now() - started) / 1000)), 1000);
    renderProgress(target, step, 0);
    for (;;) {
      await new Promise((r) => setTimeout(r, 2000));
      const status = await api(`/api/live/${job.run}/${job.case_id}`);
      if (status.phase === "failed") {
        clearInterval(ticking);
        target.innerHTML = failure(status);
        break;
      }
      step = PHASE_STEP[status.phase];
      if (status.phase === "done") {
        clearInterval(ticking);
        await openLive(job.run, job.case_id);
        loadHistory();
        break;
      }
    }
  } catch (e) {
    clearInterval(ticking);
    error.textContent = e.message;
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
}

async function openLive(run, caseId) {
  const detail = await api(`/api/runs/${run}/cases/${caseId}`);
  $("#live-result").innerHTML = report(detail, `Case ${caseId}`);
  bindReport($("#live-result"), detail);
}

async function loadHistory() {
  const cases = await api("/api/live");
  const box = $("#history");
  if (!box) return;
  box.innerHTML = cases.length ? `<h3>Earlier cases from this form</h3><ul>${cases.map((c) =>
    `<li><button type="button" data-run="${esc(c.run)}" data-case="${esc(c.case_id)}">${esc(c.case_id)}</button></li>`).join("")}</ul>` : "";
}

/* Report */

function sourceLabel(e) {
  if (e.kind === "prompt") return "Record";
  if (e.kind === "guideline") return e.page != null ? `EAU p. ${e.page}` : "EAU";
  return DOCUMENTS[e.tool] || e.tool;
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

function fmt(key, v) {
  if (v === null || v === undefined || v === "") return "—";
  if (key === "cspca" && typeof v === "number") return `${Math.round(v * 100)} %`;
  return v;
}

function report(d, heading) {
  const t = d.trace, dec = t.decision, out = d.output;
  const evidence = Object.fromEntries(t.evidence.map((e) => [e.id, e]));
  const yes = dec.biopsy_decision;
  const mandatory = t.system.startsWith("agent_v3") && t.system !== "agent_v3_agent_fetches";
  const model = MODELS[d.run.ollama_model] || d.run.ollama_model;
  const checks = t.checks;
  const problems = [
    ...checks.missing_citations.map((x) => `Claim ${x.claim + 1} cites sources that do not exist: ${x.ids.join(", ")}`),
    ...checks.unsupported_numbers.map((x) => `Claim ${x.claim + 1} has numbers not found in its sources: ${x.numbers.join(", ")}`),
    ...checks.ungrounded_weights.map((v) => `A weight is given to ${VARIABLES[v] || v} without opening its source`),
  ];
  const basis = t.gate
    ? `Decided by the EAU rule: <b>${esc(t.gate.rule)}</b>.`
    : `No rule applies here, so the model made the decision.`;
  const record = [["age", "Age"], ["psa", "PSA, ng/mL"], ["psad", "PSA density"], ["psav", "PSA velocity"],
    ["vol", "Volume, mL"], ["pirads", "PI-RADS"], ["dre", "DRE"], ["bx", "Prior biopsy"], ["cspca", "csPCa risk"],
    ["months", "Months since PSA"]];

  const steps = [...t.tool_calls].sort((a, b) => a.order - b.order).map((c, i) => {
    const search = c.tool === "search_guidelines";
    const action = search ? `Searched the EAU guidelines for “${esc(c.args.query)}”`
      : `Opened the ${esc((DOCUMENTS[c.tool] || c.tool).replace(/^(?!MRI|PSA)\w/, (ch) => ch.toLowerCase()))}`;
    const who = search || !mandatory ? "agent's choice" : "fixed first step";
    const found = c.status === "no_data" ? "nothing on record" : c.status !== "ok" ? esc(c.status)
      : c.evidence_ids.map((id) => evidence[id] ? sourceLabel(evidence[id]) : id).join(", ");
    return `<tr><td>${i + 1}</td><td>${action}<span class="who">${who}</span></td><td>${found}</td></tr>`;
  });
  const n = steps.length;
  steps.push(`<tr><td>${n + 1}</td><td>Read the record and sources and finished its search<span class="who">${t.llm_calls - t.decision_attempts} model call${t.llm_calls - t.decision_attempts === 1 ? "" : "s"}</span></td><td>${t.timings.agent_s.toFixed(0)} s</td></tr>`);
  steps.push(`<tr><td>${n + 2}</td><td>Wrote the decision with cited claims<span class="who">${t.decision_attempts} attempt${t.decision_attempts === 1 ? "" : "s"}${t.calibrated ? "; confidence and weights from the calibration table" : ""}</span></td><td>${t.timings.decision_s.toFixed(0)} s</td></tr>`);

  const ref = d.reference;
  const refBlock = ref ? (() => {
    const agrees = ref.decision === (yes ? "yes" : "no");
    const who = ref.source === "clinician" ? "Urologist's decision" : "Pseudo-label (frontier model, not a clinician)";
    return `<div class="reference">${who}: <b>${ref.decision === "yes" ? "biopsy" : "no biopsy"}</b>, ${esc(ref.confidence)}.
      <span class="agree ${agrees ? "" : "no"}">${agrees ? "The agent agrees." : "The agent differs."}</span>
      ${ref.free_text ? `<br><q>${esc(ref.free_text)}</q>` : ""}</div>`;
  })() : "";

  return `<article class="report">
    <p class="report-meta">${esc(heading)} · ${esc(SYSTEMS[t.system] || t.system)} · ${esc(model)} · ${t.llm_calls} model calls · ${t.timings.total_s.toFixed(0)} s</p>
    <h2 class="verdict ${yes ? "yes" : "no"}">${yes ? "Biopsy recommended" : "Biopsy not recommended"}</h2>
    <p class="basis">${basis} Confidence: <b>${esc(dec.confidence)}</b>.</p>
    <div class="record">${record.map(([k, label]) => `<div>${label}<b>${esc(fmt(k, d.card[k]))}</b></div>`).join("")}</div>
    ${refBlock}
    <h3>Why</h3>
    <ol class="claims">${dec.claims.map((c, i) => `<li>${esc(c.text)}${c.evidence.map((id) =>
      `<button type="button" class="cite" data-claim="${i}" data-id="${esc(id)}" aria-expanded="false">${esc(evidence[id] ? sourceLabel(evidence[id]) : id)}</button>`).join("")}
      <div class="quote" data-claim="${i}"></div></li>`).join("")}</ol>
    <h3>What the agent did</h3>
    <table class="steps">${steps.join("")}</table>
    <h3>Checks</h3>
    <ul class="checks">${problems.length ? problems.map((p) => `<li class="bad">${esc(p)}</li>`).join("")
      : `<li>Every citation points to a source the agent opened.</li><li>Every number in the claims appears in the cited source.</li><li>Every weighted variable has its source opened.</li>`}</ul>
    <details class="submission"><summary>Task 1 submission</summary>
      <table class="weights">${Object.entries(out.variable_weights).map(([v, w]) => `<tr><td>${esc(VARIABLES[v] || v)}</td>
        <td><span class="level">${[1, 2, 3].map((k) => `<i class="${(LEVEL[w] ?? 0) >= k ? "on" : ""}"></i>`).join("")}</span></td>
        <td>${esc(w.replace("_", " "))}</td></tr>`).join("")}</table>
      <p class="hint">Documents in the order opened: ${esc(out.reveal_sequence.join(" → ") || "none")}</p>
      <pre>${esc(out.free_text)}</pre>
    </details>
  </article>`;
}

function bindReport(root, d) {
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

/* Recorded cases */

function runLabel(r) {
  const split = /_test/.test(r.name) ? "test" : /unlabeled/.test(r.name) ? "unlabeled" : /_dev/.test(r.name) ? "dev" : "";
  return `${SYSTEMS[r.system] || r.system} · ${MODELS[r.model] || r.model}${split ? ` · ${split}` : ""} · ${r.cases} cases`;
}

async function loadRuns() {
  const runs = await api("/api/runs");
  $("#run-select").innerHTML = runs.map((r) => `<option value="${esc(r.name)}">${esc(runLabel(r))}  (${esc(r.name)})</option>`).join("");
  const preferred = runs.find((r) => r.name === "agent_v3_test") || runs.find((r) => r.name === "agent_v3_dev") || runs[0];
  if (preferred) { $("#run-select").value = preferred.name; await loadCases(preferred.name); }
}

async function loadCases(run) {
  recorded.run = run;
  recorded.current = null;
  recorded.cases = await api(`/api/runs/${run}/cases`);
  renderCases();
  renderOverview();
}

// Shown until a case is opened: how the run's decisions line up with the reference, and where they differ.
function renderOverview() {
  const source = recorded.cases.some((c) => c.reference?.source === "clinician") ? "clinician" : "pseudo-label";
  const scored = recorded.cases.filter((c) => c.reference?.source === source);
  const target = $("#recorded-result");
  const option = $("#run-select").selectedOptions[0];
  if (!scored.length) {
    target.innerHTML = `<div class="overview"><h2>${esc(option?.textContent)}</h2>
      <p class="empty">No reference decisions for these cases. Choose a case from the list.</p></div>`;
    return;
  }
  const who = source === "clinician" ? "Urologist" : "Pseudo-label";
  const count = (agent, ref) => scored.filter((c) => c.decision === agent && c.reference.decision === ref).length;
  const differs = scored.filter((c) => c.decision !== c.reference.decision);
  const agree = scored.length - differs.length;
  const cell = (agent, ref) => `<td class="${agent === ref ? "match" : "miss"}">${count(agent, ref)}</td>`;
  target.innerHTML = `<div class="overview">
    <p class="report-meta">${esc(option?.textContent)}</p>
    <h2><span class="big">${agree} of ${scored.length}</span> decisions match the ${who.toLowerCase()}${source === "clinician" ? "" : " (a frontier model, not a clinician)"}</h2>
    <table class="matrix">
      <thead><tr><th></th><th>${who}: biopsy</th><th>${who}: no biopsy</th></tr></thead>
      <tbody><tr><th>Agent: biopsy</th>${cell("yes", "yes")}${cell("yes", "no")}</tr>
        <tr><th>Agent: no biopsy</th>${cell("no", "yes")}${cell("no", "no")}</tr></tbody>
    </table>
    ${differs.length ? `<h3>Where they differ</h3>
      <table class="cases differ-list"><thead><tr><th>Case</th><th>PI-RADS</th><th>Prior bx</th><th>Agent</th><th>${who}</th></tr></thead>
      <tbody>${differs.map((c) => `<tr data-case="${esc(c.case_id)}"><td>${esc(c.case_id.slice(-6))}</td><td>${esc(c.pirads)}</td>
        <td>${esc(c.bx)}</td><td class="dec-${c.decision}">${c.decision === "yes" ? "Biopsy" : "No"}</td>
        <td>${c.reference.decision === "yes" ? "Biopsy" : "No"}</td></tr>`).join("")}</tbody></table>` : ""}
    <p class="hint">Choose a case from the list to see the agent's report.</p></div>`;
}

function renderCases() {
  const q = $("#filter").value.trim().toLowerCase();
  const onlyDiffers = $("#only-differs").checked;
  const rows = recorded.cases.filter((c) => !q || [c.case_id, `pi-rads ${c.pirads}`, c.bx, c.decision,
    c.decision === "yes" ? "biopsy" : "no biopsy"].join(" ").toLowerCase().includes(q))
    .filter((c) => !onlyDiffers || (c.reference && c.reference.decision !== c.decision));
  const tally = (source) => {
    const list = recorded.cases.filter((c) => c.reference?.source === source);
    return [list.filter((c) => c.reference.decision === c.decision).length, list.length];
  };
  const [agree, total] = tally("clinician"), [pAgree, pTotal] = tally("pseudo-label");
  $("#tally").textContent = [total ? `Agrees with the urologist in ${agree} of ${total} cases.` : "",
    pTotal ? `Agrees with the pseudo-label in ${pAgree} of ${pTotal}.` : ""].join(" ").trim() || `${recorded.cases.length} cases.`;
  $("#cases").innerHTML = rows.map((c) => {
    const ref = c.reference;
    const differs = ref && ref.decision !== c.decision;
    return `<tr data-case="${esc(c.case_id)}" class="${c.case_id === recorded.current ? "current" : ""}${differs ? " row-differs" : ""}">
      <td>${esc(c.case_id.slice(-6))}</td><td>${esc(c.pirads)}</td><td>${esc(c.bx)}</td>
      <td class="dec-${c.decision}">${c.decision === "yes" ? "Biopsy" : "No"}</td>
      <td class="${differs ? "differs" : ""}">${ref ? `${ref.decision === "yes" ? "Biopsy" : "No"}${ref.source === "clinician" ? "" : ' <span class="pseudo">pseudo</span>'}` : "—"}</td></tr>`;
  }).join("");
}

async function openRecorded(caseId) {
  recorded.current = caseId;
  renderCases();
  const detail = await api(`/api/runs/${recorded.run}/cases/${caseId}`);
  const target = $("#recorded-result");
  target.innerHTML = report(detail, `Case ${caseId.slice(-6)}`);
  bindReport(target, detail);
  target.scrollTop = 0;
}

/* Wiring */

EXAMPLES.forEach((e, i) => $("#example").insertAdjacentHTML("beforeend", `<option value="${i}">${esc(e.title)}</option>`));
$("#example").addEventListener("change", (e) => { if (e.target.value !== "") fillExample(EXAMPLES[e.target.value]); });
$("#add-psa").addEventListener("click", () => { psaRow(); showDerived(); });
$("#psa-rows").addEventListener("click", (e) => {
  if (e.target.closest(".remove") && $$("#psa-rows tr").length > 1) { e.target.closest("tr").remove(); showDerived(); }
});
$("#intake").addEventListener("input", showDerived);
$("#intake").addEventListener("submit", runCase);
$("#live-result").addEventListener("click", (e) => {
  const b = e.target.closest("#history button");
  if (b) openLive(b.dataset.run, b.dataset.case);
});
$("#run-select").addEventListener("change", (e) => loadCases(e.target.value));
$("#filter").addEventListener("input", renderCases);
$("#only-differs").addEventListener("change", renderCases);
$("#cases").addEventListener("click", (e) => { const tr = e.target.closest("tr"); if (tr) openRecorded(tr.dataset.case); });
$("#recorded-result").addEventListener("click", (e) => {
  const tr = e.target.closest(".differ-list tbody tr");
  if (tr) openRecorded(tr.dataset.case);
});
window.addEventListener("hashchange", showView);
psaRow();
showView();
loadHistory();
