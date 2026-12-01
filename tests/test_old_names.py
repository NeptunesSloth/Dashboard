"""The app was renamed Nereid in one pass; everything set up under the old names keeps working.

What is still read under an old name, and the test that holds it:

* the settings ``SECT_ACADEMY_*`` when ``NEREID_*`` is unset (``nereid/env.py``): one test per setting;
* the start command ``python -m sect_academy`` (the root module file ``sect_academy.py``);
* the save file ``academy_state.json``, its ``.bak`` and its books folder, copied once to ``nereid_state.json``
  and left as they were (``state._carry_over``);
* the finished tests a save keeps under ``trials`` (``state.sanitize``);
* the header ``x-academy-token`` and the routes ``/api/trial*`` and ``/trials`` (``app.py``);
* the browser's keys ``sect.*`` and ``sa-*``, copied once to ``nereid.*`` by ``static/look.js``, run here in Node
  with voices.js, so an old Look and voice choice are what the page uses.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from nereid import app as server
from nereid import engine, env, packs, reader, state
from nereid.app import app

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "nereid" / "static"
client = TestClient(app)
CARD = {"s": 6.2, "d": 6.4, "due": 1796185976.0, "last": 1795667576.0, "reps": 3, "lapses": 0, "seen": 1795408376.0, "ok": 2}
CARDS = {"es-01-hola": CARD, "es-01-adios": {**CARD, "s": 2.4}, "ap1-1a-nfc": {**CARD, "reps": 5, "lapses": 3, "ok": 1}}
BOOK = "Hola, Juan. Las casas del pueblo son blancas y el mar esta cerca. " * 4


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for name in env.NAMES:
        monkeypatch.delenv(env.PREFIX + name, raising=False)
        monkeypatch.delenv(env.OLD_PREFIX + name, raising=False)
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    state.reset_for_tests()
    reader.reset_for_tests()
    yield
    state._state = None
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    state.reset_for_tests()
    reader.reset_for_tests()


# ---------------------------------------------------------------------------
# the settings: the old name is read when the new one is unset, and the new one wins
# ---------------------------------------------------------------------------
def _main(monkeypatch) -> dict:
    """What ``python -m nereid`` would hand to uvicorn."""
    ran: dict = {}
    monkeypatch.setattr(uvicorn, "run", lambda _app, **kw: ran.update(kw))
    server.main()
    return ran


def test_the_file_setting_under_its_old_name(monkeypatch, tmp_path):
    monkeypatch.delenv("NEREID_FILE")
    monkeypatch.setenv("SECT_ACADEMY_FILE", str(tmp_path / "mine.json"))
    assert state.path() == str(tmp_path / "mine.json")
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / "new.json"))
    assert state.path() == str(tmp_path / "new.json")


def test_the_host_setting_under_its_old_name(monkeypatch):
    monkeypatch.setenv("SECT_ACADEMY_HOST", "10.9.8.7")
    assert "10.9.8.7" in server._allowed_hosts() and _main(monkeypatch)["host"] == "10.9.8.7"
    monkeypatch.setenv("NEREID_HOST", "10.1.1.1")
    assert _main(monkeypatch)["host"] == "10.1.1.1" and "10.9.8.7" not in server._allowed_hosts()


def test_the_port_setting_under_its_old_name(monkeypatch):
    assert _main(monkeypatch)["port"] == 8200
    monkeypatch.setenv("SECT_ACADEMY_PORT", "9123")
    assert _main(monkeypatch)["port"] == 9123
    monkeypatch.setenv("NEREID_PORT", "9124")
    assert _main(monkeypatch)["port"] == 9124


def test_the_token_setting_under_its_old_name(monkeypatch):
    monkeypatch.setenv("SECT_ACADEMY_TOKEN", "old-s3cret")
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/overview", headers={"x-nereid-token": "old-s3cret"}).status_code == 200
    monkeypatch.setenv("NEREID_TOKEN", "new-s3cret")
    assert client.get("/api/overview", headers={"x-nereid-token": "old-s3cret"}).status_code == 401
    assert client.get("/api/overview", headers={"x-nereid-token": "new-s3cret"}).status_code == 200


def test_the_hosts_setting_under_its_old_name(monkeypatch):
    assert client.get("/api/overview", headers={"host": "study.lan:8200"}).status_code == 421
    monkeypatch.setenv("SECT_ACADEMY_HOSTS", "study.lan, 192.168.1.20")
    assert client.get("/api/overview", headers={"host": "study.lan:8200"}).status_code == 200
    monkeypatch.setenv("NEREID_HOSTS", "other.lan")
    assert client.get("/api/overview", headers={"host": "study.lan:8200"}).status_code == 421


def test_the_token_header_under_its_old_name(monkeypatch):
    """A page loaded before the rename sends the token as x-academy-token."""
    monkeypatch.setenv("NEREID_TOKEN", "s3cret")
    assert client.get("/api/overview", headers={"x-academy-token": "s3cret"}).status_code == 200
    assert client.get("/api/overview", headers={"x-academy-token": "wrong"}).status_code == 401
    assert client.get("/api/overview", headers={"x-nereid-token": "s3cret"}).status_code == 200


# ---------------------------------------------------------------------------
# the start command
# ---------------------------------------------------------------------------
def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_the_old_start_command_runs_the_app_and_says_the_new_one():
    """``python -m sect_academy`` with the old settings: the app answers, and stderr names the new command once."""
    port = _free_port()
    run_env = {k: v for k, v in os.environ.items() if not k.startswith(("NEREID_", "SECT_ACADEMY_"))}
    run_env.update({"SECT_ACADEMY_FILE": ":memory:", "SECT_ACADEMY_PORT": str(port)})
    proc = subprocess.Popen([sys.executable, "-m", "sect_academy"], cwd=ROOT, env=run_env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # straight to this machine
    try:
        up = False
        for _ in range(120):
            try:
                up = opener.open(f"http://127.0.0.1:{port}/healthz", timeout=2).status == 200
                break
            except OSError:
                if proc.poll() is not None:
                    break
                time.sleep(0.5)
        assert up, "the app did not answer"
        page = opener.open(f"http://127.0.0.1:{port}/", timeout=5).read().decode("utf-8")
        assert f"<title>{engine.APP_NAME}</title>" in page and "/main.js" in page
    finally:
        proc.terminate()
        try:
            _, err = proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            _, err = proc.communicate()
    assert err.count("The command is now: python -m nereid") == 1, err
    assert (ROOT / "sect_academy.py").is_file() and not (ROOT / "sect_academy").exists()   # a module file, not a package


# ---------------------------------------------------------------------------
# the save file: academy_state.json is carried over to nereid_state.json, and the old one is left as it was
# ---------------------------------------------------------------------------
def _make_old_save(folder: Path, monkeypatch) -> tuple[str, dict[Path, bytes]]:
    """A save as the app wrote it before the rename (the file, its daily .bak and a book on the shelf), made by the
    app itself under the old file name. -> the book's id and every old file's bytes."""
    monkeypatch.setenv("NEREID_FILE", str(folder / state.OLD_FILE_NAME))
    state._state = None
    book = client.post("/api/books", json={"title": "Uno", "text": BOOK, "lang": "es"}).json()["book"]
    with state.LOCK:
        st = state.get()
        st["cards"].update(json.loads(json.dumps(CARDS)))
        st["book_pos"][book["id"]] = 120
        st["settings"]["courses"] = ["spanish-a1"]
        state.save()
    bak = json.loads((folder / "academy_state.json").read_text(encoding="utf-8"))
    bak["cards"].pop("es-01-adios")                                        # yesterday's: one card fewer
    (folder / "academy_state.json.bak").write_text(json.dumps(bak), encoding="utf-8")
    state._state = None
    old = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    assert {p.name for p in old} == {"academy_state.json", "academy_state.json.bak", f"{book['id']}.txt", f"{book['id']}.json"}
    return book["id"], old


def _unchanged(old: dict[Path, bytes]) -> bool:
    return all(p.is_file() and p.read_bytes() == data for p, data in old.items())


def test_an_old_save_file_is_carried_over_with_its_backup_and_books(tmp_path, monkeypatch):
    bid, old = _make_old_save(tmp_path, monkeypatch)
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / state.FILE_NAME))
    st = state.get()
    # every card, setting and book is there
    assert st["cards"] == state._clean_cards(CARDS) and st["settings"]["courses"] == ["spanish-a1"]
    assert state.take_error() == "" and not list(tmp_path.glob("*.corrupt-*"))
    books = client.get("/api/books").json()["books"]
    assert [(b["id"], b["pos"]) for b in books] == [(bid, 120)]
    assert client.get(f"/api/books/{bid}").json()["text"] == BOOK.strip()
    # under the new name, beside the old files, which are exactly as they were
    assert (tmp_path / "nereid_state.json").is_file() and (tmp_path / "nereid_state.json.books" / f"{bid}.txt").is_file()
    assert (tmp_path / "nereid_state.json.bak").read_bytes() == (tmp_path / "academy_state.json.bak").read_bytes()
    assert _unchanged(old)
    # the next save writes the new name only
    with state.LOCK:
        state.get()["cards"]["es-01-gracias"] = dict(CARD)
        state.save()
    assert "es-01-gracias" in json.loads((tmp_path / "nereid_state.json").read_text(encoding="utf-8"))["cards"]
    assert _unchanged(old)
    # and the next start reads the new file, not the old one
    state._state = None
    assert "es-01-gracias" in state.get()["cards"] and _unchanged(old)
    assert not list(tmp_path.glob("*.part")) and not list(tmp_path.glob("*.tmp"))


def test_the_default_save_file_is_carried_over_too(tmp_path, monkeypatch):
    """Nothing set: the app looks for nereid_state.json where it runs, and finds academy_state.json there."""
    bid, old = _make_old_save(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("NEREID_FILE")
    assert state.path() == state.FILE_NAME
    assert state.get()["cards"] == state._clean_cards(CARDS)
    assert [b["id"] for b in client.get("/api/books").json()["books"]] == [bid]
    assert (tmp_path / "nereid_state.json").is_file() and _unchanged(old)


def test_a_damaged_old_save_falls_back_to_its_backup_and_stays_where_it_was(tmp_path, monkeypatch):
    _, old = _make_old_save(tmp_path, monkeypatch)
    (tmp_path / "academy_state.json").write_text("{not json", encoding="utf-8")
    old[tmp_path / "academy_state.json"] = b"{not json"
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / state.FILE_NAME))
    st = state.get()
    assert set(st["cards"]) == set(CARDS) - {"es-01-adios"}                    # yesterday's backup
    assert "backup was restored" in state.take_error()
    assert len(list(tmp_path.glob("nereid_state.json.corrupt-*"))) == 1 and _unchanged(old)


def test_when_the_copy_fails_the_old_file_is_used_as_before(tmp_path, monkeypatch):
    _, old = _make_old_save(tmp_path, monkeypatch)
    monkeypatch.setenv("NEREID_FILE", str(tmp_path / state.FILE_NAME))

    def full(*_a, **_k):
        raise OSError("No space left on device")
    monkeypatch.setattr(shutil, "copytree", full)
    assert state.path() == str(tmp_path / "academy_state.json")
    assert state.get()["cards"] == state._clean_cards(CARDS) and len(client.get("/api/books").json()["books"]) == 1
    assert not (tmp_path / "nereid_state.json").exists() and not (tmp_path / "nereid_state.json.books").exists()
    assert not list(tmp_path.glob("*.part")) and _unchanged(old)


def test_a_save_file_named_by_hand_is_used_as_it_is(tmp_path, monkeypatch):
    """A path given in the settings is that file, old name or not: nothing is copied."""
    _, old = _make_old_save(tmp_path, monkeypatch)
    monkeypatch.setenv("SECT_ACADEMY_FILE", str(tmp_path / "academy_state.json"))
    monkeypatch.delenv("NEREID_FILE")
    assert state.path() == str(tmp_path / "academy_state.json") and state.get()["cards"] == state._clean_cards(CARDS)
    assert not (tmp_path / "nereid_state.json").exists()


# ---------------------------------------------------------------------------
# the tests: "trials" in an old save, and the old routes
# ---------------------------------------------------------------------------
OLD_TEST = {"id": "a1b2c3d4e5f6", "course": "security-plus", "ts": 1795667576.0, "pct": 91, "passed": True, "right": 82,
            "total": 90, "overtime": False, "full": True, "domains": [{"id": "1", "title": "General", "right": 9, "total": 10}]}


def test_finished_tests_saved_as_trials_load_as_tests():
    st = state.sanitize({"cards": {}, "trials": [OLD_TEST], "open_trials": {"x": {}}})
    assert st["tests"] == [OLD_TEST] and "trials" not in st and "open_trials" not in st and st["open_tests"] == {}
    assert state.sanitize({"cards": {}, "tests": [OLD_TEST], "trials": []})["tests"] == [OLD_TEST]     # the new key wins
    packs.load_all(force=True)
    assert state.import_({"cards": {}, "settings": {"courses": ["security-plus"]}, "trials": [OLD_TEST]})
    info = engine.test_info("security-plus")
    assert info["history"] == [{**OLD_TEST, "detail": False}] and info["best"] == 91     # (a history line says whether it opens as a review: mock.brief)
    assert next(c for c in info["readiness"]["checks"] if "full-length" in c["label"])["ok"]
    blob = client.get("/api/export").json()
    assert blob["tests"] == [OLD_TEST] and "trials" not in blob


def test_the_test_routes_answer_under_their_old_names():
    """A page loaded before the rename asks /api/trial* and reads the test's id as "trial"."""
    packs.load_all(force=True)
    client.post("/api/setup", json={"courses": ["security-plus"]})
    new, old = client.get("/api/test?course=security-plus").json(), client.get("/api/trial?course=security-plus").json()
    assert old["ok"] and {k: old[k] for k in ("name", "questions", "full")} == {k: new[k] for k in ("name", "questions", "full")}
    t = client.post("/api/trial/start", json={"course": "security-plus"}).json()
    assert t["ok"] and t["trial"] == t["test"] and len(t["questions"]) == new["questions"]
    res = client.post("/api/trial/submit", json={"trial": t["trial"], "answers": []}).json()
    assert res["ok"] and res["total"] == len(t["questions"]) and not res["passed"]
    t = client.post("/api/trial/start", json={"course": "security-plus"}).json()
    assert client.post("/api/trial/abandon", json={"trial": t["trial"]}).json()["abandoned"]
    assert client.post("/api/trial/start", json={"course": "nope"}).json()["ok"] is False
    t = client.post("/api/test/start", json={"course": "security-plus"}).json()          # the new route: the new key only
    assert t["ok"] and "trial" not in t
    assert client.get("/trials").status_code == 200 and client.get("/tests").status_code == 200
    assert len(state.get()["tests"]) == 1


