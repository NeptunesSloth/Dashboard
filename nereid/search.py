"""Search what you study: one box over every item of the courses you take (the Library, or "/" anywhere).

A query is matched against what each card shows on its unit's page: the word or sentence in the language (and its
romanisation, kana and kanji spellings), its English meaning, a certificate term and its definition, the words of a
question's stem, a conversation's title and scene, and the item id. Never against what a question hides until it is
met (its choices, its key, its explanation), and never against a listening conversation's text (shown once heard).

* **Blind to case and accents** in Latin script (é = e, ü = u, ß = ss, pinyin tone marks off: "nihao" finds
  nǐ hǎo, and so does "ni3 hao3": a word of pinyin syllables with tone numbers is also looked for without them);
  kana keep their voicing marks (か is not が). Spaces and punctuation are ignored, so Chinese,
  Japanese and Korean are found by substring and "ni hao" finds 你好 by its pinyin.
* **Words in any order**: every word of the query must be in the card (a stem is found by any of its words).
* **A conversation's lines** (a ``dialogue``: its unit's page shows its title and scene) are searched only once the
  conversation has been met, so a query cannot confirm a line that is still to be learned.
* **Index**: built once, on the first search, from the course files (and the "My words" courses): a list of
  (item id, course, a folded text). The course files' rows are built again only when the files are reloaded; a word
  saved to My words rebuilds the personal rows alone. 22,000 items: built in about a second, about 14 MB, a query in a few milliseconds
  (``tests/test_search_stats.py`` holds the time and the size).
* Nothing is written: a search reads the courses and the cards, and leaves the device in no way.
"""
from __future__ import annotations

import re
import threading
import time
import unicodedata

from fastapi import APIRouter, Query

from . import aside, engine, hands, packs, state

LIMIT = 50                       # rows shown; the count says how many more matched
QUERY_MAX = 80                   # characters of a query that are read
QUESTION_TYPES = {"mcq", "multi", "order", *hands.TYPES}
_WIDE = re.compile("[\u1100-\u11ff\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]")
_NOT_WORD = re.compile(r"[\W_]+")
# Latin letters with accents (U+00C0 to U+024F) to their bare letters, and the two ligatures French writes
_LATIN = str.maketrans({**{chr(c): "".join(x for x in unicodedata.normalize("NFD", chr(c)) if not unicodedata.combining(x))
                           for c in range(0xC0, 0x250)}, "œ": "oe", "æ": "ae"})
_NAME_WORD = re.compile(r"[\s'’\-/]+")   # between the words of a card's name (l'œuvre: l, œuvre)
_SEP = "\x00"                    # between fields of the folded text, so no match runs across two of them
# a word typed as pinyin syllables with tone numbers ("ni3", "ni3hao3", "lv4"): each syllable ends in a vowel, n, ng or
# r before its number, so "cat5" or "rj45" is never read as pinyin
_PINYIN_NUM = re.compile(r"(?:[bcdfghjklmnpqrstwxyz]{0,2}(?:[aeiouv]|ü|u:)+(?:ng|n|r)?[1-5])+")


def fold(s) -> str:
    """Case- and accent-blind, spaces and punctuation out. Accents come off Latin letters only (a code point under
    U+0250): Japanese kana and Korean Hangul are left whole, so the voicing marks of kana still count."""
    s = str(s or "").casefold().translate(_LATIN)
    return _NOT_WORD.sub("", s)


def _fields(it: dict) -> list[str]:
    """What a card shows on its unit's page, as text to search."""
    t = it["type"]
    out = [it["id"]]
    if t in QUESTION_TYPES:
        return out + [it.get("q", ""), it.get("term", "")]              # the stem only: never its choices or key
    if t == "listening":
        return out + [it.get("title", ""), it.get("scene", "")]           # its text is shown once it has been heard
    for k in ("l2", "l2_k", "rom", "l1", "note", "ex", "ex_k", "ex_rom", "ex_l1", "term", "def", "title", "scene",
              "picture_title"):
        if it.get(k):
            out.append(str(it[k]))
    out += [str(a) for a in it.get("alt") or [] if isinstance(a, str)]
    if t == "cloze":
        out.append(engine.fill_cloze(it))
    return out


