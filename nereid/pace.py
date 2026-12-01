"""A pace per course: new items a day, an exam date, and the final week before it.

Three things the learner may set per course, each optional (``state["pace"]``: course key -> entry):

* ``per_day``: new items a day for this course. Absent, the course takes the one number in Settings
  (``settings.new_per_day``), so a save that never sets it studies exactly as before. A language track is one
  course (its key is the track id); its add-ons are not courses here and keep their own existing limits.
* ``exam``: the date of the real exam (YYYY-MM-DD), certificate courses only. The course then says, in plain
  numbers, how many days are left, how many items are not met yet, how many new a day meet them all two weeks
  before the date (``MARGIN_DAYS``), and whether the present pace gets there, and when.
* ``final``: the final week, chosen by the learner in the last ``FINAL_DAYS`` days before the date (offered,
  never forced): no new items for that course, only reviews and practice of its weakest exam domains; on the
  last day before the exam and on the exam day, at most ``LIGHT_REVIEWS`` of its reviews are asked in the whole day
  (``light``, applied where the due cards are listed, ``engine._due_cards``); Home and the Library count only those
  (``light_left`` in ``engine.course_stats``), and Home says why (``light_view``).

The page decides none of this: ``per_day`` is read by ``engine._quota`` (the day's allowance) and by
``engine._more_to_meet``; ``light`` by ``engine._due_cards``. This file keeps the record, the sanitiser the state
runs on load, the view, and the weak-domain practice session.
"""
from __future__ import annotations

import datetime as _dt
import math
import random
import re
import time

from . import clock, fsrs, packs, state

MARGIN_DAYS = 14          # everything met this many days before the exam: the last two weeks are for review
FINAL_DAYS = 7            # the final week can be chosen from this many days before the exam
LIGHT_REVIEWS = 10        # the last day before the exam and the exam day: at most this many of the course's reviews a day
WEAK_DOMAINS = 2          # weak-domain practice draws on this many of the weakest domains
PER_DAY_MAX = 40          # as settings.new_per_day
CAP = 100                 # entries kept: a hand-edited file cannot grow the record without bound
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _date(v) -> _dt.date | None:
    if not isinstance(v, str) or not _DATE.match(v):
        return None
    try:
        return _dt.date.fromisoformat(v)
    except ValueError:
        return None


def sanitize(raw) -> dict:
    """The record from an untrusted blob: an entry keeps only what is well formed (a whole number 0-40, a real
    date, a true/false); an entry with nothing left is dropped. Unknown course keys are kept (a course file that
    is back after a restore finds its pace again); they are never shown or read for a course that is not there."""
    out: dict[str, dict] = {}
    for k, v in (raw.items() if isinstance(raw, dict) else []):
        if not isinstance(k, str) or not k or len(k) > 64 or not isinstance(v, dict):
            continue
        e: dict = {}
        n = v.get("per_day")
        if isinstance(n, int) and not isinstance(n, bool):
            e["per_day"] = max(0, min(PER_DAY_MAX, n))
        if _date(v.get("exam")):
            e["exam"] = v["exam"]
            if v.get("final") is True:
                e["final"] = True
        if e:
            out[k] = e
        if len(out) >= CAP:
            break
    return out


def _rec(st: dict) -> dict:
    rec = st.get("pace")
    if not isinstance(rec, dict):
        rec = st["pace"] = {}
    return rec


def days_left(st: dict, key: str, today: str) -> int | None:
    """Whole days from ``today`` to the course's exam (0 on the day itself, negative after it); None with no date."""
    e = _rec(st).get(key) or {}
    exam, now = _date(e.get("exam")), _date(today)
    return (exam - now).days if exam and now else None


def final_on(st: dict, key: str, today: str) -> bool:
    """The final week is on for this course: chosen, and the exam is today or within FINAL_DAYS."""
    left = days_left(st, key, today)
    return bool((_rec(st).get(key) or {}).get("final")) and left is not None and 0 <= left <= FINAL_DAYS


def per_day(st: dict, today: str, key: str) -> int:
    """New items a day for a course (its key: a track id, else a pack id): its own number, else the one in
    Settings; none in the final week."""
    if final_on(st, key, today):
        return 0
    e = _rec(st).get(key) or {}
    n = e.get("per_day")
    return int(n) if isinstance(n, int) else int(st["settings"]["new_per_day"])


