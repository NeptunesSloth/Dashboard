"""A year on one machine with no updates: what a year of daily use showed, held here.

* the save file has dated copies beside it (seven days, eight weeks, twelve months), made at the first save of
  each day and at a start, pruned by what is there; a damaged or missing save is restored from the newest copy
  whatever the clock said; a restore keeps what it replaces and refuses to replace progress with nothing;
* a save that fails is said on every answer until one works;
* a date that reads wrong (a year behind, a year ahead) is said on Home and nothing is scheduled against it;
  a few hours of travel change nothing; the turn of the year and 29 February are ordinary days;
* opening a page does not rewrite the save file, and Home does not walk every card for every conversation;
* what is kept in memory and in the save stays bounded.
"""
import datetime as dt
import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import app as server
from nereid import clock, drills, engine, games, listening, packs, reader, state, streak
from nereid.app import app

DAY = 86400.0
T0 = dt.datetime(2027, 3, 1, 19, 0, tzinfo=dt.timezone.utc).timestamp()      # a Monday evening
STATIC = Path(__file__).resolve().parent.parent / "nereid" / "static"


def _lang() -> str:
    units = []
    for u in range(4):
        items = "\n".join(f"      - {{id: y-{u}-{i:02d}, type: vocab, l2: zot{u}{chr(97 + i)}, l1: thing {u} {i}}}" for i in range(12))
        units.append(f"  - id: y-{u}\n    title: Unit {u}\n    goal: I can.\n    notes: Notes.\n    items:\n{items}")
    return ("id: yearish-a1\ntitle: Yearish A1\nkind: language\nlanguage: Yearish\nlang: fr-FR\nblurb: A small language.\nunits:\n"
            + "\n".join(units) + "\n")


def _cert() -> str:
    units = []
    for dom, uid in (("1", "yc-1"), ("2", "yc-2")):
        items = [f"      - {{id: {uid}-q{i}, type: mcq, q: 'Question {uid}{i}?', choices: [right{i}, wrongA{i}, wrongB{i}, wrongC{i}], "
                 f"answer: 0, why: Because {i}.}}" for i in range(10)]
        units.append(f"  - id: {uid}\n    title: Unit {dom}\n    goal: I can.\n    notes: Notes.\n    domain: '{dom}'\n    items:\n" + "\n".join(items))
    return ("id: yearcert\ntitle: Year Cert\nkind: cert\nblurb: A tiny cert.\n"
            "exam: {name: Year Cert, code: YC-1, questions: 10, minutes: 10, pass_pct: 80,\n"
            "       domains: [{id: '1', title: One, weight: 50}, {id: '2', title: Two, weight: 50}]}\n"
            "units:\n" + "\n".join(units) + "\n")


class Clock:
    """The device's clock, as the whole app reads it."""
    now = T0


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    courses = tmp_path / "courses"
    courses.mkdir()
    (courses / "lang.yaml").write_text(_lang(), encoding="utf-8")
    (courses / "cert.yaml").write_text(_cert(), encoding="utf-8")
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    monkeypatch.setattr(packs, "PACK_DIR", courses)
    Clock.now = T0
    monkeypatch.setattr(time, "time", lambda: Clock.now)
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    monkeypatch.undo()
    state._state = None
    packs.load_all(force=True)
    state.reset_for_tests()


def _on_disk(tmp_path, monkeypatch) -> Path:
    """Keep progress in a real file, as a fresh start of the app would."""
    f = tmp_path / "save" / "nereid_state.json"
    monkeypatch.setenv("NEREID_FILE", str(f))
    state._state = None
    return f


def _restart():
    state._state = None
    return state.get()


def _truth(ex):
    res = engine.check(packs.item_index()[ex["item"]], ex["mode"], "x")
    return res.get("expected_list") or res["expected"]


def _study(course="yearish-a1", wrong=()):
    """One session at the clock's time, every answer right unless named. -> what happened."""
    s = engine.build_session(course, now=Clock.now)
    out = {"answers": 0, "scheduled": 0, "held": 0, "session": s}
    for ex in s["exercises"]:
        if ex["mode"] == "intro" or ex.get("echo"):
            continue
        Clock.now += 5
        r = engine.answer(ex["item"], ex["mode"], "zzz" if ex["item"] in wrong else _truth(ex), session=s["session"], now=Clock.now)
        assert r["ok"], r
        out["answers"] += 1
        out["scheduled"] += "next_days" in r
        out["held"] += bool(r.get("held"))
    out["finish"] = engine.finish_session(session=s["session"], now=Clock.now) if s.get("session") else {}
    Clock.now += 60
    return out


def _days_of_study(n: int):
    """``n`` evenings of study, one session of each course a day; the clock ends on the last evening."""
    engine.enroll("yearish-a1")
    engine.enroll("yearcert")
    for d in range(n):
        Clock.now = T0 + d * DAY
        engine.overview(now=Clock.now)
        _study("yearish-a1")
        _study("yearcert")
    Clock.now = T0 + (n - 1) * DAY + 600


def _cards() -> str:
    return json.dumps(state.get()["cards"], sort_keys=True)


