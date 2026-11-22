// ============================================================
// Business identity (phone number) — separates one business's
// records from another's when this app is shared by many users.
//
// NOTE: this is identity, not security — anyone who types in a phone
// number they know can see that business's data. Fine for a prototype,
// not sufficient for a real deployment with real financial data.
// ============================================================

function getBusinessId() {
  let id = localStorage.getItem("swayamLakshmiBusinessId");
  while (!id) {
    id = prompt(t("prompt_phone"));
    if (id) {
      id = id.trim();
      localStorage.setItem("swayamLakshmiBusinessId", id);
    }
  }
  return id;
}

const BUSINESS_ID = getBusinessId();

// ============================================================
// Navigation
// ============================================================

const tabs = document.querySelectorAll(".tab");
const leaves = document.querySelectorAll(".leaf");

function goToPage(pageId) {
  window.scrollTo(0, 0);
  tabs.forEach(t => t.classList.toggle("is-active", t.dataset.page === pageId));
  leaves.forEach(l => l.classList.toggle("is-active", l.id === `page-${pageId}`));

  if (pageId === "dashboard") loadDashboard();
  if (pageId === "risk") loadRiskAssessment();
  if (pageId === "home") loadHome();
}

tabs.forEach(tab => {
  tab.addEventListener("click", () => goToPage(tab.dataset.page));
});

// ============================================================
// Business types (populate select)
// ============================================================

async function loadBusinessTypes() {
  const res = await fetch("/api/business-types");
  const types = await res.json();
  const select = document.getElementById("businessType");
  const keep = select.value;
  select.innerHTML = types.map(ty => `<option value="${ty}">${btLabel(ty)}</option>`).join("");
  if (keep) select.value = keep;
}

// ============================================================
// Record Activity form
// ============================================================

const qProduced = document.getElementById("quantityProduced");
const qSold = document.getElementById("quantitySold");
const price = document.getElementById("sellingPrice");
const expensesInput = document.getElementById("expenses");

