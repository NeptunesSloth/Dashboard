"""The whole server.

One FastAPI app: the study API, the reader API and the static app shell. Nothing here talks to the network, and no page loads anything from
another origin, so it runs fully offline:

    python -m nereid            # http://127.0.0.1:8200

Access control is deliberately simple. By default the app is open and binds to
localhost. Set ``NEREID_TOKEN`` to require that token (header
``x-nereid-token``) on every API call — do that before exposing it on a LAN.
"""
from __future__ import annotations

import json
import re
import secrets
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from . import aside, cli, drills, engine, env, hand, listening, mock, pace, packs, reader, state, streak
from . import undo  # undo the last answer (undo.py): the three answer routes below go through undo.answered

STATIC = Path(__file__).parent / "static"
app = FastAPI(title=engine.APP_NAME, docs_url=None, redoc_url=None, openapi_url=None)


TOKEN_HEADER = "x-nereid-token"
OLD_TOKEN_HEADER = "x-academy-token"        # its name before the rename: a page loaded before it still sends this
UNSAVED_HEADER = "x-nereid-unsaved"         # on an API answer while the last save has failed


def guard(request: Request) -> None:
    want = env.get("TOKEN")
    given = request.headers.get(TOKEN_HEADER) or request.headers.get(OLD_TOKEN_HEADER) or ""
    if want and not secrets.compare_digest(given.encode("utf-8", "replace"), want.encode()):
        raise HTTPException(401, "token required")


def _allowed_hosts() -> set[str]:
    """Hostnames this server answers to: this machine's own names, plus NEREID_HOSTS
    (comma-separated) for a LAN name or address you choose to serve on."""
    extra = {h.strip().lower() for h in env.get("HOSTS").split(",") if h.strip()}
    bind = env.get("HOST", "127.0.0.1").lower()
    return {"localhost", "127.0.0.1", "::1", "testserver", bind} | extra


API = [Depends(guard)]


@app.middleware("http")
async def no_surprises(request: Request, call_next):
    """Same-origin only, and never let a browser cache API answers."""
    # A page on another site can point its own hostname at 127.0.0.1 (DNS rebinding) and then read
    # the API as "same origin". It cannot fake the Host header, so only known names are answered.
    host_only = request.headers.get("host", "").rsplit(":", 1)[0].strip("[]").lower()
    if host_only not in _allowed_hosts():
        return JSONResponse({"detail": "unknown host"}, status_code=421)
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
        # Another web page must never be able to change (or wipe) your progress.
        origin = request.headers.get("origin", "")
        site = request.headers.get("sec-fetch-site", "")
        host = request.headers.get("host", "")
        foreign = bool(origin) and origin.split("://", 1)[-1] != host
        if foreign or site in ("cross-site", "same-site"):
            return JSONResponse({"detail": "cross-site request refused"}, status_code=403)
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                               "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                                               "form-action 'self'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
        if state.unsaved():
            # The last save failed. Every answer says so, so the page can put its notice up at once and take
            # it down as soon as a save has worked (GET /api/problem has the words).
            resp.headers[UNSAVED_HEADER] = "1"
    return resp


# ---------------------------------------------------------------------------
# the app shell (one page; the client routes on the path)
# ---------------------------------------------------------------------------
def _file(name: str, media: str | None = None) -> FileResponse:
    return FileResponse(STATIC / name, media_type=media, headers={"Cache-Control": "no-cache"})


@app.get("/")
@app.get("/study")
@app.get("/read")
@app.get("/library")
@app.get("/tests")
@app.get("/trials")          # the page's address before the rename: old bookmarks still open it
@app.get("/progress")
@app.get("/help")
def page():
    # The one page. Its title carries the app's name, which lives in one place (engine.APP_NAME).
    html = (STATIC / "index.html").read_text(encoding="utf-8").replace("{{APP}}", engine.APP_NAME)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@app.get("/main.js")
def main_js():
    return _file("main.js", "text/javascript")


@app.get("/reader.js")
def reader_js():
    return _file("reader.js", "text/javascript")


@app.get("/pictures.js")
def pictures_js():
    return _file("pictures.js", "text/javascript")


