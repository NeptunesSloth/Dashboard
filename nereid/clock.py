"""Is this device's date believable?

Every card is scheduled by the date: one session answered under a date a year out puts its cards a year away
and breaks the streak, and nothing in the schedule can tell afterwards. So the app keeps the two instants it can
check a date against, in ``state["clock"]``:

* ``newest``: the latest instant an answer was ever scheduled at (it never goes back);
* ``last``: the instant of the most recent scheduled answer, in the order they were given;
* ``ok`` / ``ok_at``: the learner said "the date is right": the ``newest`` that stood then, and when they said it.

``wrong`` reads them against now:

* **behind**: now is more than ``BEHIND_SLACK`` before ``newest``. Either the date is wrong now (a flat clock
  battery starts the laptop in an old year) or it was wrong when those answers were given. A day's slack is
  left on purpose: a traveller who moves the clock itself, not the zone, takes it back by up to 26 hours,
  and nothing must change for that.
* **ahead**: more than ``AHEAD_DAYS`` have passed since ``last``. Either a long time away, or a date typed wrong.

While it reads wrong, study goes on but nothing is scheduled against the date: answers are checked, cards and
the streak are left as they are (``engine.answer``, ``finish_session``, ``submit_test``), and Home says what to
check. The learner settles it: by putting the date right, or by saying it is right (``confirm``), after which
the app goes by it. Nothing here changes a card.
"""
from __future__ import annotations

import datetime as _dt
import math

from . import streak

BEHIND_SLACK = 26 * 3600.0        # seconds: UTC+14 to UTC-12, for a clock moved by hand instead of the zone
AHEAD_DAYS = 183                  # days with no answer after which the date is asked about
# The test suite answers at fixed dates and then opens pages at today's: to it, every date reads wrong sooner or
# later. The root conftest.py switches the check off for every test but those about it (tests/test_year.py).
ENABLED = True


def blank() -> dict:
    return {"newest": 0.0, "last": 0.0, "ok": 0.0, "ok_at": 0.0}


def _t(v) -> float:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else 0.0


def sanitize(raw, cards: dict) -> dict:
    """A well-formed block from an untrusted blob. A save from before the block was kept gets it from its
    cards: the latest answer on any of them is both the newest and the last."""
    c = blank()
    seen = max((_t(card.get("last")) for card in cards.values()), default=0.0) if isinstance(cards, dict) else 0.0
    if isinstance(raw, dict):
        c.update({k: _t(raw.get(k)) for k in c})
    c["newest"] = max(c["newest"], seen)
    if not c["last"]:
        c["last"] = c["newest"]
    return c


def get(st: dict) -> dict:
    c = st.get("clock")
    if not isinstance(c, dict) or "newest" not in c:
        c = st["clock"] = sanitize(c, st.get("cards") or {})
    return c


def touch(st: dict, now: float) -> None:
    """An answer was scheduled at ``now``."""
    c = get(st)
    c["newest"] = max(c["newest"], float(now))
    c["last"] = float(now)


def wrong(st: dict, now: float) -> str:
    """"behind", "ahead" or "" (the date is believable, or the learner has vouched for it)."""
    if not ENABLED:
        return ""
    c = get(st)
    vouched = c["ok"] >= c["newest"] > 0 and now >= c["ok_at"] - BEHIND_SLACK
    if c["newest"] - now > BEHIND_SLACK and not vouched:
        return "behind"
    since = max(c["last"], c["ok_at"] if c["ok_at"] <= now + BEHIND_SLACK else 0.0)
    if c["last"] > 0 and now - since > AHEAD_DAYS * 86400.0:
        return "ahead"
    return ""


def _day(st: dict, ts: float) -> str:
    try:
        return streak.today(st, ts)
    except (OverflowError, OSError, ValueError):
        return ""


def view(st: dict, now: float) -> dict | None:
    """What Home says when the date reads wrong: which way, by how many days, and the two dates."""
    state = wrong(st, now)
    if not state:
        return None
    c = get(st)
    ref = c["newest"] if state == "behind" else max(c["last"], c["ok_at"] if c["ok_at"] <= now + BEHIND_SLACK else 0.0)
    cards = st.get("cards") or {}
    later = sum(1 for card in cards.values() if _t(card.get("last")) - now > BEHIND_SLACK) if state == "behind" else 0
    today, then = _day(st, now), _day(st, ref)            # the days between the two dates named, in the learner's zone
    days = abs((_dt.date.fromisoformat(then) - _dt.date.fromisoformat(today)).days) if today and then else int(abs(now - ref) // 86400)
    return {"state": state, "days": days, "today": today, "then": then, "cards": later}


def confirm(st: dict, now: float) -> dict:
    """The learner says today's date is right. From here the app goes by it. Cards answered under a later date
    keep that date (they come back then; a dated copy of the save from before that day undoes it); a streak
    whose last study day is later than today goes on from today instead of waiting for that day."""
    was = wrong(st, now)
    c = get(st)
    c["ok"], c["ok_at"] = c["newest"], float(now)
    s = streak.get(st)
    day = _day(st, now)
    if was == "behind" and day and s["last_day"] > day:
        s["last_day"] = (_dt.date.fromisoformat(day) - _dt.timedelta(days=1)).isoformat()
        s["week"], s["log"] = {"id": "", "days": []}, []
        if s["holiday_on"] > day:
            s["holiday_on"], s["holiday_at"] = day, min(s.get("holiday_at", 0.0), float(now))
    return {"ok": True, "was": was}
