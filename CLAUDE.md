# CLAUDE.md

Orientation for AI assistants (and humans) working in this repo. Keep it short;
update it when the shape of the project changes.

## What this is

**Nereid** (one of Neptune's moons) — an offline, self-hosted study app: French and Spanish
A1 to C1 (C1 in three parts) plus conversation courses, Korean, Mandarin and Japanese A1 to C1
(B2 in two parts), each plus a conversation course, listen-first conversations, picture lessons, a reader with dictionaries, Security+,
Network+, ISC2 CC, A+ Core 1 and 2, CySA+, CCNA, CISSP. One FastAPI process, one JSON
state file, a vanilla-JS front end. No network, no database, no LLM.

History: the repo was first "MayBot Control Center" (a fleet dashboard), then
"Sect Academy", the same study app wrapped in a cultivation-world colony sim. The
owner scrapped the sim **and its theme** completely; both live on only in git
history. Do not bring back game mechanics, rewards for study, or themed wording.

**Old names still read, for old saves, settings and browsers** (`tests/test_old_names.py`; add nothing new under them):
`SECT_ACADEMY_*` when `NEREID_*` is unset, `python -m sect_academy`, `academy_state.json` (copied once to
`nereid_state.json`), `trials` in a save, the `x-academy-token` header, `/api/trial*`, `/trials`, and the browser's
`sect.*` / `sa-*` keys (copied once by `look.js`). The name the learner sees is `APP_NAME` in
`engine.py`, **the one place it is written**: the overview sends it (`app`), and
`app.py` puts it in the page title and the web manifest.

## Run / test

```bash
pip install -r requirements.txt -r requirements-dev.txt   # run + tests; requirements.txt alone runs the app (Python 3.11 to 3.14)
python -m nereid                    # http://127.0.0.1:8200

python -m nereid.packs              # validate every course file (CI gate)
python -m pytest -q                 # tests (CI gate)
ruff check .                        # lint (CI gate)
python -m nereid & python tests/smoke_browser.py   # browser smoke (CI gate)
python scripts/build_release.py     # the Windows download: dist/Nereid-<date>-windows.zip, with its own Python (python.org's embeddable package: BUNDLED + its SHA-256 in the script, fetched at build time, never run; built from requirements.txt alone, which pins every run-time package, the transitive ones too, and the build stops on one that is not pinned; test packages live in requirements-dev.txt; packages installed into python/site-packages; an installed Python + wheels/ is the fallback; start files and the offline checklist: release/; tests/test_release.py, which also holds CI's Python matrix to PYTHONS)
```

`node --check` on a `.mjs` COPY of `nereid/static/<file>.js` catches JS syntax errors (the page loads these as
modules; on the `.js` file itself Node tries it as a plain script and can pass what the browser refuses:
`tests/test_look.py` checks every one the right way). The
smoke test drives the real app with every non-local request blocked and fails
if anything tries to leave the app — that is how "fully offline" is enforced.

## Layout

```
nereid/
  app.py        the whole server: study API, reader API, static shell (page title and manifest carry APP_NAME)
  env.py        the settings, NEREID_* (else the old SECT_ACADEMY_*): FILE, HOST, PORT, TOKEN, HOSTS
  packs.py      load + validate packs/*.yaml (courses and their part files)
  packs/        the courses (see docs/ACADEMY_CONTENT.md)
  packs/pictures/  shared picture-lesson pictures: pin ids + positions, one file each
  fsrs.py       FSRS-6 scheduler, published default weights
  drills.py     generated drills (graded here, never scheduled): subnetting, ports, and the
                language drills (kinds conj-<lang>, num-<lang>; the learner picks tenses/kinds)
  drills_lang.py verb forms: es/fr read from the dict C lines (bad cells listed in _BAD),
                ja/ko conjugated here (JMdict class; Hangul jamo, irregular class per verb)
  drills_num.py numbers both ways, times, dates, prices, counters in all five languages
  hand.py       handwriting: stroke data lookup + the stroke matcher that grades
                `glyph_write` server-side; hangul.py composes Hangul strokes from jamo
  strokes/<lang>/  stroke data, each folder with a README naming source and licence
                (ja/: KanjiVG, CC BY-SA 3.0; zh/: Make Me a Hanzi, Arphic Public
                License, ARPHICPL.TXT kept unaltered beside it)
  engine.py     enrolment, sessions, server-side grading, placement, tests (mock exams); APP_NAME
  recall.py     unit recall from a blank page (state["recall"]: per unit the day and points ticked; the two switches)
  contrast.py   contrast sets: packs/contrast/<course>.yaml, their checks, the practice run (kind=contrast)
  aside.py      cards the learner has set aside (state["aside"]): setting aside, bringing back, the list and its
                plain-text copy, the sanitiser; what a session may ask is decided in engine.py (engine._aside)
  hands.py      the hands-on questions of the cert courses (table, lines, match, cli): validation, what the page
                is given, grading part by part, the short text of an answer; cli.py reads and grades commands
                (IOS keyword table per mode, interface names, the mode tracker; Linux / Windows exact forms)
  listening.py  the Listening add-on: what a word counts as per language (coverage, used by the validator,
                the checker and the run-time gate), the draw of questions, grading a conversation, the follow-ups
                (which words of a line are blanked, grading them), the routes' logic
  tables.py     tables written from memory (subnet charts, powers of two, a course's port table: drills.PORTS limited
                to what its items teach, TAUGHT) and CompTIA's acronym lists; practice only (state["tables"])
  acronyms/     CompTIA's acronym lists, one .tsv per exam AS PRINTED; corrections.yaml (misprints taught in their
                established form, each with its source) and index.yaml (titles; notes for prints kept); README there
  streak.py     the study streak: rest days in reserve, holiday mode (state["streak"])
  lang_practice.py language practice on Play and a unit's page (page: static/langpractice.js): a studied conversation
                put back into its language, and review by ear; state["putback"] is all it keeps
  mock.py       a finished test kept whole for its review (newest 20; older keep the summary), the forward-only
                mock (answers taken one by one: /api/test/step), flags and seconds per question
  pace.py       per course: new items a day (else settings.new_per_day), an exam date with its pace, the final
                week (state["pace"]); weak-domain practice (/study?kind=weak)
  clock.py      is the device's date believable? (state["clock"]: the newest and the last scheduled answer, the
                learner's "the date is right"); while it reads wrong nothing is scheduled against it
  state.py      one JSON file, always on; sanitises everything it loads (and drops the old game's keys);
                carries a save from before the rename (academy_state.json) over to nereid_state.json;
                the dated copies in <save file>.backups/
  reader.py     the Read section: routes lookups to lexicon/, your own entries and
                saved words (per language, in the state), the "My words" courses
                (served to packs via packs.set_personal), the book shelf
  lexicon/      per-language lookup modules + registry (__init__.py: the module
                contract; es.py: Spanish lookup, candidates, segmentation;
                fr.py: elisions, inversions; ko.py: jamo, particles, endings,
                irregulars, Revised Romanization; kaikki.py: the shared table
                and search for the kaikki.org-built dictionaries; zh.py, ja.py
                + ja_rules.py (deinflection, rōmaji), cjk.py (the lattice
                segmenter for unspaced text))
  shelf/        the starter shelf: public-domain stories (<lang>/<slug>.txt) and poems
                (<lang>/poems.yaml, with our own English lines), manifest.yaml with the
                evidence for each; read-only, ids shelf:<lang>:<slug> (see its README)
  dict/<lang>/  dictionary data, one folder per language, each with a README
                naming source and licence (es/, fr/, ko/: English Wiktionary via
                kaikki.org, CC BY-SA 4.0 — those files are under that licence, not ours)
  static/       index.html (title filled in by app.py), look.js (a plain script in <head>: puts the palette, day or
                night, on <html> before the first paint; first, once, it copies the browser keys of before the rename,
                sect.* and sa-*, to nereid.*), main.js (shell: setup, home, study, library,
                tests, progress and settings), reader.js (Read: shelf, pages, lookup card, dictionary, My words),
                pictures.js (picture lessons: pins, drag/tap exercises),
                hands.js (hands-on questions: the table, log, match and terminal, answered and marked),
                handwriting.js (writing pad, live stroke hints, demo, self-check),
                voices.js (speech: local voices only, and the learner's choice among them; every other file speaks through it),
                listening.js (a conversation heard before it is read: player, questions, transcript, the say-it step, follow-ups),
                help.js (the help page, /help: the learner's manual, drawn even with the program stopped),
                draw.js (everything drawn inline: the icons, the sloth mark, a course's ring, the week's
                pebbles / moons, the Home still life and the Neptune canvas), art/pic_*.webp (the picture
                lessons' paintings; plus home_day.webp / home_night.webp, the two painted Home pictures: delete
                one and its drawn stand-in is back), main.css (the whole look: the two palettes' tokens at the top), sw.js,
                vendor/pdfjs/ (Mozilla pdf.js 3.11.174, Apache-2.0, LICENSE there)
tests/          test_engine.py, test_learner.py, test_tracks.py, test_drills_lang.py, test_api.py, test_reader.py,
                test_reader_words.py, test_lexicon_fr_ko.py, test_handwriting.py, test_pictures.py, test_content_checks.py,
                test_kanji_lines.py, test_voices.py, test_shelf.py, test_listening.py, test_games.py, test_look.py,
                test_old_saves.py (a save from the game days loads, studies and saves clean; data/old_save_with_colony.json),
                test_streak.py (the streak from its facts: late = on time = the rules read day by day, holidays included),
                test_lexicon_zh_ja.py, lexicon_quality.py (zh/ja hit rate and word boundaries on the courses),
                test_hands.py, test_cli.py (hands-on questions; the IOS reader), test_old_names.py (every name from before
                the rename that is still read: settings, start command, save file, routes, header, browser keys),
                test_year.py (a year on one machine: the dated copies, a restore, a save that fails, a wrong clock,
                what stays bounded),
                test_audit_fixes.py (what an audit found the app telling a lone learner wrong: checkpoint names, the
                memory tick, placement's early stop, the backlog, the next review, "I don't know"),
                test_aside.py (cards set aside: never issued or counted, brought back as they were, the record, the routes),
                test_recall_contrast.py (recall from a blank page, bringing cards forward; contrast sets and their practice),
                test_lang_practice.py (put it back and review by ear: what is offered, grading, the record, the silence),
                smoke_browser.py
sect_academy.py the old start command (python -m sect_academy): says the new one on stderr, runs nereid
docs/           ACADEMY_CONTENT.md, the design spec, ART_PIPELINE.md (picture lessons, the two Home pictures), research
                (docs/research keeps notes on cultivation/colony games as history)
```

## Things to know before changing anything

- **Item ids are the keys of saved progress. Never rename an item id.** Ids are
  unique across all packs; a course can be split into part files (`part_of`).
- **Content is the product.** A wrong answer key teaches an error. New or edited
  items need the validator clean and a second, independent check.
- **Cert courses are meant to be harder than the exam**: scenario stems, 85%
  pass mark, `multi` (choose N) and `order` items, hands-on questions, a full-length mock.
  The learner calls these **Tests** (nav, `/tests`; `/trials` still opens the page). The readiness list
  (`engine.readiness`) is strict and each tick means what it says: the memory tick is recall averaged over every
  item of the course, an item not met yet counting as 0. A language course's checkpoint is named in full
  (`_checkpoint_name`: "Spanish A1", "Spanish Swearing & slang").
- **Study only.** There is no game: no rewards, currencies, levels or
  characters (the sloth is a mark beside the name: it has no moods, reacts to nothing and never speaks).
  Game feel comes only from how things answer input. Words the learner must never see again: sect, arts, cultivate,
  trials, Sect Master, qi, realm, disciple, elder (the smoke test checks the home
  page for them). Say course, test, study, streak.
- **Setup** (`renderSetup`): a fresh state has no courses, so the page shows one
  screen, "What do you want to study?" (language tiles in their own script,
  certificate chips), then Begin (`POST /api/setup` with the ids) and the
  placement offer. `overview.onboarded` is simply "enrolled in something"; with
  nothing enrolled the nav is hidden and every route shows setup.
- **Streak** (`streak.py`): a counted session marks every day its scheduled answers were given (the session
  record's `ats`: the first answer of each day; answered at 23:50 and closed at 00:02, it is the day before; the
  session and its time go on the first day's record), not the moment it is closed. **The streak is a function of
  facts**: `days` (the days marked, a credited day too; the last `WINDOW` (60) days), `away` (holidays ended:
  `[first day, day back]`) and the one going on (`holiday_on`, `holiday_at`), and `base` (the run as it stood before
  the window: `n`, `grace`, `best`, `last`, `missed`; a save from before the facts, or the game's `colony`, loads as
  this summary). Marking a day, on time or late, a holiday on or off, a credit only add a fact; `_walk` reads them in
  date order (2 rest days in reserve, one earned back every 7 days; the days missed are paid at the next study day,
  all of them or the run begins again; a holiday day is frozen) and `n` / `grace` / `best` / `last_day` in the dict
  are its result, so a day marked late gives what it gave in time. Messages compare the walk before and after
  ("given back" only when a spent rest day came back). A day with nothing scheduled counts by
  itself (`credit_rest_day`, from the overview). A session lost to a restart (sessions live in memory) still counts
  its day once it had `MIN_SESSION_ANSWERS` answers: the day record keeps `most` (the most one session answered) and
  Home marks such a day when no open session answered on it (`engine._count_lost_sessions`, `streak.count_day`); the
  page shows one panel for it, never a toast per Check (`gone` / `refused` in `runSession`). Holiday mode (`POST /api/holiday`)
  freezes it and studying ends it (only an answer given after it was turned on, `holiday_at`; it ends on the day the
  answer is counted, its session's close when that is later, so the days Home showed as holiday stay frozen); a last study day more than `AHEAD_MAX` (2) days after today was marked under a wrong date, and the streak goes on from today (`_restart`, also `clock.confirm`). `tests/test_streak.py` holds late = on time = a day-by-day reading of the rules. `streak.view` casts every number and gives the week as the page draws it
  (`week.marks`: seven booleans, Monday first; `week.today`).
- **Old saves must keep loading.** `state.sanitize` drops unknown keys, so a save
  with a `colony` block and `sect_*` settings loads with all study data; the one
  thing read from `colony` is the streak (`streak.sanitize(..., legacy=)`), and finished tests kept as
  `trials` load as `tests`. `tests/test_old_saves.py` holds this with a real exported save. A save file from
  before the rename (`academy_state.json`, with its `.bak` and books folder) is copied once to
  `nereid_state.json` when that is the file asked for and does not exist yet; the old files are never changed
  (`state._carry_over`; a path set by hand is used as it is).
- **Exercise forms climb on right answers** (`engine._rung`: the card's `ok` count, kept by `state.py`;
  older cards use reps less lapses): choose the meaning, choose the word, build, type. A miss repeats the
  step. A new conversation is read through first (an `intro` card with every line) and rehearsed at once.
  Cloze options are shown in one case (`_cloze_case`: capitals where the blank opens a sentence, also
  after ¿ ¡), graded case-blind. Placement and tests ask characters as `glyph_type` and a conversation
  as one typed line (`line:<n>`, `isTyped` in `main.js`). Mandarin asks say how a tone is typed; one
  syllable with no tone is wrong but flagged `no_tone` so the page can say so (tests: `test_learner.py`).
  A typed exercise and a conversation's line have a quiet "I don't know" (`#s-idk`): an empty answer, graded
  as any wrong one, the answer shown.
- **Grading and scheduling are server-side.** The server records what each
  session issued; only an issued item's first answer is scheduled (an answer that was scheduled
  carries `next_days`; one that was not does not), and never a card scheduled by another session since this one was
  built (two tabs: `elsewhere`, practice, said in the verdict).
- **A large backlog** (`engine.big_backlog`: more reviews due over everything studied than `BACKLOG_SESSIONS`
  sessions at the learner's size for each course studied, a language with its add-ons counting once, as after a long break): every session and the overview hold new items back but
  what "Learn more today" asked for (`_asked_halves`; the one place in `build_session` is its `deep` / `fit`), and
  Home says so in one sentence (`today.backlog`) without a word about the break. Once today is done Home says when
  the next review is (`today.next_days`), and a course learned to the end says so and offers nothing that is not there.
- **Undo the last answer** (`undo.py`, `static/undo.js`, `tests/test_undo.py`): the three session answer routes go
  through `undo.answered`, which copies (in memory only) the parts an answer can change: the cards answered, the day,
  the session's record and the top-level keys in `undo.WHOLE` (`mistakes`, `games`, `clock`; a new key `engine.answer`
  writes is one line there, and `test_an_answer_changes_nothing_undo_does_not_keep` fails until it is); `POST /api/undo`
  puts back what the answer changed when none of it has changed since.
  The last answer of the newest open session only, once per item a day (the re-answer is graded and scheduled
  normally), counted in the day as `undos` (shown only in the statistics); never tests, placement, games or listening.
  Not offered on an answer that changed nothing but the session's own record (a "once more", a second look, a practice
  or wrong-date answer that wrote nothing), so it never spends the card's undo of the day; a newer session opened
  since has its own refusal ("Another session was started after this one…").
- **Don't hand-tune FSRS constants.**
- **Help** (`static/help.js`, `/help`; the nav's last line on the rail, the Progress foot, setup, the "not running" page and
  the saving notice link to it): plain words for the learner. Every button or page name it quotes goes through `nm()` and every
  number through `N`; `tests/test_help.py` finds each name word for word in the app and compares each number with its
  constant, so renaming a button or changing a rule breaks the test until the help says it too. "/" does not leave it.
- **Escape every string** with `esc()` before `innerHTML`; `main.js` passes
  every number it prints through `num()`.
- **The look** (`main.css`; `tests/test_look.py` and the smoke test hold it): ONE set of components in
  TWO palettes, "Clay" by day and "Neptune" by night. `look.js` (in `<head>`, no inline script) sets
  `<html data-look="day|night">` before the first paint: the system setting by default, or the Look choice in
  Settings (Auto / Day / Night, `localStorage` `nereid.look`). `:root` holds the day tokens and
  `:root[data-look="night"]` the same tokens for night; restyle through them and the shared components, and
  keep both palettes' text at 4.5:1 or better. The components: round corners; surfaces pressed from clay (a
  highlight inside the top edge, a solid lower edge: `--hi`, `--edge`); thick buttons that sink when pressed;
  a ring per course (`draw.ring`); the week as seven pebbles, seven moons by night, today's open until studied
  (`draw.week`); in a session a flat page with no decoration and the verdict as a sheet at the bottom
  (`.foot:has(> .verdict)`: sticky, so nothing is covered that cannot be scrolled up; `tidy` in `main.js`
  scrolls the marked answers clear of it and sets the layout hints `data-cols` / `data-len`, and `settle` sets a
  short question down from the bar, `--air`, measured once so the sheet moves nothing). Type: system
  fonts only, the serif (`--display`) for headings and numerals, the sans for the interface. Right and wrong
  are never colour alone (a tick or cross, solid or dashed, words). A visible focus ring. Motion only under
  `prefers-reduced-motion: no-preference`. No emoji icons, no all-caps labels, no identical-card grids.
  The writing pad (`--pad*`: paper by day, a slate by night) and a picture lesson's chart (`--mat`: the mat that
  holds the painting and its margins; `--pin*`: slots, rings and lines) are on tokens like the rest.
  **Home**: today (the hero), the streak band, then the courses: those with work today as up to three cards
  of different size and colour, the rest as a ledger table. The Home picture differs by palette and stays on
  Home: by day a still life inside the hero, by night Neptune behind the page, painted ONCE into a canvas
  (`draw.neptune`: its SVG filters must never be left live in the page). Both are drawn stand-ins: a painted
  `home_day.webp` / `home_night.webp` takes a drawn one's place when the file is there (`homeArt` in
  `main.js`; edges faded in CSS, no mark written on a painted still life, the page's glow off behind a
  painted sky). **Library and Tests** are ledgers (`.rows`: a line each, a round button opens its details in
  place, `rowsOpen` keeps what is open across a redraw): with up to three courses the Library shows each as a
  card, with more a line each, and courses not being studied are always a tighter ledger.
