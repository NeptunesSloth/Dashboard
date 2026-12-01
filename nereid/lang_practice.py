"""Two practice kinds for the language courses, both off the schedule (the page's side: static/langpractice.js).

**Put it back** (reverse translation; Laufer and Girsai 2008: translation tasks beat both comparison groups for
vocabulary). A conversation the learner has studied is shown one line at a time in English, with its scene and
the lines before it in the language as they were seen, and the learner types the original. The typed line is
graded here with the app's own typed-line grading (``engine.check_typed`` on the forms ``check_line`` accepts:
accents and one slip forgiven and flagged; Chinese, Japanese and Korean in the script or the romanisation; a
Japanese line's kanji spelling), then the original is shown beside it, marked word by word (character by character
in Chinese and Japanese). A translation can be right and still differ from the original, so the verdict is "the
same as the original" or "different from the original", never "wrong", and after a different one the learner may
say "Mine means the same" (their own judgement: the app cannot check meaning).

* **Studied** (``_studied``): a talk dialogue whose card has been met (``reps``: it was read through and rehearsed
  the day it was introduced), not one only marked known by a placement test (``placed``); a listening
  conversation once understood (``ok`` >= 1: the rule ``listening.exercise`` uses for "understood"). Never one
  set aside, and never one due today and not yet reviewed (``games._eligible``, the games' own rule).
* **Asked**: every line of at least ``MIN_WORDS`` different words (Korean: two, ``MIN_WORDS_BY``), not counting interjections and the speakers'
  names (counted on the romanisation in Chinese and Japanese, whose script has no spaces).
* **Practice only**: no card is made or moved, no mistake logged, nothing counted toward the day or the streak.
  The one thing kept is ``state["putback"]``: conversation id -> {ts, n, same, mine} (when it was last put back
  in full, how many lines were asked, how many were the same as the original, how many the learner judged to mean
  the same), sanitised on load and capped at ``CAP``. Runs in flight live in memory (``_open``), with the answers.

**Review by ear** (offered as a convenience: no study of this exact form was found). Items the learner knows well
(FSRS stability of ``games.QUICK_MIN_S`` days or more: the games' "secure"; vocabulary, phrases, sentences with a
gap filled in and the words of the picture lessons, all with an English meaning; never due today and not yet
reviewed, never set aside) are given to the page ONCE as a list (``ear_run``); the page speaks the cue, waits about
as long as the answer takes to say, then speaks the answer, and asks the server for nothing more. Nothing is
graded, kept or scheduled: the "Had it" / "Not yet" keys build the list at the end of the run and are not sent.
"""
from __future__ import annotations

import difflib
import random
import re
import time
import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from . import engine, games, packs, state

CAP = 2000                    # conversations remembered in state["putback"] (the courses hold about 1,100)
MIN_WORDS = 3                 # a line of fewer different words (or names, or interjections) is not asked
MIN_WORDS_BY = {"ko": 2}      # ... but a Korean word carries its particles and endings: two make a sentence
OPEN_MAX = 16                 # runs in flight
OPEN_HOURS = 12               # a run left this long is let go
CONV = ("dialogue", "listening")

EAR_MIN_S = games.QUICK_MIN_S          # "known well": the games' secure items (memory strength in days)
EAR_MIN_ITEMS = games.QUICK_MIN_ITEMS  # fewer than this and there is no run
EAR_SIZES = (10, 20, 40)
EAR_TYPES = ("vocab", "phrase", "cloze", "pin")
EAR_L2_MAX, EAR_L1_MAX = 90, 120       # longer than this is not something to hold in mind by ear

# Interjections and fillers: not words to put back (compared lowercased, accents and tone marks taken off).
_INTERJ = {
    "es": {"ah", "oh", "eh", "ay", "uy", "oye", "mmm", "hm", "hmm", "bueno", "vale", "pues", "vaya", "anda", "bah", "ole", "ok", "okay"},
    "fr": {"ah", "oh", "eh", "euh", "ben", "bon", "hein", "ouf", "tiens", "bof", "bah", "ok", "voila", "allez", "zut", "aie", "oh la la"},
    "zh": {"en", "o", "a", "ai", "wei", "ya", "ei", "ha", "ng"},
    "ja": {"ee", "aa", "a", "eeto", "ano", "hee", "hai", "un", "iie", "e", "sou", "ne", "maa", "oo"},
    "ko": {"네", "예", "아", "응", "어", "음", "아니요", "아니", "그래", "와", "오", "ne", "ye", "a", "eung", "eo", "eum"},
}

