"""The download (scripts/build_release.py, release/): what goes into the zip, the Python it carries for
Windows (fetched, checked, unpacked, given its packages, never run), the start files as Windows reads them,
the two text files, and how launch.py carries an older save over. Nothing here downloads anything: the Python
and the wheels are stand-ins made below, and pip installs from them alone. One test reads a zip that
``python scripts/build_release.py`` has built, when there is one (dist/, or NEREID_RELEASE_ZIP). Also here,
because the download is built from them: the two requirements files, and that CI and the Dockerfile follow them."""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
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

MM = build._mm(build.BUNDLED)                                # 314
PYD = f".cp{MM}-win_amd64.pyd"
LOCAL = {"nereid", "launch", "sect_academy"}
# What the stand-in app imports: two files as the zip names them.
SOURCES = {"nereid/app.py": "import json, math\nimport fastapi\nimport uvicorn\nimport yaml\nfrom pydantic import BaseModel\n"
                            "try:\n    import fcntl\nexcept ImportError:\n    fcntl = None\n",
           "launch.py": "import webbrowser\nfrom nereid import env\n"}


# ---------------------------------------------------------------------------
# stand-ins: a Windows program file, python.org's embeddable package, wheels pip will install
# ---------------------------------------------------------------------------
def _pe(imports=(f"python{MM}.dll", "VCRUNTIME140.dll", "KERNEL32.dll", "api-ms-win-crt-heap-l1-1-0.dll"),
        machine: int = 0x8664) -> bytes:
    """The headers of a 64-bit Windows program file with an import table naming ``imports``; no code."""
    table = 20 * (len(imports) + 1)
    rows, names = b"", b""
    for dll in imports:
        rows += struct.pack("<IIIII", 0, 0, 0, 0x1000 + table + len(names), 0)
        names += dll.encode("ascii") + b"\0"
    data = rows + b"\0" * 20 + names
    optional = bytearray(240)
    struct.pack_into("<H", optional, 0, 0x20B)                 # PE32+
    struct.pack_into("<II", optional, 112 + 8, 0x1000, table)  # data directory 1: the import table
    head = (b"MZ" + b"\0" * 58 + struct.pack("<I", 0x40) + b"PE\0\0"
            + struct.pack("<HHIIIHH", machine, 1, 0, 0, 0, 240, 0x2022) + bytes(optional)
            + struct.pack("<8sIIII", b".rdata", len(data), 0x1000, len(data), 0x200) + b"\0" * 16)
    return head.ljust(0x200, b"\0") + data


def _embeddable(extra: dict | None = None, drop: tuple = ()) -> bytes:
    """A zip shaped like python-3.14.x-embed-amd64.zip."""
    std = io.BytesIO()
    with zipfile.ZipFile(std, "w") as z:
        for name in ("json/__init__.pyc", "webbrowser.pyc", "os.pyc", "encodings/__init__.pyc"):
            z.writestr(name, b"")
    files = {"python.exe": _pe((f"python{MM}.dll", "KERNEL32.dll")), f"python{MM}.dll": _pe(("KERNEL32.dll", "VCRUNTIME140.dll")),
             "vcruntime140.dll": _pe(("KERNEL32.dll",)), "_socket.pyd": _pe((f"python{MM}.dll", "WS2_32.dll")),
             f"python{MM}.zip": std.getvalue(), "LICENSE.txt": b"PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2\n",
             f"python{MM}._pth": f"python{MM}.zip\r\n.\r\n\r\n# Uncomment to run site.main() automatically\r\n#import site\r\n".encode(),
             **(extra or {})}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in files.items():
            if name not in drop:
                z.writestr(name, data)
    return out.getvalue()


def _wheel(folder: Path, filename: str, requires: list[str], files: dict | None = None, scripts: str = "") -> None:
    """A wheel pip accepts: its files, METADATA, WHEEL and RECORD."""
    name, version, *tags = filename[:-len(".whl")].split("-")
    info = f"{name}-{version}.dist-info"
    pure = tags[-1] == "any"
    members = dict(files or {})
    members[f"{info}/METADATA"] = (f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                                   + "".join(f"Requires-Dist: {r}\n" for r in requires))
    members[f"{info}/WHEEL"] = (f"Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: {'true' if pure else 'false'}\n"
                                + "".join(f"Tag: {t}\n" for t in _tags(tags)))
    if scripts:
        members[f"{info}/entry_points.txt"] = f"[console_scripts]\n{scripts}\n"
    members[f"{info}/RECORD"] = "".join(f"{m},,\n" for m in [*members, f"{info}/RECORD"])
    with zipfile.ZipFile(folder / filename, "w") as z:
        for member, data in members.items():
            z.writestr(member, data)


def _tags(parts: list[str]) -> list[str]:
    pythons, abi, platform = parts
    return [f"{p}-{abi}-{platform}" for p in pythons.split(".")]


def _wheels(folder: Path) -> Path:
    """The stand-in packages: what SOURCES imports, one dependency only Windows asks for, two compiled modules
    each built for two Pythons, and a start command pip would write a launcher for."""
    folder.mkdir(parents=True, exist_ok=True)
    _wheel(folder, "fastapi-1.0-py3-none-any.whl", ["pydantic>=2"], {"fastapi/__init__.py": ""},
           scripts="fastapi = fastapi:main")
    _wheel(folder, "pydantic-2.0-py3-none-any.whl", ["pydantic_core==2.0"], {"pydantic/__init__.py": ""})
    for cp in ("cp313", f"cp{MM}"):
        _wheel(folder, f"pydantic_core-2.0-{cp}-{cp}-win_amd64.whl", [],
               {"pydantic_core/__init__.py": "", f"pydantic_core/_pydantic_core.{cp}-win_amd64.pyd": _pe()})
        _wheel(folder, f"pyyaml-6.0-{cp}-{cp}-win_amd64.whl", [],
               {"yaml/__init__.py": "", f"yaml/_yaml.{cp}-win_amd64.pyd": _pe()})
    _wheel(folder, "uvicorn-1.0-py3-none-any.whl", ['colorama>=0.4; sys_platform == "win32"'], {"uvicorn/__init__.py": ""})
    _wheel(folder, "colorama-0.4.6-py2.py3-none-any.whl", [], {"colorama/__init__.py": ""})
    return folder


