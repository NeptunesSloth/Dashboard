"""How much of a starter-shelf text the learner knows: "you know about 86% of its words".

The share of a text's running words the learner has met in their courses, worked out by the same code as the
listening gate (``listening.LANGS``: what a word counts as in each language, an inflected form counting as its
dictionary form; ``listening.known_by``: everything the learner has met in that language). Where a book is not a
course conversation, the count is made to read a book the same way:

* **Spanish and French**: a word at the start of a sentence, or of a verse line, is a word like any other (the
  gate only knows sentences); names are left out of the count, as the gate leaves them out: a word capitalised in
  mid-sentence and never written small in the text (so a sentence-initial "Sophie" is left out too), and an
  initial ("M. D.").
* **Japanese**: a book is not written in spaced kana, so it is cut by the reader's own segmenter (``ja.segment``);
  a piece the segmenter keeps whole where the course spaces it (だから, という, ですが: だ から, と いう, です が)
  counts when the course's spaced words were met side by side; a word written in kanji counts when the course
  taught that kanji spelling (``l2_k``), or taught the kana word that is the same dictionary entry (手 as て; never
  a word that only sounds the same: 汽車 is not 記者).
* **Chinese and Korean**: as the gate counts them (``zh.segment``; Korean particles and endings off through
  ``lexicon.ko``). A name cannot be told from a word here, so a name not met counts as a word not known: the
  share is "about", and never more than the truth.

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
import re
import threading
from collections import Counter
from pathlib import Path

from fastapi import APIRouter

from . import listening, packs, reader, state

COMFORT = (95, 98)          # the share of known words reading is comfortable from (shown, never enforced)
MEMO_VERSION = 2            # 2: the book's own count (names, verse lines, Japanese joins and kanji by dictionary entry)
NAMES = {"es": "out", "fr": "out", "zh": "in", "ja": "in", "ko": "in"}   # names left out of the count, or counted as not known
JOIN_MAX = 4                # Japanese: up to this many of the course's spaced words met side by side count as one piece

api = APIRouter()
_lock = threading.Lock()                 # one text worked out at a time; the memo written by one thread
_words: dict[str, tuple[str, int, Counter]] = {}   # text id -> (lookup mark, running words, Counter of words)
_marks: dict[str, tuple[int, str]] = {}            # text id -> (id of the text string, its hash)
_memo: dict[str, dict] = {}              # lang -> {"mark": lookup mark, "by": {text id: [text mark, met mark, share, words]}}
_lookups: dict[str, str] = {}            # lang -> the lookup's mark, worked out once a process (as the listening memo's)
_ja_extra: dict = {}                     # {"met": met mark, "joins": set, "entries": set} for Japanese
_taught: dict[str, tuple[str, dict]] = {}  # lang -> (met mark, what those items taught), when worked out here
_KANA = re.compile(r"[\u3041-\u30ffー]+")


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


def _lookup(lang: str) -> str:
    """What a kept share depends on besides the text and the learner: the lookup (listening.lookup_mark: the listening
    code, the lexicon, the dictionary files, the courses) and this file's own rules."""
    m = _lookups.get(lang)
    if m is None:
        here = Path(__file__)
        try:
            st = here.stat()
            own = f"{st.st_size}:{st.st_mtime_ns}"
        except OSError:
            own = "gone"
        m = _lookups[lang] = hashlib.sha1(f"{MEMO_VERSION}:{listening.lookup_mark(lang)}:{own}".encode()).hexdigest()
    return m


def _romance(lang: str, text: str) -> list[str]:
    """Spanish and French running words, names left out (see the module's note)."""
    from . import lexicon
    seg = lexicon.get(lang).segment(text)
    toks, start = [], True
    for n, t in enumerate(seg):
        if not t["k"]:
            start = start or "\n" in t["t"] or any(c in listening.SENTENCE_STARTS for c in t["t"])
            continue
        nxt = seg[n + 1]["t"] if n + 1 < len(seg) else ""
        toks.append((t["k"], t["t"], start, nxt))
        start = False
    small = {k for k, s, _at, _n in toks if not s[:1].isupper()}
    caps = {k for k, s, at, _n in toks if not at and s[:1].isupper()}
    out = []
    for k, s, at, nxt in toks:
        if s[:1].isupper() and (not at or k in caps and k not in small):
            continue                                    # a name: in mid-sentence, or one that is never written small
        if len(s) == 1 and s.isupper() and nxt.startswith("."):
            continue                                    # an initial: M. D.
        out.append(k)
    return out


