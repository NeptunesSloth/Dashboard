"""Listen-first conversations (the Listening add-on): the ``listening`` item type in the validator, the content
checker on the five real packs, the visit (draw, grading, the transcript cap, first answers only), the
known-word gate, the hold on a unit, voices (no voice: nothing issued, the reading version leaves the card
alone), and the routes. Uses the real Spanish and Japanese packs."""
import copy
import importlib.util
import random
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sect_academy import engine, fsrs, listening, packs, state
from sect_academy.app import app

ROOT = Path(__file__).resolve().parent.parent
T0 = 1_800_000_000.0
DAY = 86400.0
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    state.reset_for_tests()


def _checker():
    spec = importlib.util.spec_from_file_location("check_listening", ROOT / "scripts" / "check_listening.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _meet(course: str, units: int, now: float = T0) -> None:
    """The learner has met every item of the first ``units`` units of a course (cards due far ahead)."""
    st = state.get()
    for u in packs.get(course)["units"][:units]:
        for it in u["items"]:
            st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": now + 20 * DAY, "last": now - DAY, "reps": 3, "lapses": 0,
                                     "seen": now - 5 * DAY, "ok": 3}


def _spanish(units: int = 4) -> None:
    engine.enroll("spanish")
    engine.enroll("spanish-listen")
    _meet("spanish-a1", units)


def _conversation(course="spanish-listen", now=T0, **kw):
    s = engine.build_session(course, now=now, **kw)
    ex = next((e for e in s["exercises"] if e["mode"] == "listening"), None)
    return s, ex


def _key(item_id: str, q: dict):
    """The right answer to an issued question, from the pack."""
    it = packs.item_index()[item_id]
    src = next(x for x in it["questions"] if x["q"] == q["q"])
    if src["kind"] == "order":
        return list(src["items"])
    return {"true": "True", "false": "False", "not said": "Not said"}[src["answer"]] if src["kind"] == "tfn" else src["answer"]


def _wrong(item_id: str, q: dict):
    right = _key(item_id, q)
    if q["kind"] == "order":
        return list(reversed(right))
    return next(o for o in q["options"] if o != right)


def _play(s, ex, wrong=0, now=T0, reveal_after=None):
    """Answer every issued question (the first ``wrong`` of them wrongly); returns the last answer's result."""
    res = None
    for i, q in enumerate(ex["questions"]):
        if reveal_after is not None and i == reveal_after:
            assert listening.reveal(s["session"], ex["item"])["ok"]
        given = _wrong(ex["item"], q) if i < wrong else _key(ex["item"], q)
        res = listening.answer(s["session"], ex["item"], q["n"], given, now=now)
        assert res["ok"] and res["correct"] == (i >= wrong)
    return res


# ---------------------------------------------------------------------------
# the packs: validator, coverage, the content checker
# ---------------------------------------------------------------------------
B1_PACKS = ("french", "spanish")          # the languages whose conversations go on to B1 (units 10-13)


def test_the_five_listening_packs_load_as_addons_with_their_drafted_ids():
    tr = packs.tracks()
    for lang, code in (("spanish", "es"), ("french", "fr"), ("mandarin", "zh"), ("japanese", "ja"), ("korean", "ko")):
        p = packs.get(f"{lang}-listen")
        assert p and p["addon"] == "listen" and f"{lang}-listen" in tr[lang]["addons"]
        ids = [it["id"] for u in p["units"] for it in u["items"]]
        assert all(it["type"] == "listening" for u in p["units"] for it in u["items"])
        assert ids[0] == f"{code}-ls-01-a" and ids[26] == f"{code}-ls-09-c"            # ids as drafted: never renamed
        assert all(re.fullmatch(rf"{code}-ls-(0[1-9]|1[0-3])-[abc]", i) for i in ids)
        levels = [u.get("level") for u in p["units"]]
        if lang in B1_PACKS:
            assert len(ids) == 39 and ids[-1] == f"{code}-ls-13-c" and levels == ["A1"] * 5 + ["A2"] * 4 + ["B1"] * 4
            assert [u["after"] for u in p["units"][9:]] == [f"{code}3-{n}" for n in ("03", "06", "09", "12")]
        else:
            assert len(ids) == 27 and levels == ["A1"] * 5 + ["A2"] * 4
        assert all(u.get("after") for u in p["units"])


def _raw_pack():
    import yaml
    return yaml.safe_load((packs.PACK_DIR / "spanish_listen.yaml").read_text(encoding="utf-8"))


