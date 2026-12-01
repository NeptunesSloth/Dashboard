# Nereid

A self-hosted app for studying every day: languages (French, Spanish, Korean, Mandarin and Japanese,
each A1 to C1, with conversations, listening, picture lessons and an opt-in swearing & slang course; drills
of verb forms and numbers; a writing pad for characters; a reader with offline dictionaries) and IT
certificates (Security+, Network+, ISC2 CC, A+, CySA+, CCNA, CISSP), in short daily sessions scheduled by spaced
repetition, with a few games (Play) on what you have already learned.

The name, Nereid (one of Neptune's moons), is written in one place (`APP_NAME`
in `nereid/engine.py`).

It runs **completely offline**: no account, no internet, no AI service, no
database. One Python process and one JSON file.

```bash
pip install -r requirements.txt
python -m nereid
# open http://127.0.0.1:8200
```

`requirements.txt` is what the app runs on and nothing else, with every package pinned (Python 3.11 to
3.14); the tests and tools are in `requirements-dev.txt`.

## Download and start

For a Windows PC without this repository, `python scripts/build_release.py` makes
`dist/Nereid-<date>-windows.zip`: the app, a Python of its own with the app's packages already installed
(`python/`), the same packages as Windows wheels for a Python installed on the PC (`wheels/`, Python 3.11 to
3.14: the fallback), and the start files from `release/`. Nothing has to be installed on the PC, and nothing
needs the internet once the zip is on it:

1. Unzip, open the `Nereid` folder and double-click **Start Nereid**. It runs `python\python.exe` from that
   folder, and Nereid opens in the browser. Closing the black window stops it. The first line in that
   window says which Python is in use.
2. If the `python` folder is missing or will not start, Start Nereid says so on that first line and uses a
   Python installed on the PC instead (3.11 to 3.14 from python.org: the Windows installer, 64-bit, with
   "Add python.exe to PATH" ticked): its first start makes `.venv` in the folder and installs the packages
   from `wheels/`, also with no internet. (With only a Python the wheels do not cover, it tries the internet
   once, says so, and if that fails says which Python to install.) Unzipping the download again brings the
   `python` folder back.
3. Progress is kept in `%LOCALAPPDATA%\Nereid\nereid_state.json` (with its daily `.bak` and its books), not
   in the unzipped folder, so a newer zip unzipped beside the old one goes on with the same progress. A
   `NEREID_FILE` you set yourself wins. To back up, copy that folder, or Progress → Download backup.
4. Coming from a copy that kept progress in its own folder (`nereid_state.json`, or `academy_state.json`
   from before the rename)? Put that file, with its `.bak` and `.books` folder if there are any, beside
   Start Nereid before the first start: it is copied over once, and the original is left as it was. It is
   never copied over progress that already exists; to bring one in later, use Restore in Settings.

On macOS or Linux, `sh start.sh` starts it with a Python installed there (3.11 to 3.14) and a `.venv`, and
keeps progress in `~/Library/Application Support/Nereid` or `~/.local/share/Nereid`. The `python` folder is
for Windows only and the Windows wheels do not fit there, so its first start downloads the packages once
and says so (`--target linux` builds a zip with Linux wheels and no Python of its own).

The Python in the zip is CPython 3.14.10 for 64-bit Windows, python.org's "Windows embeddable package". It is
not in this repository: the build fetches that one file from python.org, refuses it unless it has the SHA-256
python.org publishes for it (written in `scripts/build_release.py`), and puts it in the zip as it is, but for
`python314._pth`, the list of folders it looks in. The packages of `requirements.txt` are installed into
`python/site-packages` when the zip is built, from the same wheels, so the PC needs no pip and no `.venv`.
The zip is built from `requirements.txt` alone: it pins every package the app runs on, the ones those bring
with them too, and the build stops if a package needs one the file does not pin, so nothing is chosen on the
day of the build and no test package is in the zip.
Nothing in `python/` can be run where the zip is built, so the build checks it by reading it (the packages'
tags, the compiled files and the DLLs they ask for, every module the app imports); the first start on a real
PC is the test that is left: step 1 of the checklist below, which is in the zip too, as
`BEFORE YOU GO OFFLINE.txt`. Licences: see the credits under Reading.

