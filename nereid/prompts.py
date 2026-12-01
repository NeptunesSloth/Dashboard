"""Three optional prompts in a study session of a certificate course. Each can be switched off in Settings.

* **Sure / not sure** (Butler, Fazio and Marsh: errors made with high confidence correct readily after feedback,
  and are the ones that return a week later). A choice question of a certificate course (``TYPES``: mcq, multi,
  order; a best-answer item is an mcq) may carry the learner's tap with its answer (``sure`` on ``/api/answer``:
  true, false, or absent). Only a scheduled first answer is changed by it (``regrade``, called by
  ``engine.answer`` where the grade is decided):

  - right + not sure is a guess: graded Hard rather than Good (only where it would have been Good), so it returns
    sooner. It counts as the right answer it was in the day's tally and the review tally of standing.py, but not
    toward the card's ``ok`` (right in three sessions = known, on Progress and in search): the learner said it was
    not known;
  - wrong + sure is a confident error: graded Again like any miss (no interval is invented), and the card is put
    on a list, ``state["prompts"]["sure_wrong"]``: item id -> {ts, left, sid}. The mistakes list and "Practise
    weak items" put these first, and Progress lists them (the courses being studied), with "Practise these"
    (``engine.build_special("sure")``: exactly those cards, practice only). ``left`` is how many later sessions must still answer
    it right (``LEFT``, 2), ``sid`` the session that last moved it (one session moves it once). A right answer in
    a later session takes one off (not a guess: a right "not sure" leaves it as it is), a miss starts it again.

  Hands-on questions and the choice exercises of a language are not asked: the evidence is about factual
  questions, a hands-on question is many parts graded as one, and a language's first choice of a new word is
  expected to be a guess. Nothing is changed while the date reads wrong (the answer is then not scheduled:
  ``engine.answer`` returns before ``regrade``), nor in practice, nor on an answer that is not the first.

* **Why? before the reason** (prompted self-explanation, Bisra et al. 2018, g = 0.55): for an answer to a question
  with a stored reason, ``fold`` says whether the page folds the reasons behind one line and a "Show the reason"
  button. Settings: ``auto`` (a best-answer item, a wrong answer, or one marked not sure), ``always``, ``never``.
  Nothing typed, stored or graded.

* **Pre-questions** (pretesting meta-analysis: g = 0.54 for the questions asked, 0.04 for the rest): when a
  session introduces the first items of a certificate unit not started, and the unit's domain weighs more than 0,
  its note carries ``pre``: ``PRE_MIN`` to ``PRE_MAX`` of the unit's own questions (mcq, multi, order; never one
  set aside or already met), spread over the unit's order of topics, and only from the items this session does
  not introduce (fewer when there are fewer of those, none under ``PRE_FEW``). They are asked before the notes, each followed by its answer and reason, and graded here
  (``pre_answer``): no card, no schedule, no mistake, no count, no streak. Each is still introduced later as an
  ordinary new card. The offer is made once per unit: ``state["prompts"]["pre"]``: "<course>/<unit>" ->
  "taken" | "skipped", written when the first is answered or the offer skipped.

The record is ``state["prompts"]``: {"on": {sure, why, pre}, "sure_wrong": {...}, "pre": {...}}; ``sanitize`` runs
on load, and a save from before it loads with the defaults and empty lists.
"""
from __future__ import annotations

import time

from fastapi import APIRouter
from pydantic import BaseModel

from . import fsrs, packs, state

TYPES = ("mcq", "multi", "order")      # the questions the prompts are for
WHY = ("auto", "always", "never")
LEFT = 2                                # a sure miss stays listed until right in this many later sessions
PRE_MIN, PRE_MAX = 3, 5                 # pre-questions before a new unit
PRE_FEW = 2                             # fewer than this left that the session does not introduce: no offer
CAP_MARKS = 3000
CAP_UNITS = 3000


def blank() -> dict:
    return {"on": {"sure": True, "why": "auto", "pre": True}, "sure_wrong": {}, "pre": {}}


def sanitize(raw) -> dict:
    out = blank()
    if not isinstance(raw, dict):
        return out
    on = raw.get("on") if isinstance(raw.get("on"), dict) else {}
    for k in ("sure", "pre"):
        if isinstance(on.get(k), bool):
            out["on"][k] = on[k]
    if on.get("why") in WHY:
        out["on"]["why"] = on["why"]
    marks = raw.get("sure_wrong") if isinstance(raw.get("sure_wrong"), dict) else {}
    known = packs.file_item_ids() if marks else set()       # an id that no longer names a course card is dropped
    for iid, v in marks.items():
        if isinstance(iid, str) and iid in known and isinstance(v, dict) and len(out["sure_wrong"]) < CAP_MARKS:
            out["sure_wrong"][iid] = {"ts": float(state._num(v.get("ts"), 0.0, 0.0, 1e11)),
                                           "left": state._int(v.get("left"), LEFT, 1, LEFT),
                                           "sid": state._str(v.get("sid"), "", 32)}
    pre = raw.get("pre") if isinstance(raw.get("pre"), dict) else {}
    for k, v in pre.items():
        if isinstance(k, str) and k and v in ("taken", "skipped") and len(out["pre"]) < CAP_UNITS:
            out["pre"][k[:160]] = v
    return out


