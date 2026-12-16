"""Content packs, the FSRS scheduler and the study engine (on small fixture packs)."""
import copy
import shutil
import textwrap

import pytest

from nereid import engine, fsrs, packs, state

T0 = 1_800_000_000.0     # a fixed "now" (UTC)
DAY = 86400.0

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
        items += [f"      - {{id: {uid}-m0, type: multi, q: 'Choose TWO for {uid}.', choices: [yes1, yes2, no1, no2, no3], "
                  f"answers: [0, 1], why: Because.}}",
                  f"      - {{id: {uid}-o0, type: order, q: 'Order {uid}.', steps: [first, second, third, fourth], why: Because.}}"]
        units.append(f"  - id: {uid}\n    title: Unit {dom}\n    goal: I can.\n    notes: Notes.\n    domain: '{dom}'\n    items:\n"
                     + "\n".join(items))
    return ("id: testcert\ntitle: Test Cert\nkind: cert\nblurb: A tiny cert.\n"
            "exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80,\n"
            "       domains: [{id: '1', title: One, weight: 70}, {id: '2', title: Two, weight: 30}]}\n"
            "units:\n" + "\n".join(units) + "\n")


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    (tmp_path / "lang.yaml").write_text(LANG, encoding="utf-8")
    (tmp_path / "cert.yaml").write_text(_cert(), encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


def _truth(ex):
    """The right answer for an exercise, read from the pack (as a perfect learner)."""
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


def _play(session, now, wrong=()):
    n = c = 0
    for ex in session["exercises"]:
        if ex["mode"] == "intro" or ex.get("echo"):
            continue            # (a new item's second look is practice; without a session id it would be scheduled twice)
        ans = "zzz" if ex["item"] in wrong else _truth(ex)
        r = engine.answer(ex["item"], ex["mode"], ans, now=now)
        assert r["ok"]
        n += 1
        c += r["correct"]
    return n, c


# ---------------------------------------------------------------- packs
def test_fixture_packs_valid_and_bad_pack_rejected():
    assert set(packs.load_all()) == {"testish-a1", "testcert"}
    bad = {"id": "x1", "title": "t", "blurb": "b", "kind": "cert", "units": []}
    assert packs.validate_pack(bad)
    errs = packs.validate_pack({"id": "ok-id", "title": "t", "blurb": "b", "kind": "language",
                                "language": "L", "lang": "fr-FR",
                                "units": [{"id": "u1", "title": "t", "goal": "g", "notes": "n", "items": [
                                    {"id": "i1", "type": "cloze", "text": "no blank", "answer": "x", "l1": "y"},
                                    {"id": "i1", "type": "vocab", "l2": "a", "l1": "b"},
                                    {"id": "i3", "type": "mcq", "q": "?", "choices": ["a", "b", "c", "d"], "answer": 0, "why": "w"},
                                    {"id": "i4", "type": "vocab", "l2": "", "l1": "b"}]}]})
    text = "\n".join(errs)
    assert "exactly one ___" in text and "duplicate item id" in text and "belong in cert packs" in text and "needs l2" in text


def test_shipped_packs_all_validate(monkeypatch, capsys):
    """Every pack and part that ships in the repo must pass the validator, with no id used twice."""
    real = packs.Path(packs.__file__).parent / "packs"
    monkeypatch.setattr(packs, "PACK_DIR", real)
    assert sorted(real.glob("*.yaml")), "no content packs shipped"
    rc = packs.main([])
    assert rc == 0, capsys.readouterr().out


def test_no_test_or_mock_draws_a_background_item(monkeypatch):
    """What an exam dropped sits in a unit under a weight-0 domain x (CCNA cn-bg-*; A+ Core 1 ap1-bg: the laser imaging
    process, the troubleshooting method): no quick test and no full-length mock ever draws it."""
    import random
    monkeypatch.setattr(packs, "PACK_DIR", packs.Path(packs.__file__).parent / "packs")
    packs.load_all(force=True)
    index = packs.item_index()
    assert index["ap1-3c-o01"]["unit"] == index["ap1-5a-o01"]["unit"] == "ap1-bg"       # moved, ids unchanged
    for pid in ("a-plus-core1", "ccna"):
        p = packs.get(pid)
        zero = {str(d["id"]) for d in p["exam"]["domains"] if d["weight"] == 0}
        background = {it["id"] for u in p["units"] if u["domain"] in zero for it in u["items"]}
        assert zero == {"x"} and background, pid
        for seed in range(100):
            for n, full in ((p["exam"]["questions"], False), (p["exam"]["full"]["questions"], True)):
                drawn = {it["id"] for it, _ in engine._draw_cert(p, n, full, random.Random(seed))}
                assert len(drawn) == n and not drawn & background, (pid, seed, drawn & background)


def test_only_a_background_unit_may_hold_fewer_than_four_items():
    """A unit under a weight-0 domain is never tested: it may hold two items (A+ Core 1 has exactly two on dropped
    topics). Anywhere else a unit still needs four."""
    def unit(uid, dom, n):
        return {"id": uid, "title": "U", "goal": "g", "notes": "n", "domain": dom,
                "items": [{"id": f"{uid}-q{i}", "type": "mcq", "q": f"Q{i}?", "choices": ["a", "b", "c", "d"], "answer": 0,
                           "why": "Because."}
                          for i in range(n)]}
    pack = {"id": "tinycert", "title": "T", "kind": "cert", "hall": "h", "blurb": "b",
            "exam": {"name": "T", "code": "T-1", "questions": 4, "minutes": 5, "pass_pct": 80,
                     "domains": [{"id": "1", "title": "One", "weight": 100}, {"id": "x", "title": "Background", "weight": 0}]},
            "units": [unit("u1", "1", 4), unit("bg", "x", 2)]}
    assert packs.validate_pack(pack) == []
    pack["units"][1]["domain"] = "1"                                      # the same two items in a tested domain
    assert any("needs at least 4 items" in e for e in packs.validate_pack(pack))
    pack["units"][1].update(domain="x", items=pack["units"][1]["items"][:1])
    assert any("needs at least 2 items" in e for e in packs.validate_pack(pack))


# ---------------------------------------------------------------- fsrs
def test_fsrs_first_intervals_and_growth():
    days = [round((fsrs.review(fsrs.new_card(), g, 0)["due"]) / DAY) for g in (1, 2, 3, 4)]
    assert days == [0, 1, 2, 8]                       # FSRS-6 defaults at 0.9 retention
    c = fsrs.review(fsrs.new_card(), fsrs.GOOD, 0)
    prev = c["s"]
    for _ in range(4):
        c = fsrs.review(c, fsrs.GOOD, c["due"])
        assert c["s"] > prev
        prev = c["s"]
    assert abs(fsrs.retrievability(c["s"], c["s"]) - 0.9) < 1e-9
    lapsed = fsrs.review(c, fsrs.AGAIN, c["due"])
    assert lapsed["s"] < c["s"] and lapsed["lapses"] == 1 and lapsed["d"] > c["d"]
    assert fsrs.next_interval(10, 0.95) < fsrs.next_interval(10, 0.9) < fsrs.next_interval(10, 0.8)


# ---------------------------------------------------------------- grading
@pytest.mark.parametrize("given,correct,flag", [
    ("la bibliothèque", True, None),
    ("  La Bibliothèque. ", True, None),
    ("la bibliotheque", True, "accent"),
    ("la bibliothèqe", True, "typo"),
    ("le bibliothèque", False, None),       # wrong article is never forgiven
    ("bibliothèque", False, None),
    ("", False, None),
])
def test_typed_grading(given, correct, flag):
    r = engine.check_typed(given, ["la bibliothèque"])
    assert (r["correct"], r["flag"]) == (correct, flag)


def test_typed_grading_short_words_and_alternates():
    assert not engine.check_typed("as", ["es"])["correct"]              # no typo slack on short answers
    assert not engine.check_typed("ou", ["où"])["correct"]              # on tiny words the accent is the word
    assert engine.fill_cloze({"text": "___ livres sont ici.", "answer": "les"}) == "Les livres sont ici."
    assert engine.check_typed("ca va", ["Comment ça va ?", "Ça va ?"]) == {"correct": True, "flag": "accent", "expected": "Ça va ?"}
    assert engine.check_typed("comment ca va", ["Comment ça va ?"])["correct"]


# ---------------------------------------------------------------- sessions
def test_first_session_introduces_then_tests_and_schedules():
    engine.enroll("testish-a1")
    s = engine.build_session(now=T0)
    assert s["ok"] and s["new"] == 7 and s["reviews"] == 0       # stays inside unit 1 (7 items; limit is 8)
    assert s["notes"] and s["notes"][0]["unit"] == "t-01"
    modes = [e["mode"] for e in s["exercises"]]
    assert modes.count("intro") == 7
    # every intro is followed (later) by a check of the same item
    for i, e in enumerate(s["exercises"]):
        if e["mode"] == "intro":
            assert any(x["item"] == e["item"] and x["mode"] != "intro" for x in s["exercises"][i + 1:])
    for e in s["exercises"]:
        if "choices" in e:
            assert len(e["choices"]) == len(set(e["choices"])) and _truth(e) in e["choices"]
    n, c = _play(s, T0, wrong={"t-01-a"})
    assert (n, c) == (7, 6)
    st = state.get()
    assert st["cards"]["t-01-b"]["due"] == pytest.approx(T0 + 2 * DAY)
    assert st["cards"]["t-01-a"]["due"] == T0                   # missed -> due again right away
    ov = engine.overview(now=T0)
    assert ov["today"]["due"] == 1 and ov["today"]["new"] == 7
    course = next(c for c in ov["courses"] if c["id"] == "testish-a1")
    assert course["seen"] == 7 and course["units"][0]["done"] and course["units"][1]["unlocked"]
    assert course["new_left"] == 1                              # 8/day minus the 7 learned


def test_retry_and_practice_do_not_reschedule():
    engine.enroll("testish-a1")
    _play(engine.build_session(now=T0), T0)
    before = dict(state.get()["cards"]["t-01-a"])
    r = engine.answer("t-01-a", "choose_l2", "bonjour", retry=True, now=T0 + 60)
    assert r["correct"] and state.get()["cards"]["t-01-a"] == before
    p = engine.build_practice(now=T0 + 120)
    assert p["ok"] and p["practice"]
    r = engine.answer("t-01-a", "choose_l2", "bonjour", practice=True, now=T0 + 120)
    assert state.get()["cards"]["t-01-a"] == before and "next_days" not in r     # practice changes nothing


def test_formats_harden_as_cards_mature_and_reviews_come_due():
    engine.enroll("testish-a1")
    _play(engine.build_session(now=T0), T0)
    assert engine.build_session(now=T0 + 3600)["reviews"] == 0  # nothing due yet today; 1 new left
    t = T0 + 2 * DAY
    s = engine.build_session(now=t)
    assert s["reviews"] == 7
    by_item = {e["item"]: e["mode"] for e in s["exercises"] if e["mode"] != "intro"}
    assert by_item["t-01-a"] == "choose_l2" and by_item["t-01-f"] == "cloze_type"
    _play(s, t)
    card = state.get()["cards"]["t-01-a"]
    s3 = engine.build_session(now=card["due"] + 1)
    assert {e["item"]: e["mode"] for e in s3["exercises"]}["t-01-a"] == "type_l2"


def test_claiming_prior_knowledge_needs_a_typed_proof():
    engine.enroll("testish-a1")
    r = engine.answer("t-01-b", "type_l2", "merci", claim=True, now=T0)
    assert r["correct"] and r["next_days"] == 8                 # Easy
    r = engine.answer("t-01-c", "choose_l1", "the coffee", claim=True, now=T0)
    assert r["next_days"] == 2                                  # a multiple-choice hit is not proof


def test_review_debt_holds_back_new_items_and_learn_more():
    engine.enroll("testish-a1")
    engine.set_settings({"session_size": 5, "new_per_day": 2})
    st = state.get()
    for iid in ("t-01-a", "t-01-b", "t-01-c", "t-01-d", "t-01-e", "t-01-f", "t-01-g", "t-02-a", "t-02-b", "t-02-c", "t-02-d"):
        st["cards"][iid] = fsrs.review(fsrs.new_card(), 3, T0 - 5 * DAY)
    s = engine.build_session(now=T0)
    assert s["due_total"] == 11 and s["reviews"] == 5 and s["new"] == 0
    st["cards"].clear()
    assert engine.build_session(now=T0)["new"] == 2
    engine.learn_more("testish-a1", 3, now=T0)
    assert engine.build_session(now=T0)["new"] == 5


def test_local_day_follows_the_learners_timezone():
    engine.set_settings({"tz_offset_min": -480})                # UTC-8
    st = state.get()
    # T0 is 08:00 UTC = local midnight at UTC-8
    assert engine.day_of(st, T0 - 60) == "2027-01-14" and engine.day_of(st, T0) == "2027-01-15"
    assert engine.end_of_day(st, T0) - T0 == pytest.approx(24 * 3600)
    assert engine.end_of_day(st, T0 - 60) == pytest.approx(T0)


# ---------------------------------------------------------------- tests (mock exams)
def test_cert_mock_sampled_by_domain_weight_and_graded():
    engine.enroll("testcert")
    info = engine.test_info("testcert", now=T0)
    assert info["ready"] and info["questions"] == 10
    tr = engine.start_test("testcert", now=T0)
    assert tr["ok"] and len(tr["questions"]) == 10
    doms = [packs.item_index()[q["item"]]["unit"] for q in tr["questions"]]
    assert doms.count("c-1") == 7 and doms.count("c-2") == 3
    assert {q["mode"] for q in tr["questions"]} <= {"mcq", "multi", "order"}
    answers = [_truth(q) for q in tr["questions"]]
    answers[0] = ["nope"] if tr["questions"][0]["mode"] in engine.LIST_MODES else "nope"
    res = engine.submit_test(tr["test"], answers, now=T0 + 300)
    assert res["pct"] == 90 and res["passed"] and len(res["domains"]) == 2
    missed = tr["questions"][0]["item"]
    assert missed not in state.get()["cards"]                    # never met: a test must not mark it learned
    assert not engine.submit_test(tr["test"], answers, now=T0 + 301)["ok"]   # single use
    # a wrong answer on a card you do have sends it back to the queue; a blank changes nothing
    st = state.get()
    tr = engine.start_test("testcert", now=T0)
    a, b = tr["questions"][0]["item"], tr["questions"][1]["item"]
    for iid in (a, b):
        st["cards"][iid] = fsrs.review(fsrs.new_card(), 3, T0 - 30 * DAY)
    keep = dict(st["cards"][b])
    answers = [_truth(q) for q in tr["questions"]]
    answers[0] = ["nope"] if tr["questions"][0]["mode"] in engine.LIST_MODES else "nope"
    answers[1] = None
    engine.submit_test(tr["test"], answers, now=T0 + 60)
    assert st["cards"][a]["lapses"] == 1 and st["cards"][a]["due"] <= T0 + 60
    assert st["cards"][b] == keep
    tr = engine.start_test("testcert", now=T0)
    assert engine.abandon_test(tr["test"])["abandoned"] and not engine.submit_test(tr["test"], [], now=T0)["ok"]


def test_overtime_fails_a_test_and_a_language_test_needs_material():
    engine.enroll("testcert")
    tr = engine.start_test("testcert", now=T0)
    res = engine.submit_test(tr["test"], [_truth(q) for q in tr["questions"]], now=T0 + 3600)
    assert res["pct"] == 100 and res["overtime"] and not res["passed"]
    engine.enroll("testish-a1")
    assert not engine.test_info("testish-a1", now=T0)["ready"]
    assert not engine.start_test("testish-a1", now=T0)["ok"]


# ---------------------------------------------------------------- the game












def test_state_roundtrip_on_disk(tmp_path, monkeypatch):
    p = tmp_path / "state.json"
    monkeypatch.setenv("NEREID_FILE", str(p))
    engine.enroll("testish-a1")
    engine.answer("t-01-a", "choose_l1", "hello", now=T0)
    assert p.exists()
    state._state = None                                          # simulate a restart
    assert state.get()["cards"]["t-01-a"]["reps"] == 1 and state.get()["settings"]["courses"] == ["testish-a1"]
    # A damaged file is never overwritten: it is moved aside and the backup restored.
    assert (tmp_path / "state.json.bak").exists()
    p.write_text("{corrupt", encoding="utf-8")
    state._state = None
    assert state.get()["cards"]["t-01-a"]["reps"] == 1
    kept = list(tmp_path.glob("state.json.corrupt-*"))
    assert len(kept) == 1 and kept[0].read_text() == "{corrupt"
    assert "damaged" in engine.overview(now=T0)["problem"]
    # ... and with no backup either (the .bak and the dated copies gone), the evidence still survives a later save.
    (tmp_path / "state.json.bak").unlink()
    shutil.rmtree(tmp_path / "state.json.backups")
    p.write_text("", encoding="utf-8")
    state._state = None
    state.last_error = ""
    assert state.get()["cards"] == {}
    engine.enroll("testish-a1")
    assert len(list(tmp_path.glob("state.json.corrupt-*"))) == 2
    # a failed save is reported, not swallowed
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / "missing" / "x" / "a.json"))
    monkeypatch.setattr(state.Path, "mkdir", lambda *a, **k: (_ for _ in ()).throw(OSError("read-only")))
    state._state = None
    engine.enroll("testish-a1")
    assert "could not be saved" in state.take_error()


