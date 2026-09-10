// ============================================================
// Navigation
// ============================================================

const tabs = document.querySelectorAll(".tab");
const leaves = document.querySelectorAll(".leaf");

function goToPage(pageId) {
  tabs.forEach(t => t.classList.toggle("is-active", t.dataset.page === pageId));
  leaves.forEach(l => l.classList.toggle("is-active", l.id === `page-${pageId}`));

  if (pageId === "dashboard") loadDashboard();
  if (pageId === "risk") loadRiskAssessment();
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
  select.innerHTML = types.map(t => `<option value="${t}">${t}</option>`).join("");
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

    msg.textContent = "Business activity saved successfully!";
    msg.classList.remove("is-error");
    msg.hidden = false;
  } catch (err) {
    msg.textContent = err.message;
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
  const res = await fetch("/api/records");
  const records = await res.json();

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

  renderTable(records);
  renderCharts(records);
}

function renderTable(records) {
  const table = document.getElementById("recordsTable");
  const columns = Object.keys(records[0]);

  table.querySelector("thead tr").innerHTML =
    columns.map(c => `<th>${c.replace(/_/g, " ")}</th>`).join("");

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
}

// ============================================================
// Risk Assessment
// ============================================================

async function loadRiskAssessment() {
  const res = await fetch("/api/risk-assessment");
  const data = await res.json();

  const empty = document.getElementById("riskEmpty");
  const needMore = document.getElementById("riskNeedMore");
  const content = document.getElementById("riskContent");

  empty.hidden = true;
  needMore.hidden = true;
  content.hidden = true;

  if (data.status === "no_data") { empty.hidden = false; return; }
  if (data.status === "need_more_data") { needMore.hidden = false; return; }

  content.hidden = false;

  // Warnings first — the transparent, rule-based signal is the
  // primary thing shown, the model's band is secondary context.
  const list = document.getElementById("warningList");
  if (data.warnings.length === 0) {
    list.innerHTML = "<li>No major negative changes were detected compared with the previous record.</li>";
  } else {
    list.innerHTML = data.warnings.map(w => `<li>${w}</li>`).join("");
  }

  // Model output is a 3-band early signal (band/band_label from the
  // backend), not a hard yes/no — a borderline probability shouldn't
  // be shown with the same confidence as a clear-cut one.
  const banner = document.getElementById("riskBanner");
  const label = document.getElementById("riskLabel");

  const BAND_EMOJI = { stable: "🟢", watch: "🟡", at_risk: "🔴" };
  const BAND_CLASS = { stable: "is-stable", watch: "is-watch", at_risk: "is-at-risk" };

  const band = data.band || (data.prediction === 0 ? "stable" : "at_risk"); // fallback if an older payload shape ever shows up
  const bandLabel = data.band_label || (data.prediction === 0 ? "Stable Business Pattern" : "At-Risk Business Pattern");

  banner.className = "risk-banner " + (BAND_CLASS[band] || "is-watch");
  label.textContent = `${BAND_EMOJI[band] || "🟡"} ${bandLabel}`;

  document.getElementById("riskProb").textContent = (data.probability * 100).toFixed(0) + "%";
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
    micStatus.textContent = "Listening…";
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
    micStatus.textContent = `Error: ${event.error}. Try again or type manually.`;
  };

  recognition.onend = () => {
    isListening = false;
    micBtn.classList.remove("is-listening");
    micStatus.textContent = lastTranscript ? "Stopped." : "Not listening";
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
  micStatus.textContent = "Unsupported in this browser";
}

// ============================================================
// Init
// ============================================================

loadBusinessTypes();
updateSummary();
