"""Unit recall from a blank page (recall.py) and contrast sets (contrast.py).

What is held here: every authored contrast set validates, its members exist and are of one course, and the
validator refuses what would teach an error; contrast practice asks only members met (never one set aside or one due
today and not yet reviewed), its wrong options are the other members, and it writes nothing but what it declares
(the session record, and a waiting mistake put right one step by a right answer, as every practice answer does);
scheduled sessions are untouched. A recall stores only the day and the count ticked, never the text; bringing
forward moves only the due date of met, not-set-aside cards not already due, and nothing while the date reads wrong;
the early review that follows is an ordinary FSRS review from the real gap. Old saves load unchanged."""
import copy
import json
import textwrap
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import clock, contrast, engine, fsrs, games, packs, recall, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600
DAY = 86400.0
client = TestClient(app)
OLD = Path(__file__).parent / "data" / "old_save_with_colony.json"

CERT = textwrap.dedent("""
    id: tcert
    title: Test Cert
    kind: cert
    blurb: A tiny cert.
    exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80,
           domains: [{id: '1', title: One, weight: 100}]}
    units:
      - id: tc-1
        title: Controls
        goal: I can tell the controls apart.
        domain: '1'
        notes: |
          ## Control functions
          A **preventive** control stops; a **detective** one notices. **Compensating controls** stand in.
        items:
          - {id: tc-1-prev, type: concept, term: Preventive control, def: Stops an event before it happens.}
          - {id: tc-1-det, type: concept, term: Detective control, def: Notices an event without stopping it.}
          - {id: tc-1-cor, type: concept, term: Corrective control, def: Repairs damage after an event.}
          - {id: tc-1-det2, type: concept, term: Deterrent control, def: Discourages the attempt.}
          - {id: tc-1-q1, type: mcq, q: Which stops an event?, choices: [Preventive, Detective, Corrective, None], answer: 0, why: It stops it.}
""")
LANG = textwrap.dedent("""
    id: tlang-a1
    title: Testish A1
    kind: language
    language: Testish
    lang: fr-FR
    blurb: A tiny language.
    units:
      - id: tl-1
        title: One
        goal: I can say where.
        notes: Notes.
        items:
          - {id: tl-1-a, type: cloze, text: "Il ___ médecin.", answer: est, l1: He is a doctor.}
          - {id: tl-1-b, type: cloze, text: "Il ___ à Paris.", answer: reste, l1: He stays in Paris.}
          - {id: tl-1-c, type: vocab, l2: bonjour, l1: hello}
          - {id: tl-1-d, type: vocab, l2: salut, l1: hi, alt: [bonjour]}
""")
SETS = textwrap.dedent("""
    course: tcert
    sets:
      - id: tc-cs-functions
        title: Preventive, detective, corrective
        apart: Stops it, notices it, or repairs after it.
        items: [tc-1-prev, tc-1-det, tc-1-cor]
""")


