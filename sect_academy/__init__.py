"""Nereid: an offline app for learning languages and IT certificates every day.

``packs`` (curated courses), ``fsrs`` (the scheduler), ``engine`` (sessions,
grading, placement, tests), ``streak`` (the study streak), ``state`` (one JSON
file) and ``app`` (the server). No network, no database, no LLM.

The package is still called ``sect_academy`` (and its env vars ``SECT_ACADEMY_*``)
from the app's earlier life; they will be renamed to match it in one pass
(``engine.APP_NAME`` is the name shown to the learner).
"""
