"""The help page (/help, static/help.js) is held to the app: every name it quotes is on a button or a page, every
number it states is the constant it repeats, it says none of the banned words, links nowhere outside the app, and
every link inside it has a place to go."""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from nereid import app as appmod, engine, pace, packs, prompts, reader, standing, state, streak, listening

ROOT = Path(__file__).resolve().parents[1] / "nereid"
STATIC = ROOT / "static"
HELP = (STATIC / "help.js").read_text(encoding="utf-8")
PAGE = HELP[HELP.index("function page("):HELP.index("// Go to a part")]
client = TestClient(appmod.app)


def _names():
    """What the help quotes: nm('…') whole, nmp('…', …) as the start of a name the app completes."""
    whole = [m.group(2) for m in re.finditer(r"\bnm\((['\"])(.+?)\1\)", PAGE)]
    starts = [m.group(2) for m in re.finditer(r"\bnmp\((['\"])(.+?)\1,", PAGE)]
    return whole, starts


def _numbers() -> dict:
    body = re.search(r"export const N = \{(.*?)\n\};", HELP, re.S).group(1)
    return {k: int(v) for k, v in re.findall(r"(\w+): (\d+)", re.sub(r"//[^\n]*", "", body))}


def _text() -> str:
    """The help's own words: the page's template with every ${…} taken out (names, numbers, the server's data)."""
    s = PAGE
    while True:
        t = re.sub(r"\$\{[^{}]*\}", " ", s)
        if t == s:
            return s
        s = t


def test_the_page_and_its_script_are_served_and_kept_offline():
    assert client.get("/help").status_code == 200
    js = client.get("/help.js")
    assert js.status_code == 200 and "javascript" in js.headers["content-type"]
    sw = client.get("/sw.js").text
    assert "'/help.js'" in sw and "'/help'" in sw
    assert "from '/help.js'" in (STATIC / "main.js").read_text(encoding="utf-8")


def test_every_name_the_help_quotes_is_in_the_app():
    whole, starts = _names()
    assert len(whole) > 60 and starts
    files = [f for f in STATIC.glob("*.js") if f.name != "help.js"] + list(ROOT.glob("*.py"))
    app_text = "\n".join(f.read_text(encoding="utf-8") for f in files)
    missing = []
    for n in whole:
        want = n[:-2] if n.endswith(" …") else n          # "Put it back into …": the app writes the rest
        if want not in app_text:
            missing.append(n)
    missing += [n for n in starts if n not in app_text]
    assert not missing, missing


def test_every_number_the_help_states_is_its_constant():
    n = _numbers()
    certs = [p for p in packs.load_all().values() if p.get("kind") == "cert" and p.get("exam")]
    want = {
        "grace": streak.GRACE_MAX, "counts": engine.MIN_SESSION_ANSWERS, "backlog": engine.BACKLOG_SESSIONS,
        "mastered": int(engine.MATURE_DAYS), "known": standing.LEARNED, "sureLeft": prompts.LEFT,
        "margin": pace.MARGIN_DAYS, "finalDays": pace.FINAL_DAYS, "light": pace.LIGHT_REVIEWS,
        "keepDaily": state.KEEP_DAILY, "keepWeekly": state.KEEP_WEEKLY, "keepMonthly": state.KEEP_MONTHLY,
        "keepRestores": state.KEEP_BEFORE_RESTORE, "books": reader.BOOKS_MAX_COUNT,
        "bookMb": reader.BOOKS_MAX_BYTES // (1024 * 1024), "listenGate": round(listening.GATE * 100),
        "listenNew": listening.NEW_PER_DAY, "passMark": certs[0]["exam"]["pass_pct"],
    }
    assert {k: n[k] for k in want} == want
    assert all(p["exam"]["pass_pct"] == n["passMark"] for p in certs)
    assert f'% {n["graceEvery"]} == 0' in (ROOT / "streak.py").read_text(encoding="utf-8")   # one rest day back every N
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    assert f'Learn {n["more"]} more today' in main and f"n: {n['more']} }}" in main
    assert set(n) == set(want) | {"graceEvery", "more"}, "a new number in N needs its constant here"


def test_no_number_is_typed_into_the_text():
    words = re.sub(r"<[^>]*>", " ", _text())          # (the markup's own h1, tabindex="-1")
    stray = re.findall(r"[^\s\"'`]*\d[^\s\"'`]*", words)
    assert set(stray) <= {"C1", "ni3", "hao3", "1", "9"}, stray


def test_plain_words_only_and_nothing_outside_the_app():
    text = _text()
    bad = re.findall(r"\b(sect|arts|cultivat\w*|trials?|qi|realm\w*|disciple\w*|elder\w*|suspend\w*|bury|report\w*|"
                     r"FSRS|state|JSON|API|stability)\b", text, re.I)
    assert not bad, bad
    assert not re.search(r"https?:|//[a-z]|www\.", PAGE)
    assert "innerHTML" not in HELP.replace("view.innerHTML = page(", "")      # one write, all of it escaped by ESC/nm


def test_every_link_inside_the_page_has_a_target():
    ids = set(re.findall(r"\['(help-[a-z]+)', ", HELP)) | {"help-top"}
    hrefs = set(re.findall(r'href="#([a-z-]+)"', PAGE)) | set(re.findall(r"see\('([a-z-]+)'\)", PAGE))
    assert hrefs and hrefs <= ids, hrefs - ids
    main = (STATIC / "main.js").read_text(encoding="utf-8")
    assert set(re.findall(r'href="/help#([a-z-]+)"', main)) <= ids
