"""The streak as a function of facts (QA P3-1, P3-2, P3-3): a day marked late gives exactly what it would have
given in time, holidays included, and the result equals a plain day-by-day reading of the rules."""
import datetime as dt
import json
import random

from nereid import streak

MON = dt.datetime(2026, 11, 2, tzinfo=dt.timezone.utc).timestamp()      # a Monday
DAY = 86400


def t(day, hour):
    return MON + day * DAY + hour * 3600


def fresh():
    return {"settings": {"tz_offset_min": 0}, "streak": streak.blank()}


def pick(st):
    s = st["streak"]
    return {"n": s["n"], "grace": s["grace"], "best": s["best"], "last_day": s["last_day"], "holiday": s["holiday"]}


# --- the hunter's cases -------------------------------------------------------------------------------------------
def test_a_day_studied_before_a_one_day_holiday_and_marked_after_it():
    on_time, late = fresh(), fresh()
    for st in (on_time, late):
        streak.mark_study_day(st, t(0, 12))
    streak.mark_study_day(on_time, t(1, 12))
    for st in (on_time, late):
        streak.set_holiday(st, True, t(2, 8))
        streak.set_holiday(st, False, t(3, 8))
    streak.mark_study_day(late, t(1, 12), t(3, 9))          # Tuesday's answers, closed on Thursday
    for st in (on_time, late):
        streak.mark_study_day(st, t(3, 12))
    assert pick(late) == pick(on_time) and on_time["streak"]["n"] == 3 and on_time["streak"]["grace"] == 2


def test_a_day_answered_inside_a_holiday_span_marked_after_the_holiday_was_switched_off():
    on_time, late = fresh(), fresh()
    for st in (on_time, late):
        streak.mark_study_day(st, t(0, 12))
        streak.set_holiday(st, True, t(1, 8))
    streak.mark_study_day(on_time, t(2, 12))
    for st in (on_time, late):
        streak.set_holiday(st, False, t(3, 8))
    streak.mark_study_day(late, t(2, 12), t(4, 9))
    for st in (on_time, late):
        streak.mark_study_day(st, t(4, 12))
    assert pick(late) == pick(on_time)


def test_an_answer_given_on_holiday_and_closed_days_later_keeps_the_days_home_showed_as_holiday():
    st = fresh()
    streak.mark_study_day(st, t(0, 12))
    streak.set_holiday(st, True, t(1, 8))
    for d in range(2, 6):
        assert streak.view(st, t(d, 10))["holiday"] is True
    msgs = streak.mark_study_day(st, t(1, 12), t(6, 9))          # Tuesday's answers, closed on Sunday
    msgs += streak.mark_study_day(st, t(6, 12))
    assert st["streak"]["n"] == 3 and st["streak"]["grace"] == 2
    assert [m["text"] for m in msgs] == ["You studied, so your holiday is over. Your streak was kept."]


def test_given_back_is_said_only_when_a_rest_day_was_spent_and_the_streak_back_is_said():
    st = fresh()
    for d in (0, 3, 4, 5, 6, 7):
        streak.mark_study_day(st, t(d, 12))
    assert st["streak"]["grace"] == 0
    first = streak.mark_study_day(st, t(9, 12))
    assert [m["text"] for m in first] == ["Welcome back. A new streak begins today."]
    msgs = [m["text"] for m in streak.mark_study_day(st, t(8, 12), t(9, 20))]
    assert msgs == ["You studied on Tuesday 10 November, so your streak is 8 days again."], msgs
    assert (st["streak"]["n"], st["streak"]["grace"]) == (8, 1)
    # a rest day really spent for a day marked late: given back
    st = fresh()
    streak.mark_study_day(st, t(0, 12))
    streak.mark_study_day(st, t(2, 12))
    assert st["streak"]["grace"] == 1
    msgs = [m["text"] for m in streak.mark_study_day(st, t(1, 12), t(2, 13))]
    assert msgs == ["You studied on Tuesday 3 November, so the rest day spent for it is given back."]
    assert (st["streak"]["n"], st["streak"]["grace"]) == (3, 2)


# --- the property: late = on time = the rules read day by day ------------------------------------------------------
def reference(marked: set, frozen: set, days: int) -> dict:
    """The rules as CLAUDE.md states them, one day at a time: a missed day is paid with rest days at the next study
    day (all of them, or the run begins again), every 7th day earns one back up to 2, a holiday day is frozen."""
    n, grace, best, last, missed = 0, 2, 0, None, 0
    for d in range(days):
        if d in marked:
            if last is not None and missed:
                if grace >= missed:
                    grace -= missed
                    n += 1
                else:
                    n = 1
            else:
                n += 1
            best = max(best, n)
            if n % 7 == 0 and grace < 2:
                grace += 1
            last, missed = d, 0
        elif d not in frozen and last is not None:
            missed += 1
    return {"n": n, "grace": grace, "best": best, "last": last}


