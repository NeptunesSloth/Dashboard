"""Reader comforts, the server's part: the known-word share of a starter-shelf text (shelf_known.py).

The share is worked out by the listening gate's own code, only for a language the learner studies, never on the
request that draws the shelf, and kept beside the save between starts. (Text size, search in a book and the My
words export are the page's alone: the smoke test holds them.)"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from nereid import engine, listening, packs, reader, shelf_known, state
from nereid.app import app

client = TestClient(app)
DAY = 86400.0
STORY = "shelf:es:quiroga-la-tortuga-gigante"


@pytest.fixture(autouse=True)
def fresh():
    packs.load_all(force=True)
    state.reset_for_tests()
    reader.reset_for_tests()
    _forget()
    yield
    state.reset_for_tests()
    _forget()


def _forget():
    """As a new start: nothing worked out in this process is left."""
    shelf_known.reset_for_tests()
    listening._memo.clear()
    listening._delta.cache_clear()
    listening._known_cache.clear()
    listening._met_marks.clear()


def _meet(course: str, units: int) -> None:
    now = time.time()
    st = state.get()
    for u in packs.get(course)["units"][:units]:
        for it in u["items"]:
            st["cards"][it["id"]] = {"s": 30.0, "d": 5.0, "due": now + 20 * DAY, "last": now - DAY, "reps": 3, "lapses": 0,
                                     "seen": now - 5 * DAY, "ok": 3}


def _never(*a, **k):
    raise AssertionError("worked out")


def test_a_language_not_studied_gets_no_share():
    engine.enroll("french")
    assert client.get("/api/shelf/known", params={"lang": "es"}).json() == {
        "ok": True, "lang": "es", "studied": False, "shares": {}, "comfort": [95, 98], "names": "out", "met": 0}
    assert client.get(f"/api/shelf/known/{STORY}").json() == {"ok": True, "id": STORY, "studied": False}
    assert client.get("/api/shelf/known/shelf:es:no-such-text").json()["ok"] is False
    assert client.get("/api/shelf/known", params={"lang": "xx"}).json()["studied"] is False


def test_the_share_is_the_listening_gates_count_of_the_words_met():
    engine.enroll("spanish")
    assert client.get(f"/api/shelf/known/{STORY}").json() == {"ok": True, "id": STORY, "studied": True, "met": 0}
    assert client.get("/api/shelf/known", params={"lang": "es"}).json()["met"] == 0      # nothing met: no share at all
    _meet("spanish-a1", 1)
    first = client.get(f"/api/shelf/known/{STORY}").json()
    assert first["studied"] and first["fresh"] and first["pct"] <= 40      # one unit met: the commonest words
    _meet("spanish-a1", 99)
    _meet("spanish-a2", 99)
    got = client.get(f"/api/shelf/known/{STORY}").json()
    assert got["fresh"] and 40 <= got["pct"] <= 99 and got["words"] > 500
    # the gate's count (Lang.known against known_by) over the book's running words
    st = state.get()
    text = reader._shelf()["by_id"][STORY]["text"]
    h, taught = listening.LANGS["es"], listening.known_by(st, "es")
    ws = shelf_known._cut("es", text)
    assert got["words"] == len(ws)
    assert got["pct"] == round(100 * sum(h.known(w, taught) for w in ws) / len(ws))


def test_what_is_worked_out_is_listed_and_marked_stale_when_more_is_met(monkeypatch):
    engine.enroll("spanish")
    _meet("spanish-a1", 4)
    one = client.get(f"/api/shelf/known/{STORY}").json()
    listed = client.get("/api/shelf/known", params={"lang": "es"}).json()
    assert listed["studied"] and listed["shares"] == {STORY: {"pct": one["pct"], "words": one["words"], "fresh": True}}
    # asked again with nothing new met: read back, not worked out
    with monkeypatch.context() as m:
        m.setattr(shelf_known, "_cut", _never)
        m.setattr(shelf_known, "_known", _never)
        assert client.get(f"/api/shelf/known/{STORY}").json() == one
    # more met: the old share is still listed, not fresh, until the page asks for the new one
    _meet("spanish-a1", 99)
    stale = client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"][STORY]
    assert stale == {"pct": one["pct"], "words": one["words"], "fresh": False}
    again = client.get(f"/api/shelf/known/{STORY}").json()
    assert again["fresh"] and again["pct"] > one["pct"]


def test_the_shelf_request_never_works_a_share_out_and_opens_at_once(monkeypatch):
    engine.enroll("spanish")
    engine.enroll("japanese")
    _meet("spanish-a1", 99)
    monkeypatch.setattr(shelf_known, "share", _never)
    monkeypatch.setattr(shelf_known, "_cut", _never)
    monkeypatch.setattr(listening, "known_by", _never)
    client.get("/api/books")                                           # (the shelf files read once, as at a start)
    t = time.perf_counter()
    r = client.get("/api/books").json()
    took = time.perf_counter() - t
    assert sum(e["kind"] == "text" for e in r["shelf"]) == 62 and all("known" not in e for e in r["shelf"])
    assert took < 0.3, f"the shelf took {took * 1000:.0f} ms"
    # the list of what is already worked out is cheap too: no dictionary, no cutting
    t = time.perf_counter()
    assert client.get("/api/shelf/known", params={"lang": "ja"}).json()["shares"] == {}
    assert time.perf_counter() - t < 0.3


def test_a_japanese_book_is_cut_by_the_segmenter_and_kanji_counts_by_its_kana():
    engine.enroll("japanese")
    for c in ("japanese-a1", "japanese-a2"):
        _meet(c, 99)
    bid = "shelf:ja:niimi-gongitsune"
    got = client.get(f"/api/shelf/known/{bid}").json()
    text = reader._shelf()["by_id"][bid]["text"]
    assert got["words"] > len(text) / 4                     # words, not space-separated sentences
    st = state.get()
    taught = listening.known_by(st, "ja")
    extra = shelf_known._ja(listening.met_items(st, "ja"), listening.met_mark(st, "ja"), taught)
    assert shelf_known._known("ja", "手", taught, extra)     # taught as て: the same dictionary entry
    assert 30 <= got["pct"] <= 99


def test_the_shares_are_kept_beside_the_save_for_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setattr(listening, "_memo_dir", lambda: tmp_path)
    engine.enroll("spanish")
    _meet("spanish-a1", 6)
    one = client.get(f"/api/shelf/known/{STORY}").json()
    doc = json.loads((tmp_path / "shelf_known_es.json").read_text(encoding="utf-8"))
    assert doc["mark"] == shelf_known._lookup("es") and doc["version"] == shelf_known.MEMO_VERSION and STORY in doc["by"] and not list(tmp_path.glob("*.tmp"))
    _forget()
    with monkeypatch.context() as m:
        m.setattr(shelf_known, "_cut", _never)
        m.setattr(listening, "known_by", _never)
        assert client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"][STORY]["fresh"]
        assert client.get(f"/api/shelf/known/{STORY}").json() == one
    # a stale lookup, or a damaged file: nothing kept is used, and the share comes out the same
    for bad in ({**doc, "mark": "another"}, {**doc, "by": {STORY: [1, 2, 3]}}, "{not json"):
        (tmp_path / "shelf_known_es.json").write_text(bad if isinstance(bad, str) else json.dumps(bad), encoding="utf-8")
        _forget()
        assert client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"] == {}
        assert client.get(f"/api/shelf/known/{STORY}").json() == one


def test_an_old_save_is_untouched_by_a_share():
    engine.enroll("spanish")
    _meet("spanish-a1", 3)
    before = json.dumps(state.get(), sort_keys=True)
    client.get(f"/api/shelf/known/{STORY}")
    client.get("/api/shelf/known", params={"lang": "es"})
    assert json.dumps(state.get(), sort_keys=True) == before


def test_a_book_is_counted_as_a_book_names_out_first_words_in():
    """Spanish and French: a word opening a sentence or a verse line is counted; a name is left out wherever it stands
    (one written capitalised in mid-sentence and never small), and so is an initial (M. D.)."""
    text = ("Sophie dijo que no.\nCuando Sophie come, come mucho.\nCome la sopa.\n"
            "Las olas cantan\nEl mar escucha\nM. D. llegó.")
    words = shelf_known._cut("es", text)
    assert "sophie" not in words and "m" not in words and "d" not in words
    assert words.count("come") == 3 and "cuando" in words and "el" in words and "las" in words   # (the verse lines' first words)
    # the gate itself is unchanged: it leaves a capital at a verse line's start out (it reads sentences, not lines)
    assert "el" not in listening.LANGS["es"].words("Las olas cantan\nEl mar escucha")
    fr = shelf_known._cut("fr", "Claude entra. Le directeur vit Claude.\nIl pleure dans mon cœur")
    assert "claude" not in fr and "il" in fr and "le" in fr


def test_japanese_counts_the_courses_spaced_words_joined_and_never_a_word_that_only_sounds_the_same():
    engine.enroll("japanese")
    for c in ("japanese-a1", "japanese-a2", "japanese-b1", "japanese-b2"):
        _meet(c, 99)
    st = state.get()
    taught = listening.known_by(st, "ja")
    extra = shelf_known._ja(listening.met_items(st, "ja"), listening.met_mark(st, "ja"), taught)
    h = listening.LANGS["ja"]
    assert not h.known("だから", taught) and shelf_known._known("ja", "だから", taught, extra)   # the course writes だ から
    assert not h.known("という", taught) and shelf_known._known("ja", "という", taught, extra)   # と いう
    assert shelf_known._known("ja", "云う", taught, extra) and shelf_known._known("ja", "手", taught, extra)  # いう, て
    for kana, kanji in (("こうえん", "講演"), ("きしゃ", "汽車"), ("じこ", "自己"), ("ひ", "火"), ("き", "黄")):
        assert h.known(kana, taught) and not shelf_known._known("ja", kanji, taught, extra), kanji   # only sounds the same


def test_never_100_while_a_word_is_not_known():
    assert shelf_known._view(["t", "m", 0.996, 900], "x", "", "m")["pct"] == 99
    assert shelf_known._view(["t", "m", 1.0, 900], "x", "", "m")["pct"] == 100


def test_a_memo_that_cannot_be_written_breaks_nothing(tmp_path, monkeypatch):
    blocked = tmp_path / "file"
    blocked.write_text("not a folder", encoding="utf-8")
    monkeypatch.setattr(listening, "memo_dir", lambda: blocked)          # mkdir fails: a read-only or odd folder
    engine.enroll("spanish")
    _meet("spanish-a1", 4)
    got = client.get(f"/api/shelf/known/{STORY}").json()
    assert got["ok"] and got["studied"] and got["fresh"]
    assert client.get("/api/shelf/known", params={"lang": "es"}).json()["shares"][STORY]["pct"] == got["pct"]


def test_the_shelf_reaches_listening_only_through_its_public_names():
    """The seam with listening.py: public functions only, so a rename there fails here, loudly."""
    import inspect
    src = inspect.getsource(shelf_known)
    assert "listening._" not in src
    for name in ("LANGS", "known_by", "stem", "bare", "item_texts", "met_items", "met_mark", "memo_dir", "lookup_mark",
                 "SENTENCE_STARTS"):
        assert hasattr(listening, name), name


def test_a_path_shaped_or_unknown_id_is_a_clean_answer():
    engine.enroll("spanish")
    for bad in ("..%2F..%2Fetc%2Fpasswd", "shelf:es:..", "x" * 500, "shelf:xx:yy"):
        r = client.get(f"/api/shelf/known/{bad}")
        assert r.status_code in (200, 404) and (r.status_code == 404 or r.json()["ok"] is False), (bad, r.text)
    assert client.get("/api/shelf/known", params={"lang": "../../x"}).json()["studied"] is False


def test_the_work_is_done_outside_the_saves_lock(monkeypatch):
    """An answer never waits for a share: what was met is read under state.LOCK, the rest is worked out outside it."""
    import threading
    engine.enroll("spanish")
    _meet("spanish-a1", 99)
    free: list[bool] = []

    def other_thread_can_lock() -> bool:
        got: list[bool] = []

        def probe():
            ok = state.LOCK.acquire(timeout=0.5)
            got.append(ok)
            if ok:
                state.LOCK.release()
        t = threading.Thread(target=probe)
        t.start()
        t.join()
        return got[0]

    real_cut, real_learn = shelf_known._cut, listening.Romance.learn       # (on the class: patching the instance would
    monkeypatch.setattr(shelf_known, "_cut", lambda *a: (free.append(other_thread_can_lock()), real_cut(*a))[1])   # leave it shadowed)
    monkeypatch.setattr(listening.Romance, "learn", lambda *a: (free.append(other_thread_can_lock()) if not free else None, real_learn(*a))[1])
    monkeypatch.setattr(listening, "known_by", _never)          # (the gate's own, under the lock, is never asked)
    got = client.get(f"/api/shelf/known/{STORY}").json()
    assert got["fresh"] and len(free) == 2 and all(free), free


# ---------------------------------------------------------------------------
# search in a book: what the keyboard types finds what the book prints (QA RP-3)
# ---------------------------------------------------------------------------
FOLD_RUN = r"""
const src = (await import('node:fs')).readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('const MAX_HITS'), b = src.indexOf('/** A few words either side');
const m = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(src.slice(a, b)));
const book = "Le loup l’appelait. C‘est « vrai ». Il m’a dit: “Viens”. Ce n‑est pas porte‐monnaie – ni rock’n’roll — fin.";
const out = {};
for (const q of ["l'appelait", 'l’appelait', "c'est", "m'a", '"viens"', '“viens”', '"vrai"', 'porte-monnaie', "n-est", "rock'n'roll", '- ni rock', 'fin', '—'])
  out[q] = m.findIn(m.foldText(book), q).at.length;
