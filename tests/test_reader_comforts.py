"""Reader comforts, the server's part: the known-word share of a starter-shelf text (shelf_known.py).

The share is worked out by the listening gate's own code, only for a language the learner studies, never on the
request that draws the shelf, and kept beside the save between starts. (Text size, search in a book and the My
words export are the page's alone: the smoke test holds them.)"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from nereid import engine, listening, packs, reader, shelf_known, state
from nereid.app import app

client = TestClient(app)
DAY = 86400.0
STORY = "shelf:es:quiroga-la-tortuga-gigante"


@pytest.fixture(autouse=True)
def fresh():
    packs.load_all(force=True)
    state.reset_for_tests()
    reader.reset_for_tests()
    _forget()
    yield
    state.reset_for_tests()
    _forget()


def _forget():
    """As a new start: nothing worked out in this process is left."""
    shelf_known.reset_for_tests()
    listening._memo.clear()
    listening._delta.cache_clear()
    listening._known_cache.clear()
    listening._met_marks.clear()


def _meet(course: str, units: int) -> None:
    now = time.time()
    st = state.get()
    for u in packs.get(course)["units"][:units]:
        for it in u["items"]:
            st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": now + 20 * DAY, "last": now - DAY, "reps": 3, "lapses": 0,
                                     "seen": now - 5 * DAY, "ok": 3}


def _never(*a, **k):
    raise AssertionError("worked out")


def test_a_language_not_studied_gets_no_share():
    engine.enroll("french")
    assert client.get("/api/shelf/known", params={"lang": "es"}).json() == {
        "ok": True, "lang": "es", "studied": False, "shares": {}, "comfort": [95, 98]}
    assert client.get(f"/api/shelf/known/{STORY}").json() == {"ok": True, "id": STORY, "studied": False}
    assert client.get("/api/shelf/known/shelf:es:no-such-text").json()["ok"] is False
    assert client.get("/api/shelf/known", params={"lang": "xx"}).json()["studied"] is False


def test_the_share_is_the_listening_gates_count_of_the_words_met():
    engine.enroll("spanish")
    first = client.get(f"/api/shelf/known/{STORY}").json()
    assert first["studied"] and first["fresh"] and first["pct"] <= 15      # nothing met yet: only a few common words
    _meet("spanish-a1", 99)
    _meet("spanish-a2", 99)
    got = client.get(f"/api/shelf/known/{STORY}").json()
    assert got["fresh"] and 40 <= got["pct"] <= 99 and got["words"] > 500
    # the same count as the gate's: every running word, known by Lang.known against known_by
    st = state.get()
    text = reader._shelf()["by_id"][STORY]["text"]
    h, taught = listening.LANGS["es"], listening.known_by(st, "es")
    ws = h.words(text)
    assert got["words"] == len(ws)
    assert got["pct"] == round(100 * sum(h.known(w, taught) for w in ws) / len(ws))


def test_what_is_worked_out_is_listed_and_marked_stale_when_more_is_met(monkeypatch):
    engine.enroll("spanish")
    _meet("spanish-a1", 4)
    one = client.get(f"/api/shelf/known/{STORY}").json()
    listed = client.get("/api/shelf/known", params={"lang": "es"}).json()
    assert listed["studied"] and listed["shares"] == {STORY: {"pct": one["pct"], "words": one["words"], "fresh": True}}
    # asked again with nothing new met: read back, not worked out
    with monkeypatch.context() as m:
        m.setattr(shelf_known, "_cut", _never)
        m.setattr(shelf_known, "_known", _never)
        assert client.get(f"/api/shelf/known/{STORY}").json() == one
    # more met: the old share is still listed, not fresh, until the page asks for the new one
    _meet("spanish-a1", 99)
    stale = client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"][STORY]
    assert stale == {"pct": one["pct"], "words": one["words"], "fresh": False}
    again = client.get(f"/api/shelf/known/{STORY}").json()
    assert again["fresh"] and again["pct"] > one["pct"]


def test_the_shelf_request_never_works_a_share_out_and_opens_at_once(monkeypatch):
    engine.enroll("spanish")
    engine.enroll("japanese")
    _meet("spanish-a1", 99)
    monkeypatch.setattr(shelf_known, "share", _never)
    monkeypatch.setattr(shelf_known, "_cut", _never)
    monkeypatch.setattr(listening, "known_by", _never)
    client.get("/api/books")                                           # (the shelf files read once, as at a start)
    t = time.perf_counter()
    r = client.get("/api/books").json()
    took = time.perf_counter() - t
    assert sum(e["kind"] == "text" for e in r["shelf"]) == 62 and all("known" not in e for e in r["shelf"])
    assert took < 0.3, f"the shelf took {took * 1000:.0f} ms"
    # the list of what is already worked out is cheap too: no dictionary, no cutting
    t = time.perf_counter()
    assert client.get("/api/shelf/known", params={"lang": "ja"}).json()["shares"] == {}
    assert time.perf_counter() - t < 0.3


def test_a_japanese_book_is_cut_by_the_segmenter_and_kanji_counts_by_its_kana():
    engine.enroll("japanese")
    for c in ("japanese-a1", "japanese-a2"):
        _meet(c, 99)
    bid = "shelf:ja:niimi-gongitsune"
    got = client.get(f"/api/shelf/known/{bid}").json()
    text = reader._shelf()["by_id"][bid]["text"]
    assert got["words"] > len(text) / 4                     # words, not space-separated sentences
    taught = listening.known_by(state.get(), "ja")
    spelt = set(taught["spell"].values())
    assert shelf_known._known("ja", "手", taught, spelt)     # taught as て
    assert 30 <= got["pct"] <= 99


def test_the_shares_are_kept_beside_the_save_for_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setattr(listening, "_memo_dir", lambda: tmp_path)
    engine.enroll("spanish")
    _meet("spanish-a1", 6)
    one = client.get(f"/api/shelf/known/{STORY}").json()
    doc = json.loads((tmp_path / "shelf_known_es.json").read_text(encoding="utf-8"))
    assert doc["mark"] == listening._lookup_mark("es") and STORY in doc["by"] and not list(tmp_path.glob("*.tmp"))
    _forget()
    with monkeypatch.context() as m:
        m.setattr(shelf_known, "_cut", _never)
        m.setattr(listening, "known_by", _never)
        assert client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"][STORY]["fresh"]
        assert client.get(f"/api/shelf/known/{STORY}").json() == one
    # a stale lookup, or a damaged file: nothing kept is used, and the share comes out the same
    for bad in ({**doc, "mark": "another"}, {**doc, "by": {STORY: [1, 2, 3]}}, "{not json"):
        (tmp_path / "shelf_known_es.json").write_text(bad if isinstance(bad, str) else json.dumps(bad), encoding="utf-8")
        _forget()
        assert client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"] == {}
        assert client.get(f"/api/shelf/known/{STORY}").json() == one


def test_an_old_save_is_untouched_by_a_share():
    engine.enroll("spanish")
    _meet("spanish-a1", 3)
    before = json.dumps(state.get(), sort_keys=True)
    client.get(f"/api/shelf/known/{STORY}")
    client.get("/api/shelf/known", params={"lang": "es"})
    assert json.dumps(state.get(), sort_keys=True) == before