def key_of(pack_id: str) -> str:
    """The pace key of a pack: a stage's track id, else the pack's own (an add-on keeps its own id, which never
    has an entry: its limits are its own)."""
    t, role = packs.track_of(pack_id)
    return t["id"] if t and role == "stage" else pack_id


def _lit(st: dict, today: str) -> set[str]:
    """The courses on a light day: the final week on, and the exam tomorrow or today."""
    return {k for k in _rec(st) if final_on(st, k, today) and (days_left(st, k, today) or 0) <= 1}


def _reviewed_today(st: dict, key: str, today: str) -> int:
    """The course's cards answered at a review today (in the final week no new card is met, so every card of the
    course last answered today was a review)."""
    from . import engine
    ids = {it["id"] for p in packs.load_all().values() if key_of(p["id"]) == key
           for u in p.get("units", []) for it in u["items"]}
    return sum(1 for iid, c in st["cards"].items() if iid in ids and c.get("reps") and engine.day_of(st, c["last"]) == today)


def light_left(st: dict, key: str, today: str) -> int | None:
    """On a light day, how many of the course's reviews may still be asked today (LIGHT_REVIEWS a DAY, whatever
    the number of sessions); None on any other day (and always with no exam plan)."""
    if key not in _lit(st, today):
        return None
    return max(0, LIGHT_REVIEWS - _reviewed_today(st, key, today))


def light(st: dict, due: list, today: str) -> list:
    """The due reviews that may be asked today: on the last day before an exam with the final week on (or on the
    day itself), at most LIGHT_REVIEWS of that course's in the whole day; the rest keep their dates and are not
    touched. With no course on a light day, ``due`` itself (the same list)."""
    lit = _lit(st, today)
    if not lit:
        return due
    room = {k: light_left(st, k, today) for k in lit}
    out, n = [], {}
    for it, card in due:
        k = key_of(it["pack"])
        if k in lit:
            n[k] = n.get(k, 0) + 1
            if n[k] > room[k]:
                continue
        out.append((it, card))
    return out


def light_view(st: dict, today: str) -> list[dict]:
    """What Home says on a light day: per course, its name, whether the exam is today, and the reviews left."""
    out = []
    for k in sorted(_lit(st, today)):
        pack = packs.get(k)
        if pack:
            out.append({"course": k, "name": (pack.get("exam") or {}).get("name") or str(pack["title"]).split(" — ")[0],
                        "today": days_left(st, k, today) == 0, "light": LIGHT_REVIEWS, "left": light_left(st, k, today)})
    return out


# ---------------------------------------------------------------------------
# the courses a learner may pace: a language track as one, and each other course but the add-ons
# ---------------------------------------------------------------------------
def _courses(st: dict) -> list[dict]:
    from . import engine
    enrolled = engine._enrolled(st)
    out, done = [], set()
    for cid in enrolled:
        t, role = packs.track_of(cid)
        if role == "addon":
            continue
        if role == "stage":
            if t["id"] in done:
                continue
            done.add(t["id"])
            out.append({"key": t["id"], "title": t["language"], "kind": "language", "packs": list(t["stages"])})
            continue
        p = packs.get(cid)
        if p:
            out.append({"key": cid, "title": str(p["title"]).split(" — ")[0], "kind": p["kind"], "packs": [cid]})
    return out


def _long(d: _dt.date) -> str:
    return f"{d.day} {d.strftime('%B')} {d.year}"


def plan(st: dict, c: dict, today: str) -> dict | None:
    """The numbers behind the one line a course with an exam date shows (None without a date)."""
    from . import engine
    e = _rec(st).get(c["key"]) or {}
    exam, now = _date(e.get("exam")), _date(today)
    if not exam or not now:
        return None
    left = (exam - now).days
    unmet = sum(engine._unseen(st, packs.get(p)) for p in c["packs"] if packs.get(p))
    by = exam - _dt.timedelta(days=MARGIN_DAYS)
    room = (by - now).days + 1      # days to meet the rest in, counting today and that day itself (as ``when`` does)
    need = math.ceil(unmet / room) if unmet and room > 0 else (0 if not unmet else None)
    rate = int(e["per_day"]) if isinstance(e.get("per_day"), int) else int(st["settings"]["new_per_day"])
    days = math.ceil(unmet / rate) if unmet and rate > 0 else (0 if not unmet else None)
    # the day the last item is met at this pace: today is the first of the ``days``
    when = now + _dt.timedelta(days=days - 1) if days else (now if days == 0 else None)
    return {"exam": e["exam"], "exam_long": _long(exam), "left": left, "unmet": unmet, "by": by.isoformat(),
            "by_long": _long(by), "need": need, "rate": rate, "arrives": when is not None and when <= by,
            "when": when.isoformat() if when else None, "when_long": _long(when) if when else None,
            "final_offer": 0 <= left <= FINAL_DAYS, "final": bool(e.get("final")) and 0 <= left <= FINAL_DAYS,
            "last_day": 0 <= left <= 1, "past": left < 0}


