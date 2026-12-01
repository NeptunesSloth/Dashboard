"""Minigames: short optional rounds that replay what the reviews already taught.

Five games (docs/research/notes/learning_minigames.md, "Ranked minigames to build"):

  rematch   today's misses again, untimed, typed from memory where the item allows
  near      "Near misses": pick the answer out from what you have confused it with
  subnet    \\ timed runs of generated questions (drills.py), typed, against your own best
  ports     /
  quick     "Quick recall": a time trial on secure items, typed
  flash     "Flash and type": a known sentence is shown, hidden, then typed from memory

The rules every game keeps:

* **Off the schedule.** Nothing here calls the scheduling path, changes a card, counts toward
  the day or pays anything. A game reads the cards and writes only ``state["games"]``
  (``tests/test_games.py`` holds the cards byte-identical across every kind of round).
* **Graded here.** Answers stay on the server (``_open``); the page only renders. Items are
  graded by ``engine.check`` / ``engine.check_typed``, generated questions by ``drills.grade``.
* **Never a new item, never an item due today and not yet reviewed** (``_eligible``): seeing
  it in a game first would make its review answer look stronger than the memory is.
* **Never a hands-on question** (``NOT_PLAYED``: table, lines, match, cli): they are tasks, not recall.
* **Never a card the learner has set aside** (``engine._aside``): not asked, and not offered as a wrong option.
* **Pools, in order:** today's misses, items that keep failing, then secure items for speed only.
  A random quarter of the weak and secure pools is held back each day (``_held``, listed in
  ``games["held"]``) so later reviews of played and unplayed items can be compared.

The one hook outside this file is ``note_miss``, called from ``engine._miss`` when a scheduled
answer is wrong: it remembers the miss for Rematch and, when the wrong answer is another item
the learner knows, the pair for Near misses.
"""
from __future__ import annotations

import hashlib
import random
import re
import statistics
import time
import uuid
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from . import drills, engine, packs, state

SIZE = {"rematch": 12, "near": 10, "quick": 12, "flash": 6, "subnet": 10, "ports": 15}
NAMES = {"rematch": "Rematch", "near": "Near misses", "subnet": "Subnet run", "ports": "Port run",
         "quick": "Quick recall", "flash": "Flash and type"}
TIMED = ("subnet", "ports", "quick")          # the clock is on unless switched off; the rest have no clock
QUICK_MIN_S = engine.MATURE_DAYS             # memory strength (days) from which an item is "secure"
QUICK_MIN_ITEMS = 4
FLASH_MIN_S = 7.0                             # a sentence is "known" when its item has held a week
MISS_ADDS_MS = {"quick": 1000, "subnet": 5000, "ports": 5000}      # a miss adds time; it never ends a run
NEAR_MIN, NEAR_MAX, NEAR_START = 3, 6, 4      # options in Near misses; moves to hold about 75 to 80% right
HOLD_BACK = 4                                 # one item in this many is held back each day
LOOKS = ("auto", "long", "hold")              # Flash and type: adaptive, double, until you hide it
CAP_MISSED, CAP_CONF, CAP_PARTNERS, CAP_WEAK, CAP_ROUNDS, CAP_PLAYS, CAP_HELD_DAYS = 400, 1500, 6, 500, 200, 2000, 60
# The hands-on questions of the certificate courses (a rule table, a log, a match, a terminal) are never played:
# each is a task of minutes, studied in sessions and asked in tests, not a quick recall.
NOT_PLAYED = engine.HANDS_TYPES

_open: dict[str, dict] = {}                   # rounds in flight (the answers stay on the server)


# ---------------------------------------------------------------------------
# the game log: state["games"]
# ---------------------------------------------------------------------------
def blank() -> dict:
    return {"missed": {},          # item -> {ts, given, won}: scheduled answers that went wrong (Rematch reads today's)
            "confusions": {},      # item -> {other item: times}: what was answered in its place
            "weak": {},            # item -> ts: missed again in an untimed game
            "ports": {},           # port -> misses in port runs (those come up more often)
            "best": {},            # "<game>:<timed|untimed>" -> {right, total, ms, ts}
            "rounds": [],          # finished rounds: {g, ts, n, right, ms, timed}
            "plays": [],           # every game answer: [ts, game, item, mode, right, ms]
            "held": {},            # day -> items held back from the pools that day
            "near_n": NEAR_START,
            "flash_scale": 1.0}