# The stand-in requirements.txt: every package pinned, the ones the first three bring included.
PINNED = "fastapi==1.0\nuvicorn==1.0\npyyaml==6.0  # a comment\n\n# what those bring\npydantic==2.0\npydantic_core==2.0\ncolorama==0.4.6\n"


class Bundle:
    def __init__(self, base: Path):
        self.wheels = _wheels(base / "wheels")
        self.requirements = base / "requirements.txt"
        self.requirements.write_text(PINNED, encoding="utf-8")
        self.download = base / "download"
        self.download.mkdir()
        data = _embeddable()
        self.sha256 = hashlib.sha256(data).hexdigest()
        (self.download / f"python-{build.BUNDLED}-embed-amd64.zip").write_bytes(data)
        self.archive = build.fetch_python(self.download, sha256=self.sha256, opener=_no_network)
        self.python = base / "python"
        build.bundle_python(self.archive, self.python, self.wheels, "windows", self.requirements, SOURCES)
        self.site = self.python / build.SITE


def _no_network(url):
    raise AssertionError(f"nothing is fetched in a test: {url}")


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    return Bundle(tmp_path_factory.mktemp("bundle"))


@pytest.fixture(scope="module")
def entries(bundle):
    return {e.name: e for e in build.plan(bundle.wheels, PYTHONS, python=bundle.python)}


def _third_party(sources: dict) -> set:
    return {m for m in build.imports_of(sources) if m not in sys.stdlib_module_names and m not in LOCAL}


# ---------------------------------------------------------------------------
# what goes into the zip
# ---------------------------------------------------------------------------
def test_the_zip_holds_the_app_its_credits_and_the_start_files(entries):
    names = set(entries)
    assert all(n.startswith("Nereid/") for n in names)
    for must in ("nereid/__main__.py", "nereid/app.py", "nereid/static/index.html", "nereid/static/vendor/pdfjs/pdf.min.js",
                 "sect_academy.py", "requirements.txt", "README.md", "wheels/fastapi-1.0-py3-none-any.whl",
                 "Start Nereid.bat", "start.sh", "launch.py", "HOW TO START.txt", "BEFORE YOU GO OFFLINE.txt"):
        assert f"Nereid/{must}" in names, must
    # every course file, dictionary, stroke file, shelf text and acronym list the app reads
    for folder in ("packs", "dict", "strokes", "shelf", "acronyms"):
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
        assert len(name) <= build.MAX_NAME, name


def test_stray_files_in_the_app_folder_are_left_out():
    for rel in ("nereid/__pycache__/app.cpython-313.pyc", "nereid/nereid_state.json", "nereid/nereid_state.json.bak",
                "nereid/academy_state.json.books/abc.txt", "nereid/static/art/next/pic_body.webp", "nereid/.DS_Store"):
        assert build._skip(Path(rel)), rel
    for rel in ("nereid/app.py", "nereid/static/art/pic_body.webp", "nereid/strokes/zh/ARPHICPL.TXT"):
        assert not build._skip(Path(rel)), rel


def test_a_path_too_long_for_windows_stops_the_build(bundle, tmp_path):
    python = tmp_path / "python"
    deep = python / build.SITE / ("a" * 60) / ("b" * 60)
    deep.mkdir(parents=True)
    (deep / "c.py").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="too long a path"):
        build.plan(bundle.wheels, PYTHONS, python=python)


def test_a_name_windows_cannot_make_stops_the_build(bundle, tmp_path):
    # File Explorer stops unzipping at the first such file, so the PC would get half a folder
    for bad in ("Nereid/nereid/shelf/es/con.txt", "Nereid/nereid/packs/aux.yaml", "Nereid/nereid/shelf/fr/NUL.tar.gz",
                "Nereid/a:b.txt", "Nereid/what?.txt", "Nereid/dots./x.py", "Nereid/space /x.py"):
        assert build.windows_trouble(["Nereid/nereid/app.py", bad]), bad
    assert "the same file on Windows as Nereid/nereid/Packs/x.yaml" in build.windows_trouble(
        ["Nereid/nereid/Packs/x.yaml", "Nereid/nereid/packs/X.yaml"])[0]
    for good in ("Nereid/nereid/shelf/es/con-amor.txt", "Nereid/nereid/console.py", "Nereid/python/site-packages/fastapi/.agents/x.md",
                 "Nereid/python/python314._pth", "Nereid/Start Nereid.bat", "Nereid/BEFORE YOU GO OFFLINE.txt"):
        assert build.windows_trouble([good]) == [], good
    python = tmp_path / "python"
    shutil.copytree(bundle.python, python)
    (python / build.SITE / "fastapi" / "Aux.py").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="could not unzip these on Windows"):
        build.plan(bundle.wheels, PYTHONS, python=python)
    (python / build.SITE / "fastapi" / "Aux.py").unlink()
    (python / build.SITE / "FastAPI").mkdir()
    (python / build.SITE / "FastAPI" / "__init__.py").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="the same file on Windows as"):
        build.plan(bundle.wheels, PYTHONS, python=python)


# ---------------------------------------------------------------------------
# the Python in the zip: the download
# ---------------------------------------------------------------------------
def _serves(data: bytes, seen: list | None = None):
    def opener(url):
        if seen is not None:
            seen.append(url)
        return io.BytesIO(data)
    return opener


def test_the_python_is_one_pinned_release_from_python_org():
    assert re.fullmatch(r"3\.\d+\.\d+", build.BUNDLED) and build._minor(build.BUNDLED) in build.PYTHONS
    assert re.fullmatch(r"[0-9a-f]{64}", build.BUNDLED_SHA256)
    url = build.PYTHON_URL.format(v=build.BUNDLED)
    assert url == f"https://www.python.org/ftp/python/{build.BUNDLED}/python-{build.BUNDLED}-embed-amd64.zip"
    assert urllib.parse.urlsplit(url).hostname == build.PYTHON_HOST and url.startswith("https://")
    assert build.TARGETS["windows"].python and not build.TARGETS["linux"].python


