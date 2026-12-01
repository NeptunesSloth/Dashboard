"""``l2_k`` on a Japanese dialogue line (the line written with kanji), on real course lines: shown as the
main text with the kana under it wherever the line is read, accepted as a typed answer for the learner's own
line, and never in the build tiles (they stay kana words with rōmaji)."""
import re

import pytest

from nereid import app as web
from nereid import engine, packs, state

HAN = re.compile(r"[一-鿿]")


@pytest.fixture(autouse=True)
def fresh():
    packs.load_all(force=True)
    state.reset_for_tests()
    yield
    state.reset_for_tests()


def _talks():
    for p in packs.load_all().values():
        if str(p.get("lang", ""))[:2] == "ja" and not p.get("personal"):
            for u in p["units"]:
                for it in u["items"]:
                    if it["type"] == "dialogue":
                        yield p, it


def _pick():
    """A real conversation where one of the learner's lines and the partner's line before it have kanji."""
    for p, it in _talks():
        for i in engine.my_lines(it):
            if i > 0 and it["lines"][i].get("l2_k") and it["lines"][i - 1].get("l2_k"):
                return p, it, i
    raise AssertionError("no Japanese conversation has a kanji line of the learner's after a kanji line")


def test_the_japanese_courses_carry_kanji_lines():
    n = sum(1 for _p, it in _talks() for ln in it["lines"] if ln.get("l2_k"))
    assert n >= 150, n


def test_a_kanji_line_is_shown_over_its_kana_wherever_the_line_is_read():
    pack, it, i = _pick()
    mine, theirs = it["lines"][i], it["lines"][i - 1]
    assert HAN.search(mine["l2_k"]) and not HAN.search(mine["l2"])
    # the read-through card that introduces the conversation: every line as the pack has it
    card = engine.build_exercise(it, "intro", pack, 1)["card"]
    assert [ln.get("l2_k") for ln in card["lines"]] == [ln.get("l2_k") for ln in it["lines"]]
    assert all(ln["l2"] == src["l2"] for ln, src in zip(card["lines"], it["lines"]))
    # playing it: the partner's lines carry kanji + kana; the learner's own line gives nothing away
    for mode in ("dialogue_build", "dialogue_type"):
        ex = engine.build_exercise(it, mode, pack, 1)
        row = ex["lines"][i - 1]
        assert (row["l2"], row["l2_k"], row["rom"]) == (theirs["l2"], theirs["l2_k"], theirs["rom"])
        me = ex["lines"][i]
        assert "l2" not in me and "l2_k" not in me
        for src, row in zip(it["lines"], ex["lines"]):
            assert ("l2_k" in row) == (bool(src.get("l2_k")) and not row["mine"])
    # the whole exchange after the last line, and one line asked on its own (placement, tests, typed review)
    shown = engine._explain(it)["dialogue"]
    assert shown[i]["l2_k"] == mine["l2_k"] and shown[i]["l2"] == mine["l2"] and shown[i]["mine"]
    assert all(("l2_k" in row) == bool(src.get("l2_k")) for row, src in zip(shown, it["lines"]))
    alone = engine.build_exercise(it, f"line:{i}", pack, 1)
    assert theirs["l2_k"] in alone["sub"] and alone["sub_kana"] == theirs["l2"] and alone["prompt"] == mine["l1"]


def test_build_tiles_stay_kana_words_with_romaji_under_them():
    pack, it, i = _pick()
    me = engine.build_exercise(it, "dialogue_build", pack, 1)["lines"][i]
    assert me["bank"] and not any(HAN.search(w) for w in me["bank"])
    assert set(engine._tiles(it["lines"][i]["l2"])) <= set(me["bank"])
    assert len(me["bank_rom"]) == len(me["bank"]) and any(me["bank_rom"])
    # the tiles in order are the kana line, and it grades as right
    assert engine.check_line(it, i, " ".join(engine._tiles(it["lines"][i]["l2"])))["correct"]


def test_the_kanji_spelling_of_the_learners_line_is_accepted_beside_kana_and_romaji():
    _pack, it, i = _pick()
    ln = it["lines"][i]
    for typed in (ln["l2"], ln["l2_k"], ln["rom"], ln["l2_k"].replace(" ", "")):
        res = engine.check_line(it, i, typed)
        assert res["correct"], typed
        assert res["expected"] == ln["l2"] and res["expected_k"] == ln["l2_k"]      # kana graded and spoken, kanji shown
    wrong = engine.check_line(it, i, "ちがいます")
    assert not wrong["correct"] and wrong["expected"] == ln["l2"] and wrong["expected_k"] == ln["l2_k"]
    # line by line while playing (/api/line), and the line asked alone
    out = web.line(web.LineIn(item=it["id"], index=i, answer=ln["l2_k"]))
    assert out["correct"] and (out["l2"], out["l2_k"], out["rom"]) == (ln["l2"], ln["l2_k"], ln["rom"])
    assert engine.check(it, f"line:{i}", ln["l2_k"])["correct"]
    # the whole conversation typed in kanji where the pack has it
    mine = engine.my_lines(it)
    res = engine.check(it, "dialogue_type", [it["lines"][k].get("l2_k") or it["lines"][k]["l2"] for k in mine])
    assert res["correct"] and res["flag"] is None
    assert res["lines"][mine.index(i)] == {"correct": True, "expected": ln["l2"], "expected_k": ln["l2_k"]}
    assert res["expected_list"] == [it["lines"][k]["l2"] for k in mine]            # the keyed answer stays the kana


def test_feedback_and_the_mistakes_list_show_the_kanji_line():
    _pack, it, i = _pick()
    engine.enroll(_pack["id"], True)                  # (the mistakes list is of the courses being studied)
    ln = it["lines"][i]
    res = engine.answer(it["id"], f"line:{i}", "ちがいます")
    assert res["ok"] and not res["correct"]
    assert res["line"] == {"l2": ln["l2"], "l2_k": ln["l2_k"], "rom": ln["rom"], "l1": ln["l1"]}
    row = next(r for r in engine.mistakes()["items"] if r["item"] == it["id"])
    mine = [it["lines"][k] for k in engine.my_lines(it)]
    assert row["expected"] == " / ".join(m["l2"] for m in mine)
    assert row["expected_k"] == " / ".join(m.get("l2_k") or m["l2"] for m in mine) and ln["l2_k"] in row["expected_k"]


def test_a_line_with_no_kanji_spelling_is_unchanged():
    pack, it, i = next((p, it, i) for p, it in _talks() for i in engine.my_lines(it)
                       if i > 0 and not it["lines"][i].get("l2_k") and not it["lines"][i - 1].get("l2_k"))
    ln = it["lines"][i]
    res = engine.check_line(it, i, ln["l2"])
    assert res["correct"] and "expected_k" not in res
    out = web.line(web.LineIn(item=it["id"], index=i, answer=ln["l2"]))
    assert "l2_k" not in out and out["l2"] == ln["l2"]
    alone = engine.build_exercise(it, f"line:{i}", pack, 1)
    assert "sub_kana" not in alone and it["lines"][i - 1]["l2"] in alone["sub"]
    assert "l2_k" not in engine._explain(it)["dialogue"][i]
    # another language's conversation never grows the field
    for p in packs.load_all().values():
        if str(p.get("lang", ""))[:2] in ("ko", "zh", "fr", "es"):
            for u in p["units"]:
                for o in u["items"]:
                    if o["type"] == "dialogue":
                        assert all("l2_k" not in row for row in engine._explain(o)["dialogue"])
