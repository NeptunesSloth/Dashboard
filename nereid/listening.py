"""Listen-first conversations (item type ``listening``; the "Listening" add-on packs, ``addon: listen``).

Spec: docs/research/notes/polyglot_methods_and_learner_differences.md, "The listen-first conversation,
specified to build". Three things live here:

* **coverage**: what a word counts as in each language (``LANGS``), what the course has taught by a unit
  (``taught_by``), and so the share of a conversation's running words a learner knows. The same code is
  used three times: ``python -m nereid.packs`` (98% at A1, 95% from A2, against the course up to the
  unit's ``after``), ``scripts/check_listening.py`` (the full content checker) and the run-time gate
  (``ready``: a conversation is offered only when the learner has met ``GATE`` of its words).
* **the visit**: which 4-5 of a conversation's 6-8 questions are asked (``draw``; a different draw on
  return), the exercise the page gets (``exercise``: what to speak, never the answers), and
* **grading**, all server-side: ``answer`` (first answers only), ``reveal`` (the transcript; opened before
  every question was answered caps the result at Hard), ``hard`` (what made it hard, and the follow-up),
  ``gapfill`` (a line with one to three words blanked: hear it, type the words; ``gap_words`` chooses them),
  ``dictation`` (hear a line, type it), ``read`` (the reading version: nothing is scheduled).

One card per conversation: every issued question right, before the transcript was opened, is Good; one
wrong is Hard; more is Again. The card is scheduled through ``engine.answer`` like any other.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path

from . import packs, state

GATE = 0.95                       # run time: the share of a conversation's words the learner must have met
FLOOR = {"A1": 0.98, "A2": 0.95, "B1": 0.95, "B2": 0.95, "C1": 0.95}  # authoring: the share the course must have taught by the unit's ``after``
RATE = {"A1": 0.8, "A2": 0.9}     # the voice's rate on a first hearing (1.0 from B1, and once understood)
PAUSE = {"A1": 700, "A2": 450}    # ms between turns
NEW_PER_DAY = 2                   # new conversations a day (plus any "learn more")
PER_SESSION = 2                   # conversations one session holds (each takes minutes)
TFN = ("true", "false", "not said")
HARD = ("fast", "words", "apart", "thread", "nothing")
GAPS_MAX = 3                      # "fill the gaps": at most this many words of a line are blanked
COMMON = 0.2                      # a word heard in this share of a course's conversations is asked for last (de, です, 的)
_HAN = re.compile(r"[一-鿿々]")
_PUNCT = re.compile(r"[¿¡?!.,;:\"“”«»()\[\]…。，、？！：；「」『』（）《》·〜～]")
_EDGES = re.compile(rf"^({_PUNCT.pattern}*)(.*?)({_PUNCT.pattern}*)$", re.S)


def _bare(s: str) -> str:
    """A word without the punctuation around it."""
    return _PUNCT.sub(" ", str(s)).strip()


def stem(pack_or_lang) -> str:
    lang = pack_or_lang.get("lang", "") if isinstance(pack_or_lang, dict) else pack_or_lang
    return str(lang or "").replace("_", "-").split("-")[0].lower()


# ---------------------------------------------------------------------------
# coverage: what a word counts as, and what has been taught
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
        if any(ord(ch) >= 0x2E80 for ch in str(a)) or it["type"] == "cloze":
            out.append(str(a))
    for ln in it.get("lines") or []:
        out.append(str(ln["l2"]))
    return out


def names(item: dict) -> tuple[str, ...]:
    """The speakers' names (never counted as words)."""
    return tuple(sorted({str(ln.get("name", "")) for ln in item.get("lines") or [] if ln.get("name")}, key=len, reverse=True))


class Lang:
    """What a language needs for the coverage count. ``words(text, names)`` -> the running words (names
    left out); ``keys(word)`` -> what the word counts as; a word is known when it shares a key with a
    word the course has shown, or is one of ``ALWAYS`` (function words so common that they count as
    known from the first day, so natural wording is not blocked)."""
    code = ""
    needs_rom = False
    ALWAYS: frozenset = frozenset()

    def words(self, text: str, names: tuple[str, ...] = ()) -> list[str]:
        return [w for w in _bare(text).split() if w not in names]

    def pieces(self, text: str, names: tuple[str, ...] = ()) -> list[tuple[str, bool]]:
        """The text cut into pieces that join back to it, each with whether it is a word that can be asked
        for (blanked in "fill the gaps"): never a name, punctuation or a space. The same cut as ``words``."""
        out: list[tuple[str, bool]] = []
        for chunk in re.split(r"(\s+)", str(text)):
            if not chunk:
                continue
            if chunk.isspace():
                out.append((chunk, False))
                continue
            lead, core, tail = _EDGES.match(chunk).groups()
            out += [(x, ask) for x, ask in ((lead, False), (core, bool(core) and self._askable(core, names)), (tail, False)) if x]
        return out

    def _askable(self, word: str, names: tuple[str, ...]) -> bool:
        return word not in names

    def keys(self, word: str) -> set[str]:
        return {word.lower()}

    def known(self, word: str, taught: dict) -> bool:
        return bool(self.keys(word) & taught["keys"])

    def learn(self, it: dict, taught: dict) -> None:
        for t in _item_texts(it):
            for w in self.words(t):
                taught["keys"] |= self.keys(w)

    # content-only checks, filled in by scripts/check_listening.py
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
        from .lexicon import zh
        text = self._strip(text, names)
        return [t["t"] for t in zh.segment(text) if t["k"] and _HAN.search(t["t"])]

    def pieces(self, text, names=()):
        from .lexicon import zh
        who = set(names) | {n[:-len(t)] for n in names for t in self.TITLES if n.endswith(t) and len(n) > len(t)}
        cut = re.compile("(" + "|".join(re.escape(n) for n in sorted(who, key=len, reverse=True)) + ")") if who else None
        out = []
        for chunk in (cut.split(str(text)) if cut else [str(text)]):
            if chunk in who:
                out.append((chunk, False))
            elif chunk:
                out += [(t["t"], bool(t["k"]) and bool(_HAN.search(t["t"]))) for t in zh.segment(chunk)]
        return out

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
        from .lexicon import zh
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


