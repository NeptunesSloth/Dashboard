# Content authoring guide

Courses are plain YAML "packs" in `nereid/packs/`. They are
curated, original, and work with no LLM and no network. Validate with:

```bash
python -m nereid.packs            # every pack
python -m nereid.packs path.yaml  # one pack
```

A pack that fails validation is skipped at load time (the app still boots).

## Pack header

```yaml
id: french-a1                 # lowercase, [a-z0-9_.-]
title: "French — A1 Foundations"
kind: language                # language | cert
blurb: "One line shown on the course card."
language: French              # language packs only
lang: fr-FR                   # language packs only: BCP-47 tag used for speech
track: french                 # optional, language packs: the language's one long course
level: A1                     # with track: a stage (A1-C2; stages run in level order) …
# addon: talk                 # … or instead an add-on of the track (talk, pictures, swear, listen)
exam:                         # cert packs only
  name: CompTIA Security+
  code: SY0-801
  questions: 30               # length of the quick in-app test (mock exam)
  minutes: 30
  pass_pct: 85                # in-app pass mark: deliberately above the real exam's
  full: {questions: 90, minutes: 90}   # optional full-length mock
  domains:                    # official blueprint; weights must sum to 100
    - {id: "1", title: General Security Concepts, weight: 16}
units: [...]
```

## Splitting a course across files

A large course can be written as several files. One file carries the header;
each *part* file has only:

```yaml
part_of: security-plus        # the id of the course this extends
units: [...]
```

Part units are appended to the course in filename order. A part must not repeat
a unit id or item id that exists anywhere else. Validate one file with
`python -m nereid.packs <file>.yaml` (the course it extends is loaded
automatically).

## Units

Units unlock in order. Each needs `id`, `title`, `goal` (a one-line can-do
statement), `notes` (the teaching text, shown before the unit's first items and in
the Library) and `items` (at least 4). Cert units also need `domain` (an
`exam.domains` id).

A unit of an add-on (the conversations) may name **`after: <course unit id>`**:
the unit of the same language's course after which it is best taken. The
conversation unit waits until that course unit has been introduced (the learner
can still open it early). Pick the earliest course unit by which the unit's core
words are known, and keep the units in course order. Without `after` the engine
works the unit out from shared vocabulary, which is too late for Korean (endings
hide the match), so name it.

`notes` is light Markdown: paragraphs, `**bold**`, `*italic*`, `-` bullets,
`## headings`, and simple `| a | b |` tables. Keep them short (roughly 80–200
words): the item reviews do the teaching, the notes orient.

## Items

Every item needs a unique `id` (unique across **all** packs — prefix with the
pack, e.g. `fr-03-avoir`) and a `type`.

### Language packs

```yaml
- {id: fr-01-bonjour, type: vocab, l2: bonjour, l1: "hello / good morning",
   ex: "Bonjour, madame !", ex_l1: "Hello, ma'am!", note: "Used until early evening."}
- {id: fr-01-cava, type: phrase, l2: "Comment ça va ?", l1: "How are you? (informal)",
   alt: ["Ça va ?", "Comment vas-tu ?"]}
- {id: fr-03-c1, type: cloze, text: "Je ___ étudiant.", answer: suis,
   l1: "I am a student.", note: "être → je suis"}
```

```yaml
- id: frt-01-cafe
  type: dialogue
  title: "Ordering at a café"
  scene: "You are a customer. The waiter comes to your table."
  you: B                      # the learner's role
  lines:
    - {who: A, l2: "Bonjour ! Vous désirez ?", l1: "Hello! What would you like?"}
    - {who: B, l2: "Un café, s'il vous plaît.", l1: "A coffee, please.",
       alt: ["Je voudrais un café, s'il vous plaît."]}
    - {who: A, l2: "Autre chose ?", l1: "Anything else?"}
    - {who: B, l2: "Non merci, c'est tout.", l1: "No thanks, that's all.", alt: ["Non, merci."]}
```

