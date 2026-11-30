"""Build the download: ``dist/Nereid-<YYYY-MM-DD>-windows.zip``, unzipped on a Windows PC and started with a
double-click: nothing to install first, and no internet needed after unzipping.

    python scripts/build_release.py                    # the Windows download
    python scripts/build_release.py --target linux     # Linux wheels, no Python of its own (to try the mechanism here)
    python scripts/build_release.py --wheels DIR       # keep the wheels in DIR: fetched once, reused after
    python scripts/build_release.py --python DIR       # keep python.org's download in DIR the same way

The zip holds one folder, ``Nereid/``:

    nereid/              the app: everything it serves and reads (courses, dictionaries, strokes, shelf, static),
                         with every licence and credit file in it; no caches
    sect_academy.py      the start command from before the rename
    requirements.txt, README.md
    python/              Windows only: a Python that needs no installing, python.org's "embeddable package" of the
                         release in BUNDLED, as published (its LICENSE.txt with it) but for python3xx._pth, which
                         names where it looks for modules; in python/site-packages, every package of
                         requirements.txt, installed here from wheels/ for exactly that Python
    wheels/              every package in requirements.txt, as wheels for the target, for each Python in
                         PYTHONS, plus the pure-Python ones: installing needs no internet
    Start Nereid.bat     Windows: runs python/ ; if that is missing or does not start, finds an installed Python,
                         makes .venv from wheels/ on the first start, and runs that
    start.sh             macOS / Linux: an installed Python and .venv (from PyPI, once, when wheels/ does not fit)
    launch.py            what both run: carries an older save over, starts the app, opens the browser
    HOW TO START.txt, BEFORE YOU GO OFFLINE.txt

The start files' sources are in ``release/``; ``@PYTHONS@`` and its kin are filled in here, and the Windows
files get Windows line endings. Nothing from tests/, scripts/, docs/ or .git goes in, and no save file ever.

requirements.txt is what the app needs to run, every package pinned, the ones the others bring included
(``pins``): the zip is built from it alone, so the tests' packages (requirements-dev.txt) are never in it. The
wheels are exactly those pins, per Python (pip download --no-deps); then every wheel's own requirements are
read with markers answered as the target answers them, which pip does not do when it runs elsewhere, and one
the file does not pin stops the build (``missing_for``, ``check_wheels``), as does a wheel in a kept folder
that the file does not name. If uv is installed, it then checks that the wheels alone resolve
requirements.txt for the target and each Python.

The Python in the zip: the one file fetched from python.org must have the SHA-256 written below, or the build
stops. It is unpacked into a new folder and nothing from it is ever run here (this may not even be Windows), so
python/ is checked by reading it (``check_bundle``): the packages' tags, what each needs, the compiled files
and the DLLs they ask for, and every module the app imports. tests/test_release.py holds all of this.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import email.parser
import hashlib
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
TOP = "Nereid"                                     # the one folder in the zip

# The Pythons the wheels are fetched for. 3.14 is what python.org has offered since October 2025;
# a Python outside these still works, but fetches its packages from the internet once.
PYTHONS = ("3.11", "3.12", "3.13", "3.14")

# The Python that goes into the Windows zip: python.org's embeddable package, one exact release. Its minor
# version must be one of PYTHONS (its packages come from the same wheels). 3.14.10 (25 October 2026) was the
# newest 3.14 on 2026-11-30. The SHA-256 is the one python.org publishes for the file: the "SHA-256 checksum"
# column of https://www.python.org/downloads/release/python-31410/ and the SPDX file beside the download
# (python-3.14.10-embed-amd64.zip.spdx.json) gave the same value that day, and the file fetched then had it.
# For a newer release, change both lines together, from the same two places.
BUNDLED = "3.14.10"
BUNDLED_SHA256 = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
PYTHON_HOST = "www.python.org"                     # the one host the Python is fetched from; no redirect leaves it
PYTHON_URL = "https://www.python.org/ftp/python/{v}/python-{v}-embed-amd64.zip"
PYTHON_MAX = 64 * 1024 * 1024                      # the download is about 12 MB: more than this is not it
PYTHON_MAX_UNPACKED = 256 * 1024 * 1024
SITE = "site-packages"                             # in python/: the packages, installed when the zip is built
# A path in the zip, "Nereid/..." included. File Explorer cannot unzip past 260 characters with the folder it is
# unzipped into, so this leaves 109 for that folder: C:\Users\<name>\Downloads\Nereid-<date>-windows (1)\ is
# about 70. (A .py file's __pycache__ copy is 25 longer; one Python cannot write is only a slower start.)
MAX_NAME = 150
# Names Windows will not make, so File Explorer stops unzipping at them: a device name before the first dot
# (con.txt, aux.yaml), a character Windows forbids, a part ending in a dot or a space.
WINDOWS_RESERVED = frozenset(["con", "prn", "aux", "nul", "conin$", "conout$",
                              *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))])
WINDOWS_FORBIDDEN = set('<>:"\\|?*') | {chr(i) for i in range(32)}


@dataclass(frozen=True)
class Target:
    platforms: tuple[str, ...]      # pip download --platform
    markers: dict                   # how the target answers environment markers (sys_platform == "win32", ...)
    uv_platform: str                # uv's name for it, for the cross-check
    python: bool = False            # the zip carries its own Python (python.org offers one for Windows only)


TARGETS = {
    "windows": Target(("win_amd64",), {"sys_platform": "win32", "platform_system": "Windows", "os_name": "nt",
                                       "platform_machine": "AMD64"}, "x86_64-pc-windows-msvc", python=True),
    "linux": Target(("manylinux2014_x86_64",), {"sys_platform": "linux", "platform_system": "Linux",
                                                "os_name": "posix", "platform_machine": "x86_64"},
                    "x86_64-manylinux2014"),
}

ROOT_FILES = ("sect_academy.py", "requirements.txt", "README.md")
# release/<source> -> (name in the zip, Windows line endings, executable)
START_FILES = {
    "Start Nereid.bat": ("Start Nereid.bat", True, False),
    "HOW TO START.txt": ("HOW TO START.txt", True, False),
    "BEFORE YOU GO OFFLINE.txt": ("BEFORE YOU GO OFFLINE.txt", True, False),
    "start.sh": ("start.sh", False, True),
    "launch.py": ("launch.py", False, False),
}
# A line of a start file that begins with this is a note for whoever edits it next: it is left out of the zip.
LATER = "@LATER@"

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "node_modules"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".tmp", ".swp", "~", ".orig", ".rej")
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SAVE_NAMES = ("nereid_state.json", "academy_state.json")   # progress, with its .bak, .books, .corrupt-*
NOT_SERVED = ("nereid/static/art/next",)                    # repaints waiting for their pins (CLAUDE.md)
STORED = (".whl", ".gz", ".webp", ".png", ".jpg", ".zip")   # already compressed

# What python/ must hold of the embeddable package ({mm} is 314 for 3.14), and what Windows itself brings.
EMBED_FILES = ("python.exe", "python{mm}.dll", "python{mm}.zip", "python{mm}._pth", "vcruntime140.dll", "LICENSE.txt")
AMD64 = 0x8664
# The DLLs of Windows 10 and 11 that a compiled file may ask for (api-ms-win-* and ext-ms-* are Windows' too).
# Anything else has to be in python/ or beside the file that asks: an installed Python or runtime is not there.
WINDOWS_DLLS = frozenset("""advapi32 bcrypt bcryptprimitives cfgmgr32 combase comctl32 comdlg32 crypt32 cryptbase
    dbghelp dnsapi gdi32 iphlpapi kernel32 kernelbase mswsock ncrypt netapi32 normaliz ntdll ole32 oleaut32 pdh
    powrprof propsys psapi rpcrt4 sechost secur32 setupapi shell32 shlwapi ucrtbase user32 userenv version
    winmm wintrust ws2_32""".split())
# Modules compiled into python3xx.dll on Windows (PC/config.c), the ones a program imports by name.
BUILT_IN = frozenset("""array atexit binascii builtins cmath errno faulthandler gc itertools marshal math mmap
    msvcrt nt sys time winreg zlib""".split())


@dataclass
class Entry:
    name: str                       # path in the zip, under TOP/
    src: Path | None = None         # a file copied as it is
    data: bytes | None = None       # or generated content
    executable: bool = False


def _skip(rel: Path) -> bool:
    parts = rel.parts
    if any(p in SKIP_DIRS for p in parts):
        return True
    if any(p.startswith(SAVE_NAMES) for p in parts):
        return True
    if any(rel.as_posix() == d or rel.as_posix().startswith(d + "/") for d in NOT_SERVED):
        return True
    return rel.name in SKIP_NAMES or rel.name.endswith(SKIP_SUFFIXES)


def app_files(root: Path = ROOT) -> list[Path]:
    """The app's files, relative to ``root``: all of nereid/ but caches and stray saves."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root / "nereid"):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            rel = (Path(dirpath) / f).relative_to(root)
            if not _skip(rel):
                out.append(rel)
    return out


