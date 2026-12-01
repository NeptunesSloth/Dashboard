"""Speech stays on the device: voices.js is the only file that touches speechSynthesis, and it only ever
uses voices with ``localService === true``. (tests/smoke_browser.py checks the same in a real browser, with a
remote and a local voice offered for each language.)

The voice picker (Settings, Voices): the choice is kept under ``nereid.voices`` and looked for among the local
voices of the language only. Its rules are run here in Node against voices.js itself, with a made-up device."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid.app import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "nereid" / "static"


def test_voices_page_is_served_and_cached_for_offline():
    r = client.get("/voices.js")
    assert r.status_code == 200 and "export function voiceFor" in r.text
    assert "http://" not in r.text and "https://" not in r.text
    assert "'/voices.js'" in client.get("/sw.js").text


def test_only_voices_js_touches_speech_synthesis():
    for path in sorted(STATIC.glob("*.js")) + sorted(STATIC.glob("*.html")):
        if path.name == "voices.js":
            continue
        text = path.read_text(encoding="utf-8")
        for word in ("speechSynthesis", "SpeechSynthesisUtterance", "getVoices", "localService"):
            assert word not in text, f"{path.name} uses {word}: speech goes through voices.js"
    for name in ("main.js", "reader.js"):
        assert "from '/voices.js'" in (STATIC / name).read_text(encoding="utf-8")


def test_voices_js_keeps_local_voices_only_and_names_the_windows_setting():
    js = (STATIC / "voices.js").read_text(encoding="utf-8")
    assert ".filter((v) => v && v.localService === true)" in js          # the list itself holds local voices only
    assert "localService !== false" not in js                           # "unknown" is not "local"
    assert js.count("getVoices") == 1 and js.count("new SpeechSynthesisUtterance") == 1
    assert "Settings → Time & language → Language & region → Add a language, with “Text-to-speech” ticked" in js


# ---------------------------------------------------------------------------
# the voice picker: voices.js run in Node on a made-up device
# ---------------------------------------------------------------------------
# The device: for Spanish a remote voice (listed first) and three local ones; for Mandarin a remote voice, two
# Cantonese ones (local) and two Mandarin ones; for Japanese one local voice; for Korean a remote voice only.
DEVICE = r"""
const mk = (name, lang, local, uri) => ({ name, lang, localService: local, default: false, voiceURI: uri === undefined ? name : uri });
const VOICES = [mk('Remote es-ES', 'es-ES', false), mk('Local es-MX', 'es-MX', true), mk('Local es-ES', 'es-ES', true), mk('Local es-US', 'es_US', true),
  mk('Remote zh-CN', 'zh-CN', false), mk('Sin-ji', 'zh-HK', true), mk('Cantonese voice', 'yue-HK', true), mk('Local zh-TW', 'zh-TW', true), mk('Local zh-CN', 'zh-CN', true),
  mk('Local ja-JP', 'ja-JP', true), mk('Remote ko-KR', 'ko-KR', false)];
const spoken = [];
const store = new Map(); let closed = false;
const storage = { getItem: (k) => { if (closed) throw new Error('blocked'); return store.has(k) ? store.get(k) : null; },
  setItem: (k, v) => { if (closed) throw new Error('blocked'); store.set(k, String(v)); }, removeItem: (k) => store.delete(k) };
