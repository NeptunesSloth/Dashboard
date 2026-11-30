"""How much of a starter-shelf text the learner knows: "you know about 86% of its words".

The share of a text's running words the learner has met in their courses, worked out by the same code as the
listening gate (``listening.LANGS``: what a word counts as in each language; ``listening.known_by``: everything
the learner has met in that language). Two differences, both because a book is not a course conversation: a
Japanese book is not written in spaced kana, so it is cut by the reader's own segmenter (``ja.segment``), and a
word written in kanji counts as known when the course taught its kana (the course's ``l2_k`` spelling, or the
dictionary's first reading). Names in a book are not marked, so they count as words not known: the share is
"about", never more than the truth.

Nothing here blocks anything: the page says the number plainly. Comfortable reading needs about 95-98% of the
words known (the line is softer than it is usually stated).

**Never on the shelf's own request.** ``/api/books`` (``reader.list_books``) does not call this module. The page
asks ``GET /api/shelf/known?lang=`` after it has drawn the shelf (only what is already worked out: a cheap read)
and then ``GET /api/shelf/known/<id>`` one text at a time in the background, for the language in view.

**Kept between starts** beside the save file, in ``<state file>.cache/shelf_known_<lang>.json`` (the folder the
listening memo uses): per text, the share with what it was worked out from (the text, what the learner had met,
the lookup). A share worked out before the learner met more is still shown, marked not fresh, while the page
works out the new one. The file is a memo: deleting it costs a few seconds of background work; ``:memory:``
writes none.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from collections import Counter

from fastapi import APIRouter

from . import listening, packs, reader, state

COMFORT = (95, 98)          # the share of known words reading is comfortable from (shown, never enforced)
MEMO_VERSION = 1

api = APIRouter()
_lock = threading.Lock()                 # one text worked out at a time; the memo written by one thread
_words: dict[str, tuple[str, int, Counter]] = {}   # text id -> (lookup mark, running words, Counter of words)
_marks: dict[str, tuple[int, str]] = {}            # text id -> (id of the text string, its hash)
_memo: dict[str, dict] = {}              # lang -> {"mark": lookup mark, "by": {text id: [text mark, met mark, share, words]}}


def studied(st: dict) -> set[str]:
    """The languages the learner studies: those of the language courses they are enrolled in."""
    out = set()
    for pid in st["settings"].get("courses", []) or []:
        p = packs.get(pid) if isinstance(pid, str) else None
        if p and p.get("kind") == "language":
            lang = listening.stem(p)
            if lang in listening.LANGS:
                out.add(lang)
    return out


def _text_mark(bid: str, text: str) -> str:
    hit = _marks.get(bid)
    if hit and hit[0] == id(text):
        return hit[1]
    mark = hashlib.sha1(text.encode("utf-8")).hexdigest()
    _marks[bid] = (id(text), mark)
    return mark


def _cut(lang: str, text: str) -> list[str]:
    """The running words of a text, as the listening gate counts them (a Japanese book by the reader's segmenter)."""
    if lang == "ja":
        from .lexicon import ja
        return [t["t"] for t in ja.segment(text) if t["k"] and listening._bare(t["t"])]
    return listening.LANGS[lang].words(text)


def _known(lang: str, word: str, taught: dict, spelt: set) -> bool:
    h = listening.LANGS[lang]
    if h.known(word, taught):
        return True
    if lang != "ja":
        return False
    if word in spelt:                                   # the course taught this kanji spelling (l2_k)
        return True
    from .lexicon import ja
    hits = ja.find(word)
    if not hits:
        return False
    _sc, i, term, _why = hits[0]
    reading = ja.reading_for(i, term)                  # 手 -> て, 云った -> いう: taught as kana
    return bool(reading) and bool(h.keys(reading) & taught["keys"])


def _memo_of(lang: str) -> dict:
    mark = listening._memo_of(lang)["mark"]            # the lookup's mark (the listening memo works it out once)
    m = _memo.get(lang)
    if m is not None and m["mark"] == mark:
        return m
    m = _memo[lang] = {"mark": mark, "by": {}}
    d = listening._memo_dir()
    if d is not None:
        try:
            raw = json.loads((d / f"shelf_known_{lang}.json").read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("version") == MEMO_VERSION and raw.get("mark") == mark and isinstance(raw.get("by"), dict):
                m["by"] = {k: v for k, v in raw["by"].items() if _entry_ok(v)}
        except (OSError, ValueError):
            pass
    return m


def _entry_ok(v) -> bool:
    return (isinstance(v, list) and len(v) == 4 and isinstance(v[0], str) and isinstance(v[1], str)
            and isinstance(v[2], (int, float)) and not isinstance(v[2], bool) and 0 <= v[2] <= 1
            and isinstance(v[3], int) and not isinstance(v[3], bool) and v[3] >= 0)


def _memo_write(lang: str, m: dict) -> None:
    d = listening._memo_dir()
    if d is None:
        return
    name = f"shelf_known_{lang}.json"
    try:
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / (name + ".tmp")
        tmp.write_text(json.dumps({"version": MEMO_VERSION, "mark": m["mark"], "by": m["by"]}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, d / name)
    except OSError:
        pass                                            # a memo: losing it costs a slower background pass


def _met_mark(lang: str) -> tuple[bool, str]:
    """(the language is studied, a mark of what the learner has met in it). Cheap: no dictionary is touched."""
    with state.LOCK:
        st = state.get()
        if lang not in studied(st):
            return False, ""
        return True, listening._met_mark(listening._met(st, lang), lang)


def _view(entry: list, bid: str, text: str, met: str) -> dict:
    return {"pct": round(100 * entry[2]), "words": entry[3], "fresh": entry[0] == _text_mark(bid, text) and entry[1] == met}


def shares(lang: str) -> dict:
    """What is already worked out for a language's starter-shelf texts (nothing is worked out here)."""
    if lang not in listening.LANGS:
        return {"ok": True, "lang": lang, "studied": False, "shares": {}, "comfort": list(COMFORT)}
    on, met = _met_mark(lang)
    out: dict[str, dict] = {}
    if on:
        with _lock:
            m = _memo_of(lang)
            by_id = reader._shelf()["by_id"]
            for bid, entry in m["by"].items():
                e = by_id.get(bid)
                if e and e["lang"] == lang:
                    out[bid] = _view(entry, bid, e["text"], met)
    return {"ok": True, "lang": lang, "studied": on, "shares": out, "comfort": list(COMFORT)}


def share(bid: str) -> dict:
    """Work out (or read back) the share of one starter-shelf text's words the learner has met."""
    e = reader._shelf()["by_id"].get(bid) if isinstance(bid, str) else None
    if not e:
        return {"ok": False, "error": "unknown text"}
    lang, text = e["lang"], e["text"]
    if lang not in listening.LANGS:
        return {"ok": True, "id": bid, "studied": False}
    with _lock:
        with state.LOCK:                              # (as the engine calls it: the cards are read under the lock)
            st = state.get()
            if lang not in studied(st):
                return {"ok": True, "id": bid, "studied": False}
            met = listening._met_mark(listening._met(st, lang), lang)
            m = _memo_of(lang)
            kept = m["by"].get(bid)
            tmark = _text_mark(bid, text)
            if _entry_ok(kept) and kept[0] == tmark and kept[1] == met:
                return {"ok": True, "id": bid, "studied": True, **_view(kept, bid, text, met)}
            taught = listening.known_by(st, lang)
        spelt = set(taught["spell"].values())
        cut = _words.get(bid)
        if not cut or cut[0] != m["mark"]:
            ws = _cut(lang, text)
            cut = _words[bid] = (m["mark"], len(ws), Counter(ws))
        n, counts = cut[1], cut[2]
        unknown = sum(k for w, k in counts.items() if not _known(lang, w, taught, spelt))
        entry = [tmark, met, 1 - unknown / max(1, n), n]
        m["by"][bid] = entry
        _memo_write(lang, m)
    return {"ok": True, "id": bid, "studied": True, **_view(entry, bid, text, met)}


def reset_for_tests() -> None:
    with _lock:
        _words.clear()
        _marks.clear()
        _memo.clear()


@api.get("/api/shelf/known")
def known_list(lang: str = ""):
    return shares(str(lang)[:8])


@api.get("/api/shelf/known/{bid}")
def known_one(bid: str):
    return share(bid[:80])