- A `dialogue` is conversation practice: the app speaks the partner's lines and
  the learner must produce their own from the English cue — first by arranging
  the words, later by typing from memory. 4-12 lines; the learner (`you`) has
  at least two. Keep each learner line short (about 3-10 words) and natural;
  list every other natural way to say it in `alt`. The partner's lines can be
  longer and may use words the learner has only met passively.
- `l2` is the target-language answer the learner will eventually **type**; `alt`
  lists other answers that must be accepted. `l1` is the English prompt/meaning.
- Teach nouns **with their article** (`le livre`, `la mesa`) so gender is learned
  with the word.
- `l1` must be unambiguous enough that a learner prompted with it can produce
  `l2` (add a hint in parentheses: `"you (informal, singular)"`).
- Within a unit, no two items may share the same `l1` or the same `l2`.
- `cloze.text` has exactly one `___`; `l1` translates the whole sentence.
- Grading ignores case and edge punctuation; a missing accent is accepted with a
  correction shown, so always write the correctly accented form.

### Cert packs

```yaml
- {id: sy-1-cia, type: concept, term: "CIA triad",
   def: "Confidentiality, integrity and availability — the three core goals of security."}
- {id: sy-1-q01, type: mcq,
   q: "A hash of a downloaded file is compared with the vendor's published value. Which goal is being verified?",
   choices: [Confidentiality, Integrity, Availability, Non-repudiation],
   answer: 1,
   why: "Hash comparison detects modification, which is integrity."}
```

- `concept.def` must identify the term without naming it (the app asks
  "which term matches this definition?" and the reverse, using other concepts in
  the same pack as distractors).
- `mcq` has exactly 4 distinct choices, `answer` is the 0-based index of the one
  correct choice, and `why` explains why it is right (and ideally why the nearest
  distractor is wrong). Choices are shuffled at ask time, so never write "all of
  the above" / "both A and B".
```yaml
- {id: sy-1-m01, type: multi,
   q: "Which TWO of these are detective controls?",
   choices: [Door lock, Audit log review, Security guard patrol report, Firewall deny rule, Encryption at rest],
   answers: [1, 2],
   why: "Log review and patrol reports find events after the fact; the others prevent."}
- {id: sy-4-o01, type: order,
   q: "Put the steps of handling a suspected compromise in order.",
   steps: ["Confirm the event is an incident", "Contain the affected hosts", "Remove the cause", "Restore service", "Review lessons learned"],
   why: "You cannot contain what you have not identified, and recovery follows eradication."}
```

```yaml
- {id: sy-1-b01, type: mcq, best: true,
   q: "A team must stop staff reusing passwords across sites. Every option would help. Which is the BEST control?",
   choices: ["A yearly awareness e-mail", "A password manager issued to all staff", "A longer minimum password length", "A quarterly password change"],
   answer: 1,
   why: "A password manager removes the reason people reuse passwords.",
   whys: ["Raises awareness but changes little behaviour.", "Makes unique passwords effortless - the root cause.", "Stronger passwords are still reused.", "Forced rotation encourages predictable variations."]}
```

- A **best-answer** `mcq` (`best: true`) is the exam's hardest style: **every
  choice is correct or reasonable**, and the candidate must pick the BEST, MOST
  effective, or FIRST one. It needs `whys`: one sentence per choice, in the
  order the choices are written, saying why it is the best or exactly why it is
  weaker than the best. The stem must use the qualifier (BEST / MOST / FIRST /
  LEAST) and must give the deciding constraint (cost, time, order of operations,
  the specific risk) so the best answer is defensible, not a matter of taste.
  `whys` is welcome on ordinary `mcq` items too.
- `multi` is the exam's "choose TWO / choose THREE": 5-6 distinct choices,
  `answers` lists the 2-3 correct indices, and the stem must say how many to
  choose. It is graded all-or-nothing, so every listed answer must be
  unambiguously right and every other choice unambiguously wrong.
- `order` gives 3-6 `steps` **in the correct order** (the app shuffles them). Use
  it only where one order is defensible (a named process, a handshake, a
  troubleshooting method), never for lists of equally valid things.
