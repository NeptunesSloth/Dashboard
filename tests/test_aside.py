"""Cards set aside (aside.py): the learner takes a card out of the schedule, with a note, and can bring it back.

What is held here: a card set aside is never issued (a session, practice, a test, placement, a game) and never
counted, its own data is not touched (so bringing it back resumes where it was), an item never met is never
introduced, the record survives a backup and a damaged file, and the routes refuse what is not a card."""
import copy
import json
import random
import re
import textwrap
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import aside, engine, games, listening, packs, reader, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600     # midday UTC on a fixed day
DAY = 86400.0
client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "nereid" / "static"
OLD = Path(__file__).parent / "data" / "old_save_with_colony.json"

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
        notes: "Say **hello**."
        items:
          - {id: t-01-a, type: vocab, l2: bonjour, l1: hello}
          - {id: t-01-b, type: vocab, l2: merci, l1: thank you}
          - {id: t-01-c, type: vocab, l2: le café, l1: the coffee}
          - {id: t-01-d, type: vocab, l2: la bibliothèque, l1: the library}
          - {id: t-01-e, type: phrase, l2: "Comment ça va ?", l1: "How are you?", alt: ["Ça va ?"]}
          - {id: t-01-f, type: cloze, text: "Je ___ étudiant.", answer: suis, l1: I am a student.}
          - {id: t-01-g, type: cloze, text: "Tu ___ ici.", answer: es, l1: You are here.}
      - id: t-02
        title: Two
        goal: I can count.
        notes: Numbers.
        items:
          - {id: t-02-a, type: vocab, l2: un, l1: one}
          - {id: t-02-b, type: vocab, l2: deux, l1: two}
          - {id: t-02-c, type: vocab, l2: trois, l1: three}
          - {id: t-02-d, type: vocab, l2: quatre, l1: four}