class Ja(Lang):
    """Japanese: the course writes kana with spaces between words, so a word is a spaced piece; a
    conjugated form counts as its dictionary form (``ja.find``), a number with its counter by the counter."""
    code, needs_rom = "ja", True
    HONORIFICS = ("さん", "くん", "ちゃん", "せんせい")

    def words(self, text, names=()):
        out = []
        for w in _bare(text).split():
            for h in self.HONORIFICS:
                if w.endswith(h) and w[:-len(h)] in names:
                    w = h
            if w not in names:
                out.append(w)
        return out

    def _askable(self, word, names):
        return word not in names and not any(word.endswith(h) and word[:-len(h)] in names for h in self.HONORIFICS)

    @lru_cache(maxsize=None)                                    # noqa: B019
    def keys(self, word):
        from .lexicon import ja
        out = {word}
        num = ja.number_at(word, 0)
        if num and num[0] == len(word):
            return {"#" + str(ja.COUNTERS.get(num[2], num[2]))}
        for _sc, _i, term, _why in ja.find(word):
            out.add(term)
        return frozenset(out)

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

    def _askable(self, word, names):
        return not any(word.startswith(n) for n in names)

    @lru_cache(maxsize=None)                                    # noqa: B019
    def keys(self, word):
        from .lexicon import ko
        out = {word}
        r = ko.lookup(word)
        if r.get("found"):
            out.add(r.get("lemma") or word)
        return frozenset(out)

    @lru_cache(maxsize=None)                                    # noqa: B019
    def _also(self, word):
        from .lexicon import ko
        r = ko.lookup(word)
        return frozenset(a["lemma"] for a in r.get("also") or [] if a.get("lemma"))

    # A compound written as one word whose parts the course teaches, checked by hand: 지하철 + 역.
    PARTS_OK = {"지하철역": ("지하철", "역")}

    @lru_cache(maxsize=None)                                    # noqa: B019
    def _stems(self, word):
        """The word with a particle taken off (민수가 -> 민수), for nouns the dictionary does not list."""
        from .lexicon import ko
        return frozenset(c[0] for c in ko.candidates(word) if c[1] in ("particle", "exact") and len(c[0]) > 1)

    def known(self, word, taught):
        from .lexicon import ko
        if (self.keys(word) | self._also(word)) & taught["keys"]:
            return True
        for s in self._stems(word):
            if s in taught["keys"] or ko.sino_number(s) is not None:
                return True
            parts = self.PARTS_OK.get(s)
            if parts and all(self.known(x, taught) for x in parts):
                return True
        return False


class Romance(Lang):
    """Spanish and French: words by the reader's segmenter; a word counts as itself and the dictionary forms
    ``lookup`` gives (quiero -> querer, l'addition -> addition, du -> de). Names are left out: the speakers'
    labels and any word capitalised in mid-sentence (neither language capitalises anything else)."""
    _STARTS = ".?!…¿¡:—–«»\"“”("
    # Function words so common that they count as known from the first day (each list checked by hand).
    _ALWAYS = {"es": ("o", "y", "pero", "sí", "no", "más", "bien", "muy", "también"),
               "fr": ("on", "et", "mais", "oui", "non", "ou", "très", "bien", "aussi")}

    def __init__(self, code: str):
        self.code = code
        self.ALWAYS = frozenset(self._ALWAYS.get(code, ()))

    @property
    def _mod(self):
        from . import lexicon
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

    def pieces(self, text, names=()):
        skip = {t["k"] for n in names for t in self._mod.segment(str(n)) if t["k"]}
        out, start = [], True
        for t in self._mod.segment(str(text)):
            if not t["k"]:
                start = start or any(c in self._STARTS for c in t["t"])
                out.append((t["t"], False))
                continue
            name = t["k"] in skip or (not start and t["t"][:1].isupper())
            start = False
            out.append((t["t"], not name and not t["t"].endswith(("'", "’"))))      # never the l' of l'addition alone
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
        if word in self.ALWAYS or self.keys(word) & taught["keys"]:
            return True
        parts = self._parts(word)
        return bool(parts) and all(x in self.ALWAYS or self.keys(x) & taught["keys"] for x in parts)

    def learn(self, it, taught):
        for t in _item_texts(it):
            for w in [x for w in self.words(t) for x in (w, *self._parts(w))]:
                keys, tenses = self._look(w)
                taught["keys"] |= keys
                taught["keys"].add("=" + w)                     # this very form was shown
                if tenses:
                    taught["keys"].add("#" + tenses[0])         # a tense met (its first reading)


LANGS: dict[str, Lang] = {"zh": Zh(), "ja": Ja(), "ko": Ko(), "es": Romance("es"), "fr": Romance("fr")}


def _blank_taught() -> dict:
    return {"keys": set(), "chars": set(), "kanji": set(), "spell": {}}


def _merge(into: dict, d: dict) -> None:
    into["keys"] |= d["keys"]
    into["chars"] |= d["chars"]
    into["kanji"] |= d["kanji"]
    into["spell"].update(d["spell"])


def stages(track_id: str) -> list[dict]:
    track = packs.tracks()[track_id]
    return [packs.get(pid) for pid in track["stages"]]


@lru_cache(maxsize=None)
def _taught_by(track_id: str, lang: str, _token: int) -> dict[str, dict]:
    h = LANGS[lang]
    now = _blank_taught()
    out = {}
    for p in stages(track_id):
        for u in p["units"]:
            for it in u["items"]:
                h.learn(it, now)
            out[u["id"]] = {"keys": set(now["keys"]), "chars": set(now["chars"]), "kanji": set(now["kanji"]),
                            "spell": dict(now["spell"]), "level": p.get("level")}
    return out


def taught_by(track_id: str, lang: str) -> dict[str, dict]:
    """{course unit id: what has been taught by the end of it} over the track's stages in order."""
    return _taught_by(track_id, lang, id(packs.load_all()))


_WORDS: dict[int, tuple[dict, tuple[str, ...]]] = {}


def words_of(item: dict, lang: str) -> tuple[str, ...]:
    """The running words of a conversation, names left out (cached per item)."""
    hit = _WORDS.get(id(item))
    if hit and hit[0] is item:
        return hit[1]
    h = LANGS[lang]
    who = names(item)
    out = tuple(w for ln in item.get("lines") or [] for w in h.words(str(ln.get("l2", "")), who))
    if len(_WORDS) > 5000:
        _WORDS.clear()
    _WORDS[id(item)] = (item, out)
    return out


def cover(item: dict, lang: str, taught: dict) -> tuple[int, list[str]]:
    """(running words, the ones not known) of a conversation against what has been taught."""
    h = LANGS[lang]
    words = words_of(item, lang)
    return len(words), [w for w in words if not h.known(w, taught)]