def test_the_validator_knows_the_listening_type():
    good = _raw_pack()
    assert packs.validate_pack(copy.deepcopy(good)) == []

    def broken(change) -> str:
        p = copy.deepcopy(good)
        change(p["units"][0]["items"][0], p)
        return "\n".join(packs.validate_pack(p))

    assert "answer is not one of the options" in broken(lambda it, p: it["questions"][0].update(answer="Nothing of the kind"))
    assert "true, false or not said" in broken(lambda it, p: next(q for q in it["questions"] if q["kind"] == "tfn").update(answer="maybe"))
    assert "lines must list the indexes" in broken(lambda it, p: it["questions"][0].update(lines=[99]))
    assert "6-8 questions" in broken(lambda it, p: it.update(questions=it["questions"][:4]))
    assert "at least 2 gist and 3 detail" in broken(lambda it, p: [q.update(stage="detail") for q in it["questions"]])
    assert "4-14 lines" in broken(lambda it, p: it.update(lines=it["lines"][:2]))
    assert "4-14 lines" in broken(lambda it, p: it.update(lines=it["lines"] * 3))            # 18: more than a B1 conversation has
    assert "who (A, B or C), name, l2 and l1" in broken(lambda it, p: it["lines"][0].pop("l1"))
    assert "has two names" in broken(lambda it, p: it["lines"][2].update(name="Otra"))
    assert "heard is some (not all)" in broken(lambda it, p: it["predict"].update(heard=["nada"]))
    assert "needs after (a course unit) and level" in broken(lambda it, p: p["units"][0].pop("level"))
    assert "kind is choose, tfn or order" in broken(lambda it, p: it["questions"][0].update(kind="essay"))
    assert "order needs 3-5 different items" in broken(lambda it, p: it["questions"][0].update(kind="order", items=["a", "a"]))
    # a listening item anywhere else, and anything else in a listening pack
    p = copy.deepcopy(good)
    p["addon"] = "talk"
    p["units"][0]["items"].append({**copy.deepcopy(p["units"][0]["items"][0]), "id": "es-ls-01-d"})
    assert "listening items belong in a track's listening add-on" in "\n".join(packs.validate_pack(p))
    p = copy.deepcopy(good)
    p["units"][0]["items"].append({"id": "es-ls-01-x", "type": "vocab", "l2": "hola", "l1": "hello"})
    assert "holds listening items only" in "\n".join(packs.validate_pack(p))
    # Chinese, Japanese, Korean: every line needs its romanisation
    import yaml
    ja = yaml.safe_load((packs.PACK_DIR / "japanese_listen.yaml").read_text(encoding="utf-8"))
    ja["units"][0]["items"][0]["lines"][0].pop("rom")
    assert "rom is required" in "\n".join(packs.validate_pack(ja))


def test_the_known_word_rule_is_part_of_the_packs_gate(monkeypatch):
    """98% at A1, 95% from A2, against what the course has taught by the unit's ``after``."""
    assert listening.coverage_problems() == []
    assert listening.FLOOR == {"A1": 0.98, "A2": 0.95, "B1": 0.95, "B2": 0.95}
    it = packs.item_index()["es-ls-01-a"]
    early = listening.taught_by("spanish", "es")["es-01"]           # the same conversation, held against unit 1 only
    n, unknown = listening.cover(it, "es", early)
    assert n > 20 and len(unknown) / n > 0.05
    # a conversation moved before its words fails the gate, and the message names it
    monkeypatch.setitem(packs.get("spanish-listen")["units"][0], "after", "es-01")
    bad = listening.coverage_problems()
    assert bad and "es-ls-01-" in bad[0] and "under 98% at A1" in bad[0]


def test_function_words_count_as_known_from_the_start():
    es, fr = listening.LANGS["es"], listening.LANGS["fr"]
    nothing = {"keys": set(), "chars": set(), "kanji": set(), "spell": {}}
    assert all(es.known(w, nothing) for w in ("o", "más", "sí", "pero", "bien"))
    assert all(fr.known(w, nothing) for w in ("on", "et", "mais", "oui"))
    assert not es.known("ventana", nothing) and not fr.known("fenêtre", nothing)


def test_the_content_checker_passes_every_pack():
    chk = _checker()
    files = chk.listening_files()
    assert [f.name for f in files] == ["french_listen.yaml", "japanese_listen.yaml", "korean_listen.yaml",
                                       "mandarin_listen.yaml", "spanish_listen.yaml"]
    for path in files:
        bad, rows = chk.check_file(path)
        assert bad == [], bad[:10]
        b1 = path.stem.removesuffix("_listen") in B1_PACKS
        assert len(rows) == (39 if b1 else 27) and all(r["cover"] >= listening.FLOOR[r["level"]] for r in rows)
        assert sum(r["level"] == "B1" for r in rows) == (12 if b1 else 0)


