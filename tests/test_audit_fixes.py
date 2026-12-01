"""What an independent audit found the app saying or doing wrong for a learner on their own, each held here: checkpoint
names, the readiness list's memory tick, a certificate placement that stops when nothing is known, a large backlog,
when the next review is due, "I don't know" in a typed exercise, and the words the pages use for these."""
import pathlib
import re
import time

import pytest
from fastapi.testclient import TestClient

from nereid import engine, packs, state
from nereid.app import app

T0 = 1_800_000_000.0
DAY = 86400.0
STATIC = pathlib.Path(engine.__file__).parent / "static"
WORDS = ["chat", "chien", "maison", "pomme", "livre", "table", "porte", "arbre", "fleur", "soleil"]


def _lang(pid: str, units: int, n: int = 6) -> str:
    out = [f"id: {pid}", f"title: Testish {pid}", "kind: language", "language: Testish", "lang: fr-FR",
           "blurb: A tiny language.", "units:"]
    for u in range(units):
        uid = f"{pid}-u{u}"
        out += [f"  - id: {uid}", f"    title: Unit {uid}", "    goal: I can.", "    notes: Notes.", "    items:"]
        out += [f"      - {{id: {uid}-{i}, type: vocab, l2: {WORDS[i]} {u}{pid[1]}, l1: meaning {uid} {i}}}" for i in range(n)]
    return "\n".join(out) + "\n"


def _cert(units: int = 5) -> str:
    out = ["id: tcert", "title: Test Cert", "kind: cert", "blurb: A tiny cert.",
           "exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80,",
           "       domains: [{id: '1', title: One, weight: 100}]}", "units:"]
    for u in range(units):
        out += [f"  - id: c{u}", f"    title: Unit {u}", "    goal: I can.", "    notes: Notes.", "    domain: '1'", "    items:"]
        out += [f"      - {{id: c{u}-q{i}, type: mcq, q: 'Question {u}.{i}?', choices: [right{i}, wrongA{i}, wrongB{i}, wrongC{i}], "
                f"answer: 0, why: Because {i}.}}" for i in range(4)]
    return "\n".join(out) + "\n"


