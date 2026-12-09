"use strict";

const $ = (selector) => document.querySelector(selector);
const stories = {
  note7: {
    description: "My Samsung Galaxy Note7 smartphone overheated and started smoking.",
    model: "Galaxy Note7", question: "Galaxy Note7 fire hazard"
  },
  note8: {
    description: "My Samsung Galaxy Note8 smartphone overheated and caught fire.",
    model: "Galaxy Note8", question: "Galaxy Note8 fire hazard"
  },
  pixel: {
    description: "My Google Pixel 7a phone has a swollen battery and its back cover is bulging.",
    model: "Pixel 7a", question: "Pixel 7a battery swelling"
  }
};
let investigationId = 0;
let driftStep = 0;
let driftReport = null;
let monitorReport = null;
let recoveryReport = null;
const viewNames = {
  overview: ["OVERVIEW", "Explore the investigation lab"],
  investigate: ["INVESTIGATE REPORT", "Follow Detect → Search → Verify"],
  "drift-lab": ["DRIFT MONITOR", "Replay an input-mix change"],
  "recovery-lab": ["RECOVERY LAB", "Inspect a saved fault response"],
  results: ["MEASURED RESULTS", "See the evidence and limits"]
};

function closeMenu() {
  $("#sidebar").classList.remove("open");
  $("#sidebar-backdrop").hidden = true;
  $("#menu-toggle").setAttribute("aria-expanded", "false");
}
function showView() {
  const requested = decodeURIComponent(location.hash.slice(1));
  const view = Object.hasOwn(viewNames, requested) ? requested : "overview";
  document.querySelectorAll(".app-view").forEach((section) => { section.hidden = section.dataset.view !== view; });
  document.querySelectorAll(".nav-link").forEach((link) => {
    const active = link.dataset.viewTarget === view;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  });
  $("#view-name").textContent = viewNames[view][0];
  $("#view-description").textContent = viewNames[view][1];
  closeMenu();
  window.scrollTo(0, 0);
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}
function clear(node) { node.replaceChildren(); }
function setStage(stage) {
  document.querySelectorAll(".stage").forEach((node, index) => {
    node.classList.toggle("active", index + 1 === stage);
    node.classList.toggle("done", index + 1 < stage);
  });
}
function safeOfficialUrl(value, lane) {
  try {
    const url = new URL(value);
    const allowed = lane === "recall" ? ["www.cpsc.gov"] : ["support.google.com", "support.apple.com"];
    return url.protocol === "https:" && allowed.includes(url.hostname) ? url.href : null;
  } catch { return null; }
}
async function getJson(path) {
  const response = await fetch(path, {cache: "no-store"});
  let body;
  try { body = await response.json(); } catch { throw new Error("The local response could not be read."); }
  if (!response.ok) throw new Error(body.error || "The local request failed.");
  return body;
}
async function postJson(path, data) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "The model request failed.");
  return body;
}
function showProgress(stage, kicker, title, detail) {
  setStage(stage);
  $("#trace-progress").hidden = false;
  $("#investigation-output").hidden = true;
  $("#trace-progress-number").textContent = String(stage).padStart(2, "0");
  $("#trace-progress-kicker").textContent = kicker;
  $("#trace-progress-title").textContent = title;
  $("#trace-progress-detail").textContent = detail;
  $("#trace-progress-fill").style.width = `${stage * 33.33}%`;
  ["detect", "search", "verify"].forEach((name, index) => {
    const node = $(`#trace-${name}`);
    node.classList.toggle("current", index + 1 === stage);
    node.classList.toggle("completed", index + 1 < stage);
  });
}
function finishProgress() {
  setStage(4);
  $("#trace-progress").hidden = true;
  $("#investigation-output").hidden = false;
}
function waitAtLeast(startedAt, minimumMs = 1800) {
  return new Promise((resolve) => setTimeout(resolve, Math.max(0, minimumMs - (performance.now() - startedAt))));
}
function verifiedLane(data, lane) {
  const citations = (data.citations || []).filter((item) => {
    if (!safeOfficialUrl(item.official_url, lane)) return false;
    if (lane === "recall") return Boolean(item.recall_number && (item.hazard_excerpts?.length || item.description_excerpt));
    return item.source_type === "MANUFACTURER_SERVICE_PROGRAM" && Boolean(item.source_id && item.exact_excerpt);
  });
  return {...data, citations};
}
function renderScores(output, result) {
  const box = el("div", "score-row");
  for (const [key, label] of [["smartphone", "SMARTPHONE SIGNAL"], ["not_smartphone", "OTHER PRODUCT SIGNAL"]]) {
    const score = Number(result.cosine_scores[key] || 0);
    const cell = el("div", "score-box");
    cell.append(el("span", "", label), el("strong", "", score.toFixed(3)));
    const track = el("div", "score-track");
    const fill = el("i");
    fill.style.width = `${Math.max(0, Math.min(100, score * 100))}%`;
    track.append(fill); cell.append(track); box.append(cell);
  }
  output.append(box);
  const terms = result.top_contributing_terms || [];
  if (terms.length) {
    output.append(el("div", "result-kicker", "SELECTED TERMS CONTRIBUTING TO THIS RESULT"));
    const row = el("div", "terms");
    terms.forEach((item) => row.append(el("span", "term", item.term)));
    output.append(row);
  }
  output.append(el("p", "decision-note", "Scores are cosine similarities, not probabilities. Listed terms contribute to the selected class score; common words are hidden from this display."));
}
function sourceCard(item, lane) {
  const card = el("article", "source-card");
  const title = lane === "recall" ? item.notice_title : `${item.publisher} service program`;
  card.append(el("h4", "", title));
  card.append(el("p", "source-meta", lane === "recall" ? `CPSC RECALL ${item.recall_number} · OFFICIAL NOTICE` : `MANUFACTURER PROGRAM · ${item.source_id}`));
  const excerpt = lane === "recall" ? (item.hazard_excerpts || [])[0] || item.description_excerpt : item.exact_excerpt;
  card.append(el("p", "excerpt", `“${excerpt}”`));
  const url = safeOfficialUrl(item.official_url, lane);
  if (url) {
    const link = el("a", "", "Open official source ↗");
    link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
    card.append(link);
  }
  return card;
}
function renderInvestigation(result, recall, program, model) {
  const output = $("#investigation-output");
  output.className = "investigation-output"; clear(output);
  const recallCount = (recall.citations || []).length;
  const programCount = new Set((program.citations || []).map((item) => item.source_id)).size;
  const summary = el("div", "trace-summary");
  const traceItems = [
    ["01 · DETECT", result.label === "smartphone" ? "Smartphone handset identified" : result.label === "not_smartphone" ? "Other product identified" : "Model abstained"],
    ["02 · SEARCH", result.label === "smartphone" ? `${recallCount} CPSC notice(s) · ${programCount} program page(s)` : "Phone evidence search held"],
    ["03 · VERIFY", result.label === "smartphone" ? `${recallCount + programCount} official source(s) passed citation checks` : "No phone evidence claim displayed"]
  ];
  traceItems.forEach(([step, detail]) => {
    const item = el("div", "trace-summary-item");
    item.append(el("span", "", step), el("strong", "", detail));
    summary.append(item);
  });
  output.append(summary);
  const header = el("div", "result-head");
  const copy = el("div");
  copy.append(el("span", "result-kicker", "01 · ML PRODUCT-TYPE DETECTION"));
  const label = result.label === "smartphone" ? "Smartphone handset" : result.label === "not_smartphone" ? "Not a smartphone handset" : "Model abstained";
  copy.append(el("h3", "", label));
  copy.append(el("p", "", "TF-IDF centroid · trained on 62 frozen reviewed cases"));
  header.append(copy, el("span", "result-icon", result.label === "smartphone" ? "✓" : "○"));
  output.append(header); renderScores(output, result);
  output.append(el("div", "evidence-header", "02—03 · SOURCE SEARCH & VERIFICATION"));
  if (result.label !== "smartphone") {
    const card = el("div", "abstain-card");
    card.append(el("strong", "", "Evidence claim withheld"), el("span", "", "The product-type model did not identify a smartphone handset. This screen does not make a phone recall claim."));
    output.append(card); return;
  }
  const recallHits = (recall.citations || []).slice(0, 2);
  const seen = new Set();
  const programHits = (program.citations || []).filter((item) => {
    if (seen.has(item.source_id)) return false;
    seen.add(item.source_id); return true;
  }).slice(0, 2);
  if (recallHits.length) {
    output.append(el("div", "result-kicker", "CPSC RECALL NOTICE"));
    recallHits.forEach((item) => output.append(sourceCard(item, "recall")));
  }
  if (programHits.length) {
    output.append(el("div", "result-kicker", "MANUFACTURER SERVICE PAGE · SEPARATE SOURCE LANE"));
    programHits.forEach((item) => output.append(sourceCard(item, "program")));
  }
  if (!recallHits.length && !programHits.length) {
    const card = el("div", "abstain-card");
    card.append(el("strong", "", "No supported answer in the saved sources"),
      el("span", "", `The saved CPSC notices and manufacturer pages do not directly support this question for ${model}. Other sources may exist.`));
    output.append(card);
  }
  output.append(el("p", "decision-note", "A matching page is evidence to inspect, not proof that an individual device is recalled or eligible for service."));
}
async function investigate(event) {
  if (event) event.preventDefault();
  const id = ++investigationId;
  const description = $("#description").value.trim();
  const model = $("#model").value.trim();
  const question = $("#question").value.trim();
  if (!description || !model || !question) { $("#report-form").reportValidity(); return; }
  const button = $("#report-form button[type=submit]");
  button.disabled = true;
  $("#trace-state").textContent = "01 / DETECTING";
  $("#trace-state").classList.add("running");
  showProgress(1, "DETECT / ML MODEL", "Detecting the product type", "The trained model is scoring whether this report describes a smartphone handset.");
  try {
    let startedAt = performance.now();
    const result = await postJson("/api/classify", {description});
    await waitAtLeast(startedAt);
    if (id !== investigationId) return;
    $("#trace-state").textContent = "02 / SEARCHING";
    showProgress(2, "SEARCH / RAG RETRIEVAL", "Searching official evidence", result.label === "smartphone"
      ? "RAG is checking the saved CPSC notice subset and manufacturer pages for this exact model and issue."
      : "The model did not identify a smartphone handset, so a phone evidence claim will be withheld.");
    let recall = {citations: []}, program = {citations: []};
    startedAt = performance.now();
    if (result.label === "smartphone") {
      const params = new URLSearchParams({q: question, model});
      [recall, program] = await Promise.all([
        getJson(`/api/evidence?${params}`), getJson(`/api/program?${params}`)
      ]);
    }
    await waitAtLeast(startedAt);
    if (id !== investigationId) return;
    $("#trace-state").textContent = "03 / VERIFYING";
    showProgress(3, "VERIFY / SOURCE SUPPORT", "Checking source support", result.label === "smartphone"
      ? "Checking official URLs, source identity, and the exact saved excerpts before displaying citations."
      : "Checking that no unsupported phone evidence claim is displayed.");
    startedAt = performance.now();
    recall = verifiedLane(recall, "recall");
    program = verifiedLane(program, "program");
    await waitAtLeast(startedAt);
    if (id !== investigationId) return;
    finishProgress();
    $("#trace-state").textContent = "TRACE COMPLETE";
    renderInvestigation(result, recall, program, model);
  } catch (error) {
    if (id === investigationId) {
      finishProgress();
      $("#trace-state").textContent = "CHECK FAILED";
      const output = $("#investigation-output");
      output.className = "investigation-output empty-state";
      clear(output);
      output.append(el("div", "empty-symbol", "!"), el("h3", "", error.message || "The investigation could not finish."));
    }
  } finally {
    if (id === investigationId) {button.disabled = false; $("#trace-state").classList.remove("running");}
  }
}
function loadStory(key, run = true) {
  const story = stories[key]; if (!story) return;
  $("#description").value = story.description;
  $("#model").value = story.model;
  $("#question").value = story.question;
  document.querySelectorAll(".story-card").forEach((button) => button.classList.toggle("active", button.dataset.story === key));
  if (run) investigate();
}
function renderDrift() {
  const badge = $("#drift-badge"), point = $("#drift-point");
  const statuses = monitorReport?.results?.historically_calibrated?.statuses;
  const status = driftStep === 0 ? "NORMAL" : driftStep === 1 ? statuses?.injected_1 || "WATCH" : statuses?.injected_2 || "DISTRIBUTION_ALARM";
  badge.textContent = status === "DISTRIBUTION_ALARM" ? "ALARM" : status;
  badge.className = `state-pill ${driftStep === 0 ? "normal" : driftStep === 1 ? "watch" : "alarm"}`;
  point.style.left = driftStep === 0 ? "54%" : driftStep === 1 ? "79%" : "88%";
  point.style.background = driftStep === 2 ? "#c94d45" : driftStep === 1 ? "#bd8a2e" : "#08746b";
  const items = document.querySelectorAll(".window-item");
  items.forEach((item, i) => {item.classList.toggle("selected", i === (driftStep === 0 ? 0 : driftStep + 1)); item.classList.toggle("muted-window", i > 1 && driftStep < i - 1);});
  if (driftStep > 0) {items[2].querySelector("strong").textContent = "WATCH"; items[2].querySelector("small").textContent = "SIMULATED";}
  if (driftStep > 1) {items[3].querySelector("strong").textContent = "ALARM"; items[3].querySelector("small").textContent = "SIMULATED";}
  const messages = [
    ["The observed later windows stayed within the calibrated limit.", "Press the button to replay a deliberately changed report mix. The first artificial window raises a watch; the second raises an alarm."],
    ["The first artificial window raises a watch.", "One changed window is not enough for this calibrated policy to raise a full alarm."],
    ["The second artificial window triggers an alarm.", "The rule required two consecutive above-threshold windows. This is a controlled input-mix test, not a real drift event."]
  ];
  $("#drift-message").textContent = messages[driftStep][0];
  $("#drift-detail").textContent = messages[driftStep][1];
  $("#drift-button").textContent = driftStep === 0 ? "Inject simulated shift ↗" : driftStep === 1 ? "Add second shifted window ↗" : "Replay shift ↗";
  $("#drift-reset").hidden = driftStep === 0;
}
function renderRecovery(row) {
  const faultNames = {primary_timeout: "Primary retrieval timed out", primary_missing_index: "Primary index missing", fallback_malformed_json: "Retrieval unavailable", fallback_hash_mismatch: "Retrieval unavailable"};
  $("#primary-state").textContent = faultNames[row.fault];
  $("#fallback-state").textContent = row.policy === "no_recovery" ? "Not attempted" : row.policy === "hash_gated_fallback" ? (row.fallback_integrity_valid ? "Hash verified" : "Integrity rejected") : (row.error === "FALLBACK_PARSE_FAILED" ? "Parse failed" : "No hash check");
  $("#outcome-state").textContent = row.restoration_criterion_met ? "Reviewed answers restored" : row.fallback_used && !row.fallback_integrity_valid ? "Invalid copy used" : "No restoration";
  const verdict = $("#recovery-verdict"); clear(verdict);
  let title, detail, style;
  if (row.restoration_criterion_met) {
    title = "Reviewed answers restored";
    detail = row.policy === "hash_gated_fallback" ? "The saved fallback passed its integrity check and met the predefined five-question restoration test." : "The fixed fallback met the reviewed-answer test here, but this policy did not verify integrity.";
    style = "good";
  } else if (row.policy === "hash_gated_fallback" && !row.fallback_integrity_valid) {
    title = "Invalid fallback rejected";
    detail = "The system withheld a source claim because the backup failed its integrity check.";
    style = "rejected";
  } else if (row.fallback_used && !row.fallback_integrity_valid) {
    title = "Unsafe copy selected";
    detail = "The fixed policy used changed fallback data. The reviewed answers did not meet the restoration criterion.";
    style = "bad";
  } else {
    title = "No restoration";
    detail = row.error === "FALLBACK_PARSE_FAILED" ? "The damaged fallback could not be parsed." : "Without an acceptable backup, the system withheld a supported answer.";
    style = "bad";
  }
  verdict.className = `recovery-verdict ${style}`;
  const body = el("div"); body.append(el("strong", "", title), el("p", "", detail)); verdict.append(body);
  $("#recovery-badge").textContent = "SAVED RUN COMPLETE";
}
async function init() {
  showView();
  window.addEventListener("hashchange", showView);
  $("#menu-toggle").addEventListener("click", () => {
    const open = $("#sidebar").classList.toggle("open");
    $("#sidebar-backdrop").hidden = !open;
    $("#menu-toggle").setAttribute("aria-expanded", String(open));
  });
  $("#sidebar-backdrop").addEventListener("click", closeMenu);
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeMenu(); });
  loadStory("note7", false);
  const initialQuery = $("#report-form").dataset.initialQuery;
  if (initialQuery) $("#question").value = initialQuery;
  $("#report-form").addEventListener("submit", investigate);
  document.querySelectorAll(".story-card").forEach((button) => button.addEventListener("click", () => loadStory(button.dataset.story)));
  $("#drift-button").addEventListener("click", () => {driftStep = driftStep >= 2 ? 1 : driftStep + 1; renderDrift();});
  $("#drift-reset").addEventListener("click", () => {driftStep = 0; renderDrift();});
  $("#recovery-button").addEventListener("click", async () => {
    try {
      recoveryReport ||= await getJson("/api/recovery");
      const row = recoveryReport.runs.find((item) => item.fault === $("#fault-select").value && item.policy === $("#policy-select").value);
      if (!row) throw new Error("This saved fault run is unavailable.");
      renderRecovery(row);
    } catch (error) {$("#recovery-badge").textContent = "LOAD FAILED"; $("#recovery-verdict").textContent = error.message;}
  });
  try {
    [driftReport, monitorReport] = await Promise.all([getJson("/api/drift"), getJson("/api/monitor")]);
    $("#drift-threshold").textContent = Number(driftReport.threshold_js_bits).toFixed(6);
    const windows = driftReport.evaluation_windows;
    document.querySelectorAll(".window-item").forEach((node, index) => {
      if (index < 2 && windows[index]) node.querySelector("strong").textContent = Number(windows[index].js_divergence_bits).toFixed(6);
    });
    renderDrift();
  } catch {$("#drift-detail").textContent = "The saved monitor report could not be loaded."; $("#drift-button").disabled = true;}
}
document.addEventListener("DOMContentLoaded", init);
