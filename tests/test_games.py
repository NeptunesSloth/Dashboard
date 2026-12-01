"""The minigames (games.py), against the courses that ship.

What matters most is what they must never do: touch a card, a day's counters or the mistakes list,
show a new item, or show an item that is due today and has not been reviewed yet."""
import json

import pytest
from fastapi.testclient import TestClient

from nereid import engine, games, packs, state
from nereid.app import app

T0 = 1_800_000_000.0 + 12 * 3600     # midday UTC on a fixed day
DAY = 86400.0
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    packs.load_all(force=True)
    state.reset_for_tests()
    games._open.clear()
    yield
    state.reset_for_tests()


def _items(pack_id: str, *types: str) -> list[dict]:
    return [it for u in packs.get(pack_id)["units"] for it in u["items"] if it["type"] in types]


def _card(s: float, *, due: float, last: float, reps: int = 5, lapses: int = 0) -> dict:
    return {"s": s, "d": 5.0, "due": due, "last": last, "reps": reps, "lapses": lapses, "seen": last - 30 * DAY, "ok": reps - lapses}


def seed(now: float = T0) -> dict:
    """A learner some weeks in: secure items, week-old phrases, lapsed items, items waiting for today's
    review, and (through the real answer path) a handful of misses today, two of them mix-ups."""
    st = state.get()
    st["settings"]["courses"] = ["french-a1", "japanese-a1", "security-plus"]
    engine.migrate_tracks(st)
    cards = st["cards"]
    fr_v, fr_p, fr_c = _items("french-a1", "vocab"), _items("french-a1", "phrase"), _items("french-a1", "cloze")
    ja_g, ja_p, ja_v = _items("japanese-a1", "glyph"), _items("japanese-a1", "phrase"), _items("japanese-a1", "vocab")
    sec_k, sec_q = _items("security-plus", "concept"), _items("security-plus", "mcq")
    out = {"secure": [], "week": [], "lapsed": [], "due": [], "new": [], "missed": []}
    for it in [*fr_v[:24], *ja_g[:10], *sec_k[:10], *fr_c[:4]]:
        cards[it["id"]] = _card(40.0, due=now + 20 * DAY, last=now - 20 * DAY)
        out["secure"].append(it["id"])
    for it in [*fr_p[:12], *ja_p[:8], *ja_v[:6]]:
        cards[it["id"]] = _card(10.0, due=now + 4 * DAY, last=now - 6 * DAY)
        out["week"].append(it["id"])
    for it in [*fr_v[24:30], *sec_k[10:14], *ja_g[10:14]]:
        cards[it["id"]] = _card(3.0, due=now + 2 * DAY, last=now - DAY, reps=7, lapses=3)
        out["lapsed"].append(it["id"])
    for it in [*fr_v[30:36], *sec_k[14:17], *fr_p[12:15]]:          # due today, not reviewed yet: no game may show these
        cards[it["id"]] = _card(30.0, due=now - 3600, last=now - 25 * DAY)
        out["due"].append(it["id"])
    out["new"] = [it["id"] for it in [*fr_v[36:40], *sec_k[17:20]]]
    # today's misses, through the scheduled answer path (so the hook in engine._miss is what records them)
    a, b, c = fr_v[40], fr_v[41], fr_v[42]
    for it in (a, b, c):
        cards[it["id"]] = _card(6.0, due=now - 3600, last=now - 6 * DAY)
    engine.answer(a["id"], "type_l2", b["l2"], now=now)             # a mix-up: answered with another known word
    engine.answer(b["id"], "type_l2", "zzzz", now=now)
    engine.answer(c["id"], "choose_l1", a["l1"], now=now)           # a mix-up of meanings
    k = sec_k[20]
    cards[k["id"]] = _card(6.0, due=now - 3600, last=now - 6 * DAY)
    engine.answer(k["id"], "choose_term", sec_k[0]["term"], now=now)
    q = sec_q[0]
    cards[q["id"]] = _card(6.0, due=now - 3600, last=now - 6 * DAY)
    engine.answer(q["id"], "mcq", q["choices"][(q["answer"] + 1) % len(q["choices"])], now=now)
    g = ja_g[14]
    cards[g["id"]] = _card(6.0, due=now - 3600, last=now - 6 * DAY)
    engine.answer(g["id"], "glyph_type", ja_g[0]["rom"], now=now)
    out["missed"] = [a["id"], b["id"], c["id"], k["id"], q["id"], g["id"]]
    return out


