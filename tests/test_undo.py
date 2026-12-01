"""Undo the last answer (undo.py): answer + undo leaves the state exactly as it was before the answer, for every
exercise form; the same exercise can then be answered again as a first answer. One level, once per item per
session, never for tests, placement, the games or a listening conversation, never after the session closed, a newer
one opened, a restore, or the card set aside; never offered on an answer that changed nothing (a "once more", a
second look, a practice or held answer that wrote nothing), so the card's one undo of the day is not spent on it."""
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
    undo._used.clear()                                       # (these tests undo the same item again on purpose)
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
    # practice: a right answer takes the card off the mistakes (undone); a wrong one writes nothing (not offered)
    _round(it["id"], lambda sid: _answer(sid, it["id"], "type_l2", it["l2"]), practice=True)
    sid = _issue([it["id"]], True)
    assert "undo" not in _answer(sid, it["id"], "type_l2", "zzz") and _undo(sid)[0] == 409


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


def test_an_echo_and_a_repeat_after_a_miss_change_nothing_so_offer_no_undo():
    """A second look and a "once more" repeat are practice: they put nothing anywhere, so undo is not offered on
    them, and the card's one undo of the day is not spent (its next scheduled answer can still be undone)."""
    it = _first("vocab")
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "choose_l1", engine._truth(it, "choose_l1"))         # the first look, scheduled
    mid = _dump()
    echo = _answer(sid, it["id"], "type_l2", "zzz")                              # the second look: practice
    assert "undo" not in echo and "next_days" not in echo
    assert _undo(sid)[0] == 409
    assert _dump() == mid and not undo._used
    other = _first("vocab", lambda x: x["id"] != it["id"])
    sid = _issue([other["id"]])
    _answer(sid, other["id"], "type_l2", "zzz")
    mid = _dump()
    again = _answer(sid, other["id"], "type_l2", other["l2"], retry=True)
    assert "undo" not in again
    assert _undo(sid)[0] == 409
    assert _dump() == mid and not undo._used and engine.stats()["undos"] == 0
    sid = _issue([other["id"]])                                                   # its undo of the day is still there
    assert _answer(sid, other["id"], "type_l2", "zzz")["undo"] is True
    assert _undo(sid)[0] == 200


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
    res = _answer(sid, b["id"], "type_l2", b["l2"], retry=True)  # the "once more": changes nothing, no undo
    assert "undo" not in res
    assert _undo(sid)[0] == 409                              # the last answer only, never the one before it
    assert _dump() == mid


def test_forgotten_when_the_session_closes_or_a_newer_one_opens_or_on_a_restore():
    it = _first("vocab")
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", "zzz")
    engine.finish_session(session=sid)
    after = _dump()
    code, res = _undo(sid)
    assert code == 409 and "has ended" in res["detail"]
    assert _dump() == after
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "type_l2", "zzz")
    _issue([it["id"]])                                       # a new session
    code, res = _undo(sid)
    assert code == 409 and res["detail"] == "Another session was started after this one, so this answer stays as it is."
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


def test_while_the_date_reads_wrong_an_answer_changes_nothing_so_offers_no_undo(monkeypatch):
    monkeypatch.setattr(clock, "ENABLED", True)
    it = _first("vocab")
    st = state.get()
    st["clock"] = {**clock.blank(), "newest": time.time() + 30 * DAY, "last": time.time() + 30 * DAY}
    assert clock.wrong(st, time.time()) == "behind"
    sid = _issue([it["id"]])
    res = _answer(sid, it["id"], "type_l2", it["l2"])
    assert res["held"] and "undo" not in res and it["id"] not in st["cards"]
    assert _undo(sid)[0] == 409 and not undo._used
    # a held answer that did write something (a right one takes the card off the mistakes) can still be undone
    st["mistakes"] = {it["id"]: {"n": 1, "ts": time.time(), "given": "x"}}
    sid = _issue([it["id"]])
    before = _dump()
    res = _answer(sid, it["id"], "type_l2", it["l2"])
    assert res["held"] and res["undo"] is True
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


# ---------------------------------------------------------------- review: what an answer may change, and the seam
def _changed(was: dict, now: dict) -> set:
    """Where two states differ: a top-level key, or (cards, days, sessions) the entry of one."""
    out = set()
    for k in set(was) | set(now):
        if was.get(k) == now.get(k):
            continue
        if k in ("cards", "days", "sessions") or k in {top for top, _ in undo.NESTED}:
            out |= {(k, i) for i in set(was[k]) | set(now[k]) if was[k].get(i) != now[k].get(i)}
        else:
            out.add((k,))
    return out


