"""Where you stand: the numbers on Progress that a learner who studies every day reads.

* **Review pass rate per course**, against the recall target in Settings: of the reviews answered (a scheduled
  answer to a card already met; a new card's first answer is not a review), how many were right. Over the last
  30 days and over everything recorded. The cards do not say which day an answer was given, so this needs its own
  small record, ``state["tally"]`` (``note``, called from ``engine.answer`` where a review is scheduled):
  ``{"since": day, "days": {day: {pack: [answered, right]}}, "all": {pack: [answered, right]}}``. The days are
  kept for ``KEEP_DAYS``; ``all`` keeps adding up. It starts the day this version first ran: before then there is
  no record of reviews per course, and the page says from when it counts.
* **Time studied**, per day and per week: ``state["days"][day]["secs"]``, which the page sends when a session is
  finished (a session left open is not counted). Nothing new is recorded for it.
* **Right in three or more sessions** (successive relearning: a fact recalled right in three separate sessions is
  the measure of "learned" the research supports): the cards already keep their right first answers (``ok``; a
  card saved before that kept counts its answers less its lapses, ``engine._rung``), and only the first answer of a
  card in a session is scheduled, so each of them is in a session of its own. Nothing new is recorded. A card
  marked known by a placement test counts that test as one of the three; one still waiting for its first check
  after it is not counted.
* **A certificate's standing per exam domain**, from every answer: the cards' answers (``reps``) and right first
  answers in study, and every finished test's domain tally (``state["tests"]``). Weakest first.
* **Cards set aside** (aside.py).

Nothing here changes a card or the schedule.
"""
from __future__ import annotations

import time
from datetime import date, timedelta

from fastapi import APIRouter

from . import engine, packs, state

LEARNED = 3            # right in this many separate sessions: learned
KEEP_DAYS = 400        # days of the review tally kept (the page reads 30)
MAX_COURSES = 60       # courses in one day's record, and in the running total
RECENT = 30            # "the last 30 days"
WEEKS = 8              # weeks of study time shown
COUNT_MAX = 10_000_000


def blank() -> dict:
    return {"since": "", "days": {}, "all": {}}


def _pair(v) -> list[int] | None:
    if not isinstance(v, list) or len(v) != 2:
        return None
    n, r = (state._int(x, 0, 0, COUNT_MAX) for x in v)
    return [n, min(n, r)]


def _per_course(raw) -> dict:
    out: dict[str, list[int]] = {}
    for k, v in (raw.items() if isinstance(raw, dict) else []):
        p = _pair(v)
        if isinstance(k, str) and k and p is not None and len(out) < MAX_COURSES:
            out[k[:64]] = p
    return out


def _is_day(k) -> bool:
    try:
        return isinstance(k, str) and date.fromisoformat(k).isoformat() == k        # (YYYY-MM-DD only, not 2026-W01-1)
    except ValueError:
        return False


def sanitize(raw) -> dict:
    """The record from an untrusted blob: days that are dates, counts that are whole and not negative (right never
    more than answered), the newest ``KEEP_DAYS`` days. Anything else is dropped; a save without it gets a blank one."""
    out = blank()
    if not isinstance(raw, dict):
        return out
    out["since"] = raw["since"] if _is_day(raw.get("since")) else ""
    days = {k: _per_course(v) for k, v in (raw.get("days").items() if isinstance(raw.get("days"), dict) else []) if _is_day(k)}
    out["days"] = {k: days[k] for k in sorted(days)[-KEEP_DAYS:] if days[k]}
    out["all"] = _per_course(raw.get("all"))
    return out


def _sound(t) -> bool:
    return isinstance(t, dict) and isinstance(t.get("days"), dict) and isinstance(t.get("all"), dict)


def _record(st: dict) -> dict:
    """The record to write to (made when the state has none)."""
    t = st.get("tally")
    if not _sound(t):
        t = st["tally"] = blank()
    return t


def note(st: dict, pack_id: str, day: str, right: bool) -> None:
    """One review answered (engine.answer, where it is scheduled): counted for its course and its day."""
    t = _record(st)
    t["since"] = t.get("since") or day
    per = t["days"].setdefault(day, {})
    for box in (per, t["all"]):
        if pack_id not in box and len(box) >= MAX_COURSES:
            continue
        p = box.setdefault(pack_id, [0, 0])
        p[0] = min(COUNT_MAX, p[0] + 1)
        p[1] = min(p[0], p[1] + (1 if right else 0))
    if len(t["days"]) > KEEP_DAYS:
        for old in sorted(t["days"])[:len(t["days"]) - KEEP_DAYS]:
            t["days"].pop(old, None)


