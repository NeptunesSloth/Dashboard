"""Language practice (lang_practice.py, static/langpractice.js): a conversation put back into its language, and
review by ear. Both are practice only: what they may keep is state["putback"] and nothing else."""
import json
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import engine, lang_practice as lp, packs, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600     # midday UTC on a fixed day
DAY = 86400.0
ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "nereid" / "static"
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    packs.load_all(force=True)
    state.reset_for_tests()
    lp._open.clear()
    yield
    state.reset_for_tests()


def _card(s: float, *, due: float = T0 + 10 * DAY, last: float = T0 - 5 * DAY, reps: int = 3, ok: int | None = None, **more) -> dict:
    return {"s": s, "d": 5.0, "due": due, "last": last, "reps": reps, "lapses": 0, "seen": last - 30 * DAY,
            "ok": reps if ok is None else ok, **more}


def _convs(pack_id: str) -> list[dict]:
    return [it for u in packs.get(pack_id)["units"] for it in u["items"] if it["type"] in lp.CONV]


def _enrol(*courses: str) -> dict:
    st = state.get()
    st["settings"]["courses"] = list(courses)
    engine.migrate_tracks(st)
    return st


def _without(key: str) -> str:
    return json.dumps({k: v for k, v in state.get().items() if k != key}, sort_keys=True, default=str)


# ---------------------------------------------------------------------------
# which conversations
# ---------------------------------------------------------------------------
def test_only_studied_conversations_free_to_practise_are_offered():
    st = _enrol("spanish-a1", "spanish-talk", "spanish-listen")
    talk, heard = _convs("spanish-talk"), _convs("spanish-listen")
    cards = st["cards"]
    cards[talk[0]["id"]] = _card(5.0)                                      # rehearsed: offered
    cards[talk[1]["id"]] = _card(5.0, due=T0 - 3600, last=T0 - 4 * DAY)    # due today, not reviewed yet
    cards[talk[2]["id"]] = _card(5.0, placed=True)                         # only marked known by placement
    cards[talk[3]["id"]] = _card(5.0)
    st["aside"][talk[3]["id"]] = {"ts": T0, "note": ""}                    # set aside
    cards[heard[0]["id"]] = _card(5.0, reps=1, ok=1)                       # understood once: offered
    cards[heard[1]["id"]] = _card(1.0, reps=1, ok=0)                       # heard, never understood
    # talk[4] never met
    ids = [x["id"] for x in lp.offered(now=T0)["items"]]
    assert set(ids) == {talk[0]["id"], heard[0]["id"]}
    # due today but already reviewed today: free again
    cards[talk[1]["id"]] = _card(5.0, due=T0 - 3600, last=T0 - 600)
    assert talk[1]["id"] in [x["id"] for x in lp.offered(now=T0)["items"]]
    for bad in (talk[2], talk[3], talk[4], heard[1]):
        assert lp.start(bad["id"], now=T0)["ok"] is False
    # not enrolled: nothing, whatever the cards say
    st["settings"]["courses"] = ["security-plus"]
    assert lp.offered(now=T0)["items"] == [] and lp.start(talk[0]["id"], now=T0)["ok"] is False


def test_least_recently_put_back_comes_first_and_a_unit_page_sees_its_own():
    st = _enrol("french-a1", "french-talk")
    talk = _convs("french-talk")[:3]
    for it in talk:
        st["cards"][it["id"]] = _card(5.0)
    st["putback"] = {talk[0]["id"]: {"ts": T0 - DAY, "n": 6, "same": 4, "mine": 1}, talk[1]["id"]: {"ts": T0 - 5 * DAY, "n": 6, "same": 2, "mine": 0}}
    order = [x["id"] for x in lp.offered(now=T0)["items"]]
    assert order == [talk[2]["id"], talk[1]["id"], talk[0]["id"]]            # never, then the oldest
    first = lp.offered(now=T0)["items"][2]
    assert first["last"] == {"days": 1, "n": 6, "same": 4, "mine": 1}
    unit = packs.item_index()[talk[0]["id"]]["unit"]
    assert {x["id"] for x in lp.offered(course="french-talk", unit=unit, now=T0)["items"]} <= {it["id"] for it in talk}
    assert lp.offered(course="spanish", now=T0)["items"] == []


