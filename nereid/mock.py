"""A finished test kept whole for its review; the exam-shaped (forward-only) mock; flags and time per question.

**What is kept.** Each finished test in ``state["tests"]`` has its summary (score, domains), as before. The newest
``DETAIL_KEEP`` also keep every question (``qs``): ``[item id, mode, the answer given, right (1/0), seconds on it,
flagged (1/0)]``, with the test's ``seed`` (so each question is shown again exactly as it was asked: the same
options in the same order) and ``forward`` (an exam-shaped mock). A 90-question mock is about 7 KB of this; older
tests drop it (``trim``) and keep their summary, so a year of mocks stays small (``tests/test_review_pace.py``
measures it). A test finished before this was kept has no ``qs``: it opens with what there is, its score, its
domains and the questions it missed that are still owed (the missed-questions bank holds those with the test's
time), and says so.

**A review reads only.** The verdict of each question is the one the test gave (``ok``), never worked out again;
the right answer, the reason for each option and, for a hands-on question, the marking of each part are read from
the course with the answer that was given, as the result page showed them.

**Forward only.** A full mock may be started exam-shaped (``engine.start_test(..., forward=True)``): the page sends
each answer as it leaves the question (``step``), and the server takes it as final. A question cannot be answered
twice or out of turn, and the test is marked on the answers given one by one, whatever the page sends at the end.
An ordinary mock keeps going back and flags for review (the page lists the flagged ones before it is handed in).
"""
from __future__ import annotations

import time

from . import engine, hands, packs, state

DETAIL_KEEP = 20          # the newest finished tests that keep every question
GIVEN_MAX = 200           # characters of an answer kept (each line, for an answer of several)
LIST_MAX = 40             # lines of an answer of several (as app._clip)
QS_MAX = 200              # questions a test may keep (as the answers the app takes)
SECS_MAX = 3 * 3600       # seconds on one question, at most (a mock is never longer)


def _given(v):
    if isinstance(v, (list, tuple)):
        return [str(x)[:GIVEN_MAX] for x in list(v)[:LIST_MAX]]
    return v[:GIVEN_MAX] if isinstance(v, str) else ""


def _secs(v) -> int:
    return int(state._num(v, 0, 0, SECS_MAX))


def clean_detail(t: dict) -> dict:
    """What a saved test keeps beyond its summary, from an untrusted blob (``state._clean_tests``); {} for a test
    from before, or for anything that is not well formed."""
    qs = t.get("qs")
    if not isinstance(qs, list):
        return {}
    out = []
    for q in qs[:QS_MAX]:
        if not isinstance(q, list) or len(q) != 6 or not isinstance(q[0], str) or not isinstance(q[1], str):
            continue
        out.append([q[0][:96], q[1][:32], _given(q[2]), 1 if q[3] in (1, True) else 0, _secs(q[4]), 1 if q[5] in (1, True) else 0])
    return {"qs": out, "seed": int(state._num(t.get("seed"), 0, 0, 1 << 30)), "forward": t.get("forward") is True}


def trim(tests: list) -> list:
    """Only the newest DETAIL_KEEP tests keep every question; the older ones keep their summary."""
    cut = len(tests) - DETAIL_KEEP
    for i, t in enumerate(tests):
        if i < cut and "qs" in t:
            for k in ("qs", "seed", "forward"):
                t.pop(k, None)
    return tests


def brief(t: dict) -> dict:
    """A test as a history line: its summary, and whether its review has every question."""
    return {**{k: v for k, v in t.items() if k not in ("qs", "seed")}, "detail": "qs" in t}