def coverage_problems(all_packs: dict[str, dict] | None = None) -> list[str]:
    """The known-word rule for every listening pack: each conversation against what the course has
    taught by its unit's ``after`` (98% at A1, 95% from A2; names exempt). Used by ``python -m nereid.packs``."""
    all_packs = all_packs or packs.load_all()
    out: list[str] = []
    for p in all_packs.values():
        if p.get("addon") != "listen" or p.get("kind") != "language":
            continue
        lang = stem(p)
        track = packs.tracks().get(p.get("track"))
        if lang not in LANGS or not track:
            continue
        taught = taught_by(track["id"], lang)
        for u in p["units"]:
            known = taught.get(u.get("after"))
            floor = FLOOR.get(u.get("level"))
            if known is None or floor is None:
                out.append(f"{p['id']}: unit {u['id']}: after / level do not name a course unit of {track['id']}")
                continue
            for it in u["items"]:
                if it["type"] != "listening":
                    continue
                n, unknown = cover(it, lang, known)
                share = 1 - len(unknown) / max(1, n)
                if share < floor:
                    out.append(f"{p['id']}: {it['id']}: {share:.1%} of its words are taught by {u['after']}, under "
                               f"{floor:.0%} at {u['level']} (unknown: {', '.join(sorted(set(unknown)))})")
    return out


# ---------------------------------------------------------------------------
# run time: what this learner has met
# ---------------------------------------------------------------------------
# What an item teaches (``Lang.learn``) is a dictionary lookup for every word of it: seconds for a learner far
# into a course, at every start. It depends on the item's own text and on the lookup, never on the learner, so
# it is kept beside the save file (``<state file>.cache/listen_<lang>.json``) and read back at the next start.
# An entry is used only while the item reads the same (``_item_mark``) and the lookup is the same (``_lookup_mark``:
# this file, the lexicon modules, the language's dictionary files and the course files, by size and time);
# anything else is worked out afresh. Beside it, ``listen_<lang>_gate.json`` keeps the share of each conversation
# the learner knows (``share``) for as long as what they have met is the same (``_met_mark``), so a start at which
# nothing was studied since the last one loads no dictionary at all. The files are memos: losing one costs a
# slower start, nothing else. ``:memory:`` keeps none.
MEMO_VERSION = 1
# lang -> {"mark": str, "items": {item id: [item mark, delta]}, "dirty": bool,
#          "gate": {"met": str, "by": {conversation id: [item mark, share]}}, "gate_dirty": bool}
_memo: dict[str, dict] = {}


def _memo_dir() -> Path | None:
    from . import state
    p = state.path()
    return None if p == ":memory:" else Path(p + ".cache")


def _lookup_mark(lang: str) -> str:
    here = Path(__file__).parent
    files = [Path(__file__), *sorted((here / "lexicon").glob("*.py")), *sorted((here / "dict" / lang).glob("*")),
             *sorted(packs.PACK_DIR.rglob("*.yaml"))]
    h = hashlib.sha1(f"{MEMO_VERSION}:{lang}".encode())
    for f in files:
        try:
            st = f.stat()
            h.update(f"{f.name}:{st.st_size}:{st.st_mtime_ns};".encode())
        except OSError:
            h.update(f"{f.name}:gone;".encode())
    return h.hexdigest()