# pdf.js (Apache-2.0, static/vendor/pdfjs/LICENSE) pulls the text out of an imported PDF in the browser.
VENDOR = {"pdf.min.js", "pdf.worker.min.js"}


@app.get("/vendor/pdfjs/{name}")
def vendor(name: str):
    if name not in VENDOR:                    # a fixed list, like the art
        raise HTTPException(404, "no such file")
    return FileResponse(STATIC / "vendor" / "pdfjs" / name, media_type="text/javascript",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/tests.js")
def tests_js():
    return _file("tests.js", "text/javascript")


@app.get("/help.js")       # the help page (static/help.js)
def help_js():
    return _file("help.js", "text/javascript")


@app.get("/hands.js")
def hands_js():
    return _file("hands.js", "text/javascript")


@app.get("/handwriting.js")
def handwriting_js():
    return _file("handwriting.js", "text/javascript")


@app.get("/listening.js")
def listening_js():
    return _file("listening.js", "text/javascript")


@app.get("/voices.js")
def voices_js():
    return _file("voices.js", "text/javascript")


@app.get("/draw.js")
def draw_js():
    return _file("draw.js", "text/javascript")


@app.get("/look.js")
def look_js():
    # A plain script in <head>: it puts the palette (day or night) on <html> before the first paint.
    return _file("look.js", "text/javascript")


@app.get("/main.css")
def main_css():
    return _file("main.css", "text/css")


@app.get("/sw.js")
def sw():
    return _file("sw.js", "text/javascript")


@app.get("/manifest.webmanifest")
def manifest():
    # Built here so the app's name lives in one place (engine.APP_NAME).
    return JSONResponse({
        "name": engine.APP_NAME, "short_name": engine.APP_NAME,
        "description": "Daily study of languages and IT certificates, fully offline.",
        "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any",
        "background_color": "#f1dfc6", "theme_color": "#f1dfc6",
        "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}],
    }, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})


@app.get("/icon.svg")
def icon():
    return _file("icon.svg", "image/svg+xml")


# The pictures of the picture lessons (pic_<id>.webp), and the two Home pictures if the owner has painted them
# (home_day.webp, home_night.webp: optional; without them Home draws its own, see docs/ART_PIPELINE.md).
ART_DIR = STATIC / "art"
ART = {f.name for f in ART_DIR.glob("pic_*.webp")}
HOME_ART = {"day": "home_day.webp", "night": "home_night.webp"}


def home_art() -> list[str]:
    """Which Home pictures are painted ("day", "night"). Looked up each time, so dropping a file in is the whole step."""
    return [look for look, name in HOME_ART.items() if (ART_DIR / name).is_file()]


@app.get("/art/{name}")
def art(name: str):
    if name in HOME_ART.values() and (ART_DIR / name).is_file():
        # two fixed names; revalidated each time, so a repainted picture is seen at once
        return FileResponse(ART_DIR / name, media_type="image/webp", headers={"Cache-Control": "no-cache"})
    if name not in ART:                       # a fixed list: nothing outside static/art can be reached
        raise HTTPException(404, "no such picture")
    return FileResponse(ART_DIR / name, media_type="image/webp", headers={"Cache-Control": "public, max-age=604800"})


@app.get("/healthz")
def healthz():
    return {"status": "ok", "courses": len(packs.load_all())}


# ---------------------------------------------------------------------------
# models
# ---------------------------------------------------------------------------
class SetupIn(BaseModel):
    courses: list[str] = []


class EnrollIn(BaseModel):
    course: str
    on: bool = True


class SettingsIn(BaseModel):
    new_per_day: int | None = None
    session_size: int | None = None
    retention: float | None = None
    tz_offset_min: int | None = None
    audio: bool | None = None
    handwriting: bool | None = None


class SessionIn(BaseModel):
    course: str = ""
    size: int = 0
    practice: bool = False
    kind: str = ""
    voices: list[str] | None = None      # the languages this device has a local voice for (None: not said)


class DrillIn(BaseModel):
    kind: str = ""
    drill: str = ""
    n: int = 0
    answer: str = ""
    opts: dict = {}


