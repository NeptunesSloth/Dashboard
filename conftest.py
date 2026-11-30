# Presence of this conftest at the repository root puts the root on sys.path, so
# ``nereid`` imports under a bare ``pytest``.
import os

# The settings' names from before the rename (SECT_ACADEMY_*) are still read when the new ones are unset
# (nereid/env.py): drop any from this shell, so an old setup on this machine cannot reach the tests.
for _old in [k for k in os.environ if k.startswith("SECT_ACADEMY_")]:
    del os.environ[_old]

# The app always persists to a JSON file; keep the test suite off disk.
os.environ.setdefault("NEREID_FILE", ":memory:")