def _snapshot() -> str:
    st = state.get()
    return json.dumps({k: v for k, v in st.items() if k != "games"}, sort_keys=True)


def _truth(q: dict):
    """The right answer to a round's question, read from the server's own record of it."""
    if "gen" in q:
        return q["gen"]["a"][0]
    it = packs.item_index()[q["item"]]
    mode = q["mode"]
    if mode == "flash":
        return q["sent"]["kana"] or q["sent"]["text"]
    if mode == "term_type":
        return it["term"]
    if mode.startswith("line:"):
        return it["lines"][int(mode.split(":")[1])]["l2"]
    if mode in ("type_l2", "glyph_type", "cloze_type"):
        return {"type_l2": it.get("l2"), "glyph_type": it.get("rom"), "cloze_type": it.get("answer")}[mode]
    if mode in engine.LIST_MODES:
        return engine.truth_list(it)
    if mode == "cloze_choose":
        return engine._cloze_case(it, it["answer"])
    return engine._truth(it, mode)


def _play(game: str, opts: dict | None = None, wrong: set[int] = frozenset(), now: float = T0, ms: int = 2000, seed_: int = 1) -> tuple[dict, dict]:
    """Play a whole round; the questions whose index is in ``wrong`` are answered wrongly. -> (start, summary)."""
    rd = games.start(game, opts, now=now, seed=seed_)
    assert rd["ok"], rd
    rec = games._open[rd["round"]]
    n, last = 0, {}
    while n < len(rec["qs"]):
        given = "definitely wrong" if n in wrong else _truth(rec["qs"][n])
        last = games.answer(rd["round"], n, given, ms=ms, now=now)
        assert last["ok"], last
        assert last["correct"] is (n not in wrong), (game, n, rec["qs"][n]["mode"], given, last)
        n += 1
    assert last["finished"] and "summary" in last
    return rd, last["summary"]


ALL = ("rematch", "near", "subnet", "ports", "quick", "flash")


# --- the hook ---------------------------------------------------------------
def test_a_wrong_scheduled_answer_is_logged_and_a_mixup_recorded():
    ids = seed()
    g = state.get()["games"]
    a, b, c = ids["missed"][:3]
    assert set(ids["missed"]) == set(g["missed"])
    assert g["confusions"][a] == {b: 1}                      # answered with another known word
    assert b not in g["confusions"]                          # "zzzz" is nobody's answer
    assert g["confusions"][c] == {a: 1}                      # its meaning chosen for another
    assert g["missed"][a]["given"] and not g["missed"][a]["won"]


def test_the_hook_never_breaks_a_review():
    seed()
    st = state.get()
    for given in (None, 7, ["a", "b"], {"strokes": []}, "x" * 5000):
        games.note_miss(st, "no-such-item", given, T0)
        games.note_miss(st, _items("french-a1", "vocab")[0]["id"], given, T0)
    st["games"] = "rubbish"
    games.note_miss(st, "no-such-item", "x", T0)
    assert isinstance(st["games"], dict)


def test_a_practice_or_repeat_answer_is_not_a_miss():
    seed()
    it = _items("french-a1", "vocab")[0]
    before = dict(state.get()["games"]["missed"])
    engine.answer(it["id"], "type_l2", "zzzz", retry=True, now=T0)
    engine.answer(it["id"], "type_l2", "zzzz", practice=True, now=T0)
    assert state.get()["games"]["missed"] == before