def test_a_download_with_the_right_checksum_is_kept_and_used_again(tmp_path):
    data, seen = _embeddable(), []
    sha = hashlib.sha256(data).hexdigest()
    path = build.fetch_python(tmp_path / "kept", sha256=sha, opener=_serves(data, seen))
    assert path.read_bytes() == data and seen == [build.PYTHON_URL.format(v=build.BUNDLED)]
    assert [p.name for p in path.parent.iterdir()] == [path.name]            # no .part left
    assert build.fetch_python(tmp_path / "kept", sha256=sha, opener=_no_network) == path   # there already: checked, not fetched


def test_a_download_with_another_checksum_stops_the_build_and_is_thrown_away(tmp_path, capsys):
    data = _embeddable()
    tampered = data + b"one byte more"
    sha = hashlib.sha256(data).hexdigest()
    with pytest.raises(SystemExit) as stop:
        build.fetch_python(tmp_path, sha256=sha, opener=_serves(tampered))
    said = str(stop.value)
    assert "nothing was built" in said and sha in said and hashlib.sha256(tampered).hexdigest() in said
    assert "python.org" in said and list(tmp_path.iterdir()) == []            # not kept, so never unpacked
    # the real pinned checksum refuses a stand-in the same way
    with pytest.raises(SystemExit, match="SHA-256 expected: " + build.BUNDLED_SHA256):
        build.fetch_python(tmp_path, opener=_serves(data))
    assert list(tmp_path.iterdir()) == []


def test_a_kept_file_with_another_checksum_stops_the_build(tmp_path):
    kept = tmp_path / f"python-{build.BUNDLED}-embed-amd64.zip"
    kept.write_bytes(b"not what python.org published")
    with pytest.raises(SystemExit) as stop:
        build.fetch_python(tmp_path, opener=_no_network)
    assert "nothing was built" in str(stop.value) and "Delete it" in str(stop.value) and build.BUNDLED_SHA256 in str(stop.value)
    assert kept.read_bytes() == b"not what python.org published"              # left for the person to look at


def test_no_network_stops_the_build_with_a_plain_message(tmp_path, monkeypatch):
    def refused(url):
        raise urllib.error.URLError("Temporary failure in name resolution")
    with pytest.raises(SystemExit) as stop:
        build.fetch_python(tmp_path / "new", opener=refused)
    said = str(stop.value)
    assert said.startswith("Could not fetch https://www.python.org/ftp/python/") and "name resolution" in said
    assert "cannot be built without" in said and "--python" in said
    assert list((tmp_path / "new").iterdir()) == []
    monkeypatch.setattr(build, "PYTHON_MAX", 100)                             # an answer far too large is not it
    with pytest.raises(SystemExit, match="Could not fetch"):
        build.fetch_python(tmp_path / "new", opener=_serves(b"x" * 500))
    assert list((tmp_path / "new").iterdir()) == []


def test_a_redirect_away_from_python_org_is_refused():
    url = build.PYTHON_URL.format(v=build.BUNDLED)
    req = urllib.request.Request(url)
    for elsewhere in ("https://example.com/python.zip", "http://www.python.org/ftp/python.zip",
                      "https://www.python.org.example.com/python.zip"):
        with pytest.raises(urllib.error.HTTPError):
            build._SameHost().redirect_request(req, None, 302, "Found", {}, elsewhere)
    assert build._SameHost().redirect_request(req, None, 302, "Found", {}, "https://www.python.org/ftp/x.zip") is not None


def test_the_python_is_unpacked_only_into_a_new_folder_and_never_outside_it(tmp_path):
    def archive(name: str, data: bytes) -> Path:
        (tmp_path / name).write_bytes(data)
        return tmp_path / name

    good = archive("good.zip", _embeddable())
    used = tmp_path / "used"
    used.mkdir()
    (used / "something").write_text("here already", encoding="utf-8")
    with pytest.raises(SystemExit, match="not empty"):
        build.unpack_python(good, used)
    for n, bad in enumerate(("../outside.txt", "/abs.txt", "a/../../b.txt", "C:evil.txt", "a\\b.txt")):
        with pytest.raises(SystemExit, match="will not unpack"):
            build.unpack_python(archive(f"bad{n}.zip", _embeddable({bad: b"x"})), tmp_path / f"bad{n}")
    assert not (tmp_path / "outside.txt").exists() and not (tmp_path.parent / "b.txt").exists()
    link = io.BytesIO()
    with zipfile.ZipFile(link, "w") as z:
        info = zipfile.ZipInfo("python.exe")
        info.create_system, info.external_attr = 3, 0o120777 << 16           # a symbolic link
        z.writestr(info, "/bin/sh")
    with pytest.raises(SystemExit, match="will not unpack"):
        build.unpack_python(archive("link.zip", link.getvalue()), tmp_path / "link")
    with pytest.raises(SystemExit, match="is not the embeddable package"):
        build.unpack_python(archive("part.zip", _embeddable(drop=("python.exe", "LICENSE.txt"))), tmp_path / "part")
    with pytest.raises(SystemExit, match="could not be unpacked"):
        build.unpack_python(archive("junk.zip", b"this is not a zip"), tmp_path / "junk")


# ---------------------------------------------------------------------------
# the Python in the zip: its layout, its ._pth, its packages
# ---------------------------------------------------------------------------
def test_the_bundled_python_is_the_package_as_published_with_its_licence(bundle):
    with zipfile.ZipFile(bundle.archive) as z:
        for name in z.namelist():
            if name != f"python{MM}._pth":
                assert (bundle.python / name).read_bytes() == z.read(name), name   # byte for byte
    for name in build.embed_files():
        assert (bundle.python / name).is_file(), name
    assert "LICENSE.txt" in build.embed_files() and "python.exe" in build.embed_files()
    assert b"PYTHON SOFTWARE FOUNDATION LICENSE" in (bundle.python / "LICENSE.txt").read_bytes()


def test_the_pth_file_names_the_library_the_packages_and_the_app_folder(bundle):
    raw = (bundle.python / f"python{MM}._pth").read_bytes()
    assert raw == build.pth_text().encode("ascii") and b"\n" not in raw.replace(b"\r\n", b"")
    # As CPython reads it (Modules/getpath.py): what follows a # is dropped, blank lines are skipped, each
    # other line is a folder relative to the file's own, and "import site" would turn site back on.
    lines = [ln.partition("#")[0].strip() for ln in raw.decode("ascii").split("\n")]
    lines = [ln for ln in lines if ln]
    assert lines == [f"python{MM}.zip", ".", build.SITE, ".."]
    assert not any(ln.startswith("import") for ln in lines)
    # each line leads where it should: the standard library, python/, the packages, the folder of launch.py
    assert (bundle.python / lines[0]).is_file() and (bundle.python / lines[2] / "fastapi").is_dir()
    assert (bundle.python / lines[3]).resolve() == bundle.python.parent.resolve()