def sanitize(raw) -> dict:
    """A well-formed game log from an untrusted blob."""
    num, integer, text = state._num, state._int, state._str
    g = blank()
    if not isinstance(raw, dict):
        return g
    pairs = lambda v, cap: list(v.items())[:cap] if isinstance(v, dict) else []      # noqa: E731
    for k, v in pairs(raw.get("missed"), CAP_MISSED):
        if isinstance(k, str) and isinstance(v, dict):
            g["missed"][text(k, "", 96)] = {"ts": float(num(v.get("ts"), 0.0, 0.0)), "given": text(v.get("given"), "", 200),
                                            "won": float(num(v.get("won"), 0.0, 0.0))}
    for k, v in pairs(raw.get("confusions"), CAP_CONF):
        if isinstance(k, str) and isinstance(v, dict):
            row = {text(o, "", 96): integer(n, 1, 1, 9) for o, n in pairs(v, CAP_PARTNERS) if isinstance(o, str) and o and o != k}
            if row:
                g["confusions"][text(k, "", 96)] = row
    for k, v in pairs(raw.get("weak"), CAP_WEAK):
        if isinstance(k, str):
            g["weak"][text(k, "", 96)] = float(num(v, 0.0, 0.0))
    for k, v in pairs(raw.get("ports"), 100):
        if isinstance(k, str) and k.isdigit():
            g["ports"][k[:5]] = integer(v, 1, 1, 9)
    for k, v in pairs(raw.get("best"), 40):
        if isinstance(k, str) and isinstance(v, dict):
            total = integer(v.get("total"), 1, 1, 100)
            g["best"][text(k, "", 32)] = {"right": integer(v.get("right"), 0, 0, total), "total": total,
                                          "ms": integer(v.get("ms"), 0, 0, 86_400_000), "ts": float(num(v.get("ts"), 0.0, 0.0))}
    for r in (raw.get("rounds") if isinstance(raw.get("rounds"), list) else [])[-CAP_ROUNDS:]:
        if isinstance(r, dict):
            total = integer(r.get("n"), 1, 1, 100)
            g["rounds"].append({"g": text(r.get("g"), "", 16), "ts": float(num(r.get("ts"), 0.0, 0.0)), "n": total,
                                "right": integer(r.get("right"), 0, 0, total), "ms": integer(r.get("ms"), 0, 0, 86_400_000),
                                "timed": r.get("timed") is True})
    for p in (raw.get("plays") if isinstance(raw.get("plays"), list) else [])[-CAP_PLAYS:]:
        if isinstance(p, list) and len(p) == 6:
            g["plays"].append([float(num(p[0], 0.0, 0.0)), text(p[1], "", 16), text(p[2], "", 96), text(p[3], "", 24),
                               1 if p[4] in (1, True) else 0, integer(p[5], 0, 0, 600_000)])
    for day, ids in sorted(pairs(raw.get("held"), 400))[-CAP_HELD_DAYS:]:
        if isinstance(day, str) and isinstance(ids, list):
            g["held"][day[:10]] = [text(i, "", 96) for i in ids[:300] if isinstance(i, str)]
    g["near_n"] = integer(raw.get("near_n"), NEAR_START, NEAR_MIN, NEAR_MAX)
    g["flash_scale"] = float(num(raw.get("flash_scale"), 1.0, 0.5, 3.0))
    return g


def _g(st: dict) -> dict:
    g = st.get("games")
    if not isinstance(g, dict) or "missed" not in g:
        g = st["games"] = sanitize(g)
    return g


def _trim(d: dict, cap: int, key) -> None:
    if len(d) > cap:
        for old in sorted(d, key=key)[:len(d) - cap]:
            d.pop(old, None)


# ---------------------------------------------------------------------------
# the hook: a scheduled answer went wrong (engine._miss)
# ---------------------------------------------------------------------------
def _tight(s) -> str:
    return engine._norm(str(s or "")).replace(" ", "")


def _family(pack_id: str) -> list[dict]:
    """The packs an item can be confused within: its own, and the rest of its language track."""
    track, _ = packs.track_of(pack_id)
    ids = [*track["stages"], *track["addons"]] if track else [pack_id]
    return [p for p in (packs.get(i) for i in ids) if p]


_FIELDS = ("l2", "l2_k", "l1", "rom", "term", "def", "answer")


def _match(st: dict, it: dict, given: str) -> str:
    """The id of another item the learner has met whose answer is what was given, or ""."""
    got = _tight(given)
    if not got:
        return ""
    cards = st["cards"]
    for p in _family(it["pack"]):
        for u in p["units"]:
            for o in u["items"]:
                if o["id"] != it["id"] and (cards.get(o["id"]) or {}).get("reps") and any(_tight(o.get(f)) == got for f in _FIELDS if o.get(f)):
                    return o["id"]
    return ""


def _pair(g: dict, a: str, b: str) -> None:
    row = g["confusions"].setdefault(a, {})
    row[b] = min(9, row.get(b, 0) + 1)
    _trim(row, CAP_PARTNERS, lambda k: row[k])
    _trim(g["confusions"], CAP_CONF, lambda k: sum(g["confusions"][k].values()))


def note_miss(st: dict, iid: str, given, now: float) -> None:
    """Remember a wrong scheduled answer for the games. Never raises: a review must not fail over a game log."""
    try:
        if (packs.item_index().get(iid) or {}).get("type") in NOT_PLAYED:
            return
        g = _g(st)
        shown = given if isinstance(given, str) else ""
        g["missed"][iid] = {"ts": float(now), "given": shown[:200], "won": 0.0}
        _trim(g["missed"], CAP_MISSED, lambda k: g["missed"][k]["ts"])
        it = packs.item_index().get(iid)
        other = _match(st, it, shown) if it else ""
        if other:
            _pair(g, iid, other)
    except Exception:           # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# pools
# ---------------------------------------------------------------------------
def _eligible(st: dict, card: dict | None, now: float) -> bool:
    """Met, and not waiting for today's review: an item due today may be played only once it has been reviewed today."""
    if not card or not card.get("reps"):
        return False
    return not (card["due"] <= engine.end_of_day(st, now) and engine.days_since(st, card["last"], now) > 0)


def _held(iid: str, day: str) -> bool:
    return int(hashlib.sha1(f"{iid}:{day}".encode()).hexdigest()[:8], 16) % HOLD_BACK == 0


def _group(pack: dict) -> tuple[str, str]:
    track, _ = packs.track_of(pack["id"])
    if track:
        return track["id"], str(track.get("language") or track["id"])
    return pack["id"], str(pack.get("title", pack["id"])).split(" — ")[0]


def _term_forms(it: dict) -> list[str]:
    """Accepted spellings of a concept's term: "Mobile device management (MDM)" is also either half."""
    term = str(it.get("term", ""))
    forms = [term]
    m = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", term)
    if m and m.group(1).strip():
        forms += [m.group(1).strip(), m.group(2).strip()]
    return [f for f in dict.fromkeys(forms) if f]


