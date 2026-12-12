const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "—").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const WEIGHT_RANK = { not_used: 0, noted: 1, important: 2, decisive: 3 };
const FIELDS = { age: "Age", psa: "PSA ng/mL", psad: "PSA density", psav: "PSA velocity", vol: "Volume mL",
  pirads: "PI-RADS", bx: "Prior biopsy", dre: "DRE", cspca: "csPCa risk", months: "Months since" };
let state = { run: null, cases: [], current: null };

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return response.json();
}

async function loadRuns() {
  const runs = await api("/api/runs");
  $("#run").innerHTML = runs.map((r) =>
    `<option value="${esc(r.name)}">${esc(r.name)} · ${esc(r.model)} · ${r.cases} cases</option>`).join("");
  const preferred = runs.find((r) => r.name === "agent_v3_dev") || runs[0];
  if (preferred) { $("#run").value = preferred.name; await loadCases(preferred.name); }
}

async function loadCases(run) {
  state.run = run;
  state.cases = await api(`/api/runs/${run}/cases`);
  renderCases();
}

function refBadge(c) {
  if (!c.reference) return `<span class="badge none">no ref</span>`;
  const match = c.reference.decision === c.decision;
  const who = c.reference.source === "clinician" ? "" : " (pseudo)";
  return `<span class="badge ${match ? "match" : "miss"}" title="${esc(c.reference.source)} says ${esc(c.reference.decision)}">${match ? "agrees" : "differs"}${who}</span>`;
}

function renderCases() {
  const q = $("#filter").value.toLowerCase();
  const shown = state.cases.filter((c) => !q || JSON.stringify(c).toLowerCase().includes(q));
  const withRef = state.cases.filter((c) => c.reference);
  const agree = withRef.filter((c) => c.reference.decision === c.decision).length;
  $("#summary").textContent = `${state.cases.length} cases · agrees with reference in ${agree}/${withRef.length}`;
  $("#cases").innerHTML = shown.map((c) => `
    <li data-case="${esc(c.case_id)}" class="${c.case_id === state.current ? "active" : ""}">
      <span>${esc(c.case_id.slice(-6))} <span class="meta">PI-RADS ${esc(c.pirads)} · bx ${esc(c.bx)}</span></span>
      <span class="badge ${c.decision}">${c.decision}</span>${refBadge(c)}
    </li>`).join("");
}

function evidenceText(item) {
  return typeof item.content === "string" ? item.content : JSON.stringify(item.content, null, 1);
}

function stepCard(title, body) {
  return `<div class="step hidden"><div class="card"><h3>${title}</h3>${body}</div></div>`;
}