const synth = { getVoices: () => VOICES, cancel() {}, addEventListener() {}, speak(u) { spoken.push({ voice: u.voice && u.voice.name, local: !!(u.voice && u.voice.localService === true), text: u.text, lang: u.lang, pitch: u.pitch }); if (u.onend) u.onend({}); } };
globalThis.window = { speechSynthesis: synth };
for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(globalThis, k, { value: storage, configurable: true, writable: true });
globalThis.SpeechSynthesisUtterance = function (text) { this.text = text; this.voice = null; this.lang = ''; this.rate = 1; this.pitch = 1; };
const src = (await import('node:fs')).readFileSync(process.argv[2], 'utf8');
const m = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(src));
const out = {};
const names = (lang) => m.voicesFor(lang).map((v) => v.name);
const parts = (lang) => { const c = m.cast(lang, ['A', 'B', 'C']); return ['A', 'B', 'C'].map((w) => [c[w].voice && c[w].voice.name, c[w].pitch]); };
const save = (v) => store.set('nereid.voices', typeof v === 'string' ? v : JSON.stringify(v));
"""
RULES = r"""
// nothing chosen: the exact region first, never a remote voice, never Cantonese for Mandarin
out.default = { es: names('es'), zh: names('zh'), ja: names('ja'), ko: names('ko'), cast: parts('es') };
out.listed = { es: m.voiceChoices('es'), zh: m.voiceChoices('zh').all.map((v) => v.name), ko: m.voiceChoices('ko'), ja: m.voiceChoices('ja') };
// a choice: used first, by everything that speaks; the second speaker is then the first of the others
out.chose = m.chooseVoice('es', 'a', 'Local es-US');
out.stored = JSON.parse(store.get('nereid.voices'));
out.after = { first: m.voiceFor('es').name, all: names('es'), cast: parts('es'), choices: m.voiceChoices('es') };
m.speak('hola', 'es'); m.sample('es'); m.sample('es', true);
out.spoke = spoken.splice(0);
// a choice for the second speaker
out.chose_b = m.chooseVoice('es', 'b', 'Local es-MX');
out.two = { cast: parts('es'), second: m.voiceChoices('es').second };
// the second speaker's voice chosen as the first: the second falls back to another voice, never the same one
m.chooseVoice('es', 'a', 'Local es-MX');
out.same = { all: names('es'), cast: parts('es') };
// what cannot be chosen: a remote voice, a voice of another language, a Cantonese voice for Mandarin, a bad slot
out.refused = [m.chooseVoice('es', 'a', 'Remote es-ES'), m.chooseVoice('es', 'a', 'Local ja-JP'), m.chooseVoice('zh', 'a', 'Sin-ji'),
  m.chooseVoice('zh', 'a', 'Cantonese voice'), m.chooseVoice('es', 'c', 'Local es-ES'), m.chooseVoice('ko', 'a', 'Remote ko-KR'), m.chooseVoice('', 'a', 'x')];
