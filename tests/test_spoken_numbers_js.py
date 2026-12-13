"""parseSpokenNumber (static/js/app.js): one number from whatever Chrome heard, never a guess."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_JS = os.path.join(ROOT, "static", "js", "app.js")
pytestmark = pytest.mark.skipif(not (shutil.which("node") and os.path.exists(APP_JS)), reason="needs node and static/js/app.js")

HARNESS = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8");
const block = src.slice(src.indexOf("// ---- spoken numbers: begin"), src.indexOf("// ---- spoken numbers: end"));
const api = new Function(block + "; return { parseSpokenNumber, HINDI_NUMBER_WORDS, MARATHI_NUMBER_WORDS, numberToken };")();
const phrases = JSON.parse(process.argv[3]);
const out = { parsed: phrases.map(p => api.parseSpokenNumber(p)) };
// the Hindi and Marathi tables must not disagree with each other, and every table has 100 distinct slots
const seen = {}; const conflicts = [];
for (const list of [api.HINDI_NUMBER_WORDS, api.MARATHI_NUMBER_WORDS]) {
  out["size" + list.length] = (out["size" + list.length] || 0) + 1;
  list.forEach((w, v) => { const k = api.numberToken(w); if (k in seen && seen[k] !== v) conflicts.push([k, seen[k], v]); seen[k] = v; });
}
out.conflicts = conflicts;
out.hindiRoundTrip = api.HINDI_NUMBER_WORDS.every((w, v) => api.parseSpokenNumber(w) === v);
out.marathiRoundTrip = api.MARATHI_NUMBER_WORDS.every((w, v) => api.parseSpokenNumber(w) === v);
console.log(JSON.stringify(out));
"""

CASES = [
    # English: what Chrome actually wrote in testing included lone "hundred" / "thousand" and "34 Price hundred expense thousand"
    ("20", 20), ("twenty", 20), ("twenty five", 25), ("twenty-five", 25), ("thirty four", 34), ("34", 34), ("fifteen", 15),
    ("hundred", 100), ("a hundred", 100), ("one hundred", 100), ("eight hundred", 800), ("price a hundred", 100),
    ("thousand", 1000), ("one thousand", 1000), ("rupees one thousand", 1000), ("two thousand five hundred", 2500),
    ("five hundred and fifty", 550), ("one hundred twenty five", 125), ("twenty five hundred", 2500), ("one lakh", 100000),
    ("1,800", 1800), ("1800", 1800), ("12,500", 12500), ("20 rupees", 20), ("2 thousand", 2000), ("5 hundred", 500),
    ("1.5 lakh", 150000), ("zero", 0), ("0", 0),
    ("34 Price hundred expense thousand", 34),          # only the first number is read
    ("twenty fifteen", 20), ("20 5", 20),               # two numbers in a row: the first one, never a made-up sum
    ("hello", None), ("", None), ("papad", None), ("rupees", None),
    # Hindi
    ("बीस", 20), ("पच्चीस", 25), ("पंद्रह", 15), ("सौ", 100), ("एक सौ पचास", 150), ("दो सौ", 200), ("पाँच सौ", 500),
    ("हजार", 1000), ("हज़ार", 1000), ("दो हजार पांच सौ", 2500), ("तीस रुपये", 30), ("२०", 20), ("२५ रुपये", 25), ("1,800 रुपये", 1800),
    # Marathi
    ("वीस", 20), ("पंधरा", 15), ("पंचवीस", 25), ("चौतीस", 34), ("शंभर", 100), ("आठशे", 800), ("दोनशे", 200), ("पाचशे", 500),
    ("एक हजार", 1000), ("दोन हजार", 2000), ("दहा", 10), ("नऊ", 9), ("२० डबे", 20), ("खर्च आठशे रुपये", 800),
]


def run(phrases):
    h = os.path.join(ROOT, "tests", "_numbers_harness.js")
    open(h, "w").write(HARNESS)
    try:
        r = subprocess.run(["node", h, APP_JS, json.dumps(phrases)], capture_output=True, text=True, timeout=30)
    finally:
        os.remove(h)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_every_phrase():
    out = run([c[0] for c in CASES])
    wrong = [(p, want, got) for (p, want), got in zip(CASES, out["parsed"]) if want != got]
    assert wrong == []


def test_word_tables_are_complete_and_consistent():
    out = run(["x"])
    assert out["size100"] == 2                      # Hindi and Marathi each list 0 to 99
    assert out["conflicts"] == []                   # no word means two different numbers
    assert out["hindiRoundTrip"] and out["marathiRoundTrip"]
