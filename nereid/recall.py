"""Unit recall from a blank page: write down everything remembered of a unit, then tick its key points against it.

The evidence: free recall beat restudy 61% to 40% after a week (Roediger and Karpicke) and beat concept mapping
(Karpicke and Blunt 2011). How accurately learners mark themselves is unknown, so the ticks are the learner's
own and **nothing else in the app reads them**: not "learned", not readiness, not a test, not the schedule.

* **Offered** on a unit's page once ``SHARE`` of its cards (not set aside) have been met, and the unit has at least
  ``MIN_POINTS`` key points among them. Quiet: one line, and it can be switched off in Settings.
* **Step 1**, the page alone: the unit's title and goal and an empty box. What is written is never sent: the server
  is not told it, and nothing keeps it.
* **Step 2**: the key points (``points``) beside the text: per card met, what its unit page shows (a term and its
  definition; a word or phrase and its meaning; a gapped sentence whole; a character and its reading); for a
  certificate unit also the headings and bold terms of its notes. More than ``POINTS_MAX``: a sample, said so.
  The learner ticks what they had. Self-marked, never matched against the text.
* **Step 3**, a choice: the cards of the points left unticked come forward to today's reviews (``forward``). Only
  their due date moves: their memory (stability, difficulty, reps, lapses, last review) is untouched, so the
  review that follows is an ordinary early review, which FSRS reads from the real gap since the last one (the
  recall it predicts is higher than at the due date, so a right answer grows the interval less). Never a card not
  met (it is not introduced), never one set aside, never one already due today or reviewed today, and nothing at all
  while the device's date reads wrong (``clock.wrong``).

What is kept (``state["recall"]``): per unit, the day of the last recall and how many of how many points were
ticked, so the unit page can say "Recalled 12 days ago: 14 of 20 points"; and ``off``, the two switches in
Settings ("recall" for this, "contrast" for the contrast sets of ``contrast.py``).
"""
from __future__ import annotations

import random
import re
import time

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from . import clock, engine, packs, state

SHARE = 0.8              # of a unit's cards met before recall is offered
MIN_POINTS = 3           # key points (cards met) a unit needs for a recall to be worth it
POINTS_MAX = 30          # points shown at once (a longer unit is sampled)
NOTE_POINTS_MAX = 8      # of those, from the notes of a certificate unit
CAP = 3000               # units remembered
SWITCHES = ("recall", "contrast")
POINT_TYPES = ("concept", "vocab", "phrase", "cloze", "glyph", "pin", "dialogue")
_HEAD = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.M)
_BOLD = re.compile(r"\*\*([^*\n]{2,80}?)\*\*")


def blank() -> dict:
    return {"units": {}, "off": []}


def sanitize(raw) -> dict:
    """A well-formed record from an untrusted blob: bounded, every number cast."""
    out = blank()
    if not isinstance(raw, dict):
        return out
    units = raw.get("units")
    for k, v in list(units.items() if isinstance(units, dict) else [])[-CAP:]:
        if isinstance(k, str) and "/" in k and isinstance(v, dict):
            of = state._int(v.get("of"), 0, 0, POINTS_MAX)
            if of:
                out["units"][k[:160]] = {"ts": float(state._num(v.get("ts"), 0.0, 0.0)), "of": of,
                                         "had": state._int(v.get("had"), 0, 0, of)}
    off = raw.get("off")
    out["off"] = [s for s in SWITCHES if isinstance(off, list) and s in off]
    return out


def _rec(st: dict) -> dict:
    r = st.get("recall")
    if not isinstance(r, dict) or "units" not in r:
        r = st["recall"] = sanitize(r)
    return r


def is_off(what: str) -> bool:
    with state.LOCK:
        return what in _rec(state.get())["off"]


def _unit(course: str, unit_id: str):
    pack = packs.get(course)
    unit = next((u for u in (pack or {}).get("units", []) if u["id"] == unit_id), None)
    if not unit:
        raise HTTPException(404, "unknown unit")
    return pack, unit


def _met(st: dict, iid: str) -> bool:
    return bool((st["cards"].get(iid) or {}).get("reps"))


