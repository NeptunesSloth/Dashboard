"""Hands-on questions (hands.py): the table, lines, match and cli item types of the certificate courses.

Held here: what the validator refuses, how each type is graded (every part, all-or-nothing), that the page is never
given an answer, that they are studied like an mcq (first answer only is scheduled), that a mock opens with them (3-5
in a full mock, one in a quick test) and a test's review marks their parts, that placement never asks one, that the
Play page never plays one, and that the hands-on items that ship are sound."""
import copy
import textwrap

import pytest
from fastapi.testclient import TestClient

from nereid import engine, games, hands, packs, state
from nereid.app import app

T0 = 1_800_000_000.0
DAY = 86400.0
client = TestClient(app)

HANDS_UNIT = textwrap.dedent("""
  - id: c-h
    title: Hands-on practice
    goal: I can do it.
    notes: Notes.
    domain: '1'
    items:
      - id: c-h-table
        type: table
        q: Complete the rules.
        cols: [Rule, Port, Action]
        rows:
          - ["1", {ans: "443", from: ["22", "80", "443"]}, {ans: Allow, from: [Allow, Deny]}]
          - ["2", "Any", {ans: [Deny, Drop], from: [Allow, Deny, Drop]}]
        why: Because.
      - id: c-h-lines
        type: lines
        domain: '2'
        q: Which TWO lines show the attack?
        lines: ["ok one", "bad one", "ok two", "bad two", "ok three"]
        answers: [1, 3]
        pick: 2
        why: Because.
      - id: c-h-match
        type: match
        q: Match them.
        pairs: [[SQL injection, Parameterized queries], [Brute force, Account lockout], [Phishing, DMARC]]
        decoys: [Honeypot]
        why: Because.
      - id: c-h-cli
        type: cli
        q: Configure G0/1.
        prompt: "R1(config)#"
        steps: [[interface GigabitEthernet0/1], [ip address 10.0.0.1 255.255.255.0], [no shutdown]]
        any_order: [[1, 2]]
        why: Because.
""")