""")


def _cert() -> str:
    units = []
    for dom, uid in (("1", "c-1"), ("2", "c-2")):
        items = [f"      - {{id: {uid}-k{i}, type: concept, term: Term {uid}{i}, def: Definition number {uid}{i}.}}"
                 for i in range(5)]
        items += [f"      - {{id: {uid}-q{i}, type: mcq, q: 'Question {uid}{i}?', choices: [right{i}, wrongA{i}, wrongB{i}, wrongC{i}], "
                  f"answer: 0, why: Because {i}.}}" for i in range(10)]
        units.append(f"  - id: {uid}\n    title: Unit {dom}\n    goal: I can.\n    notes: Notes.\n    domain: '{dom}'\n    items:\n"
                     + "\n".join(items))
    return ("id: testcert\ntitle: Test Cert\nkind: cert\nblurb: A tiny cert.\n"
            "exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80,\n"
            "       domains: [{id: '1', title: One, weight: 70}, {id: '2', title: Two, weight: 30}]}\n"
            "units:\n" + "\n".join(units) + "\n")


@pytest.fixture()
def small(tmp_path, monkeypatch):
    """Two tiny courses, so that what a session holds can be said item by item."""
    (tmp_path / "lang.yaml").write_text(LANG, encoding="utf-8")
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


@pytest.fixture()
def real(monkeypatch):
    """The courses that ship."""
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    packs.load_all(force=True)
    state.reset_for_tests()
    games._open.clear()
    yield
    state.reset_for_tests()


def _truth(ex):
    it = packs.item_index()[ex["item"]]
    if ex["mode"] in ("type_l2", "listen", "build_l2"):
        return it["l2"]
    if ex["mode"] == "glyph_type":
        return it["rom"]
    if ex["mode"] == "cloze_type":
        return it["answer"]
    if ex["mode"] in engine.LIST_MODES:
        return engine.truth_list(it)
    return engine._truth(it, ex["mode"])


def _asked(session) -> list[str]:
    return engine.issued_items(session["exercises"])


def _play(session, now, wrong=()):
    """Answer a whole session through its session id, as the page does."""
    for ex in session["exercises"]:
        if ex["mode"] == "intro":
            continue
        ans = "zzz" if ex["item"] in wrong else _truth(ex)
        assert engine.answer(ex["item"], ex["mode"], ans, session=session["session"], now=now)["ok"]
    return engine.finish_session(session=session["session"], now=now)


def _card(s: float, *, due: float, last: float, reps: int = 5, lapses: int = 0) -> dict:
    return {"s": s, "d": 5.0, "due": due, "last": last, "reps": reps, "lapses": lapses, "seen": last - 30 * DAY, "ok": reps - lapses}


def _items(pack_id: str, *types: str) -> list[dict]:
    return [it for u in packs.get(pack_id)["units"] for it in u["items"] if not types or it["type"] in types]


# ---------------------------------------------------------------- the schedule
def test_a_card_set_aside_is_not_due_not_counted_and_comes_back_as_it_was(small):
    engine.enroll("testish-a1")
    assert _play(engine.build_session("testish-a1", now=T0), T0)["counted"]          # unit one: seven new items
    st = state.get()
    tomorrow = max(c["due"] for c in st["cards"].values()) + 60                        # (the day all seven have come due)
    before = engine.overview(now=tomorrow)
    course = next(c for c in before["courses"] if c["id"] == "testish-a1")
    assert (before["today"]["due"], course["total"], course["seen"], course["aside"]) == (7, 11, 7, 0)
    kept = copy.deepcopy(st["cards"])

    res = aside.put("t-01-a", "the answer looks wrong", now=tomorrow)
    assert res == {"ok": True, "item": "t-01-a", "already": False, "note": "the answer looks wrong", "count": 1}
    assert st["cards"] == kept, "setting a card aside touched a card"
    ov = engine.overview(now=tomorrow)
    course = next(c for c in ov["courses"] if c["id"] == "testish-a1")
    # out of "to review", and out of the course's totals: counted on its own, not as learned
    assert (ov["today"]["due"], ov["aside"]) == (6, 1)
    assert (course["due"], course["total"], course["seen"], course["aside"]) == (6, 10, 6, 1)
    assert [u["aside"] for u in course["units"]] == [1, 0] and course["units"][0]["items"] == 6 and course["units"][0]["done"]
    stats = engine.stats(now=tomorrow)
    assert (stats["cards"], stats["aside"], sum(stats["forecast"])) == (6, 1, 6)       # the forecast and the totals too
    # no session, however many are built, issues it; nor does practice
    for k in range(5):
        s = engine.build_session("testish-a1", now=tomorrow + 60 * k)
        assert "t-01-a" not in _asked(s) and all(e["item"] != "t-01-a" for e in s["exercises"])
        assert s["due_total"] == 6
        assert "t-01-a" not in _asked(engine.build_practice("testish-a1", now=tomorrow + 60 * k))
    assert engine.finish_session(session=s["session"], now=tomorrow)["due_left"] == 6
    detail = {it["id"]: it for it in engine.unit_detail("testish-a1", "t-01", now=tomorrow)["items"]}
    assert detail["t-01-a"]["aside"] is True and "aside" not in detail["t-01-b"]

    # brought back: exactly the card it was, so it is due again like the rest
    assert aside.back("t-01-a") == {"ok": True, "item": "t-01-a", "back": True, "count": 0}
    assert st["cards"] == kept and st["aside"] == {}
    assert engine.overview(now=tomorrow) == {**before, "events": engine.overview(now=tomorrow)["events"]}
    assert "t-01-a" in _asked(engine.build_session("testish-a1", now=tomorrow))


def test_an_item_never_met_is_never_introduced_and_does_not_hold_its_unit(small):
    engine.enroll("testish-a1")
    assert aside.put("t-01-b", now=T0)["ok"] and aside.put("t-02-d", now=T0)["ok"]
    st = state.get()
    seen: set[str] = set()
    for day in range(6):                                                               # study until nothing is left
        now = T0 + day * DAY
        for _ in range(3):
            s = engine.build_session("testish-a1", now=now)
            if not s["exercises"]:
                break
            assert not {"t-01-b", "t-02-d"} & {e["item"] for e in s["exercises"]}
            seen |= set(_asked(s))
            _play(s, now)
    assert seen == {it["id"] for it in _items("testish-a1")} - {"t-01-b", "t-02-d"}
    assert "t-01-b" not in st["cards"] and "t-02-d" not in st["cards"]
    course = engine.course_stats(st, packs.get("testish-a1"), T0 + 6 * DAY)
    # every unit is done, and the course is fully learned, with two cards on their own
    assert (course["total"], course["seen"], course["aside"], course["new_left"], course["units_done"]) == (9, 9, 2, 0, 2)
    # brought back, the item is new again and is introduced
    assert aside.back("t-01-b")["back"]
    s = engine.build_session("testish-a1", now=T0 + 7 * DAY)
    assert "t-01-b" in _asked(s) and next(e for e in s["exercises"] if e["item"] == "t-01-b")["new"]


def test_a_whole_unit_set_aside_is_passed_over(small):
    engine.enroll("testish-a1")
    for it in packs.get("testish-a1")["units"][0]["items"]:
        assert aside.put(it["id"], now=T0)["ok"]
    s = engine.build_session("testish-a1", now=T0)
    assert s["new"] == 4 and {packs.item_index()[i]["unit"] for i in _asked(s)} == {"t-02"}
    course = engine.course_stats(state.get(), packs.get("testish-a1"), T0)
    assert [u["done"] for u in course["units"]] == [True, False] and course["current_unit"] == "t-02" and course["total"] == 4


def test_the_answer_just_given_counts_and_nothing_after_it_does(small):
    """In a session: answer, then set aside. The answer stays as it was graded; the echo, a retry or any later answer
    changes nothing; the session can still be finished whole."""
    engine.enroll("testish-a1")
    s = engine.build_session("testish-a1", now=T0)
    first = next(e for e in s["exercises"] if e["mode"] != "intro" and not e.get("echo"))
    r = engine.answer(first["item"], first["mode"], _truth(first), session=s["session"], now=T0)
    assert r["correct"] and "next_days" in r
    st = state.get()
    graded = copy.deepcopy(st["cards"][first["item"]])
    day = copy.deepcopy(st["days"])
    assert aside.put(first["item"], "a typo", now=T0)["ok"]
    assert st["cards"][first["item"]] == graded and st["days"] == day
    for given in (_truth(first), "zzz"):                                               # its second look, a wrong answer
        again = engine.answer(first["item"], first["mode"], given, session=s["session"], now=T0)
        assert again["ok"] and "next_days" not in again
    assert st["cards"][first["item"]] == graded and st["days"] == day and first["item"] not in st["mistakes"]
    rest = {**s, "exercises": [e for e in s["exercises"] if e["item"] != first["item"]]}
    assert _play(rest, T0)["counted"]                                                  # everything else it offered was done


def test_a_card_set_aside_before_it_is_answered_is_marked_but_never_scheduled(small):
    engine.enroll("testish-a1")
    s = engine.build_session("testish-a1", now=T0)
    target = next(e for e in s["exercises"] if e["mode"] != "intro" and not e.get("echo"))
    assert aside.put(target["item"], now=T0)["ok"]                                     # e.g. from its unit's page, in another tab
    st = state.get()
    for given in ("zzz", _truth(target)):
        r = engine.answer(target["item"], target["mode"], given, session=s["session"], now=T0)
        assert r["ok"] and r["correct"] is (given != "zzz") and "next_days" not in r   # feedback, and nothing else
    assert target["item"] not in st["cards"] and target["item"] not in st["mistakes"]
    assert all(d["answers"] == d["new"] == d["reviews"] == 0 for d in st["days"].values())
    assert engine.answer(target["item"], target["mode"], "zzz", now=T0)["ok"] and target["item"] not in st["cards"]   # no session id
    assert target["item"] not in st["games"].get("missed", {})
    rest = {**s, "exercises": [e for e in s["exercises"] if e["item"] != target["item"]]}
    assert _play(rest, T0)["counted"]                                                  # the session still closes whole


def test_mistakes_and_the_sessions_made_from_them_leave_it_out(small):
    engine.enroll("testish-a1")
    _play(engine.build_session("testish-a1", now=T0), T0, wrong={"t-01-a", "t-01-c"})
    st = state.get()
    assert {"t-01-a", "t-01-c"} <= set(st["mistakes"])
    owed = copy.deepcopy(st["mistakes"])
    assert aside.put("t-01-a", now=T0)["ok"]
    assert [m["item"] for m in engine.mistakes()["items"]] == ["t-01-c"] and engine.overview(now=T0)["mistakes"] == 1
    assert _asked(engine.build_special("mistakes", now=T0)) == ["t-01-c"]
    assert "t-01-a" not in _asked(engine.build_special("listen", now=T0))
    assert st["mistakes"] == owed                                                      # the record itself is kept
    assert aside.back("t-01-a")["back"] and engine.overview(now=T0)["mistakes"] == 2


def test_a_missed_card_set_aside_leaves_the_mistakes_and_the_games_at_once(real):
    """A miss stays in "Mistakes to put right" until it is answered with the keyed answer, the page asks it again in
    the session until it is right, and the games replay the day's misses. A card whose key the learner does not accept
    must not wait for that: set aside, it is owed nowhere, at once."""
    st = state.get()
    st["settings"]["courses"] = ["french-a1"]
    engine.migrate_tracks(st)
    words = _items("french-a1", "vocab")
    for it in words[:12]:
        st["cards"][it["id"]] = _card(6.0, due=T0 - 3600, last=T0 - 6 * DAY)
    s = engine.build_session("french-a1", now=T0)
    due = [e for e in s["exercises"] if e["mode"] != "intro" and e["item"] in {it["id"] for it in words[:12]}]
    a, b = due[0], due[1]
    other = next(it for it in words[:12] if it["id"] not in (a["item"], b["item"]))
    # two misses in a session; the first answered with another known word (a mix-up the games keep)
    assert a["mode"] == b["mode"] == "type_l2"
    for ex, given in ((a, other["l2"]), (b, "zzzz")):
        r = engine.answer(ex["item"], ex["mode"], given, session=s["session"], now=T0)
        assert r["ok"] and not r["correct"] and "next_days" in r
    assert {a["item"], b["item"]} <= set(st["mistakes"]) and {a["item"], b["item"]} <= set(st["games"]["missed"])
    assert engine.overview(now=T0)["mistakes"] == 2
    assert {g["id"]: g for g in games.menu(now=T0)["games"]}["rematch"]["draws"].startswith("2 misses today")
    own = lambda: json.dumps({k: st[k] for k in ("cards", "mistakes", "days")}, sort_keys=True)      # noqa: E731
    kept, log = own(), json.dumps({k: st["games"][k] for k in ("missed", "confusions")}, sort_keys=True)

    assert aside.put(a["item"], "the key is wrong", now=T0)["ok"]
    assert own() == kept                                                               # nothing of its own is deleted
    # the mistakes list, its count, and the session built from it
    assert [m["item"] for m in engine.mistakes()["items"]] == [b["item"]] and engine.overview(now=T0)["mistakes"] == 1
    assert _asked(engine.build_special("mistakes", now=T0)) == [b["item"]]
    # the session it was set aside in: a repeat of it (the page asks a miss again until it is right) is marked and
    # changes nothing: it is not put right, not missed again, not scheduled
    for given in ("zzzz", packs.item_index()[a["item"]]["l2"]):
        again = engine.answer(a["item"], "type_l2", given, session=s["session"], retry=True, now=T0)
        assert again["ok"] and "next_days" not in again
        again = engine.answer(a["item"], "type_l2", given, session=s["session"], now=T0)
        assert again["ok"] and "next_days" not in again
    assert own() == kept
    # the games: Rematch and Near misses neither play it nor count it, and its mix-up is not offered
    assert json.dumps({k: st["games"][k] for k in ("missed", "confusions")}, sort_keys=True) == log      # (the log itself is kept)
    assert {g["id"]: g for g in games.menu(now=T0)["games"]}["rematch"]["draws"].startswith("1 miss today")
    pools = games._pools(st, T0)
    assert [m["it"]["id"] for m in pools["missed"]] == [b["item"]] and a["item"] not in pools["partners"]
    assert not any(a["item"] in row for row in pools["partners"].values())
    for game in ("rematch", "near"):
        for seed in range(8):
            rd = games.start(game, {}, now=T0, seed=seed)
            if rd["ok"]:
                assert a["item"] not in {q["item"] for q in games._open[rd["round"]]["qs"]}, game
    assert games.start("rematch", {}, now=T0, seed=1)["ok"]
    # practice of the weakest known items leaves it out as well
    assert a["item"] not in _asked(engine.build_practice("french-a1", now=T0))
    # brought back, it is owed again exactly as it was
    assert aside.back(a["item"])["back"] and engine.overview(now=T0)["mistakes"] == 2
    assert {m["it"]["id"] for m in games._pools(st, T0)["missed"]} == {a["item"], b["item"]}


def test_nothing_scheduled_but_a_card_set_aside_still_counts_the_day(small):
    """The streak's "nothing scheduled" rule reads the same counts: a day whose only due card is set aside is a rest day."""
    st = state.get()
    engine.enroll("testish-a1")
    for it in _items("testish-a1"):
        st["cards"][it["id"]] = _card(30.0, due=T0 + 20 * DAY, last=T0 - DAY)
    st["cards"]["t-01-a"]["due"] = T0 + DAY                                            # the one card due tomorrow
    st["streak"] = {"n": 3, "best": 3, "last_day": engine.day_of(st, T0)}               # a streak saved as its summary
    assert aside.put("t-01-a", now=T0)["ok"]
    ov = engine.overview(now=T0 + DAY)
    assert ov["today"]["due"] == 0 and ov["streak"]["streak"] == 4 and ov["streak"]["studied_today"]
    # without it set aside, that day has a review waiting and is not given away
    state.reset_for_tests()
    st = state.get()
    engine.enroll("testish-a1")
    for it in _items("testish-a1"):
        st["cards"][it["id"]] = _card(30.0, due=T0 + 20 * DAY, last=T0 - DAY)
    st["cards"]["t-01-a"]["due"] = T0 + DAY
    st["streak"] = {"n": 3, "best": 3, "last_day": engine.day_of(st, T0)}               # a streak saved as its summary
    ov = engine.overview(now=T0 + DAY)
    assert ov["today"]["due"] == 1 and ov["streak"]["streak"] == 3 and not ov["streak"]["studied_today"]