def _term_typed(it: dict) -> bool:
    """A concept can be asked typed when its term is short and its definition does not give it away."""
    term, text = str(it.get("term", "")), f" {engine._norm(it.get('def', ''))} "
    return 0 < len(term) <= 32 and not any(len(f) >= 3 and f" {engine._norm(f)} " in text for f in _term_forms(it))


def _recall_mode(it: dict, rng: random.Random) -> str:
    """The form an item is asked in when the answer has to be produced: typed wherever the item allows."""
    t = it["type"]
    if t in ("vocab", "phrase", "cloze", "glyph", "dialogue"):
        return engine._typed_mode(it, rng)
    if t == "pin":
        return "type_l2"
    if t == "concept":
        return "term_type" if _term_typed(it) else rng.choice(("choose_term", "choose_def"))
    return t                    # mcq, multi, order: the question itself, freshly shuffled


_NEAR_FIELD = {"choose_l1": "l1", "choose_l2": "l2", "glyph_choose": "rom", "glyph_pick": "l2", "cloze_choose": "answer",
               "choose_term": "term", "choose_def": "def"}
_NEAR_MODES = {"vocab": ("choose_l2", "choose_l1"), "phrase": ("choose_l2", "choose_l1"), "glyph": ("glyph_choose", "glyph_pick"),
               "cloze": ("cloze_choose",), "concept": ("choose_term", "choose_def")}


def _sentences(it: dict) -> list[dict]:
    """The sentences an item carries for Flash and type: {text, kana, rom, l1, how, accept | line}."""
    out = []
    t = it["type"]
    if t == "phrase":
        out.append({"text": it.get("l2_k") or it["l2"], "kana": it["l2"] if it.get("l2_k") else "", "rom": it.get("rom", ""),
                    "l1": it.get("l1", ""), "how": "item"})
    if it.get("ex") and t in ("vocab", "phrase", "cloze", "glyph", "pin"):
        out.append({"text": it.get("ex_k") or it["ex"], "kana": it["ex"] if it.get("ex_k") else "", "rom": it.get("ex_rom", ""),
                    "l1": it.get("ex_l1", ""), "how": "typed",
                    "accept": [it["ex"], *([it["ex_k"]] if it.get("ex_k") else []), *([it["ex_rom"]] if it.get("ex_rom") else [])]})
    if t == "cloze" and not engine.is_script(it["text"]):
        full = engine.fill_cloze(it)
        out.append({"text": full, "kana": "", "rom": "", "l1": it.get("l1", ""), "how": "typed", "accept": [full]})
    if t == "dialogue":
        for i in engine.my_lines(it):
            ln = it["lines"][i]
            out.append({"text": ln.get("l2_k") or ln["l2"], "kana": ln["l2"] if ln.get("l2_k") else "", "rom": ln.get("rom", ""),
                        "l1": ln.get("l1", ""), "how": "line", "line": i})
    keep = []
    for s in out:
        body = s["kana"] or s["text"]
        script = engine.is_script(body)
        if script and not (s["rom"] or s["how"] != "typed"):
            continue
        n = len(_tight(body))
        if (3 <= n <= 22) if script else (len(body.split()) >= 2 and len(body) <= 64):
            keep.append(s)
    return keep


def _pools(st: dict, now: float) -> dict:
    """Everything the games can draw on right now. Reads the state; changes nothing."""
    g = _g(st)
    index = packs.item_index()
    cards = st["cards"]
    today = engine.day_of(st, now)
    enrolled = set(engine._enrolled(st))                          # the courses being studied (a My words course too, once chosen)
    aside = engine._aside(st)                                     # cards set aside: in no pool, and no one's wrong option
    missed = []                                                   # today's misses, oldest first
    for iid, m in sorted(g["missed"].items(), key=lambda kv: kv[1]["ts"]):
        it = index.get(iid)
        if (it and it["pack"] in enrolled and it["type"] not in NOT_PLAYED and iid not in aside and engine.day_of(st, m["ts"]) == today
                and (cards.get(iid) or {}).get("reps")):
            missed.append({"it": it, "won": bool(m.get("won"))})
    partners: dict[str, dict[str, int]] = {}                      # the confusion list, read both ways
    for a, row in g["confusions"].items():
        for b, n in row.items():
            if a in index and b in index and a not in aside and b not in aside:
                partners.setdefault(a, {})[b] = max(n, partners.get(a, {}).get(b, 0))
                partners.setdefault(b, {}).setdefault(a, n)
    missed_ids = {m["it"]["id"] for m in missed}
    weak, tangled, secure, sentences, held = [], [], [], [], []
    on_the_way = 0
    for iid, card in cards.items():
        it = index.get(iid)
        if not it or it["pack"] not in enrolled or it["type"] in NOT_PLAYED or iid in aside or not _eligible(st, card, now):
            continue
        s, lapses, reps = float(card.get("s", 0.0)), int(card.get("lapses", 0)), int(card.get("reps", 0))
        out = _held(iid, today)
        near_ok = it["type"] in _NEAR_MODES
        if near_ok and iid not in missed_ids:
            if lapses >= 1 or iid in g["weak"]:
                (held if out else weak).append((lapses / max(1, reps) + (0.5 if iid in g["weak"] else 0.0), it))
            elif iid in partners:
                (held if out else tangled).append((sum(partners[iid].values()), it))
        typed = it["type"] in ("vocab", "glyph", "cloze", "pin") or (it["type"] == "phrase" and len(it["l2"]) <= 40) \
            or (it["type"] == "concept" and _term_typed(it))
        if typed:
            if s >= QUICK_MIN_S:
                (held if out else secure).append((s, it))
            elif s >= QUICK_MIN_S / 3:
                on_the_way += 1
        if s >= FLASH_MIN_S and (packs.get(it["pack"]) or {}).get("kind") == "language":
            ss = _sentences(it)
            if ss:
                (held if out else sentences).append((it, ss))
    weak.sort(key=lambda r: -r[0])
    tangled.sort(key=lambda r: -r[0])
    return {"missed": missed, "missed_near": [m["it"] for m in missed if m["it"]["type"] in _NEAR_MODES and _eligible(st, cards.get(m["it"]["id"]), now)],
            "weak": [it for _, it in weak], "tangled": [it for _, it in tangled], "secure": secure, "sentences": sentences,
            "partners": partners, "held": sorted({(x[0] if isinstance(x[0], dict) else x[1])["id"] for x in held}),
            "on_the_way": on_the_way, "today": today}