function renderDetail(d) {
  const t = d.trace, dec = t.decision, out = d.output;
  const evidence = Object.fromEntries(t.evidence.map((e) => [e.id, e]));
  const decision = dec.biopsy_decision ? "yes" : "no";
  const ref = d.reference;
  const fetched = t.tool_calls.filter((c) => c.tool !== "search_guidelines");
  const searches = t.tool_calls.filter((c) => c.tool === "search_guidelines");
  const checks = t.checks;
  const problems = checks.missing_citations.length + checks.unsupported_numbers.length + checks.ungrounded_weights.length;

  const toolLine = (c) => `<div class="tool"><code>${esc(c.tool)}</code> <span class="sub">${esc(c.status)}</span>
      ${c.evidence_ids.map((id) => `<span class="cite" data-id="${esc(id)}">${esc(id)}</span>`).join("")}</div>`;
  const docs = (ids) => ids.map((id) => evidence[id]).filter(Boolean).map((e) =>
      `<details><summary>${esc(e.id)} · ${esc(e.tool || e.kind)}${e.section ? " · " + esc(e.section) : ""}</summary><pre>${esc(evidenceText(e))}</pre></details>`).join("");

  $("#detail").innerHTML = `
    <div class="row">
      <div class="card"><h3>Patient record shown up front</h3><div class="fields">
        ${Object.entries(FIELDS).map(([k, label]) => `<div>${label}<b>${esc(d.card[k])}</b></div>`).join("")}
      </div></div>
      <div class="card"><h3>Recommendation · ${esc(d.run.ollama_model)}</h3>
        <div class="verdict ${decision}">${decision === "yes" ? "Biopsy recommended" : "No biopsy"}</div>
        <div class="sub">confidence ${esc(dec.confidence)}${t.calibrated ? " (calibrated table)" : ""} · ${t.llm_calls} LLM calls · ${t.timings.total_s.toFixed(0)} s</div>
        <div class="sub">${t.gate ? "Decision rule: " + esc(t.gate.rule) : "No rule applied: the model decided"}</div>
        <div style="margin-top:8px">${ref ? `${esc(ref.source)} decision: <span class="badge ${esc(ref.decision)}">${esc(ref.decision)}</span>
          <span class="sub">${esc(ref.confidence)} · “${esc(ref.free_text)}”</span>` : `<span class="sub">no reference for this case</span>`}</div>
        <div style="margin-top:10px"><button class="secondary" id="replay">Replay agent steps</button></div>
      </div>
    </div>
    <div class="steps">
      ${stepCard("1 · Fetch documents", fetched.map(toolLine).join("") + docs(fetched.flatMap((c) => c.evidence_ids)))}
      ${stepCard("2 · Agent loop: guideline search", (searches.length ? searches.map(toolLine).join("") + docs(searches.flatMap((c) => c.evidence_ids))
          : `<div class="sub">The agent did not search the guidelines.</div>`) +
          (t.agent_message ? `<details><summary>Agent's final message</summary><pre>${esc(t.agent_message)}</pre></details>` : ""))}
      ${stepCard("3 · Evidence ledger", `<div class="sub">${t.evidence.length} items the decision step can cite</div>` +
          t.evidence.map((e) => `<span class="cite" data-id="${esc(e.id)}">${esc(e.id)}</span>`).join(""))}
      ${stepCard("4 · Decision with cited claims", dec.claims.map((c, i) => `<div class="claim">${i + 1}. ${esc(c.text)}
          ${c.evidence.map((id) => `<span class="cite" data-id="${esc(id)}">${esc(id)}</span>`).join("")}</div>`).join("") +
          `<pre id="cited" class="sub">Click a citation to see its source.</pre>`)}
      ${stepCard("5 · Automatic checks", problems ? `
          ${checks.missing_citations.map((x) => `<div class="check bad">Claim ${x.claim + 1} cites unknown IDs ${esc(x.ids.join(", "))}</div>`).join("")}
          ${checks.unsupported_numbers.map((x) => `<div class="check bad">Claim ${x.claim + 1}: numbers not in the cited sources ${esc(x.numbers.join(", "))}</div>`).join("")}
          ${checks.ungrounded_weights.map((v) => `<div class="check bad">Weight on ${esc(v)} without its source opened</div>`).join("")}`
          : `<div class="check ok">All citations exist, every number appears in its sources, all weights are grounded.</div>`)}
      ${stepCard("6 · Official Task 1 output", `<div class="weights">${Object.entries(out.variable_weights).map(([v, w]) =>
          `<span>${esc(v)}</span><div class="bar" style="width:${(WEIGHT_RANK[w] ?? 0) * 33 + 1}%"></div><span class="sub">${esc(w)}</span>`).join("")}</div>
          <div class="sub" style="margin-top:8px">reveal sequence: ${esc(out.reveal_sequence.join(" → "))}</div>
          <pre>${esc(out.free_text)}</pre>`)}
    </div>`;
  document.querySelectorAll("#detail .cite").forEach((el) => el.addEventListener("click", () => {
    const e = evidence[el.dataset.id];
    const box = $("#cited");
    if (box && e) box.textContent = `${e.id} · ${e.tool || e.kind}\n\n${evidenceText(e)}`;
  }));
  $("#replay").addEventListener("click", replay);
  replay(0);
}

function replay(delay = 600) {
  const steps = [...document.querySelectorAll(".step")];
  steps.forEach((s) => s.classList.add("hidden"));
  steps.forEach((s, i) => setTimeout(() => s.classList.remove("hidden"), typeof delay === "number" ? delay * i : 600 * i));
}

async function openCase(caseId, run = state.run) {
  state.current = caseId;
  renderCases();
  renderDetail(await api(`/api/runs/${run}/cases/${caseId}`));
}

$("#run").addEventListener("change", (e) => loadCases(e.target.value));
$("#filter").addEventListener("input", renderCases);
$("#cases").addEventListener("click", (e) => { const li = e.target.closest("li"); if (li) openCase(li.dataset.case); });
loadRuns();