def test_it_is_not_a_wrong_option_of_another_card(small):
    engine.enroll("testish-a1")
    pack = packs.get("testish-a1")
    it = packs.item_index()["t-01-a"]
    shown = lambda: {c for seed in range(40) for c in engine.build_exercise(it, "choose_l1", pack, seed)["choices"]}     # noqa: E731
    assert "thank you" in shown()
    assert aside.put("t-01-b", now=T0)["ok"]
    assert "thank you" not in shown() and "hello" in shown()


def test_a_saved_word_deck_does_not_borrow_it_as_a_wrong_option(real):
    """A small My words deck borrows wrong options from the courses of its language: never a card set aside."""
    words = [o for p in packs.load_all().values() if p.get("lang", "").startswith("es") and p.get("addon") != "swear"
             for u in p["units"] for o in u["items"] if o["type"] == "vocab" and o.get("l1")]
    once = [o for o in words if sum(1 for w in words if w["l2"] == o["l2"]) == 1]
    out = once[0]
    assert out["l2"] in engine._course_vocab({"lang": "es-ES"}, {"l1": "the house"}, "l2")[0]
    assert aside.put(out["id"], now=T0)["ok"]
    assert out["l2"] not in engine._course_vocab({"lang": "es-ES"}, {"l1": "the house"}, "l2", engine._aside(state.get()))[0]
    # and through the deck itself: a saved word asked as a choice never shows it
    reader.save_word("es", "gato", "cat", now=T0)
    mine = packs.item_index()[reader.my_item_id("es", "gato")]
    deck = packs.get(mine["pack"])
    shown = {c for seed in range(60) for c in engine.build_exercise(mine, "choose_l2", deck, seed).get("choices", [])}
    assert shown and out["l2"] not in shown


