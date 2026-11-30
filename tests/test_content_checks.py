"""Mechanical checks on the language courses, one language at a time: what the answer key says is right
must grade as right, a multiple-choice question must have one right option, and the house rules of each
writing system hold (¿…? in Spanish, the space before ? ! in French, the article that matches the noun;
for Chinese, Japanese and Korean, the romanisation: it is shown to the learner and accepted as an answer).

To put another language under these checks, add it to ``LANGS`` with the rules that apply to it. The
checks every language gets are the ``test_*`` functions with no rule name in their ``_needs`` call.
"""
import re

import pytest

from sect_academy import engine, packs

# language code (the first part of a pack's ``lang``) -> the extra rules checked for it
LANGS = {
    "es": {"spaced_words", "cloze_case", "inverted_marks", "article_gender"},
    "fr": {"spaced_words", "cloze_case", "space_before_marks", "article_gender"},
    "zh": {"romanised", "pinyin"},
    "ja": {"romanised", "romaji", "alt_romanised", "kanji_spelling"},
    "ko": {"romanised", "revised_romanization", "alt_romanised"},
}
SEEDS = range(3)                 # each choice question is built this many times


def _packs(lang: str) -> list[dict]:
    return [p for p in packs.load_all().values()
            if p.get("kind") == "language" and not p.get("personal") and str(p.get("lang", ""))[:2] == lang]


def _items(lang: str):
    for p in _packs(lang):
        for u in p["units"]:
            for it in u["items"]:
                yield p, it


def _needs(lang: str, rule: str) -> None:
    if rule not in LANGS[lang]:
        pytest.skip(f"{rule} is not a rule of {lang}")