def test_short_lines_names_and_interjections_are_not_asked():
    it = {"lines": [{"who": "A", "name": "Carmen", "l2": "¡Ah! ¡Hola!", "l1": "Oh! Hi!"},
                    {"who": "B", "name": "Luis", "l2": "Carmen, Carmen, Luis.", "l1": "Carmen, Carmen, Luis."},
                    {"who": "A", "name": "Carmen", "l2": "Bueno, vale, oye.", "l1": "Well, OK, listen."},
                    {"who": "B", "name": "Luis", "l2": "Hoy no trabajo.", "l1": "I'm not working today."}]}
    assert [i for i in range(4) if lp.askable(it, i, "es")] == [3]
    # every conversation that ships has lines to put back, but for one
    short = [it["id"] for it in packs.item_index().values() if it["type"] in lp.CONV
             and len(lp._asked(it, lp._lang(packs.get(it["pack"])))) < 2]
    assert len(short) <= 2, short


# ---------------------------------------------------------------------------
# grading a line put back, in all five languages
# ---------------------------------------------------------------------------
def _line(it_id: str, i: int) -> tuple[dict, str]:
    it = packs.item_index()[it_id]
    return it["lines"][i], lp._lang(packs.get(it["pack"]))


def _run(it_id: str):
    st = state.get()
    it = packs.item_index()[it_id]
    st["settings"]["courses"] = [it["pack"]]
    st["cards"][it_id] = _card(5.0, reps=1, ok=1)
    r = lp.start(it_id, now=T0)
    assert r["ok"], r
    return r


def _answer_until(r: dict, i: int, given: str) -> dict:
    """Answer the run's lines in order ("" for the ones before line ``i``), then ``given`` for line ``i``."""
    step = r["step"]
    while step["i"] != i:
        res = lp.answer(r["run"], step["k"], "", now=T0)
        step = res["next"]
    return lp.answer(r["run"], step["k"], given, now=T0)


@pytest.mark.parametrize("it_id, i, given, same, flag", [
    ("est-01-vecina", 0, "Hola! Tu eres del tercero, verdad?", True, "accent"),          # Spanish: an accent let pass
    ("est-01-vecina", 4, "Encantada Alex. Y de donde eres?", True, "accent"),
    ("est-01-vecina", 2, "Muy bien, gracias. Soy Carmen, la vecina del segundo. ¿Y tú, cómo te llamas?", False, None),   # a word left out: different
    ("frt-01-neighbour", 0, "bonjour vous habitez ici", True, None),                       # French, case and punctuation free
    ("frt-01-neighbour", 0, "Bonjour ! Vous habitez la ?", False, None),
    ("zh-talk-01-neighbour", 0, "ni3 hao3! ni3 shi4 xin1 lai2 de ba?", True, None),        # Mandarin: pinyin with tone numbers
    ("zh-talk-01-neighbour", 0, "你好！你是新来的吧？", True, None),                       # ... or the characters
    ("zh-talk-01-neighbour", 0, "你好！你是新来的吗？", False, None),
    ("ja-talk-01-neighbour", 0, "Ohayou gozaimasu. Tonari ni hikkoshite kita kata desu ka.", True, None),   # Japanese: rōmaji
    ("ja-ls-01-a", 5, "そうですか。私はがくせいです。", True, None),                      # the kanji spelling of a line
    ("ko-talk-01-class", 0, "안녕하세요? 저는 지민이에요. 이름이 뭐예요?", True, None),     # Korean: hangul
    ("ko-talk-01-class", 0, "annyeonghaseyo jeoneun jiminieyo ireumi mwoyeyo", True, None),  # ... or its romanisation
])
def test_a_line_is_graded_with_the_apps_typed_line_grading(it_id, i, given, same, flag):
    r = _run(it_id)
    res = _answer_until(r, i, given)
    assert res["ok"] and res["same"] is same and res["flag"] == flag, res
    d = res["diff"]
    assert (d["differ"] == 0) == (same and not flag) or flag      # nothing marked when it is the very line
    if not same:
        assert d["differ"] >= 1 and any(x["k"] == "diff" for x in d["orig"] + d["yours"])
    assert res["original"]["l2"] == packs.item_index()[it_id]["lines"][i]["l2"]


