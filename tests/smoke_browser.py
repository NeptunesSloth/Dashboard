"""Browser smoke test: drive the real app with ALL outside network blocked.

Run the app first (``python -m nereid``), then ``python tests/smoke_browser.py``.
Fails on any uncaught JS error, any console error, or any request to a host
other than the app itself — which is how "works completely offline" is enforced.
"""
import io
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BASE = os.getenv("SMOKE_BASE", "http://127.0.0.1:8200")
_EXE = os.getenv("PW_EXECUTABLE")
HOST = urlparse(BASE).hostname
STORY = "Hola, Juan. Dimelo cuando puedas. Las casas del pueblo son blancas y el mar esta cerca."
# An Aozora Bunko-style book: Shift_JIS, ruby 《reading》 with the ｜ base marker, a ［＃…］ note, the symbol key
# between dashed lines at the top and the colophon (底本) at the end — all of which the import must take out.
AOZORA = ("吾輩は猫である\n夏目漱石\n\n" + "-" * 55 + "\n【テキスト中に現れる記号について】\n《》：ルビ\n" + "-" * 55 + "\n\n"
          "［＃８字下げ］一［＃「一」は中見出し］\n\n｜吾輩《わがはい》は猫である。名前《なまえ》はまだ無い。"
          "昨日、友達と映画を見ました。私は寿司を食べました。日本語を勉強しています。\n\n\n\n"
          "底本：「夏目漱石全集」\n入力：青空文庫\n").encode("cp932")
HANZI = ("我喜欢学习中文。他们在图书馆看书。我们已经学了三年中文了，但是说得还不太好。"
         "從前有座山，山裡有座廟，廟裡有個老和尚在給小和尚講故事。").encode("gb18030")
KO_STORY = "어제 저는 친구와 학교에서 밥을 먹었어요. 날씨가 너무 더워요. 그래서 우리는 집에 갔어요. 오늘은 한국어를 공부했습니다."
# one transparent pixel (PNG): stands in for a painted Home picture, which the repository may not hold
PIXEL = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63"
                      "60e554f80f000173012e2096bac60000000049454e44ae426082")
FR_STORY = ("The Project Gutenberg eBook of Petit conte\n\n*** START OF THE PROJECT GUTENBERG EBOOK PETIT CONTE ***\n\n"
            "Le matin, nous allons au marché. « Où est l'homme ? » dit-il. Les chevaux étaient déjà là, "
            "et l'été arrivait doucement sur le village.\n\n*** END OF THE PROJECT GUTENBERG EBOOK PETIT CONTE ***\n"
            "Licence text that is not the book.")


def _pdf(text: str) -> bytes:
    """A one-page PDF with real text (no PDF library needed)."""
    stream = f"BT /F1 12 Tf 40 760 Td ({text}) Tj ET".encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"]
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


def _epub(text: str) -> bytes:
    """A minimal EPUB 3 (deflated chapter, so the browser's own inflater is exercised). The chapter carries a
    script and an outside image: neither may run or load."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
                   '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Un cuento</dc:title></metadata>'
                   '<manifest><item id="c1" href="text/ch1.xhtml" media-type="application/xhtml+xml"/></manifest>'
                   '<spine><itemref idref="c1"/></spine></package>')
        z.writestr("OEBPS/text/ch1.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><body><h1>Uno</h1><p>{text}</p>'
                   '<script>window.__epubRan = 1</script><img src="https://example.com/x.png"/></body></html>',
                   compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


# The device's voices, as the page sees them: for every language a REMOTE voice (the browser would send the text
# to a speech service) listed first, then a local one; Korean has only the remote one. The app must only ever
# speak with a local voice, and stay silent in Korean. Spanish has a second local voice (es-MX): a conversation
# is then cast with two voices, and Settings offers the choice.
VOICES = """(() => {
  const mk = (name, lang, local) => ({ name, lang, localService: local, default: false, voiceURI: name });
  const voices = [];
  for (const l of ['fr-FR', 'es-ES', 'zh-CN', 'ja-JP', 'ko-KR', 'en-GB']) {
    voices.push(mk('Remote ' + l, l, false));
    if (l !== 'ko-KR') voices.push(mk('Local ' + l, l, true));
  }
  voices.push(mk('Remote es-MX', 'es-MX', false), mk('Local es-MX', 'es-MX', true));
  window.smokeLast = ''; window.smokeCount = 0; window.smokeHold = false;      // smokeHold: an utterance does not end by itself
  // a microphone and speech recognition are there to be had: the app must never reach for either
  window.smokeListened = [];
  const heard = (what) => function () { window.smokeListened.push(what); };
  window.SpeechRecognition = heard('recognition'); window.webkitSpeechRecognition = heard('recognition');
  try { Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: () => { window.smokeListened.push('microphone'); return Promise.reject(new Error('refused')); } }); } catch (_) { /* no mediaDevices here */ }
  const synth = { getVoices: () => voices, cancel() {}, addEventListener() {}, removeEventListener() {}, speaking: false, pending: false,
    speak(u) { window.smokeSpoke(u && u.voice ? String(u.voice.name) : '', !!(u && u.voice && u.voice.localService === true), String((u && u.text) || ''));
      window.smokeLast = u && u.voice ? String(u.voice.name) : '(none)'; window.smokeCount += 1;
      if (!window.smokeHold) setTimeout(() => { if (u && u.onend) u.onend({}); }, 25); } };
  Object.defineProperty(window, 'speechSynthesis', { value: synth, configurable: true });
  window.SpeechSynthesisUtterance = function (text) { this.text = text; this.voice = null; this.lang = ''; this.rate = 1; };
})();"""


def _lang_ids():
    """For language practice: the first Spanish conversation, and words of Spanish and Korean to know well."""
    os.environ.setdefault("NEREID_FILE", ":memory:")
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from nereid import packs
    words = lambda pid: [it["id"] for u in packs.get(pid)["units"] for it in u["items"] if it["type"] == "vocab"][:8]   # noqa: E731
    talk = packs.get("spanish-talk")["units"][0]["items"][0]
    return talk, words("spanish-a1"), words("korean-a1")


def _keys():
    """The answer keys of the hands-on questions, read from the course files (the page is never given them)."""
    os.environ.setdefault("NEREID_FILE", ":memory:")
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from nereid import engine, packs
    index = packs.item_index()
    hands = {it["q"]: it for it in index.values() if it["type"] in engine.HANDS_TYPES}
    met = [iid for cid in ("security-plus", "ccna") for u in packs.get(cid)["units"] for iid in (it["id"] for it in u["items"])
           if index[iid]["type"] not in engine.HANDS_TYPES]
    return hands, met, engine.truth_list


def _answer(pg, it, key, right: bool) -> None:
    """Answer the hands-on question on the page the way a learner would: with the key, or with one part wrong."""
    t = it["type"]
    if t == "table":
        for k, v in enumerate(key):
            if not right and k == 0:
                v = next(o for o in pg.eval_on_selector("select[data-b='0']", "s => [...s.options].map(o => o.value)") if o and o != v)
            pg.select_option(f"select[data-b='{k}']", v)
    elif t == "lines":
        picks = [int(x) for x in key]
        if not right:
            picks[0] = next(i for i in range(len(it["lines"])) if i not in picks)
        for i in picks:
            pg.click(f"[data-ln='{i}']")
        assert pg.inner_text(".hx-count") == f"{len(picks)} of {len(picks)} chosen"
    elif t == "match":
        targets = pg.eval_on_selector_all(".hx-t span", "els => els.map((e) => e.textContent)")
        for i, v in enumerate(key):
            if not right and i == 0:
                v = next(x for x in targets if x != v)
            pg.click(f"[data-l='{i}']")
            if i % 2 and targets.index(v) < 9:
                pg.keyboard.press(str(targets.index(v) + 1))        # the keyboard: the number of the match
            else:
                pg.click(f".hx-t >> nth={targets.index(v)}")
    else:
        before = pg.inner_text("#hx-pr")
        lines = ["do show ip interface brief"] + (list(key) if right else list(key[:-1]))
        for ln in lines:
            pg.fill("#hx-cmd", ln)
            pg.press("#hx-cmd", "Enter")
        pg.wait_for_function("(p) => document.querySelector('#hx-pr').textContent !== p", arg=before, timeout=5000)   # the prompt followed the mode
        assert pg.locator(".hx-hist li").count() == len(lines)


def _go_on(pg) -> None:
    """Press Continue, and wait for that very button to go: the last one waits for the server before the page changes."""
    nxt = pg.query_selector("#s-next")
    if nxt:
        nxt.click()
        pg.wait_for_function("b => !b.isConnected", arg=nxt, timeout=10000)


def undo_smoke(pg, before: dict, answer, sure: bool = False) -> None:
    """Undo the answer just given (undo.js, undo.py): the quiet control sits in the verdict sheet's corner above "Set
    this card aside", clear of Continue; it is the next stop after Continue; pressed, the server's state is what it
    was before the answer (but the day's count of undos) and the same exercise is there again, unanswered. Answered
    again, it is not offered a second time for that card."""
    export = "fetch('/api/export').then((r) => r.json())"
    pg.wait_for_selector(".foot > .verdict .grow, .foot > .verdict", timeout=5000)
    pg.wait_for_timeout(500)                                                  # (the sheet has come to rest)
    assert pg.query_selector(".foot > .aside > .undo-open"), "the verdict does not offer to undo the answer"
    folded = bool(pg.query_selector("#s-why"))                                # (prompts.js: a wrong answer's reasons wait)
    if folded:                                                                # Show the reason, then Continue, then Undo
        assert pg.evaluate("document.activeElement.id") == "s-why"
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".why-shown", timeout=5000)
    box = pg.evaluate("""() => ['.undo-open', '.aside-open', '#s-next'].map((q) => {
      const r = document.querySelector(q).getBoundingClientRect(); return [r.top, r.bottom]; })""")
    assert box[0][1] <= box[1][0] + 0.5 and box[1][1] <= box[2][0] + 0.5, f"the undo control overlaps its neighbours: {box}"
    assert pg.evaluate("document.activeElement.id") == "s-next"
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.classList.contains('undo-open')"), "Undo is not the next stop after Continue"
    pg.keyboard.press("Enter")
    pg.wait_for_function("() => !document.querySelector('.foot > .verdict')", timeout=10000)
    if sure:                                                                  # the question as first drawn: the tap offered again
        assert pg.eval_on_selector_all("#s-foot [data-sure]", "bs => bs.map((b) => b.getAttribute('aria-pressed'))") == ["false", "false"]
    now = pg.evaluate(export)
    for k in ("cards", "mistakes", "sessions", "streak", "clock", "prompts"):
        assert now.get(k) == before.get(k), f"undo did not put back {k}"
    for k, d in now["days"].items():
        was = dict(before["days"].get(k) or {})
        if d.get("undos"):
            assert d["undos"] == was.get("undos", 0) + 1 and {**d, "undos": 0} == {**_blank_day(), **was, "undos": 0}, (d, was)
        else:
            assert d == was
    answer()                                                                  # the same exercise, answered again
    pg.wait_for_selector(".foot > .verdict", timeout=5000)
    assert not pg.query_selector(".undo-open"), "an answer given again after an undo is offered undo again"
    assert bool(pg.query_selector("#s-why")) == folded, "the reasons are not folded as on the first answer"


def _blank_day() -> dict:
    return {"answers": 0, "correct": 0, "reviews": 0, "new": 0, "sessions": 0, "secs": 0, "new_by_course": {},
            "half_by_course": {}, "courses": [], "typed": 0}


def hands_smoke(pg, errors) -> None:
    hands, met, truth = _keys()
    status = pg.evaluate("""async (met) => {
      const post = (p, b) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) });
      for (const c of ['security-plus', 'ccna']) await post('/api/enroll', { course: c, on: true });
      const st = await (await fetch('/api/export')).json();
      const now = Date.now() / 1000;
      for (const id of met) st.cards[id] = { s: 40, d: 5, due: now + 30 * 86400, last: now - 86400, reps: 3, lapses: 0, seen: now - 9 * 86400, ok: 3 };
      return (await post('/api/import', st)).status;
    }""", met)
    assert status == 200, f"could not prepare the hands-on step: {status}"
    done: dict[str, list[bool]] = {}
    for course in ("security-plus", "ccna"):
        pg.goto(f"{BASE}/study?course={course}", wait_until="load", timeout=25000)
        assert pg.get_attribute("html", "data-look") == "day"
        for _ in range(40):
            pg.wait_for_selector(".hx:not(.hx-marked), #s-next, .gains", timeout=10000)
            if pg.query_selector(".gains"):
                break
            if not pg.query_selector(".hx:not(.hx-marked)"):
                _go_on(pg)
                continue
            it = hands[pg.inner_text(".ex > .prompt").strip()]
            assert "PBQ" not in pg.inner_text(".ex")
            right = bool(done) or it["type"] in done          # the very first one wrong, every other right
            pg.click("#s-check")                                # nothing chosen yet: it says what is missing, and waits
            pg.wait_for_timeout(150)
            assert not pg.query_selector(".verdict")
            _answer(pg, it, truth(it), right)
            pg.click("#s-check")
            pg.wait_for_selector(".verdict.ok" if right else ".verdict.no", timeout=10000)
            marks = (pg.locator(".hx-marked .hx-mk.ok").count(), pg.locator(".hx-marked .hx-mk.no").count())
            assert marks[0] >= 1 and (marks[1] == 0 if right else marks[1] >= 1), f"{it['id']}: the parts are not marked: {marks}"
            words = pg.inner_text(".hx-marked")
            assert right or "should be" in words or "missed" in words or "not one of them" in words or "typed in" in words, words
            assert pg.inner_text(".verdict h3").strip(), "the verdict has no heading"
            done.setdefault(it["type"], []).append(right)
            _go_on(pg)
            if len(done) == 4 and course == "ccna":
                break
    assert set(done) == {"table", "lines", "match", "cli"}, f"not every hands-on type was asked: {done}"
    assert any(True in v for v in done.values()) and any(False in v for v in done.values())
    # a mock by night: it opens with a hands-on question; answered with a part wrong, the review marks its parts
    pg.evaluate("localStorage.setItem('nereid.look', 'night')")
    pg.goto(BASE + "/tests", wait_until="load", timeout=25000)
    assert pg.get_attribute("html", "data-look") == "night"
    pg.click("[data-test='security-plus']")
    pg.wait_for_selector(".session .hx:not(.hx-marked)", timeout=10000)
    it = hands[pg.inner_text(".ex > .prompt").strip()]
    _answer(pg, it, truth(it), False)
    pg.click(f"[data-q='{pg.locator('.qnav button').count() - 1}']")
    pg.wait_for_selector("#t-done", timeout=5000)
    pg.click("[data-q='0']")                                    # back to the first: the answer is still there
    pg.wait_for_selector(".session .hx", timeout=5000)
    if it["type"] == "table":
        assert pg.input_value("select[data-b='1']") == truth(it)[1]
    pg.click(f"[data-q='{pg.locator('.qnav button').count() - 1}']")
    pg.click("#t-done")
    # questions left unanswered: they are listed before the test is handed in (tests.js / mock.py)
    pg.wait_for_selector("#t-hand", timeout=5000)
    assert pg.locator("[data-goq]").count() >= 1
    pg.click("#t-hand")
    pg.wait_for_selector(".summary.result", timeout=10000)
    pg.wait_for_selector(".hx-review .hx-marked .hx-mk.no", timeout=5000)
    assert "a question on average" in pg.inner_text(".times")
    # the finished test opens again as a review: every question, filtered, the hands-on one marked part by part
    pg.click("#t-review")
    pg.wait_for_selector(".rv-q", timeout=10000)
    pg.click("[data-show='all']")
    assert pg.locator(".rv-q:not([hidden])").count() == pg.locator(".rv-q").count() >= 10
    assert pg.locator(".rv-q .hx-marked").count() >= 1
    pg.evaluate("localStorage.removeItem('nereid.look')")
    assert not [e for e in errors if "hands" in e], errors


def prompts_smoke(pg) -> None:
    """The three optional prompts (prompts.js / prompts.py), on the certificate chosen at setup: its first unit's own
    questions first (taken by keyboard, graded, nothing scheduled), then the notes; a question answered with "Not sure"
    (sent with the answer), its reasons behind "Show the reason" (Enter shows them, then Continue has the focus); the
    offer skipped with one press. The prompts' last two are then switched off for the steps after this one."""
    export = "fetch('/api/export').then((r) => r.json())"
    post = "([p, b]) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then((r) => r.status)"
    cert, unit, mcq = pg.evaluate("""async () => {
      const ov = await (await fetch('/api/overview')).json();
      const c = ov.courses.find((x) => x.enrolled && x.kind === 'cert');
      for (const u of c.units.slice(1)) {
        const d = await (await fetch(`/api/unit?course=${c.id}&unit=${u.id}`)).json();
        const q = d.items.find((it) => it.type === 'mcq');
        if (q) return [c.id, c.units[0].id, q.id];
      }
      return [c.id, c.units[0].id, ''];
    }""")
    assert mcq, "no question to answer with Not sure"
    cards_before = len(pg.evaluate(export)["cards"])
    pg.goto(f"{BASE}/study?course={cert}", wait_until="load", timeout=25000)
    pg.wait_for_selector("#pre-go", timeout=10000)
    assert "Trying first, even wrongly, helps these stick. Nothing here is marked." in pg.inner_text(".pre-offer")
    assert pg.evaluate("document.activeElement.id") == "pre-go"
    pg.keyboard.press("Enter")
    asked = 0
    for _ in range(6):
        pg.wait_for_selector("#pre-check, #s-next", timeout=10000)
        if pg.query_selector("#s-next"):
            break
        if pg.query_selector(".opt[data-i]"):
            pg.keyboard.press("1")                          # a number picks, and the focus goes to Check
            assert pg.evaluate("document.activeElement.id") == "pre-check"
        else:                                               # choose N (the first N are taken), or an order: every option in turn
            for k in range(pg.locator(".opt").count()):
                pg.click(f".opt >> nth={k}")
        pg.keyboard.press("Enter") if pg.evaluate("document.activeElement.id") == "pre-check" else pg.click("#pre-check")
        pg.wait_for_selector("#pre-next", timeout=10000)
        assert "Not marked" in pg.inner_text(".verdict") and pg.query_selector(".opt.right")
        asked += 1
        pg.keyboard.press("Enter")                          # Next question / On to the notes
    assert 3 <= asked <= 5, asked
    assert "Start learning" in pg.inner_text("#s-next") and pg.query_selector(".introcard h2")      # then the unit's notes
    saved = pg.evaluate(export)
    assert len(saved["cards"]) == cards_before and saved["prompts"]["pre"].get(f"{cert}/{unit}") == "taken"
    # a question due, answered with "Not sure"
    saved["cards"][mcq] = {"s": 20, "d": 5, "due": time.time() - 3600, "last": time.time() - 21 * 86400, "reps": 3, "lapses": 0,
                           "seen": time.time() - 30 * 86400, "ok": 3}
    assert pg.evaluate(f"([p, b]) => ({post})([p, b])", ["/api/import", saved]) == 200
    sent: list[dict] = []
    grab = lambda req: sent.append(json.loads(req.post_data or "{}")) if req.method == "POST" and urlparse(req.url).path == "/api/answer" else None  # noqa: E731
    pg.on("request", grab)
    pg.goto(f"{BASE}/study?course={cert}", wait_until="load", timeout=25000)
    for _ in range(30):
        pg.wait_for_selector("#s-next, .opt[data-i]:not(:disabled)", timeout=10000)
        if pg.query_selector("#s-foot .sure"):
            break
        if pg.query_selector("#s-next"):
            _go_on(pg)
        else:
            pg.click(".opt[data-i]:not(:disabled)")
            pg.wait_for_selector("#s-next", timeout=10000)
    else:
        raise AssertionError("no certificate question offered Sure / Not sure")
    pg.keyboard.press("n")
    assert pg.get_attribute("[data-sure='0']", "aria-pressed") == "true"
    pg.keyboard.press("1")
    pg.wait_for_selector("#s-why", timeout=10000)          # a guess: the reasons wait
    assert sent and sent[-1].get("sure") is False, sent[-1:]
    assert pg.evaluate("document.activeElement.id") == "s-why" and not pg.query_selector(".whyopt")
    assert "say to yourself why this answer is right" in pg.inner_text(".verdict")
    if pg.query_selector(".verdict.ok"):
        assert "counts as a guess" in pg.inner_text(".verdict")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".why-shown", timeout=5000)
    assert pg.evaluate("document.activeElement.id") == "s-next" and pg.query_selector(".foot .aside-open")
    pg.remove_listener("request", grab)
    # the offer skipped with one press (the unit offered again by hand, here)
    saved = pg.evaluate(export)
    saved["prompts"]["pre"] = {}
    assert pg.evaluate(f"([p, b]) => ({post})([p, b])", ["/api/import", saved]) == 200
    pg.goto(f"{BASE}/study?course={cert}", wait_until="load", timeout=25000)
    pg.wait_for_selector("#pre-skip", timeout=10000)
    pg.click("#pre-skip")
    pg.wait_for_selector(".introcard h2", timeout=10000)
    assert pg.evaluate(export)["prompts"]["pre"].get(f"{cert}/{unit}") == "skipped"
    # The steps after this one run with a learner's defaults (Sure / Not sure offered and left alone, the reasons
    # folded as needed: they press Continue, which is there either way), but for the offer of questions before a
    # new unit, switched off: those steps open sessions of new certificate units and expect the notes first.
    pg.evaluate("""() => fetch('/api/prompts', { method: 'PUT', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ pre: false }) })""")
