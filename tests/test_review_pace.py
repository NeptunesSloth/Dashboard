"""A finished test reviewed question by question, the exam-shaped mock, an exam date with its pace, and a number
of new items a day per course (mock.py, pace.py).

What is held here: every question of a finished test is kept (for the newest DETAIL_KEEP) and opens again as it was
asked, with the verdict the test gave and never another; a test from before opens with what was kept; a year of
mocks stays small; the forward-only mock takes each answer once, in turn, and is marked on those; the pace per
course follows Settings until it is set, and an add-on keeps its own; an exam date gives plain numbers, the final
week is offered only in its last seven days, takes the course's new items away and lightens its last day; a save
from before loads unchanged."""
import copy
import json

import pytest
from fastapi.testclient import TestClient

from nereid import engine, fsrs, mock, pace, packs, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600     # midday UTC on a fixed day (2027-01-15)
DAY = 86400.0
CERT = "security-plus"
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    packs.load_all()
    state.reset_for_tests()
    yield


def _truth(ex):
    it = packs.item_index()[ex["item"]]
    if ex["mode"] in engine.HANDS_TYPES:
        return []                                 # (a hands-on question left blank: marked wrong)
    if ex["mode"] in engine.LIST_MODES:
        return engine.truth_list(it)
    return engine._truth(it, ex["mode"])


def _take(full=False, now=T0, wrong=(0,), flags=(), forward=False):
    engine.enroll(CERT)
    t = engine.start_test(CERT, full=full, now=now, forward=forward)
    assert t["ok"]
    answers = [_truth(q) for q in t["questions"]]
    for i in wrong:
        answers[i] = ["nope"] if t["questions"][i]["mode"] in engine.LIST_MODES else "nope"
    secs = [10 + i for i in range(len(answers))]
    res = engine.submit_test(t["test"], answers, now=now + 600, secs=secs, flags=list(flags))
    return t, res


# ---------------------------------------------------------------- every question kept, and read again
def test_a_finished_test_keeps_every_question_and_opens_as_it_was_asked():
    t, res = _take(wrong=(3,), flags=(1, 3))
    kept = state.get()["tests"][-1]
    assert len(kept["qs"]) == len(t["questions"]) and kept["seed"] and kept["forward"] is False
    assert [q[0] for q in kept["qs"]] == [q["item"] for q in t["questions"]]
    assert [q[4] for q in kept["qs"]][:3] == [10, 11, 12] and kept["qs"][1][5] == 1 and kept["qs"][0][5] == 0
    assert res["times"]["total"] == sum(10 + i for i in range(len(t["questions"])))
    assert sum(d["n"] for d in res["times"]["domains"]) == len(t["questions"])
    assert res["review"][1]["flag"] and res["review"][1]["secs"] == 11
    r = mock.review(res["id"])
    assert r["ok"] and r["detail"] and len(r["questions"]) == len(t["questions"])
    for asked, again, given in zip(t["questions"], r["questions"], res["review"]):
        assert again["q"].get("choices") == asked.get("choices")            # the same options, in the same order
        assert again["q"].get("steps") == asked.get("steps")
        assert again["correct"] == given["correct"] and again["domain_title"]
    assert not r["questions"][3]["correct"] and r["questions"][3]["given"] == res["review"][3]["given"]
    # the reasons are there for every option of a single-choice question that has them
    one = next(q for q in r["questions"] if q["q"]["mode"] == "mcq" and q["explain"].get("whys"))
    assert set(one["explain"]["whys"]) == set(one["q"]["choices"])
    # the brief history line says it opens with every question, and carries none of them
    h = engine.test_info(CERT, now=T0 + 700)["history"][-1]
    assert h["detail"] and "qs" not in h and "seed" not in h


def test_a_review_never_marks_again():
    t, res = _take(wrong=())
    st = state.get()
    st["tests"][-1]["qs"][0][3] = 0             # the verdict on record is the one shown, whatever the answer was
    r = mock.review(res["id"])
    assert r["questions"][0]["correct"] is False and r["questions"][1]["correct"] is True
    before = copy.deepcopy(st["cards"]), copy.deepcopy(st.get("mistakes"))
    client.get(f"/api/test/review?id={res['id']}")
    assert (st["cards"], st.get("mistakes")) == before         # reading only


