"""Contrast sets: a few items that are easy to mix up, asked back to back and then shown side by side.

The evidence (Brunmair and Richter 2019): mixing items helps when the categories resemble each other
(g = 0.42, more for similar categories) and hurts for plain word lists (g = -0.39). So only things that are
genuinely confusable are put together, by hand, in ``packs/contrast/<course>.yaml``; vocabulary is never shuffled.

A file::

    course: security-plus          # a certificate's pack id, or a language's track id
    sets:
      - id: sp-cs-control-functions
        title: "Preventive, detective, corrective"
        apart: "What it does about the event: stops it, notices it, or repairs after it."
        items: [sp-1c-preventive-control, sp-1c-detective-control, sp-1c-corrective-control]

A set has 2 to ``MAX`` members of one course (or one track), all asked in one form (``FORMS``), a short title
and one line saying what tells them apart. ``problems()`` checks every file (``python -m nereid.packs`` runs it):
every id exists, belongs to the course, the members' answers never accept one another, and each question has
at least two different options. A set only refers to item ids; it never changes an item.

**Practice only** (``session``): a practice session (``engine._open_session(..., practice=True)``), as every
other practice kind: nothing is scheduled, no card is made or moved, a miss is not logged as a mistake (a
contrast question is meant to be hard: logging it would fill the mistakes list with the set's own design), and
a right answer puts a waiting mistake right one step, as any practice answer does. Only members the learner
has met are asked, never a card set aside and never one due today and not yet reviewed (``games._eligible``):
seeing it here first would make its review look stronger than the memory is. Each question's wrong options
are the OTHER members asked; after a set's questions comes one card with the set side by side and its line.

Scheduled sessions are left exactly as they are: which cards a session issues and their order do not change
(mixing inside scheduled review would touch every session for a year on thin evidence for this app).

What it reads, never writes: ``state["games"]["confusions"]`` (the learner's own mix-ups, from ``games.note_miss``)
puts the sets that hold one first.
"""
from __future__ import annotations

import random
import re
import threading
import time

import yaml
from fastapi import APIRouter, Query
from pydantic import BaseModel

from . import engine, fsrs, packs, state

MIN, MAX = 2, 5                  # members of a set
TITLE_MAX = 80
APART_MAX = 240
RUN_SETS = 3                     # sets in one practice run of a course
_SET_ID = re.compile(r"^[a-z0-9][a-z0-9\-]{2,63}$")
# the one form the members of a set are asked in, by item type: the options are then the other members' answers
FORMS = {"concept": "choose_term", "vocab": "choose_l2", "phrase": "choose_l2", "cloze": "cloze_choose", "glyph": "glyph_pick"}
_lock = threading.Lock()
_cache: tuple | None = None      # (key, sets by id, problems)


def _dir():
    return packs.PACK_DIR / "contrast"


def _truth(it: dict) -> str:
    return str(engine._truth(it, FORMS[it["type"]]))


def _prompt(it: dict) -> str:
    """What a member's question shows: two members must never ask the same thing."""
    t = it["type"]
    if t == "concept":
        return it["def"]
    if t == "cloze":
        return it["text"]
    if t == "glyph":
        return f"{it['rom']} {it.get('l1', '')}"
    return it["l1"]


def _course_of(it: dict) -> str:
    """A certificate's pack id, or a language's track id."""
    track, _ = packs.track_of(it["pack"])
    return track["id"] if track else it["pack"]


def _options(it: dict, members: list[dict]) -> list[str]:
    """This member's answer and the other members' answers, as its question shows them (one each)."""
    every = [it, *(m for m in members if m is not it)]
    if it["type"] == "cloze":
        return list(dict.fromkeys(engine._cloze_case(it, m["answer"]) for m in every))
    return list(dict.fromkeys(_truth(m) for m in every))


def _wrong_ok(it: dict, other: dict) -> bool:
    """Is ``other``'s answer, offered as an option on ``it``'s question, really wrong?"""
    want = engine._norm(_truth(it))
    if engine._norm(_truth(other)) == want:
        return it["type"] == "cloze"       # two sentences with one answer: the option is shown once
    if it["type"] == "concept":
        return True
    given = engine._cloze_case(it, other["answer"]) if it["type"] == "cloze" else _truth(other)
    return not engine.check(it, FORMS[it["type"]], given)["correct"] and \
        engine._norm(given) not in {engine._norm(a) for a in engine._accepted(it)}