- **Original questions only.** Write against the public exam objectives. Never
  copy real exam items or "brain dump" material. This holds for hands-on questions too.

### Hands-on questions (`table`, `lines`, `match`, `cli`)

The exams' performance-based questions (CompTIA) and simulations (Cisco). The learner calls them **hands-on**
questions, never PBQs. Each is one card, scheduled like an `mcq`, graded on the server, and **all-or-nothing**:
right only when every part is right (the exam may give part marks; this course does not). After an answer every
part is marked right or wrong with what was expected. They are studied as new items of their unit, then reviewed;
a full-length mock **opens** with 3 to 5 of them and a quick test with one; placement never asks one and the Play
page never plays one. Put them in their own part file, `<course>_hands.yaml`, one unit titled "Hands-on practice",
ids `<course prefix>-h-NN`.

Every hands-on item has `q` (the task, in full: it must hold the constraint that decides the answer) and `why`. It
may carry `domain` (the exam domain it counts toward in a mock, when not the unit's) and, except `lines`,
`exhibit`: a few lines shown in a monospace block above the task (a routing table, a show command's output).

```yaml
- id: sp-h-01
  type: table
  domain: "4"
  q: "The web server 203.0.113.10 ... The firewall reads its rules from the top, and the first rule that matches wins. Complete the rules."
  cols: [Rule, Source, Destination, Service, Action]
  rows:
    - ["1", "Any", "203.0.113.10", {ans: "TCP 443", from: ["TCP 22", "TCP 80", "TCP 443", "UDP 53"]}, {ans: "Allow", from: ["Allow", "Deny"]}]
    - ["3", "Any", "203.0.113.10", "Any", {ans: "Deny", from: ["Allow", "Deny"]}]
  why: "..."
```

- **`table`**: 2-6 `cols`, 1-10 `rows` of exactly one cell per column. A cell is fixed text, or a **blank**
  `{ans, from}`: 2-8 choices (shown in natural order, so their order gives nothing away) and the right one, or a
  list of equally right ones. At least one blank, at most 20. Quote `yes` / `no` / `on` / `off`: YAML reads them
  as true / false. Graded cell by cell. Use: firewall rules and ACLs, a subnet plan, a value per server or service.

```yaml
- id: sp-h-02
  type: lines
  q: "... The security team suspects password spraying. Which THREE lines are evidence of it?"
  lines:
    - "Mar 14 02:13:41 jump01 sshd[4120]: Failed password for alice from 198.51.100.23 port 40122 ssh2"
    - "..."
  answers: [1, 2, 3]          # indexes, 0 is the first line (the page numbers them from 1)
  pick: 3                     # = len(answers); the task says how many, in words or digits
  why: "... Lines 2 to 4 are that pattern ..."
```

- **`lines`**: 4-30 lines of a log or a tool's output, shown in order, numbered from 1; `answers` 1-6 of them,
  `pick` their count, and the task must say it (THREE). Graded as a set: a missed line or an extra one is wrong.
  Quote every line (logs hold colons and quotes; single quotes when the line holds double quotes). Decoys are
  everyday lines a careless reader would pick (a single failed login, a failed WPAD lookup), and the right lines
  must not sit together at the end. In `why`, number lines from 1 as the page does.

```yaml
- id: sp-h-04
  type: match
  q: "Match each attack to the control that most directly reduces its risk."
  pairs:
    - ["SQL injection through a login form", "Parameterized queries"]
    - ["Guessing one account's password over and over", "Account lockout after repeated failures"]
  decoys: ["Full-disk encryption", "Honeypot"]
  why: "..."
```

- **`match`**: 3-8 `[left, right]` pairs and 0-4 `decoys` (targets that match nothing); at most 10 targets in
  all. The left items are shown in the order written, the targets shuffled; a target may be used more than once
  (the page says so), so two lefts may share a right. Every left must have exactly one defensible target among
  all of them: a decoy that also fits a left item is a second right answer. Graded pair by pair.

```yaml
- id: cn-h-01
  type: cli
  q: "On R1, set up GigabitEthernet0/1 for the user LAN: the address 192.168.10.1/24 and the description LAN-USERS, and make sure the interface is up."
  prompt: "R1(config)#"      # where the terminal starts: R1>, R1#, R1(config)#, SW1(config-if)# ...
  steps:                     # each step: the accepted full forms of one command (a single form may be a plain string)
    - ["interface GigabitEthernet0/1"]
    - ["description LAN-USERS"]
    - ["ip address 192.168.10.1 255.255.255.0"]
    - ["no shutdown"]
  any_order: [[1, 2, 3]]     # runs of steps that may come in any order among themselves
  # shell: linux | windows   # (default: Cisco IOS)
  why: "..."
```

- **`cli`**: the learner types one command a line at a terminal whose prompt follows the mode (the server works
  it out from the lines: `(config-if)#`, `(config-router)#`, `(config-line)#`, `(config-vlan)#`, `exit`, `end`).
  `nereid/cli.py` grades. **IOS** (the default): case and spacing are ignored (passwords and secrets keep
  their case, as on the router); keywords are expanded by unique prefix against a table of commands per mode, so
  `conf t`, `int g0/1`, `sh ip int br` and `no shut` are the full commands, and an ambiguous prefix matches nothing,
  as on a router; interface names are normalised (`g0/1`, `gi0/1`, `gig 0/1`, `GigabitEthernet0/1`; also `fa`,
  `se`, `lo`, `vlan`, `po`, `te`, `tu`, `e`); `exit`, `end`, `show …`, `do show …`, ping, traceroute and saving
  the configuration are not marked unless a step asks for one, but `exit` and `end` still move the mode, so a
  sub-mode command typed after `exit` has left its mode is wrong. Steps come in the order written, except within
  an `any_order` run (contiguous steps, none of which enters or leaves a mode); a line that is none of the steps
  makes the answer wrong. Write each step's forms in full, as the router shows them; list a second form only for a
  real alternative (`area 0` / `area 0.0.0.0`, `ip domain-name` / `ip domain name`). A step that opens a sub-mode
  may list alternatives too (`interface range g0/1 - 2` / `interface range g0/1, g0/2`): they must open the same
  mode, and the commands under it are right after any of them. **The validator reads every
  form against the IOS table**: a command it does not know is refused (a typo, or a command to add to the table in
  `cli.py` with a test). Write the task so that the order it asks for is the one the steps give ("first … then
  …"), and so that nothing else is needed (say "SW1 supports 802.1Q only" if no encapsulation command is wanted).
- **`shell: linux` / `windows`**: no keyword table and no modes. Spaces are collapsed; Linux keeps case (`ls -R`
  is not `ls -r`), Windows does not. List every accepted form (flags in another order, a short and a long option)
  as written: the grader does not reorder flags. Blank lines, comments and a few read-only commands (`ls`, `pwd`,
  `clear`, `cls`, `dir`) are not marked. Use documentation names and addresses (`example.com`, RFC 5737).

## Languages not written in the Latin alphabet (Chinese, Japanese, Korean)

Three additions make these work with the same engine.

**`rom`** — an optional field on `vocab` and `phrase` items and on every line of
a `dialogue`: the romanisation of `l2` (pinyin with tone marks, Hepburn romaji,
Revised Romanization). It is shown under the script wherever the learner is
reading, and it is accepted as a typed answer.

```yaml
- {id: zh-01-nihao, type: phrase, l2: "你好", rom: "nǐ hǎo", l1: "hello"}
```

**`glyph`** — a new item type for learning a writing system: one character or
letter and how it is read. `l2` is the character, `rom` its reading, `l1` an
optional meaning or note. It is practised by choosing the reading, choosing the
character, then typing the reading.

```yaml
- {id: ja-01-a, type: glyph, l2: "あ", rom: "a"}
- {id: zh-02-ren, type: glyph, l2: "人", rom: "rén", l1: "person"}
```

**How typed answers are graded** when `l2` is in one of these scripts:

- The script itself or the romanisation is accepted; spaces never matter
  (`你好`, `nǐ hǎo`, `nǐhǎo`).
- Pinyin may use tone marks or tone numbers (`ni3 hao3`, `lv4` for `lǜ`).
- Pinyin typed with no tones at all is accepted on answers of four letters or
  more, flagged as a slip so the item returns sooner. A wrong tone is wrong.
- No typo is forgiven: one letter is usually a different word.
- Other accepted spellings go in `alt` as usual (for example a romaji variant).

**Word tiles**: text with spaces is split into words; Chinese or Japanese text
with no spaces is split into single characters. Write beginner Japanese in kana
with spaces between words (わたし は がくせい です) so the tiles are words. The kanji
spelling, where the course has taught the kanji, goes in `l2_k` / `ex_k` (below).

For a `cloze`, `text` and `answer` are in the script; put the romanised answer
in `alt`.

An example sentence (`ex`) has its own romanisation field, **`ex_rom`**, shown
between the sentence and its translation `ex_l1`. Do not put romanisation inside
`ex_l1`.

### Japanese: kanji in context (`l2_k`, `ex_k`)

The course writes Japanese in kana, and teaches kanji one at a time as `glyph`
items. So that a learner **reads** the kanji they have learnt, a Japanese
`vocab` or `phrase` item may also give the same text written with kanji:

```yaml
- {id: ja2-01-yomu, type: vocab, l2: "よむ", l2_k: "読む", rom: "yomu", l1: "to read",
   ex: "ねる まえ に ほん を よみます。", ex_k: "ねる まえ に 本 を 読みます。",
   ex_rom: "Neru mae ni hon o yomimasu.", ex_l1: "I read before going to bed."}
```

- **`l2_k`** is `l2` written with kanji, **`ex_k`** is `ex` written with kanji. A
  dialogue line may carry `l2_k` too. Where present, the kanji line is shown as
  the main text with the kana under it as its reading, and the kanji spelling is
  accepted as a typed answer.
- `l2`, `ex` and `rom` **do not change**: they stay in kana, they are what is
  graded and read aloud, and they are the reading of the kanji line.
- Use **only kanji the course has already taught** as glyph items, in that unit
  or an earlier one (A1, then A2; a conversation unit may use what its `after`
  unit has taught by then). Everything else stays in kana: 今日 は がっこう へ
  いきます is right until 学, 校 and 行 have all been taught.
- A word is written in kanji **whole or not at all** (がっこう, not 学こう), with
  the same spaces as the kana line, word for word. The exceptions are the days
  of the week, written as a first-year school book writes them (月よう日), and a
  few everyday mixed spellings (友だち, 朝ごはん, 出かける).
- Leave in kana what Japanese normally writes in kana: particles, です / ます,
  ある, いる, する, できる, わかる, ください, こと, もの, the helper verbs after
  て (きて みる, もって くる), and あげる, おりる, のぼる, whose usual kanji
  (上げる, 降りる, 登る) are not the ones the course teaches.
- Homophones are yours to get right: いって is 行って or 言って, きて is 着て or
  来て, かく is 書く or 描く. The validator only checks the shape (Japanese items
  only, the same words as the kana line); `tests/test_content_checks.py` checks
  with JMdict that each kanji word **can** be read as its kana, and that every
  kanji used has been taught by then. Neither can tell which of two words was
  meant. A spelling JMdict cannot confirm goes in `_BY_HAND` in that test once
  checked by hand.

### Words in examples

An example sentence, a cloze sentence or a learner's dialogue line should use
words the course has taught **by that unit**. Where a sentence needs a word that
has no item yet, either add the item (in the unit where the word first appears),
gloss the word in the item's `note` ("졸업 = graduation."), or explain it in the
unit's `notes`. Names of people and places need no item; say once in the notes
how a name works (王 is a surname, 安娜 is Anna).

## Swearing & slang (`addon: swear`)

Each language has an opt-in add-on (`<language>_swear.yaml`, item ids
`es-sw-…`, `fr-sw-…`, `zh-sw-…`, `ja-sw-…`, `ko-sw-…`) so learners understand
real speech. Like every add-on it is off until the learner turns it on. Rules:

- Every item's `note` gives, in this order: **Literal:** meaning, **Real
  meaning:**, **Strength:** (mild / strong / very strong, the scale each pack's
  first unit explains) and **Heard:** who says it and where (Spain vs Mexico vs
  Argentina; France vs Quebec; mainland vs Taiwan; Tokyo vs Osaka).
- Only well-established usages. Where a meaning differs by region, say so;
  where an origin is disputed, say that instead of choosing one.
- No slurs aimed at race, ethnicity, religion, disability, sexuality or gender
  identity, including common words built on one (Korean 병신, 지랄; Chinese 弱智).

## Listening (`addon: listen`)

Each language has a Listening add-on (`<language>_listen.yaml`, item ids `es-ls-…`, `fr-ls-…`,
`zh-ls-…`, `ja-ls-…`, `ko-ls-…`): short conversations that are **heard before they are read**. The
learner reads one line of scene, hears the conversation with nothing on the page, answers on the
gist, hears it again with the detail questions in view, answers those, and only then sees the
transcript. One card per conversation (all right before the transcript was opened = Good, one wrong
= Hard, more = Again). A pack holds `listening` items only; a unit holds three conversations on one
situation, with different speakers, and carries `after` (the course unit whose vocabulary it uses)
and `level` (A1 to C1). From the transcript the learner can also say the conversation with the
voices, line by line with a silence after each (nothing listens, nothing is marked); nothing needs
authoring for it, but it is one more reason every line must read well aloud.

```yaml
  - id: es-ls-01
    title: "Meeting people"
    goal: "I can follow short conversations by ear: meeting people."
    after: es-04                # the course unit it waits for (the learner can "start anyway")
    level: A1
    notes: "Listen for the names and for who is from where."     # shown once, before the unit's first conversation
    items:
      - id: es-ls-01-a
        type: listening
        title: "First day"
        scene: "Two young people speak before a class."
        predict:                # optional, unscored: confirmed after the first listen
          q: "Which of these words do you expect to hear?"
          options: ["estudiante", "madre", "hermano", "profesor", "gusto", "perro"]    # six
          heard: ["estudiante", "madre", "gusto"]                                      # the ones that are said
          # options_rom: [...]  one per option, in Chinese, Japanese and Korean
        lines:                  # 4-6 at A1, 8-12 at A2, 10-14 at B1 and B2, 14-20 at C1; two speakers (one conversation a unit may have a third from A2)
          - {who: A, name: "Marta", l2: "Hola, me llamo Marta. ¿Y tú, cómo te llamas?", l1: "Hi, my name is Marta. And you, what's your name?"}
          # zh / ja / ko: rom on every line; Japanese: l2 in kana, l2_k (kanji taught by then), and
          # say: the line in ordinary spelling for the voice (初めまして。田中です。)
        questions:              # 6-8, at least 2 gist and 3 detail (from B1: 7-8, at least 4 detail, one an inference); a visit asks 4-5
          - {stage: gist, kind: choose, q: "What is happening?", options: ["…", "…", "…"], answer: "…", lines: [0, 1, 2], why: "…"}
          - {stage: detail, kind: tfn, q: "Pablo's father is English.", answer: "not said", lines: [5], why: "…"}     # true | false | not said
          - {stage: detail, kind: order, q: "Put what happens in order.", items: ["first", "then", "last"], lines: [0, 2, 5], why: "…"}
```

Authoring rules (`python scripts/check_listening.py [language]` checks every one it can; a test runs it
on all five packs, and `python -m nereid.packs` checks the shape and the known-word rule):

- **Known words.** 98% of a conversation's running words at A1, 95% from A2, must be words the course
  has taught by the unit's `after` (names are exempt; an inflected form counts through the lexicon
  modules; a short list of function words counts as known from the start, `Lang.ALWAYS` in
  `listening.py`). At most **one** unknown word, and then one question "What do you think X means?"
  that names that word. `python scripts/check_listening.py --vocab es es-08` prints what has been
  taught by a unit. At run time the same code holds a conversation back until the learner has met
  95% of its words.
- **No giveaways.** The title and the scene are read before the first listen. They must not contain
  the answer to a gist question, nor the English of any word the prediction asks about (heard or
  not). "The wrong bus" as a title answers "What is her problem?"; "at the office" tells the learner
  that かいしゃ is coming. Say who and where only as far as the listener needs to start.
- **Names.** A person's name used in a question must be spoken in a line or shown in the scene, at
  every level: the listener has two voices and the scene, and nothing else, to tell who is who. At A1
  the two speakers also use each other's names.
- **Wrong options are things that were said** (the other speaker's order, the time that was
  rejected), so catching one word is not enough. Anything about a speaker's attitude must be
  answerable from the words: an installed voice carries no tone of voice. Every unit has at least
  one "not said". Questions are in English at every level. A visit asks its detail questions in the
  order the conversation answers them (by the first of each question's `lines`), whatever their order
  in the file.
- **The right answer must not stand out.** The key is not the longest option as a habit, and no detail
  question's wording or options may answer another's: all the detail questions are on the page together
  during the second listen. The scene must not rule options out.
- **At B2 and C1**: 10-14 lines at B2 and 14-20 at C1; at least two inferences; at C1 also a question on
  register, one on a speaker's stance, and one on a saying or figure of speech that the lines really carry.
  Facts stated in a conversation (law, prices, procedures) must be true for the country in the year of writing.
- **From B1**: a real problem, opinion or change of plan to follow; one inference question whose answer
  follows from two lines and is not said outright; only grammar and set phrases the course has taught by
  the unit's `after` (the checker counts single words: it cannot see a later-taught chunk made of known
  words); a name that is not a speaker's must not open a sentence (the checker would count it a word).
- **What a voice may misread stays out of `l2`**: no digits, symbols or abbreviations (Spanish and
  French); Japanese gives `say`. A misread is a content error: before release every line needs to be
  heard on the common installed voices.
- **`lines` on a question** are the indexes of the lines that answer it. After a wrong answer the
  transcript points at them, and "couldn't pick the words apart" turns them into a short dictation:
  first a line with one to three words blanked, then one whole line.
- **`why` should quote the words that carry the answer** as they are said ('soy de Sevilla',
  我是英国人, ちゅうごく です): those are the words blanked first when the question is missed. Names
  are never blanked, so a reason that only quotes a name gives nothing to ask for.
- **`rom` must spell the line word for word** (Chinese, Japanese, Korean): a blanked word is accepted in
  the romanisation cut from the line's own `rom`, so a syllable left out or a word run into its
  neighbour leaves that word answerable in the script only. A test holds that every word of every
  line lines up.
- **Romanisation** is checked against the repo's tools as everywhere (pinyin by the dictionary,
  rōmaji letter for letter, Revised Romanization by the sound rules). Korean words said in a way the
  spelling does not give are listed in `lexicon/ko.py`: compounds that add an n (`_N_INSERT`: 알약 allyak,
  지하철역 jihacheollyeok, 집안일 jibannil), Sino-Korean ㄴ + ㄹ said nn (`_NN`: 판단력 pandannyeok), and a
  final reduced before a vowel-initial word (`_LINK`: 첫인상 cheodinsang; before 없다 always: 맛없다
  madeopda). A new word of that kind is added to its list, with a case in `tests/test_lexicon_fr_ko.py`.
- Never rename an item id; never edit a conversation's words without the checker clean and a second,
  independent check.

## Picture lessons

A picture lesson puts words on a painting: the learner drags word chips onto
numbered pins, taps the pin a word names, and later types the word for a lit pin.
The **picture and its pin positions are shared by every language**; each language
pack only names the pins.

**1. The shared picture**: `nereid/packs/pictures/<id>.yaml`, one file per
picture, named after its id. `x` and `y` are percent of the painting from the top
left. `en` is the English word: the prompt and the meaning shown with the answer.
`brief` is a one-line note of the composition the pins assume.

```yaml
id: body
title: "The body"
brief: "Front view on the left, back view on the right, standing."
pins:
  - {id: head, x: 33, y: 9, en: head}
  - {id: back, x: 68, y: 33, en: back}
```

**2. The language's `picture` item** names a picture and gives each pin its word,
with the same keys and rules as a `vocab` item (`l2` with its article in
French/Spanish, `rom` required for Chinese, Japanese and Korean, `alt`, `note`,
and `l1` only to override the English):

```yaml
- id: es-pic-body
  type: picture
  picture: body
  pins:
    head: {l2: la cabeza}
    back: {l2: la espalda}
- id: zh-pic-body
  type: picture
  picture: body
  pins:
    head: {l2: 头, rom: tóu}
    arm: {l2: 胳膊, rom: gēbo, alt: [手臂, shǒubì]}
```

- **Each pin becomes its own card**, id `<item id>-<pin id>` (`es-pic-body-head`):
  progress is per word. **Never rename an item id or a pin id**; to move a pin,
  change only its `x`/`y`.
- A pack may name a subset of the pins (at least 4; Japanese leaves out `foot`,
  since あし is both leg and foot). Pins are numbered in the picture's order.
- Within one picture no two pins may share an `l2`.
- **The painting** is `nereid/static/art/pic_<id>.webp` (1200x900; brief in
  `docs/ART_PIPELINE.md`). A unit holding a picture that has not been
  painted yet is **held back**: it is listed as "Picture coming soon" and nothing
  asks for the image. So put each picture in **its own unit**. Progress is kept by
  item id, so a lesson simply opens when its painting lands (on the next start).
- Check pin positions against the painting with `python scripts/pin_preview.py <id>`.

**How it is practised.** New pins: the picture with all its new words is
introduced, then **put the words on the picture** (one exercise for the picture,
but every pin is answered, graded and scheduled on its own; only the first
answer to each issued pin counts). Met once: **tap the place** the word names.
After that: **type the word** for a lit pin (the ordinary typed answer: accents,
articles and CJK romanisation graded exactly as in `type_l2`). Tests, placement
and the mistakes session ask pins typed.

## Contrast sets (`packs/contrast/<course>.yaml`)

A few items that are easy to mix up, asked back to back with the other members' answers as the only options, then
shown side by side with one line saying what tells them apart (`contrast.py`; practice only, nothing is scheduled).
The file names a course (a certificate's pack id or a language's track id) and its `sets`: each an `id`, a `title`
(up to 80 characters), an `apart` line (one line, up to 240) and 2 to 5 `items` of that course, all asked in one
form (concepts, words and phrases, gapped sentences, or characters). A set only names item ids; it never changes an item.

`python -m nereid.packs` refuses an unknown id, a member of another course, mixed forms, two members that ask the
same thing, and an option the grader would accept for another member's question. What it cannot check, and the
person writing or checking a set must:

- Only things genuinely confusable go together (mixing plain word lists hurts learning); never a vocabulary shuffle.
- Every question must be forced by its own sentence or definition: with the other members as the options, exactly
  one fits. A concept that is a kind of another (a member whose definition the other's term also fits) is not caught
  by the validator: leave it out, or say so in the line.
- The `apart` line must separate ALL members, not just two, and say it when one member is a kind of another.
  It is shown only when every member can be asked (it names them all).
- A gapped sentence's English must not name the answer's class: a "(subject particle)" hint is taken off in a set,
  but write the English so it is not needed.
- Options should differ only in what the set contrasts: the validator warns (`warn`, never a failure) when a Spanish
  or French answer is the only one in its person and number, so grammar of person alone settles it.
- A line about look-alike characters (己 / 已) is checked against the stroke data (`nereid/strokes/`), not memory.