# ---------------------------------------------------------------- review findings
def test_single_word_typo_is_forgiven_but_not_a_wrong_article():
    assert engine.check_typed("bibliotheqe", ["bibliothèque"])["flag"] == "typo"
    assert engine.check_typed("ordinateu", ["ordinateur"])["correct"]
    assert engine.check_typed("comant ça va", ["Comment ça va ?"])["correct"] is False     # two slips
    assert engine.check_typed("coment ça va", ["Comment ça va ?"])["flag"] == "typo"       # first word, not an article
    assert not engine.check_typed("le bibliothèque", ["la bibliothèque"])["correct"]
    assert not engine.check_typed("el mesa grande", ["la mesa grande"])["correct"]


def test_next_morning_review_uses_calendar_days_not_24_hours():
    engine.enroll("testish-a1")
    evening = T0 + 13 * 3600                                    # 21:00 UTC
    engine.answer("t-01-a", "choose_l1", "hello", now=evening)
    s1 = state.get()["cards"]["t-01-a"]["s"]
    engine.answer("t-01-a", "choose_l2", "bonjour", now=evening + 11 * 3600)   # 08:00 next day
    s2 = state.get()["cards"]["t-01-a"]["s"]
    assert s2 > 2 * s1                                          # long-term growth, not the same-day formula
    engine.answer("t-01-b", "choose_l1", "thank you", now=evening)
    engine.answer("t-01-b", "choose_l2", "merci", now=evening + 600)            # truly same day
    assert state.get()["cards"]["t-01-b"]["s"] < s2