def test_the_comparison_is_word_by_word_and_says_which_form_it_compared_with():
    ln, lang = _line("est-01-vecina", 2)
    d = lp.diff("Muy bien, gracias. Soy Carmen, la vecina del segundo.", ln, lang)
    marked = [x["t"] for x in d["orig"] if x["k"] == "diff"]
    assert marked[0] == "Yo" and "llamas?" in marked and d["vs"] == "line"
    assert all(x["k"] == "same" for x in d["yours"])
    ln, lang = _line("zh-talk-01-neighbour", 0)
    d = lp.diff("ni hao ni shi xin lai de ma", ln, lang)
    assert d["vs"] == "rom" and [x["k"] for x in d["yours"]].count("accent") == 6 and d["yours"][-1]["k"] == "diff"
    d = lp.diff("你好你是新来的吗", ln, lang)                    # characters, one by one
    assert d["vs"] == "line" and [x["t"] for x in d["orig"] if x["k"] == "diff"] == ["吧"]


def test_a_different_line_is_never_a_mistake_and_mine_means_the_same_is_kept_as_the_learners_own():
    r = _run("est-01-vecina")
    st = state.get()
    before = _without("putback")
    asked = r["step"]["of"]
    res = None
    for k in range(asked):
        res = lp.answer(r["run"], k, "Algo completamente distinto que no se parece", now=T0)
        assert res["same"] is False and "wrong" not in json.dumps(res).lower()
    assert res["finished"] == {"n": asked, "same": 0, "mine": 0, "title": packs.item_index()["est-01-vecina"]["title"]}
    assert lp.mine(r["run"], 0, now=T0 + 5)["ok"]
    assert st["putback"]["est-01-vecina"] == {"ts": T0, "n": asked, "same": 0, "mine": 1}
    assert _without("putback") == before                       # no card, day, mistake, tally or streak touched
    # an empty answer ("Show the original") cannot be marked; nor a line that was the same; nor one not answered
    r2 = _run("est-01-vecina")
    assert lp.answer(r2["run"], 0, "", now=T0)["skipped"] is True
    assert lp.mine(r2["run"], 0)["ok"] is False and lp.mine(r2["run"], 5)["ok"] is False
    assert lp.answer(r2["run"], 0, "x", now=T0)["ok"] is False          # a line is answered once, in order
    # after a restart (runs live in memory) the run has expired, as the answer route says (QA P2R-7)
    lp._open.clear()
    res = lp.mine(r["run"], 0)
    assert res["ok"] is False and "expired" in res["error"]


def test_putting_back_leaves_everything_else_byte_identical_through_the_routes():
    st = _enrol("spanish-a1", "spanish-talk")
    it = _convs("spanish-talk")[0]
    st["cards"][it["id"]] = _card(5.0)
    cards = json.dumps(st["cards"], sort_keys=True)
    before = _without("putback")
    lst = client.get("/api/putback").json()
    assert lst["ok"] and lst["items"][0]["id"] == it["id"] and lst["languages"][0]["language"] == "Spanish"
    r = client.post("/api/putback/start", json={"item": it["id"]}).json()
    assert r["ok"] and r["step"]["before"] == [] and r["step"]["l1"] == it["lines"][0]["l1"]
    assert "l2" not in json.dumps(r["step"]) or r["step"]["before"]      # the line asked is never given before it is answered
    k, step = 0, r["step"]
    while True:
        i = step["i"]
        res = client.post("/api/putback/answer", json={"run": r["run"], "k": k, "answer": it["lines"][i]["l2"] if k % 2 == 0 else "otra cosa"}).json()
        assert res["ok"]
        if k % 2:
            assert client.post("/api/putback/same", json={"run": r["run"], "k": k}).json()["ok"]
        if res.get("finished"):
            break
        assert [x["i"] for x in res["next"]["before"]] == list(range(res["next"]["i"]))    # the lines before, as seen
        k, step = k + 1, res["next"]
    assert json.dumps(state.get()["cards"], sort_keys=True) == cards
    assert _without("putback") == before
    rec = state.get()["putback"][it["id"]]
    assert rec["same"] + rec["mine"] == rec["n"] and rec["same"] >= rec["n"] // 2


