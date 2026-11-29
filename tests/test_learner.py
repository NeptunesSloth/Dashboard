"""What a beginner meets, exercised on small fixture packs: the placement test over characters and
conversations, the ladder of exercise forms, tones typed on a keyboard, and what is shown before it is asked."""
import textwrap

import pytest

from sect_academy import engine, packs, state

T0 = 1_800_000_000.0
DAY = 86400.0

ZH = textwrap.dedent("""
    id: learner-zh
    title: Learner Mandarin
    kind: language
    language: Mandarin
    lang: zh-CN
    hall: tongues_west
    blurb: A tiny script course.
    units:
      - id: lz-01
        title: One
        goal: I can greet.
        notes: "Say **hello**."
        items:
          - {id: lz-01-g1, type: glyph, l2: "你", rom: "nǐ", l1: "you"}
          - {id: lz-01-g2, type: glyph, l2: "好", rom: "hǎo", l1: "good"}
          - {id: lz-01-g3, type: glyph, l2: "我", rom: "wǒ", l1: "I"}
          - {id: lz-01-g4, type: glyph, l2: "绿", rom: "lǜ", l1: "green"}
          - {id: lz-01-a, type: vocab, l2: "你好", rom: "nǐ hǎo", l1: hello}
          - {id: lz-01-b, type: vocab, l2: "旅游", rom: "lǚyóu", l1: to travel}
          - {id: lz-01-c, type: phrase, l2: "你好吗？", rom: "nǐ hǎo ma?", l1: "How are you?"}
          - {id: lz-01-d, type: vocab, l2: "绿色", rom: "lǜsè", l1: green (the colour)}
          - id: lz-01-talk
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

FR = textwrap.dedent("""
    id: learner-fr
    title: Learner French
    kind: language
    language: French
    lang: fr-FR
    hall: tongues_west
    blurb: A tiny course.
    units:
      - id: lf-01
        title: One
        goal: I can greet.
        notes: Hello.
        items:
          - {id: lf-01-a, type: vocab, l2: bonjour, l1: hello}
          - {id: lf-01-b, type: vocab, l2: merci, l1: thank you}
          - {id: lf-01-c, type: vocab, l2: bonsoir, l1: good evening}
          - {id: lf-01-d, type: vocab, l2: salut, l1: hi}
          - {id: lf-01-e, type: cloze, text: "Je ___ ici.", answer: suis, l1: I am here.}
          - {id: lf-01-f, type: cloze, text: "Tu ___ ici.", answer: es, l1: You are here.}
""")


@pytest.fixture(autouse=True)
def academy(tmp_path, monkeypatch):
    (tmp_path / "zh.yaml").write_text(ZH, encoding="utf-8")
    (tmp_path / "fr.yaml").write_text(FR, encoding="utf-8")
    monkeypatch.setenv("SECT_ACADEMY_FILE", ":memory:")
    monkeypatch.setattr(packs, "PACK_DIR", tmp_path)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    packs.load_all(force=True)
    state.reset_for_tests()


def test_placement_asks_characters_and_conversation_lines_as_typed_questions():
    """A character used to be handed to the page as mode "glyph": no prompt, no choices, and the test would
    not draw. Every placement question must be one the page can ask and the engine can grade."""
    engine.enroll("learner-zh")
    modes = set()
    for _ in range(40):                                   # the sample is random: draw until every kind was seen
        p = engine.placement_start("learner-zh", now=T0)
        for q in p["questions"]:
            modes.add(q["mode"].split(":")[0])
            it = packs.item_index()[q["item"]]
            assert q.get("prompt") and q.get("ask"), q
            assert not engine.check(it, q["mode"], "zzz").get("error"), q["mode"]
            if q["type"] == "glyph":
                assert q["mode"] == "glyph_type" and q["prompt"] == it["l2"]
                assert engine.check(it, q["mode"], it["rom"])["correct"]
    assert modes == {"glyph_type", "type_l2", "line"}


def test_a_miss_does_not_climb_the_ladder_of_exercise_forms():
    """Choose the meaning, choose the word, then type it: each step is earned by a right answer. A word
    failed as a choice must not be asked typed from memory next."""
    engine.enroll("learner-fr")
    pack = packs.get("learner-fr")
    it = packs.item_index()["lf-01-a"]
    card = lambda: state.get()["cards"].get("lf-01-a")       # noqa: E731
    assert engine._mode_for(it, card(), pack) == "choose_l1"
    engine.answer("lf-01-a", "choose_l1", "thank you", now=T0)                       # wrong
    assert card()["reps"] == 1 and card()["ok"] == 0
    assert engine._mode_for(it, card(), pack) == "choose_l1"                         # still the first step
    engine.answer("lf-01-a", "choose_l1", "hello", now=T0 + 60)                      # right
    assert card()["ok"] == 1 and engine._mode_for(it, card(), pack) == "choose_l2"
    engine.answer("lf-01-a", "choose_l2", "merci", now=T0 + DAY)                     # wrong: stays
    assert engine._mode_for(it, card(), pack) == "choose_l2"
    engine.answer("lf-01-a", "choose_l2", "bonjour", now=T0 + DAY + 60)
    assert card()["ok"] == 2 and engine._mode_for(it, card(), pack) == "type_l2"
    # a cloze is chosen until it has been chosen right
    cz = packs.item_index()["lf-01-e"]
    engine.answer("lf-01-e", "cloze_choose", "es", now=T0)
    assert engine._mode_for(cz, state.get()["cards"]["lf-01-e"], pack) == "cloze_choose"
    engine.answer("lf-01-e", "cloze_choose", "suis", now=T0 + 60)
    assert engine._mode_for(cz, state.get()["cards"]["lf-01-e"], pack) == "cloze_type"
    # older saves have no count: reviews less lapses stands in, and the count survives a save and load
    assert engine._rung({"reps": 3, "lapses": 1}) == 2 and engine._rung({"reps": 2}) == 2 and engine._rung(None) == 0
    assert engine._rung({"reps": 2, "ok": 9}) == 2
    kept = state._clean_cards({"x": {"s": 2.0, "d": 5.0, "reps": 3, "ok": 2}, "y": {"s": 2.0, "d": 5.0, "reps": 3}})
    assert kept["x"]["ok"] == 2 and "ok" not in kept["y"]
    assert engine._pin_mode(0) == "pic_drag" and engine._pin_mode(2, 1) == "pic_tap" and engine._pin_mode(2, 2) == "type_l2"


def test_pinyin_typed_with_v_for_u_umlaut_and_a_missing_tone_is_named():
    ix = packs.item_index()
    travel, green, colour, you = ix["lz-01-b"], ix["lz-01-g4"], ix["lz-01-d"], ix["lz-01-g1"]
    ok = lambda it, mode, a: engine.check(it, mode, a)          # noqa: E731
    assert ok(travel, "type_l2", "lv3you2")["correct"] and ok(travel, "type_l2", "lv3you2")["flag"] is None
    for a in ("lvyou", "lüyou", "luyou"):                       # no tones at all: a slip, however ü was typed
        assert ok(travel, "type_l2", a)["correct"] and ok(travel, "type_l2", a)["flag"] == "tone", a
    assert ok(colour, "type_l2", "lvse")["flag"] == "tone"
    assert not ok(travel, "type_l2", "lv2you2")["correct"]      # a wrong tone is still the wrong word
    # one short syllable without its tone is wrong, and the answer says what was missing
    for it, a in ((you, "ni"), (green, "lv"), (green, "lü")):
        r = ok(it, "glyph_type", a)
        assert not r["correct"] and r["flag"] == "no_tone", a
    assert ok(you, "glyph_type", "na")["flag"] is None and ok(you, "glyph_type", "ni2")["flag"] is None
    assert ok(green, "glyph_type", "lv4")["correct"]
    # a wrong answer flagged this way is graded Again like any other
    engine.enroll("learner-zh")
    res = engine.answer("lz-01-g1", "glyph_type", "ni", now=T0)
    assert not res["correct"] and res["flag"] == "no_tone" and res["next_days"] == 0


def test_mandarin_instructions_say_how_a_tone_is_typed():
    pack, ix = packs.get("learner-zh"), packs.item_index()
    assert "ni3" in engine.build_exercise(ix["lz-01-g1"], "glyph_type", pack, 1)["ask"]
    assert "ni3 hao3" in engine.build_exercise(ix["lz-01-a"], "type_l2", pack, 1)["ask"]
    assert "ni3 hao3" in engine.build_exercise(ix["lz-01-a"], "listen", pack, 1)["ask"]
    fr = packs.get("learner-fr")
    assert engine.build_exercise(ix["lf-01-a"], "type_l2", fr, 1)["ask"] == "Type it in French"
    # one word spelled from its characters is not "a sentence"
    assert engine.build_exercise(ix["lz-01-b"], "build_l2", pack, 1)["ask"] == "Put its characters in order"
    assert engine.build_exercise(ix["lz-01-c"], "build_l2", pack, 1)["ask"] == "Build the sentence"


def test_the_mistakes_list_shows_a_character_and_its_reading():
    engine.enroll("learner-zh")
    engine.answer("lz-01-g1", "glyph_type", "x", now=T0)
    row = engine.mistakes()["items"][0]
    assert row["prompt"] == "你" and row["expected"] == "nǐ"


def test_a_new_conversation_is_read_through_before_it_is_rehearsed():
    engine.enroll("learner-zh")
    st = state.get()
    for iid in [i for i in packs.item_index() if i.startswith("lz-01-") and i != "lz-01-talk"]:
        engine.answer(iid, engine._mode_for(packs.item_index()[iid], None, packs.get("learner-zh")), "x", now=T0)
    s = engine.build_session(now=T0 + 3 * DAY)
    exs = s["exercises"]
    at = next(i for i, e in enumerate(exs) if e["item"] == "lz-01-talk")
    intro, play = exs[at], exs[at + 1]
    assert intro["mode"] == "intro" and intro["card"]["type"] == "dialogue"
    assert [ln["l2"] for ln in intro["card"]["lines"]] == ["你好！", "你好！", "你好吗？", "我很好。"]      # both parts, to read
    assert play["item"] == "lz-01-talk" and play["mode"] == "dialogue_build"                              # then your part, at once
    assert all("l2" not in ln for ln in play["lines"] if ln["mine"])
    # once met, it is rehearsed without the read-through
    engine.answer("lz-01-talk", "dialogue_build", ["你 好", "我 很 好"], session=s["session"], now=T0 + 3 * DAY)
    assert "lz-01-talk" in st["cards"]
    again = engine.build_session(now=T0 + 30 * DAY)["exercises"]
    assert [e["mode"] for e in again if e["item"] == "lz-01-talk"] == ["dialogue_build"]


def test_cloze_options_share_one_case_so_a_capital_never_gives_the_answer_away():
    cz = lambda text, answer: {"id": "x", "type": "cloze", "text": text, "answer": answer, "unit": "lf-01", "l1": "…"}      # noqa: E731
    start, after, mid, name = cz("___ ici.", "je"), cz("¿___ vives?", "Dónde"), cz("Tu ___ ici.", "es"), cz("Je vais à ___.", "Paris")
    assert engine._cloze_case(start, "tu") == "Tu" and engine._cloze_case(after, "porque") == "Porque"
    assert engine._cloze_case(mid, "Suis") == "suis" and engine._cloze_case(name, "Lyon") == "Lyon"
    assert engine.fill_cloze(start) == "Je ici." and engine.fill_cloze(after) == "¿Dónde vives?" and engine.fill_cloze(mid) == "Tu es ici."
    assert engine.fill_cloze(cz("¿Mi maleta? ___ tengo aquí.", "la")) == "¿Mi maleta? La tengo aquí."
    pack, it = packs.get("learner-fr"), dict(packs.item_index()["lf-01-e"])
    it.update(text="___ suis ici.", answer="je")                       # a sentence-initial blank, stored in lower case
    ex = engine.build_exercise(it, "cloze_choose", pack, 1)
    assert "Je" in ex["choices"] and all(c[:1].isupper() for c in ex["choices"]) and ex["sub"] == "I am here."
    r = engine.check(it, "cloze_choose", "Je")
    assert r["correct"] and r["expected"] == "Je" and r["expected"] in ex["choices"]     # the page lights the option by this text
    assert not engine.check(it, "cloze_choose", "Es")["correct"]
    assert engine.check(it, "cloze_type", "je")["correct"] and engine.check(it, "cloze_type", "Je")["correct"]
    # the English line travels with every form of a cloze question
    real = packs.item_index()["lf-01-f"]
    for mode in ("cloze_choose", "cloze_type"):
        assert engine.build_exercise(real, mode, pack, 1)["sub"] == "You are here."


def test_tone_numbers_inside_a_word_with_a_neutral_syllable_left_unnumbered():
    """ge1bozhou3: the middle syllable is neutral and carries no number. The 3 belongs to zhou, not to
    the first vowel of "bozhou". A wrong or misplaced tone is still wrong."""
    tm = engine._tone_marks
    assert tm("ge1bozhou3") == "gēbozhǒu" and tm("ge1bo5zhou3") == "gēbozhǒu" and tm("ge1 bo zhou3") == "gē bo zhǒu"
    assert tm("ma1ma") == "māma" and tm("xie4xie") == "xièxie" and tm("peng2you") == "péngyou"
    assert tm("lv4 xiong2 liu2 gui4 er2 nv3 hao3 shui3 dui4 jiu3 xue2") == "lǜ xióng liú guì ér nǚ hǎo shuǐ duì jiǔ xué"
    acc = ["胳膊肘", "gēbozhǒu"]
    for a in ("ge1bozhou3", "ge1bo5zhou3", "ge1 bo zhou3", "gēbozhǒu"):
        r = engine.check_typed(a, acc)
        assert r["correct"] and r["flag"] is None, a
    for a in ("ge1bo3zhou3", "ge2bozhou3", "ge1bozhou4", "gebo1zhou3"):
        assert not engine.check_typed(a, acc)["correct"], a
    assert not engine.check_typed("baba4", ["爸爸", "bàba"])["correct"]          # the 4 is on the wrong syllable
    assert engine.check_typed("ba4ba", ["爸爸", "bàba"])["correct"]