def _uncovered(was: dict, now: dict, sid: str, items: list[str]) -> set:
    day = engine.day_of(now, time.time())
    kept = {("cards", i) for i in items} | {("days", day), ("sessions", sid)} | {(k,) for k in undo.WHOLE} | set(undo.NESTED)
    return _changed(was, now) - kept


def test_an_answer_changes_nothing_undo_does_not_keep(monkeypatch):
    """The guard for the seam: for every exercise form, new and as a review, right and wrong, and while the date
    reads wrong, an answer changes nothing outside what ``undo._parts`` keeps. A feature whose answer writes a new
    top-level key fails here until the key is added to ``undo.WHOLE`` (one line); then undo puts it back too."""
    seen = 0
    for t, modes in engine._MODES.items():
        if t == "listening":
            continue
        for mode in sorted(modes):
            it = _first(t)
            for review in (False, True):
                for given in (_right(it, mode) if mode != "glyph_write" else {"chars": []}, _wrong(mode)):
                    state.reset_for_tests()
                    st = state.get()
                    if review:
                        st["cards"][it["id"]] = {"s": 3.0, "d": 5.0, "due": time.time() - 60, "last": time.time() - 3 * DAY,
                                                 "reps": 2, "lapses": 0, "seen": time.time() - 9 * DAY, "ok": 2}
                        st["mistakes"][it["id"]] = {"n": 1, "ts": time.time() - DAY, "given": "x"}
                    sid = _issue([it["id"]])
                    was = copy.deepcopy(state.get())
                    engine.answer(it["id"], mode, given, session=sid, sure=True)     # (a certificate question: "Sure", prompts.py)
                    assert not _uncovered(was, state.get(), sid, [it["id"]]), (t, mode, review)
                    seen += 1
    assert seen >= 4 * (sum(len(m) for m in engine._MODES.values()) - len(engine._MODES["listening"]))
    # the guard catches a key an answer writes and undo does not keep: say, a new ledger per day and pack
    it = _first("vocab")
    real = engine.answer

    def tallying(item_id, mode, given, **kw):
        out = real(item_id, mode, given, **kw)
        with state.LOCK:
            t = state.get().setdefault("ledger", {}).setdefault(engine.day_of(state.get(), time.time()), {})
            t[it["pack"]] = [t.get(it["pack"], [0, 0])[0] + 1, 0]
        return out
    monkeypatch.setattr(engine, "answer", tallying)
    state.reset_for_tests()
    sid = _issue([it["id"]])
    was = copy.deepcopy(state.get())
    engine.answer(it["id"], "type_l2", "zzz", session=sid)
    assert _uncovered(was, state.get(), sid, [it["id"]]) == {("ledger",)}
    # ... and with the one line added, undo puts it back with the rest
    monkeypatch.setattr(undo, "WHOLE", (*undo.WHOLE, "ledger"))
    state.reset_for_tests()
    sid = _issue([it["id"]])
    before = _dump()
    _answer(sid, it["id"], "type_l2", "zzz")
    assert "ledger" in state.get() and _undo(sid)[0] == 200
    _same_as(before)


def _studied(days: int = 4) -> float:
    """A state with some history: three languages with their add-ons and a certificate, ``days`` days studied
    (four in five answers right), and a full mistakes list (an answer then also lets the oldest one go)."""
    import random
    rnd = random.Random(5)
    for c in ("spanish", "japanese", "korean", "spanish-talk", "japanese-pictures", "korean-pictures", "security-plus"):
        engine.enroll(c)
    base = time.time() - days * DAY
    for k in range(days):
        now = base + k * DAY
        for c in ("spanish", "japanese", "korean", "spanish-talk", "japanese-pictures", "security-plus"):
            s = engine.build_session(c, now=now)
            for ex in s.get("exercises", []):
                if ex["mode"] not in ("intro", "listening"):
                    _send(s["session"], ex, rnd.random() < 0.8)[1](now)
                now += 5
            engine.finish_session(session=s.get("session"), now=now)
            now += 5
    st = state.get()
    for n in range(2100 - len(st["mistakes"])):
        st["mistakes"][f"old-{n}"] = {"n": 1, "ts": base - DAY + n, "given": "x"}
    return base + days * DAY


def _send(sid: str, ex: dict, ok: bool):
    """(items, run) for one exercise of a session, answered right or wrong, as the route would call it."""
    index = packs.item_index()
    if ex["mode"] == "pic_drag":
        pins = [{"item": p["item"], "answer": index[p["item"]]["l2"] if ok else "zzz"} for p in ex["pins"]]
        return [p["item"] for p in pins], lambda now: engine.answer_picture(pins, session=sid, now=now)
    it, mode = index[ex["item"]], ex["mode"]
    given = {"chars": []} if mode == "glyph_write" else _right(it, mode) if ok else _wrong(mode)
    return [ex["item"]], lambda now: engine.answer(ex["item"], mode, given, session=sid, now=now)