def _rec(st: dict) -> dict:
    rec = st.get("prompts")
    if not isinstance(rec, dict) or not isinstance(rec.get("on"), dict):
        rec = st["prompts"] = sanitize(rec)
    return rec


def eligible(it: dict) -> bool:
    """A choice question of a certificate course."""
    return it.get("type") in TYPES and (packs.get(it.get("pack", "")) or {}).get("kind") == "cert"


# ---------------------------------------------------------------------------
# sure / not sure, and the fold of the reasons
# ---------------------------------------------------------------------------
GUESS = "You were not sure, so this counts as a guess: it comes back sooner than a sure right answer would."
SURE_MISS = ("You were sure of this one. It stays on your list of sure, but wrong answers, under Progress, "
             "until you get it right at two later reviews (practice does not count).")


def regrade(st: dict, it: dict, correct: bool, sure, grade: int, session: str | None, now: float) -> tuple[int, str]:
    """A scheduled first answer: the grade, changed by the tap, and the line the verdict says (or "")."""
    if not eligible(it):
        return grade, ""
    rec = _rec(st)
    if not rec["on"]["sure"] or not isinstance(sure, bool):
        sure = None                         # switched off (a page loaded before still sends it), or not tapped
    from . import engine
    sid = (session or engine.day_of(st, now))[:32]
    marks, iid = rec["sure_wrong"], it["id"]
    said = ""
    if correct:
        if sure is False:
            if grade == fsrs.GOOD:          # only a plain right answer becomes Hard (a slip is Hard already)
                grade, said = fsrs.HARD, GUESS
        elif iid in marks and marks[iid]["sid"] != sid:
            marks[iid]["left"] -= 1
            marks[iid]["sid"] = sid
            if marks[iid]["left"] <= 0:
                marks.pop(iid)
    elif sure is True:
        marks[iid] = {"ts": now, "left": LEFT, "sid": sid}
        said = SURE_MISS
        if len(marks) > CAP_MARKS:
            for old in sorted(marks, key=lambda k: marks[k]["ts"])[:len(marks) - CAP_MARKS]:
                marks.pop(old, None)
    elif iid in marks:
        marks[iid].update(left=LEFT, sid=sid)       # missed again: the count starts again
    return grade, said


def fold(st: dict, it: dict, correct: bool, sure) -> bool:
    """Fold the reasons behind "Show the reason"? Only for a certificate question with a stored reason."""
    if not eligible(it) or not (it.get("why") or it.get("whys")):
        return False
    how = _rec(st)["on"]["why"]
    if how != "auto":
        return how == "always"
    return bool(it.get("whys")) or not correct or sure is False


def marked() -> set[str]:
    """The ids on the "sure, but wrong" list (the mistakes and "Practise weak items" put them first)."""
    return set(_rec(state.get())["sure_wrong"])


def session_view(st: dict) -> dict:
    """What the session page needs: whether to offer the tap."""
    return {"sure": bool(_rec(st)["on"]["sure"])}


# ---------------------------------------------------------------------------
# pre-questions before a new unit
# ---------------------------------------------------------------------------
def _key(course: str, unit: str) -> str:
    return f"{course}/{unit}"


def _weighs(pack: dict, unit: dict) -> bool:
    for d in (pack.get("exam") or {}).get("domains", []):
        if str(d.get("id")) == str(unit.get("domain", "")):
            return float(d.get("weight") or 0) > 0
    return True


