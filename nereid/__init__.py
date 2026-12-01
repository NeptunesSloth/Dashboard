"""Nereid: an offline app for learning languages and IT certificates every day.

``packs`` (curated courses), ``fsrs`` (the scheduler), ``engine`` (sessions,
grading, placement, tests), ``streak`` (the study streak), ``state`` (one JSON
file) and ``app`` (the server). No network, no database, no LLM.

``engine.APP_NAME`` is the name shown to the learner. What is still read under the names from before the
rename, so that old saves, settings and browsers keep working: the ``SECT_ACADEMY_*`` env vars (``env``), the
``academy_state.json`` save file (``state``), the ``x-academy-token`` header and the ``/api/trial*`` routes
(``app``), the ``trials`` key of a save (``state.sanitize``) and the browser's ``sect.*`` / ``sa-*`` keys (``static/look.js``).
"""
