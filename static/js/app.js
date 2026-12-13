// ============================================================
// Business identity: hash of phone number + PIN (see the block below).
// ============================================================

// Escape anything that came from the server before putting it inside HTML.
function esc(v) {
  return String(v).replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

// ---- business id: begin
// A business is identified by a hash of phone number + 6-digit PIN, so a phone number alone no longer
// opens anyone's records and no phone number is stored in the ledger or in this browser.
// This is a light protection (like a shared secret), not a full login: use a real login (OTP) before wide use.

// Plain-JS SHA-256 (synchronous, and works on http:// pages where crypto.subtle is unavailable).
function sha256Hex(str) {
  const K = [
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];
  const bytes = Array.from(new TextEncoder().encode(str));
  const bitLen = bytes.length * 8;
  bytes.push(0x80);
  while (bytes.length % 64 !== 56) bytes.push(0);
  const hi = Math.floor(bitLen / 0x100000000), lo = bitLen >>> 0;
  for (let i = 3; i >= 0; i--) bytes.push((hi >>> (i * 8)) & 0xff);
  for (let i = 3; i >= 0; i--) bytes.push((lo >>> (i * 8)) & 0xff);
  let h = [
  0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
  ];
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  for (let off = 0; off < bytes.length; off += 64) {
    const w = new Array(64);
    for (let i = 0; i < 16; i++) {
      w[i] = (bytes[off + 4 * i] << 24) | (bytes[off + 4 * i + 1] << 16) | (bytes[off + 4 * i + 2] << 8) | bytes[off + 4 * i + 3];
    }
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
    }
    let [a, b, c, d, e, f, g, hh] = h;
    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const t1 = (hh + S1 + ch + K[i] + w[i]) | 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (S0 + maj) | 0;
      hh = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
    }
    h = [(h[0] + a) | 0, (h[1] + b) | 0, (h[2] + c) | 0, (h[3] + d) | 0, (h[4] + e) | 0, (h[5] + f) | 0, (h[6] + g) | 0, (h[7] + hh) | 0];
  }
  return h.map(x => (x >>> 0).toString(16).padStart(8, "0")).join("");
}

const BUSINESS_ID_KEY = "swayamLakshmiBusinessId";
const BUSINESS_ID_RE = /^u_[0-9a-f]{64}$/;

// digits only, so "+91 98765-43210" and "919876543210" give the same id
function phoneDigits(raw) { return String(raw).replace(/\D/g, ""); }

function makeBusinessId(phone, pin) {
  return "u_" + sha256Hex("swayam-lakshmi:" + phoneDigits(phone) + ":" + pin);
}