@pytest.fixture
def small(tmp_path, monkeypatch):
    """Two small languages (not tracks) and a five-unit certificate."""
    (tmp_path / "la.yaml").write_text(_lang("la-a1", 2), encoding="utf-8")
    (tmp_path / "lb.yaml").write_text(_lang("lb-a1", 1), encoding="utf-8")
    (tmp_path / "cert.yaml").write_text(_cert(), encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


@pytest.fixture
def real(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.setattr(packs, "PACK_DIR", pathlib.Path(packs.__file__).parent / "packs")
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    state.reset_for_tests()


def _items(pid: str) -> list[dict]:
    return [it for u in packs.get(pid)["units"] for it in u["items"]]


def _known(iid: str, due: float, s: float = 30.0, n: int = 4) -> None:
    """A card met ``n`` times, all right, falling due at ``due``."""
    state.get()["cards"][iid] = {"s": s, "d": 5.0, "due": due, "last": due - s * DAY, "reps": n, "lapses": 0,
                                 "seen": due - 60 * DAY, "ok": n}


# ---------------------------------------------------------------- 3: checkpoint tests
def test_a_checkpoint_test_is_named_by_its_whole_course(real):
    """A level is "Spanish A1"; an add-on is named in full ("Spanish Picture lessons", never "Spanish Picture"); a
    course of its own by its title. Every language course that has a checkpoint test, in every language."""
    seen = set()
    for p in packs.load_all().values():
        if p["kind"] != "language" or p.get("addon") == "listen":
            continue
        name = engine.test_info(p["id"], now=T0)["name"]
        head, _, tail = p["title"].partition(" — ")
        _, role = packs.track_of(p["id"])
        if role == "stage":
            want = f"{head} {p['level']}"
        elif role == "addon":
            want = f"{head} {tail}"
            seen.add(p["addon"])
        else:
            want = p["title"]
        assert name == f"{want} checkpoint test", (p["id"], name)
    assert {"talk", "pictures", "swear"} <= seen
    assert engine.test_info("spanish-swear", now=T0)["name"] == "Spanish Swearing & slang checkpoint test"
    assert engine.test_info("mandarin-pictures", now=T0)["name"] == "Mandarin Chinese Picture lessons checkpoint test"
    assert engine._checkpoint_name({"id": "my-es", "title": "My words (Spanish)"}) == "My words (Spanish)"


# ---------------------------------------------------------------- 7: the memory tick
def test_the_memory_tick_is_about_the_whole_course(small):
    """Four items answered a minute ago used to tick "memory strength at 85% or better" for a course of any size.
    The memory is averaged over every item of the course, an item not met yet counting as 0."""
    engine.enroll("tcert")
    items = _items("tcert")
    for it in items[:4]:
        _known(it["id"], T0 + 30 * DAY)          # (last answered now: recalled for certain)
    memory = engine.test_info("tcert", now=T0)["readiness"]["checks"][1]
    assert not memory["ok"] and "over the whole course" in memory["label"]
    assert memory["detail"] == "20% now (an item not met yet counts as 0)", memory
    for it in items[4:16]:                      # 16 of 20 met, each recalled for certain: 80%, short of 85
        _known(it["id"], T0 + 30 * DAY)
    assert engine.test_info("tcert", now=T0)["readiness"]["checks"][1]["detail"].startswith("80% now")
    assert not engine.test_info("tcert", now=T0)["readiness"]["checks"][1]["ok"]
    for it in items[16:]:
        _known(it["id"], T0 + 30 * DAY)
    checks = engine.test_info("tcert", now=T0)["readiness"]["checks"]
    assert checks[0]["ok"] and checks[0]["detail"] == "100% covered"
    assert checks[1]["ok"] and checks[1]["detail"] == "100% now", checks[1]
    # a course one item short of whole is never "100% covered"
    del state.get()["cards"][items[0]["id"]]
    assert engine.test_info("tcert", now=T0)["readiness"]["checks"][0]["detail"] == "95% covered"


# ---------------------------------------------------------------- 9: a certificate's placement test
def _sit(answer):
    """``answer(unit index)`` -> the answers to that unit's block. -> (the result, the counters the page showed)."""
    p = engine.placement_start("tcert", now=T0)
    assert p["ok"]
    shown = [(p["step"], p["units"])]
    while True:
        r = engine.placement_answer(p["placement"], answer(p["unit"], p["questions"]), now=T0, unit=p["unit"])
        assert r["ok"], r
        if r["done"]:
            return r, shown
        p = {**r, "placement": p["placement"]}
        shown.append((p["step"], p["units"]))


def _right(qs):
    return [engine._truth(packs.item_index()[q["item"]], q["mode"]) for q in qs]


def test_a_certificate_placement_stops_when_nothing_is_known(small):
    """Pressing "I don't know" (an empty answer) to everything: the test stops after PLACEMENT_BLANK units in a row
    with nothing right, as a language test stops after two units failed: six questions, not the whole course."""
    engine.enroll("tcert")
    r, shown = _sit(lambda u, qs: [""] * len(qs))
    assert engine.PLACEMENT_BLANK == 3 and r["early"] == 3
    assert r["asked"] == 6 and r["passed_units"] == 0 and r["placed"] == 0 and r["start_at"] == "Unit 0"
    assert shown == [(1, 5), (2, 5), (3, 5)]
    r, _ = _sit(lambda u, qs: ["wrong"] * len(qs))            # wrong answers are the same as no answers
    assert r["early"] == 3 and r["asked"] == 6


def test_a_certificate_placement_goes_on_once_a_unit_is_known(small):
    """A certificate's units are not a ladder: once one is known, a blank stretch says nothing about the rest, and
    every unit is sampled as before."""
    engine.enroll("tcert")
    r, shown = _sit(lambda u, qs: _right(qs) if u == 0 else [""] * len(qs))
    assert r["early"] == 0 and r["asked"] == 10 and r["passed_units"] == 1
    assert [s for s, _ in shown] == [1, 2, 3, 4, 5]
    r, _ = _sit(lambda u, qs: _right(qs)[:1] + [""] if u < 3 else [""] * len(qs))     # one right in each of three units
    assert r["early"] == 0 and r["asked"] == 10


def test_the_placement_counter_counts_the_units_the_test_can_reach(small, monkeypatch):
    """60 questions at two a unit reach 30 units: a course of 31 says "of 30", and the last unit asked is the 30th."""
    engine.enroll("tcert")
    monkeypatch.setattr(engine, "PLACEMENT_MAX_QUESTIONS", 6)         # three units' worth of a five-unit course
    r, shown = _sit(lambda u, qs: _right(qs))
    assert shown == [(1, 3), (2, 3), (3, 3)] and r["units"] == 3 and r["passed_units"] == 3 and r["asked"] == 6


def test_security_plus_counts_thirty_units(real):
    engine.enroll("security-plus")
    p = engine.placement_start("security-plus", now=T0)
    assert len(packs.get("security-plus")["units"]) > 30 and (p["step"], p["units"]) == (1, 30)


def test_the_placement_page_says_the_rule_the_server_keeps():
    src = (STATIC / "main.js").read_text(encoding="utf-8")
    m = re.search(r"const PLACEMENT = \{ blank: (\d+), cap: (\d+) \};", src)
    assert m and (int(m[1]), int(m[2])) == (engine.PLACEMENT_BLANK, engine.PLACEMENT_MAX_QUESTIONS)
    assert "stops when it finds your level" not in src
    # QA P2F-6: "known" is right in three or more sessions; placement passes units and skips their items
    start, end = src.index("const PLACEMENT = "), src.index("units passed")
    assert "known" not in src[start:end + 200] and "know a unit" not in src
    assert "marked known" not in (STATIC / "learned.js").read_text(encoding="utf-8")


# ---------------------------------------------------------------- 10: a large backlog
def test_a_large_backlog_holds_new_items_and_learn_more_still_overrides(small, monkeypatch):
    engine.enroll("la-a1")
    engine.enroll("lb-a1")
    engine.set_settings({"session_size": 5, "new_per_day": 3})
    # the limit is for each course studied: two courses here, so 2 x 10 sessions of 5 (five languages at eight new
    # a day bring hundreds of reviews every morning, and that is an ordinary day)
    assert engine.big_backlog(state.get(), T0, 100) is None and engine.big_backlog(state.get(), T0, 101)["limit"] == 100
    monkeypatch.setattr(engine, "BACKLOG_SESSIONS", 1)                # (the fixture courses are small: 10 is large)
    n = len(_items("la-a1"))
    assert n >= 11
    for it in _items("la-a1")[:10]:
        _known(it["id"], T0 - DAY)
    ov = engine.overview(now=T0)
    assert ov["today"]["backlog"] is None and ov["courses"] and ov["today"]["new_left"] > 0    # 10 due is not large
    _known(_items("la-a1")[10]["id"], T0 - DAY)
    ov = engine.overview(now=T0)
    assert ov["today"]["backlog"] == {"due": 11, "size": 5, "sessions": 3, "limit": 10}
    assert ov["today"]["new_left"] == 0 and all(c["new_left"] == 0 for c in ov["courses"] if c["enrolled"])
    # a session of a course with nothing due holds no new items either (the backlog is over everything studied)
    assert engine.build_session("lb-a1", now=T0)["new"] == 0
    assert engine.build_session(now=T0)["new"] == 0
    # "Learn more today" is the learner's override: what was asked for is offered, and only that
    engine.learn_more("lb-a1", 2, now=T0)
    ov = engine.overview(now=T0)
    assert {c["id"]: c["new_left"] for c in ov["courses"] if c["enrolled"]} == {"la-a1": 0, "lb-a1": 2}
    assert engine.build_session("lb-a1", now=T0)["new"] == 2


# ---------------------------------------------------------------- 5: when the next review is
def test_home_is_told_when_the_next_review_is(small):
    engine.enroll("la-a1")
    for it in _items("la-a1"):
        _known(it["id"], T0 + 30 * DAY)
    assert engine.overview(now=T0)["today"]["next_days"] == 30       # all learned: the next review, a month away
    del state.get()["cards"][_items("la-a1")[0]["id"]]
    assert engine.overview(now=T0)["today"]["next_days"] == 1        # something new to learn tomorrow
    engine.set_settings({"new_per_day": 0})
    assert engine.overview(now=T0)["today"]["next_days"] == 30       # new items switched off: the next review
    state.get()["cards"].clear()
    assert engine.overview(now=T0)["today"]["next_days"] is None     # nothing scheduled at all


# ---------------------------------------------------------------- 14: "I don't know"
def test_i_dont_know_is_graded_as_a_wrong_answer_is(small):
    """The page sends no answer; the server grades it as it grades any wrong one: the same review, a mistake logged,
    the answer shown. Nothing new in the scheduler."""
    engine.enroll("lb-a1")
    a, b = _items("lb-a1")[:2]
    now = time.time()                            # (the answers below are graded at the clock's time)
    for it in (a, b):
        _known(it["id"], now - 3600, s=20.0)
    s = engine.build_session("lb-a1", now=now)
    asked = {ex["item"]: ex["mode"] for ex in s["exercises"]}
    assert asked[a["id"]] == asked[b["id"]] == "type_l2"
    client = TestClient(app)
    out = {}
    for it, given in ((a, ""), (b, "zzz")):
        r = client.post("/api/answer", json={"session": s["session"], "item": it["id"], "mode": "type_l2", "answer": given})
        assert r.status_code == 200, r.text
        out[it["id"]] = r.json()
        assert not out[it["id"]]["correct"] and out[it["id"]]["expected"] == it["l2"] and "next_days" in out[it["id"]]
    cards, miss = state.get()["cards"], state.get()["mistakes"]
    assert out[a["id"]]["next_days"] == out[b["id"]]["next_days"]
    for k in ("s", "d", "due", "reps", "lapses", "ok"):
        assert cards[a["id"]][k] == pytest.approx(cards[b["id"]][k]), k
    assert cards[a["id"]]["lapses"] == 1 and a["id"] in miss and b["id"] in miss and miss[a["id"]]["given"] == ""
    src = (STATIC / "main.js").read_text(encoding="utf-8")
    assert src.count('id="s-idk"') == 2           # a typed exercise, and a line of a conversation


# ---------------------------------------------------------------- 2, 12, 13: what the pages say
def test_the_pages_say_what_is_true():
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    reader = (STATIC / "reader.js").read_text(encoding="utf-8")
    # the app is a program on this computer: there is no connection to check
    assert "Check your connection" not in main and "Check that it is running" not in main
    assert "is not running" in main and "python -m nereid" in main
    # nothing is "coming": a language with no dictionary has no lookup, said plainly
    assert "coming" not in reader.lower()
    assert "(no lookup)" in reader
    # every setting's input has a label tied to it
    for sid in ("set-new", "set-size", "set-ret", "set-audio", "set-hand"):
        assert f"named('{sid}'," in main, sid
    assert "const named = (id, title) => `<label for=\"${id}\">" in main



def test_a_mistakes_right_answer_is_text_for_every_kind_of_item(real):
    """QA P2P-1: a missed certificate question's "should be" showed the index of its right choice ("3"), or nothing
    for the first choice or a choose-N question. Every kind of item gives its right answer as the learner reads it,
    the same on the mistakes list, sure but wrong and a unit's page (engine.expected_text)."""
    from nereid import hands
    st = state.get()
    seen = {}
    for it in packs.item_index().values():
        if it["type"] not in seen and it["type"] != "listening" and not it["pack"].startswith("my-"):
            seen[it["type"]] = it
    assert {"mcq", "multi", "order", "vocab", "cloze", "glyph", "concept", "dialogue", *engine.HANDS_TYPES} <= set(seen)
    extra = [it for it in packs.item_index().values() if it["type"] == "mcq" and it["answer"] == 0][:1]
    items = [*seen.values(), *extra]
    st["settings"]["courses"] = sorted({it["pack"] for it in items})
    for it in items:
        st["mistakes"][it["id"]] = {"n": 1, "ts": T0, "given": "zzz"}
    rows = {r["item"]: r for r in engine.mistakes(limit=1000)["items"]}
    for it in items:
        want = rows[it["id"]]["expected"]
        t = it["type"]
        assert isinstance(want, str) and want.strip(), (it["id"], want)
        assert not want.strip().isdigit() or t == "pin", (it["id"], want)
        if t == "mcq":
            assert engine.check(it, "mcq", want)["correct"], (it["id"], want)
        elif t in ("multi", "order", "dialogue"):
            assert all(x in want for x in engine.truth_list(it)), (it["id"], want)
        elif t in engine.HANDS_TYPES:
            assert want == hands.answer_text(it)
        elif t == "cloze":
            assert it["answer"] in want
        elif t == "glyph":
            assert engine.check(it, "glyph_type", want)["correct"], (it["id"], want)
        elif t in ("vocab", "phrase"):
            assert engine.check(it, "type_l2", want)["correct"], (it["id"], want)
        assert engine.expected_text(it) == want
        pub = engine._public_item(it)
        if t in ("mcq", "multi", "order", *engine.HANDS_TYPES):
            assert "answer" not in pub and pub["correct"] == want


def test_the_placement_offer_says_how_far_the_test_reaches(real):
    """QA P2P-4: the offer said "50 units" and "it asks about every unit" of a course whose test reaches 30. The offer
    is given the server's own count (place_units), the one the test's counter uses."""
    for cid in ("security-plus", "ccna", "cissp"):
        engine.enroll(cid)
        row = next(c for c in engine.overview(now=T0)["courses"] if c["id"] == cid)
        assert row["place_units"] == engine.placement_start(cid, now=T0)["units"] < len(row["units"])
    assert all("place_units" not in c for c in engine.overview(now=T0)["courses"] if c["id"].startswith("spanish"))
    src = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "The test reaches the first ${num(reach)}; the rest you then learn in order." in src
    assert "it asks about every unit" not in src


def test_counts_of_one_are_said_in_the_singular(real):
    """QA P2P-6: "Learn 1 more items to unlock the checkpoint test." Each count built into a sentence follows the
    plural rule: the checkpoint's need, the import's refusal, a log's lines, a put-back's lines."""
    engine.enroll("spanish-a1")
    st = state.get()
    items = [it for u in packs.get("spanish-a1")["units"] for it in u["items"]]
    for k, it in enumerate(items[:19]):
        st["cards"][it["id"]] = {"s": 5.0, "d": 5.0, "due": T0 + 9 * 86400, "last": T0, "reps": 1, "lapses": 0, "seen": T0}
    assert engine.test_info("spanish-a1", now=T0)["need"] == "Learn 1 more item to unlock the checkpoint test."
    st["cards"].pop(items[0]["id"])
    assert engine.test_info("spanish-a1", now=T0)["need"] == "Learn 2 more items to unlock the checkpoint test."
    app_src = (pathlib.Path(engine.__file__).parent / "app.py").read_text(encoding="utf-8")
    assert "you have {have} items learned" not in app_src
    for name, bad in (("hands.js", "${num(want)} lines found"), ("langpractice.js", "${num(last.n)} lines the same"),
                      ("main.js", "${num(r.error.have)} items you have")):
        assert bad not in (STATIC / name).read_text(encoding="utf-8"), name
