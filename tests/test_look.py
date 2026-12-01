"""The look: one set of components, two palettes (Clay by day, Neptune by night).

What is held here: the palette is put on <html> by a plain script in <head> (no inline script: the CSP allows none),
both palettes define the same tokens, text in both is readable (4.5:1 or better), and the two Home pictures are
drawn by the app itself unless the owner has painted them (two fixed file names, served only when they exist).
(tests/smoke_browser.py checks the same in a real browser.)"""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from nereid import app as server
from nereid.app import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "nereid" / "static"
CSS = (STATIC / "main.css").read_text(encoding="utf-8")


def _block(selector: str) -> dict[str, str]:
    """The custom properties of the first rule that opens with ``selector``."""
    start = CSS.index(selector + " {")
    body = CSS[CSS.index("{", start) + 1:CSS.index("\n}", start)]
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"(--[a-z-]+)\s*:\s*((?:url\(\"[^\"]*\"\)|[^;])+);", body)}


DAY, NIGHT = _block(":root"), _block(':root[data-look="night"]')


def _lum(colour: str) -> float:
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in (r, g, b)]
    return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + .05) / (min(la, lb) + .05)


def test_the_palette_is_set_before_the_first_paint_by_a_script_file():
    page = client.get("/").text
    head = page[:page.index("</head>")]
    assert '<script src="/look.js"></script>' in head and head.index("/look.js") < head.index("/main.css")
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", page), "an inline script: the CSP would refuse it"
    js = client.get("/look.js")
    assert js.status_code == 200 and "'nereid.look'" in js.text and "prefers-color-scheme: dark" in js.text
    assert "data-look" in js.text and "http://" not in js.text and "https://" not in js.text
    assert "'/look.js'" in client.get("/sw.js").text                     # kept for offline with the rest of the shell
    assert "script-src" not in client.get("/").headers["content-security-policy"]      # still default-src 'self' for scripts


def test_both_palettes_define_the_same_colours():
    shared = {"--sans", "--serif", "--serif-latin", "--cjk", "--mono", "--display", "--display-w", "--display-ls", "--nav-h", "--side", "--r", "--r-lg",
              "--r-xl"}
    assert set(DAY) - shared == set(NIGHT), sorted((set(DAY) - shared) ^ set(NIGHT))
    assert DAY["--bg"] == "#f1dfc6" and DAY["--accent"] == "#bd4b26"          # Clay: sand and terracotta
    assert NIGHT["--accent"] == "#9db0ff" and NIGHT["--ink"] == "#e9eeff"     # Neptune: periwinkle on the void
    assert "color-scheme: light" in CSS and "color-scheme: dark" in CSS


def test_text_is_readable_in_both_palettes():
    for name, pal in (("day", DAY), ("night", NIGHT)):
        for text in ("--ink", "--dim", "--accent-text", "--good", "--bad", "--warn"):
            for ground in ("--bg", "--surface"):
                assert _contrast(pal[text], pal[ground]) >= 4.5, (name, text, ground, round(_contrast(pal[text], pal[ground]), 2))
        for text, ground in (("--accent-ink", "--accent"), ("--good-ink", "--good-soft"), ("--bad-ink", "--bad-soft"), ("--dim", "--raise"),
                             ("--streak-ink", "--streak"), ("--card-a-ink", "--card-a"), ("--card-b-ink", "--card-b"), ("--card-c-ink", "--card-c"),
                             ("--hero-btn-ink", "--hero-btn"), ("--on-fill", "--good"), ("--on-fill", "--bad"),
                             ("--pin-ink", "--pin"), ("--pin-lit-ink", "--pin-lit")):
            assert _contrast(pal[text], pal[ground]) >= 4.5, (name, text, ground, round(_contrast(pal[text], pal[ground]), 2))
    assert _contrast(DAY["--hero-ink"], DAY["--hero"]) >= 4.5                # by day the hero is a terracotta block
    assert _contrast(NIGHT["--hero-ink"], NIGHT["--bg"]) >= 4.5              # by night it is open sky


def test_motion_only_when_it_is_wanted_and_fonts_are_the_systems_own():
    plain = re.sub(r"@media \(prefers-reduced-motion: no-preference\) \{.*?\n\}", "", CSS, flags=re.S)
    plain = re.sub(r"@keyframes [a-z-]+ \{.*?\}\s*\}", "", plain)
    assert "animation:" not in plain and "transition:" not in plain, "motion outside the reduced-motion guard"
    assert "@font-face" not in CSS and "@import" not in CSS
    assert not re.search(r"url\((?!\"data:image/svg\+xml,)", CSS), "the stylesheet loads something that is not drawn inline"