def _sentences(it: dict):
    """Every piece of the language a learner reads or must type for an item: (where, text)."""
    for k in ("l2", "ex"):
        if isinstance(it.get(k), str):
            yield k, it[k]
    if it["type"] == "cloze":
        yield "cloze", engine.fill_cloze(it)
    for a in it.get("alt") or []:
        yield "alt", a
    for i, ln in enumerate(it.get("lines") or []):
        yield f"line {i}", ln["l2"]
        for a in ln.get("alt") or []:
            yield f"line {i} alt", a


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_there_is_something_to_check(lang):
    assert sum(1 for _ in _items(lang)) > 500


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_the_key_and_every_alternative_grade_as_correct(lang):
    """Typed exactly as written, the answer and each listed alternative are right, with no slip flagged."""
    bad = []
    for _p, it in _items(lang):
        t = it["type"]
        if t in ("vocab", "phrase", "pin"):
            for mode in sorted(engine._MODES[t] & {"type_l2", "listen", "build_l2"}):
                for a in engine._accepted(it):
                    r = engine.check(it, mode, a)
                    if not r["correct"] or r["flag"]:
                        bad.append((it["id"], mode, a, r["flag"]))
            r = engine.check(it, "type_l2", " ".join(engine._tiles(it["l2"])))     # the tiles, put in order
            if not r["correct"] or r["flag"]:
                bad.append((it["id"], "tiles", it["l2"], r["flag"]))
            for mode in sorted(engine._MODES[t] & {"choose_l1", "choose_l2"}):
                if not engine.check(it, mode, engine._truth(it, mode))["correct"]:
                    bad.append((it["id"], mode))
        elif t == "cloze":
            for a in engine._accepted(it):
                r = engine.check(it, "cloze_type", a)
                if not r["correct"] or r["flag"]:
                    bad.append((it["id"], "cloze_type", a, r["flag"]))
            if not engine.check(it, "cloze_choose", it["answer"])["correct"]:
                bad.append((it["id"], "cloze_choose"))
        elif t == "dialogue":
            for i in engine.my_lines(it):
                ln = it["lines"][i]
                for a in [ln["l2"], *ln.get("alt", [])]:
                    r = engine.check_line(it, i, a)
                    if not r["correct"] or r["flag"]:
                        bad.append((it["id"], i, a, r["flag"]))
            lines = [it["lines"][i]["l2"] for i in engine.my_lines(it)]
            if not engine.check(it, "dialogue_type", lines)["correct"]:
                bad.append((it["id"], "dialogue_type"))
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_choice_question_has_four_different_options_and_one_right_answer(lang):
    """No two options alike, the answer among them once, and no wrong option that is in fact an accepted
    answer (an alternative spelling or synonym listed in ``alt``)."""
    bad = []
    for p, it in _items(lang):
        modes = {"vocab": ("choose_l1", "choose_l2"), "phrase": ("choose_l1", "choose_l2"),
                 "cloze": ("cloze_choose",)}.get(it["type"], ())
        accepted = {engine._norm(a) for a in engine._accepted(it)} if modes else set()
        for mode in modes:
            truth = engine._truth(it, mode)
            if mode == "cloze_choose":
                truth = engine._cloze_case(it, truth)      # every option is shown in the case the blank calls for
            for seed in SEEDS:
                ch = engine.build_exercise(it, mode, p, seed)["choices"]
                if len(ch) != 4 or len({engine._norm(c) for c in ch}) != 4 or ch.count(truth) != 1:
                    bad.append((it["id"], mode, ch))
                elif mode != "choose_l1" and any(c != truth and engine._norm(c) in accepted for c in ch):
                    bad.append((it["id"], mode, "an accepted answer is offered as a wrong option", ch))
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_cloze_has_one_blank_that_stands_as_a_word(lang):
    """One ``___``; nothing glued to it but an apostrophe, a hyphen or punctuation (l'___, ___-vous).
    (Chinese is written without spaces, and Japanese and Korean particles and endings attach to the word.)"""
    _needs(lang, "spaced_words")
    bad = []
    for _p, it in _items(lang):
        if it["type"] != "cloze":
            continue
        text = it["text"]
        if text.count("___") != 1:
            bad.append((it["id"], text))
            continue
        before, after = text.split("___")
        if (before and before[-1] not in " '’¿¡(«-\"“") or (after and after[0] not in " .,;:!?'’-)…»\"”"):
            # an elided answer carries its own apostrophe: "___école" with the answer "l'"
            if not (it["answer"].endswith(("'", "’")) and after[:1].isalpha()):
                bad.append((it["id"], text, it["answer"]))
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_cloze_answer_does_not_give_itself_away_by_its_capital(lang):
    """Where the blank opens the sentence the engine capitalises the answer when it shows the sentence
    (``fill_cloze``), so the key is written in lower case: among the options, a capital letter must not
    mark the one that fits the start of a sentence."""
    _needs(lang, "cloze_case")
    bad = [(it["id"], it["answer"]) for _p, it in _items(lang)
           if it["type"] == "cloze" and it["text"].lstrip().startswith("___") and it["answer"][:1].isupper()]
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_spanish_questions_and_exclamations_open_and_close(lang):
    _needs(lang, "inverted_marks")
    bad = [(it["id"], where, s) for _p, it in _items(lang) for where, s in _sentences(it)
           if s.count("¿") != s.count("?") or s.count("¡") != s.count("!")]
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_french_puts_a_space_before_double_punctuation(lang):
    _needs(lang, "space_before_marks")
    glued = re.compile(r"[^\s«(…?!][?!;]|[^\s\d][:](?=\s|$)")
    bad = [(it["id"], where, s) for _p, it in _items(lang) for where, s in _sentences(it) if glued.search(s)]
    assert not bad, bad[:20]


_ARTICLES = {"es": {"el": "m", "la": "f", "un": "m", "una": "f"}, "fr": {"le": "m", "la": "f", "un": "m", "une": "f"}}
_DETERMINERS = {
    "es": {"m": {"el", "un", "del", "al", "este", "ese", "aquel", "nuestro", "mucho", "otro"},
           "f": {"la", "una", "esta", "esa", "aquella", "nuestra", "mucha", "otra"}},
    "fr": {"m": {"le", "un", "du", "au", "ce", "cet", "mon", "ton", "son"},
           "f": {"la", "une", "cette", "ma", "ta", "sa"}},
}
_VOWEL = tuple("aeiouyhâàéèêîôœ")


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_an_example_gives_the_noun_the_gender_of_its_headword(lang):
    """A noun taught as "la mesa" is not "un mesa" or "el mesa" in its own example sentence. (Spanish
    el agua and French mon amie are the rule, not a slip: both are left alone.)"""
    _needs(lang, "article_gender")
    art, det = _ARTICLES[lang], _DETERMINERS[lang]
    bad = []
    for _p, it in _items(lang):
        words = str(it.get("l2", "")).lower().split()
        if it["type"] != "vocab" or len(words) < 2 or words[0] not in art or not it.get("ex"):
            continue
        gender, noun = art[words[0]], words[1]
        wrong = det["f" if gender == "m" else "m"]
        toks = re.findall(r"[\w'’-]+", it["ex"].lower())
        for prev, tok in zip(toks, toks[1:]):
            if tok == noun and prev in wrong:
                if lang == "fr" and prev in ("mon", "ton", "son") and noun.startswith(_VOWEL):
                    continue
                bad.append((it["id"], it["l2"], it["ex"]))
    assert not bad, bad