def test_sessions_are_recorded_server_side():
    engine.enroll("testish-a1")
    s = engine.build_session(now=T0)
    sid = s["session"]
    ex = next(e for e in s["exercises"] if e["mode"] != "intro")
    r1 = engine.answer(ex["item"], ex["mode"], _truth(ex), session=sid, now=T0)
    card = dict(state.get()["cards"][ex["item"]])
    tally = state.get()["days"][engine.day_of(state.get(), T0)]["answers"]
    r2 = engine.answer(ex["item"], ex["mode"], _truth(ex), session=sid, now=T0 + 5)      # replayed
    assert "next_days" in r1 and "next_days" not in r2 and state.get()["cards"][ex["item"]] == card
    r3 = engine.answer("t-02-d", "choose_l1", "four", session=sid, now=T0)               # never issued
    assert r3["correct"] and "t-02-d" not in state.get()["cards"] and state.get()["days"][engine.day_of(state.get(), T0)]["answers"] == tally
    assert not engine.answer(ex["item"], ex["mode"], "x", session="nope", now=T0)["ok"]
    for e in s["exercises"]:
        if e["mode"] != "intro":
            engine.answer(e["item"], e["mode"], _truth(e), session=sid, now=T0)
    f1 = engine.finish_session(session=sid, now=T0)
    f2 = engine.finish_session(session=sid, now=T0)                                      # one-shot
    assert f1["counted"] and f1["streak"] == 1 and f2["already"] and not f2["counted"]
    assert state.get()["days"][engine.day_of(state.get(), T0)]["sessions"] == 1