def test_a_test_from_before_opens_with_what_was_kept():
    engine.enroll(CERT)
    t = engine.start_test(CERT, now=T0)
    st = state.get()
    miss = t["questions"][0]["item"]
    st["cards"][miss] = fsrs.review(fsrs.new_card(), 3, T0 - 30 * DAY)
    answers = [_truth(q) for q in t["questions"]]
    answers[0] = ["nope"] if t["questions"][0]["mode"] in engine.LIST_MODES else "nope"
    res = engine.submit_test(t["test"], answers, now=T0 + 60)
    for k in ("qs", "seed", "forward"):         # as a save from before keeps it
        st["tests"][-1].pop(k)
    r = mock.review(res["id"])
    assert r["ok"] and not r["detail"] and not r["older"] and [m["item"] for m in r["missed"]] == [miss]
    assert r["pct"] == res["pct"] and r["domains"]


def test_only_the_newest_tests_keep_every_question_and_a_year_stays_small():
    for k in range(mock.DETAIL_KEEP + 5):
        _take(full=True, now=T0 + k * DAY)
    tests = state.get()["tests"]
    assert sum("qs" in t for t in tests) == mock.DETAIL_KEEP and "qs" in tests[-1] and "qs" not in tests[0]
    old = mock.review(tests[0]["id"])
    assert not old["detail"] and old["older"]
    one = len(json.dumps(tests[-1]))
    assert one < 16_000, one                                  # a 90-question mock, every question kept
    summary = len(json.dumps(tests[0]))
    # the whole list at its cap: 20 kept whole, 180 summaries
    assert mock.DETAIL_KEEP * one + 180 * summary < 400_000
    # and it survives a load: sanitised, trimmed, the same
    clean = state.sanitize(json.loads(json.dumps(state.get())))
    assert clean["tests"] == tests


def test_a_saved_test_is_cleaned_on_load():
    _take()
    raw = json.loads(json.dumps(state.get()))
    raw["tests"][-1]["qs"][0] = ["x", "mcq", "<b>" * 300, "yes", -5, 7]
    raw["tests"][-1]["qs"].append("junk")
    raw["tests"][-1]["seed"] = "nan"
    clean = state.sanitize(raw)["tests"][-1]
    assert clean["qs"][0] == ["x", "mcq", ("<b>" * 300)[:mock.GIVEN_MAX], 0, 0, 0] and clean["seed"] == 0
    assert len(clean["qs"]) == len(raw["tests"][-1]["qs"]) - 1


# ---------------------------------------------------------------- the exam-shaped mock
def test_forward_only_takes_each_answer_once_in_turn():
    engine.enroll(CERT)
    assert engine.start_test(CERT, full=False, now=T0, forward=True)["forward"] is False   # a full mock only
    t = engine.start_test(CERT, full=True, now=T0, forward=True)
    assert t["forward"]
    qs = t["questions"]
    h = sum(q["mode"] in engine.HANDS_TYPES for q in qs)         # (the hands-on questions open it: passed by here)
    assert mock.step(t["test"], 1, "x")["ok"] is False                       # not out of turn
    for i in range(h):
        assert mock.step(t["test"], i, None, 5)["ok"]
    assert mock.step(t["test"], h, _truth(qs[h]), 30)["ok"]
    assert mock.step(t["test"], h, "changed my mind")["ok"] is False          # not twice
    assert mock.step(t["test"], h + 1, "nope", 20)["next"] == h + 2
    # what the page sends at the end is not read, but for the question on screen (the next in turn: the time ran out
    # on it, or its step was lost): the answers given one by one are
    res = engine.submit_test(t["test"], [_truth(q) for q in qs], now=T0 + 600, secs=[999] * len(qs), flags=[0, 1])
    assert res["forward"] and res["right"] == 2 and res["review"][h]["correct"] and not res["review"][h + 1]["correct"]
    assert res["review"][h + 2]["correct"] and res["review"][h + 2]["secs"] == 999
    assert not any(r["correct"] for r in res["review"][h + 3:])
    assert res["review"][h]["secs"] == 30 and not any(r["flag"] for r in res["review"])
    assert state.get()["tests"][-1]["forward"] is True
    assert mock.step(t["test"], h + 2, "late")["ok"] is False                  # not after it is handed in
    plain = engine.start_test(CERT, now=T0)
    assert mock.step(plain["test"], 0, "x")["ok"] is False                   # an ordinary mock goes back freely