function getBusinessId() {
  const saved = localStorage.getItem(BUSINESS_ID_KEY);
  if (saved && BUSINESS_ID_RE.test(saved)) return saved;
  // First visit, or an old phone-number id from before the PIN existed: ask once, then keep only the hash.
  while (true) {
    const phone = prompt(t("prompt_phone"));
    if (phone === null) continue;
    if (!/^\d{8,15}$/.test(phoneDigits(phone))) { alert(t("prompt_phone_bad")); continue; }
    while (true) {
      const pin = prompt(t("prompt_pin"));
      if (pin === null) break;                       // cancelled: go back and ask for the phone number again
      if (!/^\d{6}$/.test(pin.trim())) { alert(t("prompt_pin_bad")); continue; }   // wrong PIN: ask only the PIN again
      if (!confirm(t("consent_text"))) break;          // she said no: nothing is saved, ask again from the start
      const id = makeBusinessId(phone, pin.trim());
      localStorage.setItem(BUSINESS_ID_KEY, id);
      return id;
    }
  }
}
// ---- business id: end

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
    columns.map(c => `<th>${esc(colLabel(c))}</th>`).join("");

  table.querySelector("tbody").innerHTML = records.map(r =>
    `<tr>${columns.map(c => {
      const val = r[c];
      const display = typeof val === "number" ? Math.round(val * 100) / 100 : val;
      return `<td>${esc(display)}</td>`;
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
      const title = key ? t(key) : esc(w);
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

const guidedStart = document.getElementById("guidedStart");
const guidedPanel = document.getElementById("guidedPanel");
const guidedProgress = document.getElementById("guidedProgress");
const guidedQuestion = document.getElementById("guidedQuestion");
const guidedStatus = document.getElementById("guidedStatus");
const guidedHeard = document.getElementById("guidedHeard");
const guidedAgain = document.getElementById("guidedAgain");
const guidedSkip = document.getElementById("guidedSkip");
const guidedStop = document.getElementById("guidedStop");
const GUIDED_QUESTION_KEYS = { quantityProduced: "guided_q_produced", quantitySold: "guided_q_sold", sellingPrice: "guided_q_price", expenses: "guided_q_expenses" };
const GUIDED_INPUTS = { quantityProduced: qProduced, quantitySold: qSold, sellingPrice: price, expenses: expensesInput };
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

// ---- voice parsing: begin
// Turns a spoken sentence into the form fields. Each field is linked to the number CLOSEST to one of its words (before or
// after it: "produced 30" or "30 produced"), choosing the overall best fit, and every number is used once. (The old rule
// looked 20 characters both ways at every number, so "30 sold" could steal the number that belonged to "produce 30".)
const BUSINESS_TYPE_KEYWORDS = {
  Tiffin: ["tiffin", "tifin", "डबा", "डबे", "डिब्बा", "डिब्बे", "जेवण", "टिफिन"],
  Pickle: ["pickle", "achar", "aachar", "लोणचं", "लोणचे", "अचार", "आचार"],
  Papad: ["papad", "papar", "papadum", "buffered", "पापड", "पापड़"],
  Snacks: ["snacks", "snack", "farsan", "नाश्ता", "फराळ", "खाऊ"],
};

const FIELD_KEYWORDS = {
  quantityProduced: ["produced", "produce", "made", "prepared", "banavl", "banavle", "बनवले", "बनवल", "तयार", "बनाए", "बनाया"],
  quantitySold: ["sold", "sales", "sale", "vikl", "vikle", "विकले", "विकल", "बेचे", "बेचा", "बिके", "बिका"],
  sellingPrice: ["price", "rate", "kimmat", "किंमत", "दर", "भाव", "कीमत"],
  expenses: ["expenses", "expense", "expenditure", "cost", "kharch", "खर्चा", "खर्च"],
};
const FIELD_ORDER = ["quantityProduced", "quantitySold", "sellingPrice", "expenses"];
const MAX_WORD_GAP = 25;   // a number further than this from a word is not linked to it

function normalizeSpoken(text) {
  return String(text).replace(/[०-९]/g, ch => String("०१२३४५६७८९".indexOf(ch))).toLowerCase();
}

function detectBusinessType(text) {
  const lower = normalizeSpoken(text);
  for (const [type, keywords] of Object.entries(BUSINESS_TYPE_KEYWORDS)) {
    if (keywords.some(k => lower.includes(k.toLowerCase()))) return type;
  }
  return null;
}

// For every field, how far (in characters) is each number from the nearest word of that field, before OR after it?
// Then choose the assignment that links the most fields, and among those the smallest total distance, using each number once.
function bestAssignment(numbers, words) {
  const gaps = {};
  for (const f of FIELD_ORDER) gaps[f] = {};
  for (const w of words) {
    numbers.forEach((n, i) => {
      const g = n.start >= w.end ? n.start - w.end : (w.start >= n.end ? w.start - n.end : -1);
      if (g >= 0 && g <= MAX_WORD_GAP && (gaps[w.field][i] === undefined || g < gaps[w.field][i])) gaps[w.field][i] = g;
    });
  }
  let best = { matched: -1, total: 0, pick: {} };
  const used = new Set();
  const pick = {};
  const walk = (k, matched, total) => {
    if (k === FIELD_ORDER.length) {
      if (matched > best.matched || (matched === best.matched && total < best.total)) best = { matched, total, pick: Object.assign({}, pick) };
      return;
    }
    const f = FIELD_ORDER[k];
    for (const i of Object.keys(gaps[f]).map(Number).sort((x, y) => x - y)) {
      if (used.has(i)) continue;
      used.add(i); pick[f] = i;
      walk(k + 1, matched + 1, total + gaps[f][i]);
      used.delete(i); delete pick[f];
    }
    walk(k + 1, matched, total);                 // this field stays unmatched
  };
  walk(0, 0, 0);
  return best.pick;
}

function parseSpokenEntry(text) {
  const lower = normalizeSpoken(text);
  const numbers = [];
  // plain numbers, or with thousands commas as Chrome sometimes writes them: 1,800  12,500  1,25,000
  const re = /\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?/g;
  let m;
  while ((m = re.exec(lower)) !== null) numbers.push({ value: parseFloat(m[0].replace(/,/g, "")), start: m.index, end: m.index + m[0].length });

  const words = [];
  for (const [field, keywords] of Object.entries(FIELD_KEYWORDS)) {
    for (const k of keywords) {
      const kw = k.toLowerCase();
      let from = 0, at;
      while ((at = lower.indexOf(kw, from)) !== -1) { words.push({ field, start: at, end: at + kw.length }); from = at + 1; }
    }
  }

  const pick = bestAssignment(numbers, words);
  const used = new Set(Object.values(pick));
  const result = { businessType: detectBusinessType(text) };
  for (const [field, i] of Object.entries(pick)) result[field] = numbers[i].value;
  // fields no word pointed at: take the numbers nobody used, in the order they were spoken
  const leftovers = numbers.filter((_, i) => !used.has(i));
  let next = 0;
  for (const field of FIELD_ORDER) {
    if (result[field] === undefined && next < leftovers.length) result[field] = leftovers[next++].value;
  }
  return result;
}
// ---- voice parsing: end

function applyTranscriptToForm(text) {
  const parsed = parseSpokenEntry(text);
  if (parsed.businessType) document.getElementById("businessType").value = parsed.businessType;
  const targets = { quantityProduced: qProduced, quantitySold: qSold, sellingPrice: price, expenses: expensesInput };
  for (const [field, el] of Object.entries(targets)) {
    if (parsed[field] !== undefined) el.value = parsed[field];
  }
  updateSummary();
}

// ---- voice controller: begin
// Chrome's recogniser stops at the first pause when continuous is false, and it also ends a session by itself now and then.
// This keeps listening until the person presses the button again (or maxMs passes): when Chrome ends a session it starts a
// new one and joins what was heard before, so a sentence with pauses between the numbers is not cut off.
function createVoiceController(rec, hooks, opts) {
  const maxMs = (opts && opts.maxMs) || 45000;
  const now = (opts && opts.now) || (() => Date.now());
  let wanted = false, failed = false, startedAt = 0, committed = "", session = "";
  const joined = () => (committed + " " + session).trim();

  rec.continuous = true;
  rec.interimResults = true;
  rec.maxAlternatives = 1;

  rec.onstart = () => hooks.onListening(true);
  rec.onresult = (event) => {
    let text = "";
    for (let i = 0; i < event.results.length; i++) text += event.results[i][0].transcript;
    session = text;
    hooks.onTranscript(joined());
  };
  rec.onerror = (event) => {
    const e = event && event.error;
    if (e === "no-speech" || e === "aborted") return;        // normal; onend decides whether to restart
    wanted = false;
    failed = true;
    hooks.onError(e);
  };
  rec.onend = () => {
    committed = joined();
    session = "";
    if (wanted && now() - startedAt < maxMs) {
      try { rec.start(); return; } catch (err) { /* could not restart: finish below */ }
    }
    wanted = false;
    hooks.onListening(false);
    hooks.onDone(committed, failed);
  };

  return {
    toggle(lang) {
      if (wanted) { wanted = false; rec.stop(); return; }
      wanted = true; failed = false; committed = ""; session = ""; startedAt = now();
      rec.lang = lang;
      try { rec.start(); } catch (err) { wanted = false; failed = true; hooks.onError("start-failed"); }
    },
    isListening() { return wanted; },
  };
}
// ---- voice controller: end

// ---- spoken numbers: begin
// Reads ONE number from what Chrome heard: digits ("1,800", "२०", "2 thousand") or number words in English, Hindi and
// Marathi ("twenty five", "hundred", "बीस", "पंधरा", "आठशे"). Returns null when there is no number: it never guesses.
// The Hindi and Marathi word lists are a best effort; if Chrome writes a word that is not in them the page just asks again.
const HINDI_NUMBER_WORDS = ["शून्य", "एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सरसठ", "अड़सठ", "उनहत्तर", "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उन्यासी", "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी", "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पंचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे"];
const MARATHI_NUMBER_WORDS = ["शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ", "दहा", "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा", "अठरा", "एकोणीस", "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस", "सत्तावीस", "अठ्ठावीस", "एकोणतीस", "तीस", "एकतीस", "बत्तीस", "तेहेतीस", "चौतीस", "पस्तीस", "छत्तीस", "सदतीस", "अडतीस", "एकोणचाळीस", "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस", "सेहेचाळीस", "सत्तेचाळीस", "अठ्ठेचाळीस", "एकोणपन्नास", "पन्नास", "एकावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न", "छपन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ", "साठ", "एकसष्ट", "बासष्ट", "त्रेसष्ट", "चौसष्ट", "पासष्ट", "सहासष्ट", "सदुसष्ट", "अडुसष्ट", "एकोणसत्तर", "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौऱ्याहत्तर", "पंच्याहत्तर", "शहात्तर", "सत्त्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी", "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी", "शहाऐंशी", "सत्त्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद", "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव", "शहाण्णव", "सत्त्याण्णव", "अठ्ठ्याण्णव", "नव्व्याण्णव"];
const ENGLISH_NUMBER_WORDS = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12,
  thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19,
  twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90,
};
const HUNDRED_WORDS = ["hundred", "hundreds", "सौ", "सो", "शे"];
const BIG_NUMBER_WORDS = { thousand: 1000, thousands: 1000, "हजार": 1000, lakh: 100000, lakhs: 100000, "लाख": 100000, crore: 10000000, crores: 10000000, "करोड": 10000000 };

// one spelling for the same Hindi/Marathi word: no nukta dots, chandrabindu written as anusvara
function numberToken(w) {
  return String(w).toLowerCase().replace(/\u093c/g, "").replace(/\u0901/g, "\u0902");
}
const NUMBER_TABLE = (() => {
  const m = {};
  for (const [w, v] of Object.entries(ENGLISH_NUMBER_WORDS)) m[w] = v;
  HINDI_NUMBER_WORDS.forEach((w, v) => { m[numberToken(w)] = v; });
  MARATHI_NUMBER_WORDS.forEach((w, v) => { m[numberToken(w)] = v; });
  m[numberToken("शंभर")] = 100;       // Marathi "one hundred" as a single word
  return m;
})();
const NUMBER_TOKEN_RE = /\d[\d,]*(?:\.\d+)?|[\p{L}\p{M}]+/gu;

function parseSpokenNumber(text) {
  const plain = String(text).replace(/[०-९]/g, ch => String("०१२३४५६७८९".indexOf(ch)));
  const tokens = plain.match(NUMBER_TOKEN_RE) || [];
  let total = 0, current = 0, any = false, prev = null;     // prev: digit | unit | tens | hundred | big
  for (let i = 0; i < tokens.length; i++) {
    const raw = tokens[i];
    const tk = numberToken(raw);
    const isNumberHere = /^\d/.test(raw);
    const nextTk = i + 1 < tokens.length ? numberToken(tokens[i + 1]) : "";
    const nextIsMultiplier = HUNDRED_WORDS.includes(nextTk) || BIG_NUMBER_WORDS[nextTk] !== undefined;
    const startsNew = !any || prev === "hundred" || prev === "big";

    if (isNumberHere) {
      if (any) break;
      current = parseFloat(raw.replace(/,/g, ""));
      any = true; prev = "digit";
    } else if (tk === "a" && nextIsMultiplier && !any) {
      current = 1; any = true; prev = "unit";
    } else if (tk === "and" && any) {
      continue;
    } else if (NUMBER_TABLE[tk] !== undefined) {
      const v = NUMBER_TABLE[tk];
      const englishTens = ENGLISH_NUMBER_WORDS[tk] !== undefined && v >= 20 && v % 10 === 0;
      if (startsNew || (prev === "tens" && v < 10)) {
        current += v; any = true; prev = englishTens ? "tens" : "unit";
      } else break;
    } else if (HUNDRED_WORDS.includes(tk)) {
      if (!any) { current = 100; any = true; } else current = (current || 1) * 100;
      prev = "hundred";
    } else if (BIG_NUMBER_WORDS[tk] !== undefined) {
      total += (current || 1) * BIG_NUMBER_WORDS[tk];
      current = 0; any = true; prev = "big";
    } else if (tk.endsWith("शे") && NUMBER_TABLE[tk.slice(0, -2)] !== undefined && startsNew) {
      current += NUMBER_TABLE[tk.slice(0, -2)] * 100;          // Marathi "आठशे" = 800
      any = true; prev = "hundred";
    } else if (any) {
      break;                                                    // a word that is not part of the number: stop
    }
  }
  return any ? total + current : null;
}
// ---- spoken numbers: end

// ---- guided voice: begin
// Asks one question at a time and listens for ONE answer (a number). Much more reliable than a whole sentence, because
// nothing has to be guessed about which number belongs to which field.
const GUIDED_FIELDS = ["quantityProduced", "quantitySold", "sellingPrice", "expenses"];

function createGuidedController(rec, hooks, opts) {
  const o = opts || {};
  const maxTries = o.maxTries || 3;
  const advanceMs = o.advanceMs === undefined ? 1200 : o.advanceMs;
  const retryMs = o.retryMs === undefined ? 500 : o.retryMs;
  const later = o.setTimeout || ((fn, ms) => setTimeout(fn, ms));
  const cancel = o.clearTimeout || (id => clearTimeout(id));
  let active = false, running = false, step = 0, tries = 0, gotNumber = false, timer = null, afterEnd = null;

  rec.continuous = false;
  rec.interimResults = false;
  rec.maxAlternatives = 1;

  const clearTimer = () => { if (timer !== null) { cancel(timer); timer = null; } };
  const schedule = (fn, ms) => { clearTimer(); timer = later(() => { timer = null; fn(); }, ms); };

  function listen() {
    if (!active) return;
    if (running) { afterEnd = listen; return; }          // the previous listening has not ended yet
    gotNumber = false;
    try {
      rec.lang = hooks.getLang();
      running = true;
      rec.start();
    } catch (err) {
      running = false; active = false;
      hooks.onError("start-failed");
    }
  }
  function ask() {
    tries = 0;
    hooks.onQuestion(GUIDED_FIELDS[step], step, GUIDED_FIELDS.length);
    listen();
  }
  function next() {
    step += 1;
    if (step >= GUIDED_FIELDS.length) { active = false; hooks.onDone(); return; }
    ask();
  }
  function stopThen(fn) {                                  // end any listening in progress, then do fn
    clearTimer();
    if (!running) { if (fn) fn(); return; }
    afterEnd = fn || null;
    try { rec.abort(); } catch (e) { try { rec.stop(); } catch (e2) { /* nothing to stop */ } }
  }

  rec.onstart = () => hooks.onListening(true);
  rec.onresult = (event) => {
    if (!active) return;
    const first = event && event.results && event.results[0] && event.results[0][0];
    const text = (first && first.transcript) || "";
    const n = parseSpokenNumber(text);
    if (n === null) { hooks.onHeard(text, null); return; }   // onend will ask again
    gotNumber = true;
    hooks.onValue(GUIDED_FIELDS[step], n, text);
    schedule(next, advanceMs);
  };
  rec.onerror = (event) => {
    const e = event && event.error;
    if (e === "no-speech" || e === "aborted") return;        // handled in onend
    active = false;
    clearTimer();
    hooks.onError(e);
  };
  rec.onend = () => {
    running = false;
    hooks.onListening(false);
    if (afterEnd) { const f = afterEnd; afterEnd = null; f(); return; }
    if (active && !gotNumber) {
      tries += 1;
      if (tries >= maxTries) { active = false; hooks.onGiveUp(GUIDED_FIELDS[step]); return; }
      hooks.onRetry(GUIDED_FIELDS[step]);
      schedule(listen, retryMs);
    }
  };

  return {
    start() { active = true; step = 0; stopThen(ask); },
    redo() { if (active) stopThen(() => { if (active) ask(); }); },
    skip() { if (active) stopThen(() => { if (active) next(); }); },
    stop() { active = false; stopThen(null); hooks.onStopped(); },
    isActive() { return active; },
  };
}
// ---- guided voice: end

if (SpeechRecognitionAPI) {
  recognition = new SpeechRecognitionAPI();
  const voice = createVoiceController(recognition, {
    onListening(on) {
      isListening = on;
      micBtn.classList.toggle("is-listening", on);
      if (on) micStatus.textContent = t("mic_listening");
    },
    onTranscript(text) {
      lastTranscript = text;
      transcriptText.textContent = text;
      voiceTranscript.hidden = false;
    },
    onError(e) { micStatus.textContent = t("mic_error", { e }); },
    onDone(text, failed) { if (!failed) micStatus.textContent = t(text ? "mic_stopped" : "mic_idle"); },
  });

  micBtn.addEventListener("click", () => {
    if (!voice.isListening()) lastTranscript = "";
    voice.toggle(voiceLang.value);
  });

  applyTranscriptBtn.addEventListener("click", () => {
    if (lastTranscript) applyTranscriptToForm(lastTranscript);
  });

  // ----- guided voice entry: one question at a time, the person only says a number -----
  const guided = createGuidedController(new SpeechRecognitionAPI(), {
    getLang: () => voiceLang.value,
    onQuestion(field, i, n) {
      guidedPanel.hidden = false;
      guidedProgress.textContent = (i + 1) + " / " + n;
      guidedQuestion.textContent = t(GUIDED_QUESTION_KEYS[field]);
      guidedHeard.textContent = "";
      GUIDED_INPUTS[field].focus();
    },
    onListening(on) {
      guidedPanel.classList.toggle("is-listening", on);
      guidedStatus.textContent = on ? t("guided_listening") : "";
    },
    onHeard(text) { guidedHeard.textContent = t("guided_not_understood", { text }); },
    onValue(field, n, text) {
      GUIDED_INPUTS[field].value = n;
      guidedHeard.textContent = t("guided_heard", { text, n });
      updateSummary();
    },
    onRetry() { guidedHeard.textContent = t("guided_retry"); },
    onGiveUp() { guidedHeard.textContent = t("guided_giveup"); guidedStart.hidden = false; },
    onDone() { guidedHeard.textContent = t("guided_done"); guidedQuestion.textContent = ""; guidedStart.hidden = false; },
    onError(e) { guidedHeard.textContent = t("mic_error", { e }); guidedStart.hidden = false; },
    onStopped() { guidedPanel.hidden = true; guidedStart.hidden = false; },
  });
  guidedStart.addEventListener("click", () => { guidedStart.hidden = true; guided.start(); });
  guidedAgain.addEventListener("click", () => guided.redo());
  guidedSkip.addEventListener("click", () => guided.skip());
  guidedStop.addEventListener("click", () => guided.stop());
} else {
  guidedStart.disabled = true;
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
