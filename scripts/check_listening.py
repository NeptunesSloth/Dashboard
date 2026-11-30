"""Check the listen-first conversations in sect_academy/packs/*_listen.yaml (the Listening add-ons).

    python scripts/check_listening.py                 # every listening pack; exit 1 on any problem
    python scripts/check_listening.py mandarin -v     # one language (the file name without _listen.yaml), with detail
    python scripts/check_listening.py --vocab ja ja1-12   # what the course has taught by that unit

``python -m sect_academy.packs`` checks the shape of a ``listening`` item and the known-word rule; this is the
whole content check (tests/test_listening.py runs it on every pack). Per conversation
(docs/research/notes/polyglot_methods_and_learner_differences.md, "The listen-first conversation, specified to build"):

* **schema**: ids unique, ``after`` names a course unit, every line has who / name / l2 / l1 (and ``rom`` in
  Chinese, Japanese, Korean), 6-8 questions with at least 2 gist and 3 detail (from B1: 10-14 lines, 7-8
  questions, at least 4 on detail), the answer among the options,
  ``lines`` indexes in range, one "not said" per unit, the prediction's words heard or not as it claims;
* **giveaways**: the title and the scene are read before the first listen, so they must not hold the answer
  to a gist question or the meaning of a word the prediction asks about (``giveaways``);
* **names**: a name used in a question must be spoken in a line or shown in the scene, at every level;
* **coverage**: the share of running words the course has taught by the unit's ``after`` (the level packs of
  the track, taken in order): 98% at A1, 95% from A2, names exempt, inflected forms counted through the
  repo's lexicon modules, a short list of function words known from the start (``Lang.ALWAYS``); at most one
  unknown word, and then a "What do you think ... means?" question that is about that word;
* **romanisation** (zh / ja / ko): ``rom`` regenerated with the repo's tools the way tests/test_content_checks.py
  does; a Japanese ``l2_k`` uses only kanji taught by then and reads as its kana; ``say`` reads as the line.

Spanish and French (``Romance``) also refuse a verb form in a tense the course has not reached and anything
a voice may misread (digits, symbols, abbreviations).

What a word counts as lives in ``sect_academy/listening.py`` (``LANGS``: the run-time gate uses the same
code); the classes here add the content-only checks (``extra``, ``rom_problems``). To add a language: a
``Lang`` subclass there giving ``words`` and ``keys``, registered in its ``LANGS``, and its extras here.
"""
from __future__ import annotations

import importlib.util
import re
import statistics
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sect_academy import engine, listening, packs  # noqa: E402
from sect_academy.listening import FLOOR, TFN, _bare, _item_texts, stages, taught_by  # noqa: E402

PACKS = ROOT / "sect_academy" / "packs"
LINES = {"A1": (4, 6), "A2": (8, 12), "B1": (10, 14), "B2": (10, 14), "C1": (14, 20)}
_HAN = re.compile(r"[一-鿿々]")
_EDGE = "、。？！…「」『』・〜 ?!.,"


def _tight(s: str) -> str:
    return engine._norm(s).replace(" ", "").replace("'", "")


def _names(item: dict) -> tuple[str, ...]:
    return listening.names(item)


class Zh(listening.Zh):
    def extra(self, where, unit, item, taught):
        out = []
        names = _names(item)
        for i, ln in enumerate(item["lines"]):
            text = self._strip(str(ln["l2"]), names)
            new = sorted(set(_HAN.findall(text)) - taught["chars"])
            if new:
                out.append(f"{where} line {i}: characters not met by {unit['after']}: {''.join(new)}")
            if re.search(r"[0-9０-９A-Za-z%¥$]", str(ln["l2"])):
                out.append(f"{where} line {i}: digits, Latin letters or symbols in the line")
        return out

    def rom_problems(self, ln):
        """``rom`` is the pinyin of ``l2``: each word read one of the ways the dictionary gives, 一 and 不
        with their tone changes, a last syllable allowed neutral."""
        from sect_academy.lexicon import zh
        d = zh.dictionary()
        pat = []
        for t in zh.segment(str(ln["l2"])):
            if not t["k"] or not _HAN.search(t["t"]):
                continue
            pat.append("(?:" + "|".join(sorted(map(re.escape, _zh_readings(d, t["t"])), key=len, reverse=True)) + ")")
        got = zh._marked_key(_bare(ln.get("rom", "")).replace(" ", ""))
        if re.fullmatch("".join(pat), got):
            return []
        usual = " ".join(zh.romanise(t["t"]) or zh._number_pinyin(t["t"]) for t in zh.segment(str(ln["l2"])) if t["k"])
        return [f"pinyin does not read the line: {ln.get('rom')!r} (the dictionary: {usual!r})"]


