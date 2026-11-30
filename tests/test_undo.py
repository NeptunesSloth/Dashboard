"""Undo the last answer (undo.py): answer + undo leaves the state exactly as it was before the answer, for every
exercise form; the same exercise can then be answered again as a first answer. One level, once per item per
session, never for tests, placement, the games or a listening conversation, never after the session closed, a newer
one opened, a restore, or the card set aside; and while the date reads wrong it still works (nothing was scheduled)."""
import copy
import json
import time

import pytest
from fastapi.testclient import TestClient

from nereid import aside, clock, engine, games, packs, state, undo
from nereid.app import app

client = TestClient(app)
DAY = 86400.0


@pytest.fixture(autouse=True)
def real(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    packs.load_all(force=True)
    state.reset_for_tests()
    games._open.clear()
    undo.forget()
    undo._used.clear()
    yield
    undo.forget()
    undo._used.clear()
    state.reset_for_tests()


def _dump() -> str:
    return json.dumps(state.get())


def _issue(ids: list[str], practice: bool = False, now: float | None = None) -> str:
    """A session that issued these items (as build_session records them)."""
    with state.LOCK:
        sid = engine._open_session(state.get(), list(ids), practice, now or time.time())
        state.save()
    return sid


def _same_as(before: str) -> None:
    """The state now is the state ``before``, but for the day's count of undos (and a day record that holds
    nothing else, made only to keep that count)."""
    now, was = copy.deepcopy(state.get()), json.loads(before)
    blank = {"answers": 0, "correct": 0, "reviews": 0, "new": 0, "sessions": 0, "secs": 0, "new_by_course": {},
             "half_by_course": {}, "courses": [], "typed": 0}
    for k in list(now["days"]):
        n = now["days"][k].pop("undos", 0)
        had = was["days"].get(k, {}).get("undos", 0)
        assert n == had + 1 or (n == had == 0)
        if had:
            now["days"][k]["undos"] = had
        if k not in was["days"] and n and now["days"][k] == blank:
            now["days"].pop(k)
    assert json.dumps(now) == before


def _post(path: str, body: dict):
    r = client.post(path, json=body)
    return r.status_code, r.json()


def _answer(sid: str, item: str, mode: str, given, **kw) -> dict:
    code, res = _post("/api/answer", {"session": sid, "item": item, "mode": mode, "answer": given, **kw})
    assert code == 200, res
    return res


def _undo(sid: str) -> tuple[int, dict]:
    return _post("/api/undo", {"session": sid})


def _first(type_: str, pred=lambda it: True) -> dict:
    return next(it for it in packs.item_index().values() if it["type"] == type_ and pred(it))


def _right(it: dict, mode: str):
    if mode in engine.LIST_MODES:
        return engine.truth_list(it)
    if mode in ("type_l2", "listen", "build_l2", "glyph_type"):
        return engine._accepted(it)[0]
    if mode == "cloze_type":
        return it["answer"]
    return engine._truth(it, mode)


def _wrong(mode: str):
    return ["zzz"] if mode in engine.LIST_MODES else "zzz"


def _round(it_id: str, send, practice: bool = False) -> dict:
    """Issue one item in a new session, answer it with ``send(sid)``, undo: the state is as it was, and the same
    item can be answered again in that session as a first answer (it is scheduled)."""
    sid = _issue([it_id], practice)
    before = _dump()
    res = send(sid)
    assert res.get("undo") is True, res
    code, out = _undo(sid)
    assert code == 200 and out["ok"], out
    _same_as(before)
    assert state.get()["sessions"][sid]["items"][it_id] == 0
    return res


# ---------------------------------------------------------------- every form
def test_every_exercise_form_is_put_back_exactly():
    done = []
    for t, modes in engine._MODES.items():
        if t == "listening":
            continue
        for mode in sorted(modes):
            if t == "pin" and mode == "pic_drag":
                continue                                  # a whole picture: below
            it = _first(t)
            ok = engine.check(it, mode, _right(it, mode))
            assert ok["correct"], (t, mode)
            for given in (_right(it, mode), _wrong(mode)):
                res = _round(it["id"], lambda sid, g=given: _answer(sid, it["id"], mode, g))
                assert res["correct"] == (given == _right(it, mode))
            done.append((t, mode))
    assert len(done) == sum(len(m) for t, m in engine._MODES.items() if t != "listening") - 1


def test_a_whole_picture_is_one_answer():
    pin = _first("pin")
    pins = [it for it in packs.item_index().values() if it["type"] == "pin" and it["group"] == pin["group"]]
    sid = _issue([p["id"] for p in pins])
    before = _dump()
    code, res = _post("/api/answer/picture", {"session": sid, "pins": [{"item": p["id"], "answer": "zzz" if i else p["l2"]}
                                                                         for i, p in enumerate(pins)]})
    assert code == 200 and res["undo"] is True and res["right"] == 1
    assert all(p["id"] in state.get()["cards"] for p in pins)
    assert _undo(sid)[0] == 200
    _same_as(before)
    assert not any(p["id"] in state.get()["cards"] for p in pins)


def test_handwriting_and_the_paper_self_check_and_dialogue_lines():
    glyph = _first("glyph")
    _round(glyph["id"], lambda sid: _post("/api/answer/write", {"session": sid, "item": glyph["id"], "chars": []})[1])
    for verdict in ("right", "wrong"):
        _round(glyph["id"], lambda sid, v=verdict: _answer(sid, glyph["id"], "glyph_self", v))
    dia = _first("dialogue")
    for mode in ("dialogue_type", "dialogue_build"):
        _round(dia["id"], lambda sid, m=mode: _answer(sid, dia["id"], m, engine.truth_list(dia)))
        _round(dia["id"], lambda sid, m=mode: _answer(sid, dia["id"], m, []))


def test_hands_on_questions_are_one_answer():
    for t in engine.HANDS_TYPES:
        it = _first(t)
        for given in (engine.truth_list(it), []):
            res = _round(it["id"], lambda sid, g=given: _answer(sid, it["id"], t, g))
            assert res["correct"] == bool(given)


def test_a_review_and_a_practice_answer():
    it = _first("vocab")
    now = time.time()
    state.get()["cards"][it["id"]] = {"s": 3.0, "d": 5.0, "due": now - 60, "last": now - 3 * DAY, "reps": 2, "lapses": 0,
                                      "seen": now - 9 * DAY, "ok": 2}
    state.get()["mistakes"] = {it["id"]: {"n": 1, "ts": now - 3 * DAY, "given": "x"}}
    for given in ("zzz", it["l2"]):
        _round(it["id"], lambda sid, g=given: _answer(sid, it["id"], "type_l2", g))
        _round(it["id"], lambda sid, g=given: _answer(sid, it["id"], "type_l2", g), practice=True)


# ---------------------------------------------------------------- what is put back
def test_the_day_the_mistakes_and_the_games_records_and_the_count():
    it = _first("vocab")
    other = _first("vocab", lambda x: x["pack"] == it["pack"] and x["id"] != it["id"])
    sid = _issue([it["id"], other["id"]])
    _answer(sid, other["id"], "choose_l1", engine._truth(other, "choose_l1"))     # the day already has an answer
    before = _dump()
    res = _answer(sid, it["id"], "type_l2", other["l2"])                         # wrong, and another item's word
    assert not res["correct"]
    st = state.get()
    day = engine.day_of(st, time.time())
    assert st["days"][day]["answers"] == 2 and it["id"] in st["mistakes"] and it["id"] in st["games"]["missed"]
    assert _undo(sid)[0] == 200
    _same_as(before)
    assert it["id"] not in st["mistakes"] and it["id"] not in st["games"].get("missed", {})
    assert st["days"][day]["answers"] == 1 and st["days"][day]["undos"] == 1
    assert engine.stats()["undos"] == 1 and engine.stats()["days"][-1]["undos"] == 1
    # the count survives a save and a load; a day with none carries no count (an old save loads unchanged)
    clean = state.sanitize(json.loads(_dump()))
    assert clean["days"][day]["undos"] == 1
    assert "undos" not in state.sanitize({"days": {day: {"answers": 3}}})["days"][day]
    # the same exercise answered again is a first answer: graded and scheduled as one
    again = _answer(sid, it["id"], "type_l2", it["l2"])
    assert again["correct"] and "next_days" in again and st["cards"][it["id"]]["reps"] == 1


def test_a_new_characters_half_place_is_given_back():
    def script(it):
        unit = next(u for u in packs.get(it["pack"])["units"] if u["id"] == it["unit"])
        return engine._cost(it, unit) == 1
    g = _first("glyph", script)
    sid = _issue([g["id"]])
    before = _dump()
    _answer(sid, g["id"], "glyph_choose", engine._truth(g, "glyph_choose"))
    day = state.get()["days"][engine.day_of(state.get(), time.time())]
    assert day["half_by_course"] == {g["pack"]: 1} and day["new"] == 1
    assert _undo(sid)[0] == 200
    _same_as(before)


def test_an_echo_and_a_repeat_after_a_miss():
    it = _first("vocab")
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "choose_l1", engine._truth(it, "choose_l1"))         # the first look, scheduled
    mid = _dump()
    echo = _answer(sid, it["id"], "type_l2", "zzz")                              # the second look: practice
    assert echo["undo"] is True and "next_days" not in echo
    assert _undo(sid)[0] == 200
    _same_as(mid)
    other = _first("vocab", lambda x: x["id"] != it["id"])
    sid = _issue([other["id"]])
    _answer(sid, other["id"], "type_l2", "zzz")
    mid = _dump()
    again = _answer(sid, other["id"], "type_l2", other["l2"], retry=True)
    assert again["undo"] is True
    assert _undo(sid)[0] == 200
    _same_as(mid)


