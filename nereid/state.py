"""Persistence: one JSON file, always on.

Study progress must survive a restart on a bare install, so the
app always writes one small JSON file:

    NEREID_FILE         explicit path; ``:memory:`` disables disk (tests)
    default             ./nereid_state.json

A save from before the rename is still found: when the file is ``nereid_state.json`` and does not exist yet,
but ``academy_state.json`` (the old name) does in the same folder, the old file, its ``.bak`` and its books
folder are copied to the new name once and the app goes on from the copy. The old ones are never changed
or deleted: they stay as a fallback copy (``_carry_over``).

Safety rules:

* writes are atomic (tmp file, fsync, ``os.replace``);
* a ``.bak`` is refreshed at most once a day, and only from a file that parsed;
* a file that exists but cannot be read is **never** overwritten — it is moved
  aside to ``.corrupt-<timestamp>`` and the ``.bak`` is used instead;
* everything loaded from disk or imported is coerced to the expected shapes, so
  a hand-edited or hostile file cannot crash the app or smuggle markup into
  fields the UI treats as numbers;
* a failed save is remembered in ``last_error`` and surfaced by the overview.

The process holds the state in memory: run a single worker.
"""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import threading
import time
from pathlib import Path

from . import env, streak

log = logging.getLogger("nereid")

LOCK = threading.RLock()
_state: dict | None = None
_path_loaded: str | None = None
last_error: str = ""

VERSION = 1
MAX_IMPORT_BYTES = 8 * 1024 * 1024


FILE_NAME = "nereid_state.json"
OLD_FILE_NAME = "academy_state.json"       # the save file's name before the rename
_in_use: dict[str, str] = {}               # configured file (absolute) -> the path in use (see _carry_over)
_carry_lock = threading.Lock()             # its own lock: path() is also called under reader's lock


def path() -> str:
    """The save file: NEREID_FILE (or the old SECT_ACADEMY_FILE), else ./nereid_state.json, with a save
    from before the rename carried over to it the first time it is asked for."""
    p = env.get("FILE").strip() or FILE_NAME
    if p == ":memory:":
        return p
    key = os.path.abspath(p)
    if key not in _in_use:
        with _carry_lock:
            if key not in _in_use:
                new = Path(p)
                old = new.with_name(OLD_FILE_NAME)
                carry = new.name == FILE_NAME and not new.exists() and old.is_file()
                _in_use[key] = _carry_over(old, new) if carry else p
    return _in_use[key]


def _carry_over(old: Path, new: Path) -> str:
    """Copy a save from before the rename to the new name: its ``.bak`` and its books folder first, the main
    file last (so a copy cut short is simply made again on the next start). The old files are only read,
    never changed or deleted. -> the path to use: the new one, or, when the copy failed, the old one, which
    this run then goes on using as it did before the rename."""
    old_books, new_books = Path(f"{old}.books"), Path(f"{new}.books")
    part = Path(f"{new_books}.part")              # the books are copied here, then renamed in one step
    try:
        old_bak, new_bak = Path(f"{old}.bak"), Path(f"{new}.bak")
        if old_bak.is_file() and not new_bak.exists():
            _copy_file(old_bak, new_bak)
        if old_books.is_dir() and not new_books.exists():
            shutil.rmtree(part, ignore_errors=True)
            shutil.copytree(old_books, part)
            os.rename(part, new_books)
        _copy_file(old, new)
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(part, ignore_errors=True)
        log.warning("nereid: %s could not be copied to %s (%s); this run goes on using %s", old, new.name, e, old.name)
        return str(old)
    log.warning("nereid: your progress was copied from %s to %s; the old file is kept, unchanged", old, new.name)
    return str(new)


def _copy_file(src: Path, dst: Path) -> None:
    """Byte for byte, atomically, keeping the file's times (the daily .bak is dated by them)."""
    _atomic_write(dst, src.read_bytes())
    shutil.copystat(src, dst)


def blank_settings() -> dict:
    return {
        "courses": [],            # enrolled pack ids (a track's stages are enrolled together: engine.migrate_tracks)
        "new_per_day": 8,         # new items per course (a whole track counts as one) per day
        "session_size": 20,       # target exercises per session
        "retention": 0.9,         # FSRS desired retention
        "tz_offset_min": 0,       # learner's UTC offset (minutes east), set by the UI
        "audio": True,
        "handwriting": True,      # glyph items also asked written (hand.py); off for people who only type
    }