function formatRupee(n) {
  return "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

function updateSummary() {
  const sold = parseFloat(qSold.value) || 0;
  const p = parseFloat(price.value) || 0;
  const exp = parseFloat(expensesInput.value) || 0;

  const revenue = sold * p;
  const profit = revenue - exp;

  document.getElementById("sumRevenue").textContent = formatRupee(revenue);
  document.getElementById("sumExpenses").textContent = formatRupee(exp);
  document.getElementById("sumProfit").textContent = formatRupee(profit);
}

[qProduced, qSold, price, expensesInput].forEach(el => el.addEventListener("input", updateSummary));

document.getElementById("entryForm").addEventListener("submit", async (e) => {
  e.preventDefault();

  const payload = {
    business_id: BUSINESS_ID,
    business_type: document.getElementById("businessType").value,
    quantity_produced: qProduced.value,
    quantity_sold: qSold.value,
    selling_price: price.value,
    expenses: expensesInput.value,
  };

  const msg = document.getElementById("formMsg");

  try {
    const res = await fetch("/api/records", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Could not save record.");

    msg.textContent = t("saved_ok");
    msg.classList.remove("is-error");
    msg.hidden = false;
  } catch (err) {
    msg.textContent = t("save_fail");
    msg.classList.add("is-error");
    msg.hidden = false;
  }
});

// ============================================================
// Dashboard
// ============================================================

let revenueChartInstance = null;
let profitChartInstance = null;

async function loadDashboard() {
  const res = await fetch("/api/records?business_id=" + encodeURIComponent(BUSINESS_ID));
  const records = await res.json();
  document.getElementById("dashLoading").hidden = true;

  const empty = document.getElementById("dashboardEmpty");
  const content = document.getElementById("dashboardContent");

  if (records.length === 0) {
    empty.hidden = false;
    content.hidden = true;
    return;
  }

  empty.hidden = true;
  content.hidden = false;

  const latest = records[records.length - 1];
  document.getElementById("dashRevenue").textContent = formatRupee(latest.revenue);
  document.getElementById("dashExpenses").textContent = formatRupee(latest.expenses);
  document.getElementById("dashProfit").textContent = formatRupee(latest.profit);

  renderPlainSummary(records);
  renderTable(records);
  renderCharts(records);
}

// A one-line, plain-language takeaway instead of asking the reader to
// interpret a chart or table themselves.
function renderPlainSummary(records) {
  const el = document.getElementById("dashSummary");
  const latest = records[records.length - 1];
  let text;
  if (records.length < 2) {
    text = t("sum_single", { p: formatRupee(latest.profit) });
  } else {
    const diff = latest.profit - records[records.length - 2].profit;
    const key = diff > 0 ? "sum_up" : diff < 0 ? "sum_down" : "sum_same";
    text = t(key, { p: formatRupee(latest.profit), d: formatRupee(Math.abs(diff)) });
  }
  el.textContent = text;
  SPEECH.dash = text;
}

function renderTable(records) {
  const table = document.getElementById("recordsTable");
  const columns = Object.keys(records[0]);

  table.querySelector("thead tr").innerHTML =
    columns.map(c => `<th>${colLabel(c)}</th>`).join("");

  table.querySelector("tbody").innerHTML = records.map(r =>
    `<tr>${columns.map(c => {
      const val = r[c];
      const display = typeof val === "number" ? Math.round(val * 100) / 100 : val;
      return `<td>${display}</td>`;
    }).join("")}</tr>`
  ).join("");
}

function renderCharts(records) {
  if (records.length < 2) {
    document.querySelector(".chart-pair").hidden = true;
    return;
  }
  document.querySelector(".chart-pair").hidden = false;

  const labels = records.map((_, i) => `#${i + 1}`);
  const revenue = records.map(r => r.revenue);
  const profit = records.map(r => r.profit);

  const commonOpts = {
    responsive: true,
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { display: false } },
      y: { grid: { color: "rgba(122,35,51,0.08)" } },
    },
  };

  if (revenueChartInstance) revenueChartInstance.destroy();
  if (profitChartInstance) profitChartInstance.destroy();

  revenueChartInstance = new Chart(document.getElementById("revenueChart"), {
    type: "line",
    data: { labels, datasets: [{ data: revenue, borderColor: "#D99A2B", backgroundColor: "rgba(217,154,43,0.15)", fill: true, tension: 0.3 }] },
    options: commonOpts,
  });

  profitChartInstance = new Chart(document.getElementById("profitChart"), {
    type: "line",
    data: { labels, datasets: [{ data: profit, borderColor: "#4F6B3E", backgroundColor: "rgba(79,107,62,0.15)", fill: true, tension: 0.3 }] },
    options: commonOpts,
  });

  document.getElementById("revenueCaption").textContent = trendCaption(revenue, t("revenue"));
  document.getElementById("profitCaption").textContent = trendCaption(profit, t("profit"));
}

// Turns a series of numbers into one plain sentence instead of leaving
// the reader to interpret the line shape themselves.
function trendCaption(series, label) {
  const first = series[0];
  const last = series[series.length - 1];
  const diff = last - first;
  if (Math.abs(diff) < 0.01 * Math.max(first, 1)) return t("cap_same", { l: label });
  return t(diff > 0 ? "cap_rise" : "cap_drop", { l: label });
}

const toggleTableBtn = document.getElementById("toggleTableBtn");
if (toggleTableBtn) {
  toggleTableBtn.addEventListener("click", () => {
    const wrap = document.getElementById("tableWrap");
    wrap.hidden = !wrap.hidden;
    setToggleText();
  });
}

// ============================================================
// Risk Assessment
// ============================================================

// Plain-language "what this means" + icon for each known warning
// string, so a reader isn't left to guess why a flagged change matters.
const WARNING_ICONS = {
  "Profit has decreased compared with the previous record.": ["💰", "w_profit"],
  "Expenses have increased.": ["📈", "w_expense"],
  "Unsold stock has increased.": ["📦", "w_unsold"],
  "Profit margin has decreased.": ["📉", "w_margin"],
};
const BAND_FACE = { stable: "🙂", watch: "😐", at_risk: "😟" };