# ---------------------------------------------------------------- tests (mock exams) and placement
def test_no_test_asks_it_and_the_pool_is_counted_without_it(small):
    engine.enroll("testcert")
    out = {f"c-1-q{i}" for i in range(4)} | {"c-2-q0"}
    for iid in out:
        assert aside.put(iid, now=T0)["ok"]
    pack = packs.get("testcert")
    assert sum(len(v) for v in engine._test_pool(pack).values()) == 20
    assert sum(len(v) for v in engine._test_pool(pack, state.get()["aside"]).values()) == 15
    for _ in range(60):
        t = engine.start_test("testcert", now=T0)
        assert t["ok"] and len(t["questions"]) == 10 and not out & {q["item"] for q in t["questions"]}
        engine.abandon_test(t["test"])
    # with too few questions left the test is not offered at all
    for i in range(4, 10):
        aside.put(f"c-1-q{i}", now=T0)
    for i in range(1, 6):
        aside.put(f"c-2-q{i}", now=T0)
    assert engine.test_info("testcert", now=T0)["ready"] is False and not engine.start_test("testcert", now=T0)["ok"]


def test_a_course_is_fully_covered_with_a_card_set_aside(small):
    """"Met every item in the course" is not held up for ever by a card the learner took out."""
    st = state.get()
    engine.enroll("testcert")
    for it in _items("testcert"):
        if it["id"] != "c-1-q0":
            st["cards"][it["id"]] = _card(30.0, due=T0 + 20 * DAY, last=T0 - DAY)
    pack = packs.get("testcert")
    assert not engine.readiness(st, pack, T0)["checks"][0]["ok"]
    assert aside.put("c-1-q0", now=T0)["ok"]
    assert engine.readiness(st, pack, T0)["checks"][0] == {"label": "Met every item in the course", "ok": True, "detail": "100% covered"}


def test_a_card_set_aside_while_a_test_is_open_is_marked_but_left_alone(small):
    st = state.get()
    engine.enroll("testcert")
    for it in _items("testcert"):
        st["cards"][it["id"]] = _card(30.0, due=T0 + 20 * DAY, last=T0 - DAY)
    t = engine.start_test("testcert", now=T0)
    first, second = t["questions"][0]["item"], t["questions"][1]["item"]
    assert aside.put(first, now=T0)["ok"]
    kept = copy.deepcopy(st["cards"][first])
    res = engine.submit_test(t["test"], ["wrongA0", "wrongA0"], now=T0 + 60)
    assert res["ok"] and res["total"] == 10 and not res["review"][0]["correct"]        # it is still part of that test's mark
    assert st["cards"][first] == kept and first not in st["mistakes"]
    assert st["cards"][second]["lapses"] == 1 and second in st["mistakes"]             # as any other missed question


def test_a_language_checkpoint_counts_and_draws_only_the_cards_that_are_left(real):
    st = state.get()
    engine.enroll("french-a1")
    met = _items("french-a1")[:22]
    for it in met:
        st["cards"][it["id"]] = _card(30.0, due=T0 + 20 * DAY, last=T0 - DAY)
    out = {it["id"] for it in met[:2]}
    for iid in out:
        assert aside.put(iid, now=T0)["ok"]
    for _ in range(25):
        t = engine.start_test("french-a1", now=T0)
        assert t["ok"] and not out & {q["item"] for q in t["questions"]}
        engine.abandon_test(t["test"])
    assert aside.put(met[2]["id"], now=T0)["ok"]                                       # 19 left: one short of a checkpoint
    info = engine.test_info("french-a1", now=T0)
    assert info["ready"] is False and info["need"].startswith("Learn 1 more")


def test_placement_never_asks_it_and_never_marks_it_known(small):
    engine.enroll("testish-a1")
    st = state.get()
    assert aside.put("t-01-a", now=T0)["ok"] and aside.put("t-01-e", now=T0)["ok"]
    asked: set[str] = set()
    for _ in range(40):
        p = engine.placement_start("testish-a1", now=T0)
        asked |= {q["item"] for q in p["questions"]}
        st["open_placements"].clear()
    assert asked == {"t-01-b", "t-01-c", "t-01-d", "t-01-f", "t-01-g"}
    p = engine.placement_start("testish-a1", now=T0)
    r = engine.placement_answer(p["placement"], [_truth(q) for q in p["questions"]], now=T0)
    assert r["passed_unit"]
    assert {i for i in st["cards"] if i.startswith("t-01")} == {"t-01-b", "t-01-c", "t-01-d", "t-01-f", "t-01-g"}
    assert "t-01-a" not in st["cards"] and "t-01-e" not in st["cards"]                 # no card: they are never introduced
    # a unit whose every card is set aside has nothing to ask: the test starts at the next one
    state.reset_for_tests()
    engine.enroll("testish-a1")
    for it in packs.get("testish-a1")["units"][0]["items"]:
        aside.put(it["id"], now=T0)
    p = engine.placement_start("testish-a1", now=T0)
    assert p["ok"] and {packs.item_index()[q["item"]]["unit"] for q in p["questions"]} == {"t-02"}
    # ... and it is not a unit of the counter, nor a jump in it (QA T4: "29/30 units known", all answered right)
    n_units = len(packs.get("testish-a1")["units"])
    assert (p["step"], p["units"]) == (1, n_units - 1)
    r = engine.placement_answer(p["placement"], [_truth(q) for q in p["questions"]], now=T0)
    while not r["done"]:
        r = engine.placement_answer(p["placement"], [_truth(q) for q in r["questions"]], now=T0, unit=r["unit"])
    assert r["passed_units"] == r["units"] == n_units - 1


