"""Build the download: ``dist/Nereid-<YYYY-MM-DD>-windows.zip``, unzipped on a Windows PC and started with a
double-click, with no internet needed after unzipping.

    python scripts/build_release.py                    # the Windows download
    python scripts/build_release.py --target linux     # the same with Linux wheels (to try the mechanism here)
    python scripts/build_release.py --wheels DIR       # keep the wheels in DIR: fetched once, reused after

The zip holds one folder, ``Nereid/``:

    nereid/              the app: everything it serves and reads (courses, dictionaries, strokes, shelf, static),
                         with every licence and credit file in it; no caches
    sect_academy.py      the start command from before the rename
    requirements.txt, README.md
    wheels/              every package in requirements.txt and its dependencies, as wheels for the target, for
                         each Python in PYTHONS, plus the pure-Python ones: installing needs no internet
    Start Nereid.bat     Windows: finds Python, makes .venv from wheels/ on the first start, starts the app
    start.sh             macOS / Linux: the same (from PyPI, once, when wheels/ does not fit the machine)
    launch.py            what both run: carries an older save over, starts the app, opens the browser
    HOW TO START.txt

The start files' sources are in ``release/``; ``@PYTHONS@`` and its kin are filled in here, and the Windows
files get Windows line endings. Nothing from tests/, scripts/, docs/ or .git goes in, and no save file ever.

The wheels: pip download per Python, then the dependencies only the target's platform asks for, which pip
misses when it runs elsewhere (``missing_for``: colorama on Windows); if uv is installed, it then checks that
the wheels alone resolve requirements.txt for the target and each Python. tests/test_release.py holds this.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.parser
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT / "release"
TOP = "Nereid"                                     # the one folder in the zip

# The Pythons the wheels are fetched for. 3.14 is what python.org has offered since October 2025;
# a Python outside these still works, but fetches its packages from the internet once.
PYTHONS = ("3.11", "3.12", "3.13", "3.14")


@dataclass(frozen=True)
class Target:
    platforms: tuple[str, ...]      # pip download --platform
    markers: dict                   # how the target answers environment markers (sys_platform == "win32", ...)
    uv_platform: str                # uv's name for it, for the cross-check


TARGETS = {
    "windows": Target(("win_amd64",), {"sys_platform": "win32", "platform_system": "Windows", "os_name": "nt",
                                       "platform_machine": "AMD64"}, "x86_64-pc-windows-msvc"),
    "linux": Target(("manylinux2014_x86_64",), {"sys_platform": "linux", "platform_system": "Linux",
                                                "os_name": "posix", "platform_machine": "x86_64"},
                    "x86_64-manylinux2014"),
}

ROOT_FILES = ("sect_academy.py", "requirements.txt", "README.md")
# release/<source> -> (name in the zip, Windows line endings, executable)
START_FILES = {
    "Start Nereid.bat": ("Start Nereid.bat", True, False),
    "HOW TO START.txt": ("HOW TO START.txt", True, False),
    "start.sh": ("start.sh", False, True),
    "launch.py": ("launch.py", False, False),
}

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "node_modules"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".tmp", ".swp", "~", ".orig", ".rej")
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SAVE_NAMES = ("nereid_state.json", "academy_state.json")   # progress, with its .bak, .books, .corrupt-*
NOT_SERVED = ("nereid/static/art/next",)                    # repaints waiting for their pins (CLAUDE.md)
STORED = (".whl", ".gz", ".webp", ".png", ".jpg", ".zip")   # already compressed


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


def fill(text: str, pythons: tuple[str, ...]) -> str:
    """The start files' placeholders: the Pythons covered (newest first), the same in words, the one to install."""
    newest_first = sorted(pythons, key=lambda v: tuple(int(x) for x in v.split(".")), reverse=True)
    for key, value in (("@PYTHONS_TEXT@", versions_text(pythons)), ("@PYTHON_BEST@", newest_first[0]),
                       ("@PYTHONS@", " ".join(newest_first))):
        text = text.replace(key, value)
    if "@PYTHON" in text:
        raise SystemExit("a start file has a placeholder this script does not fill")
    return text


def start_files(pythons: tuple[str, ...], release: Path = RELEASE) -> list[Entry]:
    out = []
    for src, (name, windows, executable) in START_FILES.items():
        text = fill((release / src).read_text(encoding="utf-8"), pythons)
        text = text.replace("\r\n", "\n")
        if windows:
            if not text.isascii():           # cmd.exe reads a .bat in the console's code page
                raise SystemExit(f"release/{src} must be plain ASCII")
            text = text.replace("\n", "\r\n")  # a .bat with bare LF line endings can miss its labels
        out.append(Entry(f"{TOP}/{name}", data=text.encode("utf-8"), executable=executable))
    return out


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