def _item_point(it: dict) -> dict:
    t = it["type"]
    if t == "concept":
        a, b = it["term"], it["def"]
    elif t == "cloze":
        a, b = engine.fill_cloze(it), it.get("l1", "")
    elif t == "glyph":
        a, b = it["l2"], " · ".join(x for x in (it.get("rom", ""), it.get("l1", "")) if x)
    elif t == "dialogue":
        a, b = it["title"], it.get("scene", "")
    else:
        a, b = it.get("l2_k") or it["l2"], it.get("l1", "")
    p = {"id": it["id"], "item": it["id"], "a": a, "b": b}
    if t in ("vocab", "phrase", "pin") and it.get("rom"):
        p["rom"] = it["rom"]
    return p


def _note_points(pack: dict, unit: dict) -> list[dict]:
    """The headings and bold terms of a certificate unit's notes (no card of their own: ticked, never moved)."""
    if pack.get("kind") != "cert":
        return []
    terms = [engine._norm(it.get("term", "")) for it in unit["items"] if it["type"] == "concept"]
    seen: set[str] = set()
    out = []
    notes = str(unit.get("notes") or "")
    for m in sorted([*_HEAD.finditer(notes), *_BOLD.finditer(notes)], key=lambda m: m.start()):
        text = m.group(1).strip().strip("*").rstrip(".:").strip()
        key = engine._norm(text)
        if len(key) < 3 or key in seen or any(key in t for t in terms):
            continue
        seen.add(key)
        out.append({"id": f"note:{len(out)}", "item": "", "a": text, "b": ""})
    return out[:NOTE_POINTS_MAX]


def _all_points(st: dict, pack: dict, unit: dict) -> tuple[list[dict], list[dict]]:
    aside = engine._aside(st)
    items = [_item_point(it) for it in unit["items"]
             if it["type"] in POINT_TYPES and it["id"] not in aside and _met(st, it["id"])]
    return items, _note_points(pack, unit)


def _share(st: dict, unit: dict) -> tuple[int, int]:
    aside = engine._aside(st)
    ids = [it["id"] for it in unit["items"] if it["id"] not in aside]
    return sum(1 for i in ids if _met(st, i)), len(ids)


def _key(pack: dict, unit: dict) -> str:
    return f"{pack['id']}/{unit['id']}"


def status(course: str, unit_id: str, now: float | None = None) -> dict:
    """What the unit page says: is a recall offered, and the last one."""
    now = now or time.time()
    pack, unit = _unit(course, unit_id)
    with state.LOCK:
        st = state.get()
        rec = _rec(st)
        met, total = _share(st, unit)
        items, _ = _all_points(st, pack, unit)
        last = rec["units"].get(_key(pack, unit))
        return {"ok": True, "off": "recall" in rec["off"],
                "offer": total > 0 and met >= SHARE * total and len(items) >= MIN_POINTS,
                "met": met, "total": total, "need": round(SHARE * 100),
                "last": {"days": engine.days_since(st, last["ts"], now), "had": last["had"], "of": last["of"]} if last else None}


def _forwardable(st: dict, iid: str, now: float) -> bool:
    """A card that would come forward: met, not set aside, not due today already, not reviewed today."""
    c = st["cards"].get(iid)
    return bool(c and c.get("reps") and iid not in engine._aside(st)
                and c["due"] > engine.end_of_day(st, now) and engine.days_since(st, c["last"], now) > 0)


def points(course: str, unit_id: str, now: float | None = None) -> dict:
    """Step 2: the unit's key points (a sample of ``POINTS_MAX`` when there are more, in the unit's order)."""
    now = now or time.time()
    pack, unit = _unit(course, unit_id)
    with state.LOCK:
        st = state.get()
        items, notes = _all_points(st, pack, unit)
        room = POINTS_MAX - len(notes)
        total = len(items) + len(notes)
        if len(items) > room:
            keep = set(random.Random(f"{_key(pack, unit)}:{engine.day_of(st, now)}").sample(range(len(items)), room))
            items = [p for i, p in enumerate(items) if i in keep]
        studied = pack["id"] in engine._enrolled(st)      # a course not being studied: its cards would not come up
        for p in items:
            p["forward"] = studied and _forwardable(st, p["item"], now)
        return {"ok": True, "title": unit["title"], "goal": unit.get("goal", ""), "lang": pack.get("lang", ""),
                "kind": pack.get("kind", ""), "points": items + notes, "total": total, "studied": studied,
                "held": bool(clock.wrong(st, now))}