def test_a_unit_left_with_one_card_is_passed_by_it(small):
    """A language unit is passed by two right of three. With all but one of its cards set aside, its one question
    decides it: two right answers cannot be had, and the test would never walk on past it."""
    engine.enroll("testish-a1")
    st = state.get()
    for it in packs.get("testish-a1")["units"][0]["items"][1:]:
        assert aside.put(it["id"], now=T0)["ok"]
    p = engine.placement_start("testish-a1", now=T0)
    assert [q["item"] for q in p["questions"]] == ["t-01-a"]
    r = engine.placement_answer(p["placement"], [_truth(q) for q in p["questions"]], now=T0)
    assert r["passed_unit"] and "t-01-a" in st["cards"] and not any(i in st["cards"] for i in ("t-01-b", "t-01-g"))
    p = engine.placement_start("testish-a1", now=T0)
    r = engine.placement_answer(p["placement"], ["zzz"], now=T0)
    assert r["passed_unit"] is False


# ---------------------------------------------------------------- one card is one item: a pin, a hands-on question, a conversation
def test_one_pin_of_a_picture_is_one_card(real):
    st = state.get()
    engine.enroll("french-pictures")
    pins = packs.get("french-pictures")["units"][0]["items"]
    out, other = pins[1], pins[2]
    assert out["type"] == "pin" and aside.put(out["id"], "the ring is on the wrong place", now=T0)["ok"]
    s = engine.build_session("french-pictures", now=T0)
    drag = next(e for e in s["exercises"] if e["mode"] == "pic_drag")
    intro = next(e for e in s["exercises"] if e["mode"] == "intro")
    assert out["id"] not in _asked(s) and out["id"] not in {p["item"] for p in drag["pins"]}
    assert out["l2"] not in {c["l2"] for c in drag["chips"]}, "its word is offered as a spare chip"
    assert out["n"] not in {p["n"] for p in intro["card"]["pins"]} and other["id"] in {p["item"] for p in drag["pins"]}
    tap = engine.build_exercise(other, "pic_tap", packs.get("french-pictures"), 1)
    assert out["n"] not in {p["n"] for p in tap["pins"]} and other["n"] in {p["n"] for p in tap["pins"]}
    # the rest of the picture is learned as before, and the picture's unit is done without it
    for _ in range(4):
        _play(engine.build_session("french-pictures", now=T0), T0)
    assert out["id"] not in st["cards"] and other["id"] in st["cards"]
    row = aside.listing(now=T0)["items"][0]
    assert (row["item"], row["kind"], row["prompt"], row["picture"]) == (out["id"], "place in a picture", out["l1"], out["picture_title"])
    assert out["l2"] not in json.dumps(row)                                             # the list never gives the answer


def test_a_hands_on_question_is_set_aside_whole(real):
    engine.enroll("security-plus")
    pack = packs.get("security-plus")
    hands_on = _items("security-plus", *engine.HANDS_TYPES)
    keep = hands_on[0]
    for it in hands_on[1:]:
        assert aside.put(it["id"], now=T0)["ok"]
    assert [it["id"] for it in engine._hands_pool(pack, state.get()["aside"])] == [keep["id"]]
    for seed in range(30):                                                             # a full mock opens with what is left: one
        drawn = engine._draw_cert(pack, 90, True, random.Random(seed), state.get()["aside"])
        assert [it["id"] for it, _ in drawn if it["type"] in engine.HANDS_TYPES] == [keep["id"]]
    assert engine.test_info("security-plus", now=T0)["hands"] == 1
    row = next(r for r in aside.listing(now=T0)["items"] if r["item"] == hands_on[1]["id"])
    assert row["kind"] == "hands-on question" and row["prompt"].startswith(hands_on[1]["q"][:40])


def _spanish_listening(st, now):
    """A learner who has reached unit 4 of Spanish, and takes the Listening add-on."""
    engine.enroll("spanish")
    engine.enroll("spanish-listen")
    for u in packs.get("spanish-a1")["units"][:4]:
        for it in u["items"]:
            st["cards"][it["id"]] = _card(30.0, due=now + 20 * DAY, last=now - DAY)
    return [it for u in packs.get("spanish-listen")["units"] for it in u["items"]]


def test_a_conversation_is_one_card(real):
    st = state.get()
    convs = _spanish_listening(st, T0)
    s = engine.build_session("spanish-listen", now=T0)
    first = next(e for e in s["exercises"] if e["mode"] == "listening")
    assert first["item"] == convs[0]["id"]
    # set aside from its transcript, before the last question is answered: the conversation is never made a card
    assert listening.answer(s["session"], first["item"], 0, "x", now=T0)["ok"]
    assert listening.reveal(s["session"], first["item"])["ok"]
    assert aside.put(first["item"], "the second speaker says the wrong thing", now=T0)["ok"]
    for n in range(1, len(first["questions"])):
        r = listening.answer(s["session"], first["item"], n, "x", now=T0)
        assert r["ok"]
    assert r["done"] and r["result"]["scheduled"] is False and first["item"] not in st["cards"]
    # the next session offers the next conversation, and the Library counts the one set aside on its own
    again = engine.build_session("spanish-listen", now=T0 + 120)
    heard = [e["item"] for e in again["exercises"] if e["mode"] == "listening"]
    assert heard and first["item"] not in heard
    course = engine.course_stats(st, packs.get("spanish-listen"), T0)
    assert course["aside"] == 1 and course["total"] == len(convs) - 1
    row = aside.listing(now=T0)["items"][0]
    assert (row["kind"], row["prompt"]) == ("conversation to hear", convs[0]["title"])
    assert not any(ln["l2"] in json.dumps(row, ensure_ascii=False) for ln in convs[0]["lines"])
    # one that has been heard and is due: set aside, it is not due, and no session plays it
    st["cards"][convs[1]["id"]] = _card(4.0, due=T0 - 3600, last=T0 - 4 * DAY, reps=1)
    assert engine.course_stats(st, packs.get("spanish-listen"), T0)["due"] == 1
    assert aside.put(convs[1]["id"], now=T0)["ok"]
    assert engine.course_stats(st, packs.get("spanish-listen"), T0)["due"] == 0
    assert convs[1]["id"] not in _asked(engine.build_session("spanish-listen", now=T0 + 240))
    assert engine.build_special("read", "spanish-listen", now=T0 + 300)["exercises"][0]["item"] not in (convs[0]["id"], convs[1]["id"])