_open: dict[str, dict] = {}


# ---------------------------------------------------------------------------
# the record: state["putback"]
# ---------------------------------------------------------------------------
def sanitize(raw) -> dict:
    """The record from an untrusted blob: an entry is kept when its id names a conversation of the course files
    and its numbers make sense; anything else is dropped entry by entry. The newest ``CAP`` are kept."""
    out: dict[str, dict] = {}
    if not isinstance(raw, dict) or not raw:
        return out
    known = packs.file_item_ids()
    index = packs.item_index()
    num, integer = state._num, state._int
    for iid, v in list(raw.items())[:CAP * 2]:
        if not isinstance(iid, str) or iid not in known or not isinstance(v, dict) or (index.get(iid) or {}).get("type") not in CONV:
            continue
        n = integer(v.get("n"), 0, 0, 40)
        if not n:
            continue
        same = integer(v.get("same"), 0, 0, n)
        out[iid] = {"ts": float(num(v.get("ts"), 0.0, 0.0, 1e11)), "n": n, "same": same, "mine": integer(v.get("mine"), 0, 0, n - same)}
    if len(out) > CAP:
        out = dict(sorted(out.items(), key=lambda kv: kv[1]["ts"])[-CAP:])
    return out


def _rec(st: dict) -> dict:
    r = st.get("putback")
    if not isinstance(r, dict):
        r = st["putback"] = {}
    return r


# ---------------------------------------------------------------------------
# which conversations, which lines
# ---------------------------------------------------------------------------
def _lang(pack: dict | None) -> str:
    return str((pack or {}).get("lang", "")).split("-")[0].lower()


def _studied(st: dict, it: dict, now: float) -> bool:
    """Studied, and free to practise now: see the module's docstring."""
    card = st["cards"].get(it["id"])
    if not card or not card.get("reps") or card.get("placed") or it["id"] in engine._aside(st):
        return False
    if it["type"] == "listening" and int(card.get("ok", 0)) < 1:
        return False
    return games._eligible(st, card, now)


def _plain(s: str) -> str:
    return engine._strip_accents(engine._norm(s))


def _words(ln: dict, lang: str) -> list[str]:
    """The words of a line, for counting: the romanisation where the script is written without spaces."""
    body = ln.get("rom") if lang in ("zh", "ja") and ln.get("rom") else ln.get("l2", "")
    if lang in ("zh", "ja") and engine.is_script(body):
        tight = engine._norm(body).replace(" ", "")
        return [tight[i:i + 2] for i in range(0, len(tight), 2)]      # no romanisation: about two characters a word
    return [w for w in _plain(body).replace("'", " ").split() if w]


def askable(it: dict, i: int, lang: str) -> bool:
    """Is line ``i`` of a conversation one to put back? It needs an English line and three different words that
    are not interjections and not a speaker's name."""
    ln = it["lines"][i]
    if not str(ln.get("l1", "")).strip() or not str(ln.get("l2", "")).strip():
        return False
    names = {w for x in it["lines"] for w in _plain(str(x.get("name", ""))).split()}
    skip = {_plain(w) for w in _INTERJ.get(lang, ())} | names       # compared as the words are (Hangul taken apart)
    return len({w for w in _words(ln, lang) if w not in skip}) >= MIN_WORDS_BY.get(lang, MIN_WORDS)


def _asked(it: dict, lang: str) -> list[int]:
    return [i for i in range(len(it["lines"])) if askable(it, i, lang)]


def _last(st: dict, iid: str, now: float) -> dict | None:
    r = _rec(st).get(iid)
    if not r:
        return None
    return {"days": engine.days_since(st, r["ts"], now), "n": r["n"], "same": r["same"], "mine": r["mine"]}


def _language_packs(st: dict) -> list[dict]:
    return [p for p in (packs.get(c) for c in engine._enrolled(st)) if p and p.get("kind") == "language"]