# ---------------------------------------------------------------------------
# Chinese, Japanese, Korean: the romanisation
# ---------------------------------------------------------------------------
_HAN = re.compile(r"[\u4e00-\u9fff々]")
_OTHER = re.compile(r"[0-9A-Za-z０-９]")
_MARKED = {c: (v, i + 1) for v, row in engine._TONES.items() for i, c in enumerate(row[:4])}


def _tight(s: str) -> str:
    return engine._norm(s).replace(" ", "").replace("'", "")


def _answers(it: dict):
    """(where, the forms accepted, the alternatives listed) for everything a learner types for an item."""
    if it["type"] == "dialogue":
        for i in engine.my_lines(it):
            ln = it["lines"][i]
            yield f"{it['id']} line {i}", [ln["l2"], *ln.get("alt", []), *([ln["rom"]] if ln.get("rom") else [])], ln.get("alt", [])
    elif it["type"] in ("vocab", "phrase", "pin", "cloze", "glyph"):
        yield it["id"], engine._accepted(it), it.get("alt", [])


def _shown(it: dict):
    """(where, script, romanisation) for everything shown with its romanisation."""
    if it["type"] in ("vocab", "phrase", "pin"):
        yield it["id"], it["l2"], it.get("rom", "")
        if it.get("ex"):
            yield it["id"] + " ex", it["ex"], it.get("ex_rom", "")
    for i, ln in enumerate(it.get("lines") or []):
        yield f"{it['id']} line {i}", ln["l2"], ln.get("rom", "")


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_everything_in_the_script_is_shown_with_its_romanisation(lang):
    """``rom`` on words, phrases, pins, glyphs and every dialogue line; ``ex_rom`` on every example."""
    _needs(lang, "romanised")
    bad = [where for _p, it in _items(lang) for where, _l2, rom in _shown(it) if not str(rom).strip()]
    bad += [it["id"] for _p, it in _items(lang) if it["type"] == "glyph" and not it.get("rom")]
    assert not bad, bad[:20]


def _ja_romaji(kana: str) -> "re.Pattern":
    """The course's rōmaji for spaced kana, as a pattern: kana as written (gakkou, koohii), the particles
    は へ を as they are said (wa, e, o), and は at the end of こんにちは / では said wa."""
    from sect_academy.lexicon import ja_rules
    out = []
    for w in engine._PUNCT.sub(" ", kana).split():
        r = re.escape(ja_rules.romaji(w, macrons=False).replace("'", ""))
        if w == "は":
            r = "(?:wa|ha)"                  # the particle, or the word は (tooth)
        elif w == "へ":
            r = "(?:e|he)"
        elif w == "を":
            r = "o"
        elif w.endswith("は"):
            r = r[:-2] + "(?:wa|ha)"
        out.append(r)
    return re.compile("".join(out))


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_japanese_romaji_spells_the_kana(lang):
    """Every ``rom`` and ``ex_rom`` is the kana, letter for letter (the course writes its sentences in kana).
    A macron in ``rom`` (ō) would be a second convention: the course types long vowels as written."""
    _needs(lang, "romaji")
    bad = []
    for _p, it in _items(lang):
        for where, l2, rom in _shown(it):
            if _HAN.search(l2) or _OTHER.search(l2) or "ー" == l2:
                continue
            if not _ja_romaji(l2).fullmatch(_tight(rom)):
                bad.append((where, l2, rom))
    assert not bad, bad[:20]


