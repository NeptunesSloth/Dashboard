"""Undo the last answer: after a mis-click or a slip of the hand, the answer just given is taken back, once, and the
same exercise is answered again.

What an answer in a session changes is small and known: the card of each item answered (a picture's pins all at
once), the day's record, the session's own record of what it issued and what was answered, the mistakes list, the
minigames' miss log and confusion pairs (both under ``state["games"]``), and the clock block (clock.py): ``WHOLE``
and ``_parts`` below. Before an answer, ``answered`` copies those parts (as pickled bytes: exact, and a few
milliseconds on a year-old save where a deep copy took tens); after it, it keeps those the answer changed, each with
a fingerprint of what it became. ``undo`` checks the fingerprints and puts the copies back, so the state is again what it was before the answer, and the session's record says the item
was never answered: the next answer to it is a first answer, graded and scheduled as one. The streak is not among
the parts: it is only ever marked when a session is closed (``engine.finish_session``), and closing a session
ends what can be undone in it.

The rules:

* **One level, the last answer only.** The copy is held in memory, for the newest session only, until the next
  answer is sent, the session is closed or a newer one opened, the state replaced by a restore, or the app
  restarted. Undo cannot itself be undone.
* **Once per item a day.** The verdict has already shown the answer, so undo must not become a way to peek
  and answer again without limit: the answer given again after an undo is graded and scheduled normally (a
  mis-click is what undo is for), but that item's answers cannot be undone again that day, in this session or in a
  new one (a session left and started again would otherwise offer the same card, and its undo, once more). What
  a learner can gain: one answer a card a day given again after its answer was shown. Each undo is counted in the
  day's record (``undos``) and shown in the statistics (Progress), so the learner sees the habit. (The items
  undone are kept in memory: a restart forgets them, as it forgets what can be undone.)
* **Only a session's answers.** Tests, mock exams, placement tests and the minigames have their own routes and are
  never wrapped here, so there is nothing to undo after them. A listening conversation is left out: its questions
  are answered one by one on their own route and the card is graded by ``listening.answer`` itself.
* **Exactly, or not at all.** If anything the answer changed has changed again since (another window answered,
  for instance), or the card has been set aside since, the undo is refused and nothing is touched. A part the
  answer left as it was is neither checked nor put back (a game played in another window does not stop an undo).

Nothing is written to the save for this but the restored state itself (and the day's count).
"""
from __future__ import annotations

import hashlib
import pickle
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import engine, state

_ABSENT = object()
_last: dict | None = None                 # the one answer that can be undone: its session, items, copies, fingerprints
_used: dict[str, set[str]] = {}            # day -> the items whose answers were undone that day (once each)

# The top-level parts of the state an answer may change anywhere inside, kept whole. The answer's own cards, the day's
# record and the session's record are kept by key (``_parts``). A feature whose ``engine.answer`` writes a new
# top-level key adds that key here, one line, and nothing else: the review tally (``"tally"``) is one. Do not add a
# record an answer never writes (a test's own record: tests are never undone). ``tests/test_undo.py``
# (test_an_answer_changes_nothing_undo_does_not_keep) fails while an answer changes a key that is not covered.
WHOLE = (
    "mistakes",          # engine._miss / _unmiss
    "games",             # games.note_miss: the minigames' miss log and confusion pairs
    "clock",             # clock.touch
    "tally",             # standing.note: the reviews answered and right, on Progress
)
# One part kept inside a top-level record, where the rest of that record is written by other routes between an
# answer and its undo and must not be checked or put back with it: prompts.py's "sure, but wrong" list is written
# by an answer (prompts.regrade); its switches (Settings) and its pre-question offers are not.
NESTED = (
    ("prompts", "sure_wrong"),
)


def _parts(st: dict, sid: str, items: list[str], day: str) -> dict:
    """The parts of the state an answer can change, as they stand (references, not copies), by where they live."""
    out = {("cards", i): st["cards"].get(i, _ABSENT) for i in items}
    out[("days", day)] = st.get("days", {}).get(day, _ABSENT)
    out[("sessions", sid)] = st.get("sessions", {}).get(sid, _ABSENT)
    for k in WHOLE:
        out[(k,)] = st.get(k, _ABSENT)
    for top, k in NESTED:
        home = st.get(top)
        out[(top, k)] = home.get(k, _ABSENT) if isinstance(home, dict) else _ABSENT
    return out


