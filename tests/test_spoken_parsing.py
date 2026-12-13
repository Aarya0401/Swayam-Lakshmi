"""A spoken sentence must put each number in the right box: on the web page (JavaScript) and on the server (Python),
with identical answers."""
import json
import os
import shutil
import subprocess

import pytest

from services.transaction_service import extract_transaction_from_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_JS = os.path.join(ROOT, "static", "js", "app.js")

P, S, PR, E = "quantity_produced", "quantity_sold", "selling_price", "expenses"

CASES = [
    # the sentence from the real test: Chrome wrote "produce" (not "produced") and "Buffered" for "papad"
    ("Buffered produce 30 sold 25 Selling price 100 total expense 1800",
     {"business_type": "Papad", P: 30, S: 25, PR: 100, E: 1800}),
    ("papad produced 30 sold 25 price 100 expenses 1800", {"business_type": "Papad", P: 30, S: 25, PR: 100, E: 1800}),
    ("tiffin made 40 sold 38 price 80 cost 2500", {"business_type": "Tiffin", P: 40, S: 38, PR: 80, E: 2500}),
    ("30 produced 25 sold 100 price 1800 expenses", {P: 30, S: 25, PR: 100, E: 1800}),          # number first
    ("20 डबे बनवले 15 विकले 100 रुपये किंमत 800 रुपये खर्च", {"business_type": "Tiffin", P: 20, S: 15, PR: 100, E: 800}),
    ("20 डिब्बे बनाए 15 बिके 100 रुपये कीमत 800 रुपये खर्च", {"business_type": "Tiffin", P: 20, S: 15, PR: 100, E: 800}),
    ("३० बनवले २५ विकले १०० किंमत १८०० खर्च", {P: 30, S: 25, PR: 100, E: 1800}),                # Devanagari digits
    ("पापड ३० बनवले २५ विकले किंमत १०० खर्च १८००", {"business_type": "Papad", P: 30, S: 25, PR: 100, E: 1800}),
    ("30 25 100 1800", {P: 30, S: 25, PR: 100, E: 1800}),                                      # no words: spoken order
    ("sold 25 expenses 1800", {S: 25, E: 1800}),                                               # only what was said
    ("papad produced 30 sold 25 price 100.5 expenses 1800.75", {"business_type": "Papad", P: 30, S: 25, PR: 100.5, E: 1800.75}),
    ("papad produced 30 sold 25 price 100 expenses 1,800", {"business_type": "Papad", P: 30, S: 25, PR: 100, E: 1800}),
    ("papad produced 3,000 sold 2,500 price 100 expenses 1,25,000", {"business_type": "Papad", P: 3000, S: 2500, PR: 100, E: 125000}),
    ("30,25 100 1800", {P: 30, S: 25, PR: 100, E: 1800}),                                      # "30,25" is two numbers, not 3025
    ("hello there", {}),
    ("", {}),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_server_puts_each_number_in_the_right_box(text, expected):
    fields, missing = extract_transaction_from_text(text)
    assert fields == {k: float(v) if k != "business_type" else v for k, v in expected.items()}
    assert set(missing) == {"business_type", P, S, PR, E} - set(expected)


JS_HARNESS = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8");
const block = src.slice(src.indexOf("// ---- voice parsing: begin"), src.indexOf("// ---- voice parsing: end"));
const parse = new Function(block + "; return parseSpokenEntry;")();
const names = { businessType: "business_type", quantityProduced: "quantity_produced", quantitySold: "quantity_sold", sellingPrice: "selling_price", expenses: "expenses" };
const out = JSON.parse(process.argv[3]).map(t => {
  const r = parse(t), o = {};
  for (const [k, v] of Object.entries(r)) if (v !== null && v !== undefined) o[names[k]] = v;
  return o;
});
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not (shutil.which("node") and os.path.exists(APP_JS)), reason="needs node and static/js/app.js")
def test_the_web_page_and_the_server_agree_on_every_sentence():
    h = os.path.join(ROOT, "tests", "_parse_harness.js")
    open(h, "w").write(JS_HARNESS)
    try:
        r = subprocess.run(["node", h, APP_JS, json.dumps([c[0] for c in CASES])], capture_output=True, text=True, timeout=30)
    finally:
        os.remove(h)
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    for (text, expected), got in zip(CASES, js):
        want = {k: (float(v) if k != "business_type" else v) for k, v in expected.items()}
        assert {k: (float(v) if k != "business_type" else v) for k, v in got.items()} == want, text