class AnswerIn(BaseModel):
    session: str
    item: str
    mode: str
    answer: str | list[str] = ""
    retry: bool = False
    claim: bool = False
    sure: bool | None = None     # "Sure" / "Not sure" tapped with a certificate question (prompts.py); absent: not tapped


class LineIn(BaseModel):
    item: str
    index: int
    answer: str = ""


class FinishIn(BaseModel):
    session: str
    secs: int = 0


class LearnMoreIn(BaseModel):
    course: str
    n: int = 5


class TestStartIn(BaseModel):
    course: str
    full: bool = False
    forward: bool = False      # an exam-shaped full mock: forward only (mock.py)


class TestSubmitIn(BaseModel):
    test: str = ""
    trial: str = ""            # the test's id under its name before the rename (a page loaded before it sends this)
    answers: list[str | list[str] | None] = []
    secs: list[int] = []       # seconds on each question (mock.py)
    flags: list[int] = []      # the questions flagged for review


class IdIn(BaseModel):
    test: str = ""
    trial: str = ""            # as above
    course: str = ""
    placement: str = ""
    unit: int = -1
    only: str = ""             # a unit's id: test out of that unit alone (its page)
    answers: list[str | list[str] | None] = []


def _voices(v) -> list[str] | None:
    """Language stems (es, ja) as the page reports them; anything else is dropped."""
    if v is None:
        return None
    return [x.strip().lower() for x in v[:20] if isinstance(x, str) and re.fullmatch(r"[a-zA-Z]{2,3}", x.strip())]


def _clip(a):
    if isinstance(a, list):                  # (40: the lines typed for a command-line task, the cells of a table)
        return [str(x)[:400] for x in a[:40]]
    return a[:400] if isinstance(a, str) else a


# ---------------------------------------------------------------------------
# study
# ---------------------------------------------------------------------------
@app.get("/api/overview", dependencies=API)
def overview(tz: int | None = Query(default=None), voices: str | None = Query(default=None, max_length=200)):
    """``voices``: the languages with a local voice on this device, comma-separated ("" = none; absent = not known yet)."""
    if tz is not None and -840 <= tz <= 840 and state.get()["settings"].get("tz_offset_min") != tz:
        engine.set_settings({"tz_offset_min": tz})
    ov = engine.overview(voices=None if voices is None else _voices(voices.split(",")))
    ov["home_art"] = home_art()               # the Home pictures that are painted; the page draws the others itself
    ov["aids"] = recall.view()                # blank-page recall and contrast sets: their switches, the sets ready (recall.py)
    return ov


@app.post("/api/setup", dependencies=API)
def setup(body: SetupIn):
    """First run: enrol in what was picked. (Older pages also sent names and options; they are ignored.)"""
    for c in body.courses[:state.MAX_COURSES]:
        engine.enroll(c[:64], True)
    return engine.overview()


class HolidayIn(BaseModel):
    on: bool = False


@app.post("/api/holiday", dependencies=API)
def holiday(body: HolidayIn):
    """Holiday mode: the study streak is frozen until the learner returns (studying ends it)."""
    with state.LOCK:
        st = state.get()
        res = streak.set_holiday(st, body.on, time.time())
        state.save()
    return res


@app.post("/api/clock", dependencies=API)
def clock_ok():
    """ "The date is right": the learner's answer to Home's notice that this device's date reads wrong
    (clock.py). From here the app goes by the date as it is."""
    return engine.clock_confirm()


@app.get("/api/problem", dependencies=API)
def problem():
    """What is wrong with the save file right now, in words: a save that is failing (``unsaved``), or what
    happened at the start (a damaged or missing file, a backup restored)."""
    return {"problem": state.take_error(), "unsaved": state.unsaved()}


@app.post("/api/problem/seen", dependencies=API)
def problem_seen():
    """The learner has read what went wrong at the start. (A save that is failing cannot be waved away:
    its notice stays until a save works.)"""
    state.dismiss_error()
    return {"ok": True, "problem": state.take_error(), "unsaved": state.unsaved()}