# ---------------------------------------------------------------------------
# the record: sanitised, bounded, and an old save loads as it did
# ---------------------------------------------------------------------------
def test_the_record_is_sanitised_and_bounded():
    good = _convs("spanish-talk")[0]["id"]
    raw = {good: {"ts": T0, "n": 6, "same": 9, "mine": 9}, "nope": {"ts": T0, "n": 3}, "es-01-v01": {"ts": T0, "n": 3},
           _convs("spanish-talk")[1]["id"]: {"n": 0}, _convs("spanish-talk")[2]["id"]: "x", 7: {}}
    assert lp.sanitize(raw) == {good: {"ts": T0, "n": 6, "same": 6, "mine": 0}}
    assert lp.sanitize(None) == {} and lp.sanitize([1]) == {}
    many = {it["id"]: {"ts": float(n), "n": 4, "same": 1, "mine": 1} for n, it in enumerate(it for it in packs.item_index().values() if it["type"] in lp.CONV)}
    assert len(lp.sanitize(many)) == min(len(many), lp.CAP)


def test_an_old_save_loads_unchanged():
    old = json.loads((ROOT / "tests" / "data" / "old_save_with_colony.json").read_text(encoding="utf-8"))
    st = state.sanitize(old)
    assert st["putback"] == {}
    again = state.sanitize(json.loads(json.dumps(st)))
    assert json.dumps(again, sort_keys=True, default=str) == json.dumps(st, sort_keys=True, default=str)
    st["putback"] = {_convs("korean-talk")[0]["id"]: {"ts": T0, "n": 5, "same": 3, "mine": 1}}
    assert state.sanitize(json.loads(json.dumps(st)))["putback"] == st["putback"]


# ---------------------------------------------------------------------------
# review by ear: the list, given once
# ---------------------------------------------------------------------------
def _ear_seed():
    st = _enrol("spanish-a1", "spanish-pictures", "japanese-a1")
    es = [it for u in packs.get("spanish-a1")["units"] for it in u["items"] if it["type"] in ("vocab", "phrase", "cloze")]
    ja = [it for u in packs.get("japanese-a1")["units"] for it in u["items"] if it["type"] == "glyph"][:4] + \
        [it for u in packs.get("japanese-a1")["units"] for it in u["items"] if it["type"] == "vocab"][:8]
    cards = st["cards"]
    strong, weak = es[:30], es[30:40]
    for it in strong:
        cards[it["id"]] = _card(lp.EAR_MIN_S + 5)
    for it in weak:
        cards[it["id"]] = _card(lp.EAR_MIN_S - 1)
    due = es[40]
    cards[due["id"]] = _card(lp.EAR_MIN_S + 5, due=T0 - 3600, last=T0 - 30 * DAY)
    away = es[41]
    cards[away["id"]] = _card(lp.EAR_MIN_S + 5)
    st["aside"][away["id"]] = {"ts": T0, "note": ""}
    for it in ja[:12]:
        cards[it["id"]] = _card(lp.EAR_MIN_S + 5)
    return strong, weak, due, away, ja[:12]


def test_review_by_ear_takes_known_well_items_only():
    strong, weak, due, away, ja = _ear_seed()
    m = lp.ear_menu(now=T0)
    assert m["min_s"] == int(lp.EAR_MIN_S) == 21 and {x["lang"] for x in m["languages"]} == {"es", "ja"}
    r = lp.ear_run("es", 40, "say", now=T0, seed=1)
    got = {x["id"] for x in r["items"]}
    assert got <= {it["id"] for it in strong} and len(got) == len(r["items"])
    assert not got & ({it["id"] for it in weak} | {due["id"], away["id"]})
    for x in r["items"]:
        assert x["say"] and x["l1"] and len(x["say"]) <= lp.EAR_L2_MAX
        it = packs.item_index()[x["id"]]
        assert x["say"] == (engine.fill_cloze(it) if it["type"] == "cloze" else it["l2"])
    jr = lp.ear_run("ja", 10, "hear", now=T0, seed=2)
    assert jr["dir"] == "hear" and len(jr["items"]) <= 10
    assert all(packs.item_index()[x["id"]]["type"] != "glyph" for x in jr["items"])      # a lone character is not reviewed by ear
    assert all(not engine.is_script(x["say"]) or x["say"] == packs.item_index()[x["id"]]["l2"] for x in jr["items"])   # kana is spoken