def tables_smoke(pg, errors) -> None:
    """The subnet chart /24 to /30 from a blank grid: one wrong cell (marked with a cross and what it should be), then
    the whole table again, clean. Then one round of the Security+ acronyms with one miss, which comes back at the end."""
    chart = [[f"255.255.255.{256 - 2 ** (32 - p)}" if p > 24 else "255.255.255.0", str(2 ** (32 - p)), str(2 ** (32 - p)), str(2 ** (32 - p) - 2)]
             for p in range(24, 31)]
    pg.goto(BASE + "/tests", wait_until="load", timeout=25000)
    pg.wait_for_selector("#tb-subnet", timeout=10000)
    pg.click("#tb-subnet")
    pg.wait_for_selector("#tb-go", timeout=5000)
    assert not pg.is_checked("#tb-clock"), "the clock is on before it was asked for"
    pg.click("#tb-go")

    # checking with empty cells asks once, in the page (no dialog): the note says how many would be marked wrong
    pg.wait_for_selector(".tb-in", timeout=5000)
    pg.click("#tb-check")
    assert "28 cells are still empty" in pg.inner_text("#tb-empty") and pg.inner_text("#tb-check") == "Check it as it is"
    assert not pg.query_selector(".tb-verdict")

    def fill(wrong: bool) -> None:
        pg.wait_for_selector(".tb-in", timeout=5000)
        assert pg.locator(".tb-in").count() == 28 and not pg.query_selector("#tb-time")
        for r, row in enumerate(chart):
            for c, v in enumerate(row):
                pg.fill(f".tb-in[data-r='{r}'][data-c='{c + 1}']", "1" if wrong and (r, c) == (2, 1) else v)
        pg.click("#tb-check")
    fill(True)
    pg.wait_for_selector(".tb-verdict.no", timeout=5000)
    assert pg.locator(".hx-blank.no .hx-mk.no").count() == 1 and pg.locator(".hx-blank.ok .hx-mk.ok").count() == 27
    assert "should be 64" in pg.inner_text(".hx-blank.no") and "27 of 28" in pg.inner_text(".tb-verdict")
    pg.click("#tb-again")
    fill(False)
    pg.wait_for_selector(".tb-verdict.ok", timeout=5000)
    assert "Clean, in 2 tries" in pg.inner_text(".tb-verdict")
    # one acronym round: the third answer wrong; it comes back once at the end, then the round is done
    rows = dict(ln.split("\t") for ln in (Path(__file__).parent.parent / "nereid" / "acronyms" / "security-plus.tsv").read_text(encoding="utf-8").splitlines() if ln)
    pg.goto(BASE + "/tests", wait_until="load", timeout=25000)
    pg.wait_for_selector("[data-acr='security-plus']", timeout=10000)
    pg.click("[data-acr='security-plus']")
    pg.wait_for_selector("#tb-go", timeout=5000)
    pg.click("#tb-go")
    pg.wait_for_selector("#ac-in:not([disabled])", timeout=5000)
    seen = 0
    for _ in range(30):
        acr = pg.inner_text(".ex > .prompt").strip()
        pg.fill("#ac-in", "no idea" if seen == 2 else rows[acr])
        pg.press("#ac-in", "Enter")
        pg.wait_for_selector(".verdict", timeout=5000)
        assert pg.query_selector(".verdict.no" if seen == 2 else ".verdict.ok"), f"acronym {acr} graded wrongly"
        seen += 1
        pg.click("#ac-next")
        pg.wait_for_selector("#ac-in:not([disabled]), .summary", timeout=5000)
        if pg.query_selector(".summary"):
            break
    assert seen == 21, f"a round of 20 with one miss is 21 questions, not {seen}"
    assert "19 of 20" in pg.inner_text(".summary h1")
    assert not [e for e in errors if "tables" in e], errors