def test_the_routes():
    engine.enroll(CERT)
    t = client.post("/api/test/start", json={"course": CERT, "full": True, "forward": True}).json()
    assert t["forward"]
    assert client.post("/api/test/step", json={"test": t["test"], "n": 0, "answer": "a", "secs": 4}).json()["ok"]
    res = client.post("/api/test/submit", json={"test": t["test"], "answers": [], "secs": [1], "flags": [2]}).json()
    assert res["ok"] and res["review"][0]["secs"] == 4
    r = client.get(f"/api/test/review?id={res['id']}").json()
    assert r["ok"] and r["forward"] and len(r["questions"]) == len(t["questions"])
    assert client.get("/api/test/review?id=nothere").json()["ok"] is False


# ---------------------------------------------------------------- new items a day, per course
def test_per_course_follows_settings_until_set_and_an_addon_keeps_its_own():
    engine.enroll("spanish-a1")
    engine.enroll("spanish-talk")
    engine.enroll(CERT)
    st = state.get()
    t = packs.tracks()["spanish"]
    base = engine._quota(st, T0, t["id"], *t["stages"])
    assert base == st["settings"]["new_per_day"] == engine._quota(st, T0, CERT)
    v = pace.view(T0)
    keys = [c["key"] for c in v["courses"]]
    assert "spanish" in keys and CERT in keys and "spanish-talk" not in keys and "spanish-a2" not in keys
    assert all(c["per_day"] == base and not c["own"] for c in v["courses"])
    pace.set_pace("spanish", {"per_day": 3}, T0)
    assert engine._quota(st, T0, t["id"], *t["stages"]) == 3
    assert engine._quota(st, T0, CERT) == base and engine._quota(st, T0, "spanish-talk") == base
    assert engine.course_stats(st, packs.get("spanish-a1"), T0)["new_left"] == 3
    engine.set_settings({"new_per_day": 12})
    assert engine._quota(st, T0, CERT) == 12 and engine._quota(st, T0, t["id"], *t["stages"]) == 3
    pace.set_pace("spanish", {"per_day": None}, T0)                         # back to Settings
    assert engine._quota(st, T0, t["id"], *t["stages"]) == 12
    assert pace.set_pace("spanish", {"per_day": 99}, T0)["ok"] is False
    assert pace.set_pace("spanish-talk", {"per_day": 2}, T0)["ok"] is False  # an add-on is not a course here
    assert pace.set_pace("spanish", {"exam": "2027-03-01"}, T0)["ok"] is False   # an exam date is a certificate's
    assert client.post("/api/pace", json={"course": CERT, "patch": {"per_day": 5}}).json()["ok"]


