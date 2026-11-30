# Starter shelf

Public-domain stories, essays and famous poems in Spanish, French, Mandarin Chinese, Japanese and
Korean, from short fables (A2) to essays and novellas (C1), shipped with the app so the Read
tab has something to open on day one at every level. They appear on
the Books tab under "Starter shelf", open in the same reader (tap a word to look it up), and keep a
reading position under the id `shelf:<lang>:<slug>`. They are read-only, are never copied into the
user's `<state file>.books/` folder and do not count against the user's shelf caps.

## Files

- `manifest.yaml`: every story (`texts:`) with its evidence, and the poem file of each language.
- `<lang>/<slug>.txt`: one story, UTF-8, the work only.
- `<lang>/poems.yaml`: that language's poems; each line is `[original, English]`, or
  `[original, reading, English]` for Chinese (pinyin), Japanese (`kana | rōmaji`) and Korean
  (Revised Romanization). `[]` is a stanza break.

## The rules (checked by `tests/test_shelf.py`)

- **Public domain everywhere we can tell**: the author died before 1955 and the work was first
  published before 1931 (so it is public domain in the US and in every country with a term of
  life + 70; in a life + 80 country only where the author died before 1946, which leaves out
  朱自清 (1948) and 김동인 (1951), whose entries say life + 70). A work outside that rule needs a `pd_exception` that argues its case;
  two poems and two stories have one (宮沢賢治「雨ニモマケズ」, printed 1934, 윤동주「서시」, printed
  1948, 新美南吉「ごん狐」, 1932, and 이효석「메밀꽃 필 무렵」, 1936: all were already out of
  copyright at home on 1 January 1996, so the URAA restored no US copyright). Countries with longer terms (Mexico, life + 100) may differ for authors who died
  after 1925; every entry names its dates so this can be checked.
- **Sources**: only Wikisource (es, fr, zh, ja, ko) and Aozora Bunko (works it lists as out of
  copyright). Each entry names the page its text came from. No Project Gutenberg text is used, so
  no Gutenberg licence or trademark applies; no archive header, licence block, colophon or ruby
  markup is left in any file.
- **Levels**: every entry has a `level`, CEFR-style: one level (`B1`) or an upward range with an en
  dash (`A2–B1`). The shelf shows it beside the author. Every language has a text at A2, B1, B2 and
  C1, and the manifest lists each language's texts easiest first (the shelf keeps that order). The
  level is a judgement, not a measurement: the length, the vocabulary and how much of the text the
  reader's lookup finds (old spelling or dialect pushes a text up to C1, or off the shelf).
- **Credit**: the reader shows each entry's author, dates and the source's host name under the
  text (as plain text: the page loads nothing from outside).
- **Our additions**: the English lines of the poems and the readings are our own, written for
  this shelf (plain and literal, for learners); no published translation was used. Where an old
  edition's spelling was brought up to date, or a variant reading chosen, the entry's `note` or
  the file's header says so. Chinese is simplified as zh.wikisource's own zh-hans conversion gives
  it; where a variant the conversion leaves is written as mainland simplified editions print it
  (余 for 馀, 偷 for 偸, 着 for the particle 著), the entry's `note` names it. Japanese is Aozora
  Bunko's 新字新仮名 edition; a 外字 is written as its Unicode character or its modern form, as
  the `note` says.
- **Size**: the whole shelf stays under 3 MB (it is about 1.2 MB).

## Adding an entry

Put the text in `<lang>/<slug>.txt` (or the poem in `<lang>/poems.yaml`), add its record with
every field (`title, author, died, published, first_published_in, level, source, public_domain`)
in its place among its language's texts (easiest first), and run `python -m pytest -q tests/test_shelf.py`. Slugs are lower-case ASCII words joined by `-`
and never change once shipped: a reading position is kept under the id.