# --- off the schedule -------------------------------------------------------
@pytest.mark.parametrize("game", ALL)
@pytest.mark.parametrize("wrong", [frozenset(), frozenset({0, 2, 3})])
def test_a_round_leaves_everything_but_the_game_log_byte_identical(game, wrong):
    seed()
    before = _snapshot()
    cards = json.dumps(state.get()["cards"], sort_keys=True)
    for opts in ({}, {"timed": False}, {"look": "hold"}):
        _play(game, opts, wrong)
    games.menu(now=T0)
    assert json.dumps(state.get()["cards"], sort_keys=True) == cards
    assert _snapshot() == before
    assert state.get()["games"]["plays"]


def test_the_games_never_call_the_scheduler(monkeypatch):
    seed()

    def boom(*a, **k):
        raise AssertionError("a game reached the scheduling path")
    for name in ("_review", "answer", "_miss", "_unmiss", "_day", "_open_session", "finish_session"):
        monkeypatch.setattr(engine, name, boom)
    monkeypatch.setattr("nereid.fsrs.review", boom)
    for game in ALL:
        _play(game, {}, frozenset({1}))


@pytest.mark.parametrize("game", ("rematch", "near", "quick", "flash"))
def test_never_a_new_item_nor_one_waiting_for_todays_review(game):
    ids = seed()
    st = state.get()
    barred = set(ids["new"]) | set(ids["due"])
    seen = set()
    for s in range(12):
        rd = games.start(game, {}, now=T0, seed=s)
        assert rd["ok"], rd
        for q in games._open[rd["round"]]["qs"]:
            seen.add(q["item"])
            card = st["cards"].get(q["item"])
            assert card and card["reps"], "a new item was shown"
            assert games._eligible(st, card, T0)
            if game == "quick":
                assert card["s"] >= games.QUICK_MIN_S
            if game == "flash":
                assert card["s"] >= games.FLASH_MIN_S
    assert seen and not seen & barred
    if game == "rematch":
        assert seen == set(ids["missed"])


def test_an_item_due_today_joins_once_it_has_been_reviewed():
    ids = seed()
    st = state.get()
    iid = ids["due"][0]
    assert not games._eligible(st, st["cards"][iid], T0)
    it = packs.item_index()[iid]
    engine.answer(iid, "type_l2", it["l2"], now=T0)
    assert games._eligible(st, st["cards"][iid], T0)


def test_a_quarter_is_held_back_and_listed():
    seed()
    st = state.get()
    games.start("quick", {}, now=T0, seed=1)
    held = st["games"]["held"][engine.day_of(st, T0)]
    assert held and all(games._held(i, engine.day_of(st, T0)) for i in held)
    for s in range(8):
        rd = games.start("quick", {}, now=T0, seed=s)
        assert not {q["item"] for q in games._open[rd["round"]]["qs"]} & set(held)


# --- rematch ----------------------------------------------------------------
def test_rematch_asks_typed_where_it_can_and_a_miss_returns_once():
    ids = seed()
    rd = games.start("rematch", {}, now=T0, seed=1)
    rec = games._open[rd["round"]]
    modes = {q["item"]: q["mode"] for q in rec["qs"]}
    assert modes[ids["missed"][0]] == "type_l2" and modes[ids["missed"][2]] == "type_l2"
    assert modes[ids["missed"][4]] == "mcq" and modes[ids["missed"][5]] == "glyph_type"
    assert all("timed" not in q["pub"] for q in rec["qs"]) and rd["timed"] is False
    first = games.answer(rd["round"], 0, "nope", now=T0)
    assert not first["correct"] and len(first["added"]) == 1 and first["added"][0]["again"]
    assert first["expected"] and first["explain"]
    assert len(rec["qs"]) == 7
    for n in range(1, 6):
        assert games.answer(rd["round"], n, _truth(rec["qs"][n]), now=T0)["correct"]
    second = games.answer(rd["round"], 6, "nope again", now=T0)       # the repeat is missed too: no third time
    assert second["finished"] and not second["added"]
    s = second["summary"]
    assert (s["right"], s["total"]) == (5, 6) and s["headline"] == "Recovered 5 of 6"
    g = state.get()["games"]
    assert rec["qs"][0]["item"] in g["weak"]
    assert sum(1 for m in g["missed"].values() if m["won"]) == 5
    again = games.start("rematch", {}, now=T0, seed=2)                 # what is left is what comes next
    assert [q["item"] for q in games._open[again["round"]]["qs"]] == [rec["qs"][0]["item"]]


