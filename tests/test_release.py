"""The download (scripts/build_release.py, release/): what goes into the zip, the start files as Windows reads
them, and how launch.py carries an older save over. Nothing here downloads anything."""
import importlib.util
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PYTHONS = ("3.11", "3.12", "3.13", "3.14")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


build = _load("nereid_build_release", ROOT / "scripts" / "build_release.py")
launch = _load("nereid_launch", ROOT / "release" / "launch.py")


@pytest.fixture(scope="module")
def entries(tmp_path_factory):
    wheels = tmp_path_factory.mktemp("wheels")
    (wheels / "fake-1.0-py3-none-any.whl").write_bytes(b"")
    return {e.name: e for e in build.plan(wheels, PYTHONS)}


def test_the_zip_holds_the_app_its_credits_and_the_start_files(entries):
    names = set(entries)
    assert all(n.startswith("Nereid/") for n in names)
    for must in ("nereid/__main__.py", "nereid/app.py", "nereid/static/index.html", "nereid/static/vendor/pdfjs/pdf.min.js",
                 "sect_academy.py", "requirements.txt", "README.md", "wheels/fake-1.0-py3-none-any.whl",
                 "Start Nereid.bat", "start.sh", "launch.py", "HOW TO START.txt"):
        assert f"Nereid/{must}" in names, must
    # every course file, dictionary, stroke file and shelf text the app reads
    for folder in ("packs", "dict", "strokes", "shelf"):
        on_disk = {p.relative_to(ROOT).as_posix() for p in (ROOT / "nereid" / folder).rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts}
        assert on_disk and {f"Nereid/{p}" for p in on_disk} <= names, folder
    # every licence and credit file
    credits = [p for p in (ROOT / "nereid").rglob("*") if p.is_file()
               and re.match(r"(README|LICENSE|COPYING|ARPHICPL)", p.name, re.I)]
    assert len(credits) >= 10
    for p in credits:
        assert f"Nereid/{p.relative_to(ROOT).as_posix()}" in names


def test_nothing_else_goes_in(entries):
    for name in entries:
        rel = name.split("/", 1)[1]
        assert not rel.startswith(("tests/", "scripts/", "docs/", "release/", ".git", ".venv", "dist/")), name
        assert "__pycache__" not in name and not name.endswith((".pyc", ".pyo")), name
        assert "nereid_state.json" not in name and "academy_state.json" not in name, name


def test_stray_files_in_the_app_folder_are_left_out():
    for rel in ("nereid/__pycache__/app.cpython-313.pyc", "nereid/nereid_state.json", "nereid/nereid_state.json.bak",
                "nereid/academy_state.json.books/abc.txt", "nereid/static/art/next/pic_body.webp", "nereid/.DS_Store"):
        assert build._skip(Path(rel)), rel
    for rel in ("nereid/app.py", "nereid/static/art/pic_body.webp", "nereid/strokes/zh/ARPHICPL.TXT"):
        assert not build._skip(Path(rel)), rel


def test_the_windows_start_file_is_what_cmd_exe_can_read(entries):
    bat = entries["Nereid/Start Nereid.bat"].data
    assert bat.isascii()
    assert b"\n" not in bat.replace(b"\r\n", b"")            # Windows line endings throughout
    text = bat.decode("ascii")
    assert "@PYTHON" not in text
    assert 'set "COVERED=3.14 3.13 3.12 3.11"' in text and "3.11 to 3.14" in text
    labels = {m.lower() for m in re.findall(r"^:(\w+)", text, re.M)}
    jumps = re.findall(r"\bgoto\s+:?(\w+)", text, re.I) + re.findall(r"\bcall\s+:(\w+)", text, re.I)
    assert jumps and {j.lower() for j in jumps} <= labels
    # No parenthesised blocks: a folder such as "Nereid (1)" expanded inside one would end it early.
    code = [ln for ln in text.split("\r\n") if not ln.lstrip().lower().startswith(("rem", "echo"))]
    assert not any(ln.rstrip().endswith("(") or ln.lstrip().startswith(")") for ln in code)
    assert "!" not in "".join(code)                          # nothing needs delayed expansion
    assert "%~dp0" in text and "powershell" not in text.lower()
    assert "--no-index" in text and "NEREID_FILE" in text and "SECT_ACADEMY_FILE" in text
    how = entries["Nereid/HOW TO START.txt"].data
    assert b"\n" not in how.replace(b"\r\n", b"") and b"@PYTHON" not in how


def test_the_written_zip_keeps_start_sh_runnable(entries, tmp_path):
    picked = [entries[n] for n in ("Nereid/start.sh", "Nereid/Start Nereid.bat", "Nereid/launch.py", "Nereid/nereid/env.py")]
    out = tmp_path / "Nereid-test-windows.zip"
    build.write_zip(picked, out)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        sh = z.getinfo("Nereid/start.sh")
        assert (sh.external_attr >> 16) & 0o111
        assert b"\r\n" not in z.read("Nereid/start.sh") and b"@PYTHON" not in z.read("Nereid/start.sh")
        assert z.read("Nereid/nereid/env.py") == (ROOT / "nereid" / "env.py").read_bytes()
    assert not out.with_name(out.name + ".part").exists()