def test_b1_conversations_keep_the_floor_and_are_longer():
    """A B1 unit follows a B1 course unit and is held to 95% of that; a B1 conversation has 10-14 lines, two
    speakers and 7-8 questions (at least 4 on detail), and each unit asks one "not said"."""
    chk = _checker()
    assert chk.LINES["B1"] == (10, 14) and set(chk.LINES) == set(listening.FLOOR)
    for lang, code in (("french", "fr"), ("spanish", "es")):
        course = {u["id"] for u in packs.get(f"{lang}-b1")["units"]}
        taught = listening.taught_by(lang, code)
        for u in packs.get(f"{lang}-listen")["units"][9:]:
            assert u["level"] == "B1" and u["after"] in course and len(u["items"]) == 3
            assert any(q["kind"] == "tfn" and q["answer"] == "not said" for it in u["items"] for q in it["questions"])
            for it in u["items"]:
                n, unknown = listening.cover(it, code, taught[u["after"]])
                assert 1 - len(unknown) / n >= listening.FLOOR["B1"] and len(set(unknown)) <= 1, it["id"]
                assert 10 <= len(it["lines"]) <= 14 and len({ln["who"] for ln in it["lines"]}) == 2, it["id"]
                qs = it["questions"]
                assert 7 <= len(qs) <= 8 and sum(q["stage"] == "gist" for q in qs) >= 2, it["id"]
                assert sum(q["stage"] == "detail" for q in qs) >= 4, it["id"]
    # the same conversation held against an A2 unit has words the course has not reached
    early = listening.taught_by("french", "fr")["fr2-06"]
    n, unknown = listening.cover(packs.item_index()["fr-ls-10-a"], "fr", early)
    assert early["level"] == "A2" and len(set(unknown)) > 1


def test_the_checker_holds_a_b1_conversation_to_its_length(tmp_path):
    import yaml
    chk = _checker()
    doc = yaml.safe_load((packs.PACK_DIR / "french_listen.yaml").read_text(encoding="utf-8"))
    conv = doc["units"][9]["items"][0]
    assert conv["id"] == "fr-ls-10-a"
    conv["lines"], conv["questions"] = conv["lines"][:8], conv["questions"][:6]
    path = tmp_path / "french_listen.yaml"
    path.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    bad = chk.check_file(path)[0]
    assert any("fr-ls-10-a: 8 lines, 10-14 at B1" in b for b in bad)
    assert any("fr-ls-10-a: from B1, 7-8 questions with at least 4 on detail" in b for b in bad)


def test_the_checker_catches_giveaways_names_and_the_unknown_word_question():
    chk = _checker()
    it = copy.deepcopy(packs.item_index()["es-ls-08-b"])
    assert chk.giveaways(it, "spanish") == []
    it["title"] = "The wrong bus"                                    # the gist answer is "She is on the wrong bus"
    assert any("gives away the gist answer" in p for p in chk.giveaways(it, "spanish"))
    it = copy.deepcopy(packs.item_index()["es-ls-01-a"])
    it["scene"] = "A student speaks to another before a class."      # estudiante is a word of the prediction
    assert any("prediction word estudiante" in p for p in chk.giveaways(it, "spanish"))
    # a name in a question that nobody says and the scene does not show
    it = copy.deepcopy(packs.item_index()["es-ls-01-a"])
    assert chk.name_problems(it, "es") == []
    it["questions"][2]["q"] = "Where is Ramiro from?"
    it["lines"][0]["name"] = it["lines"][2]["name"] = it["lines"][4]["name"] = "Ramiro"
    assert any("Ramiro" in p for p in chk.name_problems(it, "es"))
    it["scene"] = "Ramiro and Pablo speak before a class."           # shown in the scene: fine
    assert chk.name_problems(it, "es") == []
    ja = copy.deepcopy(packs.item_index()["ja-ls-01-a"])
    assert chk.name_problems(ja, "ja") == []
    ja["questions"][3]["q"] = "Mr. Sato is a company employee."
    assert any("Sato" in p for p in chk.name_problems(ja, "ja"))
    # "What do you think X means?" must be about the unknown word
    h = chk.LANGS["fr"]
    assert chk._about("What do you think 'cabinet' means in Sandrine's first line?", "cabinet", h)
    assert not chk._about("What do you think Sandrine means?", "cabinet", h)


def test_korean_romaniser_adds_the_n_of_listed_compounds():
    from sect_academy.lexicon import ko
    assert ko.romanise("알약") == "allyak" and ko.romanise("지하철역") == "jihacheollyeok"
    assert ko.romanise("지하철역에서") == "jihacheollyeogeseo" and ko.romanise("약") == "yak"


# ---------------------------------------------------------------------------
# when a conversation is offered: the hold, the gate, the day's few
# ---------------------------------------------------------------------------
def test_units_wait_for_their_course_unit_and_can_be_started_anyway():
    engine.enroll("spanish")
    engine.enroll("spanish-listen")
    _meet("spanish-a1", 3)                                           # es-ls-01 is best after es-04
    c = next(c for c in engine.courses(T0) if c["id"] == "spanish-listen")
    assert c["hold"]["held"] and c["hold"]["unit"] == "es-ls-01" and c["hold"]["after"]["unit"] == "es-04"
    assert c["new_left"] == 0 and _conversation()[1] is None
    assert engine.talk_open("spanish-listen", "es-ls-01")["ok"]
    c = next(c for c in engine.courses(T0) if c["id"] == "spanish-listen")
    assert not c["hold"]["held"]
    _meet("spanish-a1", 4)
    c = next(c for c in engine.courses(T0) if c["id"] == "spanish-listen")
    assert c["new_left"] == listening.NEW_PER_DAY and c["listen"]["ready"] == 3