def test_rematch_is_empty_without_misses_and_only_counts_today():
    assert games.start("rematch", now=T0)["error"] == "No misses today."
    seed()
    tomorrow = T0 + DAY
    assert not games.start("rematch", now=tomorrow)["ok"]
    row = next(g for g in games.menu(now=tomorrow)["games"] if g["id"] == "rematch")
    assert not row["available"] and row["reason"].startswith("No misses today")


def test_only_the_first_answer_to_a_question_counts():
    seed()
    rd = games.start("rematch", {}, now=T0, seed=1)
    rec = games._open[rd["round"]]
    assert not games.answer(rd["round"], 0, "nope", now=T0)["correct"]
    retry = games.answer(rd["round"], 0, _truth(rec["qs"][0]), now=T0)
    assert retry["correct"] and retry["counted"] is False
    assert rec["done"][0] is False and not rec["won"]
    assert games.answer("nonsense", 0, "x")["ok"] is False and games.answer(rd["round"], 99, "x")["ok"] is False


# --- near misses ------------------------------------------------------------
def test_near_misses_sets_the_item_against_what_was_answered_in_its_place():
    ids = seed()
    a, b = ids["missed"][0], ids["missed"][1]
    index = packs.item_index()
    found = False
    for s in range(6):
        rd = games.start("near", {}, now=T0, seed=s)
        assert rd["ok"] and rd["timed"] is False
        for q in games._open[rd["round"]]["qs"]:
            assert q["pub"]["kind"] == "choose" and len(set(q["pub"]["choices"])) == len(q["pub"]["choices"])
            assert _truth(q) in q["pub"]["choices"]
            if q["item"] == a and q["field"] == "l2":
                assert index[b]["l2"] in q["pub"]["choices"] and q["logged"] >= 1
                found = True
    assert found


def test_a_near_miss_shows_the_two_side_by_side_and_logs_the_pair():
    seed()
    g = state.get()["games"]
    rd = games.start("near", {}, now=T0, seed=3)
    rec = games._open[rd["round"]]
    n = next(i for i, q in enumerate(rec["qs"]) if q["field"] in ("l2", "l1", "term"))
    q = rec["qs"][n]
    pick = next(c for c in q["pub"]["choices"] if c != _truth(q))
    res = games.answer(rd["round"], n, pick, now=T0)
    assert not res["correct"] and res["versus"]["yours"]["head"] and res["versus"]["right"]["head"]
    assert q["item"] in g["weak"] and g["confusions"][q["item"]]


def test_near_misses_moves_the_number_of_options_with_the_score():
    seed()
    g = state.get()["games"]
    assert g["near_n"] == games.NEAR_START
    _, s = _play("near", {}, frozenset())
    assert g["near_n"] == games.NEAR_START + 1 and s["options_next"] == g["near_n"] and "untangled" in s
    _play("near", {}, frozenset(range(6)))
    assert g["near_n"] == games.NEAR_START


# --- runs -------------------------------------------------------------------
@pytest.mark.parametrize("kind", ("subnet", "ports"))
def test_a_run_is_typed_and_timed_against_your_own_best(kind):
    g = state.get().setdefault("games", games.blank())
    rd, s = _play(kind, {}, frozenset({1}), ms=3000)
    assert rd["timed"] and rd["miss_adds_ms"] == 5000 and len(rd["questions"]) == games.SIZE[kind]
    assert all(q["kind"] == "type" and "choices" not in q and "(yes or no)" not in q["prompt"] for q in rd["questions"])
    n = games.SIZE[kind]
    assert s["ms"] == 3000 * n + 5000 and s["penalty_ms"] == 5000 and (s["right"], s["total"]) == (n - 1, n)
    assert s["first_best"] and state.get()["games"]["best"][f"{kind}:timed"]["right"] == n - 1
    _, slower = _play(kind, {}, frozenset({1}), ms=4000, seed_=2)
    assert not slower.get("new_best") and slower["median_per_q"] is not None
    _, clean = _play(kind, {}, frozenset(), ms=9000, seed_=3)            # accuracy first: a clean slow run beats a fast one with a miss
    assert clean["new_best"] and state.get()["games"]["best"][f"{kind}:timed"]["right"] == n
    rd2, calm = _play(kind, {"timed": False}, frozenset(), seed_=4)
    assert rd2["timed"] is False and rd2["miss_adds_ms"] == 0 and "ms" not in calm
    assert f"{kind}:untimed" in state.get()["games"]["best"]
    assert g is not None


