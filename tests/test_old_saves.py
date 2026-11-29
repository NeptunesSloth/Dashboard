"""A save made when the app still carried its colony-sim game must load, study and save as a plain study save.

``tests/data/old_save_with_colony.json`` was exported by the last version that had the game: a founded sect
(pawns, rooms, research, events), five days of study in Spanish A1 and A+ Core 1, a 5-day streak kept inside
the ``colony`` block, and the three ``sect_*`` settings."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sect_academy import engine, packs, state, streak
from sect_academy.app import app

OLD = Path(__file__).parent / "data" / "old_save_with_colony.json"
SIM_KEYS = {"colony", "sect", "pawns", "rooms"}


def _truth(ex):
    it = packs.item_index()[ex["item"]]
    res = engine.check(it, ex["mode"], "x")
    return res.get("expected_list") or res["expected"]


@pytest.fixture()
def old():
    packs.load_all(force=True)
    return json.loads(OLD.read_text(encoding="utf-8"))


def test_the_fixture_really_is_a_full_game_save(old):
    c = old["colony"]
    assert c["name"] == "Azure Cloud Sect" and len(c["pawns"]) == 3 and c["rooms"] and c["streak"] == 5
    assert old["settings"]["sect_enabled"] is True and len(old["cards"]) > 40


def test_an_old_save_file_loads_studies_and_saves_without_the_game(old, tmp_path, monkeypatch):
    f = tmp_path / "academy_state.json"
    f.write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setenv("SECT_ACADEMY_FILE", str(f))
    state._state = None                                    # as a fresh start of the app would
    try:
        st = state.get()
        assert state.take_error() == "" and not list(tmp_path.glob("*.corrupt-*"))        # read cleanly, not moved aside
        # every piece of study data is still there
        assert st["cards"] == state._clean_cards(old["cards"]) and len(st["cards"]) == len(old["cards"])
        assert set(st["days"]) == set(old["days"]) and st["mistakes"].keys() == old["mistakes"].keys()
        assert st["settings"]["courses"] == old["settings"]["courses"] and st["created"] == old["created"]
        assert st["settings"]["new_per_day"] == old["settings"]["new_per_day"]
        # the game is gone; the streak it used to hold is kept
        assert not (SIM_KEYS & set(st)) and not any(k.startswith("sect") for k in st["settings"])
        assert st["streak"]["n"] == 5 and st["streak"]["best"] == 5 and st["streak"]["last_day"] == old["colony"]["last_study_day"]
        assert st["streak"]["grace"] == old["colony"]["grace"] and st["streak"]["holiday"] is False

        # it studies: a session a day after the last study day is issued, graded and counted
        now = engine.end_of_day(st, max(c["last"] for c in st["cards"].values())) + 3600
        ov = engine.overview(now=now)
        assert ov["onboarded"] and ov["today"]["due"] > 0 and ov["streak"]["streak"] == 5 and "sect" not in ov
        s = engine.build_session(now=now)
        asked = [e for e in s["exercises"] if e["mode"] != "intro"]
        assert len(asked) >= engine.MIN_SESSION_ANSWERS
        for ex in asked:
            r = engine.answer(ex["item"], ex["mode"], _truth(ex), session=s["session"], now=now)
            assert r["ok"] and r["correct"], ex["item"]
        fin = engine.finish_session(session=s["session"], now=now + 600)
        assert fin["counted"] and fin["streak"] == 6

        # and what is written back is a study save with no trace of the game
        state.save()
        disk = json.loads(f.read_text(encoding="utf-8"))
        assert not (SIM_KEYS & set(disk)) and "sect_enabled" not in disk["settings"]
        assert disk["streak"]["n"] == 6 and len(disk["cards"]) >= len(old["cards"])
        assert "Azure Cloud Sect" not in f.read_text(encoding="utf-8")
        assert json.loads((tmp_path / "academy_state.json.bak").read_text(encoding="utf-8"))["colony"]   # the untouched original
    finally:
        state._state = None
        monkeypatch.setenv("SECT_ACADEMY_FILE", ":memory:")
        state.reset_for_tests()


def test_an_old_backup_restores_through_the_api(old, monkeypatch):
    monkeypatch.setenv("SECT_ACADEMY_FILE", ":memory:")
    monkeypatch.delenv("SECT_ACADEMY_TOKEN", raising=False)
    state.reset_for_tests()
    client = TestClient(app)
    assert client.post("/api/import", json=old).json()["ok"]
    ov = client.get("/api/overview").json()
    assert ov["onboarded"] and {t["id"] for t in ov["tracks"] if t["enrolled"]} == {"spanish"}
    out = client.get("/api/export").json()
    assert "colony" not in out and out["streak"]["best"] == 5 and len(out["cards"]) == len(old["cards"])
    state.reset_for_tests()


def test_a_newer_streak_block_wins_over_the_old_game_block():
    s = streak.sanitize({"n": 9, "best": 12, "last_day": "2026-11-20", "grace": 1}, legacy={"streak": 2, "best_streak": 3})
    assert (s["n"], s["best"], s["grace"]) == (9, 12, 1)
    assert streak.sanitize(None, legacy={"streak": "<b>", "last_study_day": "nonsense", "seclusion": True, "secluded_on": "2026-11-01"}) == {
        **streak.blank(), "holiday": True, "holiday_on": "2026-11-01"}