_SANDHI = {"一": ("yī", "yí", "yì", "yi"), "不": ("bù", "bú", "bu")}


def _untone(s: str) -> str:
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn" or c == "̈"))


@lru_cache(maxsize=None)
def _zh_char_readings(ch: str) -> frozenset:
    from sect_academy.lexicon import zh
    d = zh.dictionary()
    out = {zh._marked_key(zh.pinyin_marks(d.pin[i])) for i in d.head.get(ch, ())}
    out |= set(_SANDHI.get(ch, ()))
    return frozenset(out | {_untone(r) for r in out})          # any syllable may be said neutral inside a word


def _zh_readings(d, word: str) -> set[str]:
    from sect_academy.lexicon import zh
    out = {zh._marked_key(zh.pinyin_marks(d.pin[i])) for i in d.head.get(word, ())}
    combos = {""}
    for ch in word:
        combos = {a + b for a in combos for b in (_zh_char_readings(ch) or {ch})}
        if len(combos) > 4000:
            break
    else:
        out |= combos
    return out or {word}


class Ja(listening.Ja):
    def extra(self, where, unit, item, taught):
        out = []
        for i, ln in enumerate(item["lines"]):
            l2 = str(ln["l2"])
            if _HAN.search(l2) or re.search(r"[0-9０-９A-Za-z]", l2):
                out.append(f"{where} line {i}: l2 is kana only (kanji go in l2_k), no digits or Latin letters")
            if ln.get("l2_k"):
                out += [f"{where} line {i}: {p}" for p in _kanji_line(l2, str(ln["l2_k"]), taught["kanji"])]
            else:
                hint = [f"{_bare(w)}={taught['spell'][_bare(w)]}" for w in l2.split()
                        if len(_bare(w)) > 1 and _bare(w) in taught["spell"]]         # に is the particle, not 二
                if hint:
                    out.append(f"{where} line {i}: no l2_k, but the course writes {', '.join(hint)} by {unit['after']}")
            if ln.get("say"):
                p = _say_reads(str(ln["say"]), l2)
                if p:
                    out.append(f"{where} line {i}: {p}")
        return out

    def rom_problems(self, ln):
        """As tests/test_content_checks.py ``_ja_romaji``: the kana letter for letter, は へ を as said."""
        from sect_academy.lexicon import ja_rules
        out = []
        for w in _bare(str(ln["l2"])).split():
            r = re.escape(ja_rules.romaji(w, macrons=False).replace("'", ""))
            if w == "は":
                r = "(?:wa|ha)"
            elif w == "へ":
                r = "(?:e|he)"
            elif w == "を":
                r = "o"
            elif w in ("こんにちは", "こんばんは", "では"):
                r = r[:-2] + "(?:wa|ha)"
            out.append(r)
        if re.fullmatch("".join(out), _tight(ln.get("rom", ""))):
            return []
        return [f"rōmaji does not spell the kana: {ln.get('rom')!r} for {ln['l2']!r}"]


_checks = None


def _content_checks():
    """tests/test_content_checks.py, for ``_reads_as`` (is this kanji word read as this kana?)."""
    global _checks
    if _checks is None:
        spec = importlib.util.spec_from_file_location("_content_checks", ROOT / "tests" / "test_content_checks.py")
        _checks = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_checks)
    return _checks


def _kanji_line(kana: str, kanji: str, taught: set[str]) -> list[str]:
    out = []
    a, b = kana.split(), kanji.split()
    if len(a) != len(b):
        return [f"l2_k has {len(b)} words, l2 has {len(a)}"]
    if not _HAN.search(kanji):
        out.append("l2_k has no kanji")
    new = sorted(set(_HAN.findall(kanji)) - taught - {"々"})
    if new:
        out.append(f"l2_k uses kanji not taught yet: {''.join(new)}")
    reads = _content_checks()._reads_as
    for x, y in zip(a, b):
        if x[len(x.rstrip(_EDGE)):] != y[len(y.rstrip(_EDGE)):]:
            out.append(f"l2_k punctuation differs: {x} / {y}")
        elif not reads(y.strip(_EDGE), x.strip(_EDGE)):
            out.append(f"l2_k word {y} is not read {x} (by the dictionary)")
    return out


