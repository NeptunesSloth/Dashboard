"""The study streak: days in a row with a counted session, rest days, holiday mode.

Kept in ``state["streak"]``:

* ``n`` / ``best``: the current and the longest run of study days;
* ``last_day``: the learner's last study day (YYYY-MM-DD, their own time zone);
* ``grace``: rest days in reserve (2 at most, one earned back every 7 days);
  a missed day spends one instead of ending the streak;
* ``holiday`` / ``holiday_on``: holiday mode freezes the streak until the
  learner comes back (studying ends it);
* ``week``: the study days of the current ISO week;
* ``holiday_at``: when holiday mode was turned on (only an answer given after it ends it);
* ``log``: the last ``LOG_KEEP`` changes to the run (a day marked, a holiday ended), each with the run as it was
  before it, so a day marked late (a session closed after a later day was marked) is put in its place and the run
  redone from there: the rest days and the length are what they would have been had it been marked in time.

Nothing here touches cards or scheduling: the streak is a count, no more.
"""
from __future__ import annotations

import datetime as _dt

GRACE_MAX = 2
WEEK_GOAL = 5
LOG_KEEP = 40        # changes kept to redo the run from a day marked late
AHEAD_MAX = 2       # days a last study day can be ahead of today's date (UTC+14 against UTC-12, a day and two hours)


def blank() -> dict:
    return {"n": 0, "best": 0, "last_day": "", "grace": GRACE_MAX, "holiday": False, "holiday_on": "",
            "holiday_at": 0.0, "week": {"id": "", "days": []}, "log": []}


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
    s["n"] = _count(raw.get("n"), 100000)
    s["best"] = max(s["n"], _count(raw.get("best"), 100000))
    s["last_day"] = _day_ok(raw.get("last_day"))
    s["grace"] = _count(raw.get("grace"), GRACE_MAX) if "grace" in raw and raw.get("grace") is not None else GRACE_MAX
    s["holiday"] = raw.get("holiday") is True
    s["holiday_on"] = _day_ok(raw.get("holiday_on")) if s["holiday"] else ""
    at = raw.get("holiday_at")
    s["holiday_at"] = float(at) if s["holiday"] and _num(at) and at > 0 else 0.0
    log = raw.get("log")
    for e in (log if isinstance(log, list) else [])[-LOG_KEEP:]:
        prev = e.get("prev") if isinstance(e, dict) else None
        if not (isinstance(prev, dict) and e.get("k") in ("d", "h") and _day_ok(e.get("day"))):
            continue
        row = {"k": e["k"], "day": _day_ok(e.get("day")),
               "prev": {"n": _count(prev.get("n"), 100000), "best": _count(prev.get("best"), 100000),
                        "grace": _count(prev.get("grace"), GRACE_MAX), "last_day": _day_ok(prev.get("last_day"))}}
        if e["k"] == "h":
            row["on"] = _day_ok(e.get("on"))
            if not row["on"]:
                continue
        s["log"].append(row)
    wk = raw.get("week")
    if isinstance(wk, dict) and isinstance(wk.get("id"), str) and isinstance(wk.get("days"), list):
        s["week"] = {"id": wk["id"][:10], "days": [d for d in (_day_ok(x) for x in wk["days"][:7]) if d]}
    return s


def get(st: dict) -> dict:
    s = st.get("streak")
    if not isinstance(s, dict) or "n" not in s:
        s = st["streak"] = blank()
    return s


def today(st: dict, now: float) -> str:
    off = int(st["settings"].get("tz_offset_min", 0)) * 60
    return _dt.datetime.fromtimestamp(now + off, _dt.timezone.utc).strftime("%Y-%m-%d")


def _date(day: str) -> _dt.date:
    return _dt.date.fromisoformat(day)


def _wid(day: str) -> str:
    iso = _date(day).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def set_holiday(st: dict, on: bool, now: float) -> dict:
    """Holiday mode: the streak is frozen. Coming back moves the last study day forward by the days away,
    so the holiday itself is never counted as missed."""
    s = get(st)
    day = today(st, now)
    if on and not s["holiday"]:
        s["holiday"], s["holiday_on"], s["holiday_at"] = True, day, float(now)
    elif not on and s["holiday"]:
        s["holiday"] = False
        if s["holiday_on"]:
            _log(s, {"k": "h", "on": s["holiday_on"], "day": day})
            _back(s, s["holiday_on"], day)
        s["holiday_on"], s["holiday_at"] = "", 0.0
    return {"ok": True, "holiday": s["holiday"]}


def _back(s: dict, on: str, day: str) -> None:
    """Back on ``day`` from a holiday begun on ``on``: the last study day moves forward by the days away."""
    if s["last_day"]:
        away = max(0, (_date(day) - _date(on)).days)
        latest = _date(day) - _dt.timedelta(days=1)
        if _date(s["last_day"]) < latest:
            s["last_day"] = min(_date(s["last_day"]) + _dt.timedelta(days=away), latest).isoformat()


def _log(s: dict, row: dict) -> None:
    row["prev"] = {k: s[k] for k in ("n", "best", "grace", "last_day")}
    s["log"] = (s.get("log") or [])[-(LOG_KEEP - 1):] + [row]


