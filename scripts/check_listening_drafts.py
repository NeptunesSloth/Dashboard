"""Check the listen-first conversation drafts in docs/listening_drafts/*.yaml.

    python scripts/check_listening_drafts.py                 # every draft file; exit 1 on any problem
    python scripts/check_listening_drafts.py mandarin -v     # one file (name without .yaml), with per-line detail
    python scripts/check_listening_drafts.py --vocab ja ja1-12   # what the course has taught by that unit

Three checks per conversation (docs/research/notes/polyglot_methods_and_learner_differences.md,
"The listen-first conversation, specified to build"):

* **schema**: ids unique, ``after`` names a course unit, every line has who / name / l2 / l1 (and ``rom`` in
  Chinese, Japanese, Korean), 6-8 questions with at least 2 gist and 3 detail, the answer among the options,
  ``lines`` indexes in range, one "not said" per unit, the prediction's words heard or not as it claims;
* **coverage**: the share of running words the course has taught by the unit's ``after`` (the level packs of
  the track, taken in order): 98% at A1, 95% at A2, names exempt, inflected forms counted through the
  repo's lexicon modules; at most one unknown word, and then a "What do you think ... means?" question;
* **romanisation** (zh / ja / ko): ``rom`` regenerated with the repo's tools the way tests/test_content_checks.py
  does; a Japanese ``l2_k`` uses only kanji taught by then and reads as its kana; ``say`` reads as the line.

Spanish and French (``Romance``) also refuse a verb form in a tense the course has not reached and anything
a voice may misread (digits, symbols, abbreviations).

A language is checked by its entry in ``LANGS`` below. To add one: write a ``Lang`` subclass giving
``words`` (the running words of a text) and ``keys`` (what a word counts as: itself and its dictionary form),
and register it. A language with no entry gets the schema check only, and says so.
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

from sect_academy import engine, packs  # noqa: E402

DRAFTS = ROOT / "docs" / "listening_drafts"
FLOOR = {"A1": 0.98, "A2": 0.95}
LINES = {"A1": (4, 6), "A2": (8, 12)}
TFN = ("true", "false", "not said")
_HAN = re.compile(r"[一-鿿々]")
_EDGE = "、。？！…「」『』・〜 ?!.,"


def _tight(s: str) -> str:
    return engine._norm(s).replace(" ", "").replace("'", "")


def _bare(s: str) -> str:
    """A word without the punctuation around it."""
    return engine._PUNCT.sub(" ", str(s)).strip()


# ---------------------------------------------------------------------------
# the course: what has been taught by each unit
# ---------------------------------------------------------------------------
def _item_texts(it: dict) -> list[str]:
    """Every target-language sentence or word an item shows the learner."""
    out = []
    if it["type"] == "glyph":
        return out
    for k in ("l2", "ex"):
        if it.get(k):
            out.append(str(it[k]))
    if it["type"] == "cloze":
        out.append(str(it["text"]).replace("___", str(it["answer"])))
    for a in it.get("alt") or []:
        if engine.is_script(str(a)) or it["type"] == "cloze":
            out.append(str(a))
    for ln in it.get("lines") or []:
        out.append(str(ln["l2"]))
    return out


def stages(track_id: str) -> list[dict]:
    track = packs.tracks()[track_id]
    return [packs.get(pid) for pid in track["stages"]]


class Lang:
    """What a language needs for the coverage count. ``words(text, names)`` -> the running words (names
    left out); ``keys(word)`` -> what the word counts as; a word is known when it shares a key with a
    word the course has shown."""
    code = ""
    needs_rom = False

    def words(self, text: str, names: tuple[str, ...] = ()) -> list[str]:
        return [w for w in _bare(text).split() if w not in names]

    def keys(self, word: str) -> set[str]:
        return {word.lower()}

    def known(self, word: str, taught: dict) -> bool:
        return bool(self.keys(word) & taught["keys"])

    def learn(self, it: dict, taught: dict) -> None:
        for t in _item_texts(it):
            for w in self.words(t):
                taught["keys"] |= self.keys(w)

    def extra(self, where: str, unit: dict, item: dict, taught: dict) -> list[str]:
        return []

    def rom_problems(self, ln: dict) -> list[str]:
        return []


class Zh(Lang):
    """Mandarin: words by the reader's segmenter (``zh.segment``); every character must have been met too."""
    code, needs_rom = "zh", True
    # A word the segmenter joins that the course teaches as its parts, each checked by hand: the meaning is
    # the parts' meaning (这 + 个), so it is not a new word to the learner.
    PARTS_OK = {"这个", "那个", "哪个", "几个", "一个", "两个", "不是", "不好", "不要", "不会", "不去", "不想", "不能", "不在", "还有",
                "很好", "我的", "你的",
                "好朋友", "几岁", "知道了", "星期二", "星期三", "星期四", "星期五", "星期六", "中国人", "美国人"}
    # A word the course only shows inside a longer one the segmenter keeps whole (在那儿): known once that is.
    INSIDE = {"那儿": "在那儿"}
    TITLES = ("老师", "医生", "大夫", "先生", "经理")

    def _strip(self, text: str, names) -> str:
        """The text without the speakers' names: 张老师 the teacher is also 张 when she gives her surname."""
        for n in sorted(names, key=len, reverse=True):
            text = text.replace(n, "，")
        for n in names:
            for t in self.TITLES:
                if n.endswith(t) and len(n) > len(t):
                    text = text.replace(n[:-len(t)], "，")
        return text

    def words(self, text, names=()):
        from sect_academy.lexicon import zh
        text = self._strip(text, names)
        return [t["t"] for t in zh.segment(text) if t["k"] and _HAN.search(t["t"])]

    def keys(self, word):
        return {word}

    def learn(self, it, taught):
        if it["type"] == "glyph":
            taught["chars"] |= set(_HAN.findall(str(it["l2"])))
            if it.get("l1"):
                taught["keys"].add(str(it["l2"]))
            return
        for t in _item_texts(it):
            taught["chars"] |= set(_HAN.findall(t))
            taught["keys"] |= set(self.words(t))

    def known(self, word, taught):
        from sect_academy.lexicon import zh
        if word in taught["keys"]:
            return True
        if zh.number_value(word) is not None and set(word) <= taught["chars"]:
            return True
        if word in self.PARTS_OK:
            return self._made_of(word, taught["keys"])
        return self.INSIDE.get(word) in taught["keys"]

    @staticmethod
    def _made_of(word: str, keys: set[str]) -> bool:
        ok = [True] + [False] * len(word)
        for j in range(1, len(word) + 1):
            ok[j] = any(ok[i] and word[i:j] in keys for i in range(j))
        return ok[-1]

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