def test_concurrent_answers_keep_the_state_consistent():
    import threading
    engine.enroll("testish-a1")
    engine.enroll("testcert")
    s = engine.build_session(now=T0)
    todo = [e for e in s["exercises"] if e["mode"] != "intro"]
    errors = []

    def work(e):
        try:
            for _ in range(3):                                   # replays must not double-pay
                engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=T0)
                engine.overview(now=T0)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(e,)) for e in todo]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    st = state.get()
    firsts = len({e["item"] for e in todo})             # a new item's second look in the session is never counted
    assert len(todo) > firsts
    assert not errors and st["sessions"][s["session"]]["n"] == firsts
    assert st["days"][engine.day_of(st, T0)]["answers"] == firsts
    assert all(st["cards"][e["item"]]["reps"] == 1 for e in todo)


# ---------------------------------------------------------------- new question types
def test_multi_and_order_items_are_graded_all_or_nothing():
    idx = packs.item_index()
    multi, order = idx["c-1-m0"], idx["c-1-o0"]
    ex = engine.build_exercise(multi, "multi", packs.get("testcert"), 3)
    assert ex["pick"] == 2 and sorted(ex["choices"]) == sorted(multi["choices"])
    assert engine.check(multi, "multi", ["yes2", "yes1"])["correct"]                 # any order
    assert not engine.check(multi, "multi", ["yes1"])["correct"]                     # all of them
    assert not engine.check(multi, "multi", ["yes1", "yes2", "no1"])["correct"]      # and only them
    assert not engine.check(multi, "multi", "yes1")["correct"]
    ex = engine.build_exercise(order, "order", packs.get("testcert"), 3)
    assert ex["steps"] != order["steps"] and sorted(ex["steps"]) == sorted(order["steps"])
    assert engine.check(order, "order", ["first", "second", "third", "fourth"])["correct"]
    assert not engine.check(order, "order", ["second", "first", "third", "fourth"])["correct"]
    assert engine.check(order, "order", [])["expected"] == "first → second → third → fourth"
    engine.enroll("testcert")
    r = engine.answer("c-1-o0", "order", ["first", "second", "third", "fourth"], now=T0)
    assert r["correct"] and state.get()["cards"]["c-1-o0"]["reps"] == 1