def test_the_packages_are_installed_for_that_python_on_windows(bundle):
    site = bundle.site
    for package in ("fastapi", "pydantic", "pydantic_core", "uvicorn", "yaml"):
        assert (site / package / "__init__.py").is_file(), package
    assert (site / "colorama" / "__init__.py").is_file()
    # the compiled modules are the ones for this Python, of the two the wheels folder offers
    assert sorted(p.name for p in site.rglob("*.pyd")) == [f"_pydantic_core{PYD}", f"_yaml{PYD}"]
    assert not list(site.rglob("*.so")) and not list(site.rglob("*.pth"))
    assert not (site / "bin").exists() and not (site / "Scripts").exists()   # launchers for this machine's Python
    assert not list(site.rglob("__pycache__")) and not list(site.rglob("*.pyc"))
    dists = {d.name: d for d in build.installed(site)}
    assert set(dists) == {"fastapi", "pydantic", "pydantic_core", "uvicorn", "pyyaml", "colorama"}
    assert {build._packaging().canonicalize_name(n) for n in dists} == set(build.pins(bundle.requirements, "windows", build.BUNDLED))
    for d in dists.values():
        assert build._fits(d.tags, build._minor(build.BUNDLED), ("win_amd64",)), d.folder
    assert {str(t) for t in dists["pydantic_core"].tags} == {f"cp{MM}-cp{MM}-win_amd64"}
    assert build.missing_in(site, "windows", build.BUNDLED) == []
    assert build.check_bundle(bundle.python, "windows", SOURCES) == []


def test_what_is_wrong_with_a_bundle_is_found_by_reading_it(bundle, tmp_path):
    def problems(change, sources=SOURCES) -> str:
        python = tmp_path / f"python{len(list(tmp_path.iterdir()))}"
        shutil.copytree(bundle.python, python)
        change(python, python / build.SITE)
        return "\n".join(build.check_bundle(python, "windows", sources))

    def no_colorama(python, site):
        shutil.rmtree(site / "colorama")
        shutil.rmtree(site / "colorama-0.4.6.dist-info")
    assert "lacks colorama>=0.4, which a package in it needs on windows" in problems(no_colorama)

    def other_python(python, site):
        (site / "yaml" / f"_yaml{PYD}").rename(site / "yaml" / "_yaml.cp313-win_amd64.pyd")
    assert f"_yaml.cp313-win_amd64.pyd is not a {PYD} module" in problems(other_python)

    def other_tags(python, site):
        wheel = site / "pyyaml-6.0.dist-info" / "WHEEL"
        wheel.write_text(wheel.read_text(encoding="utf-8").replace(f"cp{MM}-cp{MM}", "cp313-cp313"), encoding="utf-8")
    assert "pyyaml-6.0.dist-info is not for CPython 3.14 on win_amd64" in problems(other_tags)

    assert "is compiled for another system" in problems(
        lambda python, site: (site / "yaml" / "_yaml.cpython-314-x86_64-linux-gnu.so").write_bytes(b"\x7fELF"))
    assert "is not built for 64-bit Windows" in problems(
        lambda python, site: (site / "yaml" / f"_yaml{PYD}").write_bytes(_pe(machine=0x14C)))
    assert "needs MSVCP140.dll, which is not in python/" in problems(
        lambda python, site: (site / "yaml" / f"_yaml{PYD}").write_bytes(_pe((f"python{MM}.dll", "MSVCP140.dll"))))
    assert "needs VCRUNTIME140.dll" in problems(lambda python, site: (python / "vcruntime140.dll").unlink())
    assert "not a Windows program file" in problems(
        lambda python, site: (site / "yaml" / f"_yaml{PYD}").write_bytes(b"MZ" + b"\0" * 70))
    assert "headers cannot be read" in problems(
        lambda python, site: (site / "yaml" / f"_yaml{PYD}").write_bytes(_pe()[:0x100]))
    assert "would not be read" in problems(lambda python, site: (site / "extra.pth").write_text("x", encoding="utf-8"))
    assert "python/LICENSE.txt is missing" in problems(lambda python, site: (python / "LICENSE.txt").unlink())
    assert "is not the one this script writes" in problems(
        lambda python, site: (python / f"python{MM}._pth").write_text("import site\n", encoding="ascii"))
    assert "holds no packages" in problems(lambda python, site: shutil.rmtree(site))
    # the app's imports: a package that is not there, a part of Python the embeddable package leaves out
    nothing = lambda python, site: None  # noqa: E731
    assert "nereid/x.py imports requests, which the Python in the zip does not have" in problems(
        nothing, {**SOURCES, "nereid/x.py": "import requests\n"})
    assert "imports tkinter" in problems(nothing, {**SOURCES, "nereid/x.py": "def f():\n    from tkinter import Tk\n"})
    assert problems(nothing, {**SOURCES, "nereid/x.py": "try:\n    import requests\nexcept ModuleNotFoundError:\n    requests = None\n"}) == ""


def test_a_program_file_is_read_not_run():
    machine, dlls = build.pe_imports(_pe(("python314.dll", "KERNEL32.dll")))
    assert machine == build.AMD64 and dlls == ["python314.dll", "KERNEL32.dll"]
    assert build.pe_imports(_pe(()))[1] == []
    for junk in (b"", b"#!/bin/sh\n", b"\x7fELF" + b"\0" * 100, b"MZ" + b"\0" * 10):
        with pytest.raises(ValueError):
            build.pe_imports(junk)