def _line(p: dict, name: str = "") -> str:
    """The one calm line: no countdown, no warning; numbers and a date."""
    if p.get("held"):
        return "The date on this device looks wrong, so the days to your exam are not counted. Home says what to check."
    if p["past"]:
        return f"Your exam date, {p['exam_long']}, has passed. Set the next one, or clear it."
    head = f"{name}exam on {p['exam_long']}: " if name else f"Exam on {p['exam_long']}: "
    days = "today" if p["left"] == 0 else f"{p['left']} day{'' if p['left'] == 1 else 's'} left"
    if not p["unmet"]:
        return f"{head}{days}. Every item is met; what is left is review."
    items = f"{p['unmet']} item{'' if p['unmet'] == 1 else 's'} not met yet"
    if p["final"]:
        return f"{head}{days}. The final week is on: no new items, so the {items} wait until after the exam."
    if p["need"] is None:           # (two weeks before has passed: no pace can meet it, and none is promised)
        return f"{head}{days}. {items}; it is too close now to meet them all two weeks before."
    if p["need"] > PER_DAY_MAX:     # (more than a course can be set to: said as it is, never offered as a pace)
        target = (f"meeting them all by {p['by_long']}, two weeks before, would take {p['need']} new a day, "
                  f"more than the {PER_DAY_MAX} a day a course can be set to")
    else:
        target = f"{p['need']} new a day meets them all by {p['by_long']}, two weeks before"
    if p["rate"] <= 0:
        mine = "You have new items set to 0 a day for this course."
    elif p["arrives"]:
        mine = f"At your {p['rate']} a day, studying each day, you meet them all by {p['when_long']}."
    else:
        mine = f"At your {p['rate']} a day, studying each day, you would meet them all by {p['when_long']}."
    return f"{head}{days}. {items}; {target}. {mine}"


def view(now: float | None = None) -> dict:
    """Every course the learner may pace: its number of new items a day (its own or the one in Settings), and,
    for a certificate course, its exam date with the plan and its line."""
    from . import engine
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        today = engine.day_of(st, now)
        off = bool(clock.wrong(st, now))
        rows = []
        for c in _courses(st):
            e = _rec(st).get(c["key"]) or {}
            p = plan(st, c, today) if c["kind"] == "cert" else None
            if p and off:
                p["held"] = True        # the date reads wrong (clock.py): no days are counted from it
            rows.append({"key": c["key"], "title": c["title"], "kind": c["kind"],
                         # the number set (its own, else the one in Settings); in the final week none are given
                         "per_day": int(e["per_day"]) if isinstance(e.get("per_day"), int) else int(st["settings"]["new_per_day"]),
                         "own": isinstance(e.get("per_day"), int), "final": final_on(st, c["key"], today),
                         "exam_ok": c["kind"] == "cert", "plan": p, "line": _line(p) if p else ""})
        return {"ok": True, "global": int(st["settings"]["new_per_day"]), "today": today, "courses": rows,
                "margin": MARGIN_DAYS, "final_days": FINAL_DAYS, "light": LIGHT_REVIEWS}