out.same = m.foldText(book).length === book.length;
out.decomposed = m.findIn(m.foldBook("l’été"), "l'ete").at.length;
console.log(JSON.stringify(out));
"""


def test_book_search_folds_apostrophes_quotes_and_hyphens_one_unit_for_one():
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / "fold.mjs"
        script.write_text(FOLD_RUN, encoding="utf-8")
        run = subprocess.run([node, str(script), str(Path(__file__).resolve().parent.parent / "nereid" / "static" / "reader.js")],
                             capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    assert out.pop("same") is True                                   # an offset in the fold is still an offset in the book
    assert out == {"l'appelait": 1, "l’appelait": 1, "c'est": 1, "m'a": 1, '"viens"': 1, '“viens”': 1, '"vrai"': 0,
                   'porte-monnaie': 1, "n-est": 1, "rock'n'roll": 1, '- ni rock': 1, 'fin': 1, '—': 1, "decomposed": 1}


# ---------------------------------------------------------------------------
# a text file in any encoding a computer saves (QA P3-5): UTF-16 with no mark, UTF-32, and the legacy ones
# ---------------------------------------------------------------------------
DECODE_RUN = r"""
const fs = await import('node:fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const code = src.slice(src.indexOf('function legacyEncoding'), src.indexOf('/** Without a Project Gutenberg'));
const m = new Function(code + '; return { decodeText, looksLikeText };')();
const out = {};
for (const [name, [b64, lang, want]] of Object.entries(JSON.parse(fs.readFileSync(process.argv[3], 'utf8')))) {
  const buf = Buffer.from(b64, 'base64');
  const f = { arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length) };
  const t = await m.decodeText(f, lang);
  out[name] = t === want && m.looksLikeText(t);
}
console.log(JSON.stringify(out));
"""


def test_a_text_file_is_read_in_the_encoding_it_was_saved_in():
    import base64
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    zh = "我们今天去北京看朋友。他住在一个很大的城市里，那里有很多人和很多车。" * 40       # no space, no line end: no zero byte
    ja = "わたしはきのうともだちとこうえんへいきました。そこでおべんとうをたべました。" * 40
    ko = "저는 어제 친구와 공원에 갔어요.\n거기서 도시락을 먹었어요.\n" * 40
    fr = "L'été dernier, nous sommes allés à la mer. C'était très agréable.\n" * 40
    sjis = "吾輩は猫である。名前はまだ無い。\r\nどこで生れたかとんと見当がつかぬ。\r\n" * 40                      # no ASCII but line ends
    cases = {
        "utf16le zh": (zh.encode("utf-16-le"), "zh", zh), "utf16be zh": (zh.encode("utf-16-be"), "zh", zh),
        "utf16le ja": (ja.encode("utf-16-le"), "ja", ja), "utf16be ja": (ja.encode("utf-16-be"), "ja", ja),
        "utf16le ko": (ko.encode("utf-16-le"), "ko", ko), "utf16le zh, language not given": (zh.encode("utf-16-le"), "", zh),
        "utf16le fr": (fr.encode("utf-16-le"), "fr", fr),
        "utf32le mark": (b"\xff\xfe\x00\x00" + zh.encode("utf-32-le"), "zh", zh),
        "utf32be mark": (b"\x00\x00\xfe\xff" + ko.encode("utf-32-be"), "ko", ko),
        "shift_jis": (sjis.encode("shift_jis"), "ja", sjis), "euc-kr": (ko.encode("euc_kr"), "ko", ko),
        "gb18030": (zh.encode("gb18030"), "zh", zh), "windows-1252": (fr.encode("cp1252"), "fr", fr),
        "utf-8": (ja.encode("utf-8"), "ja", ja),
    }
    with tempfile.TemporaryDirectory() as d:
        script, data = Path(d) / "decode.mjs", Path(d) / "cases.json"
        script.write_text(DECODE_RUN, encoding="utf-8")
        data.write_text(json.dumps({k: [base64.b64encode(b).decode(), lang, want] for k, (b, lang, want) in cases.items()}), encoding="utf-8")
        run = subprocess.run([node, str(script), str(Path(__file__).resolve().parent.parent / "nereid" / "static" / "reader.js"), str(data)],
                             capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    assert out == {k: True for k in cases}, [k for k, v in out.items() if not v]
    page = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "reader.js").read_text(encoding="utf-8")
    assert "could not tell how this text is encoded. Save it as UTF-8 (in Notepad: Save as, Encoding: UTF-8)" in page


def test_a_meaning_is_never_cut_inside_its_brackets():
    """The lookup card cuts a sense into meanings at "; ". An example in brackets holds one too ("of, from (le livre de
    Paul = Paul's book; de Paris = from Paris)"): cut there, the card showed half a bracket and saved half a meaning."""
    import json
    import re
    import shutil
    import subprocess
    from pathlib import Path

    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("node is not installed")
    js = (Path(__file__).resolve().parent.parent / "nereid" / "static" / "reader.js").read_text(encoding="utf-8")
    fn = re.search(r"export const glosses = \(s\) => \{.*?\n\};\n", js, re.S).group(0).replace("export ", "")
    texts = ["of, from (le livre de Paul = Paul's book; de Paris = from Paris); some, any (after a negative: pas de pain = no bread)",
             "to scratch; to get drunk", "languor", "a [b; c] d; e"]
    out = subprocess.run([node, "-e", fn + f"\nconsole.log(JSON.stringify({json.dumps(texts)}.map((t) => glosses({{ text: t }}))))"],
                         capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == [["of, from (le livre de Paul = Paul's book; de Paris = from Paris)", "some, any (after a negative: pas de pain = no bread)"],
                               ["to scratch", "to get drunk"], ["languor"], ["a [b; c] d", "e"]]