## Before a long time offline

Nereid needs no internet, and it brings its own Python. But Windows needs the internet to install voices
and to keep its clock right, and you need it to fetch a spare. So do these on the PC you will take, while
you still have it.

1. Test the first start with the internet off. Unzip the download on that PC, turn on flight mode, and
   double-click "Start Nereid". You should see a black window whose first line begins "Nereid is using the
   Python in this folder", soon after it "Nereid is running at http://127.0.0.1:8200", and Nereid opening in
   your browser. Study one session in each of your courses. Then close the black window, start it again, and
   check that your progress is still there.
   - Windows asks whether to run it, or says it protected your PC: Run, or More info then Run anyway. To stop
     it asking at every start: right-click "Start Nereid", Properties, tick Unblock, OK.
   - The first line says it "falls back on a Python installed on this PC": the python folder is missing or
     damaged. Unzip the download again (right-click it, Extract All) into a new folder and start it from
     there.
   - It says another program is using port 8200: restart the PC and try again.
   - Anything else: read what the black window says, and settle it before you leave.
   - A card you believe is wrong, and cannot check without the internet, can be set aside: press "Set this
     card aside" under its answer in a session, or "Set aside" beside it on its unit's page in the Library. It
     is not asked again until you bring it back (Progress, "Cards set aside").
2. Install a voice for each language you study. In Windows: Settings → Time & language → Language & region →
   Add a language, with "Text-to-speech" ticked. Windows downloads the voice, so it has to be done now.
   Restart the browser. Then in Nereid open Progress and look under Settings at "Voices": it lists each
   language you study with the voice it found on the PC, or "none installed". Press "Hear it" for each.
   Nereid speaks only with voices that are on the PC, so what you hear now is what you will have. Listening
   needs one; without a voice, a language is read and typed instead of spoken.
3. Set the clock. Check the date, the time and the time zone in Windows: Settings → Time & language → Date &
   time. Nereid has no clock of its own: what is due each day, and whether your streak carries on, follow
   the PC's date and time zone. Without the internet Windows cannot correct its clock, so look at the date
   now and then: a wrong date brings cards back too early or too late.
   If the PC's date jumps (a flat clock battery, a date set by hand), Home says "Check the date": which way it
   looks wrong and what to do. Until it is put right, or you press "The date is right", you can study, but
   nothing is rescheduled and the day is not counted.