def test_an_unfit_python_stops_the_build(bundle, tmp_path, monkeypatch):
    # (pip has run for the fixture already: here its result is copied)
    monkeypatch.setattr(build, "install_packages", lambda site, *rest: shutil.copytree(bundle.site, site))
    with pytest.raises(SystemExit) as stop:                      # the app imports what requirements.txt does not bring
        build.bundle_python(bundle.archive, tmp_path / "python", bundle.wheels, "windows", bundle.requirements,
                            {**SOURCES, "nereid/x.py": "import requests\n"})
    assert "nothing was built" in str(stop.value) and "imports requests" in str(stop.value)
    build.bundle_python(bundle.archive, tmp_path / "fit", bundle.wheels, "windows", bundle.requirements, SOURCES)


def test_the_start_file_checks_for_exactly_what_the_app_imports():
    """The real app: its imports are the four the start file tries before it trusts the Python in the folder,
    and requirements.txt names the packages that bring them."""
    wanted = _third_party(build.app_sources())
    assert wanted == {"fastapi", "pydantic", "uvicorn", "yaml"}
    bat = (ROOT / "release" / "Start Nereid.bat").read_text(encoding="utf-8")
    checks = re.findall(r'^"%OWN_PY%" -c "import ([^"]+)"', bat, re.M)
    assert len(checks) == 2 and all({m.strip() for m in c.split(",")} == wanted for c in checks)
    assert {"fastapi", "uvicorn", "pyyaml", "pydantic"} <= set(build.pins(ROOT / "requirements.txt", "windows", build.BUNDLED))
    # and every module the app needs from Python itself is one this script knows the embeddable package has
    assert not {m for m in build.imports_of(build.app_sources()) if m in ("tkinter", "venv", "ensurepip", "idlelib", "turtle")}


# ---------------------------------------------------------------------------
# requirements.txt: what the app runs on, every package pinned; the build takes exactly that
# ---------------------------------------------------------------------------
DEV_ONLY = {"pytest", "httpx", "httpcore", "certifi", "ruff", "playwright", "greenlet", "pygments", "pluggy",
            "iniconfig", "packaging", "colorama"}


def test_the_run_requirements_are_pinned_whole_and_hold_no_test_package():
    run = build.pins(ROOT / "requirements.txt", "windows", build.BUNDLED)
    assert {"fastapi", "uvicorn", "pyyaml", "pydantic", "pydantic-core", "starlette", "anyio", "h11", "click"} <= set(run)
    assert not set(run) & DEV_ONLY
    # one set for every Python the download is built for, and for Linux (the Dockerfile, CI)
    for target in ("windows", "linux"):
        for version in build.PYTHONS:
            assert build.pins(ROOT / "requirements.txt", target, version) == run, (target, version)
    # the developer file: pinned the same way, the tools the checks use, nothing said twice
    dev = build.pins(ROOT / "requirements-dev.txt", "linux", "3.14")
    assert {"pytest", "httpx", "ruff", "playwright"} <= set(dev) and not set(dev) & set(run)
    assert "colorama" in build.pins(ROOT / "requirements-dev.txt", "windows", "3.14") and "colorama" not in dev
    assert set(dev) <= DEV_ONLY


def test_the_app_imports_nothing_that_only_the_tests_bring():
    sources = build.app_sources()
    imported = set(build.imports_of(sources))
    assert not imported & {"pytest", "_pytest", "httpx", "httpcore", "playwright", "certifi", "pygments", "pluggy",
                           "iniconfig", "packaging", "greenlet", "colorama"}
    # fastapi's and starlette's test client is the one part of them that needs httpx
    assert not any("testclient" in text.lower() for text in sources.values())
    # and each package the app does import is one requirements.txt pins by name
    run = build.pins(ROOT / "requirements.txt", "windows", build.BUNDLED)
    assert {"pyyaml" if m == "yaml" else m for m in _third_party(sources)} <= set(run)


