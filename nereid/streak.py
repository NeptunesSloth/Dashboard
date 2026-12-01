"""The study streak: days in a row with a counted session, rest days, holiday mode.

The streak is a function of facts. Kept in ``state["streak"]``:

* ``days``: the days marked as studied (a counted session's days, or a day credited because nothing was
  scheduled), the last ``WINDOW`` days of them;
* ``away``: the holidays that have ended, ``[first day, day back]`` (the days from the first to the one before
  the day back are frozen); ``holiday`` / ``holiday_on`` / ``holiday_at``: the one going on now (its first day
  and the instant it was turned on: only an answer given after it ends it);
* ``base``: the run as it stood at the end of day ``day``, before the window: ``n``, ``grace``, ``best``, ``last``
  (its last study day) and ``missed`` (days missed since ``last``, not yet paid for). A save from before the facts
  were kept (or the old game's ``colony``) loads as this summary and goes on from it.

``_walk`` reads the facts in date order and applies the rules; ``n`` / ``best`` / ``grace`` / ``last_day`` are
its result, written back after every new fact for whoever reads the dict. Marking a day, on time or late,
turning a holiday on or off and crediting a day only add a fact, so a day marked late gives exactly what it
would have given in time. Nothing here touches cards or scheduling: the streak is a count, no more.
"""
from __future__ import annotations

import datetime as _dt

GRACE_MAX = 2
WEEK_GOAL = 5
WINDOW = 60          # days of facts kept; older ones are folded into ``base``
AWAY_KEEP = 40       # ended holidays kept (each is a pair of days)
AHEAD_MAX = 2        # days a last study day can be ahead of today's date (UTC+14 against UTC-12, a day and two hours)
_FAR = 10 ** 7       # an open holiday's end, as a day number


def _base0() -> dict:
    return {"day": "", "last": "", "n": 0, "grace": GRACE_MAX, "best": 0, "missed": 0}


def blank() -> dict:
    return {"n": 0, "best": 0, "last_day": "", "grace": GRACE_MAX, "holiday": False, "holiday_on": "",
            "holiday_at": 0.0, "base": _base0(), "days": [], "away": []}


def _day_ok(v) -> str:
    if not isinstance(v, str):
        return ""
    try:
        return _dt.date.fromisoformat(v[:10]).isoformat()
    except ValueError:
        return ""


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def _count(v, hi: int) -> int:
    return max(0, min(hi, int(v))) if _num(v) else 0


def sanitize(raw, legacy=None) -> dict:
    """A well-formed streak from an untrusted blob. ``legacy``: the ``colony`` block of a save made when the
    streak was kept with the old game; its streak fields are carried over when there is no ``streak`` block."""
    s = blank()
    if not isinstance(raw, dict) and isinstance(legacy, dict):
        raw = {"n": legacy.get("streak"), "best": legacy.get("best_streak"), "last_day": legacy.get("last_study_day"),
               "grace": legacy.get("grace"), "holiday": legacy.get("seclusion"), "holiday_on": legacy.get("secluded_on"),
               "week": legacy.get("week")}
    if not isinstance(raw, dict):
        return s
    s["holiday"] = raw.get("holiday") is True
    s["holiday_on"] = _day_ok(raw.get("holiday_on")) if s["holiday"] else ""
    at = raw.get("holiday_at")
    s["holiday_at"] = float(at) if s["holiday"] and _num(at) and at > 0 else 0.0
    b = raw.get("base")
    if isinstance(b, dict):
        base = {"day": _day_ok(b.get("day")), "last": _day_ok(b.get("last")), "n": _count(b.get("n"), 100000),
                "grace": _count(b.get("grace"), GRACE_MAX) if _num(b.get("grace")) else GRACE_MAX,
                "best": _count(b.get("best"), 100000), "missed": _count(b.get("missed"), 100000)}
        days = raw.get("days")
        away = raw.get("away")
    else:
        # a save from before the facts were kept: its run is the summary, and goes on from its last study day
        last = _day_ok(raw.get("last_day"))
        base = {"day": last, "last": last, "n": _count(raw.get("n"), 100000),
                "grace": _count(raw.get("grace"), GRACE_MAX) if raw.get("grace") is not None else GRACE_MAX,
                "best": _count(raw.get("best"), 100000), "missed": 0}
        wk = raw.get("week")
        days = wk.get("days") if isinstance(wk, dict) else None       # the week's marks, for the week as drawn
        away = None
    base["best"] = max(base["best"], base["n"])
    if base["last"] > base["day"]:
        base["day"] = base["last"]
    if not base["last"]:
        base["missed"] = 0
    s["base"] = base
    s["days"] = sorted({d for d in (_day_ok(x) for x in (days if isinstance(days, list) else [])[-4 * WINDOW:]) if d})[-2 * WINDOW:]
    spans = []
    for p in (away if isinstance(away, list) else [])[-AWAY_KEEP:]:
        if isinstance(p, list) and len(p) == 2:
            a, z = _day_ok(p[0]), _day_ok(p[1])
            if a and z and a < z:
                spans.append([a, z])
    s["away"] = spans
    _settle(s)
    return s


