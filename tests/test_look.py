"""The look: one set of components, two palettes (Clay by day, Neptune by night).

What is held here: the palette is put on <html> by a plain script in <head> (no inline script: the CSP allows none),
both palettes define the same tokens, text in both is readable (4.5:1 or better), and the two Home pictures are
drawn by the app itself. (tests/smoke_browser.py checks the same in a real browser.)"""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from sect_academy.app import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "sect_academy" / "static"
CSS = (STATIC / "academy.css").read_text(encoding="utf-8")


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
    assert '<script src="/look.js"></script>' in head and head.index("/look.js") < head.index("/academy.css")
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", page), "an inline script: the CSP would refuse it"
    js = client.get("/look.js")
    assert js.status_code == 200 and "'sect.look'" in js.text and "prefers-color-scheme: dark" in js.text
    assert "data-look" in js.text and "http://" not in js.text and "https://" not in js.text
    assert "'/look.js'" in client.get("/sw.js").text                     # kept for offline with the rest of the shell
    assert "script-src" not in client.get("/").headers["content-security-policy"]      # still default-src 'self' for scripts


def test_both_palettes_define_the_same_colours():
    shared = {"--sans", "--serif", "--serif-latin", "--cjk", "--display", "--display-w", "--display-ls", "--nav-h", "--side", "--r", "--r-lg", "--r-xl"}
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
                             ("--hero-btn-ink", "--hero-btn"), ("--on-fill", "--good"), ("--on-fill", "--bad")):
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
    art = (STATIC / "art.js").read_text(encoding="utf-8")
    for name in ("export const MARK", "export function ring", "export function week", "export function stillLife", "export function neptune"):
        assert name in art, name
    assert "createElement('canvas')" in art               # Neptune's filters run once, into a canvas, and never again
    academy = (STATIC / "academy.js").read_text(encoding="utf-8")
    assert "lookchange" in academy and "studyLook" in academy and 'id="set-look"' in academy
    icon = client.get("/icon.svg").text
    assert "<svg" in icon and "<script" not in icon