# ---------------------------------------------------------------------------
# the browser's keys: look.js copies sect.* / sa-* to nereid.* once; the page then reads only the new names
# ---------------------------------------------------------------------------
BROWSER = r"""
const vm = await import('node:vm');
const fs = await import('node:fs');
const [lookPath, voicesPath] = process.argv.slice(2);
const LOOK = fs.readFileSync(lookPath, 'utf8');
class Store {
  constructor(o, blocked) { this.m = new Map(Object.entries(o)); this.blocked = !!blocked; }
  check() { if (this.blocked) throw new Error('blocked'); }
  get length() { this.check(); return this.m.size; }
  key(i) { this.check(); const k = [...this.m.keys()][i]; return k === undefined ? null : k; }
  getItem(k) { this.check(); return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { this.check(); this.m.set(k, String(v)); }
  removeItem(k) { this.check(); this.m.delete(k); }
}
let attrs = {};
globalThis.document = { documentElement: { getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = String(v); } },
  querySelector: () => null, dispatchEvent() {} };
globalThis.CustomEvent = function (type, o) { this.type = type; this.detail = o && o.detail; };
globalThis.window = { matchMedia: () => ({ matches: false, addEventListener() {} }), addEventListener() {} };
const page = (store) => {           // one page load: look.js, the first script, on this device's storage
  attrs = {};
  window.localStorage = store;
  Object.defineProperty(globalThis, 'localStorage', { value: store, configurable: true, writable: true });
  vm.runInThisContext(LOOK);
  return attrs['data-look'];
};
const out = {};
const OLD = { 'sect.look': 'night', 'sect.voices': JSON.stringify({ es: { a: 'Local es-US' } }), 'sect.token': 'tok',
  'sect.drill.subnet': '{"count":10}', 'sect.drill.conj-es': '{"tenses":["pres"]}', 'sect.hw.seen': '["ja-k-1"]',
  'sa-starter-lang': 'fr', 'sa-poem-en': '1', 'sa-poem-rd': '0', 'play.prefs': '{}' };
const store = new Store(OLD);
out.look = page(store);
out.keys = Object.fromEntries(store.m);
// voices.js, on the same device, speaks with the voice chosen before the rename
const mk = (name, lang) => ({ name, lang, localService: true, default: false, voiceURI: name });
const VOICES = [mk('Local es-ES', 'es-ES'), mk('Local es-MX', 'es-MX'), mk('Local es-US', 'es-US')];
window.speechSynthesis = { getVoices: () => VOICES, cancel() {}, addEventListener() {}, speak() {} };
Object.defineProperty(globalThis, 'sessionStorage', { value: new Store({}), configurable: true, writable: true });
const m = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(fs.readFileSync(voicesPath, 'utf8')));
out.voice = m.voiceFor('es').name;
out.voices = m.voicesFor('es').map((v) => v.name);
// Look set back to Auto in Settings: the next page does not bring the old choice back
window.studyLook.set('auto');
out.after_auto = { look: page(store), pref: window.studyLook.pref(), nereid: store.getItem('nereid.look'), old: store.getItem('sect.look') };
// a key already set under the new name is never overwritten by an old one
const both = new Store({ 'sect.look': 'night', 'nereid.look': 'day', 'sect.voices': '{"es":{"a":"Local es-MX"}}' });
out.both = { look: page(both), keys: Object.fromEntries(both.m) };
// a fresh device: nothing to carry, nothing breaks
const none = new Store({});
out.none = { look: page(none), keys: Object.fromEntries(none.m) };
// storage closed: the page still gets its palette
out.blocked = page(new Store(OLD, true));
console.log(JSON.stringify(out));
process.exit(0);
"""


