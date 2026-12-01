"""Listen-first conversations (the Listening add-on): the ``listening`` item type in the validator, the content
checker on the five real packs, the visit (draw, grading, the transcript cap, first answers only), the
known-word gate, the hold on a unit, voices (no voice: nothing issued, the reading version leaves the card
alone), the follow-ups (fill the gaps: what is blanked, how it is graded, that it is practice only; the whole
line), the say-it step (nothing listens, nothing is posted) and the routes. Uses the real packs."""
import copy
import importlib.util
import json
import random
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import engine, fsrs, listening, packs, state
from nereid.app import app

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
# the languages whose conversations go on to B1 (units 10-13), with the B1 course units those follow
B1_PACKS = {"french": ("03", "06", "09", "12"), "spanish": ("03", "06", "09", "12"), "mandarin": ("04", "12", "19", "23"),
            "korean": ("06", "12", "18", "24"), "japanese": ("06", "12", "18", "24")}
B1_CODES = {"french": "fr", "spanish": "es", "mandarin": "zh", "korean": "ko", "japanese": "ja"}
C1_PACKS = ("french", "spanish", "mandarin", "korean", "japanese")     # ... and on to B2 and C1 (units 14-16 and 17-19)
LATER = {lang: ["B2"] * 3 + ["C1"] * 3 for lang in C1_PACKS}     # the units after B1 (14-16 at B2, 17-19 at C1)


def test_the_five_listening_packs_load_as_addons_with_their_drafted_ids():
    tr = packs.tracks()
    for lang, code in (("spanish", "es"), ("french", "fr"), ("mandarin", "zh"), ("japanese", "ja"), ("korean", "ko")):
        p = packs.get(f"{lang}-listen")
        assert p and p["addon"] == "listen" and f"{lang}-listen" in tr[lang]["addons"]
        ids = [it["id"] for u in p["units"] for it in u["items"]]
        assert all(it["type"] == "listening" for u in p["units"] for it in u["items"])
        assert ids[0] == f"{code}-ls-01-a" and ids[26] == f"{code}-ls-09-c"            # ids as drafted: never renamed
        assert all(re.fullmatch(rf"{code}-ls-(0[1-9]|1[0-9])-[abc]", i) for i in ids)
        levels = [u.get("level") for u in p["units"]]
        if lang in B1_PACKS:
            up = ["B2"] * 3 + ["C1"] * 3 if lang in C1_PACKS else []
            assert len(ids) == 39 + 3 * len(up) and ids[-1] == f"{code}-ls-{13 + len(up)}-c"
            assert levels == ["A1"] * 5 + ["A2"] * 4 + ["B1"] * 4 + up
            assert [u["after"] for u in p["units"][9:13]] == [f"{code}3-{n}" for n in B1_PACKS[lang]]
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
    assert listening.FLOOR == {"A1": 0.98, "A2": 0.95, "B1": 0.95, "B2": 0.95, "C1": 0.95}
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
        b1, c1 = (path.stem.removesuffix("_listen") in x for x in (B1_PACKS, C1_PACKS))
        assert len(rows) == (57 if c1 else 39 if b1 else 27) and all(r["cover"] >= listening.FLOOR[r["level"]] for r in rows)
        assert sum(r["level"] == "B1" for r in rows) == (12 if b1 else 0)
        assert [sum(r["level"] == lv for r in rows) for lv in ("B2", "C1")] == ([9, 9] if c1 else [0, 0])


def test_b1_conversations_keep_the_floor_and_are_longer():
    """A B1 unit follows a B1 course unit and is held to 95% of that; a B1 conversation has 10-14 lines, two
    speakers and 7-8 questions (at least 4 on detail), and each unit asks one "not said"."""
    chk = _checker()
    assert chk.LINES["B1"] == (10, 14) and set(chk.LINES) == set(listening.FLOOR)
    for lang, code in B1_CODES.items():
        course = {u["id"] for u in packs.get(f"{lang}-b1")["units"]}
        taught = listening.taught_by(lang, code)
        for u in packs.get(f"{lang}-listen")["units"][9:13]:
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


def test_b2_and_c1_conversations_follow_their_stage_and_keep_the_floor():
    """A B2 or C1 unit follows a course unit of that stage and is held to 95% of it (``FLOOR``); a conversation
    has the level's length (``LINES``), 8 questions, at least 6 on detail, and each unit asks one "not said"."""
    chk = _checker()
    assert listening.FLOOR["B2"] == listening.FLOOR["C1"] == 0.95 and chk.LINES["C1"][0] == 14
    for lang, levels in LATER.items():
        code = listening.stem(packs.get(f"{lang}-listen"))
        stage = {u["id"]: p.get("level") for p in listening.stages(lang) for u in p["units"]}
        taught = listening.taught_by(lang, code)
        units = packs.get(f"{lang}-listen")["units"][13:]
        assert [u["level"] for u in units] == levels
        for u in units:
            assert stage[u["after"]] == u["level"] and len(u["items"]) == 3
            assert any(q["kind"] == "tfn" and q["answer"] == "not said" for it in u["items"] for q in it["questions"])
            lo, hi = chk.LINES[u["level"]]
            for it in u["items"]:
                n, unknown = listening.cover(it, code, taught[u["after"]])
                assert 1 - len(unknown) / n >= listening.FLOOR[u["level"]] and len(set(unknown)) <= 1, it["id"]
                assert lo <= len(it["lines"]) <= hi and len(it["questions"]) == 8, it["id"]
                assert sum(q["stage"] == "detail" for q in it["questions"]) >= 6, it["id"]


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