def offered(course: str = "", unit: str = "", now: float | None = None) -> dict:
    """The conversations that can be put back now, least recently put back first (never first of all). ``course``
    narrows to a track (``spanish``) or one pack; ``unit`` to one unit's conversations (its page)."""
    now = now or time.time()
    out = []
    with state.LOCK:
        st = state.get()
        for p in _language_packs(st):
            track, _ = packs.track_of(p["id"])
            tid = track["id"] if track else p["id"]
            if course and course not in (tid, p["id"]):
                continue
            lang = _lang(p)
            for u in p["units"]:
                if unit and u["id"] != unit:
                    continue
                for it in u["items"]:
                    if it["type"] not in CONV or not _studied(st, it, now):
                        continue
                    n = len(_asked(it, lang))
                    if n < 2:
                        continue
                    r = _rec(st).get(it["id"])
                    out.append({"id": it["id"], "title": it.get("title", ""), "kind": it["type"], "lang": lang,
                                "language": str((track or {}).get("language") or p.get("language") or ""), "track": tid,
                                "lines": n, "last": _last(st, it["id"], now), "_ts": r["ts"] if r else -1.0})
    out.sort(key=lambda x: x["_ts"])                 # (a stable sort: course order among the never put back)
    for x in out:
        x.pop("_ts")
    langs: dict[str, dict] = {}
    for x in out:
        langs.setdefault(x["track"], {"track": x["track"], "language": x["language"], "lang": x["lang"], "n": 0})["n"] += 1
    return {"ok": True, "items": out, "languages": list(langs.values())}


# ---------------------------------------------------------------------------
# a run: one conversation, its asked lines in order
# ---------------------------------------------------------------------------
def _who(it: dict, ln: dict) -> str:
    if it["type"] == "dialogue":
        return "You" if ln.get("who") == it.get("you") else "They"
    return str(ln.get("name") or ln.get("who") or "")


def _seen(it: dict, i: int) -> dict:
    """A line as it was seen: in the language (its kanji spelling, the kana, the romanisation) and who says it."""
    return {**engine.line_view(it["lines"][i]), "who": _who(it, it["lines"][i]), "i": i}


def _step(run: dict, it: dict) -> dict:
    k = run["at"]
    i = run["asked"][k]
    ln = it["lines"][i]
    return {"k": k, "i": i, "of": len(run["asked"]), "l1": ln["l1"], "who": _who(it, ln),
            "before": [_seen(it, j) for j in range(i)]}


def _prune(now: float) -> None:
    for rid in [r for r, v in _open.items() if now - v["ts"] > OPEN_HOURS * 3600]:
        _open.pop(rid, None)
    while len(_open) >= OPEN_MAX:
        _open.pop(min(_open, key=lambda r: _open[r]["ts"]), None)


def start(item_id: str, now: float | None = None) -> dict:
    now = now or time.time()
    it = packs.item_index().get(str(item_id))
    if not it or it["type"] not in CONV:
        return {"ok": False, "error": "unknown conversation"}
    pack = packs.get(it["pack"])
    lang = _lang(pack)
    with state.LOCK:
        st = state.get()
        if it["pack"] not in engine._enrolled(st) or not _studied(st, it, now):
            return {"ok": False, "error": "This conversation is not one you have studied and can practise now."}
        asked = _asked(it, lang)
        if len(asked) < 2:
            return {"ok": False, "error": "This conversation has too few lines to put back."}
        _prune(now)
        rid = uuid.uuid4().hex[:16]
        run = _open[rid] = {"item": it["id"], "asked": asked, "at": 0, "res": {}, "ts": now, "done": False}
        track, _ = packs.track_of(it["pack"])
        return {"ok": True, "run": rid, "item": it["id"], "title": it.get("title", ""), "scene": it.get("scene", ""),
                "lang": lang, "language": str((track or {}).get("language") or pack.get("language") or ""),
                "lines": len(it["lines"]), "last": _last(st, it["id"], now), "step": _step(run, it)}