- **Pictures**: the only picture files are the picture lessons' (`static/art/pic_<id>.webp`, painted; `app.py`
  serves exactly the `pic_*.webp` files that exist) and, optionally, the two Home paintings
  (`static/art/home_day.webp`, `home_night.webp`: exactly those names, served only while the file exists and
  listed as `home_art` in the overview, so dropping one in is the whole step; brief and prompts in
  docs/ART_PIPELINE.md). Everything else is drawn inline by `draw.js`. All ten lesson paintings are in the new
  look (repainted from the game days' pictures, rings set; docs/ART_PIPELINE.md). A later repaint arrives in
  `static/art/next/` (not served; empty now), and goes live in one commit with its pin positions, never over the
  live picture on its own (`scripts/pin_preview.py --next`, `scripts/art_frame_preview.py`).
- **Only known hostnames are answered** (`_allowed_hosts` in `app.py`); serving
  on a LAN name needs `NEREID_HOSTS`.
- **Chinese, Japanese, Korean**: `rom` (romanisation) on items and dialogue
  lines, `ex_rom` on example sentences, `glyph` items for the script. Typed
  answers in these scripts are graded by `_check_script` in engine.py (script
  or romanisation, spacing ignored, pinyin tone numbers accepted, no typo
  forgiveness). An alternative answer written in the script needs its own
  romanisation listed in `alt` too. Korean `rom` is Revised Romanization of the standard pronunciation,
  word by word, and must equal `lexicon.ko.romanise` (a content check). What the spelling cannot tell is in
  word lists in `lexicon/ko.py` (`_N_INSERT` 집안일 *jibannil*, `_NN` 판단력 *pandannyeok*, `_LINK` 첫인상
  *cheodinsang*): a new word of that kind goes into its list with a test case, never into a pack with a
  romanisation the test would refuse. 요 after a consonant is written as spelled (잠깐만요 *jamkkanmanyo*).
- **Language sessions** (`engine.py`; tests in `test_learner.py`): a new item gets a second look
  later in the same session, one form up (`echo`, at most `ECHO_MAX`): practice only, never scheduled, dropped if the first answer was a miss. Wrong options come from items the learner has met
  (`_distractors(..., met)`: this track, like with like; a character only against characters of its
  class), never another accepted answer or a same-meaning item. Characters of a script unit count
  half toward new-a-day (8 a day = 16 kana). A talk unit names the course unit it follows (`after`)
  and is held until that unit is introduced, or "start anyway" (`talk_open`). A card skipped by
  placement (`placed`) comes back typed first. Number drills take a range (`drills_num.RANGES`),
  defaulting to what the course has reached.
- **Kanji spellings** (Japanese only): `l2_k` / `ex_k` on vocab and phrase items, `l2_k` on dialogue
  lines. `l2` / `ex` stay kana (what is graded, spoken and cut into build tiles); the kanji is the
  main line with the kana under it (`yomi` in `main.js`), and is accepted as a typed answer
  (`_accepted`, `check_line`). Lines go to the page through `engine.line_view`; a result carries
  `expected` (kana) and `expected_k`. Only kanji the course has taught (validator + content checks).
- **Content checks** (`tests/test_content_checks.py`): per language (`LANGS`), every key and
  alternative grades as correct, choices have one right answer, cloze shape, punctuation and article
  rules, romanisation matches the script, kanji spellings read as their kana. A new language is added
  to `LANGS` with its rules.
- **Leaving a page stops its speech, pauses included** (`voices.js`: `viewNow` / `here` / `whenLeft` / `leaveView`):
  `go()` calls `leaveView()` on every route change (the view token moves on, each `whenLeft` stop runs once, speech is
  hushed). A loop that speaks (listening `play`, the pauses follow-up, say it with them, review by ear) takes `viewNow()`
  when it starts and goes on after every wait only while `here(token)`; a review-by-ear run also checks that its own
  page node is the one shown, so two runs never overlap. `hush()` alone does not stop the pause before a next line.
- **A page left open** (`freshen` in `main.js`): when the tab is shown again on another day or after `STALE_MS`, Home,
  Library, Tests or Progress is drawn again from a fresh overview; never while a session, test, placement, drill,
  game, sheet or a box with typed text is open.
- **Voices are local only** (`static/voices.js`, the one file that touches `speechSynthesis`): only
  `localService === true` voices are listed or used; a remote voice would send text off the machine.
  No local voice for a language = no speech: listening falls back to typing, the reason is said once
  (with the Windows path), and Settings "Voices" says "none installed" with the steps. The smoke
  test offers a remote and a local voice per language and fails if a remote one speaks.
  **The voice is the learner's choice** (Settings "Voices", `voiceRows` / `drawVoices` in `main.js`): per
  enrolled language a select of its local voices and, where it has two or more, one for the second speaker of a
  conversation; "Hear it" speaks a sample (`sample`, texts in `SAMPLE`). The choice is kept by `voices.js` alone
  (`localStorage` `nereid.voices`: `{es: {a, b}}`, voice ids) and applied inside `voicesFor`, so `speak`, `cast`,
  cards, listening and the reader follow it with no code of their own. A saved id is looked for among the local
  voices of that language only: one that was removed, a remote one, or a Cantonese one for Mandarin matches
  nothing and the default order (exact region first) is used, silently; the two speakers never share a voice
  while there are two. `tests/test_voices.py` runs these rules in Node against `voices.js` itself.
  **Nothing listens**: no microphone, no speech recognition, anywhere (browser recognition sends audio off the
  machine). A test refuses the APIs by name in every static file; the smoke test offers both and fails on use.
- **Listening** (`listening.py`, `static/listening.js`, packs `<language>_listen.yaml` with `addon: listen`; spec:
  docs/research/notes/polyglot_methods_and_learner_differences.md; authoring rules in docs/ACADEMY_CONTENT.md):
  item type `listening`, one card per conversation. The page gets what to speak and what to ask
  (`listening.exercise`: `say` per line, 4-5 of the 6-8 questions by `draw`, a different draw on return;
  never an answer, a reason or a translation). `/api/listen/answer` grades each question (first answers
  only); when the last is in, `listening.answer` calls `engine.answer(..., "listening", tally)` itself (the
  tally carries a module-private token, so `/api/answer` cannot grade one): all right before the transcript
  was opened = Good, one wrong = Hard, more = Again; `/api/listen/reveal` before the last answer caps it at
  Hard. A miss is not logged as a mistake, and conversations stay out of practice, tests, placement and the
  games. **When one is offered**: units wait for `after` like the Conversations add-on (`HELD_ADDONS`,
  `talk_hold`, "Start anyway"), and each conversation waits until the learner has met `GATE` (95%) of its
  words (`listening.ready`; "Start anyway" lifts the hold, never the gate); `NEW_PER_DAY` (2) new a day and
  one new a session (`PER_SESSION`). The first hearing is at 0.8 (A1) / 0.9 (A2) / 1.0 from B1 (`RATE` names
  only the slowed levels) with the scene; once
  understood (Good) it returns at 1.0 with the title only; "too fast" lowers the next first hearings a step
  (`state["listen"]`: last draw, slow steps, reasons). **Voices**: `voices.js` only; one utterance per line
  (`speakLine`), two local voices when the language has two, else a pitch shift (`cast`); Mandarin never
  takes a Cantonese voice. The page reports the languages it can speak (`voices` on `/api/session` and
  `/api/overview`); a language with none gets no listening items (`silent`), the Library says "Listening
  needs a … voice on this device" with the steps, and `/study?kind=read` (`engine._build_reading`) or
  `/api/listen/read` gives the reading version: text shown, same questions, a practice session that never
  makes or moves the card. The known-word rule (98% at A1, 95% from A2: `listening.FLOOR`) is enforced by
  `python -m nereid.packs`; every language runs A1 to C1, 19 units and 57 conversations each (units 10-13 at B1
  and 14-16 at B2: 10-14 lines; 17-19 at C1: 14-20, `packs.LISTEN_MAX_LINES`; from B1, 8 questions with an
  inference, and only grammar and set phrases taught by `after`; at C1 also register, stance and a saying). A visit
  asks its detail questions in the order the conversation answers them (`listening.draw`: by the first of each
  question's `lines`), so the "not said" one, written last in the file, is not always the last true / false;
  `scripts/check_listening.py` is the full content check (giveaways in title/scene, names, romanisation,
  tenses) and `tests/test_listening.py` runs it on all five packs. **The gate is kept between starts**: what each
  item teaches is a dictionary lookup per word (seconds for a learner far into a course), so `listening._delta`
  keeps it in `<state file>.cache/listen_<lang>.json` and `share` keeps each conversation's share in
  `listen_<lang>_gate.json` while what the learner has met is the same (`_met_mark`); both are dropped when the
  lookup changes (`_lookup_mark`: listening.py, the lexicon modules, the language's dictionary files, the course
  files, by size and time). They are memos only: deleting the folder costs one slower start; `:memory:` writes none. The transcript page: from 1100px wide the
  lookup card opens in a column beside the text (`.ls-side`: a hint until a word is tapped, your answers under
  it), so the text never moves and is never covered; narrower, the card is a sheet at the bottom.
  **Say it with them** (`sayAlong` in `listening.js`, offered on the transcript where the player is: a local
  voice and sound on): one line with the player's cast, its text shown, then a silence about as long as the line
  took (`gapFor`: 1.1x plus 0.3 s, 1.2 to 15 s) to say it aloud, then the next; Replay this line, Slower, Pause /
  Continue, Stop. It is the page's alone: no route, no request, no state, nothing graded (a test and the smoke
  test hold that it asks the server for nothing).
  **What made it hard** decides the follow-up, one each: too fast = slower next time, unknown words = lookup,
  lost the thread = replay with pauses, nothing = none, and **couldn't pick the words apart** = fill the gaps,
  then one whole line. `/api/listen/hard` returns `dictation` (the two shortest lines tied to the wrong answers,
  as before; the page now types the shortest one whole) and `gaps`: up to two of the tied lines, the ones whose
  words answer what was missed first, each with one to three words blanked (`gap_words`: 1 of up to 4 words, 2
  of up to 8, else 3; never a name; content words before the course's own common words (`_common`: heard in a
  fifth of its conversations); first the words a wrong question's `why` quotes, then the longer; a word said
  twice in the line is left alone). The cut is `Lang.pieces`, the same cut as `words` (Chinese by `zh.segment`,
  names left whole). The page gets the text around the gaps only (`_gap_view`: no word, no `rom`, no English);
  `/api/listen/gaps` (`gapfill`) grades each word with `engine.check_typed` like the whole-line dictation: a
  missing accent or one slip in a longer word is accepted and flagged, Chinese / Japanese / Korean take the
  script or the romanisation cut from the line's own `rom` (`_piece_roms`; pinyin by `_zh_roms`, tones as the
  line writes them; also kana as written, the kanji spelling, a Korean word romanised alone), spacing ignored.
  Both follow-ups are practice: they write nothing (the session's record keeps which gaps were issued).
- **Hands-on questions** (`hands.py`, `cli.py`, `static/hands.js`; authoring in docs/ACADEMY_CONTENT.md): the
  exams' performance-based questions, never called PBQs on screen. Types `table` (blanks chosen per cell), `lines`
  (pick N lines of a log), `match` (pairs, decoys) and `cli` (commands typed at a terminal; `shell` ios by default,
  linux, windows). One card each, mode = type, scheduled like an `mcq`, all-or-nothing; a result carries `parts`
  (and `typed` for cli) so the page marks every part (tick or cross, solid or dashed, words). The page sends a list
  of strings (`LIST_MODES`; `_clip` keeps 40); the prompt shown follows the mode via `/api/cli/prompt`, display
  only. IOS lines are read as IOS reads them: keywords by unique prefix per mode, interface names normalised,
  passwords keep their case, `exit` / `end` / `show` / saving not marked but `exit` still moves the mode (a sub-mode
  command after it is wrong); every form in a pack must parse against the table (the validator). A full mock opens
  with 3-5 (`FULL_HANDS`), a quick test with one, counted in their item's `domain` (`item_domain`); placement skips
  them (`_placement_pool`, `_placement_skip`) and never marks one known; the games never play them (`NOT_PLAYED`).
  Content: `<course>_hands.yaml`, unit "Hands-on practice", ids `<prefix>-h-NN`.
- **Cards set aside** (`aside.py`, `engine._aside`; `tests/test_aside.py`): the courses cannot be corrected while the
  app is in use, so a card the learner believes is wrong (or that is broken for them) can be taken out by the learner.
  `state["aside"]` is `item id -> {ts, note}` (the note: one line, `aside.NOTE_MAX` characters; sanitised on load entry
  by entry: an id must name a card, the rest is kept). A card in it is **out until it is brought back**: never issued
  (due or new; a session, practice, the mistakes, a test, placement, a game), never a wrong option of another card,
  and in no count: not to review, new, learned or mastered, not in the forecast or the streak's "nothing scheduled".
  A course's `total` is the cards that are left and `aside` counts the others ("3 set aside"), so a unit is done, a
  level is finished and "Met every item" is reached without them. **Its own data is never touched** (the card, its
  mistakes, the games' log are only passed over), so "Bring back" resumes where it was, and an item never met gets no
  card and is never introduced. `engine.answer` marks an answer for a card set aside and records nothing;
  `aside.put` counts it as dealt with in a session still open. One card is one item id: one pin of a picture, a whole
  hands-on question, a whole conversation. Routes (the same guard as the rest; idempotent; 404 for an id that is not a
  card): `GET /api/aside` (what each card asks, never its answer; `text`: the list as plain text with ids, for whoever
  looks after the courses), `POST /api/aside` {item, note}, `POST /api/aside/back` {item}. On the page: "Set this card
  aside" under every marked answer of a session (`asideHtml` / `bindAside` / `asideForm` in `main.js`: text, never a
  button beside Continue; its form opens as a row of the verdict sheet ABOVE the verdict, so the verdict and Continue
  do not move; `dropCard` takes the card's "once more" and second look out of the session), "Set aside" / "Bring back"
  on every item of a unit's page, the list on Progress ("Cards set aside": Bring back, Copy the list), and the
  count on the course's Library line. Say set aside and bring back; never suspend, bury or report. Tests, placement
  and the games do not offer the control (their items can be set aside from the unit's page).
- **Exam versions**: CySA+ is CS0-004 (June 2026). CISSP follows the outline in force from 15 April 2027
  (`cissp.yaml` + `cissp_d1.yaml` … `cissp_d8.yaml`, one file a domain, and `cissp_hands.yaml`; ids `cs-`; syllabus and the open questions an
  author must not guess at: docs/research/notes/blueprint_cissp.md). CCNA follows v2.0 (first
  test 3 February 2027; v1.1 is live until then). Topics v2.0 dropped sit in
  `cn-bg-*` units under domain `x` (weight 0), so tests never draw them; A+ Core 1 (220-1201) does the same
  with `ap1-bg` (the laser imaging process and the troubleshooting method, ids unchanged). A unit under a
  weight-0 domain may hold as few as two items (the validator; everywhere else four), so nothing is written
  to fill it.
- **Offline is a hard rule**: no CDN, no web font, no external URL in anything
  the page loads. The CSP in `app.py` is `default-src 'self'`.
- **One word, one meaning** (`engine.card_state`; `tests/test_search_stats.py`): learned = met (the card exists; the
  Library's "N of T learned", the top tiles), known = right in three or more sessions (search, the unit page's dots,
  Progress's "cards known"), mastered = stability of 21 days or more. A card's state on search and its unit page comes
  from `engine.card_state`. A language's levels are one line and each add-on its own on every panel (`standing._groups`
  as the Courses panel), so learned and set-aside counts agree. **The mistakes** are one set everywhere (Home, Tests,
  Progress, `engine.mistakes`, the session): the courses being studied; a course stopped keeps its mistakes in the
  save. A right answer a list names (the mistakes, sure but wrong, a unit's page) is `engine.expected_text`: the text
  a session's verdict gives, never the index of a choice. The same set as the mistakes: Progress's "Reviews coming due" (`engine.stats` forecast) and the games' pools (`games._pools`): the
  courses being studied (a My words course once chosen), nothing set aside. A saved word deleted takes its card, its
  mistakes, its sure-but-wrong mark and its games' log with it (`reader.delete_word`): saved again, it starts fresh.
  Progress's time tile is all the day records kept, on the days with study time (Progress's one meaning of a
  studied day), and the last 7 days. "Sure, but wrong" (`prompts.py`) links to a practice of exactly its cards (`build_special("sure")`); a card
  leaves the list after two right answers at its reviews, never by practice. Home's week is "days marked" (the
  pebbles, credited days too); Progress's is "days with study time".
- **State safety** (`state.py`; `tests/test_year.py`): atomic fsynced writes (on Windows a write refused for a
  moment by a scanner is tried again, `_RETRY`, but not when the file itself is marked read-only: `ReadOnlyFile`, given
  up at once, the notice names the file), a daily `.bak`, a damaged file is moved aside (never
  overwritten), and loaded/imported state is coerced and test-driven before use. Tests run with
  `NEREID_FILE=:memory:` (set in the root `conftest.py`). **Dated copies** live in `<save file>.backups/`
  (`<YYYY-MM-DD>.json`, the save as it stood when that day began): made at the first save of each day and at a
  start (`_dated_copy`, which refreshes the `.bak` too, so an app left running has both), kept 7 days / 8 weeks /
  12 months counted over the copies that are there, never against today's date (`_keep`: the 7 daily ones are the
  7 made last, by `rev`; a day's copy named by a clock that ran ahead is replaced when that day comes, `_out_of_turn`);
  a copy that fails never
  stops a start or a save (`backup_error`). The file ends with `"rev"`, the saves it has seen (not part of the
  state dict): a damaged **or missing** save is restored from the copy with the highest `rev`, so a clock that was
  wrong cannot pick an old one. A restore first keeps the save it replaces (`before-restore-*.json`, the last 3 by
  `rev`, never the one just made; else `<save>.before-restore.json`; when neither can be written nothing is replaced:
  507, `restore_error`), then makes the `.bak` a copy of what was restored (a damage after it goes back to the
  restore, not to what it replaced); `/api/import` refuses a backup with no progress while there is progress (409,
  then `?empty=1`) and reads at most `MAX_IMPORT_BYTES`, with or without a length. A save that
  fails is `save_error` until one works: every `/api/` answer then carries `x-nereid-unsaved`, the page keeps a
  notice up (`#notice`, also for what went wrong at the start until it is read) and the session summary says it.
  **Opening a page writes nothing** unless it changed something (`overview`: the day's first look, a new zone, a
  rest day credited: the streak is compared, since a credit with no day missed says nothing).
  One day record a day is the only part of a save that grows without end: `MAX_DAYS` (three years) at load.
- **The clock** (`clock.py`): cards are scheduled by the date, so a date that reads wrong is never scheduled
  against. `wrong()` is "behind" when now is more than 26 h before the newest scheduled answer (26 h: a clock
  moved by hand across every time zone changes nothing), "ahead" after 183 days with no answer. While it reads
  wrong, `engine.answer` grades like practice (`held`), `finish_session` does not count the day, a test moves no
  card, a placement test is refused, and Home says which way and what to check (`overview.clock`, `clockNote`).
  It ends when the date is put right, or when the learner says it is right (`POST /api/clock`,
  `clock.confirm`: then a streak whose last day is later than today goes on from today). Nothing rewrites a card:
  answers dated ahead keep their date, and the note says how many and to restore the dated copy from before.
- **Reader**: books are text only, extracted in the browser (EPUB by hand,
  PDF by vendored pdf.js loaded on demand, `isEvalSupported: false`, same-origin
  worker, so the CSP needed no change; `fileText` goes by a file's first bytes, not its name: an EPUB or a PDF is
  read as one, a zip that is not an EPUB, a MOBI/AZW, an RTF or an old Office file is refused saying what it is and
  to save it as plain text or EPUB first; a text file is decoded by its byte-order mark (UTF-32 by hand) or UTF-16's
  zero bytes (`sniffEncoding`), else UTF-8, else the language's old encodings when one reads as the language
  (`readsAs`), else UTF-16 with no mark either way round under the same test (Chinese, Japanese and Korean have few
  zero bytes), else the old encodings as before; refused when it does not read as text (`looksLikeText`), a text
  file with "Save it as UTF-8", never "save it as plain text"; pdf.js's own errors are said in plain words; nothing refused is stored), stored in `<state file>.books/`
  (`<id>.txt` + `<id>.json`; ids are 12 hex, checked before any path is built;
  capped at 200 books / 64 MB; `:memory:` keeps them in a dict). Only reading
  positions (`book_pos`: the END of the page last open, so shelf and pager
  show the same "% read") live in the state. The lookup card docks beside the
  page from 1100px wide and is a bottom sheet (with a spacer, `#rd-pad`) below
  that: it must never cover a word. My words items (`personal: True` packs)
  get their modes from `engine._personal_mode` (choose while FSRS stability
  < 2 days, then `type_l2` / `cloze_type` on the saved sentence, built by
  `reader._cloze`), and a small deck borrows distractors from the same
  language's course vocab (`engine._course_vocab`). Personal item ids are
  `my-<lang>-<word>` (hashed suffix when the word is not plain a-z) and the
  `my-` prefix is refused in YAML packs. Adding a language's lookup = a data
  folder in `dict/<lang>/` with its README + a module in `lexicon/` registered
  in `MODULES`; the reader asks the server to segment each page
  (`POST /api/dict/segment`) so CJK can segment by dictionary.
  Starter shelf (`shelf/`, README): A2 to C1 per language, easiest first, each with evidence and a shown `level`.
  The Dictionary, My words, the import picker and the shelf start on the first language studied that has a lookup
  (`studyLang`); a language with none says "no lookup", never "coming". The words of a page or a transcript are
  one tab stop (`wordKeys`: the arrows move between words, Enter looks one up). A sentence typed into the Dictionary is shown word by word (`reader.sentence`, `/api/dict/sentence`: each word, its lemma, its first meaning): never called a translation, there is no translator; English → language takes one word or phrase.
- **Dictionary licence**: `dict/es/`, `dict/fr/` and `dict/ko/` are CC BY-SA 4.0
  (English Wiktionary via kaikki.org). Keep the credit lines (`CREDIT` in each
  module) shown with results, and keep each `dict/<lang>/README.md`. Rebuild
  them with `python scripts/build_dict_kaikki.py` (streams the JSONL, never
  stores it; frequencies from FrequencyWords, CC BY-SA, used at build time
  only). A gloss is sections, one per Wiktionary entry (`pos: sense; sense |
  pos: …`, best first: names, abbreviations and dialect last; `KO_FIRST`
  orders common Korean homographs); `C` lines hold each verb form's
  tense/person, given as `gram` ("ser / ir, preterite, 3rd person singular").
  `dict/<lang>/function_*.tsv` (ours) gives function words a learner's gloss
  shown first (src "core"); `dict/ko/core_ko_en.tsv` (ours) glosses the
  course words the Korean data has no entry for, and the common modern words of the shelf's Korean stories (under 250;
  never a word it has, each as the course teaches it, except `S` lines: a word the data has only in another sense,
  ours shown first: 기생, 너, 애, 밤새; the
  kaikki-built files are not edited by hand). `python scripts/lexicon_hit_rate.py es fr ko`
  measures lookup on every course sentence, and by level (99.7% / 99.9% / 99.7% when built,
  Korean 98.9% with C1 in, C1 itself 99.6% through its endings in `lexicon/ko.py` and its words in
  `core_ko_en.tsv`, the misses mostly people's names; `tests/test_lexicon_fr_ko.py` holds a floor
  overall, for Korean C1 and for the Korean shelf: 90.3% sure (90.7% with guesses), from 84.7%, through the endings, particles, copula forms and
  compound verbs of its 1920s-30s style, lookup-time respellings of older spellings (기쁘겠읍니까 is read as
  기쁘겠습니까 and says so, `modern`) and glosses of its common words; the rest mostly names, hanja, dialect and sound
  words; a reading a rule only guesses (a compound noun, the copula with its 이 left out, a prefix 금- / 은-) is
  `weak` and its `gram` starts "a guess: " (`ko.GUESS`): the card says it is unsure, and the floor counts it as missed), and `tests/lexicon_common.py`
  checks the first meaning of ~200 common words per language (all five; held
  at 100% by `tests/test_lexicon_common.py`). Korean results carry `rom`,
  `lemma_rom` and `gram` (the particle or ending taken off); My words (Korean)
  items get `rom` so the deck accepts romanised answers.
  `dict/zh/` is CC-CEDICT (CC BY-SA 4.0) plus jieba word counts (MIT);
  `dict/ja/` is JMdict — the credit "JMdict, Electronic Dictionary Research and
  Development Group" with https://www.edrdg.org/edrdg/licence.html must stay
  in `lexicon/ja.py` `CREDIT` and `dict/ja/README.md`. Rebuild both with
  `python scripts/build_dict_zh_ja.py` (never commit the raw downloads).
- **Chinese / Japanese lookup**: pages are cut by `cjk.lattice` (cheapest path:
  ~1 per word, cheaper for frequent words, dearer for kana spellings of kanji
  words and rare entries). Japanese conjugations are undone by the suffix rules
  in `ja_rules.py`, kept only where the JMdict part of speech agrees. Rōmaji:
  macrons for display (gakkō), kana-as-written for typing (gakkou, the course's
  convention). Before tuning costs, run `python tests/lexicon_quality.py`
  (hit rate and boundary agreement on every course sentence; was zh 100% hit,
  boundaries P 100% / R 90%; ja 99.8% hit, P 95% / R 94%).
- **Dictionary memory** (all five loaded: about 345 MB for the five tables alone): indexes are `cjk.IdMap`
  (a bare int for a key with one entry), JMdict entries stay raw UTF-8 lines
  split on access, kaikki form tables hold one interned lemma string per form
  and build their lowered-gloss list on the first English search. Keep results
  identical when touching these (compare lookups before/after).
- **Picture lessons** (docs/ACADEMY_CONTENT.md): a `picture` item names a shared
  picture (`packs/pictures/<id>.yaml`) and gives each pin its word; each pin is
  its own card `<item id>-<pin id>` (type `pin`). New pins are one drag exercise
  (`engine.group_pictures`, answered by `/api/answer/picture`, which calls
  `engine.answer` once per pin), then `pic_tap`, then `type_l2` with the pin lit.
  On the page a pin is a callout (`pictures.js`): a small hollow ring on the exact place, a line, and a numbered
  slot in the margin beside the painting where the word goes; nothing else sits on the paint (the owner called
  pins and labels drawn over the picture "trash": you could not see what they pointed to). The slots are split
  left and right by where their places are (`slots`), the lines are measured on the page (`wire`), pointing at
  a slot lights its line and ring, and "name the lit place" shows that one place alone. The smoke test holds this.
  A unit whose `static/art/pic_<id>.webp` is missing is held back (`pack["soon"]`,
  "Picture coming soon"). `scripts/pin_preview.py <id>` draws the pins on the
  painting to set coordinates; brief in docs/ART_PIPELINE.md.
- **Tracks** (`packs.tracks()`): a language's levels are one course to the learner.
  A pack header with `track: french` + `level: A1` is a stage; `track: french` +
  `addon: talk` is an add-on (conversations, pictures, `listen`: listening, `swear`: swearing & slang, opt-in), never a stage. Pack and item
  ids are unchanged; `settings.courses` still holds pack ids, but enrolling any
  stage (or the track id) enrols every stage, and `engine.migrate_tracks` widens
  old saves on load. Only the current stage (the lowest with unseen items) gets
  new items, from one allowance per track (`engine.track_state`; it spills into
  the next stage only once the current one is fully introduced); add-ons keep their
  own. Placement for a track is one test that walks on into the next stage only
  when every unit of the stage was passed (`PLACEMENT_MAX_QUESTIONS` per stage, raised by `_stage_cap` to
  3 a unit for a longer stage so it can be finished; `PLACEMENT_TRACK_MAX` overall, plus `PLACEMENT_TRACK_MORE`
  for each stage passed (`_track_cap`); after `PLACEMENT_RUN` right answers in a row a unit is asked two first, the
  third only when one of the two was wrong (`spare`, `_placement_top_up`), so a unit is still passed by 2 right of
  the same 3 and a learner who knows it all reaches C1 in one sitting while a beginner's test is no longer;
  a new test starts at the first unit of the current stage not yet done, so one cut off by the cap carries on),
  saved under the track id. A certificate's test samples every unit, but stops after `PLACEMENT_BLANK` units in a
  row with nothing right while none has been known (`early`; the page states the rule from `PLACEMENT` in
  `main.js`, which a test compares); its counter counts only the units the test can reach (`_placement_units`). **Testing out of one unit** ("Test out of this unit" on a unit's page: `placement_start(course, unit=…)`, `_test_out_start`, `only`): the same questions and marks for that unit alone, in any order; `PLACEMENT_ONE_UNIT` questions (6 language, 5 certificate), passed on all right or all but one of a language unit's; it never writes the course's placement record. The UI deals in
  `OV.tracks` (library card with a level strip, "French · A2" in today/progress).
- **How a language is taught** (`tests/test_learner.py` pins each): a new item is met, chosen, then comes
  back once later in the same session one form up (`engine._echo_mode`: typed, built from tiles for a
  sentence, tapped for a pin; `echo: True`, at most `ECHO_MAX`). That second answer is practice: the server
  already treats a session's second answer for an item as a retry, so nothing is scheduled, and the
  page drops it after a first-answer miss. Wrong options (`_distractors`) come from what the learner has met
  (`_met`, plus the items introduced in the same session; like with like via `_pos` / `glyph_class`), then the
  unit, then the course; a character only meets characters already introduced or in its unit, never another
  accepted answer or a same-meaning item. A character of a script unit (`script_unit`: mostly glyphs) costs
  half a place of the day's allowance: allowances are counted in halves (`_cost`, `_fit`, day record
  `half_by_course`), views carry `new_chars`, and the page says "15 new characters". A card skipped by
  placement (`placed`) is asked typed on its first return, then the flag is dropped. Conversations add-on:
  `talk_after` maps each talk unit to the course unit it follows (a unit's own `after` if a pack carries one,
  else the first course unit by which `TALK_COVER` of its running words have been taught), `talk_hold` keeps
  the next unit back until that course unit is introduced, `talk_open` ("Start anyway", `POST /api/talk-open`)
  overrides. Build tiles carry `bank_rom` (`tile_roms`: pinyin cut one syllable per character, rōmaji, RR).
  Japanese items may carry `l2_k` / `ex_k` (kanji spellings): shown as the main line with the kana under it
  (`yomi` in `main.js`), accepted as a typed answer, never required. Number drills take `range`
  (100 / 1000 / any; default `drills.reached_range`).
- One process only: state is held in memory.
- **Test review, exam date, pace** (`mock.py`, `pace.py`, `static/tests.js`; `tests/test_review_pace.py`): a
  finished test keeps `qs` ([item, mode, answer, right, secs, flagged]) and `seed` for the newest `DETAIL_KEEP`; the
  review (`/tests?review=<id>`) shows the stored verdict, never a new one. A full mock may be forward only (chosen at
  its start). `engine._quota` reads `pace.per_day` (a track id or a pack id; add-ons keep the global number); the
  final week (offered in the last 7 days, never forced) gives no new items, not even asked for ("Learn 5 more today" is
  not offered and `learn_more` refuses: the way back is to turn the final week off; with a pace of 0 and no final week
  "Learn more" stays the learner's override) and, on the day before the exam and the day
  itself, asks at most `LIGHT_REVIEWS` of that course's reviews in the WHOLE DAY (`pace.light`: the cap less the
  course's cards answered today, applied in `engine._due_cards`, so every session, `due_left` and the backlog rule follow;
  `pace.light_left` caps the course's `due` in `course_stats`, so Home and the Library count only what will be asked;
  Home says why, `today.light`). The rest keep their dates and are still due: once the day's ten are done Home's next
  review is tomorrow (`_next_days`: the exam day's ten, or the day after it). With no exam plan nothing changes (a seeded fortnight
  hashes the same with the rule taken out). A test left by a reload: `test_info.left` lists the course's open tests in
  time; a forward-only one is continued (`POST /api/test/resume`: the same questions, from the next in turn, with its
  time left), an ordinary one is said to be unmarked. A forward-only mock is marked on its steps plus the answer to the question on screen at hand-in (the
  next in turn: a lost step or the time running out loses nothing). The exam line counts today and the day two weeks
  before; it names no pace above 40 a day as one to set, and counts no days while the clock reads wrong.
- **Handwriting** (`glyph_write`): a glyph item that is known (FSRS stability >=
  `hand.WRITE_MIN_S`, every other review, setting `handwriting` on) is asked
  written from its sound. The page checks each stroke with a JS port of the
  matcher only to hint; it then posts every stroke drawn (failed ones too) to
  `/api/answer/write`, and `hand.check` replays them: correct when every
  character is complete with <= `slips_allowed` misses (any miss, or the
  outline/demo, makes it Hard). Keep `TOL` in `handwriting.js` equal to the
  constants in `hand.py` (a test compares them). "I wrote it on paper" is
  `glyph_self`, a self-report capped at Hard. Both modes are handled before the
  `_MODES` check in `engine.check` (they are never asked in tests). Stroke
  data covers all kana and every CJK character in the ja/zh course files;
  after adding characters run `python scripts/build_strokes.py` (the coverage
  test names what is missing). Korean needs no file: `hangul.py` is ours.
- **Minigames** (`games.py`, `static/games.js`, the Play page at `/play`; spec in
  docs/research/notes/learning_minigames.md): Rematch (today's misses, typed), Near misses
  (choices built from the learner's own wrong answers), Subnet and Port runs (generated,
  timed against a personal best), Quick recall (time trial on items with stability >=
  `QUICK_MIN_S`), Flash and type (a known sentence shown, hidden, typed). **A game never
  touches the schedule**: it reads the cards and writes only `state["games"]`
  (`tests/test_games.py` holds every other part of the state byte-identical across a round),
  pays nothing, and never shows a new item or one due today and not yet reviewed
  (`games._eligible`). Grading is `engine.check` / `check_typed` / `drills.grade`; rounds
  live in memory (`games._open`). The only hooks outside those files: `engine._miss` calls
  `games.note_miss` (the miss log and the confusion pairs), `state.sanitize` calls
  `games.sanitize`, `app.py` includes `games.pages` and `games.api`, and `main.js` adds
  the route, the nav entry and the icon in one block. Every clock has an off switch; a
  quarter of the weak and secure pools is held back each day (`games._held`).
  The Play page and the rounds use the shared components (panel, btn, opts, verdict, the session frame); the
  "play" block at the end of `main.css` adds layout and each game's icon block, through the tokens (a test refuses a hard-coded colour there).
- **Tables from memory and the acronym lists** (`tables.py`, `static/tables.js`, on the Tests page's drills;
  `tests/test_tables_acronyms.py`): a blank grid graded cell by cell on the server, again until clean; acronym rounds
  of 20 both ways. Nothing is scheduled: `state["tables"]` keeps per table the last clean day and tries, per list the
  place and the misses. The lists come from the five CompTIA objectives PDFs (`acronyms/README.md`). **The .tsv
  files stay exactly as printed**; a plain misprint is corrected in `corrections.yaml` (taught form + source; the
  print accepted and named "CompTIA's list prints: …"; one acronym taught the same in every list), a print that is
  CompTIA's own choice stays, with the other form accepted, in `index.yaml` notes. One slip is forgiven only inside a
  word of 8+ letters and never when the slip makes a word of the lists or the cert courses (`_slip`, `_vocab`).
  Transports: `drills.BOTH_TOO` (389, 443, 3389) take TCP or Both.
- **Recall from a blank page** (`recall.py`, `static/recall.js`; `tests/test_recall_contrast.py`): offered on a unit's page
  once `SHARE` (80%) of its cards are met and it has `MIN_POINTS` key points (cards met of `POINT_TYPES`; a
  certificate unit's note headings and bold terms too; `POINTS_MAX` 30, a sample seeded by unit and day). What is
  written never leaves the page (no request, no storage: a reload clears it, and the page says so); the ticks are
  the learner's own and nothing else reads them; `state["recall"]` keeps per unit {ts, had, of} (`CAP` units) and
  `off` (the switches "recall", "contrast", in Settings). "Bring the ones I missed forward" (`forward`) moves the
  `due` of the unit's own key points only: met, not set aside, not due today, not reviewed today, in a course being
  studied, at most `POINTS_MAX` a press, never past the large-backlog line (`engine.big_backlog`; `kept` counts the
  rest), nothing while the clock reads wrong. The early review is an ordinary FSRS one from the real gap.
- **Contrast sets** (`contrast.py`, `static/contrast.js`; authoring in docs/ACADEMY_CONTENT.md): `packs/contrast/
  <course>.yaml`, checked by `python -m nereid.packs` (failures; `warn` lines are doubts, never failures). A practice
  session (`/study?kind=contrast&course=…(&set=…)`, `POST /api/contrast/session`): only members met, not set aside,
  not due today unreviewed (`games._eligible`); the options are the other members' answers; then a side-by-side
  card (the `apart` line only when every member is asked; look-alike characters drawn large). Nothing scheduled,
  misses not logged; `state["games"]["confusions"]` is read to order the sets, never written. "Often confused with"
  on a unit's page names only members on that page or met, and links only a set ready. The sets are read once per
  load of the course files (`_load`), not again when My words changes; `ov["aids"]` costs about 2 ms.
- **Put it back** (`lang_practice.py` start/answer/mine, `static/langpractice.js`; `tests/test_lang_practice.py`): a
  conversation the learner has studied (a talk dialogue whose card has `reps` and is not `placed`; a listening one
  understood, card `ok` >= 1), never one set aside or due today and not yet reviewed (`games._eligible`), shown a line at
  a time in English with the scene and the earlier lines in the language; the learner types the original. Asked: lines
  of 3 different words (Korean 2, `MIN_WORDS_BY`), not counting interjections (`_INTERJ`, compared as made plain:
  Hangul is taken apart) and names; Chinese and Japanese counted on `rom`. Graded with `engine.check_typed` on the
  forms `check_line` accepts; the verdict is "the same as" / "different from the original", never wrong, never a
  mistake; "Show the original" is the I-don't-know; "Mine means the same" is the learner's own judgement. `diff`
  aligns word by word (difflib; characters in Chinese / Japanese script), marks same / accent / slip / diff, ignores
  spacing alone, and says which form it compared with. The API never sends a line before it is answered, nor anything
  of a conversation that is not offered. It keeps only `state["putback"]` (id -> {ts, n, same, mine}, sanitised, `CAP`);
  runs in flight are in memory (`_open`, `OPEN_MAX`). No Japanese macron keys: rōmaji is typed as the kana are written.
- **Review by ear** (`lang_practice.ear_run`, `byEar` in `langpractice.js`): known-well items (stability >=
  `games.QUICK_MIN_S`, eligible, not set aside) given ONCE as a list; the page speaks the cue, leaves a silence
  (`earGap`: `gapFor` of the answer's estimated length, never under 3 s to say it aloud or 2.5 s to think of the meaning,
  Slower lengthens both), then speaks the answer, all through `voices.js`. Japanese is spoken in kana as in sessions; a
  cloze filled in; the English is spoken as `l1_say` (`spoken_meaning`: first sense, no bracketed notes) and shown whole.
  No local voice for the language: no run; no English voice: the meaning is shown, not spoken. Had it / Not yet only
  make the end list; nothing is sent, kept or scheduled.