def test_the_checker_reads_the_ha_at_the_end_of_a_word_as_wa():
    """As the content checks: は ending a word (こんにちは, では, ならでは) may be written wa or ha."""
    ja = _checker().LANGS["ja"]
    line = {"l2": "これ は この みせ ならでは の あじ です。"}
    for rom in ("Kore wa kono mise naradewa no aji desu.", "Kore wa kono mise naradeha no aji desu."):
        assert ja.rom_problems({**line, "rom": rom}) == [], rom
    assert ja.rom_problems({**line, "rom": "Kore wa kono mise naradeba no aji desu."})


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
    from nereid.lexicon import ko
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


def _forget_memo():
    """As a new start: nothing worked out in this process is left."""
    listening._memo.clear()
    listening._delta.cache_clear()
    listening._known_cache.clear()
    listening._met_marks.clear()


def test_what_the_learner_has_met_is_kept_beside_the_save_for_the_next_start(tmp_path, monkeypatch):
    """What an item teaches is a dictionary lookup per word: seconds, at every start, for a learner far into
    a course. It is kept in ``<state file>.cache/`` and so is each conversation's share while nothing new was
    studied: the next start works out nothing, and gives the same answers."""
    monkeypatch.setattr(listening, "_memo_dir", lambda: tmp_path)
    _forget_memo()
    _spanish()
    st = state.get()
    it = packs.item_index()["es-ls-01-a"]
    known, share = listening.known_by(st, "es"), listening.share(st, it)
    assert share >= listening.GATE and len(known["keys"]) > 100
    assert (tmp_path / "listen_es.json").is_file() and (tmp_path / "listen_es_gate.json").is_file()
    assert not list(tmp_path.glob("*.tmp"))

    def never(*a, **k):
        raise AssertionError("worked out again")

    # the next start: neither what the items teach nor the conversation's share is worked out again
    _forget_memo()
    with monkeypatch.context() as m:
        m.setattr(listening.Romance, "learn", never)
        m.setattr(listening, "cover", never)
        assert listening.share(st, it) == share and listening.ready(st, it)
        assert listening.known_by(st, "es") == known
    # something new was studied: the share is worked out again (what the items taught is still kept)
    _forget_memo()
    _meet("spanish-a1", 5)
    with monkeypatch.context() as m:
        m.setattr(listening, "cover", never)
        with pytest.raises(AssertionError, match="worked out again"):
            listening.share(st, it)
    assert listening.share(st, it) >= share
    # an item that reads differently is looked up again, and only that one
    _forget_memo()
    one = packs.item_index()[next(iter(listening._met(st, "es")))]
    looked = []
    real = listening.Romance.learn
    with monkeypatch.context() as m:
        m.setitem(one, "note", "changed")
        m.setattr(listening.Romance, "learn", lambda self, item, taught: (looked.append(item["id"]), real(self, item, taught))[1])
        listening.known_by(st, "es")
    assert looked == [one["id"]]
    _forget_memo()


def test_a_memo_that_is_stale_or_damaged_is_not_used(tmp_path, monkeypatch):
    monkeypatch.setattr(listening, "_memo_dir", lambda: tmp_path)
    _forget_memo()
    _spanish()
    st = state.get()
    it = packs.item_index()["es-ls-01-a"]
    known, share = listening.known_by(st, "es"), listening.share(st, it)
    doc = json.loads((tmp_path / "listen_es.json").read_text(encoding="utf-8"))
    gate = json.loads((tmp_path / "listen_es_gate.json").read_text(encoding="utf-8"))
    assert doc["mark"] == gate["mark"] == listening._lookup_mark("es")
    # the lookup changed (a dictionary file, a lexicon module, a course file): nothing kept is used
    for name, d in (("listen_es.json", doc), ("listen_es_gate.json", gate)):
        (tmp_path / name).write_text(json.dumps({**d, "mark": "another"}), encoding="utf-8")
    _forget_memo()
    assert listening._memo_of("es")["items"] == {} and listening._memo_of("es")["gate"]["by"] == {}
    assert listening.known_by(st, "es") == known and listening.share(st, it) == share
    # entries that say something else, or are not shaped like an entry, are worked out again
    doc = json.loads((tmp_path / "listen_es.json").read_text(encoding="utf-8"))
    some = sorted(doc["items"])[:4]
    doc["items"][some[0]] = ["not this item's mark", {"keys": ["zzz"], "chars": [], "kanji": [], "spell": {}}]
    doc["items"][some[1]] = [doc["items"][some[1]][0], {"keys": [1, 2], "chars": [], "kanji": [], "spell": {}}]
    doc["items"][some[2]] = "nonsense"
    doc["items"][some[3]] = [doc["items"][some[3]][0], {"keys": ["a"]}]
    (tmp_path / "listen_es.json").write_text(json.dumps(doc), encoding="utf-8")
    gate = json.loads((tmp_path / "listen_es_gate.json").read_text(encoding="utf-8"))
    gate["by"][it["id"]] = [gate["by"][it["id"]][0], 7]
    (tmp_path / "listen_es_gate.json").write_text(json.dumps(gate), encoding="utf-8")
    _forget_memo()
    assert listening.known_by(st, "es") == known and listening.share(st, it) == share
    # not JSON at all
    for name in ("listen_es.json", "listen_es_gate.json"):
        (tmp_path / name).write_text("{not json", encoding="utf-8")
    _forget_memo()
    assert listening.known_by(st, "es") == known and listening.share(st, it) == share
    _forget_memo()


