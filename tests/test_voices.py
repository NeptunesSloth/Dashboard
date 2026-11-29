"""Speech stays on the device: voices.js is the only file that touches speechSynthesis, and it only ever
uses voices with ``localService === true``. (tests/smoke_browser.py checks the same in a real browser, with a
remote and a local voice offered for each language.)"""
from pathlib import Path

from fastapi.testclient import TestClient

from sect_academy.app import app

client = TestClient(app)
STATIC = Path(__file__).resolve().parent.parent / "sect_academy" / "static"


def test_voices_page_is_served_and_cached_for_offline():
    r = client.get("/voices.js")
    assert r.status_code == 200 and "export function voiceFor" in r.text
    assert "http://" not in r.text and "https://" not in r.text
    assert "'/voices.js'" in client.get("/sw.js").text


def test_only_voices_js_touches_speech_synthesis():
    for path in sorted(STATIC.glob("*.js")) + sorted(STATIC.glob("*.html")):
        if path.name == "voices.js":
            continue
        text = path.read_text(encoding="utf-8")
        for word in ("speechSynthesis", "SpeechSynthesisUtterance", "getVoices", "localService"):
            assert word not in text, f"{path.name} uses {word}: speech goes through voices.js"
    for name in ("academy.js", "reader.js"):
        assert "from '/voices.js'" in (STATIC / name).read_text(encoding="utf-8")


def test_voices_js_keeps_local_voices_only_and_names_the_windows_setting():
    js = (STATIC / "voices.js").read_text(encoding="utf-8")
    assert ".filter((v) => v && v.localService === true)" in js          # the list itself holds local voices only
    assert "localService !== false" not in js                           # "unknown" is not "local"
    assert js.count("getVoices") == 1 and js.count("new SpeechSynthesisUtterance") == 1
    assert "Settings → Time & language → Language & region → add the language → Speech" in js
