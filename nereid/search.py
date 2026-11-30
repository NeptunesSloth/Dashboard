"""Search what you study: one box over every item of the courses you take (the Library, or "/" anywhere).

A query is matched against what each card shows on its unit's page: the word or sentence in the language (and its
romanisation, kana and kanji spellings), its English meaning, a certificate term and its definition, the words of a
question's stem, a conversation's title and scene, and the item id. Never against what a question hides until it is
met (its choices, its key, its explanation), and never against a listening conversation's text (shown once heard).

* **Blind to case and accents** in Latin script (é = e, ü = u, ß = ss, pinyin tone marks off: "nihao" finds
  nǐ hǎo); kana keep their voicing marks (か is not が). Spaces and punctuation are ignored, so Chinese,
  Japanese and Korean are found by substring and "ni hao" finds 你好 by its pinyin.
* **Words in any order**: every word of the query must be in the card (a stem is found by any of its words).
* **Index**: built once, on the first search, from the course files (and the "My words" courses): a list of
  (item id, course, a folded text). Built again only when the courses are reloaded (``packs.item_index`` is a new
  object then). 22,000 items: built in about a second, about 14 MB, a query in a few milliseconds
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
_SEP = "\x00"                    # between fields of the folded text, so no match runs across two of them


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
    if t == "dialogue":
        for ln in it.get("lines") or []:
            out += [str(ln.get(k, "")) for k in ("l2", "l2_k", "rom", "l1") if ln.get(k)]
    return out


def _head(it: dict) -> list[str]:
    """The card's own name, for ranking: a word itself before a sentence it appears in."""
    return [it.get(k, "") for k in ("l2", "l2_k", "rom", "l1", "term", "title", "id") if isinstance(it.get(k), str)] \
        + [a for a in it.get("alt") or [] if isinstance(a, str)]


_lock = threading.Lock()
_built: dict = {"key": None, "rows": []}


def _index() -> list[tuple]:
    """[(item id, pack id, folded text, folded names)], in course order. Rebuilt when the courses are reloaded."""
    idx = packs.item_index()
    with _lock:
        if _built["key"] is not idx:
            rows = []
            for iid, it in idx.items():
                hay = _SEP.join(f for f in (fold(x) for x in _fields(it)) if f)
                heads = tuple(dict.fromkeys(f for f in (fold(x) for x in _head(it)) if f))
                rows.append((iid, it["pack"], hay, heads))
            _built["key"], _built["rows"] = idx, rows
        return _built["rows"]


def too_short(q: str) -> bool:
    """Under two characters asks for more, except one character of Chinese, Japanese or Korean (水 is a word)."""
    f = fold(q)
    return not f or (len(f) < 2 and not _WIDE.search(f))


def _rank(q: str, hay: str, heads: tuple) -> int:
    if q in heads:
        return 0                                                  # the card's own name
    if any(h.startswith(q) for h in heads):
        return 1
    return 2 if q in hay else 3                                   # the whole query in one field, else its words apart


def find(q: str, courses: list[str]) -> tuple[list[str], int]:
    """(item ids, best first, at most LIMIT; how many matched) among the courses ``courses`` (pack ids)."""
    words = [w for w in (fold(x) for x in str(q)[:QUERY_MAX].split()) if w]
    whole = fold(str(q)[:QUERY_MAX])
    if not words:
        return [], 0
    order = {c: i for i, c in enumerate(courses)}
    hits = []
    for n, (iid, pack, hay, heads) in enumerate(_index()):
        if pack in order and all(w in hay for w in words):
            hits.append((_rank(whole, hay, heads), order[pack], n, iid))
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
    if not c or not c.get("reps"):
        return {"state": "new"}
    if c.get("placed"):
        s = "learning"                       # marked known by a placement test, not yet asked in study
    elif c["s"] >= engine.MATURE_DAYS:
        s = "mastered"
    elif engine._rung(c) >= 3:
        s = "known"                          # right in three or more sessions (standing.LEARNED)
    else:
        s = "learning"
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
    ids, total = find(q, courses)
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