def test_with_no_save_file_nothing_is_written(tmp_path, monkeypatch):
    """Tests and ``:memory:`` runs keep the memo in the process only."""
    assert state.path() == ":memory:" and listening._memo_dir() is None
    monkeypatch.chdir(tmp_path)
    _forget_memo()
    _spanish()
    st = state.get()
    assert listening.share(st, packs.item_index()["es-ls-01-a"]) >= listening.GATE
    assert not list(tmp_path.rglob("*"))
    _forget_memo()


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
    # the prediction's words, shuffled (the files list the heard ones first), and never which were heard
    assert ex["scene"] == it["scene"] and sorted(ex["predict"]["options"]) == sorted(it["predict"]["options"])
    assert "heard" not in ex["predict"]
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
    rom = dict(zip(it["predict"]["options"], it["predict"]["options_rom"]))      # each word keeps its rōmaji
    assert ex["predict"]["options_rom"] == [rom[o] for o in ex["predict"]["options"]]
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


def test_the_prediction_words_are_shown_in_no_telling_order():
    """The files list the words that are heard first (in 86 of 95 predictions when this was written): shown
    in file order, "the first three" was the answer. The page gets them shuffled, each with its romanisation."""
    n = heard_first = 0
    for p in ("spanish-listen", "japanese-listen", "mandarin-listen", "korean-listen", "french-listen"):
        pack = packs.get(p)
        for u in pack["units"]:
            for it in u["items"]:
                pred = it.get("predict")
                if not pred:
                    continue
                ex: dict = {}
                listening.exercise(ex, it, pack, seed=3)
                shown = ex["predict"]
                assert sorted(shown["options"]) == sorted(pred["options"]), it["id"]
                if pred.get("options_rom"):
                    rom = dict(zip(pred["options"], pred["options_rom"]))
                    assert [rom[o] for o in shown["options"]] == shown["options_rom"], it["id"]
                n += 1
                heard_first += set(shown["options"][:len(pred["heard"])]) == set(pred["heard"])
    assert n > 80 and heard_first < 0.2 * n, (n, heard_first)


def test_detail_questions_are_asked_in_the_order_the_conversation_answers_them():
    """As a listening paper does. Asked in the file's order, the "not said" question (written last) was the
    last true / false of a visit 96 times in 100, so its answer could be given without listening."""
    rng = random.Random(3)
    last_tfn: dict[str, int] = {}
    for p in ("spanish-listen", "japanese-listen", "mandarin-listen", "korean-listen", "french-listen"):
        for u in packs.get(p)["units"]:
            for it in u["items"]:
                qs = it["questions"]
                asked = listening.draw(it, [], rng)
                gist = [i for i in asked if qs[i]["stage"] == "gist"]
                detail = [i for i in asked if qs[i]["stage"] == "detail"]
                assert asked == gist + detail, it["id"]
                first = [min(qs[i]["lines"]) for i in detail]
                assert first == sorted(first), (it["id"], asked)
                if qs[asked[-1]]["kind"] == "tfn":
                    last_tfn[qs[asked[-1]]["answer"]] = last_tfn.get(qs[asked[-1]]["answer"], 0) + 1
    assert sum(last_tfn.values()) > 60 and last_tfn["not said"] < 0.6 * sum(last_tfn.values()), last_tfn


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
    # "too fast" slows first hearings only: a conversation once understood returns at full speed (CLAUDE.md)
    st = state.get()
    st["listen"]["slow"]["spanish-listen"] = 2
    it = packs.item_index()[ex3["item"]]
    first, again = {}, {}
    st["cards"][it["id"]]["ok"] = 0
    listening.exercise(first, it, packs.get(it["pack"]))
    st["cards"][it["id"]]["ok"] = 1
    listening.exercise(again, it, packs.get(it["pack"]))
    assert first["rate"] < listening.RATE.get(first["level"], 1.0) and again["rate"] == 1.0


def test_a_session_gone_with_a_restart_leaves_the_listening_page():
    """Suspected in QA p2-read: after a restart the server says the session has expired, and the page only said so,
    again at every tap. Every refusal goes through ``fail``, which leaves to Home on an expired session."""
    static = Path(__file__).resolve().parent.parent / "nereid" / "static"
    js = (static / "listening.js").read_text(encoding="utf-8")
    assert "ctx.toast(res.error)" not in js and "ctx.toast(r.error)" not in js and js.count("fail(r") >= 6
    assert "/has expired/.test(error || '') && ctx.expired) ctx.expired()" in js
    assert "expired: gone," in (static / "main.js").read_text(encoding="utf-8")       # the one panel of a lost session (runSession)
    _spanish()
    s, ex = _conversation()
    state.get()["sessions"].clear()                                    # what a restart leaves
    r = client.post("/api/listen/answer", json={"session": s["session"], "item": ex["item"], "n": 0, "answer": "x"})
    assert r.status_code == 400 and "has expired" in r.json()["detail"]          # the page reads it as {ok: false, error}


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
# fill the gaps: what is blanked, what the page gets, how it is graded, that nothing is scheduled
# ---------------------------------------------------------------------------
LISTEN_PACKS = (("spanish", "es"), ("french", "fr"), ("mandarin", "zh"), ("japanese", "ja"), ("korean", "ko"))