async function loadRiskAssessment() {
  const res = await fetch("/api/risk-assessment?business_id=" + encodeURIComponent(BUSINESS_ID));
  const data = await res.json();
  document.getElementById("riskLoading").hidden = true;

  const empty = document.getElementById("riskEmpty");
  const needMore = document.getElementById("riskNeedMore");
  const content = document.getElementById("riskContent");

  empty.hidden = true;
  needMore.hidden = true;
  content.hidden = true;

  if (data.status === "no_data") { empty.hidden = false; return; }
  if (data.status === "need_more_data") { needMore.hidden = false; return; }

  content.hidden = false;

  // Each warning: an icon, a short title, and one plain sentence on why it matters.
  const list = document.getElementById("warningList");
  const spoken = [];
  if (data.warnings.length === 0) {
    list.innerHTML = `<li><span class="warn-icon">✅</span><div class="warn-text"><strong>${t("w_none")}</strong><span>${t("w_none_why")}</span></div></li>`;
    spoken.push(t("w_none"));
  } else {
    list.innerHTML = data.warnings.map(w => {
      const [icon, key] = WARNING_ICONS[w] || ["⚠️", null];
      const title = key ? t(key) : w;
      const why = key ? t(key + "_why") : "";
      spoken.push(title + ". " + why);
      return `<li><span class="warn-icon">${icon}</span><div class="warn-text"><strong>${title}</strong><span>${why}</span></div></li>`;
    }).join("");
  }

  const band = data.band || (data.prediction === 0 ? "stable" : "at_risk");
  const BAND_CLASS = { stable: "is-stable", watch: "is-watch", at_risk: "is-at-risk" };
  document.getElementById("riskBanner").className = "risk-banner " + (BAND_CLASS[band] || "is-watch");
  document.getElementById("riskLabel").innerHTML = `<span class="face">${BAND_FACE[band] || "😐"}</span> ${t("band_" + band)}`;

  document.getElementById("riskProb").textContent = (data.probability * 100).toFixed(0) + "%";
  document.getElementById("riskMarker").style.left = Math.min(100, Math.max(0, data.probability * 100)) + "%";

  const tip = document.getElementById("actionTip");
  tip.textContent = t("tip_" + band);
  tip.className = "action-tip " + (band === "watch" ? "is-watch" : band === "at_risk" ? "is-at-risk" : "");

  SPEECH.risk = [t("band_" + band), t("tip_" + band)].concat(spoken).join(". ");
}

// ============================================================
// Voice input (Web Speech API)
// ============================================================

const micBtn = document.getElementById("micBtn");
const micStatus = document.getElementById("micStatus");
const voiceTranscript = document.getElementById("voiceTranscript");
const transcriptText = document.getElementById("transcriptText");
const voiceLang = document.getElementById("voiceLang");
const applyTranscriptBtn = document.getElementById("applyTranscript");

const SpeechRecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let isListening = false;
let lastTranscript = "";

// Keyword hints for business type detection across the three languages.
const BUSINESS_TYPE_KEYWORDS = {
  Tiffin: ["tiffin", "डबा", "डबे", "जेवण", "टिफिन"],
  Pickle: ["pickle", "लोणचं", "लोणचे", "अचार", "अचार"],
  Papad: ["papad", "पापड"],
  Snacks: ["snacks", "नाश्ता", "फराळ", "खाऊ"],
};

// Keyword hints for which figure a number belongs to.
const FIELD_KEYWORDS = {
  quantityProduced: ["produced", "banavl", "बनवले", "बनवल", "तयार", "बनाए"],
  quantitySold: ["sold", "vikl", "विकले", "विकल", "बेचे", "बेचा"],
  sellingPrice: ["price", "rate", "kimmat", "किंमत", "दर", "भाव", "कीमत"],
  expenses: ["expense", "expenses", "kharch", "खर्च", "खर्चा"],
};

function detectBusinessType(text) {
  const lower = text.toLowerCase();
  for (const [type, keywords] of Object.entries(BUSINESS_TYPE_KEYWORDS)) {
    if (keywords.some(k => lower.includes(k.toLowerCase()))) return type;
  }
  return null;
}