4. Know where your progress is. It is not in the unzipped folder: it is in `%LOCALAPPDATA%\Nereid` (paste
   that into File Explorer's address bar). In it, `nereid_state.json` is your progress,
   `nereid_state.json.bak` is a copy of it that Nereid makes when it starts, at most once a day, the
   `nereid_state.json.backups` folder holds the dated copies Nereid keeps (step 5), and the
   `nereid_state.json.books` folder holds your books.
5. Back up once a week, off the PC. Close Nereid (close the black window), then copy the whole Nereid folder
   from `%LOCALAPPDATA%` to a USB stick, into a folder named for the date, and keep the last few. The copies
   Nereid makes by itself are on the same disk as your progress, so they are lost with it. (In Nereid, Progress
   has "Download backup" under Settings: it saves your progress as one file, without your books.)
   Nereid also keeps dated copies of your progress by itself, in the `nereid_state.json.backups` folder beside
   it: one for each of the last 7 days, 8 weeks and 12 months in which Nereid was used. If your progress file is ever damaged or
   missing, Nereid starts from the newest of them. That folder is on the same disk too, so it goes to the USB
   stick with the rest of the Nereid folder.
6. Keep two spares on the USB stick. The zip you unzipped: unzipping it again repairs anything in the Nereid
   folder. And the Python installer from python.org: the "Windows installer (64-bit)" of Python 3.14, a file
   named like python-3.14.10-amd64.exe (not the "Python install manager", which downloads Python when it is
   first used). The installer is only for a PC on which the python folder will not start: install it with
   "Add python.exe to PATH" ticked, and Start Nereid uses it, still without the internet.
7. To move to another PC, unzip the zip there and, before the first start, copy your Nereid folder into
   `%LOCALAPPDATA%` on that PC. Or start Nereid there, choose any course to get past the first screen, then
   open Progress and under Settings use Restore with a backup file: it replaces everything with what is in
   the file. Install the voices there too. The voices and the Look you chose are kept by the browser, so
   choose them again.
8. The `nereid_state.json.cache` folder beside your progress holds only what Nereid has worked out so that
   it starts quickly. It is safe to delete and need not be backed up: the next start is a few seconds
   slower, once.

After this, nothing in Nereid needs the internet.

Nereid has its own help page: Help, in the menu (and on the Progress page). It says what each part does and what to do when something goes wrong.

## What is in it

**Courses** (about 22,000 items, all original, each independently re-checked)

| Course | Size | Notes |
|---|---|---|
| French A1, A2, B1, B2, C1 | 20 + 12 + 12 + 16 + 36 units | From zero to advanced; C1: register, nuance, literary forms, law, regional French, the essay, institutions, the hard cases of agreement |
| French Conversations | 12 units, 84 dialogues | Rehearsed exchanges, A1 to C1: you speak one side, from a first hello to asking for a raise, chairing a meeting and offering condolences |
| Spanish A1, A2, B1, B2, C1 | 20 + 12 + 12 + 16 + 36 units | Spain Spanish, Latin American variants accepted; C1: register, nuance, se and the subjunctive in full, older legal prose, colloquial Spain, the news, idioms, spelling traps, the varieties of Spanish |
| Spanish Conversations | 12 units, 84 dialogues | Rehearsed exchanges, A1 to C1: you speak one side, from a first hello to negotiating pay, chairing a meeting and offering condolences |
| Mandarin Chinese A1, A2, B1, B2, C1 | 18 + 18 + 24 + 24 + 10 units, 2,956 items | Pinyin and tones first; ~870 characters; simplified script; complements, 把 and 被, comparisons, the rest of HSK 4, then the written twins of spoken words (即使, 无论, 不仅) |
| Mandarin Conversations | 12 units, 78 dialogues | You speak one side, A1 to C1: everyday situations, then interviews, complaints, meetings, condolences and toasts |
| Japanese A1, A2, B1, B2, C1 | 18 + 18 + 24 + 24 + 6 units, 3,018 items | All kana, ~710 kanji; polite and plain style, conditionals, passive and causative, keigo, the rest of N3, business Japanese and written style, then N2 topics from feelings to careers, and C1: editorials, contracts, academic writing, formal letters |
| Japanese Conversations | 12 units, 78 dialogues | You speak one side, A1 to C1: everyday situations, then interviews, complaints, meetings, condolences and toasts |
| Korean A1, A2, B1, B2, C1 | 18 + 17 + 24 + 24 + 12 units, 2,985 items | Hangul first, then polite and formal speech, honorifics, reported speech, passives and causatives, written style, proverbs, dialects and the news, then C1: negotiation, lectures, literature, the economy, formal speeches; Revised Romanization |
| Korean Conversations | 12 units, 78 dialogues | You speak one side, A1 to C1: everyday situations, then interviews, complaints, meetings, condolences and toasts |
| Listening (all five languages) | 19 units, 57 conversations each | Heard before they are read, A1 to C1: questions on the gist and the detail, then the transcript; needs a voice for the language on the device |
| Picture lessons (all five languages) | 10 pictures, ~103 words each | Drag the words onto the body, skeleton, house, town… |
| Swearing & slang (all five languages) | 5 units, 43 to 50 items each | Opt-in, off unless you choose it: the rude words and slang of real speech, to understand them |
| CompTIA Security+ (SY0-801) | 31 units, 1,066 items | Every exam domain, plus exam-hard practice and hands-on questions |
| CompTIA Network+ (N10-009) | 28 units, 917 items | Every exam domain, heavy on subnetting and troubleshooting, with hands-on questions |
| ISC2 Certified in Cybersecurity | 20 units, 636 items | 1 September 2026 outline, with its AI topics |
| CompTIA A+ Core 1 (220-1201) | 28 units, 718 items | Hardware, networking, mobile, cloud, troubleshooting, with hands-on questions |
| CompTIA A+ Core 2 (220-1202) | 28 units, 782 items | Operating systems, security, software troubleshooting, procedures, with hands-on questions (Windows and Linux command lines) |
| CompTIA CySA+ (CS0-004) | 28 units, 722 items | Analyst practice built on real-looking logs and tool output, with hands-on log questions |
| Cisco CCNA (200-301 v2.0, from 3 Feb 2027) | 44 units, 986 items | v2.0 domains; command-line labs; configuration and verification; subnetting and routing worked; topics v2.0 dropped kept as background units outside the mocks |
| ISC2 CISSP (outline in force from 15 April 2027) | 50 units, 1,608 items | all eight domains at the 2027 weights; hands-on questions (tables, matching, picking lines); a unit on reading best-answer questions and a best-answer practice unit per domain, every option with its reason; a 150-question mock |

Each language is **one long course**: its levels (A1, A2, B1, B2, C1) follow on from
each other, so taking up French takes up all of it. Only the level you are on
introduces new items, under one daily allowance for the language; when a level has
introduced everything, the next one begins. Conversations, Listening, Picture lessons
and Swearing & slang are optional add-ons of a language, switched on in the Library
(Swearing & slang is never switched on for you).

**Studying**

- A **placement test** when you start a course finds your level and skips what
  you already know (skipped items come back as reviews, so a lucky pass is caught).
  For a language there is one test: if you know every unit of A1 it carries on
  into A2, and so on, so it can place you anywhere in the course; it stops at the
  first two units in a row you do not know. A certificate's test samples every
  unit (60 questions at most), but stops after three units in a row with nothing
  right while no unit has been known. "I don't know" is always an answer.
- A **daily session** is scheduled for you by spaced repetition (FSRS-6): what
  is due for review first, then a ration of new items. After a long break, while
  more than ten sessions' worth of reviews are due for each course you study, no new items are added (Home
  says how many sessions the reviews are); "Learn 5 more today" in the Library still
  adds them. When a course has been learned to the end, it says so, and its reviews go on.