# ---------------------------------------------------------------------------
# taking a test
# ---------------------------------------------------------------------------
def given(test: dict, answers: list, secs, flags) -> tuple[list, list[int], set[int]]:
    """The answers a test is marked on, the seconds on each question and the flagged ones. A forward-only mock is
    marked on what ``step`` took, one by one, and on the answer to the question on screen when it was handed in
    (the next in turn; nothing later the page sends is read); it has no flags."""
    n = len(test["items"])
    if test.get("forward"):
        got = list(test.get("got") or [])
        k = len(got)
        if k < n and isinstance(answers, list) and k < len(answers) and answers[k] is not None:
            # the question on screen when the test was handed in (the time ran out, or its step was lost): its answer
            # is the next in turn, so it is taken as a step would have taken it; nothing later is read
            got.append([_given(answers[k]), _secs(secs[k] if isinstance(secs, list) and k < len(secs) else 0)])
        return [g[0] for g in got], [_secs(g[1]) for g in got] + [0] * (n - len(got)), set()
    s = [_secs(x) for x in (secs if isinstance(secs, list) else [])[:n]]
    f = {int(x) for x in (flags if isinstance(flags, list) else []) if isinstance(x, int) and not isinstance(x, bool) and 0 <= x < n}
    return answers, s + [0] * (n - len(s)), f


def step(test_id: str, n: int, answer, secs=0, now: float | None = None) -> dict:
    """A forward-only mock: take the answer to question ``n`` as final. Only the next question in turn may be
    answered, once; an empty answer passes it by (it is marked as not answered)."""
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        test = st["open_tests"].get(test_id)
        if not test:
            return {"ok": False, "error": "unknown or already submitted test"}
        if not test.get("forward"):
            return {"ok": False, "error": "This test is not forward only."}
        got = test.setdefault("got", [])
        if not isinstance(n, int) or n != len(got) or n >= len(test["items"]):
            return {"ok": False, "error": "That question has been answered already.", "next": len(got)}
        got.append([_given(answer) if answer is not None else "", _secs(secs)])
        state.save()
        return {"ok": True, "next": len(got), "left": len(test["items"]) - len(got)}


def row(iid: str, mode: str, given, ok: bool, secs: list[int], flags: set[int], i: int, dom: str) -> dict:
    """One question of a finished test, as ``engine.submit_test`` marked it."""
    return {"item": iid, "mode": mode, "given": _given(given), "ok": 1 if ok else 0,
            "secs": secs[i] if i < len(secs) else 0, "flag": 1 if i in flags else 0, "dom": dom}


def marks(r: dict) -> dict:
    """What the result page shows of a question beside its verdict: the time on it, and whether it was flagged."""
    return {"secs": r["secs"], "flag": bool(r["flag"]), "domain": r["dom"]}


def detail(test: dict, kept: list[dict]) -> dict:
    """What a finished test keeps for its review (``trim`` lets it go once DETAIL_KEEP newer tests are kept)."""
    return {"qs": [[r["item"], r["mode"], r["given"], r["ok"], r["secs"], r["flag"]] for r in kept][:QS_MAX],
            "seed": int(test.get("seed") or 0), "forward": bool(test.get("forward"))}


def times(kept: list[dict], titles: dict[str, str]) -> dict:
    """Time per question and per domain (seconds): the total, and each domain's total and mean."""
    by: dict[str, list[int]] = {}
    for r in kept:
        a = by.setdefault(r["dom"], [0, 0, 0])
        a[0] += r["secs"]
        a[1] += 1
        a[2] += r["ok"]
    total = sum(r["secs"] for r in kept)
    return {"total": total, "mean": round(total / len(kept)) if kept else 0,
            "domains": sorted(({"id": d, "title": titles.get(d, d), "secs": v[0], "n": v[1], "right": v[2],
                                "mean": round(v[0] / v[1]) if v[1] else 0} for d, v in by.items()), key=lambda x: x["id"])}


# ---------------------------------------------------------------------------
# the review of a finished test
# ---------------------------------------------------------------------------
def _shown(it: dict, mode: str, given) -> str:
    if it["type"] in hands.TYPES:
        return hands.given_text(it, given)
    if isinstance(given, list):
        return (" + " if mode == "multi" else " → ").join(given)
    return given