def _wheel(folder: Path, filename: str, requires: list[str]) -> None:
    dist = "-".join(filename.split("-")[:2])
    meta = "Metadata-Version: 2.1\nName: x\nVersion: 1\n" + "".join(f"Requires-Dist: {r}\n" for r in requires)
    with zipfile.ZipFile(folder / filename, "w") as z:
        z.writestr(f"{dist}.dist-info/METADATA", meta)


def test_a_dependency_only_windows_asks_for_is_found(tmp_path):
    # pip download --platform win_amd64 answers markers as the machine it runs on, so on Linux it never
    # fetches colorama, which click and pytest need on Windows: the build looks for it itself.
    _wheel(tmp_path, "click-8.5.1-py3-none-any.whl", ['colorama; platform_system == "Windows"'])
    _wheel(tmp_path, "pytest-9.0.3-py3-none-any.whl", ['colorama>=0.4; sys_platform == "win32"',
                                                       'tomli>=1; python_version < "3.11"', "pluggy>=1.5"])
    _wheel(tmp_path, "pluggy-1.7.0-py3-none-any.whl", [])
    _wheel(tmp_path, "pyyaml-6.0.3-cp311-cp311-win_amd64.whl", [])
    assert build.missing_for(tmp_path, "windows", "3.11") == ["colorama", "colorama>=0.4"]
    assert build.missing_for(tmp_path, "linux", "3.11") == []
    _wheel(tmp_path, "colorama-0.4.6-py2.py3-none-any.whl", [])
    assert build.missing_for(tmp_path, "windows", "3.13") == []
    assert build._fits(build._packaging().parse_wheel_filename("pyyaml-6.0.3-cp311-cp311-win_amd64.whl")[3],
                       "3.11", ("win_amd64",))
    assert not build._fits(build._packaging().parse_wheel_filename("pyyaml-6.0.3-cp311-cp311-win_amd64.whl")[3],
                           "3.12", ("win_amd64",))


# ---------------------------------------------------------------------------
# launch.py: an older save kept in the download's folder is copied to where progress is now kept
# ---------------------------------------------------------------------------
SAVE = {"v": 1, "settings": {"courses": ["spanish-a1"]}, "cards": {"es-01-hola": {"s": 2.0}}}


def _old_copy(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    old = folder / name
    old.write_text(json.dumps(SAVE), encoding="utf-8")
    Path(f"{old}.bak").write_text(json.dumps(SAVE), encoding="utf-8")
    books = Path(f"{old}.books")
    books.mkdir()
    (books / "0123456789ab.txt").write_text("Hola.", encoding="utf-8")
    return old


def _snapshot(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


@pytest.mark.parametrize("name", ["nereid_state.json", "academy_state.json"])
def test_an_older_save_beside_the_start_file_is_copied_over_once(tmp_path, name):
    here, data = tmp_path / "Nereid (1)", tmp_path / "AppData" / "Nereid"
    old = _old_copy(here, name)
    before = _snapshot(here)
    target = data / "nereid_state.json"
    assert launch.carry_over(target, here) == (old, target)
    assert json.loads(target.read_text(encoding="utf-8")) == SAVE
    assert Path(f"{target}.bak").is_file()
    assert (Path(f"{target}.books") / "0123456789ab.txt").read_text(encoding="utf-8") == "Hola."
    assert _snapshot(here) == before                          # the older files are only read
    target.write_text(json.dumps({**SAVE, "cards": {}}), encoding="utf-8")
    assert launch.carry_over(target, here) is None            # never over a save that exists
    assert json.loads(target.read_text(encoding="utf-8"))["cards"] == {}


def test_the_newer_name_wins_and_nothing_is_done_without_an_older_save(tmp_path):
    here, target = tmp_path / "Nereid", tmp_path / "data" / "nereid_state.json"
    here.mkdir()
    assert launch.carry_over(target, here) is None and not target.exists()
    _old_copy(here, "academy_state.json")
    newer = _old_copy(here, "nereid_state.json")
    assert launch.carry_over(target, here)[0] == newer


def test_a_save_from_before_the_rename_beside_the_target_is_left_to_the_app(tmp_path):
    here, data = tmp_path / "Nereid", tmp_path / "data"
    _old_copy(here, "nereid_state.json")
    _old_copy(data, "academy_state.json")                    # state.path() carries this one over itself
    assert launch.carry_over(data / "nereid_state.json", here) is None
    assert not (data / "nereid_state.json").exists()


def test_a_target_that_is_the_older_save_itself_is_left_alone(tmp_path):
    here = tmp_path / "Nereid"
    old = _old_copy(here, "nereid_state.json")
    assert launch.carry_over(old, here) is None