out.kept = JSON.parse(store.get('nereid.voices'));
// what a save file might hold instead: each falls back to the default order, silently
const fallback = {};
for (const [k, v] of Object.entries({ gone: { es: { a: 'A voice since removed', b: 'Another one' } }, remote: { es: { a: 'Remote es-ES', b: 'Remote es-ES' } },
  cantonese: { zh: { a: 'Sin-ji', b: 'Cantonese voice' } }, other: { es: { a: 'Local ja-JP' } }, twice: { es: { a: 'Local es-US', b: 'Local es-US' } },
  shape: { es: 'Local es-US', zh: ['Sin-ji'], ja: null }, text: 'not json', list: '[1, 2]', number: '42', none: '{}' })) {
  save(v);
  fallback[k] = { es: names('es'), zh: names('zh'), ja: names('ja') };
}
out.fallback = fallback;
save({ zh: { a: 'Local zh-TW' } });
out.mandarin = { all: names('zh'), cast: parts('zh') };
m.sample('zh'); m.sample('ko'); m.sample('ja', true); m.speak('안녕', 'ko');
out.samples = spoken.splice(0);
out.sample_results = [m.sample('ja'), m.sample('ko'), m.sample('ja', true), m.sample('xx')];
spoken.splice(0);
// the browser's storage closed: the choice still holds for this page
store.clear(); closed = true;
out.closed = { chose: m.chooseVoice('es', 'a', 'Local es-MX'), first: m.voiceFor('es').name };
console.log(JSON.stringify(out));
process.exit(0);
"""


@pytest.fixture(scope="module")
def picker(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: the picker's rules are run in voices.js itself")
    script = tmp_path_factory.mktemp("voices") / "rules.mjs"
    script.write_text(DEVICE + RULES, encoding="utf-8")
    run = subprocess.run([node, str(script), str(STATIC / "voices.js")], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def test_with_nothing_chosen_the_default_voice_is_used(picker):
    d = picker["default"]
    assert d["es"] == ["Local es-ES", "Local es-MX", "Local es-US"]          # the exact region first; the remote one is not there
    assert d["zh"] == ["Local zh-CN", "Local zh-TW"] and d["ja"] == ["Local ja-JP"] and d["ko"] == []
    assert d["cast"] == [["Local es-ES", 1], ["Local es-MX", 1], ["Local es-ES", 1.12]]
    es = picker["listed"]["es"]
    assert [v["name"] for v in es["all"]] == d["es"] and es["first"] == "Local es-ES" and es["second"] == "Local es-MX"
    assert es["all"][2] == {"id": "Local es-US", "name": "Local es-US", "lang": "es-US"}
    assert picker["listed"]["zh"] == ["Local zh-CN", "Local zh-TW"]          # a Cantonese voice is never offered for Mandarin
    assert picker["listed"]["ko"] == {"all": [], "first": "", "second": ""}  # only a remote voice: nothing to choose, nothing spoken
    assert picker["listed"]["ja"]["second"] == ""                             # one voice: no second speaker to choose


def test_a_chosen_voice_is_kept_on_the_device_and_used_by_everything_that_speaks(picker):
    assert picker["chose"] is True and picker["stored"] == {"es": {"a": "Local es-US"}}
    a = picker["after"]
    assert a["first"] == "Local es-US" and a["all"] == ["Local es-US", "Local es-ES", "Local es-MX"]
    assert a["cast"] == [["Local es-US", 1], ["Local es-ES", 1], ["Local es-US", 1.12]]
    assert a["choices"]["first"] == "Local es-US" and a["choices"]["second"] == "Local es-ES"
    assert [v["name"] for v in a["choices"]["all"]] == ["Local es-ES", "Local es-MX", "Local es-US"]      # the list keeps its order
    # a card, the sample, and the second speaker's sample
    assert [(u["voice"], u["local"]) for u in picker["spoke"]] == [("Local es-US", True), ("Local es-US", True), ("Local es-ES", True)]
    assert picker["spoke"][0]["text"] == "hola" and picker["spoke"][1]["text"] == "Hola. Esta es mi voz." and picker["spoke"][1]["lang"] == "es-US"
    assert picker["chose_b"] is True and picker["two"] == {"cast": [["Local es-US", 1], ["Local es-MX", 1], ["Local es-US", 1.12]], "second": "Local es-MX"}
    # the two speakers never share a voice while the device has two
    assert picker["same"]["all"][:2] == ["Local es-MX", "Local es-ES"] and picker["same"]["cast"][0][0] != picker["same"]["cast"][1][0]


def test_only_a_local_voice_of_the_language_can_be_chosen(picker):
    assert picker["refused"] == [False] * 7
    assert picker["kept"] == {"es": {"a": "Local es-MX", "b": "Local es-MX"}}       # nothing a refusal could have written


def test_a_saved_voice_that_is_gone_or_not_allowed_falls_back_to_the_default(picker):
    default = {"es": ["Local es-ES", "Local es-MX", "Local es-US"], "zh": ["Local zh-CN", "Local zh-TW"], "ja": ["Local ja-JP"]}
    for case in ("gone", "remote", "cantonese", "other", "shape", "text", "list", "number", "none"):
        assert picker["fallback"][case] == default, case
    # the same voice saved for both speakers: it speaks first, the second speaker gets another
    assert picker["fallback"]["twice"]["es"] == ["Local es-US", "Local es-ES", "Local es-MX"]
    assert picker["mandarin"]["all"] == ["Local zh-TW", "Local zh-CN"] and picker["mandarin"]["cast"][1][0] == "Local zh-CN"
    # the samples: the chosen Mandarin voice; Korean (a remote voice only) stays silent; one voice has no second speaker
    assert [(u["voice"], u["local"], u["text"]) for u in picker["samples"]] == [("Local zh-TW", True, "你好。这是我的声音。")]
    assert picker["sample_results"] == [True, False, False, False]
    assert picker["closed"] == {"chose": True, "first": "Local es-MX"}


def test_the_picker_is_in_settings_and_the_choice_lives_in_voices_js():
    js = (STATIC / "voices.js").read_text(encoding="utf-8")
    assert "const PREF_KEY = 'nereid.voices'" in js and js.count("localStorage") <= 4
    for name in ("export function voicesFor", "export function voiceChoices", "export function chooseVoice", "export function sample"):
        assert name in js, name
    assert "function localVoices" in js and "export function localVoices" not in js      # the unfiltered order stays inside
    assert "voices.filter((v) => speaks(v, b))" in js and js.count("localVoices(lang)") >= 3
    shell = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "voiceChoices(" in shell and "chooseVoice(" in shell and "data-hear" in shell and "Hear it" in shell
    assert "none installed" in shell and "WINDOWS_HINT" in shell                      # no local voice: the message and the steps stay
    for name in ("main.js", "reader.js", "listening.js"):                              # nobody else keeps or reads the choice
        assert "nereid.voices" not in (STATIC / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# the view token: leaving a page stops every loop that speaks, in a pause too (QA RP-1, RP-2)
# ---------------------------------------------------------------------------
VIEW = r"""
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// a loop as listening.js plays a conversation: a line, a pause, the next line, checking the view after each wait
async function conversation(lines, pause) {
  const v = m.viewNow(); let stopped = false;
  m.whenLeft(() => { stopped = true; });
  for (let k = 0; k < lines.length; k += 1) {
    const [done] = m.speakLine(lines[k], { voice: m.voiceFor('es'), pitch: 1 });
    await done;
    if (!m.here(v)) return 'stopped';
    await sleep(pause);
    if (!m.here(v) || stopped) return 'stopped';
  }
  return 'end';
}
const run = conversation(['uno', 'dos', 'tres'], 60);
await sleep(20);                          // the first line said; the learner leaves during the pause
const before = spoken.length;
m.leaveView();
const how = await run;
await sleep(150);
out.view = { how, before, after: spoken.length, said: spoken.map((u) => u.text) };
// a stop registered for the view is called once on leaving, never again; one taken back is not called
let calls = 0; let other = 0;
m.whenLeft(() => { calls += 1; });
const off = m.whenLeft(() => { other += 1; }); off();
const t0 = m.viewNow(); m.leaveView(); m.leaveView();
out.stops = { calls, other, moved: m.viewNow() - t0, here: m.here(t0), now: m.here(m.viewNow()) };
console.log(JSON.stringify(out));
process.exit(0);
"""


def test_leaving_a_view_stops_a_loop_in_its_pause_and_calls_its_stops_once():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / "view.mjs"
        script.write_text(DEVICE + VIEW, encoding="utf-8")
        run = subprocess.run([node, str(script), str(STATIC / "voices.js")], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    res = json.loads(run.stdout)
    assert res["view"] == {"how": "stopped", "before": 1, "after": 1, "said": ["uno"]}
    assert res["stops"] == {"calls": 1, "other": 0, "moved": 2, "here": False, "now": True}


def test_every_speaking_loop_checks_the_view_and_go_ends_it():
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "leaveView();" in main and "hush();" not in main          # go(): the view is over, not just the utterance
    ls = (STATIC / "listening.js").read_text(encoding="utf-8")
    assert "const v = viewNow();" in ls and "whenLeft(" in ls
    assert "if (mine !== st.token || !here(v)) return 'stopped';         // left during the pause" in ls      # play(), pauses()
    assert "const box = () => (here(v) ? $('#ls-sh') : null);" in ls                                         # say it with them
    lp = (STATIC / "langpractice.js").read_text(encoding="utf-8")
    assert "const box = () => (here(v) && $('#lp-ear') === mineBox ? mineBox : null);" in lp                # review by ear
    assert "whenLeft(() => { sh.run += 1; quiet(); stopVoice(); });" in lp