def _cut(lang: str, text: str) -> list[str]:
    """The running words of a text, as the listening gate counts them, read as a book (see the module's note)."""
    if lang == "ja":
        from .lexicon import ja
        return [t["t"] for t in ja.segment(text) if t["k"] and listening.bare(t["t"])]
    if lang in ("es", "fr"):
        return _romance(lang, text)
    return listening.LANGS[lang].words(text)


def _taught_for(lang: str, met: frozenset, mark: str) -> dict:
    """What the items met have taught: the listening gate's own ``known_by`` when it has worked it out already, else
    the same (``Lang.learn`` over the items met) worked out here, outside ``state.LOCK``, and kept for what was met."""
    kept = listening.known_kept(met, lang)
    if kept is not None:
        return kept
    hit = _taught.get(lang)
    if hit and hit[0] == mark:
        return hit[1]
    h, index = listening.LANGS[lang], packs.item_index()
    out: dict = {"keys": set(), "chars": set(), "kanji": set(), "spell": {}}
    for iid in met:
        it = index.get(iid)
        if it:
            h.learn(it, out)
    _taught[lang] = (mark, out)
    return out


def _ja(met: frozenset, mark: str, taught: dict) -> dict:
    """Japanese, from what has been met: the course's spaced words met side by side, joined (だ から -> だから), and
    the dictionary entries of the kana words taught (so 手 counts when て was taught, and 汽車 not when きしゃ was 記者).
    Worked out once for what has been met."""
    if _ja_extra.get("met") == mark:
        return _ja_extra
    from .lexicon import ja
    index = packs.item_index()
    joins: set[str] = set()
    for iid in met:
        it = index.get(iid)
        if not it:
            continue
        texts = listening.item_texts(it) + [str(x) for x in (it.get("l2_k"), it.get("ex_k")) if x]
        texts += [str(ln["l2_k"]) for ln in it.get("lines") or [] if ln.get("l2_k")]
        for t in texts:
            ws = listening.bare(t).split()
            for i in range(len(ws)):
                for j in range(i + 2, min(len(ws), i + JOIN_MAX) + 1):
                    joins.add("".join(ws[i:j]))
    entries = set()
    for k in taught["keys"]:
        if _KANA.fullmatch(k):
            hits = ja.find(k)
            if hits:
                entries.add(hits[0][1])
    _ja_extra.clear()
    _ja_extra.update({"met": mark, "joins": joins, "entries": entries, "spell": set(taught["spell"].values())})
    return _ja_extra


def _known(lang: str, word: str, taught: dict, extra: dict | None = None) -> bool:
    h = listening.LANGS[lang]
    if h.known(word, taught):
        return True
    if lang != "ja" or not extra:
        return False
    if word in extra["spell"] or word in extra["joins"]:   # the course's kanji spelling (l2_k), or its spaced words
        return True
    from .lexicon import ja
    hits = ja.find(word)
    return bool(hits) and hits[0][1] in extra["entries"]  # 手 -> the entry of て, taught; 汽車 is not the entry of きしゃ


