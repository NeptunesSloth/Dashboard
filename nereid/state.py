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
* a ``.bak`` is refreshed at most once a day (at a start or a day's first save), and only from a file that parsed;
* dated copies are kept in ``<file>.backups/`` (``<YYYY-MM-DD>.json``: the save as it stood when that day
  began): one a day for the last 7, one a week for the last 8 weeks, one a month for the last 12 months,
  pruned by what is there, never against the clock (``_keep``); and the save as it stood before each
  restore (``before-restore-*.json``, the last 3). A copy that cannot be made never stops a start or a save;
* a file that exists but cannot be read is **never** overwritten — it is moved
  aside to ``.corrupt-<timestamp>`` and the newest copy that reads is used instead (the ``.bak`` or a dated
  one; "newest" is the one that has seen the most saves, ``rev``, so a wrong clock cannot pick an old one).
  A save file that is gone while copies of it exist is restored the same way;
* everything loaded from disk or imported is coerced to the expected shapes, so
  a hand-edited or hostile file cannot crash the app or smuggle markup into
  fields the UI treats as numbers;
* a failed save is remembered in ``save_error`` until a save works again, and what went wrong at the start
  in ``last_error`` until it has been read; the overview carries both (``take_error``) and the page keeps
  them in view.

The process holds the state in memory: run a single worker.
"""
from __future__ import annotations

import datetime as _dt
import json
import logging
import math
import os
import re
import shutil
import stat
import threading
import time
from pathlib import Path

from . import clock, env, streak

log = logging.getLogger("nereid")

LOCK = threading.RLock()
_state: dict | None = None
_path_loaded: str | None = None
last_error: str = ""     # what went wrong at the start (a damaged or missing file), until the learner has read it
save_error: str = ""     # why the last save failed; "" as soon as a save works again

VERSION = 1
# The largest backup a restore takes. A save holds at most a card for every item of every course (about
# 6 MB), 3000 saved words and 3000 dictionary entries of your own in each of five languages (some 35 MB with
# every text at its longest, in Chinese), and the bounded logs: the fullest save must still fit (a test
# builds one). A year of five languages and two certificates, as measured, is under 5 MB.
MAX_IMPORT_BYTES = 64 * 1024 * 1024
MAX_DAYS = 1100          # day records kept (see _clean_days)

# Dated copies of the save file, kept beside it (the module text above; ``_dated_copy``).
BACKUPS_SUFFIX = ".backups"
KEEP_DAILY, KEEP_WEEKLY, KEEP_MONTHLY = 7, 8, 12
KEEP_BEFORE_RESTORE = 3
_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")
_BEFORE = re.compile(r"^before-restore-[0-9-]+\.json$")
_REV_TAIL = re.compile(rb'"rev": (\d+)\}\s*$')
_rev = 0                 # the saves this file has seen: written last in it, so the newest of several copies is known
_copied_day = ""         # the day whose dated copy has been seen to (a save then compares a string, not the disk)
backup_error = ""        # why the last dated copy could not be made ("" when it could)
_last_copy: tuple = ((), "")   # (the folder's copies as last listed, the day of the one made last): see backups()
# Windows: a virus scanner, the search indexer or a sync tool may hold a file just written for a moment, and the
# write or the rename is then refused. Such a refusal is tried again a few times before the save is given up.
_RETRY = (0.02, 0.05, 0.1, 0.2, 0.4) if os.name == "nt" else ()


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
        "clock": clock.blank(),       # the instants the date is checked against (clock.py)
        "pace": {},                   # course -> {per_day, exam, final}: a pace per course, an exam date (pace.py)
        "tally": {"since": "", "days": {}, "all": {}},   # reviews answered / right per course and day (standing.py): the pass rate on Progress
        "prompts": {"on": {"sure": True, "why": "auto", "pre": True}, "sure_wrong": {}, "pre": {}},   # prompts.py: the switches, sure but wrong, pre-questions offered
        "tables": {"clean": {}, "acr": {}},   # tables written from memory, acronym lists (tables.py): practice only, never scheduled
        "recall": {"units": {}, "off": []},              # recall.py: per unit the last blank-page recall (day, points ticked); the switches
        "putback": {},                # conversation id -> {ts, n, same, mine}: put back into its language (lang_practice.py), practice only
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


MAX_COURSES = 400      # every course file that ships (a language is many: its levels and add-ons) and My words, with room


def clean_settings(raw) -> dict:
    s = blank_settings()
    if not isinstance(raw, dict):
        return s
    if isinstance(raw.get("courses"), list):
        s["courses"] = list(dict.fromkeys(_str(c, "", 64) for c in raw["courses"] if isinstance(c, str) and c))[:MAX_COURSES]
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
        for f in ("undos", "most"):     # answers taken back (undo.py); the most one session answered (engine.answer)
            if _int(d.get(f), 0, 0):    # kept only where there were any
                out[k][f] = _int(d.get(f), 0, 0)
    # One record a day is the one part of a save that grows for ever. Progress shows a year at most, so the
    # newest three years are kept (about a quarter of a megabyte); older days are let go at a start.
    return {k: out[k] for k in sorted(out)[-MAX_DAYS:]} if len(out) > MAX_DAYS else out


def _clean_tests(raw) -> list:
    from . import mock               # (the newest tests also keep every question, for their review: mock.py)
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
                                if isinstance(d, dict)][:20], **mock.clean_detail(t)})
    return mock.trim(out[-200:])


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
    st["clock"] = clock.sanitize(data.get("clock"), st["cards"])
    from . import pace               # local import, as above
    st["pace"] = pace.sanitize(data.get("pace"))
    from . import standing           # local import, as above
    st["tally"] = standing.sanitize(data.get("tally"))
    from . import prompts            # local import, as above
    st["prompts"] = prompts.sanitize(data.get("prompts"))
    from . import tables             # local import, as above
    st["tables"] = tables.sanitize(data.get("tables"))
    from . import recall             # local import, as above
    st["recall"] = recall.sanitize(data.get("recall"))
    from . import lang_practice      # local import, as above
    st["putback"] = lang_practice.sanitize(data.get("putback"))
    return st


def _looks_like_state(data) -> bool:
    return isinstance(data, dict) and isinstance(data.get("cards"), dict)


def _load(p: Path):
    """-> (state | None, problem, rev). problem is '' when missing, else why it failed; rev: the saves the
    file has seen (-1 for a file written before they were counted)."""
    raw = None
    for wait in (0.0, *_RETRY):               # (Windows: a scanner holding the file for a moment is waited for)
        if wait:
            time.sleep(wait)
        try:
            raw = p.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return None, "", -1
        except PermissionError as e:
            refused = e
        except Exception as e:  # noqa: BLE001
            return None, f"unreadable: {e}", -1
    if raw is None:
        return None, f"unreadable: {refused}", -1
    try:
        data = json.loads(raw)
    except Exception as e:  # noqa: BLE001
        return None, f"not valid JSON: {e}", -1
    if not _looks_like_state(data):
        return None, "not a saved-progress file", -1
    try:
        return sanitize(data), "", _int(data.get("rev"), -1, -1)
    except Exception as e:  # noqa: BLE001
        return None, f"could not be read as saved progress: {e}", -1


def _read(p: Path):
    """-> (state | None, problem). problem is '' when missing, else why it failed."""
    return _load(p)[:2]


class ReadOnlyFile(PermissionError):
    """The file to be replaced is itself marked read-only: waiting will not change that (``_atomic_write``)."""


def _read_only(target: Path) -> bool:
    """Is the file there and marked read-only (Windows' Read-only box: its attribute; elsewhere: no write bit)?"""
    try:
        s = os.stat(target)
    except OSError:
        return False
    if getattr(s, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_READONLY", 0):
        return True
    return not s.st_mode & stat.S_IWUSR


def _atomic_write(target: Path, data: str | bytes) -> None:
    tmp = target.with_name(target.name + ".tmp")
    payload = data.encode("utf-8") if isinstance(data, str) else data
    for wait in (0.0, *_RETRY):
        if wait:
            time.sleep(wait)
        try:
            with open(tmp, "wb") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, target)
            return
        except PermissionError as e:           # held by another program for a moment (see _RETRY) ...
            if _read_only(target):             # ... unless the file is marked read-only: that does not clear, so no wait
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise ReadOnlyFile(f"{target} is marked read-only") from e
            refused = e
    raise refused


# ---------------------------------------------------------------------------
# copies of the save file: the daily .bak, and the dated ones in <file>.backups/
# ---------------------------------------------------------------------------
def _today(st: dict, now: float) -> str:
    """The learner's day (their own time zone), or "" for a clock no date can be made of."""
    try:
        return streak.today(st, now)
    except (OverflowError, OSError, ValueError):
        return ""


def _keep(days, revs: dict | None = None) -> set[str]:
    """Which dated copies stay: the newest ``KEEP_DAILY``; the newest copy of each of the newest ``KEEP_WEEKLY``
    weeks that have one; the newest of each of the newest ``KEEP_MONTHLY`` months. Counted over the copies that
    are there, never against today's date: a clock a year out can add one odd copy, it cannot empty the folder.
    ``revs`` ({day: the saves that copy had seen}): the daily ones are then the ones MADE last, not the ones
    named latest, so a week of copies named by a clock a year ahead cannot push out the days after it."""
    days = sorted(set(days), reverse=True)
    keep = set(sorted(days, key=lambda d: (revs.get(d, -1), d), reverse=True)[:KEEP_DAILY] if revs else days[:KEEP_DAILY])
    for bucket, n in ((lambda d: _dt.date.fromisoformat(d).isocalendar()[:2], KEEP_WEEKLY), (lambda d: d[:7], KEEP_MONTHLY)):
        seen: list = []
        for d in days:                         # newest first: the first met of a week or a month is its newest
            b = bucket(d)
            if b in seen:
                continue
            if len(seen) >= n:
                break
            seen.append(b)
            keep.add(d)
    return keep


def _dated(d: Path) -> dict[str, Path]:
    """{day: file} of the dated copies in a folder (anything else in it is left alone)."""
    out = {}
    try:
        for f in d.iterdir():
            m = _DATED.match(f.name)
            if m:
                try:
                    _dt.date.fromisoformat(m.group(1))
                    out[m.group(1)] = f
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def _prune(d: Path, made: str = "") -> None:
    """``made``: the copy just written, which is never the one let go (its name comes from the clock, which
    may have gone back since the others were made)."""
    dated = _dated(d)
    keep = _keep(dated, {day: _file_rev(f) for day, f in dated.items()})
    gone = [f for day, f in dated.items() if day not in keep and f.name != made]
    try:
        before = sorted((f for f in d.iterdir() if _BEFORE.match(f.name) and f.name != made),
                        key=lambda f: (_file_rev(f), f.name))
        gone += before[:max(0, len(before) - (KEEP_BEFORE_RESTORE - (1 if made and _BEFORE.match(made) else 0)))]
    except OSError:
        pass
    for f in gone:
        try:
            f.unlink()
        except OSError:
            pass


def _copy_to_backups(target: Path, name: str, raw: bytes | None = None) -> bool:
    """The save file as it stands, copied (atomically) into its backups folder under ``name``; only a file
    that reads as a save is copied. -> whether a copy was made. Raises what the disk raises."""
    if raw is None:
        raw = target.read_bytes()
        if not _looks_like_state(json.loads(raw)):
            return False
    d = Path(f"{target}{BACKUPS_SUFFIX}")
    d.mkdir(parents=True, exist_ok=True)
    _atomic_write(d / name, raw)
    _prune(d, name)
    return True


def _dated_copy(target: Path, day: str, read_ok: bool = False) -> None:
    """Once a day, at the first start or the first save of it (an app left running makes its copies too): the
    save file as it stands, so as the day before left it, is kept as the ``.bak`` (when that is a day old or
    there is none) and as the day's dated copy (when the day has none). ``read_ok``: the file has just been
    read as a save. One try a day; a failure is kept in ``backup_error`` and never raised. (A fresh install's
    first day has nothing from before it to keep: its first copies are made at its next start or day.)"""
    global _copied_day, backup_error
    if not day or day == _copied_day:
        return
    _copied_day = day
    try:
        if not target.is_file():
            return
        bak, dated = Path(f"{target}.bak"), Path(f"{target}{BACKUPS_SUFFIX}") / f"{day}.json"
        # (abs: a .bak dated after today, left by a clock that ran ahead, is refreshed too, not kept for good)
        stale = not bak.exists() or abs(time.time() - bak.stat().st_mtime) > 86400
        if dated.exists() and _out_of_turn(dated):
            dated.unlink()                      # made under a clock that ran ahead: older than copies named before it
        if not stale and dated.exists():
            return
        raw = target.read_bytes()
        if not read_ok and not _looks_like_state(json.loads(raw)):
            return                              # never a copy of a file that is not a save
        if stale:
            _atomic_write(bak, raw)
        if not dated.exists():
            _copy_to_backups(target, dated.name, raw)
        backup_error = ""
    except Exception as e:  # noqa: BLE001 — a copy that cannot be made must never stop a start or a save
        backup_error = f"The automatic copy of {day} could not be made ({e})."
        log.warning("nereid: %s", backup_error)


def _out_of_turn(f: Path) -> bool:
    """A dated copy that has seen fewer saves than a copy named before it: it was named by a clock that ran
    ahead (the day it names came round later), so it does not hold that day, and the day's own copy replaces it."""
    mine = _file_rev(f)
    return mine >= 0 and any(day < f.name[:10] and _file_rev(g) > mine for day, g in _dated(f.parent).items())


def _file_rev(f: Path) -> int:
    """The saves a copy has seen, read from its last bytes (-1: not said)."""
    try:
        with open(f, "rb") as fh:
            fh.seek(max(0, f.stat().st_size - 64))
            m = _REV_TAIL.search(fh.read())
        return int(m.group(1)) if m else -1
    except (OSError, ValueError):
        return -1


def _copies(p: str) -> list[Path]:
    """Every copy of the save file there is, the newest first: by the saves each has seen, then by its time."""
    d = Path(p + BACKUPS_SUFFIX)
    found = [Path(p + ".bak"), *_dated(d).values()]
    try:
        found += [f for f in d.iterdir() if _BEFORE.match(f.name)]
    except OSError:
        pass
    ranked = []
    for f in found:
        try:
            ranked.append((_file_rev(f), f.stat().st_mtime, f))
        except OSError:
            pass
    return [f for _, _, f in sorted(ranked, key=lambda r: (r[0], r[1]), reverse=True)]


def backups() -> dict:
    """Where progress is kept, for the page: the save file, the folder of its dated copies with the newest
    one's day and how many there are, the folder of imported books (which no backup file holds), any problem."""
    p = path()
    if p == ":memory:":
        return {"file": "", "dir": "", "books": "", "last": "", "count": 0, "bytes": 0, "error": ""}
    global _last_copy
    d = Path(p + BACKUPS_SUFFIX)
    dated = _dated(d)
    seen = []
    for day, f in dated.items():
        try:
            s = f.stat()
            seen.append((day, s.st_size, s.st_mtime_ns))
        except OSError:
            pass
    # The newest copy is the one made last: the one that has seen the most saves, not the latest name (a copy
    # named while the clock was a year ahead is not the newest). Read again only when the folder has changed.
    key = tuple(sorted(seen))
    if _last_copy[0] != key:
        made = max(seen, key=lambda r: (_file_rev(dated[r[0]]), r[2]), default=("",))
        _last_copy = (key, made[0])
    return {"file": os.path.abspath(p), "dir": os.path.abspath(d), "books": os.path.abspath(p + ".books"),
            "last": _last_copy[1], "count": len(seen), "bytes": sum(r[1] for r in seen), "error": backup_error}


def get() -> dict:
    """The live state dict (loaded lazily). Mutate under ``LOCK`` then ``save()``."""
    global _state, _path_loaded, last_error, _rev, _copied_day
    with LOCK:
        p = path()
        if _state is not None and _path_loaded == p:
            return _state
        st = None
        _rev, _copied_day = 0, ""
        if p != ":memory:":
            target = Path(p)
            st, problem, rev = _load(target)
            copies = _copies(p) if st is None else []
            if st is not None:
                # A good main file: refresh the daily backup from it, and keep it as the day's dated copy.
                _dated_copy(target, _today(st, time.time()), read_ok=True)
            elif problem or copies:
                # The file is damaged, or gone while copies of it exist. A damaged one is never overwritten:
                # it is moved aside. Then the newest copy that reads is restored.
                aside = target
                if problem:
                    aside = Path(f"{p}.corrupt-{int(time.time())}")
                    n = 1
                    while aside.exists():                 # never clobber earlier evidence
                        n += 1
                        aside = Path(f"{p}.corrupt-{int(time.time())}-{n}")
                    try:
                        os.replace(target, aside)
                    except Exception:  # noqa: BLE001
                        try:                              # (held open elsewhere: a copy of it is kept instead)
                            shutil.copy2(target, aside)
                        except Exception:  # noqa: BLE001
                            aside = target
                used, why = None, []
                for f in copies:
                    st, bad, rev = _load(f)
                    if st is not None:
                        used = f
                        break
                    why.append(f"{f.name}: {bad}")
                last_error = ((f"Your saved progress file was damaged ({problem}) and was kept at {aside.name}. " if problem
                               else f"Your saved progress file ({target.name}) was not found. ")
                              + (f"The newest backup was restored ({used.name})." if used is not None
                                 else "No usable backup was found, so you are starting afresh."))
                log.error("nereid: %s %s", last_error, "; ".join(why))
            # Count on from the newest copy there is: a save put back by hand from an older copy then still
            # writes the highest number, so it is the one a later restore takes.
            _rev = max([rev, *(_file_rev(f) for f in _copies(p))])
        _state, _path_loaded = st or blank(), p
        return _state


def save() -> None:
    global save_error, _rev
    with LOCK:
        if _state is None:
            return
        p = path()
        if p == ":memory:":
            return
        try:
            target = Path(p)
            target.parent.mkdir(parents=True, exist_ok=True)
            # The first save of a new day (an app left running overnight): what is on disk becomes the day's copy.
            _dated_copy(target, _today(_state, time.time()))
            _rev = max(0, _rev) + 1
            _atomic_write(target, json.dumps({**_state, "rev": _rev}, ensure_ascii=False))
            save_error = ""
        except ReadOnlyFile:
            save_error = (f"Progress could not be saved: the save file {os.path.abspath(p)} is marked read-only. In "
                          "its Properties, clear Read-only. Keep the app open: everything since the last save is "
                          "still here, and the next save that works keeps all of it.")
            log.error("nereid: %s", save_error)
        except Exception as e:  # noqa: BLE001 — never let a disk error break a study session
            save_error = (f"Progress could not be saved ({e}). Free some disk space, or check that this folder can be "
                          f"written to: {os.path.dirname(os.path.abspath(p))}. Keep the app open: everything since the "
                          "last save is still here, and the next save that works keeps all of it.")
            log.error("nereid: %s", save_error)


def take_error() -> str:
    """The pending problem, for the page to show: a save that is failing now, else what went wrong at the start."""
    return save_error or last_error


def unsaved() -> bool:
    """Whether the last save failed (what has been done since then is in memory only)."""
    return bool(save_error)


def dismiss_error() -> None:
    """The learner has read what went wrong at the start (a damaged or missing file, a backup restored)."""
    global last_error
    last_error = ""


def reset_for_tests() -> dict:
    """Fresh in-memory state (call with NEREID_FILE=:memory:)."""
    global _state, _path_loaded, last_error, save_error, _rev, _copied_day, backup_error
    with LOCK:
        _state, _path_loaded, last_error, save_error = blank(), path(), "", ""
        _rev, _copied_day, backup_error = 0, "", ""
        return _state


def export() -> dict:
    with LOCK:
        out = json.loads(json.dumps(get()))
        for key in ("open_tests", "sessions", "open_placements"):
            out.pop(key, None)
        return out


restore_error = ""       # why the last restore was refused before anything was replaced ("" when it was not)


def import_(data, probe=None) -> bool:
    """Replace state from an exported blob.

    The save file as it stands is copied first (``_before_restore``); when no copy of it can be made, nothing is
    replaced (``restore_error`` says why). The blob is coerced to the expected shapes, then ``probe`` (the
    engine's overview) is run against it; if anything raises, the previous state stays.
    """
    global _state, _path_loaded, restore_error
    restore_error = ""
    if not _looks_like_state(data):
        return False
    with LOCK:
        previous = get()
        p = path()
        try:                                  # the save file as it stands, read before the probe can write over it
            was = Path(p).read_bytes() if p != ":memory:" else None
        except FileNotFoundError:
            was = None
        except OSError as e:
            restore_error = f"Your progress as it stands could not be read to keep a copy of it first ({e}). Nothing was replaced."
            return False
        if not _before_restore(was):
            return False
        try:
            candidate = sanitize(data)
            _state, _path_loaded = candidate, p
            if probe is not None:
                probe()
        except Exception as e:  # noqa: BLE001
            log.warning("nereid: import rejected: %s", e)
            _state = previous
            save()                            # (the probe may have saved what it was given: the file is put back)
            return False
        save()
        if not save_error:
            # The restored save is now the newest: the .bak becomes a copy of it, so a save damaged before the
            # next day's copies is put back to what was restored, not to the progress the restore replaced
            # (that is in the before-restore copy, and the day's dated copy holds the day's start).
            try:
                _atomic_write(Path(f"{p}.bak"), Path(p).read_bytes())
            except Exception as e:  # noqa: BLE001
                log.warning("nereid: the .bak could not be brought up to the restored save (%s)", e)
        return True


def _before_restore(was: bytes | None) -> bool:
    """A restore replaces everything: the save file as it stood (``was``) is first kept in the backups folder
    (``before-restore-<date>-<time>.json``, the last few), so a restore from the wrong file can be undone. When
    that folder cannot be written, the copy goes beside the save file (``<file>.before-restore.json``, the last
    one only); when neither can be made -> False and ``restore_error``: the restore must not go ahead."""
    global backup_error, restore_error
    p = path()
    if p == ":memory:" or not was:
        return True
    try:
        stamp = time.strftime("%Y-%m-%d-%H%M%S", time.gmtime(max(0.0, time.time())))
        d = Path(p + BACKUPS_SUFFIX)
        name, n = f"before-restore-{stamp}.json", 1
        while (d / name).exists():
            n += 1
            name = f"before-restore-{stamp}-{n}.json"
        _copy_to_backups(Path(p), name, was)
        return True
    except Exception as e:  # noqa: BLE001
        first = e
    try:
        _atomic_write(Path(f"{p}.before-restore.json"), was)
        backup_error = f"The copy made before a restore could not go in the backups folder ({first}); it is beside the save file."
        log.warning("nereid: %s", backup_error)
        return True
    except Exception as e:  # noqa: BLE001
        restore_error = (f"A copy of your progress as it stands could not be made first ({first}; {e}), so nothing was "
                         "replaced. Free some disk space, or check that the folder your progress is kept in can be written to.")
        log.warning("nereid: %s", restore_error)
        return False
