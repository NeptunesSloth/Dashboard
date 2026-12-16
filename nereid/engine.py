"""The study engine: enrolment, daily sessions, grading, tests (mock exams).

Design (see docs/superpowers/specs/2026-11-24-study-app-design.md):

* Every content item is one FSRS card. The *exercise format* hardens as the
  card matures — recognise, then recall, then type from memory, then dictation —
  because retrieval that takes effort is what builds memory.
* A session is due reviews first, then a paced ration of new items from the next
  unlocked unit. Only the first answer to an item in a session is graded; a
  missed item is re-shown by the client until it is right once.
* Grading is done here, server-side: wrong = Again, right-but-flagged (missing
  accent, small typo) = Hard, right = Good.
* Tests are timed mock exams sampled by the official domain weights (certs) or
  from everything introduced so far (languages).
"""
from __future__ import annotations

import datetime as _dt
import json
import random
import re
import time
import unicodedata
import uuid

from . import clock, fsrs, hand, hands, listening, packs, state, streak

# The app's name, in one place: the page title, the nav and every screen read it from the overview ("app").
# The package and its env vars keep their old names until they are renamed in one pass.
APP_NAME = "Nereid"

MATURE_DAYS = 21.0        # stability at which an item counts as "mastered"
MIN_SESSION_ANSWERS = 8   # answers needed for a session to count for the streak
PRACTICE_SIZE = 12
ECHO_MAX = 10             # new items a session asks a second time, one form up (unscheduled practice)


# ---------------------------------------------------------------------------
# time helpers (the learner's local day)
# ---------------------------------------------------------------------------
def _offset(st: dict) -> int:
    try:
        return int(st["settings"].get("tz_offset_min", 0)) * 60
    except Exception:
        return 0


def day_of(st: dict, now: float) -> str:
    return _dt.datetime.fromtimestamp(now + _offset(st), _dt.timezone.utc).strftime("%Y-%m-%d")