# ---------------------------------------------------------------------------
# copies of the save file
# ---------------------------------------------------------------------------
def test_a_dated_copy_is_made_at_the_first_save_of_each_day_without_a_restart(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    backups = Path(f"{f}.backups")
    engine.enroll("yearish-a1")
    _study()
    day1 = json.loads(f.read_text(encoding="utf-8"))
    assert day1["cards"] and day1["rev"] > 1
    assert not backups.exists() and not Path(f"{f}.bak").exists()         # the first day: nothing older to keep yet
    # the next day, the app still running: the first save of the day keeps the file as the day before left it
    Clock.now = T0 + DAY
    engine.overview(now=Clock.now)                                        # (opening Home is that first save: the day's record)
    copy = backups / "2027-03-02.json"
    assert copy.is_file() and json.loads(copy.read_text(encoding="utf-8")) == day1
    assert json.loads(Path(f"{f}.bak").read_text(encoding="utf-8")) == day1           # the .bak no longer waits for a start
    _study()
    assert json.loads(copy.read_text(encoding="utf-8")) == day1 and [p.name for p in backups.iterdir()] == [copy.name]
    assert len(json.loads(f.read_text(encoding="utf-8"))["cards"]) > len(day1["cards"])
    # a start on the third day makes that day's copy at once, from the file it has just read
    Clock.now = T0 + 2 * DAY
    day2 = json.loads(f.read_text(encoding="utf-8"))
    _restart()
    assert json.loads((backups / "2027-03-03.json").read_text(encoding="utf-8")) == day2
    info = state.backups()
    assert info["last"] == "2027-03-03" and info["count"] == 2 and info["dir"] == str(backups) and info["error"] == ""
    assert info["file"] == str(f) and info["books"] == f"{f}.books"
    assert engine.overview(now=Clock.now)["backup"]["last"] == "2027-03-03"
    assert not list(f.parent.rglob("*.tmp"))


def test_copies_named_by_a_clock_that_ran_ahead_push_out_no_day_and_are_replaced_when_their_day_comes(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    backups = Path(f"{f}.backups")
    engine.enroll("yearish-a1")
    _study()
    for d in range(1, 15):                      # two weeks with the year typed wrong: copies named a year ahead
        Clock.now = T0 + (365 + d) * DAY
        engine.overview(now=Clock.now)
    for d in range(1, 12):                      # then right again: eleven ordinary days
        Clock.now = T0 + d * DAY
        engine.set_settings({"session_size": 10 + d})
    recent = sorted(p.name for p in backups.iterdir() if p.name.startswith("2027-03"))
    assert recent[-7:] == [f"2027-03-{d:02d}.json" for d in range(6, 13)], recent        # the last seven days are all there
    # a year on, the day one of those odd copies names comes round: its copy is that day's, not a year old
    Clock.now = T0 + 367 * DAY
    engine.set_settings({"session_size": 30})
    day = backups / f"{streak.today(state.get(), Clock.now)}.json"
    assert json.loads(day.read_text(encoding="utf-8"))["settings"]["session_size"] == 21


def test_the_copies_kept_are_seven_days_eight_weeks_and_twelve_months():
    start = dt.date(2026, 12, 1)
    have: set[str] = set()
    most = 0
    for n in range(800):                                     # a copy a day for more than two years, pruned each day
        have.add((start + dt.timedelta(days=n)).isoformat())
        have = state._keep(have)
        most = max(most, len(have))
    days = sorted(have, reverse=True)
    assert most <= state.KEEP_DAILY + state.KEEP_WEEKLY + state.KEEP_MONTHLY == 27 and len(days) >= 22
    assert days[:7] == [(start + dt.timedelta(days=799 - i)).isoformat() for i in range(7)]            # the last seven days
    weeks = {dt.date.fromisoformat(d).isocalendar()[:2] for d in days}
    assert len(weeks) >= 8 and len({d[:7] for d in days}) == 12                                         # eight weeks, twelve months
    assert dt.date.fromisoformat(days[-1]) < start + dt.timedelta(days=799 - 300)                       # the oldest: ten months back or more
    # a copy named by a clock that was a year out is one odd copy: it empties nothing
    odd = state._keep({*have, "2031-01-01", "1980-01-01"})
    assert set(days[:6]) <= odd and "2031-01-01" in odd and len(odd) <= 27
    # counted over what is there: a gap of months (the laptop left in a drawer) loses no copy
    assert state._keep({"2027-01-01", "2027-06-01", "2027-06-02"}) == {"2027-01-01", "2027-06-01", "2027-06-02"}


def test_the_folder_of_copies_is_pruned_as_copies_are_made_and_other_files_are_left_alone(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    engine.enroll("yearish-a1")
    backups = Path(f"{f}.backups")
    backups.mkdir(parents=True)
    (backups / "notes.txt").write_text("mine", encoding="utf-8")
    for d in range(120):                                     # four months, the app never restarted
        Clock.now = T0 + d * DAY
        engine.overview(now=Clock.now)
    names = sorted(p.name for p in backups.iterdir())
    dated = [n for n in names if state._DATED.match(n)]
    assert "notes.txt" in names and len(dated) == len(state._keep(n[:10] for n in dated)) <= 27
    assert dated[-1] == "2027-06-28.json" and len(dated) >= 7 + 4 + 3
    assert state.backups()["count"] == len(dated)


def test_a_damaged_save_is_restored_from_the_newest_copy_whatever_the_clock_said(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    backups = Path(f"{f}.backups")
    engine.enroll("yearish-a1")
    _study()                                                 # day 1
    Clock.now = T0 + DAY
    _study()                                                 # day 2: a copy of day 1
    Clock.now = T0 + 400 * DAY                               # the clock a year ahead for a moment: a copy named 2028
    engine.overview(now=Clock.now)
    odd = backups / "2028-04-04.json"
    assert odd.is_file()
    Clock.now = T0 + 2 * DAY                                 # right again: day 3, more is learned
    _study()
    Clock.now = T0 + 3 * DAY                                 # day 4: a copy of the file as day 3 left it
    _study()
    newest = backups / "2027-03-04.json"
    want = json.loads(newest.read_text(encoding="utf-8"))["cards"]
    assert len(want) > len(json.loads(odd.read_text(encoding="utf-8"))["cards"])
    os.utime(odd, (time.time() + 500 * DAY, time.time() + 500 * DAY))     # by name and by file time the 2028 copy looks newest
    for p in (newest, Path(f"{f}.bak")):
        os.utime(p, (T0, T0))
    assert state.backups()["last"] == "2027-03-04"                         # what Progress names as the newest copy, too
    f.write_text('{"cards": {"half a fi', encoding="utf-8")              # the save is cut short
    st = _restart()
    assert st["cards"] == state._clean_cards(want)                         # the copy that had seen the most saves
    kept = list(f.parent.glob("nereid_state.json.corrupt-*"))
    assert len(kept) == 1 and kept[0].read_text(encoding="utf-8") == '{"cards": {"half a fi'           # never overwritten
    problem = engine.overview(now=Clock.now)["problem"]
    assert "damaged" in problem and "backup was restored" in problem and ("2027-03-04.json" in problem or ".bak" in problem)
    # the next saves count on from the restored copy, so they are the newest again
    _study()
    assert json.loads(f.read_text(encoding="utf-8"))["rev"] > max(state._file_rev(p) for p in backups.iterdir())
    # a copy that does not read is passed over for the next one
    newest.write_text("{not json", encoding="utf-8")
    Path(f"{f}.bak").write_text("", encoding="utf-8")
    f.write_text("", encoding="utf-8")
    assert _restart()["cards"] and "backup was restored" in state.take_error()


def test_a_save_file_that_is_gone_is_restored_from_its_copies_and_a_first_start_is_just_that(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    assert state.get()["cards"] == {} and state.take_error() == ""        # a first start: nothing there, nothing said
    engine.enroll("yearish-a1")
    _study()
    Clock.now = T0 + DAY
    _study()
    was = json.loads((Path(f"{f}.backups") / "2027-03-02.json").read_text(encoding="utf-8"))["cards"]
    f.unlink()                                                             # deleted by mistake, or moved away by a tidy-up tool
    st = _restart()
    assert st["cards"] == state._clean_cards(was) and st["settings"]["courses"] == ["yearish-a1"]
    assert "was not found" in state.take_error() and "backup was restored" in state.take_error()
    assert engine.overview(now=Clock.now)["onboarded"]                     # not the first screen again


def test_a_copy_that_cannot_be_made_never_stops_a_start_or_a_save(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    engine.enroll("yearish-a1")
    _study()

    def full(*_a, **_k):
        raise OSError("No space left on device")
    monkeypatch.setattr(state, "_copy_to_backups", full)
    Clock.now = T0 + DAY
    _study()                                                               # the day's first save: the copy fails, the save does not
    assert not Path(f"{f}.backups").exists() and state.take_error() == ""
    assert "could not be made" in state.backups()["error"] and "No space left" in engine.overview(now=Clock.now)["backup"]["error"]
    cards = len(state.get()["cards"])
    assert len(json.loads(f.read_text(encoding="utf-8"))["cards"]) == cards
    Clock.now = T0 + 2 * DAY
    assert len(_restart()["cards"]) == cards and state.take_error() == ""  # nor a start


def test_a_write_refused_for_a_moment_is_tried_again(tmp_path, monkeypatch):
    """Windows: a virus scanner or the indexer holds the file just written; the rename is refused, then goes through."""
    f = _on_disk(tmp_path, monkeypatch)
    monkeypatch.setattr(state, "_RETRY", (0.0, 0.0, 0.0))
    real, refused = os.replace, []

    def busy(src, dst):
        if len(refused) < 2:
            refused.append(dst)
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        return real(src, dst)
    monkeypatch.setattr(os, "replace", busy)
    engine.enroll("yearish-a1")
    assert len(refused) == 2 and state.take_error() == "" and json.loads(f.read_text(encoding="utf-8"))["settings"]["courses"]
    # refused every time: the save fails and says so; the next one that works clears it
    monkeypatch.setattr(os, "replace", lambda *_a: (_ for _ in ()).throw(PermissionError(13, "Access is denied")))
    engine.enroll("yearcert")
    assert state.unsaved() and "could not be saved" in state.take_error() and str(f.parent) in state.take_error()
    monkeypatch.setattr(os, "replace", real)
    engine.set_settings({"session_size": 12})
    assert not state.unsaved() and state.take_error() == ""
    assert json.loads(f.read_text(encoding="utf-8"))["settings"]["courses"] == ["yearish-a1", "yearcert"]      # nothing was lost


def test_a_save_file_marked_read_only_is_not_waited_for_and_the_notice_names_the_file(tmp_path, monkeypatch):
    """QA Y4 (Windows): a save file with Read-only ticked refused every rename; each answer waited through the retries
    (0.77 s under the lock) and the notice said to check the folder. A read-only file is now given up at once, and the
    notice names the file and says it is marked read-only; a refusal that clears (a scanner) is still waited for."""
    import stat as _stat
    f = _on_disk(tmp_path, monkeypatch)
    engine.enroll("yearish-a1")
    assert f.exists() and state.take_error() == ""
    monkeypatch.setattr(state, "_RETRY", (0.3, 0.3, 0.3))
    calls, real = [], os.replace

    def refused(src, dst):
        calls.append(dst)
        raise PermissionError(13, "Access is denied")
    monkeypatch.setattr(os, "replace", refused)
    os.chmod(f, _stat.S_IRUSR | _stat.S_IRGRP | _stat.S_IROTH)             # the file itself read-only
    try:
        t0 = time.perf_counter()
        engine.enroll("yearcert")
        took = time.perf_counter() - t0
    finally:
        os.chmod(f, _stat.S_IRUSR | _stat.S_IWUSR)
    err = state.take_error()
    assert len(calls) == 1 and took < 0.25, (calls, took)
    assert state.unsaved() and str(f) in err and "is marked read-only" in err and "folder" not in err
    assert not Path(f"{f}.tmp").exists()
    # writable again: the next save goes through and clears the notice
    monkeypatch.setattr(os, "replace", real)
    engine.set_settings({"session_size": 12})
    assert not state.unsaved() and state.take_error() == ""
    assert json.loads(f.read_text(encoding="utf-8"))["settings"]["courses"] == ["yearish-a1", "yearcert"]


# ---------------------------------------------------------------------------
# a restore
# ---------------------------------------------------------------------------
def test_a_restore_keeps_what_it_replaces_and_will_not_replace_progress_with_nothing(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    _days_of_study(2)
    mine = json.loads(_cards())
    assert len(mine) > 20
    # a file with no progress in it: refused, with the words to ask again
    r = client.post("/api/import", json={"cards": {}})
    assert r.status_code == 409 and r.json()["detail"]["empty"] is True and r.json()["detail"]["have"] == len(mine)
    assert json.loads(_cards()) == mine and not list(Path(f"{f}.backups").glob("before-restore-*"))
    # asked again and meant: it goes through, and what was there is kept first
    assert client.post("/api/import?empty=1", json={"cards": {}}).json()["ok"]
    assert state.get()["cards"] == {}
    kept = list(Path(f"{f}.backups").glob("before-restore-*.json"))
    assert len(kept) == 1 and json.loads(kept[0].read_text(encoding="utf-8"))["cards"] == mine
    # ... so the mistake is undone by restoring that file (nothing here now: no question asked)
    r = client.post("/api/import", json=json.loads(kept[0].read_text(encoding="utf-8")))
    assert r.json()["ok"] and r.json()["kept"] == str(Path(f"{f}.backups")) and json.loads(_cards()) == mine
    # a backup with progress replaces progress on the one "yes" the page asks for; only the last few are kept
    export = client.get("/api/export").json()
    for n in range(5):
        Clock.now += 1
        assert client.post("/api/import", json=export).json()["ok"], n
    assert len(list(Path(f"{f}.backups").glob("before-restore-*.json"))) == state.KEEP_BEFORE_RESTORE
    # in memory only (tests): nothing is written, nothing breaks
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    state.reset_for_tests()
    assert client.post("/api/import", json=export).json() == {"ok": True, "kept": ""}


def test_the_copy_made_before_a_restore_is_kept_whatever_the_clock_said(tmp_path, monkeypatch):
    """Three restores while the clock was a year ahead, then one with the date right: the copy that last restore
    made is the one that must stay (by name it is the oldest, and the last three by name were kept)."""
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    _days_of_study(2)
    export = client.get("/api/export").json()
    Clock.now += 365 * DAY
    for _ in range(3):
        Clock.now += 5
        assert client.post("/api/import", json=export).json()["ok"]
    Clock.now -= 365 * DAY
    engine.set_settings({"session_size": 13})
    assert client.post("/api/import", json={**export, "settings": {**export["settings"], "session_size": 40}}).json()["ok"]
    kept = [json.loads(p.read_text(encoding="utf-8")) for p in Path(f"{f}.backups").glob("before-restore-*.json")]
    assert len(kept) == state.KEEP_BEFORE_RESTORE and any(k["settings"]["session_size"] == 13 for k in kept)


def test_a_restore_that_cannot_keep_a_copy_first_replaces_nothing(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    _days_of_study(2)
    export = client.get("/api/export").json()
    export["settings"]["session_size"] = 41
    engine.set_settings({"session_size": 17})
    backups = Path(f"{f}.backups")
    for p in backups.iterdir():
        p.unlink()
    backups.rmdir()
    backups.write_text("a file where the folder should be", encoding="utf-8")
    # the folder cannot take it: the copy goes beside the save file, and the restore goes ahead
    assert client.post("/api/import", json=export).json()["ok"]
    beside = Path(f"{f}.before-restore.json")
    assert json.loads(beside.read_text(encoding="utf-8"))["settings"]["session_size"] == 17
    assert "beside the save file" in state.backups()["error"]
    # nowhere can take it: nothing is replaced, and the page is told why
    engine.set_settings({"session_size": 19})
    real = state._atomic_write

    def full(target, data):
        if "before-restore" in str(target):
            raise OSError(28, "No space left on device")
        return real(target, data)
    monkeypatch.setattr(state, "_atomic_write", full)
    was = f.read_bytes()
    r = client.post("/api/import", json=export)
    assert r.status_code == 507 and "nothing was replaced" in r.json()["detail"] and "No space left" in r.json()["detail"]
    assert f.read_bytes() == was and state.get()["settings"]["session_size"] == 19


def test_a_save_damaged_after_a_restore_goes_back_to_the_restore_not_to_what_it_replaced(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    _days_of_study(3)
    old = json.loads((Path(f"{f}.backups") / "2027-03-02.json").read_text(encoding="utf-8"))     # undo a day: an older copy
    assert len(state._clean_cards(old["cards"])) < len(state.get()["cards"])
    assert client.post("/api/import", json=old).json()["ok"]
    f.write_text("{damaged", encoding="utf-8")
    st = _restart()
    assert st["cards"] == state._clean_cards(old["cards"]) and ".bak" in state.take_error()


def test_a_restore_body_sent_without_its_length_is_stopped_at_the_limit(monkeypatch):
    monkeypatch.setattr(state, "MAX_IMPORT_BYTES", 1000)
    client = TestClient(app)

    def body():
        yield b'{"cards": {}, "x": "'
        for _ in range(100):
            yield b"a" * 100
        yield b'"}'
    r = client.post("/api/import?empty=1", content=body(), headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_the_restore_limit_holds_a_full_save():
    """A card for every item of every course, 3000 saved words and 3000 entries of your own in each of the five
    languages with a dictionary, every text at its longest and in a script of three bytes a character: the
    most a save can hold must still fit what a restore takes."""
    packs.PACK_DIR = Path(packs.__file__).parent / "packs"                 # (the fixture puts the test courses back)
    packs.load_all(force=True)
    card = {"s": 123.45678901234567, "d": 5.123456789012345, "due": 1900000000.123456, "last": 1890000000.123456, "reps": 12, "lapses": 2,
            "seen": 1800000000.123456, "ok": 9}
    langs = ("es", "fr", "zh", "ja", "ko")
    word = lambda n: "字" * 20 + f"{n:04d}"                                 # noqa: E731
    full = {"cards": {iid: dict(card) for iid in packs.item_index()},
            "words": {lg: {word(n): {"l1": "意" * 200, "form": "形" * 24, "ctx": "文" * 240, "ts": 1.8e9} for n in range(3000)} for lg in langs},
            "dict_user": {lg: {word(n): "意" * 200 for n in range(3000)} for lg in langs},
            "mistakes": {iid: {"n": 9, "ts": 1.8e9, "given": "答" * 200} for iid in list(packs.item_index())[:2000]}}
    st = state.sanitize(full)
    assert len(st["cards"]) > 20000 and [len(st["words"][lg]) for lg in langs] == [3000] * 5 == [len(st["dict_user"][lg]) for lg in langs]
    one = next(iter(st["words"]["zh"].values()))
    assert len(one["l1"]) == 200 and len(one["ctx"]) == 240                # nothing was cut short on the way in
    size = len(json.dumps(st, ensure_ascii=False).encode("utf-8"))
    assert 8 * 1024 * 1024 < size < state.MAX_IMPORT_BYTES, size           # (the old limit, 8 MB, would have refused it)


# ---------------------------------------------------------------------------
# a save that fails
# ---------------------------------------------------------------------------
def test_a_failed_save_is_said_on_every_answer_until_one_works(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    assert client.post("/api/setup", json={"courses": ["yearish-a1"]}).headers.get(server.UNSAVED_HEADER) is None
    real = state._atomic_write

    def full(target, data):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(state, "_atomic_write", full)
    s = client.post("/api/session", json={"course": "yearish-a1"})
    assert s.headers[server.UNSAVED_HEADER] == "1"                        # at once, on the very answer that could not be saved
    asked = [e for e in s.json()["exercises"] if e["mode"] != "intro" and not e.get("echo")]
    for ex in asked:
        r = client.post("/api/answer", json={"session": s.json()["session"], "item": ex["item"], "mode": ex["mode"], "answer": _truth(ex)})
        assert r.status_code == 200 and r.json()["correct"] and r.headers[server.UNSAVED_HEADER] == "1"
    fin = client.post("/api/session/finish", json={"session": s.json()["session"], "secs": 60}).json()
    assert "could not be saved" in fin["problem"] and "Free some disk space" in fin["problem"]       # said again on the summary
    ov = client.get("/api/overview").json()
    assert ov["unsaved"] is True and ov["problem"] == fin["problem"] and str(f.parent) in ov["problem"]
    assert client.get("/api/problem").json() == {"problem": fin["problem"], "unsaved": True}
    assert client.post("/api/problem/seen").json()["unsaved"] is True     # it cannot be waved away
    assert json.loads(f.read_text(encoding="utf-8"))["cards"] == {}        # (on disk: still the last save that worked)
    # the disk has room again: the next save keeps everything answered meanwhile, and the notice goes
    monkeypatch.setattr(state, "_atomic_write", real)
    r = client.put("/api/settings", json={"session_size": 15})
    assert server.UNSAVED_HEADER not in r.headers
    assert len(json.loads(f.read_text(encoding="utf-8"))["cards"]) == len(asked) > 0
    ov = client.get("/api/overview").json()
    assert ov["unsaved"] is False and ov["problem"] == "" and client.get("/api/problem").json() == {"problem": "", "unsaved": False}
    assert client.post("/api/session/finish", json={"session": s.json()["session"]}).json().get("already")


def test_what_went_wrong_at_the_start_stays_until_it_has_been_read(tmp_path, monkeypatch):
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    engine.enroll("yearish-a1")
    _study()
    Clock.now = T0 + DAY
    _study()
    f.write_text("{damaged", encoding="utf-8")
    state._state = None
    for _ in range(3):                                                     # every page, not one toast
        ov = client.get("/api/overview").json()
        assert "damaged" in ov["problem"] and ov["unsaved"] is False
    assert client.post("/api/problem/seen").json() == {"ok": True, "problem": "", "unsaved": False}
    assert client.get("/api/overview").json()["problem"] == ""


def test_the_page_keeps_these_in_view():
    """The notice above every page, the restore link of the first screen, the lines beside the backup button."""
    js = (STATIC / "main.js").read_text(encoding="utf-8")
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    css = (STATIC / "main.css").read_text(encoding="utf-8")
    assert '<div id="notice" class="notice" role="alert" hidden></div>' in page and page.index('id="notice"') < page.index('id="view"')
    assert "x-nereid-unsaved" in js and "'/api/problem'" in js and "Your progress is not being saved." in js
    assert "toast(ov.problem" not in js                                    # no longer twelve seconds of toast
    assert "This session is not saved yet." in js                          # the summary says it again
    setup = js[js.index("function renderSetup()"):js.index("/* ================= home")]
    assert "Restore a backup" in setup and 'id="f-restore"' in setup and "restoreFrom(" in setup
    assert "'/api/import?empty=1'" in js and "holds no progress at all" in js
    row = js[js.index("function backupLines()"):js.index("async function renderProgress(")]
    assert "Books you have imported are not in that file" in row and "b.dir" in row and "b.last" in row and "esc(b.books)" in row
    note = js[js.index("function clockNote()"):js.index("function renderHome()")]
    assert "Check the date" in note and "'/api/clock'" in js and "nothing is rescheduled" in note
    for rule in (".notice {", ".notice.bad {", ".clock-note"):
        assert rule in css, rule
    block = css[css.index(".notice {"):css.index("@keyframes rise")]
    assert "#" not in block.replace("#toasts", ""), "the notice is drawn with the palettes' tokens only"
    # a session says it too while the date reads wrong, and nothing claims a save that has not been made
    run = js[js.index("function runSession(s)"):js.index("function showNotes()")]
    assert "OV.clock" in run and "held-note" in run and "${held}" in run
    assert "unsaved ? 'Leave this session? Your progress is not being saved" in run
    assert "unsaved ? 'Your answers are not saved yet'" in run
    assert "unsaved ? 'Saving had stopped working" in js


# ---------------------------------------------------------------------------
# the clock
# ---------------------------------------------------------------------------
def test_a_clock_moved_a_few_hours_for_travel_changes_nothing():
    _days_of_study(5)
    before, n = _cards(), state.get()["streak"]["n"]
    assert n == 5
    for hours in (-11, -24, 9):                              # the clock itself moved, the zone left alone
        Clock.now = T0 + 4 * DAY + 1200 + hours * 3600
        ov = engine.overview(now=Clock.now)
        assert ov["clock"] is None and clock.wrong(state.get(), Clock.now) == "", hours
        assert ov["streak"]["streak"] == 5, hours
    assert _cards() == before
    # 11 hours back: yesterday evening again. A session is an ordinary one, and the streak neither grows nor breaks
    Clock.now = T0 + 4 * DAY + 1200 - 11 * 3600
    did = _study("yearcert")
    assert did["held"] == 0 and did["answers"] == did["scheduled"] and state.get()["streak"]["n"] == 5
    Clock.now = T0 + 5 * DAY - 11 * 3600                     # the next day, by that clock
    assert _study()["finish"]["counted"] and state.get()["streak"]["n"] == 6
    # the zone moved instead (the page sends the browser's): the local date jumps on, then a day back
    for zone in (540, -660, 0):
        engine.set_settings({"tz_offset_min": zone})
        ov = engine.overview(now=Clock.now)
        assert ov["clock"] is None and ov["streak"]["streak"] == 6 and ov["streak"]["best"] == 6, zone
    engine.set_settings({"tz_offset_min": -660})             # eleven hours west: it is still the 6th there, a day later
    Clock.now += DAY
    assert _study()["finish"]["counted"] and state.get()["streak"]["n"] == 6
    Clock.now += DAY
    assert _study()["finish"]["counted"] and state.get()["streak"]["n"] == 7


@pytest.mark.parametrize("back", [5 * 365, 365, 3])
def test_a_clock_that_is_behind_is_said_and_nothing_is_scheduled_against_it(back):
    """A flat clock battery starts the laptop in an old year. Before: nothing was due, new items were dated
    years back (and overshot at their next review), and nothing was said."""
    _days_of_study(5)
    right = Clock.now
    st = state.get()
    cards, streak_was, days_was = _cards(), dict(st["streak"]), set(st["days"])
    Clock.now = right - back * DAY
    ov = engine.overview(now=Clock.now)
    assert ov["clock"]["state"] == "behind" and ov["clock"]["days"] in (back, back - 1)
    dated_later = sum(1 for c in st["cards"].values() if c["last"] > Clock.now + clock.BEHIND_SLACK)
    assert ov["clock"]["cards"] == dated_later and (dated_later == len(st["cards"]) if back > 5 else 0 < dated_later < len(st["cards"]))
    assert ov["clock"]["then"] == "2027-03-05" and ov["clock"]["today"] == streak.today(st, Clock.now)
    assert ov["events"] == []                                # no rest day is credited to a date that reads wrong
    did = _study()
    assert did["answers"] > 0 and did["scheduled"] == 0 and did["held"] == did["answers"]          # checked, never scheduled
    assert did["finish"]["counted"] is False and did["finish"]["held"] is True and "date on this device" in did["finish"]["events"][0]["text"]
    assert engine.placement_start("yearish-a1", now=Clock.now)["ok"] is False
    t = engine.start_test("yearcert", now=Clock.now)
    res = engine.submit_test(t["test"], ["wrong"] * len(t["questions"]), now=Clock.now + 60)
    assert res["ok"] and "no review was moved" in res["events"][0]["text"]
    assert res["held"] is True                               # the result page says it (QA T1: it said "back in your review queue")
    page = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "main.js").read_text(encoding="utf-8")
    assert ": res.held ? `You need ${num(res.pass_pct)}% to pass. What you missed is listed below. The date on this device looks wrong, so no review was moved" in page
    assert _cards() == cards and st["streak"] == streak_was
    assert all(k.startswith("yc-") for k in st["mistakes"])  # (what a test got wrong is still listed to put right; no card moved)
    assert not [d for d in set(st["days"]) - days_was if st["days"][d]["answers"] or st["days"][d]["sessions"]]
    # the date put right: an ordinary day again, nothing to undo
    Clock.now = right + DAY
    ov = engine.overview(now=Clock.now)
    assert ov["clock"] is None and ov["today"]["due"] > 0
    did = _study()
    assert did["held"] == 0 and did["scheduled"] == did["answers"] and did["finish"]["counted"] and st["streak"]["n"] == 6


def test_a_clock_that_is_far_ahead_is_asked_about_before_anything_is_scheduled():
    """Before: one session a year ahead put every card it asked a year away and broke the streak, without a word."""
    _days_of_study(5)
    right = Clock.now
    st = state.get()
    cards, streak_was = _cards(), dict(st["streak"])
    Clock.now = right + 365 * DAY
    ov = engine.overview(now=Clock.now)
    assert ov["clock"] == {"state": "ahead", "days": 365, "today": "2028-03-04", "then": "2027-03-05", "cards": 0}
    did = _study()
    assert did["scheduled"] == 0 and did["held"] == did["answers"] > 0 and did["finish"]["counted"] is False
    assert _cards() == cards and st["streak"] == streak_was                # not a card moved, the streak not reset
    Clock.now = right + DAY                                                # it was the clock: put right, and all is as it was
    assert engine.overview(now=Clock.now)["clock"] is None
    assert _study()["finish"]["counted"] and st["streak"]["n"] == 6
    # six months is where it is asked; a long holiday is not
    Clock.now = st["clock"]["last"] + (clock.AHEAD_DAYS - 1) * DAY
    assert clock.wrong(st, Clock.now) == ""
    Clock.now += 2 * DAY
    assert clock.wrong(st, Clock.now) == "ahead"


def test_a_learner_really_back_after_a_year_says_so_and_studies_on():
    _days_of_study(5)
    client = TestClient(app)
    st = state.get()
    Clock.now += 400 * DAY
    assert client.get("/api/overview").json()["clock"]["state"] == "ahead"
    assert client.post("/api/clock").json() == {"ok": True, "was": "ahead"}          # "The date is right"
    assert client.get("/api/overview").json()["clock"] is None
    did = _study()
    assert did["held"] == 0 and did["scheduled"] == did["answers"] and did["finish"]["counted"]
    assert st["streak"]["n"] == 1 and st["streak"]["best"] == 5 and "new streak" in did["finish"]["events"][0]["text"]
    Clock.now += DAY
    assert engine.overview(now=Clock.now)["clock"] is None and _study()["finish"]["counted"] and st["streak"]["n"] == 2


def test_answers_dated_ahead_are_found_when_the_date_is_right_again_and_the_streak_goes_on():
    """What the year-ahead session left behind (a save from before this was guarded, or a date vouched for by
    mistake): cards a year out, and a streak whose last day is next year, so that no later day counted."""
    _days_of_study(5)
    right = Clock.now
    st = state.get()
    Clock.now = right + 365 * DAY
    engine.clock_confirm(now=Clock.now)                                    # "the date is right": it was not
    did = _study()
    assert did["scheduled"] == did["answers"] > 0
    assert st["streak"]["last_day"] == "2028-03-04" and st["streak"]["n"] == 1
    moved = {k for k, c in st["cards"].items() if c["last"] > right + DAY}
    cards = _cards()
    # the date is right again. It reads as behind: the app cannot know which of the two dates was wrong
    Clock.now = right + DAY
    ov = engine.overview(now=Clock.now)
    assert ov["clock"]["state"] == "behind" and ov["clock"]["cards"] == len(moved) > 0 and ov["clock"]["then"] == "2028-03-04"
    assert _study()["held"] > 0 and _cards() == cards
    # an old save says the same on its first load (it has no clock block: the cards tell)
    old = state.sanitize({k: v for k, v in json.loads(json.dumps(st)).items() if k != "clock"})
    assert clock.wrong(old, Clock.now) == "behind" and clock.view(old, Clock.now)["cards"] == len(moved)
    # the learner says the date is right: study counts from today, the streak with it; no card is rewritten
    assert engine.clock_confirm(now=Clock.now) == {"ok": True, "was": "behind"}
    assert engine.overview(now=Clock.now)["clock"] is None and _cards() == cards
    did = _study()
    assert did["held"] == 0 and did["finish"]["counted"] and st["streak"]["n"] == 2 and st["streak"]["last_day"] == "2027-03-06"
    view = engine.overview(now=Clock.now)["streak"]
    assert view["studied_today"] and view["week"]["marks"][5] is True      # Saturday's mark
    for d in (2, 3, 120, 240, 380):                                        # and it stays settled: no note months on, none next year
        Clock.now = right + d * DAY
        assert engine.overview(now=Clock.now)["clock"] is None, d
        assert _study()["finish"]["counted"], d
    assert st["streak"]["best"] >= 5
    # until the clock goes back again, behind the day that was vouched for
    Clock.now = right - 3 * DAY
    assert clock.wrong(st, Clock.now) == "behind"


def test_a_study_day_marked_far_ahead_does_not_stop_the_streak_counting():
    """The streak waited for its last study day before it counted another. One marked under a date a year out
    (before the clock was checked, or vouched for by mistake) left every day until then uncounted: the audit's
    four sessions after the year-ahead one left the streak at 1, today not studied, no week marked."""
    _days_of_study(3)                                                      # Monday to Wednesday
    st = state.get()
    ahead = dt.datetime(2028, 3, 2, 12, tzinfo=dt.timezone.utc).timestamp()
    streak.mark_study_day(st, ahead, Clock.now)                            # marked under a date a year out
    assert st["streak"]["last_day"] == "2028-03-02" and st["streak"]["n"] == 1
    Clock.now += DAY                                                       # Thursday
    assert engine.overview(now=Clock.now)["clock"] is None
    assert _study()["finish"]["counted"] and st["streak"]["n"] == 2 and st["streak"]["last_day"] == "2027-03-04"
    view = engine.overview(now=Clock.now)["streak"]
    assert view["studied_today"] and view["streak"] == 2 and view["week"]["marks"][:4] == [True] * 4
    # a day or two ahead is a time zone, not a wrong date: left as it is
    Clock.now += DAY                                                       # Friday
    streak.mark_study_day(st, dt.datetime(2027, 3, 7, 12, tzinfo=dt.timezone.utc).timestamp())
    assert _study()["finish"]["counted"] and st["streak"]["last_day"] == "2027-03-07"
    assert st["streak"]["days"][-3:] == ["2027-03-04", "2027-03-05", "2027-03-07"]


@pytest.mark.parametrize("first, days", [(dt.datetime(2026, 12, 28, 19, 0, tzinfo=dt.timezone.utc), 9),      # the turn of the year
                                         (dt.datetime(2028, 2, 26, 19, 0, tzinfo=dt.timezone.utc), 6)])     # 29 February 2028
def test_the_turn_of_the_year_and_the_29th_of_february_are_ordinary_days(first, days):
    engine.enroll("yearish-a1")
    engine.enroll("yearcert")
    seen = []
    for d in range(days):
        Clock.now = first.timestamp() + d * DAY
        assert engine.overview(now=Clock.now)["clock"] is None
        assert _study()["finish"]["counted"]
        view = engine.overview(now=Clock.now)["streak"]
        day = dt.date.fromisoformat(engine.day_of(state.get(), Clock.now))
        seen.append(str(day))
        assert view["streak"] == d + 1 and view["week"]["today"] == day.weekday() and view["week"]["marks"][day.weekday()] is True
        assert view["week"]["days"] == sum(view["week"]["marks"]) <= day.weekday() + 1
    assert ("2027-01-01" in seen) or ("2028-02-29" in seen)
    stats = engine.stats(14, now=Clock.now)
    assert [d["day"] for d in stats["days"]][-days:] == seen and stats["active_days"] == days
    with state.LOCK:                                                       # a holiday across the date: the streak is kept
        streak.set_holiday(state.get(), True, Clock.now + DAY)
        streak.set_holiday(state.get(), False, Clock.now + 4 * DAY)
    Clock.now += 4 * DAY
    assert engine.overview(now=Clock.now)["streak"]["streak"] == days and _study()["finish"]["counted"]
    assert state.get()["streak"]["n"] == days + 1


@pytest.mark.parametrize("zone", [0, 840, -720])
@pytest.mark.parametrize("when", [dt.datetime(1980, 1, 1, tzinfo=dt.timezone.utc), dt.datetime(2099, 12, 31, 23, tzinfo=dt.timezone.utc)])
def test_no_date_a_laptop_can_show_crashes_the_app(when, zone):
    _days_of_study(3)
    engine.set_settings({"tz_offset_min": zone})
    Clock.now = when.timestamp()
    ov = engine.overview(now=Clock.now)
    assert ov["clock"]["state"] in ("behind", "ahead") and ov["today"]["day"]
    _study()
    _study("yearcert")
    engine.stats(119, now=Clock.now)
    games.menu(now=Clock.now)
    engine.clock_confirm(now=Clock.now)
    assert _study()["answers"] >= 0 and engine.overview(now=Clock.now)["clock"] is None


# ---------------------------------------------------------------------------
# speed and growth
# ---------------------------------------------------------------------------
def test_a_rest_day_credited_on_a_page_reaches_the_save_file(tmp_path, monkeypatch):
    """A rest day credited when no day was missed says nothing (no event), and still changes the streak: it is saved."""
    f = _on_disk(tmp_path, monkeypatch)
    engine.enroll("yearish-a1")
    _study()
    engine.set_settings({"new_per_day": 0})
    for c in state.get()["cards"].values():
        c["due"] = T0 + 50 * DAY
    state.save()
    Clock.now = T0 + DAY
    engine.build_session("yearish-a1", now=Clock.now)           # the day's record made before Home is opened
    engine.overview(now=Clock.now)
    assert state.get()["streak"]["last_day"] == "2027-03-02"
    assert json.loads(f.read_text(encoding="utf-8"))["streak"] == state.get()["streak"]


def test_opening_a_page_does_not_rewrite_the_save_file(tmp_path, monkeypatch):
    """Before: every page view wrote the whole file (megabytes, fsynced)."""
    f = _on_disk(tmp_path, monkeypatch)
    client = TestClient(app)
    _days_of_study(2)
    writes = []
    real = state._atomic_write
    monkeypatch.setattr(state, "_atomic_write", lambda target, data: (writes.append(Path(target).name), real(target, data))[1])
    for _ in range(5):
        assert client.get("/api/overview?tz=0").json()["onboarded"]
        client.get("/api/stats?days=30")
        client.get("/api/games")
        client.get("/api/mistakes")
    assert writes == []
    before = f.read_bytes()
    # ... except for what a page changes: the first look of a new day (its record, and the day's copies), a new time zone
    Clock.now += DAY
    client.get("/api/overview?tz=0")
    assert writes.count(f.name) == 1 and f.read_bytes() != before
    client.get("/api/overview?tz=60")
    assert writes.count(f.name) == 2 and json.loads(f.read_text(encoding="utf-8"))["settings"]["tz_offset_min"] == 60
    client.get("/api/overview?tz=60")
    assert writes.count(f.name) == 2


def test_what_has_been_met_is_worked_out_once_until_a_card_is_added():
    """Home asks, for every conversation of every listening course, what the learner has met. Before, each
    question walked every card: seconds a page for a learner a year in."""
    packs.PACK_DIR = Path(packs.__file__).parent / "packs"
    packs.load_all(force=True)
    st = state.get()
    index = packs.item_index()

    def plain(lang):                                                       # the definition, as it was written before
        return frozenset(i for i, c in st["cards"].items() if c.get("reps") and i in index
                         and listening.stem(packs.load_all().get(index[i]["pack"]) or {}) == lang)
    card = {"s": 3.0, "d": 5.0, "due": T0 + DAY, "last": T0, "reps": 1, "lapses": 0, "seen": T0}
    for pid in ("spanish-a1", "french-a1", "japanese-a1", "security-plus"):
        for it in packs.get(pid)["units"][0]["items"][:9]:
            st["cards"][it["id"]] = dict(card)
    walks = []
    real = listening.stem
    listening.stem = lambda p: (walks.append(1), real(p))[1]
    try:
        for lang in ("es", "fr", "ja", "ko"):
            assert listening._met(st, lang) == plain(lang)
        assert len(listening._met(st, "es")) == 9 and listening._met(st, "ko") == frozenset()
        walks.clear()
        for _ in range(300):
            listening._met(st, "es")
            listening._met(st, "ja")
        assert walks == []                                                 # asked 600 times, worked out not once more
        # a card is added: worked out again
        st["cards"][packs.get("spanish-a1")["units"][0]["items"][9]["id"]] = dict(card)
        assert len(listening._met(st, "es")) == 10 and listening._met(st, "es") == plain("es")
        # the courses are rebuilt (a word saved to My words): again, and the saved word's course counts
        assert reader.save_word("es", "ventana", "window", now=T0)["ok"]
        st["cards"][reader.my_item_id("es", "ventana")] = dict(card)
        index = packs.item_index()
        assert listening._met(st, "es") == plain("es") and reader.my_item_id("es", "ventana") in listening._met(st, "es")
        # another save loaded (a restore): its own cards
        other = state.reset_for_tests()
        assert listening._met(other, "es") == frozenset()
    finally:
        listening.stem = real
        reader.delete_word("es", "ventana")


def test_asking_about_every_conversation_writes_a_file_or_two_not_one_each(tmp_path, monkeypatch):
    packs.PACK_DIR = Path(packs.__file__).parent / "packs"
    packs.load_all(force=True)
    monkeypatch.setattr(listening, "_memo_dir", lambda: tmp_path)
    for cache in (listening._memo, listening._known_cache, listening._met_marks):
        cache.clear()
    listening._delta.cache_clear()
    st = state.get()
    card = {"s": 3.0, "d": 5.0, "due": T0 + DAY, "last": T0, "reps": 1, "lapses": 0, "seen": T0}
    for u in packs.get("spanish-a1")["units"][:3]:
        for it in u["items"]:
            st["cards"][it["id"]] = dict(card)
    written = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (written.append(Path(b).name), real(a, b))[1])
    talks = [it for u in packs.get("spanish-listen")["units"] for it in u["items"]]
    shares = [listening.share(st, it) for it in talks]
    assert len(talks) > 40 and written.count("listen_es_gate.json") == 1 and written.count("listen_es.json") == 1
    # what was left over goes out with the next question after a moment (the next page), and then nothing more
    monkeypatch.setattr(listening, "GATE_WRITE_EVERY", 0.0)
    assert [listening.share(st, it) for it in talks] == shares
    assert written.count("listen_es_gate.json") == 2
    assert len(json.loads((tmp_path / "listen_es_gate.json").read_text(encoding="utf-8"))["by"]) == len(talks)
    for cache in (listening._memo, listening._known_cache, listening._met_marks):
        cache.clear()
    listening._delta.cache_clear()


def test_what_is_in_flight_stays_bounded_in_an_app_left_running():
    _days_of_study(2)
    for n in range(60):                                      # weeks of sessions, rounds, drills and tests begun and left
        Clock.now += 61
        engine.build_session("yearish-a1", now=Clock.now)
        engine.build_practice("yearish-a1", now=Clock.now)
        engine.start_test("yearcert", now=Clock.now)
        engine.placement_start("yearcert", now=Clock.now)
        games.start("subnet", {}, now=Clock.now)
        games.start("ports", {}, now=Clock.now)
        drills.start("subnet")
    st = state.get()
    assert len(st["sessions"]) <= 6 and len(st["open_tests"]) <= 4 and len(st["open_placements"]) <= 3
    assert len(games._open) <= 9 and len(drills._open) <= 9
    assert listening._delta.cache_info().maxsize is not None      # what an item teaches: kept for many, not for ever


def test_the_days_on_record_stay_bounded_and_old_saves_load_with_all_of_them():
    days = {(dt.date(2020, 1, 1) + dt.timedelta(days=n)).isoformat(): {"answers": n % 50, "correct": 1, "sessions": 1} for n in range(3000)}
    st = state.sanitize({"cards": {}, "days": days})
    kept = sorted(st["days"])
    assert len(kept) == state.MAX_DAYS and kept[-1] == max(days) and kept[0] == sorted(days)[-state.MAX_DAYS]
    assert st["days"][kept[-1]]["answers"] == days[kept[-1]]["answers"]
    assert state.MAX_DAYS > 2 * 366                          # more than Progress ever shows (a year at most)
    # a year of days is nowhere near the bound: all of them load
    year = dict(list(days.items())[:366])
    assert len(state.sanitize({"cards": {}, "days": year})["days"]) == 366


def test_the_check_the_date_note_counts_the_days_between_the_dates_it_names():
    """QA P2P-3: "today is 1 December, but your last answers are dated 5 December, 3 days later": whole 24-hour
    spans were counted. The note counts calendar days in the learner's zone, the two dates it names."""
    st = state.get()
    now = dt.datetime(2026, 12, 1, 20, 0, tzinfo=dt.timezone.utc).timestamp()       # the device says 1 December, 8 pm
    then = dt.datetime(2026, 12, 5, 9, 0, tzinfo=dt.timezone.utc).timestamp()       # answers given on 5 December, 9 am
    st["clock"] = {"newest": then, "last": then, "ok": 0.0, "ok_at": 0.0}
    v = clock.view(st, now)
    assert (v["state"], v["today"], v["then"], v["days"]) == ("behind", "2026-12-01", "2026-12-05", 4)


def test_studying_every_course_that_ships_survives_a_save_and_a_load():
    """The save once kept 50 course files; a language is many files (levels, add-ons), and all that ships is more."""
    from nereid import packs
    ids = list(packs.load_all())
    assert len(ids) < state.MAX_COURSES // 2
    kept = state.sanitize({"settings": {"courses": ids}})["settings"]["courses"]
    assert kept == ids
