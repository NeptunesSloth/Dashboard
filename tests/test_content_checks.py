"""Mechanical checks on the language courses, one language at a time: what the answer key says is right
must grade as right, a multiple-choice question must have one right option, and the house rules of each
writing system hold (¿…? in Spanish, the space before ? ! in French, the article that matches the noun).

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