def test_the_home_pictures_and_the_mark_are_drawn_by_the_app():
    art = (STATIC / "draw.js").read_text(encoding="utf-8")
    for name in ("export const MARK", "export function ring", "export function week", "export function stillLife", "export function neptune"):
        assert name in art, name
    assert "createElement('canvas')" in art               # Neptune's filters run once, into a canvas, and never again
    shell = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "lookchange" in shell and "studyLook" in shell and 'id="set-look"' in shell
    icon = client.get("/icon.svg").text
    assert "<svg" in icon and "<script" not in icon


def test_painted_home_pictures_are_optional_and_served_under_two_names_only(tmp_path, monkeypatch):
    """home_day.webp / home_night.webp in static/art replace the drawn Home pictures; nothing else there is opened up."""
    art = tmp_path / "art"
    art.mkdir()
    monkeypatch.setattr(server, "ART_DIR", art)
    # neither is painted: the overview says so, and the names answer 404 (the page then draws its own)
    assert client.get("/api/overview").json()["home_art"] == []
    assert client.get("/art/home_day.webp").status_code == 404 and client.get("/art/home_night.webp").status_code == 404
    # one dropped in: it is served at once (no restart), and only it
    (art / "home_night.webp").write_bytes(b"RIFF\x04\x00\x00\x00WEBP")
    for other in ("home_noon.webp", "home_day.png", "home_night.webp.bak", "notes.txt", "pic_new.webp"):
        (art / other).write_bytes(b"x")
    assert client.get("/api/overview").json()["home_art"] == ["night"]
    r = client.get("/art/home_night.webp")
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and r.headers["cache-control"] == "no-cache"
    assert client.get("/art/home_day.webp").status_code == 404
    for other in ("home_noon.webp", "home_day.png", "home_night.webp.bak", "notes.txt", "pic_new.webp", "HOME_NIGHT.WEBP",
                  "..%2Fhome_night.webp", "home_night.webp%2F..%2Fnotes.txt", ""):
        assert client.get(f"/art/{other}").status_code == 404, other
    assert client.get("/art").status_code == 404                              # no listing of the folder
    (art / "home_day.webp").write_bytes(b"RIFF\x04\x00\x00\x00WEBP")
    assert client.get("/api/overview").json()["home_art"] == ["day", "night"]
    assert client.get("/art/home_day.webp").status_code == 200
    monkeypatch.undo()
    assert client.get("/art/pic_body.webp").status_code == 200              # the picture lessons: the fixed list made at start


def test_the_page_uses_a_painted_home_picture_only_when_the_server_says_it_is_there():
    shell = (STATIC / "main.js").read_text(encoding="utf-8")
    assert "home_art" in shell and "'/art/home_day.webp'" in shell and "'/art/home_night.webp'" in shell
    assert "stillLife(" in shell and "neptune()" in shell                 # the drawn ones stay as the fallback
    sw = client.get("/sw.js").text
    shell = sw[sw.index("const SHELL"):sw.index("];", sw.index("const SHELL"))]
    assert "/art/" not in shell, "a picture that may not exist must not be a condition of installing the offline shell"
    assert "url(" not in CSS[CSS.index("home: today"):CSS.index("placement offer")].replace('url("data:image/svg+xml,', "")


def test_the_writing_pad_and_the_picture_pins_follow_the_palette():
    """The pad is paper by day and a dark slate by night, and every stroke drawn on it shows on both; the pins of a
    picture lesson and the mat round the painting take their colours from the palette too."""
    hand = CSS[CSS.index("handwriting (handwriting.js)"):CSS.index("listening: a conversation heard")]
    pins = CSS[CSS.index("picture lessons (pictures.js)"):CSS.index("handwriting (handwriting.js)")]
    for name, part in (("the writing pad", hand), ("the picture lessons", pins)):
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", part), f"a hard-coded colour in {name}"
    for cls in (".hw-pad", ".hw-grid", ".hw-ghost", ".hw-done", ".hw-hint", ".hw-demo", ".hw-ink"):
        assert cls in hand, cls                                         # every layer handwriting.js draws is styled here
    for name, pal in (("day", DAY), ("night", NIGHT)):
        assert _contrast(pal["--pad-ink"], pal["--pad"]) >= 7, name               # written strokes, the demo, the live line
        assert _contrast(pal["--pad-hint"], pal["--pad"]) >= 3, name              # the stroke shown after two misses
        assert _contrast(pal["--pad-ghost"], pal["--pad"]) >= 2, name             # the outline to trace (drawn fainter still)
        assert _contrast(pal["--pin-rim"], pal["--pin"]) >= 4.5, name             # the rim that parts a pin from the paint
    assert re.search(r"\.hw-ghost \.hw-line \{[^}]*opacity: \.[1-5]", hand), "the outline to trace is no longer faint"
    assert _lum(DAY["--pad"]) > .8 and _lum(NIGHT["--pad"]) < .05, "the pad is paper by day and dark by night"
    assert ".pin.ok::after" in pins and ".pin.no::after" in pins and "dashed" in pins     # right and wrong are shapes too
    for part in (".pic-side", ".pic-art", ".pic-lines", ".pic .dot"):             # a place is a ring on the paint, a line, a slot beside it
        assert part in pins, part


