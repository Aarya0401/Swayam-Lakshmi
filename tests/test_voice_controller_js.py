"""Browser voice entry must keep listening through pauses (it used to stop at the first pause).
Runs the real controller from static/js/app.js in node with a pretend Chrome recogniser."""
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
const block = src.slice(src.indexOf("// ---- voice controller: begin"), src.indexOf("// ---- voice controller: end"));
const create = new Function(block + "; return createVoiceController;")();

function setup(opts) {
  const log = { starts: 0, stops: 0, listening: [], transcripts: [], errors: [], done: [] };
  const rec = { start() { if (rec.throwOnStart) throw new Error("InvalidStateError"); log.starts++; rec.onstart && rec.onstart(); }, stop() { log.stops++; } };
  const clock = { t: 0 };
  const ctl = create(rec, {
    onListening: v => log.listening.push(v), onTranscript: t => log.transcripts.push(t),
    onError: e => log.errors.push(e), onDone: (t, f) => log.done.push([t, f]),
  }, Object.assign({ now: () => clock.t }, opts || {}));
  const say = (...parts) => rec.onresult({ results: parts.map(p => [{ transcript: p }]) });
  return { rec, ctl, log, clock, say };
}
const out = {};

{ // 1. a pause ends Chrome's session; we restart and join both halves
  const x = setup();
  x.ctl.toggle("mr-IN");
  out.continuous = x.rec.continuous === true && x.rec.lang === "mr-IN";
  x.say("30 banavle");
  x.rec.onend();                                    // Chrome stopped at the pause
  out.restartedAfterPause = x.log.starts === 2 && x.log.done.length === 0;
  x.say("25 vikle", " kimmat 100");
  x.ctl.toggle("mr-IN");                            // she presses the button
  x.rec.onend();
  out.joined = x.log.transcripts[x.log.transcripts.length - 1];
  out.stoppedByUser = x.log.stops === 1 && x.log.done.length === 1 && x.log.done[0][0] === out.joined && x.log.done[0][1] === false;
  out.notListeningAfter = x.ctl.isListening() === false && x.log.listening[x.log.listening.length - 1] === false;
}
{ // 2. "no-speech" is not an error to show; it restarts quietly
  const x = setup();
  x.ctl.toggle("hi-IN");
  x.rec.onerror({ error: "no-speech" }); x.rec.onend();
  out.noSpeechRestarts = x.log.errors.length === 0 && x.log.starts === 2;
}
{ // 3. microphone blocked: show the error once, do not restart, do not hide the error afterwards
  const x = setup();
  x.ctl.toggle("mr-IN");
  x.rec.onerror({ error: "not-allowed" }); x.rec.onend();
  out.blocked = x.log.errors.join() === "not-allowed" && x.log.starts === 1 && x.log.done.length === 1 && x.log.done[0][1] === true;
}
{ // 4. never listens forever
  const x = setup({ maxMs: 45000 });
  x.ctl.toggle("mr-IN");
  x.clock.t = 46000; x.rec.onend();
  out.maxTime = x.log.starts === 1 && x.log.done.length === 1;
}
{ // 5. start() refusing to start is reported, not thrown
  const x = setup();
  x.rec.throwOnStart = true;
  x.ctl.toggle("mr-IN");
  out.startFails = x.log.errors.join() === "start-failed" && x.ctl.isListening() === false;
}
{ // 6. a new press starts fresh (old words are not carried over)
  const x = setup();
  x.ctl.toggle("mr-IN"); x.say("old words"); x.ctl.toggle("mr-IN"); x.rec.onend();
  x.ctl.toggle("mr-IN"); x.say("new words");
  out.fresh = x.log.transcripts[x.log.transcripts.length - 1] === "new words";
}
{ // 7. interim results (the same words growing) are not duplicated
  const x = setup();
  x.ctl.toggle("mr-IN"); x.say("30"); x.say("30 banavle"); x.say("30 banavle", " 25 vikle");
  out.noDuplicates = x.log.transcripts[x.log.transcripts.length - 1] === "30 banavle 25 vikle";
}
console.log(JSON.stringify(out));
"""


def result():
    h = os.path.join(ROOT, "tests", "_voice_harness.js")
    open(h, "w").write(HARNESS)
    try:
        r = subprocess.run(["node", h, APP_JS], capture_output=True, text=True, timeout=30)
    finally:
        os.remove(h)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize("key", ["continuous", "restartedAfterPause", "joined", "stoppedByUser", "notListeningAfter",
                                 "noSpeechRestarts", "blocked", "maxTime", "startFails", "fresh", "noDuplicates"])
def test_voice_controller(key):
    out = result()
    expected = "30 banavle 25 vikle kimmat 100" if key == "joined" else True
    assert out[key] == expected, out