def end_of_day(st: dict, now: float) -> float:
    local = now + _offset(st)
    return (int(local // 86400) + 1) * 86400 - _offset(st)


def days_since(st: dict, then: float, now: float) -> int:
    """Whole learner-local calendar days between two instants (0 = same day)."""
    off = _offset(st)
    return max(0, int((now + off) // 86400) - int((then + off) // 86400))


def _review(st: dict, card: dict | None, grade: int, now: float) -> dict:
    """One FSRS review, measuring the gap in the learner's calendar days so an
    early-morning review of yesterday evening's card is not treated as same-day."""
    elapsed = days_since(st, card["last"], now) if card and card.get("reps") else None
    new = fsrs.review(card or fsrs.new_card(), grade, now, float(st["settings"]["retention"]), elapsed_days=elapsed)
    new["seen"] = (card or {}).get("seen") or now
    return new


def _day(st: dict, now: float) -> dict:
    return st["days"].setdefault(day_of(st, now), {
        "answers": 0, "correct": 0, "reviews": 0, "new": 0, "sessions": 0,
        "secs": 0, "new_by_course": {}, "half_by_course": {}, "courses": [], "typed": 0})


# ---------------------------------------------------------------------------
# courses
# ---------------------------------------------------------------------------
def _enrolled(st: dict) -> list[str]:
    migrate_tracks(st)
    all_packs = packs.load_all()
    return [c for c in st["settings"].get("courses", []) if c in all_packs]


# ---------------------------------------------------------------------------
# tracks: a language's levels (A1, A2, B1, B2) are one long course (packs.tracks()).
# Enrolment stays per pack in the state, but a track is enrolled or not as a whole;
# only its current stage introduces new items, under one daily allowance.
# ---------------------------------------------------------------------------
def migrate_tracks(st: dict) -> bool:
    """Any stage of a track enrolled means the whole track: the missing stages are added, in
    level order, where the first enrolled one stood. Old saves with french-a1 + french-b1
    become the whole French track (new items are still gated by the current stage)."""
    cur = st["settings"].get("courses", [])
    out: list[str] = []
    for c in cur:
        t, role = packs.track_of(c)
        for x in (t["stages"] if role == "stage" else [c]):
            if x not in out:
                out.append(x)
    if out != cur:
        st["settings"]["courses"] = out
        return True
    return False


def track_for(course: str) -> dict | None:
    """The track a course id names: a track id itself, or any of its stages (not an add-on)."""
    t = packs.tracks().get(course) if isinstance(course, str) else None
    if t:
        return t
    t, role = packs.track_of(course) if isinstance(course, str) else (None, "")
    return t if role == "stage" else None


def _aside(st: dict) -> dict:
    """The cards the learner has set aside (item id -> {ts, note}; aside.py keeps the record). A card in here is
    out until it is brought back: never issued, never asked, never counted but as "set aside". Its own data
    (the card, its mistakes) is left as it is, so nothing here ever deletes or moves it."""
    a = st.get("aside")
    return a if isinstance(a, dict) else {}


def _unseen(st: dict, pack: dict) -> int:
    cards, aside = st["cards"], _aside(st)
    return sum(1 for u in pack["units"] for it in u["items"] if it["id"] not in aside and not (cards.get(it["id"]) or {}).get("reps"))


def _quota(st: dict, now: float, *keys: str) -> int:
    """Today's new-item allowance for a course or track (the setting plus any 'learn more')."""
    extra = st.get("extra_new", {}).get(day_of(st, now), {})
    from . import pace          # per course (pace.py): its own number, else the setting; none in its final week
    if pace.final_on(st, keys[0], day_of(st, now)):
        return 0                # the final week promises no new items: not even asked for ("learn more")
    return pace.per_day(st, day_of(st, now), keys[0]) + sum(int(extra.get(k, 0)) for k in keys)


def script_unit(unit: dict) -> bool:
    """A unit that mostly teaches characters (kana, Hangul, first hanzi): more than half its items are glyphs."""
    items = unit.get("items") or []
    return 2 * sum(1 for it in items if it["type"] == "glyph") > len(items)


def _cost(it: dict, unit: dict) -> int:
    """What a new item takes from the day's allowance, in halves: a character of a script unit counts
    half (so the default 8 a day is 16 kana), anything else counts one."""
    return 1 if it["type"] == "glyph" and script_unit(unit) else 2


def _used_halves(st: dict, now: float, *pack_ids: str) -> int:
    today = _day(st, now)
    half = today.get("half_by_course", {})
    return sum(2 * int(today["new_by_course"].get(p, 0)) - int(half.get(p, 0)) for p in pack_ids)


def _fit(st: dict, pack: dict, halves: int, limit: int | None = None, one_unit: bool = False, ok=None) -> tuple[list[dict], int, int]:
    """The next unseen items of a pack, in order, that an allowance of ``halves`` covers (it stops at the
    first one that does not fit) -> (items, halves left, how many are half-weight characters).
    ``one_unit``: stay inside the first unit that still has any (its notes frame what is taught).
    ``ok``: a test an item must pass to be offered yet (the listening add-on's known-word gate)."""
    out: list[dict] = []
    chars = 0
    cards, aside = st["cards"], _aside(st)
    for u in pack["units"]:
        # (a card set aside is never introduced, and does not keep its unit open)
        unseen = [it for it in u["items"]
                  if it["id"] not in aside and not (cards.get(it["id"]) or {}).get("reps") and (ok is None or ok(it))]
        for it in unseen:
            c = _cost(it, u)
            if c > halves or (limit is not None and len(out) >= limit):
                return out, halves, chars
            out.append(it)
            halves -= c
            chars += c == 1
        if unseen and one_unit:
            break
    return out, halves, chars


def track_state(st: dict, t: dict, now: float) -> dict:
    """{current: the lowest stage with items not yet introduced (None when all are),
    new_left: {stage: new items it may introduce today}, chars: {stage: how many of those are
    half-weight characters}, unseen: {stage: n}}.

    The allowance is the track's, not each stage's: it goes to the current stage first and
    only spills into the next one when the current stage has nothing left to introduce."""
    left = max(0, 2 * _quota(st, now, t["id"], *t["stages"]) - _used_halves(st, now, *t["stages"]))
    unseen, new_left, chars, current = {}, {}, {}, None
    for sid in t["stages"]:
        pack = packs.get(sid)
        unseen[sid] = _unseen(st, pack) if pack else 0
        if current is None and unseen[sid] > 0:
            current = sid
        got, rest, chars[sid] = _fit(st, pack, left) if pack and left > 0 else ([], left, 0)
        new_left[sid] = len(got)
        # the allowance only moves on to the next stage when this one has nothing left to introduce
        left = rest if len(got) >= unseen[sid] else 0
    return {"current": current, "new_left": new_left, "chars": chars, "unseen": unseen}


# ---------------------------------------------------------------------------
# conversations add-on: each talk unit is best taken after a course unit, and waits for it
# ---------------------------------------------------------------------------
HELD_ADDONS = ("talk", "listen")   # add-ons whose units wait for a course unit (and can be started anyway)
TALK_COVER = 0.6          # share of a talk unit's running words the course must have taught by then
_TALK_AFTER: dict[str, tuple[int, dict]] = {}


def _talk_words(it: dict, how: str) -> list[str]:
    """Every word an item puts in front of the learner (its form, example, sentence, dialogue lines).
    ``how``: "zh" Chinese is written without spaces, so each character is a word; "ko" Korean words carry
    their particles and endings, so a word is matched on its first two syllables; else whole words."""
    texts = [it[k] for k in ("l2", "ex") if it.get(k)]
    if it["type"] == "cloze":
        texts.append(fill_cloze(it))
    texts += [ln["l2"] for ln in it.get("lines", [])]
    words = [w for t in texts for w in _norm(str(t)).split()]
    if how == "zh":
        return [ch for w in words for ch in w]
    return [w[:2] for w in words] if how == "ko" else words


def talk_after(pack: dict, track: dict | None) -> dict[str, dict]:
    """{talk unit id: the course unit it is best taken after}. A unit's own ``after`` (a course unit id)
    wins when a pack carries one; otherwise it is worked out from vocabulary: the first course unit by
    which the course has taught ``TALK_COVER`` of the talk unit's running words (or nine tenths of all the
    course ever covers of them, if that is less), never earlier than the talk unit before it."""
    if not track or pack.get("addon") not in HELD_ADDONS:
        return {}
    hit = _TALK_AFTER.get(pack["id"])
    stages = [packs.get(sid) for sid in track["stages"]]
    key = hash((id(pack), *(id(p) for p in stages)))
    if hit and hit[0] == key:
        return hit[1]
    stem = str(pack.get("lang", "")).split("-")[0]
    course = [(p, i, u) for p in stages if p for i, u in enumerate(p["units"])]
    where = {u["id"]: k for k, (_, _, u) in enumerate(course)}
    known: set[str] = set()
    cum: list[set[str]] = []
    for _, _, u in course:
        known |= {w for it in u["items"] for w in _talk_words(it, stem)}
        cum.append(set(known))
    out: dict[str, dict] = {}
    floor = 0
    for u in pack["units"]:
        k = where.get(str(u.get("after", "")))
        if k is None and course:
            count: dict[str, int] = {}
            for it in u["items"]:
                for w in _talk_words(it, stem):
                    count[w] = count.get(w, 0) + 1
            cover = lambda c: sum(n for w, n in count.items() if w in c)      # noqa: E731
            need = min(TALK_COVER * sum(count.values()), 0.9 * cover(known))
            k = next((i for i, c in enumerate(cum) if cover(c) >= need), 0)
        if k is None:
            continue
        floor = k = max(k, floor)
        p, i, cu = course[k]
        out[u["id"]] = {"course": p["id"], "unit": cu["id"], "title": cu["title"], "n": i + 1, "level": p.get("level", "")}
    _TALK_AFTER[pack["id"]] = (key, out)
    return out


def talk_hold(st: dict, pack: dict, track: dict | None, role: str) -> dict | None:
    """The next conversation unit and whether it is held back: it opens once the course unit it is best
    taken after has been introduced, or when the learner says "start anyway" (``talk_open``). Never held
    once begun, nor for a learner who does not take the course itself. ``open`` counts the items not yet
    introduced in the units that are open now (the day's new items never reach into a held unit)."""
    if role != "addon" or pack.get("addon") not in HELD_ADDONS:
        return None
    cards, aside = st["cards"], _aside(st)
    seen = lambda it: bool((cards.get(it["id"]) or {}).get("reps"))      # noqa: E731
    todo = lambda it: not seen(it) and it["id"] not in aside             # noqa: E731  (a card set aside is never introduced)
    after_all = talk_after(pack, track)
    takes_course = any(sid in set(st["settings"].get("courses", [])) for sid in track["stages"])
    first, can = None, 0
    for unit in pack["units"]:
        unseen = sum(1 for it in unit["items"] if todo(it))
        if not unseen:
            continue
        after = after_all.get(unit["id"])
        held = False
        if after and takes_course and not any(seen(it) for it in unit["items"]) and unit["id"] not in st.get("talk_open", []):
            cu = next(u for u in packs.get(after["course"])["units"] if u["id"] == after["unit"])
            held = any(todo(it) for it in cu["items"])
        if first is None:
            first = {"held": held, "unit": unit["id"], "title": unit["title"], "after": after}
        if held:
            break
        can += unseen
    return {**first, "open": can} if first and first["after"] else None


def talk_open(course: str, unit: str) -> dict:
    """"Start anyway": open a held conversation unit before its course unit has been introduced."""
    pack = packs.get(course)
    if not pack or pack.get("addon") not in HELD_ADDONS or not any(u["id"] == unit for u in pack["units"]):
        return {"ok": False, "error": "unknown unit"}
    with state.LOCK:
        st = state.get()
        opened = [u for u in st.get("talk_open", []) if u != unit] + [unit]
        st["talk_open"] = opened[-200:]
        state.save()
    return {"ok": True}


def _lines(ids: list[str]) -> list[list[str]]:
    """Enrolled courses as learning lines: one per track (its stages, in order), one per other course."""
    out: list[list[str]] = []
    by_track: dict[str, list[str]] = {}
    for cid in ids:
        t, role = packs.track_of(cid)
        if role == "stage":
            if t["id"] not in by_track:
                by_track[t["id"]] = []
                out.append(by_track[t["id"]])
            by_track[t["id"]].append(cid)
        else:
            out.append([cid])
    for line in out:
        order = {s: i for i, s in enumerate((track_for(line[0]) or {"stages": line})["stages"])}
        line.sort(key=lambda s: order.get(s, 0))
    return out


def _course_ids(st: dict, course: str | None) -> list[str]:
    """The enrolled pack ids a session for ``course`` draws on (a track or one of its stages: the whole track)."""
    enrolled = _enrolled(st)
    if not course:
        return enrolled
    t = track_for(course)
    want = t["stages"] if t else [course]
    return [c for c in enrolled if c in want]


def enroll(course: str, on: bool = True) -> dict:
    """Take up or set aside a course. A track id, or any stage of it, means the whole track
    (setting a track aside also sets aside its add-ons); an add-on is taken up on its own."""
    t = track_for(course)
    if not t and not packs.get(course):
        return {"ok": False, "error": "unknown course"}
    with state.LOCK:
        st = state.get()
        migrate_tracks(st)
        group = t["stages"] if t else [course]
        drop = set(group) | (set(t["addons"]) if t and not on else set())
        cur = [c for c in st["settings"].get("courses", []) if c not in drop]
        if on:
            cur += group
        st["settings"]["courses"] = cur
        state.save()
    return {"ok": True, "courses": cur}


def set_settings(patch: dict) -> dict:
    with state.LOCK:
        st = state.get()
        merged = dict(st["settings"])
        for key in ("new_per_day", "session_size", "retention", "tz_offset_min", "audio", "handwriting"):
            if key in patch and patch[key] is not None:
                merged[key] = patch[key]
        clean = state.clean_settings(merged)      # clamps; non-finite/ill-typed values fall back
        clean["courses"] = st["settings"].get("courses", [])
        st["settings"] = clean
        state.save()
        return dict(clean)


def card_state(card: dict | None) -> str:
    """A card's state, one word for it on every page (a unit's items, search): new (not met), learning, known (right
    in three or more sessions, standing.LEARNED's "right in three or more sessions"), mastered (stability of
    MATURE_DAYS or more). A card a placement test skipped is learning until it has been asked in study."""
    if not card or not card.get("reps"):
        return "new"
    if card.get("placed"):
        return "learning"
    if card["s"] >= MATURE_DAYS:
        return "mastered"
    return "known" if _rung(card) >= 3 else "learning"


def _card_view(card: dict | None, now: float) -> dict:
    if not card or not card.get("reps"):
        return {"state": "new", "strength": 0}
    r = fsrs.retrievability(max(0.0, (now - card["last"]) / fsrs.DAY), card["s"])
    return {"state": card_state(card),
            "strength": round(r * 100), "due": card["due"], "stability": round(card["s"], 1),
            "lapses": card.get("lapses", 0)}


def listen_gate(st: dict, pack: dict):
    """The listening add-on's run-time gate, as a test for ``_fit`` (None for any other course)."""
    if pack.get("addon") != "listen" or not pack.get("track"):
        return None
    return lambda it: listening.ready(st, it)


def _listen_left(st: dict, pack: dict, now: float) -> int:
    """New conversations still allowed today (a conversation takes minutes, so the day holds few)."""
    extra = st.get("extra_new", {}).get(day_of(st, now), {}).get(pack["id"], 0)
    return max(0, listening.NEW_PER_DAY + int(extra) - int(_day(st, now)["new_by_course"].get(pack["id"], 0)))


def course_stats(st: dict, pack: dict, now: float, voices: set[str] | None = None) -> dict:
    cards, aside = st["cards"], _aside(st)
    eod = end_of_day(st, now)
    total = seen = mastered = due = set_aside = 0
    strength_sum = 0.0
    units = []
    unlocked = True
    current = None
    for u in pack["units"]:
        u_seen = u_mast = u_aside = 0
        for it in u["items"]:
            if it["id"] in aside:      # set aside by the learner: counted on its own, and in nothing else (not the total either)
                u_aside += 1
                continue
            total += 1
            c = cards.get(it["id"])
            if c and c.get("reps"):
                seen += 1
                u_seen += 1
                strength_sum += fsrs.retrievability(max(0.0, (now - c["last"]) / fsrs.DAY), c["s"])
                if c["s"] >= MATURE_DAYS:
                    mastered += 1
                    u_mast += 1
                if c["due"] <= eod:
                    due += 1
        n = len(u["items"]) - u_aside      # the cards of the unit that are left: once all of them are met the unit is done
        set_aside += u_aside
        units.append({"id": u["id"], "title": u["title"], "goal": u.get("goal", ""), "items": n,
                      "seen": u_seen, "mastered": u_mast, "unlocked": unlocked, "aside": u_aside,
                      "done": u_seen >= n, "domain": u.get("domain", "")})
        if unlocked and u_seen < n and current is None:
            current = u["id"]
        unlocked = unlocked and u_seen >= n     # next unit opens once this one is fully introduced
    track, role = packs.track_of(pack["id"])
    current_stage = False
    listen = None
    hold = talk_hold(st, pack, track, role)
    if role == "stage":
        ts = track_state(st, track, now)
        new_left, new_chars = ts["new_left"].get(pack["id"], 0), ts["chars"].get(pack["id"], 0)
        current_stage = ts["current"] == pack["id"]
    elif pack.get("addon") == "listen" and role == "addon":
        # Listening: a few conversations a day, only from open units, and only ones the learner knows 95% of the
        # words of. The gate needs the dictionaries, so it is worked out for a learner who takes the add-on only.
        enrolled = pack["id"] in st["settings"].get("courses", [])
        new_left = new_chars = 0
        if enrolled:
            gate = listen_gate(st, pack)
            limit = min(_listen_left(st, pack, now), hold["open"]) if hold else _listen_left(st, pack, now)
            new_left = len(_fit(st, pack, 10 ** 6, limit, ok=gate)[0])
            listen = _listen_view(st, pack, hold, gate)
    else:
        # (a conversations add-on: only as far as its open units; the next one waits for the course or "start anyway")
        got, _, new_chars = _fit(st, pack, max(0, 2 * _quota(st, now, pack["id"]) - _used_halves(st, now, pack["id"])),
                                 hold["open"] if hold else None)
        new_left = len(got)
    from . import pace                 # an exam's light day: only the reviews that day will still ask (pace.light)
    cap = pace.light_left(st, pace.key_of(pack["id"]), day_of(st, now)) if st.get("pace") else None
    if cap is not None:
        due = min(due, cap)
    silent = bool(pack.get("addon") == "listen" and voices is not None and listening.stem(pack) not in voices)
    if silent:                     # no voice on this device for the language: nothing is issued as listening
        due = new_left = 0
    after = talk_after(pack, track) if role == "addon" else {}
    for u in units:
        if u["id"] in after:
            u["after"] = after[u["id"]]
    return {
        "id": pack["id"], "title": pack["title"], "kind": pack["kind"], "blurb": pack.get("blurb", ""),
        "track": track["id"] if track else "", "level": pack.get("level", "") if role == "stage" else "",
        "addon": pack.get("addon", "") if role == "addon" else "", "current_stage": current_stage,
        "lang": pack.get("lang", ""), "language": pack.get("language", ""),
        "exam": ({k: pack["exam"][k] for k in ("name", "code", "questions", "minutes", "pass_pct")}
                 if pack["kind"] == "cert" else None),
        "total": total, "seen": seen, "mastered": mastered, "due": due, "new_left": new_left,
        "aside": set_aside,            # cards set aside: in none of the counts above
        "new_chars": new_chars, "hold": hold, "listen": listen, "silent": silent,
        "strength": round(100 * strength_sum / seen) if seen else 0,
        "units": units, "current_unit": current,
        "units_done": sum(1 for u in units if u["done"]),
        "enrolled": pack["id"] in st["settings"].get("courses", []),
        "soon": [{"id": u["id"], "title": u["title"], "goal": u.get("goal", "")} for u in pack.get("soon", [])],
    }


def _listen_view(st: dict, pack: dict, hold: dict | None, gate) -> dict:
    """What the Library says about the listening add-on's gate: how many conversations of the open units
    can be heard now, and the next one that cannot yet (with the share of its words the learner knows)."""
    cards, aside = st["cards"], _aside(st)
    opened = set(st.get("talk_open", []))
    ready, wait, held_ready = 0, None, False
    held_from = hold["unit"] if hold and hold["held"] else None
    held = False
    for u in pack["units"]:
        held = held or u["id"] == held_from
        for it in u["items"]:
            if (cards.get(it["id"]) or {}).get("reps") or it["id"] in aside:
                continue
            ok = gate(it)
            if held:
                held_ready = held_ready or (u["id"] == held_from and ok)
            elif ok:
                ready += 1
            elif wait is None:
                wait = {"item": it["id"], "title": it["title"], "unit": u["title"], "share": int(100 * listening.share(st, it)),
                        "opened": u["id"] in opened}
        if held and u["id"] != held_from:
            break
    return {"ready": ready, "wait": wait, "need": round(100 * listening.GATE), "held_ready": held_ready,
            "per_day": listening.NEW_PER_DAY}


def courses(now: float | None = None) -> list[dict]:
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        migrate_tracks(st)
        return [course_stats(st, p, now) for p in packs.load_all().values()]


def track_views(st: dict, by_id: dict[str, dict]) -> list[dict]:
    """Each language track as the learner sees it: one course, its stages as a strip, its add-ons."""
    out = []
    placed = st.get("placements", {})
    for t in packs.tracks().values():
        stages = [by_id[s] for s in t["stages"] if s in by_id]
        addons = [by_id[a] for a in t["addons"] if a in by_id]
        if not stages:
            continue
        cur = next((c for c in stages if c["current_stage"]), None)
        seen = sum(c["seen"] for c in stages)
        weight = sum(c["strength"] * c["seen"] for c in stages)
        pl = placed.get(t["id"]) or next((placed[s] for s in t["stages"] if s in placed), None)
        out.append({
            "id": t["id"], "language": t["language"], "lang": t["lang"],
            "enrolled": any(c["enrolled"] for c in stages),
            "current": cur["id"] if cur else None, "level": cur["level"] if cur else stages[-1]["level"],
            "span": f"{stages[0]['level']} → {stages[-1]['level']}" if len(stages) > 1 else stages[0]["level"],
            "total": sum(c["total"] for c in stages), "seen": seen, "aside": sum(c["aside"] for c in stages),
            "mastered": sum(c["mastered"] for c in stages), "due": sum(c["due"] for c in stages),
            "new_left": sum(c["new_left"] for c in stages), "new_chars": sum(c["new_chars"] for c in stages),
            "strength": round(weight / seen) if seen else 0,
            "units": sum(len(c["units"]) for c in stages),
            "stages": [{"id": c["id"], "level": c["level"], "title": c["title"], "total": c["total"], "seen": c["seen"],
                        "mastered": c["mastered"], "due": c["due"], "units": len(c["units"]), "current": c["current_stage"],
                        "pct": round(100 * c["seen"] / c["total"]) if c["total"] else 0} for c in stages],
            "addons": [{"id": c["id"], "addon": c["addon"], "title": c["title"], "enrolled": c["enrolled"],
                        "total": c["total"], "seen": c["seen"], "due": c["due"], "new_left": c["new_left"], "aside": c["aside"],
                        "units": len(c["units"]), "soon": len(c["soon"]), "hold": c["hold"], "listen": c["listen"],
                        "silent": c["silent"]} for c in addons],
            "placement": dict(pl) if pl else None,
        })
    return out


def unit_detail(course: str, unit_id: str, now: float | None = None) -> dict:
    now = now or time.time()
    pack = packs.get(course)
    unit = next((u for u in (pack or {}).get("units", []) if u["id"] == unit_id), None)
    if not unit:
        return {"ok": False, "error": "unknown unit"}
    with state.LOCK:
        st = state.get()
        items = []
        aside = _aside(st)
        for it in unit["items"]:
            v = _card_view(st["cards"].get(it["id"]), now)
            if it["id"] in aside:
                v["aside"] = True                    # set aside: still listed, with its state as it was left
            if it["type"] == "listening":            # a conversation's words stay unread until it has been heard
                items.append({**listening.public(it, v["state"] != "new"), **v})
                continue
            pub = _public_item(it)
            if "correct" in pub and v["state"] == "new":     # a question not met yet: its answer is not sent (as search)
                pub.pop("correct")
                pub.pop("why", None)
            items.append({**pub, **v})
    return {"ok": True, "id": unit["id"], "title": unit["title"], "goal": unit.get("goal", ""),
            "notes": unit.get("notes", ""), "items": items, "lang": pack.get("lang", "")}


def _public_item(it: dict) -> dict:
    keys = ("id", "type", "l1", "l2", "l2_k", "rom", "alt", "note", "ex", "ex_k", "ex_rom", "ex_l1", "text", "answer", "term", "def", "q", "why",
            "title", "scene", "you", "lines", "best", "n", "x", "y")
    out = {k: it[k] for k in keys if k in it and it[k] not in ("", None, [])}
    if it["type"] in ("mcq", "multi", "order", *hands.TYPES):
        out.pop("answer", None)                       # (an mcq's is the index of its right choice: never shown)
        out["correct"] = expected_text(it)            # (sent and shown only once the question has been met: unit_detail)
    if it["type"] == "cloze":
        out["full"] = fill_cloze(it)
    if it["type"] == "pin":
        out["picture"] = _pic_view(it)
    return out


# ---------------------------------------------------------------------------
# answer normalisation + checking
# ---------------------------------------------------------------------------
_PUNCT = re.compile(r"[¿¡?!.,;:\"“”«»()\[\]…。，、？！：；「」『』（）《》·〜～]")
_TONES = {"a": "āáǎàa", "e": "ēéěèe", "i": "īíǐìi", "o": "ōóǒòo", "u": "ūúǔùu", "ü": "ǖǘǚǜü"}
_PINYIN_NUM = re.compile(r"([a-zü]+?)([1-5])(?![0-9])")


def is_script(s: str) -> bool:
    """True if the text is written in Chinese characters, kana or hangul."""
    return any(ord(ch) >= 0x2E80 for ch in str(s or ""))


def _tone_marks(s: str) -> str:
    """Pinyin typed with tone numbers ("ni3 hao3", "lv4") becomes pinyin with tone marks."""
    def one(m: re.Match) -> str:
        syl, tone = m.group(1).replace("u:", "ü").replace("v", "ü"), int(m.group(2))
        # The number belongs to the syllable it follows. Letters before that with no number of their own
        # (a neutral syllable typed inside a word: ge1bozhou3) keep no mark, so the tone goes on the last
        # group of vowels: on a or e if it has one, on the o of ou, else on its last vowel.
        last = re.search(r"[aeiouü]+(?=[^aeiouü]*$)", syl)
        if not last:
            return syl
        group = last.group()
        at = next((group.index(v) for v in ("a", "e") if v in group), group.index("o") if "ou" in group else len(group) - 1)
        i = last.start() + at
        return syl[:i] + _TONES[syl[i]][tone - 1] + syl[i + 1:]
    return _PINYIN_NUM.sub(one, s.lower().replace("u:", "ü"))


_ARTICLES = {"le", "la", "les", "un", "une", "des", "du", "el", "los", "las", "unos", "unas", "lo"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", str(s or "")).replace("’", "'").replace("‘", "'").replace("`", "'")
    s = _PUNCT.sub(" ", s.lower())
    s = s.replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def _strip_accents(s: str) -> str:
    out = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")
    return out.replace("œ", "oe").replace("æ", "ae").replace("ß", "ss")


def _edit1(a: str, b: str) -> bool:
    """True if a and b differ by exactly one edit (insert/delete/substitute/transpose)."""
    if a == b:
        return False
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def check_typed(answer: str, accepted: list[str], slips: bool = True) -> dict:
    if any(is_script(a) for a in accepted):
        return _check_script(answer, accepted)
    return _check_typed(answer, accepted, slips)


def _check_script(answer: str, accepted: list[str]) -> dict:
    """Chinese, Japanese, Korean: the answer may be typed in the script itself or in its romanisation
    (the last accepted forms). Spacing never matters. Pinyin may carry tone marks or tone numbers; pinyin
    with no tones at all is accepted on longer answers, marked as a slip so it comes back sooner."""
    expected = accepted[0]
    tight = lambda s: _norm(s).replace(" ", "").replace("'", "")       # noqa: E731
    got = tight(_tone_marks(answer) if not is_script(answer) else answer)
    if not got:
        return {"correct": False, "flag": None, "expected": expected}
    forms = [tight(a) for a in accepted if a]
    if got in forms:
        return {"correct": True, "flag": None, "expected": expected}
    # Pinyin has no letter v: keyboards type it for ü (lv, nv), with or without a tone.
    plain = _strip_accents(got).replace("v", "u")
    toneless = got.replace("v", "u").replace("ü", "u") == plain
    for a, f in zip(accepted, forms):
        # no tones typed at all is a slip; the wrong tone is the wrong word
        if not is_script(a) and toneless and len(plain) >= 4 and plain == _strip_accents(f).replace("v", "u"):
            return {"correct": True, "flag": "tone", "expected": a}
    for a, f in zip(accepted, forms):
        # a short answer with the right letters and no tone is still wrong, but the feedback can say what was missing
        if not is_script(a) and toneless and plain == _strip_accents(f).replace("v", "u"):
            return {"correct": False, "flag": "no_tone", "expected": a}
    return {"correct": False, "flag": None, "expected": expected}


def _check_typed(answer: str, accepted: list[str], slips: bool = True) -> dict:
    """Grade a typed answer. Returns {correct, flag, expected}.

    ``slips=False`` (cloze blanks) forgives no typo and no final-letter accent: there one
    letter is usually the grammar being tested (hables/hablas, hablo/habló)."""
    expected = accepted[0]
    got = _norm(answer)
    if not got:
        return {"correct": False, "flag": None, "expected": expected}
    normed = [_norm(a) for a in accepted if a]
    if got in normed:
        return {"correct": True, "flag": None, "expected": expected}
    got_plain = _strip_accents(got)
    # A missing accent is forgiven (with the correction shown) on longer answers.
    # On very short words the accent *is* the word (où/ou, à/a, tú/tu, sí/si).
    for a, n in zip(accepted, normed):
        if len(got_plain) >= 4 and got_plain == _strip_accents(n) and (slips or (n[-1:] == _strip_accents(n)[-1:] and got[-1:] == got_plain[-1:])):
            return {"correct": True, "flag": "accent", "expected": a}
    for a, n in zip(accepted, normed):
        plain = _strip_accents(n)
        # One slip is forgiven on longer answers — but never in the article (le/la,
        # el/la, un/une): that single letter *is* the thing being learned.
        if slips and len(plain) >= 6 and _edit1(got_plain, plain):
            first = plain.split(" ")[0]
            if " " in plain and first in _ARTICLES and got_plain.split(" ")[0] != first:
                continue
            return {"correct": True, "flag": "typo", "expected": a}
    return {"correct": False, "flag": None, "expected": expected}


def _tiles(text: str) -> list[str]:
    """A sentence as word tiles: no loose punctuation, no full stop to give away the last word.
    Chinese and Japanese are written without spaces, so there each character is a tile."""
    text = str(text)
    if is_script(text) and " " not in text.strip():
        return [ch for ch in _PUNCT.sub("", text) if not ch.isspace()]
    out = []
    for w in str(text).split():
        w = w.strip(".,!?;:…«»¿¡\"“”。、？！「」『』")
        if w:
            out.append(w)
    return out


_SENTENCE_OPENS = "¿¡.!?…:—–«“\"„‹(。！？"


def _blank_opens(it: dict) -> bool:
    """True when the blank of a cloze starts a sentence: at the very start, or after ¿ ¡, a sentence end,
    an opening quote or a dialogue dash."""
    before = str(it.get("text", "")).split("___", 1)[0].rstrip()
    return not before or before[-1] in _SENTENCE_OPENS


def _cloze_case(it: dict, word: str) -> str:
    """An option for a cloze blank, in the case the blank calls for. Every option is shown the same way,
    so a capital letter never points at the answer (nor a small one at a wrong option)."""
    word = str(word)
    if _blank_opens(it):
        return word[:1].upper() + word[1:]
    return word if str(it.get("answer", ""))[:1].isupper() else word[:1].lower() + word[1:]


def fill_cloze(it: dict) -> str:
    """The cloze sentence with its answer in place (capitalised where a sentence starts)."""
    return it["text"].replace("___", _cloze_case(it, it["answer"]) if _blank_opens(it) else it["answer"])


def _accepted(it: dict) -> list[str]:
    if it["type"] == "cloze":
        return [it["answer"], *it.get("alt", [])]
    if it["type"] == "glyph":
        return [it["rom"], *it.get("alt", []), it["l2"]]
    # Japanese: the kanji spelling (l2_k, shown as the main line) is as good an answer as the kana
    return [it["l2"], *([it["l2_k"]] if it.get("l2_k") else []), *it.get("alt", []), *([it["rom"]] if it.get("rom") else [])]


# ---------------------------------------------------------------------------
# exercise construction
# ---------------------------------------------------------------------------
def _personal_mode(it: dict, card: dict | None) -> str:
    """A saved word ("My words"): recognise it while the card is new or shaky (FSRS stability under two
    days, which is also where a lapse puts it), then recall it: typed from its meaning, or typed into the
    sentence it was saved from (when there is one), in turn."""
    reps, s = int((card or {}).get("reps", 0)), float((card or {}).get("s", 0.0))
    if reps == 0:
        return "choose_l1"
    if s < 2.0:
        return "choose_l2" if reps % 2 else "choose_l1"
    return "cloze_type" if it.get("cloze") and reps % 2 else "type_l2"


def _rung(card: dict | None) -> int:
    """How far up the ladder of exercise forms a card has climbed: its right first answers. A miss does not
    climb (so a word failed as a choice is not asked typed next); a card saved before "ok" was kept
    counts its reviews less its lapses."""
    c = card or {}
    reps = int(c.get("reps", 0))
    return max(0, min(reps, int(c.get("ok", reps - int(c.get("lapses", 0))))))


def _mode_for(it: dict, card: dict | None, pack: dict) -> str:
    reps, rung = int((card or {}).get("reps", 0)), _rung(card)
    t = it["type"]
    if pack.get("personal") and t == "vocab":
        return _personal_mode(it, card)
    if (card or {}).get("placed") and t in ("vocab", "phrase", "glyph", "cloze", "pin"):
        # skipped by the placement test: its first return is the real check, typed from memory
        return {"glyph": "glyph_type", "cloze": "cloze_type"}.get(t, "type_l2")
    if t in ("vocab", "phrase"):
        if rung == 0:
            return "choose_l1"
        if rung == 1:
            return "choose_l2"
        if rung == 2 and len(_tiles(it["l2"])) >= 3:
            return "build_l2"            # assemble the sentence from tiles before typing it cold
        if pack.get("lang") and rung >= 3 and reps % 3 == 0:
            return "listen"
        return "type_l2"
    if t == "glyph":
        if _write_due(it, card, pack):
            return "glyph_write"         # known well enough: write it from its sound (handwriting.js)
        # see it and pick its sound; hear the sound and pick it; then read it cold
        return "glyph_choose" if rung == 0 else "glyph_pick" if rung == 1 else "glyph_type"
    if t == "cloze":
        return "cloze_choose" if rung == 0 else "cloze_type"
    if t == "pin":
        return _pin_mode(reps, rung)
    if t == "concept":
        return "choose_term" if reps % 2 == 0 else "choose_def"
    if t == "dialogue":
        # First rehearsals arrange the words; after that you answer from memory.
        return "dialogue_build" if rung < 2 else "dialogue_type"
    return t          # mcq, multi, order and the hands-on questions (table, lines, match, cli): always the question itself


def _write_due(it: dict, card: dict | None, pack: dict) -> bool:
    """Handwriting for a glyph that is known (stability >= hand.WRITE_MIN_S days), every other review,
    when it is switched on and there is stroke data for every character."""
    reps, s = int((card or {}).get("reps", 0)), float((card or {}).get("s", 0.0))
    return (reps >= 2 and reps % 2 == 1 and s >= hand.WRITE_MIN_S and bool(state.get()["settings"].get("handwriting", True))
            and hand.can_write(it["l2"], pack.get("lang", "")))


def _met(st: dict | None = None) -> set[str]:
    """The ids of every item the learner has been introduced to."""
    return {iid for iid, c in (st or state.get())["cards"].items() if c.get("reps")}


def _pos(o: dict) -> str:
    """A rough part of speech, from what the entry itself shows: "to eat" is a verb, "the house" /
    "la casa" a noun. Only used to prefer like with like among wrong options."""
    l1, l2 = str(o.get("l1", "")).lower(), str(o.get("l2", "")).lower()
    if l1.startswith("to "):
        return "v"
    if l1.startswith(("the ", "a ", "an ")) or l2.split(" ")[0] in _ARTICLES or l2.startswith("l'"):
        return "n"
    return ""


def glyph_class(it: dict) -> str:
    """The class a character is confused within: hiragana or katakana vowels / syllables / small-kana
    pairs, Hangul vowels / consonants / blocks, hanzi. A vowel's wrong options are vowels."""
    l2 = str(it.get("l2", ""))
    o = ord(l2[:1] or " ")
    if 0x3131 <= o <= 0x314E:
        return "ko-c"
    if 0x314F <= o <= 0x3163:
        return "ko-v"
    if 0xAC00 <= o <= 0xD7A3:
        return "ko-s"
    if 0x3041 <= o <= 0x30FF:
        kind = "hira" if o <= 0x309F else "kata"
        rom = _strip_accents(_norm(str(it.get("rom", ""))))
        return f"{kind}-{'v' if rom in ('a', 'i', 'u', 'e', 'o') else 'y' if len(l2) > 1 else 'c'}"
    return "han" if is_script(l2) else "abc"


def _distractors(it: dict, pack: dict, field: str, rng: random.Random, n: int = 3, met: set[str] | None = None) -> list[str]:
    """Plausible wrong options, from what the learner has met: first items already introduced (``met``:
    in this course or the other levels of its track; like with like), then the rest of the unit, then
    the rest of the course. A character is only ever set against characters already introduced or in
    its own unit, its own class first. Never another accepted answer of the item, nor another item
    with the same meaning."""
    met = _met() if met is None else met
    aside = _aside(state.get())                      # a card set aside is not shown as a wrong option either
    glyph = it["type"] == "glyph"
    accepted = {_norm(a) for a in _accepted(it)} if it["type"] in ("vocab", "phrase", "glyph", "cloze", "pin") else set()
    truth = {_norm(it[field])} | (accepted if field in ("l2", "answer", "rom") else set())
    mine, cls, same_l1 = _pos(it), glyph_class(it) if glyph else "", _norm(str(it.get("l1", "")))
    track, role = packs.track_of(pack["id"])
    family = [p for p in (packs.get(sid) for sid in track["stages"]) if p] if role == "stage" else [pack]
    known, same_unit, others, earlier = [], [], [], []            # (value, unlike): unlike sorts after like
    before = True                                    # units ahead of this item's own, in course order
    for p in family:
        for u in p["units"]:
            for o in u["items"]:
                if o["id"] == it["id"] or field not in o or o["id"] in aside:
                    continue
                if (o["type"] == "glyph") != glyph:
                    continue                               # characters are only ever confused with characters
                if field in ("l1", "l2") and (o["type"] == "cloze"
                                               or (o["type"] == "phrase") != (it["type"] == "phrase")):
                    continue
                # the same word under another gloss, a synonym, a homophone: each would be a second right answer
                if field == "l1" and (_norm(str(o.get("l2", ""))) in accepted or accepted & {_norm(a) for a in o.get("alt", [])}):
                    continue
                if field in ("l2", "rom") and not glyph and same_l1 and _norm(str(o.get("l1", ""))) == same_l1:
                    continue
                if glyph and _norm(str(o.get("rom", ""))) == _norm(str(it.get("rom", ""))):
                    continue
                row = (o[field], glyph_class(o) != cls if glyph else _pos(o) != mine)
                home = p is pack and u["id"] == it["unit"]
                if o["id"] in met:
                    known.append(row)
                elif home:
                    same_unit.append(row)
                elif glyph:
                    (earlier if before else others).append(row)
                elif p is pack:
                    others.append(row)
            if p is pack and u["id"] == it["unit"]:
                before = False
    target = _norm(it[field])

    def clashes(v: str) -> bool:
        # An option that contains the answer (or is contained in it) is a trick, not a test.
        nv = _norm(v)
        if glyph:
            return nv in truth or not nv              # "a" and "ka" are honest neighbours, not a trick
        return nv in truth or not nv or nv in target or target in nv

    out: list[str] = []
    pools = [known, same_unit, others]
    if glyph:
        # like with like across everything allowed (met or this unit) before any other class is used
        allowed = known + same_unit
        # (only when those cannot fill the options, e.g. a placement test into a unit with two kanji:
        # characters of the units before this one, which the course order has put first, then any)
        pools = [[r for r in allowed if not r[1]], [r for r in allowed if r[1]], earlier, others]
    if pack.get("personal") and field in ("l1", "l2") and len({v for v, _ in known + same_unit + others}) < 2 * n:
        vocab, other_pos = _course_vocab(pack, it, field, aside)      # a small deck borrows wrong options from the courses
        pools.append([(v, v in other_pos) for v in vocab])
    for pool in pools:
        unlike = {}
        for v, u in pool:
            unlike[v] = min(u, unlike.get(v, True))
        pool = [v for v in unlike if not clashes(v)]
        rng.shuffle(pool)
        # Like with like first (part of speech, class), then a similar length, so the answer does not stand out.
        pool.sort(key=lambda v: (unlike[v], abs(len(v) - len(it[field])) > max(8, len(it[field]))))
        for v in pool:
            if v not in out and not any(_norm(v) in _norm(o) or _norm(o) in _norm(v) for o in out):
                out.append(v)
            if len(out) >= n:
                return out
    return out


def _course_vocab(pack: dict, it: dict, field: str, skip=()) -> tuple[list[str], set[str]]:
    """Wrong options for a small personal deck: vocab from the courses in its language, and the set of
    those of another part of speech, where the English shows it ("to eat" is a verb, "house" is not).
    The opt-in swearing add-ons are never borrowed from: a learner who has not chosen them never sees them.
    ``skip``: the cards set aside, which are no one's wrong option."""
    is_verb = lambda o: str(o.get("l1", "")).lower().startswith("to ")      # noqa: E731
    want, lang = is_verb(it), str(pack.get("lang", "")).split("-")[0]
    pool, other = [], set()
    if not lang:
        return pool, other
    for p in packs.load_all().values():
        if p.get("personal") or p.get("kind") != "language" or str(p.get("lang", "")).split("-")[0] != lang \
                or p.get("addon") == "swear":
            continue
        for u in p["units"]:
            for o in u["items"]:
                if o["type"] == "vocab" and o.get(field) and o.get("l1") and o["id"] not in skip:
                    pool.append(o[field])
                    if is_verb(o) != want:
                        other.add(o[field])
    return pool, other


def _tone_hint(pack: dict, what: str = "") -> str:
    """Mandarin: say how a tone is typed. A syllable typed without its tone is marked wrong, so the
    instruction has to say so before the learner finds out the hard way."""
    if not str(pack.get("lang", "")).startswith("zh"):
        return ""
    return " (pinyin with its tone: nǐ or ni3)" if what == "glyph" else " (in characters, or pinyin with tones: nǐ hǎo or ni3 hao3)"


def _script_hint(pack: dict, l2: str) -> str:
    if not is_script(l2):
        return ""
    return _tone_hint(pack) or " (romanised, or in the script)"


_PINYIN = re.compile(r"(?:zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw])?(?:iang|iong|uang|ueng|ang|eng|ong|iao|ian|ing|uai|uan|ai|ei|ao|ou|an|en|er"
                     r"|ia|ie|iu|in|ua|uo|ui|un|ue|a|o|e|i|u)|r|ng|m")


def _pinyin_cuts(word: str) -> list[list[str]]:
    """Every way a run of pinyin letters splits into syllables ("xian" is xian or xi-an), as pinyin is
    spelled: a syllable with no initial starts with a, o or e (i and u are written y, w) and only at the
    start of the run (else an apostrophe parts it: Xī'ān), so rènao is rè-nao, never rèn-ao; ng and m
    stand alone; r alone is the erhua ending of a run (zhèr: zhè + r, for 这儿)."""
    plain = "".join(_strip_accents(ch)[:1] or ch for ch in word).lower()
    if len(plain) != len(word):
        return []
    out: list[list[str]] = []
    n = len(word)

    def spelled(i: int, j: int) -> bool:
        p = plain[i:j]
        if p in ("ng", "m"):
            return i == 0 and j == n
        if p == "r":
            return i > 0 and j == n
        if p[0] in "iu":
            return False
        return i == 0 or p[0] not in "aoe"

    def walk(i: int, got: list[str]) -> None:
        if len(out) >= 24:
            return
        if i == n:
            out.append(got)
            return
        for j in range(min(n, i + 6), i, -1):
            if _PINYIN.fullmatch(plain, i, j) and spelled(i, j):
                walk(j, got + [word[i:j]])

    walk(0, [])
    return out


def tile_roms(l2: str, rom: str, lang: str) -> list[str]:
    """The romanisation of each build tile of ``l2`` ("" where it cannot be told): the entry's own
    romanisation, word for word where the words line up; pinyin cut into one syllable per character;
    otherwise Revised Romanization (Korean) or the kana's own sound (Japanese), tile by tile."""
    tiles = _tiles(l2)
    lang = str(lang).split("-")[0]
    if lang not in ("zh", "ja", "ko") or not tiles:
        return []
    words = [w for w in _PUNCT.sub(" ", str(rom or "")).replace("’", "'").lower().split() if w.strip("'-")]
    if len(words) == len(tiles):
        return words
    if lang == "zh" and words:
        # one syllable per character: the apostrophe (wǎn'ān), the hyphen (dì-yī) and the spaces are sure cuts,
        # the rest is worked out
        ways: list[list[str]] = [[]]
        for chunk in (c for w in words for c in re.split(r"['-]", w) if c):
            cuts = _pinyin_cuts(chunk)
            ways = [a + b for a in ways for b in cuts][:200]
        fit = [w for w in ways if len(w) == len(tiles)]
        if len(fit) == 1 or (fit and all(f == fit[0] for f in fit)):
            return fit[0]
    if lang == "ko":
        from .lexicon import ko
        return [ko.romanise(t) if ko.hangul(t) else "" for t in tiles]
    if lang == "ja":
        from .lexicon import ja_rules
        kana = lambda t: all(0x3041 <= ord(ch) <= 0x30FF for ch in t)      # noqa: E731
        return [ja_rules.romaji(t, macrons=False) if kana(t) else "" for t in tiles]
    return [""] * len(tiles)


def _bank_roms(bank: list[str], sources: list[tuple[str, str]], lang: str) -> list[str]:
    """Romanisation under each tile of a bank: each tile takes it from the first source sentence
    (l2, rom) it appears in, so the answer's own words come first and decoys from where they were taken."""
    known: dict[str, str] = {}
    for l2, rom in sources:
        for t, r in zip(_tiles(l2), tile_roms(l2, rom, lang)):
            if r:
                known.setdefault(t, r)
    out = [known.get(t, "") for t in bank]
    return out if any(out) else []


def build_exercise(it: dict, mode: str, pack: dict, seed: int = 0, met: set[str] | None = None) -> dict:
    rng = random.Random(f"{it['id']}:{mode}:{seed}")
    ex: dict = {"item": it["id"], "course": pack["id"], "mode": mode, "type": it["type"],
                "unit": it["unit"], "lang": pack.get("lang", "")}

    def choices(field: str, truth: str) -> list[str]:
        opts = _distractors(it, pack, field, rng, met=met) + [truth]
        rng.shuffle(opts)
        if field == "l2":
            # Japanese: an option that has a kanji spelling shows it, with the kana as its reading
            kanji = {o["l2"]: o["l2_k"] for u in pack["units"] for o in u["items"] if o.get("l2_k") and o.get("l2") in opts}
            if kanji:
                ex["choices_k"] = kanji
        return opts

    if mode == "intro":
        ex["card"] = _public_item(it)
    elif mode == "listening":
        listening.exercise(ex, it, pack, seed)      # what to speak and what to ask; never an answer or the text
    elif mode == "choose_l1":
        ex.update(prompt=it["l2"], say=it["l2"], ask="What does this mean?", choices=choices("l1", it["l1"]))
        if it.get("rom"):
            ex["rom"] = it["rom"]
        if it.get("l2_k"):
            ex["prompt_k"] = it["l2_k"]      # the kanji spelling is the main line, the kana its reading
    elif mode == "glyph_choose":
        ex.update(prompt=it["l2"], say=it["l2"], ask="How is this read?", choices=choices("rom", it["rom"]), big=True)
    elif mode == "glyph_pick":
        ex.update(prompt=it["rom"], say=it["l2"], sub=it.get("l1", ""), ask="Which one is it?", choices=choices("l2", it["l2"]), big=True)
    elif mode == "glyph_type":
        ex.update(prompt=it["l2"], sub=it.get("l1", ""), ask="Type how it is read" + _tone_hint(pack, "glyph"), big=True)
    elif mode == "glyph_write":
        ex.update(prompt=it["rom"], say=it["l2"], sub=it.get("l1", ""), ask="Write it, stroke by stroke",
                  chars=hand.public(it["l2"], pack.get("lang", "")), credit=hand.credit(pack.get("lang", "")))
    elif mode == "choose_l2":
        ex.update(prompt=it["l1"], ask=f"Choose the {pack.get('language', 'translation')}", choices=choices("l2", it["l2"]))
    elif mode == "type_l2":
        ex.update(prompt=it["l1"], ask=f"Type it in {pack.get('language', 'the language')}"
                  + _script_hint(pack, it["l2"]))
    elif mode == "build_l2":
        words = _tiles(it["l2"])
        pool = [w for o in next(u for u in pack["units"] if u["id"] == it["unit"])["items"]
                if o["id"] != it["id"] and o.get("l2") for w in _tiles(o["l2"]) if w not in words]
        rng.shuffle(pool)
        bank = words + pool[:3]
        rng.shuffle(bank)
        unit_items = next(u for u in pack["units"] if u["id"] == it["unit"])["items"]
        roms = _bank_roms(bank, [(it["l2"], it.get("rom", ""))] + [(o["l2"], o.get("rom", "")) for o in unit_items if o.get("l2")],
                          pack.get("lang", ""))
        if roms:
            ex["bank_rom"] = roms
        # one unspaced word in a script is spelled out of its characters: that is not "a sentence"
        ask = "Build the sentence" if len(str(it["l2"]).split()) > 1 or not is_script(it["l2"]) or _PUNCT.search(it["l2"]) \
            else "Put its characters in order"
        ex.update(prompt=it["l1"], ask=ask, bank=bank)
    elif mode == "listen":
        ex.update(say=it["l2"], hint=it["l1"], ask="Type what you hear" + _script_hint(pack, it["l2"]))
    elif mode == "cloze_choose":
        ex.update(prompt=it["text"], sub=it.get("l1", ""), ask="Fill the blank",
                  choices=list(dict.fromkeys(_cloze_case(it, c) for c in choices("answer", it["answer"]))))
    elif mode == "cloze_type" and it["type"] == "vocab":     # a saved word, blanked in the sentence it was saved from
        ex.update(prompt=it["cloze"], sub=it["l1"], ask="Type the missing word"
                  + (" (romanised, or in the script)" if is_script(it["cloze_ans"]) else ""))
    elif mode == "cloze_type":
        ex.update(prompt=it["text"], sub=it.get("l1", ""), ask="Type the missing word")
    elif mode == "choose_term":
        ex.update(prompt=it["def"], ask="Which term is this?", choices=choices("term", it["term"]))
    elif mode == "choose_def":
        ex.update(prompt=it["term"], ask="Which definition fits?", choices=choices("def", it["def"]))
    elif mode == "mcq":
        opts = list(it["choices"])
        rng.shuffle(opts)
        ex.update(prompt=it["q"], choices=opts,
                  ask="Every option may be reasonable. Choose the BEST one" if it.get("best") else "Choose the best answer")
        if it.get("best"):
            ex["best"] = True
    elif mode == "multi":
        opts = list(it["choices"])
        rng.shuffle(opts)
        ex.update(prompt=it["q"], ask=f"Choose {len(it['answers'])}", choices=opts, pick=len(it["answers"]))
    elif mode in ("dialogue_build", "dialogue_type"):
        mine = set(my_lines(it))
        lines = []
        for i, ln in enumerate(it["lines"]):
            row = {"who": ln["who"], "l1": ln["l1"], "mine": i in mine, "index": i}
            if i in mine:
                if mode == "dialogue_build":
                    words = _tiles(ln["l2"])
                    # two decoy words from the rest of the conversation keep it honest
                    pool = [w for j, o in enumerate(it["lines"]) if j != i for w in _tiles(o["l2"]) if w not in words]
                    rng.shuffle(pool)
                    bank = words + pool[:2]
                    rng.shuffle(bank)
                    row["bank"] = bank
                    roms = _bank_roms(bank, [(ln["l2"], ln.get("rom", ""))] + [(o["l2"], o.get("rom", "")) for o in it["lines"]],
                                      pack.get("lang", ""))
                    if roms:
                        row["bank_rom"] = roms
            else:
                row["l2"] = ln["l2"]
                if ln.get("l2_k"):
                    row["l2_k"] = ln["l2_k"]     # shown as the main line, the kana under it (as on an item)
                if ln.get("rom"):
                    row["rom"] = ln["rom"]
            lines.append(row)
        ex.update(title=it["title"], scene=it["scene"], lines=lines,
                  ask="Arrange your reply" if mode == "dialogue_build" else "Reply from memory")
    elif mode.startswith("line:"):
        i = int(mode.split(":", 1)[1])
        prev = it["lines"][i - 1] if i > 0 else None
        title = str(it["title"]) + ("" if str(it["title"])[-1:] in ".?!…" else ".")       # "Where are you?" needs no full stop
        ex.update(prompt=it["lines"][i]["l1"],
                  ask=f"Say it in {pack.get('language', 'the language')}" + _script_hint(pack, it["lines"][i]["l2"]),
                  sub=(f"{title} They said: “{prev.get('l2_k') or prev['l2']}”" if prev else f"{title} You speak first."))
        if prev and prev.get("l2_k"):
            ex["sub_kana"] = prev["l2"]          # the reading of the kanji line just quoted
    elif mode in PIC_MODES:
        _pic_exercise(ex, it, mode, pack, rng)
    elif mode in hands.TYPES and it["type"] == mode:
        hands.exercise(ex, it, rng)          # what the page shows; never an answer
    elif mode == "order":
        steps = list(it["steps"])
        for _ in range(8):                       # never hand over the answer already in order
            rng.shuffle(steps)
            if steps != it["steps"]:
                break
        ex.update(prompt=it["q"], ask="Put these in order", steps=steps)
    if it["type"] == "pin" and mode not in PIC_MODES and mode != "intro":
        _pic_lit(ex, it, mode, pack)
    return ex


def _truth(it: dict, mode: str) -> str:
    return {"choose_l1": it.get("l1"), "choose_l2": it.get("l2"), "cloze_choose": it.get("answer"),
            "glyph_choose": it.get("rom"), "glyph_pick": it.get("l2"),
            "choose_term": it.get("term"), "choose_def": it.get("def"),
            "pic_drag": it.get("l2"), "pic_tap": str(it.get("n", "")),
            "mcq": it["choices"][it["answer"]] if it["type"] == "mcq" else None}.get(mode) or ""


HANDS_TYPES = hands.TYPES           # the hands-on questions of the certificate courses (hands.py; cli.py reads commands)
LIST_MODES = ("multi", "order", "dialogue_build", "dialogue_type", *HANDS_TYPES)      # answered with a list of strings
_MODES = {"multi": {"multi"}, "order": {"order"}, "dialogue": {"dialogue_build", "dialogue_type"},
          **{t: {t} for t in HANDS_TYPES},
          "vocab": {"choose_l1", "choose_l2", "build_l2", "type_l2", "listen"},
          "phrase": {"choose_l1", "choose_l2", "build_l2", "type_l2", "listen"},
          "cloze": {"cloze_choose", "cloze_type"},
          "glyph": {"glyph_choose", "glyph_pick", "glyph_type"},
          "concept": {"choose_term", "choose_def"},
          "mcq": {"mcq"},
          "listening": set(),      # graded question by question in listening.py, which then calls answer() itself
          "pin": {"pic_drag", "pic_tap", "type_l2"}}


def my_lines(it: dict) -> list[int]:
    """Indexes of the learner's lines in a dialogue."""
    return [i for i, ln in enumerate(it["lines"]) if ln["who"] == it["you"]]


def check_line(it: dict, index: int, answer: str) -> dict:
    """Grade one of the learner's lines in a dialogue (no scheduling)."""
    if it["type"] != "dialogue" or index not in my_lines(it):
        return {"correct": False, "flag": None, "expected": "", "error": "not one of your lines"}
    ln = it["lines"][index]
    # Japanese: the line written with kanji (l2_k) is as good an answer as the kana, as on an item
    res = check_typed(answer if isinstance(answer, str) else "",
                      [ln["l2"], *([ln["l2_k"]] if ln.get("l2_k") else []), *ln.get("alt", []), *([ln["rom"]] if ln.get("rom") else [])])
    if ln.get("l2_k") and res["expected"] == ln["l2"]:
        res["expected_k"] = ln["l2_k"]           # shown as the main line, ``expected`` (kana) under it
    return res


def line_view(ln: dict) -> dict:
    """One dialogue line as the page shows it: kana, its kanji spelling if it has one, romanisation, meaning."""
    out = {"l2": ln["l2"], "l1": ln["l1"], "rom": ln.get("rom", "")}
    if ln.get("l2_k"):
        out["l2_k"] = ln["l2_k"]
    return out


def truth_list(it: dict) -> list[str]:
    """The keyed answer of a multi (any order), order (this order) or dialogue (your lines) item; of a hands-on
    question, the answer in the shape the page sends it (hands.key)."""
    if it["type"] in HANDS_TYPES:
        return hands.key(it)
    if it["type"] == "dialogue":
        return [it["lines"][i]["l2"] for i in my_lines(it)]
    return [it["choices"][i] for i in it["answers"]] if it["type"] == "multi" else list(it["steps"])


def expected_text(it: dict) -> str:
    """The right answer as a learner reads it, for a list that names it (the mistakes, sure but wrong, a unit's
    page): as a session's verdict says it. Never an index into the choices."""
    t = it["type"]
    if t in HANDS_TYPES:
        return hands.answer_text(it)
    if t == "mcq":
        return str(it["choices"][it["answer"]])
    if t in ("multi", "order", "dialogue"):
        return {"multi": " + ", "order": " → ", "dialogue": " / "}[t].join(truth_list(it))
    if t == "glyph":
        return it.get("rom") or it.get("l1", "")
    if t == "cloze":
        return fill_cloze(it)
    if t == "concept":
        return it.get("def", "")
    return str(it.get("l2") or it.get("l1") or "")


def check(it: dict, mode: str, answer) -> dict:
    """Grade one answer for an item in a mode -> {correct, flag, expected}.

    ``answer`` is a string, or for multi/order items a list of strings."""
    if mode.startswith("line:") and it["type"] == "dialogue":
        # one line of a dialogue asked on its own (placement tests and mock tests)
        try:
            return check_line(it, int(mode.split(":", 1)[1]), answer)
        except ValueError:
            return {"correct": False, "flag": None, "expected": "", "error": "bad mode"}
    if mode == "cloze_type" and it["type"] == "vocab" and it.get("cloze"):
        # a saved word in its own sentence: the form as it was met, no typo forgiven (as in any cloze)
        return check_typed(answer if isinstance(answer, str) else "",
                           [it["cloze_ans"], *([it["cloze_rom"]] if it.get("cloze_rom") else [])], slips=False)
    if it["type"] == "glyph" and mode == "glyph_write":     # drawn strokes, replayed and matched here (hand.py)
        return hand.check(it, answer, (packs.get(it.get("pack", "")) or {}).get("lang", ""))
    if it["type"] == "glyph" and mode == "glyph_self":      # "I wrote it on paper": a self-report, Hard at best
        return {**hand.check_self(answer), "expected": it["l2"]}
    if it["type"] == "listening" and mode == "listening":   # the tally of its questions, made by listening.answer
        return listening.check(it, answer)
    if it["type"] in HANDS_TYPES:                           # every part graded, right only when all are (hands.py)
        if mode != it["type"]:
            return {"correct": False, "flag": None, "expected": "", "error": "bad mode"}
        return hands.check(it, answer)
    if mode not in _MODES[it["type"]]:
        return {"correct": False, "flag": None, "expected": "", "error": "bad mode"}
    if it["type"] == "dialogue":
        mine = my_lines(it)
        given = list(answer) if isinstance(answer, (list, tuple)) else []
        results = [check_line(it, idx, given[k] if k < len(given) and isinstance(given[k], str) else "") for k, idx in enumerate(mine)]
        right = sum(1 for r in results if r["correct"])
        flagged = any(r["flag"] for r in results)
        # A conversation is passed when every line lands; most of them is a shaky pass.
        ok = right == len(mine) or right / len(mine) >= 0.6
        return {"correct": ok, "flag": None if right == len(mine) and not flagged else ("slips" if ok else None),
                "expected": " / ".join(truth_list(it)), "expected_list": truth_list(it),
                "lines": [{k: r[k] for k in ("correct", "expected", "expected_k") if k in r} for r in results]}
    if mode in LIST_MODES:
        # Choices come from the server, so they are compared exactly: "a::b" is not "a:b".
        given = [str(a).strip() for a in answer] if isinstance(answer, (list, tuple)) else []
        want = [str(a).strip() for a in truth_list(it)]
        ok = sorted(given) == sorted(want) if mode == "multi" else given == want
        return {"correct": ok, "flag": None, "expected": (" + " if mode == "multi" else " → ").join(truth_list(it)),
                "expected_list": truth_list(it)}
    answer = answer if isinstance(answer, str) else ""
    if mode in ("type_l2", "listen", "cloze_type", "build_l2", "glyph_type"):
        return check_typed(answer, _accepted(it), slips=mode != "cloze_type")
    truth = _truth(it, mode)
    if mode == "cloze_choose":
        # the options are shown in the case the blank calls for (_cloze_case), so case is not what is graded
        truth = _cloze_case(it, truth)
        return {"correct": _norm(answer) == _norm(truth), "flag": None, "expected": truth}
    return {"correct": answer.strip() == str(truth).strip(), "flag": None, "expected": truth}


def _explain(it: dict) -> dict:
    out = {}
    if it["type"] in ("mcq", "multi", "order", *HANDS_TYPES):
        out["why"] = it.get("why", "")
        if it.get("whys"):
            # per-choice reasons, keyed by the choice text (the choices are shuffled when asked)
            out["whys"] = {str(c): str(w) for c, w in zip(it["choices"], it["whys"])}
    elif it["type"] == "dialogue":
        out["dialogue"] = [{"who": ln["who"], **line_view(ln), "mine": ln["who"] == it["you"]} for ln in it["lines"]]
    elif it["type"] == "concept":
        out["why"] = f"{it['term']} — {it['def']}"
    else:
        for k in ("l1", "l2", "l2_k", "rom", "note", "ex", "ex_k", "ex_rom", "ex_l1"):
            if it.get(k):
                out[k] = it[k]
        if it["type"] == "cloze":
            out["l2"] = fill_cloze(it)
        if it["type"] == "pin":
            out["pin"] = {"n": it["n"], "x": it["x"], "y": it["y"]}
    return out


# ---------------------------------------------------------------------------
# picture lessons: each pin of a picture is its own card (type "pin"); a session
# shows a picture's new pins together as one drag-the-words exercise
# ---------------------------------------------------------------------------
PIC_MODES = ("pic_drag", "pic_tap")
PIC_DECOYS = 2          # spare word chips on a drag exercise, when the picture has other pins


def _pin_mode(reps: int, rung: int | None = None) -> str:
    """New: put the words on the picture. Then tap the pin a word names, until that has gone right once
    (``rung``: right first answers so far). Then type it."""
    rung = reps if rung is None else rung
    return "pic_drag" if reps == 0 else "pic_tap" if rung <= 1 else "type_l2"


def _pic_view(it: dict) -> dict:
    """What the client needs to show a pin's picture: a known id only (packs checked the file exists)."""
    return {"id": it["picture"], "src": f"/art/pic_{it['picture']}.webp", "title": it.get("picture_title", "")}


def _pic_siblings(it: dict, pack: dict) -> list[dict]:
    """Every pin of the same picture item, in picture order (but for the pins set aside: neither their words
    nor their places are shown with another pin)."""
    unit = next((u for u in pack["units"] if u["id"] == it["unit"]), None)
    aside = _aside(state.get())
    return [o for o in (unit or {}).get("items", [])
            if o["type"] == "pin" and o.get("group") == it["group"] and (o["id"] == it["id"] or o["id"] not in aside)]


def _pic_chips(targets: list[dict], sibs: list[dict], rng: random.Random) -> list[dict]:
    """The word chips: one per target pin, plus a couple of the picture's other words as decoys."""
    ids = {t["id"] for t in targets}
    spare = [o for o in sibs if o["id"] not in ids]
    rng.shuffle(spare)
    chips = [{"l2": o["l2"], **({"rom": o["rom"]} if o.get("rom") else {})} for o in targets + spare[:PIC_DECOYS]]
    rng.shuffle(chips)
    return chips


def _pic_exercise(ex: dict, it: dict, mode: str, pack: dict, rng: random.Random) -> None:
    sibs = _pic_siblings(it, pack) or [it]
    ex["picture"] = _pic_view(it)
    if mode == "pic_tap":
        ex.update(prompt=it["l2"], say=it["l2"], ask="Tap the place this word names",
                  pins=[{"n": o["n"], "x": o["x"], "y": o["y"]} for o in sibs])
        if it.get("rom"):
            ex["rom"] = it["rom"]
    else:       # pic_drag: one pin here; group_pictures() merges a picture's pins into one exercise
        ex.update(ask="Put each word on its place in the picture",
                  pins=[{"item": it["id"], "n": it["n"], "x": it["x"], "y": it["y"]}],
                  chips=_pic_chips([it], sibs, rng))


def _pic_lit(ex: dict, it: dict, mode: str, pack: dict) -> None:
    """A pin asked in a typed form: the picture with that one pin lit."""
    ex["picture"] = _pic_view(it)
    ex["pins"] = [{"n": it["n"], "x": it["x"], "y": it["y"], "lit": True}]
    if mode == "type_l2":
        ex["ask"] = f"Name the lit place in {pack.get('language', 'the language')}" + (
            " (romanised, or in the script)" if is_script(it["l2"]) else "")
        if re.match(r"^(?:(?:el|la|los|las|le|les) |l')", it["l2"]):
            ex["sub"] = "With its article: the article is part of the word."


def group_pictures(exercises: list[dict], seed: int = 0) -> list[dict]:
    """Merge the drag exercises of one picture into a single exercise (where the first one
    was), and its pins' introductions into one labelled picture just before it. Each pin stays
    its own item: the merged exercise lists them in ``pins`` and every pin is answered (and
    scheduled) on its own."""
    index = packs.item_index()
    groups: dict[str, list[dict]] = {}
    for ex in exercises:
        if ex["mode"] == "pic_drag":
            groups.setdefault(index[ex["item"]]["group"], []).append(ex)
    if not groups:
        return exercises
    group_of = {ex["item"]: g for g, exs in groups.items() for ex in exs}
    out: list[dict] = []
    done: set[str] = set()
    for ex in exercises:
        g = group_of.get(ex["item"])
        if g is None or ex["mode"] not in ("intro", "pic_drag"):
            out.append(ex)          # another item, or a pin's later practice (tapped, typed): left where it is
            continue
        if ex["mode"] == "intro" or g in done:
            continue            # folded into the picture's own intro and exercise
        done.add(g)
        pins = sorted((index[e["item"]] for e in groups[g]), key=lambda o: o["n"])
        first = pins[0]
        pack = packs.get(first["pack"])
        rng = random.Random(f"{g}:pic_drag:{seed}")
        view = _pic_view(first)
        base = {"item": first["id"], "course": pack["id"], "type": "pin", "unit": first["unit"],
                "lang": pack.get("lang", ""), "group": g}
        if any(e.get("new") for e in groups[g]):
            out.append({**base, "mode": "intro", "new": True,
                        "card": {"type": "picture", "picture": view, "title": view["title"],
                                 "pins": [{"n": o["n"], "x": o["x"], "y": o["y"], "l2": o["l2"], "l1": o["l1"],
                                           **({"rom": o["rom"]} if o.get("rom") else {})} for o in pins]}})
        out.append({**base, "mode": "pic_drag", "new": any(e.get("new") for e in groups[g]), "picture": view,
                    "ask": "Put each word on its place in the picture",
                    "pins": [{"item": o["id"], "n": o["n"], "x": o["x"], "y": o["y"]} for o in pins],
                    "chips": _pic_chips(pins, _pic_siblings(first, pack), rng)})
    return out


def issued_items(exercises: list[dict]) -> list[str]:
    """The item ids a list of exercises asks (a merged picture asks each of its pins)."""
    out: list[str] = []
    for ex in exercises:
        if ex["mode"] == "intro":
            continue
        out += [p["item"] for p in ex["pins"]] if ex["mode"] == "pic_drag" and ex.get("pins") else [ex["item"]]
    return out


def answer_picture(placements, *, session: str | None = None, retry: bool = False,
                   now: float | None = None) -> dict:
    """Grade a whole drag-the-words picture: ``placements`` is [{item, answer}], one per pin.
    Each pin goes through ``answer`` on its own, so scheduling and pay are exactly those of
    any other item: only a pin the session issued, and only its first answer, counts."""
    now = now or time.time()
    if not isinstance(placements, list) or not 1 <= len(placements) <= 16:
        return {"ok": False, "error": "a picture has 1-16 pins"}
    index = packs.item_index()
    rows: list[tuple[str, str]] = []
    for p in placements:
        iid = p.get("item") if isinstance(p, dict) else None
        if not isinstance(iid, str) or (index.get(iid) or {}).get("type") != "pin" or any(iid == r[0] for r in rows):
            return {"ok": False, "error": "unknown or repeated pin"}
        given = p.get("answer")
        rows.append((iid, given[:200] if isinstance(given, str) else ""))
    if len({index[i]["group"] for i, _ in rows}) != 1:
        return {"ok": False, "error": "those pins are not one picture"}
    results = []
    for iid, given in rows:
        r = answer(iid, "pic_drag", given, retry=retry, session=session, now=now)
        if not r.get("ok"):
            return r
        results.append({"item": iid, "n": index[iid]["n"], "correct": r["correct"], "expected": r["expected"],
                        "given": given, "explain": r["explain"], "next_days": r.get("next_days")})
    right = sum(1 for r in results if r["correct"])
    return {"ok": True, "pins": results, "right": right, "total": len(results),
            "correct": right == len(results)}


# ---------------------------------------------------------------------------
# sessions
# ---------------------------------------------------------------------------
def _due_cards(st: dict, course_ids: list[str], now: float, light: bool = True) -> list[tuple[dict, dict]]:
    eod = end_of_day(st, now)
    aside = _aside(st)
    out = []
    for cid in course_ids:
        pack = packs.get(cid)
        for u in pack["units"]:
            for it in u["items"]:
                c = st["cards"].get(it["id"])
                if c and c.get("reps") and c["due"] <= eod and it["id"] not in aside:      # (set aside: not due, whatever its date)
                    out.append((it, c))
    out.sort(key=lambda p: p[1]["due"])
    from . import pace      # the last day before an exam in its final week, and the exam day: a light day for that course
    return pace.light(st, out, day_of(st, now)) if light else out


BACKLOG_SESSIONS = 10     # more reviews due than this many sessions hold, at the learner's session size: a large backlog


def big_backlog(st: dict, now: float, due: int | None = None) -> dict | None:
    """A large backlog, as after a long absence: more reviews are due, over everything studied, than
    ``BACKLOG_SESSIONS`` sessions hold at the learner's session size, for each course studied (200 a course at the
    default 20). While there is one
    a session holds no new items (``build_session``), the overview offers none, and Home says so with how many
    sessions the backlog is; only what the learner asks for with "Learn more today" is still offered.
    ``due``: the reviews due over everything studied, when the caller has counted them.
    -> {due, size, sessions, limit} or None."""
    size = int(min(max(int(st["settings"]["session_size"]), 5), 60))
    enrolled = _enrolled(st)
    if due is None:
        due = len(_due_cards(st, enrolled, now))
    # per course studied (a language's levels and add-ons are one): five languages at eight new a day bring
    # some hundreds of reviews every morning, which is an ordinary day and not a backlog
    studied = len({(packs.track_of(c)[0] or {}).get("id") or c for c in enrolled}) or 1
    limit = BACKLOG_SESSIONS * size * studied
    if due <= limit:
        return None
    return {"due": due, "size": size, "sessions": -(-due // size), "limit": limit}


def _asked_halves(st: dict, now: float, course: str) -> int:
    """What is left today of the extra new items the learner asked for in a course or track ("Learn more
    today"), in halves of a place (as ``_fit`` counts an allowance)."""
    t = track_for(course)
    keys, used = ((t["id"], *t["stages"]), t["stages"]) if t else ((course,), (course,))
    from . import pace
    if pace.final_on(st, keys[0], day_of(st, now)):
        return 0                # the final week: none, even asked for
    extra = st.get("extra_new", {}).get(day_of(st, now), {})
    return max(0, 2 * sum(int(extra.get(k, 0)) for k in keys) - _used_halves(st, now, *used))


def _asked_new(st: dict, now: float, course: str) -> tuple[int, int]:
    """Behind a large backlog, the new items a course still has on offer today: only what is left of what the
    learner asked for, and for a language only in its current level -> (items, how many are characters)."""
    asked = _asked_halves(st, now, course)
    t = track_for(course)
    if not asked or (t and track_state(st, t, now)["current"] != course):
        return 0, 0
    got, _, chars = _fit(st, packs.get(course), asked)
    return len(got), chars


def _new_items(st: dict, pack: dict, limit: int, halves: int | None = None, ok=None) -> list[dict]:
    """Next unseen items, in order, from the first unit that still has any (one unit per session, so its
    notes frame what is taught): at most ``limit``, and no more than ``halves`` of session room covers
    (a character of a script unit takes half the room of anything else)."""
    return _fit(st, pack, 2 * limit if halves is None else halves, limit, one_unit=True, ok=ok)[0]


def _echo_mode(it: dict, pack: dict) -> str | None:
    """The form a new item comes back in later in the same session, one step up from the first choice:
    built from tiles when it is a sentence, otherwise typed (a picture's pin: tapped). Unscheduled practice."""
    t = it["type"]
    if t in ("vocab", "phrase"):
        return "build_l2" if len(_tiles(it["l2"])) >= 3 and not pack.get("personal") else "type_l2"
    return {"glyph": "glyph_type", "cloze": "cloze_type", "pin": "pic_tap"}.get(t)


def _miss(st: dict, iid: str, given, now: float) -> None:
    """Remember a wrong answer until it has been put right."""
    m = st.setdefault("mistakes", {})
    shown = " / ".join(str(g) for g in given) if isinstance(given, (list, tuple)) else str(given or "")
    if isinstance(given, dict):
        shown = "(handwriting)"
    it = packs.item_index().get(iid)
    if it and it["type"] in HANDS_TYPES:
        shown = hands.given_text(it, given) or "No answer"
    m[iid] = {"n": min(9, m.get(iid, {}).get("n", 0) + 1), "ts": now, "given": shown[:200]}
    if len(m) > 2000:
        for old in sorted(m, key=lambda k: m[k]["ts"])[:len(m) - 2000]:
            m.pop(old, None)
    from . import games                      # the minigames keep their own log of misses (games.py); nothing else reads it
    games.note_miss(st, iid, given, now)


def _unmiss(st: dict, iid: str) -> None:
    m = st.setdefault("mistakes", {})
    if iid in m:
        m[iid]["n"] -= 1
        if m[iid]["n"] <= 0:
            m.pop(iid, None)


def mistakes(course: str | None = None, limit: int = 40, studied: bool = True) -> dict:
    """What you have got wrong and not yet put right, worst first: of the courses being studied (``studied``), the
    same set Home counts and the mistakes session asks. A course stopped keeps its mistakes in the save, and they are
    back if it is studied again (a finished test's review reads its own course's with ``studied=False``)."""
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        rows = []
        aside = _aside(st)
        enrolled = set(_enrolled(st)) if studied else None
        for iid, m in st.get("mistakes", {}).items():
            it = index.get(iid)
            if not it or (course and it["pack"] != course) or iid in aside:      # (set aside: not owed until it is brought back)
                continue
            if enrolled is not None and it["pack"] not in enrolled:
                continue
            pack = packs.get(it["pack"])
            rows.append({"item": iid, "course": pack["title"], "n": m["n"], "ts": m["ts"], "given": m["given"],
                         # a character is asked by its shape and answered by its sound
                         "prompt": (it["l2"] if it["type"] == "glyph" else "") or it.get("q") or it.get("l1") or it.get("term")
                                   or it.get("title") or it.get("text", ""),
                         "expected": expected_text(it)})
            if it["type"] == "dialogue":             # a conversation: your lines, with kanji where the pack gives them
                mine = [it["lines"][i] for i in my_lines(it)]
                if any(ln.get("l2_k") for ln in mine):
                    rows[-1]["expected_k"] = " / ".join(ln.get("l2_k") or ln["l2"] for ln in mine)
            elif it.get("l2_k") and rows[-1]["expected"] == it["l2"]:
                rows[-1]["expected_k"] = it["l2_k"]
        from . import prompts                # sure, but wrong (prompts.py): first, and said
        sure = prompts.marked()
        for r in rows:
            if r["item"] in sure:
                r["sure"] = True
        rows.sort(key=lambda r: (r["item"] not in sure, -r["n"], -r["ts"]))
        return {"ok": True, "count": len(rows), "items": rows[:limit]}


def build_special(kind: str, course: str | None = None, now: float | None = None) -> dict:
    """An off-schedule session with a purpose: 'mistakes' (put right what you got wrong) or
    'listen' (hear it, type it). Nothing here reschedules a card."""
    now = now or time.time()
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        ids = _course_ids(st, course)
        seed = int(now // 60)
        rng = random.Random(seed)
        picked: list[tuple[dict, str]] = []
        aside = _aside(st)
        if kind == "mistakes":
            ms = st.get("mistakes", {})
            from . import prompts            # sure, but wrong (prompts.py) first
            sure = prompts.marked()
            for iid in sorted(ms, key=lambda k: (k not in sure, -ms[k]["n"], -ms[k]["ts"])):
                it = index.get(iid)
                if it and it["pack"] in ids and iid not in aside:
                    pack = packs.get(it["pack"])
                    card = st["cards"].get(iid)
                    hard = _typed_mode(it, rng) if pack["kind"] == "language" and it["type"] != "dialogue" else _mode_for(it, card, pack)
                    picked.append((it, hard))
                if len(picked) >= 15:
                    break
        elif kind == "sure":
            # the "Sure, but wrong" list on Progress (prompts.py), exactly: practice only, so nothing here takes a
            # card off that list (only two right answers at its reviews do)
            from . import prompts
            marks = prompts._rec(st)["sure_wrong"]
            if not marks:
                return {"ok": False, "exercises": [], "notes": [], "practice": True, "kind": kind, "courses": ids, "session": "",
                        "error": "No card is on that list now. A card goes on it when you were sure of an answer and it "
                                 "was wrong, and leaves it after two right answers at its reviews."}
            for iid in sorted(marks, key=lambda k: -marks[k]["ts"]):
                it = index.get(iid)
                if it and it["pack"] in ids and iid not in aside:
                    picked.append((it, _mode_for(it, st["cards"].get(iid), packs.get(it["pack"]))))
                if len(picked) >= 30:                # the 30 the list shows
                    break
        elif kind == "listen":
            pool = [(c, index[iid]) for iid, c in st["cards"].items() if iid in index and c.get("reps") and index[iid]["pack"] in ids
                    and iid not in aside
                    and index[iid]["type"] in ("vocab", "phrase") and packs.get(index[iid]["pack"])["kind"] == "language"]
            # hardest for the ear first: longer phrases you know least well
            pool.sort(key=lambda t: (fsrs.retrievability(max(0.0, (now - t[0]["last"]) / fsrs.DAY), t[0]["s"]), -len(t[1]["l2"])))
            picked = [(it, "listen") for _, it in pool[:PRACTICE_SIZE]]
        elif kind == "read":
            return _build_reading(st, course, seed, now)
        else:
            return {"ok": False, "error": "unknown session"}
        exs = [build_exercise(it, mode, packs.get(it["pack"]), seed) for it, mode in picked]
        rng.shuffle(exs)
        for i, ex in enumerate(exs):
            ex["n"] = i
            ex["new"] = False
        sid = _open_session(st, [ex["item"] for ex in exs], True, now) if exs else ""
        if sid:
            st["sessions"][sid]["kind"] = kind
        state.save()
        return {"ok": bool(exs), "exercises": exs, "notes": [], "practice": True, "kind": kind, "courses": ids, "session": sid,
                "error": None if exs else ("No mistakes are waiting." if kind == "mistakes"
                                           else "None of the cards on that list is in a course you are studying." if kind == "sure"
                                           else "Learn some words first; listening practice draws on what you know.")}


def _build_reading(st: dict, course: str | None, seed: int, now: float) -> dict:
    """The reading version of the listening add-on, for a device with no voice for the language: the next
    conversation (one that is due, else the next new one that is open and passes the gate) with its text
    shown and the same questions. A practice session: the listening card is neither made nor moved, so
    the conversation is still heard for the first time once a voice is installed."""
    pack = packs.get(course or "")
    if not pack or pack.get("addon") != "listen":
        return {"ok": False, "error": "unknown course", "exercises": []}
    track, role = packs.track_of(pack["id"])
    hold = talk_hold(st, pack, track, role)
    due = [it for it, _ in _due_cards(st, [pack["id"]], now) if it["type"] == "listening"]
    last = listening._block(st).get("read")
    fresh = _fit(st, pack, 10 ** 6, hold["open"] if hold else None, ok=listen_gate(st, pack))[0]
    # a conversation already read is not offered again at once: the next one, then round again
    order = due + fresh
    pick = next((it for it in order if it["id"] != last), order[0] if order else None)
    if not pick:
        return {"ok": False, "exercises": [], "practice": True, "kind": "read",
                "error": "No conversation is open yet. They open as the course teaches their words."}
    ex = build_exercise(pick, "listening", pack, seed)
    listening.exercise(ex, pick, pack, seed, reading=True)
    ex["n"], ex["new"] = 0, False
    sid = _open_session(st, [pick["id"]], True, now)
    st["sessions"][sid]["kind"] = "read"
    listening.opened(st, sid, [ex], reading=True)
    st["listen"]["read"] = pick["id"]
    state.save()
    return {"ok": True, "exercises": [ex], "notes": [], "practice": True, "kind": "read", "courses": [pack["id"]], "session": sid}


def _open_session(st: dict, items: list[str], practice: bool, now: float) -> str:
    """Remember what a session issued, so only those items — once each — are
    scheduled and paid, and the session can be closed exactly once."""
    sessions = st.setdefault("sessions", {})
    for old in sorted(sessions, key=lambda k: sessions[k]["started"])[:-5]:
        sessions.pop(old, None)
    sid = uuid.uuid4().hex[:12]
    sessions[sid] = {"started": now, "practice": practice, "items": {i: 0 for i in items},
                     "n": 0, "c": 0, "done": False}
    return sid


def _listen_due(due: list[tuple[dict, dict]], voices: set[str] | None) -> list[tuple[dict, dict]]:
    """The due cards a session may draw on: a conversation is left out when its language has no voice on
    this device, and one session holds at most ``listening.PER_SESSION`` of them (the rest stay due)."""
    out, n = [], 0
    for it, card in due:
        if it["type"] == "listening":
            if (voices is not None and listening.stem(packs.get(it["pack"])) not in voices) or n >= listening.PER_SESSION:
                continue
            n += 1
        out.append((it, card))
    return out


def build_session(course: str | None = None, size: int | None = None, now: float | None = None,
                  voices: list[str] | None = None) -> dict:
    """``voices``: the languages (es, ja, ...) this device has a local voice for, as the page reports
    them; None (tests, scripts) means "not said", and every listening item may be issued."""
    now = now or time.time()
    voices = None if voices is None else {str(v)[:8].lower() for v in voices}
    with state.LOCK:
        st = state.get()
        ids = _course_ids(st, course)
        if not ids:
            return {"ok": False, "error": "no course", "exercises": []}
        size = int(min(max(int(size or st["settings"]["session_size"]), 5), 60))
        due = _listen_due(_due_cards(st, ids, now), voices)
        backlog = len(due)
        reviews = due[:size]    # (on an exam's light day, _due_cards already holds only what that day may ask)
        # Review debt comes first: when the backlog is deep, hold new material back. Deep is this session's own
        # queue (more than two sessions of it) or a large backlog over everything studied (``big_backlog``: the
        # learner has been away). What the learner asked for today ("Learn more today") is offered all the same.
        room = size - len(reviews)
        new_budget = max(room, min(5, size // 4))
        deep = backlog > 2 * size or bool(big_backlog(st, now, None if course else backlog))
        seed = int(now // 60)
        met = _met(st)
        exercises: list[dict] = []
        for it, card in reviews:
            pack = packs.get(it["pack"])
            exercises.append(build_exercise(it, _mode_for(it, card, pack), pack, seed, met))
        random.Random(seed).shuffle(exercises)          # interleave courses and units
        new_exs: list[tuple[dict, dict]] = []
        unit_notes: list[dict] = []
        lines = _lines(ids)
        per_line = max(1, new_budget // len(lines))
        fresh: list[tuple[str, dict]] = []
        for line in lines:
            t = track_for(line[0])
            # the line's room for new items (in halves); behind a deep backlog, only what the learner asked for today
            fit = min(2 * new_budget, _asked_halves(st, now, line[0])) if deep else 2 * per_line
            if fit <= 0:
                continue
            if t:
                # A track: only its current stage introduces; when that stage runs out of new
                # items here, the next stage begins in the same session if there is room.
                # (room is counted in halves: a character of a script unit takes half a place)
                room_left, ts = fit, track_state(st, t, now)
                for cid in line:
                    if room_left <= 0 or ts["new_left"].get(cid, 0) <= 0:
                        continue
                    pack = packs.get(cid)
                    got = _new_items(st, pack, ts["new_left"][cid], room_left)
                    fresh += [(cid, it) for it in got]
                    room_left -= sum(_cost(it, next(u for u in pack["units"] if u["id"] == it["unit"])) for it in got)
                    if len(got) < ts["unseen"][cid] or room_left <= 0:
                        break                  # this stage still has items to introduce: stay in it
            else:
                pack = packs.get(line[0])
                stats = course_stats(st, pack, now, voices)
                limit = stats["new_left"]
                if pack.get("addon") == "listen":      # one new conversation a session, fewer when some are due in it
                    limit = min(limit, 1, max(0, listening.PER_SESSION - sum(1 for it, _ in reviews if it["type"] == "listening")))
                fresh += [(line[0], it) for it in _new_items(st, pack, limit, fit, ok=listen_gate(st, pack))]
        # wrong options are drawn from what has been met: the words introduced in this session count
        met |= {it["id"] for _, it in fresh}
        echoes: dict[str, dict] = {}
        for cid, it in fresh:
            pack = packs.get(cid)
            # A new conversation is read through once (the whole exchange, both parts) before it is rehearsed.
            if it["type"] not in ("mcq", "multi", "order", "listening", *HANDS_TYPES):      # (a conversation to hear is never read first)
                new_exs.append((build_exercise(it, "intro", pack, seed, met),
                                build_exercise(it, _mode_for(it, None, pack), pack, seed, met)))
            else:
                new_exs.append((None, build_exercise(it, _mode_for(it, None, pack), pack, seed, met)))
            again = _echo_mode(it, pack) if pack["kind"] == "language" else None
            if again and again != new_exs[-1][1]["mode"] and len(echoes) < ECHO_MAX:
                # each new item comes back once more in this session, one form up: practice, never scheduled
                echoes[it["id"]] = {**build_exercise(it, again, pack, seed, met), "echo": True}
            unit = next(u for u in pack["units"] if u["id"] == it["unit"])
            first_time = not any((st["cards"].get(x["id"]) or {}).get("reps") for x in unit["items"])
            if first_time and not any(n["unit"] == unit["id"] for n in unit_notes):
                unit_notes.append({"unit": unit["id"], "course": cid, "title": unit["title"],
                                   "goal": unit.get("goal", ""), "notes": unit.get("notes", "")})
        # Weave new items in: a couple of warm-up reviews, then introduce in small
        # batches of 3 (meet three, then get tested on those three, shuffled).
        # The second look at a batch (its echoes) comes after the next batch has been met and tested, so
        # something else always sits in between; the last batch's comes at the very end.
        woven = exercises[:2]
        rest = exercises[2:]
        owed: list[dict] = []
        for i in range(0, len(new_exs), 3):
            batch = new_exs[i:i + 3]
            woven += [intro for intro, test in batch if intro and test["type"] != "dialogue"]
            model = {test["item"]: intro for intro, test in batch if intro and test["type"] == "dialogue"}
            tests = [test for _, test in batch]
            random.Random(seed + i).shuffle(tests)
            for test in tests:
                if test["item"] in model:
                    woven.append(model[test["item"]])      # a conversation: read it, then play your part at once
                woven.append(test)
            woven += rest[:2]
            rest = rest[2:]
            woven += owed
            owed = [echoes[test["item"]] for test in tests if test["item"] in echoes]
        woven += rest + owed
        for i, ex in enumerate(woven):
            ex["n"] = i
            ex["new"] = ex["mode"] == "intro" or not (st["cards"].get(ex["item"]) or {}).get("reps")
        woven = group_pictures(woven, seed)
        for i, ex in enumerate(woven):
            ex["n"] = i
        sid = _open_session(st, issued_items(woven), False, now)
        listening.opened(st, sid, woven)
        from . import prompts      # prompts.py: a new certificate unit's pre-questions, on its note
        prompts.offer(st, unit_notes, {it["id"] for _, it in fresh}, seed, met)
        state.save()
        return {"ok": True, "exercises": woven, "notes": unit_notes, "due_total": backlog,
                "reviews": len(reviews), "new": len(new_exs), "courses": ids,
                "session": sid, "practice": False, "prompts": prompts.session_view(st)}


def build_practice(course: str | None = None, now: float | None = None) -> dict:
    """Off-schedule practice of the weakest known items. Never reschedules."""
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        ids = _course_ids(st, course)
        index = packs.item_index()
        aside = _aside(st)
        known = []
        for iid, c in st["cards"].items():
            it = index.get(iid)
            if it and c.get("reps") and it["pack"] in ids and it["type"] != "listening" and iid not in aside:
                known.append((fsrs.retrievability(max(0.0, (now - c["last"]) / fsrs.DAY), c["s"]), it, c))
        from . import prompts                # sure, but wrong (prompts.py) first, then the weakest
        sure = prompts.marked()
        known.sort(key=lambda t: (t[1]["id"] not in sure, t[0]))
        seed = int(now // 60)
        exs = []
        for _, it, c in known[:PRACTICE_SIZE]:
            pack = packs.get(it["pack"])
            exs.append(build_exercise(it, _mode_for(it, c, pack), pack, seed))
        random.Random(seed).shuffle(exs)
        for i, ex in enumerate(exs):
            ex["n"] = i
            ex["new"] = False
        sid = _open_session(st, [ex["item"] for ex in exs], True, now) if exs else ""
        state.save()
        return {"ok": bool(exs), "exercises": exs, "notes": [], "practice": True, "courses": ids,
                "session": sid, "error": None if exs else "nothing learned yet"}


def answer(item_id: str, mode: str, given, *, retry: bool = False, practice: bool = False,
           claim: bool = False, session: str | None = None, now: float | None = None, sure: bool | None = None) -> dict:
    """Grade one answer; schedule the card (first attempt only).

    With ``session`` (always, over HTTP) the server decides what counts: only an
    item that session issued, and only its first answer, is scheduled.
    Anything else is graded for feedback but changes nothing."""
    now = now or time.time()
    it = packs.item_index().get(item_id)
    if not it:
        return {"ok": False, "error": "unknown item"}
    res = check(it, mode, given)
    if res.get("error"):
        return {"ok": False, "error": res["error"]}
    with state.LOCK:
        st = state.get()
        out_of_it = item_id in _aside(st)       # set aside: the answer is marked, and nothing is scheduled, logged or counted
        if session is not None:
            rec = st.get("sessions", {}).get(session)
            if not rec:
                return {"ok": False, "error": "This session has expired. Start a new one."}
            practice = bool(rec["practice"])
            if rec["done"] or out_of_it or rec["items"].get(item_id, 1):
                retry = True                    # not issued, already answered, set aside, or session closed
            else:
                rec["items"][item_id] = 1
                rec["n"] += 1
                rec["c"] += 1 if res["correct"] else 0
        retry = retry or out_of_it
        card = st["cards"].get(item_id)
        was_new = not (card or {}).get("reps")
        out = {"ok": True, "correct": res["correct"], "flag": res["flag"], "expected": res["expected"],
               "explain": _explain(it)}
        if "expected_list" in res:
            out["expected_list"] = res["expected_list"]
        for k in ("parts", "typed"):                 # a hands-on question: each part, right or wrong (cli: each line typed)
            if k in res:
                out[k] = res[k]
        if mode.startswith("line:") and it["type"] == "dialogue":
            out["line"] = line_view(it["lines"][int(mode.split(":", 1)[1])])     # the one line asked, to show as the pair
        from . import prompts                # prompts.py: "Why?" before the reason (the page folds the reasons)
        if prompts.fold(st, it, bool(res["correct"]), sure):
            out["fold"] = True
        if not retry and not practice and clock.wrong(st, now):
            # The date reads wrong (clock.py): the answer is checked like a practice one, and nothing is
            # scheduled against that date. Home says what to check.
            practice, out["held"] = True, True
        if (not retry and not practice and session is not None and (card or {}).get("reps")
                and float(card.get("last", 0)) > float(rec.get("started", now))):
            # scheduled by another session (another tab) since this one was built: a card is reviewed once a moment,
            # never twice; this answer is practice
            practice, out["elsewhere"] = True, True
        if not retry:
            if res["correct"]:
                _unmiss(st, item_id)
            elif not practice and it["type"] != "listening":     # a conversation is not a fact to "put right"
                _miss(st, item_id, given, now)
        if retry or practice:
            if practice and not retry:
                state.save()
            return out
        if not res["correct"]:
            grade = fsrs.AGAIN
        elif res["flag"]:
            grade = fsrs.HARD
        elif claim and was_new and mode in ("type_l2", "cloze_type", "glyph_type"):
            grade = fsrs.EASY       # "I already know this" — and proved it by typing it cold
        else:
            grade = fsrs.GOOD
        grade, said = prompts.regrade(st, it, bool(res["correct"]), sure, grade, session, now)    # sure / not sure (prompts.py)
        if said:
            out["sure_said"] = said
        new_card = _review(st, card, grade, now)
        # right first answers: the exercise ladder (_mode_for). A conversation counts as understood on Good only.
        # (a right answer the learner said was a guess, prompts.GUESS, is not counted as known: no rung)
        new_card["ok"] = _rung(card) + (1 if res["correct"] and not (it["type"] == "listening" and res["flag"]) and said != prompts.GUESS else 0)
        new_card.pop("placed", None)         # the typed check after a placement skip has now been made
        st["cards"][item_id] = new_card
        d = _day(st, now)
        d["answers"] += 1
        d["correct"] += 1 if res["correct"] else 0
        typed = mode in ("type_l2", "listen", "cloze_type", "dialogue_type", "glyph_type", "glyph_write")
        d["typed"] = d.get("typed", 0) + (1 if typed and res["correct"] else 0)
        if it["pack"] not in d["courses"]:
            d["courses"].append(it["pack"])
        if was_new:
            d["new"] += 1
            d["new_by_course"][it["pack"]] = d["new_by_course"].get(it["pack"], 0) + 1
            unit = next((u for u in (packs.get(it["pack"]) or {}).get("units", []) if u["id"] == it["unit"]), None)
            if unit and _cost(it, unit) == 1:      # a character of a script unit takes half a place of the day's allowance
                hb = d.setdefault("half_by_course", {})
                hb[it["pack"]] = hb.get(it["pack"], 0) + 1
        else:
            d["reviews"] += 1
            from . import standing           # the review pass rate per course, on Progress (standing.py)
            standing.note(st, it["pack"], day_of(st, now), bool(res["correct"]))
        out["next_days"] = max(0, round((new_card["due"] - now) / fsrs.DAY))
        if session is not None:              # the first scheduled answer of each day: the days it counts for (finish_session)
            ats = rec.setdefault("ats", [])
            if not ats or day_of(st, ats[-1]) != day_of(st, now):
                ats.append(now)
            if not rec["practice"]:      # the most one session had answered: a day it reached the count is marked
                d["most"] = max(d.get("most", 0), rec["n"])    # even if the session is lost to a restart (overview)
        clock.touch(st, now)
        state.save()
        return out


def finish_session(answers: int = 0, correct: int = 0, secs: int = 0, practice: bool = False,
                   session: str | None = None, now: float | None = None) -> dict:
    """Close a session: a counted one joins the study streak.

    A session counts when you answered at least ``MIN_SESSION_ANSWERS`` items,
    or finished everything it offered, however little the schedule had for you."""
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        when = [now]        # the instants the session counts for: its first and last scheduled answers, not Continue
        if session is not None:
            rec = st.get("sessions", {}).get(session)
            if not rec:
                return {"ok": False, "error": "This session has expired.", "counted": False, "events": []}
            if rec["done"]:
                return {"ok": True, "counted": False, "already": True, "events": [],
                        "due_left": len(_due_cards(st, _enrolled(st), now)), "streak": streak.get(st)["n"]}
            rec["done"] = True
            if rec.get("ats"):
                # answered at 23:50, Continue pressed at 00:02: the session and its time go to the day of its first
                # answer, and the streak marks each day its answers were given (the day records hold them there)
                when = sorted(min(float(t), now) for t in rec["ats"])
        d = _day(st, when[0])
        if session is not None:
            answers, correct, practice = rec["n"], rec["c"], bool(rec["practice"])
            complete = answers >= 1 and all(rec["items"].values())      # did everything this session offered
        else:
            # Library callers (tests, scripts): never trust more than the day's own tally.
            answers = min(int(answers), d["answers"]) if not practice else int(answers)
            correct = min(int(correct), answers)
            complete = False
        d["secs"] = d.get("secs", 0) + int(min(max(secs, 0), 3 * 3600))
        enrolled = _enrolled(st)
        due_left = len(_due_cards(st, enrolled, now))
        new_left = sum(course_stats(st, packs.get(c), now)["new_left"] for c in enrolled)
        all_done = answers >= 1 and due_left == 0 and new_left == 0
        held = not practice and bool(clock.wrong(st, now))       # the date reads wrong: the day is not counted against it
        counted = (not practice) and not held and (answers >= MIN_SESSION_ANSWERS or complete or all_done)
        if counted:
            d["sessions"] += 1
        events = [e for t in when for e in streak.mark_study_day(st, t, now)] if counted else []
        if held:
            events = [{"kind": "info", "text": "The date on this device looks wrong, so nothing in this session was "
                                               "rescheduled and the day was not counted. Home says what to check."}]
        state.save()
        # ``problem``: the save that is failing now, if one is: the summary says so (nothing is lost while the app stays open)
        return {"ok": True, "counted": counted, "due_left": due_left, "new_left": new_left,
                "events": events, "streak": streak.get(st)["n"], "held": held,
                "problem": state.take_error() if state.unsaved() else ""}


def learn_more(course: str, n: int = 5, now: float | None = None) -> dict:
    """Grant extra new items today for one course or track (the learner's explicit choice).
    For a track (or any stage of it) the extra goes to the track's one allowance."""
    now = now or time.time()
    t = track_for(course)
    if not t and not packs.get(course):
        return {"ok": False, "error": "unknown course"}
    course = t["id"] if t else course
    with state.LOCK:
        st = state.get()
        day = day_of(st, now)
        from . import pace
        if pace.final_on(st, course, day):
            return {"ok": False, "error": "The final week before your exam is on for this course: no new items until "
                                          "the exam. To learn more, turn the final week off on Tests."}
        st["extra_new"] = {day: st.get("extra_new", {}).get(day, {})}      # drop older days
        cur = st["extra_new"][day].get(course, 0)
        st["extra_new"][day][course] = min(cur + int(min(max(n, 1), 20)), 40)
        state.save()
        return {"ok": True, "extra": st["extra_new"][day][course]}


# ---------------------------------------------------------------------------
# tests (mock exams / checkpoints)
# ---------------------------------------------------------------------------
def _apportion(weights: dict[str, float], n: int, available: dict[str, int]) -> dict[str, int]:
    """Largest-remainder split of n questions across domains, capped by supply."""
    total = sum(weights.values()) or 1
    raw = {k: n * w / total for k, w in weights.items()}
    out = {k: min(int(v), available.get(k, 0)) for k, v in raw.items()}
    order = sorted(raw, key=lambda k: raw[k] - int(raw[k]), reverse=True)
    guard = 0
    while sum(out.values()) < n and guard < 10 * len(order) + 10:
        k = order[guard % len(order)]
        if out[k] < available.get(k, 0):
            out[k] += 1
        guard += 1
    return out


TEST_TYPES = ("mcq", "multi", "order")
FULL_HANDS = (3, 5)       # a full-length mock opens with this many hands-on questions (as CompTIA's exams do), when the course has them
QUICK_HANDS = 1           # and a quick test with one


def _test_pool(pack: dict, skip=()) -> dict[str, list[dict]]:
    """A mock's questions by exam domain. ``skip``: the cards set aside, which no test asks."""
    by_dom: dict[str, list[dict]] = {}
    for u in pack["units"]:
        for it in u["items"]:
            if it["type"] in TEST_TYPES and it["id"] not in skip:
                by_dom.setdefault(u["domain"], []).append(it)
    return by_dom


def _hands_pool(pack: dict, skip=()) -> list[dict]:
    """The course's hands-on questions (tests and mocks ask them; placement never does), but for those set aside."""
    return [it for u in pack["units"] for it in u["items"] if it["type"] in HANDS_TYPES and it["id"] not in skip]


def item_domain(it: dict, unit: dict) -> str:
    """The exam domain an item counts toward: its own (a hands-on question may name one), else its unit's."""
    return str(it.get("domain") or unit.get("domain") or "")


def _draw_cert(pack: dict, n_q: int, full: bool, rng: random.Random, skip=()) -> list[tuple[dict, str]]:
    """A mock's questions: its hands-on questions first (FULL_HANDS of them in a full-length mock, QUICK_HANDS in a quick
    test, when the course has them), then the rest, shuffled. The split across domains follows the exam weights
    over the whole test: a hands-on question takes a place of its own domain's share. ``skip``: the cards set aside."""
    by_dom = _test_pool(pack, skip)
    pool = _hands_pool(pack, skip)
    k = min(len(pool), rng.randint(*FULL_HANDS) if full else QUICK_HANDS, n_q)
    picked = rng.sample(pool, k) if k else []
    unit_of = {u["id"]: u for u in pack["units"]}
    took: dict[str, int] = {}
    for it in picked:
        d = item_domain(it, unit_of[it["unit"]])
        took[d] = took.get(d, 0) + 1
    weights = {str(d["id"]): float(d["weight"]) for d in pack["exam"]["domains"]}
    split = _apportion(weights, n_q, {d: len(by_dom.get(d, [])) + took.get(d, 0) for d in weights})
    rest = {d: max(0, split[d] - took.get(d, 0)) for d in split}
    over = sum(rest.values()) + k - n_q          # (only when hands-on questions outnumber a domain's share)
    while over > 0 and any(rest.values()):
        rest[max(rest, key=lambda d: rest[d])] -= 1
        over -= 1
    chosen = [(it, it["type"]) for dom, n in rest.items() for it in rng.sample(by_dom.get(dom, []), n)]
    rng.shuffle(chosen)
    return [(it, it["type"]) for it in picked] + chosen


def readiness(st: dict, pack: dict, now: float) -> dict:
    """Are you ready for the real exam? Deliberately strict: the whole course
    met, memory holding, and the last three mock exams all above the in-app
    pass mark (which is set above the real exam's).

    The memory tick is about the whole course, as the other three are: the chance of recalling an item now, averaged
    over every item of the course, an item not met yet counting as 0. (Averaged over the items met alone, four items
    answered a minute ago ticked it for a course of a thousand.) So it cannot be ticked before 85% of the course
    has been met, and the number on the page grows as the course is learned."""
    stats = course_stats(st, pack, now)
    met_all = stats["total"] > 0 and stats["seen"] >= stats["total"]
    coverage = 100 if met_all else min(99, round(100 * stats["seen"] / max(stats["total"], 1)))
    memory = round(stats["strength"] * stats["seen"] / max(stats["total"], 1))
    recent = [t for t in st["tests"] if t["course"] == pack["id"]][-3:]
    full = [t for t in st["tests"] if t["course"] == pack["id"] and t.get("full")]
    need = pack["exam"]["pass_pct"]
    checks = [
        {"label": "Met every item in the course", "ok": met_all, "detail": f"{coverage}% covered"},
        {"label": "Memory strength at 85% or better over the whole course", "ok": stats["total"] > 0 and memory >= 85,
         "detail": f"{memory}% now" if met_all else f"{memory}% now (an item not met yet counts as 0)"},
        {"label": f"Last three mock exams all {need}% or better", "ok": len(recent) == 3 and all(t["pct"] >= need for t in recent),
         "detail": ", ".join(f"{t['pct']}%" for t in recent) or "no mock exams yet"},
        {"label": "Passed a full-length mock", "ok": any(t["passed"] for t in full),
         "detail": f"best {max((t['pct'] for t in full), default=0)}%" if full else "not attempted"},
    ]
    return {"ready": all(c["ok"] for c in checks), "checks": checks}


def _typed_mode(it: dict, rng: random.Random) -> str:
    """The typed-from-memory form of a language item (one line, for a dialogue)."""
    if it["type"] == "cloze":
        return "cloze_type"
    if it["type"] == "glyph":
        return "glyph_type"
    if it["type"] == "dialogue":
        return f"line:{rng.choice(my_lines(it))}"
    return "type_l2"


def _checkpoint_name(pack: dict) -> str:
    """A language course as its checkpoint test names it: a level by the language and the level ("Spanish A1"),
    an add-on by its whole name, not its first word ("Spanish Picture lessons", "Spanish Swearing & slang"),
    any other course by its title ("My words (Spanish)")."""
    head, dash, tail = str(pack["title"]).partition(" — ")
    if not dash:
        return head
    _, role = packs.track_of(pack["id"])
    return f"{head} {pack['level']}" if role == "stage" and pack.get("level") else f"{head} {tail}"


def test_info(course: str, now: float | None = None) -> dict:
    now = now or time.time()
    pack = packs.get(course)
    if not pack:
        return {"ok": False, "error": "unknown course"}
    if pack.get("addon") == "listen":
        return {"ok": False, "error": "The listening conversations have no test: each one is its own."}
    with state.LOCK:
        st = state.get()
        full = None
        ready_for_exam = None
        hands_n = 0                      # the hands-on questions a mock can open with
        aside = _aside(st)               # (a card set aside is in no test: not asked, not counted as there to ask)
        if pack["kind"] == "cert":
            pool = sum(len(v) for v in _test_pool(pack, aside).values())
            ex = pack["exam"]
            n = min(ex["questions"], pool)
            ready, need = pool >= 10, ""
            minutes, pass_pct = ex["minutes"], ex["pass_pct"]
            name = f"{ex['name']} mock exam"
            if ex.get("full") and pool >= ex["full"]["questions"]:
                full = {"questions": ex["full"]["questions"], "minutes": ex["full"]["minutes"]}
            ready_for_exam = readiness(st, pack, now)
            hands_n = len(_hands_pool(pack, aside))
        else:
            seen = sum(1 for u in pack["units"] for it in u["items"]
                       if (st["cards"].get(it["id"]) or {}).get("reps") and it["id"] not in aside)
            n = 20
            ready = seen >= 20
            need = "" if ready else f"Learn {20 - seen} more item{'' if 20 - seen == 1 else 's'} to unlock the checkpoint test."
            minutes, pass_pct = 10, 80
            name = f"{_checkpoint_name(pack)} checkpoint test"
        from . import mock      # (the history lines: a test's summary, and whether it opens as a review: mock.py)
        history = [mock.brief(t) for t in st["tests"] if t["course"] == course][-8:]
        # where the marks are being lost, over the last three tests
        agg: dict[str, list] = {}
        for t in history[-3:]:
            for d in t.get("domains", []):
                a = agg.setdefault(d["id"], [d["title"], 0, 0])
                a[1] += d["right"]
                a[2] += d["total"]
        weak = sorted(({"title": v[0], "pct": round(100 * v[1] / v[2]), "total": v[2]} for v in agg.values() if v[2] >= 3), key=lambda x: x["pct"])
        return {"ok": True, "course": course, "name": name, "questions": n, "minutes": minutes,
                "pass_pct": pass_pct, "ready": ready, "need": need, "history": history, "full": full,
                "readiness": ready_for_exam, "best": max((t["pct"] for t in history), default=None), "weak": weak[:3],
                "hands": hands_n, "left": _left_open(st, course, now)}


def _left_open(st: dict, course: str, now: float) -> list[dict]:
    """The tests of a course left unfinished (a reload, a closed tab) and still in time, newest first. A forward-only
    mock's answers are on the server (``mock.step``), so it can be continued from the next question
    (``resume_test``); an ordinary mock's answers were only on the page, so it is just said not to have been marked."""
    out = []
    for tid, t in st.get("open_tests", {}).items():
        left = t["started"] + t["minutes"] * 60 - now
        if t.get("course") == course and left > 0:
            out.append({"test": tid, "forward": bool(t.get("forward")), "full": bool(t.get("full")),
                        "answered": len(t.get("got") or []), "total": len(t["items"]), "secs_left": int(left),
                        "started": t["started"]})
    return sorted(out, key=lambda x: -x["started"])


def resume_test(test_id: str, now: float | None = None) -> dict:
    """Continue a forward-only mock left by a reload: its questions as they were asked (the same seed), from the next
    one in turn, with the time it has left. Its answers so far are on the server and stay as they were given."""
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        t = st.get("open_tests", {}).get(test_id)
        if not t:
            return {"ok": False, "error": "That test is no longer open."}
        if not t.get("forward"):
            return {"ok": False, "error": "Only a forward-only test can be continued: this one's answers were not kept."}
        left = t["started"] + t["minutes"] * 60 - now
        if left <= 0:
            return {"ok": False, "error": "That test's time has run out."}
        pack = packs.get(t["course"])
        index = packs.item_index()
        if not pack or any(iid not in index for iid, _ in t["items"]):
            return {"ok": False, "error": "That test's course has changed."}
        qs = []
        for i, (iid, mode) in enumerate(t["items"]):
            ex = build_exercise(index[iid], mode, pack, t["seed"])
            ex["n"] = i
            qs.append(ex)
        name = test_info(t["course"], now).get("name", "")
    return {"ok": True, "test": test_id, "name": name + (" (full length)" if t.get("full") else ""),
            "minutes": t["minutes"], "pass_pct": t["pass_pct"], "questions": qs, "full": bool(t.get("full")),
            "forward": True, "from": len(t.get("got") or []), "secs_left": int(left)}


def start_test(course: str, full: bool = False, now: float | None = None, forward: bool = False) -> dict:
    """``forward``: an exam-shaped full mock, forward only (mock.py): each answer is final once given."""
    now = now or time.time()
    info = test_info(course, now)
    if not info.get("ok") or not info["ready"]:
        return {"ok": False, "error": info.get("need") or info.get("error") or "not ready"}
    if full and not info.get("full"):
        return {"ok": False, "error": "This course has no full-length mock yet."}
    pack = packs.get(course)
    n_q = info["full"]["questions"] if full else info["questions"]
    minutes = info["full"]["minutes"] if full else info["minutes"]
    rng = random.Random()
    with state.LOCK:
        st = state.get()
        chosen: list[tuple[dict, str]] = []
        aside = _aside(st)
        if pack["kind"] == "cert":
            chosen = _draw_cert(pack, n_q, bool(full), rng, aside)      # (already in order: the hands-on questions first)
        else:
            seen = [it for u in pack["units"] for it in u["items"]
                    if (st["cards"].get(it["id"]) or {}).get("reps") and it["id"] not in aside]
            for it in rng.sample(seen, n_q):
                chosen.append((it, _typed_mode(it, rng)))
            rng.shuffle(chosen)
        tid = uuid.uuid4().hex[:12]
        seed = rng.randrange(1 << 30)
        qs = []
        for i, (it, mode) in enumerate(chosen):
            ex = build_exercise(it, mode, pack, seed)
            ex["n"] = i
            qs.append(ex)
        opens = st["open_tests"]
        for old in sorted(opens, key=lambda k: opens[k]["started"])[:-3]:
            opens.pop(old, None)
        opens[tid] = {"course": course, "started": now, "minutes": minutes, "full": bool(full),
                      "pass_pct": info["pass_pct"], "items": [(it["id"], mode) for it, mode in chosen],
                      "seed": seed, **({"forward": True, "got": []} if full and forward else {})}   # (mock.py)
        state.save()
        return {"ok": True, "test": tid, "name": info["name"] + (" (full length)" if full else ""), "minutes": minutes,
                "pass_pct": info["pass_pct"], "questions": qs, "full": bool(full), "forward": bool(full and forward)}


def abandon_test(test_id: str) -> dict:
    """Drop an in-flight test without recording or grading anything."""
    with state.LOCK:
        st = state.get()
        found = st["open_tests"].pop(test_id, None) is not None
        state.save()
        return {"ok": True, "abandoned": found}


def submit_test(test_id: str, answers: list, now: float | None = None, secs: list | None = None, flags: list | None = None) -> dict:
    """``secs``: the seconds each question was on screen, ``flags``: the questions flagged for review (as the page
    kept them; mock.py cleans both). A forward-only mock is marked on the answers it was given one by one."""
    now = now or time.time()
    from . import mock          # every question of a finished test is kept for its review (mock.py)
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        test = st["open_tests"].pop(test_id, None)
        if not test:
            return {"ok": False, "error": "unknown or already submitted test"}
        answers, secs, flags = mock.given(test, answers, secs, flags)
        kept: list = []
        pack = packs.get(test["course"])
        overtime = now - test["started"] > test["minutes"] * 60 + 30
        held = bool(clock.wrong(st, now))          # the date reads wrong (clock.py): marked, but no card is moved by it
        by_dom: dict[str, list[int]] = {}
        review = []
        right = 0
        for i, (iid, mode) in enumerate(test["items"]):
            it = index.get(iid)
            if not it:
                continue
            raw = answers[i] if i < len(answers) else None
            given = ([str(a) for a in raw] if isinstance(raw, (list, tuple)) else "") if mode in LIST_MODES \
                else (str(raw) if isinstance(raw, str) else "")
            res = check(it, mode, given)
            ok = bool(res["correct"]) and bool(given)
            shown = (" + " if mode == "multi" else " → ").join(given) if isinstance(given, list) else given
            if it["type"] in HANDS_TYPES:
                shown = hands.given_text(it, given)
            right += ok
            unit = next(u for u in pack["units"] if u["id"] == it["unit"])
            dom = item_domain(it, unit) or unit["title"]
            by_dom.setdefault(dom, [0, 0])
            by_dom[dom][0] += ok
            by_dom[dom][1] += 1
            kept.append(mock.row(iid, mode, given, ok, secs, flags, i, dom))
            review.append({"n": i, "correct": ok, "given": shown, "expected": res["expected"], **mock.marks(kept[-1]),
                           **({"expected_k": res["expected_k"]} if res.get("expected_k") else {}),
                           "prompt": it.get("q") or it.get("l1") or it.get("text", "")
                                     or (it["lines"][int(mode.split(":", 1)[1])]["l1"] if mode.startswith("line:") else ""),
                           "explain": _explain(it), **{k: res[k] for k in ("parts", "typed") if k in res}})
            # A wrong answer on something you have studied sends it back to the review
            # queue. Unanswered questions and items you have not met yet change nothing:
            # a test must never mark material as learned or punish a timeout.
            # (A card set aside while the test was open is marked like the rest, and its own data is left alone.)
            card = st["cards"].get(iid)
            live = iid not in _aside(st)
            if not ok and given and live and card and card.get("reps") and not held:
                st["cards"][iid] = _review(st, card, fsrs.AGAIN, now)
                clock.touch(st, now)
            if not ok and given and live:
                _miss(st, iid, given, now)              # the missed-questions bank
        total = len(test["items"]) or 1
        pct = round(100 * right / total)
        passed = pct >= test["pass_pct"] and not overtime
        titles = {str(d["id"]): d["title"] for d in (pack.get("exam") or {}).get("domains", [])}
        domains = [{"id": k, "title": titles.get(k, k), "right": v[0], "total": v[1],
                    "pct": round(100 * v[0] / v[1])} for k, v in by_dom.items()]
        summary = {"id": test_id, "course": test["course"], "ts": now, "pct": pct, "passed": passed,
                   "right": right, "total": total, "overtime": overtime, "full": bool(test.get("full")),
                   "domains": [{"id": d["id"], "title": d["title"], "right": d["right"], "total": d["total"]} for d in domains]}
        st["tests"] = mock.trim((st["tests"] + [{**summary, **mock.detail(test, kept)}])[-200:])      # (the detail: mock.py)
        events = [{"kind": "good" if passed else "info",
                   "text": f"Test passed with {pct}%." if passed else f"Test attempt: {pct}%. "
                           + ("The date on this device looks wrong, so no review was moved. Home says what to check." if held
                              else "What you missed is back in your review queue.")}]
        state.save()
        return {"ok": True, **summary, "domains": sorted(domains, key=lambda d: d["id"]),
                "review": review, "pass_pct": test["pass_pct"], "events": events, "held": held,
                "times": mock.times(kept, titles), "forward": bool(test.get("forward"))}


# ---------------------------------------------------------------------------
# placement: find the learner's level when they start a course, then skip ahead
# ---------------------------------------------------------------------------
PLACEMENT_PER_UNIT = {"language": 3, "cert": 2}
PLACEMENT_MAX_QUESTIONS = 60          # per course, and per stage of a track (a longer stage of a track gets enough to finish it)
PLACEMENT_TRACK_MAX = 150             # over a whole track (it walks on into the next stage) ...
PLACEMENT_TRACK_MORE = 60             # ... and this many more for each stage of the walk tested out of from first unit to last
PLACEMENT_ONE_UNIT = {"language": 6, "cert": 5}   # testing out of ONE unit (its page): more questions than a walk asks of a unit
PLACEMENT_RUN = 6                     # right answers in a row after which a language unit is asked two first, not three
# A certificate test stops when this many units in a row drew a blank (not one right answer: the same six answers in
# a row as PLACEMENT_RUN) and no unit has been known so far. Once a unit is known the test goes on to sample every
# unit: a certificate's units are not a ladder (its domains come round again), so a blank stretch says nothing
# about the units after it.
PLACEMENT_BLANK = PLACEMENT_RUN // PLACEMENT_PER_UNIT["cert"]


def _track_cap(pl: dict) -> int:
    """The questions the whole walk may take: it grows with every stage passed, so a learner who keeps passing can
    walk from the stage they start at to C1 in one sitting. A learner who stops passing stops as before (two units
    failed in a row, or a stage not known from first unit to last), so a beginner's test is no longer."""
    return PLACEMENT_TRACK_MAX + PLACEMENT_TRACK_MORE * pl.get("stages_done", 0)


def _stage_cap(pack: dict) -> int:
    """The questions one stage may take. A stage of a track may need more than the cap to be tested out of
    from first unit to last (B1 of Japanese has 24 units, 72 questions), and a stage cut short can never lead
    on into the next one; so a track's stage gets at least enough for every unit. A language test still stops
    after two units failed in a row, and the whole walk still stops at PLACEMENT_TRACK_MAX."""
    if not track_for(pack["id"]):
        return PLACEMENT_MAX_QUESTIONS
    return max(PLACEMENT_MAX_QUESTIONS, PLACEMENT_PER_UNIT[pack["kind"]] * len(pack["units"]))


def _placement_pool(pack: dict, unit: dict, skip=()) -> list[dict]:
    """What placement may ask of a unit. Never a hands-on question: those are met in study, then in tests.
    Never a card set aside (``skip``)."""
    items = [it for it in unit["items"] if it["id"] not in skip]
    if pack["kind"] == "language":
        return items
    return [it for it in items if it["type"] in TEST_TYPES] or [it for it in items if it["type"] not in HANDS_TYPES]


def _placement_skip(pl: dict, skip=()) -> None:
    """Move past the units placement has nothing to ask of (a unit of hands-on questions): they are studied as they come.
    A unit whose every card is set aside has nothing left to know: it is passed over as known, so it does not stop a
    track's test from walking on into the next level."""
    pack = packs.get(pl["stages"][pl["si"]])
    while pl["su"] < len(pack["units"]) and not _placement_pool(pack, pack["units"][pl["su"]], skip):
        if all(it["id"] in skip for it in pack["units"][pl["su"]]["items"]):
            pl["stage_passed"] += 1
        pl["su"] += 1
        pl["unit"] += 1


def _placement_block(st: dict, pl: dict) -> list[dict]:
    """The next unit's questions: the hardest format for each sampled item. A language unit is asked three; after a
    run of right answers (``PLACEMENT_RUN``) the first two only, the third kept back (``spare``): two right pass the
    unit and none right fail it, as they would have with the third asked; one right, and the third is asked next
    (``_placement_top_up``). Passing a unit still takes two right answers of the same three questions."""
    pack = packs.get(pl["stages"][pl["si"]])
    unit = pack["units"][pl["su"]]
    rng = random.Random(f"{pl['seed']}:{unit['id']}")
    pool = _placement_pool(pack, unit, _aside(st))
    per = (PLACEMENT_ONE_UNIT if pl.get("only") else PLACEMENT_PER_UNIT)[pack["kind"]]
    picks = rng.sample(pool, min(per, len(pool)))
    block = []
    for it in picks:
        if it["type"] in ("cloze", "vocab", "phrase", "dialogue", "pin", "glyph"):
            mode = _typed_mode(it, rng)          # a glyph is read cold: see it, type its sound
        elif it["type"] == "concept":
            mode = "choose_term"
        else:
            mode = it["type"]
        ex = build_exercise(it, mode, pack, pl["seed"])
        block.append(ex)
    pl.pop("spare", None)
    if pack["kind"] == "language" and pl.get("run", 0) >= PLACEMENT_RUN and len(block) > 2 and not pl.get("only"):
        pl["spare"] = [(ex["item"], ex["mode"]) for ex in block[2:]]
        block = block[:2]
    pl["block"] = [(ex["item"], ex["mode"]) for ex in block]
    return block


def _placement_top_up(pl: dict, right: int, proven: set[str]) -> list[dict]:
    """The question kept back from a unit asked two first, when one of the two was right: it decides the unit."""
    pack = packs.get(pl["stages"][pl["si"]])
    iid, mode = pl.pop("spare")[0]
    pl["top"] = {"right": right, "proven": sorted(proven)}
    pl["block"] = [(iid, mode)]
    return [build_exercise(packs.item_index()[iid], mode, pack, pl["seed"])]


def _placement_units(pl: dict) -> int:
    """How many units the test can ask about, over the whole walk: never a unit placement has nothing to ask of (hands-on
    questions only), and in a course that is not a track no further than its question cap reaches (60 questions at
    two a unit are 30 units, however many the course has), nor one whose every card is set aside (it is passed over,
    ``_placement_skip``). The counter and the result count against this."""
    n, skip = 0, _aside(state.get())
    for cid in pl["stages"]:
        pack = packs.get(cid)
        per, cap, asked = PLACEMENT_PER_UNIT[pack["kind"]], _stage_cap(pack), 0
        for u in pack["units"]:
            pool = len(_placement_pool(pack, u, skip))
            if pool and asked < cap:
                n += 1
                asked += min(per, pool)
    return n


def _placement_where(pl: dict) -> dict:
    """Where the test is: the unit counter over the whole walk (``step`` of ``units``: the units it can ask about),
    and the stage's level. ``unit`` names the block (a double tap sends the same one twice): it is not for show."""
    pack = packs.get(pl["stages"][pl["si"]])
    skip = _aside(state.get())                    # (a unit set aside whole is not asked, so not counted: _placement_units)
    asks = lambda p, units: sum(1 for u in units if _placement_pool(p, u, skip))      # noqa: E731
    before = sum(asks(packs.get(c), packs.get(c)["units"]) for c in pl["stages"][:pl["si"]]) + asks(pack, pack["units"][:pl["su"]])
    return {"unit": pl["unit"], "step": 1 if pl.get("only") else before + 1, "units": 1 if pl.get("only") else _placement_units(pl),
            "unit_title": pack["units"][pl["su"]]["title"], "stage": pack["id"],
            "level": pack.get("level", "") if track_for(pack["id"]) else ""}


def placement_start(course: str, now: float | None = None, unit: str | None = None) -> dict:
    """One placement test per course; for a track (a track id or any of its stages) one test for the
    whole track: it starts at the current stage and walks on into the next stage only when every
    unit of the stage before was tested out of."""
    now = now or time.time()
    t = track_for(course)
    pack = packs.get(course) if not t else None
    if not t and not pack:
        return {"ok": False, "error": "unknown course"}
    if pack and pack.get("addon") == "listen":
        return {"ok": False, "error": "The listening conversations have no placement test."}
    with state.LOCK:
        st = state.get()
        if clock.wrong(st, now):               # a placement test dates the cards it makes: not against a date that reads wrong
            return {"ok": False, "error": "This device's date looks wrong. Home says what to check; then take the placement test."}
        if unit:
            return _test_out_start(st, course, unit, now)
        if t:
            walk = [c for c in t["stages"] if (packs.get(c) or {}).get("units")]
            cur = track_state(st, t, now)["current"]
            stages = walk[walk.index(cur):] if cur in walk else walk
            key = t["id"]
        else:
            stages, key = ([course] if pack["units"] else []), course
        if not stages:
            return {"ok": False, "error": "This course has nothing to test yet."}     # only pictures still to be painted
        opens = st.setdefault("open_placements", {})
        for old in sorted(opens, key=lambda k: opens[k]["started"])[:-2]:
            opens.pop(old, None)
        # In a track, start at the first unit of the current stage not yet done: a test that stopped at the
        # track's question cap (or a learner who has studied part of the stage) carries on where it left off.
        first = 0
        if t:
            done = [u["done"] for u in course_stats(st, packs.get(stages[0]), now)["units"]]
            first = next((i for i, d in enumerate(done) if not d), 0)
        pid = uuid.uuid4().hex[:12]
        pl = {"course": key, "stages": stages, "si": 0, "su": first, "started": now, "seed": random.randrange(1 << 30),
              "unit": first, "fails": 0, "passed": [], "asked": 0, "right": 0, "stage_asked": 0, "stage_passed": first}
        _placement_skip(pl, _aside(st))
        if pl["su"] >= len(packs.get(stages[0])["units"]):
            return {"ok": False, "error": "This course has nothing a placement test can ask yet."}
        opens[pid] = pl
        block = _placement_block(st, pl)
        state.save()
        return {"ok": True, "placement": pid, **_placement_where(pl), "questions": block,
                "kind": packs.get(stages[0])["kind"], "course": key}


def _test_out_start(st: dict, course: str, unit: str, now: float) -> dict:
    """Testing out of ONE unit, from its page: the placement test's own questions and marks, for that unit alone, in
    any order (unit 12 before unit 9 is done). It asks more than a walk does of a unit (``PLACEMENT_ONE_UNIT``) and
    passes on all right, or all but one of a language unit's; the skipped cards come back for a check like any other."""
    t = track_for(course)
    for cid in ([course] if packs.get(course) else []) + (list(t["stages"]) if t else []):
        pack = packs.get(cid) or {}
        su = next((i for i, u in enumerate(pack.get("units", [])) if u["id"] == unit), None)
        if su is not None:
            break
    else:
        return {"ok": False, "error": "unknown unit"}
    aside = _aside(st)
    todo = [it for it in pack["units"][su]["items"] if it["id"] not in aside and not (st["cards"].get(it["id"]) or {}).get("reps")
            and it["type"] not in HANDS_TYPES]
    if not _placement_pool(pack, pack["units"][su], aside) or not todo:
        return {"ok": False, "error": "This unit has nothing left to test out of."}
    opens = st.setdefault("open_placements", {})
    for old in sorted(opens, key=lambda k: opens[k]["started"])[:-2]:
        opens.pop(old, None)
    pid = uuid.uuid4().hex[:12]
    pl = {"course": course, "stages": [pack["id"]], "si": 0, "su": su, "started": now, "seed": random.randrange(1 << 30),
          "unit": su, "fails": 0, "passed": [], "asked": 0, "right": 0, "stage_asked": 0, "stage_passed": 0, "only": True}
    opens[pid] = pl
    block = _placement_block(st, pl)
    state.save()
    return {"ok": True, "placement": pid, **_placement_where(pl), "questions": block, "kind": pack["kind"],
            "course": course, "only": True}


def _mark_known(st: dict, pack: dict, unit: dict, proven: set[str], now: float) -> int:
    """A unit tested out of: its unseen items become cards that come back for a
    check over the next two weeks (so a lucky pass is caught by ordinary reviews)."""
    n = 0
    aside = _aside(st)
    for i, it in enumerate(unit["items"]):
        if (st["cards"].get(it["id"]) or {}).get("reps") or it["type"] in HANDS_TYPES or it["id"] in aside:
            # (a hands-on question is never marked known by placement: it is met in study; a card set aside is
            # given no card at all, so it is never introduced)
            continue
        card = fsrs.review(fsrs.new_card(), fsrs.EASY if it["id"] in proven else fsrs.GOOD, now,
                           float(st["settings"]["retention"]))
        card["due"] = now + fsrs.DAY * (2 + (i * 5 + len(unit["items"])) % 12)
        card["seen"] = now
        card["placed"] = True
        st["cards"][it["id"]] = card
        n += 1
    if n:
        clock.touch(st, now)
    return n


def placement_answer(placement_id: str, answers: list, now: float | None = None, unit: int = -1) -> dict:
    """Grade the current block, then hand back the next one or the result.

    Languages stop after two units in a row are failed (the level is found); in a track, a
    stage tested out of from first unit to last leads on into the next stage (with the same
    rules and its own question cap; the cap over the whole walk grows with each such stage).
    After a run of right answers a language unit is asked two first and the third only when
    one of the two was wrong, so a learner who keeps passing gets through a stage in two
    thirds of the questions. Certifications sample every unit, since their units are not a
    ladder; but a learner who plainly does not know the material is not asked 60 questions:
    the test stops after ``PLACEMENT_BLANK`` units in a row with not one right answer, as long
    as no unit has been known (``early`` in the result)."""
    now = now or time.time()
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        pl = st.get("open_placements", {}).get(placement_id)
        if not pl or not pl.get("stages"):
            return {"ok": False, "error": "This placement test has expired. Start it again."}
        if not isinstance(unit, int) or (unit >= 0 and unit != pl["unit"]):
            return {"ok": False, "error": "That block was already answered."}     # a double tap
        pack = packs.get(pl["stages"][pl["si"]])
        if not pack or pl["su"] >= len(pack["units"]):
            st["open_placements"].pop(placement_id, None)
            return {"ok": False, "error": "This placement test has expired. Start it again."}   # the course changed under it
        cur_unit = pack["units"][pl["su"]]
        answers = answers if isinstance(answers, list) else []
        if pl.get("top") and len(answers) != len(pl.get("block", [])):
            return {"ok": False, "error": "That block was already answered."}     # the unit's first two, sent again
        right = 0
        proven: set[str] = set()
        feedback = []
        for i, (iid, mode) in enumerate(pl.get("block", [])):
            it = index.get(iid)
            if not it:
                feedback.append({"correct": False, "expected": ""})
                continue
            raw = answers[i] if i < len(answers) else None
            given = ([str(a) for a in raw] if isinstance(raw, (list, tuple)) else "") if mode in LIST_MODES \
                else (str(raw) if isinstance(raw, str) else "")
            res = check(it, mode, given)
            ok = bool(res["correct"]) and bool(given)
            right += ok
            if ok:
                proven.add(iid)
            feedback.append({"correct": ok, "expected": res["expected"], **({"expected_k": res["expected_k"]} if res.get("expected_k") else {})})
            pl["run"] = pl.get("run", 0) + 1 if ok else 0
        n = len(pl.get("block", []))
        pl["asked"] += n
        pl["stage_asked"] += n
        pl["right"] += right
        lang = pack["kind"] == "language"
        top = pl.pop("top", None)
        if top:                                     # the third question of a unit asked two first
            right += top["right"]
            proven |= set(top["proven"])
        elif lang and pl.get("spare") and right == 1:
            block = _placement_top_up(pl, right, proven)
            state.save()
            return {"ok": True, "done": False, "feedback": feedback, **_placement_where(pl),
                    "questions": block, "passed_unit": False}
        pl.pop("spare", None)
        # (a language unit left with fewer than two cards, the rest set aside, is passed by all it can ask)
        passed = n > 0 and right >= ((2 if top else min(2, n)) if lang else n)
        if pl.get("only"):                          # one unit, from its page: all right, or all but one of a language unit's
            passed = n > 0 and right >= (n - 1 if lang and n >= 3 else n)
        placed = 0
        if passed:
            pl["passed"].append(cur_unit["id"])
            pl["stage_passed"] += 1
            pl["fails"] = 0
            placed = _mark_known(st, pack, cur_unit, proven, now)
        else:
            pl["fails"] += 1
        pl["blank"] = 0 if right else pl.get("blank", 0) + 1      # units in a row with not one right answer
        pl["placed"] = pl.get("placed", 0) + placed
        if pl.get("only"):                          # one unit: that is the whole test (the course's own placement record stays)
            st["open_placements"].pop(placement_id, None)
            state.save()
            return {"ok": True, "done": True, "only": True, "feedback": feedback, "passed_unit": passed, "placed": placed,
                    "asked": pl["asked"], "right": pl["right"], "unit_title": cur_unit["title"], "course": pl["course"]}
        pl["unit"] += 1
        pl["su"] += 1
        _placement_skip(pl, _aside(st))
        # a certificate: the learner plainly does not know the material (PLACEMENT_BLANK), so the test ends here
        early = not lang and pl["blank"] >= PLACEMENT_BLANK and not pl["passed"] and pl["su"] < len(pack["units"])
        if pl["su"] >= len(pack["units"]):
            # the end of a stage: on into the next one only if every unit of this one was known
            stop = not (pl["stage_passed"] == len(pack["units"]) and pl["si"] + 1 < len(pl["stages"]))
            if not stop:
                pl.update(si=pl["si"] + 1, su=0, stage_asked=0, stage_passed=0, fails=0,
                          stages_done=pl.get("stages_done", 0) + 1)
                _placement_skip(pl, _aside(st))          # (the next stage may open with a unit that has nothing to ask)
                stop = pl["su"] >= len(packs.get(pl["stages"][pl["si"]])["units"])
        else:
            stop = pl["stage_asked"] >= _stage_cap(pack) or (lang and pl["fails"] >= 2) or early
        stop = stop or pl["asked"] >= _track_cap(pl)
        if not stop:
            block = _placement_block(st, pl)
            state.save()
            return {"ok": True, "done": False, "feedback": feedback, **_placement_where(pl),
                    "questions": block, "passed_unit": passed}
        st["open_placements"].pop(placement_id, None)
        start, level, stage = None, "", ""
        for cid in pl["stages"]:
            c = packs.get(cid)
            stats = course_stats(st, c, now)
            start = next((u["title"] for u in stats["units"] if not u["done"]), None)
            if start:
                level, stage = c.get("level", "") if track_for(cid) else "", cid
                break
        summary = {"ts": now, "passed_units": len(pl["passed"]),
                   "units": _placement_units(pl), "placed": pl["placed"],
                   "asked": pl["asked"], "right": pl["right"], "level": level, "stage": stage}
        st.setdefault("placements", {})[pl["course"]] = summary
        state.save()
        # ``early``: a certificate test that stopped because that many units in a row drew a blank (the page says so)
        return {"ok": True, "done": True, "feedback": feedback, "passed_unit": passed, **summary,
                "start_at": start, "course": pl["course"], "early": PLACEMENT_BLANK if early else 0}


# ---------------------------------------------------------------------------
# overview + stats
# ---------------------------------------------------------------------------
def _more_to_meet(st: dict, c: dict, now: float | None = None) -> bool:
    """Could this course (its ``course_stats``) introduce something new on a later day, as things stand? Not a unit
    waiting for its course unit, not a conversation whose words are not known yet or that has no voice here, and
    nothing at all with new items switched off."""
    if c["silent"]:
        return False
    if c["listen"] is not None:
        return c["listen"]["ready"] > 0
    from . import pace          # (pace.py: the course's own number of new items a day)
    if pace.per_day(st, day_of(st, now or time.time()), c["track"] if c["track"] and not c["addon"] else c["id"]) <= 0:
        return False
    return c["hold"]["open"] > 0 if c["hold"] else c["seen"] < c["total"]


def _next_days(st: dict, mine: list[dict], now: float) -> int | None:
    """Once today is done: how many days until there is something to do again. 1 (tomorrow) while a course still
    has new items to give, else the days until the next review falls due; None when nothing is scheduled at all.
    Home says it, so "nothing until tomorrow" is never said of a course whose next review is a month away."""
    if any(_more_to_meet(st, c, now) for c in mine):
        return 1
    eod, index = end_of_day(st, now), packs.item_index()
    ids = {c["id"] for c in mine if not c["silent"]}
    from . import pace
    if pace._lit(st, day_of(st, now)) and len(_due_cards(st, sorted(ids), now)) < len(_due_cards(st, sorted(ids), now, light=False)):
        return 1        # an exam's light day held reviews back: they are asked tomorrow (the exam day, or the day after it)
    due = [card["due"] for iid, card in st["cards"].items()
           if card.get("reps") and card["due"] > eod and (index.get(iid) or {}).get("pack") in ids]
    return days_since(st, now, min(due)) if due else None


def _count_lost_sessions(st: dict, now: float) -> list[dict]:
    """A session that reached ``MIN_SESSION_ANSWERS`` and was lost before it was closed (the app was restarted:
    sessions live in memory) counts its day all the same, from the day record (``most``). A day an open session
    answered on waits for that session to be closed."""
    first = (_dt.date.fromisoformat(day_of(st, now)) - _dt.timedelta(days=streak.WINDOW - 1)).isoformat()
    marked = set(streak.get(st)["days"])
    open_days = {day_of(st, t) for r in st.get("sessions", {}).values() if not r["done"] for t in r.get("ats", [])}
    return [e for k, d in sorted(st["days"].items())
            if k >= first and d.get("most", 0) >= MIN_SESSION_ANSWERS and k not in marked and k not in open_days
            for e in streak.count_day(st, k, now)]


def overview(now: float | None = None, voices: list[str] | None = None) -> dict:
    """``voices``: the languages this device has a local voice for (None: not said). A listening add-on
    whose language has none shows nothing due or new (``silent``): it is not issued as listening."""
    now = now or time.time()
    heard = None if voices is None else {str(v)[:8].lower() for v in voices}
    with state.LOCK:
        st = state.get()
        # Opening a page writes the save file only when it changed something: the courses of an old save
        # widened to their tracks, the first look of a day (its record), a rest day credited.
        changed = migrate_tracks(st) or day_of(st, now) not in st["days"]
        all_courses = [course_stats(st, p, now, heard) for p in packs.load_all().values()]
        mine = [c for c in all_courses if c["enrolled"]]
        from . import pace
        for c in mine:            # the units a placement test can reach (the offer says it, from the server's own count)
            if not packs.track_of(c["id"])[0]:
                c["place_units"] = _placement_units({"stages": [c["id"]]})
                if pace.final_on(st, c["id"], day_of(st, now)):
                    c["final"] = True           # its exam's final week: no new items, "Learn 5 more" not offered
        events = []
        d = _day(st, now)
        off = clock.view(st, now)                          # the date reads wrong (clock.py): Home says so
        was = json.dumps(streak.get(st), sort_keys=True)
        if not off:
            events += _count_lost_sessions(st, now)
        if mine and d["answers"] == 0 and not off and not any(c["due"] or c["new_left"] for c in mine):
            events += streak.credit_rest_day(st, now)      # nothing scheduled: the day counts
        changed = changed or json.dumps(streak.get(st), sort_keys=True) != was    # (a credit says nothing when no day was missed)
        index, enrolled = packs.item_index(), set(_enrolled(st))
        held = big_backlog(st, now, sum(c["due"] for c in mine))
        if held:                 # new items wait for the reviews: only what the learner asked for today is on offer
            for c in mine:
                c["new_left"], c["new_chars"] = _asked_new(st, now, c["id"])
        out = {
            "events": events,
            "problem": state.take_error(),
            "unsaved": state.unsaved(),                    # the last save failed: the page says so until one works
            "clock": off,
            "backup": state.backups(),                     # where the save, its dated copies and the books are
            "courses": all_courses,
            "tracks": track_views(st, {c["id"]: c for c in all_courses}),
            "today": {"due": sum(c["due"] for c in mine), "new_left": sum(c["new_left"] for c in mine),
                      "new_chars": sum(c["new_chars"] for c in mine),
                      "answers": d["answers"], "correct": d["correct"], "sessions": d["sessions"],
                      "new": d["new"], "reviews": d["reviews"], "day": day_of(st, now),
                      "backlog": held, "next_days": _next_days(st, mine, now),
                      # an exam's light day (pace.py): the courses whose reviews today are capped, for Home's line
                      "light": [v for v in pace.light_view(st, day_of(st, now)) if v["course"] in enrolled]},
            "settings": dict(st["settings"]),
            "placements": {k: dict(v) for k, v in st.get("placements", {}).items()},
            "mistakes": sum(1 for iid in st.get("mistakes", {}) if iid in index and index[iid]["pack"] in enrolled
                            and iid not in _aside(st)),
            "aside": sum(1 for iid in _aside(st) if iid in index),      # cards set aside, in every course
            "drills": {k: dict(v) for k, v in st.get("drills", {}).items()},
            "can_listen": any(c["kind"] == "language" and c["enrolled"] and c["seen"] > 0 for c in all_courses),
            "streak": streak.view(st, now),
            "app": APP_NAME,
            "onboarded": bool(mine),
        }
        if changed or events:
            state.save()
        return out


def clock_confirm(now: float | None = None) -> dict:
    """The learner says today's date is right (the button on Home's notice): the app goes by it from here."""
    now = now or time.time()
    with state.LOCK:
        res = clock.confirm(state.get(), now)
        state.save()
        return res


def stats(days: int = 60, now: float | None = None) -> dict:
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        out = []
        for i in range(days - 1, -1, -1):
            key = day_of(st, now - i * 86400)
            d = st["days"].get(key, {})
            out.append({"day": key, "answers": d.get("answers", 0), "correct": d.get("correct", 0),
                        "new": d.get("new", 0), "reviews": d.get("reviews", 0),
                        "secs": d.get("secs", 0), "sessions": d.get("sessions", 0),
                        "undos": d.get("undos", 0)})          # answers taken back (undo.py): shown in the statistics only
        # forecast: cards falling due on each of the next 14 days
        eod = end_of_day(st, now)
        forecast = [0] * 14
        aside = _aside(st)
        index, studied = packs.item_index(), set(_enrolled(st))
        # the cards of the courses being studied, none set aside: Home's set (a stopped course, a deleted word: none)
        mine = [c for iid, c in st["cards"].items() if c.get("reps") and iid not in aside
                and (index.get(iid) or {}).get("pack") in studied]
        for c in mine:
            idx = max(0, int((c["due"] - eod) // 86400) + 1) if c["due"] > eod else 0
            if idx < 14:
                forecast[idx] += 1
        tot_a = sum(x["answers"] for x in out)
        tot_c = sum(x["correct"] for x in out)
        return {"days": out, "forecast": forecast, "accuracy": round(100 * tot_c / tot_a) if tot_a else None,
                "answers": tot_a, "active_days": sum(1 for x in out if x["answers"]),
                "undos": sum(x["undos"] for x in out),
                "minutes": round(sum(x["secs"] for x in out) / 60),
                # Progress's time tile: every day record kept (three years), and the last 7 days; a studied day on
                # Progress is a day with study time
                "minutes_all": round(sum(d.get("secs", 0) for d in st["days"].values()) / 60),
                "study_days_all": sum(1 for d in st["days"].values() if d.get("secs", 0) > 0),
                "minutes_week": round(sum(st["days"].get(day_of(st, now - i * 86400), {}).get("secs", 0) for i in range(7)) / 60),
                # the top tiles: the cards learned (met) and mastered in the courses being studied, the sum of the
                # Courses panel's lines (a course stopped keeps its cards, and they count again if it is studied again)
                "cards": len(mine), "mastered": sum(1 for c in mine if c["s"] >= MATURE_DAYS),
                "aside": sum(1 for iid in aside if iid in packs.item_index())}
