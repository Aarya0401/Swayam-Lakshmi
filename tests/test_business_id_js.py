"""The web page's phone+PIN business id: hash must equal Python's SHA-256, and the prompts must behave.
Runs the real block from static/js/app.js in node (skipped if node is not installed)."""
import hashlib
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
const block = src.slice(src.indexOf("// ---- business id: begin"), src.indexOf("// ---- business id: end"));
const sc = JSON.parse(process.argv[3]);
const store = Object.assign({}, sc.storage || {});
const log = { prompts: [], alerts: [], confirms: [] };
const confirms = (sc.confirms || []).slice();
const answers = (sc.answers || []).slice();
const localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; } };
const t = k => k;
const prompt = k => { log.prompts.push(k); if (!answers.length) throw new Error("ran out of answers"); return answers.shift(); };
const alert = k => log.alerts.push(k);
const confirm = k => { log.confirms.push(k); return confirms.length ? confirms.shift() : true; };
const fn = new Function("localStorage", "t", "prompt", "alert", "confirm", block + "; return {sha256Hex, makeBusinessId, getBusinessId};");
const api = fn(localStorage, t, prompt, alert, confirm);
const out = {};
if (sc.hash) out.hashes = sc.hash.map(s => api.sha256Hex(s));
if (sc.make) out.ids = sc.make.map(([p, n]) => api.makeBusinessId(p, n));
if (sc.run) { out.id = api.getBusinessId(); out.store = store; }
out.log = log;
console.log(JSON.stringify(out));
"""


def run(scenario):
    h = os.path.join(ROOT, "tests", "_harness.js")
    open(h, "w").write(HARNESS)
    try:
        r = subprocess.run(["node", h, APP_JS, json.dumps(scenario)], capture_output=True, text=True, timeout=30)
    finally:
        os.remove(h)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def py_id(phone, pin):
    digits = "".join(c for c in phone if c.isdigit())
    return "u_" + hashlib.sha256(f"swayam-lakshmi:{digits}:{pin}".encode()).hexdigest()


def test_sha256_matches_python_for_many_inputs():
    samples = ["", "abc", "a" * 55, "a" * 56, "a" * 63, "a" * 64, "a" * 65, "a" * 1000, "मराठी पिन ₹ 123456", "swayam-lakshmi:9876543210:123456"]
    got = run({"hash": samples})["hashes"]
    assert got == [hashlib.sha256(s.encode("utf-8")).hexdigest() for s in samples]


def test_id_matches_python_tool_and_ignores_phone_formatting():
    ids = run({"make": [["9876543210", "123456"], ["+91 98765-43210", "123456"], ["(022) 2555 1234", "000042"]]})["ids"]
    assert ids[0] == py_id("9876543210", "123456")
    assert ids[1] == py_id("919876543210", "123456")          # country code is part of the number, formatting is not
    assert ids[2] == py_id("02225551234", "000042")
    from tools.make_business_id import make_business_id
    assert ids[0] == make_business_id("9876543210", "123456")


def test_first_visit_asks_phone_then_pin_and_stores_only_the_hash():
    out = run({"run": True, "answers": ["9876543210", "123456"]})
    assert out["id"] == py_id("9876543210", "123456")
    assert out["log"]["prompts"] == ["prompt_phone", "prompt_pin"]
    stored = json.dumps(out["store"])
    assert "9876543210" not in stored and "123456" not in stored


def test_returning_visit_does_not_ask_again():
    saved = py_id("9876543210", "123456")
    out = run({"run": True, "storage": {"swayamLakshmiBusinessId": saved}, "answers": []})
    assert out["id"] == saved and out["log"]["prompts"] == []


def test_old_phone_number_id_is_upgraded_not_trusted():
    out = run({"run": True, "storage": {"swayamLakshmiBusinessId": "9876543210"}, "answers": ["9876543210", "654321"]})
    assert out["id"] == py_id("9876543210", "654321") and out["log"]["prompts"] == ["prompt_phone", "prompt_pin"]


def test_bad_phone_and_bad_pin_are_rejected_then_accepted():
    out = run({"run": True, "answers": ["12345", "9876543210", "12345", "abcdef", "123456"]})
    assert out["id"] == py_id("9876543210", "123456")
    assert out["log"]["alerts"] == ["prompt_phone_bad", "prompt_pin_bad", "prompt_pin_bad"]


def test_cancelling_the_pin_goes_back_to_the_phone_question():
    out = run({"run": True, "answers": ["9876543210", None, "9876543210", "123456"]})
    assert out["id"] == py_id("9876543210", "123456")
    assert out["log"]["prompts"] == ["prompt_phone", "prompt_pin", "prompt_phone", "prompt_pin"]


def test_consent_is_asked_after_the_pin_and_stored_only_if_accepted():
    out = run({"run": True, "answers": ["9876543210", "123456"]})
    assert out["log"]["confirms"] == ["consent_text"] and out["id"] == py_id("9876543210", "123456")


def test_declining_consent_saves_nothing_and_starts_again():
    out = run({"run": True, "confirms": [False, True], "answers": ["9876543210", "123456", "9876543210", "123456"]})
    assert out["log"]["confirms"] == ["consent_text", "consent_text"]
    assert out["log"]["prompts"] == ["prompt_phone", "prompt_pin", "prompt_phone", "prompt_pin"]
    assert out["id"] == py_id("9876543210", "123456")


def test_consent_text_exists_in_all_three_languages_and_names_the_delete_button():
    import re
    js = open(os.path.join(ROOT, "static", "js", "i18n.js"), encoding="utf-8").read()
    line = re.search(r"^  consent_text: \[(.*)\],\s*$", js, re.M).group(1)
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', line)
    assert len(parts) == 3 and all(len(p) > 120 for p in parts)
    assert "माझ्या नोंदी पुसा" in parts[0] and "मेरी एंट्री मिटाएँ" in parts[1] and "clear my records" in parts[2]