def versions_text(pythons: tuple[str, ...]) -> str:
    ordered = sorted(pythons, key=lambda v: tuple(int(x) for x in v.split(".")))
    return ordered[0] if len(ordered) == 1 else f"{ordered[0]} to {ordered[-1]}"


def _minor(version: str) -> str:
    return ".".join(version.split(".")[:2])            # 3.14.10 -> 3.14


def _mm(version: str) -> str:
    return "".join(version.split(".")[:2])             # 3.14.10 -> 314


def fill(text: str, pythons: tuple[str, ...], bundled: str = BUNDLED) -> str:
    """The start files' placeholders: the Pythons covered (newest first), the same in words, the one to install,
    the one in the zip and the name of its settings file. Lines kept for later (``LATER``) are dropped."""
    newest_first = sorted(pythons, key=lambda v: tuple(int(x) for x in v.split(".")), reverse=True)
    for key, value in (("@PYTHONS_TEXT@", versions_text(pythons)), ("@PYTHON_BEST@", newest_first[0]),
                       ("@PYTHONS@", " ".join(newest_first)), ("@PYTHON_BUNDLED@", bundled),
                       ("@PYTHON_PTH@", f"python{_mm(bundled)}._pth")):
        text = text.replace(key, value)
    if "@PYTHON" in text:
        raise SystemExit("a start file has a placeholder this script does not fill")
    return "".join(ln for ln in text.splitlines(keepends=True) if not ln.startswith(LATER))