# ---------------------------------------------------------------- an exam date and the final week
def test_an_exam_date_gives_plain_numbers():
    engine.enroll(CERT)
    st = state.get()
    unmet = engine._unseen(st, packs.get(CERT))
    assert pace.set_pace(CERT, {"exam": "2027-01-14"}, T0)["ok"] is False      # not a day gone by
    v = pace.set_pace(CERT, {"exam": "2027-05-15", "per_day": 8}, T0)          # 120 days on
    c = next(x for x in v["courses"] if x["key"] == CERT)
    p = c["plan"]
    assert p["left"] == 120 and p["unmet"] == unmet and p["by"] == "2027-05-01"
    assert p["need"] == -(-unmet // 107) and p["rate"] == 8          # today to 1 May, both counted: 107 days
    assert p["arrives"] == (-(-unmet // 8) <= 107) and not p["final_offer"]
    assert "120 days left" in c["line"] and str(unmet) in c["line"] and "two weeks before" in c["line"]
    v = pace.set_pace(CERT, {"per_day": 0}, T0)
    assert "set to 0 a day" in next(x for x in v["courses"] if x["key"] == CERT)["line"]
    assert pace.set_pace(CERT, {"final": True}, T0)["ok"] is False           # only in the last seven days
    pace.set_pace(CERT, {"exam": ""}, T0)
    assert pace.view(T0)["courses"][0]["plan"] is None


def test_the_line_never_contradicts_itself():
    """The pace it names as needed is the one that arrives: at that pace the line says it meets them all by the date
    two weeks before, and one a day fewer does not (counted the same way, today and that day both included)."""
    engine.enroll(CERT)
    unmet = engine._unseen(state.get(), packs.get(CERT))
    for left in (15, 16, 20, 45, 90, 200, 400):
        exam = engine.day_of(state.get(), T0 + left * DAY)
        pace.set_pace(CERT, {"exam": exam, "per_day": None}, T0)
        need = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)["plan"]["need"]
        if need > 40:
            continue
        for rate, arrives in ((need, True), (need - 1, False)):
            if rate <= 0:
                continue
            p = next(x for x in pace.set_pace(CERT, {"per_day": rate}, T0)["courses"] if x["key"] == CERT)
            assert p["plan"]["arrives"] is arrives, (left, need, rate, unmet)
            assert ("you meet them all by" in p["line"]) is arrives and ("would meet" in p["line"]) is not arrives


def test_a_close_exam_promises_nothing_and_a_wrong_date_counts_nothing(monkeypatch):
    engine.enroll(CERT)
    pace.set_pace(CERT, {"exam": "2027-02-05"}, T0)                           # three weeks on: a pace no one can set
    line = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)["line"]
    assert "would take" in line and f"more than the {pace.PER_DAY_MAX} a day" in line and " new a day meets" not in line
    pace.set_pace(CERT, {"exam": "2027-01-20"}, T0)                           # five days on: two weeks before has gone
    line = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)["line"]
    assert "5 days left" in line and "too close now" in line and "January 2027, two" not in line and "At your" not in line
    from nereid import clock
    monkeypatch.setattr(clock, "wrong", lambda st, now: "behind")
    row = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)
    assert "looks wrong" in row["line"] and "days left" not in row["line"]