_KANA_ONLY = re.compile(r"[^ぁ-ゖァ-ヺー]")
_NUMERIC = re.compile(r"[一二三四五六七八九十百千万]+[時分円人本つ目個枚歳日月年回階]?")
JA_SAY_NAMES = {"田中": "たなか", "山田": "やまだ", "鈴木": "すずき"}      # family names the dictionary cuts in two
# Readings the lookup does not offer first: 何時 as a clock time, 今日 + は (the reader takes it for こんにちは).
JA_SAY_ALSO = {"何時": "なんじ", "何時まで": "なんじまで", "今日は": "きょうは"}


def _say_readings(w: str) -> set[str]:
    """Every way the dictionary reads a word of ``say``: each entry's readings, a conjugated word with its
    kanji stem read as in the dictionary form and its own kana kept."""
    from sect_academy.lexicon import ja
    out = {JA_SAY_ALSO[w]} if w in JA_SAY_ALSO else set()
    if w[:1] == "来" and len(w) > 1:                              # 来る is irregular: 来ます ki-, 来ない ko-, 来る ku-
        out |= {x + w[1:] for x in "きこく"}
    for _sc, i, term, why in ja.find(w):
        k = 0
        while k < min(len(term), len(w)) and term[k] == w[k]:
            k += 1
        while k and not _HAN.search(term[:k][-1]):
            k -= 1                                                # back to the end of the kanji they share
        tail = len(term) - k
        for reading, _common, only in ja._readings(i):
            if only and term not in only:
                continue
            if not why and term == w:
                out.add(reading)
            elif tail and reading.endswith(term[k:]):
                out.add(reading[:len(reading) - tail] + w[k:])
            elif not tail:
                out.add(reading + w[k:])
    return out


def _say_reads(say: str, kana: str) -> str:
    """``say`` (ordinary spelling, for the voice) must be readable as the kana line: word by word, one of
    the dictionary's readings; a number with its counter is taken on trust. This catches a ``say`` that is
    a different sentence; whether a voice picks the right reading still has to be heard."""
    from sect_academy.lexicon import ja, ja_rules
    want = ja_rules.to_hiragana(_KANA_ONLY.sub("", kana))
    for k, v in JA_SAY_NAMES.items():
        say = say.replace(k, v)
    pat = []
    for t in ja.segment(say):
        w = t["t"]
        if not t["k"]:
            continue
        if not _HAN.search(w):
            pat.append(re.escape(ja_rules.to_hiragana(_KANA_ONLY.sub("", w))))
        elif _NUMERIC.fullmatch(w):
            pat.append("[ぁ-ゖ]{1,14}?")
        else:
            alts = {ja_rules.to_hiragana(r) for r in _say_readings(w)}
            if not alts:
                return f"say: the dictionary has no reading for {w!r} (check by hand; list the line in SAY_OK when right)"
            pat.append("(?:" + "|".join(sorted(map(re.escape, alts), key=len, reverse=True)) + ")")
    if re.fullmatch("".join(pat), want):
        return ""
    return f"say {say!r} does not read as the line {want!r} (check by hand; list it in SAY_OK when right)"


class Ko(listening.Ko):
    def extra(self, where, unit, item, taught):
        return [f"{where} line {i}: digits or Latin letters in the line" for i, ln in enumerate(item["lines"])
                if re.search(r"[0-9０-９A-Za-z]", str(ln["l2"]))]

    def rom_problems(self, ln):
        from sect_academy.lexicon import ko
        want = ko.romanise(str(ln["l2"]))
        if _tight(ln.get("rom", "")) == _tight(want):
            return []
        return [f"romanisation differs from the sound rules: {ln.get('rom')!r}, expected {want!r}"]


