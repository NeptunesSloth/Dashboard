"""Three optional prompts in a study session of a certificate course (prompts.py, static/prompts.js).

Held here: "not sure" on a right answer is a guess, graded Hard and still counted as right; "sure" on a wrong one is
graded Again like any miss, and listed (first in the mistakes and in "Practise weak items") until it is right in two
later sessions; the reasons are folded as Settings says; a new certificate unit offers its own questions first, once,
graded and never scheduled; each can be switched off; nothing moves while the date reads wrong, in practice or on a
card set aside; an old save loads; and with all three off a fortnight of study issues and schedules exactly as it
did before (and so does one with them on, while nothing is tapped)."""
import copy
import hashlib
import json
import textwrap
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import aside, clock, engine, fsrs, packs, prompts, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600
DAY = 86400.0
client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "nereid" / "static"
OLD = Path(__file__).parent / "data" / "old_save_with_colony.json"


def _cert() -> str:
    units = []
    for dom, uid in (("1", "c-1"), ("2", "c-2"), ("x", "c-bg")):
        items = [f"      - {{id: {uid}-k{i}, type: concept, term: Term {uid}{i}, def: Definition number {uid}{i}.}}" for i in range(4)]
        items += [f"      - {{id: {uid}-q{i}, type: mcq, q: 'Question {uid}{i}?', choices: [right{i}, wrongA{i}, wrongB{i}, wrongC{i}], "
                  f"answer: 0, why: Because {i}.}}" for i in range(8)]
        if uid == "c-1":
            items.append(f"      - {{id: {uid}-best, type: mcq, best: true, q: 'Best {uid}?', choices: [b0, b1, b2, b3], answer: 1, "
                         f"why: B1 is best., whys: [Weaker zero., Best one., Weaker two., Weaker three.]}}")
            items.append(f"      - {{id: {uid}-multi, type: multi, q: 'Choose TWO {uid}?', choices: [m0, m1, m2, m3, m4], answers: [0, 2], "
                         f"why: M0 and m2.}}")
            items.append(f"      - {{id: {uid}-order, type: order, q: 'Order {uid}?', steps: [s0, s1, s2], why: In turn.}}")
        units.append(f"  - id: {uid}\n    title: Unit {dom}\n    goal: I can.\n    notes: Notes {uid}.\n    domain: '{dom}'\n    items:\n"
                     + "\n".join(items))
    return ("id: testcert\ntitle: Test Cert\nkind: cert\nblurb: A tiny cert.\n"
            "exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80,\n"
            "       domains: [{id: '1', title: One, weight: 70}, {id: '2', title: Two, weight: 30}, {id: x, title: Background, weight: 0}]}\n"
            "units:\n" + "\n".join(units) + "\n")


LANG = textwrap.dedent("""
    id: testish-a1
    title: Testish A1
    kind: language
    language: Testish
    lang: fr-FR
    blurb: A tiny language.
    units:
      - id: t-01
        title: One
        goal: I can greet.
        notes: Hello.
        items:
          - {id: t-01-a, type: vocab, l2: bonjour, l1: hello}
          - {id: t-01-b, type: vocab, l2: merci, l1: thank you}
          - {id: t-01-c, type: vocab, l2: le café, l1: the coffee}
          - {id: t-01-d, type: vocab, l2: la bibliothèque, l1: the library}
""")