# A word said in a way that neither the rules nor the word lists of ``lexicon.ko`` give: {l2: its romanisation}.
# None at present (넓적다리뼈, 넓 said 넙, was the one entry until the romaniser learned 넓적-).
_RR_AS_SAID: dict[str, str] = {}


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_korean_romanisation_follows_the_sound_rules(lang):
    """Revised Romanization as the word is said (합니다 hamnida, 같이 gachi, 좋다 jota), word by word: the
    same rules the dictionary uses (``lexicon.ko.romanise``)."""
    _needs(lang, "revised_romanization")
    from sect_academy.lexicon import ko
    bad = [(where, l2, rom) for _p, it in _items(lang) for where, l2, rom in _shown(it)
           if _tight(rom) != _tight(_RR_AS_SAID.get(l2, ko.romanise(l2)))]
    assert not bad, bad[:20]


def _romanised(lang: str, text: str) -> list[str]:
    from sect_academy.lexicon import ja_rules, ko
    if lang == "ko":
        return [ko.romanise(text)]
    words = engine._PUNCT.sub(" ", text).split()
    said = {"は": "wa", "へ": "e", "を": "o"}
    return [" ".join(said.get(w, ja_rules.romaji(w, macrons=False)) for w in words),
            " ".join(ja_rules.romaji(w, macrons=False) for w in words)]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_an_alternative_in_the_script_can_also_be_typed_romanised(lang):
    """CLAUDE.md: "An alternative answer written in the script needs its own romanisation listed in alt
    too." A learner who types romanised must not be marked wrong for an answer the key accepts."""
    _needs(lang, "alt_romanised")
    bad = []
    for _p, it in _items(lang):
        for where, accepted, alts in _answers(it):
            for a in alts:
                if not engine.is_script(a) or _HAN.search(a) or _OTHER.search(a) or "ー" in a or a.endswith("っ"):
                    continue                 # kanji and digits have no one reading; ー and a clipped っ no one spelling
                if not any(engine.check_typed(r, accepted)["correct"] for r in _romanised(lang, a)):
                    bad.append((where, a, _romanised(lang, a)[0]))
    assert not bad, bad[:20]


def _tone_numbers(rom: str) -> str | None:
    """Pinyin with tone marks as a learner types it with numbers (nǐ hǎo -> ni3 hao3). None where a word
    has a neutral syllable inside it (gēbozhǒu), which is typed with a space or a 5 there."""
    out = []
    for word in re.split(r"([\s'’-]+)", rom.lower()):
        groups = re.findall(r"[aeiouüāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]+", word)
        marks = [c for c in word if c in _MARKED]
        if len(marks) > 1 and len(marks) != len(groups):
            return None
        i, typed = 0, ""
        while i < len(word):
            c = word[i]
            if c in _MARKED:
                typed += _MARKED[c][0]
                i += 1
                while i < len(word) and word[i] in "aeiouü":
                    typed += word[i]
                    i += 1
                typed += str(_MARKED[c][1])
                continue
            typed += c
            i += 1
        out.append(typed)
    return "".join(out)


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_pinyin_can_be_typed_with_tone_numbers_and_a_wrong_tone_is_wrong(lang):
    """Every romanised answer in the key is also right typed with tone numbers; typed with no tones it is
    a flagged slip from four letters up; and the same letters with another tone are not accepted unless
    the key lists that reading too."""
    _needs(lang, "pinyin")
    bad, n = [], 0
    for _p, it in _items(lang):
        for where, accepted, _alts in _answers(it):
            forms = {_tight(a) for a in accepted}
            for a in accepted:
                if engine.is_script(a) or not any(c in _MARKED for c in a):
                    continue
                typed = _tone_numbers(a)
                if typed is None:
                    continue
                n += 1
                r = engine.check_typed(typed, accepted)
                if not r["correct"] or r["flag"]:
                    bad.append((where, a, typed))
                plain = engine._strip_accents(a)
                if len(_tight(plain)) >= 4 and _tight(plain) not in forms:
                    r = engine.check_typed(plain, accepted)
                    if not r["correct"] or r["flag"] != "tone":
                        bad.append((where, a, "no tones", r["flag"]))
                first = next(c for c in a if c in _MARKED)
                v, t = _MARKED[first]
                wrong = a.replace(first, engine._TONES[v][t % 4], 1)
                if _tight(wrong) not in forms and engine.check_typed(wrong, accepted)["correct"]:
                    bad.append((where, a, "wrong tone accepted", wrong))
    assert n > 2000 and not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_chinese_alternative_sentence_has_its_pinyin_next_to_it(lang):
    """A different wording in characters (four or more) is followed by its pinyin in ``alt``, unless it is
    the key again with other punctuation, or one of two spellings that share the pinyin after them."""
    _needs(lang, "pinyin")
    bad = []
    for _p, it in _items(lang):
        for where, accepted, alts in _answers(it):
            for k, a in enumerate(alts):
                if not engine.is_script(a) or _OTHER.search(a) or len(_HAN.findall(a)) < 4 or _tight(a) == _tight(accepted[0]):
                    continue
                after = alts[k + 1:k + 3]
                if not any(not engine.is_script(x) for x in after):
                    bad.append((where, a))
    assert not bad, bad[:20]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_the_course_is_in_simplified_characters(lang):
    """Mainland simplified, except where an item is about Taiwan and says so in its meaning."""
    _needs(lang, "pinyin")
    traditional = set("幹機車這個們學說話時間電國語還沒對請問謝會來愛媽馬嗎給買賣錢點誰麼樣開關門見東車過長書讀寫聽歲兩樓飯館麵雞魚湯飲藥醫")
    bad = []
    for _p, it in _items(lang):
        if "Taiwan" in str(it.get("l1", "")):
            continue
        for _where, s in _sentences(it):
            if traditional & set(s):
                bad.append((it["id"], s))
    assert not bad, bad[:20]