def test_a_conversation_is_offered_only_when_95_percent_of_its_words_are_met():
    engine.enroll("spanish")
    engine.enroll("spanish-listen")
    st = state.get()
    it = packs.item_index()["es-ls-01-a"]
    assert listening.share(st, it) < 0.5 and not listening.ready(st, it)
    engine.talk_open("spanish-listen", "es-ls-01")                   # "start anyway" lifts the hold, never the gate
    c = next(c for c in engine.courses(T0) if c["id"] == "spanish-listen")
    assert c["new_left"] == 0 and c["listen"]["wait"]["item"] == "es-ls-01-a" and c["listen"]["wait"]["share"] < 50
    assert _conversation()[1] is None
    _meet("spanish-a1", 4)
    assert listening.share(st, it) >= listening.GATE and listening.ready(st, it)
    s, ex = _conversation()
    assert ex and ex["item"] == "es-ls-01-a"
    # the words may come from anywhere in the language: here the gate is the same code as the validator's
    n, unknown = listening.cover(it, "es", listening.known_by(st, "es"))
    assert n > 20 and len(unknown) / n <= 0.05


def test_a_session_holds_one_new_conversation_and_a_day_two():
    _spanish()
    s, ex = _conversation()
    assert [e["mode"] for e in s["exercises"]].count("listening") == 1
    assert not any(e["mode"] == "intro" for e in s["exercises"])    # a conversation to hear is never read first
    assert s["notes"] and s["notes"][0]["unit"] == "es-ls-01"
    assert _play(s, ex)["result"]["grade"] == "good"
    s2, ex2 = _conversation()
    assert ex2["item"] == "es-ls-01-b" and _play(s2, ex2)["result"]["scheduled"]
    assert _conversation()[1] is None                                # two new conversations a day
    assert next(c for c in engine.courses(T0) if c["id"] == "spanish-listen")["new_left"] == 0
    assert engine.learn_more("spanish-listen", 5, now=T0)["ok"]
    assert _conversation()[1]["item"] == "es-ls-01-c"


# ---------------------------------------------------------------------------
# the visit: what the page gets, the draw, grading
# ---------------------------------------------------------------------------
def test_the_exercise_carries_what_to_say_and_ask_but_no_answers():
    _spanish()
    s, ex = _conversation()
    it = packs.item_index()[ex["item"]]
    assert ex["type"] == "listening" and ex["first"] and ex["rate"] == 0.8 and ex["pause"] > 0 and ex["speakers"] == ["A", "B"]
    assert [ln["say"] for ln in ex["lines"]] == [ln["l2"] for ln in it["lines"]]
    assert all(set(ln) == {"who", "say"} for ln in ex["lines"])      # no translation, no names
    assert 4 <= len(ex["questions"]) <= 5 and len(it["questions"]) >= 6
    stages = [q["stage"] for q in ex["questions"]]
    assert stages == sorted(stages, key=lambda x: x != "gist") and 1 <= stages.count("gist") <= 2 and 2 <= stages.count("detail") <= 3
    for q in ex["questions"]:
        assert set(q) <= {"n", "stage", "kind", "q", "options", "steps"}       # never answer, why or lines
    assert ex["scene"] == it["scene"] and ex["predict"]["options"] == it["predict"]["options"] and "heard" not in ex["predict"]
    text = str(ex)
    assert all(q["why"] not in text for q in it["questions"]) and all(ln["l1"] not in text for ln in it["lines"])


def test_japanese_speaks_the_say_text_at_the_level_rate():
    engine.enroll("japanese")
    engine.enroll("japanese-listen")
    _meet("japanese-a1", 10)
    s, ex = _conversation("japanese-listen")
    it = packs.item_index()[ex["item"]]
    assert [ln["say"] for ln in ex["lines"]] == [ln["say"] for ln in it["lines"]]      # the kanji spelling, for the voice
    assert ex["lines"][0]["say"] != it["lines"][0]["l2"] and ex["rate"] == 0.8
    assert ex["predict"]["options_rom"] == it["predict"]["options_rom"]
    # an A2 conversation is played at 0.9
    a2 = next(i for u in packs.get("japanese-listen")["units"] if u["level"] == "A2" for i in u["items"])
    ex2 = engine.build_exercise(a2, "listening", packs.get("japanese-listen"))
    assert ex2["rate"] == 0.9