def blank() -> dict:
    return {
        "v": VERSION,
        "created": time.time(),
        "settings": blank_settings(),
        "cards": {},                  # item_id -> fsrs card (+ "seen")
        "days": {},                   # YYYY-MM-DD -> activity counters
        "extra_new": {},              # YYYY-MM-DD -> {course: extra new items granted today}
        "tests": [],                  # finished test summaries (bounded; "trials" in a save from before the rename)
        "open_tests": {},             # test id -> in-flight test (with answer key)
        "sessions": {},               # session_id -> issued items + what was answered (bounded)
        "open_placements": {},        # placement_id -> in-flight placement test
        "placements": {},             # course -> last placement result
        "mistakes": {},               # item_id -> {n, ts, given}: what you got wrong and still owe
        "talk_open": [],              # conversation units opened early ("start anyway")
        "drills": {},                 # kind -> {best, runs}
        "streak": streak.blank(),     # the study streak, rest days, holiday mode (streak.py)
        "dict_user": {},              # word -> your own dictionary meaning (reader.py)
        "words": {},                  # word -> {l1, form, ctx, ts}: saved to learn ("My words")
        "book_pos": {},               # book id -> reading position (character offset); the books sit beside this file
        "games": {},                  # the minigames' own log (games.py); never read by the scheduler
        "listen": {"last": {}, "slow": {}, "hard": {}},   # listening.py: last draw of questions, "slower" steps, reasons
        "aside": {},                  # item_id -> {ts, note}: cards the learner has set aside (aside.py); their own data stays in "cards"
    }


