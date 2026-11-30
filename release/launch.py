"""Start Nereid from its downloaded folder.

"Start Nereid.bat" (Windows) runs this with the Python the download carries (``python/python.exe``, its
packages beside it), or, when that one is missing or will not start, with the Python it set up in ``.venv``;
start.sh (macOS, Linux) with the one in ``.venv``. It is the download's, not the app's: the app is
``nereid/``, and ``python -m nereid`` starts it as before. (The download's own Python does not put this
file's folder on its path by itself; the lines under the imports do, whichever Python runs it.)

    --carry-over   the start file chose where progress is kept (it set NEREID_FILE): the first time, a save
                   that an earlier copy kept in this folder is copied there
    --no-browser   do not open the browser

In order: if Nereid already answers on its port, open it and stop; carry an older save over (never over a
save that exists, never changing the older one: the app's own copy, ``state._carry_over``); start the app;
open the browser once it answers, and say in one line that it is running.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from nereid import env, state  # the app, beside this file

# Where an earlier copy kept progress when started in this folder: the app's default, ./nereid_state.json
# (python -m nereid), or before the rename ./academy_state.json (python -m sect_academy). The new name first,
# as the app itself prefers it.
OLDER = (state.FILE_NAME, state.OLD_FILE_NAME)

# Never through a proxy: the app is on this machine, and nothing here may leave it.
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _same(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def carry_over(target: Path, here: Path = HERE) -> tuple[Path, Path] | None:
    """The first time only: copy a save kept in ``here`` by an earlier copy of Nereid (with its daily ``.bak``
    and its books) to ``target``. -> (the older save, the save to use), or None when there was nothing to do.

    Nothing is done when ``target`` exists, or when ``academy_state.json`` sits beside it (the app carries that
    one over itself when it starts). The older files are only read. The save to use is ``target``, or, if the
    copy failed, the older save itself, which the app then goes on using as it did before."""
    if target.exists():
        return None
    if target.name == state.FILE_NAME and target.with_name(state.OLD_FILE_NAME).is_file():
        return None
    for name in OLDER:
        old = here / name
        if not old.is_file() or _same(old, target):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        log = logging.getLogger("nereid")
        level = log.level
        log.setLevel(logging.ERROR)                # the plain line is printed by the caller
        try:
            used = Path(state._carry_over(old, target))
        finally:
            log.setLevel(level)
        return old, used
    return None


def answers(url: str, timeout: float = 2.0) -> bool:
    """Whether Nereid answers at ``url`` (its /healthz)."""
    try:
        with _LOCAL.open(url + "/healthz", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return isinstance(data, dict) and data.get("status") == "ok" and "courses" in data
    except Exception:  # noqa: BLE001
        return False


def port_free(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as s:
        if os.name != "nt":                        # as the server binds (on Windows this would allow sharing)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def _stops() -> str:
    if os.name == "nt":
        return "closing this window stops Nereid."
    return "Ctrl+C or closing this terminal stops Nereid."


def _open_when_ready(url: str, browser: bool, wait: float = 300.0) -> None:
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if answers(url):
            print(f"Nereid is running at {url} - keep this window open while you study; {_stops()}", flush=True)
            if browser:
                webbrowser.open(url)
            return
        time.sleep(0.3)
    print(f"Nereid is slow to start; open {url} in your browser in a moment.", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Start Nereid and open it in the browser.")
    ap.add_argument("--carry-over", action="store_true", help="copy an older save kept in this folder, the first time")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = ap.parse_args(argv)

    host = env.get("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(env.get("PORT", "8200"))
    shown = "127.0.0.1" if host in ("0.0.0.0", "::") else f"[{host}]" if ":" in host else host
    url = f"http://{shown}:{port}"

    if answers(url):
        print(f"Nereid is already running (in another window) at {url}; opening it in your browser.")
        if not args.no_browser:
            webbrowser.open(url)
            time.sleep(4)                          # long enough to read before this window closes
        return 0
    if not port_free(host, port):
        print(f"Another program is using port {port}, so Nereid cannot start. "
              f"Close that program, or set NEREID_PORT to another number.")
        return 1

    configured = env.get("FILE").strip()
    if args.carry_over and configured and configured != ":memory:":
        target = Path(configured)
        done = carry_over(target)
        if done and _same(done[1], target):
            print(f"Your progress from {done[0]} was copied to {target}; the original was left as it was.")
        elif done:
            os.environ["NEREID_FILE"] = str(done[1])
            print(f"Your progress in {done[0]} could not be copied to {target}; Nereid uses it where it is this time.")

    print(f"Starting Nereid. Your progress is kept in {state.path()}")
    threading.Thread(target=_open_when_ready, args=(url, not args.no_browser), daemon=True).start()
    from nereid.app import main as serve
    serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