def test_the_words_of_a_card_set_aside_never_hold_a_conversation_back(real):
    """The listening gate waits for 95% of a conversation's words to be met. A card set aside is never introduced,
    so for the gate its words count as met: otherwise every conversation that uses them would wait for good, and
    "Start anyway" never lifts the gate. A conversation set aside teaches no words."""
    st = state.get()
    convs = _spanish_listening(st, T0)
    first = convs[0]
    unit = packs.get("spanish-a1")["units"][3]
    for it in unit["items"]:                                                           # unit 4 not met after all
        st["cards"].pop(it["id"])
    assert not listening.ready(st, first)
    for it in unit["items"]:
        assert aside.put(it["id"], "set aside before it was met", now=T0)["ok"]
    assert listening.ready(st, first) and listening.share(st, first) == 1.0
    assert first["id"] in _asked(engine.build_session("spanish-listen", now=T0))
    for it in unit["items"]:
        assert aside.back(it["id"])["back"]
    assert not listening.ready(st, first)                                              # brought back: met only once studied
    assert aside.put(convs[1]["id"], now=T0)["ok"] and convs[1]["id"] not in listening._met(st, "es")


# ---------------------------------------------------------------- the games
def test_no_game_plays_it_or_offers_it_as_a_wrong_option(real):
    st = state.get()
    st["settings"]["courses"] = ["french-a1", "security-plus"]
    engine.migrate_tracks(st)
    cards = st["cards"]
    fr_v, fr_p, sec_k = _items("french-a1", "vocab"), _items("french-a1", "phrase"), _items("security-plus", "concept")
    for it in [*fr_v[:24], *sec_k[:10]]:
        cards[it["id"]] = _card(40.0, due=T0 + 20 * DAY, last=T0 - 20 * DAY)                    # secure
    for it in fr_p[:12]:
        cards[it["id"]] = _card(10.0, due=T0 + 4 * DAY, last=T0 - 6 * DAY)                      # sentences held a week
    for it in fr_v[24:30]:
        cards[it["id"]] = _card(3.0, due=T0 + 2 * DAY, last=T0 - DAY, reps=7, lapses=3)         # keep slipping
    a, b, c = fr_v[40], fr_v[41], fr_v[42]
    for it in (a, b, c):
        cards[it["id"]] = _card(6.0, due=T0 - 3600, last=T0 - 6 * DAY)
    engine.answer(a["id"], "type_l2", b["l2"], now=T0)                                          # today's misses; a is mixed up with b
    engine.answer(b["id"], "type_l2", "zzzz", now=T0)
    engine.answer(c["id"], "choose_l1", a["l1"], now=T0)
    out = {fr_v[0]["id"], fr_v[1]["id"], sec_k[0]["id"], fr_p[0]["id"], fr_p[1]["id"], fr_v[24]["id"], b["id"]}
    pools = games._pools(st, T0)
    everything = lambda p: ({m["it"]["id"] for m in p["missed"]} | {it["id"] for it in [*p["weak"], *p["tangled"], *p["missed_near"]]}    # noqa: E731
                            | {it["id"] for _, it in p["secure"]} | {it["id"] for it, _ in p["sentences"]} | set(p["held"]))
    assert out <= everything(pools) and b["id"] in pools["partners"][a["id"]]
    before = json.dumps(st["cards"], sort_keys=True)
    for iid in out:
        assert aside.put(iid, now=T0)["ok"]
    pools = games._pools(st, T0)
    assert not out & everything(pools)
    assert not out & (set(pools["partners"]) | {o for row in pools["partners"].values() for o in row})
    words = {packs.item_index()[i].get(f) for i in out for f in ("l2", "l1", "term", "def")} - {None}
    for game in ("rematch", "near", "quick", "flash"):
        for seed in range(6):
            rd = games.start(game, {"timed": False}, now=T0, seed=seed)
            assert rd["ok"], (game, rd)
            assert not out & {q["item"] for q in games._open[rd["round"]]["qs"]}, game
            assert not words & {ch for q in rd["questions"] for ch in q.get("choices", [])}, game
    assert json.dumps(st["cards"], sort_keys=True) == before
    for iid in out:                                                                             # brought back, they can be played again
        assert aside.back(iid)["back"]
    assert out <= everything(games._pools(st, T0))


# ---------------------------------------------------------------- the record: sanitised on load, kept in a backup
def test_a_save_from_before_this_loads_as_it_did_and_the_key_can_be_removed(real):
    old = json.loads(OLD.read_text(encoding="utf-8"))
    assert "aside" not in old
    loaded = state.sanitize(copy.deepcopy(old))
    assert loaded["aside"] == {} and loaded["cards"] == state._clean_cards(old["cards"]) and len(loaded["cards"]) == len(old["cards"])
    # a save made with cards set aside, then the key taken out: it loads, and the cards are simply back
    iid = next(iter(loaded["cards"]))
    with_key = {**copy.deepcopy(old), "aside": {iid: {"ts": T0, "note": "why"}}}
    kept = state.sanitize(copy.deepcopy(with_key))
    assert kept["aside"] == {iid: {"ts": T0, "note": "why"}}
    without = dict(with_key)
    without.pop("aside")
    again = state.sanitize(without)
    for st in (kept, again):
        st.pop("created", None)
    assert {k: v for k, v in kept.items() if k != "aside"} == {k: v for k, v in again.items() if k != "aside"} and again["aside"] == {}


def test_unknown_and_damaged_entries_are_dropped_and_the_rest_is_kept(real):
    reader.save_word("es", "gato", "cat", now=T0)
    mine = reader.my_item_id("es", "gato")
    words = copy.deepcopy(state.get()["words"])
    raw = {
        "fr-01-bonjour": {"ts": T0, "note": "  the answer\n looks\twrong \x00 "},      # kept, its note made one line
        "fr-01-merci": {"ts": "yesterday", "note": ["not", "text"], "extra": {"x": 1}},  # kept: a known card, its fields made safe
        "sp-h-01": {"ts": T0 + 5, "note": "n" * 5000},                                 # kept, its note clipped
        mine: {"ts": T0, "note": "my own word"},                                       # kept: one of the saved words
        "no-such-item": {"ts": T0, "note": "x"},                                       # not a card
        "my-es-perro": {"ts": T0, "note": "x"},                                        # not a saved word
        "fr-01-salut": "rubbish", "fr-01-bonsoir": None, "fr-01-c1": ["a"], "fr-01-c2": 7,   # damaged
        "": {"ts": T0}, "<img src=x onerror=alert(1)>": {"ts": T0, "note": "x"},
    }
    got = aside.sanitize(raw, words)
    assert list(got) == ["fr-01-bonjour", "fr-01-merci", "sp-h-01", mine]
    assert got["fr-01-bonjour"] == {"ts": T0, "note": "the answer looks wrong"}
    assert got["fr-01-merci"] == {"ts": 0.0, "note": ""}
    assert got["sp-h-01"]["note"] == "n" * aside.NOTE_MAX
    assert aside.sanitize(raw, {}) == {k: v for k, v in got.items() if k != mine}      # the word is gone: so is its entry
    for junk in (None, [], "x", 3, {"fr-01-bonjour": None}):
        assert aside.sanitize(junk, words) == {}
    # in a whole save: the rest of it is not lost over a damaged record
    blob = {**json.loads(OLD.read_text(encoding="utf-8")), "aside": ["not", "a", "mapping"]}
    st = state.sanitize(blob)
    assert st["aside"] == {} and len(st["cards"]) == len(blob["cards"]) and st["streak"]["n"] == 5
    blob["aside"] = raw
    assert list(state.sanitize(blob)["aside"]) == ["fr-01-bonjour", "fr-01-merci", "sp-h-01"]     # (that save has no saved words)