def test_review_by_ear_is_bounded_and_needs_enough_items():
    _ear_seed()
    assert len(lp.ear_run("es", 10, now=T0, seed=3)["items"]) == 10
    assert len(lp.ear_run("es", 999, now=T0, seed=3)["items"]) == 20          # an odd size is the default
    assert lp.ear_run("es", 20, "sideways", now=T0)["dir"] == "say"           # the productive direction is the default
    assert lp.ear_run("fr", 20, now=T0)["ok"] is False                       # nothing known well in French
    before = json.dumps(state.get(), sort_keys=True, default=str)
    r = client.post("/api/ear/run", json={"lang": "es", "size": 10, "dir": "hear"}).json()
    assert r["ok"] and client.get("/api/ear").json()["ok"]
    assert json.dumps(state.get(), sort_keys=True, default=str) == before     # the list is read; nothing is written


# ---------------------------------------------------------------------------
# the page: speech through voices.js only, nothing listens, and the English-voice decision
# ---------------------------------------------------------------------------
def test_the_page_is_served_cached_and_speaks_only_through_voices_js():
    js = client.get("/langpractice.js")
    assert js.status_code == 200 and "from '/voices.js'" in js.text and "gapFor" in js.text
    assert "'/langpractice.js'" in client.get("/sw.js").text
    for word in ("speechSynthesis", "SpeechSynthesisUtterance", "getVoices", "localService", "SpeechRecognition", "getUserMedia", "http://", "https://"):
        assert word not in js.text, word
    run = js.text[js.text.index("async function byEar("):]
    assert run.count("api(") == 1                                            # the list, once; then nothing is asked of the server
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "from '/langpractice.js'" in main and "unitPractice(view, cid, uid, lang, lpCtx())" in main


EAR_RULES = r"""
const src = (await import('node:fs')).readFileSync(process.argv[2], 'utf8');
const stub = 'data:text/javascript;charset=utf-8,' + encodeURIComponent(
  "export const hasSpeech=()=>true,voiceFor=()=>null,voicesKnown=()=>true,onVoices=()=>()=>{},speakLine=()=>[Promise.resolve(1),()=>{}],hush=()=>{},langName=()=>String(),WINDOWS_HINT=String(),viewNow=()=>0,here=()=>true,whenLeft=()=>()=>{};");
const gap = 'data:text/javascript;charset=utf-8,' + encodeURIComponent("export const gapFor=(ms)=>Math.round(Math.min(15000,Math.max(1200,ms*1.1+300)));");
const m = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(src.replace("'/voices.js'", `'${stub}'`).replace("'/listening.js'", `'${gap}'`)));
const out = {};
for (const dir of ['say', 'hear']) for (const l2 of [true, false]) for (const en of [true, false]) out[`${dir}-${l2}-${en}`] = m.earPlan(dir, l2, en);
out.ms = [m.saidMs('la casa', 'es'), m.saidMs('いえ', 'ja'), m.saidMs('', 'es'), m.saidMs('la casa', 'es', 0.7)];
out.gap = { word: ['gato', '况且', 'じゅく', '강아지'].map((w, i) => m.earGap(w, ['es', 'zh', 'ja', 'ko'][i], 'say')),
  meaning: m.earGap('to eat', 'en', 'hear'), slow: m.earGap('gato', 'es', 'say', 0.7),
  long: m.earGap('我不知道他现在在哪儿，不是在图书馆就是在教室。', 'zh', 'say'), short: m.earGap('我不知道。', 'zh', 'say'),
  huge: m.earGap('x'.repeat(2000), 'es', 'say'), floor: m.EAR_FLOOR };
console.log(JSON.stringify(out));
"""