def mark(course: str, unit_id: str, shown: list[str], had: list[str], now: float | None = None) -> dict:
    """Keep how many of the points shown were ticked (nothing else: never the text, never which ones)."""
    now = now or time.time()
    pack, unit = _unit(course, unit_id)
    with state.LOCK:
        st = state.get()
        items, notes = _all_points(st, pack, unit)
        known = {p["id"] for p in items + notes}
        shown_ok = [p for p in dict.fromkeys(shown) if p in known][:POINTS_MAX]
        if not shown_ok:
            return {"ok": False, "error": "No key points were shown."}
        had_ok = set(had) & set(shown_ok)
        rec = _rec(st)
        units = rec["units"]
        units.pop(_key(pack, unit), None)                 # (newest last: the oldest go first when the cap is reached)
        units[_key(pack, unit)] = {"ts": now, "had": len(had_ok), "of": len(shown_ok)}
        while len(units) > CAP:
            units.pop(next(iter(units)))
        state.save()
        return {"ok": True, "had": len(had_ok), "of": len(shown_ok)}


def forward(course: str, unit_id: str, item_ids: list[str], now: float | None = None) -> dict:
    """Step 3, the learner's choice: these cards of the unit come forward to today's reviews (their due date only).

    Bounded, so one press cannot bury the learner: only the unit's own key points (cards met, of a point type), at
    most ``POINTS_MAX`` a press, only in a course being studied (else they would not come up), and never past the
    line of a large backlog (``engine.big_backlog``: that would hold every course's new items back), so ``kept``
    counts the points left as they were for that reason."""
    now = now or time.time()
    pack, unit = _unit(course, unit_id)
    here = {it["id"] for it in unit["items"] if it["type"] in POINT_TYPES}
    with state.LOCK:
        st = state.get()
        if clock.wrong(st, now):
            return {"ok": True, "moved": 0, "kept": 0, "held": True}
        enrolled = engine._enrolled(st)
        if pack["id"] not in enrolled:
            return {"ok": False, "error": "This course is not being studied, so its cards cannot come forward."}
        want = [i for i in dict.fromkeys(item_ids) if i in here and _forwardable(st, i, now)][:POINTS_MAX]
        limit = engine.big_backlog(st, now, due=1 << 30)["limit"]      # (asked with a count past any line: its line)
        room = max(0, int(limit) - len(engine._due_cards(st, enrolled, now)))
        for iid in want[:room]:
            st["cards"][iid]["due"] = now          # only the date: s, d, reps, lapses, last stay as they are
        moved = min(len(want), room)
        if moved:
            state.save()
        return {"ok": True, "moved": moved, "kept": len(want) - moved, "held": False}


def set_off(patch: dict) -> dict:
    with state.LOCK:
        rec = _rec(state.get())
        off = set(rec["off"])
        for k in SWITCHES:
            if isinstance(patch.get(k), bool):
                (off.discard if patch[k] else off.add)(k)
        rec["off"] = [s for s in SWITCHES if s in off]
        state.save()
        return {"ok": True, "on": {s: s not in rec["off"] for s in SWITCHES}}


def view() -> dict:
    """For the overview: the two switches, and per course how many contrast sets are ready (contrast.py)."""
    from . import contrast
    now = time.time()
    with state.LOCK:
        st = state.get()
        on = {s: s not in _rec(st)["off"] for s in SWITCHES}
        return {"on": on, "contrast": contrast.ready_counts(st, now) if on["contrast"] else {}}


# ---------------------------------------------------------------------------
# routes (behind the app's token guard)
# ---------------------------------------------------------------------------
api = APIRouter()


class MarkIn(BaseModel):
    course: str
    unit: str
    shown: list[str] = []
    had: list[str] = []


class ForwardIn(BaseModel):
    course: str
    unit: str
    items: list[str] = []


class SwitchIn(BaseModel):
    recall: bool | None = None
    contrast: bool | None = None


def _ids(v: list[str]) -> list[str]:
    return [str(x)[:96] for x in v[:200]]


@api.get("/api/recall/unit")
def recall_unit(course: str = Query(max_length=64), unit: str = Query(max_length=96)):
    return status(course, unit)


@api.get("/api/recall/points")
def recall_points(course: str = Query(max_length=64), unit: str = Query(max_length=96)):
    return points(course, unit)


@api.post("/api/recall/mark")
def recall_mark(body: MarkIn):
    return mark(body.course[:64], body.unit[:96], _ids(body.shown), _ids(body.had))


@api.post("/api/recall/forward")
def recall_forward(body: ForwardIn):
    return forward(body.course[:64], body.unit[:96], _ids(body.items))


@api.put("/api/recall/switches")
def recall_switches(body: SwitchIn):
    return set_off(body.model_dump())