class Ja(Lang):
    """Japanese: the course writes kana with spaces between words, so a word is a spaced piece; a
    conjugated form counts as its dictionary form (``ja.find``), a number with its counter by the counter."""
    code, needs_rom = "ja", True

    def words(self, text, names=()):
        out = []
        for w in _bare(text).split():
            for h in ("さん", "くん", "ちゃん", "せんせい"):
                if w.endswith(h) and w[:-len(h)] in names:
                    w = h
            if w not in names:
                out.append(w)
        return out

    @lru_cache(maxsize=None)                                    # noqa: B019
    def keys(self, word):
        from sect_academy.lexicon import ja
        out = {word}
        num = ja.number_at(word, 0)
        if num and num[0] == len(word):
            return {"#" + str(ja.COUNTERS.get(num[2], num[2]))}
        for _sc, _i, term, _why in ja.find(word):
            out.add(term)
        return frozenset(out)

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

    def learn(self, it, taught):
        if it["type"] == "glyph":
            if _HAN.fullmatch(str(it["l2"])):
                taught["kanji"].add(str(it["l2"]))
            return
        super().learn(it, taught)
        pairs = [(it.get("l2"), it.get("l2_k")), (it.get("ex"), it.get("ex_k"))]
        pairs += [(ln.get("l2"), ln.get("l2_k")) for ln in it.get("lines") or []]
        for kana, kanji in pairs:
            if kana and kanji and len(str(kana).split()) == len(str(kanji).split()):
                for a, b in zip(str(kana).split(), str(kanji).split()):
                    if a != b:
                        taught["spell"][_bare(a)] = _bare(b)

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