# ---------------------------------------------------------------- the rules
def test_once_per_item_per_session_and_one_level():
    a, b = _first("vocab"), _first("vocab", lambda x: x["id"] != _first("vocab")["id"])
    sid = _issue([a["id"], b["id"]])
    _answer(sid, a["id"], "type_l2", "zzz")
    assert _undo(sid)[0] == 200
    assert _undo(sid)[0] == 409                              # undo cannot be undone, nor repeated
    res = _answer(sid, a["id"], "type_l2", a["l2"])
    assert "undo" not in res and _undo(sid)[0] == 409       # that item, once per session
    _answer(sid, b["id"], "type_l2", "zzz")
    mid = _dump()
    res = _answer(sid, b["id"], "type_l2", b["l2"], retry=True)
    assert res["undo"] is True
    assert _undo(sid)[0] == 200                              # the last answer only ...
    _same_as(mid)
    assert _undo(sid)[0] == 409                              # ... never the one before it


def test_forgotten_when_the_session_closes_or_a_newer_one_opens_or_on_a_restore():
    it = _first("vocab")
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", "zzz")
    engine.finish_session(session=sid)
    after = _dump()
    assert _undo(sid)[0] == 409
    assert _dump() == after
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", "zzz")
    _issue([it["id"]])                                       # a new session
    assert _undo(sid)[0] == 409
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", "zzz")
    assert state.import_(json.loads(_dump()))
    assert _undo(sid)[0] == 409
    assert _undo("nope")[0] == 409 and _undo("")[0] == 409