- **Chinese, Japanese and Korean** start with the writing system itself. You can
  answer in the script or its romanisation; pinyin takes tone marks or numbers
  (`ni3 hao3`), and a wrong tone is wrong.
- Exercises get harder as you remember more: recognise, recall, type from
  memory, build a sentence from word tiles, type from audio. A typed exercise has
  "I don't know": it counts as a wrong answer and shows the answer. Certification
  items include single-answer, choose-two and put-in-order questions.
- **Writing pad** (Chinese, Japanese, Korean): a character you know well is sometimes
  asked written, stroke by stroke, and checked stroke by stroke (Settings, Handwriting).
- **Conversations**: the app speaks the other person's lines; you answer from
  an English cue, first by arranging the words and later from memory, and are
  told to say every line aloud. Several natural answers are accepted.
- **Best-answer questions** (300+): four options that are all reasonable, and
  you must pick the BEST, the FIRST or the MOST effective, as on the real exams.
  Afterwards every option gets its own reason.
- **Mistakes log**: anything you get wrong, in a session or a test, stays on a
  list until you answer it right, and one tap starts a session of just those.
- **Undo**: "Undo this answer" under a verdict takes back a slip of the hand, once a card a day.
- **Set a card aside**: a card you think is wrong is not asked or counted until you bring it back.
- **Search** (the Library, or / on any page but Read, Play and Help, and not while a session, a test or a typing box is open): every item of your courses, by word, meaning, term or id.
- **Recall from a blank page** (a unit's page): write what you remember, then tick the unit's key points.
- **Contrast sets**: items that are easy to mix up, asked back to back.
- **Listening practice** (languages): hear a word or phrase you already know,
  and type it.
- **Drills** (Tests page): for the certifications, ten freshly generated subnetting
  or port questions at a time, with the working shown; for a language, verb forms
  (all but Mandarin) and numbers, times, dates, prices and counters, with the rule shown.
- **Play**: five short games on what you have already learned (today's misses, the
  answers you confuse, quick recall, a sentence flashed and typed, subnet and port runs).
  A game never changes your schedule and pays nothing. For a language, also **Review by ear**
  (a cue, a silence to answer aloud, the answer) and **Put it back** (a conversation typed back from English).
- **Tables and acronyms** (Tests page): the subnet chart, the powers of two and a course's port table written
  from memory, and rounds of CompTIA's acronyms.
- **Tests** are timed mock exams drawn across the official domains by their
  exam weights. They are deliberately harder than the real thing: the questions
  are scenario-based and the pass mark is 85%. Each cert course has a
  full-length mock and a four-point "ready for the real exam" checklist: every
  item met; memory at 85% or better averaged over the whole course (an item not
  met yet counts as 0); the last three mocks at the pass mark; a full mock passed.
  You can flag questions for review before submitting, and the Tests page
  shows which exam domains have cost you the most marks lately.
- **Test review**: every question of a finished test opens again as it was asked, with your answer and the reasons.
- **Exam date and pace** (Tests, Details): a date gives the new items a day that meet everything in time; the final
  week drops new items, and the day before the exam and the day itself ask at most 10 reviews.

**Keeping at it**

- A **streak** counts the days you finished a session. Two rest days are kept
  in reserve (one is earned back every seven days), so a missed day does not
  end it, and a day with nothing scheduled counts by itself.
- **Holiday mode** (Progress, Settings) freezes the streak until you return.
- **Progress** shows what you have learned and mastered, a 17-week calendar of
  your study, and the reviews coming due over the next two weeks.

**Reading**

- **Read** holds a shelf of your own books: import EPUB, PDF, plain text,
  Markdown or HTML. The text is pulled out in the browser (PDF through a
  vendored copy of Mozilla pdf.js, served by the app itself) and kept by the
  server beside the save file, so a phone and a PC share one shelf and each
  book opens where you left it. Pick the book's language on import. **Text size** has five steps,
  for a page, a poem and a listening transcript.
- **A starter shelf** comes with the app, so there is something to read on day one: 62 public-domain
  stories and essays (10 to 14 in each language, from short fables at A2 to essays and novellas at C1,
  listed easiest first) and 42 famous poems with an English line to show or hide. Each names its author,
  first publication and source. They are classics: a few deal with adult themes (poverty, violence,
  prostitution), none explicitly.
- **Tap any word** of a Spanish book for its English meaning: an offline
  dictionary of about 85,000 Spanish words and 133,000 of their forms. It finds
  the dictionary form behind plurals, conjugations and pronouns attached to a
  verb (*cúrale* → *curar*, *dímelo* → *decir*), with or without the accents.
  Hear the word (normal or slow) if your device has a voice for the language;
  the card says plainly when it has none.
- **French** books too: about 85,000 French words and 337,000 of their forms.
  Elisions are split (*l'homme* → *homme*, *qu'il* → *il*), inverted verbs
  freed of their pronoun (*dit-il* → *dire*, *va-t-on* → *aller*), plurals and
  feminines taken back (*chevaux* → *cheval*, *heureuses* → *heureux*).
- **Korean** books too: about 33,000 Korean words and 321,000 conjugated
  forms. Particles come off (*학교에서* → *학교*, "에서: at / in"), endings
  are taken back to the dictionary form with the grammar named (*먹었어요* →
  *먹다*, "past polite"; *더워요* → *덥다*, ㅂ irregular), and every word is
  shown with its romanisation.
- **Chinese and Japanese books** are cut into words by the dictionary (they are
  written without spaces), and a tap shows the word, its reading — pinyin with
  tone marks; kana and Hepburn rōmaji — and its meanings. Japanese
  conjugations are undone and named (*食べました* → *食べる*, "polite past";
  *勉強しています* → *勉強*). Traditional characters work too.
- **Old text files** are read in their own encoding: UTF-8 first, else EUC-KR
  for a Korean book, windows-1252 for a French or Spanish one, Shift_JIS or
  EUC-JP for a Japanese one, GB18030 or Big5 for a Chinese one. A Project
  Gutenberg licence header and footer are taken off, and so are Aozora Bunko
  ruby, notes and colophon.
- **Dictionary**: search each language → English, or English → it by meaning,
  and add your own entries. Korean also by romanisation (*hakgyo* finds 학교),
  Chinese by characters or pinyin (*xuéxí*, *xue2xi2*, *xuexi*), Japanese by
  kanji, kana or rōmaji (*taberu*, *gakkō*).
- **My words**: "Save word" keeps a word with its meaning and the sentence you
  met it in. Saved words are a course of their own, *My words (Spanish)*,
  scheduled and graded like every other course (*My words (French)*, *(Chinese)*, *(Japanese)*, *(Korean)* the same
  way; the last three accept the script or its romanisation).
- The Spanish, French and Korean dictionaries are English Wiktionary via
  kaikki.org, CC BY-SA 4.0, ranked with FrequencyWords (OpenSubtitles) counts,
  CC BY-SA 4.0 (see `nereid/dict/<lang>/README.md`). The Chinese one is CC-CEDICT
  (CC BY-SA 4.0), with word frequencies from jieba (MIT). The Japanese one uses
  the JMdict dictionary files of the Electronic Dictionary Research and
  Development Group (EDRDG), under CC BY-SA 4.0 in accordance with the Group's
  licence, https://www.edrdg.org/edrdg/licence.html. pdf.js is Apache-2.0
  (`nereid/static/vendor/pdfjs/LICENSE`).
- Handwriting stroke order: Japanese kana and kanji from KanjiVG (Ulrich Apel,
  CC BY-SA 3.0); Chinese hanzi from Make Me a Hanzi, derived from Arphic fonts,
  under the Arphic Public License (`nereid/strokes/<lang>/README.md`, the
  licence text in `strokes/zh/ARPHICPL.TXT`). Korean strokes are the app's own
  (`nereid/hangul.py`).
- The Windows download also carries a Python (`python/` in the zip, not in this repository): CPython
  3.14.10 from python.org, under the Python Software Foundation License Version 2, whose full text, with
  the licences of the libraries built into it, is `python/LICENSE.txt` in the zip. The Python packages in
  `python/site-packages` and `wheels/` (FastAPI, Uvicorn, PyYAML and what they need) keep their own
  licences, each in its `.dist-info` folder.

## Running it

| Setting | Default | What it does |
|---|---|---|
| `NEREID_FILE` | `./nereid_state.json` | Where your progress is saved |
| `NEREID_HOST` | `127.0.0.1` | Bind address |
| `NEREID_PORT` | `8200` | Port |
| `NEREID_TOKEN` | unset | If set, every API call needs this token (the page asks for it once). Set it before binding to anything but localhost. |
| `NEREID_HOSTS` | unset | Other names or addresses the app answers to (comma-separated), for use from another device |

- **Coming from before the rename** (when the app's files and settings had other
  names): nothing needs doing. Settings named `SECT_ACADEMY_*` are still read
  whenever the `NEREID_*` one is not set, and `python -m sect_academy` still
  starts the app (and says the new command). If `nereid_state.json` does not
  exist yet but `academy_state.json` does in the same folder, the old save, its
  `.bak` and its books folder are copied to the new name on the first start;
  the old files are left exactly as they were, as a fallback copy. A save file
  you named yourself is used as it is. The browser keeps its Look, voices and
  other choices.
- **Books** are kept in `<save file>.books/` (one `.txt` and one small `.json`
  per book; at most 200 books and 64 MB of text). They are not part of the
  backup download: keep that folder if you want your shelf.
- **`<save file>.cache/`** holds only what the app has worked out about the listening courses, so that
  it starts quickly. It can be deleted at any time: the next start is a few seconds slower, once.
- **Backups:** Progress → Download backup (your progress in one file; books are
  not in it, see above), and Restore (also on the first screen of a fresh
  install). The app also keeps copies by itself in `<save file>.backups/`: one
  made at the first save of each day, kept for a week, then one a week for
  eight weeks and one a month for a year (27 files at most), plus the save as
  it stood before each of the last three restores. Any of them can be given
  to Restore. A damaged save file is never overwritten: it is moved aside
  (`.corrupt-<time>`) and the newest copy that reads is restored; a save file
  that has gone missing is restored the same way. Copying the whole folder
  the save file is in, to another disk, is the backup that also survives the
  laptop.
- **The date:** reviews are scheduled by this device's date. If it reads wrong
  (more than a day before your last answers, or six months after them) Home
  says so, and until you put it right or say it is right, answers are checked
  but nothing is rescheduled. A clock or time zone moved a few hours for
  travel changes nothing.
- **Phone:** open it in the phone's browser and "Add to Home Screen". (The
  server must be reachable from the phone, so bind it to your LAN address and
  set a token.)