def start_files(pythons: tuple[str, ...], release: Path = RELEASE, bundled: str = BUNDLED) -> list[Entry]:
    out = []
    for src, (name, windows, executable) in START_FILES.items():
        text = fill((release / src).read_text(encoding="utf-8"), pythons, bundled)
        text = text.replace("\r\n", "\n")
        if windows:
            if not text.isascii():           # cmd.exe reads a .bat in the console's code page
                raise SystemExit(f"release/{src} must be plain ASCII")
            text = text.replace("\n", "\r\n")  # a .bat with bare LF line endings can miss its labels
        out.append(Entry(f"{TOP}/{name}", data=text.encode("utf-8"), executable=executable))
    return out


# ---------------------------------------------------------------------------
# the wheels
# ---------------------------------------------------------------------------
def _pip_download(dest: Path, target: str, version: str, reqs: list[str]) -> None:
    cmd = [sys.executable, "-m", "pip", "download", "--disable-pip-version-check", "--no-input", "-q",
           "--only-binary=:all:", "--implementation", "cp", "--python-version", version, "-d", str(dest), *reqs]
    for platform in TARGETS[target].platforms:
        cmd += ["--platform", platform]
    subprocess.run(cmd, check=True)


def _fits(tags, version: str, platforms: tuple[str, ...]) -> bool:
    """Whether a wheel with these tags installs on CPython ``version`` on one of ``platforms``."""
    cp = "cp" + version.replace(".", "")
    for t in tags:
        if t.platform != "any" and t.platform not in platforms:
            continue
        if t.abi == "none" and (t.interpreter.startswith("py3") or t.interpreter == cp):
            return True
        if t.interpreter == cp and t.abi == cp:
            return True
        if t.abi == "abi3" and t.interpreter.startswith("cp3") and int(t.interpreter[3:]) <= int(cp[3:]):
            return True
    return False


def _env(target: str, version: str) -> dict:
    """How ``target`` with CPython ``version`` (3.14, or a whole 3.14.10) answers a requirement's environment marker."""
    full = version if version.count(".") == 2 else f"{version}.0"
    return {"python_version": _minor(version), "python_full_version": full, "implementation_name": "cpython",
            "platform_python_implementation": "CPython", "implementation_version": full,
            "platform_release": "", "platform_version": "", "extra": "", **TARGETS[target].markers}


def _unmet(dists: list[tuple], env: dict) -> list[str]:
    """What these distributions, (name, version, Requires-Dist lines) each, need in ``env`` and are not."""
    pkg = _packaging()
    have: dict[str, list] = {}
    for name, ver, _requires in dists:
        have.setdefault(pkg.canonicalize_name(name), []).append(ver)
    missing = set()
    for _name, _ver, requires in dists:
        for line in requires:
            req = pkg.Requirement(line)
            if req.marker is not None and not req.marker.evaluate(env):
                continue
            name = pkg.canonicalize_name(req.name)
            if not any(req.specifier.contains(v, prereleases=True) for v in have.get(name, [])):
                missing.add(f"{req.name}{req.specifier}")
    return sorted(missing)


def _requires(metadata: bytes) -> tuple[str, str, list[str]]:
    """Name, Version and the Requires-Dist lines of a METADATA file."""
    meta = email.parser.Parser().parsestr(metadata.decode("utf-8"))
    return meta.get("Name", ""), meta.get("Version", ""), meta.get_all("Requires-Dist") or []


def missing_for(dest: Path, target: str, version: str) -> list[str]:
    """What the wheels in ``dest`` need on ``target`` with Python ``version`` and do not have.

    pip takes the target's wheels but answers environment markers as THIS machine would, so on Linux it never
    notices a dependency only Windows has (pytest needs colorama there). Here every wheel's Requires-Dist is
    read and its marker answered as the target would answer it."""
    pkg = _packaging()
    dists = []
    for w in sorted(dest.glob("*.whl")):
        name, ver, _build, tags = pkg.parse_wheel_filename(w.name)
        if not _fits(tags, version, TARGETS[target].platforms):
            continue
        with zipfile.ZipFile(w) as z:
            meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA") and n.count("/") == 1)
            dists.append((name, ver, _requires(z.read(meta))[2]))
    return _unmet(dists, _env(target, version))


def _packaging():
    """packaging (pytest brings it; pip carries its own copy too)."""
    try:
        from packaging.requirements import Requirement
        from packaging.tags import parse_tag
        from packaging.utils import canonicalize_name, parse_wheel_filename
        from packaging.version import Version
    except ImportError:                     # pragma: no cover
        from pip._vendor.packaging.requirements import Requirement
        from pip._vendor.packaging.tags import parse_tag
        from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
        from pip._vendor.packaging.version import Version
    return argparse.Namespace(Requirement=Requirement, canonicalize_name=canonicalize_name,
                              parse_wheel_filename=parse_wheel_filename, parse_tag=parse_tag, Version=Version)


