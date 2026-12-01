"""Cards set aside: the learner's way out of a card they believe is wrong, or that is broken for them.

The courses cannot be corrected while the app is in use, so the learner can take a card out themselves. A card
set aside is out of the schedule until it is brought back:

* it is never a due card or a new item in a session, and never asked in practice, a test, a placement test or a
  game; it is never a wrong option of another card either;
* it is not counted as to review, new, learned or mastered: a course counts its cards set aside on their own
  ("3 set aside"), and its totals are those of the cards that are left;
* **its own data is not touched**: the card, its mistakes and what the games know of it stay exactly as they
  were, so bringing it back resumes where it was (a card that was due is due). An item never met can be set
  aside too, and is then never introduced.

One card is one item id: a word, a question, one pin of a picture, a whole hands-on question, a whole
conversation. The record is ``state["aside"]``: item id -> {ts, note}. The note (one line, ``NOTE_MAX``
characters) is the learner's own, written for whoever looks after the courses: it travels in the backup, and
the list can be copied as plain text.

What a session may ask is decided in ``engine.py`` (``engine._aside`` is read wherever cards and new items are
chosen or counted) and in ``games._pools``. This file keeps the record: setting aside, bringing back, the list,
and the sanitiser the state runs on load.
"""
from __future__ import annotations

import time

from . import engine, hands, packs, reader, state

NOTE_MAX = 200           # a note is one line of this many characters
CAP = 5000               # entries: a hand-edited file cannot grow the record without bound
PROMPT_MAX = 300         # what a card asks, as the list shows it

# what a card is, in a word (the list and the copied text say it)
KIND = {"vocab": "word", "phrase": "phrase", "cloze": "sentence with a gap", "glyph": "character", "concept": "term",
        "mcq": "question", "multi": "question", "order": "question", "dialogue": "conversation",
        "listening": "conversation to hear", "pin": "place in a picture", **{t: "hands-on question" for t in hands.TYPES}}


def clean_note(v) -> str:
    """The learner's note: one line, control characters out, clipped."""
    return reader.clean_line(v, NOTE_MAX) if isinstance(v, str) else ""


def sanitize(raw, words=None) -> dict:
    """The record from an untrusted blob. An entry is kept when its id names a card that exists (an item of a
    course file, or one of the saved words in ``words``: the state's own, already cleaned) and its value is a
    mapping; its note is clipped to one line. Anything else is dropped entry by entry, and the rest is kept.

    The course files are read here without the personal courses (``packs.file_item_ids``): those are built from
    the state, and this runs while a state is being loaded."""
    out: dict[str, dict] = {}
    if not isinstance(raw, dict) or not raw:
        return out
    known = packs.file_item_ids()
    mine = {reader.my_item_id(lang, w) for lang, ws in (words if isinstance(words, dict) else {}).items()
            if isinstance(ws, dict) for w in ws}
    for iid, v in raw.items():
        if not isinstance(iid, str) or not isinstance(v, dict) or not (iid in known or iid in mine):
            continue
        out[iid] = {"ts": float(state._num(v.get("ts"), 0.0, 0.0, 1e11)), "note": clean_note(v.get("note"))}
        if len(out) >= CAP:
            break
    return out


def _record(st: dict) -> dict:
    rec = st.get("aside")
    if not isinstance(rec, dict):
        rec = st["aside"] = {}
    return rec


def put(item_id: str, note: str = "", now: float | None = None) -> dict:
    """Set a card aside. Any item that exists can be, met or not. Doing it again changes nothing but the note
    (and only when a new one is given): the date stays that of the first time."""
    now = now or time.time()
    if not isinstance(item_id, str) or item_id not in packs.item_index():
        return {"ok": False, "error": "unknown item"}
    note = clean_note(note)
    with state.LOCK:
        st = state.get()
        rec = _record(st)
        was = rec.get(item_id)
        if was is None and len(rec) >= CAP:
            return {"ok": False, "error": f"{CAP} cards are set aside already; bring some back first."}
        rec[item_id] = {"ts": float(was["ts"]) if was else float(now), "note": note or (was or {}).get("note", "")}
        # A session in flight that issued it: there it counts as dealt with, so the session can still be finished
        # whole, and an answer that arrives later is feedback only (engine.answer).
        for s in st.get("sessions", {}).values():
            if item_id in s.get("items", {}):
                s["items"][item_id] = 1
        state.save()
        return {"ok": True, "item": item_id, "already": was is not None, "note": rec[item_id]["note"], "count": count(st)}