def _lines(pack_id: str):
    for u in packs.get(pack_id)["units"]:
        for it in u["items"]:
            for i, ln in enumerate(it["lines"]):
                yield it, i, ln


def _apart(course: str, units: int, wrong: int, listen: str | None = None):
    """A conversation answered (the first ``wrong`` questions wrongly), opened, and "couldn't pick the words apart"."""
    engine.enroll(course)
    engine.enroll(listen or f"{course}-listen")
    _meet(f"{course}-a1", units)
    s, ex = _conversation(listen or f"{course}-listen")
    _play(s, ex, wrong=wrong)
    listening.reveal(s["session"], ex["item"])
    return s["session"], ex["item"], listening.hard(s["session"], ex["item"], "apart")


def test_a_line_is_cut_into_the_same_words_the_course_counts():
    """``pieces`` is the cut the gaps are made on: it joins back to the line, and its words are the words
    of the coverage count (names left out), in every line of every pack."""
    for name, code in LISTEN_PACKS:
        h = listening.LANGS[code]
        for it, _i, ln in _lines(f"{name}-listen"):
            who = listening.names(it)
            ps = h.pieces(ln["l2"], who)
            assert "".join(p for p, _ask in ps) == ln["l2"], (it["id"], ln["l2"])
            asked = [p for p, ask in ps if ask]
            words = list(h.words(ln["l2"], who))
            if code in ("es", "fr"):                                 # the l' of l'addition is a word to count, never one to ask for
                assert [p.lower() for p in asked] == [w for w in words if not w.endswith(("'", "’"))], (it["id"], ln["l2"])
            elif code == "ja":                                       # たなかさん counts as さん; it is never asked for
                assert all(p in words for p in asked) and not any(n in p for p in asked for n in who), (it["id"], ln["l2"])
            else:
                assert asked == words, (it["id"], ln["l2"])


def test_one_to_three_words_are_blanked_never_a_name_and_the_line_keeps_its_frame():
    for name, code in LISTEN_PACKS:
        h = listening.LANGS[code]
        common = listening._common(f"{name}-listen", code, id(packs.load_all()))
        gapped = 0
        for it, i, ln in _lines(f"{name}-listen"):
            who = listening.names(it)
            ps = h.pieces(ln["l2"], who)
            words = [k for k, (_p, ask) in enumerate(ps) if ask]
            idx, _carried = listening.gap_words(it, i)
            if not words:                                            # a line that is only a name ("Teresa Molina.") has no gap
                assert idx == []
                continue
            gapped += 1
            assert 1 <= len(idx) <= listening.GAPS_MAX and set(idx) <= set(words), (it["id"], i)
            assert len(idx) <= (1 if len(words) <= 4 else 2 if len(words) <= 8 else 3), (it["id"], i, ln["l2"])
            blanked = [ps[k][0] for k in idx]
            assert not any(n and n in b for b in blanked for n in who), (it["id"], blanked)      # never a speaker's name
            if code in ("es", "fr"):                                 # nor any other name: a capital in mid-sentence
                start = {0} | {k + 1 for k, (p, _a) in enumerate(ps) if any(c in h._STARTS for c in p)}
                assert all(k in start or not ps[k][0][:1].isupper() for k in idx), (it["id"], blanked)
            # the page gets the text around the gaps; with the words put back it is the line again
            view = listening._gap_view(it, i, idx)
            assert view["n"] == len(idx) and len(view["text"]) == len(idx) + 1
            assert "".join(c + (b if k < len(blanked) else "") for k, (c, b) in enumerate(zip(view["text"], [*blanked, ""]))) == ln["l2"]
            # a word that is said twice in the line is left alone while there is another to ask for
            keys = [ps[k][0].lower() for k in words]
            once = [k for k in words if keys.count(ps[k][0].lower()) == 1]
            if once:
                assert set(idx) <= set(once), (it["id"], i, blanked)
            # content words before the course's function words (de, です, 的)
            if any(ps[k][0].lower() not in common for k in (once or words)):
                assert all(ps[k][0].lower() not in common for k in idx), (it["id"], i, blanked)
        assert gapped > 200, name


def test_the_blanked_words_are_the_ones_that_carry_the_missed_answer():
    it = packs.item_index()["es-ls-01-a"]
    h = listening.LANGS["es"]
    line = next(i for i, ln in enumerate(it["lines"]) if ln["l2"] == "No, soy de Inglaterra. Mi madre es española.")
    pieces = [p for p, _ask in h.pieces(it["lines"][line]["l2"], listening.names(it))]
    said = lambda idx: [pieces[k] for k in idx]                       # noqa: E731
    # the reason quotes what was said: those words are asked for, the names (Inglaterra) never
    idx, carried = listening.gap_words(it, line, ["Marta says 'mi madre es española'."])
    assert said(idx) == ["madre", "española"] and carried
    idx, carried = listening.gap_words(it, line, ["'No, soy de Inglaterra': she is from England."])
    assert "soy" in said(idx) and "Inglaterra" not in said(idx) and carried
    # with no reason to go by: the longer content words
    idx, carried = listening.gap_words(it, line)
    assert said(idx) == ["madre", "española"] and not carried
    # a word the reason quotes in straight or curly quotes counts as quoted ('미국', ‘미국’)
    ko = packs.item_index()["ko-ls-01-a"]
    kp = [p for p, _ask in listening.LANGS["ko"].pieces(ko["lines"][2]["l2"], listening.names(ko))]
    assert ko["lines"][2]["l2"] == "톰 씨는 미국 사람이에요?"
    for why in ("Tom is asked if he is '미국' (American).", "Asked: ‘미국’."):
        idx, carried = listening.gap_words(ko, 2, [why])
        assert [kp[k] for k in idx] == ["미국"] and carried, why
    # Chinese: whole words as the reader's segmenter cuts them, the speakers' names left whole and unasked
    zh = packs.item_index()["zh-ls-01-a"]
    line = next(i for i, ln in enumerate(zh["lines"]) if ln["l2"] == "我是英国人。你呢？")
    idx, carried = listening.gap_words(zh, line, ["She says 我是英国人."])
    view = listening._gap_view(zh, line, idx)
    assert view["text"] == ["我是", "。你呢？"] and carried and listening.gap_answers(zh, line, idx) == [["英国人", "yīngguórén"]]
    assert all("李华" not in (p if ask else "") for p, ask in listening.LANGS["zh"].pieces("你好，李华！我叫安娜。", ("李华", "安娜")))
    # the lines chosen: the ones whose words answer what was missed, at most two, in the order they are said
    wrong = [n for n, q in enumerate(it["questions"]) if q["q"] == "Where is Pablo from?"]
    plans = listening.gap_lines(it, it["questions"][wrong[0]]["lines"], wrong)
    assert [i for i, _idx in plans] == it["questions"][wrong[0]]["lines"][:2] and len(plans) <= 2