def test_port_answers_and_mixed_up_ports_come_back():
    g = state.get().setdefault("games", games.blank())
    assert games._grade({"gen": {"q": "", "a": ["443"], "digits": True, "why": ""}}, " 443 ")["correct"]
    exact, loose = games._port_forms("SSH / SFTP")
    assert "SSH" in exact and "SFTP" in exact
    q = {"gen": {"q": "", "a": games._port_forms("FTP control")[0], "loose": games._port_forms("FTP control")[1], "show": "FTP control", "why": ""}}
    assert games._grade(q, "ftp control") == {"correct": True, "flag": None, "expected": "FTP control"}
    assert games._grade(q, "FTP")["flag"] == "close" and not games._grade(q, "ssh")["correct"]
    rd = games.start("ports", {}, now=T0, seed=5)
    rec = games._open[rd["round"]]
    port = str(rec["qs"][0]["gen"]["port"])
    games.answer(rd["round"], 0, "no idea", now=T0)
    assert state.get()["games"]["ports"][port] == 1
    assert g is not None


# --- quick recall -----------------------------------------------------------
def test_quick_recall_is_typed_from_secure_items_with_a_clock_that_can_be_off():
    ids = seed()
    rd, s = _play("quick", {}, frozenset({4}), ms=1500)
    rec_items = [q["item"] for q in rd["questions"]] if "item" in rd["questions"][0] else None
    assert rec_items is None                                            # the page is never told which item it is
    assert rd["timed"] and rd["miss_adds_ms"] == 1000 and len(rd["questions"]) == games.SIZE["quick"]
    assert all(q["kind"] == "type" for q in rd["questions"])
    assert s["ms"] == 1500 * 12 + 1000 and s["time"] and (s["right"], s["total"]) == (11, 12) and s["first_best"]
    g = state.get()["games"]
    assert not g["weak"].keys() & set(ids["secure"])                     # a miss under the clock is noise
    rd2, calm = _play("quick", {"timed": False}, frozenset({0}), seed_=7)
    assert rd2["timed"] is False and "time" not in calm
    assert g["weak"].keys() & set(ids["secure"])                         # a clear miss with no clock is kept
    typed_term = games.start("quick", {"course": "security-plus"}, now=T0, seed=1)
    assert typed_term["ok"] and all(q["ask"] == "Type the term this describes" for q in typed_term["questions"])
    french = games.start("quick", {"course": "french"}, now=T0, seed=1)
    assert {packs.item_index()[q["item"]]["pack"] for q in games._open[french["round"]]["qs"]} == {"french-a1"}


def test_quick_recall_needs_secure_items():
    st = state.get()
    st["settings"]["courses"] = ["french-a1"]
    for it in _items("french-a1", "vocab")[:3]:
        st["cards"][it["id"]] = _card(40.0, due=T0 + 9 * DAY, last=T0 - 9 * DAY)
    for it in _items("french-a1", "vocab")[3:8]:
        st["cards"][it["id"]] = _card(9.0, due=T0 + 9 * DAY, last=T0 - 2 * DAY)
    assert not games.start("quick", now=T0)["ok"]
    row = next(g for g in games.menu(now=T0)["games"] if g["id"] == "quick")
    assert not row["available"] and "more on the way" in row["reason"] and "21 days" in row["reason"]