def test_a_studied_state_is_put_back_byte_for_byte_and_scheduled_as_if_never_undone():
    """On a state with history (sessions, reviews, a full mistakes list, the games' log), every exercise of the next
    day's sessions: answered (wrong, then right) and undone, the whole state is what it was, byte for byte in
    canonical JSON but for the day's count of undos; and the other answer given after the undo leaves the state, and
    gets the result, that it would have had if the first had never been given (a twin state that never undid)."""
    now = _studied()
    forms = set()
    for c in ("spanish", "japanese", "korean-pictures", "spanish-talk", "security-plus"):
        s = engine.build_session(c, now=now)
        sid = s["session"]
        for ex in s["exercises"]:
            if ex["mode"] in ("intro", "listening"):
                continue
            if ex.get("echo"):                  # a second look: practice, it changes nothing, so no undo is offered
                before = json.dumps(state.get(), sort_keys=True)
                assert "undo" not in undo.answered(sid, *_send(sid, ex, False), now), ex
                assert json.dumps(state.get(), sort_keys=True) == before
                forms.add("echo")
                continue
            for ok in (False, True):
                live = state.get()
                before = json.dumps(live, sort_keys=True)
                twin = copy.deepcopy(live)
                items, run = _send(sid, ex, ok)
                assert undo.answered(sid, items, run, now).get("undo") is True, ex
                assert undo.undo(sid)["ok"]
                for d in live["days"].values():
                    d.pop("undos", None)
                for k in [k for k, d in live["days"].items() if not any(d.values()) and k not in json.loads(before)["days"]]:
                    del live["days"][k]         # (the first answer of a new day: its record stays, to hold the count of undos)
                assert json.dumps(live, sort_keys=True) == before, ex
                undo._used.clear()
                again = undo.answered(sid, items, _send(sid, ex, not ok)[1], now + 1)
                state._state = twin
                want = _send(sid, ex, not ok)[1](now + 1)
                state._state = live
                assert {k: v for k, v in again.items() if k != "undo"} == want, ex
                assert json.dumps(live, sort_keys=True) == json.dumps(twin, sort_keys=True), ex
                live.clear()
                live.update(json.loads(before))                     # (the same state again for the next round)
                undo.forget()
                forms.add(ex["mode"])
            _send(sid, ex, True)[1](now)
            now += 5
        engine.finish_session(session=sid, now=now)
        now += 5
    assert {"choose_l1", "mcq", "echo"} <= forms, forms      # (type_l2, pic_tap: every form, above; here as echoes)


def test_once_per_card_a_day_even_in_a_new_session():
    """Undone, then the session left and a new one started: the same card is not offered undo again that day (else
    leaving and starting again would give it without limit). Another card is; the next day the first is again."""
    a, b = _first("vocab"), _first("vocab", lambda x: x["id"] != _first("vocab")["id"])
    sid = _issue([a["id"]])
    _answer(sid, a["id"], "type_l2", "zzz")
    assert _undo(sid)[0] == 200
    sid = _issue([a["id"], b["id"]])                          # left, and a new session issues it again
    assert "undo" not in _answer(sid, a["id"], "type_l2", "zzz")
    assert _answer(sid, b["id"], "type_l2", "zzz")["undo"] is True
    sid = _issue([a["id"]], now=time.time() + DAY)            # the next day
    res = undo.answered(sid, [a["id"]], lambda now: engine.answer(a["id"], "type_l2", "zzz", session=sid, now=now),
                        time.time() + DAY)
    assert res["undo"] is True


def test_two_sessions_started_the_same_instant():
    it = _first("vocab")
    now = time.time()
    _issue([it["id"]], now=now)
    sid = _issue([it["id"]], now=now)                         # opened later, at the same instant
    _answer(sid, it["id"], "type_l2", "zzz")
    assert _undo(sid)[0] == 200


def test_only_what_the_answer_changed_is_checked_and_put_back():
    """A game played in another window after a right answer (which left the games' log alone) does not stop the undo,
    and is kept; after a wrong answer (which wrote to that log) it does, and nothing is touched."""
    a = _first("vocab")
    sid = _issue([a["id"]])
    _answer(sid, a["id"], "type_l2", a["l2"])
    games._g(state.get())["plays"].append([time.time(), "quick", a["id"], "x", 1, 900])
    assert _undo(sid)[0] == 200
    assert len(state.get()["games"]["plays"]) == 1 and a["id"] not in state.get()["cards"]
    b = _first("vocab", lambda x: x["id"] != a["id"])
    sid = _issue([b["id"]])
    _answer(sid, b["id"], "type_l2", "zzz")
    games._g(state.get())["plays"].append([time.time(), "quick", b["id"], "x", 1, 900])
    after = _dump()
    code, res = _undo(sid)
    assert code == 409 and "changed" in res["detail"]
    assert _dump() == after