def test_the_final_week_is_offered_not_forced_and_lightens_the_last_day():
    engine.enroll(CERT)
    st = state.get()
    pace.set_pace(CERT, {"exam": "2027-01-20"}, T0)                           # five days on
    p = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)["plan"]
    assert p["final_offer"] and not p["final"]
    assert engine._quota(st, T0, CERT) == st["settings"]["new_per_day"]       # offered, not on
    pace.set_pace(CERT, {"final": True}, T0)
    assert engine._quota(st, T0, CERT) == 0 and engine.course_stats(st, packs.get(CERT), T0)["new_left"] == 0
    # QA FORM-2: "Learn 5 more today" is not offered in the final week, and no new item comes even if asked
    r = engine.learn_more(CERT, 5, now=T0)
    assert r["ok"] is False and "turn the final week off on Tests" in r["error"]
    st["extra_new"] = {engine.day_of(st, T0): {CERT: 5}}                       # asked before the week was turned on
    assert engine._quota(st, T0, CERT) == 0 and engine._asked_halves(st, T0, CERT) == 0
    assert engine.build_session(CERT, now=T0).get("new", 0) == 0
    assert next(c for c in engine.overview(now=T0)["courses"] if c["id"] == CERT).get("final") is True
    st["extra_new"] = {}
    row = next(x for x in pace.view(T0)["courses"] if x["key"] == CERT)
    assert row["final"] and row["per_day"] == st["settings"]["new_per_day"] and "final week is on" in row["line"]
    # reviews go on: forty due cards, a whole session of them
    items = [it for u in packs.get(CERT)["units"] for it in u["items"] if it["type"] in engine.TEST_TYPES][:40]
    for it in items:
        st["cards"][it["id"]] = fsrs.review(fsrs.new_card(), 3, T0 - 30 * DAY)
    s = engine.build_session(CERT, now=T0)
    assert s["new"] == 0 and s["reviews"] == st["settings"]["session_size"]
    # the last day before the exam: a light DAY (QA T2 / N1: it was each session, and Home counted all 40)
    dates = {it["id"]: st["cards"][it["id"]]["due"] for it in items}
    eve = T0 + 4 * DAY
    ov = engine.overview(now=eve)
    assert ov["today"]["due"] == pace.LIGHT_REVIEWS
    assert next(c for c in ov["courses"] if c["id"] == CERT)["due"] == pace.LIGHT_REVIEWS
    assert ov["today"]["light"] == [{"course": CERT, "name": packs.get(CERT)["exam"]["name"], "today": False,
                                     "light": pace.LIGHT_REVIEWS, "left": pace.LIGHT_REVIEWS}]
    s = engine.build_session(CERT, now=eve)
    assert s["reviews"] == pace.LIGHT_REVIEWS and s["due_total"] == pace.LIGHT_REVIEWS
    for e in s["exercises"][:4]:
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=eve + 60)
    engine.finish_session(session=s["session"], now=eve + 120)
    assert engine.overview(now=eve + 180)["today"]["due"] == pace.LIGHT_REVIEWS - 4       # what is left of the day's ten
    s = engine.build_session(CERT, now=eve + 240)                                        # a second session that day
    assert s["reviews"] == pace.LIGHT_REVIEWS - 4
    for e in s["exercises"]:
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=eve + 300)
    engine.finish_session(session=s["session"], now=eve + 360)
    assert engine.overview(now=eve + 400)["today"]["due"] == 0
    assert engine.overview(now=eve + 400)["today"]["next_days"] == 1        # QA P2F-2: the held ones come tomorrow
    assert not engine.build_session(CERT, now=eve + 500).get("exercises")                # no eleventh review that day
    # the ones held back keep their dates, and are asked again once the exam is past
    assert sum(1 for i in dates if st["cards"][i]["due"] == dates[i]) == 40 - pace.LIGHT_REVIEWS
    # the exam day is light too, with its own ten
    assert engine.overview(now=T0 + 5 * DAY)["today"]["light"][0]["today"] is True
    s = engine.build_session(CERT, now=T0 + 5 * DAY)
    assert s["reviews"] == pace.LIGHT_REVIEWS
    for e in s["exercises"]:
        engine.answer(e["item"], e["mode"], _truth(e), session=s["session"], now=T0 + 5 * DAY + 60)
    engine.finish_session(session=s["session"], now=T0 + 5 * DAY + 120)
    ov = engine.overview(now=T0 + 5 * DAY + 180)
    assert ov["today"]["due"] == 0 and ov["today"]["next_days"] == 1           # the rest: the day after the exam
    assert engine.overview(now=T0 + 6 * DAY)["today"]["due"] == 40 - 2 * pace.LIGHT_REVIEWS
    s = engine.build_session(CERT, now=T0 + 6 * DAY)
    assert s["reviews"] == st["settings"]["session_size"] and engine.overview(now=T0 + 6 * DAY)["today"]["light"] == []
    # after the exam the course is as it was
    assert engine._quota(st, T0 + 6 * DAY, CERT) == st["settings"]["new_per_day"]
    # a new date: the final week is chosen again when it comes
    pace.set_pace(CERT, {"exam": "2027-01-19"}, T0)
    assert "final" not in st["pace"][CERT]


def test_weak_domain_practice_is_practice_of_the_weakest_domain():
    engine.enroll(CERT)
    st = state.get()
    pack = packs.get(CERT)
    weakest = str(pack["exam"]["domains"][-1]["id"])
    unit_of = {u["id"]: u for u in pack["units"]}
    for u in pack["units"]:
        for it in u["items"][:6]:
            if it["type"] in engine.TEST_TYPES:
                st["cards"][it["id"]] = fsrs.review(fsrs.new_card(), 3, T0 - (60 if u["domain"] == weakest else 1) * DAY)
    assert pace.weak_domains(st, pack, T0)[0] == weakest
    before = copy.deepcopy(st["cards"])
    s = client.post("/api/session", json={"course": CERT, "kind": "weak"}).json()
    assert s["ok"] and s["practice"] and s["exercises"]
    assert {engine.item_domain(packs.item_index()[e["item"]], unit_of[e["unit"]]) for e in s["exercises"]} <= set(pace.weak_domains(st, pack, T0)[:pace.WEAK_DOMAINS])
    e = s["exercises"][0]
    engine.answer(e["item"], e["mode"], "nope", session=s["session"], now=T0)
    assert st["cards"] == before                                               # practice: nothing scheduled
    assert pace.weak_practice("spanish-a1")["ok"] is False


