#!/bin/sh
# Start Nereid on macOS or Linux: in a terminal, in this folder, run   sh start.sh
# The first start makes a Python environment (.venv) in this folder and installs the packages: from the
# wheels folder when they fit this machine (a Linux download), else from the internet, once (it says so).
# Progress is kept outside this folder (below), so a newer copy unzipped over this one or beside it goes on
# with the same progress. (Kept in the repository as release/start.sh; scripts/build_release.py fills in the
# Python versions.)
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE" || exit 1
VENV="$HERE/.venv"
VPY="$VENV/bin/python"
STAMP="$VENV/nereid-requirements.txt"
COVERED="@PYTHONS@"            # the Python versions the wheels folder has packages for, newest first
COVERED_TEXT="@PYTHONS_TEXT@"
CARRY=""

say() { printf '%s\n' "$*"; }

if [ ! -f "$HERE/nereid/__main__.py" ] || [ ! -d "$HERE/wheels" ] || [ ! -f "$HERE/launch.py" ]; then
    say "Nereid has to be unzipped first: unzip the whole file, then run start.sh in the folder it makes."
    exit 1
fi

# Where progress is kept: NEREID_FILE (or the older SECT_ACADEMY_FILE) if you have set one, else here.
if [ -z "${NEREID_FILE:-}" ] && [ -z "${SECT_ACADEMY_FILE:-}" ]; then
    if [ "$(uname -s)" = "Darwin" ]; then
        DATA="$HOME/Library/Application Support/Nereid"
    else
        DATA="${XDG_DATA_HOME:-$HOME/.local/share}/Nereid"
    fi
    mkdir -p "$DATA" || exit 1
    NEREID_FILE="$DATA/nereid_state.json"
    export NEREID_FILE
    CARRY="--carry-over"
fi

# Python 3.11 or newer, one the wheels cover first.
find_python() {
    for cmd in $(for v in $COVERED; do printf 'python%s ' "$v"; done) python3 python; do
        if command -v "$cmd" >/dev/null 2>&1 &&
           "$cmd" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' </dev/null >/dev/null 2>&1; then
            printf '%s' "$cmd"
            return 0
        fi
    done
    return 1
}

install() {
    say "Installing the packages Nereid needs..."
    if "$VPY" -m pip install --disable-pip-version-check --no-input -q --no-index \
           --find-links "$HERE/wheels" -r "$HERE/requirements.txt" >"$VENV/nereid-install.log" 2>&1; then
        cp "$HERE/requirements.txt" "$STAMP"
        return 0
    fi
    say "The packages in this folder do not fit this machine (they are for another system, or for Python $COVERED_TEXT)."
    say "Downloading them instead (this once, it needs the internet)..."
    if "$VPY" -m pip install --disable-pip-version-check --no-input -q \
           --find-links "$HERE/wheels" -r "$HERE/requirements.txt"; then
        cp "$HERE/requirements.txt" "$STAMP"
        return 0
    fi
    say "Could not install the packages Nereid needs (the first try's details are in $VENV/nereid-install.log)."
    return 1
}

if [ -x "$VPY" ] && ! "$VPY" -c 'import sys' </dev/null >/dev/null 2>&1; then
    say "The Python this copy of Nereid was set up with is gone. Setting it up again..."
    rm -rf "$VENV"
fi

if [ ! -x "$VPY" ]; then
    PY=$(find_python) || {
        say "Nereid needs Python 3.11 or newer ($COVERED_TEXT work best)."
        say "Install it from https://www.python.org/downloads/ (or your system's packages), then run start.sh again."
        exit 1
    }
    say "Setting up Nereid for its first start. This takes a minute or two."
    if ! "$PY" -m venv "$VENV"; then
        rm -rf "$VENV"
        say "Could not make the Python environment in $VENV."
        say "On Debian or Ubuntu, install the venv module first: sudo apt install python3-venv"
        exit 1
    fi
    install || exit 1
elif ! cmp -s "$HERE/requirements.txt" "$STAMP"; then
    install || exit 1
fi

exec "$VPY" "$HERE/launch.py" $CARRY "$@"