def test_course_parts_are_merged_and_bad_parts_skipped(tmp_path):
    (tmp_path / "lang_x.yaml").write_text(textwrap.dedent("""
        part_of: testish-a1
        units:
          - id: t-03
            title: Three
            goal: I can.
            notes: More.
            items:
              - {id: t-03-a, type: vocab, l2: cinq, l1: five}
              - {id: t-03-b, type: vocab, l2: six, l1: six}
              - {id: t-03-c, type: vocab, l2: sept, l1: seven}
              - {id: t-03-d, type: vocab, l2: huit, l1: eight}
    """), encoding="utf-8")
    (tmp_path / "lang_y.yaml").write_text("part_of: testish-a1\nunits:\n  - {id: t-01, title: dup, goal: g, notes: n, items: []}\n", encoding="utf-8")
    (tmp_path / "orphan.yaml").write_text("part_of: nope\nunits: []\n", encoding="utf-8")
    packs.load_all(force=True)
    assert [u["id"] for u in packs.get("testish-a1")["units"]] == ["t-01", "t-02", "t-03"]
    assert "t-03-d" in packs.item_index() and packs.main(["lang_y.yaml"]) == 1 and packs.main(["lang_x.yaml"]) == 0


# ---------------------------------------------------------------- placement
def test_placement_finds_the_level_and_skips_what_you_know():
    engine.enroll("testish-a1")
    p = engine.placement_start("testish-a1", now=T0)
    assert p["ok"] and p["unit"] == 0 and len(p["questions"]) == 3
    assert all(q["mode"] in ("type_l2", "cloze_type") for q in p["questions"])       # typed: no lucky guesses
    r = engine.placement_answer(p["placement"], [_truth(q) for q in p["questions"]], now=T0)
    assert not r["done"] and r["passed_unit"] and r["unit"] == 1
    r = engine.placement_answer(p["placement"], ["zzz"] * len(r["questions"]), now=T0)
    assert r["done"] and r["passed_units"] == 1 and r["units"] == 2 and r["placed"] == 7 and r["start_at"] == "Two"
    st = state.get()
    assert all(st["cards"][f"t-01-{x}"]["reps"] == 1 for x in "abcdefg") and "t-02-a" not in st["cards"]
    dues = [st["cards"][f"t-01-{x}"]["due"] for x in "abcdefg"]
    assert T0 + 2 * DAY <= min(dues) and max(dues) <= T0 + 14 * DAY and len(set(dues)) > 3   # spread out, soon
    s = engine.build_session(now=T0)                                                  # study starts at unit two
    assert {e["unit"] for e in s["exercises"]} == {"t-02"}
    assert st["days"][engine.day_of(st, T0)]["new"] == 0                             # placement is not "study"
    assert engine.overview(now=T0)["placements"]["testish-a1"]["passed_units"] == 1
    assert not engine.placement_answer(p["placement"], [], now=T0)["ok"]


def test_cert_placement_samples_every_unit_and_readiness_is_strict():
    engine.enroll("testcert")
    p = engine.placement_start("testcert", now=T0)
    r = engine.placement_answer(p["placement"], ["wrong"] * 2, now=T0)               # fail unit one …
    assert not r["done"] and not r["passed_unit"]
    r = engine.placement_answer(p["placement"], [_truth(q) for q in r["questions"]], now=T0)   # … still tests unit two
    assert r["done"] and r["passed_units"] == 1 and r["start_at"] == "Unit 1"
    info = engine.test_info("testcert", now=T0)
    assert not info["readiness"]["ready"] and len(info["readiness"]["checks"]) == 4
    assert info["full"] is None                                                       # fixture pack has no full mock


SCRIPT = textwrap.dedent("""
    id: testish-zh
    title: Testish Mandarin
    kind: language
    language: Mandarin
    lang: zh-CN
    blurb: A tiny script course.
    units:
      - id: tz-01
        title: One
        goal: I can greet.
        notes: "Say **hello**."
        items:
          - {id: tz-01-g1, type: glyph, l2: "你", rom: "nǐ", l1: "you"}
          - {id: tz-01-g2, type: glyph, l2: "好", rom: "hǎo", l1: "good"}
          - {id: tz-01-g3, type: glyph, l2: "我", rom: "wǒ", l1: "I"}
          - {id: tz-01-g4, type: glyph, l2: "吗", rom: "ma", l1: "question particle"}
          - {id: tz-01-a, type: vocab, l2: "你好", rom: "nǐ hǎo", l1: hello}
          - {id: tz-01-b, type: vocab, l2: "谢谢", rom: "xièxie", l1: thank you}
          - {id: tz-01-c, type: phrase, l2: "你好吗？", rom: "nǐ hǎo ma?", l1: "How are you?"}
          - {id: tz-01-d, type: vocab, l2: "女", rom: "nǚ", l1: woman}
          - id: tz-01-talk
            type: dialogue
            title: Hello
            scene: Two people meet.
            you: B
            lines:
              - {who: A, l2: "你好！", rom: "nǐ hǎo!", l1: "Hello!"}
              - {who: B, l2: "你好！", rom: "nǐ hǎo!", l1: "Hello!"}
              - {who: A, l2: "你好吗？", rom: "nǐ hǎo ma?", l1: "How are you?"}
              - {who: B, l2: "我很好。", rom: "wǒ hěn hǎo.", l1: "I am well."}
""")