# ---------------------------------------------------------------- old saves
def test_a_save_from_before_loads_unchanged():
    raw = {"cards": {}, "settings": {"new_per_day": 6, "courses": [CERT]},
           "tests": [{"id": "abc", "course": CERT, "ts": T0, "pct": 70, "passed": False, "right": 7, "total": 10,
                      "domains": [{"id": "1", "title": "General", "right": 2, "total": 3}]}]}
    st = state.sanitize(raw)
    assert st["pace"] == {} and "qs" not in st["tests"][0] and st["tests"][0]["pct"] == 70
    assert pace.per_day(st, "2027-01-15", CERT) == 6
    junk = state.sanitize({**raw, "pace": {CERT: {"per_day": "9", "exam": "2027-02-30", "final": True},
                                           "x" * 80: {"per_day": 3}, "ok": {"per_day": 50, "exam": "2027-02-01", "final": 1}}})
    assert junk["pace"] == {"ok": {"per_day": 40, "exam": "2027-02-01"}}


def test_with_no_exam_plan_every_count_and_session_is_as_before(monkeypatch):
    """The light day's rule (pace.light, applied in engine._due_cards and engine.course_stats) changes nothing
    without an exam plan: a seeded fortnight of sessions, overviews and course lines is the same, byte for byte,
    as with the rule taken out."""
    import hashlib
    import random

    def run(neutral: bool) -> str:
        state.reset_for_tests()
        if neutral:
            monkeypatch.setattr(pace, "light", lambda st, due, today: due)
            monkeypatch.setattr(pace, "light_left", lambda st, key, today: None)
            monkeypatch.setattr(pace, "light_view", lambda st, today: [])
        for c in (CERT, "spanish"):
            engine.enroll(c)
        rnd, log = random.Random(7), []
        for day in range(14):
            now = T0 + day * DAY
            ov = engine.overview(now=now)
            log.append((ov["today"], [(c["id"], c["due"], c["new_left"], c["seen"]) for c in ov["courses"]]))
            s = engine.build_session(now=now)
            log.append([(e["item"], e["mode"]) for e in s.get("exercises", [])])
            for k, e in enumerate(s.get("exercises", [])):
                if e["mode"] in ("intro", "pic_drag", "listening"):
                    continue
                r = engine.answer(e["item"], e["mode"], _truth(e) if rnd.random() < 0.8 else "nope",
                                  session=s["session"], now=now + k)
                log.append(r.get("next_days"))
            log.append(engine.finish_session(session=s["session"], now=now + 3000).get("due_left"))
        monkeypatch.undo()
        return hashlib.sha256(json.dumps([log, state.get()["cards"]], sort_keys=True, default=str).encode()).hexdigest()

    assert run(False) == run(True)


def test_home_and_the_tests_page_say_the_light_day_as_it_is():
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "nereid" / "static"
    main = (static / "main.js").read_text(encoding="utf-8")
    assert ("exam is ${l.today ? 'today' : 'tomorrow'}: ${num(l.light)} reviews today${l.today ? '' : ` and "
            "${num(l.light)} on the exam day`}, the rest wait until after it." in main)
    assert main.count("${lightNote(t.light)}") == 2
    tests_js = (static / "tests.js").read_text(encoding="utf-8")
    assert "reviews are asked in the whole day" in tests_js and "each session asks at most" not in tests_js