def test_a_card_set_aside_after_its_answer_stays_out_of_the_schedule():
    it = _first("vocab")
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", it["l2"])
    assert aside.put(it["id"])["ok"]
    after = _dump()
    code, res = _undo(sid)
    assert code == 409 and "set aside" in res["detail"]
    assert _dump() == after


def test_anything_changed_since_refuses_and_touches_nothing():
    a = _first("vocab")
    b = _first("vocab", lambda x: x["id"] != a["id"])
    sid = _issue([a["id"], b["id"]])
    _answer(sid, a["id"], "type_l2", "zzz")
    engine.answer(b["id"], "type_l2", "zzz", session=sid)    # another window, past the wrapper
    after = _dump()
    assert _undo(sid)[0] == 409
    assert _dump() == after


def test_tests_placement_games_and_listening_have_nothing_to_undo():
    engine.enroll("security-plus")
    t = engine.start_test("security-plus")
    engine.submit_test(t["test"], [])
    assert _undo(t["test"])[0] == 409
    p = engine.placement_start("security-plus")
    assert _undo(p["placement"])[0] == 409
    # a listening conversation: graded question by question on its own route, never offered
    engine.enroll("spanish")
    engine.enroll("spanish-listen")
    st = state.get()
    for u in packs.get("spanish-a1")["units"][:4]:
        for it in u["items"]:
            st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": time.time() + 20 * DAY, "last": time.time() - DAY,
                                     "reps": 3, "lapses": 0, "seen": time.time() - 5 * DAY, "ok": 3}
    s = engine.build_session("spanish-listen", voices=["es"])
    ex = next(e for e in s["exercises"] if e["mode"] == "listening")
    word = _first("vocab", lambda x: x["pack"] == "spanish-a1")
    state.get()["sessions"][s["session"]]["items"][word["id"]] = 0          # (as if the session had issued it too)
    _answer(s["session"], word["id"], "type_l2", "zzz")       # a card first, then the conversation
    for q in ex["questions"]:
        r = _post("/api/listen/answer", {"session": s["session"], "item": ex["item"], "n": q["n"],
                                         "answer": q["options"][0] if q.get("options") else []})[1]
        assert "undo" not in r
    assert r["done"]
    after = _dump()
    assert _undo(s["session"])[0] == 409                      # neither the conversation nor the card before it
    assert _dump() == after
    code, _ = _post("/api/answer", {"session": s["session"], "item": ex["item"], "mode": "listening", "answer": "x"})
    assert code == 400


def test_while_the_date_reads_wrong_undo_still_works(monkeypatch):
    monkeypatch.setattr(clock, "ENABLED", True)
    it = _first("vocab")
    st = state.get()
    st["clock"] = {**clock.blank(), "newest": time.time() + 30 * DAY, "last": time.time() + 30 * DAY}
    assert clock.wrong(st, time.time()) == "behind"
    sid = _issue([it["id"]])
    before = _dump()
    res = _answer(sid, it["id"], "type_l2", it["l2"])
    assert res["held"] and res["undo"] is True and it["id"] not in st["cards"]
    assert _undo(sid)[0] == 200
    _same_as(before)


def test_the_page_offers_it_on_the_verdict_and_nowhere_else():
    js = client.get("/undo.js")
    assert js.status_code == 200 and "Undo this answer" in js.text and "/api/undo" in js.text
    assert "'/undo.js'" in client.get("/sw.js").text
    main = client.get("/main.js").text
    assert "from '/undo.js'" in main
    # the tests, placement and the games draw their own pages: none of them carries the control
    for f in ("games.js", "listening.js", "hands.js", "pictures.js", "handwriting.js"):
        assert "undo" not in client.get(f"/{f}").text.lower()