def test_concept_terms_are_typed_only_when_fair():
    assert games._term_forms({"term": "Mobile device management (MDM)"}) == ["Mobile device management (MDM)", "Mobile device management", "MDM"]
    assert games._term_typed({"term": "Phishing", "def": "A deceptive message that tricks someone."})
    assert not games._term_typed({"term": "Phishing", "def": "Phishing by voice is vishing."})
    assert not games._term_typed({"term": "A very long term that nobody could be asked to type out in full", "def": "x"})
    it = {"type": "concept", "term": "Mobile device management (MDM)", "def": "x"}
    assert engine.check_typed("mdm", games._term_forms(it))["correct"]


# --- flash and type ---------------------------------------------------------
def test_flash_and_type_takes_romanisation_and_marks_a_second_look():
    seed()
    g = state.get()["games"]
    rd = games.start("flash", {"course": "japanese"}, now=T0, seed=1)
    assert rd["ok"] and rd["timed"] is False and 1 <= len(rd["questions"]) <= games.SIZE["flash"]
    rec = games._open[rd["round"]]
    assert all(q["kind"] == "flash" and q["text"] and q["show_ms"] >= 2000 for q in rd["questions"])
    assert all(q["sent"]["rom"] for q in rec["qs"])
    first = games.answer(rd["round"], 0, rec["qs"][0]["sent"]["rom"], now=T0)               # typed in rōmaji
    assert first["correct"] and first["clean"] and g["flash_scale"] < 1.0
    if len(rec["qs"]) > 1:
        scale = g["flash_scale"]
        second = games.answer(rd["round"], 1, _truth(rec["qs"][1]), looks=2, now=T0)        # right, but looked twice
        assert second["correct"] and not second["clean"] and g["flash_scale"] > scale
    hold = games.start("flash", {"look": "hold"}, now=T0, seed=2)
    assert all(q["show_ms"] == 0 for q in hold["questions"])
    scale = g["flash_scale"]
    games.answer(hold["round"], 0, "nope", now=T0)
    assert g["flash_scale"] == scale                                    # a chosen display time is not adapted
    longer = games.start("flash", {"look": "long"}, now=T0, seed=1)
    auto = games.start("flash", {}, now=T0, seed=1)
    assert sum(q["show_ms"] for q in longer["questions"]) > sum(q["show_ms"] for q in auto["questions"])


def test_flash_scores_clean_sentences():
    seed()
    _, s = _play("flash", {}, frozenset({0}))
    assert s["clean"] == s["total"] - 1 and "clean on the first look" in s["headline"]
    assert state.get()["games"]["best"]["flash:untimed"]["right"] == s["clean"]


# --- the page, the log, the API -------------------------------------------
def test_the_menu_says_what_each_game_draws_on_or_why_not():
    empty = games.menu(now=T0)["games"]
    assert [g["id"] for g in empty] == ["rematch", "near", "runs", "quick", "flash"]
    assert [g["available"] for g in empty] == [False, False, True, False, False]
    assert all(g["reason"] for g in empty if not g["available"])
    seed()
    full = {g["id"]: g for g in games.menu(now=T0)["games"]}
    assert all(g["available"] and g["line"] and g["draws"] for g in full.values())
    assert full["rematch"]["draws"].startswith("6 misses today")
    assert {c["id"] for c in full["quick"]["courses"]} == {"french", "japanese", "security-plus"}
    text = json.dumps(full).lower()
    assert not any(w in text for w in ("sect", "qi", " elder", "disciple", "cultivat"))


def test_the_log_survives_a_save_and_garbage_is_dropped():
    seed()
    _play("subnet", {}, frozenset({0}))
    g = state.get()["games"]
    again = state.sanitize(json.loads(json.dumps(state.get())))["games"]
    assert again == json.loads(json.dumps(g))
    assert games.sanitize(None) == games.blank() and games.sanitize([1, 2]) == games.blank()
    junk = games.sanitize({"missed": {"a": 3, "b": {"ts": "x"}}, "confusions": {"a": {"a": 2, "b": 99, 4: 1}, "c": "no"}, "weak": {"a": "x"},
                           "ports": {"abc": 1, "443": 50}, "best": {"k": {"right": 9, "total": 3, "ms": -5}}, "rounds": [1, {"n": 0}],
                           "plays": [[1, 2], "x"], "held": {"2026-01-01": [1, "a"]}, "near_n": 99, "flash_scale": float("nan")})
    assert junk["missed"] == {"b": {"ts": 0.0, "given": "", "won": 0.0}} and junk["confusions"] == {"a": {"b": 9}}
    assert junk["ports"] == {"443": 9} and junk["best"]["k"] == {"right": 3, "total": 3, "ms": 0, "ts": 0.0}
    assert junk["near_n"] == games.NEAR_MAX and junk["flash_scale"] == 1.0 and junk["plays"] == [] and junk["held"] == {"2026-01-01": ["a"]}
    assert state.blank()["games"] == {}