def test_every_cjk_word_of_a_conversation_has_its_romanisation_from_the_line():
    """A gap in Chinese, Japanese or Korean can always be answered in romanisation: every word of every line
    lines up with the line's own ``rom`` (pinyin with its tones as the line writes them, sandhi included)."""
    for name, code in LISTEN_PACKS[2:]:
        h = listening.LANGS[code]
        for it, i, ln in _lines(f"{name}-listen"):
            ps = h.pieces(ln["l2"], listening.names(it))
            roms = listening._piece_roms(ln, code, ps)
            assert all(roms.get(k) for k, (_p, ask) in enumerate(ps) if ask), (it["id"], i, ln["l2"], ln["rom"])
            flat = lambda t: re.sub(r"[^a-zà-ɏ]", "", t.lower())      # noqa: E731
            assert "".join(flat(roms[k]) for k in sorted(roms)) == flat(ln["rom"]), (it["id"], i)
    ln = {"l2": "女儿在西安，他们长大了。", "rom": "Nǚ'ér zài Xī'ān, tāmen zhǎngdà le."}
    roms = listening._piece_roms(ln, "zh", listening.LANGS["zh"].pieces(ln["l2"]))
    assert [roms[k] for k in sorted(roms)] == ["nǚér", "zài", "xīān", "tāmen", "zhǎngdà", "le"]
    assert listening._piece_roms({"l2": "你好。", "rom": "Zàijiàn."}, "zh", listening.LANGS["zh"].pieces("你好。")) == {}


def test_every_accepted_form_of_a_gap_is_graded_right():
    for name, code in LISTEN_PACKS:
        for it, i, _ln in _lines(f"{name}-listen"):
            idx, _carried = listening.gap_words(it, i)
            for forms in listening.gap_answers(it, i, idx):
                assert len(forms) >= (2 if code in ("zh", "ja", "ko") else 1), (it["id"], i, forms)
                assert all(engine.check_typed(f, forms)["correct"] for f in forms), (it["id"], i, forms)


def test_fill_the_gaps_is_offered_for_the_missed_lines_and_never_shows_the_words():
    sid, iid, r = _apart("spanish", 4, wrong=5)
    it = packs.item_index()[iid]
    assert r["follow"] == "dictation" and 1 <= len(r["dictation"]) <= 2          # the whole-line dictation is still there
    assert [g["line"] for g in r["gaps"]] == [2, 3]
    assert r["gaps"][0] == {"line": 2, "who": "A", "name": "Marta", "n": 2, "text": ["Mucho ", ", Pablo. ¿De dónde ", "?"], "roman": False}
    assert r["gaps"][1]["text"] == ["", " de Sevilla. ¿Y tú, Marta? ¿", " de aquí?"]
    issued = state.get()["sessions"][sid]["listen"][iid]["gaps"]
    for g in r["gaps"]:
        assert set(g) == {"line", "who", "name", "n", "text", "roman"}             # no l2, no rom, no English
        ln = it["lines"][g["line"]]
        answers = [f[0].lower() for f in listening.gap_answers(it, g["line"], issued[str(g["line"])])]
        shown = [p.lower() for chunk in g["text"] for p, ask in listening.LANGS["es"].pieces(chunk, listening.names(it)) if ask]
        assert len(answers) == g["n"] and not any(a in shown for a in answers) and ln["l2"] not in str(r)
    # nothing wrong at all: the lines come from the whole conversation
    state.reset_for_tests()
    sid, iid, r = _apart("spanish", 4, wrong=0)
    assert 1 <= len(r["gaps"]) <= 2 and all(1 <= g["n"] <= 3 for g in r["gaps"])
    # Japanese: the kanji spelling is cut at the same words; neither line spells the missing ones, and no rōmaji is sent
    state.reset_for_tests()
    sid, iid, r = _apart("japanese", 10, wrong=5)
    it = packs.item_index()[iid]
    for g in r["gaps"]:
        ln = it["lines"][g["line"]]
        assert g["roman"] and "rom" not in g and ln["rom"] not in str(g)
        answers = listening.gap_answers(it, g["line"], state.get()["sessions"][sid]["listen"][iid]["gaps"][str(g["line"])])
        for texts in (g["text"], g.get("text_k") or []):
            assert len(texts) in (0, g["n"] + 1)
            assert not any(a[0] in " ".join(texts).split() for a in answers), (g, answers)