@pytest.fixture()
def small(tmp_path, monkeypatch):
    (tmp_path / "cert.yaml").write_text(_cert(), encoding="utf-8")
    (tmp_path / "lang.yaml").write_text(LANG, encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


def _truth(it, mode):
    if mode in engine.LIST_MODES:
        return engine.truth_list(it)
    if mode in ("type_l2", "listen", "cloze_type", "build_l2", "glyph_type"):
        return engine._accepted(it)[0]
    return engine._truth(it, mode)


def _issue(iid: str, now: float = T0, practice: bool = False) -> str:
    """A session that issued ``iid`` (opened by hand, as build_session does)."""
    with state.LOCK:
        return engine._open_session(state.get(), [iid], practice, now)


def _answer(iid: str, right: bool, sure=None, now: float = T0, sid: str | None = None, **kw) -> dict:
    it = packs.item_index()[iid]
    sid = sid or _issue(iid, now)
    given = _truth(it, it["type"]) if right else (["zz"] if it["type"] in engine.LIST_MODES else "zz")
    res = engine.answer(iid, it["type"], given, session=sid, now=now, sure=sure, **kw)
    assert res["ok"], res
    return res


def _fresh_card(grade: int, now: float = T0) -> dict:
    return engine._review(state.get(), None, grade, now)


# ---------------------------------------------------------------------------
# sure / not sure
# ---------------------------------------------------------------------------
def test_not_sure_and_right_is_a_guess_graded_hard_and_still_right(small):
    engine.enroll("testcert")
    res = _answer("c-1-q0", True, sure=False)
    assert res["correct"] and res["sure_said"] == prompts.GUESS
    card = state.get()["cards"]["c-1-q0"]
    want = _fresh_card(fsrs.HARD)
    assert (card["s"], card["due"]) == (want["s"], want["due"])
    assert card["ok"] == 0                              # right, but not counted toward known: it was a guess
    d = engine._day(state.get(), T0)
    assert d["correct"] == 1 and d["answers"] == 1
    # without a tap, the same answer is Good
    _answer("c-1-q1", True)
    good = _fresh_card(fsrs.GOOD)
    assert state.get()["cards"]["c-1-q1"]["due"] == good["due"] > card["due"]


def test_a_guess_changes_only_a_good_grade(small):
    engine.enroll("testcert")
    with state.LOCK:
        it = packs.item_index()["c-1-q0"]
        assert prompts.regrade(state.get(), it, True, False, fsrs.HARD, "s", T0) == (fsrs.HARD, "")    # a slip: Hard already
        assert prompts.regrade(state.get(), it, True, False, fsrs.EASY, "s", T0) == (fsrs.EASY, "")
        assert prompts.regrade(state.get(), it, True, False, fsrs.GOOD, "s", T0) == (fsrs.HARD, prompts.GUESS)


def test_a_guess_on_a_review_is_still_tallied_as_right(small):
    engine.enroll("testcert")
    _answer("c-1-q0", True)
    later = T0 + 5 * DAY
    res = _answer("c-1-q0", True, sure=False, now=later)
    assert res["sure_said"] == prompts.GUESS
    all_ = state.get()["tally"]["all"]["testcert"]
    assert all_ == [1, 1]                               # one review, right


def test_sure_and_wrong_is_again_and_listed_first(small):
    engine.enroll("testcert")
    _answer("c-1-q0", False)                            # a plain miss
    plain = copy.deepcopy(state.get()["cards"]["c-1-q0"])
    res = _answer("c-1-q1", False, sure=True, now=T0)
    assert not res["correct"] and res["sure_said"] == prompts.SURE_MISS
    card = state.get()["cards"]["c-1-q1"]
    assert (card["s"], card["due"], card["lapses"]) == (plain["s"], plain["due"], plain["lapses"])     # graded Again, as any miss
    mark = state.get()["prompts"]["sure_wrong"]["c-1-q1"]
    assert mark["left"] == prompts.LEFT and mark["ts"] == T0
    # the mistakes list, and the mistakes session, put it first
    m = engine.mistakes()
    assert m["items"][0]["item"] == "c-1-q1" and m["items"][0]["sure"] is True
    assert not m["items"][1].get("sure")
    sp = engine.build_special("mistakes", now=T0 + 60)
    assert sp["exercises"] and {e["item"] for e in sp["exercises"]} == {"c-1-q0", "c-1-q1"}
    # practise weak items: picked first, though every other card is weaker (a session holds PRACTICE_SIZE)
    with state.LOCK:
        st = state.get()
        base = st["cards"]["c-1-q0"]
        for i in range(engine.PRACTICE_SIZE + 4):
            st["cards"][f"c-2-q{i % 8}" if i < 8 else f"c-1-q{i - 6}" if i < 14 else f"c-2-k{i - 14}"] = {**base, "s": 0.01}
        st["cards"]["c-1-q1"] = {**st["cards"]["c-1-q1"], "s": 500.0, "last": T0}
    assert len([1 for c in state.get()["cards"]]) > engine.PRACTICE_SIZE
    assert "c-1-q1" in {e["item"] for e in engine.build_practice(now=T0 + DAY)["exercises"]}
    with state.LOCK:
        marks = state.get()["prompts"]["sure_wrong"]
        saved = marks.pop("c-1-q1")
    assert "c-1-q1" not in {e["item"] for e in engine.build_practice(now=T0 + DAY)["exercises"]}     # (without the mark it is not)
    marks["c-1-q1"] = saved
    # Progress lists it
    v = prompts.view()
    assert [r["item"] for r in v["sure_wrong"]] == ["c-1-q1"] and v["sure_wrong"][0]["expected"] == "right1"


def test_the_mark_leaves_after_two_later_sessions_right(small):
    engine.enroll("testcert")
    _answer("c-1-q1", False, sure=True, now=T0)
    marks = state.get()["prompts"]["sure_wrong"]
    _answer("c-1-q1", True, now=T0 + DAY)
    assert marks["c-1-q1"]["left"] == 1
    _answer("c-1-q1", True, sure=False, now=T0 + 3 * DAY)      # a guess does not count
    assert marks["c-1-q1"]["left"] == 1
    _answer("c-1-q1", False, now=T0 + 4 * DAY)                 # a miss starts the count again
    assert marks["c-1-q1"]["left"] == 2
    _answer("c-1-q1", True, sure=True, now=T0 + 5 * DAY)
    _answer("c-1-q1", True, now=T0 + 9 * DAY)
    assert "c-1-q1" not in marks


def test_one_session_moves_the_mark_once(small):
    engine.enroll("testcert")
    _answer("c-1-q1", False, sure=True, now=T0, sid="")
    marks = state.get()["prompts"]["sure_wrong"]
    with state.LOCK:
        prompts.regrade(state.get(), packs.item_index()["c-1-q1"], True, None, fsrs.GOOD, "s1", T0 + DAY)
        prompts.regrade(state.get(), packs.item_index()["c-1-q1"], True, None, fsrs.GOOD, "s1", T0 + DAY)
    assert marks["c-1-q1"]["left"] == 1


def test_the_lists_button_practises_exactly_the_marked_cards_and_practice_never_takes_one_off(small):
    """QA S3: the list's link led to the mistakes session, which had dropped the card after one right review ("No
    mistakes are waiting"). It is a practice of exactly the cards on the list now; only right answers at reviews take
    one off, as the page says."""
    engine.enroll("testcert")
    _answer("c-1-q1", False, sure=True, now=T0)
    _answer("c-1-q2", False, sure=True, now=T0 + 1)
    _answer("c-1-q3", False, now=T0 + 2)                        # a plain miss: on the mistakes, not on this list
    _answer("c-1-q1", True, now=T0 + DAY)                       # one right review: off the mistakes, still listed
    marks = state.get()["prompts"]["sure_wrong"]
    assert marks["c-1-q1"]["left"] == 1 and "c-1-q1" not in state.get()["mistakes"]
    s = engine.build_special("sure", now=T0 + DAY + 60)
    assert s["ok"] and s["practice"] and {e["item"] for e in s["exercises"]} == {"c-1-q1", "c-1-q2"}
    before = copy.deepcopy(state.get()["cards"])
    for e in s["exercises"]:
        it = packs.item_index()[e["item"]]
        assert engine.answer(e["item"], e["mode"], _truth(it, e["mode"]), session=s["session"], now=T0 + DAY + 90)["correct"]
    assert marks["c-1-q1"]["left"] == 1 and marks["c-1-q2"]["left"] == 2 and state.get()["cards"] == before
    # a card set aside, or of a course stopped, is neither listed nor asked (its mark is kept)
    aside.put("c-1-q2")
    assert {e["item"] for e in engine.build_special("sure", now=T0 + DAY + 120)["exercises"]} == {"c-1-q1"}
    engine.enroll("testcert", False)
    s = engine.build_special("sure", now=T0 + DAY + 180)
    assert prompts.view()["sure_wrong"] == [] and not s["ok"] and "course you are studying" in s["error"]
    assert "c-1-q1" in marks
    engine.enroll("testcert")
    assert [r["item"] for r in prompts.view()["sure_wrong"]] == ["c-1-q1"]
    js = (STATIC / "prompts.js").read_text(encoding="utf-8")
    assert 'href="/study?kind=sure"' in js and "kind=mistakes" not in js
    assert "after two right answers at its reviews" in js
    assert "'sure'" in (STATIC / "main.js").read_text(encoding="utf-8")
    # an empty list is said to be empty, not out of the courses (QA FORM-4)
    marks.clear()
    s = engine.build_special("sure", now=T0 + DAY + 240)
    assert not s["ok"] and s["exercises"] == [] and s["error"].startswith("No card is on that list now.")


def test_multi_order_and_best_answer_take_the_tap(small):
    engine.enroll("testcert")
    for iid in ("c-1-multi", "c-1-order", "c-1-best"):
        assert _answer(iid, True, sure=False)["sure_said"] == prompts.GUESS
    assert _answer("c-1-q2", False, sure=True)["sure_said"]


def test_language_items_and_hands_on_questions_ignore_the_tap(small):
    engine.enroll("testish-a1")
    it = packs.item_index()["t-01-a"]
    sid = _issue("t-01-a")
    res = engine.answer("t-01-a", "choose_l1", it["l1"], session=sid, now=T0, sure=False)
    assert res["correct"] and "sure_said" not in res
    assert state.get()["cards"]["t-01-a"]["due"] == _fresh_card(fsrs.GOOD)["due"]
    assert not prompts.eligible(it)


def test_hands_on_is_not_eligible():
    hands = next(it for it in packs.item_index().values() if it["type"] in engine.HANDS_TYPES)
    assert not prompts.eligible(hands)
    mcq = next(it for it in packs.item_index().values() if it["type"] == "mcq")
    assert prompts.eligible(mcq)


def test_switched_off_the_tap_changes_nothing(small):
    engine.enroll("testcert")
    prompts.set_on({"sure": False})
    res = _answer("c-1-q0", True, sure=False)
    assert "sure_said" not in res and state.get()["cards"]["c-1-q0"]["due"] == _fresh_card(fsrs.GOOD)["due"]
    _answer("c-1-q1", False, sure=True)
    assert state.get()["prompts"]["sure_wrong"] == {}
    assert engine.build_session(now=T0 + 60)["prompts"] == {"sure": False}


def test_practice_retry_and_set_aside_change_nothing(small):
    engine.enroll("testcert")
    sid = _issue("c-1-q1", practice=True)
    res = _answer("c-1-q1", False, sure=True, sid=sid)
    assert "sure_said" not in res and state.get()["prompts"]["sure_wrong"] == {}
    sid = _issue("c-1-q2")
    _answer("c-1-q2", True, sid=sid)
    res = _answer("c-1-q2", False, sure=True, sid=sid)          # a second answer in a session: a retry
    assert "sure_said" not in res and state.get()["prompts"]["sure_wrong"] == {}
    assert aside.put("c-1-q3")["ok"]
    res = _answer("c-1-q3", False, sure=True)
    assert "sure_said" not in res and state.get()["prompts"]["sure_wrong"] == {}


def test_a_date_that_reads_wrong_holds_the_marks(small, monkeypatch):
    monkeypatch.setattr(clock, "ENABLED", True)
    engine.enroll("testcert")
    _answer("c-1-q0", True, now=T0 + 10 * DAY)                    # the newest answer: ten days on
    res = _answer("c-1-q1", False, sure=True, now=T0)            # and now the date reads ten days back
    assert res.get("held") and "sure_said" not in res
    assert state.get()["prompts"]["sure_wrong"] == {} and "c-1-q1" not in state.get()["cards"]
    res = _answer("c-1-q2", True, sure=False, now=T0)
    assert res.get("held") and "sure_said" not in res and "c-1-q2" not in state.get()["cards"]


# ---------------------------------------------------------------------------
# "Why?" before the reason
# ---------------------------------------------------------------------------
def test_the_fold_follows_the_setting(small):
    engine.enroll("testcert")
    assert "fold" not in _answer("c-1-q0", True)                 # a right answer, not marked: the reason at once
    assert "fold" not in _answer("c-1-q4", True, sure=True)
    assert _answer("c-1-q1", False)["fold"] is True              # wrong
    assert _answer("c-1-q2", True, sure=False)["fold"] is True   # a guess
    assert _answer("c-1-best", True)["fold"] is True             # best-answer: always, in "as needed"
    prompts.set_on({"why": "never"})
    assert "fold" not in _answer("c-1-q3", False)
    prompts.set_on({"why": "always"})
    assert _answer("c-1-q5", True, sure=True)["fold"] is True
    # nothing for a language item
    engine.enroll("testish-a1")
    it = packs.item_index()["t-01-a"]
    assert "fold" not in engine.answer("t-01-a", "choose_l1", "zz", session=_issue("t-01-a"), now=T0)
    assert not prompts.fold(state.get(), it, False, None)


def test_the_fold_is_shown_in_practice_and_stores_nothing(small):
    engine.enroll("testcert")
    before = copy.deepcopy(state.get()["prompts"])
    sid = _issue("c-1-q1", practice=True)
    assert _answer("c-1-q1", False, sid=sid)["fold"] is True
    assert state.get()["prompts"] == before


# ---------------------------------------------------------------------------
# pre-questions before a new unit
# ---------------------------------------------------------------------------
def _first(now=T0):
    return engine.build_session("testcert", now=now)


def test_a_new_unit_offers_its_own_questions_first(small):
    engine.enroll("testcert")
    s = _first()
    note = next(n for n in s["notes"] if n["unit"] == "c-1")
    pre = note["pre"]
    assert prompts.PRE_MIN <= len(pre) <= prompts.PRE_MAX
    unit = next(u for u in packs.get("testcert")["units"] if u["id"] == "c-1")
    ids = [x["id"] for x in unit["items"]]
    assert all(q["unit"] == "c-1" and q["mode"] in prompts.TYPES and q["pre"] for q in pre)
    assert [q["item"] for q in pre] == sorted((q["item"] for q in pre), key=ids.index)     # in the unit's order
    issued = set(engine.issued_items(s["exercises"]))
    assert not issued & {q["item"] for q in pre}         # questions the session does not introduce come first
    for q in pre:                                       # never an answer in what the page is given
        assert "answer" not in q and "why" not in q and "answers" not in q


def test_pre_questions_never_ask_what_the_session_introduces(small):
    """A pre-question met as a new card minutes later would have its first grade lifted by the answer just shown:
    a unit with few questions left outside the session's new items asks fewer, and under PRE_FEW none."""
    engine.enroll("testcert")
    unit = next(u for u in packs.get("testcert")["units"] if u["id"] == "c-1")
    pool = [it["id"] for it in unit["items"] if it["type"] in prompts.TYPES]
    for left, want in ((len(pool), prompts.PRE_MIN), (2, 2), (1, 0), (0, 0)):
        notes = [{"unit": "c-1", "course": "testcert", "title": "", "goal": "", "notes": ""}]
        fresh = set(pool[left:])
        with state.LOCK:
            prompts.offer(state.get(), notes, fresh, 0, set())
        got = [q["item"] for q in notes[0].get("pre", [])]
        assert len(got) == want and not set(got) & fresh, (left, got)


def test_pre_questions_write_nothing_but_the_offer(small):
    engine.enroll("testcert")
    s = _first()
    pre = next(n for n in s["notes"] if n["unit"] == "c-1")["pre"]
    before = copy.deepcopy(state.get())
    it = packs.item_index()[pre[0]["item"]]
    res = prompts.pre_answer("testcert", "c-1", it["id"], _truth(it, it["type"]), T0)
    assert res["ok"] and res["correct"] and res["explain"]["why"]
    res = prompts.pre_answer("testcert", "c-1", pre[1]["item"], "zz", T0)
    assert res["ok"] and not res["correct"] and res["expected"]
    after = copy.deepcopy(state.get())
    assert after["prompts"]["pre"] == {"testcert/c-1": "taken"}
    for k in after:
        if k != "prompts":
            assert after[k] == before[k], k            # no card, no mistake, no count, no streak, no games
    # the unit's questions are still introduced later as ordinary new cards
    assert pre[1]["item"] not in state.get()["cards"] and pre[1]["item"] not in state.get()["mistakes"]
    # and the offer is not made again
    assert not any(n.get("pre") for n in engine.build_session("testcert", now=T0 + 120)["notes"] if n["unit"] == "c-1")


def test_skipping_is_one_press_and_remembered(small):
    engine.enroll("testcert")
    assert any(n.get("pre") for n in _first()["notes"])
    assert prompts.pre_skip("testcert", "c-1")["ok"]
    assert state.get()["prompts"]["pre"]["testcert/c-1"] == "skipped"
    assert not any(n.get("pre") for n in engine.build_session("testcert", now=T0 + 120)["notes"] if n["unit"] == "c-1")
    assert not prompts.pre_skip("testcert", "nope")["ok"]


def test_no_pre_questions_for_a_weight_0_unit_a_language_or_when_off(small):
    pack = packs.get("testcert")
    bg = next(u for u in pack["units"] if u["id"] == "c-bg")
    assert not prompts._weighs(pack, bg) and prompts._weighs(pack, pack["units"][0])
    notes = [{"unit": "c-bg", "course": "testcert", "title": "", "goal": "", "notes": ""}]
    with state.LOCK:
        prompts.offer(state.get(), notes, set(), 0, set())
    assert "pre" not in notes[0]
    engine.enroll("testish-a1")
    s = engine.build_session("testish-a1", now=T0)
    assert s["notes"] and not any(n.get("pre") for n in s["notes"])
    state.reset_for_tests()
    engine.enroll("testcert")
    prompts.set_on({"pre": False})
    assert not any(n.get("pre") for n in _first()["notes"])


def test_pre_questions_never_ask_a_card_set_aside_or_one_already_met(small):
    engine.enroll("testcert")
    for i in range(8):
        if i % 2:
            assert aside.put(f"c-1-q{i}")["ok"]
    s = _first()
    pre = next(n for n in s["notes"] if n["unit"] == "c-1")["pre"]
    assert not {q["item"] for q in pre} & set(engine._aside(state.get()))
    assert not prompts.pre_answer("testcert", "c-1", "c-1-q1", "right1", T0)["ok"]       # set aside
    assert not prompts.pre_answer("testcert", "c-1", "c-1-k0", "x", T0)["ok"]           # not a question
    assert not prompts.pre_answer("testcert", "c-2", "c-1-q0", "x", T0)["ok"]           # not that unit's


def test_a_unit_already_started_is_not_offered(small):
    engine.enroll("testcert")
    with state.LOCK:
        state.get()["cards"]["c-1-k0"] = _fresh_card(fsrs.GOOD)
    s = _first()
    assert not any(n["unit"] == "c-1" for n in s["notes"])


# ---------------------------------------------------------------------------
# state: old saves, junk, the switches
# ---------------------------------------------------------------------------
def test_an_old_save_loads_with_the_defaults(small):
    data = json.loads(OLD.read_text(encoding="utf-8")) if OLD.exists() else {"cards": {}}
    data.pop("prompts", None)
    st = state.sanitize(data)
    assert st["prompts"] == prompts.blank()


def test_junk_is_sanitised_entry_by_entry():
    packs.load_all(force=True)
    a, b = sorted(i for i, it in packs.item_index().items() if it["type"] == "mcq")[:2]
    raw = {"on": {"sure": "yes", "why": "loud", "pre": False},
           "sure_wrong": {a: {"ts": "x", "left": 9, "sid": 3}, b: "nope", 7: {}, "no-such-card": {"ts": 1, "left": 1}},
           "pre": {"c/u": "taken", "d/u": "maybe", "e/u": "skipped"}}
    out = prompts.sanitize(raw)
    assert out["on"] == {"sure": True, "why": "auto", "pre": False}
    assert out["sure_wrong"] == {a: {"ts": 0.0, "left": prompts.LEFT, "sid": ""}}      # a card that is gone is dropped
    assert out["pre"] == {"c/u": "taken", "e/u": "skipped"}
    assert prompts.sanitize(None) == prompts.blank() and prompts.sanitize([1]) == prompts.blank()
    assert state.sanitize({"prompts": raw})["prompts"] == out


def test_the_record_survives_a_backup(small):
    engine.enroll("testcert")
    _answer("c-1-q1", False, sure=True)
    prompts.set_on({"why": "never"})
    st = state.sanitize(json.loads(json.dumps(state.get())))
    assert "c-1-q1" in st["prompts"]["sure_wrong"] and st["prompts"]["on"]["why"] == "never"


# ---------------------------------------------------------------------------
# the routes
# ---------------------------------------------------------------------------
def test_routes(small):
    engine.enroll("testcert")
    s = _first()
    ex = next(e for e in s["exercises"] if e["mode"] == "mcq")
    it = packs.item_index()[ex["item"]]
    r = client.post("/api/answer", json={"session": s["session"], "item": ex["item"], "mode": "mcq", "answer": _truth(it, "mcq"), "sure": False})
    assert r.status_code == 200 and r.json()["sure_said"] == prompts.GUESS
    ex2 = next(e for e in s["exercises"] if e["mode"] == "mcq" and e["item"] != ex["item"])
    r = client.post("/api/answer", json={"session": s["session"], "item": ex2["item"], "mode": "mcq", "answer": "zz"})      # an old page
    assert r.status_code == 200 and "sure_said" not in r.json()
    assert client.get("/api/prompts").json()["on"] == {"sure": True, "why": "auto", "pre": True}
    assert client.put("/api/prompts", json={"why": "always", "pre": False}).json()["on"] == {"sure": True, "why": "always", "pre": False}
    assert client.put("/api/prompts", json={"why": "loud"}).json()["on"]["why"] == "always"
    pre = next(n for n in s["notes"] if n.get("pre"))
    q = pre["pre"][0]
    r = client.post("/api/prompts/pre", json={"course": "testcert", "unit": pre["unit"], "item": q["item"], "answer": "zz"}).json()
    assert r["ok"] and r["correct"] is False
    assert client.post("/api/prompts/pre/skip", json={"course": "testcert", "unit": "c-2"}).json()["ok"]
    assert client.get("/prompts.js").status_code == 200
    assert "'/prompts.js'" in (STATIC / "sw.js").read_text(encoding="utf-8")


def test_the_page_escapes_and_sends_the_tap_only_when_tapped():
    js = (STATIC / "prompts.js").read_text(encoding="utf-8")
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "sure.get() !== null ? { sure: sure.get() } : {}" in main      # an untapped answer sends nothing new
    assert "Trying first, even wrongly, helps these stick. Nothing here is marked." in js
    assert "Before you read why: say to yourself why this answer is right and the tempting one is wrong." in js
    for word in ("confidence", "score", "Well done", "Great"):
        assert word not in js


# ---------------------------------------------------------------------------
# all three off: a fortnight issues and schedules exactly as before
# ---------------------------------------------------------------------------
def _fortnight(off: bool, neutral: bool = False, monkeypatch=None) -> str:
    state.reset_for_tests()
    if off:
        prompts.set_on({"sure": False, "why": "never", "pre": False})
    if neutral:          # the hooks as if they were not there: what the code did before prompts.py
        monkeypatch.setattr(prompts, "offer", lambda *a, **k: None)
        monkeypatch.setattr(prompts, "regrade", lambda st, it, ok, sure, grade, *a: (grade, ""))
        monkeypatch.setattr(prompts, "fold", lambda *a: False)
        monkeypatch.setattr(prompts, "marked", lambda: set())
    for c in ("isc2-cc", "cissp", "french-a1"):
        engine.enroll(c)
    index, log, k = packs.item_index(), [], 0
    for day in range(14):
        now = T0 + day * DAY
        s = engine.build_session(now=now)
        log.append([(e["item"], e["mode"], e.get("choices"), e.get("new")) for e in s.get("exercises", [])])
        log.append([{x: n[x] for x in n if x != "pre"} for n in s.get("notes", [])])
        for e in s.get("exercises", []):
            if e["mode"] in ("intro", "pic_drag"):
                continue
            k += 1
            it = index[e["item"]]
            r = engine.answer(e["item"], e["mode"], _truth(it, e["mode"]) if k % 4 else "zzz", session=s["session"], now=now + k)
            log.append((e["item"], r.get("correct"), r.get("next_days")))
        engine.finish_session(session=s["session"], now=now + 3000)
        log.append([e["item"] for e in engine.build_practice(now=now + 3600).get("exercises", [])])
    log.append(engine.mistakes()["items"])
    return hashlib.sha256(json.dumps([log, state.get()["cards"], state.get()["days"]], sort_keys=True, default=str).encode()).hexdigest()


def test_all_three_off_issue_and_schedule_exactly_as_before(monkeypatch):
    packs.load_all(force=True)
    off = _fortnight(True)
    on_untapped = _fortnight(False)          # on, but nothing tapped: the same cards and the same sessions
    before = _fortnight(False, neutral=True, monkeypatch=monkeypatch)
    state.reset_for_tests()
    assert off == before == on_untapped