def test_the_http_surface():
    seed(now=__import__("time").time())
    assert client.get("/play").status_code == 200 and "main.js" in client.get("/play").text
    assert "{{APP}}" not in client.get("/play").text       # the title carries the app's name, as on every page
    js = client.get("/games.js")
    assert js.status_code == 200 and "renderPlay" in js.text and "http://" not in js.text and "https://" not in js.text
    menu = client.get("/api/games").json()
    assert menu["ok"] and len(menu["games"]) == 5
    before = _snapshot()
    rd = client.post("/api/games/start", json={"game": "rematch", "opts": {}}).json()
    assert rd["ok"] and "item" not in rd["questions"][0]
    res = client.post("/api/games/answer", json={"round": rd["round"], "n": 0, "answer": "nope", "ms": 1200}).json()
    assert res["ok"] and res["correct"] is False and res["expected"]
    multi = client.post("/api/games/answer", json={"round": rd["round"], "n": 1, "answer": ["a", "b"], "ms": 1}).json()
    assert multi["ok"]
    assert client.post("/api/games/start", json={"game": "chess"}).json()["ok"] is False
    assert client.post("/api/games/answer", json={"round": "gone", "n": 0, "answer": "x"}).json()["ok"] is False
    assert _snapshot() == before


def test_the_api_keeps_the_token_guard(monkeypatch):
    monkeypatch.setenv("NEREID_TOKEN", "s3cret")
    assert client.get("/api/games").status_code == 401
    assert client.post("/api/games/start", json={"game": "subnet"}).status_code == 401
    assert client.get("/api/games", headers={"x-nereid-token": "s3cret"}).status_code == 200
    assert client.get("/play").status_code == 200


def test_the_games_play_only_the_courses_being_studied():
    """QA P2R-4: Rematch and Near misses played today's misses of a stopped course, and a My words course fed the
    games while not being studied. The games read the courses being studied, like everything else."""
    from nereid import reader
    ids = seed()
    st = state.get()
    sec = [i for i in ids["missed"] if packs.item_index()[i]["pack"] == "security-plus"]
    assert sec
    st["settings"]["courses"] = [c for c in st["settings"]["courses"] if c != "security-plus"]     # stopped
    assert reader.save_word("es", "perro", "dog")["ok"]                                         # My words, not chosen
    st["cards"][reader.my_item_id("es", "perro")] = {"s": 60.0, "d": 5.0, "due": T0 + 30 * DAY, "last": T0 - 30 * DAY,
                                                      "reps": 4, "lapses": 0, "seen": T0 - 60 * DAY, "ok": 4}
    before = json.dumps({k: v for k, v in st.items() if k != "games"}, sort_keys=True, default=str)
    p = games._pools(st, T0)
    every = ([m["it"]["id"] for m in p["missed"]] + [it["id"] for k in ("missed_near", "weak", "tangled") for it in p[k]]
             + [it["id"] for _, it in p["secure"]] + [it["id"] for it, _ in p["sentences"]] + p["held"])
    assert not set(every) & set(sec), "a stopped course is played"
    assert not any(i.startswith("my-") for i in every), "a My words course not being studied is played"
    for g in ("rematch", "near"):
        rd = games.start(g, {}, now=T0, seed=1)
        assert not {q["item"] for q in games._open[rd["round"]]["qs"]} & set(sec) if rd.get("ok") else True
    assert json.dumps({k: v for k, v in st.items() if k != "games"}, sort_keys=True, default=str) == before