@app.post("/api/enroll", dependencies=API)
def enroll(body: EnrollIn):
    res = engine.enroll(body.course, body.on)
    if not res["ok"]:
        raise HTTPException(404, res["error"])
    return res


@app.put("/api/settings", dependencies=API)
def settings(body: SettingsIn):
    return engine.set_settings({k: v for k, v in body.model_dump().items() if v is not None})


@app.get("/api/unit", dependencies=API)
def unit(course: str, unit: str):
    res = engine.unit_detail(course, unit)
    if not res["ok"]:
        raise HTTPException(404, res["error"])
    return res


@app.post("/api/session", dependencies=API)
def session(body: SessionIn):
    if body.kind == "weak":                  # practice of a certificate course's weakest domains (pace.py)
        return pace.weak_practice(body.course)
    if body.kind:
        return engine.build_special(body.kind, body.course or None)
    if body.practice:
        return engine.build_practice(body.course or None)
    return engine.build_session(body.course or None, body.size or None, voices=_voices(body.voices))


# Listening conversations (listening.py): the questions are graded one by one, the card when the last is in.
class ListenIn(BaseModel):
    session: str
    item: str
    n: int = -1                              # the question, or the line for a dictation / for its gaps
    answer: str | list[str] = ""
    what: str = ""


def _listen(res: dict) -> dict:
    if not res.get("ok"):
        raise HTTPException(400, res.get("error") or "bad request")
    return res


@app.post("/api/listen/answer", dependencies=API)
def listen_answer(body: ListenIn):
    return _listen(listening.answer(body.session[:32], body.item[:80], body.n, _clip(body.answer)))


@app.post("/api/listen/reveal", dependencies=API)
def listen_reveal(body: ListenIn):
    """Open the transcript (before every question is answered, this caps the conversation at Hard)."""
    return _listen(listening.reveal(body.session[:32], body.item[:80]))


@app.post("/api/listen/heard", dependencies=API)
def listen_heard(body: ListenIn):
    return _listen(listening.heard(body.session[:32], body.item[:80]))


@app.post("/api/listen/read", dependencies=API)
def listen_read(body: ListenIn):
    """The reading version (no voice, or the voice failed): the card is not touched."""
    return _listen(listening.read(body.session[:32], body.item[:80]))


@app.post("/api/listen/hard", dependencies=API)
def listen_hard(body: ListenIn):
    return _listen(listening.hard(body.session[:32], body.item[:80], body.what[:16]))


@app.post("/api/listen/dictation", dependencies=API)
def listen_dictation(body: ListenIn):
    return _listen(listening.dictation(body.session[:32], body.item[:80], body.n, body.answer[:400] if isinstance(body.answer, str) else ""))


@app.post("/api/listen/gaps", dependencies=API)
def listen_gaps(body: ListenIn):
    """Fill the gaps of a line (practice only: it never makes or moves the card). ``n``: the line, ``answer``: a word per gap."""
    given = [str(x)[:80] for x in body.answer[:listening.GAPS_MAX + 1]] if isinstance(body.answer, list) else []
    return _listen(listening.gapfill(body.session[:32], body.item[:80], body.n, given))


@app.post("/api/answer", dependencies=API)
def answer(body: AnswerIn):
    res = undo.answered(body.session, [body.item], lambda now: engine.answer(
        body.item, body.mode, _clip(body.answer), retry=body.retry, claim=body.claim, session=body.session, now=now,
        sure=body.sure))
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


class PicturePinIn(BaseModel):
    item: str
    answer: str = ""


class PictureAnswerIn(BaseModel):
    session: str
    pins: list[PicturePinIn] = []
    retry: bool = False


@app.post("/api/answer/picture", dependencies=API)
def answer_picture(body: PictureAnswerIn):
    """A whole drag-the-words picture at once; each pin is graded and scheduled on its own."""
    pins = [{"item": p.item[:80], "answer": p.answer[:200]} for p in body.pins[:17]]
    res = undo.answered(body.session, [p["item"] for p in pins],      # one answer: all its pins are undone together
                        lambda now: engine.answer_picture(pins, session=body.session, retry=body.retry, now=now))
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