def test_script_languages_accept_the_script_or_its_romanisation(tmp_path, monkeypatch):
    (tmp_path / "zh.yaml").write_text(SCRIPT, encoding="utf-8")
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    try:
        ix = packs.item_index()
        hello, how, woman, you = ix["tz-01-a"], ix["tz-01-c"], ix["tz-01-d"], ix["tz-01-g1"]
        pack = packs.get("testish-zh")
        ok = lambda it, mode, a: engine.check(it, mode, a)          # noqa: E731
        # the characters themselves, pinyin with marks, pinyin with numbers, spaced or not
        for a in ("你好", "nǐ hǎo", "ni3 hao3", "nǐhǎo", "Ni3hao3"):
            assert ok(hello, "type_l2", a)["correct"] and ok(hello, "type_l2", a)["flag"] is None, a
        assert ok(hello, "type_l2", "ni hao")["flag"] == "tone"                       # no tones: accepted, but it comes back sooner
        assert not ok(hello, "type_l2", "ni2 hao4")["correct"]                        # wrong tones are wrong
        assert not ok(hello, "type_l2", "ni hai")["correct"]                          # and no typo is forgiven
        assert ok(how, "type_l2", "你好吗")["correct"] and ok(how, "type_l2", "ni3 hao3 ma")["correct"]
        assert ok(woman, "type_l2", "nv3")["correct"] and ok(woman, "type_l2", "nü3")["correct"] and not ok(woman, "type_l2", "nu")["correct"]
        assert engine._tone_marks("lv4 xiong2 liu2 gui4 er2") == "lǜ xióng liú guì ér"
        # characters are tiles; a short syllable needs its tone
        assert engine._tiles("你好吗？") == ["你", "好", "吗"] and engine._tiles("Bonjour ! Oui, ici.") == ["Bonjour", "Oui", "ici"]
        ex = engine.build_exercise(how, "build_l2", pack, 1)
        assert {"你", "好", "吗"} <= set(ex["bank"]) and ok(how, "build_l2", "你 好 吗")["correct"]
        # glyphs: see it and choose the sound, hear the sound and choose it, then read it cold
        assert [engine._mode_for(you, {"reps": n}, pack) for n in (0, 1, 2, 5)] == ["glyph_choose", "glyph_pick", "glyph_type", "glyph_type"]
        e1 = engine.build_exercise(you, "glyph_choose", pack, 1)
        assert e1["prompt"] == "你" and "nǐ" in e1["choices"] and len(e1["choices"]) == 4 and e1["big"]
        assert set(e1["choices"]) <= {"nǐ", "hǎo", "wǒ", "ma"}                       # only other characters, never words
        e2 = engine.build_exercise(you, "glyph_pick", pack, 1)
        assert e2["prompt"] == "nǐ" and "你" in e2["choices"]
        assert ok(you, "glyph_choose", "nǐ")["correct"] and ok(you, "glyph_pick", "你")["correct"]
        assert ok(you, "glyph_type", "ni3")["correct"] and not ok(you, "glyph_type", "ni")["correct"]
        # prompts carry the romanisation; a dialogue line can be answered either way
        assert engine.build_exercise(hello, "choose_l1", pack, 1)["rom"] == "nǐ hǎo" and engine._explain(hello)["rom"] == "nǐ hǎo"
        talk = ix["tz-01-talk"]
        d = engine.build_exercise(talk, "dialogue_build", pack, 1)
        assert d["lines"][0]["rom"] == "nǐ hǎo!" and "rom" not in d["lines"][1] and set("我很好") <= set(d["lines"][3]["bank"])
        assert engine.check_line(talk, 3, "wo3 hen3 hao3")["correct"] and engine.check_line(talk, 3, "我很好")["correct"]
        assert engine.check(talk, "dialogue_type", ["ni3 hao3", "我很好"])["correct"]
    finally:
        monkeypatch.undo()
        packs.load_all(force=True)


def test_a_glyph_needs_its_reading_and_only_lives_in_language_packs():
    bad = packs.validate_pack(__import__("yaml").safe_load(SCRIPT.replace('rom: "nǐ", l1: "you"', 'l1: "you"')), "x.yaml")
    assert any("glyph needs" in e for e in bad)


def test_a_session_counts_for_the_days_its_answers_were_given_not_when_continue_is_pressed():
    """QA S2 / Y1: studied the day before; today's session is answered at 23:50 and Continue on its last card is
    pressed at 00:02. The day the answers were given is marked (no rest day spent, the streak goes on), its day
    record holds the session, and the new day is not "done": it has nothing in it."""
    from nereid import streak
    engine.enroll("testish-a1")
    base = T0 - (T0 % DAY)                                   # a UTC midnight (the learner's zone is UTC here)
    st = state.get()
    with state.LOCK:
        streak.mark_study_day(st, base - DAY + 12 * 3600)
    s = engine.build_session(now=base + DAY - 900)
    late = base + DAY - 600                                  # 23:50
    for e in s["exercises"]:
        if e["mode"] != "intro" and not e.get("echo"):
            engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=late)
    f = engine.finish_session(session=s["session"], now=base + DAY + 120, secs=300)       # 00:02
    day, nxt = engine.day_of(st, late), engine.day_of(st, base + DAY + 120)
    assert f["counted"] and f["events"] == [] and f["streak"] == 2
    assert st["streak"]["grace"] == streak.GRACE_MAX and st["streak"]["last_day"] == day
    assert st["days"][day]["sessions"] == 1 and st["days"][day]["secs"] == 300
    assert nxt not in st["days"] or st["days"][nxt]["sessions"] == 0
    assert not engine.overview(now=base + DAY + 180)["streak"]["studied_today"]
    # a session begun before midnight and answered on both sides of it: both days are marked
    s = engine.build_session("testish-a1", now=base + 2 * DAY - 300)
    exs = [e for e in s["exercises"] if e["mode"] != "intro" and not e.get("echo")]
    assert len(exs) >= 2
    engine.answer(exs[0]["item"], exs[0]["mode"], _truth(exs[0]), session=s["session"], now=base + 2 * DAY - 60)
    for e in exs[1:]:
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=base + 2 * DAY + 60)
    f = engine.finish_session(session=s["session"], now=base + 2 * DAY + 90)
    assert f["counted"] and f["events"] == [] and f["streak"] == 4             # D-1, D, D+1 (23:59) and D+2 (00:01)
    assert st["streak"]["grace"] == streak.GRACE_MAX
    assert st["days"][engine.day_of(st, base + 2 * DAY - 60)]["sessions"] == 1   # counted once, on its first day