def test_a_b1_conversation_is_played_at_full_speed_from_the_first_hearing():
    """0.8 at A1, 0.9 at A2, 1.0 from B1 (``RATE`` names only the levels that are slowed); the turns follow
    each other more closely too. "Too fast" still lowers the next ones a step."""
    assert listening.RATE == {"A1": 0.8, "A2": 0.9}
    for course in ("french-listen", "spanish-listen"):
        pack = packs.get(course)
        for level, rate in (("A1", 0.8), ("A2", 0.9), ("B1", 1.0)):
            it = next(i for u in pack["units"] if u["level"] == level for i in u["items"])
            ex = engine.build_exercise(it, "listening", pack)
            assert ex["rate"] == rate and ex["level"] == level, (course, level)
            assert ex["first"] and ex["scene"] == it["scene"]              # a first hearing: the scene is still shown
        b1 = next(i for u in pack["units"] if u["level"] == "B1" for i in u["items"])
        ex = engine.build_exercise(b1, "listening", pack)
        assert 0 < ex["pause"] < listening.PAUSE["A2"] and 4 <= len(ex["questions"]) <= 5
        listening._block(state.get())["slow"][course] = 1
        assert engine.build_exercise(b1, "listening", pack)["rate"] == 0.9


def test_a_draw_asks_four_or_five_and_differs_on_return():
    rng = random.Random(1)
    for p in ("spanish-listen", "japanese-listen", "mandarin-listen", "korean-listen", "french-listen"):
        for u in packs.get(p)["units"]:
            for it in u["items"]:
                first = listening.draw(it, [], rng)
                again = listening.draw(it, first, rng)
                assert 4 <= len(first) <= 5 and len(set(first)) == len(first)
                assert set(first) != set(again), it["id"]
                assert sum(it["questions"][i]["stage"] == "gist" for i in first) in (1, 2)


def test_all_right_is_good_one_wrong_is_hard_more_is_again():
    _spanish()
    for wrong, want, fs in ((0, "good", fsrs.GOOD), (1, "hard", fsrs.HARD), (2, "again", fsrs.AGAIN)):
        state.reset_for_tests()
        _spanish()
        s, ex = _conversation()
        res = _play(s, ex, wrong=wrong)
        assert res["done"] and res["result"]["grade"] == want and res["result"]["wrong"] == wrong and res["result"]["scheduled"]
        card = state.get()["cards"][ex["item"]]
        expect = fsrs.review(fsrs.new_card(), fs, T0, float(state.get()["settings"]["retention"]))
        assert card["reps"] == 1 and abs(card["s"] - expect["s"]) < 1e-9 and abs(card["due"] - expect["due"]) < 1e-6
        assert card["ok"] == (1 if want == "good" else 0)            # understood means Good
        assert ex["item"] not in state.get()["mistakes"]             # a conversation is not a fact to "put right"
        assert state.get()["days"][engine.day_of(state.get(), T0)]["new_by_course"]["spanish-listen"] == 1


def test_opening_the_transcript_before_answering_caps_at_hard():
    _spanish()
    s, ex = _conversation()
    res = _play(s, ex, wrong=0, reveal_after=1)                      # opened after the first answer
    assert res["result"]["grade"] == "hard" and res["result"]["early"] and "why" in res
    hard = fsrs.review(fsrs.new_card(), fsrs.HARD, T0, float(state.get()["settings"]["retention"]))
    assert abs(state.get()["cards"][ex["item"]]["s"] - hard["s"]) < 1e-9
    # opened after every answer: no cap
    state.reset_for_tests()
    _spanish()
    s, ex = _conversation()
    res = _play(s, ex)
    r = listening.reveal(s["session"], ex["item"])
    assert res["result"]["grade"] == "good" and not r["early"]
    assert [m["correct"] for m in r["marks"]] == [True] * len(ex["questions"])
    it = packs.item_index()[ex["item"]]
    assert [ln["l2"] for ln in r["lines"]] == [ln["l2"] for ln in it["lines"]] and all(ln["l1"] for ln in r["lines"])
    assert all(m["why"] and m["lines"] for m in r["marks"])          # each answer points to its lines


def test_only_the_first_answer_to_a_question_counts():
    _spanish()
    s, ex = _conversation()
    q0 = ex["questions"][0]
    first = listening.answer(s["session"], ex["item"], q0["n"], _wrong(ex["item"], q0), now=T0)
    again = listening.answer(s["session"], ex["item"], q0["n"], _key(ex["item"], q0), now=T0)
    assert not first["correct"] and first["first"] and again["correct"] and not again["first"] and again["counted"] is False
    for q in ex["questions"][1:]:
        res = listening.answer(s["session"], ex["item"], q["n"], _key(ex["item"], q), now=T0)
    assert res["result"]["grade"] == "hard" and res["result"]["wrong"] == 1
    card = dict(state.get()["cards"][ex["item"]])
    # answering everything again, right, changes nothing: the card was scheduled once
    for q in ex["questions"]:
        listening.answer(s["session"], ex["item"], q["n"], _key(ex["item"], q), now=T0 + 60)
    assert state.get()["cards"][ex["item"]] == card
    assert listening.answer(s["session"], ex["item"], 99, "x")["ok"] is False
    assert listening.answer("nope", ex["item"], 0, "x")["ok"] is False