def _memo_of(lang: str) -> dict:
    mark = _lookup(lang)
    m = _memo.get(lang)
    if m is not None and m["mark"] == mark:
        return m
    m = _memo[lang] = {"mark": mark, "by": {}}
    d = listening.memo_dir()
    if d is not None:
        try:
            raw = json.loads((d / f"shelf_known_{lang}.json").read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("version") == MEMO_VERSION and raw.get("mark") == mark and isinstance(raw.get("by"), dict):
                m["by"] = {k: v for k, v in raw["by"].items() if isinstance(k, str) and _entry_ok(v)}
        except (OSError, ValueError):
            pass
    return m


def _entry_ok(v) -> bool:
    return (isinstance(v, list) and len(v) == 4 and isinstance(v[0], str) and isinstance(v[1], str)
            and isinstance(v[2], (int, float)) and not isinstance(v[2], bool) and 0 <= v[2] <= 1
            and isinstance(v[3], int) and not isinstance(v[3], bool) and v[3] >= 0)


def _memo_write(lang: str, m: dict) -> None:
    d = listening.memo_dir()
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


def _met_mark(lang: str) -> tuple[bool, str, int]:
    """(the language is studied, a mark of what the learner has met in it, how many items). Cheap: no dictionary."""
    with state.LOCK:
        st = state.get()
        if lang not in studied(st):
            return False, "", 0
        return True, listening.met_mark(st, lang), len(listening.met_items(st, lang))


def _view(entry: list, bid: str, text: str, met: str) -> dict:
    pct = round(100 * entry[2])
    if pct == 100 and entry[2] < 1:
        pct = 99                                        # a word not known is never "100%"
    return {"pct": pct, "words": entry[3], "fresh": entry[0] == _text_mark(bid, text) and entry[1] == met}


def shares(lang: str) -> dict:
    """What is already worked out for a language's starter-shelf texts (nothing is worked out here)."""
    base = {"ok": True, "lang": lang, "comfort": list(COMFORT), "names": NAMES.get(lang, "in")}
    if lang not in listening.LANGS:
        return {**base, "studied": False, "shares": {}}
    on, met, n = _met_mark(lang)
    out: dict[str, dict] = {}
    if on and not n:                                   # nothing met yet: no share is shown ("you know 8%" of nothing)
        return {**base, "studied": True, "met": 0, "shares": {}}
    if on:
        with _lock:
            m = _memo_of(lang)
            by_id = reader._shelf()["by_id"]
            for bid, entry in m["by"].items():
                e = by_id.get(bid)
                if e and e["lang"] == lang:
                    out[bid] = _view(entry, bid, e["text"], met)
    return {**base, "studied": on, "met": n, "shares": out}


def share(bid: str) -> dict:
    """Work out (or read back) the share of one starter-shelf text's words the learner has met.

    Under ``state.LOCK`` only what has been met is read (a set of item ids, kept by the listening gate: cheap).
    Everything else (what those items taught, cutting the text, looking its words up: seconds, cold) runs outside
    it, so an answer never waits for it; ``_lock`` keeps it to one text at a time."""
    e = reader._shelf()["by_id"].get(bid) if isinstance(bid, str) else None
    if not e:
        return {"ok": False, "error": "unknown text"}
    lang, text = e["lang"], e["text"]
    if lang not in listening.LANGS:
        return {"ok": True, "id": bid, "studied": False}
    with _lock:
        with state.LOCK:
            st = state.get()
            if lang not in studied(st):
                return {"ok": True, "id": bid, "studied": False}
            met_set = listening.met_items(st, lang)
            if not met_set:
                return {"ok": True, "id": bid, "studied": True, "met": 0}
            met = listening.met_mark(st, lang)
            m = _memo_of(lang)
            kept = m["by"].get(bid)
            tmark = _text_mark(bid, text)
            if _entry_ok(kept) and kept[0] == tmark and kept[1] == met:
                return {"ok": True, "id": bid, "studied": True, **_view(kept, bid, text, met)}
        taught = _taught_for(lang, met_set, met)
        extra = _ja(met_set, met, taught) if lang == "ja" else None
        cut = _words.get(bid)
        if not cut or cut[0] != m["mark"]:
            ws = _cut(lang, text)
            cut = _words[bid] = (m["mark"], len(ws), Counter(ws))
        n, counts = cut[1], cut[2]
        unknown = sum(k for w, k in counts.items() if not _known(lang, w, taught, extra))
        entry = [tmark, met, 1 - unknown / max(1, n), n]
        m["by"][bid] = entry
        _memo_write(lang, m)
    return {"ok": True, "id": bid, "studied": True, **_view(entry, bid, text, met)}


def reset_for_tests() -> None:
    with _lock:
        _words.clear()
        _marks.clear()
        _memo.clear()
        _lookups.clear()
        _ja_extra.clear()
        _taught.clear()


@api.get("/api/shelf/known")
def known_list(lang: str = ""):
    return shares(str(lang)[:8])


@api.get("/api/shelf/known/{bid}")
def known_one(bid: str):
    return share(bid[:80])