def _real(s):
    return [e for e in s["exercises"] if e["mode"] != "intro" and not e.get("echo")]


def _streak_base():
    from nereid import streak
    engine.enroll("testish-a1")
    base = T0 - (T0 % DAY)                                   # a UTC midnight (the learner's zone is UTC here)
    with state.LOCK:
        streak.mark_study_day(state.get(), base + 12 * 3600)          # studied on day 0
    return base


def test_a_day_marked_late_is_put_in_its_place_and_its_rest_day_given_back():
    """QA P2F-1: a session answered at 23:50 on day 1 is closed only after day 2 was marked (another session done
    and closed after midnight): day 1 still counts, no rest day is spent, the run is 3 days."""
    from nereid import streak
    base = _streak_base()
    st = state.get()
    a = engine.build_session(now=base + 2 * DAY - 900)
    for e in _real(a):
        engine.answer(e["item"], e["mode"], _truth(e), session=a["session"], now=base + 2 * DAY - 600)
    b = engine.build_session(now=base + 2 * DAY + 600)
    for e in _real(b):
        engine.answer(e["item"], e["mode"], _truth(e), session=b["session"], now=base + 2 * DAY + 610)
    fb = engine.finish_session(session=b["session"], now=base + 2 * DAY + 620)
    assert st["streak"]["grace"] == streak.GRACE_MAX - 1                   # day 1 looks missed, for now
    fa = engine.finish_session(session=a["session"], now=base + 2 * DAY + 1200)
    assert fb["counted"] and fa["counted"]
    assert st["streak"]["grace"] == streak.GRACE_MAX and st["streak"]["n"] == 3 and st["streak"]["best"] == 3
    assert "given back" in fa["events"][0]["text"]
    assert st["streak"]["last_day"] == engine.day_of(st, base + 2 * DAY)
    # marking it again changes nothing
    was = dict(st["streak"])
    with state.LOCK:
        assert streak.mark_study_day(st, base + 2 * DAY - 600) == []
    assert st["streak"] == was


def test_home_credit_next_morning_before_the_old_session_is_closed():
    """QA P2F-1 (Home's credit): nothing due on the morning of day 2 credits it; the session answered on day 1 is
    closed later: day 1 counts, the rest day spent for it comes back."""
    from nereid import streak
    base = _streak_base()
    st = state.get()
    a = engine.build_session(now=base + 2 * DAY - 900)
    for e in _real(a):
        engine.answer(e["item"], e["mode"], _truth(e), session=a["session"], now=base + 2 * DAY - 600)
    with state.LOCK:
        streak.credit_rest_day(st, base + 2 * DAY + 8 * 3600)
    assert st["streak"]["grace"] == streak.GRACE_MAX - 1
    fa = engine.finish_session(session=a["session"], now=base + 2 * DAY + 9 * 3600)
    assert fa["counted"] and st["streak"]["grace"] == streak.GRACE_MAX and st["streak"]["n"] == 3


def test_a_session_answered_on_three_days_marks_each_and_a_holiday_ends_only_after_it_began():
    """QA P2F-4 / P2F-3: answers on days 1, 2 and 3 mark all three; a holiday turned on (day 2) while a session from
    day 1 was open is not ended by that session's day-1 answers."""
    from nereid import streak
    base = _streak_base()
    st = state.get()
    s = engine.build_session(now=base + DAY + 22 * 3600)
    exs = _real(s)
    assert len(exs) >= 3
    times = [base + DAY + 23 * 3600, base + 2 * DAY + 12 * 3600] + [base + 3 * DAY + 1800] * (len(exs) - 2)
    for e, t in zip(exs, times):
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=t)
    f = engine.finish_session(session=s["session"], now=base + 3 * DAY + 1860)
    assert f["counted"] and st["streak"]["grace"] == streak.GRACE_MAX and st["streak"]["n"] == 4
    # holiday: one answer on day 4, holiday on from day 5, the rest answered on day 7 and the session closed
    s = engine.build_session(now=base + 4 * DAY + 22 * 3600)
    exs = _real(s)
    engine.answer(exs[0]["item"], exs[0]["mode"], _truth(exs[0]), session=s["session"], now=base + 4 * DAY + 23 * 3600)
    with state.LOCK:
        streak.set_holiday(st, True, base + 5 * DAY + 10 * 3600)
        held = copy.deepcopy(st["streak"])
        assert streak.mark_study_day(st, base + 4 * DAY + 23 * 3600, base + 7 * DAY) == []    # day 4 alone: still on
        assert st["streak"]["holiday"] and st["streak"]["n"] == 5
        st["streak"] = held
    for e in exs[1:]:
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=base + 7 * DAY + 10 * 3600)
    f = engine.finish_session(session=s["session"], now=base + 7 * DAY + 10 * 3600 + 60)
    assert f["counted"] and [e["text"] for e in f["events"]] == ["You studied, so your holiday is over. Your streak was kept."]
    assert not st["streak"]["holiday"] and st["streak"]["grace"] == streak.GRACE_MAX and st["streak"]["n"] == 6


def test_a_unit_page_sends_a_question_s_answer_only_once_it_is_met():
    """QA p3 note: /api/unit carried the right answer of every question; only the page hid it until it was met."""
    engine.enroll("testcert")
    unit = next(u for u in packs.get("testcert")["units"] if any(it["type"] == "mcq" for it in u["items"]))
    q = next(it for it in unit["items"] if it["type"] == "mcq")
    row = next(r for r in engine.unit_detail("testcert", unit["id"], now=T0)["items"] if r["id"] == q["id"])
    assert row["state"] == "new" and "correct" not in row and "why" not in row and row["q"] == q["q"]
    assert engine.answer(q["id"], "mcq", q["choices"][q["answer"]], now=T0)["correct"]
    row = next(r for r in engine.unit_detail("testcert", unit["id"], now=T0 + 60)["items"] if r["id"] == q["id"])
    assert row["state"] != "new" and row["correct"] == engine.expected_text(q) and row.get("why") == q.get("why")