def test_fill_the_gaps_is_graded_like_typing_with_accents_pointed_out():
    sid, iid, r = _apart("spanish", 4, wrong=5)
    it = packs.item_index()[iid]
    assert listening.gapfill(sid, iid, 2, ["gusto", "eres"]) == {
        "ok": True, "correct": True, "gaps": [{"correct": True, "flag": None, "expected": "gusto"}, {"correct": True, "flag": None, "expected": "eres"}],
        "who": "A", "name": "Marta", "l2": it["lines"][2]["l2"], "rom": "", "l1": it["lines"][2]["l1"]}
    res = listening.gapfill(sid, iid, 2, ["  GUSTO. ", "eras"])       # capitals, spaces and punctuation aside; the other is a different word
    assert not res["correct"] and [g["correct"] for g in res["gaps"]] == [True, False] and res["gaps"][1]["expected"] == "eres"
    res = listening.gapfill(sid, iid, 3, ["soy", "Eres"])             # the words open a sentence in the line: case never counts
    assert res["correct"] and [g["expected"] for g in res["gaps"]] == ["Soy", "Eres"]
    assert not listening.gapfill(sid, iid, 3, ["", "eres"])["correct"]                  # a gap left empty is wrong
    # a missing accent is accepted and flagged (on a word long enough that the accent is not the word)
    line = next(i for i, ln in enumerate(it["lines"]) if "española" in ln["l2"])
    idx = [k for k, (p, _a) in enumerate(listening.LANGS["es"].pieces(it["lines"][line]["l2"], listening.names(it))) if p in ("madre", "española")]
    state.get()["sessions"][sid]["listen"][iid]["gaps"][str(line)] = idx
    res = listening.gapfill(sid, iid, line, ["madre", "espanola"])
    assert res["correct"] and [g["flag"] for g in res["gaps"]] == [None, "accent"] and res["gaps"][1]["expected"] == "española"
    # one slip in a longer word is forgiven and flagged, as in the whole-line dictation; a short word must be right
    res = listening.gapfill(sid, iid, line, ["madrr", "español"])
    assert not res["correct"] and [(g["correct"], g["flag"]) for g in res["gaps"]] == [(False, None), (True, "typo")]
    assert [g["correct"] for g in listening.gapfill(sid, iid, line, ["padre", "inglesa"])["gaps"]] == [False, False]
    # what cannot be asked: a line with no gaps issued, the wrong number of answers, anything before the transcript
    assert listening.gapfill(sid, iid, 0, ["hola"])["ok"] is False
    assert listening.gapfill(sid, iid, 2, ["gusto"])["error"] == "one answer for each gap"
    assert listening.gapfill(sid, iid, 2, "gusto eres")["ok"] is False
    assert listening.gapfill(sid, iid, True, ["x"])["ok"] is False and listening.gapfill("nope", iid, 2, ["a", "b"])["ok"] is False
    state.reset_for_tests()
    _spanish()
    s, ex = _conversation()
    _play(s, ex, wrong=2)
    assert listening.gapfill(s["session"], ex["item"], 2, ["gusto", "eres"])["ok"] is False      # not opened, nothing issued


def test_fill_the_gaps_takes_the_script_or_its_romanisation():
    # Japanese: kana, the kanji spelling, rōmaji as the line writes it or kana as written; spacing never matters
    sid, iid, r = _apart("japanese", 10, wrong=5)
    it = packs.item_index()[iid]
    L = state.get()["sessions"][sid]["listen"][iid]
    for g in r["gaps"]:
        forms = listening.gap_answers(it, g["line"], L["gaps"][str(g["line"])])
        assert all(len(f) >= 2 for f in forms)
        for pick in (0, -1):
            res = listening.gapfill(sid, iid, g["line"], [f[pick] for f in forms])
            assert res["correct"] and res["rom"] == it["lines"][g["line"]]["rom"], (forms, res)
        assert listening.gapfill(sid, iid, g["line"], [" ".join(f[-1]).upper() for f in forms])["correct"]      # "k a i s h a i n"
        assert not listening.gapfill(sid, iid, g["line"], ["neko"] * g["n"])["correct"]
        assert all(x["rom"] for x in res["gaps"])                    # the verdict can show how each word is read
    # Korean: hangul or Revised Romanization
    state.reset_for_tests()
    sid, iid, r = _apart("korean", 7, wrong=5)
    it = packs.item_index()[iid]
    L = state.get()["sessions"][sid]["listen"][iid]
    assert r["gaps"], r
    for g in r["gaps"]:
        forms = listening.gap_answers(it, g["line"], L["gaps"][str(g["line"])])
        assert listening.gapfill(sid, iid, g["line"], [f[0] for f in forms])["correct"]
        assert listening.gapfill(sid, iid, g["line"], [f[1] for f in forms])["correct"]
    # Mandarin: characters, pinyin with tone marks or tone numbers; a syllable with no tone is wrong, and flagged
    zh = packs.item_index()["zh-ls-01-a"]
    line = next(i for i, ln in enumerate(zh["lines"]) if ln["l2"] == "我是英国人。你呢？")
    idx, _carried = listening.gap_words(zh, line, ["She says 我是英国人."])
    forms = listening.gap_answers(zh, line, idx)[0]
    assert forms == ["英国人", "yīngguórén"]
    for given, want in (("英国人", (True, None)), ("yīngguórén", (True, None)), ("ying1 guo2 ren2", (True, None)), ("Yīngguó rén", (True, None)),
                        ("yingguoren", (True, "tone")), ("ying4guo2ren2", (False, None)), ("美国人", (False, None))):
        res = engine.check_typed(given, forms)
        assert (res["correct"], res["flag"]) == want, given
    assert engine.check_typed("shi", ["是", "shì"])["flag"] == "no_tone" and not engine.check_typed("shi", ["是", "shì"])["correct"]