def _read_all() -> tuple[dict[str, dict], list[str]]:
    sets: dict[str, dict] = {}
    errs: list[str] = []
    d = _dir()
    if not d.is_dir():
        return sets, errs
    index = packs.item_index()
    courses = {pid for pid, p in packs.load_all().items() if p.get("kind") == "cert" and not pid.startswith(packs.PERSONAL_PREFIX)}
    courses |= set(packs.tracks())
    for path in sorted(d.glob("*.yaml")):
        where = f"contrast/{path.name}"
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            errs.append(f"{where}: YAML error: {e}")
            continue
        if not isinstance(raw, dict) or not isinstance(raw.get("sets"), list):
            errs.append(f"{where}: needs `course` and a list of `sets`")
            continue
        course = raw.get("course")
        if course not in courses:
            errs.append(f"{where}: course {course!r} is not a certificate course or a language track")
            continue
        for n, s in enumerate(raw["sets"]):
            at = f"{where} set {n + 1}"
            if not isinstance(s, dict):
                errs.append(f"{at}: not a mapping")
                continue
            sid, title, apart, ids = s.get("id"), s.get("title"), s.get("apart"), s.get("items")
            bad = []
            if not isinstance(sid, str) or not _SET_ID.match(sid):
                bad.append("id must be lower-case letters, digits and dashes")
            elif sid in sets:
                bad.append(f"id {sid!r} is used twice")
            if not isinstance(title, str) or not 0 < len(title.strip()) <= TITLE_MAX:
                bad.append(f"title must be 1 to {TITLE_MAX} characters")
            if not isinstance(apart, str) or not 0 < len(apart.strip()) <= APART_MAX or "\n" in apart.strip():
                bad.append(f"apart must be one line of 1 to {APART_MAX} characters")
            if not isinstance(ids, list) or not MIN <= len(ids) <= MAX or len(set(map(str, ids))) != len(ids):
                bad.append(f"items must be {MIN} to {MAX} different item ids")
                ids = []
            members = []
            for iid in ids:
                it = index.get(iid) if isinstance(iid, str) else None
                if not it:
                    bad.append(f"no item {iid!r}")
                elif it["type"] not in FORMS:
                    bad.append(f"{iid}: a {it['type']} item cannot be asked in a set (only {', '.join(FORMS)})")
                elif _course_of(it) != course:
                    bad.append(f"{iid}: belongs to {_course_of(it)}, not {course}")
                else:
                    members.append(it)
            if not bad and members:
                if len({FORMS[m["type"]] for m in members}) > 1:
                    bad.append("members must be asked in one form (concepts, words and phrases, gapped sentences or characters)")
                elif len({engine._norm(_prompt(m)) for m in members}) < len(members):
                    bad.append("two members ask the same thing")
                else:
                    for m in members:
                        if len(_options(m, members)) < 2:
                            bad.append(f"{m['id']}: its question would have one option")
                        for o in members:
                            if o is not m and not _wrong_ok(m, o):
                                bad.append(f"{m['id']}: {o['id']}'s answer is also accepted for it")
            if bad:
                errs += [f"{at} ({sid}): {b}" for b in bad]
                continue
            sets[sid] = {"id": sid, "course": course, "title": title.strip(), "apart": apart.strip(), "items": list(ids)}
    return sets, errs


def _load() -> tuple[dict[str, dict], list[str]]:
    global _cache
    key = (id(packs.item_index()), str(_dir()))
    with _lock:
        if _cache is None or _cache[0] != key:
            _cache = (key, *_read_all())
        return _cache[1], _cache[2]


def sets() -> dict[str, dict]:
    return _load()[0]


def problems() -> list[str]:
    """Every problem in the contrast files (empty = all valid); ``python -m nereid.packs`` prints them."""
    return _load()[1]


def course_key(course: str) -> str:
    """A pack id or a track id -> the key sets are filed under (a language stage or add-on: its track)."""
    track, _ = packs.track_of(course)
    return track["id"] if track else course


def of_course(course: str) -> list[dict]:
    key = course_key(course)
    return [s for s in sets().values() if s["course"] == key]


# ---------------------------------------------------------------------------
# what the learner may be asked
# ---------------------------------------------------------------------------
def _eligible(st: dict, iid: str, now: float) -> bool:
    """Met, not set aside, and not waiting for today's review (as the games: ``games._eligible``)."""
    from . import games
    return iid not in engine._aside(st) and games._eligible(st, st["cards"].get(iid), now)


def _ready(st: dict, s: dict, now: float) -> list[str]:
    return [i for i in s["items"] if _eligible(st, i, now)]


def _mixed(st: dict) -> set[str]:
    """Items the learner has answered in place of one another (games.py keeps the pairs; read only)."""
    conf = (st.get("games") or {}).get("confusions") or {}
    out: set[str] = set()
    for a, row in conf.items() if isinstance(conf, dict) else []:
        if isinstance(row, dict):
            out |= {a, *row}
    return out


def _recall(st: dict, iid: str, now: float) -> float:
    c = st["cards"][iid]
    return fsrs.retrievability(max(0.0, (now - c["last"]) / fsrs.DAY), c["s"])


def ready_counts(st: dict, now: float) -> dict[str, int]:
    """Per course key: how many of its sets can be practised now (two members or more ready)."""
    out: dict[str, int] = {}
    for s in sets().values():
        if len(_ready(st, s, now)) >= MIN:
            out[s["course"]] = out.get(s["course"], 0) + 1
    return out


def _label(it: dict) -> str:
    t = it["type"]
    if t == "concept":
        return it["term"]
    if t == "cloze":
        return engine.fill_cloze(it)
    return it.get("l2_k") or it["l2"]