def _question(it: dict, mode: str, given, ok: int, secs: int, flag: int, i: int, pack: dict, seed: int, titles: dict) -> dict:
    unit = next((u for u in pack["units"] if u["id"] == it["unit"]), {})
    dom = engine.item_domain(it, unit) or unit.get("title", "")
    q = engine.build_exercise(it, mode, pack, seed)        # as it was asked: the same options, in the same order
    q["n"] = i
    res = engine.check(it, mode, given)                    # the right answer and each part's marking; not the verdict
    out = {"n": i, "item": it["id"], "correct": bool(ok), "secs": secs, "flag": bool(flag), "q": q,
           "domain": dom, "domain_title": titles.get(dom, dom), "given": _shown(it, mode, given),
           "expected": res.get("expected", ""), "explain": engine._explain(it),
           "prompt": it.get("q") or it.get("l1") or it.get("text", "")
                     or (it["lines"][int(mode.split(":", 1)[1])]["l1"] if mode.startswith("line:") else "")}
    if res.get("expected_k"):
        out["expected_k"] = res["expected_k"]
    if it["type"] in hands.TYPES:
        out["parts"], out["typed"] = res.get("parts", []), res.get("typed", [])
    if mode in ("multi", "order"):
        out["picked"] = given if isinstance(given, list) else []
        out["expected_list"] = res.get("expected_list", [])
    return out


def review(test_id: str) -> dict:
    """A finished test, read again: every question as it was asked, the answer given, the right answer, the reason
    for every option, the verdict and the time; or, for a test kept as a summary only, what there is."""
    if not isinstance(test_id, str) or not test_id:
        return {"ok": False, "error": "unknown test"}
    index = packs.item_index()
    with state.LOCK:
        st = state.get()
        t = next((x for x in reversed(st["tests"]) if x.get("id") == test_id), None)
        if not t:
            return {"ok": False, "error": "That test is no longer kept."}
        pack = packs.get(t["course"])
        if not pack:
            return {"ok": False, "error": "That test's course is not here any more."}
        titles = {str(d["id"]): d["title"] for d in (pack.get("exam") or {}).get("domains", [])}
        name = engine._checkpoint_name(pack) if pack["kind"] == "language" else str(pack["title"]).split(" — ")[0]
        head = {"ok": True, "id": t["id"], "course": t["course"], "name": name,      # a checkpoint in full ("Spanish A1")
                "ts": t["ts"], "day": engine.day_of(st, t["ts"]), "pct": t["pct"], "right": t["right"],
                "total": t["total"], "passed": t["passed"], "full": t["full"], "overtime": t["overtime"],
                "pass_pct": (pack.get("exam") or {}).get("pass_pct", 80) if pack["kind"] == "cert" else 80,
                "domains": t.get("domains", []), "forward": bool(t.get("forward"))}
        if "qs" not in t:
            # kept as a summary: its score and domains, and the questions it missed that are still owed (the
            # missed-questions bank keeps each with the time of the test it was missed in)
            owed = [m for m in engine.mistakes(t["course"], limit=5000, studied=False)["items"] if abs(m["ts"] - t["ts"]) < 1e-3]
            older = sum(1 for x in st["tests"] if x["ts"] > t["ts"]) >= DETAIL_KEEP
            return {**head, "detail": False, "older": older, "missed": owed}
        seed = int(t.get("seed") or 0)
        qs = []
        for i, (iid, mode, giv, ok, secs, flag) in enumerate(t["qs"]):
            it = index.get(iid)
            if not it or it.get("pack") != t["course"]:
                qs.append({"n": i, "item": iid, "gone": True, "correct": bool(ok), "secs": secs, "flag": bool(flag),
                           "given": " / ".join(giv) if isinstance(giv, list) else giv, "domain": "", "domain_title": ""})
                continue
            qs.append(_question(it, mode, giv, ok, secs, flag, i, pack, seed, titles))
        return {**head, "detail": True, "questions": qs}