def set_pace(key: str, patch: dict, now: float | None = None) -> dict:
    """Set what the learner changed for one course. ``per_day``: a whole number 0-40, or None to follow Settings
    again; ``exam``: a date, or "" to clear it (and the final week with it); ``final``: the final week on or off
    (only in the last FINAL_DAYS days before the date)."""
    from . import engine
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        c = next((x for x in _courses(st) if x["key"] == key), None)
        if not c:
            return {"ok": False, "error": "That course is not one you are studying."}
        rec = _rec(st)
        e = dict(rec.get(key) or {})
        today = engine.day_of(st, now)
        if "per_day" in patch:
            n = patch["per_day"]
            if n is None:
                e.pop("per_day", None)
            elif isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= PER_DAY_MAX:
                e["per_day"] = n
            else:
                return {"ok": False, "error": f"New items a day is a whole number from 0 to {PER_DAY_MAX}."}
        if "exam" in patch:
            if c["kind"] != "cert":
                return {"ok": False, "error": "An exam date is for a certificate course."}
            d = patch["exam"]
            if d in ("", None):
                e.pop("exam", None)
                e.pop("final", None)
            elif _date(d) and _date(d) >= _date(today) and (_date(d) - _date(today)).days <= 3 * 366:
                if d != e.get("exam"):
                    e.pop("final", None)       # a new date: the final week is chosen again when it comes
                e["exam"] = d
            else:
                return {"ok": False, "error": "Give the exam date as a day from today on, within three years."}
        if "final" in patch:
            left = days_left({"pace": {key: e}}, key, today)
            if patch["final"] is True:
                if left is None or not 0 <= left <= FINAL_DAYS:
                    return {"ok": False, "error": f"The final week can be chosen in the last {FINAL_DAYS} days before the exam."}
                e["final"] = True
            else:
                e.pop("final", None)
        if e:
            rec[key] = e
        else:
            rec.pop(key, None)
        state.save()
    return view(now)


# ---------------------------------------------------------------------------
# weak-domain practice (the final week's practice; any time for a certificate course)
# ---------------------------------------------------------------------------
def weak_domains(st: dict, pack: dict, now: float) -> list[str]:
    """The course's exam domains, weakest first: by the last three tests where they asked a domain at least three
    times, else by the average recall of the items met in it. Domains with nothing met are left out."""
    from . import engine
    recent = [t for t in st["tests"] if t["course"] == pack["id"]][-3:]
    tested: dict[str, list[int]] = {}
    for t in recent:
        for d in t.get("domains", []):
            a = tested.setdefault(d["id"], [0, 0])
            a[0] += d["right"]
            a[1] += d["total"]
    recall: dict[str, list[float]] = {}
    aside = engine._aside(st)
    for u in pack["units"]:
        for it in u["items"]:
            c = st["cards"].get(it["id"])
            if c and c.get("reps") and it["id"] not in aside and it["type"] != "listening":
                r = fsrs.retrievability(max(0.0, (now - c["last"]) / fsrs.DAY), c["s"])
                recall.setdefault(engine.item_domain(it, u), []).append(r)
    weights = {str(d["id"]): float(d["weight"]) for d in (pack.get("exam") or {}).get("domains", [])}

    def score(d: str) -> tuple:
        t = tested.get(d)
        by_test = t[0] / t[1] if t and t[1] >= 3 else 2.0
        return (by_test, sum(recall[d]) / len(recall[d]))
    return sorted((d for d in recall if weights.get(d, 1.0) > 0), key=score)


def weak_practice(course: str, now: float | None = None) -> dict:
    """Practice of the weakest known items of the course's weakest domains. Never scheduled (a practice session)."""
    from . import engine
    now = now or time.time()
    pack = packs.get(course) if isinstance(course, str) else None
    if not pack or pack.get("kind") != "cert":
        return {"ok": False, "exercises": [], "error": "Weak-domain practice is for a certificate course."}
    with state.LOCK:
        st = state.get()
        doms = weak_domains(st, pack, now)[:WEAK_DOMAINS]
        aside = engine._aside(st)
        known = []
        for u in pack["units"]:
            for it in u["items"]:
                c = st["cards"].get(it["id"])
                if (c and c.get("reps") and it["id"] not in aside and it["type"] != "listening"
                        and engine.item_domain(it, u) in doms):
                    known.append((fsrs.retrievability(max(0.0, (now - c["last"]) / fsrs.DAY), c["s"]), it, c))
        known.sort(key=lambda t: t[0])
        seed = int(now // 60)
        exs = []
        for _, it, c in known[:engine.PRACTICE_SIZE]:
            exs.append(engine.build_exercise(it, engine._mode_for(it, c, pack), pack, seed))
        random.Random(seed).shuffle(exs)
        for i, ex in enumerate(exs):
            ex["n"] = i
            ex["new"] = False
        sid = engine._open_session(st, [ex["item"] for ex in exs], True, now) if exs else ""
        state.save()
        titles = {str(d["id"]): d["title"] for d in pack["exam"]["domains"]}
        return {"ok": bool(exs), "exercises": exs, "notes": [], "practice": True, "courses": [course],
                "session": sid, "domains": [titles.get(d, d) for d in doms],
                "error": None if exs else "Nothing met in this course yet to practise."}