# ---------------------------------------------------------------------------
# Japanese: the kanji spelling of a word or sentence (l2_k, ex_k, and l2_k on a dialogue line)
# ---------------------------------------------------------------------------
_EDGE = "、。？！…「」『』・〜 ?!.,"
# Spellings the dictionary cannot confirm, each read and checked by hand: (kanji spelling, its kana).
# - the days of the week, written the way a first-year school book does (曜 is not taught): 月よう日
# - the two family names the course uses, and a few everyday mixed spellings (友だち, 朝ごはん, 出かける)
# - お待ち (おまち): the polite お + stem of 待つ, as in 少々 お待ち ください
# - ご意見, ご確認 (ごいけん, ごかくにん): the polite ご + 意見 / 確認, as in ご確認 ください
_BY_HAND = {
    ("月よう日", "げつようび"), ("火よう日", "かようび"), ("水よう日", "すいようび"), ("木よう日", "もくようび"),
    ("金よう日", "きんようび"), ("土よう日", "どようび"), ("日よう日", "にちようび"), ("何よう日", "なんようび"),
    ("田中", "たなか"), ("山田", "やまだ"), ("友だち", "ともだち"), ("朝ごはん", "あさごはん"), ("昼ごはん", "ひるごはん"),
    ("お待ち", "おまち"), ("ご意見", "ごいけん"), ("ご確認", "ごかくにん"),
}
_BY_HAND_STEMS = {("出かけ", "でかけ")}       # 出かける, 出かけます, …


def _kanji_spellings(it: dict):
    """(where, kana line, kanji line) for every kanji spelling an item carries."""
    if it.get("l2_k"):
        yield it["id"], it["l2"], it["l2_k"]
    if it.get("ex_k"):
        yield it["id"] + " ex", it["ex"], it["ex_k"]
    for i, ln in enumerate(it.get("lines") or []):
        if ln.get("l2_k"):
            yield f"{it['id']} line {i}", ln["l2"], ln["l2_k"]


def _reads_as(kanji: str, kana: str) -> bool:
    """Is the word written ``kanji`` read ``kana``? A number with its counter by value (三時 = さんじ), any
    other word by the dictionary: one JMdict entry must give both, conjugated the same way."""
    from sect_academy.lexicon import ja
    if kanji == kana or (kanji, kana) in _BY_HAND:
        return True
    if any(kanji.startswith(a) and kana.startswith(b) and kanji[len(a):] == kana[len(b):] for a, b in _BY_HAND_STEMS):
        return True
    if kanji.endswith("さん") and kana.endswith("さん") and (kanji[:-2], kana[:-2]) in _BY_HAND:
        return True
    a, b = ja.number_at(kanji, 0), ja.number_at(kana, 0)
    if a and b and a[0] == len(kanji) and b[0] == len(kana):
        return a[1] == b[1] and ja.COUNTERS.get(a[2]) == ja.COUNTERS.get(b[2])
    written = {(i, reasons): term for _sc, i, term, reasons in ja.find(kanji)}
    for _sc, i, term, reasons in ja.find(kana):
        form = written.get((i, reasons))
        if form is None or not _HAN.search(form):
            continue
        for reading, _common, only in ja._readings(i):
            if reading == term and (not only or form in only):
                return True
    return False