# ---------------------------------------------------------------------------
# coercion: make any loaded/imported blob safe to use
# ---------------------------------------------------------------------------
def _num(v, default=0.0, lo=None, hi=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return default
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def _int(v, default=0, lo=None, hi=None) -> int:
    return int(_num(v, default, lo, hi))


def _str(v, default="", limit=200) -> str:
    return v[:limit] if isinstance(v, str) else default


def clean_settings(raw) -> dict:
    s = blank_settings()
    if not isinstance(raw, dict):
        return s
    if isinstance(raw.get("courses"), list):
        s["courses"] = list(dict.fromkeys(_str(c, "", 64) for c in raw["courses"] if isinstance(c, str) and c))[:50]
    s["new_per_day"] = _int(raw.get("new_per_day"), 8, 0, 40)
    s["session_size"] = _int(raw.get("session_size"), 20, 5, 60)
    s["retention"] = float(_num(raw.get("retention"), 0.9, 0.8, 0.95))
    s["tz_offset_min"] = _int(raw.get("tz_offset_min"), 0, -840, 840)
    s["audio"] = raw.get("audio") if isinstance(raw.get("audio"), bool) else True
    s["handwriting"] = raw.get("handwriting") if isinstance(raw.get("handwriting"), bool) else True
    return s


def _clean_cards(raw) -> dict:
    out = {}
    if not isinstance(raw, dict):
        return out
    for k, c in raw.items():
        if not isinstance(k, str) or not isinstance(c, dict):
            continue
        reps = _int(c.get("reps"), 0, 0)
        s = float(_num(c.get("s"), 0.0, 0.0, 36500.0))
        if not reps or s <= 0:
            continue
        out[k[:64]] = {"s": s, "d": float(_num(c.get("d"), 5.0, 1.0, 10.0)),
                       "due": float(_num(c.get("due"), 0.0, 0.0)), "last": float(_num(c.get("last"), 0.0, 0.0)),
                       "reps": reps, "lapses": _int(c.get("lapses"), 0, 0),
                       "seen": float(_num(c.get("seen"), 0.0, 0.0)), **({"placed": True} if c.get("placed") is True else {}),
                       # right first answers (the exercise ladder); absent on older saves
                       **({"ok": min(reps, _int(c.get("ok"), 0, 0))} if "ok" in c else {})}
    return out


def _clean_days(raw) -> dict:
    out = {}
    if not isinstance(raw, dict):
        return out
    for k, d in raw.items():
        if not isinstance(k, str) or len(k) != 10 or not isinstance(d, dict):
            continue
        nb = d.get("new_by_course") if isinstance(d.get("new_by_course"), dict) else {}
        hb = d.get("half_by_course") if isinstance(d.get("half_by_course"), dict) else {}
        out[k] = {"answers": _int(d.get("answers"), 0, 0), "correct": _int(d.get("correct"), 0, 0),
                  "reviews": _int(d.get("reviews"), 0, 0), "new": _int(d.get("new"), 0, 0),
                  "sessions": _int(d.get("sessions"), 0, 0), "secs": _int(d.get("secs"), 0, 0),
                  "typed": _int(d.get("typed"), 0, 0),
                  "new_by_course": {_str(c, "", 64): _int(n, 0, 0) for c, n in nb.items() if isinstance(c, str)},
                  # new characters of script units, which count half against the day's allowance
                  "half_by_course": {_str(c, "", 64): _int(n, 0, 0) for c, n in hb.items() if isinstance(c, str)},
                  "courses": [_str(c, "", 64) for c in d.get("courses", []) if isinstance(c, str)]
                  if isinstance(d.get("courses"), list) else []}
    return out


def _clean_tests(raw) -> list:
    out = []
    for t in raw if isinstance(raw, list) else []:
        if not isinstance(t, dict):
            continue
        out.append({"id": _str(t.get("id"), "", 32), "course": _str(t.get("course"), "", 64),
                    "ts": float(_num(t.get("ts"), 0.0, 0.0)), "pct": _int(t.get("pct"), 0, 0, 100),
                    "passed": t.get("passed") is True, "right": _int(t.get("right"), 0, 0),
                    "total": _int(t.get("total"), 1, 1), "overtime": t.get("overtime") is True,
                    "full": t.get("full") is True,
                    "domains": [{"id": _str(d.get("id"), "", 64), "title": _str(d.get("title"), "", 120), "right": _int(d.get("right"), 0, 0),
                                 "total": _int(d.get("total"), 1, 1)} for d in (t.get("domains") if isinstance(t.get("domains"), list) else [])
                                if isinstance(d, dict)][:20]})
    return out[-200:]


def _clean_extra(raw) -> dict:
    out = {}
    for day, per in (raw.items() if isinstance(raw, dict) else []):
        if isinstance(day, str) and isinstance(per, dict):
            out[day[:10]] = {_str(c, "", 64): _int(n, 0, 0, 40) for c, n in per.items() if isinstance(c, str)}
    return out


def sanitize(data: dict) -> dict:
    """A well-formed state built from an untrusted blob (unknown keys dropped).

    A save from the app's earlier life carried a game beside the study data (``colony`` and three
    ``sect_*`` settings). Those are dropped here like any unknown key; the one thing kept from that
    block is the study streak, which used to be stored inside it."""
    from . import reader     # local import: reader imports state
    st = blank()
    st["created"] = float(_num(data.get("created"), st["created"], 0.0))
    st["settings"] = clean_settings(data.get("settings"))
    st["cards"] = _clean_cards(data.get("cards"))
    st["days"] = _clean_days(data.get("days"))
    st["extra_new"] = _clean_extra(data.get("extra_new"))
    # A save from before the rename keeps its finished tests under "trials": they load as "tests".
    st["tests"] = _clean_tests(data["tests"] if "tests" in data else data.get("trials"))
    # In-flight tests/sessions are not worth carrying across a restore.
    st["streak"] = streak.sanitize(data.get("streak"), legacy=data.get("colony"))
    to = data.get("talk_open")
    st["talk_open"] = list(dict.fromkeys(_str(u, "", 96) for u in to if isinstance(u, str) and u))[-200:] if isinstance(to, list) else []
    ms = data.get("mistakes")
    st["mistakes"] = {_str(k, "", 96): {"n": _int(v.get("n"), 1, 1, 9), "ts": float(_num(v.get("ts"), 0.0, 0.0)), "given": _str(v.get("given"), "", 200)}
                      for k, v in list(ms.items() if isinstance(ms, dict) else [])[:5000] if isinstance(k, str) and isinstance(v, dict)}
    dr = data.get("drills")
    st["drills"] = {_str(k, "", 32): {"best": _int(v.get("best"), 0, 0, 100), "runs": _int(v.get("runs"), 0, 0)}
                    for k, v in list(dr.items() if isinstance(dr, dict) else [])[:20] if isinstance(k, str) and isinstance(v, dict)}
    st["dict_user"] = reader.clean_user_entries(data.get("dict_user"))
    st["words"] = reader.clean_words(data.get("words"))
    st["book_pos"] = reader.clean_positions(data.get("book_pos"))
    pl = data.get("placements")
    st["placements"] = {_str(k, "", 64): {**{x: _int(v.get(x), 0, 0) for x in ("passed_units", "units", "placed", "asked", "right")},
                                          **{x: _str(v.get(x), "", 64) for x in ("level", "stage")}}
                        for k, v in (pl.items() if isinstance(pl, dict) else []) if isinstance(k, str) and isinstance(v, dict)}
    from . import games              # local import, as above
    st["games"] = games.sanitize(data.get("games"))
    from . import listening          # local import, as above
    st["listen"] = listening.sanitize(data.get("listen"))
    from . import aside              # local import, as above
    st["aside"] = aside.sanitize(data.get("aside"), st["words"])
    return st


def _looks_like_state(data) -> bool:
    return isinstance(data, dict) and isinstance(data.get("cards"), dict)


def _read(p: Path):
    """-> (state | None, problem). problem is '' when missing, else why it failed."""
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, ""
    except Exception as e:  # noqa: BLE001
        return None, f"unreadable: {e}"
    try:
        data = json.loads(raw)
    except Exception as e:  # noqa: BLE001
        return None, f"not valid JSON: {e}"
    if not _looks_like_state(data):
        return None, "not a saved-progress file"
    try:
        return sanitize(data), ""
    except Exception as e:  # noqa: BLE001
        return None, f"could not be read as saved progress: {e}"


def _atomic_write(target: Path, data: str | bytes) -> None:
    tmp = target.with_name(target.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data.encode("utf-8") if isinstance(data, str) else data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)


def get() -> dict:
    """The live state dict (loaded lazily). Mutate under ``LOCK`` then ``save()``."""
    global _state, _path_loaded, last_error
    with LOCK:
        p = path()
        if _state is not None and _path_loaded == p:
            return _state
        st = None
        if p != ":memory:":
            target, bak = Path(p), Path(p + ".bak")
            st, problem = _read(target)
            if st is not None:
                # A good main file: refresh the daily backup from it (atomically).
                try:
                    if not bak.exists() or time.time() - bak.stat().st_mtime > 86400:
                        _atomic_write(bak, target.read_text(encoding="utf-8"))
                except Exception as e:  # noqa: BLE001
                    log.warning("nereid: could not refresh backup: %s", e)
            elif problem:
                # The file exists but is damaged. Never overwrite it: move it aside.
                aside = Path(f"{p}.corrupt-{int(time.time())}")
                n = 1
                while aside.exists():                 # never clobber earlier evidence
                    n += 1
                    aside = Path(f"{p}.corrupt-{int(time.time())}-{n}")
                try:
                    os.replace(target, aside)
                except Exception:  # noqa: BLE001
                    aside = target
                st, bak_problem = _read(bak)
                last_error = (f"Your saved progress file was damaged ({problem}) and was kept at {aside.name}. "
                              + ("Yesterday's backup was restored." if st is not None
                                 else "No usable backup was found, so you are starting afresh."))
                log.error("nereid: %s %s", last_error, bak_problem)
        _state, _path_loaded = st or blank(), p
        return _state


def save() -> None:
    global last_error
    with LOCK:
        if _state is None:
            return
        p = path()
        if p == ":memory:":
            return
        try:
            target = Path(p)
            target.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write(target, json.dumps(_state, ensure_ascii=False))
            if last_error.startswith("Progress could not be saved"):
                last_error = ""
        except Exception as e:  # noqa: BLE001 — never let a disk error break a study session
            last_error = f"Progress could not be saved ({e}). Check disk space and permissions for {p}."
            log.error("nereid: %s", last_error)


def take_error() -> str:
    """The pending load/save problem, for the UI to show."""
    return last_error


def reset_for_tests() -> dict:
    """Fresh in-memory state (call with NEREID_FILE=:memory:)."""
    global _state, _path_loaded, last_error
    with LOCK:
        _state, _path_loaded, last_error = blank(), path(), ""
        return _state


def export() -> dict:
    with LOCK:
        out = json.loads(json.dumps(get()))
        for key in ("open_tests", "sessions", "open_placements"):
            out.pop(key, None)
        return out


def import_(data, probe=None) -> bool:
    """Replace state from an exported blob.

    The blob is coerced to the expected shapes, then ``probe`` (the engine's
    overview) is run against it; if anything raises, the previous state stays.
    """
    global _state, _path_loaded
    if not _looks_like_state(data):
        return False
    with LOCK:
        previous = get()
        try:
            candidate = sanitize(data)
            _state, _path_loaded = candidate, path()
            if probe is not None:
                probe()
        except Exception as e:  # noqa: BLE001
            log.warning("nereid: import rejected: %s", e)
            _state = previous
            return False
        save()
        return True