def test_a_saved_word_deleted_while_set_aside_leaves_the_list_with_it(real):
    """Deleted, it goes from the list at once (as a reload would drop it); saved again, it is studied."""
    reader.save_word("es", "gato", "cat", now=T0)
    mine = reader.my_item_id("es", "gato")
    assert aside.put(mine, "a wrong gloss", now=T0)["ok"] and aside.listing(now=T0)["count"] == 1
    assert reader.delete_word("es", "gato")["deleted"]
    assert mine not in state.get()["aside"] and aside.listing(now=T0)["count"] == 0
    reader.save_word("es", "gato", "cat", now=T0)
    assert mine not in state.get()["aside"] and aside.put(mine, now=T0)["ok"]


def test_a_damaged_record_in_the_file_does_not_stop_the_app_from_loading(real, tmp_path, monkeypatch):
    f = tmp_path / "nereid_state.json"
    blob = {**state.blank(), "aside": {"fr-01-bonjour": {"ts": T0, "note": "kept"}, "nope": {"ts": 1}, "fr-01-merci": 5}}
    blob["cards"]["fr-01-bonjour"] = _card(9.0, due=T0, last=T0 - DAY)
    f.write_text(json.dumps(blob), encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", str(f))
    state._state = None
    try:
        st = state.get()
        assert state.take_error() == "" and not list(tmp_path.glob("*.corrupt-*"))
        assert st["aside"] == {"fr-01-bonjour": {"ts": T0, "note": "kept"}} and "fr-01-bonjour" in st["cards"]
        assert aside.put("fr-01-merci", "second", now=T0 + 9)["ok"]                    # and it is written with the rest
        assert json.loads(f.read_text(encoding="utf-8"))["aside"]["fr-01-merci"] == {"ts": T0 + 9, "note": "second"}
    finally:
        state._state = None
        monkeypatch.setenv("NEREID_FILE", ":memory:")
        state.reset_for_tests()


# ---------------------------------------------------------------- the routes
def test_the_routes_set_aside_list_and_bring_back(real):
    assert client.post("/api/setup", json={"courses": ["french-a1", "isc2-cc"]}).json()["onboarded"]
    assert client.get("/api/aside").json() == {"ok": True, "count": 0, "items": [], "text": client.get("/api/aside").json()["text"]}
    # a session: answer one, then set it aside with a note
    s = client.post("/api/session", json={"course": "french-a1"}).json()
    ex = next(e for e in s["exercises"] if e["mode"] != "intro")
    r = client.post("/api/answer", json={"session": s["session"], "item": ex["item"], "mode": ex["mode"], "answer": _truth(ex)}).json()
    assert r["correct"] and "next_days" in r
    card = client.get("/api/export").json()["cards"][ex["item"]]
    res = client.post("/api/aside", json={"item": ex["item"], "note": "the answer looks wrong " + "x" * 400})
    assert res.status_code == 200 and res.json()["ok"] and not res.json()["already"] and len(res.json()["note"]) == aside.NOTE_MAX
    first = client.get("/api/aside").json()
    assert first["count"] == 1 and first["items"][0]["item"] == ex["item"] and first["items"][0]["course"] == "french-a1"
    assert first["items"][0]["met"] is True and first["items"][0]["note"].startswith("the answer looks wrong")
    assert ex["item"] in first["text"] and "French" in first["text"] and "the answer looks wrong" in first["text"]
    it = packs.item_index()[ex["item"]]
    shown = {k: v for k, v in first["items"][0].items() if k != "item"}                # (a word's id spells it: the page does not print ids)
    assert shown["prompt"] == it["l1"] and it["l2"] not in json.dumps(shown, ensure_ascii=False)
    # idempotent: the same again changes nothing (not the date, not the note when none is sent)
    again = client.post("/api/aside", json={"item": ex["item"]}).json()
    assert again["already"] and again["count"] == 1 and client.get("/api/aside").json() == first
    # what the page counts: one card set aside, in its course and its language
    ov = client.get("/api/overview").json()
    assert ov["aside"] == 1 and next(c for c in ov["courses"] if c["id"] == "french-a1")["aside"] == 1
    assert next(t for t in ov["tracks"] if t["id"] == "french")["aside"] == 1
    assert client.get("/api/stats").json()["aside"] == 1
    # the next session does not hold it; its card is as it was graded
    nxt = client.post("/api/session", json={"course": "french-a1"}).json()
    assert ex["item"] not in _asked(nxt)
    assert client.get("/api/export").json()["cards"][ex["item"]] == card
    # an id that names no card is refused, by both
    for bad in ("no-such-item", "", "fr-01-bonjour<script>", "x" * 500):
        assert client.post("/api/aside", json={"item": bad, "note": "x"}).status_code == 404, bad
        assert client.post("/api/aside/back", json={"item": bad}).status_code == 404, bad
    assert client.post("/api/aside", json={"note": "x"}).status_code == 404
    assert client.get("/api/aside").json() == first
    # an item never met can be set aside (from its unit's page)
    unmet = "fr-20-c1" if "fr-20-c1" in packs.item_index() else _items("french-a1")[-1]["id"]
    assert client.post("/api/aside", json={"item": unmet}).json()["count"] == 2
    row = next(r for r in client.get("/api/aside").json()["items"] if r["item"] == unmet)
    assert row["met"] is False and row["note"] == ""
    # brought back: idempotent too
    assert client.post("/api/aside/back", json={"item": ex["item"]}).json() == {"ok": True, "item": ex["item"], "back": True, "count": 1}
    assert client.post("/api/aside/back", json={"item": ex["item"]}).json() == {"ok": True, "item": ex["item"], "back": False, "count": 1}
    assert [r["item"] for r in client.get("/api/aside").json()["items"]] == [unmet]
    assert client.get("/api/export").json()["cards"][ex["item"]] == card


def test_the_routes_are_behind_the_same_guard_as_the_rest(real, monkeypatch):
    monkeypatch.setenv("NEREID_TOKEN", "s3cret")
    assert client.get("/api/aside").status_code == 401
    assert client.post("/api/aside", json={"item": "fr-01-bonjour"}).status_code == 401
    assert client.post("/api/aside/back", json={"item": "fr-01-bonjour"}).status_code == 401
    assert state.get()["aside"] == {}
    ok = {"x-nereid-token": "s3cret"}
    assert client.post("/api/aside", json={"item": "fr-01-bonjour"}, headers=ok).status_code == 200
    assert client.get("/api/aside", headers=ok).json()["count"] == 1
    # another site cannot set a card aside or bring one back
    assert client.post("/api/aside/back", json={"item": "fr-01-bonjour"}, headers={**ok, "origin": "http://evil.example"}).status_code == 403
    assert client.get("/api/aside", headers=ok).headers["cache-control"] == "no-store"


def test_the_backup_carries_the_cards_set_aside_and_their_notes(real):
    client.post("/api/setup", json={"courses": ["french-a1"]})
    reader.save_word("es", "gato", "cat", now=T0)
    mine = reader.my_item_id("es", "gato")
    st = state.get()
    for it in _items("french-a1")[:6]:
        st["cards"][it["id"]] = _card(9.0, due=T0 - 3600, last=T0 - 5 * DAY)
    for iid, note in (("fr-01-bonjour", "the answer looks wrong"), ("fr-01-merci", ""), (mine, "saved by mistake")):
        assert client.post("/api/aside", json={"item": iid, "note": note}).status_code == 200
    listed = client.get("/api/aside").json()
    due = client.get("/api/overview").json()["today"]["due"]
    backup = client.get("/api/export").json()
    assert set(backup["aside"]) == {"fr-01-bonjour", "fr-01-merci", mine} and backup["aside"]["fr-01-bonjour"]["note"] == "the answer looks wrong"
    state.reset_for_tests()                                                            # another machine, a fresh start
    assert client.get("/api/aside").json()["count"] == 0
    assert client.post("/api/import", json=backup).json()["ok"]
    back = client.get("/api/aside").json()
    assert back["items"] == listed["items"] and client.get("/api/overview").json()["today"]["due"] == due
    assert client.get("/api/export").json()["aside"] == backup["aside"]
    # and a backup with a damaged record still restores
    backup["aside"] = {"fr-01-bonjour": {"ts": T0, "note": "kept"}, "gone": {"ts": 1}, "fr-01-merci": "x"}
    assert client.post("/api/import", json=backup).json()["ok"]
    assert [r["item"] for r in client.get("/api/aside").json()["items"]] == ["fr-01-bonjour"]
    assert len(client.get("/api/export").json()["cards"]) == len(backup["cards"])


# ---------------------------------------------------------------- the page
def test_the_page_says_it_in_plain_words_and_its_styles_use_the_palette():
    js = (STATIC / "main.js").read_text(encoding="utf-8")
    block = js[js.index("cards set aside: the control"):js.index("/* ---------------- layout hints")]
    for words in ("Set this card aside", ">Set aside<", ">Cancel<", "Why? For yourself: the answer looks wrong, a typo"):
        assert words in block, words
    listing = js[js.index("the list of cards set aside"):js.index("// Offline shell")]
    for words in ("Cards set aside", ">Bring back<", ">Copy the list<", "No cards are set aside."):
        assert words in listing, words
    for part in (block, listing):                                                      # the app's own words, and none it has dropped
        found = re.search(r"\b(suspend\w*|bury|buried|report\w*|sect|arts|cultivat\w*|trials?|qi|realm\w*|disciple\w*|elder\w*)\b", part, re.I)
        assert not found, f"a word the app does not use: {found and found.group(0)}"
    assert int(re.search(r"const ASIDE_NOTE_MAX = (\d+);", block).group(1)) == aside.NOTE_MAX
    assert 'maxlength="${ASIDE_NOTE_MAX}"' in block and "api('/api/aside', {" in block and "api('/api/aside/back', {" in listing
    assert 'class="linkish aside-open" aria-expanded="false"' in block, "the control is a text button, reachable by keyboard"
    assert "e.key === 'Escape'" in block and "opener.focus()" in block and "clearOfSheet(" in block
    # every marked answer of a session offers it: the common verdict, a hands-on question, a picture, a conversation, a transcript
    session = js[js.index("function runSession(s)"):js.index("cards set aside: the control")]
    assert session.count("${asideHtml()}") == 4 and session.count("setAside([{ item: ex.item }]);") == 3
    assert "setAside((res.pins || []).map(" in session and "aside: { html: asideHtml" in session
    # the card is not asked again in the session it was set aside in: its repeat and its second look leave the queue
    assert "dropCard(card.item, card.label); next();" in session and "queue.splice(i, 1); if (q.mode !== 'intro') total -= 1;" in session
    # a unit's page (Library): every item has the control, and one set aside has "Bring back"
    unit = js[js.index("async function renderUnit(cid, uid, keep)"):js.index("tests (mock exams, checkpoints) and drills")]
    for words in (">Set aside<", ">Bring back<", 'data-aside="${esc(it.id)}"', 'data-back="${esc(it.id)}"', "asideForm(", "api('/api/aside/back', {"):
        assert words in unit, words
    heard = (STATIC / "listening.js").read_text(encoding="utf-8")
    assert "ctx.aside.html()" in heard and "ctx.aside.bind(leave)" in heard
    # nothing here reaches outside: the list is copied on the device, or saved as a file by it
    assert "http" not in block + listing and "fetch(" not in block + listing
    assert "navigator.clipboard.writeText" in listing and "type: 'text/plain'" in listing
    css = (STATIC / "main.css").read_text(encoding="utf-8")
    part = css[css.index("cards set aside (main.js"):css.index("/* ---------- Read:")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", part) and "rgb" not in part and "hsl" not in part, "a hard-coded colour in the set-aside styles"
    assert "animation" not in part and "transition" not in part and "text-transform" not in part
    for cls in (".aside-open", ".aside-form", ".aside-list", ".aside-note", "td.it-act", "tr.aside-tr"):
        assert cls in part, cls
    defined = set(re.findall(r"(--[a-z-]+)\s*:", css))
    assert set(re.findall(r"var\((--[a-z-]+)\)", part)) <= defined, "a token that is not defined"