def test_a_returning_conversation_draws_other_questions_and_plays_at_full_speed_once_understood():
    _spanish()
    s, ex = _conversation()
    _play(s, ex)
    asked = list(ex["qids"])
    due = state.get()["cards"][ex["item"]]["due"]
    s2 = engine.build_session("spanish-listen", now=due + 60)
    ex2 = next(e for e in s2["exercises"] if e["item"] == ex["item"])
    assert set(ex2["qids"]) != set(asked) and not ex2["first"]
    assert ex2["rate"] == 1.0 and "scene" not in ex2 and "predict" not in ex2      # understood: full speed, title only
    # one that went badly comes back at the first speed, with its scene
    state.reset_for_tests()
    _spanish()
    s, ex = _conversation()
    _play(s, ex, wrong=3)
    s2 = engine.build_session("spanish-listen", now=T0 + 2 * DAY)
    ex2 = next(e for e in s2["exercises"] if e["item"] == ex["item"])
    assert ex2["rate"] == 0.8 and ex2["scene"] and "predict" not in ex2 and set(ex2["qids"]) != set(ex["qids"])


def test_what_made_it_hard_chooses_the_follow_up():
    _spanish()
    s, ex = _conversation()
    _play(s, ex, wrong=2)
    sid, iid = s["session"], ex["item"]
    assert listening.hard(sid, iid, "apart")["ok"] is False          # the transcript comes first
    listening.reveal(sid, iid)
    assert listening.hard(sid, iid, "whatever")["ok"] is False
    r = listening.hard(sid, iid, "apart")
    it = packs.item_index()[iid]
    tied = {i for n, q in enumerate(ex["questions"][:2]) for i in next(x for x in it["questions"] if x["q"] == q["q"])["lines"]}
    assert r["follow"] == "dictation" and 1 <= len(r["dictation"]) <= 2 and {d["line"] for d in r["dictation"]} <= tied
    line = r["dictation"][0]["line"]
    ok = listening.dictation(sid, iid, line, it["lines"][line]["l2"])
    assert ok["correct"] and ok["l1"] == it["lines"][line]["l1"]
    assert not listening.dictation(sid, iid, line, "no sé")["correct"]
    assert state.get()["listen"]["hard"] == {"apart": 1}
    # "too fast": the next conversation is a step slower; "nothing" after a good one brings the speed back
    s2, ex2 = _conversation()
    _play(s2, ex2)
    listening.reveal(s2["session"], ex2["item"])
    assert listening.hard(s2["session"], ex2["item"], "fast")["follow"] == "slower"
    engine.learn_more("spanish-listen", 5, now=T0)
    s3, ex3 = _conversation()
    assert ex3["rate"] == 0.7
    _play(s3, ex3)
    listening.reveal(s3["session"], ex3["item"])
    assert listening.hard(s3["session"], ex3["item"], "nothing")["follow"] == "none"
    assert state.get()["listen"]["slow"]["spanish-listen"] == 0
    assert {listening.hard(s3["session"], ex3["item"], w)["follow"] for w in ("words", "thread")} == {"lookup", "pauses"}


def test_dictation_takes_the_script_or_its_romanisation():
    engine.enroll("japanese")
    engine.enroll("japanese-listen")
    _meet("japanese-a1", 10)
    s, ex = _conversation("japanese-listen")
    _play(s, ex)
    listening.reveal(s["session"], ex["item"])
    it = packs.item_index()[ex["item"]]
    ln = it["lines"][0]
    for given in (ln["l2"], ln["rom"], ln["rom"].lower().replace(".", "")):
        assert listening.dictation(s["session"], ex["item"], 0, given)["correct"], given
    assert not listening.dictation(s["session"], ex["item"], 0, "konnichiwa")["correct"]


# ---------------------------------------------------------------------------
# voices: none on the device, and the reading version
# ---------------------------------------------------------------------------
def test_no_voice_for_the_language_means_nothing_is_issued_as_listening():
    _spanish()
    assert _conversation(voices=["es"])[1] is not None
    state.reset_for_tests()
    _spanish()
    s, ex = _conversation(voices=["fr", "ja"])                      # this device has no Spanish voice
    assert ex is None
    ov = engine.overview(T0, voices=["fr", "ja"])
    c = next(c for c in ov["courses"] if c["id"] == "spanish-listen")
    assert c["silent"] and c["new_left"] == 0 and c["due"] == 0
    assert not next(c for c in engine.overview(T0, voices=["es"])["courses"] if c["id"] == "spanish-listen")["silent"]
    # a conversation that is due is left out too, and stays due
    s, ex = _conversation()
    _play(s, ex)
    later = state.get()["cards"][ex["item"]]["due"] + 60
    assert not any(e["mode"] == "listening" for e in engine.build_session("spanish-listen", now=later, voices=[])["exercises"])
    assert any(e["item"] == ex["item"] for e in engine.build_session("spanish-listen", now=later, voices=["es"])["exercises"])