class WriteIn(BaseModel):
    session: str
    item: str
    chars: list = []           # per character: the strokes drawn, in order, each [x0, y0, x1, y1, ...] in the unit box
    assisted: bool = False     # the outline or the demo was shown
    retry: bool = False


@app.post("/api/answer/write", dependencies=API)
def answer_write(body: WriteIn):
    """A glyph written by hand: every stroke drawn is replayed and matched here (hand.py), never on the page."""
    res = undo.answered(body.session, [body.item[:80]], lambda now: engine.answer(
        body.item[:80], "glyph_write", {"chars": body.chars[:hand.MAX_CHARS], "assisted": body.assisted},
        retry=body.retry, session=body.session, now=now))
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


@app.post("/api/line", dependencies=API)
def line(body: LineIn):
    """Check one of your lines in a dialogue as you go (nothing is scheduled)."""
    it = packs.item_index().get(body.item)
    if not it or it["type"] != "dialogue":
        raise HTTPException(404, "unknown dialogue")
    res = engine.check_line(it, body.index, body.answer[:400])
    if res.get("error"):
        raise HTTPException(400, res["error"])
    ln = it["lines"][body.index]
    return {**res, **engine.line_view(ln)}


class PromptIn(BaseModel):
    item: str
    lines: list[str] = []


@app.post("/api/cli/prompt", dependencies=API)
def cli_prompt(body: PromptIn):
    """A command-line task: the prompt shown before each line typed and after the last (it follows the mode: interface,
    router, line...). For display only, worked out by the grader's own reading of the lines; nothing is graded or kept."""
    it = packs.item_index().get(body.item[:80])
    if not it or it["type"] != "cli":
        raise HTTPException(404, "unknown task")
    lines = [str(x)[:cli.MAX_LINE] for x in body.lines[:cli.MAX_LINES]]
    return {"ok": True, "prompts": cli.prompts(it["prompt"], lines, it.get("shell", "ios"))}


@app.post("/api/session/finish", dependencies=API)
def finish(body: FinishIn):
    return engine.finish_session(secs=body.secs, session=body.session)


@app.post("/api/learn-more", dependencies=API)
def learn_more(body: LearnMoreIn):
    return engine.learn_more(body.course, body.n)


class TalkOpenIn(BaseModel):
    course: str = ""
    unit: str = ""


@app.post("/api/talk-open", dependencies=API)
def talk_open(body: TalkOpenIn):
    """"Start anyway": open a conversation unit that is waiting for its course unit."""
    return engine.talk_open(body.course[:64], body.unit[:96])


@app.post("/api/placement/start", dependencies=API)
def placement_start(body: IdIn):
    return engine.placement_start(body.course, unit=body.only[:64] or None)


@app.post("/api/placement/answer", dependencies=API)
def placement_answer(body: IdIn):
    return engine.placement_answer(body.placement, [_clip(a) for a in body.answers[:12]], unit=body.unit)


@app.get("/api/test", dependencies=API)
def test_info(course: str):
    return engine.test_info(course)


@app.post("/api/test/start", dependencies=API)
def test_start(body: TestStartIn):
    return engine.start_test(body.course, full=body.full, forward=body.forward)


@app.post("/api/test/submit", dependencies=API)
def test_submit(body: TestSubmitIn):
    return engine.submit_test(body.test or body.trial, [_clip(a) for a in body.answers[:200]],
                              secs=body.secs[:200], flags=body.flags[:200])


@app.post("/api/test/abandon", dependencies=API)
def test_abandon(body: IdIn):
    return engine.abandon_test(body.test or body.trial)


@app.post("/api/test/resume", dependencies=API)
def test_resume(body: IdIn):
    """A forward-only mock left by a reload, continued from the next question (engine.resume_test). Writes nothing."""
    return engine.resume_test(body.test or body.trial)


# The review of a finished test, the forward-only mock's answers one by one (mock.py), and the pace per course,
# the exam dates and the final week (pace.py).
class StepIn(BaseModel):
    test: str
    n: int
    answer: str | list[str] | None = None
    secs: int = 0


@app.post("/api/test/step", dependencies=API)
def test_step(body: StepIn):
    return mock.step(body.test, body.n, _clip(body.answer), body.secs)