def get(st: dict) -> dict:
    s = st.get("streak")
    if not isinstance(s, dict) or "base" not in s:
        s = st["streak"] = sanitize(s)
    return s


def today(st: dict, now: float) -> str:
    off = int(st["settings"].get("tz_offset_min", 0)) * 60
    return _dt.datetime.fromtimestamp(now + off, _dt.timezone.utc).strftime("%Y-%m-%d")


def _date(day: str) -> _dt.date:
    return _dt.date.fromisoformat(day)


def _o(day: str) -> int:
    return _date(day).toordinal()


def _iso(o: int) -> str:
    return _dt.date.fromordinal(o).isoformat()


def _spans(s: dict) -> list[tuple[int, int]]:
    """The frozen days as merged [first, end) day numbers: the holidays that ended and the one going on."""
    raw = sorted([(_o(a), _o(z)) for a, z in s["away"]] + ([(_o(s["holiday_on"]), _FAR)] if s["holiday"] and s["holiday_on"] else []))
    out: list[list[int]] = []
    for a, z in raw:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], z)
        else:
            out.append([a, z])
    return [(a, z) for a, z in out]


def _frozen(spans, lo: int, hi: int) -> int:
    return sum(max(0, min(hi, z) - max(lo, a)) for a, z in spans)


def _walk(s: dict, until: int | None = None) -> dict:
    """The rules, day by day in date order, from ``base`` over the marked days (up to ``until`` when given): a
    missed day (neither marked nor frozen) is paid with the rest days at the next marked day, or the run begins
    again; every 7th day of a run earns one back, up to ``GRACE_MAX``. ``spent``: rest days spent in the window;
    ``step``: what the newest marked day did ("on", "held" or "broke", and the days missed before it)."""
    b = s["base"]
    n, grace, best, missed = b["n"], b["grace"], b["best"], b["missed"]
    last = _o(b["last"]) if b["last"] else None
    cursor = _o(b["day"]) + 1 if b["day"] else 0
    spans, spent, step = _spans(s), 0, ("", 0)
    for d in sorted(_o(x) for x in s["days"] if x > b["day"]):
        if until is not None and d > until:
            break
        if last is not None:
            missed += (d - cursor) - _frozen(spans, cursor, d)
        if missed and grace >= missed:
            grace -= missed
            spent += missed
            n += 1
            step = ("held", missed)
        elif missed:
            n = 1
            step = ("broke", missed)
        else:
            n += 1
            step = ("on", 0)
        best = max(best, n)
        if n % 7 == 0 and grace < GRACE_MAX:
            grace += 1
        last, missed, cursor = d, 0, d + 1
    if until is not None and last is not None and until + 1 > cursor:
        missed += (until + 1 - cursor) - _frozen(spans, cursor, until + 1)
        cursor = until + 1
    return {"n": n, "grace": grace, "best": best, "last": last, "missed": missed, "cursor": cursor,
            "spent": spent, "step": step, "spans": spans}