def test_the_reading_version_never_touches_the_card():
    _spanish()
    before = copy.deepcopy(state.get()["cards"])
    s = engine.build_special("read", "spanish-listen", now=T0)
    assert s["ok"] and s["practice"] and s["kind"] == "read" and len(s["exercises"]) == 1
    ex = s["exercises"][0]
    it = packs.item_index()[ex["item"]]
    assert ex["reading"] and [t["l2"] for t in ex["text"]] == [ln["l2"] for ln in it["lines"]] and "l1" not in ex["text"][0]
    res = _play(s, ex)
    assert res["result"] == {"grade": "good", "wrong": 0, "asked": len(ex["questions"]), "early": False, "reading": True, "scheduled": False}
    assert state.get()["cards"] == before and ex["item"] not in state.get()["cards"]
    day = state.get()["days"].get(engine.day_of(state.get(), T0), {})
    assert not day.get("new") and not day.get("new_by_course")
    assert engine.build_special("read", "spanish-listen", now=T0)["exercises"][0]["item"] != ex["item"]     # the next one next
    # with a voice, the same conversation is still new: it is heard for the first time
    s2, ex2 = _conversation()
    assert ex2["item"] == ex["item"] and ex2["first"] and "reading" not in ex2
    assert engine.build_special("read", "spanish-a1", now=T0)["ok"] is False


def test_a_conversation_turned_into_reading_mid_session_is_not_scheduled():
    """The voice failed part of the way through: read it instead; the card is neither made nor moved."""
    _spanish()
    s, ex = _conversation()
    r = listening.read(s["session"], ex["item"])
    assert r["ok"] and len(r["text"]) == len(ex["lines"])
    res = _play(s, ex)
    assert res["result"]["reading"] and not res["result"]["scheduled"]
    assert ex["item"] not in state.get()["cards"]
    fin = engine.finish_session(session=s["session"], now=T0)        # the session did what it offered
    assert fin["ok"]
    assert _conversation()[1]["item"] == ex["item"]                  # still to be heard


# ---------------------------------------------------------------------------
# around the visit: the library, practice, saves, the routes
# ---------------------------------------------------------------------------
def test_the_library_hides_the_text_until_the_conversation_is_heard():
    _spanish()
    unit = engine.unit_detail("spanish-listen", "es-ls-01", now=T0)
    assert all(set(i) >= {"title", "scene"} and "lines" not in i and "questions" not in i for i in unit["items"])
    s, ex = _conversation()
    _play(s, ex)
    unit = engine.unit_detail("spanish-listen", "es-ls-01", now=T0)
    heard = next(i for i in unit["items"] if i["id"] == ex["item"])
    assert heard["lines"][0]["l1"] and "questions" not in heard and "lines" not in unit["items"][1]


def test_conversations_stay_out_of_practice_tests_and_placement():
    _spanish()
    s, ex = _conversation()
    _play(s, ex, wrong=3)
    assert not any(e["type"] == "listening" for e in engine.build_practice("spanish-listen", now=T0)["exercises"])
    assert engine.mistakes()["count"] == 0
    assert engine.trial_info("spanish-listen")["ok"] is False and engine.placement_start("spanish-listen")["ok"] is False
    assert engine.answer(ex["item"], "listening", {"wrong": 0, "early": False}, session=s["session"])["ok"] is False      # only listening.py can tally


def test_the_listening_record_survives_a_save_and_bad_data_is_dropped():
    _spanish()
    s, ex = _conversation()
    _play(s, ex)
    listening.reveal(s["session"], ex["item"])
    listening.hard(s["session"], ex["item"], "fast")
    kept = state.sanitize(copy.deepcopy(state.export()))["listen"]
    assert kept["last"][ex["item"]] == ex["qids"] and kept["slow"] == {"spanish-listen": 1} and kept["hard"] == {"fast": 1}
    assert listening.sanitize({"last": {"a": ["x", 3, True, 99]}, "slow": {"p": 99, "q": "fast"}, "hard": {"fast": -2, "zzz": 4}, "junk": 1}) == \
        {"last": {"a": [3]}, "slow": {"p": 3}, "hard": {}}
    assert listening.sanitize("nonsense") == {"last": {}, "slow": {}, "hard": {}}