@app.get("/api/test/review", dependencies=API)
def test_review(id: str = Query(max_length=32)):
    return mock.review(id)


class PaceIn(BaseModel):
    course: str
    patch: dict = {}


@app.get("/api/pace", dependencies=API)
def pace_view():
    return pace.view()


@app.post("/api/pace", dependencies=API)
def pace_set(body: PaceIn):
    allowed = {k: body.patch[k] for k in ("per_day", "exam", "final") if k in body.patch}
    return pace.set_pace(body.course, allowed)


# The same routes under their names before the rename (/api/trial*), for a page loaded before it that is still
# open: it sends and reads the test's id as "trial".
@app.get("/api/trial", dependencies=API)
def old_test_info(course: str):
    return test_info(course)


@app.post("/api/trial/start", dependencies=API)
def old_test_start(body: TestStartIn):
    res = test_start(body)
    return {**res, "trial": res["test"]} if res.get("ok") else res


@app.post("/api/trial/submit", dependencies=API)
def old_test_submit(body: TestSubmitIn):
    return test_submit(body)


@app.post("/api/trial/abandon", dependencies=API)
def old_test_abandon(body: IdIn):
    return test_abandon(body)


@app.get("/api/mistakes", dependencies=API)
def mistakes(course: str = ""):
    return engine.mistakes(course or None)


# Cards set aside (aside.py): out of the schedule until brought back. Both changes are idempotent, and an id that
# names no card is refused.
class AsideIn(BaseModel):
    item: str = ""
    note: str = ""


@app.get("/api/aside", dependencies=API)
def aside_list():
    """The cards set aside: course, what each asks (never its answer), the note, the day; and the list as plain text."""
    return aside.listing()


@app.post("/api/aside", dependencies=API)
def aside_put(body: AsideIn):
    """Set a card aside, with an optional note (one line, clipped). Again for the same card: nothing changes but a new note."""
    res = aside.put(body.item[:96], body.note[:2000])
    if not res["ok"]:
        raise HTTPException(404 if res["error"] == "unknown item" else 400, res["error"])
    return res


@app.post("/api/aside/back", dependencies=API)
def aside_back(body: AsideIn):
    """Bring a card back: it is scheduled again exactly as it was. Again for the same card: nothing changes."""
    res = aside.back(body.item[:96])
    if not res["ok"]:
        raise HTTPException(404, res["error"])
    return res


@app.post("/api/drill", dependencies=API)
def drill_start(body: DrillIn):
    return drills.start(body.kind, opts=body.opts)


@app.get("/api/drill/options", dependencies=API)
def drill_options(lang: str = ""):
    return drills.options(lang)


@app.post("/api/drill/answer", dependencies=API)
def drill_answer(body: DrillIn):
    res = drills.answer(body.drill, body.n, body.answer[:120])
    if res.get("finished"):
        with state.LOCK:
            d = state.get().setdefault("drills", {}).setdefault(res["kind"], {"best": 0, "runs": 0})
            if not res.get("counted"):
                d["runs"] += 1
                d["best"] = max(d["best"], round(100 * res["score"] / res["total"]))
            state.save()
    return res


# minigames (games.py): the Play page and its script, then its API behind the same token guard
from . import games  # noqa: E402

app.include_router(games.pages)
app.include_router(games.api, dependencies=API)
app.include_router(undo.pages)                     # undo the last answer: its script, and POST /api/undo
app.include_router(undo.api, dependencies=API)

# search and the numbers on Progress (search.py, standing.py; the page's side: learned.js), behind the same token guard
from . import search, standing  # noqa: E402

app.include_router(search.api, dependencies=API)
app.include_router(standing.api, dependencies=API)

# three optional prompts in a study session (prompts.py; the page's side: prompts.js), behind the same token guard
from . import prompts  # noqa: E402

app.include_router(prompts.api, dependencies=API)


@app.get("/prompts.js")
def prompts_js():
    return _file("prompts.js", "text/javascript")


@app.get("/learned.js")
def learned_js():
    return _file("learned.js", "text/javascript")