def _advance(s: dict, day: str) -> list[dict]:
    """``day``, later than the last study day, joins the run: a gap spends rest days, or a new run begins."""
    events = []
    missed = max(0, (_date(day) - _date(s["last_day"])).days - 1) if s["last_day"] else 0
    if missed and s["grace"] >= missed:
        s["grace"] -= missed
        s["n"] += 1
        events.append({"kind": "info", "text": f"{missed} rest day{'s' if missed > 1 else ''} covered your absence. The streak holds."})
    elif missed:
        s["n"] = 1
        events.append({"kind": "info", "text": "Welcome back. A new streak begins today."})
    else:
        s["n"] += 1
    s["best"] = max(s["best"], s["n"])
    s["last_day"] = day
    if s["n"] % 7 == 0 and s["grace"] < GRACE_MAX:
        s["grace"] += 1
    return events


def _late(s: dict, day: str) -> list[dict]:
    """A day earlier than the last study day, marked now (a session closed after a later day was marked): it is
    put in its place and the run redone from the first change after it, as if it had been marked in time."""
    log = s.get("log") or []
    i = next((k for k, e in enumerate(log) if e["day"] > day), None)
    if i is None or any(e["day"] <= day for e in log[i:]) or any(e["k"] == "d" and e["day"] == day for e in log):
        return []                     # already marked, or out of order: nothing to redo
    prev = log[i]["prev"]
    if prev["last_day"] and prev["last_day"] >= day:
        return []                     # earlier than the log reaches
    grace = s["grace"]
    redo = [{"k": "d", "day": day}] + [{k: v for k, v in e.items() if k != "prev"} for e in log[i:]]
    s.update(prev)
    s["log"] = log[:i]
    for e in redo:
        _log(s, e)
        if e["k"] == "d":
            _advance(s, e["day"])
        else:
            _back(s, e["on"], e["day"])
    back = s["grace"] - grace
    if back <= 0:
        return []
    return [{"kind": "info", "text": f"You studied on {day}, so the rest day{'s' if back > 1 else ''} spent for it "
                                     f"{'are' if back > 1 else 'is'} given back."}]


def mark_study_day(st: dict, at: float, now: float | None = None) -> list[dict]:
    """A counted session (or a day with nothing scheduled): the day of ``at`` (an answer's time; ``now``, the
    present, defaults to it) joins the streak, also when a later day was marked first. Returns messages to show."""
    s = get(st)
    events = []
    if s["holiday"] and at >= s.get("holiday_at", 0.0):      # only an answer given after the holiday began ends it
        set_holiday(st, False, at)
        events.append({"kind": "info", "text": "You studied, so your holiday is over. Your streak was kept."})
    day = today(st, at)
    present = today(st, at if now is None else now)
    if s["last_day"] > present and (_date(s["last_day"]) - _date(present)).days > AHEAD_MAX:
        # A study day later than today by more than any time zone can make it: it was marked under a date that
        # was wrong (nereid/clock.py says so on Home and holds the day; this is for one it let through, or one
        # the learner vouched for). Waiting for that day would leave every day until then uncounted, so the
        # streak goes on from today instead.
        s["last_day"] = (_date(day) - _dt.timedelta(days=1)).isoformat()
        s["log"] = []                 # nothing marked under the wrong date is redone
    if s["last_day"] == day:
        return events
    if s["last_day"] > day:
        events += _late(s, day)
    else:
        _log(s, {"k": "d", "day": day})
        events += _advance(s, day)
    wid, now_wid = _wid(day), _wid(present)
    if s["week"]["id"] < wid or s["week"]["id"] > now_wid:      # a new week (a day marked late keeps this one)
        s["week"] = {"id": wid, "days": []}
    if s["week"]["id"] == wid and day not in s["week"]["days"]:
        s["week"]["days"].append(day)
    return events


def credit_rest_day(st: dict, now: float) -> list[dict]:
    """Nothing was scheduled today: the day counts, so an empty schedule never breaks a streak."""
    s = get(st)
    if s["holiday"] or not s["last_day"] or s["last_day"] >= today(st, now):
        return []
    return mark_study_day(st, now)


def view(st: dict, now: float) -> dict:
    """The streak as the page shows it (every number cast here)."""
    s = get(st)
    day = today(st, now)
    last = s["last_day"]
    gap = (_date(day) - _date(last)).days if last else 0
    lost = bool(last) and not s["holiday"] and gap > 1 and s["grace"] < gap - 1
    iso = _date(day).isocalendar()
    this_week = s["week"]["id"] == f"{iso[0]}-W{iso[1]:02d}"
    # the week as the page draws it: seven marks, Monday first (studied or not), and which of them is today
    monday = _date(day) - _dt.timedelta(days=iso[2] - 1)
    studied = set(s["week"]["days"]) if this_week else set()
    marks = [(monday + _dt.timedelta(days=i)).isoformat() in studied for i in range(7)]
    return {"streak": 0 if lost else int(s["n"]), "best": int(s["best"]), "studied_today": last == day,
            "at_risk": bool(last) and not s["holiday"] and gap >= 1 and not lost and s["n"] > 0,
            "grace": int(s["grace"]), "holiday": bool(s["holiday"]),
            "week": {"days": len(s["week"]["days"]) if this_week else 0, "goal": WEEK_GOAL, "marks": marks, "today": int(iso[2] - 1)}}
