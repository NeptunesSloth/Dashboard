"""The study streak: days in a row with a counted session, rest days, holiday mode.

Kept in ``state["streak"]``:

* ``n`` / ``best``: the current and the longest run of study days;
* ``last_day``: the learner's last study day (YYYY-MM-DD, their own time zone);
* ``grace``: rest days in reserve (2 at most, one earned back every 7 days);
  a missed day spends one instead of ending the streak;
* ``holiday`` / ``holiday_on``: holiday mode freezes the streak until the
  learner comes back (studying ends it);
* ``week``: the study days of the current ISO week.

Nothing here touches cards or scheduling: the streak is a count, no more.
"""
from __future__ import annotations

import datetime as _dt

GRACE_MAX = 2
WEEK_GOAL = 5
AHEAD_MAX = 2        # days a last study day can be ahead of today's date (UTC+14 against UTC-12, a day and two hours)


def blank() -> dict:
    return {"n": 0, "best": 0, "last_day": "", "grace": GRACE_MAX, "holiday": False, "holiday_on": "",
            "week": {"id": "", "days": []}}


def _day_ok(v) -> str:
    if not isinstance(v, str):
        return ""
    try:
        return _dt.date.fromisoformat(v[:10]).isoformat()
    except ValueError:
        return ""


def _count(v, hi: int) -> int:
    return max(0, min(hi, int(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else 0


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


def set_holiday(st: dict, on: bool, now: float) -> dict:
    """Holiday mode: the streak is frozen. Coming back moves the last study day forward by the days away,
    so the holiday itself is never counted as missed."""
    s = get(st)
    day = today(st, now)
    if on and not s["holiday"]:
        s["holiday"], s["holiday_on"] = True, day
    elif not on and s["holiday"]:
        s["holiday"] = False
        since = _date(s["holiday_on"]) if s["holiday_on"] else None
        if s["last_day"] and since:
            away = max(0, (_date(day) - since).days)
            latest = _date(day) - _dt.timedelta(days=1)
            if _date(s["last_day"]) < latest:
                s["last_day"] = min(_date(s["last_day"]) + _dt.timedelta(days=away), latest).isoformat()
        s["holiday_on"] = ""
    return {"ok": True, "holiday": s["holiday"]}


def mark_study_day(st: dict, now: float) -> list[dict]:
    """A counted session (or a day with nothing scheduled): today joins the streak. Returns messages to show."""
    s = get(st)
    events = []
    if s["holiday"]:
        set_holiday(st, False, now)
        events.append({"kind": "info", "text": "You studied, so your holiday is over. Your streak was kept."})
    day = today(st, now)
    if s["last_day"] > day and (_date(s["last_day"]) - _date(day)).days > AHEAD_MAX:
        # A study day later than today by more than any time zone can make it: it was marked under a date that
        # was wrong (nereid/clock.py says so on Home and holds the day; this is for one it let through, or one
        # the learner vouched for). Waiting for that day would leave every day until then uncounted, so the
        # streak goes on from today instead.
        s["last_day"] = (_date(day) - _dt.timedelta(days=1)).isoformat()
    if s["last_day"] and s["last_day"] >= day:
        return events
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
    iso = _date(day).isocalendar()
    wid = f"{iso[0]}-W{iso[1]:02d}"
    if s["week"]["id"] != wid:
        s["week"] = {"id": wid, "days": []}
    if day not in s["week"]["days"]:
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