class Romance(listening.Romance):
    """Refuses a verb form none of whose readings is in a tense seen by then (unless that very form was
    shown), and anything a voice may misread: digits, symbols, abbreviations."""
    _TRAPS = re.compile(r"[0-9€$%&/+=@#*]|\b(?:Sr|Sra|Srta|Dr|Dra|Ud|Uds|M|Mme|Mlle|etc|pág|tel|nº|n°)\.|\b(?:h|km|kg)\b")

    def extra(self, where, unit, item, taught):
        out = []
        names = _names(item)
        for i, ln in enumerate(item["lines"]):
            for k in ("l2", "say"):
                m = self._TRAPS.search(str(ln.get(k) or ""))
                if m:
                    out.append(f"{where} line {i}: {m.group(0)!r} in {k} (a digit, symbol or abbreviation a voice may misread)")
            for w in self.words(str(ln.get("l2", "")), names):
                tenses = self._look(w)[1]
                if tenses and "=" + w not in taught["keys"] and not any("#" + t in taught["keys"] for t in tenses):
                    out.append(f"{where} line {i}: {w} is {' / '.join(tenses)}, a tense not met by {unit.get('after')}")
        return out


LANGS: dict[str, listening.Lang] = {"zh": Zh(), "ja": Ja(), "ko": Ko(), "es": Romance("es"), "fr": Romance("fr")}

# Lines whose ``say`` the dictionary reads another way than the kana line, each checked by hand: (say, kana line).
SAY_OK: set[tuple[str, str]] = set()
# Lines whose romanisation the tools cannot confirm, each checked by hand: (l2, rom).
ROM_OK: set[tuple[str, str]] = set()


# ---------------------------------------------------------------------------
# one pack file
# ---------------------------------------------------------------------------
def _question(where: str, q: dict, n_lines: int) -> list[str]:
    out = []
    for k in ("stage", "kind", "q", "lines", "why"):
        if not q.get(k) and q.get(k) != [0]:
            out.append(f"{where}: no {k}")
    if q.get("stage") not in ("gist", "detail"):
        out.append(f"{where}: stage is gist or detail")
    idx = q.get("lines") or []
    if not isinstance(idx, list) or any(not isinstance(i, int) or not 0 <= i < n_lines for i in idx):
        out.append(f"{where}: lines must be indexes of the conversation's lines")
    kind = q.get("kind")
    if kind == "choose":
        opts = q.get("options") or []
        if not 3 <= len(opts) <= 4 or len(set(opts)) != len(opts):
            out.append(f"{where}: choose needs 3-4 different options")
        if q.get("answer") not in opts:
            out.append(f"{where}: the answer is not one of the options")
    elif kind == "tfn":
        if q.get("answer") not in TFN:
            out.append(f"{where}: a tfn answer is one of {', '.join(TFN)}")
        if q.get("options"):
            out.append(f"{where}: a tfn question has no options")
    elif kind == "order":
        items = q.get("items") or []
        if not 3 <= len(items) <= 5 or len(set(items)) != len(items):
            out.append(f"{where}: order needs 3-5 different items")
    else:
        out.append(f"{where}: kind is choose, tfn or order")
    return out


def listening_files(wanted=()) -> list[Path]:
    """The listening packs (``<language>_listen.yaml``), all or the languages named."""
    return sorted(p for p in PACKS.glob("*_listen.yaml") if not wanted or p.stem.removesuffix("_listen") in wanted)


# ---------------------------------------------------------------------------
# what the learner reads before the first listen must not answer the questions
# ---------------------------------------------------------------------------
_STOP = set("""a an the of to in on at for with and or but is are was were be been it its this that these those he she they them his her
their there here what who whom where when why how which do does did not no yes than then so as by from about into out up down over
one two some any all each other another more most very just only also too can will would should could may might must have has had
having get gets got going go goes come comes something someone thing things people person man woman two both first new same
does doing done being i you we me my your our us if while because after before again still now ask asks asking tell tells say says
said talk talks talking speak speaks speaking want wants wanted need needs like likes make makes take takes give gives""".split())


def _stem(w: str) -> str:
    w = re.sub(r"['’]s?$", "", w.lower())
    for suf, cut in (("ies", 3), ("ing", 3), ("ed", 2), ("es", 2), ("s", 1)):
        if w.endswith(suf) and len(w) - cut >= 3:
            return w[:-cut] + ("y" if suf == "ies" else "")
    return w


def _content(text: str) -> list[str]:
    """The content words of an English phrase, lightly stemmed."""
    return [_stem(w) for w in re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’]*", str(text)) if w.lower() not in _STOP and len(w) > 2]