def unnote(st: dict, pack_id: str, day: str, right: bool) -> None:
    """Take one review back (an answer undone): the exact reverse of ``note`` with the same arguments. A course or a
    day left at nothing is dropped, so the record is as it was before that answer; ``since`` stays."""
    t = st.get("tally")
    if not _sound(t):
        return
    per = t["days"].get(day)
    for box in (per, t["all"]):
        p = box.get(pack_id) if isinstance(box, dict) else None
        if not isinstance(p, list) or len(p) != 2 or p[0] < 1:
            continue
        p[0] -= 1
        if right and p[1] > 0:
            p[1] -= 1
        p[1] = min(p[0], p[1])
        if p == [0, 0]:
            box.pop(pack_id, None)
    if isinstance(per, dict) and not per:
        t["days"].pop(day, None)


# ---------------------------------------------------------------------------
# the view
# ---------------------------------------------------------------------------
def _groups(st: dict) -> list[dict]:
    """The courses as the Courses panel above them shows them (main.js studyLines): a language's levels are one (its
    number is the levels only), each add-on taken is its own line, a certificate is one. So the two panels give a
    language the same number of cards learned, and the same count set aside, as Home and the Library."""
    out, seen = [], set()
    for pid in engine._enrolled(st):
        t, role = packs.track_of(pid)
        if t and role == "addon":
            out.append({"id": pid, "title": f"{t['language']} · {str(packs.get(pid)['title']).split(' — ')[-1]}",
                        "kind": "language", "packs": [pid], "lang": t.get("lang", "")})
        elif t:
            if t["id"] in seen:
                continue
            seen.add(t["id"])
            mine = [p for p in t["stages"] if p in st["settings"]["courses"] and packs.get(p)]
            out.append({"id": t["id"], "title": t["language"], "kind": "language", "packs": mine, "lang": t.get("lang", "")})
        else:
            p = packs.get(pid)
            out.append({"id": pid, "title": str(p.get("title", pid)), "kind": p.get("kind", ""), "packs": [pid],
                        "lang": str(p.get("lang", ""))})
    return out


def _learned_counts(st: dict, items: list[dict], aside: dict) -> dict:
    total = met = learned = 0
    for it in items:
        if it["id"] in aside:
            continue
        total += 1
        c = st["cards"].get(it["id"])
        if c and c.get("reps"):
            met += 1
            if not c.get("placed") and engine._rung(c) >= LEARNED:
                learned += 1
    return {"total": total, "met": met, "learned": learned}


def _domains(st: dict, pack: dict, aside: dict) -> list[dict]:
    """A certificate's exam domains (weight above 0), each with its items met and every answer to them: in study
    (the cards) and in tests. Weakest first: the lowest share right, the domains with no answers last."""
    doms = {str(d["id"]): {"id": str(d["id"]), "title": str(d.get("title", d["id"])), "weight": d.get("weight", 0),
                           "items": 0, "met": 0, "n": 0, "right": 0, "test_n": 0, "test_right": 0, "units": []}
            for d in (pack.get("exam") or {}).get("domains", []) if d.get("weight", 0)}
    if not doms:
        return []
    for u in pack["units"]:
        where = {}
        for it in u["items"]:
            d = doms.get(engine.item_domain(it, u))
            if d is None or it["id"] in aside:
                continue
            d["items"] += 1
            c = st["cards"].get(it["id"])
            w = where.setdefault(d["id"], [0, 0])       # this unit's cards in the domain: [items, right in 3 sessions]
            w[0] += 1
            if c and c.get("reps"):
                d["met"] += 1
                if not c.get("placed"):                  # (a placement mark is not an answer given in study)
                    d["n"] += int(c["reps"])
                    d["right"] += engine._rung(c)
                    w[1] += 1 if engine._rung(c) >= LEARNED else 0
        for did, (n, ok) in where.items():
            doms[did]["units"].append({"id": u["id"], "title": u["title"], "items": n, "learned": ok})
    for t in st.get("tests", []):
        if t.get("course") != pack["id"]:
            continue
        for td in t.get("domains", []):
            d = doms.get(str(td.get("id")))
            if d is not None:
                d["test_n"] += int(td.get("total", 0))
                d["test_right"] += min(int(td.get("right", 0)), int(td.get("total", 0)))
    out = []
    for d in doms.values():
        # the unit to open for it: the one with the smallest share learned (the first such in course order)
        weak = min(d["units"], key=lambda u: u["learned"] / max(1, u["items"]), default=None)
        d["unit"] = {"id": weak["id"], "title": weak["title"]} if weak else None
        d.pop("units")
        out.append(d)
    rate = lambda d: (d["right"] + d["test_right"]) / (d["n"] + d["test_n"]) if d["n"] + d["test_n"] else 2.0   # noqa: E731
    return sorted(out, key=lambda d: (rate(d), -d["weight"]))