def _settle(s: dict) -> dict:
    w = _walk(s)
    s["n"], s["grace"], s["best"] = w["n"], w["grace"], w["best"]
    s["last_day"] = _iso(w["last"]) if w["last"] is not None else ""
    return w


def _trim(s: dict, present: str) -> None:
    """Facts older than ``WINDOW`` days are folded into ``base``: the run as it stood at the end of that day."""
    cut = _o(present) - WINDOW
    if cut <= 0:
        return
    if not any(_o(d) <= cut for d in s["days"]) and not any(_o(z) <= cut + 1 for _, z in s["away"]):
        return
    if not s["base"]["day"] or _o(s["base"]["day"]) < cut:
        w = _walk(s, until=cut)
        s["base"] = {"day": _iso(cut), "last": _iso(w["last"]) if w["last"] is not None else "", "n": w["n"],
                     "grace": w["grace"], "best": w["best"], "missed": w["missed"] if w["last"] is not None else 0}
    s["days"] = [d for d in s["days"] if _o(d) > cut]
    s["away"] = [p for p in s["away"] if _o(p[1]) > cut + 1]


def _restart(s: dict, day_before: str) -> None:
    """The streak goes on from the day after ``day_before``, as it stands: what was marked later is dropped."""
    w = _walk(s)
    s["base"] = {"day": day_before, "last": day_before, "n": w["n"], "grace": w["grace"], "best": w["best"], "missed": 0}
    s["days"] = [d for d in s["days"] if d <= day_before]
    s["away"] = [p for p in s["away"] if p[0] <= day_before]


def _nice(day: str) -> str:
    d = _date(day)
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"


def set_holiday(st: dict, on: bool, now: float) -> dict:
    """Holiday mode: the streak is frozen from the day it is turned on to the day before the learner is back."""
    s = get(st)
    day = today(st, now)
    if on and not s["holiday"]:
        s["holiday"], s["holiday_on"], s["holiday_at"] = True, day, float(now)
    elif not on and s["holiday"]:
        _end_holiday(s, day)
    _settle(s)
    return {"ok": True, "holiday": s["holiday"]}


def _end_holiday(s: dict, back: str) -> None:
    if s["holiday_on"] and s["holiday_on"] < back:
        s["away"] = (s["away"] + [[s["holiday_on"], back]])[-AWAY_KEEP:]
    s["holiday"], s["holiday_on"], s["holiday_at"] = False, "", 0.0


def mark_study_day(st: dict, at: float, now: float | None = None) -> list[dict]:
    """A counted session (or a day with nothing scheduled): the day of ``at`` (an answer's time; ``now``, the
    present, defaults to it) is marked. Returns messages to show, read from the streak before and after."""
    s = get(st)
    day = today(st, at)
    present = today(st, at if now is None else now)
    ended = False
    before = _walk(s)
    if s["holiday"] and at >= s.get("holiday_at", 0.0):
        # only an answer given after the holiday began ends it, and on the day it is counted (the day it was given,
        # or the day its session is closed when that is later): the days Home showed as holiday stay frozen
        _end_holiday(s, max(day, present))
        ended = True
    events = _add(s, day, present, before)
    if ended:
        broke = bool(events) and events[-1]["text"].startswith("Welcome back")
        events.insert(0, {"kind": "info", "text": "You studied, so your holiday is over." + ("" if broke else " Your streak was kept.")})
    return events


def count_day(st: dict, day: str, now: float) -> list[dict]:
    """A day whose session reached the count but can no longer be closed (the app was restarted): it is marked
    from its day record. A day inside the holiday going on is left to it (the answers' times are not kept)."""
    s = get(st)
    day = _day_ok(day)
    if not day or (s["holiday"] and s["holiday_on"] and day >= s["holiday_on"]):
        return []
    return _add(s, day, today(st, now), _walk(s))