def test_only_a_japanese_item_may_carry_a_kanji_spelling():
    """The validator: l2_k / ex_k on Japanese vocab and phrase items (l2_k on dialogue lines too), with the
    same words as the kana line."""
    head = {"id": "kk-test", "title": "t", "blurb": "b", "hall": "h", "kind": "language"}
    rest = [{"id": f"kk-{i}", "type": "vocab", "l2": f"a{i}", "l1": f"b{i}"} for i in range(4)]

    def problems(item: dict, lang: str = "ja-JP") -> list[str]:
        unit = {"id": "kk-u", "title": "t", "goal": "g", "notes": "n", "items": [item, *rest]}
        return packs.validate_pack({**head, "language": "x", "lang": lang, "units": [unit]})

    word = {"id": "kk-w", "type": "vocab", "l2": "ほん を よむ", "l1": "to read a book"}
    assert problems({**word, "l2_k": "本 を 読む"}) == []
    assert problems({**word, "ex": "ほん です。", "ex_k": "本 です。"}) == []
    assert problems({**word, "l2_k": "本 を 読む"}, "fr-FR")                 # not Japanese
    assert problems({**word, "l2_k": "本 を"})                               # a word is missing
    assert problems({**word, "l2_k": "本 が 読む"})                          # a kana word was changed
    assert problems({**word, "l2_k": "ほん を よむ"})                        # no kanji at all
    assert problems({**word, "ex_k": "本 です。"})                           # no example to spell
    assert problems({"id": "kk-c", "type": "cloze", "text": "ほん を ___。", "answer": "よむ", "l1": "x", "l2_k": "本"})
    line = {"who": "A", "l2": "ほん です。", "l1": "It is a book."}
    talk = {"id": "kk-d", "type": "dialogue", "title": "t", "scene": "s", "you": "B",
            "lines": [line, {**line, "who": "B"}, line, {**line, "who": "B"}]}
    assert problems(talk) == []
    assert problems({**talk, "lines": [{**line, "l2_k": "本 です。"}, *talk["lines"][1:]]}) == []
    assert problems({**talk, "lines": [{**line, "l2_k": "本 でした。"}, *talk["lines"][1:]]})


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_kanji_spelling_reads_as_the_kana_beside_it(lang):
    """``l2`` and ``ex`` are the kana a learner is graded on and hears; ``l2_k`` / ``ex_k`` must be the same
    words, each read as its kana says."""
    _needs(lang, "kanji_spelling")
    bad, n = [], 0
    for _p, it in _items(lang):
        for where, kana, kanji in _kanji_spellings(it):
            a, b = kana.split(), kanji.split()
            if len(a) != len(b):
                bad.append((where, kana, kanji))
                continue
            for x, y in zip(a, b):
                n += 1
                if x.strip(_EDGE) != x.rstrip(_EDGE).lstrip(_EDGE) or x[len(x.rstrip(_EDGE)):] != y[len(y.rstrip(_EDGE)):]:
                    bad.append((where, x, y, "punctuation"))
                elif not _reads_as(y.strip(_EDGE), x.strip(_EDGE)):
                    bad.append((where, x, y))
    assert n > 1500 and not bad, bad[:30]