def _lines(it: dict) -> list[str]:
    """A conversation's lines: its unit's page does not show them, so they are searched once it has been met."""
    if it["type"] != "dialogue":
        return []
    return [str(ln.get(k, "")) for ln in it.get("lines") or [] if isinstance(ln, dict)
            for k in ("l2", "l2_k", "rom", "l1") if ln.get(k)]


def _head(it: dict) -> list[str]:
    """The card's own name, for ranking: a word itself before a sentence it appears in."""
    return [it.get(k, "") for k in ("l2", "l2_k", "rom", "l1", "term", "title", "id") if isinstance(it.get(k), str)] \
        + [a for a in it.get("alt") or [] if isinstance(a, str)]


_lock = threading.Lock()
_built: dict = {"key": None, "rows": [], "files": None, "file_rows": []}


def _row(iid: str, it: dict) -> tuple:
    hay = _SEP.join(f for f in (fold(x) for x in _fields(it)) if f)
    names = _head(it)
    whole = tuple(dict.fromkeys(f for f in (fold(x) for x in names) if f))
    # each word of a short name (up to three words) alone too ("la casa": casa, "Port security": port), so a
    # word is ranked by its own name before a longer word that only starts with it ("casarse") and before a
    # sentence it appears in
    split = [[w for w in _NAME_WORD.split(str(x)) if w] for x in names]
    parts = tuple(dict.fromkeys(f for ws in split if len(ws) <= 3 for f in map(fold, ws) if f and f not in whole))
    once = _SEP.join(f for f in (fold(x) for x in _lines(it)) if f)
    return (iid, it["pack"], hay, (whole, parts), once)


def _index() -> list[tuple]:
    """[(item id, pack id, folded text, folded names, folded text shown once met)], in course order. The rows of the
    course files are built once and kept while the files are the same (``packs._files``); a word saved to My words
    (a new personal course, so a new ``packs.item_index``) rebuilds only the personal rows, a few milliseconds,
    where it once rebuilt all 22,000 (about a second, on the next search after every word saved)."""
    idx = packs.item_index()
    with _lock:
        if _built["key"] is not idx:
            files = packs._files or {}
            if _built["files"] is not files:
                _built["file_rows"] = [_row(iid, it) for iid, it in idx.items() if it["pack"] in files]
                _built["files"] = files
            mine = [_row(iid, it) for iid, it in idx.items() if it["pack"] not in files]
            _built["key"], _built["rows"] = idx, _built["file_rows"] + mine
        return _built["rows"]


def too_short(q: str) -> bool:
    """Under two characters asks for more, except one character of Chinese, Japanese or Korean (水 is a word)."""
    f = fold(q)
    return not f or (len(f) < 2 and not _WIDE.search(f))


def _rank(q: str, hay: str, heads: tuple) -> int:
    whole, parts = heads
    if q in whole:
        return 0                                                  # the card's own name
    if q in parts:
        return 1                                                  # a word of its name ("casa" in "la casa")
    if any(h.startswith(q) for h in whole) or any(h.startswith(q) for h in parts):
        return 2
    return 3 if q in hay else 4                                   # the whole query in one field, else its words apart


def _forms(word: str) -> tuple[str, ...]:
    """A query word folded, and when it is pinyin with tone numbers ("ni3", "lv4") also without them."""
    f = fold(word)
    low = str(word).casefold()
    if f and _PINYIN_NUM.fullmatch(low):
        bare = fold(engine._tone_marks(low))
        if bare and bare != f:
            return (f, bare)
    return (f,) if f else ()