# the starter shelf's known-word shares (shelf_known.py): asked by the page after the shelf is drawn, never by /api/books
from . import shelf_known  # noqa: E402

app.include_router(shelf_known.api, dependencies=API)


# tables written from memory and the official acronym lists (tables.py; the page's side: tables.js), behind the same token guard
from . import tables  # noqa: E402

app.include_router(tables.api, dependencies=API)


@app.get("/tables.js")
def tables_js():
    return _file("tables.js", "text/javascript")
# unit recall from a blank page and contrast sets (recall.py, contrast.py; the page's side: recall.js, contrast.js)
from . import contrast, recall  # noqa: E402

app.include_router(recall.api, dependencies=API)
app.include_router(contrast.api, dependencies=API)


@app.get("/recall.js")
def recall_js():
    return _file("recall.js", "text/javascript")


@app.get("/contrast.js")
def contrast_js():
    return _file("contrast.js", "text/javascript")
# language practice: a conversation put back into its language, and review by ear (lang_practice.py; the page's
# side: langpractice.js), behind the same token guard
from . import lang_practice  # noqa: E402

app.include_router(lang_practice.api, dependencies=API)


@app.get("/langpractice.js")
def langpractice_js():
    return _file("langpractice.js", "text/javascript")


@app.get("/api/stats", dependencies=API)
def stats(days: int = Query(default=60, ge=7, le=365)):
    return engine.stats(days)


@app.get("/api/export", dependencies=API)
def export():
    return state.export()


@app.post("/api/import", dependencies=API)
async def import_(request: Request, empty: int = Query(default=0)):
    """Restore from a backup file. The save as it stands is kept first (``state._before_restore``). A backup
    with no progress in it is refused when there is progress here (409, ``detail.empty``); the page then asks
    again in plain words and sends ``empty=1``."""
    if int(request.headers.get("content-length") or 0) > state.MAX_IMPORT_BYTES:
        raise HTTPException(413, "backup file is too large")
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(400, "not a backup of this app")     # a plain form post from another page lands here
    parts, size = [], 0
    async for chunk in request.stream():          # (a body sent without its length is stopped at the limit too)
        size += len(chunk)
        if size > state.MAX_IMPORT_BYTES:
            raise HTTPException(413, "backup file is too large")
        parts.append(chunk)
    raw = b"".join(parts)
    del parts
    try:
        body = json.loads(raw)
    except Exception:
        raise HTTPException(400, "not a backup of this app") from None
    if isinstance(body, dict) and isinstance(body.get("cards"), dict) and not empty:
        have = len(state.get()["cards"])
        if have and not state._clean_cards(body["cards"]):
            raise HTTPException(409, {"empty": True, "have": have,
                                      "message": f"That backup holds no progress at all, and you have {have} item{'' if have == 1 else 's'} learned here."})
    # The blob is coerced to safe shapes and test-driven before it replaces anything.
    if not state.import_(body, probe=engine.overview):
        if state.restore_error:                   # no copy of what is here could be made first: nothing was replaced
            raise HTTPException(507, state.restore_error)
        raise HTTPException(400, "not a backup of this app")
    return {"ok": True, "kept": state.backups()["dir"]}       # (where the save as it was before now lies)


# ---------------------------------------------------------------------------
# the reader: dictionary, your words, books
# ---------------------------------------------------------------------------
class EntryIn(BaseModel):
    lang: str = "es"
    word: str = ""
    meaning: str = ""
    form: str = ""
    ctx: str = ""


class SegmentIn(BaseModel):
    lang: str = "es"
    text: str = ""


class PosIn(BaseModel):
    pos: int = 0


LangQ = Query(default="es", max_length=8)


@app.get("/api/dict/langs", dependencies=API)
def dict_langs():
    return reader.languages()


@app.get("/api/dict", dependencies=API)
def dict_lookup(w: str = Query(default="", max_length=200), lang: str = LangQ,
                pre: str = Query(default="", max_length=40), post: str = Query(default="", max_length=40)):
    """``pre``/``post``: a few characters of the text around a tapped word (Chinese, Japanese: a longer word it sits in)."""
    return reader.lookup(lang, w, around=(pre, post))


