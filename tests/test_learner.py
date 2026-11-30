"""What a beginner meets, exercised on small fixture packs: the placement test over characters and
conversations, the ladder of exercise forms, tones typed on a keyboard, and what is shown before it is asked."""
import textwrap

import pytest

from nereid import engine, packs, state

T0 = 1_800_000_000.0
DAY = 86400.0

ZH = textwrap.dedent("""
    id: learner-zh
    title: Learner Mandarin
    kind: language
    language: Mandarin
    lang: zh-CN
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

# A tiny Japanese track: a script unit (mostly kana), then two units of words, and a conversations add-on
# whose first unit uses the words of unit 2 and whose second uses the words of unit 3.
KANA = [("あ", "a"), ("い", "i"), ("う", "u"), ("え", "e"), ("お", "o"), ("か", "ka"), ("き", "ki"), ("く", "ku"), ("け", "ke"),
        ("こ", "ko"), ("さ", "sa"), ("し", "shi"), ("す", "su"), ("せ", "se"), ("そ", "so"), ("た", "ta"), ("ち", "chi"), ("つ", "tsu")]
JA = "\n".join([
    "id: learner-ja", "title: Learner Japanese — A1", "kind: language", "language: Japanese", "lang: ja-JP",
    "track: learnerja", "level: A1", "blurb: A tiny script course.", "units:",
    "  - id: lj-01", "    title: Kana", "    goal: I can read kana.", "    notes: Kana.", "    items:",
    *[f'      - {{id: lj-01-{r}, type: glyph, l2: "{k}", rom: {r}}}' for k, r in KANA],
    '      - {id: lj-01-w1, type: vocab, l2: "あい", rom: ai, l1: love}',
    '      - {id: lj-01-w2, type: vocab, l2: "かお", rom: kao, l1: face}',
    "  - id: lj-02", "    title: Things", "    goal: I can name things.", "    notes: Things.", "    items:",
    '      - {id: lj-02-a, type: vocab, l2: "ほん", rom: hon, l1: book}',
    '      - {id: lj-02-b, type: vocab, l2: "ねこ", rom: neko, l1: cat}',
    '      - {id: lj-02-c, type: vocab, l2: "いぬ", rom: inu, l1: dog}',
    '      - {id: lj-02-d, type: vocab, l2: "たべる", rom: taberu, l1: to eat}',
    '      - {id: lj-02-e, type: vocab, l2: "のむ", rom: nomu, l1: to drink}',
    '      - {id: lj-02-f, type: vocab, l2: "みる", rom: miru, l1: to see}',
    '      - {id: lj-02-g, type: vocab, l2: "よむ", rom: yomu, l1: to read}',
    '      - {id: lj-02-p, type: phrase, l2: "これ は ほん です。", rom: "Kore wa hon desu.", l1: This is a book.}',
    "  - id: lj-03", "    title: Places", "    goal: I can name places.", "    notes: Places.", "    items:",
    '      - {id: lj-03-a, type: vocab, l2: "えき", rom: eki, l1: station}',
    '      - {id: lj-03-b, type: vocab, l2: "みせ", rom: mise, l1: shop}',
    '      - {id: lj-03-c, type: vocab, l2: "どこ", rom: doko, l1: where}',
    '      - {id: lj-03-d, type: vocab, l2: "みち", rom: michi, l1: road}',
]) + "\n"
def _talk_unit(uid: str, title: str, lines: list[tuple[str, str, str, str]]) -> list[str]:
    """A conversation unit: four short dialogues over the same lines (a unit needs four items)."""
    out = [f"  - id: {uid}", f"    title: {title}", "    goal: I can talk.", "    notes: Talk.", "    items:"]
    for k in "abcd":
        out += [f"      - id: {uid}-{k}", "        type: dialogue", f"        title: {title} {k}", "        scene: Two people talk.",
                "        you: B", "        lines:"]
        out += [f'          - {{who: {who}, l2: "{l2}", rom: "{rom}", l1: "{l1}"}}' for who, l2, rom, l1 in lines * 2]
    return out


JA_TALK = "\n".join([
    "id: learner-ja-talk", "title: Learner Japanese — Conversations", "kind: language", "language: Japanese", "lang: ja-JP",
    "track: learnerja", "addon: talk", "blurb: Tiny conversations.", "units:",
    *_talk_unit("ljt-01", "Things", [("A", "これ は ほん です か。", "Kore wa hon desu ka.", "Is this a book?"),
                                     ("B", "これ は ほん です。", "Kore wa hon desu.", "This is a book.")]),
    *_talk_unit("ljt-02", "Places", [("A", "えき は どこ です か。", "Eki wa doko desu ka.", "Where is the station?"),
                                     ("B", "みせ は みち です。", "Mise wa michi desu.", "The shop is the road.")]),
]) + "\n"
KO = textwrap.dedent("""
    id: learner-ko
    title: Learner Korean
    kind: language
    language: Korean
    lang: ko-KR
    blurb: A tiny Hangul course.
    units:
      - id: lk-01
        title: Hangul
        goal: I can read.
        notes: Hangul.
        items:
          - {id: lk-01-a, type: glyph, l2: "ㅏ", rom: a}
          - {id: lk-01-eo, type: glyph, l2: "ㅓ", rom: eo}
          - {id: lk-01-o, type: glyph, l2: "ㅗ", rom: o}
          - {id: lk-01-u, type: glyph, l2: "ㅜ", rom: u}
          - {id: lk-01-i, type: glyph, l2: "ㅣ", rom: i}
          - {id: lk-01-g, type: glyph, l2: "ㄱ", rom: g}
          - {id: lk-01-n, type: glyph, l2: "ㄴ", rom: n}
          - {id: lk-01-m, type: glyph, l2: "ㅁ", rom: m}
          - {id: lk-01-s, type: glyph, l2: "ㅅ", rom: s}
          - {id: lk-01-p, type: phrase, l2: "저는 학생 이에요.", rom: "jeoneun haksaeng ieyo", l1: I am a student.}
""")


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    (tmp_path / "zh.yaml").write_text(ZH, encoding="utf-8")
    (tmp_path / "fr.yaml").write_text(FR, encoding="utf-8")
    (tmp_path / "ja.yaml").write_text(JA, encoding="utf-8")
    (tmp_path / "ja_talk.yaml").write_text(JA_TALK, encoding="utf-8")
    (tmp_path / "ko.yaml").write_text(KO, encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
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


# ---------------------------------------------------------------------------
# the second learner pass: same-session practice, wrong options from what was met, faster script
# units, conversations that wait for the course, typed returns after placement, kanji with readings
# ---------------------------------------------------------------------------
def _right(ex):
    it = packs.item_index()[ex["item"]]
    if ex["mode"] in ("type_l2", "listen", "build_l2"):
        return it["l2"]
    if ex["mode"] == "cloze_type":
        return it["answer"]
    if ex["mode"] == "glyph_type":
        return it["rom"]
    if ex["mode"] in engine.LIST_MODES:
        return engine.truth_list(it)
    return engine._truth(it, ex["mode"])


def _play(s, now, wrong=()):
    out = []
    for ex in s["exercises"]:
        if ex["mode"] != "intro":
            given = "zzz" if ex["item"] in wrong and not ex.get("echo") else _right(ex)
            out.append((ex, engine.answer(ex["item"], ex["mode"], given, session=s["session"], now=now)))
    return out


def test_a_new_item_comes_back_once_in_the_session_one_form_up_and_only_its_first_answer_counts():
    engine.enroll("learner-fr")
    s = engine.build_session("learner-fr", now=T0)
    exs = s["exercises"]
    new = [ex["item"] for ex in exs if ex["mode"] == "intro"]
    assert len(new) == 6
    echoes = [ex for ex in exs if ex.get("echo")]
    assert sorted(e["item"] for e in echoes) == sorted(new)
    for e in echoes:
        first = next(i for i, ex in enumerate(exs) if ex["item"] == e["item"] and ex["mode"] != "intro")
        assert exs[first]["mode"] in ("choose_l1", "cloze_choose")
        assert e["mode"] == {"vocab": "type_l2", "cloze": "cloze_type"}[e["type"]]       # choose, then type
        assert exs.index(e) - first >= 3                                                  # something else in between
    assert len([ex for ex in exs if ex["mode"] != "intro"]) == 2 * len(new)
    played = _play(s, T0)
    cards = state.get()["cards"]
    for ex, res in played:
        assert res["ok"] and res["correct"]
        if ex.get("echo"):
            assert "next_days" not in res                                   # practice: nothing scheduled
    assert all(cards[i]["reps"] == 1 and cards[i]["ok"] == 1 for i in new)
    assert state.get()["days"][engine.day_of(state.get(), T0)]["answers"] == len(new)
    fin = engine.finish_session(session=s["session"], now=T0 + 60)
    assert fin["counted"]
    # a long script unit: the echoes are capped, so the session stays a sensible length
    engine.enroll("learner-ja")
    s2 = engine.build_session("learner-ja", now=T0)
    assert sum(1 for ex in s2["exercises"] if ex.get("echo")) == engine.ECHO_MAX
    assert all(ex["mode"] == "glyph_type" for ex in s2["exercises"] if ex.get("echo"))
    # a sentence is built from tiles on its second look, not typed cold
    assert engine._echo_mode(packs.item_index()["lj-02-p"], packs.get("learner-ja")) == "build_l2"
    assert engine._echo_mode(packs.item_index()["lz-01-talk"], packs.get("learner-zh")) is None


def test_wrong_options_come_from_what_the_learner_has_met_and_characters_stay_in_their_class():
    pack = packs.get("learner-ja")
    index = packs.item_index()
    engine.enroll("learner-ja")
    # nothing met yet: a vowel is set against the other vowels of its unit, never a consonant row
    for seed in range(12):
        ex = engine.build_exercise(index["lj-01-a"], "glyph_choose", pack, seed)
        assert set(ex["choices"]) <= {"a", "i", "u", "e", "o"} and len(ex["choices"]) == 4
        ex = engine.build_exercise(index["lj-01-ka"], "glyph_pick", pack, seed)
        assert not set(ex["choices"]) & set("あいうえお") and len(ex["choices"]) == 4
        assert ex == engine.build_exercise(index["lj-01-ka"], "glyph_pick", pack, seed)       # the same issue, the same options
    # words: only book and cat have been met, so they are offered before any unit neighbour
    for iid in ("lj-02-a", "lj-02-b"):
        engine.answer(iid, "choose_l1", index[iid]["l1"], now=T0)
    for seed in range(12):
        ex = engine.build_exercise(index["lj-02-c"], "choose_l1", pack, seed)
        assert {"book", "cat"} <= set(ex["choices"]), ex["choices"]
    # like with like: once verbs are met, a verb is set against verbs
    for iid in ("lj-02-c", "lj-02-d", "lj-02-e", "lj-02-f", "lj-02-g"):
        engine.answer(iid, "choose_l1", index[iid]["l1"], now=T0)
    for seed in range(12):
        ex = engine.build_exercise(index["lj-02-d"], "choose_l1", pack, seed)
        assert set(ex["choices"]) == {"to eat", "to drink", "to see", "to read"}
    # a character of a later unit is never an option for a learner who has not met it
    ko, kp = packs.item_index(), packs.get("learner-ko")
    for seed in range(12):
        ex = engine.build_exercise(ko["lk-01-a"], "glyph_pick", kp, seed)
        assert set(ex["choices"]) <= set("ㅏㅓㅗㅜㅣ")                    # vowels against vowels
        ex = engine.build_exercise(ko["lk-01-g"], "glyph_choose", kp, seed)
        assert set(ex["choices"]) == {"g", "n", "m", "s"}
    assert engine.glyph_class(ko["lk-01-a"]) == "ko-v" and engine.glyph_class(ko["lk-01-g"]) == "ko-c"
    assert engine.glyph_class(index["lj-01-a"]) == "hira-v" and engine.glyph_class(index["lj-01-ka"]) == "hira-c"
    # in a session, the words introduced together are each other's wrong options
    state.reset_for_tests()
    engine.enroll("learner-fr")
    s = engine.build_session("learner-fr", now=T0)
    new = {packs.item_index()[ex["item"]]["l1"] for ex in s["exercises"] if ex["mode"] == "intro" and ex["type"] == "vocab"}
    for ex in s["exercises"]:
        if ex["mode"] == "choose_l1":
            assert set(ex["choices"]) <= new


def test_an_option_is_never_another_accepted_answer_or_a_word_of_the_same_meaning():
    pack = packs.get("learner-fr")
    index = packs.item_index()
    it = dict(index["lf-01-a"], alt=["salut"])              # "salut" is accepted for this item: it cannot be offered as wrong
    twin = dict(index["lf-01-c"], l1="hello")               # another word glossed "hello" would be a second right answer
    unit = pack["units"][0]
    saved = list(unit["items"])
    try:
        unit["items"] = [it if o["id"] == "lf-01-a" else twin if o["id"] == "lf-01-c" else o for o in saved]
        for seed in range(20):
            ex = engine.build_exercise(it, "choose_l2", pack, seed)
            assert "salut" not in ex["choices"] and "bonsoir" not in ex["choices"] and "bonjour" in ex["choices"]
        unit["items"] = [it if o["id"] == "lf-01-a" else o for o in saved]
        for seed in range(20):
            ex = engine.build_exercise(unit["items"][3], "choose_l1", pack, seed)     # salut: "hello" is its other gloss
            assert "hello" not in ex["choices"]
    finally:
        unit["items"] = saved


def test_characters_of_a_script_unit_count_half_so_sixteen_fit_in_a_day_of_eight():
    engine.enroll("learner-ja")
    assert engine.script_unit(packs.get("learner-ja")["units"][0]) and not engine.script_unit(packs.get("learner-ja")["units"][1])
    ov = engine.overview(now=T0)
    t = next(x for x in ov["tracks"] if x["id"] == "learnerja")
    assert t["new_left"] == 16 and t["new_chars"] == 16 and ov["today"]["new_chars"] == 16
    s = engine.build_session("learner-ja", now=T0)
    new = [ex["item"] for ex in s["exercises"] if ex["mode"] == "intro"]
    assert len(new) == 16 and all(packs.item_index()[i]["type"] == "glyph" for i in new)
    _play(s, T0)
    day = state.get()["days"][engine.day_of(state.get(), T0)]
    assert day["new_by_course"]["learner-ja"] == 16 and day["half_by_course"]["learner-ja"] == 16
    assert state.sanitize(dict(state.get()))["days"][engine.day_of(state.get(), T0)]["half_by_course"] == {"learner-ja": 16}
    assert engine.course_stats(state.get(), packs.get("learner-ja"), T0)["new_left"] == 0        # the day's 8 are spent
    assert not [ex for ex in engine.build_session("learner-ja", now=T0 + 600)["exercises"] if ex["mode"] == "intro"]
    # the next day: the last two characters (one place), then words at full weight: 2 + 2 + 5
    st = engine.course_stats(state.get(), packs.get("learner-ja"), T0 + DAY)
    assert st["new_left"] == 9 and st["new_chars"] == 2
    # a course without script units is untouched: 8 is 8
    engine.enroll("learner-fr")
    assert engine.course_stats(state.get(), packs.get("learner-fr"), T0)["new_left"] == 6
    assert engine.course_stats(state.get(), packs.get("learner-fr"), T0)["new_chars"] == 0


def test_a_conversation_unit_waits_for_its_course_unit_or_for_start_anyway():
    talk, track = packs.get("learner-ja-talk"), packs.tracks()["learnerja"]
    after = engine.talk_after(talk, track)
    assert after["ljt-01"]["unit"] == "lj-02" and after["ljt-01"]["n"] == 2 and after["ljt-01"]["level"] == "A1"
    assert after["ljt-02"]["unit"] == "lj-03"
    engine.enroll("learner-ja")
    engine.enroll("learner-ja-talk")
    cs = engine.course_stats(state.get(), talk, T0)
    assert cs["hold"]["held"] and cs["hold"]["unit"] == "ljt-01" and cs["new_left"] == 0
    assert cs["units"][0]["after"]["title"] == "Things"
    assert not [ex for ex in engine.build_session("learner-ja-talk", now=T0)["exercises"] if ex["mode"] == "intro"]
    # "start anyway" opens that unit (and survives a save and load); the next one still waits
    assert engine.talk_open("learner-ja-talk", "nope")["ok"] is False
    assert engine.talk_open("learner-ja-talk", "ljt-01")["ok"]
    assert state.sanitize(dict(state.get()))["talk_open"] == ["ljt-01"]
    cs = engine.course_stats(state.get(), talk, T0)
    assert not cs["hold"]["held"] and cs["new_left"] == 4
    s = engine.build_session("learner-ja-talk", now=T0)
    assert [ex["item"] for ex in s["exercises"] if ex["mode"] == "intro"] == [f"ljt-01-{k}" for k in "abcd"]
    _play(s, T0)
    cs = engine.course_stats(state.get(), talk, T0 + DAY)
    assert cs["hold"]["held"] and cs["hold"]["unit"] == "ljt-02"
    # it opens by itself once the course unit it follows has been introduced
    now = T0 + DAY
    for u in packs.get("learner-ja")["units"]:
        for it in u["items"]:
            engine.answer(it["id"], "glyph_choose" if it["type"] == "glyph" else "choose_l1", it.get("rom") if it["type"] == "glyph" else it["l1"], now=now)
    cs = engine.course_stats(state.get(), talk, now)
    assert not cs["hold"]["held"] and cs["new_left"] == 4
    # a learner who takes only the conversations is never held
    state.reset_for_tests()
    engine.enroll("learner-ja-talk")
    assert not engine.course_stats(state.get(), talk, T0)["hold"]["held"]


def test_build_tiles_carry_their_romanisation():
    assert engine.tile_roms("你好吗？", "nǐ hǎo ma?", "zh-CN") == ["nǐ", "hǎo", "ma"]
    assert engine.tile_roms("晚安", "wǎn'ān", "zh-CN") == ["wǎn", "ān"]
    assert engine.tile_roms("这是我第一次来北京。", "Zhè shì wǒ dì-yī cì lái Běijīng.", "zh-CN")[3:6] == ["dì", "yī", "cì"]
    # pinyin as it is spelled: no syllable mid-word starts with a vowel (rè-nao, never rèn-ao), r ends an erhua word
    assert engine.tile_roms("热闹", "rènao", "zh-CN") == ["rè", "nao"]
    assert engine.tile_roms("可能", "kěnéng", "zh-CN") == ["kě", "néng"]
    assert engine.tile_roms("难过", "nánguò", "zh-CN") == ["nán", "guò"]
    assert engine.tile_roms("我在这儿等着。", "Wǒ zài zhèr děng zhe.", "zh-CN") == ["wǒ", "zài", "zhè", "r", "děng", "zhe"]
    assert engine.tile_roms("西安", "Xī'ān", "zh-CN") == ["xī", "ān"]
    assert engine.tile_roms("没关系", "méi guānxi", "zh-CN") == ["méi", "guān", "xi"]
    assert engine.tile_roms("对不起", "duìbuqǐ", "zh-CN") == ["duì", "bu", "qǐ"]
    assert engine.tile_roms("これ は ほん です。", "Kore wa hon desu.", "ja-JP") == ["kore", "wa", "hon", "desu"]
    assert engine.tile_roms("저는 학생 이에요.", "jeoneun haksaeng ieyo", "ko-KR") == ["jeoneun", "haksaeng", "ieyo"]
    assert engine.tile_roms("bonjour à tous", "", "fr-FR") == []
    ex = engine.build_exercise(packs.item_index()["lz-01-c"], "build_l2", packs.get("learner-zh"), 1)
    assert len(ex["bank_rom"]) == len(ex["bank"])
    assert dict(zip(ex["bank"], ex["bank_rom"]))["你"] == "nǐ" and all(ex["bank_rom"][i] for i, t in enumerate(ex["bank"]) if t in "你好吗")
    ex = engine.build_exercise(packs.item_index()["lj-02-p"], "build_l2", packs.get("learner-ja"), 1)
    assert dict(zip(ex["bank"], ex["bank_rom"]))["ほん"] == "hon"
    dlg = engine.build_exercise(packs.item_index()["ljt-01-a"], "dialogue_build", packs.get("learner-ja-talk"), 1)
    mine = next(ln for ln in dlg["lines"] if ln["mine"])
    assert dict(zip(mine["bank"], mine["bank_rom"]))["です"] == "desu"
    assert "bank_rom" not in engine.build_exercise(packs.item_index()["lf-01-a"], "choose_l1", packs.get("learner-fr"), 1)


def test_items_skipped_by_placement_come_back_typed_first():
    engine.enroll("learner-fr")
    p = engine.placement_start("learner-fr", now=T0)
    index = packs.item_index()
    answers = [index[q["item"]]["answer" if q["type"] == "cloze" else "l2"] for q in p["questions"]]
    res = engine.placement_answer(p["placement"], answers, now=T0)
    assert res["done"] and res["placed"] == 6
    pack = packs.get("learner-fr")
    cards = state.get()["cards"]
    assert all(cards[i].get("placed") for i in cards)
    assert engine._mode_for(index["lf-01-a"], cards["lf-01-a"], pack) == "type_l2"
    assert engine._mode_for(index["lf-01-e"], cards["lf-01-e"], pack) == "cloze_type"
    s = engine.build_session("learner-fr", now=T0 + 20 * DAY)
    assert s["exercises"] and all(ex["mode"] in ("type_l2", "cloze_type") for ex in s["exercises"])
    assert not any(ex.get("echo") for ex in s["exercises"])
    _play(s, T0 + 20 * DAY)
    assert not any(c.get("placed") for c in cards.values())           # the typed check has been made
    assert engine._mode_for(index["lf-01-a"], cards["lf-01-a"], pack) == "type_l2"
    # a character skipped by placement is read cold on its return
    assert engine._mode_for(index["lz-01-g1"], {"reps": 1, "s": 5.0, "placed": True}, packs.get("learner-zh")) == "glyph_type"


def test_number_drills_take_a_range_and_default_to_what_the_course_has_reached():
    import random

    from nereid import drills, drills_num
    assert [r["id"] for r in drills.options("fr")["num"]["ranges"]] == ["100", "1000", "any"]
    assert drills.options("fr")["num"]["range"] == "100"                   # nothing met: small numbers
    for top, limit in (("100", 100), ("1000", 1000)):
        make = drills_num.make("fr", random.Random(5), ["read"], top)
        qs = [make() for _ in range(200)]
        assert all(int(q["a"][0]) < limit for q in qs)
        assert top == "100" or any(int(q["a"][0]) >= 100 for q in qs)
    make = drills_num.make("fr", random.Random(5), ["read"])
    assert any(int(make()["a"][0]) >= 1000 for _ in range(200))
    for lang in ("es", "zh", "ja", "ko"):
        make = drills_num.make(lang, random.Random(3), ["read"], "100")
        assert all(int(make()["a"][0]) < 100 for _ in range(100)), lang
    d = drills.start("num-fr", seed=4, opts={"kinds": ["read"], "size": 20})
    assert d["ok"] and all(int(q["a"][0]) < 100 for q in drills._open[d["drill"]]["qs"])
    # the course has taught "a hundred": the default widens; "a thousand": any size
    unit = packs.get("learner-fr")["units"][0]
    saved = list(unit["items"])
    try:
        unit["items"] = saved + [{"id": "lf-01-cent", "type": "vocab", "l2": "cent", "l1": "a hundred", "unit": "lf-01", "pack": "learner-fr", "alt": []},
                                 {"id": "lf-01-mille", "type": "vocab", "l2": "mille", "l1": "a thousand", "unit": "lf-01", "pack": "learner-fr", "alt": []}]
        state.get()["cards"]["lf-01-cent"] = {"reps": 1, "s": 1.0, "d": 5.0, "due": T0, "last": T0}
        assert drills.reached_range("fr") == "1000"
        state.get()["cards"]["lf-01-mille"] = {"reps": 1, "s": 1.0, "d": 5.0, "due": T0, "last": T0}
        assert drills.reached_range("fr") == "any"
    finally:
        unit["items"] = saved


def test_a_kanji_spelling_is_shown_with_its_kana_reading_and_accepted_as_an_answer():
    """``l2_k`` / ``ex_k`` (optional, Japanese): the item's word and example written with kanji. The kanji is
    the main line and the kana its reading; typed answers are graded as before, and the kanji form counts."""
    pack = packs.get("learner-ja")
    plain = packs.item_index()["lj-02-a"]
    it = dict(plain, l2_k="本", ex="ほん を よむ。", ex_k="本 を 読む。", ex_rom="Hon o yomu.", ex_l1="I read a book.")
    unit = pack["units"][1]
    saved = list(unit["items"])
    try:
        unit["items"] = [it if o["id"] == it["id"] else o for o in saved]
        card = engine.build_exercise(it, "intro", pack, 1)["card"]
        assert card["l2"] == "ほん" and card["l2_k"] == "本" and card["ex_k"] == "本 を 読む。" and card["ex"] == "ほん を よむ。"
        ex = engine.build_exercise(it, "choose_l1", pack, 1)
        assert ex["prompt"] == "ほん" and ex["prompt_k"] == "本" and ex["say"] == "ほん"
        other = engine.build_exercise(unit["items"][1], "choose_l2", pack, 1, met={o["id"] for o in unit["items"]})
        for seed in range(2, 12):
            if "ほん" in other["choices"]:
                break
            other = engine.build_exercise(unit["items"][1], "choose_l2", pack, seed, met={o["id"] for o in unit["items"]})
        assert other["choices_k"] == {"ほん": "本"}                      # an option shows its kanji; the answer sent is still the kana
        for typed in ("ほん", "hon", "本"):
            assert engine.check(it, "type_l2", typed)["correct"], typed
        assert not engine.check(it, "type_l2", "ねこ")["correct"]
        assert engine.check(it, "type_l2", "zzz")["expected"] == "ほん"
        x = engine._explain(it)
        assert x["l2_k"] == "本" and x["ex_k"] == "本 を 読む。" and x["l2"] == "ほん"
        # the kanji form is never offered as a wrong option for its own item
        assert "本" not in engine.build_exercise(it, "choose_l2", pack, 1)["choices"]
        # absent: nothing changes
        ex0 = engine.build_exercise(plain, "choose_l1", pack, 1)
        assert "prompt_k" not in ex0 and "l2_k" not in engine._public_item(plain) and "l2_k" not in engine._explain(plain)
        assert engine._accepted(plain) == ["ほん", "hon"]
    finally:
        unit["items"] = saved