// Extract numbers along with a short window of surrounding text, so we can
// try to match each number to the field it was spoken next to.
function extractNumbersWithContext(text) {
  const matches = [];
  const regex = /(\d+(?:\.\d+)?)/g;
  let match;
  while ((match = regex.exec(text)) !== null) {
    const start = Math.max(0, match.index - 20);
    const end = Math.min(text.length, match.index + match[0].length + 20);
    matches.push({ value: parseFloat(match[1]), context: text.slice(start, end).toLowerCase() });
  }
  return matches;
}

function applyTranscriptToForm(text) {
  const businessType = detectBusinessType(text);
  if (businessType) {
    document.getElementById("businessType").value = businessType;
  }

  const numbers = extractNumbersWithContext(text);
  if (numbers.length === 0) return;

  const targets = {
    quantityProduced: qProduced,
    quantitySold: qSold,
    sellingPrice: price,
    expenses: expensesInput,
  };

  const claimed = new Set();

  // Pass 1: keyword-based matching near each number.
  for (const [field, keywords] of Object.entries(FIELD_KEYWORDS)) {
    for (const num of numbers) {
      if (claimed.has(num)) continue;
      if (keywords.some(k => num.context.includes(k.toLowerCase()))) {
        targets[field].value = num.value;
        claimed.add(num);
        break;
      }
    }
  }

  // Pass 2: fill anything still unclaimed, in spoken order, into whichever
  // fields didn't get a confident keyword match — produced, sold, price, expenses.
  const remaining = numbers.filter(n => !claimed.has(n));
  const fieldOrder = ["quantityProduced", "quantitySold", "sellingPrice", "expenses"];
  const stillEmpty = fieldOrder.filter(f => {
    // consider it "unmatched by keyword" if we didn't claim a number for it
    return ![...claimed].some((n, i) => Object.keys(FIELD_KEYWORDS)[i] === f);
  });

  let idx = 0;
  for (const field of fieldOrder) {
    const wasKeywordMatched = Object.entries(FIELD_KEYWORDS).some(([f, keywords]) =>
      f === field && numbers.some(n => claimed.has(n) && keywords.some(k => n.context.includes(k.toLowerCase())))
    );
    if (wasKeywordMatched) continue;
    if (idx < remaining.length) {
      targets[field].value = remaining[idx].value;
      idx++;
    }
  }

  updateSummary();
}

if (SpeechRecognitionAPI) {
  recognition = new SpeechRecognitionAPI();
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => {
    isListening = true;
    micBtn.classList.add("is-listening");
    micStatus.textContent = t("mic_listening");
  };

  recognition.onresult = (event) => {
    let transcript = "";
    for (let i = 0; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript;
    }
    lastTranscript = transcript;
    transcriptText.textContent = transcript;
    voiceTranscript.hidden = false;
  };

  recognition.onerror = (event) => {
    micStatus.textContent = t("mic_error", { e: event.error });
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove("is-listening");
    micStatus.textContent = t(lastTranscript ? "mic_stopped" : "mic_idle");
  };

  micBtn.addEventListener("click", () => {
    if (isListening) {
      recognition.stop();
      return;
    }
    recognition.lang = voiceLang.value;
    lastTranscript = "";
    recognition.start();
  });

  applyTranscriptBtn.addEventListener("click", () => {
    if (lastTranscript) applyTranscriptToForm(lastTranscript);
  });
} else {
  micBtn.disabled = true;
  document.getElementById("micUnsupported").hidden = false;
  micStatus.textContent = t("mic_unsupported_short");
}

// ============================================================
// Init
// ============================================================

loadBusinessTypes();
updateSummary();


// ============================================================
// Home screen, sample data, empty states
// ============================================================

const SAMPLE_SCENARIOS = [
  { id: "stable", emoji: "🟢", key: "sample_stable" },
  { id: "watch", emoji: "🟡", key: "sample_watch" },
  { id: "at_risk", emoji: "🔴", key: "sample_at_risk" },
];

function renderSampleButtons() {
  document.querySelectorAll(".sample-buttons").forEach(box => {
    box.innerHTML = SAMPLE_SCENARIOS.map(s =>
      `<button type="button" data-scenario="${s.id}">${s.emoji} ${t(s.key)}</button>`).join("");
    box.querySelectorAll("button").forEach(b =>
      b.addEventListener("click", () => loadSample(b.dataset.scenario)));
  });
}