def missing_for(dest: Path, target: str, version: str) -> list[str]:
    """What the wheels in ``dest`` need on ``target`` with Python ``version`` and do not have.

    pip download takes the target's wheels but answers environment markers as THIS machine would, so a
    dependency only Windows has (click and pytest need colorama there) is never fetched on Linux. Here every
    wheel's Requires-Dist is read and its marker answered as the target would answer it."""
    pkg = _packaging()
    env = {"python_version": version, "python_full_version": f"{version}.0", "implementation_name": "cpython",
           "platform_python_implementation": "CPython", "implementation_version": f"{version}.0",
           "platform_release": "", "platform_version": "", "extra": "", **TARGETS[target].markers}
    have: dict[str, list] = {}
    wheels = []
    for w in sorted(dest.glob("*.whl")):
        name, ver, _build, tags = pkg.parse_wheel_filename(w.name)
        if _fits(tags, version, TARGETS[target].platforms):
            have.setdefault(name, []).append(ver)
            wheels.append(w)
    missing = set()
    for w in wheels:
        with zipfile.ZipFile(w) as z:
            meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA") and n.count("/") == 1)
            requires = email.parser.Parser().parsestr(z.read(meta).decode("utf-8")).get_all("Requires-Dist") or []
        for line in requires:
            req = pkg.Requirement(line)
            if req.marker is not None and not req.marker.evaluate(env):
                continue
            name = pkg.canonicalize_name(req.name)
            if not any(req.specifier.contains(v, prereleases=True) for v in have.get(name, [])):
                missing.add(f"{req.name}{req.specifier}")
    return sorted(missing)


def _packaging():
    """packaging (pytest brings it; pip carries its own copy too)."""
    try:
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name, parse_wheel_filename
    except ImportError:                     # pragma: no cover
        from pip._vendor.packaging.requirements import Requirement
        from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
    return argparse.Namespace(Requirement=Requirement, canonicalize_name=canonicalize_name,
                              parse_wheel_filename=parse_wheel_filename)


def download_wheels(dest: Path, target: str, pythons: tuple[str, ...], requirements: Path) -> None:
    """Every requirement and dependency as a wheel for ``target``, for each Python (pure ones once),
    including the dependencies only the target's platform asks for (``missing_for``)."""
    for version in pythons:
        print(f"  wheels for Python {version} ({target})", flush=True)
        _pip_download(dest, target, version, ["-r", str(requirements)])
        for _ in range(5):
            missing = missing_for(dest, target, version)
            if not missing:
                break
            print(f"    and for {target} only: {', '.join(missing)}", flush=True)
            _pip_download(dest, target, version, missing)
        else:
            raise SystemExit(f"the wheels for Python {version} still lack: {', '.join(missing)}")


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


def plan(wheels: Path, pythons: tuple[str, ...], root: Path = ROOT) -> list[Entry]:
    """Everything that goes into the zip."""
    entries = [Entry(f"{TOP}/{rel.as_posix()}", src=root / rel) for rel in app_files(root)]
    entries += [Entry(f"{TOP}/{name}", src=root / name) for name in ROOT_FILES]
    found = sorted(wheels.glob("*.whl"))
    if not found:
        raise SystemExit(f"no wheels in {wheels}")
    entries += [Entry(f"{TOP}/wheels/{w.name}", src=w) for w in found]
    entries += start_files(pythons, root / "release")
    return entries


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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the Nereid download (a zip that starts with a double-click).")
    ap.add_argument("--target", choices=sorted(TARGETS), default="windows")
    ap.add_argument("--wheels", type=Path, help="a folder for the wheels: filled when empty, else used as it is")
    ap.add_argument("--pythons", default=",".join(PYTHONS), help="Python versions to fetch wheels for")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="the date in the zip's name")
    ap.add_argument("--out", type=Path, default=ROOT / "dist")
    args = ap.parse_args(argv)
    pythons = tuple(v.strip() for v in args.pythons.split(",") if v.strip())
    dt.date.fromisoformat(args.date)

    out = args.out / f"Nereid-{args.date}-{args.target}.zip"
    tmp = None
    if args.wheels:                                # kept: filled the first time, used as it is after that
        wheels = args.wheels
    else:
        tmp = wheels = Path(tempfile.mkdtemp(prefix="nereid-wheels-"))
    try:
        if not any(wheels.glob("*.whl")):
            wheels.mkdir(parents=True, exist_ok=True)
            print(f"Fetching wheels for {args.target}, Python {', '.join(pythons)}:", flush=True)
            download_wheels(wheels, args.target, pythons, ROOT / "requirements.txt")
        cross_check(wheels, args.target, pythons, ROOT / "requirements.txt")
        entries = plan(wheels, pythons)
        write_zip(entries, out)
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    n_wheels = sum(1 for e in entries if e.name.startswith(f"{TOP}/wheels/"))
    size = out.stat().st_size
    print(f"{out}  {size / 1024 / 1024:.1f} MB, {len(entries)} files ({n_wheels} wheels)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