def test_a_line_that_does_not_pin_one_package_stops_the_build(tmp_path):
    req = tmp_path / "requirements.txt"
    for bad in ("fastapi>=1.0", "fastapi", "fastapi==1.*", "fastapi==1.0,!=1.1", "uvicorn[standard]==1.0",
                "-r other.txt", "--find-links wheels", "fastapi @ https://example.com/fastapi-1.0-py3-none-any.whl"):
        req.write_text(f"pyyaml==6.0\n{bad}\n", encoding="utf-8")
        with pytest.raises(SystemExit) as stop:
            build.pins(req, "windows", "3.14")
        assert "requirements.txt, line 2: every line must pin one package" in str(stop.value) and bad in str(stop.value)
    req.write_text("# nothing\n\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="names no package"):
        build.pins(req, "windows", "3.14")
    # a marker is answered as the target answers it, not as this machine does
    req.write_text('PyYAML==6.0\ncolorama==0.4.6 ; sys_platform == "win32"\nuvloop==1.0 ; sys_platform != "win32"\n'
                   'tomli==2.0 ; python_version < "3.12"\n', encoding="utf-8")
    assert {n: str(v) for n, v in build.pins(req, "windows", "3.14").items()} == {"pyyaml": "6.0", "colorama": "0.4.6"}
    assert set(build.pins(req, "linux", "3.11")) == {"pyyaml", "uvloop", "tomli"}


def test_the_wheels_are_exactly_what_the_file_pins(bundle, tmp_path):
    two = ("3.13", "3.14")                                       # the stand-in compiled package is built for these
    build.check_wheels(bundle.wheels, "windows", two, bundle.requirements)
    with pytest.raises(SystemExit, match=r"no wheel for Python 3\.11 \(windows\) of: pydantic-core==2\.0, pyyaml==6\.0"):
        build.check_wheels(bundle.wheels, "windows", ("3.11", "3.14"), bundle.requirements)
    # a package that needs one the file does not pin: only Windows asks for it, so pip, run here, would not say
    short = tmp_path / "requirements.txt"
    short.write_text(PINNED.replace("colorama==0.4.6\n", ""), encoding="utf-8")
    kept = tmp_path / "kept"
    shutil.copytree(bundle.wheels, kept)
    (kept / "colorama-0.4.6-py2.py3-none-any.whl").unlink()
    with pytest.raises(SystemExit) as stop:
        build.check_wheels(kept, "windows", two, short)
    assert "requirements.txt does not pin everything its packages need on windows with Python 3.13: colorama>=0.4" in str(stop.value)
    assert "Add each to requirements.txt with its version" in str(stop.value)
    with pytest.raises(SystemExit, match="does not pin everything its packages need on windows with Python 3.14.10: colorama>=0.4"):
        build.install_packages(tmp_path / "site", kept, "windows", build.BUNDLED, short)
    # a folder kept from an earlier build with something the file no longer names (a test package, an old version)
    _wheel(kept, "pytest-9.0.3-py3-none-any.whl", [])
    _wheel(kept, "colorama-0.4.6-py2.py3-none-any.whl", [])
    with pytest.raises(SystemExit, match="holds wheels requirements.txt does not name: pytest-9.0.3-py3-none-any.whl"):
        build.check_wheels(kept, "windows", two, bundle.requirements)


def test_ci_and_the_dockerfile_follow_the_requirements_files():
    import yaml
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    # the tests run on the Pythons the download is built for, the one in the zip among them
    assert tuple(ci["jobs"]["test"]["strategy"]["matrix"]["python-version"]) == build.PYTHONS
    assert build._minor(build.BUNDLED) in build.PYTHONS
    both = "pip install -r requirements.txt -r requirements-dev.txt"
    for job in ("test", "smoke"):
        runs = [step.get("run", "") for step in ci["jobs"][job]["steps"]]
        assert both in runs, job
        assert not any("pip install" in r and r != both for r in runs), job
    # and the browser smoke test on the Python the zip carries
    assert str(ci["jobs"]["smoke"]["steps"][1]["with"]["python-version"]) == build._minor(build.BUNDLED)
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "RUN pip install --no-cache-dir -r requirements.txt\n" in docker
    assert [ln for ln in docker.splitlines() if "pip install" in ln] == ["RUN pip install --no-cache-dir -r requirements.txt"]
    assert "requirements-dev" not in docker
    assert re.search(r"^FROM python:(3\.\d+)-slim$", docker, re.M).group(1) in build.PYTHONS
    for doc in ("README.md", "CLAUDE.md"):
        assert both in (ROOT / doc).read_text(encoding="utf-8"), doc


def test_a_linux_zip_has_no_python_of_its_own(bundle):
    names = {e.name for e in build.plan(bundle.wheels, PYTHONS)}
    assert not any(n.startswith("Nereid/python/") for n in names) and "Nereid/start.sh" in names


# ---------------------------------------------------------------------------
# the start files and the two text files
# ---------------------------------------------------------------------------
def test_the_windows_start_file_is_what_cmd_exe_can_read(entries):
    bat = entries["Nereid/Start Nereid.bat"].data
    assert bat.isascii()
    assert b"\n" not in bat.replace(b"\r\n", b"")            # Windows line endings throughout
    text = bat.decode("ascii")
    assert "@PYTHON" not in text
    assert 'set "COVERED=3.14 3.13 3.12 3.11"' in text and "3.11 to 3.14" in text
    labels = {m.lower() for m in re.findall(r"^:(\w+)", text, re.M)}
    assert len(labels) == len(re.findall(r"^:(\w+)", text, re.M))    # no label twice
    jumps = re.findall(r"\bgoto\s+:?(\w+)", text, re.I) + re.findall(r"\bcall\s+:(\w+)", text, re.I)
    assert jumps and {j.lower() for j in jumps} <= labels
    # No parenthesised blocks: a folder such as "Nereid (1)" expanded inside one would end it early.
    code = [ln for ln in text.split("\r\n") if not ln.lstrip().lower().startswith(("rem", "echo"))]
    assert not any(ln.rstrip().endswith("(") or ln.lstrip().startswith(")") for ln in code)
    assert "!" not in "".join(code)                          # nothing needs delayed expansion
    assert "%~dp0" in text and "powershell" not in text.lower()
    assert "--no-index" in text and "NEREID_FILE" in text and "SECT_ACADEMY_FILE" in text
    # what is echoed has nothing cmd.exe would act on
    for ln in text.split("\r\n"):
        if ln.lower().startswith("echo ") and not ln.startswith("echo."):
            assert not set(ln) & set("&|<>^!"), ln
    how = entries["Nereid/HOW TO START.txt"].data
    assert b"\n" not in how.replace(b"\r\n", b"") and b"@PYTHON" not in how


def test_the_start_file_runs_the_python_in_the_folder_first_and_says_which_is_in_use(entries):
    lines = entries["Nereid/Start Nereid.bat"].data.decode("ascii").split("\r\n")
    at = {ln: n for n, ln in reversed(list(enumerate(lines)))}                # a line -> where it first stands
    assert 'set "OWN_PY=%HERE%python\\python.exe"' in at
    # still: from inside the zip it says to unzip first, and the save file is chosen before any Python runs
    assert at['if not exist "%HERE%nereid\\__main__.py" goto not_unzipped'] < at[":save_chosen"]
    assert any(ln.startswith("echo Nereid has to be unzipped before it can start") for ln in lines)
    assert at['set "NEREID_FILE=%DATA%\\Nereid\\nereid_state.json"'] < at[":save_chosen"]
    start = at[":save_chosen"]
    block = [ln for ln in lines[start + 1:at[":own_missing"]] if ln and not ln.startswith("rem")]
    using = f"echo Nereid is using the Python in this folder (python\\python.exe, Python {build.BUNDLED}). Nothing installed on this PC is needed."
    assert block == [
        'if not exist "%OWN_PY%" goto own_missing',
        '"%OWN_PY%" -c "import fastapi, pydantic, uvicorn, yaml" <nul >nul 2>nul',
        "if errorlevel 1 goto own_failed",
        "if not errorlevel 0 goto own_failed",              # a program Windows could not load ends below zero
        using,
        '"%OWN_PY%" "%HERE%launch.py" %CARRY%',             # the same launch.py and arguments as the other path
        "if errorlevel 1 goto stopped",
        "endlocal",
        "exit /b 0",
    ]
    # Whichever Python it is, the first line printed says so: nothing is echoed before these.
    first = [n for n, ln in enumerate(lines) if ln.startswith("echo")]
    assert lines[first[0]] == using
    for label in (":own_missing", ":own_failed"):
        said = next(ln for ln in lines[at[label] + 1:] if ln.startswith("echo"))
        assert said.startswith("echo Nereid's own Python (") and "so it falls back on a Python installed on this PC" in said, label
        assert "goto fallback" in lines[at[label]:at[label] + 6]
    # The other path is all still there, after it: an installed Python, .venv, the wheels, with no internet.
    rest = lines[at[":fallback"]:]
    for kept in ('if not exist "%VENV_PY%" goto setup', "for %%V in (%COVERED%) do call :try_python py -%%V",
                 '%PY% -m venv "%VENV%" <nul', '"%VENV_PY%" "%HERE%launch.py" %CARRY%', ":no_python", ":install_online"):
        assert kept in rest, kept
    assert any('--no-index --find-links "%HERE%wheels" -r "%HERE%requirements.txt"' in ln for ln in rest)
    assert any("unzip the Nereid download again" in ln for ln in rest[rest.index(":no_python"):])


def test_the_two_text_files_are_plain_windows_text(entries):
    for name in ("HOW TO START.txt", "BEFORE YOU GO OFFLINE.txt"):
        data = entries[f"Nereid/{name}"].data
        assert data.isascii() and b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b""), name
        assert b"@" not in data.replace(b"\r\n", b" "), name                  # no placeholder, no note for later
    how = entries["Nereid/HOW TO START.txt"].data.decode("ascii")
    assert f"CPython {build.BUNDLED} for 64-bit Windows" in how and "Python Software Foundation License" in how
    assert "python\\LICENSE.txt" in how and f"python{MM}._pth" in how
    assert "Nothing needs installing" in how
    # it sends the reader to the checklist, and says why: the three things that cannot be put right offline
    pointer = next(ln for ln in how.split("\r\n") if "BEFORE YOU GO OFFLINE.txt" in ln)
    assert "voices" in pointer and "clock" in pointer and "USB stick" in pointer and "while you still have it" in pointer
    # the other way in is still described: an installed Python, .venv, the wheels
    assert "uses a Python installed on the PC instead" in how and '".venv"' in how and '"wheels"' in how
    assert "Python 3.11 to 3.14" in how and "sh start.sh" in how