def history(rng, N=21):
    """Holidays turned on and off (08:00); sessions answered on one to three days outside them (12:00) and closed
    0 to 5 days late (20:00); Home opened or not each morning (07:00). Day 0 is studied and closed on time."""
    spans, d = [], 1
    while d < N:
        if rng.random() < 0.12:
            ln = rng.randint(1, 4)
            spans.append((d, d + ln))
            d += ln + 1
        else:
            d += 1
    frozen = {x for a, b in spans for x in range(a, b)}
    ev = [(t(a, 8), "hol", True) for a, _ in spans] + [(t(b, 8), "hol", False) for _, b in spans]
    credits = rng.random() < 0.5
    for d in range(1, N):
        if credits and rng.random() < 0.4:
            ev.append((t(d, 7), "credit", None))
    sessions = []
    for d in range(N):
        if d in frozen or not (d == 0 or rng.random() < 0.55):
            continue
        span = 1 if d == 0 else rng.choice([1, 1, 1, 2, 3])
        days = []
        for x in range(d, min(N, d + span)):
            if x in frozen:
                break
            days.append(x)
        ats = [t(x, 12 + rng.random()) for x in days]
        close = t(days[-1] + (0 if d == 0 else rng.choice([0, 0, 1, 2, 3, 5])), 20 + rng.random())
        sessions.append((ats, close))
    return ev, sessions, spans, frozen


def play(ev, sessions, late):
    st = fresh()
    q = list(ev)
    for ats, close in sessions:
        q += [(close, "close", ats)] if late else [(a, "close", [a]) for a in ats]
    q.sort(key=lambda e: (e[0], e[1]))
    for when, kind, p in q:
        if kind == "credit":
            streak.credit_rest_day(st, when)
        elif kind == "hol":
            streak.set_holiday(st, p, when)
        else:
            for a in sorted(p):
                streak.mark_study_day(st, a, when)
    return st


def test_a_day_marked_late_gives_what_it_gives_on_time_and_both_follow_the_rules():
    checked = 0
    for seed in range(400):
        rng = random.Random(seed)
        ev, sessions, spans, frozen = history(rng)
        on_time, late = play(ev, sessions, False), play(ev, sessions, True)
        end = max([c for _, c in sessions] + [e[0] for e in ev]) + 3600
        assert pick(late) == pick(on_time), seed
        assert streak.view(late, end) == streak.view(on_time, end), seed
        # the facts on time: the days answered, the mornings credited (Home open, no holiday on at 07:00)
        studied = {int((a - MON) // DAY) for ats, _ in sessions for a in ats}
        on_at_7 = {x for a, b in spans for x in range(a + 1, b + 1)}
        credited = {int((w - MON) // DAY) for w, k, _ in ev if k == "credit"} - on_at_7
        ref = reference(studied | credited, frozen, 40)
        got = on_time["streak"]
        last = (dt.date(2026, 11, 2) + dt.timedelta(days=ref["last"])).isoformat()
        assert (got["n"], got["grace"], got["best"], got["last_day"]) == (ref["n"], ref["grace"], ref["best"], last), seed
        checked += bool(spans) and any(len(a) > 1 or c - a[-1] > DAY for a, c in sessions)
    assert checked > 100                     # most histories had a holiday and a session closed a day or more late


def test_a_year_on_one_machine_keeps_the_streak_small_and_right():
    st, rng, marked, frozen = fresh(), random.Random(7), set(), set()
    hol_until = -1
    for d in range(400):
        if d > hol_until and rng.random() < 0.03:
            hol_until = d + rng.randint(2, 10)
            streak.set_holiday(st, True, t(d, 8))
            streak.set_holiday(st, False, t(hol_until + 1, 8))
            frozen |= set(range(d, hol_until + 1))
            continue
        if d <= hol_until:
            continue
        if rng.random() < 0.8:
            streak.mark_study_day(st, t(d, 12))
            marked.add(d)
    ref = reference(marked, frozen, 400)
    s = st["streak"]
    assert (s["n"], s["grace"], s["best"]) == (ref["n"], ref["grace"], ref["best"])
    assert len(s["days"]) <= streak.WINDOW + 1 and len(s["away"]) <= 3
    assert len(json.dumps(s)) < 2000 and streak.sanitize(json.loads(json.dumps(s))) == s


def test_an_old_streak_goes_on_from_its_summary():
    st = {"settings": {"tz_offset_min": 0}, "streak": {"n": 6, "best": 9, "last_day": "2026-11-01", "grace": 1,
                                                        "holiday": True, "holiday_on": "2026-11-03"}}
    s = streak.get(st)
    assert (s["n"], s["best"], s["grace"], s["holiday"]) == (6, 9, 1, True)
    streak.set_holiday(st, False, t(5, 8))                       # away 3 to 6 November; 2 November was missed
    assert streak.mark_study_day(st, t(5, 12)) == [{"kind": "info", "text": "1 rest day covered your absence. The streak holds."}]
    assert (s["n"], s["grace"]) == (7, 1)                        # the 7th day: a rest day earned, then 1 spent