def test_the_hands_on_questions_follow_the_palette():
    """A log, an exhibit and a terminal are paper by day and a dark slate by night; everything on them reads in both,
    and a part once checked is marked by a shape and a word as well as a colour."""
    hands = CSS[CSS.index("hands-on questions (hands.js)"):CSS.index("progress + settings")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", hands), "a hard-coded colour in the hands-on styles"
    assert "animation" not in hands and "transition" not in hands
    for name, pal in (("day", DAY), ("night", NIGHT)):
        for text in ("--term-ink", "--term-dim", "--term-prompt", "--good", "--bad"):
            assert _contrast(pal[text], pal["--term"]) >= 4.5, (name, text, round(_contrast(pal[text], pal["--term"]), 2))
        assert _contrast(pal["--term-ink"], pal["--term"]) >= 7, name
        assert _contrast(pal["--term-ink"], pal["--term-hl"]) >= 4.5, name           # a chosen line of a log
        assert _contrast(pal["--term-dim"], pal["--term-hl"]) >= 4.5, name
    assert _lum(DAY["--term"]) > .8 and _lum(NIGHT["--term"]) < .05, "the log is paper by day and dark by night"
    for part in (".hx-grid", ".hx-log", ".hx-term", ".hx-pairs", ".hx-targets", ".hx-exhibit", ".hx-mk.no"):
        assert part in hands, part
    # right and wrong: a solid ring and a tick, a dashed ring and a cross
    assert "var(--i-tick)" in hands and "var(--i-cross)" in hands and "dashed var(--bad)" in hands
    assert "font-family" not in hands and "var(--mono)" in hands and "monospace" in CSS[:CSS.index("/* ---- type, shape ---- */") + 900]


def test_the_night_course_cards_are_of_one_weight():
    """No card of the three shouts: by night their grounds stay within a narrow band of lightness."""
    lums = [_lum(NIGHT[k]) for k in ("--card-a", "--card-b", "--card-c")]
    assert max(lums) < .2, [round(v, 3) for v in lums]
    assert _contrast(NIGHT["--card-b"], NIGHT["--card-a"]) < 1.6          # the first two sit side by side as equals


def test_every_page_script_parses_as_the_module_it_is_loaded_as(tmp_path):
    """`node --check file.js` reads a .js file as a plain script first and can pass a file the browser refuses (a merge
    once left a stray `: ...` line in main.js: the page stayed on "Loading…"). The page loads these as modules, so each
    is checked as one (a .mjs copy)."""
    import shutil
    import subprocess

    import pytest
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    static = Path(__file__).resolve().parent.parent / "nereid" / "static"
    bad = []
    for f in sorted(static.glob("*.js")):
        copy = tmp_path / (f.stem + ".mjs")
        copy.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        run = subprocess.run([node, "--check", str(copy)], capture_output=True, text=True, timeout=60)
        if run.returncode:
            bad.append(f"{f.name}: {run.stderr.strip().splitlines()[-1] if run.stderr.strip() else 'failed'}")
    assert not bad, bad


def test_home_text_is_not_faded_below_its_ratio():
    """QA P2P-5: an exam code on a course card, the level beside a language and the hero's date were faded with
    opacity (.78, .9), which took the card's ink under 4.5:1. Text on Home takes its token's colour as it is: the
    ratio the tokens were checked for (test_text_is_readable_in_both_palettes) is the one the learner reads."""
    for sel in (".hero .date", ".cc-top h3 small", ".cc-nums .cc-done"):
        rule = re.search(re.escape(sel) + r" \{([^}]*)\}", CSS)
        assert rule and "opacity" not in rule[1], sel