def test_a_save_that_fails_during_the_undo(tmp_path, monkeypatch):
    """The undo is made in memory and said; the save that failed is said as every failed save is (the header the page
    keeps its notice up for), and the next save that works keeps it."""
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / "s.json"))
    state.reset_for_tests()
    it = _first("vocab")
    sid = _issue([it["id"]])
    before = _dump()
    _answer(sid, it["id"], "type_l2", "zzz")

    def refuse(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(state, "_atomic_write", refuse)
    r = client.post("/api/undo", json={"session": sid})
    assert r.status_code == 200 and r.headers.get("x-nereid-unsaved") == "1"
    _same_as(before)
    monkeypatch.undo()
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / "s.json"))
    state.save()
    assert not state.unsaved()
    saved = json.loads((tmp_path / "s.json").read_text())
    assert it["id"] not in saved["cards"] and sum(d.get("undos", 0) for d in saved["days"].values()) == 1


def test_a_sure_miss_is_undone_exactly_and_the_settings_changed_since_are_kept():
    """prompts.py: an answer marked "Sure" and wrong puts its card on the "sure, but wrong" list; undo takes it off
    again, byte for byte. The prompts' switches and pre-question offers are not the answer's: changed between the
    answer and the undo, they neither stop the undo nor are put back by it."""
    from nereid import prompts
    it = _first("mcq", lambda x: prompts.eligible(x))
    engine.enroll(it["pack"])
    sid = _issue([it["id"]])
    before = _dump()
    res = _answer(sid, it["id"], "mcq", "zz", sure=True)
    assert res["sure_said"] == prompts.SURE_MISS and it["id"] in state.get()["prompts"]["sure_wrong"]
    assert _undo(sid)[0] == 200
    _same_as(before)
    # a right answer marked "Not sure" (Hard, a guess), undone, then a setting changed before an undo
    res = _answer(sid, it["id"], "mcq", engine._truth(it, "mcq"), sure=False)
    assert res["sure_said"] == prompts.GUESS
    undo._used.clear()
    state.reset_for_tests()
    engine.enroll(it["pack"])
    sid = _issue([it["id"]])
    _answer(sid, it["id"], "mcq", "zz", sure=True)
    prompts.set_on({"why": "never"})
    with state.LOCK:
        state.get()["prompts"]["pre"]["x/y"] = "skipped"
    assert _undo(sid)[0] == 200
    rec = state.get()["prompts"]
    assert rec["sure_wrong"] == {} and rec["on"]["why"] == "never" and rec["pre"] == {"x/y": "skipped"}


def test_a_card_answered_in_two_tabs_is_reviewed_once():
    """QA FORM-3: two sessions (two tabs) built before either answers both issue the same due card; it was reviewed
    twice a minute apart (reps and its rung climbed twice). The second answer, from the session opened before the
    first was given, is practice: said so, never scheduled; undo stays exact either way."""
    it = _first("mcq")
    st = state.get()
    t0 = time.time()
    st["cards"][it["id"]] = engine.fsrs.review(engine.fsrs.new_card(), 3, t0 - 10 * DAY)
    a, b = _issue([it["id"]], now=t0 - 60), _issue([it["id"]], now=t0 - 50)           # tab A, then tab B
    ra = _answer(a, it["id"], "mcq", _right(it, "mcq"))
    once = copy.deepcopy(st["cards"][it["id"]])
    assert "next_days" in ra and not ra.get("elsewhere")
    rb = _answer(b, it["id"], "mcq", _right(it, "mcq"))
    assert rb["correct"] and rb.get("elsewhere") is True and "next_days" not in rb
    assert st["cards"][it["id"]] == once and rb.get("undo") is not True                # nothing changed: no undo
    rw = _answer(b, it["id"], "mcq", _wrong("mcq"))                                     # (a repeat: a retry)
    assert "next_days" not in rw and st["cards"][it["id"]] == once
    # a wrong second answer from the other tab: practice too, no lapse on a card just answered right
    c, d = _issue([it["id"]], now=time.time() - 40), _issue([it["id"]], now=time.time() - 30)
    undo._used.clear()
    _answer(c, it["id"], "mcq", _right(it, "mcq"))
    twice = copy.deepcopy(st["cards"][it["id"]])
    rd = _answer(d, it["id"], "mcq", _wrong("mcq"))
    assert rd.get("elsewhere") is True and st["cards"][it["id"]] == twice and twice["lapses"] == once["lapses"]
    # a session opened after the review schedules as ever
    e = _issue([it["id"]], now=time.time() + 1)
    re_ = _answer(e, it["id"], "mcq", _right(it, "mcq"))
    assert not re_.get("elsewhere")