def test_the_follow_ups_are_practice_and_never_touch_the_card():
    """Fill the gaps and the whole-line dictation read the conversation; nothing is scheduled, counted or logged."""
    sid, iid, r = _apart("spanish", 4, wrong=2)
    st = state.get()
    keep = ("cards", "days", "mistakes", "listen", "streak", "extra_new", "games", "words")
    before = copy.deepcopy({k: st[k] for k in keep})
    rec = copy.deepcopy(st["sessions"][sid])
    card = dict(st["cards"][iid])
    for g in r["gaps"]:
        assert listening.gapfill(sid, iid, g["line"], ["x"] * g["n"])["ok"]
        forms = listening.gap_answers(packs.item_index()[iid], g["line"], st["sessions"][sid]["listen"][iid]["gaps"][str(g["line"])])
        assert listening.gapfill(sid, iid, g["line"], [f[0] for f in forms])["correct"]
    for d in r["dictation"]:
        listening.dictation(sid, iid, d["line"], "no sé")
    assert {k: st[k] for k in keep} == before and st["cards"][iid] == card and st["sessions"][sid] == rec
    assert iid not in st["mistakes"] and st["listen"]["hard"] == {"apart": 1}
    # asking again changes nothing either: the same lines, the same gaps
    assert listening.hard(sid, iid, "apart")["gaps"] == r["gaps"] and st["sessions"][sid] == rec
    # the reading version (the card was never made) stays unmade
    state.reset_for_tests()
    _spanish()
    s = engine.build_special("read", "spanish-listen", now=T0)
    ex = s["exercises"][0]
    _play(s, ex, wrong=1)
    listening.reveal(s["session"], ex["item"])
    r = listening.hard(s["session"], ex["item"], "apart")
    assert listening.gapfill(s["session"], ex["item"], r["gaps"][0]["line"], ["x"] * r["gaps"][0]["n"])["ok"]
    assert ex["item"] not in state.get()["cards"]