def _frozen(v) -> bytes | None:
    """A part as bytes: an exact copy to put back (pickle keeps every float, every key and its order) and a
    fingerprint to compare. ``None``: the part was not there. (A deep copy of a year's mistakes and game log costs
    tens of milliseconds an answer; this a few.)"""
    return None if v is _ABSENT else pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL)


def _newest(st: dict) -> str | None:
    """The session opened last (by its start; of two started the same instant, the one recorded later)."""
    sessions = st.get("sessions") or {}
    return max(enumerate(sessions), key=lambda p: (sessions[p[1]].get("started", 0), p[0]))[1] if sessions else None


def forget() -> None:
    global _last
    _last = None


def answered(session, items: list[str], run, now: float | None = None) -> dict:
    """Run one answer (``run(now)``, a call of ``engine.answer`` or ``engine.answer_picture``) so that it can be
    undone: the parts it may change are copied first, and of those the ones it did change are kept, with what they
    became. The result says ``undo: True`` when it can be undone."""
    global _last
    now = now or time.time()
    with state.LOCK:
        _last = None                                  # the next answer is sent: the one before can no longer be undone
        st = state.get()
        rec = (st.get("sessions") or {}).get(session) if isinstance(session, str) else None
        day = engine.day_of(st, now)
        ok = bool(rec) and not rec.get("done") and bool(items) and not (_used.get(day, set()) & set(items))
        before = {k: _frozen(v) for k, v in _parts(st, session, items, day).items()} if ok else None
        res = run(now)
        if before is not None and res.get("ok"):
            after = {k: _frozen(v) for k, v in _parts(st, session, items, day).items()}
            # only what the answer changed is put back, and only that has to be as the answer left it
            changed = {k: (before[k], hashlib.sha1(after[k]).digest() if after[k] is not None else None)
                       for k in before if before[k] != after[k]}
            # an answer that changed nothing but the session's own record (a "once more" repeat, a second look, a
            # practice answer that wrote nothing) has nothing to take back: undo is not offered, and the card's one
            # undo of the day is not spent on it
            if any(k != ("sessions", session) for k in changed):
                _last = {"sid": session, "items": list(items), "day": day, "now": now, "st": st, "changed": changed}
                res["undo"] = True
        return res


def undo(session: str) -> dict:
    """Put back everything the last answer of this session changed."""
    global _last
    with state.LOCK:
        st = state.get()
        last, _last = _last, None                     # one level: whatever happens now, it is used up
        if not last or last["sid"] != session or last["st"] is not st:
            return {"ok": False, "error": "There is no answer to undo."}
        sid, items, changed = session, last["items"], last["changed"]
        rec = (st.get("sessions") or {}).get(sid)
        if not rec or rec.get("done"):
            return {"ok": False, "error": "This session has ended, so its answers stay as they are."}
        if _newest(st) != sid:
            return {"ok": False, "error": "Another session was started after this one, so this answer stays as it is."}
        aside = engine._aside(st)
        if any(i in aside for i in items):
            return {"ok": False, "error": "That card has been set aside, so its answer stays as it was."}
        now_parts = _parts(st, sid, items, last["day"])
        for k, (_, mark) in changed.items():
            cur = _frozen(now_parts[k])
            if (hashlib.sha1(cur).digest() if cur is not None else None) != mark:
                return {"ok": False, "error": "Something has changed since that answer, so it can no longer be undone."}
        for k, (was, _) in changed.items():
            home = st if len(k) == 1 else st.setdefault(k[0], {})          # (a whole part, or one entry of cards / days / sessions / NESTED)
            if was is None:
                home.pop(k[-1], None)
            else:
                home[k[-1]] = pickle.loads(was)
        d = engine._day(st, last["now"])              # the count of undos: the day's own, seen only in the statistics
        d["undos"] = d.get("undos", 0) + 1
        for old in [k for k in _used if k != last["day"]]:
            _used.pop(old, None)
        _used.setdefault(last["day"], set()).update(items)
        state.save()
        return {"ok": True, "items": items}


# ---------------------------------------------------------------------------
# routes: the page's script (pages) and the API (api; app.py adds the token guard)
# ---------------------------------------------------------------------------
pages = APIRouter()
api = APIRouter()


@pages.get("/undo.js")
def undo_js():
    return FileResponse(Path(__file__).parent / "static" / "undo.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache"})


class UndoIn(BaseModel):
    session: str = ""


@api.post("/api/undo")
def undo_route(body: UndoIn):
    res = undo(body.session[:32])
    if not res["ok"]:
        raise HTTPException(409, res["error"])
    return res