@pytest.fixture(scope="module")
def browser(tmp_path_factory):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: look.js and voices.js are run in Node")
    script = tmp_path_factory.mktemp("keys") / "keys.mjs"
    script.write_text(BROWSER, encoding="utf-8")
    run = subprocess.run([node, str(script), str(STATIC / "look.js"), str(STATIC / "voices.js")],
                         capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def test_an_old_look_and_voice_choice_survive_the_rename(browser):
    assert browser["look"] == "night"                                         # worn from the first paint
    assert browser["voice"] == "Local es-US" and browser["voices"][0] == "Local es-US"   # not the default (es-ES)


def test_every_old_browser_key_is_copied_once_and_kept(browser):
    keys = browser["keys"]
    moved = {"sect.look": "nereid.look", "sect.voices": "nereid.voices", "sect.token": "nereid.token",
             "sect.drill.subnet": "nereid.drill.subnet", "sect.drill.conj-es": "nereid.drill.conj-es",
             "sect.hw.seen": "nereid.hw.seen", "sa-starter-lang": "nereid.starter-lang", "sa-poem-en": "nereid.poem-en",
             "sa-poem-rd": "nereid.poem-rd"}
    for old, new in moved.items():
        assert keys[new] == keys[old], (old, new)                                # copied; the old key is left as it was
    assert keys["nereid.moved"] == "1" and "nereid.play.prefs" not in keys
    assert set(keys) == set(moved) | set(moved.values()) | {"play.prefs", "nereid.moved"}
    assert browser["after_auto"] == {"look": "day", "pref": "auto", "nereid": None, "old": "night"}


def test_a_new_key_wins_and_nothing_breaks_without_storage(browser):
    assert browser["both"]["look"] == "day" and browser["both"]["keys"]["nereid.look"] == "day"
    assert browser["both"]["keys"]["nereid.voices"] == '{"es":{"a":"Local es-MX"}}'
    assert browser["none"] == {"look": "day", "keys": {"nereid.moved": "1"}}
    assert browser["blocked"] == "day"


def test_the_page_reads_only_the_new_browser_keys():
    for path in sorted(STATIC.glob("*.js")):
        if path.name == "look.js":
            continue
        text = path.read_text(encoding="utf-8")
        assert "'sect." not in text and "`sect." not in text and "'sa-" not in text, path.name
    look = (STATIC / "look.js").read_text(encoding="utf-8")
    assert look.index("nereid.moved") < look.index("var KEY = 'nereid.look'")      # carried over before it is read