def test_the_say_it_step_posts_nothing_and_nothing_ever_listens():
    """Saying the lines aloud is practice only: the step makes no request at all (so nothing can be graded,
    scheduled or counted), and no file of the app reaches for a microphone or speech recognition."""
    static = ROOT / "nereid" / "static"
    js = (static / "listening.js").read_text(encoding="utf-8")
    step = js[js.index("function sayAlong()"):js.index("/* ---------- 7: what made it hard")]
    assert "api(" not in step and "fetch(" not in step and "ctx.tally" not in step and "ctx.next" not in step
    assert "speakLine(" in step and "cast(lang, ex.speakers)" in step            # the player's cast of voices, line by line
    assert "gapFor(" in step and "Say it with them" in js and "canPlay()" in js   # a silence measured from the line; only with a voice
    for word in ("Replay this line", "Slower", "Pause", "Continue", "Stop and go back to the text"):
        assert word in step, word
    for path in sorted(static.glob("*.js")) + sorted(static.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        for word in ("SpeechRecognition", "getUserMedia", "mediaDevices", "MediaRecorder", "AudioWorklet"):
            assert word not in text, f"{path.name} uses {word}: nothing in the app listens"
    # the state has no place for it: the listening record is what it was
    assert set(state.blank()["listen"]) == {"last", "slow", "hard"} and listening.sanitize({"said": 4}) == {"last": {}, "slow": {}, "hard": {}}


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
    assert engine.test_info("spanish-listen")["ok"] is False and engine.placement_start("spanish-listen")["ok"] is False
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
    # fill the gaps: issued by "couldn't pick the words apart", graded word by word, the line given back with the verdict
    assert client.post("/api/listen/gaps", json={**body, "n": 0, "answer": ["x"]}).status_code == 400      # none issued yet
    apart = client.post("/api/listen/hard", json={**body, "what": "apart"}).json()
    assert apart["follow"] == "dictation" and apart["dictation"] and apart["gaps"]
    g = apart["gaps"][0]
    full = rev["lines"][g["line"]]["l2"]
    assert full not in str(apart) and len(g["text"]) == g["n"] + 1
    r = client.post("/api/listen/gaps", json={**body, "n": g["line"], "answer": ["zzz"] * g["n"]})
    assert r.status_code == 200 and not r.json()["correct"] and r.json()["l2"] == full and len(r.json()["gaps"]) == g["n"]
    right = [x["expected"] for x in r.json()["gaps"]]
    assert client.post("/api/listen/gaps", json={**body, "n": g["line"], "answer": right}).json()["correct"]
    assert client.post("/api/listen/gaps", json={**body, "n": g["line"], "answer": right[:-1]}).status_code == 400
    assert client.post("/api/listen/gaps", json={**body, "n": g["line"], "answer": " ".join(right)}).status_code == 400
    assert client.post("/api/listen/gaps", json={**body, "n": 99, "answer": right}).status_code == 400
    assert client.post("/api/listen/answer", json={**body, "item": "nope", "n": 0}).status_code == 400
    assert client.post("/api/session", json={"course": "spanish-listen", "voices": ["ja"]}).json()["exercises"] == [] or \
        not any(e["mode"] == "listening" for e in client.post("/api/session", json={"course": "spanish-listen", "voices": ["ja"]}).json()["exercises"])
    ov = client.get("/api/overview?voices=").json()
    assert next(c for c in ov["courses"] if c["id"] == "spanish-listen")["silent"]
    assert client.get("/listening.js").status_code == 200 and "'/listening.js'" in client.get("/sw.js").text


def test_a_b1_unit_waits_for_its_b1_course_unit_then_plays_through_the_routes():
    for lang, code in B1_CODES.items():
        first = B1_PACKS[lang][0]
        state.reset_for_tests()
        engine.enroll(lang)
        engine.enroll(f"{lang}-listen")
        _meet(f"{lang}-a1", 99)
        _meet(f"{lang}-a2", 99)
        _meet(f"{lang}-listen", 9)                                    # every A1 and A2 conversation has been heard
        c = next(c for c in engine.courses(T0) if c["id"] == f"{lang}-listen")
        assert c["hold"]["held"] and c["hold"]["unit"] == f"{code}-ls-10" and c["new_left"] == 0
        assert c["hold"]["after"]["unit"] == f"{code}3-{first}" and c["hold"]["after"]["level"] == "B1"
        s = client.post("/api/session", json={"course": f"{lang}-listen", "voices": [code]}).json()
        assert not any(e["mode"] == "listening" for e in s.get("exercises", []))
        _meet(f"{lang}-b1", int(first))                               # the learner reaches the unit's ``after``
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
    static = ROOT / "nereid" / "static"
    js = (static / "listening.js").read_text(encoding="utf-8")
    assert "from '/voices.js'" in js and "speakLine(" in js and "http://" not in js and "https://" not in js
    assert "Listening needs" in js and "Read it instead" in js and "not counted as listening" in js
    voices = (static / "voices.js").read_text(encoding="utf-8")
    assert "CANTONESE" in voices and "zh-(hk|mo)" in voices and "yue" in voices
    assert "u.onerror" in voices and "pitch" in voices                # a failed utterance is reported; one voice: a pitch shift
    shell = (static / "main.js").read_text(encoding="utf-8")
    assert "listen: 'Listening'" in shell and "kind=read" in shell


def test_the_listening_extras_use_the_shared_look_and_hold_their_buttons():
    static = ROOT / "nereid" / "static"
    css = (static / "main.css").read_text(encoding="utf-8")
    block = css[css.index("listening: a conversation heard"):css.index("play: the minigames")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block), "a hard-coded colour in the listening styles"
    for cls in (".ls-now", ".ls-you", ".ls-gapbar", ".ls-gapline", "input.ls-gap", ".ls-mk", ".ls-hole"):
        assert cls in block, cls
    # right and wrong are a shape and a mark as well as a colour: a solid ring and a tick, a dashed ring and a cross
    assert "input.ls-gap.ok { outline: 3px solid var(--good)" in block and "input.ls-gap.no { outline: 3px dashed var(--bad)" in block
    assert "var(--i-tick)" in block and "var(--i-cross)" in block
    assert "animation" not in block and "transition" not in block           # motion lives under the reduced-motion guard only
    js = (static / "listening.js").read_text(encoding="utf-8")
    assert "'/api/listen/gaps'" in js and "aria-label=\"Missing word" in js and "prefers-reduced-motion: reduce" in js
    assert js.count("held.forEach((o) => { o.disabled = true; });") >= 3     # the questions, the gaps, the whole line
    assert "role=\"status\" aria-live=\"polite\"" in js[js.index("function sayAlong()"):]      # whose turn it is, said to a screen reader


def test_the_play_page_uses_the_plain_tokens():
    static = ROOT / "nereid" / "static"
    css = (static / "main.css").read_text(encoding="utf-8")
    play = css[css.index("play: the minigames"):]
    defined = set(re.findall(r"(--[a-z-]+)\s*:", css))
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", play), "a hard-coded colour in the Play styles"
    assert set(re.findall(r"var\((--[a-z-]+)\)", css)) <= defined, "a token that is not defined"
    games = (static / "games.js").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{6}\b", games) and "g-after-miss" not in games and "azure" not in games


def test_a_c1_conversation_may_run_to_twenty_lines_and_a_b2_one_to_fourteen():
    """The validator lets a C1 conversation be longer (up to 20 lines); below C1 the most is still 14."""
    keep = ("id", "type", "title", "scene", "predict", "lines", "questions")
    base = {k: v for k, v in packs.get("french-listen")["units"][-1]["items"][0].items() if k in keep}
    longer = dict(base, lines=list(base["lines"]) + [dict(base["lines"][i % 2]) for i in range(20 - len(base["lines"]))])
    for level, extra, ok in (("C1", 20, True), ("B2", 15, False), ("C1", 21, False)):
        it = dict(longer, lines=list(longer["lines"])[:extra] if extra <= 20 else list(longer["lines"]) + [dict(base["lines"][0])])
        errs: list[str] = []
        packs._validate_listening(it, it["id"], "language", "fr", "listen", errs.append, level=level)
        assert (not any("needs 4-" in e for e in errs)) == ok, (level, extra, errs)