def _time(st: dict, now: float) -> dict:
    """Minutes studied on each of the last 14 days, and in each of the last ``WEEKS`` weeks (Monday first)."""
    today = date.fromisoformat(engine.day_of(st, now))
    mins = lambda d: round(int((st["days"].get(d.isoformat()) or {}).get("secs", 0)) / 60)   # noqa: E731
    days = [{"day": (today - timedelta(days=i)).isoformat(), "min": mins(today - timedelta(days=i))} for i in range(13, -1, -1)]
    monday = today - timedelta(days=today.weekday())
    weeks = []
    for w in range(WEEKS - 1, -1, -1):
        start = monday - timedelta(weeks=w)
        span = [start + timedelta(days=i) for i in range(7) if start + timedelta(days=i) <= today]
        weeks.append({"start": start.isoformat(), "min": sum(mins(d) for d in span),
                      "days": sum(1 for d in span if (st["days"].get(d.isoformat()) or {}).get("secs", 0) > 0)})
    return {"days": days, "weeks": weeks}


def view(now: float | None = None) -> dict:
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        t = st.get("tally") if _sound(st.get("tally")) else blank()     # (read only: opening Progress writes nothing)
        aside = engine._aside(st)
        index = packs.item_index()
        today = date.fromisoformat(engine.day_of(st, now))
        recent = {(today - timedelta(days=i)).isoformat() for i in range(RECENT)}
        courses = []
        for g in _groups(st):
            d30, every = [0, 0], [0, 0]
            for day, per in t["days"].items():
                if day in recent:
                    for p in g["packs"]:
                        d30 = [a + b for a, b in zip(d30, per.get(p, [0, 0]))]
            for p in g["packs"]:
                every = [a + b for a, b in zip(every, t["all"].get(p, [0, 0]))]
            items, units = [], []
            for pid in g["packs"]:
                pack = packs.get(pid)
                level = pack.get("level") or ""
                for u in pack["units"]:
                    items += u["items"]
                    units.append({"course": pid, "id": u["id"], "title": u["title"], "level": level,
                                  **_learned_counts(st, u["items"], aside)})
            c = {"id": g["id"], "title": g["title"], "kind": g["kind"], "lang": g["lang"], "packs": g["packs"],
                 "d30": d30, "all": every, **_learned_counts(st, items, aside),
                 "units": [u for u in units if u["total"]],
                 "aside": sum(1 for it in items if it["id"] in aside),
                 # practice of the weakest cards (engine.build_practice) needs a card met in what it draws on (a
                 # language: its levels, not its add-ons); it is the session there is
                 "practice": any((st["cards"].get(it["id"]) or {}).get("reps") and it["id"] not in aside and it["type"] != "listening"
                                 for pid in engine._course_ids(st, g["id"]) for u in packs.get(pid)["units"]
                                 for it in u["items"])}
            if g["kind"] == "cert":
                c["domains"] = _domains(st, packs.get(g["packs"][0]), aside)
            courses.append(c)
        return {"ok": True, "retention": float(st["settings"]["retention"]), "since": t.get("since", ""),
                "today": today.isoformat(), "courses": courses, "time": _time(st, now),
                "aside": sum(1 for iid in aside if iid in index)}


api = APIRouter()


@api.get("/api/standing")
def standing_route():
    """Progress: pass rate per course against the recall target, time per day and week, cards right in three or
    more sessions per unit, a certificate's standing per exam domain, cards set aside."""
    return view()