async function loadSample(scenario) {
  const existing = await (await fetch("/api/records?business_id=" + encodeURIComponent(BUSINESS_ID))).json();
  if (existing.length > 0 && !confirm(t("confirm_sample"))) return;

  const res = await fetch("/api/sample-data", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ business_id: BUSINESS_ID, scenario }),
  });
  if (!res.ok) { alert(t("alert_sample_fail")); return; }
  goToPage("dashboard");
}

async function clearMyRecords() {
  if (!confirm(t("confirm_clear"))) return;
  await fetch("/api/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ business_id: BUSINESS_ID }),
  });
  loadHome();
}

async function loadHome() {
  const enc = encodeURIComponent(BUSINESS_ID);
  document.getElementById("whoAmI").textContent = BUSINESS_ID;

  const hour = new Date().getHours();
  document.getElementById("greeting").textContent =
    t(hour < 12 ? "greet_morning" : hour < 17 ? "greet_day" : "greet_eve") + " 🙏";

  let records = [];
  try { records = await (await fetch("/api/records?business_id=" + enc)).json(); }
  catch (e) { return; }

  const empty = document.getElementById("todayEmpty");
  const stats = document.getElementById("todayStats");
  if (!records.length) { empty.hidden = false; stats.hidden = true; SPEECH.home = t("today_empty"); return; }
  empty.hidden = true; stats.hidden = false;

  const last = records[records.length - 1];
  const profitEl = document.getElementById("homeProfit");
  profitEl.textContent = formatRupee(last.profit);
  profitEl.classList.toggle("is-loss", last.profit < 0);

  const deltaEl = document.getElementById("homeDelta");
  if (records.length > 1) {
    const diff = last.profit - records[records.length - 2].profit;
    deltaEl.textContent = diff === 0 ? t("delta_same")
      : t(diff > 0 ? "delta_up" : "delta_down", { d: formatRupee(Math.abs(diff)) });
  } else {
    deltaEl.textContent = t("delta_first");
  }

  const st = document.getElementById("homeStatus");
  try {
    const r = await (await fetch("/api/risk-assessment?business_id=" + enc)).json();
    if (r.status === "ok") {
      const emoji = { stable: "🟢", watch: "🟡", at_risk: "🔴" }[r.band] || "🟡";
      const cls = { stable: "is-stable", watch: "is-watch", at_risk: "is-at-risk" }[r.band] || "";
      st.className = "today__status " + cls;
      st.textContent = BAND_FACE[r.band] + " " + t("band_" + r.band);
    } else {
      st.className = "today__status";
      st.textContent = t("status_need_more");
    }
  } catch (e) { st.textContent = ""; }
  SPEECH.home = [t("today_profit_label") + " " + profitEl.textContent, deltaEl.textContent, st.textContent].join(". ");
}

document.querySelectorAll("[data-goto]").forEach(b =>
  b.addEventListener("click", () => goToPage(b.dataset.goto)));
document.getElementById("changeId").addEventListener("click", () => {
  localStorage.removeItem("swayamLakshmiBusinessId");
  location.reload();
});
document.getElementById("clearData").addEventListener("click", clearMyRecords);

renderSampleButtons();
loadHome();


// ============================================================
// Language switch + spoken results
// ============================================================
function setToggleText() {
  const w = document.getElementById("tableWrap"), b = document.getElementById("toggleTableBtn");
  if (w && b) b.textContent = t(w.hidden ? "view_records" : "hide_records");
}

function refreshForLanguage() {
  loadBusinessTypes();
  renderSampleButtons();
  loadHome();
  const active = document.querySelector(".leaf.is-active");
  if (active && active.id === "page-dashboard") loadDashboard();
  if (active && active.id === "page-risk") loadRiskAssessment();
}

document.querySelectorAll("[data-lang]").forEach(b => b.addEventListener("click", () => setLang(b.dataset.lang)));
document.querySelectorAll("[data-speak]").forEach(b => {
  if (!("speechSynthesis" in window)) { b.hidden = true; return; }
  b.addEventListener("click", () => speakText(SPEECH[b.dataset.speak] || ""));
});
initLanguageUI();