def _words(text: str) -> str:
    """Markdown or plain text, as the words alone."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return " ".join(text.replace("`", "").replace("**", "").replace("→", ">").split())


def test_the_checklist_in_the_zip_is_the_readme_section_and_says_only_what_is_so(entries):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = re.search(r"^## (Before a long time offline\n.*?)(?=^## )", readme, re.S | re.M).group(1)
    text = entries["Nereid/BEFORE YOU GO OFFLINE.txt"].data.decode("ascii")
    assert _words(text) == _words(section)
    # the three things nothing else tells the learner: voices need the internet to install, the clock, a copy off the disk
    assert "Install a voice for each language you study" in text and "Windows downloads the voice, so it has to be done now" in text
    assert "Set the clock" in text and "Without the internet Windows cannot correct its clock" in text
    assert "Back up once a week, off the PC" in text and "to a USB stick" in text and "on the same disk" in text
    # what it quotes is what is printed and shown
    bat = (ROOT / "release" / "Start Nereid.bat").read_text(encoding="utf-8")
    launcher = (ROOT / "release" / "launch.py").read_text(encoding="utf-8")
    page = (ROOT / "nereid" / "static" / "main.js").read_text(encoding="utf-8")
    voices = (ROOT / "nereid" / "static" / "voices.js").read_text(encoding="utf-8")
    assert '"Nereid is using the Python in this folder"' in text and "echo Nereid is using the Python in this folder" in bat
    assert '"falls back on a Python installed on this PC"' in text and bat.count("so it falls back on a Python installed on this PC") == 2
    assert '"Nereid is running at http://127.0.0.1:8200"' in text and 'print(f"Nereid is running at {url}' in launcher
    assert 'env.get("PORT", "8200")' in launcher and "is using port {port}" in launcher and "using port 8200" in text
    for shown in ("Hear it", "none installed", "Download backup", "Restore", "Voices", "<h2>Settings</h2>", "'Progress'"):
        assert shown in page, shown
        assert shown.strip("<h2>/'") in text, shown
    assert "Time & language → Language & region" in voices and "Time & language > Language & region" in text
    assert "Then restart the browser" in page and "Restart the browser" in text
    assert "A language with no voice is read and typed instead of spoken" in page and "read and typed instead of spoken" in text
    # where progress is: the start file's folder, the app's file names
    state = (ROOT / "nereid" / "state.py").read_text(encoding="utf-8")
    assert "%LOCALAPPDATA%\\Nereid" in text and 'set "NEREID_FILE=%DATA%\\Nereid\\nereid_state.json"' in bat
    assert 'Path(p + ".bak")' in state and "nereid_state.json.bak" in text
    assert 'Path(p + ".books")' in (ROOT / "nereid" / "reader.py").read_text(encoding="utf-8") and "nereid_state.json.books" in text
    assert 'Path(p + ".cache")' in (ROOT / "nereid" / "listening.py").read_text(encoding="utf-8") and "nereid_state.json.cache" in text
    assert "getTimezoneOffset" in page and "time zone" in text               # the day follows the PC's clock and zone
    assert f"python-{build.BUNDLED}-amd64.exe" in text
    # the three lines once kept for later are written: a card set aside, the date warning, the dated copies
    source = (ROOT / "release" / "BEFORE YOU GO OFFLINE.txt").read_text(encoding="utf-8")
    assert "@LATER@" not in source and "LATER" not in section and "LATER" not in text and "merged" not in text
    assert "Set this card aside" in page and "Cards set aside" in page and '"Set this card aside"' in text
    assert "<h2>Check the date</h2>" in page and "The date is right" in page and '"Check the date"' in text
    assert 'BACKUPS_SUFFIX = ".backups"' in state
    assert "KEEP_DAILY, KEEP_WEEKLY, KEEP_MONTHLY = 7, 8, 12" in state and "last 7 days, 8 weeks and 12 months in which Nereid was used" in text
    assert "nereid_state.json.backups folder" in text and "goes to the USB stick" in text


def test_the_readme_credits_the_python_in_the_zip():
    readme = _words((ROOT / "README.md").read_text(encoding="utf-8"))
    assert f"CPython {build.BUNDLED} from python.org, under the Python Software Foundation License" in readme
    assert "python/LICENSE.txt" in readme and f"python{MM}._pth" in readme
    assert "a Python installed on the PC instead" in readme and "wheels/" in readme   # the fallback, still described


def test_the_written_zip_keeps_start_sh_runnable(entries, tmp_path):
    picked = [entries[n] for n in ("Nereid/start.sh", "Nereid/Start Nereid.bat", "Nereid/launch.py", "Nereid/nereid/env.py",
                                   "Nereid/python/python.exe", f"Nereid/python/python{MM}.zip", f"Nereid/python/python{MM}._pth")]
    out = tmp_path / "Nereid-test-windows.zip"
    build.write_zip(picked, out)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        sh = z.getinfo("Nereid/start.sh")
        assert (sh.external_attr >> 16) & 0o111
        assert b"\r\n" not in z.read("Nereid/start.sh") and b"@PYTHON" not in z.read("Nereid/start.sh")
        assert z.read("Nereid/nereid/env.py") == (ROOT / "nereid" / "env.py").read_bytes()
        assert z.read(f"Nereid/python/python{MM}._pth") == build.pth_text().encode("ascii")
        assert z.getinfo(f"Nereid/python/python{MM}.zip").compress_type == zipfile.ZIP_STORED
    assert not out.with_name(out.name + ".part").exists()
    assert "python" in build.sizes(out) and "start files" in build.sizes(out)


def test_start_sh_is_as_it_was(entries):
    sh = entries["Nereid/start.sh"].data.decode("utf-8")
    assert 'VPY="$VENV/bin/python"' in sh and "--no-index" in sh and 'exec "$VPY" "$HERE/launch.py" $CARRY "$@"' in sh
    assert "python/python" not in sh and "python.exe" not in sh              # the python folder is for Windows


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
# a zip that was really built: python scripts/build_release.py, then this
# ---------------------------------------------------------------------------
def _built_zip() -> Path | None:
    named = os.environ.get("NEREID_RELEASE_ZIP")
    if named:
        return Path(named)
    found = sorted((ROOT / "dist").glob("Nereid-*-windows.zip"))
    return found[-1] if found else None


def test_a_built_windows_zip_carries_a_python_fit_to_start_the_app(tmp_path):
    """The real thing, read (nothing in it can be run here): python.org's Python as the zip carries it, the
    packages pip installed for it, and the app's own files, checked together as the build checks them."""
    path = _built_zip()
    if path is None:
        pytest.skip("no built zip: run python scripts/build_release.py (or set NEREID_RELEASE_ZIP)")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert z.testzip() is None and all(n.startswith("Nereid/") for n in names)
        assert "Nereid/python/python.exe" in names, f"{path} has no Python of its own: build it again"
        assert max(len(n) for n in names) <= build.MAX_NAME and build.windows_trouble(names) == []
        for info in z.infolist():                              # python/ alone is unpacked, into the test's own folder
            if info.filename.startswith("Nereid/python/") and not info.is_dir():
                assert ".." not in info.filename.split("/")
                out = tmp_path / info.filename
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(info))
        sources = {n.split("/", 1)[1]: z.read(n).decode("utf-8") for n in names
                   if n.endswith(".py") and (n.startswith("Nereid/nereid/") or n.count("/") == 1)}
        texts = {n: z.read(f"Nereid/{n}") for n in ("Start Nereid.bat", "HOW TO START.txt", "BEFORE YOU GO OFFLINE.txt")}
        (tmp_path / "requirements.txt").write_bytes(z.read("Nereid/requirements.txt"))
        licence = z.read("Nereid/python/LICENSE.txt")
        wheels = [n for n in names if n.startswith("Nereid/wheels/") and n.endswith(".whl")]
    python = tmp_path / "Nereid" / "python"
    version = re.search(r"\(python\\python\.exe, Python (3\.\d+\.\d+)\)", texts["Start Nereid.bat"].decode("ascii")).group(1)
    mm = build._mm(version)
    # the layout, and the ._pth
    for name in build.embed_files(version):
        assert (python / name).is_file(), name
    assert (python / f"python{mm}._pth").read_bytes() == build.pth_text(version).encode("ascii")
    assert b"PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in licence
    # the packages: for this CPython on win_amd64, complete, their compiled modules the right ones
    site = python / build.SITE
    canon = build._packaging().canonicalize_name
    dists = {canon(d.name): d for d in build.installed(site)}
    assert {"fastapi", "uvicorn", "pyyaml", "pydantic", "pydantic-core", "starlette"} <= set(dists)
    # exactly what the zip's own requirements.txt pins, each at its pinned version: nothing was left to the
    # day of the build, and no test package came along
    pinned = build.pins(tmp_path / "requirements.txt", "windows", version)
    assert {n: build._packaging().Version(d.version) for n, d in dists.items()} == pinned
    assert not set(dists) & DEV_ONLY
    for d in dists.values():
        assert build._fits(d.tags, build._minor(version), ("win_amd64",)), d.folder
    compiled = sorted(p.relative_to(site).as_posix() for p in site.rglob("*.pyd"))
    assert compiled and all(c.endswith(f".cp{mm}-win_amd64.pyd") for c in compiled)
    assert f"pydantic_core/_pydantic_core.cp{mm}-win_amd64.pyd" in compiled and f"yaml/_yaml.cp{mm}-win_amd64.pyd" in compiled
    for p in [*site.rglob("*.pyd"), *python.glob("*.pyd"), *python.glob("*.dll"), *python.glob("*.exe")]:
        assert build.pe_imports(p.read_bytes())[0] == build.AMD64, p.name
    # the app in the zip: every module it imports is in that Python; then everything check_bundle looks at
    assert "nereid/app.py" in sources and "launch.py" in sources
    for module in _third_party(sources):
        assert (site / module).is_dir() or (site / f"{module}.py").is_file(), module
    assert build.check_bundle(python, "windows", sources, version) == []
    # the fallback is still in the zip, and the texts are Windows text
    assert any(f"-cp{mm}-cp{mm}-win_amd64.whl" in w for w in wheels) and any("-cp311-cp311-win_amd64.whl" in w for w in wheels)
    in_wheels = {(str(name), ver) for name, ver, _b, _t in (build._packaging().parse_wheel_filename(w.rsplit("/", 1)[1]) for w in wheels)}
    assert in_wheels == set(pinned.items())                       # the same packages, for an installed Python
    for name, data in texts.items():
        assert data.isascii() and b"\n" not in data.replace(b"\r\n", b""), name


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