def _forms(ln: dict) -> list[tuple[str, str]]:
    """Every form the line is accepted in, as (text, what it is): the line, its kanji spelling, the course's other
    ways to say it, its romanisation. The same list ``engine.check_line`` grades against, in the same order."""
    return [(ln["l2"], "line"), *([(ln["l2_k"], "line")] if ln.get("l2_k") else []),
            *[(a, "alt") for a in ln.get("alt", [])], *([(ln["rom"], "rom")] if ln.get("rom") else [])]


def _tokens(text: str, by_char: bool) -> list[tuple[str, str, str]]:
    """(shown, key, key without accents or tone marks) per word; per character for Chinese and Japanese script."""
    if by_char:
        out = []
        for ch in engine._norm(text):
            if ch.strip() and ch != "'":
                out.append((ch, ch, ch))
        return out
    out = []
    for w in str(text).split():
        key = engine._norm(w).replace(" ", "")
        if key:
            out.append((w, key, engine._strip_accents(key)))
    return out


def diff(given: str, ln: dict, lang: str) -> dict:
    """The typed line and the original, word by word, aligned (a word put in or left out shifts nothing): each word
    "same", "accent" (the same but for an accent or tone mark), "slip" (one letter off) or "diff" (not in the
    other). Compared with the form of the line it is closest to, in the same
    writing (script against script, romanisation against romanisation)."""
    typed_script = engine.is_script(given)
    forms = [(t, w) for t, w in _forms(ln) if engine.is_script(t) == typed_script] or [(ln["l2"], "line")]
    best = None
    keyed = given
    if lang == "zh" and not typed_script:                  # pinyin typed with tone numbers is compared with its marks
        marked = engine._tone_marks(given)
        keyed = marked if len(marked.split()) == len(given.split()) else given
    for text, what in forms:
        by_char = lang in ("zh", "ja") and engine.is_script(text)
        a, b = _tokens(keyed, by_char), _tokens(text, by_char)
        own = [w for w in given.split() if engine._norm(w).replace(" ", "")]
        if keyed is not given and not by_char and len(own) == len(a):      # shown as typed, compared with the marks
            a = [(w, k, p) for w, (_, k, p) in zip(own, a)]
        sm = difflib.SequenceMatcher(None, [x[2] for x in a], [x[2] for x in b], autojunk=False)
        match = sum(blk.size for blk in sm.get_matching_blocks())
        if best is None or match > best[0]:
            best = (match, a, b, sm, text, what, by_char)
    _, a, b, sm, text, what, by_char = best
    yours = [{"t": x[0], "k": "diff"} for x in a]
    orig = [{"t": x[0], "k": "diff"} for x in b]
    if len(a) != len(b) and a and "".join(x[2] for x in a) == "".join(x[2] for x in b):
        # the same letters, only spaced otherwise (Korean spacing, pinyin run together): not a different word
        whole = "same" if "".join(x[1] for x in a) == "".join(x[1] for x in b) else "accent"
        for x in yours + orig:
            x["k"] = whole
    else:
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for n in range(i2 - i1):
                    k = "same" if a[i1 + n][1] == b[j1 + n][1] else "accent"
                    yours[i1 + n]["k"] = orig[j1 + n]["k"] = k
            elif tag == "replace" and i2 - i1 == j2 - j1:
                for n in range(i2 - i1):          # one letter off, a slip the grading forgives (not in CJK), is near
                    if not engine.is_script(text) and lang not in ("zh", "ja", "ko") and min(len(a[i1 + n][2]), len(b[j1 + n][2])) >= 4 and engine._edit1(a[i1 + n][2], b[j1 + n][2]):
                        yours[i1 + n]["k"] = orig[j1 + n]["k"] = "slip"
    return {"yours": yours, "orig": orig, "vs": what, "text": text,
            "differ": sum(1 for x in orig if x["k"] != "same") + sum(1 for x in yours if x["k"] == "diff")}


def _summary(run: dict, it: dict) -> dict:
    res = run["res"].values()
    return {"n": len(run["asked"]), "same": sum(1 for r in res if r["same"]), "mine": sum(1 for r in res if r.get("mine"))}


def _keep(st: dict, run: dict, it: dict, now: float) -> None:
    rec = _rec(st)
    rec[it["id"]] = {"ts": float(now), **_summary(run, it)}
    if len(rec) > CAP:
        for old in sorted(rec, key=lambda k: rec[k]["ts"])[:len(rec) - CAP]:
            rec.pop(old, None)
    state.save()


