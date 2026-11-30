"""Undo the last answer: after a mis-click or a slip of the hand, the answer just given is taken back, once, and the
same exercise is answered again.

What an answer in a session changes is small and known: the card of each item answered (a picture's pins all at
once), the day's record, the session's own record of what it issued and what was answered, the mistakes list, the
minigames' miss log and confusion pairs (both under ``state["games"]``), and the clock block (clock.py). Before an
answer, ``answered`` copies exactly those parts; after it, it keeps a fingerprint of what they became. ``undo``
puts the copies back, so the state is again what it was before the answer, and the session's record says the item
was never answered: the next answer to it is a first answer, graded and scheduled as one. The streak is not among
the parts: it is only ever marked when a session is closed (``engine.finish_session``), and closing a session
ends what can be undone in it.

The rules:

* **One level, the last answer only.** The copy is held in memory, for the newest session only, until the next
  answer is sent, the session is closed or a newer one opened, the state replaced by a restore, or the app
  restarted. Undo cannot itself be undone.
* **Once per item per session.** The verdict has already shown the answer, so undo must not become a way to peek
  and answer again without limit: the answer given again after an undo is graded and scheduled normally (a
  mis-click is what undo is for), but that item's answers cannot be undone again in this session. Each undo is
  counted in the day's record (``undos``), shown nowhere but in the statistics, so the learner can see the habit.
* **Only a session's answers.** Tests, mock exams, placement tests and the minigames have their own routes and are
  never wrapped here, so there is nothing to undo after them. A listening conversation is left out: its questions
  are answered one by one on their own route and the card is graded by ``listening.answer`` itself.
* **Exactly, or not at all.** If anything those parts hold has changed since the answer (another window answered,
  for instance), or the card has been set aside since, the undo is refused and nothing is touched.

Nothing is written to the save for this but the restored state itself (and the day's count).
"""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import engine, state

_ABSENT = object()
_last: dict | None = None                 # the one answer that can be undone: its session, items, copies, fingerprint
_used: dict[str, set[str]] = {}            # session -> the items whose answers were undone in it (once each)


def _parts(st: dict, sid: str, items: list[str], day: str) -> dict:
    """The parts of the state an answer can change, as they stand (references, not copies)."""
    def top(k):
        return st[k] if k in st else _ABSENT
    return {"cards": {i: st["cards"].get(i, _ABSENT) for i in items},
            "day": st.get("days", {}).get(day, _ABSENT),
            "rec": st.get("sessions", {}).get(sid, _ABSENT),
            "mistakes": top("mistakes"), "games": top("games"), "clock": top("clock")}


def _fingerprint(parts: dict) -> str:
    return json.dumps(parts, sort_keys=True, default=lambda o: "<absent>" if o is _ABSENT else repr(o))


def _newest(st: dict) -> str | None:
    sessions = st.get("sessions") or {}
    return max(sessions, key=lambda k: sessions[k].get("started", 0)) if sessions else None


def forget() -> None:
    global _last
    _last = None


def answered(session, items: list[str], run, now: float | None = None) -> dict:
    """Run one answer (``run(now)``, a call of ``engine.answer`` or ``engine.answer_picture``) so that it can be
    undone: the parts it may change are copied first. The result says ``undo: True`` when it can be."""
    global _last
    now = now or time.time()
    with state.LOCK:
        _last = None                                  # the next answer is sent: the one before can no longer be undone
        st = state.get()
        rec = (st.get("sessions") or {}).get(session) if isinstance(session, str) else None
        day = engine.day_of(st, now)
        ok = bool(rec) and not rec.get("done") and items and not (_used.get(session, set()) & set(items))
        before = copy.deepcopy(_parts(st, session, items, day), {id(_ABSENT): _ABSENT}) if ok else None
        res = run(now)
        if before is not None and res.get("ok"):
            _last = {"sid": session, "items": list(items), "day": day, "now": now, "st": st, "before": before,
                     "after": _fingerprint(_parts(st, session, items, day))}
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
        sid, items, day, before = session, last["items"], last["day"], last["before"]
        rec = (st.get("sessions") or {}).get(sid)
        if not rec or rec.get("done") or _newest(st) != sid:
            return {"ok": False, "error": "This session has ended, so its answers stay as they are."}
        aside = engine._aside(st)
        if any(i in aside for i in items):
            return {"ok": False, "error": "That card has been set aside, so its answer stays as it was."}
        if _fingerprint(_parts(st, sid, items, day)) != last["after"]:
            return {"ok": False, "error": "Something has changed since that answer, so it can no longer be undone."}
        for i, card in before["cards"].items():
            if card is _ABSENT:
                st["cards"].pop(i, None)
            else:
                st["cards"][i] = card
        if before["day"] is _ABSENT:
            st["days"].pop(day, None)
        else:
            st["days"][day] = before["day"]
        st["sessions"][sid] = before["rec"]
        for k in ("mistakes", "games", "clock"):
            if before[k] is _ABSENT:
                st.pop(k, None)
            else:
                st[k] = before[k]
        d = engine._day(st, last["now"])              # the count of undos: the day's own, seen only in the statistics
        d["undos"] = d.get("undos", 0) + 1
        for old in [k for k in _used if k not in st["sessions"]]:
            _used.pop(old, None)
        _used.setdefault(sid, set()).update(items)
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