def back(item_id: str) -> dict:
    """Bring a card back: it is scheduled again exactly as it was. Nothing happens if it was not set aside."""
    with state.LOCK:
        st = state.get()
        rec = _record(st)
        if isinstance(item_id, str) and item_id in rec:
            rec.pop(item_id)
            state.save()
            return {"ok": True, "item": item_id, "back": True, "count": count(st)}
        if not isinstance(item_id, str) or item_id not in packs.item_index():
            return {"ok": False, "error": "unknown item"}
        return {"ok": True, "item": item_id, "back": False, "count": count(st)}


def count(st: dict) -> int:
    """How many cards are set aside (of the cards that exist)."""
    index = packs.item_index()
    return sum(1 for iid in _record(st) if iid in index)


def asks(it: dict) -> str:
    """What a card asks, as a session shows it: the side the learner is given, never the answer. A word, a phrase
    and a pin are given by their meaning; a character by its shape; a sentence with its gap; a term by its name;
    a question by its text; a conversation by its title."""
    t = it["type"]
    if t == "glyph":
        text = it.get("l2", "")
    elif t == "cloze":
        text = it.get("text", "")
    elif t == "concept":
        text = it.get("term", "")
    elif t in ("dialogue", "listening"):
        text = it.get("title", "")
    else:
        text = it.get("q") or it.get("l1") or ""
    text = " ".join(str(text).split())
    return text if len(text) <= PROMPT_MAX else text[:PROMPT_MAX - 1].rstrip() + "…"


def _row(st: dict, iid: str, v: dict, it: dict) -> dict:
    pack = packs.get(it["pack"]) or {}
    unit = next((u for u in pack.get("units", []) if u["id"] == it.get("unit")), None)
    row = {"item": iid, "course": it["pack"], "course_title": str(pack.get("title", it["pack"])),
           "unit": unit["title"] if unit else "", "kind": KIND.get(it["type"], "card"), "prompt": asks(it),
           # the language the prompt is written in, when it is the one being learned (the page sets its font by it)
           "lang": pack.get("lang", "") if it["type"] in ("glyph", "cloze") else "",
           "note": v.get("note", ""), "ts": float(v.get("ts", 0.0)), "day": engine.day_of(st, float(v.get("ts", 0.0))) if v.get("ts") else "",
           "met": bool((st["cards"].get(iid) or {}).get("reps"))}
    if it["type"] == "pin" and it.get("picture_title"):
        row["picture"] = str(it["picture_title"])
    return row


def text(rows: list[dict], day: str) -> str:
    """The list as plain text, for whoever looks after the courses: course, item id, what the card asks, the note."""
    out = [f"{engine.APP_NAME}: cards set aside ({len(rows)}), {day}", ""]
    for i, r in enumerate(rows, 1):
        where = f"{r['course_title']} ({r['course']})" + (f", unit: {r['unit']}" if r["unit"] else "")
        out += [f"{i}. {where}",
                f"   Item: {r['item']} ({r['kind']}{', picture: ' + r['picture'] if r.get('picture') else ''})",
                f"   Asks: {r['prompt']}",
                f"   Note: {r['note'] or '(none)'}",
                f"   Set aside: {r['day'] or 'date not known'}{'' if r['met'] else ', before it was met'}", ""]
    return "\n".join(out).rstrip() + "\n"


def listing(now: float | None = None) -> dict:
    """The cards set aside, newest first: for each its course, what it asks, the note and the day; and the same
    list as plain text (``text``), to copy."""
    now = now or time.time()
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        rows = [_row(st, iid, v, index[iid]) for iid, v in _record(st).items() if iid in index and isinstance(v, dict)]
        rows.sort(key=lambda r: -r["ts"])
        return {"ok": True, "count": len(rows), "items": rows, "text": text(rows, engine.day_of(st, now))}