def answer(rid: str, k: int, given, now: float | None = None) -> dict:
    """Grade one line put back. ``given`` "" is "Show the original": not the same, nothing typed to compare."""
    now = now or time.time()
    with state.LOCK:                  # one answer at a time: a line sent twice is graded once
        run = _open.get(str(rid))
        if not run:
            return {"ok": False, "error": "This run has expired (the app was restarted, or it was left too long). Start it again."}
        it = packs.item_index().get(run["item"])
        if not it or k != run["at"] or run["done"]:
            return {"ok": False, "error": "That line has already been answered."}
        given = given[:400] if isinstance(given, str) else ""
        lang = _lang(packs.get(it["pack"]))
        i = run["asked"][k]
        ln = it["lines"][i]
        accepted = [t for t, _ in _forms(ln)]
        res = engine.check_typed(given, accepted) if given.strip() else {"correct": False, "flag": None}
        out = {"ok": True, "k": k, "i": i, "same": bool(res["correct"]), "flag": res.get("flag") if res["correct"] else None,
               "skipped": not given.strip(), "original": _seen(it, i)}
        if given.strip():
            out["diff"] = diff(given, ln, lang)
        run["res"][k] = {"same": out["same"], "mine": False, "typed": bool(given.strip())}
        run["at"] += 1
        run["ts"] = now
        st = state.get()
        if run["at"] >= len(run["asked"]):
            run["done"] = True
            _keep(st, run, it, now)
            out["finished"] = {**_summary(run, it), "title": it.get("title", "")}
        else:
            out["next"] = _step(run, it)
    return out


def mine(rid: str, k: int, now: float | None = None) -> dict:
    """"Mine means the same": the learner's own judgement of a line that was different from the original. Only
    a line they typed (an empty answer means nothing); it changes only the count kept for the conversation."""
    now = now or time.time()
    run = _open.get(str(rid))
    if not run:
        return {"ok": False, "error": "This run has expired (the app was restarted, or it was left too long). Start it again."}
    r = run["res"].get(k)
    if not r:
        return {"ok": False, "error": "That line has not been answered in this run."}
    if r["same"] or not r["typed"]:
        return {"ok": False, "error": "Only a line you typed that differs from the original can be marked."}
    r["mine"] = True
    it = packs.item_index().get(run["item"])
    with state.LOCK:
        st = state.get()
        if run["done"] and it:
            _keep(st, run, it, _rec(st).get(it["id"], {}).get("ts", now))
    return {"ok": True, "k": k, **({"finished": {**_summary(run, it), "title": it.get("title", "")}} if run["done"] and it else {})}


# ---------------------------------------------------------------------------
# Review by ear: the list, given once
# ---------------------------------------------------------------------------
def spoken_meaning(l1: str, word: bool) -> str:
    """The English meaning as it is SPOKEN in a run by ear: the notes in brackets left out ("(informal)", "(a
    sign)", "(said by a male)") and only the first of the meanings ("nonsense / rubbish" -> "nonsense"; for a word,
    "a review, a rating; to rate" -> "a review"). Heard aloud, the rest is noise; the whole meaning is shown on the
    page and in the list at the end. A sentence keeps its commas: they are its grammar, not a list of senses."""
    text = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", "", str(l1 or ""))
    text = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", "", text)        # one level of brackets inside another
    for sep in ((" / ", ";", ", ") if word else (" / ", ";")):
        first = text.split(sep)[0].strip()
        if first:
            text = first
    text = re.sub(r"\s+", " ", text).strip(" ,;:/")
    return text or str(l1 or "").strip()


def _ear_item(it: dict) -> dict | None:
    """What is said and shown for one item, or None when it has nothing to hear: {l2 (spoken), shown, rom, l1}."""
    l1 = str(it.get("l1", "")).strip()
    if it["type"] == "cloze":
        if not l1:
            return None
        said = engine.fill_cloze(it)
        out = {"say": said, "shown": said, "rom": "", "l1": l1}
    else:
        said = str(it.get("l2", "")).strip()
        out = {"say": said, "shown": it.get("l2_k") or said, "rom": str(it.get("rom", "")), "l1": l1}
    if not said or not l1 or len(said) > EAR_L2_MAX or len(l1) > EAR_L1_MAX:
        return None
    if it.get("l2_k"):
        out["kana"] = said
    out["l1_say"] = spoken_meaning(l1, it["type"] in ("vocab", "pin"))
    return out