class Ko(Lang):
    """Korean: a word is a spaced piece with its particles and endings; it counts as the dictionary form
    ``ko.lookup`` finds (and the other readings it offers), a Sino-Korean number as a number."""
    code, needs_rom = "ko", True

    def words(self, text, names=()):
        out = []
        for w in _bare(text).split():
            if any(w.startswith(n) for n in names):
                continue
            out.append(w)
        return out

    @lru_cache(maxsize=None)                                    # noqa: B019
    def keys(self, word):
        from sect_academy.lexicon import ko
        out = {word}
        r = ko.lookup(word)
        if r.get("found"):
            out.add(r.get("lemma") or word)
        return frozenset(out)

    @lru_cache(maxsize=None)                                    # noqa: B019
    def _also(self, word):
        from sect_academy.lexicon import ko
        r = ko.lookup(word)
        return frozenset(a["lemma"] for a in r.get("also") or [] if a.get("lemma"))

    # A compound written as one word whose parts the course teaches, checked by hand: 지하철 + 역.
    PARTS_OK = {"지하철역": ("지하철", "역")}

    @lru_cache(maxsize=None)                                    # noqa: B019
    def _stems(self, word):
        """The word with a particle taken off (민수가 -> 민수), for nouns the dictionary does not list."""
        from sect_academy.lexicon import ko
        return frozenset(c[0] for c in ko.candidates(word) if c[1] in ("particle", "exact") and len(c[0]) > 1)

    def known(self, word, taught):
        from sect_academy.lexicon import ko
        if (self.keys(word) | self._also(word)) & taught["keys"]:
            return True
        for stem in self._stems(word):
            if stem in taught["keys"] or ko.sino_number(stem) is not None:
                return True
            parts = self.PARTS_OK.get(stem)
            if parts and all(self.known(x, taught) for x in parts):
                return True
        return False

    def extra(self, where, unit, item, taught):
        return [f"{where} line {i}: digits or Latin letters in the line" for i, ln in enumerate(item["lines"])
                if re.search(r"[0-9０-９A-Za-z]", str(ln["l2"]))]

    def rom_problems(self, ln):
        from sect_academy.lexicon import ko
        want = ko.romanise(str(ln["l2"]))
        if _tight(ln.get("rom", "")) == _tight(want):
            return []
        return [f"romanisation differs from the sound rules: {ln.get('rom')!r}, expected {want!r}"]


class Romance(Lang):
    """Spanish and French: words by the reader's segmenter; a word counts as itself and the dictionary forms
    ``lookup`` gives (quiero -> querer, l'addition -> addition, du -> de). Names are left out: the speakers'
    labels and any word capitalised in mid-sentence (neither language capitalises anything else).
    Counting an inflected form through its verb would let in a tense the course has not reached, so ``extra``
    refuses a verb form none of whose readings is in a tense seen by then (unless that very form was shown),
    and anything a voice may misread: digits, symbols, abbreviations."""
    _STARTS = ".?!…¿¡:—–«»\"“”("
    _TRAPS = re.compile(r"[0-9€$%&/+=@#*]|\b(?:Sr|Sra|Srta|Dr|Dra|Ud|Uds|M|Mme|Mlle|etc|pág|tel|nº|n°)\.|\b(?:h|km|kg)\b")

    def __init__(self, code: str):
        self.code = code

    @property
    def _mod(self):
        from sect_academy import lexicon
        return lexicon.get(self.code)

    def words(self, text, names=()):
        skip = {t["k"] for n in names for t in self._mod.segment(str(n)) if t["k"]}
        out, start = [], True
        for t in self._mod.segment(str(text)):
            if not t["k"]:
                start = start or any(c in self._STARTS for c in t["t"])
                continue
            name = t["k"] in skip or (not start and t["t"][:1].isupper())
            start = False
            if not name:
                out.append(t["k"])
        return out

    @lru_cache(maxsize=None)                                    # noqa: B019
    def _look(self, word):
        r = self._mod.lookup(word, {})
        keys = {word}
        if r.get("found"):
            keys |= {str(x["lemma"]).lower() for x in [r, *(r.get("also") or [])] if x.get("lemma")}
        return frozenset(keys), self._tenses(str(r.get("gram") or ""))

    @staticmethod
    def _tenses(gram: str) -> tuple[str, ...]:
        """The tenses a form may be, first reading first: 'ser / ir, preterite, 1st person singular (yo)'."""
        out = []
        for reading in gram.split(" · "):
            if "=" in reading.split(",")[0]:                    # an elision note, not a verb form
                continue
            for n, part in enumerate(reading.split(" + ")[0].split(";")):
                f = [x.strip() for x in part.split(",")]
                t = f[1] if n == 0 and len(f) > 1 else f[0] if n else ""
                if t and t not in out:
                    out.append(t)
        return tuple(out)

    def keys(self, word):
        return self._look(word)[0]

    @staticmethod
    def _parts(word: str) -> list[str]:
        """excuse-moi, trente-cinq: a hyphenated word is also the words it is made of."""
        return [x for x in word.split("-") if x] if "-" in word else []

    def known(self, word, taught):
        if self.keys(word) & taught["keys"]:
            return True
        parts = self._parts(word)
        return bool(parts) and all(self.keys(x) & taught["keys"] for x in parts)

    def learn(self, it, taught):
        for t in _item_texts(it):
            for w in [x for w in self.words(t) for x in (w, *self._parts(w))]:
                keys, tenses = self._look(w)
                taught["keys"] |= keys
                taught["keys"].add("=" + w)                     # this very form was shown
                if tenses:
                    taught["keys"].add("#" + tenses[0])         # a tense met (its first reading)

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