def _item_mark(it: dict) -> str:
    return hashlib.sha1(json.dumps(it, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _memo_of(lang: str) -> dict:
    m = _memo.get(lang)
    if m is None:
        m = _memo[lang] = {"mark": _lookup_mark(lang), "items": {}, "dirty": False,
                           "gate": {"met": "", "by": {}}, "gate_dirty": False}
        d = _memo_dir()
        if d is not None:
            try:
                raw = json.loads((d / f"listen_{lang}.json").read_text(encoding="utf-8"))
                if isinstance(raw, dict) and raw.get("mark") == m["mark"] and isinstance(raw.get("items"), dict):
                    m["items"] = raw["items"]
            except (OSError, ValueError):
                pass
            try:
                raw = json.loads((d / f"listen_{lang}_gate.json").read_text(encoding="utf-8"))
                if (isinstance(raw, dict) and raw.get("mark") == m["mark"] and isinstance(raw.get("met"), str)
                        and isinstance(raw.get("by"), dict)):
                    m["gate"] = {"met": raw["met"], "by": raw["by"]}
            except (OSError, ValueError):
                pass
    return m


def _memo_read(entry, mark: str) -> dict | None:
    """A kept entry as a ``taught`` block, or None when it is not this item's or is not shaped like one."""
    try:
        got, d = entry
        if got != mark:
            return None
        out = {"keys": set(d["keys"]), "chars": set(d["chars"]), "kanji": set(d["kanji"]), "spell": dict(d["spell"])}
        ok = all(isinstance(x, str) for k in ("keys", "chars", "kanji") for x in out[k])
        return out if ok and all(isinstance(a, str) and isinstance(b, str) for a, b in out["spell"].items()) else None
    except (TypeError, ValueError, KeyError):
        return None


GATE_WRITE_EVERY = 2.0     # seconds between two writes of a language's shares when ``share`` asks for them


def memo_save(now: bool = True) -> None:
    """Write what was worked out since the last write (best effort: a failure only costs a slower start).
    ``now=False`` (``share``, which Home calls for every conversation in a row): a language's shares are
    written at most every ``GATE_WRITE_EVERY`` seconds; the ones left over go out with the next call after
    that, so a page costs a file or two, not one for every conversation."""
    d = _memo_dir()
    for lang, m in _memo.items():
        todo = []
        if m["dirty"]:
            todo.append((f"listen_{lang}.json", {"mark": m["mark"], "items": m["items"]}))
            m["dirty"] = False
        if m["gate_dirty"] and (now or time.monotonic() - m.get("gate_at", -GATE_WRITE_EVERY) >= GATE_WRITE_EVERY):
            todo.append((f"listen_{lang}_gate.json", {"mark": m["mark"], **m["gate"]}))
            m["gate_dirty"], m["gate_at"] = False, time.monotonic()
        if d is None:
            continue
        for name, doc in todo:
            try:
                d.mkdir(parents=True, exist_ok=True)
                tmp = d / (name + ".tmp")
                tmp.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, d / name)
            except OSError:
                pass


@lru_cache(maxsize=65536)          # (bounded: a saved word gets a new entry each time My words is rebuilt)
def _delta(item_id: str, lang: str, _token: int) -> dict:
    d = _blank_taught()
    it = packs.item_index().get(item_id)
    if not it:
        return d
    m, mark = _memo_of(lang), _item_mark(it)
    kept = _memo_read(m["items"].get(item_id), mark)
    if kept is not None:
        return kept
    LANGS[lang].learn(it, d)
    m["items"][item_id] = [mark, {"keys": sorted(d["keys"]), "chars": sorted(d["chars"]), "kanji": sorted(d["kanji"]),
                                  "spell": dict(d["spell"])}]
    m["dirty"] = True
    return d


_known_cache: dict[str, tuple[frozenset, dict]] = {}


_met_cache: tuple | None = None       # (the cards, how many, the last one added, the item index, {language: items met})


def _met(st: dict, lang: str) -> frozenset:
    """The items of a language this learner has met (a card with a review), in any of its courses.

    For the gate, a card the learner has set aside (``st["aside"]``, aside.py) counts as met too, whether it was
    met or not: it will never be introduced, so its words would otherwise hold every conversation that uses them
    back for good, and "Start anyway" never lifts the gate. (Not a conversation set aside: hearing is not
    being taught words.)

    Worked out for every language in one walk of the cards, and kept until a card is added or the courses are
    rebuilt: Home asks this once for every conversation, and a learner a year in has many thousands of cards
    (walking them each time made Home take seconds). A card is only ever added and never loses its reviews,
    so the same cards with the same count and the same newest card hold the same items."""
    global _met_cache
    cards, index = st["cards"], packs.item_index()
    newest = next(reversed(cards), None)
    hit = _met_cache
    if hit is None or hit[0] is not cards or hit[1] != len(cards) or hit[2] != newest or hit[3] is not index:
        all_packs = packs.load_all()
        stems: dict[str, str] = {}
        by: dict[str, set] = {}
        for iid, c in cards.items():
            if c.get("reps") and iid in index:
                pid = index[iid]["pack"]
                if pid not in stems:
                    stems[pid] = stem(all_packs.get(pid) or {})
                by.setdefault(stems[pid], set()).add(iid)
        hit = _met_cache = (cards, len(cards), newest, index, {k: frozenset(v) for k, v in by.items()})
    met = hit[4].get(lang, frozenset())
    put = st.get("aside") if isinstance(st.get("aside"), dict) else {}
    if put:                                   # (not cached: a card is set aside without a card being added)
        all_packs = packs.load_all()
        extra = {iid for iid in put if (index.get(iid) or {}).get("type") not in (None, "listening")
                 and stem(all_packs.get(index[iid]["pack"]) or {}) == lang}
        if extra:
            met = met | frozenset(extra)
    return met


def known_by(st: dict, lang: str) -> dict:
    """What the learner has been shown in a language: every item met (a card with a review), in any of
    that language's courses (levels, add-ons, My words)."""
    index = packs.item_index()
    met = _met(st, lang)
    hit = _known_cache.get(lang)
    if hit and hit[0] == met:
        return hit[1]
    out = _blank_taught()
    for iid in met:
        _merge(out, _delta(iid, lang, id(index[iid])))
    memo_save()
    _known_cache[lang] = (met, out)
    return out


_met_marks: dict[str, tuple[frozenset, str]] = {}


def _met_mark(met: frozenset, lang: str) -> str:
    """One mark for what has been met: the ids, and for My words (whose text is the learner's own and can
    change under the same id) what each says. The course files are in ``_lookup_mark``."""
    hit = _met_marks.get(lang)
    if hit and hit[0] == met:
        return hit[1]
    index = packs.item_index()
    h = hashlib.sha1()
    for iid in sorted(met):
        h.update(iid.encode())
        h.update(_item_mark(index[iid]).encode() if iid.startswith("my-") else b";")
    _met_marks[lang] = (met, h.hexdigest())
    return _met_marks[lang][1]


def share(st: dict, it: dict) -> float:
    """The share of a conversation's running words this learner has met (1.0 for a language with no rules).
    Kept on disk for as long as what the learner has met is the same (see ``_memo``)."""
    lang = stem(packs.get(it["pack"]) or {})
    if lang not in LANGS:
        return 1.0
    m, mark = _memo_of(lang), _met_mark(_met(st, lang), lang)
    if m["gate"]["met"] != mark:
        m["gate"] = {"met": mark, "by": {}}
    own = _item_mark(it)
    kept = m["gate"]["by"].get(it["id"])
    if isinstance(kept, list) and len(kept) == 2 and kept[0] == own and isinstance(kept[1], (int, float)) and 0 <= kept[1] <= 1:
        if m["gate_dirty"]:
            memo_save(now=False)
        return float(kept[1])
    n, unknown = cover(it, lang, known_by(st, lang))
    out = 1 - len(unknown) / max(1, n)
    m["gate"]["by"][it["id"]] = [own, out]
    m["gate_dirty"] = True
    memo_save(now=False)
    return out


def ready(st: dict, it: dict) -> bool:
    """The run-time gate: offer a conversation only when the learner has met ``GATE`` of its words.
    One already begun stays available (its card exists)."""
    if it.get("type") != "listening" or (st["cards"].get(it["id"]) or {}).get("reps"):
        return True
    return share(st, it) >= GATE


# The names the reader's starter shelf counts with (shelf_known.py: "you know about N% of its words"). Public, so
# the shelf never reaches into this module's private parts; each is the function above, with no behaviour of its own.
SENTENCE_STARTS = Romance._STARTS


def bare(s: str) -> str:
    return _bare(s)


def item_texts(it: dict) -> list[str]:
    return _item_texts(it)


def met_items(st: dict, lang: str) -> frozenset:
    return _met(st, lang)


def met_mark(st: dict, lang: str) -> str:
    return _met_mark(_met(st, lang), lang)


def known_kept(met: frozenset, lang: str) -> dict | None:
    """What ``known_by`` has already worked out for exactly these items met, else None (a read: nothing is worked out
    or changed, so it may be asked outside ``state.LOCK``)."""
    hit = _known_cache.get(lang)
    return hit[1] if hit and hit[0] == met else None


def memo_dir() -> Path | None:
    return _memo_dir()


def lookup_mark(lang: str) -> str:
    return _lookup_mark(lang)


# ---------------------------------------------------------------------------
# a visit: the draw of questions and the exercise the page gets
# ---------------------------------------------------------------------------
def _block(st: dict) -> dict:
    b = st.setdefault("listen", {})
    for k in ("last", "slow", "hard"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    return b


def draw(it: dict, last: list[int], rng: random.Random) -> list[int]:
    """Which questions a visit asks: 4 of 6, 5 of 7-8; two on the gist, the rest on detail; the ones not
    asked last time first, so a return visit is never the same set. The detail questions are asked in the
    order the conversation answers them (the first line each is about), as a listening paper does: asked
    in the file's order, the "not said" one, written last, was nearly always the last true / false."""
    qs = it["questions"]
    gist = [i for i, q in enumerate(qs) if q["stage"] == "gist"]
    detail = [i for i, q in enumerate(qs) if q["stage"] == "detail"]
    total = 5 if len(qs) >= 7 else 4
    n_gist = min(2, len(gist))
    n_detail = min(total - n_gist, len(detail), 3)

    def pick(pool: list[int], n: int) -> list[int]:
        fresh = [i for i in pool if i not in last]
        old = [i for i in pool if i in last]
        rng.shuffle(fresh)
        rng.shuffle(old)
        return sorted((fresh + old)[:n])

    def heard(i: int) -> tuple[int, int]:
        lines = [n for n in qs[i].get("lines") or [] if isinstance(n, int)]
        return (min(lines) if lines else len(it.get("lines") or []), i)

    return pick(gist, n_gist) + sorted(pick(detail, n_detail), key=heard)


def _unit(it: dict) -> dict:
    pack = packs.get(it["pack"]) or {}
    return next((u for u in pack.get("units", []) if u["id"] == it["unit"]), {})


def _question_view(it: dict, n: int, qi: int, rng: random.Random) -> dict:
    q = it["questions"][qi]
    out = {"n": n, "stage": q["stage"], "kind": q["kind"], "q": q["q"]}
    if q["kind"] == "choose":
        opts = [str(o) for o in q["options"]]
        rng.shuffle(opts)
        out["options"] = opts
    elif q["kind"] == "tfn":
        out["options"] = ["True", "False", "Not said"]
    else:
        steps = [str(s) for s in q["items"]]
        for _ in range(8):
            rng.shuffle(steps)
            if steps != [str(s) for s in q["items"]]:
                break
        out["steps"] = steps
    return out


def _text_line(ln: dict, l1: bool = False) -> dict:
    out = {"who": ln["who"], "name": ln.get("name", ""), "l2": ln["l2"], "rom": ln.get("rom", "")}
    if ln.get("l2_k"):
        out["l2_k"] = ln["l2_k"]
    if l1:
        out["l1"] = ln["l1"]
    return out


def exercise(ex: dict, it: dict, pack: dict, seed: int = 0, reading: bool = False) -> None:
    """Fill the exercise the page gets for one conversation. It carries what the voice must be given
    (``say``: the line as the voice should read it) and the questions, never an answer, a reason or a
    translation: those come from ``answer`` and ``reveal``."""
    st = state.get()
    card = st["cards"].get(it["id"]) or {}
    block = _block(st)
    rng = random.Random(f"{it['id']}:listen:{seed}:{card.get('reps', 0)}")
    qids = draw(it, [int(i) for i in block["last"].get(it["id"], [])], rng)
    unit = _unit(it)
    level = str(unit.get("level", ""))
    understood = int(card.get("ok", 0)) >= 1            # passed once: full speed, no scene support
    slow = int(block["slow"].get(pack["id"], 0))
    rate = 1.0 if understood else RATE.get(level, 1.0) - 0.1 * slow     # "too fast" slows first hearings only
    speakers = list(dict.fromkeys(ln["who"] for ln in it["lines"]))
    ex.update(title=it["title"], level=level, first=not card.get("reps"), qids=qids,
              rate=round(max(0.5, rate), 2), pause=PAUSE.get(level, 300), speakers=speakers,
              lines=[{"who": ln["who"], "say": str(ln.get("say") or ln["l2"])} for ln in it["lines"]],
              questions=[_question_view(it, n, qi, rng) for n, qi in enumerate(qids)],
              language=pack.get("language", ""))
    if not understood:
        ex["scene"] = it["scene"]
        pred = it.get("predict")
        if pred and not card.get("reps"):
            # shuffled: the files list the words that are heard first, which a learner would soon notice
            order = list(range(len(pred["options"])))
            rng.shuffle(order)
            ex["predict"] = {"q": pred["q"], "options": [pred["options"][i] for i in order]}
            roms = pred.get("options_rom")
            if roms and len(roms) == len(order):
                ex["predict"]["options_rom"] = [roms[i] for i in order]
            elif roms:
                ex["predict"]["options_rom"] = list(roms)
                ex["predict"]["options"] = list(pred["options"])
    if reading:
        ex["reading"] = True
        ex["text"] = [_text_line(ln) for ln in it["lines"]]


def opened(st: dict, sid: str, exercises: list[dict], reading: bool = False) -> None:
    """Remember, in the session's record, which questions each conversation was issued with."""
    rec = st.get("sessions", {}).get(sid)
    if not rec:
        return
    block = _block(st)
    for ex in exercises:
        if ex.get("mode") != "listening":
            continue
        rec.setdefault("listen", {})[ex["item"]] = {"q": list(ex["qids"]), "a": {}, "opened": False, "early": False,
                                                    "reading": bool(reading or ex.get("reading")), "done": False}
        block["last"][ex["item"]] = list(ex["qids"])
    if len(block["last"]) > 2000:
        for k in list(block["last"])[:len(block["last"]) - 2000]:
            block["last"].pop(k, None)


# ---------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------
def grade(wrong: int, early: bool) -> str:
    """good / hard / again: all right and answered before the transcript was opened is Good; one wrong
    is Hard; more is Again; the transcript opened before answering caps the result at Hard."""
    if wrong >= 2:
        return "again"
    return "hard" if wrong == 1 or early else "good"


def check(it: dict, given) -> dict:
    """``engine.check`` for mode "listening": ``given`` is the tally this module made on the server
    ({wrong, early}), never something the page sent."""
    if not isinstance(given, dict) or given.get("_by") != _TOKEN:
        return {"correct": False, "flag": None, "expected": "", "error": "bad mode"}
    g = grade(int(given.get("wrong", 0)), bool(given.get("early")))
    return {"correct": g != "again", "flag": None if g == "good" else ("listen" if g == "hard" else None), "expected": ""}


_TOKEN = object()                 # only this module can build a listening tally (see check)


def _rec(st: dict, sid: str, item_id: str):
    rec = (st.get("sessions") or {}).get(sid)
    if not rec:
        return None, None, "This session has expired. Start a new one."
    L = (rec.get("listen") or {}).get(item_id)
    it = packs.item_index().get(item_id)
    if not L or not it or it.get("type") != "listening":
        return None, None, "unknown conversation"
    return rec, L, ""


def _truth(q: dict):
    return [str(s) for s in q["items"]] if q["kind"] == "order" else str(q["answer"])


def _right(q: dict, given) -> bool:
    if q["kind"] == "order":
        return isinstance(given, (list, tuple)) and [str(g).strip() for g in given] == [str(s).strip() for s in q["items"]]
    if q["kind"] == "tfn":
        return isinstance(given, str) and given.strip().lower() == str(q["answer"]).lower()
    return isinstance(given, str) and given.strip() == str(q["answer"]).strip()


def _shown(q: dict):
    """The keyed answer as the page shows it."""
    if q["kind"] == "tfn":
        return {"true": "True", "false": "False", "not said": "Not said"}[str(q["answer"]).lower()]
    return _truth(q)


def answer(sid: str, item_id: str, n: int, given, now: float | None = None) -> dict:
    """Grade one question of a conversation. Only the first answer to a question counts; when the last
    issued question is answered the conversation's card is scheduled (unless this is the reading
    version or a practice session, which never touch the card)."""
    from . import engine
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        rec, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < len(L["q"]):
            return {"ok": False, "error": "unknown question"}
        it = packs.item_index()[item_id]
        q = it["questions"][L["q"][n]]
        ok = _right(q, given)
        first = str(n) not in L["a"]
        if first:
            L["a"][str(n)] = bool(ok)
        out = {"ok": True, "correct": ok, "expected": _shown(q), "first": first, "counted": L["a"][str(n)]}
        if L["opened"]:                      # the transcript is open: the reason and its lines can be shown
            out.update(why=q["why"], lines=list(q["lines"]))
        done = len(L["a"]) >= len(L["q"])
        out["done"] = done
        if done and not L["done"]:
            L["done"] = True
            wrong = sum(1 for v in L["a"].values() if not v)
            g = grade(wrong, L["early"])
            out["result"] = {"grade": g, "wrong": wrong, "asked": len(L["q"]), "early": L["early"], "reading": L["reading"],
                             "scheduled": False}
            L["result"] = out["result"]
            if L["reading"] or rec.get("practice"):
                if not rec["done"] and not rec["items"].get(item_id, 1):
                    rec["items"][item_id] = 1          # the session asked it and it was done; the card is untouched
                    rec["n"] += 1
                    rec["c"] += 1 if g != "again" else 0
                state.save()
            else:
                res = engine.answer(item_id, "listening", {"_by": _TOKEN, "wrong": wrong, "early": L["early"]},
                                    session=sid, now=now)
                if res.get("ok") and "next_days" in res:
                    out["result"].update(scheduled=True, next_days=res["next_days"])
        elif done:
            out["result"] = L.get("result")
        else:
            state.save()
        return out


def reveal(sid: str, item_id: str) -> dict:
    """Open the transcript: every line in the target language with its English, and for each question
    already answered the keyed answer, the reason and the lines that answer it. Opening it before
    every issued question is answered caps the conversation at Hard."""
    with state.LOCK:
        st = state.get()
        rec, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        it = packs.item_index()[item_id]
        if not L["opened"]:
            L["opened"] = True
            L["early"] = len(L["a"]) < len(L["q"])
            state.save()
        marks = []
        for n, qi in enumerate(L["q"]):
            q = it["questions"][qi]
            if str(n) in L["a"]:
                marks.append({"n": n, "q": q["q"], "correct": L["a"][str(n)], "expected": _shown(q), "why": q["why"],
                              "lines": list(q["lines"])})
        out = {"ok": True, "early": L["early"], "lines": [_text_line(ln, l1=True) for ln in it["lines"]], "marks": marks,
               "scene": it["scene"], "title": it["title"]}
        pred = it.get("predict")
        if pred:
            out["heard"] = list(pred["heard"])
        return out


def heard(sid: str, item_id: str) -> dict:
    """After the first listen: which of the prediction's words did come up (unscored)."""
    with state.LOCK:
        st = state.get()
        _rec_, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        pred = packs.item_index()[item_id].get("predict") or {}
        return {"ok": True, "heard": list(pred.get("heard") or [])}


def read(sid: str, item_id: str) -> dict:
    """Turn a conversation of this session into its reading version (no voice on this device, or an
    utterance failed): the text is shown, the questions are the same, and the card is not touched."""
    with state.LOCK:
        st = state.get()
        rec, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        if L["done"] and not L["reading"]:
            return {"ok": False, "error": "This conversation has already been graded."}
        L["reading"] = True
        state.save()
        it = packs.item_index()[item_id]
        return {"ok": True, "text": [_text_line(ln) for ln in it["lines"]]}


def hard(sid: str, item_id: str, what: str) -> dict:
    """"What made it hard?" One tap chooses the follow-up: for "couldn't pick the words apart" the lines
    tied to the wrong answers, first with a few words blanked (``gaps``), then one whole (``dictation``);
    a replay with pauses; the words to look up; or a slower voice next time."""
    if what not in HARD:
        return {"ok": False, "error": "unknown answer"}
    with state.LOCK:
        st = state.get()
        rec, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        if not L["opened"]:
            return {"ok": False, "error": "Open the transcript first."}
        it = packs.item_index()[item_id]
        block = _block(st)
        if not L.get("hard"):
            L["hard"] = what
            block["hard"][what] = int(block["hard"].get(what, 0)) + 1
            if what == "fast" and not L["reading"]:
                block["slow"][it["pack"]] = min(3, int(block["slow"].get(it["pack"], 0)) + 1)
            elif what == "nothing" and not L["reading"] and L.get("result", {}).get("grade") == "good":
                block["slow"][it["pack"]] = max(0, int(block["slow"].get(it["pack"], 0)) - 1)   # easy again: back up a step
            state.save()
        out = {"ok": True, "what": what, "follow": {"fast": "slower", "words": "lookup", "apart": "dictation",
                                                     "thread": "pauses", "nothing": "none"}[what]}
        if what == "apart":
            wrong = [qi for n, qi in enumerate(L["q"]) if L["a"].get(str(n)) is False]
            tied = sorted({i for qi in wrong for i in it["questions"][qi]["lines"]})
            pool = tied or list(range(len(it["lines"])))
            short = sorted(pool, key=lambda i: len(str(it["lines"][i]["l2"])))[:2]
            out["dictation"] = [{"line": i, "who": it["lines"][i]["who"]} for i in sorted(short)]
            # the same lines' words first: a line with one to three words blanked (never the words themselves)
            plans = gap_lines(it, pool, wrong)
            L["gaps"] = {str(i): idx for i, idx in plans}
            out["gaps"] = [_gap_view(it, i, idx) for i, idx in plans]
        return out


def dictation(sid: str, item_id: str, line: int, given: str) -> dict:
    """Hear a line, type it: graded like any hear-and-type answer (the script or its romanisation for
    Chinese, Japanese and Korean). Practice only; the transcript must already be open."""
    from . import engine
    with state.LOCK:
        st = state.get()
        rec, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        it = packs.item_index()[item_id]
        if not L["opened"] or not isinstance(line, int) or isinstance(line, bool) or not 0 <= line < len(it["lines"]):
            return {"ok": False, "error": "unknown line"}
        ln = it["lines"][line]
        res = engine.check_typed(given if isinstance(given, str) else "",
                                 [ln["l2"], *([ln["l2_k"]] if ln.get("l2_k") else []), *([ln["rom"]] if ln.get("rom") else [])])
        return {"ok": True, "correct": res["correct"], "flag": res["flag"], **_text_line(ln, l1=True)}


# ---------------------------------------------------------------------------
# fill the gaps: a line with one to three of its words blanked, the line played, the words typed
# ---------------------------------------------------------------------------
def _lang_of(it: dict) -> str:
    return stem(packs.get(it["pack"]) or {})


@lru_cache(maxsize=None)
def _common(pack_id: str, lang: str, _token: int) -> frozenset:
    """The words heard in at least ``COMMON`` of a course's conversations: its function words, in effect
    (de, です, 的, 저는). They are asked for only when a line has nothing else."""
    h = LANGS[lang]
    seen: Counter = Counter()
    n = 0
    for u in (packs.get(pack_id) or {}).get("units", []):
        for it in u["items"]:
            if it.get("type") == "listening":
                n += 1
                who = names(it)
                seen.update({p.lower() for ln in it["lines"] for p, ask in h.pieces(str(ln["l2"]), who) if ask})
    return frozenset(w for w, c in seen.items() if c >= max(2, COMMON * n))


def gap_words(it: dict, line: int, whys: list[str] | tuple[str, ...] = ()) -> tuple[list[int], bool]:
    """Which words of a line are blanked: (their indexes in the line's ``pieces``, whether one of them is a
    word the reasons quote). One word of a line of up to four, two of up to eight, else three. Never a
    name. Content words before function words; among them the ones a reason in ``whys`` quotes (the
    words that carry the answer: 'soy de Sevilla', 我是英国人), then the longer. A word said twice in the
    line is left alone: its twin would give it away."""
    lang = _lang_of(it)
    if lang not in LANGS or not 0 <= line < len(it["lines"]):
        return [], False
    h = LANGS[lang]
    who = names(it)
    ps = h.pieces(str(it["lines"][line]["l2"]), who)
    words = [i for i, (_p, ask) in enumerate(ps) if ask]
    if not words:
        return [], False
    key = {i: ps[i][0].lower() for i in words}
    count = Counter(key.values())
    once = [i for i in words if count[key[i]] == 1] or words
    common = _common(it["pack"], lang, id(packs.load_all()))
    pool = [i for i in once if key[i] not in common] or once
    quoted = {p.strip("'‘’").lower() for why in whys for p, ask in h.pieces(str(why), who) if ask}   # '내일' quoted
    n = min(GAPS_MAX, 1 if len(words) <= 4 else 2 if len(words) <= 8 else 3, len(pool))
    picked = sorted(pool, key=lambda i: (key[i] not in quoted, -len(key[i]), i))[:n]
    return sorted(picked), any(key[i] in quoted for i in picked)


def gap_lines(it: dict, pool: list[int], wrong: list[int]) -> list[tuple[int, list[int]]]:
    """Up to two lines of ``pool`` to fill the gaps of, in the order they are said: [(line, blanked pieces)].
    The lines whose blanked words carry an answer the learner got wrong come first (``wrong``: indexes of
    those questions; with none, every question's reason counts), then the shorter."""
    asked = wrong or list(range(len(it["questions"])))
    plans = []
    for i in pool:
        idx, carried = gap_words(it, i, [it["questions"][qi]["why"] for qi in asked if i in it["questions"][qi]["lines"]])
        if idx:
            plans.append((not carried, len(str(it["lines"][i]["l2"])), i, idx))
    return [(i, idx) for _c, _n, i, idx in sorted(sorted(plans)[:2], key=lambda p: p[2])]


def _chunks(ps: list[tuple[str, bool]], idx: list[int]) -> list[str]:
    """The text around the blanked pieces: one more chunk than there are gaps."""
    out = [""]
    for i, (p, _ask) in enumerate(ps):
        if i in idx:
            out.append("")
        else:
            out[-1] += p
    return out


def _kanji_pieces(ln: dict, ps: list[tuple[str, bool]]) -> list[tuple[str, bool]] | None:
    """The line's kanji spelling cut like its kana, when the two line up piece for piece (else None)."""
    if not ln.get("l2_k"):
        return None
    pk = Lang().pieces(str(ln["l2_k"]))
    same = len(pk) == len(ps) and all(bool(_bare(a[0])) == bool(_bare(b[0])) for a, b in zip(pk, ps))
    return pk if same else None


def _gap_view(it: dict, line: int, idx: list[int]) -> dict:
    """What the page gets for one line: who says it and the text around the gaps. Never the blanked words,
    nor anything that spells them (the romanisation, the English)."""
    ln = it["lines"][line]
    lang = _lang_of(it)
    ps = LANGS[lang].pieces(str(ln["l2"]), names(it))
    out = {"line": line, "who": ln["who"], "name": ln.get("name", ""), "n": len(idx), "text": _chunks(ps, idx),
           "roman": bool(LANGS[lang].needs_rom)}
    pk = _kanji_pieces(ln, ps)
    if pk:
        out["text_k"] = _chunks(pk, idx)
    return out


def _zh_roms(rom: str, ps: list[tuple[str, bool]]) -> dict[int, str]:
    """Mandarin: the pinyin of each piece of a line, cut out of the line's own pinyin. The pieces are walked
    along the pinyin's letters; each takes the letters of one of its dictionary readings, or of its
    characters' readings one by one, tones aside (so 不 before a fourth tone, a neutral tone and 这儿 zhèr
    all fit). What comes out is the line's own spelling, tones included. {} when the two do not fit."""
    import unicodedata

    from .lexicon import zh
    marked = [ch for ch in unicodedata.normalize("NFC", str(rom).lower()) if zh._plain(ch)]
    plain = "".join(zh._plain(ch) for ch in marked)
    if len(plain) != len(marked):
        return {}
    d = zh.dictionary()
    read = lru_cache(maxsize=None)(lambda w: frozenset(zh._plain(d.pin[i]) for i in d.head.get(w, [])) - {""})
    dead: set[tuple[int, int]] = set()

    def chars(word: str, k: int, at: int):
        """Every place the pinyin can have reached after the characters of ``word`` from the k-th on."""
        if k == len(word):
            yield at
            return
        for r in read(word[k]):
            if plain.startswith(r, at):
                yield from chars(word, k + 1, at + len(r))

    def walk(i: int, at: int) -> list[tuple[int, int]] | None:
        if i == len(ps):
            return [] if at == len(plain) else None
        if (i, at) in dead:
            return None
        p = ps[i][0]
        if _HAN.search(p):
            ends = [at + len(r) for r in read(p) if plain.startswith(r, at)] + list(chars(p, 0, at))
        else:
            latin = zh._plain(p)                                    # letters in a Chinese line (KTV) are written as they are
            ends = [at + len(latin)] if plain.startswith(latin, at) else []
        for end in dict.fromkeys(ends):
            rest = walk(i + 1, end)
            if rest is not None:
                return [(at, end), *rest]
        dead.add((i, at))
        return None

    spans = walk(0, 0)
    return {i: "".join(marked[a:b]) for i, (a, b) in enumerate(spans or []) if b > a}


def _piece_roms(ln: dict, lang: str, ps: list[tuple[str, bool]]) -> dict[int, str]:
    """The romanisation of each piece of a line, cut from the line's own ``rom`` where the two line up:
    rōmaji and Revised Romanization word for word, pinyin by ``_zh_roms``. {} when they do not line up."""
    if not ln.get("rom"):
        return {}
    if lang == "zh":
        return _zh_roms(str(ln["rom"]), ps)
    cores = [i for i, (p, _ask) in enumerate(ps) if _bare(p)]
    words = [w for w in _PUNCT.sub(" ", str(ln["rom"])).replace("’", "'").lower().split() if w.strip("'-")]
    return dict(zip(cores, words)) if len(cores) == len(words) else {}


def gap_answers(it: dict, line: int, idx: list[int]) -> list[list[str]]:
    """For each blanked word, what is accepted: the word as written, its kanji spelling (Japanese), and for
    Chinese, Japanese and Korean its romanisation (from the line's own; Japanese also kana as written,
    Korean also the word romanised alone)."""
    ln = it["lines"][line]
    lang = _lang_of(it)
    ps = LANGS[lang].pieces(str(ln["l2"]), names(it))
    pk = _kanji_pieces(ln, ps)
    roms = _piece_roms(ln, lang, ps) if LANGS[lang].needs_rom else {}
    out = []
    for i in idx:
        word = ps[i][0]
        forms = [word] + ([pk[i][0]] if pk and pk[i][0] != word else []) + ([roms[i]] if roms.get(i) else [])
        if lang == "ja":
            from .lexicon import ja_rules
            if all(0x3041 <= ord(ch) <= 0x30FF for ch in word):
                forms.append(ja_rules.romaji(word, macrons=False))
        elif lang == "ko":
            from .lexicon import ko
            forms.append(ko.romanise(word))
        out.append(list(dict.fromkeys(f for f in forms if f)))
    return out


def gapfill(sid: str, item_id: str, line: int, given) -> dict:
    """Fill the gaps of a line: each typed word is graded like any hear-and-type answer (a missing accent
    is accepted and flagged; Chinese, Japanese and Korean in the script or its romanisation, spacing
    ignored). Only a line ``hard`` issued gaps for, with one answer per gap. Practice only: it reads the
    conversation and the session's record and writes nothing."""
    from . import engine
    with state.LOCK:
        st = state.get()
        _rec_, L, err = _rec(st, sid, item_id)
        if err:
            return {"ok": False, "error": err}
        it = packs.item_index()[item_id]
        idx = (L.get("gaps") or {}).get(str(line)) if isinstance(line, int) and not isinstance(line, bool) else None
        if not L["opened"] or not idx:
            return {"ok": False, "error": "unknown line"}
        if not isinstance(given, (list, tuple)) or len(given) != len(idx):
            return {"ok": False, "error": "one answer for each gap"}
        ln = it["lines"][line]
        lang = _lang_of(it)
        ps = LANGS[lang].pieces(str(ln["l2"]), names(it))
        pk = _kanji_pieces(ln, ps)
        roms = _piece_roms(ln, lang, ps) if LANGS[lang].needs_rom else {}
        gaps = []
        for i, forms, typed in zip(idx, gap_answers(it, line, idx), given):
            res = engine.check_typed(typed if isinstance(typed, str) else "", forms)
            gap = {"correct": res["correct"], "flag": res["flag"], "expected": ps[i][0]}
            if pk and pk[i][0] != ps[i][0]:
                gap["expected_k"] = pk[i][0]
            if roms.get(i):
                gap["rom"] = roms[i]
            gaps.append(gap)
        return {"ok": True, "correct": all(g["correct"] for g in gaps), "gaps": gaps, **_text_line(ln, l1=True)}


def public(it: dict, seen: bool) -> dict:
    """A conversation in the Library's unit page: its title and scene; the transcript only once heard."""
    out = {"id": it["id"], "type": "listening", "title": it["title"], "scene": it["scene"]}
    if seen:
        out["lines"] = [_text_line(ln, l1=True) for ln in it["lines"]]
    return out


def sanitize(raw) -> dict:
    """The learner's listening record as kept in the state: the last draw of questions per conversation,
    the "slower" steps per course, and how often each reason was given for a hard one."""
    out = {"last": {}, "slow": {}, "hard": {}}
    if not isinstance(raw, dict):
        return out
    last = raw.get("last")
    for k, v in list(last.items() if isinstance(last, dict) else [])[:2000]:
        if isinstance(k, str) and isinstance(v, list):
            out["last"][k[:64]] = [int(i) for i in v[:8] if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < 16]
    slow = raw.get("slow")
    for k, v in list(slow.items() if isinstance(slow, dict) else [])[:50]:
        if isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool):
            out["slow"][k[:64]] = min(3, max(0, v))
    if isinstance(raw.get("read"), str):
        out["read"] = raw["read"][:64]          # the conversation last given as reading (the next one comes next)
    why = raw.get("hard")
    for k in HARD:
        v = why.get(k) if isinstance(why, dict) else None
        if isinstance(v, int) and not isinstance(v, bool) and v > 0:
            out["hard"][k] = min(v, 10 ** 6)
    return out