@pytest.fixture()
def small(tmp_path, monkeypatch):
    (tmp_path / "cert.yaml").write_text(CERT, encoding="utf-8")
    (tmp_path / "lang.yaml").write_text(LANG, encoding="utf-8")
    (tmp_path / "contrast").mkdir()
    (tmp_path / "contrast" / "tcert.yaml").write_text(SETS, encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield tmp_path
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


def _card(s: float, *, due: float, last: float, reps: int = 4) -> dict:
    return {"s": s, "d": 5.0, "due": due, "last": last, "reps": reps, "lapses": 0, "seen": last - 30 * DAY, "ok": reps}


def _meet(*ids, due=T0 + 10 * DAY, last=T0 - 5 * DAY):
    st = state.get()
    for i in ids:
        st["cards"][i] = _card(15.0, due=due, last=last)
    return st


# ------------------------------------------------------------------ the authored sets
def test_every_authored_set_validates_and_names_items_of_one_course():
    packs.load_all(force=True)
    assert contrast.problems() == []
    sets = contrast.sets()
    index = packs.item_index()
    per: dict[str, int] = {}
    for s in sets.values():
        assert contrast.MIN <= len(s["items"]) <= contrast.MAX
        its = [index[i] for i in s["items"]]
        assert len({contrast._course_of(it) for it in its}) == 1 and contrast._course_of(its[0]) == s["course"]
        assert len({contrast.FORMS[it["type"]] for it in its}) == 1
        assert s["title"] and s["apart"] and len(s["apart"]) <= contrast.APART_MAX
        per[s["course"]] = per.get(s["course"], 0) + 1
    for c in ("security-plus", "network-plus", "isc2-cc", "a-plus-core1", "a-plus-core2", "cysa-plus", "ccna", "cissp"):
        assert per.get(c, 0) >= 12, c
    for t in ("french", "spanish", "mandarin", "japanese", "korean"):
        assert per.get(t, 0) >= 8, t


def test_the_validator_refuses_what_would_teach_an_error(small):
    bad = textwrap.dedent("""
        course: tcert
        sets:
          - {id: x-one, title: One, apart: x, items: [tc-1-prev]}
          - {id: x-ghost, title: Ghost, apart: x, items: [tc-1-prev, tc-1-nope]}
          - {id: x-mixed, title: Mixed, apart: x, items: [tc-1-prev, tl-1-a]}
          - {id: x-mcq, title: Mcq, apart: x, items: [tc-1-prev, tc-1-q1]}
          - {id: X bad id, title: Bad, apart: x, items: [tc-1-prev, tc-1-det]}
          - {id: x-noline, title: No line, apart: "", items: [tc-1-prev, tc-1-det]}
    """)
    (small / "contrast" / "bad.yaml").write_text(bad, encoding="utf-8")
    (small / "contrast" / "lang.yaml").write_text(textwrap.dedent("""
        course: testish
        sets:
          - {id: x-alt, title: Alt, apart: x, items: [tl-1-c, tl-1-d]}
    """), encoding="utf-8")
    packs.load_all(force=True)
    errs = "\n".join(contrast.problems())
    for sid, why in (("x-one", "2 to 5"), ("x-ghost", "no item"), ("x-mixed", "belongs to"), ("x-mcq", "cannot be asked"),
                     ("X bad id", "id must be"), ("x-noline", "apart")):
        assert sid in errs and why in errs, sid
    assert "course 'testish'" in errs                         # (a test pack without a track has no track id)
    assert set(contrast.sets()) == {"tc-cs-functions"}        # a bad set is left out, the good one stays


def test_an_answer_another_member_accepts_is_refused(small, monkeypatch):
    track = {"id": "testish", "stages": ["tlang-a1"], "addons": []}
    monkeypatch.setattr(packs, "track_of", lambda pid: (track, "stage") if pid == "tlang-a1" else (None, ""))
    monkeypatch.setattr(packs, "tracks", lambda: {"testish": track})
    (small / "contrast" / "lang.yaml").write_text(textwrap.dedent("""
        course: testish
        sets:
          - {id: x-alt, title: Alt, apart: x, items: [tl-1-c, tl-1-d]}
          - {id: x-gap, title: Gap, apart: x, items: [tl-1-a, tl-1-b]}
    """), encoding="utf-8")
    packs.load_all(force=True)
    contrast._cache = None
    errs = "\n".join(contrast.problems())
    assert "tl-1-d: tl-1-c's answer is also accepted for it" in errs      # salut accepts bonjour: not a wrong option
    assert "x-gap" not in errs and "x-gap" in contrast.sets()


# ------------------------------------------------------------------ contrast practice
def test_practice_asks_only_met_members_with_the_other_members_as_options(small):
    _meet("tc-1-prev", "tc-1-det")                           # tc-1-cor never met
    s = contrast.session("tcert", now=T0)
    assert s["ok"] and s["practice"]
    asked = [e for e in s["exercises"] if e["mode"] != "intro"]
    assert {e["item"] for e in asked} == {"tc-1-prev", "tc-1-det"}
    for e in asked:
        assert e["mode"] == "choose_term" and sorted(e["choices"]) == ["Detective control", "Preventive control"]
    card = s["exercises"][-1]
    assert card["mode"] == "intro" and card["card"]["type"] == "contrast" and card["card"]["more"] == 1
    assert card["card"]["apart"] == ""                        # the line names the member not met: it waits
    _meet("tc-1-cor")
    full = contrast.session("tcert", now=T0)["exercises"][-1]["card"]
    assert full["more"] == 0 and full["apart"] == "Stops it, notices it, or repairs after it."
    assert state.get()["sessions"][s["session"]]["practice"] is True


def test_never_a_card_set_aside_or_due_today_and_not_yet_reviewed(small):
    st = _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    st["aside"]["tc-1-cor"] = {"ts": T0, "note": ""}
    st["cards"]["tc-1-det"]["due"] = T0 - 3600                # due today, not reviewed today
    s = contrast.session("tcert", now=T0)
    assert not s["ok"] and "two" in s["error"]               # one member left: no set to practise
    st["cards"]["tc-1-det"]["last"] = T0 - 600                # reviewed today: may be played
    s = contrast.session("tcert", "tc-cs-functions", now=T0)
    assert {e["item"] for e in s["exercises"] if e["mode"] != "intro"} == {"tc-1-prev", "tc-1-det"}
    assert all("Corrective control" not in e.get("choices", []) for e in s["exercises"])


def test_practice_writes_only_what_it_declares(small):
    st = _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    st["mistakes"]["tc-1-prev"] = {"n": 2, "ts": T0 - DAY, "given": "x"}
    st["games"] = games.sanitize({"confusions": {"tc-1-prev": {"tc-1-det": 2}}})
    before = copy.deepcopy(st)
    s = contrast.session("tcert", now=T0)
    for e in s["exercises"]:
        if e["mode"] == "intro":
            continue
        it = packs.item_index()[e["item"]]
        given = it["term"] if e["item"] == "tc-1-prev" else "Corrective control" if e["item"] == "tc-1-det" else it["term"]
        assert engine.answer(e["item"], e["mode"], given, session=s["session"], now=T0)["ok"]
    engine.finish_session(session=s["session"], now=T0)
    after = state.get()
    for k in before:
        if k in ("sessions", "mistakes", "days"):
            continue
        assert after[k] == before[k], k                      # cards, games, aside, streak, tally, recall ... untouched
    assert after["mistakes"]["tc-1-prev"]["n"] == 1          # a right answer puts a waiting mistake right one step
    assert "tc-1-det" not in after["mistakes"]               # a miss here is not logged
    assert set(after["days"]) <= {engine.day_of(after, T0)} and after["days"][engine.day_of(after, T0)]["answers"] == 0


def test_a_set_with_your_own_mix_up_comes_first(small):
    st = _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    assert contrast._mixed(st) == set()
    st["games"] = games.sanitize({"confusions": {"tc-1-det": {"tc-1-cor": 1}}})
    assert contrast._mixed(st) == {"tc-1-det", "tc-1-cor"}


def test_scheduled_sessions_are_left_as_they_were(small):
    """The sets change nothing a scheduled session issues: the same state gives the same session without them."""
    engine.enroll("tcert")
    with_sets = engine.build_session("tcert", now=T0)
    state.reset_for_tests()
    (small / "contrast" / "tcert.yaml").unlink()
    packs.load_all(force=True)
    engine.enroll("tcert")
    without = engine.build_session("tcert", now=T0)
    assert [(e["item"], e["mode"]) for e in with_sets["exercises"]] == [(e["item"], e["mode"]) for e in without["exercises"]]


def test_unit_lines_and_the_switch(small):
    lines = contrast.unit_lines("tcert", "tc-1")
    assert lines["course"] == "tcert"
    assert lines["items"]["tc-1-prev"][0]["with"] == ["Detective control", "Corrective control"]
    assert lines["items"]["tc-1-prev"][0]["ready"] is False         # nothing met: no "Compare them" link
    assert "tc-1-det2" not in lines["items"]
    assert client.get("/api/contrast/unit?course=tcert&unit=tc-1").json()["items"]
    assert client.put("/api/recall/switches", json={"contrast": False}).json()["on"] == {"recall": True, "contrast": False}
    assert client.get("/api/contrast/unit?course=tcert&unit=tc-1").json() == {"ok": True, "items": {}, "off": True}
    assert recall.view()["contrast"] == {}
    client.put("/api/recall/switches", json={"contrast": True})
    _meet("tc-1-prev", "tc-1-det")
    assert recall.view()["contrast"] == {"tcert": 1}
    r = client.post("/api/contrast/session", json={"course": "tcert", "set": "tc-cs-functions"}).json()
    assert r["ok"] and r["kind"] == "contrast"


# ------------------------------------------------------------------ recall from a blank page
def test_recall_is_offered_once_most_of_the_unit_is_met(small):
    assert not recall.status("tcert", "tc-1", now=T0)["offer"]
    _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    assert not recall.status("tcert", "tc-1", now=T0)["offer"]           # 3 of 5: under the share
    _meet("tc-1-det2")
    st = recall.status("tcert", "tc-1", now=T0)
    assert st["offer"] and st["need"] == 80 and st["last"] is None
    state.get()["aside"]["tc-1-q1"] = {"ts": T0, "note": ""}           # a card set aside is not counted against it
    assert recall.status("tcert", "tc-1", now=T0)["total"] == 4


def test_the_key_points_are_the_cards_met_and_the_notes(small):
    _meet("tc-1-prev", "tc-1-det", "tc-1-cor", "tc-1-q1")
    p = recall.points("tcert", "tc-1", now=T0)
    items = [x for x in p["points"] if x["item"]]
    notes = [x["a"] for x in p["points"] if not x["item"]]
    assert [x["item"] for x in items] == ["tc-1-prev", "tc-1-det", "tc-1-cor"]   # met concepts; never the question
    assert items[0]["b"] == "Stops an event before it happens."
    assert "Control functions" in notes and "Compensating controls" in notes
    assert "preventive" not in [n.lower() for n in notes]                   # a bold term that is a concept's term


def test_a_long_unit_is_sampled_and_says_so(small, monkeypatch):
    monkeypatch.setattr(recall, "POINTS_MAX", 4)
    _meet("tc-1-prev", "tc-1-det", "tc-1-cor", "tc-1-det2")
    p = recall.points("tcert", "tc-1", now=T0)
    assert len(p["points"]) == 4 and p["total"] == 6          # 4 cards met + 2 points of the notes


def test_marking_keeps_only_the_day_and_the_count(small):
    _meet("tc-1-prev", "tc-1-det", "tc-1-cor", "tc-1-det2")
    r = client.post("/api/recall/mark", json={"course": "tcert", "unit": "tc-1", "shown": ["tc-1-prev", "tc-1-det", "tc-1-cor", "ghost"],
                                               "had": ["tc-1-prev", "ghost"]}).json()
    assert r == {"ok": True, "had": 1, "of": 3}
    rec = state.get()["recall"]["units"]["tcert/tc-1"]
    assert set(rec) == {"ts", "had", "of"} and rec["had"] == 1 and rec["of"] == 3
    last = recall.status("tcert", "tc-1", now=rec["ts"] + 12 * DAY)["last"]
    assert last == {"days": 12, "had": 1, "of": 3}


def after_q1(before) -> bool:
    return state.get()["cards"]["tc-1-q1"] == before["tc-1-q1"]          # a question item never comes forward


def test_bring_forward_moves_only_the_due_date_of_met_cards_not_set_aside(small):
    st = _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    st["cards"]["tc-1-cor"]["due"] = T0 - 3600               # already due today: stays
    st["aside"]["tc-1-det"] = {"ts": T0, "note": ""}          # set aside: not touched
    st["cards"]["tc-1-q1"] = _card(15.0, due=T0 + 10 * DAY, last=T0 - 5 * DAY)      # a question: not a key point
    before = copy.deepcopy(st["cards"])
    assert recall.forward("tcert", "tc-1", ["tc-1-prev"], now=T0)["ok"] is False      # a course not being studied
    assert state.get()["cards"] == before
    engine.enroll("tcert")
    res = recall.forward("tcert", "tc-1", ["tc-1-prev", "tc-1-det", "tc-1-cor", "tc-1-det2", "tc-1-q1", "tl-1-a"], now=T0)
    assert res == {"ok": True, "moved": 1, "kept": 0, "held": False}
    assert after_q1(before)
    after = state.get()["cards"]
    assert after["tc-1-prev"]["due"] == T0
    assert {k: v for k, v in after["tc-1-prev"].items() if k != "due"} == {k: v for k, v in before["tc-1-prev"].items() if k != "due"}
    assert after["tc-1-det"] == before["tc-1-det"] and after["tc-1-cor"] == before["tc-1-cor"]
    assert "tc-1-det2" not in after                           # never met: never introduced
    assert recall.forward("tcert", "tc-1", ["tc-1-prev"], now=T0 + 60)["moved"] == 0      # a second press: nothing new
    # the card is in today's reviews, and its early review is an ordinary one, from the real gap since the last
    s = engine.build_session("tcert", now=T0 + 60)
    assert "tc-1-prev" in engine.issued_items(s["exercises"])
    ex = next(e for e in s["exercises"] if e["item"] == "tc-1-prev" and e["mode"] != "intro")
    res = engine.answer("tc-1-prev", ex["mode"], engine._truth(packs.item_index()["tc-1-prev"], ex["mode"]),
                        session=s["session"], now=T0 + 60)
    want = fsrs.review(before["tc-1-prev"], fsrs.GOOD, T0 + 60, 0.9, elapsed_days=5)
    assert res["correct"] and abs(state.get()["cards"]["tc-1-prev"]["s"] - want["s"]) < 1e-9


def test_nothing_is_moved_while_the_date_reads_wrong(small, monkeypatch):
    monkeypatch.setattr(clock, "ENABLED", True)
    st = _meet("tc-1-prev")
    st["clock"]["newest"] = T0 + 40 * DAY                    # answers were scheduled at a later date than now
    before = copy.deepcopy(st["cards"])
    assert recall.forward("tcert", "tc-1", ["tc-1-prev"], now=T0) == {"ok": True, "moved": 0, "kept": 0, "held": True}
    assert state.get()["cards"] == before
    assert recall.points("tcert", "tc-1", now=T0)["held"]


def test_routes_refuse_an_unknown_unit(small):
    assert client.get("/api/recall/unit?course=tcert&unit=nope").status_code == 404
    assert client.post("/api/recall/forward", json={"course": "nope", "unit": "x", "items": []}).status_code == 404


# ------------------------------------------------------------------ the record in the save
def test_the_record_is_sanitised_and_bounded():
    raw = {"units": {**{f"p/{i}": {"ts": i, "had": 0, "of": 1} for i in range(recall.CAP + 10)},     # the oldest go first
                     "a/b": {"ts": 5, "had": 99, "of": 10}, "noslash": {"ts": 1, "had": 1, "of": 1}, "c/d": {"of": 0}, "e/f": "x"},
           "off": ["contrast", "nonsense", 3]}
    out = recall.sanitize(raw)
    assert out["units"]["a/b"] == {"ts": 5.0, "of": 10, "had": 10}
    assert "noslash" not in out["units"] and "c/d" not in out["units"] and "e/f" not in out["units"]
    assert len(out["units"]) <= recall.CAP and "p/0" not in out["units"] and out["off"] == ["contrast"]
    assert recall.sanitize("junk") == recall.blank() and recall.sanitize(None) == recall.blank()


def test_an_old_save_loads_unchanged_with_an_empty_record():
    old = json.loads(OLD.read_text(encoding="utf-8"))
    assert "recall" not in old
    st = state.sanitize(copy.deepcopy(old))
    assert st["recall"] == recall.blank()
    again = state.sanitize(json.loads(json.dumps(st)))
    assert again == {**st, "created": again["created"]}       # a round trip changes nothing
    blob = {**old, "recall": {"units": "not a mapping", "off": "x"}}
    assert state.sanitize(blob)["recall"] == recall.blank()
    assert {k: v for k, v in state.sanitize(blob).items() if k != "recall"} == {k: v for k, v in st.items() if k != "recall"} | \
        {"created": state.sanitize(blob)["created"]}


# ------------------------------------------------------------------ found in review
def test_bring_forward_never_makes_a_large_backlog(small, monkeypatch):
    """One press brings at most the unit's points forward, and never past the line of a large backlog
    (engine.big_backlog), which would hold every course's new items back."""
    engine.enroll("tcert")
    _meet("tc-1-prev", "tc-1-det", "tc-1-cor")
    monkeypatch.setattr(engine, "BACKLOG_SESSIONS", 0.1)          # the line: 0.1 x 20 = 2 reviews for one course
    res = recall.forward("tcert", "tc-1", ["tc-1-prev", "tc-1-det", "tc-1-cor"], now=T0)
    assert res == {"ok": True, "moved": 2, "kept": 1, "held": False}
    assert engine.big_backlog(state.get(), T0) is None
    assert sum(1 for c in state.get()["cards"].values() if c["due"] == T0) == 2


def test_unit_lines_name_only_what_the_page_shows_or_was_met(small):
    sets = textwrap.dedent("""
        course: tcert
        sets:
          - id: tc-cs-other
            title: Across units
            apart: One stops, one stands in.
            items: [tc-1-prev, tc-2-comp]
    """)
    more = ("  - id: tc-2\n    title: More\n    goal: I can.\n    domain: '1'\n    notes: n\n    items:\n"
            "      - {id: tc-2-comp, type: concept, term: Compensating control, def: Stands in for a control that cannot be used.}\n"
            "      - {id: tc-2-a, type: concept, term: Alpha, def: First letter.}\n"
            "      - {id: tc-2-b, type: concept, term: Beta, def: Second letter.}\n"
            "      - {id: tc-2-c, type: concept, term: Gamma, def: Third letter.}\n")
    (small / "cert.yaml").write_text(CERT + more, encoding="utf-8")
    (small / "contrast" / "tcert.yaml").write_text(sets, encoding="utf-8")
    packs.load_all(force=True)
    assert contrast.problems() == []
    assert contrast.unit_lines("tcert", "tc-1", now=T0)["items"] == {}         # the other member is not met: unnamed
    _meet("tc-2-comp")
    line = contrast.unit_lines("tcert", "tc-1", now=T0)["items"]["tc-1-prev"][0]
    assert line["with"] == ["Compensating control"] and line["ready"] is False   # one member met: no link
    _meet("tc-1-prev")
    assert contrast.unit_lines("tcert", "tc-1", now=T0)["items"]["tc-1-prev"][0]["ready"] is True


def test_the_sets_are_not_read_again_when_my_words_change(small):
    first = contrast.sets()
    packs._index = None                       # what a saved word does (packs._refresh_personal): a new item index
    packs.item_index()
    assert contrast.sets() is first           # the course files are the same: the sets are not read and checked again
    packs.load_all(force=True)                # the course files read again: so are the sets
    assert contrast.sets() is not first and contrast.sets() == first


def test_a_set_the_checks_cannot_read_is_skipped_not_a_crash(small, monkeypatch):
    def boom(it, other):
        raise KeyError("x")
    monkeypatch.setattr(contrast, "_wrong_ok", boom)
    packs.load_all(force=True)
    assert contrast.sets() == {} and "could not be checked" in "\n".join(contrast.problems())
    _meet("tc-1-prev", "tc-1-det")
    assert recall.view()["contrast"] == {}


def test_every_shipped_set_has_one_right_option_per_question_by_the_grader():
    """Every question of every shipped set, as practice builds it, graded by engine.check: exactly one option right."""
    packs.load_all(force=True)
    state.reset_for_tests()
    st = state.get()
    index = packs.item_index()
    for s in contrast.sets().values():
        for i in s["items"]:
            st["cards"][i] = _card(15.0, due=T0 + 10 * DAY, last=T0 - 5 * DAY)
    for s in contrast.sets().values():
        r = contrast.session("", s["id"], now=T0)
        assert r["ok"], s["id"]
        for ex in r["exercises"]:
            if ex["mode"] == "intro":
                continue
            right = [c for c in ex["choices"] if engine.check(index[ex["item"]], ex["mode"], c)["correct"]]
            assert len(right) == 1, (s["id"], ex["item"], ex["choices"])
    state.reset_for_tests()


def test_undo_in_a_contrast_run_puts_the_practice_answer_back(small):
    st = _meet("tc-1-prev", "tc-1-det")
    st["mistakes"]["tc-1-prev"] = {"n": 2, "ts": T0 - DAY, "given": "x"}
    cards = copy.deepcopy(st["cards"])
    s = client.post("/api/contrast/session", json={"course": "tcert"}).json()
    ex = next(e for e in s["exercises"] if e["item"] == "tc-1-prev")
    r = client.post("/api/answer", json={"item": "tc-1-prev", "mode": ex["mode"], "answer": "Preventive control",
                                         "session": s["session"]}).json()
    assert r["correct"] and state.get()["mistakes"]["tc-1-prev"]["n"] == 1
    assert client.post("/api/undo", json={"session": s["session"]}).json()["ok"]
    assert state.get()["mistakes"]["tc-1-prev"]["n"] == 2 and state.get()["cards"] == cards


def test_a_hint_naming_the_answers_class_is_taken_off_in_a_set():
    assert contrast._HINT.sub("", "I read a book. (object particle)").strip() == "I read a book."
    assert contrast._HINT.sub("", "Do you know where it is? (formal)") == "Do you know where it is? (formal)"
    packs.load_all(force=True)
    state.reset_for_tests()
    st = state.get()
    s = next(x for x in contrast.sets().values() if x["id"] == "ko-cs-eul-reul")
    for i in s["items"]:
        st["cards"][i] = _card(15.0, due=T0 + 10 * DAY, last=T0 - 5 * DAY)
    exs = [e for e in contrast.session("", s["id"], now=T0)["exercises"] if e["mode"] != "intro"]
    assert exs and all("particle" not in e.get("sub", "") for e in exs)
    state.reset_for_tests()


def test_look_alike_characters_are_drawn_large():
    packs.load_all(force=True)
    it = next(i for i in packs.item_index().values() if i["type"] == "glyph")
    assert contrast._side(it)["glyph"] is True
    css = (Path(__file__).parent.parent / "nereid" / "static" / "main.css").read_text(encoding="utf-8")
    assert '.opts[data-contrast="glyph"] .opt span' in css and ".cs-a.cs-glyph" in css


def test_a_recall_in_a_course_not_studied_says_so_and_offers_nothing_to_bring_forward(small):
    """QA N5: the page said the unticked points' cards were already due or reviewed today, which was false: the
    course is not being studied. The points say studied=False (none forwardable) and the page says why."""
    _meet("tc-1-prev", "tc-1-det")
    p = recall.points("tcert", "tc-1", now=T0)
    assert p["studied"] is False and not any(x.get("forward") for x in p["points"])
    engine.enroll("tcert")
    p = recall.points("tcert", "tc-1", now=T0)
    assert p["studied"] is True and any(x.get("forward") for x in p["points"])
    js = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "recall.js").read_text(encoding="utf-8")
    i, j = js.index("if (p.studied === false)"), js.index("if (!can.length)")
    assert i < j and "You are not studying this course now, so none of its cards is brought forward" in js


def test_every_option_with_a_key_can_be_picked_by_it():
    """QA FORM-1: a five-member contrast set showed the key 5, and only 1-4 were read. Options are read by their
    number up to nine (a set has at most contrast.MAX members, a choice question four)."""
    static = Path(__file__).resolve().parent.parent / "nereid" / "static"
    assert contrast.MAX <= 9
    for name in ("main.js", "listening.js", "prompts.js"):
        js = (static / name).read_text(encoding="utf-8")
        assert "[1-4]" not in js, name
    assert (static / "main.js").read_text(encoding="utf-8").count("/^[1-9]$/.test(e.key)") >= 3