@pytest.mark.parametrize("lang", sorted(LANGS))
def test_a_kanji_spelling_uses_only_kanji_the_course_has_taught(lang):
    """Every kanji in a kanji spelling is a glyph item of that unit or an earlier one, the stages of the
    track taken in order (A1, then A2). A unit of an add-on may use what has been taught by the course
    unit it waits for (its ``after``), or the kanji of the first stage where it names none."""
    _needs(lang, "kanji_spelling")
    track = next(t for t in packs.tracks().values() if str(t["lang"])[:2] == lang)
    known: set[str] = set()
    taught: dict[str, set[str]] = {}                    # unit id -> the kanji taught by the end of it
    first: set[str] = set()
    for n, pid in enumerate(track["stages"]):
        for u in packs.get(pid)["units"]:
            known |= {it["l2"] for it in u["items"] if it["type"] == "glyph" and _HAN.fullmatch(it["l2"])}
            taught[u["id"]] = set(known)
        if n == 0:
            first = set(known)
    assert len(first) >= 30 and len(known) > len(first)
    bad = []
    for p, it in _items(lang):
        if p["id"] in track["stages"]:
            allowed = taught[it["unit"]]
        else:                                           # an add-on unit: what the course unit it waits for has taught
            unit = next(u for u in p["units"] if u["id"] == it["unit"])
            allowed = taught.get(unit.get("after"), first)
        for where, _kana, kanji in _kanji_spellings(it):
            extra = set(_HAN.findall(kanji)) - allowed - {"々"}
            if extra:
                bad.append((where, kanji, "".join(sorted(extra))))
    assert not bad, bad[:30]


def test_a_real_japanese_item_carries_its_kanji_spelling_through_the_engine():
    """packs.py keeps ``l2_k`` / ``ex_k`` on the loaded item, and the engine sends them where the learner
    reads the word: the card that introduces it, the exercise, and the feedback after an answer."""
    it = next(i for _p, i in _items("ja") if i["type"] == "vocab" and i.get("l2_k") and i.get("ex_k"))
    pack = packs.get(it["pack"])
    assert packs.item_index()[it["id"]]["l2_k"] == it["l2_k"] and not _HAN.search(it["l2"])
    card = engine._public_item(it)
    assert (card["l2"], card["l2_k"], card["ex"], card["ex_k"]) == (it["l2"], it["l2_k"], it["ex"], it["ex_k"])
    assert engine.build_exercise(it, "choose_l1", pack, 0)["prompt_k"] == it["l2_k"]
    shown = engine._explain(it)
    assert shown["l2_k"] == it["l2_k"] and shown["ex_k"] == it["ex_k"] and shown["l2"] == it["l2"]
    assert it["l2_k"] in engine._accepted(it)
    for typed in (it["l2"], it["l2_k"], it["rom"]):
        r = engine.check(it, "type_l2", typed)
        assert r["correct"] and not r["flag"], typed


def test_a_conversation_unit_names_a_course_unit_of_its_own_track_to_wait_for():
    """``after`` on a talk unit is validated (a unit of a stage of the same track) and is what the engine
    uses; the three courses name one for every conversation unit, in course order."""
    assert packs.check_after(packs.load_all()) == []
    for tid in ("mandarin", "japanese", "korean"):
        track = packs.tracks()[tid]
        talk = next(packs.get(pid) for pid in track["addons"] if packs.get(pid).get("addon") == "talk")
        order = [u["id"] for sid in track["stages"] for u in packs.get(sid)["units"]]
        named = [u.get("after") for u in talk["units"]]
        assert all(a in order for a in named), (tid, named)
        assert [order.index(a) for a in named] == sorted(order.index(a) for a in named), (tid, named)
        assert [engine.talk_after(talk, track)[u["id"]]["unit"] for u in talk["units"]] == named
    other = {**packs.load_all()}
    ko = packs.get("korean-talk")
    other["korean-talk"] = {**ko, "units": [{**ko["units"][0], "after": "ja1-09"}, *ko["units"][1:]]}
    assert packs.check_after(other)
    unit = {"id": "kk-u", "title": "t", "goal": "g", "notes": "n", "after": "kk-u0",
            "items": [{"id": f"kk-{i}", "type": "vocab", "l2": f"a{i}", "l1": f"b{i}"} for i in range(4)]}
    head = {"id": "kk-test", "title": "t", "blurb": "b", "hall": "h", "kind": "language", "language": "x", "lang": "fr-FR"}
    assert packs.validate_pack({**head, "units": [unit]})                                   # not an add-on
    assert packs.validate_pack({**head, "track": "kk", "addon": "talk", "units": [unit]}) == []