def _only(items: list, course: str, key=lambda x: x) -> list:
    """Keep the items of one course group (a language track or a single course); "" keeps all."""
    if not course:
        return items
    return [x for x in items if _group(packs.get(key(x)["pack"]))[0] == course]


def _groups(items: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for it in items:
        gid, name = _group(packs.get(it["pack"]))
        seen.setdefault(gid, {"id": gid, "name": name, "n": 0})["n"] += 1
    return sorted(seen.values(), key=lambda r: r["name"])


# ---------------------------------------------------------------------------
# the Play page
# ---------------------------------------------------------------------------
def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _best_line(g: dict, key: str) -> str:
    b = g["best"].get(key)
    if not b:
        return ""
    if key.endswith(":timed"):
        return f"{b['right']} of {b['total']} in {_clock(b['ms'])}"
    return f"{b['right']} of {b['total']}"


def _clock(ms: int) -> str:
    s = ms / 1000
    return f"{int(s // 60)}:{s % 60:04.1f}" if s >= 60 else f"{s:.1f} s"


def menu(now: float | None = None) -> dict:
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        g = _g(st)
        p = _pools(st, now)
        left = sum(1 for m in p["missed"] if not m["won"])
        won = len(p["missed"]) - left
        near_items = [*p["missed_near"], *p["weak"], *p["tangled"]]
        aside = engine._aside(st)                 # (a mix-up with a card set aside is kept on record, and not counted or played)
        mixups = sum(1 for a, row in g["confusions"].items() if a not in aside for b in row if b not in aside)
        secure = [it for _, it in p["secure"]]
        flash = [it for it, _ in p["sentences"]]
        games = [
            {"id": "rematch", "name": NAMES["rematch"], "timed": False,
             "line": "Answer today's misses once more, typed from memory where the item allows. No clock.",
             "draws": (f"{_plural(len(p['missed']), 'miss', 'misses')} today, {f'{won} already recovered' if won else 'none recovered yet'}." if left
                       else f"All {_plural(len(p['missed']), 'miss', 'misses')} from today recovered. You can play them again." if p["missed"] else ""),
             "available": bool(p["missed"]),
             "reason": "" if p["missed"] else "No misses today. Rematch fills up when a review goes wrong."},
            {"id": "near", "name": NAMES["near"], "timed": False,
             "line": "Pick the right answer out from the ones you have given in its place. No clock.",
             "draws": (f"{_plural(len(near_items), 'item')}: {len(p['missed_near'])} missed today, {len(p['weak'])} that keep slipping, "
                       f"{len(p['tangled'])} with a recorded mix-up. {_plural(mixups, 'mix-up')} on record; {g['near_n']} options a question."
                       if near_items else ""),
             "available": bool(near_items), "courses": _groups(near_items),
             "reason": "" if near_items else "Nothing to untangle yet. This draws on items you have missed after learning them, "
                                             "and on wrong answers that turned out to be another item."},
            {"id": "runs", "name": "Subnet and port runs", "timed": True,
             "line": "Fresh subnetting or port questions, typed, against your own best time. The clock can be switched off.",
             "draws": "Questions are generated, so there is always a run. Ports you have mixed up come round more often.",
             "available": True, "reason": "",
             "kinds": [{"id": k, "name": NAMES[k], "n": SIZE[k], "best": _best_line(g, f"{k}:timed"),
                        "best_untimed": _best_line(g, f"{k}:untimed")} for k in ("subnet", "ports")]},
            {"id": "quick", "name": NAMES["quick"], "timed": True,
             "line": "A time trial on items you know well: type each answer and beat your own time. The clock can be switched off.",
             "draws": f"{_plural(len(secure), 'secure item')} (memory strength of {int(QUICK_MIN_S)} days or more). Speed practice only." if secure else "",
             "available": len(secure) >= QUICK_MIN_ITEMS, "courses": _groups(secure),
             "best": _best_line(g, "quick:timed"), "best_untimed": _best_line(g, "quick:untimed"),
             "reason": "" if len(secure) >= QUICK_MIN_ITEMS else
                       (f"Only {_plural(len(secure), 'secure item')} so far; a round needs {QUICK_MIN_ITEMS}. " if secure else "No secure items yet. ")
                       + f"An item joins when its memory strength reaches {int(QUICK_MIN_S)} days"
                       + (f"; {on} more on the way." if (on := p["on_the_way"]) else ".")},
            {"id": "flash", "name": NAMES["flash"], "timed": False,
             "line": "A sentence you know is shown, then hidden: type it from memory. How long it shows adapts to you.",
             "draws": f"{_plural(len(flash), 'item')} with a sentence you have held for a week or more." if flash else "",
             "available": bool(flash), "courses": _groups(flash), "best": _best_line(g, "flash:untimed"),
             "reason": "" if flash else "No sentences yet. This draws on phrases and example sentences of language items you have "
                                        f"held for {int(FLASH_MIN_S)} days or more."},
        ]
        return {"ok": True, "games": games, "held_back": len(p["held"])}


# ---------------------------------------------------------------------------
# questions
# ---------------------------------------------------------------------------
_L2_PROMPT = {"choose_l1", "glyph_choose", "glyph_type", "cloze_choose", "cloze_type"}
_L2_CHOICES = {"choose_l2", "glyph_pick", "cloze_choose"}


def _item_q(it: dict, mode: str, seed: int, met: set[str]) -> dict:
    """One question about an item: the engine's exercise in the shape the game page renders."""
    pack = packs.get(it["pack"])
    lang = str(pack.get("lang", ""))
    if mode == "term_type":
        pub = {"kind": "type", "ask": "Type the term this describes", "prompt": it["def"], "long": True, "lang": ""}
    else:
        ex = engine.build_exercise(it, mode, pack, seed, met)
        kind = "multi" if mode == "multi" else "order" if mode == "order" else "choose" if ex.get("choices") else "type"
        pub = {"kind": kind, "ask": ex.get("ask", ""), "prompt": ex.get("prompt", ""), "sub": ex.get("sub", ""), "lang": lang if kind == "type" else ""}
        if mode in _L2_PROMPT:
            pub["plang"] = lang
        if ex.get("choices"):
            pub["choices"] = list(ex["choices"])
            if mode in _L2_CHOICES:
                pub["clang"] = lang
        for k in ("rom", "prompt_k", "big", "pick", "steps", "choices_k", "sub_kana"):
            if ex.get(k):
                pub[k] = ex[k]
        if len(str(pub["prompt"])) > 70:
            pub["long"] = True
    pub["course"] = _group(pack)[1]
    return {"item": it["id"], "mode": mode, "pub": pub}


def _near_q(it: dict, partners: dict, n_opts: int, rng: random.Random, seed: int, met: set[str]) -> dict:
    """A choice whose wrong options are, first, what this learner has answered in the item's place."""
    index = packs.item_index()
    pack = packs.get(it["pack"])
    mode = rng.choice(_NEAR_MODES[it["type"]])
    field = _NEAR_FIELD[mode]
    q = _item_q(it, mode, seed, met)
    shown = (lambda v: engine._cloze_case(it, v)) if mode == "cloze_choose" else (lambda v: v)
    truth = shown(it[field])
    bad = {engine._norm(a) for a in engine._accepted(it)} if it["type"] in ("vocab", "phrase", "glyph", "cloze") else set()
    bad |= {engine._norm(truth), engine._norm(it[field])}
    wrong: list[str] = []
    from_log = 0
    for pid in sorted(partners.get(it["id"], {}), key=lambda k: -partners[it["id"]][k]):
        o = index.get(pid)
        v = shown(str(o.get(field, ""))) if o else ""
        if v and engine._norm(v) not in bad and v not in wrong and (o["type"] == "glyph") == (it["type"] == "glyph"):
            wrong.append(v)
            from_log += 1
        if len(wrong) >= n_opts - 1:
            break
    for v in engine._distractors(it, pack, field, rng, n=n_opts - 1, met=met):
        v = shown(v)
        if len(wrong) >= n_opts - 1:
            break
        if v not in wrong and engine._norm(v) not in bad:
            wrong.append(v)
    choices = [*wrong, truth]
    rng.shuffle(choices)
    q["pub"]["choices"] = choices
    q["pub"]["kind"] = "choose"
    q["pub"].pop("choices_k", None)
    q["logged"] = from_log
    q["field"] = field
    return q


def _find_by(it: dict, field: str, value: str) -> dict | None:
    """The item (of the same family) an option was taken from."""
    want = engine._norm(value)
    for p in _family(it["pack"]):
        for u in p["units"]:
            for o in u["items"]:
                if o["id"] != it["id"] and o.get(field) and engine._norm(o[field]) == want:
                    return o
    return None


def _side(o: dict) -> dict:
    """An item as one half of a side-by-side comparison."""
    if o["type"] == "concept":
        return {"head": o["term"], "body": o["def"]}
    if o["type"] == "cloze":
        return {"head": o["answer"], "body": engine.fill_cloze(o), "note": o.get("l1", "")}
    return {"head": o.get("l2_k") or o.get("l2", ""), "rom": o.get("rom", ""), "body": o.get("l1", ""), "note": o.get("note", "")}


# generated questions -------------------------------------------------------
def _port_forms(name: str) -> tuple[list[str], list[str]]:
    """(exact, loose) spellings of a service name: "SSH / SFTP" is either; "FTP" alone is close to "FTP control"."""
    base = re.sub(r"\s*\(.*?\)", "", name).strip()
    exact = [name, base, *[p.strip() for p in base.split("/")], base.replace(" / ", "/")]
    extra = {"Microsoft SQL Server": ["mssql", "ms sql", "sql server", "ms sql server"], "SIP over TLS": ["sips", "sip tls"],
             "SMTP submission (STARTTLS)": ["submission", "smtp starttls"], "SNMP traps": ["snmp trap"], "FTP data": ["ftp-data"],
             "RADIUS authentication": ["radius auth"], "RADIUS accounting": ["radius acct"]}
    exact += extra.get(name, [])
    first = base.split()[0]
    loose = [first] if first.lower() != "microsoft" and first not in exact else []
    return list(dict.fromkeys(exact)), loose


def _port_q(r: random.Random, weights: dict[str, int]) -> dict:
    name, port, proto = r.choices(drills.PORTS, weights=[1 + 1.5 * min(3, weights.get(str(p), 0)) for _, p, _ in drills.PORTS])[0]
    kind = r.choice(("port", "port", "service", "service", "proto"))
    if kind == "port":
        return {"q": f"Which port does {name} use?", "a": [str(port)], "why": f"{name}: port {port} ({proto}).", "port": port, "digits": True,
                "ask": "Type the port number"}
    if kind == "service":
        exact, loose = _port_forms(name)
        return {"q": f"What runs on port {port}? Type the service.", "a": exact, "loose": loose, "show": name,
                "why": f"Port {port} ({proto}) is {name}.", "port": port, "ask": "Type the service"}
    both = proto == "TCP and UDP"
    return {"q": f"Does {name} (port {port}) use TCP, UDP or both?",
            "a": ["both", "tcp and udp", "udp and tcp", "tcp/udp", "tcp udp", "tcp & udp"] if both
            else [proto.lower(), *(["both", "tcp and udp", "udp and tcp", "tcp/udp", "tcp udp", "tcp & udp"] if port in drills.BOTH_TOO else [])],
            "show": "Both (TCP and UDP)" if both else proto, "why": f"{name}: port {port} ({proto}).", "port": port,
            "ask": "Type TCP, UDP or both"}


def _run_questions(kind: str, r: random.Random, g: dict) -> list[dict]:
    qs, seen = [], set()
    for _ in range(SIZE[kind] * 40):
        if len(qs) >= SIZE[kind]:
            break
        q = drills._subnet_q(r) if kind == "subnet" else _port_q(r, g["ports"])
        if q["q"] in seen or "(yes or no)" in q["q"]:        # a yes/no is a coin toss: the answer has to be worked out
            continue
        seen.add(q["q"])
        qs.append(q)
    if kind == "subnet":                                       # an easier first three: masks on an octet boundary or beyond /24
        def easy(q):
            m = re.search(r"/(\d+)", q["q"])
            return bool(m) and int(m.group(1)) >= 24
        head = [q for q in qs if easy(q)][:3]
        qs = head + [q for q in qs if not any(q is h for h in head)]
    return [{"gen": q, "mode": kind, "item": "",
             "pub": {"kind": "type", "ask": q.get("ask", "Type the answer"), "prompt": q["q"], "long": len(q["q"]) > 60, "lang": "", "digits": bool(q.get("digits"))}}
            for q in qs]


# ---------------------------------------------------------------------------
# a round
# ---------------------------------------------------------------------------
def _show_ms(body: str, scale: float, look: str) -> int:
    """How long a sentence stays up: longer for a longer sentence, far longer per character in a script."""
    if look == "hold":
        return 0
    n = len(_tight(body))
    base = 1200 + (700 if engine.is_script(body) else 220) * n
    return int(max(2000, min(30000, base * scale * (2 if look == "long" else 1))))


def start(game: str, opts: dict | None = None, now: float | None = None, seed: int | None = None) -> dict:
    """Open a round. Reads the cards, changes none of them."""
    now = now or time.time()
    opts = opts if isinstance(opts, dict) else {}
    if game not in SIZE:
        return {"ok": False, "error": "unknown game"}
    course = opts.get("course") if isinstance(opts.get("course"), str) else ""
    timed = game in TIMED and opts.get("timed") is not False
    look = opts.get("look") if opts.get("look") in LOOKS else "auto"
    with state.LOCK:
        st = state.get()
        g = _g(st)
        rng = random.Random(seed if seed is not None else f"{engine.day_of(st, now)}:{len(g['plays'])}:{len(g['rounds'])}:{game}")
        qseed = rng.randrange(1 << 30)
        qs: list[dict] = []
        extra: dict = {}
        if game in ("subnet", "ports"):
            qs = _run_questions(game, rng, g)
        else:
            p = _pools(st, now)
            met = engine._met(st)
            if p["held"]:
                g["held"][p["today"]] = p["held"][:300]
                _trim(g["held"], CAP_HELD_DAYS, lambda k: k)
            if game == "rematch":
                todo = [m["it"] for m in p["missed"] if not m["won"]] or [m["it"] for m in p["missed"]]
                if not todo:
                    return {"ok": False, "error": "No misses today."}
                qs = [_item_q(it, _recall_mode(it, rng), qseed, met) for it in todo[:SIZE[game]]]
                extra["waiting"] = max(0, len(todo) - SIZE[game])
            elif game == "near":
                pool = _only([*p["missed_near"], *p["weak"], *p["tangled"]], course)[:SIZE[game]]
                if not pool:
                    return {"ok": False, "error": "Nothing to untangle yet."}
                qs = [_near_q(it, p["partners"], g["near_n"], rng, qseed, met) for it in pool]
                qs = [q for q in qs if len(q["pub"]["choices"]) >= 2]
                rng.shuffle(qs)
                extra["options"] = g["near_n"]
            elif game == "quick":
                pool = _only(p["secure"], course, key=lambda r: r[1])
                if len(pool) < QUICK_MIN_ITEMS:
                    return {"ok": False, "error": "Not enough secure items yet."}
                draw = rng.sample(pool, min(SIZE[game], len(pool)))
                head = sorted(draw, key=lambda r: -r[0])[:3]                      # the three best known first
                rest = [r for r in draw if not any(r is h for h in head)]
                qs = [_item_q(it, _recall_mode(it, rng), qseed, met) for _, it in [*head, *rest]]
            else:
                pool = _only(p["sentences"], course, key=lambda r: r[0])
                if not pool:
                    return {"ok": False, "error": "No sentences to play yet."}
                draw = [(it, rng.choice(ss)) for it, ss in rng.sample(pool, min(SIZE[game], len(pool)))]
                draw.sort(key=lambda r: len(r[1]["text"]))                         # shortest first
                for it, s in draw:
                    pack = packs.get(it["pack"])
                    lang = str(pack.get("lang", ""))
                    qs.append({"item": it["id"], "mode": "flash", "sent": s,
                               "pub": {"kind": "flash", "ask": "Read it, then type it from memory" + engine._script_hint(pack, s["kana"] or s["text"]),
                                       "text": s["text"], "kana": s["kana"], "rom": s["rom"], "l1": s["l1"], "lang": lang,
                                       "show_ms": _show_ms(s["kana"] or s["text"], g["flash_scale"], look), "course": _group(pack)[1]}})
                extra["look"] = look
        if not qs:
            return {"ok": False, "error": "Nothing to play right now."}
        rid = uuid.uuid4().hex[:12]
        for old in list(_open)[:-8]:
            _open.pop(old, None)
        _open[rid] = {"game": game, "qs": qs, "done": {}, "ms": {}, "timed": timed, "look": look, "first": len(qs),
                      "won": set(), "untangled": 0, "clean": 0, "missed": []}
        state.save()
        return {"ok": True, "round": rid, "game": game, "name": NAMES[game], "timed": timed, "miss_adds_ms": MISS_ADDS_MS.get(game, 0) if timed else 0,
                "questions": [{"n": i, **q["pub"]} for i, q in enumerate(qs)], **extra}


def _grade(q: dict, given) -> dict:
    """{correct, flag, expected} for one answer, by the engine's own checkers."""
    index = packs.item_index()
    if "gen" in q:
        gen = q["gen"]
        text = given if isinstance(given, str) else ""
        ok, flag = drills.grade({**gen, "grade": "digits"} if gen.get("digits") else gen, text)
        if not ok and drills._norm(text) in {drills._norm(a) for a in gen.get("loose", [])}:
            ok, flag = True, "close"
        return {"correct": ok, "flag": flag, "expected": gen.get("show") or gen["a"][0]}
    it = index.get(q["item"])
    if not it:
        return {"correct": False, "flag": None, "expected": "", "error": "This item is no longer in the course."}
    if q["mode"] == "term_type":
        return engine.check_typed(given if isinstance(given, str) else "", _term_forms(it))
    if q["mode"] == "flash":
        s = q["sent"]
        text = given if isinstance(given, str) else ""
        if s["how"] == "item":
            res = engine.check(it, "type_l2", text)
        elif s["how"] == "line":
            res = engine.check_line(it, s["line"], text)
        else:
            res = engine.check_typed(text, s["accept"])
        return {**res, "expected": s["text"]}
    return engine.check(it, q["mode"], given)


def _prompt_of(q: dict) -> str:
    pub = q["pub"]
    return str(pub.get("text") or pub.get("prompt") or "")[:160]


def _better(new: dict, old: dict | None, timed: bool) -> bool:
    if not old:
        return True
    a, b = new["right"] / new["total"], old["right"] / old["total"]
    if abs(a - b) > 1e-9:
        return a > b
    if timed:
        return new["ms"] / new["total"] < old["ms"] / old["total"]
    return new["total"] > old["total"]


def _finish(g: dict, rd: dict, now: float) -> dict:
    game, total = rd["game"], len(rd["qs"])
    right = sum(1 for v in rd["done"].values() if v)
    ms = sum(rd["ms"].values())
    penalty = MISS_ADDS_MS.get(game, 0) * (total - right) if rd["timed"] else 0
    out = {"game": game, "name": NAMES[game], "right": right, "total": total, "timed": rd["timed"], "missed": rd["missed"][:12]}
    if game == "rematch":
        out.update(total=rd["first"], right=len(rd["won"]), headline=f"Recovered {len(rd['won'])} of {rd['first']}")
        g["rounds"].append({"g": game, "ts": now, "n": rd["first"], "right": len(rd["won"]), "ms": 0, "timed": False})
    else:
        if game == "near":
            out.update(headline=f"{right} of {total} right", untangled=rd["untangled"])
            rate = right / total
            if total >= 5:                                   # hold about 75 to 80%: more options when it is easy, fewer when it is not
                g["near_n"] = max(NEAR_MIN, min(NEAR_MAX, g["near_n"] + (1 if rate >= 0.9 else -1 if rate < 0.65 else 0)))
            out["options_next"] = g["near_n"]
        elif game == "flash":
            out.update(headline=f"{rd['clean']} of {total} clean on the first look", clean=rd["clean"])
        else:
            out["headline"] = f"{right} of {total} right"
        key = f"{game}:{'timed' if rd['timed'] else 'untimed'}"
        score = {"right": rd["clean"] if game == "flash" else right, "total": total, "ms": ms + penalty, "ts": now}
        old = g["best"].get(key)
        if game != "near":
            out["best_before"] = _best_line(g, key)
            if total >= min(SIZE[game], 4) and _better(score, old, rd["timed"]):
                g["best"][key] = score
                out["new_best"] = bool(old)
                out["first_best"] = not old
            out["best"] = _best_line(g, key)
        if rd["timed"]:
            past = [r["ms"] / r["n"] for r in g["rounds"] if r["g"] == game and r["timed"] and r["n"]][-20:]
            out.update(ms=ms + penalty, time=_clock(ms + penalty), penalty_ms=penalty, per_q=round((ms + penalty) / total / 1000, 1),
                       median_per_q=round(statistics.median(past) / 1000, 1) if past else None)
        g["rounds"].append({"g": game, "ts": now, "n": total, "right": right, "ms": ms + penalty if rd["timed"] else 0, "timed": rd["timed"]})
    del g["rounds"][:-CAP_ROUNDS]
    return out


def answer(rid: str, n: int, given, ms: int = 0, looks: int = 1, now: float | None = None) -> dict:
    """Grade one answer of a round. Writes the game log; never a card, a day or a session."""
    now = now or time.time()
    with state.LOCK:
        rd = _open.get(rid)
        if not rd or not isinstance(n, int) or not 0 <= n < len(rd["qs"]):
            return {"ok": False, "error": "This round has expired. Start a new one."}
        st = state.get()
        g = _g(st)
        q = rd["qs"][n]
        game = rd["game"]
        res = _grade(q, given)
        if res.get("error"):
            return {"ok": False, "error": res["error"]}
        ok = bool(res["correct"])
        it = packs.item_index().get(q["item"]) if q["item"] else None
        out = {"ok": True, "correct": ok, "flag": res.get("flag"), "expected": res.get("expected", ""), "explain": {}, "added": []}
        if "gen" in q:
            out["explain"] = {"why": q["gen"]["why"]}
        elif it:
            out["explain"] = engine._explain(it)
            if q["mode"] == "flash":
                s = q["sent"]
                out["explain"] = {"l1": s["l1"], "rom": s["rom"], "kana": s["kana"]}
            elif q["mode"].startswith("line:"):
                out["line"] = engine.line_view(it["lines"][int(q["mode"].split(":", 1)[1])])
            if "expected_list" in res:
                out["expected_list"] = res["expected_list"]
            if res.get("expected_k"):
                out["expected_k"] = res["expected_k"]
        if n in rd["done"]:                                   # only the first answer to a question counts
            return {**out, "counted": False, "finished": len(rd["done"]) == len(rd["qs"])}
        rd["done"][n] = ok
        took = max(0, min(600_000, int(ms) if isinstance(ms, (int, float)) and not isinstance(ms, bool) else 0))
        rd["ms"][n] = took if rd["timed"] else 0
        if not ok:
            rd["missed"].append({"prompt": _prompt_of(q), "expected": str(out["expected"])[:200]})
        if game == "rematch":
            if ok:
                rd["won"].add(q["item"])
                if q["item"] in g["missed"]:
                    g["missed"][q["item"]]["won"] = float(now)
            elif not q.get("again"):                          # a miss comes back once, at the end of the round
                again = {**q, "again": True, "pub": {**q["pub"], "again": True}}
                rd["qs"].append(again)
                out["added"] = [{"n": len(rd["qs"]) - 1, **again["pub"]}]
            else:
                g["weak"][q["item"]] = float(now)
        elif game == "near" and it:
            partners = g["confusions"].get(q["item"], {})
            if ok:
                if q.get("logged"):
                    rd["untangled"] += 1
                    for pid in [k for k in partners]:         # told apart once: the pair fades
                        partners[pid] -= 1
                        if partners[pid] <= 0:
                            partners.pop(pid)
                    if not partners:
                        g["confusions"].pop(q["item"], None)
            else:
                other = _find_by(it, q["field"], given) if isinstance(given, str) and given else None
                if other:
                    _pair(g, q["item"], other["id"])
                    out["versus"] = {"yours": _side(other), "right": _side(it)}
                g["weak"][q["item"]] = float(now)
        elif game == "quick" and not ok and not rd["timed"] and q["item"]:
            g["weak"][q["item"]] = float(now)                 # a clear miss with no clock; a miss under the clock is noise
        elif game == "flash":
            first_look = not isinstance(looks, int) or isinstance(looks, bool) or looks <= 1
            clean = ok and first_look
            rd["clean"] += 1 if clean else 0
            out["clean"] = clean
            if rd["look"] == "auto":
                g["flash_scale"] = max(0.5, min(3.0, g["flash_scale"] * (0.93 if clean else 1.12)))
        elif game == "ports":
            key = str(q["gen"]["port"])
            if ok:
                if g["ports"].get(key, 0) <= 1:
                    g["ports"].pop(key, None)
                else:
                    g["ports"][key] -= 1
            else:
                g["ports"][key] = min(9, g["ports"].get(key, 0) + 1)
        _trim(g["weak"], CAP_WEAK, lambda k: g["weak"][k])
        g["plays"].append([round(now, 1), game, q["item"], q["mode"][:24], 1 if ok else 0, took])
        del g["plays"][:-CAP_PLAYS]
        finished = len(rd["done"]) == len(rd["qs"])
        out.update(counted=True, finished=finished, answered=len(rd["done"]), total=len(rd["qs"]))
        if finished:
            out["summary"] = _finish(g, rd, now)
            _open.pop(rid, None)
        state.save()
        return out


# ---------------------------------------------------------------------------
# routes: the page and its script (pages), the API (api; app.py adds the token guard)
# ---------------------------------------------------------------------------
_STATIC = Path(__file__).parent / "static"
pages = APIRouter()
api = APIRouter()


@pages.get("/play")
def play_page():
    # The same one page as every other route, with the app's name filled in (engine.APP_NAME).
    html = (_STATIC / "index.html").read_text(encoding="utf-8").replace("{{APP}}", engine.APP_NAME)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@pages.get("/games.js")
def games_js():
    return FileResponse(_STATIC / "games.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


class StartIn(BaseModel):
    game: str = ""
    opts: dict = {}


class AnswerIn(BaseModel):
    round: str = ""
    n: int = 0
    answer: str | list[str] = ""
    ms: int = 0
    looks: int = 1


@api.get("/api/games")
def games_menu():
    return menu()


@api.post("/api/games/start")
def games_start(body: StartIn):
    return start(body.game, body.opts)


@api.post("/api/games/answer")
def games_answer(body: AnswerIn):
    a = body.answer
    a = [str(x)[:400] for x in a[:12]] if isinstance(a, list) else a[:400]
    return answer(body.round[:32], body.n, a, body.ms, body.looks)