def test_a_session_lost_to_a_restart_counts_its_day_once_it_reached_the_count():
    """QA P3-4: a session's record lives in memory; the app restarted mid-session could never close it, so its
    answers (scheduled and saved) never counted the day. The day record keeps the most one session answered."""
    base = _streak_base()                                    # day 0 marked
    st = state.get()
    engine.enroll("testcert")
    engine.set_settings({"new_per_day": 30})
    at, need = base + DAY + 3600, engine.MIN_SESSION_ANSWERS
    day = engine.day_of(st, at)
    b = engine.build_session(now=at + 60)
    exs = _real(b)
    assert len(exs) >= need
    for e in exs[:need]:
        engine.answer(e["item"], e["mode"], _truth(e), session=b["session"], now=at + 120)
    assert st["days"][day]["most"] == need and st["days"][day]["answers"] >= need
    engine.overview(now=at + 180)
    assert day not in st["streak"]["days"]                   # its session is still open: closing it counts the day
    st["days"][day]["most"], kept = need - 1, st["sessions"].copy()
    st["sessions"].clear()                                   # restarted, one short of the count: not counted
    engine.overview(now=at + 190)
    assert day not in st["streak"]["days"]
    st["days"][day]["most"] = need
    st["sessions"].update(kept)
    expired = engine.answer(exs[0]["item"], exs[0]["mode"], _truth(exs[0]), session="gone", now=at + 200)
    assert expired == {"ok": False, "error": "This session has expired. Start a new one."}
    st["sessions"].clear()                                   # restarted
    ov = engine.overview(now=at + 240)
    assert day in st["streak"]["days"] and st["streak"]["n"] == 2 and ov["streak"]["studied_today"]
    assert engine.overview(now=at + 300)["events"] == []     # once
    assert state.sanitize(copy.deepcopy(st))["days"][day]["most"] == need


def test_the_streak_facts_are_sanitised_and_old_streaks_load_as_their_summary():
    from nereid import streak
    old = {"n": 3, "best": 5, "last_day": "2027-01-02", "grace": 1, "holiday": False, "holiday_on": "",
           "week": {"id": "2026-W53", "days": ["2027-01-02"]},
           "log": [{"k": "d", "day": "2027-01-02", "prev": {"n": 2, "best": 5, "grace": 1, "last_day": "2027-01-01"}}]}
    s = streak.sanitize(old)                     # a save from before the facts were kept (the last version's log too)
    assert (s["n"], s["best"], s["grace"], s["last_day"]) == (3, 5, 1, "2027-01-02") and "log" not in s
    assert s["base"] == {"day": "2027-01-02", "last": "2027-01-02", "n": 3, "grace": 1, "best": 5, "missed": 0}
    assert s["days"] == ["2027-01-02"] and s["away"] == [] and streak.sanitize(s) == s
    bad = {"base": {"day": "nope", "last": "2027-01-01", "n": 1e999, "grace": 9, "best": "2", "missed": -3},
           "days": [1, "2027-01-03", "x", None] + ["2027-02-01"] * 999,
           "away": [1, ["2027-01-05"], ["2027-01-09", "2027-01-06"], ["2027-01-04", "2027-01-05"], {"a": 1}]}
    s = streak.sanitize(bad)
    assert s["base"] == {"day": "2027-01-01", "last": "2027-01-01", "n": 0, "grace": 2, "best": 0, "missed": 0}
    assert s["days"] == ["2027-02-01"] and s["away"] == [["2027-01-04", "2027-01-05"]]
    assert s["n"] == 1 and s["last_day"] == "2027-02-01"           # 30 days missed, 2 rest days: a new run
    many = streak.sanitize({"base": {}, "days": [f"2027-{m:02d}-{d:02d}" for m in range(1, 13) for d in range(1, 29)]})
    assert len(many["days"]) == 2 * streak.WINDOW


def test_testing_out_of_one_unit_from_its_page():
    """Any unit, in any order: its own questions (more than a walk asks), all right or all but one of a language unit's;
    passed, its new items become cards that come back for a check; failed, nothing changes; the course's own placement
    record and every other unit are left alone."""
    engine.enroll("testish-a1")
    pack = packs.get("testish-a1")
    unit = pack["units"][1]                                            # not the first: no unit before it has been met
    ids = {it["id"] for it in unit["items"]}
    p = engine.placement_start("testish-a1", now=T0, unit=unit["id"])
    assert p["ok"] and p["only"] and p["units"] == 1 and p["step"] == 1
    assert 3 <= len(p["questions"]) <= engine.PLACEMENT_ONE_UNIT["language"] and {q["item"] for q in p["questions"]} <= ids
    r = engine.placement_answer(p["placement"], ["zzz"] * len(p["questions"]), now=T0)
    assert r["done"] and r["only"] and not r["passed_unit"] and not r["placed"] and not state.get()["cards"]
    p = engine.placement_start("testish-a1", now=T0, unit=unit["id"])
    answers = [_truth(q) for q in p["questions"]]
    answers[0] = "zzz"                                                 # all but one is a pass, in a language
    r = engine.placement_answer(p["placement"], answers, now=T0)
    assert r["done"] and r["passed_unit"] and r["placed"] == len(ids) and r["unit_title"] == unit["title"]
    cards = state.get()["cards"]
    assert set(cards) == ids and all(c["placed"] and c["due"] > T0 for c in cards.values())
    assert "testish-a1" not in state.get().get("placements", {})       # not the course's placement test
    again = engine.placement_start("testish-a1", now=T0, unit=unit["id"])
    assert not again["ok"] and "nothing left" in again["error"]
    assert not engine.placement_start("testish-a1", now=T0, unit="no-such-unit")["ok"]