@lru_cache(maxsize=None)
def _glosses(track: str) -> dict[str, set[str]]:
    """{a word or phrase of the course: the content words of its English meaning}, for the prediction's words."""
    out: dict[str, set[str]] = {}
    t = packs.tracks()[track]
    for pid in [*t["stages"], *t["addons"]]:
        for u in (packs.get(pid) or {}).get("units", []):
            for it in u["items"]:
                if it.get("l2") and it.get("l1") and it["type"] in ("vocab", "phrase", "pin", "glyph"):
                    main = re.sub(r"\([^)]*\)", " ", str(it["l1"]))          # the meaning, not the note in brackets
                    key = _bare(str(it["l2"])).lower()
                    for k in {key, re.sub(r"^(?:el|la|los|las|un|una|le|les|une|des|l['’])\s*", "", key)}:      # el estudiante -> estudiante
                        out.setdefault(k, set()).update(_content(main))
    return out


# Giveaways looked at by hand and kept: (item id, the word). A scene has to say something.
GIVEAWAY_OK: set[tuple[str, str]] = set()


def giveaways(item: dict, track: str) -> list[str]:
    """The title and the scene are on the page before the first listen. They may not contain the answer to a
    gist question (every content word of the keyed answer, or two thirds of a longer one), nor the English of
    a word the prediction asks about (that would say which words are coming)."""
    shown = set(_content(f"{item.get('title', '')} {item.get('scene', '')}"))
    out = []
    iid = str(item.get("id"))
    english = " ".join([str(item.get("scene", ""))] + [str(ln.get("l1", "")) for ln in item.get("lines") or []])
    people = {_stem(w) for w in _caps(english)[0]}                 # names: who is there is not what happens
    for q in item.get("questions") or []:
        if q.get("stage") != "gist" or q.get("kind") != "choose":
            continue
        front = f"{item.get('title', '')} {item.get('scene', '')}"
        proper = {_stem(w) for w in re.findall(r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’]*", str(q.get("answer", ""))) if re.search(rf"\b{re.escape(w)}\b", front)}
        words = [w for w in dict.fromkeys(_content(q.get("answer", ""))) if w not in people | proper]
        hit = [w for w in words if w in shown]
        if words and len(hit) >= max(1, -(-2 * len(words) // 3)) and (iid, " ".join(hit)) not in GIVEAWAY_OK:
            others = [o for o in q.get("options") or [] if o != q.get("answer")]
            # the same words in a wrong option too do not give the answer away (they are the topic, not the key)
            if not any(all(w in _content(o) for w in hit) for o in others):
                out.append(f"the title or scene gives away the gist answer {q.get('answer')!r} ({', '.join(hit)})")
    pred = item.get("predict") or {}
    gloss = _glosses(track)
    for o in pred.get("options") or []:
        hit = sorted(gloss.get(_bare(str(o)).lower(), set()) & shown)
        raw = _bare(str(o)).lower()
        if raw and raw in f"{item.get('title', '')} {item.get('scene', '')}".lower():
            hit.append(raw)
        if hit and (iid, str(o)) not in GIVEAWAY_OK:
            out.append(f"the title or scene holds the prediction word {o} ({', '.join(hit)})")
    return out


# ---------------------------------------------------------------------------
# a name in a question must be one the listener can attach to a voice
# ---------------------------------------------------------------------------
_NOT_NAMES = set("""I I'm I'll I've Mr Mrs Ms Miss Dr Sir Madam Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February
March April May June July August September October November December True False Not""".split())
_TITLES = {"señor", "señora", "señorita", "don", "doña", "monsieur", "madame", "mademoiselle", "docteur", "doctor", "doctora",
           "profesor", "profesora", "el", "la"}
# Names looked at by hand and kept: (item id, the name).
NAME_OK: set[tuple[str, str]] = set()


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


def _caps(text: str) -> tuple[set[str], set[str]]:
    """(capitalised words in mid-sentence, capitalised words that open a sentence)."""
    mid, first = set(), set()
    for sent in re.split(r"(?<=[.?!:])\s+|\n", str(text)):
        for i, m in enumerate(re.finditer(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’\-]*", sent)):
            w = m.group(0).replace("’s", "").replace("'s", "")
            if w[:1].isupper() and w not in _NOT_NAMES:
                (first if i == 0 else mid).add(w)
    return mid, first


_TITLE_EN = r"(?:Mr|Mrs|Ms|Miss|Dr|Mister|Madam|Madame|Monsieur|Señor|Señora|Teacher|Doctor|Professor)\.?"


def _speaker_forms(item: dict, lang: str) -> set[str]:
    """The speakers' names as an English question would write them (folded): the name itself in Spanish and
    French, its romanisation in Chinese, Japanese and Korean."""
    out: set[str] = set()
    for n in _names(item):
        if lang == "zh":
            from sect_academy.lexicon import zh
            n = " ".join(zh.romanise(t["t"]) or t["t"] for t in zh.segment(n) if t["k"])
        elif lang == "ja":
            from sect_academy.lexicon import ja_rules
            n = ja_rules.romaji(n, macrons=False)
        elif lang == "ko":
            from sect_academy.lexicon import ko
            n = ko.romanise(n)
        out |= {_fold(w) for w in re.findall(r"[^\W\d_]+", n) if _fold(w) not in _TITLES and len(w) > 1}
    return out - {"laoshi", "yisheng", "xiansheng", "jingli", "daifu", "san", "ssi"}


def name_problems(item: dict, lang: str) -> list[str]:
    """A person's name used in a question (its text, its keyed answer, the steps of an order question) must be
    spoken in a line or shown in the scene: the listener has only voices and the scene to tell who is who.
    A name is: a speaker's name, a word after a title (Mr Gil) or a possessive (Ana's). In Spanish and
    French it must be in a line's own words; in Chinese, Japanese and Korean, where the question writes it
    in English, it is matched through the line's romanisation or its translation."""
    lines = item.get("lines") or []
    script = lang in ("zh", "ja", "ko")
    scene = _fold(item.get("scene", ""))
    l1 = [_fold(ln.get("l1", "")) for ln in lines]
    l2 = [_fold(ln.get("l2", "")) for ln in lines]
    rom = [_fold(ln.get("rom", "")).replace(" ", "").replace("-", "") for ln in lines]
    speakers = _speaker_forms(item, lang)
    out = []
    seen: set[str] = set()
    for q in item.get("questions") or []:
        parts = [str(q.get("q", ""))] + ([str(q.get("answer", ""))] if q.get("kind") == "choose" else []) + [str(x) for x in q.get("items") or []]
        for text in parts:
            cands = set(re.findall(rf"\b{_TITLE_EN}\s+([A-ZÀ-Ý][\w\-]+)", text))
            cands |= set(re.findall(r"\b([A-ZÀ-Ý][\w\-]+)(?:'s|’s)", text))
            cands |= {w for w in re.findall(r"[A-ZÀ-Ý][\w\-]+", text) if _fold(w) in speakers}
            for w in sorted(cands - _NOT_NAMES):
                f = _fold(w)
                if w in seen or w.isupper() or (str(item.get("id")), w) in NAME_OK:
                    continue
                seen.add(w)
                if re.search(rf"\b{re.escape(f)}\b", scene):
                    continue
                if script:
                    ok = any(f in b or re.search(rf"\b{re.escape(f)}\b", a) for a, b in zip(l1, rom))
                else:
                    ok = any(re.search(rf"\b{re.escape(f)}\b", b) for b in l2)
                if not ok:
                    out.append(f"the name {w} is used in a question but is not spoken in a line or shown in the scene")
    return out


def _about(question: str, word: str, h) -> bool:
    """Is a "What do you think X means?" question about this unknown word? It must name the word: as it is
    said in the line, or its dictionary form."""
    q = _fold(question)
    forms = {word, *(h.keys(word) if h else ())}
    if h and h.code == "ko":
        forms |= set(h._stems(word))
    return any(len(f) > 0 and not f.startswith(("#", "=")) and _fold(f) in q for f in forms)


def check_file(path: Path, verbose: bool = False) -> tuple[list[str], list[dict]]:
    """(problems, one row per conversation: id, level, words, coverage, unknown)."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    bad: list[str] = []
    rows: list[dict] = []
    lang = str(doc.get("lang", ""))[:2]
    h = LANGS.get(lang)
    for k in ("id", "title", "track", "addon", "lang", "units"):
        if not doc.get(k):
            bad.append(f"{path.name}: no {k}")
    if doc.get("addon") != "listen":
        bad.append(f"{path.name}: addon is listen")
    track = doc.get("track")
    if track not in packs.tracks():
        return bad + [f"{path.name}: unknown track {track!r}"], rows
    course = {u["id"]: p.get("level") for p in stages(track) for u in p["units"]}
    order = list(course)
    taught = taught_by(track, lang) if h else {}
    if not h:
        print(f"{path.name}: no coverage check for {lang!r} yet (schema only)")
    seen: set[str] = set()
    last_after = -1
    for unit in doc.get("units") or []:
        uid = str(unit.get("id"))
        for k in ("id", "title", "goal", "after", "level", "notes", "items"):
            if not unit.get(k):
                bad.append(f"{uid}: no {k}")
        if uid in seen:
            bad.append(f"{uid}: id used twice")
        seen.add(uid)
        after, level = unit.get("after"), unit.get("level")
        if after not in course:
            bad.append(f"{uid}: after {after!r} is not a unit of the {track} course")
            continue
        if level not in FLOOR or course[after] != level:
            bad.append(f"{uid}: level {level!r}, but {after} is in {course[after]}")
            continue
        if order.index(after) < last_after:
            bad.append(f"{uid}: after {after} is earlier than the unit before it")
        last_after = order.index(after)
        items = unit.get("items") or []
        if len(items) != 3:
            bad.append(f"{uid}: {len(items)} conversations, 3 wanted")
        not_said = 0
        thirds = 0
        for item in items:
            iid = str(item.get("id"))
            if iid in seen:
                bad.append(f"{iid}: id used twice")
            seen.add(iid)
            if not iid.startswith(uid + "-"):
                bad.append(f"{iid}: id should start with {uid}-")
            for k in ("type", "title", "scene", "lines", "questions"):
                if not item.get(k):
                    bad.append(f"{iid}: no {k}")
            if item.get("type") != "listening":
                bad.append(f"{iid}: type is listening")
            lines = item.get("lines") or []
            lo, hi = LINES[level]
            if not lo <= len(lines) <= hi:
                bad.append(f"{iid}: {len(lines)} lines, {lo}-{hi} at {level}")
            who = {}
            for i, ln in enumerate(lines):
                for k in ("who", "name", "l2", "l1") + (("rom",) if h and h.needs_rom else ()):
                    if not str(ln.get(k, "")).strip():
                        bad.append(f"{iid} line {i}: no {k}")
                if who.setdefault(ln.get("who"), ln.get("name")) != ln.get("name"):
                    bad.append(f"{iid} line {i}: speaker {ln.get('who')} has two names")
                if h and (str(ln.get("l2")), str(ln.get("rom"))) not in ROM_OK:
                    bad += [f"{iid} line {i}: {p}" for p in h.rom_problems(ln)]
            if len(who) < 2 or len(who) > (2 if level == "A1" else 3):
                bad.append(f"{iid}: {len(who)} speakers")
            thirds += len(who) == 3
            if level == "A1":                                    # two speakers who use each other's names
                text = " ".join(str(ln.get("l2")) for ln in lines)
                for n in who.values():
                    if n and str(n).lower() not in text.lower():
                        bad.append(f"{iid}: the name {n} is never said")
            bad += [f"{iid}: {p}" for p in name_problems(item, lang)]
            bad += [f"{iid}: {p}" for p in giveaways(item, track)]
            qs = item.get("questions") or []
            if not 6 <= len(qs) <= 8:
                bad.append(f"{iid}: {len(qs)} questions, 6-8 wanted")
            if sum(q.get("stage") == "gist" for q in qs) < 2 or sum(q.get("stage") == "detail" for q in qs) < 3:
                bad.append(f"{iid}: at least 2 gist and 3 detail questions")
            if level not in ("A1", "A2") and (len(qs) < 7 or sum(q.get("stage") == "detail" for q in qs) < 4):
                bad.append(f"{iid}: from B1, 7-8 questions with at least 4 on detail")
            if len({q.get("q") for q in qs}) != len(qs):
                bad.append(f"{iid}: a question is asked twice")
            for n, q in enumerate(qs):
                bad += _question(f"{iid} q{n}", q, len(lines))
                not_said += q.get("kind") == "tfn" and q.get("answer") == "not said"
            pred = item.get("predict")
            if pred:
                opts, heard = pred.get("options") or [], pred.get("heard") or []
                text = "".join(str(ln.get("l2")) for ln in lines).replace(" ", "")
                spoken = {_bare(w) for ln in lines for w in str(ln.get("l2")).split()}
                if len(opts) != 6 or len(set(opts)) != 6 or not pred.get("q"):
                    bad.append(f"{iid}: predict needs q and 6 different options")
                if h and h.needs_rom and len(pred.get("options_rom") or []) != len(opts):
                    bad.append(f"{iid}: predict needs options_rom, one per option")
                if not heard or not set(heard) < set(opts):
                    bad.append(f"{iid}: predict heard is some (not all) of the options")
                for o in opts:
                    said = o in spoken if lang == "ja" else str(o).replace(" ", "") in text
                    if said != (o in heard):
                        bad.append(f"{iid}: predict option {o} is {'not ' if o in heard else ''}in the conversation")
            if not h:
                continue
            # coverage
            names = _names(item)
            known = taught[after]
            words = [w for ln in lines for w in h.words(str(ln.get("l2", "")), names)]
            unknown = [w for w in words if not h.known(w, known)]
            cover = 1 - len(unknown) / max(1, len(words))
            kinds = sorted(set(unknown))
            rows.append({"id": iid, "level": level, "words": len(words), "cover": cover, "unknown": kinds, "after": after})
            if cover < FLOOR[level]:
                bad.append(f"{iid}: coverage {cover:.1%} is under {FLOOR[level]:.0%} at {level}; unknown: {', '.join(kinds)}")
            if len(kinds) > 1:
                bad.append(f"{iid}: {len(kinds)} unknown words ({', '.join(kinds)}), at most one")
            elif len(kinds) == 1:
                asks = [str(q.get("q", "")) for q in qs if str(q.get("q", "")).startswith("What do you think")]
                if not asks:
                    bad.append(f"{iid}: the unknown word {kinds[0]} needs a 'What do you think ... means?' question")
                elif not any(_about(a, kinds[0], h) for a in asks):
                    bad.append(f"{iid}: the 'What do you think ... means?' question is not about the unknown word {kinds[0]}")
            for p in h.extra(iid, unit, item, known):
                ln_i = re.search(r"line (\d+)", p)
                ln = lines[int(ln_i.group(1))] if ln_i else {}
                if "say" in p and "SAY_OK" in p and (str(ln.get("say")), str(ln.get("l2"))) in SAY_OK:
                    continue
                bad.append(p)
            if verbose:
                print(f"  {iid}: {len(words)} words, {cover:.1%}" + (f", unknown {kinds}" if kinds else ""))
        if not not_said:
            bad.append(f"{uid}: no tfn question answered 'not said'")
        if thirds > 1:
            bad.append(f"{uid}: a third speaker in {thirds} conversations, one at most")
    return bad, rows


def vocab(lang: str, unit: str) -> None:
    """Print what the course has taught by a unit, newest unit last (for writing a conversation)."""
    track = next(t for t, v in packs.tracks().items() if str(v["lang"])[:2] == lang)
    h = LANGS[lang]
    seen: set[str] = set()
    for p in stages(track):
        for u in p["units"]:
            new = []
            for it in u["items"]:
                for t in _item_texts(it):
                    for w in h.words(t):
                        if w not in seen:
                            seen.add(w)
                            new.append(w)
            print(f"{u['id']} {u['title']}: {' '.join(new)}")
            if u["id"] == unit:
                return


def main(argv: list[str]) -> int:
    packs.load_all()
    if argv[:1] == ["--vocab"]:
        vocab(argv[1], argv[2] if len(argv) > 2 else "")
        return 0
    verbose = "-v" in argv
    wanted = [a for a in argv if not a.startswith("-")]
    files = listening_files(wanted)
    if not files:
        print(f"no listening packs in {PACKS}")
        return 1
    failed = 0
    for path in files:
        bad, rows = check_file(path, verbose)
        failed += len(bad)
        for level in sorted({r["level"] for r in rows}):
            cov = [r["cover"] for r in rows if r["level"] == level]
            print(f"{path.name} {level}: {len(cov)} conversations, coverage min {min(cov):.1%}, median {statistics.median(cov):.1%}")
        for r in rows:
            if r["unknown"]:
                print(f"  {r['id']} ({r['words']} words, {r['cover']:.1%}): unknown {', '.join(r['unknown'])}")
        for b in bad:
            print("  PROBLEM", b)
    print("all conversations pass" if not failed else f"{failed} problem(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