def test_the_english_voice_decides_whether_the_meaning_is_spoken_or_shown(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = tmp_path / "ear.mjs"
    script.write_text(EAR_RULES, encoding="utf-8")
    run = subprocess.run([node, str(script), str(STATIC / "langpractice.js")], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    for dir_ in ("say", "hear"):
        for en in ("true", "false"):
            assert out[f"{dir_}-false-{en}"]["ok"] is False          # no voice for the language: no run at all
    assert out["say-true-true"] == {"ok": True, "cue": "speak", "answer": "speak", "shown": False}
    assert out["say-true-false"] == {"ok": True, "cue": "show", "answer": "speak", "shown": True}
    assert out["hear-true-true"] == {"ok": True, "cue": "speak", "answer": "speak", "shown": False}
    assert out["hear-true-false"] == {"ok": True, "cue": "speak", "answer": "show", "shown": True}
    es, ja, empty, slow = out["ms"]
    assert 600 < es < 1500 and ja > 300 and empty == 300 and slow > es
    g = out["gap"]
    assert g["floor"] == {"say": 3000, "hear": 2500}
    assert all(x >= 3000 for x in g["word"]) and g["meaning"] >= 2500       # one word: a real chance to recall it
    assert g["slow"] > g["word"][0]                                          # Slower lengthens the silence too
    assert g["long"] > g["short"] + 2000 and g["huge"] <= 15000              # a long sentence a proportionate one


# ---------------------------------------------------------------------------
# found in review
# ---------------------------------------------------------------------------
def test_korean_interjections_and_names_are_not_counted_and_two_korean_words_make_a_line():
    # Hangul is taken apart (NFD) when the words are made plain: the interjections must be compared the same way
    it = {"lines": [{"who": "A", "name": "지은", "l2": "네, 감사합니다.", "l1": "Yes, thank you."},
                    {"who": "B", "name": "톰", "l2": "아, 지은 씨!", "l1": "Oh, Jieun!"},
                    {"who": "A", "name": "지은", "l2": "누나는 학생이에요?", "l1": "Is your sister a student?"},
                    {"who": "B", "name": "톰", "l2": "괜찮아요.", "l1": "That's all right."}]}
    assert [i for i in range(4) if lp.askable(it, i, "ko")] == [2]
    assert lp.askable({"lines": [{"who": "A", "l2": "Hoy trabajo.", "l1": "I'm working today."}]}, 0, "es") is False


def _fmt(d: dict) -> tuple[str, str]:
    f = lambda xs: " ".join(x["t"] if x["k"] == "same" else f"[{x['k']}:{x['t']}]" for x in xs)      # noqa: E731
    return f(d["yours"]), f(d["orig"])


def test_the_comparison_is_aligned_spacing_free_and_marks_a_slip_as_near():
    ln = {"l2": "Yo quiero un café.", "l1": "I'd like a coffee."}
    d = lp.diff("Quiero un café con leche", ln, "es")              # a word left out at the start, two put in at the end
    assert _fmt(d) == ("Quiero un café [diff:con] [diff:leche]", "[diff:Yo] quiero un café.")
    ln, lang = _line("est-01-vecina", 0)
    d = lp.diff("Hola! Tu eres del terceero, verdad?", ln, lang)   # an accent and one letter: graded the same
    assert [x["k"] for x in d["yours"]] == ["same", "accent", "same", "same", "slip", "same"]
    ln, lang = _line("ko-talk-01-class", 0)
    d = lp.diff("안녕하세요?저는지민이에요.이름이뭐예요?", ln, lang)   # Korean typed without spaces: graded the same
    assert d["differ"] == 0 and engine.check_typed("안녕하세요?저는지민이에요.이름이뭐예요?", [ln["l2"]])["correct"]
    d = lp.diff("안녕하세요 저는 지민이예요 이름이 뭐예요", ln, lang)   # a different ending is a different word, not a slip
    assert [x["k"] for x in d["orig"]] == ["same", "same", "diff", "same", "same"]


def test_the_meaning_spoken_by_ear_is_its_first_sense_without_the_notes():
    assert lp.spoken_meaning("to eat (formal); meal", True) == "to eat"
    assert lp.spoken_meaning("a review, a rating; to rate, to judge", True) == "a review"
    assert lp.spoken_meaning("(future) path / career plans (after school)", True) == "path"
    assert lp.spoken_meaning("there is / to have (things; polite ～ます form)", True) == "there is"
    assert lp.spoken_meaning("Nonsense! / Rubbish!", False) == "Nonsense!"
    assert lp.spoken_meaning("It was raining heavily, so the match was cancelled. (a sign)", False) == \
        "It was raining heavily, so the match was cancelled."                  # a sentence keeps its commas
    assert lp.spoken_meaning("(a)", True) == "(a)"                              # never nothing to say
    _ear_seed()
    for x in lp.ear_run("es", 40, now=T0, seed=4)["items"]:
        assert x["l1_say"] and "(" not in x["l1_say"] and " / " not in x["l1_say"] and x["l1"]


def _probe(item_id: str) -> str:
    r = client.post("/api/putback/start", json={"item": item_id})
    assert r.status_code == 200 and r.json()["ok"] is False
    return r.text


def test_no_route_gives_away_a_conversation_not_studied_or_not_free():
    st = _enrol("spanish-a1", "spanish-talk", "spanish-listen")
    talk, heard = _convs("spanish-talk"), _convs("spanish-listen")
    cards = st["cards"]
    cards[heard[0]["id"]] = _card(1.0, reps=1, ok=0)                         # heard, its questions not yet right
    now = time.time()                                                          # the routes run at the real time
    cards[heard[1]["id"]] = _card(5.0, reps=2, ok=1, due=now - 3600, last=now - 4 * DAY)  # understood, due today
    cards[talk[1]["id"]] = _card(5.0)
    st["aside"][talk[1]["id"]] = {"ts": T0, "note": ""}
    for it in (heard[0], heard[1], heard[2], talk[0], talk[1]):               # heard[2], talk[0]: never met
        body = _probe(it["id"])
        for ln in it["lines"]:
            assert ln["l1"] not in body and ln["l2"] not in body
    listed = client.get("/api/putback").text + client.get(f"/api/putback?unit={heard[0]['unit']}").text
    assert all(ln["l1"] not in listed for it in heard[:3] for ln in it["lines"])
    assert client.post("/api/putback/answer", json={"run": "0" * 16, "k": 0, "answer": "x"}).json()["ok"] is False
    # a run in flight never sends the line it asks, nor any line after it
    cards[talk[2]["id"]] = _card(5.0)
    r = client.post("/api/putback/start", json={"item": talk[2]["id"]}).json()
    i = r["step"]["i"]
    later = json.dumps(r, ensure_ascii=False)
    assert all(ln["l2"] not in later for ln in talk[2]["lines"][i:] if len(ln["l2"]) > 6)


def test_both_kinds_leave_a_studied_state_byte_identical_but_for_the_record(tmp_path):
    st = _enrol("spanish-a1", "spanish-talk")
    es = [it for u in packs.get("spanish-a1")["units"] for it in u["items"] if it["type"] in ("vocab", "phrase")]
    for it in es[:30]:
        st["cards"][it["id"]] = _card(lp.EAR_MIN_S + 5)
    for it in es[30:34]:                                                      # today's reviews, through the real answer path
        st["cards"][it["id"]] = _card(6.0, due=T0 - 3600, last=T0 - 6 * DAY)
    engine.answer(es[30]["id"], "type_l2", es[30]["l2"])
    engine.answer(es[31]["id"], "type_l2", "zzzz")                          # a mistake, the games' miss log
    engine.answer(es[32]["id"], "type_l2", es[0]["l2"])                     # a mix-up
    st["streak"]["holiday"] = False
    talk = _convs("spanish-talk")[0]
    st["cards"][talk["id"]] = _card(5.0)
    assert st["mistakes"] and st["days"] and st["games"] and st["tally"]["all"]
    before = _without("putback")
    assert client.get("/api/putback").json()["items"] and client.get("/api/ear").json()["ok"]
    for d in ("say", "hear"):
        assert client.post("/api/ear/run", json={"lang": "es", "size": 10, "dir": d}).json()["ok"]
    r = client.post("/api/putback/start", json={"item": talk["id"]}).json()
    k, step = 0, r["step"]
    while True:
        given = ["", "algo distinto", talk["lines"][step["i"]]["l2"]][k % 3]
        res = client.post("/api/putback/answer", json={"run": r["run"], "k": k, "answer": given}).json()
        if k % 3 == 1:
            assert client.post("/api/putback/same", json={"run": r["run"], "k": k}).json()["ok"]
        if res.get("finished"):
            break
        k, step = k + 1, res["next"]
    assert _without("putback") == before
    assert set(state.get()["putback"]) == {talk["id"]}