def _add(s: dict, day: str, present: str, before: dict) -> list[dict]:
    """``day`` joins the facts; the messages compare the streak before (``before``) and after."""
    events = []
    if s["last_day"] > present and (_date(s["last_day"]) - _date(present)).days > AHEAD_MAX:
        # A study day later than today by more than any time zone can make it: it was marked under a date that
        # was wrong (nereid/clock.py says so on Home and holds the day; this is for one it let through, or one
        # the learner vouched for). Waiting for that day would leave every day until then uncounted, so the
        # streak goes on from today instead.
        _restart(s, _iso(_o(day) - 1))
        before = _walk(s)
    new = day not in s["days"] and day > s["base"]["day"]
    if day not in s["days"]:
        s["days"] = sorted(s["days"] + [day])
    _trim(s, present)
    after = _settle(s)
    if new and before["last"] is not None and _o(day) < before["last"]:
        back = min(after["grace"] - before["grace"], before["spent"] - after["spent"])
        if back > 0:
            events.append({"kind": "info", "text": f"You studied on {_nice(day)}, so the rest day{'s' if back > 1 else ''} "
                                                   f"spent for it {'are' if back > 1 else 'is'} given back."})
        if after["n"] > before["n"] + 1:
            events.append({"kind": "info", "text": f"You studied on {_nice(day)}, so your streak is {after['n']} days again."})
    elif new:
        kind, missed = after["step"]
        if kind == "held":
            events.append({"kind": "info", "text": f"{missed} rest day{'s' if missed > 1 else ''} covered your absence. The streak holds."})
        elif kind == "broke":
            events.append({"kind": "info", "text": "Welcome back. A new streak begins today."})
    return events


def credit_rest_day(st: dict, now: float) -> list[dict]:
    """Nothing was scheduled today: the day counts, so an empty schedule never breaks a streak."""
    s = get(st)
    if s["holiday"] or not s["last_day"] or s["last_day"] >= today(st, now):
        return []
    return mark_study_day(st, now)


def go_on_from_today(st: dict, now: float) -> None:
    """The learner said today's date is right while the streak's last day is later (clock.confirm): the streak
    goes on from today, as it stands; a holiday begun on a later day begins today."""
    s = get(st)
    day = today(st, now)
    if s["last_day"] > day:
        _restart(s, _iso(_o(day) - 1))
        if s["holiday_on"] > day:
            s["holiday_on"], s["holiday_at"] = day, min(s.get("holiday_at", 0.0), float(now))
        _settle(s)


def view(st: dict, now: float) -> dict:
    """The streak as the page shows it (every number cast here)."""
    s = get(st)
    day = today(st, now)
    w = _walk(s)
    last, t = s["last_day"], _o(day)
    missed = w["missed"] + max(0, (t - w["cursor"]) - _frozen(w["spans"], w["cursor"], t)) if last and t > w["cursor"] else w["missed"]
    lost = bool(last) and not s["holiday"] and missed > w["grace"]
    marked = set(s["days"])
    iso = _date(day).isocalendar()
    # the week as the page draws it: seven marks, Monday first (studied or not), and which of them is today
    monday = _date(day) - _dt.timedelta(days=iso[2] - 1)
    marks = [(monday + _dt.timedelta(days=i)).isoformat() in marked for i in range(7)]
    return {"streak": 0 if lost else int(w["n"]), "best": int(w["best"]), "studied_today": last == day or day in marked,
            "at_risk": bool(last) and not s["holiday"] and last < day and not lost and w["n"] > 0,
            "grace": int(w["grace"]), "holiday": bool(s["holiday"]),
            "week": {"days": sum(marks), "goal": WEEK_GOAL, "marks": marks, "today": int(iso[2] - 1)}}