def test_a_language_checkpoints_review_is_headed_with_its_full_name():
    """QA T3: the review said "Spanish" for "Spanish A1 checkpoint test" (CLAUDE.md: named in full)."""
    engine.enroll("spanish")
    st = state.get()
    for it in [it for u in packs.get("spanish-a1")["units"] for it in u["items"]][:25]:
        c = fsrs.review(fsrs.new_card(), fsrs.GOOD, T0 - DAY)
        c["seen"] = c["last"]
        st["cards"][it["id"]] = c
    t = engine.start_test("spanish-a1", now=T0)
    res = engine.submit_test(t["test"], [""] * len(t["questions"]), now=T0 + 60)
    assert mock.review(res["id"])["name"] == "Spanish A1" == engine._checkpoint_name(packs.get("spanish-a1"))
    _, cert = _take()
    assert mock.review(cert["id"])["name"] == str(packs.get(CERT)["title"]).split(" — ")[0]


def test_a_test_not_passed_is_called_that_everywhere():
    """QA T5: the history and the last-result tag said "Failed" where the result and the review say "not passed"."""
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "nereid" / "static"
    for f in static.glob("*.js"):
        assert "'Failed'" not in f.read_text(encoding="utf-8"), f.name
    main = (static / "main.js").read_text(encoding="utf-8")
    assert "${h.passed ? 'Passed' : 'Not passed'}" in main and "${last.passed ? 'Passed' : 'Not passed'}" in main


def test_a_test_left_by_a_reload_is_offered_back_while_it_is_in_time():
    """From the tests hunter's notes: a reload lost a test with no way back, though a forward-only mock's answers
    were on the server. The Tests page now offers to continue it (the same questions, from the next in turn, with
    the time it has left); an ordinary mock is said to have been left unmarked. Nothing here writes."""
    from pathlib import Path
    engine.enroll(CERT)
    t = engine.start_test(CERT, full=True, now=T0, forward=True)
    for i in range(3):
        assert mock.step(t["test"], i, _truth(t["questions"][i]), 5)["ok"]
    later = T0 + 600
    before = json.dumps(state.get(), sort_keys=True)
    left = engine.test_info(CERT, now=later)["left"]
    assert [(x["test"], x["forward"], x["answered"], x["total"]) for x in left] == [(t["test"], True, 3, len(t["questions"]))]
    assert left[0]["secs_left"] == t["minutes"] * 60 - 600
    r = engine.resume_test(t["test"], now=later)
    assert r["ok"] and r["from"] == 3 and r["forward"] and r["name"] == t["name"] and r["secs_left"] == left[0]["secs_left"]
    assert [(q["item"], q["mode"], q.get("choices"), q.get("steps")) for q in r["questions"]] == \
        [(q["item"], q["mode"], q.get("choices"), q.get("steps")) for q in t["questions"]]
    assert json.dumps(state.get(), sort_keys=True) == before
    assert client.post("/api/test/resume", json={"test": "nothere"}).json()["ok"] is False
    # it goes on from there and is marked on every answer given, before and after the reload
    for i in range(3, 5):
        assert mock.step(t["test"], i, _truth(t["questions"][i]), 5)["ok"]
    res = engine.submit_test(t["test"], [], now=later + 60)
    plain_qs = sum(1 for q in t["questions"][:5] if q["mode"] not in engine.HANDS_TYPES)    # (_truth leaves a hands-on blank)
    assert res["ok"] and res["right"] == plain_qs
    assert engine.test_info(CERT, now=later + 60)["left"] == []
    # out of time, it is not offered; an ordinary mock is said, never continued
    t2 = engine.start_test(CERT, full=True, now=T0, forward=True)
    assert engine.test_info(CERT, now=T0 + t2["minutes"] * 60 + 1)["left"] == []
    assert engine.resume_test(t2["test"], now=T0 + t2["minutes"] * 60 + 1)["ok"] is False
    plain = engine.start_test(CERT, now=later)
    row = engine.test_info(CERT, now=later + 5)["left"][0]
    assert row["test"] == plain["test"] and row["forward"] is False
    assert engine.resume_test(plain["test"], now=later + 5)["ok"] is False
    main = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "main.js").read_text(encoding="utf-8")
    assert "Continue the test you left" in main and "It was not marked, and nothing was recorded." in main
