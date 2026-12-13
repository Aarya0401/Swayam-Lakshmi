"""Guided voice entry: one question at a time, only a number is expected. Runs the real controller from static/js/app.js
with a pretend Chrome recogniser and pretend timers."""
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
const grab = n => src.slice(src.indexOf("// ---- " + n + ": begin"), src.indexOf("// ---- " + n + ": end"));
const create = new Function(grab("spoken numbers") + grab("guided voice") + "; return createGuidedController;")();

function setup(opts) {
  const log = { starts: 0, aborts: 0, questions: [], values: {}, heard: [], retries: 0, giveups: 0, done: 0, errors: [], stopped: 0, langs: [], listening: [] };
  const rec = { start() { if (rec.throwOnStart) throw new Error("InvalidStateError"); log.starts++; log.langs.push(rec.lang); }, abort() { log.aborts++; }, stop() { log.aborts++; } };
  const timers = new Map(); let nextId = 1;
  const clock = {
    setTimeout: (fn, ms) => { const id = nextId++; timers.set(id, fn); return id; },
    clearTimeout: id => timers.delete(id),
    runAll() { let guard = 0; while (timers.size && guard++ < 50) { const [id, fn] = timers.entries().next().value; timers.delete(id); fn(); } },
    pending: () => timers.size,
  };
  const ctl = create(rec, {
    getLang: () => "mr-IN",
    onQuestion: (f, i, n) => log.questions.push(f), onListening: v => log.listening.push(v),
    onHeard: (t, n) => log.heard.push(t), onValue: (f, n, t) => { log.values[f] = n; },
    onRetry: () => { log.retries++; }, onGiveUp: f => { log.giveups++; }, onDone: () => { log.done++; },
    onError: e => log.errors.push(e), onStopped: () => { log.stopped++; },
  }, Object.assign({}, clock, opts || {}));
  const say = text => { rec.onstart(); rec.onresult({ results: [[{ transcript: text }]] }); rec.onend(); };   // Chrome: result, then end
  return { rec, ctl, log, clock, say };
}
const out = {};

{ // 1. the happy path from the example: produced 20, sold 15, price 100, expenses 1000 (said as "twenty", "15", "hundred", "thousand")
  const x = setup();
  x.ctl.start();
  x.say("twenty"); x.clock.runAll();
  x.say("15"); x.clock.runAll();
  x.say("hundred"); x.clock.runAll();
  x.say("thousand"); x.clock.runAll();
  out.happyQuestions = x.log.questions.join();
  out.happyValues = JSON.stringify(x.log.values);
  out.happyDone = x.log.done === 1 && x.ctl.isActive() === false && x.log.starts === 4 && x.log.langs.every(l => l === "mr-IN");
}
{ // 2. a sentence with no number: it asks again, then accepts the next answer
  const x = setup();
  x.ctl.start();
  x.say("hello there"); x.clock.runAll();
  out.retryAsked = x.log.retries === 1 && x.log.starts === 2 && x.log.heard.length === 1;
  x.say("25"); x.clock.runAll();
  out.retryThenOk = x.log.values.quantityProduced === 25 && x.log.questions.length === 2;
}
{ // 3. silence three times in a row: gives up instead of looping for ever
  const x = setup({ maxTries: 3 });
  x.ctl.start();
  for (let i = 0; i < 3; i++) { x.rec.onstart(); x.rec.onerror({ error: "no-speech" }); x.rec.onend(); x.clock.runAll(); }
  out.giveUp = x.log.giveups === 1 && x.log.starts === 3 && x.ctl.isActive() === false && x.log.errors.length === 0;
}
{ // 4. skip while listening: the listening ends first, then the next question starts
  const x = setup();
  x.ctl.start(); x.rec.onstart();
  x.ctl.skip();
  out.skipAborted = x.log.aborts === 1 && x.log.starts === 1;
  x.rec.onend();                                     // Chrome ends the session after abort()
  out.skipNext = x.log.questions.join() === "quantityProduced,quantitySold" && x.log.starts === 2 && x.log.retries === 0;
}
{ // 5. "say again" re-asks the same question
  const x = setup();
  x.ctl.start(); x.say("twenty"); x.clock.runAll();          // now on question 2
  x.ctl.redo(); x.rec.onend(); x.clock.runAll();        // Chrome ends the session after abort()
  out.redoSame = x.log.questions.slice(-2).join() === "quantitySold,quantitySold";
}
{ // 6. stop: nothing starts afterwards, even if Chrome's end event arrives late
  const x = setup();
  x.ctl.start(); x.rec.onstart();
  x.ctl.stop(); x.rec.onend(); x.clock.runAll();
  out.stopQuiet = x.log.stopped === 1 && x.log.starts === 1 && x.ctl.isActive() === false && x.log.retries === 0 && x.clock.pending() === 0;
}
{ // 7. microphone blocked: tell the person once, do not keep trying
  const x = setup();
  x.ctl.start();
  x.rec.onerror({ error: "not-allowed" }); x.rec.onend(); x.clock.runAll();
  out.blocked = x.log.errors.join() === "not-allowed" && x.log.starts === 1 && x.ctl.isActive() === false;
}
{ // 8. start() refusing to start is reported, not thrown
  const x = setup();
  x.rec.throwOnStart = true;
  x.ctl.start();
  out.startFails = x.log.errors.join() === "start-failed" && x.ctl.isActive() === false;
}
{ // 9. a late answer after Stop is ignored
  const x = setup();
  x.ctl.start(); x.rec.onstart(); x.ctl.stop();
  x.rec.onresult({ results: [[{ transcript: "50" }]] });
  out.lateIgnored = Object.keys(x.log.values).length === 0;
}
console.log(JSON.stringify(out));
"""


def result():
    h = os.path.join(ROOT, "tests", "_guided_harness.js")
    open(h, "w").write(HARNESS)
    try:
        r = subprocess.run(["node", h, APP_JS], capture_output=True, text=True, timeout=30)
    finally:
        os.remove(h)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_happy_path_asks_four_questions_and_reads_20_15_100_1000():
    out = result()
    assert out["happyQuestions"] == "quantityProduced,quantitySold,sellingPrice,expenses"
    assert json.loads(out["happyValues"]) == {"quantityProduced": 20, "quantitySold": 15, "sellingPrice": 100, "expenses": 1000}
    assert out["happyDone"] is True


@pytest.mark.parametrize("key", ["retryAsked", "retryThenOk", "giveUp", "skipAborted", "skipNext", "redoSame",
                                 "stopQuiet", "blocked", "startFails", "lateIgnored"])
def test_guided_behaviour(key):
    out = result()
    assert out[key] is True, out
