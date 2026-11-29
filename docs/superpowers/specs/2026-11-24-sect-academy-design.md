# Study app — design

Status: built. This file began as the design of "Sect Academy", a study app
wrapped in a colony-sim game. The owner later scrapped the game and its theme
completely; what is left, and described here, is the study app. The game's
design is in git history (this file before the removal). Research behind the
choices is in `docs/research/` (the notes on games there are history too).

## Intent

A plain, quiet study tool an adult opens every day: languages and IT
certificates, in short sessions scheduled by spaced repetition.

## What the owner asked for, and how each is met

| Ask | How |
|---|---|
| Works completely offline | One local process; no CDN, font, API or LLM. CSP `default-src 'self'`. The browser smoke test blocks every non-local request and fails if one is attempted. |
| Remove everything not needed | The fleet dashboard, host agent, trading, LLM features, AI tutor and, later, the game are gone. The repo is one package, `sect_academy` (to be renamed with the app). |
| Finishing a cert course should mean passing the exam; make it harder than the test | Full objective coverage per domain, scenario questions written above exam difficulty, choose-N and ordering items, 85% pass mark, full-length mocks, a strict readiness checklist. |
| A test at the start to find your level, and adjust | Adaptive placement test per course; units tested out of are skipped and return as reviews. |

## Architecture

```
sect_academy/
  app.py     server (study API, reader API, static shell, optional token)
  packs.py   course loader/validator; packs/*.yaml (+ part files)
  fsrs.py    FSRS-6
  engine.py  sessions, grading, placement, tests, readiness, stats
  streak.py  the study streak, rest days, holiday mode
  state.py   one JSON file; sanitises what it loads
  static/    look.js, academy.js, art.js, reader.js, pictures.js, handwriting.js, academy.css, sw.js
```

## Study

- **Scheduling**: FSRS-6, default weights, 90% target recall. Review gaps are
  measured in the learner's calendar days. Due reviews first; new items rationed
  per course per day (8) and held back when the backlog is deep.
- **Formats harden with memory**: meet → recognise → recall → type → dictation
  (languages); definition↔term (concepts); `mcq`, `multi` (choose N,
  all-or-nothing), `order` (put steps in order) are always tests.
- **Server-side grading**. Wrong = Again; right with an accent or one-letter slip
  = Hard; right = Good. A wrong article is never forgiven; on words under four
  letters the accent is the word. The server records what a session issued and
  schedules only an issued item's first answer.
- **Placement**: per unit, three typed questions (languages) or two test
  questions (certs). Pass a unit (2 of 3; 2 of 2) and its unseen items become
  cards due over the next 2–13 days — proven ones as Easy, the rest as Good — so
  a lucky pass is caught by ordinary reviews. Languages stop after two failed
  units in a row; certs sample every unit (their units are not a ladder), capped
  at 60 questions. Placement never counts as study and can be retaken.
- **Tests**: certs draw `mcq`/`multi`/`order` items by largest-remainder
  apportionment of the official domain weights; quick (25–30 questions) or
  full-length (90; 100 for CC). Languages draw 20 typed items from what has been
  met. Timed; overtime fails; no feedback until the end. A wrong answer on a
  studied item sends it back to the queue; blanks and unseen items change nothing.
- **Readiness** (certs): all four of — every item met; memory ≥ 85%; last three
  tests ≥ 85%; a full-length mock passed.

### "Harder than the exam", concretely

The real Security+ pass mark is 750 on a 100–900 scale; Network+ 720; CC
700/1000. Here: 85% on scenario questions written to turn on near-neighbour
distinctions, with every domain's advanced part (about 600 extra items for
Security+, 600 for Network+, 350 for CC) authored against the blueprint topic
list and then independently re-solved by a second reviewer. No real exam items
are used. This raises the odds; it cannot guarantee a pass.

## Persistence and safety

Atomic, fsynced writes; a daily `.bak`; a damaged file is moved aside, never
overwritten. Loaded and imported state is coerced to known shapes, and unknown
keys are dropped: a save from the game days loads with its study data intact,
its game block discarded and its streak carried over. The UI escapes every
string and casts every number it prints.

## Visual design

One set of components in two palettes: "Clay" by day (sand, cream, terracotta)
and "Neptune" by night (deep blues, periwinkle), chosen by the system setting
or by the Look choice in Settings. Round clay surfaces with a solid lower
edge, thick buttons that sink when pressed, a ring per course, the week as
seven pebbles (moons by night), and in a session a flat page with the verdict
as a sheet at the bottom. System fonts only: a serif for headings and
numerals, a sans for the interface. Visible keyboard focus, right and wrong
never by colour alone, no motion under `prefers-reduced-motion`. The Home
picture (a still life by day, Neptune by night) and the sloth mark are drawn
inline; the only picture files are the picture lessons' paintings.

## Decisions made on the builder's call

- Security+ targets SY0-801 (launched 17 Nov 2026).
- No accounts; optional single token (`SECT_ACADEMY_TOKEN`).

## Left for later

- A human native-speaker pass on the language courses and a certified
  instructor's pass on the cert courses.
- Performance-based (simulation) exam items beyond ordering and choose-N.
- Reminders, and per-learner FSRS weight optimisation.
- The app's real name (then: rename the package and its settings).
