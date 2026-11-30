# Presence of this conftest at the repository root puts the root on sys.path, so
# ``nereid`` imports under a bare ``pytest``.
import os

import pytest

# The settings' names from before the rename (SECT_ACADEMY_*) are still read when the new ones are unset
# (nereid/env.py): drop any from this shell, so an old setup on this machine cannot reach the tests.
for _old in [k for k in os.environ if k.startswith("SECT_ACADEMY_")]:
    del os.environ[_old]

# The app always persists to a JSON file; keep the test suite off disk.
os.environ.setdefault("NEREID_FILE", ":memory:")


@pytest.fixture(autouse=True)
def _the_date_is_not_checked(request, monkeypatch):
    """The app holds scheduling back when the device's date reads wrong against the answers on record
    (nereid/clock.py). Most tests answer at a fixed date and then open pages at today's, so to them the date
    reads wrong sooner or later, whatever the day the suite is run: the check is on only for the tests about
    it (tests/test_year.py, which set the clock themselves)."""
    from nereid import clock
    monkeypatch.setattr(clock, "ENABLED", request.node.path.name == "test_year.py")