LANGS: dict[str, Lang] = {"zh": Zh(), "ja": Ja(), "ko": Ko(), "es": Romance("es"), "fr": Romance("fr")}

# Lines whose ``say`` the dictionary reads another way than the kana line, each checked by hand: (say, kana line).
SAY_OK: set[tuple[str, str]] = set()
# Lines whose romanisation the tools cannot confirm, each checked by hand: (l2, rom).
ROM_OK: set[tuple[str, str]] = set()


@lru_cache(maxsize=None)
def taught_by(track_id: str, lang: str) -> dict[str, dict]:
    """{course unit id: what has been taught by the end of it} over the track's stages in order."""
    h = LANGS[lang]
    now = {"keys": set(), "chars": set(), "kanji": set(), "spell": {}}
    out = {}
    for p in stages(track_id):
        for u in p["units"]:
            for it in u["items"]:
                h.learn(it, now)
            out[u["id"]] = {"keys": set(now["keys"]), "chars": set(now["chars"]), "kanji": set(now["kanji"]),
                            "spell": dict(now["spell"]), "level": p.get("level")}
    return out


# ---------------------------------------------------------------------------
# one draft file
# ---------------------------------------------------------------------------
def _names(item: dict) -> tuple[str, ...]:
    return tuple(sorted({str(ln.get("name", "")) for ln in item.get("lines") or [] if ln.get("name")}, key=len, reverse=True))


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


def check_file(path: Path, verbose: bool = False) -> tuple[list[str], list[dict]]:
    """(problems, one row per conversation: id, level, words, coverage, unknown)."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    bad: list[str] = []
    rows: list[dict] = []
    lang = str(doc.get("lang", ""))[:2]
    h = LANGS.get(lang)
    for k in ("pack", "title", "track", "addon", "lang", "units"):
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
        for k in ("id", "title", "after", "level", "note", "items"):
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
            qs = item.get("questions") or []
            if not 6 <= len(qs) <= 8:
                bad.append(f"{iid}: {len(qs)} questions, 6-8 wanted")
            if sum(q.get("stage") == "gist" for q in qs) < 2 or sum(q.get("stage") == "detail" for q in qs) < 3:
                bad.append(f"{iid}: at least 2 gist and 3 detail questions")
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
            elif len(kinds) == 1 and not any(str(q.get("q", "")).startswith("What do you think") for q in qs):
                bad.append(f"{iid}: the unknown word {kinds[0]} needs a 'What do you think ... means?' question")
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
    files = sorted(p for p in DRAFTS.glob("*.yaml") if not wanted or p.stem in wanted)
    if not files:
        print(f"no draft files in {DRAFTS}")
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
    print("all drafts pass" if not failed else f"{failed} problem(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