@app.get("/api/dict/search", dependencies=API)
def dict_search(q: str = Query(default="", max_length=200), dir: str = "from", lang: str = LangQ):
    return reader.search(lang, q, "en" if dir == "en" else "from")


@app.get("/api/dict/sentence", dependencies=API)
def dict_sentence(q: str = Query(default="", max_length=300), lang: str = LangQ):
    """A sentence typed into the dictionary: its words one by one, each with its first meaning (not a translation)."""
    return reader.sentence(lang, q)


@app.post("/api/dict/segment", dependencies=API)
def dict_segment(body: SegmentIn):
    """A page cut into tokens with their lookup keys (Spanish: split on spaces; CJK will need the dictionary)."""
    if len(body.text) > reader.MAX_SEGMENT:
        raise HTTPException(413, "Send one page at a time.")
    return reader.segment(body.lang[:8], body.text)


@app.post("/api/dict/entry", dependencies=API)
def dict_add(body: EntryIn):
    res = reader.add_entry(body.lang[:8], body.word[:200], body.meaning[:1000])
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


@app.delete("/api/dict/entry", dependencies=API)
def dict_delete(w: str = Query(default="", max_length=200), lang: str = LangQ):
    return reader.delete_entry(lang, w)


@app.get("/api/words", dependencies=API)
def words(lang: str = LangQ):
    return reader.list_words(lang)


@app.post("/api/words", dependencies=API)
def word_save(body: EntryIn):
    res = reader.save_word(body.lang[:8], body.word[:200], body.meaning[:1000], body.form[:200], body.ctx[:1000])
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


@app.delete("/api/words", dependencies=API)
def word_delete(w: str = Query(default="", max_length=200), lang: str = LangQ):
    return reader.delete_word(lang, w)


@app.get("/api/books", dependencies=API)
def books():
    return reader.list_books()


@app.post("/api/books", dependencies=API)
async def book_add(request: Request):
    # Books are large: refuse an oversized body before reading it, and only ever take JSON
    # (a plain form post from another page cannot be JSON, and is refused here as well as by the middleware).
    if int(request.headers.get("content-length") or 0) > reader.BOOK_POST_MAX_BYTES:
        raise HTTPException(413, "That book is too large.")
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(400, "Books are sent as JSON.")
    raw = await request.body()
    if len(raw) > reader.BOOK_POST_MAX_BYTES:
        raise HTTPException(413, "That book is too large.")
    try:
        body = json.loads(raw)
    except Exception:
        raise HTTPException(400, "Books are sent as JSON.") from None
    if not isinstance(body, dict) or not isinstance(body.get("text"), str):
        raise HTTPException(400, "A book needs its text.")
    res = reader.add_book(body.get("title"), body["text"], body.get("lang") if isinstance(body.get("lang"), str) else "es")
    if not res["ok"]:
        raise HTTPException(400, res["error"])
    return res


@app.get("/api/books/{bid}", dependencies=API)
def book_get(bid: str):
    res = reader.get_book(bid)
    if not res:
        raise HTTPException(404, "unknown book")
    return res


@app.put("/api/books/{bid}/pos", dependencies=API)
def book_pos(bid: str, body: PosIn):
    res = reader.set_position(bid, body.pos)
    if not res["ok"]:
        raise HTTPException(404, res["error"])
    return res


class TitleIn(BaseModel):
    title: str = ""


@app.put("/api/books/{bid}/title", dependencies=API)
def book_title(bid: str, body: TitleIn):
    res = reader.rename_book(bid, body.title[:1000])
    if not res["ok"]:
        raise HTTPException(404 if res["error"] == "unknown book" else 400, res["error"])
    return res


@app.delete("/api/books/{bid}", dependencies=API)
def book_delete(bid: str):
    res = reader.delete_book(bid)
    if not res["ok"]:
        raise HTTPException(404, res["error"])
    return res


def main() -> None:
    import uvicorn
    uvicorn.run(app, host=env.get("HOST", "127.0.0.1"), port=int(env.get("PORT", "8200")),
                log_level="warning")