def _ear_pool(st: dict, now: float) -> dict[str, list[tuple[dict, dict]]]:
    """Known-well items with something to hear, by language (es, fr, zh, ja, ko); one per spoken form."""
    index = packs.item_index()
    aside = engine._aside(st)
    mine = set(engine._enrolled(st)) | {pid for pid, p in packs.load_all().items() if p.get("personal")}
    by: dict[str, list] = {}
    seen: set[tuple[str, str]] = set()
    for iid, card in st["cards"].items():
        it = index.get(iid)
        if not it or it["type"] not in EAR_TYPES or it["pack"] not in mine or iid in aside:
            continue
        pack = packs.get(it["pack"]) or {}
        if pack.get("kind") != "language" or float(card.get("s", 0.0)) < EAR_MIN_S or not games._eligible(st, card, now):
            continue
        view = _ear_item(it)
        lang = _lang(pack)
        if not view or (lang, _plain(view["say"])) in seen:
            continue
        seen.add((lang, _plain(view["say"])))
        by.setdefault(lang, []).append((it, view))
    return by


def ear_menu(now: float | None = None) -> dict:
    now = now or time.time()
    with state.LOCK:
        st = state.get()
        pool = _ear_pool(st, now)
        names = {}
        for p in _language_packs(st):
            track, _ = packs.track_of(p["id"])
            names.setdefault(_lang(p), str((track or {}).get("language") or p.get("language") or ""))
    return {"ok": True, "min_s": int(EAR_MIN_S), "min_items": EAR_MIN_ITEMS, "sizes": list(EAR_SIZES),
            "languages": [{"lang": lang, "language": names.get(lang, lang), "n": len(pool.get(lang, []))}
                          for lang in sorted(set(names) | set(pool), key=lambda x: names.get(x, x))]}


def ear_run(lang: str, size: int = 20, direction: str = "say", now: float | None = None, seed: int | None = None) -> dict:
    """The whole list for one run, given once: the page needs nothing more. ``direction``: "say" (the meaning, then
    the word to say in the language: the default) or "hear" (the word, then its meaning)."""
    now = now or time.time()
    size = size if size in EAR_SIZES else 20
    direction = direction if direction in ("say", "hear") else "say"
    with state.LOCK:
        st = state.get()
        pool = _ear_pool(st, now).get(str(lang), [])
    if len(pool) < EAR_MIN_ITEMS:
        return {"ok": False, "error": f"A run needs {EAR_MIN_ITEMS} items you know well in this language.", "n": len(pool)}
    rng = random.Random(seed if seed is not None else uuid.uuid4().int)
    picked = rng.sample(pool, min(size, len(pool)))
    return {"ok": True, "lang": lang, "dir": direction, "of": len(pool),
            "items": [{"id": it["id"], **view} for it, view in picked]}


# ---------------------------------------------------------------------------
# routes (app.py adds the token guard)
# ---------------------------------------------------------------------------
api = APIRouter()


class StartIn(BaseModel):
    item: str = ""


class LineIn(BaseModel):
    run: str = ""
    k: int = 0
    answer: str = ""


class EarIn(BaseModel):
    lang: str = ""
    size: int = 20
    dir: str = "say"


@api.get("/api/putback")
def putback_list(course: str = "", unit: str = ""):
    return offered(course[:64], unit[:96])


@api.post("/api/putback/start")
def putback_start(body: StartIn):
    return start(body.item[:96])


@api.post("/api/putback/answer")
def putback_answer(body: LineIn):
    return answer(body.run[:32], body.k, body.answer[:400])


@api.post("/api/putback/same")
def putback_same(body: LineIn):
    return mine(body.run[:32], body.k)


@api.get("/api/ear")
def ear_list():
    return ear_menu()


@api.post("/api/ear/run")
def ear_start(body: EarIn):
    return ear_run(body.lang[:8], body.size, body.dir)