def _side(it: dict) -> dict:
    """One member as the side-by-side card shows it."""
    t = it["type"]
    if t == "concept":
        return {"a": it["term"], "b": it["def"]}
    if t == "cloze":
        return {"a": engine.fill_cloze(it), "b": it.get("l1", ""), "key": it["answer"]}
    out = {"a": it.get("l2_k") or it["l2"], "b": it.get("l1", ""), "rom": it.get("rom", "")}
    if it.get("l2_k"):
        out["kana"] = it["l2"]
    return out


def unit_lines(course: str, unit_id: str) -> dict:
    """For a unit's page: each member of a set in this unit, with the set(s) it belongs to and the others in them."""
    index = packs.item_index()
    pack = packs.get(course)
    unit = next((u for u in (pack or {}).get("units", []) if u["id"] == unit_id), None)
    if not unit:
        return {"ok": False, "error": "unknown unit"}
    here = {it["id"] for it in unit["items"]}
    out: dict[str, list[dict]] = {}
    for s in of_course(course):
        for iid in s["items"]:
            if iid in here:
                out.setdefault(iid, []).append({"set": s["id"], "title": s["title"],
                                                "with": [_label(index[o]) for o in s["items"] if o != iid]})
    return {"ok": True, "course": course_key(course), "items": out}


def _exercises(st: dict, s: dict, ids: list[str], seed: int) -> list[dict]:
    index = packs.item_index()
    members = [index[i] for i in ids]
    rng = random.Random(f"{s['id']}:{seed}")
    exs = []
    for it in members:
        pack = packs.get(it["pack"])
        ex = engine.build_exercise(it, FORMS[it["type"]], pack, seed)
        opts = _options(it, members)
        rng.shuffle(opts)
        ex["choices"] = opts                      # the wrong options are the other members of the set, nothing else
        ex.pop("choices_k", None)
        kanji = {m["l2"]: m["l2_k"] for m in members if m.get("l2_k") and m["l2"] in opts}
        if kanji and it["type"] in ("vocab", "phrase"):
            ex["choices_k"] = kanji
        ex["contrast"] = s["id"]
        exs.append(ex)
    rng.shuffle(exs)
    first = members[0]
    pack = packs.get(first["pack"])
    shown = {"type": "contrast", "title": s["title"], "apart": s["apart"], "members": [_side(m) for m in members],
             "more": len(s["items"]) - len(members)}
    exs.append({"item": f"contrast:{s['id']}", "course": pack["id"], "mode": "intro", "type": "contrast",
                "unit": "", "lang": pack.get("lang", ""), "card": shown})
    return exs


def session(course: str, set_id: str = "", now: float | None = None) -> dict:
    """A practice run: one set (``set_id``), or the course's ``RUN_SETS`` sets most worth it now (one with an item
    you have mixed up first, then the ones you hold least firmly). Never scheduled."""
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        if set_id:
            s = sets().get(set_id)
            pool = [s] if s and (not course or s["course"] == course_key(course)) else []
        else:
            pool = of_course(course) if course else []
        if not pool:
            return {"ok": False, "exercises": [], "practice": True, "kind": "contrast", "error": "There is no such contrast set."}
        mixed = _mixed(st)
        ready = [(s, _ready(st, s, now)) for s in pool]
        ready = [(s, ids) for s, ids in ready if len(ids) >= MIN]
        if not ready:
            return {"ok": False, "exercises": [], "practice": True, "kind": "contrast",
                    "error": "Meet at least two of its items first (an item due today counts once it has been reviewed)."
                    if set_id else "No set is ready yet: a set opens once you have met two of its items."}
        ready.sort(key=lambda t: (not (set(t[1]) & mixed), sum(_recall(st, i, now) for i in t[1]) / len(t[1]), t[0]["id"]))
        seed = int(now // 60)
        exs: list[dict] = []
        used: set[str] = set()
        picked = []
        for s, ids in ready:
            ids = [i for i in ids if i not in used]
            if len(ids) < MIN:
                continue
            used |= set(ids)
            picked.append(s["id"])
            exs += _exercises(st, s, ids, seed)
            if len(picked) >= (1 if set_id else RUN_SETS):
                break
        for i, ex in enumerate(exs):
            ex["n"] = i
            ex["new"] = False
        sid = engine._open_session(st, [ex["item"] for ex in exs if ex["mode"] != "intro"], True, now)
        st["sessions"][sid]["kind"] = "contrast"
        state.save()
        return {"ok": True, "exercises": exs, "notes": [], "practice": True, "kind": "contrast",
                "courses": [course_key(course)] if course else [], "session": sid, "sets": picked}


# ---------------------------------------------------------------------------
# routes (behind the app's token guard)
# ---------------------------------------------------------------------------
api = APIRouter()


class SessionIn(BaseModel):
    course: str = ""
    set: str = ""


@api.post("/api/contrast/session")
def contrast_session(body: SessionIn):
    return session(body.course[:64], body.set[:64])


@api.get("/api/contrast/unit")
def contrast_unit(course: str = Query(max_length=64), unit: str = Query(max_length=96)):
    from . import recall          # (the switch in Settings is kept with the recall record)
    if recall.is_off("contrast"):
        return {"ok": True, "items": {}, "off": True}
    return unit_lines(course, unit)