def find(q: str, courses: list[str], met=frozenset()) -> tuple[list[str], int]:
    """(item ids, best first, at most LIMIT; how many matched) among the courses ``courses`` (pack ids). ``met``: the
    items met, whose conversation lines are searched too."""
    q = str(q)[:QUERY_MAX]
    words = [w for w in (_forms(x) for x in q.split()) if w]
    wholes = {"".join(w[0] for w in words), "".join(w[-1] for w in words)}      # as typed, and with tone numbers off
    if not words:
        return [], 0
    order = {c: i for i, c in enumerate(courses)}
    hits = []
    for n, (iid, pack, hay, heads, once) in enumerate(_index()):
        if pack not in order:
            continue
        text = f"{hay}{_SEP}{once}" if once and iid in met else hay
        if all(any(f in text for f in w) for w in words):
            hits.append((min(_rank(x, text, heads) for x in wholes), order[pack], n, iid))
    hits.sort()
    return [h[3] for h in hits[:LIMIT]], len(hits)


def _shown(it: dict, met: bool) -> dict:
    """The card as its unit's page shows it. A question shows its stem; its key and explanation only once it has been
    met (as on the unit page), and never its choices. A conversation to hear shows its title and scene only."""
    if it["type"] in QUESTION_TYPES:
        out = {"q": it.get("q", "")}
        if met:
            pub = engine._public_item(it)
            out.update({k: pub[k] for k in ("correct", "why") if pub.get(k)})
        return out
    if it["type"] == "listening":
        return {k: it[k] for k in ("title", "scene") if it.get(k)}
    pub = engine._public_item(it)
    pub.pop("lines", None)
    pub.pop("picture", None)
    for k in ("id", "type", "n", "x", "y", "best", "you"):
        pub.pop(k, None)
    if it.get("picture_title"):
        pub["picture_title"] = it["picture_title"]
    return pub


def _state(st: dict, iid: str, now: float) -> dict:
    """not met / learning / known / mastered, or set aside; and the days until the card is due (0: due now)."""
    if iid in engine._aside(st):
        return {"state": "aside"}
    c = st["cards"].get(iid)
    s = engine.card_state(c)                 # the same word as the card's unit page (engine.card_state)
    if s == "new":
        return {"state": "new"}
    days = engine.days_since(st, now, c["due"]) if c["due"] > now else 0
    return {"state": s, "due_days": days}


def search(q: str, now: float | None = None) -> dict:
    now = now or time.time()
    q = str(q or "")[:QUERY_MAX]
    if too_short(q):
        return {"ok": True, "q": q, "short": True, "total": 0, "items": []}
    with state.LOCK:
        st = state.get()
        courses = engine._enrolled(st)
        met = frozenset(k for k, c in st["cards"].items() if isinstance(c, dict) and c.get("reps"))
    ids, total = find(q, courses, met)
    index = packs.item_index()
    rows = []
    with state.LOCK:
        st = state.get()
        for iid in ids:
            it = index.get(iid)
            if not it:
                continue
            pack = packs.get(it["pack"]) or {}
            unit = next((u for u in pack.get("units", []) if u["id"] == it.get("unit")), None)
            st8 = _state(st, iid, now)
            met = bool((st["cards"].get(iid) or {}).get("reps"))
            rows.append({"item": iid, "type": it["type"], "kind": aside.KIND.get(it["type"], "card"),
                         "course": it["pack"], "course_title": str(pack.get("title", it["pack"])),
                         "unit_id": it.get("unit", ""), "unit": unit["title"] if unit else "",
                         "lang": str(pack.get("lang", "")) if pack.get("kind") == "language" else "",
                         "show": _shown(it, met), "met": met, **st8})
    return {"ok": True, "q": q, "short": False, "total": total, "items": rows, "more": max(0, total - len(rows))}


api = APIRouter()


@api.get("/api/search")
def search_route(q: str = Query(default="", max_length=400)):
    """Search the items of the courses you take: what each shows, its course and unit, its state."""
    return search(q)