def main() -> int:
    errors: list[str] = []
    spoken: list[tuple[str, bool]] = []
    outside: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=_EXE) if _EXE else p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1280, "height": 900})

        def gate(route):
            host = urlparse(route.request.url).hostname
            if host != HOST:
                outside.append(route.request.url)
                return route.abort()
            return route.continue_()

        ctx.route("**/*", gate)
        said: list[str] = []                 # the text of every utterance, in order
        when: list[float] = []               # and when it began

        def spoke(name, local, text=""):
            spoken.append((name, bool(local)))
            said.append(text)
            when.append(time.monotonic())

        ctx.expose_function("smokeSpoke", spoke)
        ctx.add_init_script(VOICES)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        pg.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None)
        pg.on("dialog", lambda d: d.accept())

        # 0) a browser that used the app before it was renamed: its Look and voice choice, kept under the old keys,
        #    are copied to the new ones by look.js (the first script), and the page wears the old Look at once
        pg.goto(BASE + "/", wait_until="load", timeout=25000)
        pg.evaluate("""() => { localStorage.clear(); localStorage.setItem('sect.look', 'night');
          localStorage.setItem('sect.voices', JSON.stringify({ es: { a: 'Local es-MX' } })); }""")
        pg.reload(wait_until="load", timeout=25000)
        assert pg.get_attribute("html", "data-look") == "night", "the Look chosen before the rename was lost"
        kept = pg.evaluate("() => ['nereid.look', 'nereid.voices', 'sect.look'].map((k) => localStorage.getItem(k))")
        assert kept[0] == "night" and json.loads(kept[1]) == {"es": {"a": "Local es-MX"}} and kept[2] == "night", kept
        pg.evaluate("() => localStorage.clear()")

        # 1) first run: pick what to study, take a placement test, land on the home page
        pg.goto(BASE + "/", wait_until="load", timeout=25000)
        pg.wait_for_selector("#f-go, .home", state="attached", timeout=10000)
        assert pg.title() and "{{" not in pg.title(), f"the page has no proper title: {pg.title()!r}"
        if pg.query_selector("#f-go"):
            assert not pg.is_visible("#nav"), "the nav shows before anything is chosen"
            # after a reinstall the first screen is where a backup is brought back: the link is there, with its file input
            assert pg.is_visible("#f-restore-l") and "Restore a backup" in pg.inner_text(".setup-restore"), "the first screen cannot restore a backup"
            assert pg.query_selector("#f-restore[type=file]") and not pg.is_visible("#notice"), "a notice is up though nothing is wrong"
            pg.click("#f-go")                     # nothing chosen yet: it says so and stays
            assert "at least one" in pg.inner_text("#f-err")
            pg.click(".lang-tile >> nth=0")       # takes up the first language (its whole track: one course)
            pg.wait_for_selector(".lang-panel .addon-pick", timeout=5000)
            pg.click(".cert >> nth=0")            # and one certificate
            assert pg.get_attribute(".lang-tile >> nth=0", "aria-pressed") == "true" and "Chosen:" in pg.inner_text("#f-picked")
            pg.click("#f-go")
            pg.wait_for_selector("[data-place]", timeout=10000)
            pg.click("[data-place]")
            for _ in range(20):
                # Each press draws the next question (a new button) or, once the server has answered the block, the
                # result. Wait for one of the two, never for a fixed time: on a busy machine the answer comes late,
                # and a press on the old button, replaced meanwhile by the result, would wait for ever.
                pg.wait_for_selector("#pl-idk, #pl-done", timeout=15000)
                if pg.query_selector("#pl-done"):
                    break
                idk = pg.query_selector("#pl-idk")
                idk.click()
                pg.wait_for_function("b => !b.isConnected", arg=idk, timeout=15000)
            pg.click("#pl-done")
            pg.wait_for_selector("#pl-skip", timeout=10000)
            pg.click("#pl-skip")
        pg.wait_for_selector(".home .today", timeout=10000)

        # 2) the home page: today's work, the courses, the streak; the nav names every section in plain words
        nav = [t.strip() for t in pg.locator("#nav a .lbl").all_inner_texts()]
        assert nav == ["Home", "Study", "Read", "Library", "Tests", "Play", "Progress", "Help"], nav
        assert pg.query_selector(".course-row") and pg.query_selector(".facts"), "the home page lost its courses or its streak"
        shown = pg.inner_text("body").lower()
        for word in ("sect", "disciple", "cultivat", " qi", "realm", "elder"):
            assert word not in shown, f"the old theme is still on the home page: {word!r}"

        prompts_smoke(pg)

        # 3) a study session answers and gives feedback
        pg.goto(BASE + "/study", wait_until="load", timeout=25000)
        pg.wait_for_selector(".session, .summary", timeout=10000)
        answered = 0
        for _ in range(80):
            if answered >= 4 or pg.query_selector(".gains"):
                break
            if pg.query_selector("#s-next"):
                _go_on(pg)                        # (and wait for that button to go: the next card, or the summary)
            elif pg.query_selector(".opt[data-i]:not(:disabled)"):
                kept = pg.evaluate("fetch('/api/export').then((r) => r.json())") if not answered else None
                sure = bool(pg.query_selector("#s-foot .sure"))
                pg.click(".opt[data-i]:not(:disabled)")
                pg.wait_for_selector(".verdict", timeout=5000)
                if kept is not None:              # the first answer is taken back, then given again
                    undo_smoke(pg, kept, lambda: pg.click(".opt[data-i]:not(:disabled)"), sure)
                answered += 1
            elif pg.query_selector("#s-in:not(:disabled)"):
                kept = pg.evaluate("fetch('/api/export').then((r) => r.json())") if not answered else None
                pg.fill("#s-in", "test")
                pg.click("#s-check")
                pg.wait_for_selector(".verdict", timeout=5000)
                if kept is not None:
                    undo_smoke(pg, kept, lambda: (pg.fill("#s-in", "test"), pg.click("#s-check")))
                answered += 1
            pg.wait_for_timeout(60)
        assert answered >= 1, "the study session produced no answerable exercise"
        assert spoken, "the study session spoke nothing, though the language has a voice on the device"

        # 3b) "I don't know" in a typed exercise: no need to type something wrong to go on. It is graded as a wrong
        # answer is, and the answer is shown. (A Spanish word met four times is the one thing due, with no new items
        # today: the session is that word, asked typed. The day's new items are given back after.)
        status = pg.evaluate("""async () => {
          const post = (p, b) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) });
          const st = await (await fetch('/api/export')).json();
          const now = Date.now() / 1000;
          const d = await (await fetch('/api/unit?course=spanish-a1&unit=es-01')).json();
          const it = d.items.find((x) => x.type === 'vocab');
          for (const c of Object.values(st.cards)) c.due = Math.max(c.due, now + 5 * 86400);
          st.cards[it.id] = { s: 20, d: 5, due: now - 3600, last: now - 21 * 86400, reps: 4, lapses: 0, seen: now - 30 * 86400, ok: 4 };
          const was = st.settings.new_per_day; st.settings.new_per_day = 0;
          return [(await post('/api/import', st)).status, was];
        }""")
        status, per_day = status
        assert status == 200, f"could not prepare the typed step: {status}"
        pg.goto(BASE + "/study?course=spanish", wait_until="load", timeout=25000)
        for _ in range(60):
            pg.wait_for_selector("#s-idk, .opt[data-i]:not(:disabled), #s-next, .gains", timeout=10000)
            assert not pg.query_selector(".gains"), "the session ended before a typed exercise came"
            if pg.query_selector("#s-idk"):
                pg.click("#s-idk")
                pg.wait_for_selector(".verdict.no", timeout=10000)
                assert pg.inner_text(".verdict h3").strip() == "The answer", pg.inner_text(".verdict")
                break
            if pg.query_selector("#s-next"):
                _go_on(pg)
            else:
                pg.click(".opt[data-i]:not(:disabled)")
                pg.wait_for_selector("#s-next", timeout=10000)
        else:
            raise AssertionError("no typed exercise came to say \"I don't know\" to")
        pg.evaluate("""(n) => fetch('/api/settings', { method: 'PUT', headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ new_per_day: n }) }).then((r) => r.status)""", per_day)
        # 3b) a card set aside. In a session, a card just answered wrong is set aside from its verdict, by keyboard, with a
        #     note: the session moves on and does not ask it again (not as "once more", not as a second look). It is in
        #     the list under Progress with its note, counted on its course in the Library and marked on its unit's page;
        #     "Bring back" puts it back exactly as it was. A unit's page sets a card aside too.
        posted: list[dict] = []              # every answer the page sends, in order

        def answers(req):
            if req.method == "POST" and urlparse(req.url).path == "/api/answer":
                posted.append(json.loads(req.post_data or "{}"))

        export = "fetch('/api/export').then((r) => r.json())"
        pg.on("request", answers)
        pg.goto(BASE + "/study", wait_until="load", timeout=25000)
        pg.wait_for_selector(".session", timeout=10000)
        aside_item, at, after, note = None, 0, 0, "The answer looks wrong to me"
        for _ in range(120):
            pg.wait_for_selector("#s-next, .opt[data-i]:not(:disabled), #s-in:not(:disabled), #s-bank .tile:not(:disabled), .gains", timeout=10000)
            if pg.query_selector(".gains") or after >= 8:
                break
            if pg.query_selector(".foot > .verdict"):
                assert pg.query_selector(".foot .aside-open"), "a marked answer does not offer to set the card aside"
                if aside_item is None and pg.query_selector(".verdict.no"):
                    aside_item, at = posted[-1]["item"], len(posted)
                    card = pg.evaluate(export)["cards"][aside_item]              # as the answer just given left it
                    pg.wait_for_timeout(500)                                      # (the sheet has come to rest)
                    where = pg.evaluate("document.querySelector('#s-next').getBoundingClientRect().bottom")
                    assert pg.evaluate("document.activeElement.id") == "s-next"
                    pg.keyboard.press("Tab")                                      # the control is the next stop after Continue
                    if pg.evaluate("document.activeElement.classList.contains('undo-open')"):
                        pg.keyboard.press("Tab")                                  # (after "Undo this answer", above it: undo.js)
                    assert pg.evaluate("document.activeElement.classList.contains('aside-open')"), "the control is not reached by Tab"
                    pg.keyboard.press("Enter")
                    pg.wait_for_selector("#aside-note:focus", timeout=5000)
                    assert abs(pg.evaluate("document.querySelector('#s-next').getBoundingClientRect().bottom") - where) < 1, "Continue moved when the form opened"
                    pg.keyboard.press("Escape")                                   # Cancel by keyboard: closed, the focus back
                    assert not pg.query_selector(".aside-form") and pg.evaluate("document.activeElement.classList.contains('aside-open')")
                    pg.keyboard.press("Enter")
                    pg.wait_for_selector("#aside-note:focus", timeout=5000)
                    pg.keyboard.type(note)
                    pg.keyboard.press("Enter")
                    pg.wait_for_function("() => !document.querySelector('.aside-form')", timeout=10000)      # the session has moved on
                    continue
                after += aside_item is not None
                _go_on(pg)
            elif pg.query_selector("#s-next"):
                _go_on(pg)
            elif pg.query_selector(".opt[data-i]:not(:disabled)"):
                pg.click(".opt[data-i]:not(:disabled)")
                pg.wait_for_selector(".foot > .verdict", timeout=5000)
            elif pg.query_selector("#s-in:not(:disabled)"):
                pg.fill("#s-in", "test")
                pg.click("#s-check")
                pg.wait_for_selector(".foot > .verdict", timeout=5000)
            else:                                                                 # a sentence to build from tiles: any order will do
                for _tile in range(pg.locator("#s-bank .tile").count()):
                    pg.click("#s-bank .tile:not(:disabled)")
                pg.click("#s-check")
                pg.wait_for_selector(".foot > .verdict", timeout=5000)
        pg.remove_listener("request", answers)
        assert aside_item, "no answer of the session was wrong, so nothing was set aside"
        assert after >= 3 or pg.query_selector(".gains"), "the session did not go on after the card was set aside"
        assert aside_item not in [a.get("item") for a in posted[at:]], "the card set aside was asked again in the same session"
        saved = pg.evaluate(export)
        assert saved["aside"][aside_item]["note"] == note and saved["cards"][aside_item] == card, "the card's own data changed when it was set aside"
        # the list, under Progress: what the card asks and the note (the list never prints the card's id, which can spell its answer)
        pg.goto(BASE + "/library", wait_until="load", timeout=25000)
        pg.wait_for_selector(".aside-n", timeout=10000)
        assert pg.inner_text(".aside-n").strip() == "1 set aside", pg.inner_text(".aside-n")
        pg.click(".aside-n")
        pg.wait_for_selector("#aside-panel [data-back]", timeout=10000)
        panel = pg.inner_text("#aside-panel")
        assert note in panel and aside_item not in panel and pg.locator("#aside-panel .rw").count() == 1, panel
        pg.click("#aside-copy")                                                   # as plain text, on this device
        pg.wait_for_selector(".toast:has-text('The list')", timeout=5000)
        # its unit's page marks it, and brings it back; then sets it aside again from there, and the list brings it back
        unit = pg.evaluate("""async (item) => { const ov = await (await fetch('/api/overview')).json();
          for (const c of ov.courses.filter((x) => x.aside > 0)) for (const u of c.units.filter((x) => x.aside > 0)) {
            const d = await (await fetch(`/api/unit?course=${c.id}&unit=${u.id}`)).json();
            if (d.items.some((it) => it.id === item && it.aside)) return `/library?course=${c.id}&unit=${u.id}`; }
          return ''; }""", aside_item)
        assert unit, "the card set aside is not marked on its unit's page"
        pg.goto(BASE + unit, wait_until="load", timeout=25000)
        pg.wait_for_selector(f"table.items [data-back='{aside_item}']", timeout=10000)
        assert pg.locator("table.items tr.is-aside").count() == 1 and pg.locator("table.items [data-aside]").count() >= 3
        pg.click(f"table.items [data-back='{aside_item}']")
        pg.wait_for_selector(f"table.items [data-aside='{aside_item}']", timeout=10000)
        back = pg.evaluate(export)
        assert back["aside"] == {} and back["cards"][aside_item] == card, "bringing the card back did not leave it as it was"
        pg.click(f"table.items [data-aside='{aside_item}']")
        pg.wait_for_selector(".aside-tr #aside-note:focus", timeout=5000)
        pg.keyboard.type("from its unit")
        pg.keyboard.press("Enter")
        pg.wait_for_selector(f"table.items [data-back='{aside_item}']", timeout=10000)
        pg.goto(BASE + "/progress?show=aside", wait_until="load", timeout=25000)
        pg.wait_for_selector("#aside-panel [data-back]", timeout=10000)
        assert "from its unit" in pg.inner_text("#aside-panel")
        pg.click("#aside-panel [data-back]")
        pg.wait_for_selector("#aside-panel .aside-none", timeout=10000)           # an empty list says so, in a line
        assert "No cards are set aside." in pg.inner_text("#aside-panel")
        back = pg.evaluate(export)
        assert back["aside"] == {} and back["cards"][aside_item] == card

        # 4) every other page renders
        for path, sel in (("/library", ".course"), ("/tests", "[data-test]"), ("/progress", ".stats")):
            pg.goto(BASE + path, wait_until="load", timeout=25000)
            pg.wait_for_selector(sel, timeout=10000)
            if path == "/progress":           # Settings names the voice each language is spoken with: the local one
                # (the row is drawn again when the device's voices arrive: wait for the names, not for a set time)
                pg.wait_for_function("() => /Local /.test((document.querySelector('#voices-row') || {}).textContent || '')", timeout=10000)
                voices = pg.inner_text("#voices-row")
                assert "Local " in voices and "Remote" not in voices, f"Settings does not name the local voice: {voices}"
                # the backup button says what its file leaves out, and whether one was ever downloaded here
                backup = pg.inner_text("#set-exp >> xpath=..")
                assert "Books you have imported are not in that file" in backup and "not downloaded a backup" in backup, backup
                unnamed = pg.evaluate("ids => ids.filter((id) => !document.getElementById(id).labels.length)",
                                      ["set-new", "set-size", "set-ret", "set-audio", "set-hand"])
                assert not unnamed, f"a setting has no label: {unnamed}"
                # new items a day per course (tests.js): each number box is named by its course
                pg.wait_for_function("() => { const el = document.getElementById('pace-rows'); return el && (el.hidden || el.querySelector('input')); }", timeout=10000)
                assert pg.evaluate("[...document.querySelectorAll('#pace-rows input')].every((i) => i.labels.length)")
            if path == "/library":            # what is not being studied is a ledger: a line each, Start, details in place
                assert pg.query_selector(".rows.tight [data-enroll]"), "a course that is not being studied cannot be started"
                more = pg.locator(".rows.tight .rw-more").first
                assert more.get_attribute("aria-expanded") == "false"
                body = "#" + more.get_attribute("aria-controls")
                assert not pg.is_visible(body), "a ledger line's details are open before they are asked for"
                more.click()
                pg.wait_for_selector(f"{body} details.units", state="visible", timeout=5000)
                assert more.get_attribute("aria-expanded") == "true"
            if path == "/tests":              # one line per test; with a single exam its readiness list starts open
                assert pg.query_selector(".rw.test [data-test]"), "the tests are not listed as lines"
                assert pg.is_visible(".rw.test .ready"), "the one exam's readiness list is not shown"
            if path == "/tests" and pg.query_selector("[data-ldrill]"):       # a language drill: choose, start, answer one
                pg.click("[data-ldrill]")
                pg.wait_for_selector("#d-go", timeout=10000)
                pg.click("#d-go")
                pg.wait_for_selector("#d-in", timeout=10000)
                pg.fill("#d-in", "test")
                pg.click("#d-check")
                pg.wait_for_selector(".verdict", timeout=5000)

        # 4a) Search (learned.js): "/" from any page opens the Library's box; a word is found, in a ledger, with its state;
        # "Open in its unit" marks its line there. Progress gives the reviews, the time and the courses' standing.
        pg.goto(BASE + "/", wait_until="load", timeout=25000)
        pg.wait_for_selector(".home .today", timeout=10000)
        pg.keyboard.press("/")
        pg.wait_for_selector("#find-q:focus", timeout=10000)
        pg.keyboard.type("h")
        pg.wait_for_function("() => /at least two/.test(document.querySelector('#find-say').textContent)", timeout=5000)
        pg.keyboard.type("ola")
        pg.wait_for_selector(".rows.hits .rw", timeout=10000)
        assert "q=hola" in pg.url, pg.url
        first = pg.inner_text(".rows.hits .rw")
        assert "hola" in first.lower() and re.search(r"Not met|Learning|Known|Mastered|Set aside", first), first
        pg.fill("#find-q", "zzqqxxnothing")
        pg.wait_for_function("() => /Nothing in your courses matches/.test(document.querySelector('#find-say').textContent)", timeout=5000)
        assert not pg.query_selector(".rows.hits")
        pg.fill("#find-q", "hola")
        pg.wait_for_selector(".rows.hits .rw a.btn", timeout=10000)
        pg.click(".rows.hits .rw a.btn")
        pg.wait_for_selector("table.items tr.is-hit", timeout=10000)
        pg.go_back()
        pg.wait_for_selector(".rows.hits .rw", timeout=10000)                 # Back returns to the results
        pg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        pg.wait_for_selector("#standing-panel .st-time", timeout=10000)
        st_text = pg.inner_text("#standing-panel")
        assert "Reviews right, 30 days" in st_text and "right in three or more sessions" in st_text and "this week" in st_text, st_text

        # 4b) Help (help.js): opened from its link, the contents go to a section, Back returns; "/" stays the browser's
        pg.click("#view .foot-note a[href='/help']")
        pg.wait_for_selector("#help-top", timeout=10000)
        pg.click(".help-toc a[href='#help-backups']")
        pg.wait_for_function("() => document.activeElement && document.activeElement.id === 'help-backups-h'", timeout=5000)
        assert pg.url.endswith("/help#help-backups") and pg.evaluate("window.scrollY") > 200, pg.url
        assert "nereid_state.json" in pg.inner_text("#help-backups")
        pg.keyboard.press("/")
        assert pg.url.endswith("/help#help-backups"), "/ left the help page"
        pg.go_back()
        pg.wait_for_selector("#help-top", timeout=10000)
        assert pg.url.endswith("/help") and pg.evaluate("window.scrollY") < 50, pg.url
        pg.go_back()
        pg.wait_for_selector("#standing-panel", timeout=10000)                    # back where it was opened from

        # 4b) Play: the five games are listed; a port run (always there) starts, grades a typed answer and stops
        pg.goto(BASE + "/play", wait_until="load", timeout=25000)
        pg.wait_for_selector(".play .game", timeout=10000)
        assert len(pg.query_selector_all(".play > .game")) == 5, "the Play page does not list five games"
        pg.click("[data-start='ports']")
        pg.wait_for_selector("#g-in", timeout=10000)
        pg.fill("#g-in", "22")
        pg.click("#g-check")
        pg.wait_for_selector(".verdict", timeout=5000)
        pg.click("#g-exit")
        pg.wait_for_selector(".play .game", timeout=10000)

        # 4c) a contrast set (contrast.py, contrast.js), then recall from a blank page (recall.py, recall.js), on a unit of
        #     Spanish A1 met in full: the set is practised from the unit's page and ends side by side; the recall is typed,
        #     two points ticked, the rest brought forward, and the unit's page says how it went. Nothing is graded.
        cut = pg.evaluate("""async () => {
          const post = (p, b) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) });
          const st = await (await fetch('/api/export')).json();
          const now = Date.now() / 1000;
          const ids = ['es-02-c3', 'es-17-c2', ...(await (await fetch('/api/unit?course=spanish-a1&unit=es-07')).json()).items.map((x) => x.id)];
          for (const id of ids) st.cards[id] = { s: 20, d: 5, due: now + 6 * 86400, last: now - 10 * 86400, reps: 4, lapses: 0, seen: now - 30 * 86400, ok: 4 };
          return [(await post('/api/import', st)).status, ids];
        }""")
        assert cut[0] == 200, f"could not prepare the unit: {cut[0]}"
        pg.goto(BASE + "/library?course=spanish-a1&unit=es-07", wait_until="load", timeout=25000)
        pg.wait_for_selector("tr[data-item='es-07-c3'] .cs-line a", timeout=10000)
        assert "Often confused with" in pg.inner_text("tr[data-item='es-07-c3'] .cs-line")
        pg.click("tr[data-item='es-07-c3'] .cs-line a")
        asked = 0
        for _ in range(40):
            pg.wait_for_selector(".opt[data-i]:not(:disabled), #s-next, .gains", timeout=10000)
            if pg.query_selector(".cs-card"):
                break
            if pg.query_selector(".opt[data-i]:not(:disabled)"):
                opts = [o.strip().split("\n")[-1].lower() for o in pg.locator(".opt[data-i]").all_inner_texts()]
                assert set(opts) == {"es", "está"}, opts       # the other members' answers, nothing else
                where = any(w in pg.inner_text(".ex") for w in ("Madrid", "sofá"))      # (es-07-c3, es-17-c2: a place)
                pg.click(f".opt[data-i] >> nth={opts.index('está' if where else 'es')}")
                pg.wait_for_selector(".verdict", timeout=5000)
                asked += 1
            _go_on(pg)
        assert asked == 4 and pg.query_selector(".cs-card"), "the contrast set was not asked back to back and shown side by side"
        assert "What tells them apart" in pg.inner_text(".cs-card") and pg.locator(".cs-m").count() == 4
        _go_on(pg)
        pg.wait_for_selector(".gains", timeout=10000)
        assert "Practice complete" in pg.inner_text(".summary h1")
        after = pg.evaluate("async () => (await fetch('/api/export')).json()")
        assert all(after["cards"][i]["due"] > time.time() + 5 * 86400 for i in cut[1]), "contrast practice moved a card"
        pg.goto(BASE + "/library?course=spanish-a1&unit=es-07", wait_until="load", timeout=25000)
        pg.wait_for_selector("#rc-line a", timeout=10000)
        pg.click("#rc-line a")
        pg.wait_for_selector("#rc-text:focus", timeout=10000)
        assert "Nothing is checked" in pg.inner_text(".rc-write") and "not saved" in pg.inner_text(".rc-write")
        pg.keyboard.type("estar for where things are, ser for what they are; hay")
        pg.click("#rc-done")
        pg.wait_for_selector(".rc-list [data-p]", timeout=10000)
        assert pg.get_attribute("#rc-text", "readonly") is not None and "hay" in pg.input_value("#rc-text")
        points = pg.eval_on_selector_all(".rc-list [data-p]", "els => els.map((e) => e.dataset.p)")
        pg.check(f".rc-list [data-p='{points[0]}']")
        pg.check(f".rc-list [data-p='{points[1]}']")
        pg.click("#rc-mark")
        pg.wait_for_selector("#rc-fwd", timeout=10000)
        assert f"You had 2 of {len(points)} points." in pg.inner_text("#rc-next")
        pg.click("#rc-fwd")
        pg.wait_for_function("() => /will come up in today/.test(document.querySelector('#rc-next').textContent)", timeout=10000)
        after = pg.evaluate("async () => (await fetch('/api/export')).json()")
        moved = {i for i in cut[1] if after["cards"][i]["due"] <= time.time() + 60}
        assert moved == set(points[2:]), (moved, points)           # the points left unticked, and only those
        assert all(after["cards"][i]["s"] == 20 and after["cards"][i]["reps"] == 4 for i in moved), "a card's memory changed"
        rec = after["recall"]["units"]["spanish-a1/es-07"]
        assert rec["had"] == 2 and rec["of"] == len(points) and "hay" not in json.dumps(after["recall"]), "the text was kept"
        pg.goto(BASE + "/library?course=spanish-a1&unit=es-07", wait_until="load", timeout=25000)
        pg.wait_for_selector("#rc-line", timeout=10000)
        assert f"Recalled today: 2 of {len(points)} points." in pg.inner_text("#rc-line"), pg.inner_text("#rc-line")
        # 4c) language practice on Play: a studied conversation put back (one line the same as the original, one
        #     different and marked "Mine means the same"), a short review by ear in Spanish (local voices), and the
        #     "no voice" message for Korean (only a remote Korean voice here)
        talk, es_words, ko_words = _lang_ids()
        status = pg.evaluate("""async ([talk, es, ko]) => {
          const st = await (await fetch('/api/export')).json();
          const now = Date.now() / 1000;
          const card = (s) => ({ s, d: 5, due: now + 20 * 86400, last: now - 5 * 86400, reps: 4, lapses: 0, seen: now - 40 * 86400, ok: 4 });
          st.settings.courses = [...new Set([...st.settings.courses, 'spanish-talk', 'korean-a1'])];
          st.cards[talk] = card(6);
          for (const id of [...es, ...ko]) st.cards[id] = card(40);
          return (await fetch('/api/import', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(st) })).status;
        }""", [talk["id"], es_words, ko_words])
        assert status == 200, f"could not prepare language practice: {status}"
        pg.goto(BASE + "/play", wait_until="load", timeout=25000)
        pg.wait_for_selector(".lp-play #lp-go", timeout=10000)
        assert len(pg.query_selector_all(".play > .game")) == 5 and len(pg.query_selector_all(".lp-play .game")) == 2
        pg.select_option("#lp-conv", talk["id"])
        pg.click("#lp-go")
        pg.wait_for_selector("#lp-in", timeout=10000)
        assert pg.inner_text("#lp-l1").strip() == talk["lines"][0]["l1"], "the first line was not asked in English"
        pg.fill("#lp-in", talk["lines"][0]["l2"])
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".verdict.ok", timeout=10000)
        assert "The same as the original" in pg.inner_text(".verdict") and not pg.query_selector("#lp-mine")
        pg.click("#lp-next")
        pg.wait_for_selector("#lp-in:not(:disabled)", timeout=10000)
        assert talk["lines"][0]["l2"] in pg.inner_text(".lp-before"), "the line before is not shown in the language"
        pg.fill("#lp-in", "Sí. Hola, ¿qué pasa contigo?")
        pg.click("#lp-check")
        pg.wait_for_selector(".verdict.lp-diff", timeout=10000)
        text = pg.inner_text(".verdict")
        assert "Different from the original" in text and "wrong" not in text.lower() and pg.query_selector(".lp-w.dif"), text
        pg.click("#lp-mine")
        pg.wait_for_function("() => /Marked: yours means the same/.test(document.querySelector('.verdict').innerText)", timeout=10000)
        pg.click("#lp-exit")
        pg.wait_for_selector(".lp-play #lp-ear-go", timeout=10000)
        pg.select_option("#lp-ear-lang", "ko")
        pg.wait_for_selector(".lp-novoice", timeout=5000)
        assert "Review by ear needs a Korean voice" in pg.inner_text(".lp-novoice") and pg.is_disabled("#lp-ear-go")
        pg.select_option("#lp-ear-lang", "es")
        pg.select_option("#lp-ear-size", "10")
        assert not pg.is_disabled("#lp-ear-go") and not pg.query_selector(".lp-novoice")
        heard_from = len(said)
        pg.click("#lp-ear-go")
        pg.wait_for_selector("#lp-ear", timeout=10000)
        pg.keyboard.press("2")                                # "Not yet" for the first item
        pg.wait_for_function("() => /^2 of /.test((document.querySelector('#lp-status') || {}).textContent || '')", timeout=20000)
        pg.click("#lp-exit")
        pg.wait_for_selector(".lp-end .g-missed", timeout=10000)
        assert "Not yet: look at these" in pg.inner_text(".lp-end"), pg.inner_text(".lp-end")
        assert len(said) - heard_from >= 3, "review by ear spoke too little"
        assert {name for name, _ in spoken[heard_from:]} <= {"Local en-GB", "Local es-ES", "Local es-MX"}, spoken[heard_from:]
        pg.click("#lp-done")
        pg.wait_for_selector(".play .game", timeout=10000)

        # 5) Read: a dictionary lookup, then a PDF (through the vendored pdf.js and its worker) and an EPUB
        #    imported, opened and a word tapped — all of it with the outside world blocked.
        pg.goto(BASE + "/read?tab=dict", wait_until="load", timeout=25000)
        pg.fill("#dq", "dímelo")
        pg.wait_for_selector(".dict-row", timeout=10000)
        pg.click(".dict-row")
        pg.wait_for_selector(".lookup .lk-senses", timeout=10000)
        assert "decir" in pg.inner_text(".lookup"), "dímelo did not lead to decir"
        for name, data in (("cuento.pdf", _pdf(STORY)), ("cuento.epub", _epub(STORY))):
            pg.goto(BASE + "/read", wait_until="load", timeout=25000)
            pg.wait_for_selector("#rb-file", state="attached", timeout=10000)
            mime = "application/pdf" if name.endswith(".pdf") else "application/epub+zip"
            pg.set_input_files("#rb-file", files=[{"name": name, "mimeType": mime, "buffer": data}])
            pg.wait_for_selector("#rd .w", timeout=30000)
            pg.locator("#rd .w", has_text="casas").first.click()
            pg.wait_for_selector(".lookup .lk-senses", timeout=10000)
            assert "casa" in pg.inner_text(".lookup .lk-path"), f"{name}: casas did not lead to casa"
        # a word is reached by keyboard: the text is one tab stop (the word last tapped), the arrows move from word to
        # word, Enter looks one up as a tap does
        assert pg.locator("#rd .w[tabindex='0']").count() == 1, "the words of a page are not one tab stop"
        pg.focus("#rd .w[tabindex='0']")
        was = pg.evaluate("document.activeElement.textContent")
        pg.keyboard.press("ArrowRight")
        assert pg.evaluate("(w) => document.activeElement.classList.contains('w') && document.activeElement.textContent !== w", was), \
            "the arrow key did not move to the next word"
        pg.keyboard.press("Enter")
        pg.wait_for_function("() => document.activeElement.classList.contains('on')", timeout=10000)
        assert not pg.evaluate("window.__epubRan"), "a script inside an EPUB ran"
        # old plain-text encodings, each with the markup its source wraps it in: a Korean book in EUC-KR, a French one
        # in windows-1252 inside a Gutenberg wrapper, a Japanese one in Shift_JIS with Aozora Bunko markup, a Chinese
        # one in GB18030. Decoded, cut into words, looked up.
        for name, lang, data, tap, want in (
                ("ko.txt", "ko", KO_STORY.encode("euc-kr"), "먹었어요", "먹다"),
                ("fr.txt", "fr", FR_STORY.encode("cp1252"), "allons", "aller"),
                ("neko.txt", "ja", AOZORA, "食べました", "polite past"),
                ("shu.txt", "zh", HANZI, "图书馆", "library")):
            pg.goto(BASE + "/read", wait_until="load", timeout=25000)
            pg.wait_for_selector("#rb-file", state="attached", timeout=10000)
            pg.select_option("#rb-lang", lang)
            pg.set_input_files("#rb-file", files=[{"name": name, "mimeType": "text/plain", "buffer": data}])
            pg.wait_for_selector("#rd .w", timeout=30000)
            page_text = pg.inner_text("#rd")
            assert "GUTENBERG" not in page_text, f"{name}: the Gutenberg licence was left in"
            assert "《" not in page_text and "［＃" not in page_text and "底本" not in page_text and "記号" not in page_text, page_text
            if lang in ("ja", "zh"):
                assert ("吾輩は猫である。" in page_text) if lang == "ja" else ("图书馆" in page_text), page_text
            pg.locator("#rd .w", has_text=tap).first.click()
            pg.wait_for_selector(".lookup .lk-senses", timeout=10000)
            if lang == "ko":                  # only a remote Korean voice exists: silent, and the card says why (once)
                assert "No Korean voice is installed" in pg.inner_text(".lookup .lk-note"), pg.inner_text(".lookup")
                assert not pg.query_selector(".lookup [data-say]"), "a Korean word offers audio with no local voice"
            where = ".lookup .lk-path" if lang in ("ko", "fr") else ".lookup"
            assert want in pg.inner_text(where), f"{name}: {tap} gave {pg.inner_text('.lookup')}"
        # Notepad's "Unicode" (UTF-16 with its mark, and without one) and UTF-8 with a mark read as the text they are
        # (QA P2R-1); a Word file, a Kindle book, an RTF, binary noise and a damaged PDF are refused, said in plain
        # words, and nothing is stored (QA P2R-2, P2R-6)
        for name, data in (("fr16.txt", FR_STORY.encode("utf-16")), ("fr16be.txt", FR_STORY.encode("utf-16-be")),
                           ("fr8.txt", b"\xef\xbb\xbf" + FR_STORY.encode("utf-8"))):
            pg.goto(BASE + "/read", wait_until="load", timeout=25000)
            pg.wait_for_selector("#rb-file", state="attached", timeout=10000)
            pg.select_option("#rb-lang", "fr")
            pg.set_input_files("#rb-file", files=[{"name": name, "mimeType": "text/plain", "buffer": data}])
            pg.wait_for_selector("#rd .w", timeout=30000)
            page_text = pg.inner_text("#rd")
            assert "allons" in page_text and "ÿþ" not in page_text and "﻿" not in page_text and "ï»¿" not in page_text, page_text[:200]
        docx = io.BytesIO()
        with zipfile.ZipFile(docx, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>" * 50)
            z.writestr("word/document.xml", "<w:document>" + FR_STORY + "</w:document>")
        for name, data, says in (("lettre.docx", docx.getvalue(), "not an EPUB"),
                                 ("lettre.txt", docx.getvalue(), "not an EPUB"),
                                 ("roman.mobi", b"\0" * 60 + b"BOOKMOBI" + bytes(range(256)) * 4, "Kindle"),
                                 ("note.rtf", b"{\\rtf1\\ansi " + FR_STORY.encode("cp1252") + b"}", "RTF"),
                                 ("old.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(range(256)) * 4, ".doc"),
                                 ("noise.bin", bytes(range(256)) * 8, "does not read as text"),
                                 ("broken.pdf", b"%PDF-1.4\n" + b"this is not a pdf body " * 20, "PDF is damaged")):
            had = len(pg.evaluate("() => fetch('/api/books').then((r) => r.json())")["books"])
            pg.goto(BASE + "/read", wait_until="load", timeout=25000)
            pg.wait_for_selector("#rb-file", state="attached", timeout=10000)
            pg.select_option("#rb-lang", "fr")
            pg.set_input_files("#rb-file", files=[{"name": name, "mimeType": "application/octet-stream", "buffer": data}])
            pg.wait_for_function("(s) => document.querySelector('#rb-msg').textContent.includes(s)", arg=says, timeout=30000)
            msg = pg.inner_text("#rb-msg")
            assert "then add that" in msg, f"{name}: {msg}"
            assert len(pg.evaluate("() => fetch('/api/books').then((r) => r.json())")["books"]) == had, f"{name} was stored"

        # 6) settings: holiday mode freezes the streak and the home page says so; ending it brings today's work back
        pg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        pg.wait_for_selector("#set-hol", timeout=10000)
        assert not pg.query_selector("#set-sect") and not pg.query_selector("#set-tell"), "a setting of the old game is still offered"
        pg.click("#set-hol")
        pg.wait_for_selector("#set-hol:has-text('End the holiday')", timeout=10000)
        pg.goto(BASE + "/", wait_until="load", timeout=25000)
        pg.wait_for_selector("[data-act='end-holiday']", timeout=10000)
        pg.click("[data-act='end-holiday']")
        pg.wait_for_selector("[data-act='end-holiday']", state="detached", timeout=10000)     # the holiday ended
        pg.wait_for_selector(".home .today", timeout=10000)
        # the page's old address still opens it
        pg.goto(BASE + "/trials", wait_until="load", timeout=25000)
        pg.wait_for_selector("[data-test]", timeout=10000)

        # 6b) a listening conversation: heard line by line with a local voice, in order, the text hidden until
        # the questions are answered. (The words of the first four Spanish units are marked as met, as a
        # learner who reached unit 4 would have them: a conversation is only offered when its words are known.)
        status = pg.evaluate("""async () => {
          const post = (p, b) => fetch(p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) });
          await post('/api/enroll', { course: 'spanish', on: true });
          await post('/api/enroll', { course: 'spanish-listen', on: true });
          const st = await (await fetch('/api/export')).json();
          const now = Date.now() / 1000;
          for (const u of ['es-01', 'es-02', 'es-03', 'es-04']) {
            const d = await (await fetch('/api/unit?course=spanish-a1&unit=' + u)).json();
            for (const it of d.items) st.cards[it.id] = { s: 30, d: 5, due: now + 20 * 86400, last: now - 86400, reps: 3, lapses: 0, seen: now - 5 * 86400, ok: 3 };
          }
          return (await post('/api/import', st)).status;
        }""")
        assert status == 200, f"could not prepare the listening step: {status}"
        pg.goto(BASE + "/library", wait_until="load", timeout=25000)
        pg.wait_for_selector("[data-addon='spanish-listen'][aria-checked='true']", timeout=10000)
        assert "Listening" in pg.inner_text(".addons"), "the Library does not name the Listening add-on"
        pg.goto(BASE + "/study?course=spanish-listen", wait_until="load", timeout=25000)
        pg.wait_for_selector("#ls-go, #s-next", timeout=10000)
        if not pg.query_selector("#ls-go"):
            pg.click("#s-next")                   # the unit's notes come first
        pg.wait_for_selector("#ls-go", timeout=10000)
        before = len(said)
        pg.click("#ls-go")
        pg.wait_for_selector(".ls-who", timeout=5000)
        assert not pg.query_selector(".ls-text"), "the text is on the page during the first listen"
        pg.wait_for_selector("#ls-next:not([disabled])", timeout=20000)
        lines = said[before:]
        assert len(lines) >= 4 and all(lines), f"the conversation was not spoken line by line: {lines}"
        assert all(local for _, local in spoken[before:]), "a conversation line was spoken with a voice that is not on the device"
        assert not pg.query_selector(".ls-text") and lines[0] not in pg.inner_text(".ex"), "the text was shown before the questions"
        pg.click("#ls-next")
        for _ in range(30):
            pg.wait_for_selector(".opt:not(:disabled), #s-next, #ls-next, .ls-open", timeout=10000)
            if pg.query_selector(".ls-open"):
                break
            assert not pg.query_selector(".ls-text"), "the text is on the page before every question is answered"
            nxt = pg.query_selector("#s-next")
            if nxt:
                nxt.click()
                # this very button must be gone before anything else is pressed: the last one ("See the text")
                # waits for the server, and a second press on the stale button would hang
                pg.wait_for_function("b => !b.isConnected", arg=nxt, timeout=10000)
            elif pg.query_selector(".ls-ahead"):
                pg.click("#ls-next")              # the second listen: straight on to the detail questions
            elif pg.query_selector(".opt[data-step]"):
                for o in pg.query_selector_all(".opt[data-step]"):
                    o.click()
                pg.click("#s-check")
                pg.wait_for_selector("#s-next", timeout=10000)      # the verdict, before anything else is pressed
            else:
                pg.click(".opt[data-i]:not(:disabled)")
                pg.wait_for_selector("#s-next", timeout=10000)
            pg.wait_for_timeout(60)
        pg.wait_for_selector(".ls-open .ls-text", timeout=10000)     # revealed only now
        shown = [t.strip() for t in pg.locator(".ls-text .ls-line .l2").all_inner_texts()]
        assert shown == lines[:len(shown)] and len(shown) == len(set(lines)), f"the lines spoken are not the transcript, in order: {lines} / {shown}"
        assert pg.query_selector(".ls-marks li"), "the answers are not shown with the transcript"
        cast = {name for name, _ in spoken[before:]}
        assert cast == {"Local es-ES", "Local es-MX"}, f"two speakers were not given the two local voices: {cast}"

        # 6c) say it with them (from the transcript): each line is spoken with a local voice, the line is on the
        # page, then comes a silence to say it in (the page says whose turn it is) before the next line. Pause holds
        # it, Replay says the line again. Nothing listens, and the step asks the server for nothing at all.
        saved = "fetch('/api/export').then((r) => r.json()).then((s) => JSON.stringify(s))"
        state_before = pg.evaluate(saved)
        asked: list[str] = []

        def note(req):
            if "/api/" in req.url:
                asked.append(f"{req.method} {urlparse(req.url).path}")

        # the transcript cuts its lines into words for lookup (POST /api/dict/segment) as it opens; let that finish
        # first, so only what the say-it step itself asks is counted
        pg.wait_for_load_state("networkidle")
        pg.on("request", note)
        before = len(said)
        n = len(shown)
        # (Nothing here has to be done inside a time window. The first line is held: the voice does not finish until
        # it is paused. After that the step runs by itself, and what a silence looks like is read in one look.)
        pg.evaluate("window.smokeHold = true")
        pg.click("#ls-along")
        pg.wait_for_selector("#ls-sh[data-phase='line'][data-line='0'][data-paused='0']", timeout=10000)
        assert pg.inner_text("#ls-now .l2").strip() == shown[0] and pg.get_attribute(".ls-who.on", "data-who") == "A", "the line being said is not shown with its speaker"
        pg.click("#ls-pause")                                                                            # in mid-line
        pg.wait_for_selector("#ls-sh[data-paused='1']", timeout=5000)
        assert pg.inner_text("#ls-pause") == "Continue" and "paused" in pg.inner_text("#ls-status") and said[before:] == [shown[0]]
        pg.evaluate("window.smokeHold = false")
        pg.click("#ls-pause")                                                                            # Continue: the line again, then on
        # a silence, whichever line it follows: the learner's marker is lit, the words say so, the line is still shown, the bar runs
        silence = pg.wait_for_function("""(lines) => { const el = document.querySelector('#ls-sh'); const on = document.querySelector('.ls-who.on');
          return !!el && el.dataset.phase === 'gap' && el.dataset.paused === '0' && !!on && on.dataset.who === 'you'
            && /your turn/i.test(document.querySelector('#ls-status').textContent)
            && document.querySelector('#ls-now .l2').textContent.trim() === lines[Number(el.dataset.line)]
            && parseFloat(document.querySelector('#ls-gapbar').style.width) > 0; }""", arg=shown, timeout=30000)
        assert silence, "after a line there is no silence that says it is the learner's turn"
        pg.wait_for_selector("#ls-sh[data-phase='end']", timeout=60000)
        assert pg.inner_text("#ls-now .l2").strip() == shown[-1] and pg.inner_text("#ls-stop") == "Back to the text" and pg.inner_text("#ls-pause") == "From the top"
        count = pg.evaluate("window.smokeCount")
        pg.click("#ls-again")                                                                            # the last line once more
        pg.wait_for_function("(want) => window.smokeCount >= want && document.querySelector('#ls-sh').dataset.phase === 'end'", arg=count + 1, timeout=20000)
        heard, voices_used, times = said[before:], spoken[before:], when[before:]
        assert heard == [shown[0], *shown, shown[-1]], f"the lines were not said one by one, in order: {heard}"
        assert all(local for _, local in voices_used) and {name for name, _ in voices_used} == cast, f"the say-it step did not use the player's local voices: {voices_used}"
        gaps = [round(b - a, 2) for a, b in zip(times[1:n + 1], times[2:n + 1])]                        # from each line to the next, left to run
        assert len(gaps) == n - 1 and all(g >= 1.0 for g in gaps), f"no silence was left after a line to say it in: {gaps}"
        pg.remove_listener("request", note)
        assert not asked, f"the say-it step talked to the server: {asked}"
        assert pg.evaluate("window.smokeListened") == [], f"the app listened: {pg.evaluate('window.smokeListened')}"
        assert pg.evaluate(saved) == state_before, "the say-it step changed the saved state"
        pg.click("#ls-stop")
        pg.wait_for_selector(".ls-open .ls-text .ls-line", timeout=10000)                                # back at the text

        # 6d) "I couldn't pick the words apart": a line with words blanked. The page is not given the words (they are
        # worked out here from the transcript); typed in, they are right. Then a whole line to type. Practice: no card moves.
        pg.click("#ls-next")
        pg.wait_for_selector("[data-hard='apart']", timeout=5000)
        cards = "fetch('/api/export').then((r) => r.json()).then((s) => JSON.stringify(s.cards))"
        cards_before = pg.evaluate(cards)
        pg.click("[data-hard='apart']")
        rounds = 0
        while True:
            pg.wait_for_selector(".ls-gap:not(:disabled), #s-in:not(:disabled)", timeout=10000)
            if not pg.query_selector(".ls-gap"):
                break
            chunks = pg.evaluate("""() => { const out = ['']; document.querySelector('.ls-gapline .l2').childNodes.forEach((n) => {
              if (n.nodeType === 3) out[out.length - 1] += n.textContent; else out.push(''); }); return out; }""")
            boxes = pg.locator(".ls-gap").count()
            assert 1 <= boxes <= 3 and len(chunks) == boxes + 1, f"a gapped line has {boxes} boxes for {chunks}"
            line = next((ln for ln in shown if ln.startswith(chunks[0]) and ln.endswith(chunks[-1]) and all(c in ln for c in chunks)), None)
            assert line, f"the gapped line is not a line of the conversation: {chunks}"
            words, rest = [], line[len(chunks[0]):]
            for c in chunks[1:]:
                at = rest.index(c) if c else len(rest)
                words.append(rest[:at])
                rest = rest[at + len(c):]
            assert all(words) and not any(w in "".join(chunks).split() for w in words), f"the page shows a word it asks for: {chunks} / {words}"
            for i, w in enumerate(words):
                pg.fill(f".ls-gap >> nth={i}", w if rounds == 0 else "zzz")
            pg.click("#s-check")
            pg.wait_for_selector(".verdict.ok" if rounds == 0 else ".verdict.no", timeout=10000)          # the first round right, the next wrong
            assert pg.locator(".ls-gap:disabled").count() == boxes and pg.locator(".ls-mk.ok" if rounds == 0 else ".ls-mk.no").count() == boxes
            assert line in pg.inner_text(".verdict"), "the verdict does not give the line back"
            rounds += 1
            pg.click("#s-next")
        assert rounds >= 1, "no line was offered with gaps to fill"
        pg.fill("#s-in", "no lo sé")                                                                     # then one whole line
        pg.click("#s-check")
        pg.wait_for_selector(".verdict", timeout=10000)
        assert pg.evaluate(cards) == cards_before, "a follow-up made or moved a card"
        assert pg.evaluate("window.smokeListened") == [], f"the app listened: {pg.evaluate('window.smokeListened')}"      # the whole conversation, to here
        pg.click("#s-next")
        pg.wait_for_selector(".gains", timeout=10000)

        # 6e) Settings, Voices: the voice is a choice among the LOCAL voices; "Hear it" speaks a sample with it, and so
        # does the next thing that speaks (here the reader, after a reload). A saved voice that is not there any more,
        # or is not on the device, is passed over without a word.
        pg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        first = "#voices-row select[data-voice='es'][data-slot='a']"
        pg.wait_for_selector(first, timeout=10000)
        offered = pg.locator(f"{first} option").all_inner_texts()
        assert len(offered) == 2 and all(o.startswith("Local es-") for o in offered), f"the picker lists something other than the local voices: {offered}"
        assert pg.input_value(first) == "Local es-ES" and pg.input_value(first.replace("'a'", "'b'")) == "Local es-MX"
        pg.select_option(first, "Local es-MX")
        pg.wait_for_function("(sel) => document.querySelector(sel) && document.querySelector(sel).value === 'Local es-MX'", arg=first, timeout=5000)
        assert pg.input_value(first.replace("'a'", "'b'")) == "Local es-ES", "the two speakers were left with one voice"
        for second, want in (("0", "Local es-MX"), ("1", "Local es-ES")):
            pg.evaluate("window.smokeLast = ''")
            pg.click(f"[data-hear='es'][data-second='{second}']")
            pg.wait_for_function("() => window.smokeLast !== ''", timeout=5000)
            assert pg.evaluate("window.smokeLast") == want and said[-1].startswith("Hola"), f"Hear it spoke with {pg.evaluate('window.smokeLast')}: {said[-1]!r}"
        assert json.loads(pg.evaluate("localStorage.getItem('nereid.voices')")) == {"es": {"a": "Local es-MX"}}, "the choice was not kept on the device"

        def reader_voice() -> str:
            """Reload, look a Spanish word up in the reader, press its audio button: the voice that spoke."""
            pg.goto(BASE + "/read?tab=dict", wait_until="load", timeout=25000)
            pg.fill("#dq", "casa")
            pg.wait_for_selector(".dict-row", timeout=10000)
            pg.click(".dict-row")
            pg.wait_for_selector(".lookup [data-say]", timeout=10000)
            pg.evaluate("window.smokeLast = ''")
            pg.click(".lookup [data-say] >> nth=0")
            pg.wait_for_function("() => window.smokeLast !== ''", timeout=5000)
            return pg.evaluate("window.smokeLast")

        assert reader_voice() == "Local es-MX", "the reader did not speak with the chosen voice"
        pg.evaluate("localStorage.setItem('nereid.voices', JSON.stringify({ es: { a: 'Remote es-ES', b: 'A voice since removed' } }))")
        assert reader_voice() == "Local es-ES", "a saved voice that is not on the device was not passed over for the default"
        assert pg.evaluate("window.smokeListened") == [], f"the reader listened: {pg.evaluate('window.smokeListened')}"
        pg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        pg.wait_for_selector(first, timeout=10000)
        assert pg.input_value(first) == "Local es-ES", "a saved voice that is not on the device was shown as the choice"
        assert pg.evaluate("window.smokeListened") == [], f"Settings listened: {pg.evaluate('window.smokeListened')}"

        # 6g) reader comforts. Text size: five steps, kept on this device; the page, its "% read" and the words in view
        #     stay put, and a transcript's lines follow it. Search in the open book (a 500,000-character one: measured):
        #     accent- and case-blind, places listed with their page, a click goes there and marks the match, Next goes
        #     on; Japanese by substring. My words as a text file made on the device. The starter shelf: each Spanish
        #     text says how much of it the learner knows, worked out after the shelf is drawn.
        big = pg.evaluate("""async () => {
          const para = 'El viejo pescador miraba el mar desde la puerta de su casa. Nadie sabía su nombre en el pueblo. ';
          let text = ''; let k = 0;
          while (text.length < 500000) { text += (k % 40 === 7 ? 'Tenía el Corazón cansado. ' : '') + para + (k % 9 === 0 ? '\\n\\n' : ''); k++; }
          const r = await fetch('/api/books', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ title: 'El mar', text, lang: 'es' }) });
          const m = await import('/reader.js');
          const t0 = performance.now(); const folded = m.foldText(text); const t1 = performance.now();
          const hits = m.findIn(folded, 'CORAZON'); const t2 = performance.now();
          const want = text.split('Corazón').length - 1;
          return { id: (await r.json()).book.id, n: text.length, fold: t1 - t0, find: t2 - t1, hits: hits.at.length, want, same: folded.length === text.length };
        }""")
        assert big["same"] and big["hits"] == big["want"] > 100, big
        assert big["fold"] + big["find"] < 250, f"searching a 500,000-character book took {big['fold'] + big['find']:.0f} ms"
        print(f"  a 500,000-character book: folded in {big['fold']:.0f} ms, searched in {big['find']:.1f} ms")
        pg.evaluate("localStorage.removeItem('nereid.text-size')")
        pg.goto(BASE + f"/read?book={big['id']}", wait_until="load", timeout=25000)
        pg.wait_for_selector("#rd .w", timeout=20000)
        for k in range(3):
            pg.click("#rd-next")
            pg.wait_for_function("(n) => (document.querySelector('#rd-at') || {}).textContent?.startsWith(n)", arg=f"Page {k + 2} of", timeout=10000)
        at = pg.inner_text("#rd-at")
        size0 = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#rd')).fontSize)")
        pg.evaluate("window.scrollTo(0, 420)")
        anchor = pg.evaluate("""() => { const w = [...document.querySelectorAll('#rd .w')].find((x) => x.getBoundingClientRect().bottom > 0);
          w.id = 'smoke-anchor'; return w.getBoundingClientRect().top; }""")
        pg.click("[data-size='1']")
        pg.click("[data-size='1']")
        assert pg.is_disabled("[data-size='1']"), "the text size has more than five steps"
        size1 = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#rd')).fontSize)")
        moved = pg.evaluate("document.getElementById('smoke-anchor').getBoundingClientRect().top")
        assert size1 > size0 * 1.2 and pg.inner_text("#rd-at") == at, f"the size did not change, or the page did: {size0} {size1} {at}"
        assert abs(moved - anchor) < 4, f"the words in view moved with the new size: {anchor} -> {moved}"
        assert pg.evaluate("localStorage.getItem('nereid.text-size')") == "4", "the text size was not kept on this device"
        line = pg.evaluate("""() => { const d = document.createElement('div'); d.className = 'ls-text'; d.innerHTML = '<div class="l2">Hola</div>';
          document.body.appendChild(d); const px = parseFloat(getComputedStyle(d.firstChild).fontSize); d.remove(); return px; }""")
        assert line > 18.4 * 1.2, f"a transcript's lines do not follow the text size: {line}px"
        pg.reload(wait_until="load", timeout=25000)
        pg.wait_for_selector("#rd .w", timeout=20000)
        assert pg.inner_text("#rd-at") == at and abs(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#rd')).fontSize)") - size1) < 0.5
        pg.fill("#rd-q", "corazon")                                    # no accent, no capital
        pg.wait_for_selector(".rd-hit", timeout=10000)
        assert pg.inner_text("#rd-count").endswith("places") and "Page" in pg.inner_text(".rd-hit >> nth=0")
        assert pg.locator(".rd-hit").count() == 100, pg.locator(".rd-hit").count()
        pg.click(".rd-hit >> nth=5")
        pg.wait_for_selector("#rd-hit", timeout=10000)
        assert pg.inner_text("#rd-hit") == "Corazón" and pg.inner_text("#rd-count").startswith("6 of"), pg.inner_text("#rd-found")
        page6 = pg.inner_text("#rd-at")
        assert pg.evaluate("(() => { const r = document.getElementById('rd-hit').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; })()"), "the match is not in view"
        pg.click("#rd-fnext")
        pg.wait_for_function("() => document.querySelector('#rd-count') && document.querySelector('#rd-count').textContent.startsWith('7 of')", timeout=10000)
        pg.click("#rd-fprev")
        pg.wait_for_function("() => document.querySelector('#rd-count') && document.querySelector('#rd-count').textContent.startsWith('6 of')", timeout=10000)
        assert pg.inner_text("#rd-at") == page6 and pg.query_selector("#rd-hit")
        pg.fill("#rd-q", "zzzz")
        pg.wait_for_function("() => document.querySelector('#rd-count').textContent === 'Not in this book.'", timeout=10000)
        pg.press("#rd-q", "Escape")                                     # Escape clears the search, the keys stay in the box
        pg.wait_for_function("() => document.activeElement.id === 'rd-q' && !document.activeElement.value", timeout=10000)
        pg.keyboard.type("corazon")
        pg.wait_for_selector(".rd-hit", timeout=10000)
        pg.focus(".rd-hit >> nth=2")
        pg.keyboard.press("Enter")                                      # a place from the list: the keys go on in the text
        pg.wait_for_function("() => document.activeElement.classList.contains('w') && document.activeElement.contains(document.getElementById('rd-hit'))", timeout=10000)
        pg.goto(BASE + "/read?book=shelf:ja:niimi-gongitsune", wait_until="load", timeout=25000)
        pg.wait_for_selector("#rd .w", timeout=20000)
        pg.fill("#rd-q", "ごん")
        pg.wait_for_selector(".rd-hit", timeout=10000)
        pg.press("#rd-q", "Enter")
        pg.wait_for_selector("#rd-hit", timeout=10000)
        assert pg.inner_text("#rd-hit") == "ごん" and pg.evaluate("document.activeElement.id") == "rd-q"
        pg.evaluate("localStorage.removeItem('nereid.text-size')")
        # My words as a text file: made here (no request), tab-separated, the words still in the app
        pg.evaluate("""() => fetch('/api/words', { method: 'POST', headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ lang: 'es', word: 'casa', meaning: 'house', form: 'casas', ctx: 'Las casas del pueblo son blancas.' }) })""")
        pg.goto(BASE + "/read?tab=words", wait_until="load", timeout=25000)
        pg.wait_for_selector("#mw-file", timeout=10000)
        assert "stay here in the app" in pg.inner_text(".mw-copy")
        with pg.expect_download(timeout=10000) as dl:
            pg.click("#mw-file")
        raw = Path(dl.value.path()).read_bytes()
        assert raw.startswith(b"\xef\xbb\xbf"), "the file has no UTF-8 mark (a spreadsheet would misread accents)"
        got = raw.decode("utf-8-sig").split("\r\n")
        assert got[:3] == ["#separator:tab", "#html:false", "#columns:word\tmeaning\tsentence\tromanisation\tsaved"], got[:3]
        row = next(r.split("\t") for r in got[1:] if r.startswith("casa\t"))
        assert row[:4] == ["casa", "house", "Las casas del pueblo son blancas.", ""] and len(row[4]) == 10, row
        assert dl.value.suggested_filename.startswith("my-words-es-") and dl.value.suggested_filename.endswith(".txt")
        # the starter shelf: the shelf is drawn first, then each Spanish text says how much of it is known
        shelf_asked: list[str] = []

        def shelf_ask(req):
            if "/api/" in req.url:
                shelf_asked.append(urlparse(req.url).path)

        pg.on("request", shelf_ask)
        pg.evaluate("localStorage.setItem('nereid.starter-lang', 'es')")
        pg.goto(BASE + "/read", wait_until="load", timeout=25000)
        pg.wait_for_selector(".starter [data-known]", timeout=10000)
        took = pg.evaluate("performance.getEntriesByType('resource').filter((e) => e.name.endsWith('/api/books')).map((e) => e.duration)[0]")
        print(f"  the shelf's request took {took:.0f} ms")
        pg.wait_for_function("() => [...document.querySelectorAll('[data-stl=\"es\"] [data-known]')].filter((x) => x.textContent).length >= 3", timeout=60000)
        first_known = pg.locator("[data-stl='es'] [data-known]").first.inner_text()
        assert "you know about" in first_known and "% of its words" in first_known, first_known
        assert pg.is_visible("[data-knote='es']") and "95" in pg.inner_text("[data-knote='es']")
        assert shelf_asked.index("/api/books") < shelf_asked.index("/api/shelf/known"), shelf_asked
        pg.remove_listener("request", shelf_ask)

        # 6f) hands-on questions of the certificate courses, by day: one of each type (a table, a log, a match, a
        #     terminal) answered in a study session, the first one wrong and the rest right, every part marked with a
        #     tick or a cross and words; the terminal's prompt follows the mode. Then by night a mock that opens with
        #     one, and its review with the parts marked.
        hands_smoke(pg, errors)
        # 6g) tables from memory and an acronym list (tables.js): the /24 chart with one wrong cell, then clean; one round
        tables_smoke(pg, errors)

        # 6b) picture lessons: only a small ring sits on the paint, on the exact place. Each number is in the margin
        #     beside the painting, and its line ends on its ring, so what a number points to is never covered.
        geo = pg.evaluate("""async () => {
          const m = await import('/pictures.js');
          const box = document.createElement('div'); box.style.cssText = 'position:absolute;left:0;top:0;width:1000px'; document.body.appendChild(box);
          const pins = [[1, 20, 20], [2, 50, 50], [3, 52, 55], [4, 80, 30], [5, 48, 80]].map(([n, x, y]) => ({ n, x, y }));
          box.innerHTML = m.figure({ src: '/art/pic_body.webp', title: 'Body' }, pins);
          const drawn = () => [...box.querySelectorAll('.pic-lines .ink')].every((l) => l.hasAttribute('x2'));
          for (let i = 0; i < 100 && !drawn(); i++) await new Promise((r) => requestAnimationFrame(r));
          const art = box.querySelector('.pic-art').getBoundingClientRect(); const svg = box.querySelector('.pic-lines').getBoundingClientRect();
          const out = pins.map((p) => {
            const slot = box.querySelector(`[data-pin="${p.n}"]`).getBoundingClientRect();
            const dot = box.querySelector(`[data-dot="${p.n}"]`).getBoundingClientRect();
            const ln = box.querySelector(`[data-line="${p.n}"] .ink`);
            const cx = dot.left + dot.width / 2; const cy = dot.top + dot.height / 2;
            return { n: p.n, ring: dot.width,
              beside: slot.right <= art.left + 1 || slot.left >= art.right - 1,
              onPlace: Math.abs(cx - (art.left + art.width * p.x / 100)) < 1.5 && Math.abs(cy - (art.top + art.height * p.y / 100)) < 1.5,
              reach: Math.hypot(svg.left + Number(ln.getAttribute('x2')) - cx, svg.top + Number(ln.getAttribute('y2')) - cy) };
          });
          // no two lines on the same side cross one another
          const seg = (n) => { const l = box.querySelector(`[data-line="${n}"] .ink`); return ['x1', 'y1', 'x2', 'y2'].map((k) => Number(l.getAttribute(k))); };
          const turn = (ax, ay, bx, by, cx, cy) => Math.sign((bx - ax) * (cy - ay) - (by - ay) * (cx - ax));
          const left = (n) => !!box.querySelector(`.pic-side.l [data-pin="${n}"]`);
          let crossed = 0;
          for (const p of pins) for (const q of pins) {
            if (p.n >= q.n || left(p.n) !== left(q.n)) continue;
            const [a, b, c, d] = seg(p.n); const [e, f, g, h] = seg(q.n);
            if (turn(a, b, c, d, e, f) * turn(a, b, c, d, g, h) < 0 && turn(e, f, g, h, a, b) * turn(e, f, g, h, c, d) < 0) crossed++;
          }
          out.forEach((o) => { o.crossed = crossed; });
          box.remove(); return out;
        }""")
        assert len(geo) == 5 and all(g["beside"] for g in geo), f"a number sits on the painting, over what it names: {geo}"
        assert geo[0]["crossed"] == 0, f"two callout lines on one side cross: {geo}"
        assert all(g["onPlace"] and g["ring"] <= 20 and g["reach"] <= g["ring"] for g in geo), f"a ring or its line is off its place: {geo}"

        # 5b) every Delete in Read really deletes, as the server's own lists say (the helper once sent these as GETs).
        def words_es() -> list:
            return [w["word"] for w in pg.request.get(BASE + "/api/words?lang=es").json()["words"]]

        def mine_es(word: str) -> bool:
            r = pg.request.get(BASE + "/api/dict", params={"lang": "es", "w": word}).json()
            return any(s.get("src") == "mine" for s in r.get("senses") or [])

        def save_gato() -> None:
            pg.goto(BASE + "/read?tab=dict", wait_until="load", timeout=25000)
            pg.fill("#dq", "gato")
            pg.locator(".dict-row", has_text="gato").first.click()
            pg.wait_for_selector(".lookup [data-save]", timeout=10000)
            pg.click(".lookup [data-save] button[type=submit]")
            pg.wait_for_selector(".lookup [data-unsave]", timeout=10000)
            assert "gato" in words_es(), "saving gato did not save it"

        save_gato()                                            # the lookup card's Remove
        pg.click(".lookup [data-unsave]")
        pg.wait_for_selector(".lookup [data-save]", timeout=10000)
        assert "gato" not in words_es(), "Remove in the lookup card left gato saved"
        save_gato()                                            # My words' Delete (with its confirm)
        pg.goto(BASE + "/read?tab=words", wait_until="load", timeout=25000)
        pg.click("[data-del='gato']")
        pg.wait_for_function("() => !document.querySelector(\"[data-del='gato']\")", timeout=10000)
        assert "gato" not in words_es(), "Delete in My words left gato saved"
        pg.goto(BASE + "/read?tab=dict", wait_until="load", timeout=25000)    # your own dictionary entry
        pg.fill("#da-w", "zorpito")
        pg.fill("#da-m", "a made-up word")
        pg.click("#da button[type=submit]")
        pg.locator(".dict-row", has_text="zorpito").first.click()
        pg.wait_for_selector(".lookup [data-unmine]", timeout=10000)
        assert mine_es("zorpito"), "adding zorpito did not add it"
        pg.click(".lookup [data-unmine]")
        pg.wait_for_selector(".lookup .lk-only", timeout=10000)
        assert not mine_es("zorpito"), "Delete my meaning left zorpito in the dictionary"
        before = pg.request.get(BASE + "/api/books").json()["books"]  # a book from the shelf (with its confirm)
        assert before, "no imported book to delete"
        gone = before[0]["id"]
        pg.goto(BASE + "/read", wait_until="load", timeout=25000)
        pg.click(f"[data-del='{gone}']")
        pg.wait_for_function("(w) => !document.querySelector(`[data-del='${w}']`)", arg=gone, timeout=10000)
        after = [b["id"] for b in pg.request.get(BASE + "/api/books").json()["books"]]
        assert gone not in after and len(after) == len(before) - 1, "Delete on the shelf left the book there"

        # 7) phone width, by day (the palette follows the system setting: Clay when it is light)
        m = b.new_context(viewport={"width": 390, "height": 800}, color_scheme="light")
        m.route("**/*", gate)
        mp = m.new_page()
        mp.on("pageerror", lambda e: errors.append(f"pageerror(mobile): {e}"))
        mp.goto(BASE + "/", wait_until="load", timeout=25000)
        mp.wait_for_selector(".home .today", timeout=10000)
        assert mp.is_visible("#nav a[href='/tests']"), "the phone nav is missing"
        assert mp.get_attribute("html", "data-look") == "day", "a light system setting did not give the day palette"
        # 7b) a laptop's browser not maximised: Home never scrolls sideways, by day or by night (QA P2P-2)
        for scheme in ("light", "dark"):
            for w in (1100, 1024):
                nc = b.new_context(viewport={"width": w, "height": 900}, color_scheme=scheme)
                nc.route("**/*", gate)
                npg = nc.new_page()
                npg.on("pageerror", lambda e: errors.append(f"pageerror(narrow): {e}"))
                npg.goto(BASE + "/", wait_until="load", timeout=25000)
                npg.wait_for_selector(".home .today", timeout=10000)
                sw = npg.evaluate("() => document.documentElement.scrollWidth")
                assert sw <= w + 1, f"Home at {w} wide ({scheme}) scrolls sideways: {sw} px"
                nc.close()

        # 8) by night: a dark system setting gives Neptune (drawn once into a canvas with nothing fetched, or the
        #    owner's painting if static/art holds one); the Look choice in Settings overrides the system setting and
        #    is still there after a reload
        n = b.new_context(viewport={"width": 1280, "height": 900}, color_scheme="dark")
        n.route("**/*", gate)
        npg = n.new_page()
        npg.on("pageerror", lambda e: errors.append(f"pageerror(night): {e}"))
        npg.on("console", lambda msg: errors.append(f"console(night): {msg.text}") if msg.type == "error" else None)
        npg.goto(BASE + "/", wait_until="load", timeout=25000)
        npg.wait_for_selector(".home .today", timeout=10000)
        assert npg.get_attribute("html", "data-look") == "night", "a dark system setting did not give the night palette"
        painted = npg.evaluate("fetch('/api/overview').then((r) => r.json()).then((o) => o.home_art)")
        assert set(painted) <= {"day", "night"}, f"the overview names Home pictures that cannot exist: {painted}"
        sky = ".home .sky img.neptune.on" if "night" in painted else ".home .sky canvas.neptune.on"
        npg.wait_for_selector(sky, state="attached", timeout=20000)                             # the planet is on the page
        assert not npg.query_selector(".home .still"), "the day picture is on the night page"
        assert npg.locator("#nav .brand svg").count() == 1, "the mark is missing beside the name"
        npg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        npg.wait_for_selector("#set-look", timeout=10000)
        npg.click("#set-look [data-pick='day']")
        assert npg.get_attribute("html", "data-look") == "day", "choosing Day did not change the palette"
        npg.goto(BASE + "/", wait_until="load", timeout=25000)
        still = ".home img.still" if "day" in painted else ".home svg.still"
        npg.wait_for_selector(still, state="attached", timeout=10000)                          # the still life, remembered across a reload
        assert npg.get_attribute("html", "data-look") == "day" and not npg.query_selector(".home .sky .neptune")
        npg.goto(BASE + "/progress", wait_until="load", timeout=25000)
        npg.wait_for_selector("#set-look", timeout=10000)
        npg.click("#set-look [data-pick='auto']")
        assert npg.get_attribute("html", "data-look") == "night", "Auto did not go back to the system setting"

        # 8b) a painted Home picture: when the server says one is there (static/art/home_night.webp: here the answer is
        #     given to the page in the server's place) it is shown instead of the drawn one, from this origin only;
        #     and if the file is gone after all, the drawn planet takes its place. (No service worker in this
        #     context: the picture's request must reach the stand-in below, not the worker's own fetch.)
        pc = b.new_context(viewport={"width": 1280, "height": 900}, color_scheme="dark", service_workers="block")
        pc.route("**/*", gate)

        def says_painted(route):
            resp = route.fetch()
            ov = resp.json()
            ov["home_art"] = ["night"]
            route.fulfill(response=resp, json=ov)

        for there in (True, False):
            pp = pc.new_page()
            pp.on("pageerror", lambda e: errors.append(f"pageerror(painted): {e}"))
            pp.route("**/api/overview*", says_painted)
            if there:
                pp.route("**/art/home_night.webp", lambda route: route.fulfill(body=PIXEL, content_type="image/png"))
            else:                                 # gone, whether or not the repository holds a painting
                pp.route("**/art/home_night.webp", lambda route: route.fulfill(status=404, body=""))
            pp.goto(BASE + "/", wait_until="load", timeout=25000)
            pp.wait_for_selector(".home .today", timeout=10000)
            if there:
                pp.wait_for_selector(".home .sky img.neptune.on", state="attached", timeout=10000)
                assert not pp.query_selector(".home .sky canvas"), "the drawn planet is on the page with the painted one"
                assert pp.get_attribute(".home .sky img", "src") == "/art/home_night.webp"
            else:
                pp.wait_for_selector(".home .sky canvas.neptune.on", state="attached", timeout=20000)
                assert not pp.query_selector(".home .sky img"), "a picture that failed to load was left on the page"
            pp.close()

        # 8c) Home left open overnight, or a laptop woken from sleep: when the tab is shown again after a while (or on
        #     another day) the page is drawn again from a fresh overview; shown again at once, nothing is asked; with a
        #     search typed into the Library it is left as it is
        hc = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
        hc.route("**/*", gate)
        hp = hc.new_page()
        hp.on("pageerror", lambda e: errors.append(f"pageerror(overnight): {e}"))
        hp.clock.install()
        asked: list[str] = []
        hp.on("request", lambda r: asked.append(r.url) if "/api/overview" in r.url else None)
        hp.goto(BASE + "/", wait_until="load", timeout=25000)
        hp.wait_for_selector(".home .today", timeout=10000)
        wake = """() => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});
          document.dispatchEvent(new Event('visibilitychange'));
          Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'visible'});
          document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('focus')); }"""
        n0 = len(asked)
        hp.evaluate(wake)
        hp.wait_for_timeout(600)
        assert len(asked) == n0, f"Home asked again for a tab shown a moment later: {asked[n0:]}"
        hp.evaluate("() => document.querySelector('.home .today h1').setAttribute('data-old', '1')")
        hp.clock.fast_forward("08:00:00")
        hp.evaluate(wake)
        hp.wait_for_function("() => document.querySelector('.home .today h1') && !document.querySelector('.home .today h1[data-old]')", timeout=10000)
        assert len(asked) == n0 + 1, f"Home was not drawn again once, from a fresh overview, the next morning: {asked[n0:]}"
        hp.goto(BASE + "/library", wait_until="load", timeout=25000)
        hp.wait_for_selector("#find-q, input[type=search]", timeout=10000)
        box = "#find-q" if hp.query_selector("#find-q") else "input[type=search]"
        hp.fill(box, "hola")
        hp.evaluate("() => document.activeElement.blur()")
        n1 = len(asked)
        hp.clock.fast_forward("08:00:00")
        hp.evaluate(wake)
        hp.wait_for_timeout(600)
        assert len(asked) == n1 and hp.input_value(box) == "hola", "a search being typed was thrown away by a refresh"
        # a drill's result on /tests is a result, not the list: it is never drawn over (QA P2F-5)
        hp.goto(BASE + "/tests", wait_until="load", timeout=25000)
        hp.wait_for_selector('[data-drill="ports"]', timeout=10000)
        hp.click('[data-drill="ports"]')
        for _ in range(40):
            hp.wait_for_selector("#d-in, .opt:not([disabled]), #d-again", timeout=10000)
            if hp.query_selector("#d-again"):
                break
            if hp.query_selector("#d-in"):
                hp.fill("#d-in", "1")
                hp.click("#d-check")
            else:
                hp.click(".opt >> nth=0")
            hp.wait_for_selector("#d-next", timeout=10000)
            hp.click("#d-next")
        hp.wait_for_timeout(600)                 # (the result's own refresh)
        n2 = len(asked)
        hp.clock.fast_forward("08:00:00")
        hp.evaluate(wake)
        hp.wait_for_timeout(600)
        assert hp.query_selector("#d-again") and len(asked) == n2, "a drill's result was drawn over by a refresh"
        hc.close()
        b.close()

    assert not outside, f"the app tried to reach outside hosts: {outside[:5]}"
    remote = [name or "(the browser's default voice)" for name, local in spoken if not local]
    assert not remote, f"the app spoke with a voice that is not on the device: {remote[:5]}"
    assert len({name for name, _ in spoken}) >= 2, f"expected speech in the course and in the reader: {spoken[:5]}"
    assert not errors, f"JS errors: {errors[:5]}"
    print("smoke OK (offline: no request left the app, only local voices spoke; the browser keys from before the rename, setup and placement, home, study, the session prompts (sure or not, why, questions before a new unit), \"I don't know\", read (dictionary, PDF, EPUB, EUC-KR Korean, windows-1252 French, Shift_JIS Japanese, GB18030 Chinese, UTF-16 and UTF-8 with a mark; a Word file, a Kindle book, an RTF, an old .doc, binary noise and a damaged PDF refused), reader comforts (text size, search in a 500,000-character book, My words as a file, the known share of a starter text), library, tests, drills, progress, settings and holiday mode, search (the / key, a result opened in its unit) and the numbers on Progress, Play (a port run), a contrast set and recall from a blank page, language practice (a conversation put back, review by ear), an answer undone and given again, a card set aside in a session and brought back (the list, the Library count, its unit's page), a listening conversation with its say-it step, its gaps to fill and its whole line, the voice picker, hands-on questions (a table, a log, a match and a terminal in a study session by day, a mock opening with one by night, every part marked), the subnet chart written from memory (a wrong cell marked, then clean) and an acronym round, a picture lesson's callouts, phone, both palettes and the Look setting, a painted Home picture, a page left open drawn again and a drill's result left as it is)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
