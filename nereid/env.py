"""The app's settings from the environment, in one place.

Each is ``NEREID_<NAME>``. A setup from before the rename named it ``SECT_ACADEMY_<NAME>``: that name is still
read whenever the new one is unset, so an old service file, shell profile or compose file keeps working.

    FILE    where progress is saved (``:memory:`` keeps it off disk: tests)
    HOST    bind address
    PORT    port
    TOKEN   if set, every API call needs it
    HOSTS   extra hostnames to answer to (comma-separated)
"""
from __future__ import annotations

import os

NAMES = ("FILE", "HOST", "PORT", "TOKEN", "HOSTS")
PREFIX = "NEREID_"
OLD_PREFIX = "SECT_ACADEMY_"          # before the rename


def get(name: str, default: str = "") -> str:
    """``NEREID_<name>``, else the old ``SECT_ACADEMY_<name>``, else ``default``."""
    for prefix in (PREFIX, OLD_PREFIX):
        value = os.environ.get(prefix + name)
        if value is not None:
            return value
    return default