def _cert() -> str:
    units = []
    for dom, uid in (("1", "c-1"), ("2", "c-2")):
        items = [f"      - {{id: {uid}-k{i}, type: concept, term: Term {uid}{i}, def: Definition number {uid}{i}.}}" for i in range(5)]
        items += [f"      - {{id: {uid}-q{i}, type: mcq, q: 'Question {uid}{i}?', choices: [right{i}, wrongA{i}, wrongB{i}, wrongC{i}], "
                  f"answer: 0, why: Because {i}.}}" for i in range(16)]
        units.append(f"  - id: {uid}\n    title: Unit {dom}\n    goal: I can.\n    notes: Notes.\n    domain: '{dom}'\n    items:\n" + "\n".join(items))
    return ("id: testcert\ntitle: Test Cert\nkind: cert\nblurb: A tiny cert.\n"
            "exam: {name: Test Cert, code: TC-1, questions: 10, minutes: 10, pass_pct: 80, full: {questions: 20, minutes: 20},\n"
            "       domains: [{id: '1', title: One, weight: 70}, {id: '2', title: Two, weight: 30}]}\n"
            "units:\n" + "\n".join(units) + "\n")


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    (tmp_path / "cert.yaml").write_text(_cert(), encoding="utf-8")
    (tmp_path / "cert_hands.yaml").write_text("part_of: testcert\nunits:" + HANDS_UNIT, encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


def item(iid):
    return packs.item_index()[iid]


def problems(change, iid="c-h-table"):
    """The validator's complaints about the fixture course with one hands-on item changed."""
    import yaml
    base = yaml.safe_load(_cert())
    part = yaml.safe_load("part_of: testcert\nunits:" + HANDS_UNIT)
    it = next(i for i in part["units"][0]["items"] if i["id"] == iid)
    change(it)
    return " / ".join(packs.validate_pack(part, "x.yaml", base))


# ---------------------------------------------------------------- validation
def test_the_fixture_is_sound_and_each_bad_shape_is_refused():
    assert problems(lambda it: None) == ""
    assert "at least one blank" in problems(lambda it: it.update(rows=[["1", "22", "Allow"]]))
    assert "must be among its choices" in problems(lambda it: it["rows"][0][1].update(ans="8080"))
    assert "3 cells, one per column" in problems(lambda it: it["rows"][0].pop())
    assert "YAML reads them as true / false" in problems(lambda it: it["rows"][0][2].update(**{"from": [True, False], "ans": True}))
    assert "two choices are the same" in problems(lambda it: it["rows"][0][1].update(**{"from": ["22", "22", "443"]}))
    assert "every choice is right" in problems(lambda it: it["rows"][0][2].update(ans=["Allow", "Deny"]))
    assert "domain '9' not in exam.domains" in problems(lambda it: it.update(domain="9"))
    assert "has no ['choices']" in problems(lambda it: it.update(choices=[1]))
    assert "needs q" in problems(lambda it: it.pop("why"))
    assert "exhibit is a list" in problems(lambda it: it.update(exhibit="R1# show ip route"))
    assert problems(lambda it: it.update(exhibit=["R1# show ip route", "", "C  10.0.0.0/8"])) == ""
    lines = "c-h-lines"
    assert "pick must say how many" in problems(lambda it: it.update(pick=3), lines)
    assert "different line indexes" in problems(lambda it: it.update(answers=[1, 1]), lines)
    assert "different line indexes" in problems(lambda it: it.update(answers=[1, 9]), lines)
    assert "the task must say how many" in problems(lambda it: it.update(q="Which lines show the attack?"), lines)
    assert "4-30 lines" in problems(lambda it: it.update(lines=["a", "b", "c"]), lines)
    match = "c-h-match"
    assert "a left-hand item is there twice" in problems(lambda it: it["pairs"].append(["Phishing", "Training"]), match)
    assert "a decoy repeats another target" in problems(lambda it: it.update(decoys=["DMARC"]), match)
    assert "3-8 [left, right] pairs" in problems(lambda it: it.update(pairs=it["pairs"][:2]), match)
    assert "pair 0 must be [left, right]" in problems(lambda it: it["pairs"].__setitem__(0, ["only one"]), match)
    c = "c-h-cli"
    assert "needs prompt" in problems(lambda it: it.pop("prompt"), c)
    assert "steps must be 1-20" in problems(lambda it: it.update(steps=[]), c)
    assert "not a command the IOS table knows" in problems(lambda it: it["steps"].append(["no shutdwn"]), c)
    assert "must follow one another" in problems(lambda it: it.update(steps=it["steps"] + [["description x"]], any_order=[[1, 3]]), c)
    assert "shell is one of" in problems(lambda it: it.update(shell="dos"), c)
    assert problems(lambda it: it.update(shell="linux", prompt="admin@web01:~$", steps=[["ip a"], "ping -c 4 10.0.0.1"], any_order=[]), c) == ""
    assert "belong in cert packs" in " ".join(packs.validate_pack({
        "id": "langy", "title": "L", "kind": "language", "blurb": "b", "language": "French", "lang": "fr-FR",
        "units": [{"id": "l-1", "title": "t", "goal": "g", "notes": "n", "items": [copy.deepcopy(item("c-h-match"))] * 4}]}))


# ---------------------------------------------------------------- grading
def test_a_table_is_graded_cell_by_cell_and_right_only_when_every_cell_is():
    it = item("c-h-table")
    assert engine.check(it, "table", ["443", "Allow", "Deny"])["correct"]
    assert engine.check(it, "table", ["443", "Allow", "Drop"])["correct"]                # two values equally right
    r = engine.check(it, "table", ["80", "Allow", "Deny"])
    assert not r["correct"] and [p["ok"] for p in r["parts"]] == [False, True, True]
    assert r["parts"][0] == {"n": 0, "row": 0, "col": 1, "given": "80", "expected": ["443"], "ok": False}
    assert not engine.check(it, "table", ["443", "Allow"])["correct"]                    # a blank left empty
    assert not engine.check(it, "table", "443")["correct"] and not engine.check(it, "mcq", ["443"]).get("correct")
    assert r["expected"] == "Rule 1: Port 443, Action Allow; Rule 2: Action Deny or Drop"
    assert r["expected_list"] == ["443", "Allow", "Deny"] == engine.truth_list(it)


def test_lines_are_graded_as_a_set():
    it = item("c-h-lines")
    assert engine.check(it, "lines", ["3", "1"])["correct"]
    r = engine.check(it, "lines", ["1", "2"])
    assert not r["correct"] and {p["n"]: (p["picked"], p["want"], p["ok"]) for p in r["parts"]} == {
        1: (True, True, True), 2: (True, False, False), 3: (False, True, False)}
    assert not engine.check(it, "lines", ["1", "3", "4"])["correct"] and not engine.check(it, "lines", ["1"])["correct"]
    assert not engine.check(it, "lines", ["1", "3x", "99"])["correct"]
    assert r["expected"] == "Lines 2 and 4" and hands.given_text(it, ["1", "2"]) == "Lines 2 and 3"


def test_a_match_is_graded_pair_by_pair():
    it = item("c-h-match")
    key = ["Parameterized queries", "Account lockout", "DMARC"]
    assert engine.check(it, "match", key)["correct"]
    r = engine.check(it, "match", ["Parameterized queries", "Honeypot", ""])
    assert not r["correct"] and [(p["ok"], p["given"], p["expected"]) for p in r["parts"]] == [
        (True, "Parameterized queries", "Parameterized queries"), (False, "Honeypot", "Account lockout"), (False, "", "DMARC")]
    assert r["expected"] == "SQL injection → Parameterized queries; Brute force → Account lockout; Phishing → DMARC"


def test_a_cli_task_is_graded_step_by_step():
    it = item("c-h-cli")
    assert engine.check(it, "cli", ["int g0/1", "no shut", "ip add 10.0.0.1 255.255.255.0"])["correct"]
    r = engine.check(it, "cli", ["int g0/1", "ip add 10.0.0.1 255.255.255.0"])
    assert not r["correct"] and [p["why"] for p in r["parts"]] == ["", "", "missing"] and len(r["typed"]) == 2


def test_the_page_is_never_given_an_answer():
    p = packs.get("testcert")
    for iid in ("c-h-table", "c-h-lines", "c-h-match", "c-h-cli"):
        it = item(iid)
        ex = engine.build_exercise(it, it["type"], p, 7)
        assert ex["mode"] == it["type"] and ex["hands"] and ex["prompt"] == it["q"]
        blob = repr({k: v for k, v in ex.items() if k not in ("prompt",)})
        assert "ans" not in blob and "answers" not in ex and "pairs" not in ex and "steps" not in ex and "why" not in ex, iid
    ex = engine.build_exercise(item("c-h-table"), "table", p, 7)
    assert ex["rows"][0][1] == {"b": 0, "from": ["22", "80", "443"]} and ex["rows"][1][1] == {"t": "Any"} and ex["blanks"] == 3
    ex = engine.build_exercise(item("c-h-match"), "match", p, 7)
    assert ex["left"] == ["SQL injection", "Brute force", "Phishing"]
    assert sorted(ex["targets"]) == sorted(["Parameterized queries", "Account lockout", "DMARC", "Honeypot"])
    ex = engine.build_exercise(item("c-h-cli"), "cli", p, 7)
    assert ex["term"] == {"prompt": "R1(config)#", "shell": "ios"}
    ex = engine.build_exercise(item("c-h-lines"), "lines", p, 7)
    assert ex["log"] == item("c-h-lines")["lines"] and ex["pick"] == 2 and ex["ask"] == "Choose the two lines"


# ---------------------------------------------------------------- study
def _hands_session(now):
    """Every other item met, so the next session introduces the hands-on unit."""
    engine.enroll("testcert")
    st = state.get()
    for u in packs.get("testcert")["units"]:
        for it in u["items"]:
            if it["type"] not in engine.HANDS_TYPES:
                st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": now + 30 * DAY, "last": now - DAY, "reps": 3, "lapses": 0, "seen": now - 9 * DAY}
    return engine.build_session("testcert", now=now)


def test_studied_like_an_mcq_new_with_no_intro_and_only_the_first_answer_scheduled():
    s = _hands_session(T0)
    exs = [e for e in s["exercises"] if e["unit"] == "c-h"]
    assert {e["item"] for e in exs} == {"c-h-table", "c-h-lines", "c-h-match", "c-h-cli"}
    assert all(e["mode"] == e["type"] and e["new"] for e in exs) and not any(e.get("echo") for e in exs)
    assert s["notes"] and s["notes"][0]["unit"] == "c-h"
    wrong = engine.answer("c-h-lines", "lines", ["0", "1"], session=s["session"], now=T0)
    assert wrong["ok"] and not wrong["correct"] and "next_days" in wrong and wrong["parts"]
    card = dict(state.get()["cards"]["c-h-lines"])
    assert card["reps"] == 1 and card["lapses"] == 0 and card["ok"] == 0
    again = engine.answer("c-h-lines", "lines", ["1", "3"], session=s["session"], now=T0 + 60)
    assert again["correct"] and "next_days" not in again and state.get()["cards"]["c-h-lines"] == card     # a retry moves nothing
    right = engine.answer("c-h-cli", "cli", ["int g0/1", "ip add 10.0.0.1 255.255.255.0", "no shut"], session=s["session"], now=T0)
    assert right["correct"] and right["next_days"] >= 1 and state.get()["cards"]["c-h-cli"]["ok"] == 1
    assert [t["status"] for t in right["typed"]] == ["ok", "ok", "ok"]
    # the mode is the type, and nothing else grades it
    assert not engine.answer("c-h-table", "mcq", ["443"], session=s["session"], now=T0)["ok"]
    # what was got wrong is kept, in words
    m = engine.mistakes()
    assert [(r["item"], r["given"], r["expected"]) for r in m["items"]] == [("c-h-lines", "Lines 1 and 2", "Lines 2 and 4")]
    view = engine._public_item(item("c-h-match"))
    assert view["correct"].startswith("SQL injection → Parameterized queries") and "pairs" not in view


def test_never_in_placement():
    engine.enroll("testcert")
    p = engine.placement_start("testcert", now=T0)
    asked = [q["mode"] for q in p["questions"]]
    r = p
    while not r.get("done"):
        r = engine.placement_answer(p["placement"], [engine.truth_list(item(q["item"])) if q["mode"] in engine.LIST_MODES
                                                     else engine._truth(item(q["item"]), q["mode"]) for q in r["questions"]], now=T0)
        asked += [q["mode"] for q in r.get("questions", [])]
    assert asked and not set(asked) & set(engine.HANDS_TYPES)
    assert r["passed_units"] == 2 and r["units"] == 2                                     # the hands-on unit is skipped: not passed, not counted
    cards = state.get()["cards"]
    assert "c-1-q0" in cards and not any(i in cards for i in ("c-h-table", "c-h-lines", "c-h-match", "c-h-cli"))
    s = engine.build_session("testcert", now=T0)
    assert any(e["unit"] == "c-h" for e in s["exercises"])                                # it is studied as it comes


def test_a_full_mock_opens_with_three_to_five_and_a_quick_test_with_one():
    engine.enroll("testcert")
    info = engine.test_info("testcert", now=T0)
    assert info["hands"] == 4 and info["full"] == {"questions": 20, "minutes": 20}
    for _ in range(12):
        t = engine.start_test("testcert", full=True, now=T0)
        modes = [q["mode"] for q in t["questions"]]
        k = next(i for i, m in enumerate(modes) if m not in engine.HANDS_TYPES)
        assert 3 <= k <= 4 and not set(modes[k:]) & set(engine.HANDS_TYPES) and len(modes) == 20
        unit = {u["id"]: u for u in packs.get("testcert")["units"]}
        doms = [engine.item_domain(item(q["item"]), unit[item(q["item"])["unit"]]) for q in t["questions"]]
        assert doms.count("1") == 14 and doms.count("2") == 6                              # 70 / 30, hands-on included
        engine.abandon_test(t["test"])
    t = engine.start_test("testcert", now=T0)
    assert [q["mode"] in engine.HANDS_TYPES for q in t["questions"]] == [True] + [False] * 9


def test_a_test_counts_a_hands_on_question_as_one_and_its_review_marks_the_parts():
    engine.enroll("testcert")
    t = engine.start_test("testcert", full=True, now=T0)
    answers = []
    for q in t["questions"]:
        key = engine.truth_list(item(q["item"])) if q["mode"] in engine.LIST_MODES else engine._truth(item(q["item"]), q["mode"])
        answers.append(key)
    first = t["questions"][0]
    wrong = list(answers[0])
    wrong[-1] = "zzz"
    answers[0] = wrong
    res = engine.submit_test(t["test"], answers, now=T0 + 60)
    assert res["right"] == 19 and res["total"] == 20
    miss = res["review"][0]
    assert not miss["correct"] and miss["parts"] and not miss["parts"][-1]["ok"] and miss["given"] and miss["expected"]
    assert ("typed" in miss) == (first["mode"] == "cli")
    assert all(r["correct"] for r in res["review"][1:])


def test_never_played():
    s = _hands_session(T0)
    engine.answer("c-h-match", "match", ["Honeypot", "Honeypot", "Honeypot"], session=s["session"], now=T0)
    engine.answer("c-1-q0", "mcq", "wrongA0", now=T0)
    st = state.get()
    assert "c-h-match" in st["mistakes"] and "c-h-match" not in games._g(st)["missed"]
    st["cards"]["c-h-match"]["due"] = T0 + 9 * DAY
    later = T0 + DAY / 2
    menu = {g["id"]: g for g in games.menu(now=later)["games"]}
    rd = games.start("rematch", now=later, seed=1)
    assert rd["ok"] and all(q.get("mode") != "match" for q in rd["questions"]) and menu["rematch"]["available"]
    games._g(st)["missed"]["c-h-match"] = {"ts": later, "given": "", "won": 0.0}               # even if one got into the log
    assert all(m["it"]["id"] != "c-h-match" for m in games._pools(st, later)["missed"])
    assert set(games.NOT_PLAYED) == set(engine.HANDS_TYPES)


# ---------------------------------------------------------------- over HTTP
def test_over_http_the_answer_carries_its_parts_and_the_prompt_follows_the_mode():
    client.post("/api/setup", json={"courses": ["testcert"]})
    st = state.get()
    for u in packs.get("testcert")["units"]:
        for it in u["items"]:
            if it["type"] not in engine.HANDS_TYPES:
                st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": 4e9, "last": 1.7e9, "reps": 3, "lapses": 0, "seen": 1.7e9}
    s = client.post("/api/session", json={"course": "testcert"}).json()
    ex = next(e for e in s["exercises"] if e["mode"] == "table")
    r = client.post("/api/answer", json={"session": s["session"], "item": ex["item"], "mode": "table", "answer": ["443", "Deny", "Deny"]}).json()
    assert r["ok"] and not r["correct"] and [p["ok"] for p in r["parts"]] == [True, False, True] and r["explain"]["why"] == "Because."
    p = client.post("/api/cli/prompt", json={"item": "c-h-cli", "lines": ["int g0/1", "exit", "router ospf 1"]}).json()
    assert p["prompts"] == ["R1(config)#", "R1(config-if)#", "R1(config)#", "R1(config-router)#"]
    assert client.post("/api/cli/prompt", json={"item": "c-h-table", "lines": []}).status_code == 404
    # a long answer (a terminal's lines) is not cut short at twelve
    lines = ["int g0/1"] + ["do show ip int brief"] * 14 + ["ip add 10.0.0.1 255.255.255.0", "no shut"]
    ex = next(e for e in s["exercises"] if e["mode"] == "cli")
    r = client.post("/api/answer", json={"session": s["session"], "item": ex["item"], "mode": "cli", "answer": lines}).json()
    assert r["correct"] and len(r["typed"]) == 17


def test_the_page_module_is_served_offline():
    r = client.get("/hands.js")
    assert r.status_code == 200 and "javascript" in r.headers["content-type"]
    assert "http://" not in r.text and "https://" not in r.text and "innerHTML" not in r.text.replace("hist.innerHTML", "")
    assert "'/hands.js'" in client.get("/sw.js").text
    shell = client.get("/main.js").text
    assert "from '/hands.js'" in shell and "HANDS.has(q.mode)" in shell and "markedHtml(qs[m.n], m)" in shell


# ---------------------------------------------------------------- the items that ship
def test_the_hands_on_items_that_ship_are_sound(monkeypatch):
    monkeypatch.undo()
    packs.load_all(force=True)
    index = packs.item_index()
    found = [it for it in index.values() if it["type"] in engine.HANDS_TYPES]
    by_type = {t: [it for it in found if it["type"] == t] for t in engine.HANDS_TYPES}
    assert all(len(v) >= 3 for v in by_type.values()), {t: len(v) for t, v in by_type.items()}
    courses = {it["pack"] for it in found}
    assert {"security-plus", "network-plus", "cysa-plus", "ccna", "a-plus-core1", "a-plus-core2", "cissp"} <= courses
    for it in found:
        p = packs.get(it["pack"])
        assert it["id"].split("-h-")[0] in ("sp", "np", "cy", "cn", "ap1", "ap2", "cs") and it["unit"].endswith("-h"), it["id"]
        unit = next(u for u in p["units"] if u["id"] == it["unit"])
        assert unit["title"] == "Hands-on practice"
        assert engine.item_domain(it, unit) in {str(d["id"]) for d in p["exam"]["domains"] if d["weight"] > 0}, it["id"]
        ex = engine.build_exercise(it, it["type"], p, 3)
        assert engine.check(it, it["type"], engine.truth_list(it))["correct"], it["id"]
        assert not engine.check(it, it["type"], ["zzz"] * 8)["correct"], it["id"]
        assert hands.answer_text(it) and ex["prompt"] == it["q"]
        if it["type"] == "lines":
            # the right lines are not given away by their place (all at the end, or all at the start)
            assert sorted(it["answers"]) != list(range(len(it["lines"]) - it["pick"], len(it["lines"]))), it["id"]
    for pid in ("security-plus", "network-plus", "cysa-plus", "ccna", "a-plus-core1", "a-plus-core2", "cissp"):
        t = engine.start_test(pid, full=True)
        assert t["ok"] and t["questions"][0]["mode"] in engine.HANDS_TYPES
        engine.abandon_test(t["test"])


def test_every_match_target_has_one_key_and_the_keys_work_at_once():
    """QA FORM-5: a match with ten targets showed the key 10, and typing 1 then 0 placed the first; the number keys
    did nothing until Tab reached the box. A match has at most 10 targets (the validator); the tenth is key 0, read as
    one press, and the focus starts on the first item so the keys the help names work at once."""
    from pathlib import Path

    from nereid import hands
    js = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "hands.js").read_text(encoding="utf-8")
    assert "<kbd>${k < 9 ? k + 1 : k === 9 ? 0 : ''}</kbd>" in js and "(0 for the tenth)" in js
    assert "/^[0-9]$/.test(e.key)" in js and "const k = e.key === '0' ? 9 : num(e.key) - 1;" in js
    assert "first.focus({ preventScroll: true })" in js
    for n, ok in ((10, True), (11, False)):
        it = {"pairs": [[f"left {i}", f"right {i}"] for i in range(8)], "decoys": [f"decoy {i}" for i in range(n - 8)]}
        errs = []
        hands._check_match(it, "x-h-01", errs.append)
        assert (not any("at most 10 targets" in e for e in errs)) is ok, (n, errs)