def test_the_routes_play_a_conversation_end_to_end():
    _spanish()
    s = client.post("/api/session", json={"course": "spanish-listen", "voices": ["es"]}).json()
    ex = next(e for e in s["exercises"] if e["mode"] == "listening")
    body = {"session": s["session"], "item": ex["item"]}
    assert client.post("/api/listen/heard", json=body).json()["heard"] == packs.item_index()[ex["item"]]["predict"]["heard"]
    # the ordinary answer route cannot grade a conversation
    assert client.post("/api/answer", json={**body, "mode": "listening", "answer": "x"}).status_code == 400
    for q in ex["questions"]:
        r = client.post("/api/listen/answer", json={**body, "n": q["n"], "answer": _key(ex["item"], q)})
        assert r.status_code == 200 and r.json()["correct"]
    assert r.json()["result"]["grade"] == "good"
    rev = client.post("/api/listen/reveal", json=body).json()
    assert rev["lines"] and not rev["early"]
    assert client.post("/api/listen/hard", json={**body, "what": "thread"}).json()["follow"] == "pauses"
    assert client.post("/api/listen/dictation", json={**body, "n": 0, "answer": rev["lines"][0]["l2"]}).json()["correct"]
    assert client.post("/api/listen/answer", json={**body, "item": "nope", "n": 0}).status_code == 400
    assert client.post("/api/session", json={"course": "spanish-listen", "voices": ["ja"]}).json()["exercises"] == [] or \
        not any(e["mode"] == "listening" for e in client.post("/api/session", json={"course": "spanish-listen", "voices": ["ja"]}).json()["exercises"])
    ov = client.get("/api/overview?voices=").json()
    assert next(c for c in ov["courses"] if c["id"] == "spanish-listen")["silent"]
    assert client.get("/listening.js").status_code == 200 and "'/listening.js'" in client.get("/sw.js").text


def test_a_b1_unit_waits_for_its_b1_course_unit_then_plays_through_the_routes():
    for lang, code in (("french", "fr"), ("spanish", "es")):
        state.reset_for_tests()
        engine.enroll(lang)
        engine.enroll(f"{lang}-listen")
        _meet(f"{lang}-a1", 99)
        _meet(f"{lang}-a2", 99)
        _meet(f"{lang}-listen", 9)                                    # every A1 and A2 conversation has been heard
        c = next(c for c in engine.courses(T0) if c["id"] == f"{lang}-listen")
        assert c["hold"]["held"] and c["hold"]["unit"] == f"{code}-ls-10" and c["new_left"] == 0
        assert c["hold"]["after"]["unit"] == f"{code}3-03" and c["hold"]["after"]["level"] == "B1"
        s = client.post("/api/session", json={"course": f"{lang}-listen", "voices": [code]}).json()
        assert not any(e["mode"] == "listening" for e in s.get("exercises", []))
        _meet(f"{lang}-b1", 3)                                        # the learner reaches the unit's ``after``
        s = client.post("/api/session", json={"course": f"{lang}-listen", "voices": [code]}).json()
        ex = next(e for e in s["exercises"] if e["mode"] == "listening")
        assert ex["item"] == f"{code}-ls-10-a" and ex["level"] == "B1" and ex["rate"] == 1.0 and ex["first"]
        assert 10 <= len(ex["lines"]) <= 14 and len(ex["questions"]) == 5 and ex["scene"]
        body = {"session": s["session"], "item": ex["item"]}
        for q in ex["questions"]:
            r = client.post("/api/listen/answer", json={**body, "n": q["n"], "answer": _key(ex["item"], q)}).json()
            assert r["correct"], q["q"]
        assert r["result"]["grade"] == "good" and r["result"]["scheduled"]
        card = state.get()["cards"][ex["item"]]
        assert card["reps"] == 1 and card["ok"] == 1                 # the card is made, and understood
        rev = client.post("/api/listen/reveal", json=body).json()
        assert len(rev["lines"]) == len(ex["lines"]) and not rev["early"]


def test_the_page_speaks_through_voices_js_only_and_never_with_a_cantonese_voice():
    static = ROOT / "sect_academy" / "static"
    js = (static / "listening.js").read_text(encoding="utf-8")
    assert "from '/voices.js'" in js and "speakLine(" in js and "http://" not in js and "https://" not in js
    assert "Listening needs" in js and "Read it instead" in js and "not counted as listening" in js
    voices = (static / "voices.js").read_text(encoding="utf-8")
    assert "CANTONESE" in voices and "zh-(hk|mo)" in voices and "yue" in voices
    assert "u.onerror" in voices and "pitch" in voices                # a failed utterance is reported; one voice: a pitch shift
    academy = (static / "academy.js").read_text(encoding="utf-8")
    assert "listen: 'Listening'" in academy and "kind=read" in academy


def test_the_play_page_uses_the_plain_tokens():
    static = ROOT / "sect_academy" / "static"
    css = (static / "academy.css").read_text(encoding="utf-8")
    play = css[css.index("play: the minigames"):]
    defined = set(re.findall(r"(--[a-z-]+)\s*:", css))
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", play), "a hard-coded colour in the Play styles"
    assert set(re.findall(r"var\((--[a-z-]+)\)", css)) <= defined, "a token that is not defined"
    games = (static / "games.js").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{6}\b", games) and "g-after-miss" not in games and "azure" not in games