- **Audio** uses the speech voices installed on your device. With no voice for
  a language, listening exercises become typing ones.
- **Docker:** `docker compose up -d` (progress is kept in a named volume).
- Run a single process: the app holds its state in memory.

To use it from another device on your network, start it with
`NEREID_HOST=0.0.0.0`, set `NEREID_TOKEN`, and list the name or
address you will type into the browser in `NEREID_HOSTS` (for example
`NEREID_HOSTS=192.168.1.20`). Requests for any other hostname are refused.

## Developing

```bash
pip install -r requirements.txt -r requirements-dev.txt   # the app's packages, then the tests' and tools'
python -m nereid.packs              # validate every course file
python -m pytest -q                 # tests
ruff check .                        # lint
python -m nereid & python tests/smoke_browser.py   # browser test, outside network blocked
```

- `docs/ACADEMY_CONTENT.md` — how to write or extend a course.
- `docs/superpowers/specs/2026-11-24-study-app-design.md` — the design of
  the study side and the reasons behind it.
- `docs/research/` — the research the design rests on (it also holds notes
  from the app's earlier life as a study-driven game, kept as history).

## Honest limits

- The course content was written and then independently checked by AI models,
  not by a human teacher or a certified instructor. Treat it as a strong study
  aid, and for the certifications check anything surprising against the vendor's
  current objectives.
- **Conversation**: the dialogues rehearse real exchanges and make you produce
  the lines, which is the part most apps skip. They cannot listen to you or
  talk back freely. To converse comfortably with native speakers you also need
  hours of real speaking and listening; finish the B1 course, then find a
  tutor, a language exchange or a conversation group and use what you built.
- No app can guarantee an exam pass. The readiness checklist is deliberately
  strict so that ticking all four boxes means something.
- The Spanish dictionary is as good as its source. Where a common word and a
  name share a spelling, the compiled data sometimes kept only the name
  ("luz" appears as a given name); the card says so, and your own entry fixes it.
  French and Korean lookup has no word-frequency data, so a spelling with two
  readings is a guess (French *joue* shows "cheek" first, *jouer* under Also;
  Korean *삽니다* shows 사다 "buy" first, 살다 "live" under Also).
- One learner, one process.
