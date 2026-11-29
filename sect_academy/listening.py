"""Listen-first conversations (item type ``listening``; the "Listening" add-on packs, ``addon: listen``).

Spec: docs/research/notes/polyglot_methods_and_learner_differences.md, "The listen-first conversation,
specified to build". Three things live here:

* **coverage**: what a word counts as in each language (``LANGS``), what the course has taught by a unit
  (``taught_by``), and so the share of a conversation's running words a learner knows. The same code is
  used three times: ``python -m sect_academy.packs`` (98% at A1, 95% at A2, against the course up to the
  unit's ``after``), ``scripts/check_listening.py`` (the full content checker) and the run-time gate
  (``ready``: a conversation is offered only when the learner has met ``GATE`` of its words).
* **the visit**: which 4-5 of a conversation's 6-8 questions are asked (``draw``; a different draw on
  return), the exercise the page gets (``exercise``: what to speak, never the answers), and
* **grading**, all server-side: ``answer`` (first answers only), ``reveal`` (the transcript; opened before
  every question was answered caps the result at Hard), ``hard`` (what made it hard, and the follow-up),
  ``dictation`` (hear a line, type it), ``read`` (the reading version: nothing is scheduled).

One card per conversation: every issued question right, before the transcript was opened, is Good; one
wrong is Hard; more is Again. The card is scheduled through ``engine.answer`` like any other.
"""
from __future__ import annotations

import random
import re
import time
from functools import lru_cache

from . import packs, state

GATE = 0.95                       # run time: the share of a conversation's words the learner must have met
FLOOR = {"A1": 0.98, "A2": 0.95, "B1": 0.95, "B2": 0.95}  # authoring: the share the course must have taught by the unit's ``after``
RATE = {"A1": 0.8, "A2": 0.9}     # the voice's rate on a first hearing (1.0 from B1, and once understood)
PAUSE = {"A1": 700, "A2": 450}    # ms between turns
NEW_PER_DAY = 2                   # new conversations a day (plus any "learn more")
PER_SESSION = 2                   # conversations one session holds (each takes minutes)
TFN = ("true", "false", "not said")
HARD = ("fast", "words", "apart", "thread", "nothing")
_HAN = re.compile(r"[一-鿿々]")
_PUNCT = re.compile(r"[¿¡?!.,;:\"“”«»()\[\]…。，、？！：；「」『』（）《》·〜～]")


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
    taught by its unit's ``after`` (98% at A1, 95% at A2; names exempt). Used by ``python -m sect_academy.packs``."""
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
@lru_cache(maxsize=None)
def _delta(item_id: str, lang: str, _token: int) -> dict:
    d = _blank_taught()
    it = packs.item_index().get(item_id)
    if it:
        LANGS[lang].learn(it, d)
    return d


_known_cache: dict[str, tuple[frozenset, dict]] = {}


def known_by(st: dict, lang: str) -> dict:
    """What the learner has been shown in a language: every item met (a card with a review), in any of
    that language's courses (levels, add-ons, My words)."""
    index = packs.item_index()
    all_packs = packs.load_all()
    met = frozenset(iid for iid, c in st["cards"].items() if c.get("reps") and iid in index
                    and stem(all_packs.get(index[iid]["pack"]) or {}) == lang)
    hit = _known_cache.get(lang)
    if hit and hit[0] == met:
        return hit[1]
    out = _blank_taught()
    for iid in met:
        _merge(out, _delta(iid, lang, id(index[iid])))
    _known_cache[lang] = (met, out)
    return out


def share(st: dict, it: dict) -> float:
    """The share of a conversation's running words this learner has met (1.0 for a language with no rules)."""
    lang = stem(packs.get(it["pack"]) or {})
    if lang not in LANGS:
        return 1.0
    n, unknown = cover(it, lang, known_by(st, lang))
    return 1 - len(unknown) / max(1, n)


def ready(st: dict, it: dict) -> bool:
    """The run-time gate: offer a conversation only when the learner has met ``GATE`` of its words.
    One already begun stays available (its card exists)."""
    if it.get("type") != "listening" or (st["cards"].get(it["id"]) or {}).get("reps"):
        return True
    return share(st, it) >= GATE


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
    asked last time first, so a return visit is never the same set."""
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

    return pick(gist, n_gist) + pick(detail, n_detail)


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
    rate = (1.0 if understood else RATE.get(level, 1.0)) - 0.1 * slow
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
            ex["predict"] = {"q": pred["q"], "options": list(pred["options"])}
            if pred.get("options_rom"):
                ex["predict"]["options_rom"] = list(pred["options_rom"])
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
    """"What made it hard?" One tap chooses the follow-up: a short dictation of the lines tied to the
    wrong answers, a replay with pauses, the words to look up, or a slower voice next time."""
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
            tied = sorted({i for n, qi in enumerate(L["q"]) if L["a"].get(str(n)) is False for i in it["questions"][qi]["lines"]})
            pool = tied or list(range(len(it["lines"])))
            pool = sorted(pool, key=lambda i: len(str(it["lines"][i]["l2"])))[:2]
            out["dictation"] = [{"line": i, "who": it["lines"][i]["who"]} for i in sorted(pool)]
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