def _spread(items: list, n: int) -> list:
    if n <= 0 or not items:
        return []
    if n >= len(items):
        return list(items)
    if n == 1:
        return [items[len(items) // 2]]
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def _pool(st: dict, unit: dict) -> list[dict]:
    from . import engine
    aside = engine._aside(st)
    return [it for it in unit["items"] if it["type"] in TYPES and it["id"] not in aside
            and not (st["cards"].get(it["id"]) or {}).get("reps")]


def offer(st: dict, notes: list[dict], fresh: set[str], seed: int, met: set[str]) -> None:
    """``build_session``'s new-unit notes: a certificate unit not started, offered once, gets its pre-questions."""
    rec = _rec(st)
    if not rec["on"]["pre"]:
        return
    from . import engine
    for n in notes:
        pack = packs.get(n["course"]) or {}
        unit = next((u for u in pack.get("units", []) if u["id"] == n["unit"]), None)
        if pack.get("kind") != "cert" or not unit or _key(pack["id"], unit["id"]) in rec["pre"] or not _weighs(pack, unit):
            continue
        pool = _pool(st, unit)
        # only questions this session does not introduce: one met as a card minutes after it was asked here would
        # have its first grade lifted by the answer just shown. A unit with too few of them asks fewer (or none).
        later = [it for it in pool if it["id"] not in fresh]
        k = min(PRE_MAX, max(PRE_MIN, len(pool) // 6), len(later))
        if k < PRE_FEW:
            continue
        pick = _spread(later, k)
        order = {it["id"]: i for i, it in enumerate(unit["items"])}
        pick.sort(key=lambda it: order[it["id"]])
        n["pre"] = [{**engine.build_exercise(it, it["type"], pack, seed, met), "pre": True} for it in pick]


def pre_answer(course: str, unit: str, item: str, given, now: float | None = None) -> dict:
    """One pre-question: graded and shown with its answer and reason; nothing is scheduled, made or logged. The
    first answer records the unit's offer as taken."""
    from . import engine
    it = packs.item_index().get(item)
    pack = packs.get(course) or {}
    if not it or it["pack"] != course or it["unit"] != unit or it["type"] not in TYPES or pack.get("kind") != "cert":
        return {"ok": False, "error": "unknown item"}
    with state.LOCK:
        st = state.get()
        if item in engine._aside(st):
            return {"ok": False, "error": "This card is set aside."}
        res = engine.check(it, it["type"], given)
        if res.get("error"):
            return {"ok": False, "error": res["error"]}
        rec = _rec(st)
        if rec["pre"].get(_key(course, unit)) != "taken":
            rec["pre"][_key(course, unit)] = "taken"
            state.save()
        out = {"ok": True, "correct": bool(res["correct"]), "expected": res["expected"], "explain": engine._explain(it)}
        if "expected_list" in res:
            out["expected_list"] = res["expected_list"]
        return out


def pre_skip(course: str, unit: str) -> dict:
    pack = packs.get(course) or {}
    if not any(u["id"] == unit for u in pack.get("units", [])):
        return {"ok": False, "error": "unknown unit"}
    with state.LOCK:
        rec = _rec(state.get())
        rec["pre"].setdefault(_key(course, unit), "skipped")
        state.save()
        return {"ok": True}


# ---------------------------------------------------------------------------
# Settings and the list on Progress
# ---------------------------------------------------------------------------
def view(now: float | None = None) -> dict:
    from . import engine
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        rec = _rec(st)
        aside = engine._aside(st)
        studied = set(engine._course_ids(st, None))       # as its practice (engine.build_special "sure"): a course
        rows = []                                          # stopped keeps its marks, shown again if studied again
        for iid, m in sorted(rec["sure_wrong"].items(), key=lambda kv: -kv[1]["ts"]):
            it = index.get(iid)
            if not it or iid in aside or it["pack"] not in studied:
                continue
            rows.append({"item": iid, "course": (packs.get(it["pack"]) or {}).get("title", ""), "prompt": it.get("q", ""),
                         "expected": engine.check(it, it["type"], None)["expected"], "left": m["left"], "ts": m["ts"]})
        return {"ok": True, "on": dict(rec["on"]), "sure_wrong": rows}


def set_on(patch: dict) -> dict:
    with state.LOCK:
        rec = _rec(state.get())
        on = dict(rec["on"])
        for k in ("sure", "pre"):
            if isinstance(patch.get(k), bool):
                on[k] = patch[k]
        if patch.get("why") in WHY:
            on["why"] = patch["why"]
        rec["on"] = on
        state.save()
        return {"ok": True, "on": dict(on)}


api = APIRouter()


class OnIn(BaseModel):
    sure: bool | None = None
    why: str | None = None
    pre: bool | None = None


class PreIn(BaseModel):
    course: str
    unit: str
    item: str = ""
    answer: str | list[str] = ""


@api.get("/api/prompts")
def prompts_route():
    """The three switches, and the "sure, but wrong" list for Progress."""
    return view()


@api.put("/api/prompts")
def prompts_set(body: OnIn):
    return set_on(body.model_dump())


@api.post("/api/prompts/pre")
def pre_route(body: PreIn):
    given = [str(a)[:400] for a in body.answer[:12]] if isinstance(body.answer, list) else str(body.answer)[:400]
    return pre_answer(body.course[:64], body.unit[:96], body.item[:96], given, time.time())


@api.post("/api/prompts/pre/skip")
def pre_skip_route(body: PreIn):
    return pre_skip(body.course[:64], body.unit[:96])