def pins(requirements: Path, target: str, version: str) -> dict:
    """requirements.txt as exactly the packages for ``target`` with CPython ``version``: name -> Version.

    The download is frozen: every line must pin one package with ``==``, the packages those bring with them
    included, so pip is left nothing to choose on the day of the build (it is always run with --no-deps). A
    line with a marker (``; sys_platform == "win32"``) counts when the TARGET answers yes; pip, run here,
    would answer for this machine."""
    pkg, env, out = _packaging(), _env(target, version), {}
    for n, raw in enumerate(requirements.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            req = pkg.Requirement(line)
            (spec,) = req.specifier
            exact = spec.operator == "==" and "*" not in spec.version and not req.extras and not req.url
        except ValueError:                             # not a requirement at all, or not exactly one version
            exact = False
        if not exact:
            raise SystemExit(f"{requirements.name}, line {n}: every line must pin one package (name==1.2.3), "
                             f"and this one does not: {raw.strip()}")
        if req.marker is None or req.marker.evaluate(env):
            out[pkg.canonicalize_name(req.name)] = pkg.Version(spec.version)
    if not out:
        raise SystemExit(f"{requirements.name} names no package")
    return out


def _all_pinned(missing: list[str], requirements: Path, target: str, version: str) -> None:
    if missing:
        raise SystemExit(f"{requirements.name} does not pin everything its packages need on {target} with Python "
                         f"{version}: {', '.join(missing)}.\nAdd each to {requirements.name} with its version "
                         f"(name==1.2.3): the download holds exactly what that file names, and nothing is fetched "
                         f"that it does not.")


def download_wheels(dest: Path, target: str, pythons: tuple[str, ...], requirements: Path) -> None:
    """Exactly what requirements.txt pins, as wheels for ``target``, for each Python (pure ones once)."""
    for version in pythons:
        print(f"  wheels for Python {version} ({target})", flush=True)
        wanted = pins(requirements, target, version)
        _pip_download(dest, target, version, ["--no-deps", *(f"{name}=={v}" for name, v in wanted.items())])


def check_wheels(wheels: Path, target: str, pythons: tuple[str, ...], requirements: Path) -> None:
    """The wheels folder against requirements.txt, fetched just now or kept from an earlier build: for each
    Python a wheel of every pinned package, nothing a package needs left unpinned (``missing_for`` answers each
    package's own markers as the target would: pip, run elsewhere, does not), and no wheel the file does not name."""
    pkg = _packaging()
    found = [(w.name, *pkg.parse_wheel_filename(w.name)) for w in sorted(wheels.glob("*.whl"))]
    named = set()
    for version in pythons:
        wanted = pins(requirements, target, version)
        named |= set(wanted.items())
        have = {(name, ver) for _file, name, ver, _build, tags in found if _fits(tags, version, TARGETS[target].platforms)}
        lacking = sorted(f"{name}=={v}" for name, v in wanted.items() if (name, v) not in have)
        if lacking:
            raise SystemExit(f"{wheels} has no wheel for Python {version} ({target}) of: {', '.join(lacking)}")
        _all_pinned(missing_for(wheels, target, version), requirements, target, version)
    stray = sorted(file for file, name, ver, _build, _tags in found if (name, ver) not in named)
    if stray:
        raise SystemExit(f"{wheels} holds wheels {requirements.name} does not name: {', '.join(stray)}.\n"
                         f"Empty the folder and run again, so that the download carries only what the file pins.")


def cross_check(wheels: Path, target: str, pythons: tuple[str, ...], requirements: Path) -> None:
    """If uv is installed, have it resolve requirements.txt from the wheels alone, for the target and each
    Python, as the start files will install it (uv answers markers for the target itself)."""
    uv = shutil.which("uv")
    if not uv:
        print("  (uv is not installed: the cross-check of the wheels was skipped)")
        return
    for version in pythons:
        cmd = [uv, "pip", "compile", "-q", "--no-header", "--no-index", "--find-links", str(wheels), "--only-binary", ":all:",
               "--python-platform", TARGETS[target].uv_platform, "--python-version", version,
               "--output-file", os.devnull, str(requirements)]
        if subprocess.run(cmd).returncode != 0:
            raise SystemExit(f"the wheels do not install requirements.txt on Python {version} ({target})")
    print(f"  uv: requirements.txt resolves from the wheels alone, for {target} and Python {', '.join(pythons)}")


# ---------------------------------------------------------------------------
# the Python in the zip (Windows): fetched, checked, unpacked, given its packages; never run here
# ---------------------------------------------------------------------------
class _SameHost(urllib.request.HTTPRedirectHandler):
    """python.org or nothing: a redirect to another host, or off https, is refused."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        to = urllib.parse.urlsplit(newurl)
        if to.scheme != "https" or to.hostname != PYTHON_HOST:
            raise urllib.error.HTTPError(req.full_url, code, f"redirected away from {PYTHON_HOST}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str):
    return urllib.request.build_opener(_SameHost()).open(url, timeout=60)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_python(folder: Path, version: str = BUNDLED, sha256: str = BUNDLED_SHA256, opener=_open) -> Path:
    """python.org's embeddable package for Windows x64 in ``folder``: the file already there, else fetched.
    Either way it must have the SHA-256 written in this script, or the build stops and the file is not used."""
    name = f"python-{version}-embed-amd64.zip"
    path, url = folder / name, PYTHON_URL.format(v=version)
    if path.is_file():
        found = _sha256(path)
        if found != sha256:
            raise SystemExit(f"{path} is not the file this script expects, so nothing was built.\n"
                             f"  SHA-256 expected: {sha256}\n  SHA-256 found:    {found}\n"
                             f"Delete it and run again to fetch {url} afresh.")
        return path
    print(f"Fetching Python {version} for Windows from {PYTHON_HOST} (the embeddable package)", flush=True)
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (name + ".part")
    digest, size = hashlib.sha256(), 0
    try:
        with opener(url) as r, open(part, "wb") as f:
            while chunk := r.read(1 << 16):
                size += len(chunk)
                if size > PYTHON_MAX:
                    raise ValueError(f"it is larger than {PYTHON_MAX // (1024 * 1024)} MB, so it is not that file")
                digest.update(chunk)
                f.write(chunk)
    except Exception as e:  # noqa: BLE001  (no network, a refusal, a cut connection: all the same to the build)
        part.unlink(missing_ok=True)
        raise SystemExit(f"Could not fetch {url}\n  {type(e).__name__}: {e}\n"
                         f"The Windows download carries its own Python, so it cannot be built without that file. "
                         f"Check the connection to {PYTHON_HOST} and run again, or put the file in a folder and "
                         f"pass --python FOLDER (it is checked the same way).") from None
    if digest.hexdigest() != sha256:
        part.unlink(missing_ok=True)
        raise SystemExit(f"What {url} sent is not the file this script expects, so it was thrown away and "
                         f"nothing was built.\n  SHA-256 expected: {sha256}\n  SHA-256 found:    {digest.hexdigest()}\n"
                         f"If python.org has replaced the file, set BUNDLED_SHA256 in scripts/build_release.py to "
                         f"the checksum on the release's page there, never to the one found here.")
    os.replace(part, path)
    return path


def embed_files(version: str = BUNDLED) -> list[str]:
    return [n.format(mm=_mm(version)) for n in EMBED_FILES]


def pth_text(version: str = BUNDLED) -> str:
    """python/python3xx._pth: where the Python in the zip looks for modules, and nowhere else.

    With this file beside python3xx.dll, CPython takes its whole sys.path from it (each line relative to the
    file's folder) and runs isolated: PYTHONPATH, PYTHONHOME, every other PYTHON* variable, the registry and
    the user's site-packages are ignored, and the script's own folder is not added. ``import site`` is left
    out, so no .pth file is read either; nothing installed needs one (``check_bundle`` refuses one).
    ``..`` is the folder of launch.py and nereid/ (launch.py also adds it itself)."""
    return "\r\n".join([
        "# Where this Python looks for modules: one folder a line, each relative to the folder of this file.",
        "# Written by scripts/build_release.py. While this file is here, Python ignores PYTHONPATH, PYTHONHOME,",
        "# the registry and any Python installed on the PC.",
        f"python{_mm(version)}.zip", ".", SITE, "..", ""])


def unpack_python(archive: Path, dest: Path, version: str = BUNDLED) -> None:
    """The embeddable package unpacked into ``dest`` (new, or empty), with our ._pth in place of its own.
    Nothing in it is run. A path that would leave ``dest``, or a link, stops the build."""
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f"{dest} is not empty: the Python is only ever unpacked into a new folder")
    dest.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            if len(infos) > 5000 or sum(i.file_size for i in infos) > PYTHON_MAX_UNPACKED:
                raise SystemExit(f"{archive.name} unpacks to far more than a Python: not unpacked")
            for i in infos:
                parts = i.filename.split("/")
                if ("\\" in i.filename or ":" in i.filename or any(p in ("", ".", "..") for p in parts)
                        or stat.S_ISLNK(i.external_attr >> 16)):
                    raise SystemExit(f"{archive.name} holds a path this script will not unpack: {i.filename!r}")
                out = dest.joinpath(*parts)
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, open(out, "wb") as f:
                    shutil.copyfileobj(src, f)
                try:                                        # the file's own date, as python.org packed it
                    when = time.mktime((*i.date_time, 0, 0, -1))
                    os.utime(out, (when, when))
                except (ValueError, OverflowError):
                    pass
    except (zipfile.BadZipFile, OSError) as e:
        raise SystemExit(f"{archive.name} could not be unpacked: {e}") from None
    missing = [n for n in embed_files(version) if not (dest / n).is_file()]
    if missing:
        raise SystemExit(f"{archive.name} is not the embeddable package of Python {version}: no {', '.join(missing)}")
    (dest / f"python{_mm(version)}._pth").write_bytes(pth_text(version).encode("ascii"))


@dataclass
class Dist:
    folder: str                     # fastapi-0.136.3.dist-info
    name: str
    version: str
    requires: list[str]             # Requires-Dist lines
    tags: frozenset                 # the Tag lines of its WHEEL file


def installed(site: Path) -> list[Dist]:
    """What is installed in ``site``: one entry per .dist-info folder, read from its METADATA and WHEEL."""
    pkg, out = _packaging(), []
    for info in sorted(site.glob("*.dist-info")):
        name, version, requires = _requires((info / "METADATA").read_bytes())
        wheel = email.parser.Parser().parsestr((info / "WHEEL").read_text(encoding="utf-8"))
        tags = frozenset(t for line in wheel.get_all("Tag") or [] for t in pkg.parse_tag(line))
        out.append(Dist(info.name, name, version, requires, tags))
    return out


def missing_in(site: Path, target: str, version: str) -> list[str]:
    """``missing_for``, of what is installed in ``site``."""
    return _unmet([(d.name, d.version, d.requires) for d in installed(site)], _env(target, version))


def _pip_install(site: Path, wheels: Path, target: str, version: str, reqs: list[str]) -> None:
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "-q",
           "--root-user-action=ignore", "--no-index", "--find-links", str(wheels), "--only-binary=:all:", "--no-deps",
           "--implementation", "cp", "--python-version", version, "--no-compile", "--target", str(site)]
    for platform in TARGETS[target].platforms:
        cmd += ["--platform", platform]
    subprocess.run(cmd + reqs, check=True)


def install_packages(site: Path, wheels: Path, target: str, version: str, requirements: Path) -> None:
    """Exactly what requirements.txt pins, installed into ``site`` for the target's CPython ``version``, from
    the wheels alone (no index): what Start Nereid.bat would do on the PC, done here, so the PC needs no pip
    and no venv. A wheel is only unpacked; --no-compile, because the .pyc files of this machine's Python would
    be no use. Afterwards the folder must hold those packages and no others, each with all it needs."""
    print(f"  installing requirements.txt for Python {version} ({target}) into python/{SITE}", flush=True)
    wanted = pins(requirements, target, version)
    _pip_install(site, wheels, target, version, [f"{name}=={v}" for name, v in wanted.items()])
    pkg = _packaging()
    got = {pkg.canonicalize_name(d.name): pkg.Version(d.version) for d in installed(site)}
    if got != wanted:
        odd = sorted(f"{n}=={v}" for n, v in (set(got.items()) ^ set(wanted.items())))
        raise SystemExit(f"python/{SITE} does not hold exactly what {requirements.name} pins: {', '.join(odd)}")
    _all_pinned(missing_in(site, target, version), requirements, target, version)
    for scripts in ("bin", "Scripts"):             # launchers pip wrote for the Python of this machine
        shutil.rmtree(site / scripts, ignore_errors=True)


def pe_imports(data: bytes) -> tuple[int, list[str]]:
    """Of a Windows program file (.exe, .dll, .pyd): the machine it is for and the DLLs it asks for when it
    is loaded (delay-loaded ones too). Read from the file's headers; nothing is run. ValueError if it is not one."""
    try:
        if data[:2] != b"MZ":
            raise ValueError("not a Windows program file")
        off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[off:off + 4] != b"PE\0\0":
            raise ValueError("not a Windows program file")
        machine, n_sections = struct.unpack_from("<HH", data, off + 4)
        opt_size = struct.unpack_from("<H", data, off + 20)[0]
        opt = off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        dirs = opt + {0x20B: 112, 0x10B: 96}[magic]            # PE32+ (64-bit), PE32
        sections = [struct.unpack_from("<IIII", data, opt + opt_size + 40 * i + 8) for i in range(n_sections)]

        def at(rva: int) -> int:                                # a virtual address -> its place in the file
            for vsize, vaddr, rawsize, raw in sections:
                if vaddr <= rva < vaddr + max(vsize, rawsize):
                    return raw + rva - vaddr
            raise ValueError("an address outside the file")

        def names(directory: int, size: int, name_at: int) -> list[str]:
            rva = struct.unpack_from("<I", data, dirs + 8 * directory)[0]
            out, pos = [], at(rva) if rva else 0
            while rva:
                name_rva = struct.unpack_from("<I", data, pos + name_at)[0]
                if not name_rva:
                    break
                start = at(name_rva)
                out.append(data[start:data.index(b"\0", start)].decode("ascii"))
                pos += size
            return out

        return machine, names(1, 20, 12) + names(13, 32, 4)     # the import table, the delay-load table
    except (struct.error, KeyError, UnicodeDecodeError) as e:
        raise ValueError(f"its headers cannot be read: {e}") from None


def _imports(tree: ast.AST) -> set[str]:
    """The top-level modules a file imports and cannot do without: an import inside a ``try`` that catches
    ImportError is left out (the code says what it does instead)."""
    found: set[str] = set()

    def walk(node: ast.AST, optional: bool) -> None:
        if isinstance(node, ast.Try):
            caught = any(h.type is None or any(isinstance(n, ast.Name) and n.id in ("ImportError", "ModuleNotFoundError", "Exception")
                                               for n in ast.walk(h.type)) for h in node.handlers)
            for child in node.body:
                walk(child, optional or caught)
            for child in [*node.handlers, *node.orelse, *node.finalbody]:
                walk(child, optional)
            return
        if isinstance(node, ast.Import) and not optional:
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not optional and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
        for child in ast.iter_child_nodes(node):
            walk(child, optional)

    walk(tree, False)
    return found


def imports_of(sources: dict[str, str]) -> dict[str, str]:
    """Every top-level module these Python files import -> the first file that does."""
    out: dict[str, str] = {}
    for name in sorted(sources):
        for mod in sorted(_imports(ast.parse(sources[name], filename=name))):
            out.setdefault(mod, name)
    return out


def app_sources(root: Path = ROOT) -> dict[str, str]:
    """The Python the PC runs, by its name in the zip: nereid/, launch.py and the old start command."""
    out = {rel.as_posix(): (root / rel).read_text(encoding="utf-8") for rel in app_files(root) if rel.suffix == ".py"}
    out["launch.py"] = (root / "release" / "launch.py").read_text(encoding="utf-8")
    out["sect_academy.py"] = (root / "sect_academy.py").read_text(encoding="utf-8")
    return out


def check_bundle(python: Path, target: str, sources: dict[str, str], version: str = BUNDLED) -> list[str]:
    """What is wrong with ``python`` (the zip's python/ folder) as the Python that runs ``sources`` on the
    target; an empty list when nothing is. All of it by reading, since nothing in the folder can be run here:

    - the embeddable package's own files are there, and the ._pth is the one ``pth_text`` writes;
    - every package in site-packages was built for this CPython on this platform (its WHEEL tags), and has
      everything it needs there, markers answered as the target answers them;
    - every compiled module is a ``.cp3xx-<platform>.pyd``, nothing is built for another system, every
      .pyd / .dll is 64-bit x86, and each DLL one asks for is in python/, beside it, or part of Windows;
    - no .pth file (they are not read: see ``pth_text``);
    - every module the sources import is in site-packages or in this Python's standard library."""
    minor, mm, platforms = _minor(version), _mm(version), TARGETS[target].platforms
    site, out = python / SITE, []
    out += [f"python/{n} is missing" for n in embed_files(version) if not (python / n).is_file()]
    pth = python / f"python{mm}._pth"
    if pth.is_file() and pth.read_bytes() != pth_text(version).encode("ascii"):
        out.append(f"python/{pth.name} is not the one this script writes")

    dists = installed(site) if site.is_dir() else []
    if not dists:
        out.append(f"python/{SITE} holds no packages")
    for d in dists:
        if not _fits(d.tags, minor, platforms):
            out.append(f"python/{SITE}/{d.folder} is not for CPython {minor} on {', '.join(platforms)}: "
                       f"{', '.join(sorted(map(str, d.tags)))}")
    out += [f"python/{SITE} lacks {m}, which a package in it needs on {target}"
            for m in _unmet([(d.name, d.version, d.requires) for d in dists], _env(target, version))]

    suffix = f".cp{mm}-{platforms[0]}.pyd"
    own = {p.name.lower() for p in python.iterdir() if p.is_file()}
    for p in sorted(q for q in python.rglob("*") if q.is_file()):
        rel, low = p.relative_to(python).as_posix(), p.name.lower()
        packaged = site in p.parents
        if packaged and low.endswith((".so", ".dylib")):
            out.append(f"python/{rel} is compiled for another system")
        if packaged and low.endswith(".pyd") and not p.name.endswith(suffix):
            out.append(f"python/{rel} is not a {suffix} module")
        if packaged and low.endswith(".pth"):
            out.append(f"python/{rel} would not be read (the ._pth does not import site)")
        if not low.endswith((".pyd", ".dll")) and not (low.endswith(".exe") and not packaged):
            continue
        try:
            machine, dlls = pe_imports(p.read_bytes())
        except ValueError as e:
            out.append(f"python/{rel}: {e}")
            continue
        if machine != AMD64:
            out.append(f"python/{rel} is not built for 64-bit Windows (x64)")
        beside = {q.name.lower() for q in p.parent.iterdir() if q.is_file()}
        for dll in dlls:
            d = dll.lower()
            if not (d in own or d in beside or d.startswith(("api-ms-win-", "ext-ms-"))
                    or d.removesuffix(".dll") in WINDOWS_DLLS):
                out.append(f"python/{rel} needs {dll}, which is not in python/ and is not a part of Windows this script knows")

    std: set[str] = set()
    try:
        with zipfile.ZipFile(python / f"python{mm}.zip") as z:
            std = set(z.namelist())
    except (OSError, zipfile.BadZipFile):
        out.append(f"python/python{mm}.zip (the standard library) cannot be read")
    local = {n.split("/")[0].removesuffix(".py") for n in sources}
    for mod, where in sorted(imports_of(sources).items()):
        if mod in local or mod in BUILT_IN:
            continue
        if (site / mod).is_dir() or (site / f"{mod}.py").is_file() or (site / f"{mod}{suffix}").is_file():
            continue
        if f"{mod}.pyc" in std or f"{mod}/__init__.pyc" in std or (python / f"{mod}.pyd").is_file():
            continue
        out.append(f"{where} imports {mod}, which the Python in the zip does not have")
    return out


def bundle_python(archive: Path, python: Path, wheels: Path, target: str, requirements: Path,
                  sources: dict[str, str], version: str = BUNDLED) -> None:
    """python/ made in ``python`` (a new folder): the embeddable package, its ._pth, the packages; then checked."""
    unpack_python(archive, python, version)
    install_packages(python / SITE, wheels, target, version, requirements)
    problems = check_bundle(python, target, sources, version)
    if problems:
        raise SystemExit("The Python for the zip is not fit to start Nereid, so nothing was built:\n  "
                         + "\n  ".join(problems))
    n = len(installed(python / SITE))
    print(f"  python/: Python {version} with {n} packages, checked by reading it (nothing in it was run)")


# ---------------------------------------------------------------------------
# the zip
# ---------------------------------------------------------------------------
def plan(wheels: Path, pythons: tuple[str, ...], root: Path = ROOT, python: Path | None = None) -> list[Entry]:
    """Everything that goes into the zip; ``python`` is the folder made by ``bundle_python``, if there is one."""
    entries = [Entry(f"{TOP}/{rel.as_posix()}", src=root / rel) for rel in app_files(root)]
    entries += [Entry(f"{TOP}/{name}", src=root / name) for name in ROOT_FILES]
    if python is not None:
        entries += [Entry(f"{TOP}/python/{p.relative_to(python).as_posix()}", src=p)
                    for p in sorted(python.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    found = sorted(wheels.glob("*.whl"))
    if not found:
        raise SystemExit(f"no wheels in {wheels}")
    entries += [Entry(f"{TOP}/wheels/{w.name}", src=w) for w in found]
    entries += start_files(pythons, root / "release")
    long = [e.name for e in entries if len(e.name) > MAX_NAME]
    if long:
        raise SystemExit(f"too long a path for Windows once unzipped (over {MAX_NAME} characters): {long[0]}")
    bad = windows_trouble([e.name for e in entries])
    if bad:
        raise SystemExit("File Explorer could not unzip these on Windows, so nothing was built:\n  " + "\n  ".join(bad))
    return entries


def windows_trouble(names: list[str]) -> list[str]:
    """The paths in ``names`` Windows cannot make: a name it reserves or forbids, or two paths that differ only
    in case (one file on Windows, so the second would overwrite the first)."""
    out, seen = [], {}
    for name in names:
        for part in name.split("/"):
            if (part.split(".")[0].rstrip(" ").lower() in WINDOWS_RESERVED or set(part) & WINDOWS_FORBIDDEN
                    or part.endswith((".", " "))):
                out.append(f"{name}: Windows does not allow the name {part!r}")
                break
        key = name.casefold()
        if key in seen:
            out.append(f"{name}: the same file on Windows as {seen[key]}")
        seen.setdefault(key, name)
    return out


def write_zip(entries: list[Entry], out: Path) -> None:
    """Written beside ``out`` and renamed into place, so a build cut short leaves no half zip."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    now = time.localtime()[:6]
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for e in entries:
            method = zipfile.ZIP_STORED if e.name.endswith(STORED) else zipfile.ZIP_DEFLATED
            if e.src is not None:
                z.write(e.src, e.name, compress_type=method)
                continue
            info = zipfile.ZipInfo(e.name, date_time=now)
            info.compress_type = method
            info.create_system = 3                             # Unix, so the file mode below is honoured
            info.external_attr = (0o100755 if e.executable else 0o100644) << 16
            z.writestr(info, e.data or b"")
    os.replace(part, out)


def sizes(out: Path) -> str:
    """What takes the space in the zip, by its top folders: "nereid 25.8 MB, python 17.0 MB, ..."."""
    parts: dict[str, int] = {}
    with zipfile.ZipFile(out) as z:
        for i in z.infolist():
            rel = i.filename.split("/", 1)[1]
            key = rel.split("/")[0] if "/" in rel else "start files"
            parts[key] = parts.get(key, 0) + i.compress_size
    return ", ".join(f"{k} {v / 1024 / 1024:.1f} MB" if v >= 100 * 1024 else f"{k} {v / 1024:.0f} kB"
                     for k, v in sorted(parts.items(), key=lambda kv: -kv[1]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Nereid download (a zip that starts with a double-click).")
    ap.add_argument("--target", choices=sorted(TARGETS), default="windows")
    ap.add_argument("--wheels", type=Path, help="a folder for the wheels: filled when empty, else used as it is "
                                                "(it must hold what requirements.txt pins, and nothing else)")
    ap.add_argument("--python", type=Path, help="a folder for python.org's download (Windows): fetched into it "
                                                "when not there; its checksum is checked every time")
    ap.add_argument("--pythons", default=",".join(PYTHONS), help="Python versions to fetch wheels for")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="the date in the zip's name")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args(argv)
    pythons = tuple(v.strip() for v in args.pythons.split(",") if v.strip())
    dt.date.fromisoformat(args.date)
    bundled = TARGETS[args.target].python
    if bundled and _minor(BUNDLED) not in pythons:
        raise SystemExit(f"the zip carries Python {BUNDLED}, so --pythons must include {_minor(BUNDLED)}")

    out = args.out / f"Nereid-{args.date}-{args.target}.zip"
    requirements = ROOT / "requirements.txt"
    tmp = Path(tempfile.mkdtemp(prefix="nereid-build-"))       # the Python being put together, and what was not kept
    wheels = args.wheels or tmp / "wheels"                     # kept: filled the first time, checked and used after
    python = None
    try:
        archive = fetch_python(args.python or tmp / "download") if bundled else None
        if not any(wheels.glob("*.whl")):
            wheels.mkdir(parents=True, exist_ok=True)
            print(f"Fetching wheels for {args.target}, Python {', '.join(pythons)}:", flush=True)
            download_wheels(wheels, args.target, pythons, requirements)
        check_wheels(wheels, args.target, pythons, requirements)
        cross_check(wheels, args.target, pythons, requirements)
        if archive is not None:
            python = tmp / "python"
            bundle_python(archive, python, wheels, args.target, requirements, app_sources())
        entries = plan(wheels, pythons, python=python)
        write_zip(entries, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    n_wheels = sum(1 for e in entries if e.name.startswith(f"{TOP}/wheels/"))
    own = f"; its own Python {BUNDLED}" if python is not None else ""
    print(f"{out}  {out.stat().st_size / 1024 / 1024:.1f} MB, {len(entries)} files ({n_wheels} wheels{own})")
    print(f"  {sizes(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
