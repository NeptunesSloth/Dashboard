# Integrating minigames with a spaced-repetition scheduler (FSRS/Anki-style)

Evidence markers used throughout:

- **[F]** read in the full text this session.
- **[S]** seen only in a search summary, abstract or secondary report this session; the original was not opened. Check before quoting.
- **[V]** vendor claim (the company describing its own product or its own experiment).
- **[A]** anecdote or opinion (forum, blog, petition, review site).

Scope reminder for the writer: the target app is offline, single-player, vanilla JS, FSRS scheduling with server-side grading where only the first answer to an issued, scheduled item counts. The app already has one precedent for unscheduled play: `sect_academy/drills.py` is described in the repo's CLAUDE.md as "generated drills (graded here, never scheduled)".

## 1. How do existing spaced-repetition products combine games with scheduling, and what rationale do they give?

### Takeaway
Every product checked keeps its game or extra-practice mode separate from the scheduler, or leaves the link undocumented: WaniKani and Anki say so explicitly, and Anki's manual also explains why early reviews are worth little to a scheduler. No vendor source found states that Duolingo's Match Madness, Memrise's Speed Review or Quizlet's Match feeds a review model.

### Cited Findings

**WaniKani "Extra Study" (explicitly unscheduled)**
- WaniKani's knowledge base says that in Extra Study mistakes do not count and you can practise as much or as little as you want. [S][V] — [WaniKani Knowledge: Extra Study](https://knowledge.wanikani.com//widgets/extra-study/) (the `getting-started/extra-study` URL returned 404 when fetched; this is from the search summary of the widget page)
- A community reading of the team's comments is that Extra Study creates no review records and leaves SRS stage untouched; one user reports it sends nothing to the server. [S][A] — [WaniKani Community: Extra Study mode thread](https://community.wanikani.com/t/extra-study-mode/56078?page=2)
- The one stated exception is resurrecting a burned item, which returns it to Apprentice; items otherwise move only through real lessons and reviews. [S][A] — [WaniKani Community: Does extra studying of problem kanji mess with the SRS?](https://community.wanikani.com/t/does-extra-studying-of-problem-kanji-mess-with-the-srs/52359)
- Users disagree on whether the feature undermines SRS: one thread is titled "Isn't the new 'Extra Study' thing super antithetical to the point of SRS?", while replies in another say doing extra study before a review is fine. [S][A] — [thread 1](https://community.wanikani.com/t/isnt-the-new-extra-study-thing-super-antithetical-to-the-point-of-srs/56095); [thread 2](https://community.wanikani.com/t/is-doing-extra-study-before-review-cheating/61272?page=2)

**Anki filtered decks / custom study (optionally unscheduled, with a stated rationale)**
- By default a filtered deck returns cards to their home decks "with altered scheduling"; turning off "Reschedule cards based on my answers" shows cards in a "preview mode" and "they are returned exactly as they started". [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- Anki uses a special calculation for early reviews that considers how early the review was: "If the cards are reviewed soon after they were scheduled however, their new delay will be similar to their previous delay"; "This calculation works on a sliding scale." [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- The manual warns that "the 'review ahead' custom study setting is not appropriate for repeated use" because "reviewing a card shortly after it is scheduled has little impact on scheduling", and that it "will not help with cards you have learned recently". [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- Custom study has a preset "Review forgotten cards" ("Show all the cards, for which you've answered Again (1) within the number of days you specify"). There is no preset literally named "cram"; the closest is "Study by card state or tag", with the example of studying "before a big test". [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- A forum report says that under the V3 scheduler a card answered "Easy (end)" with rescheduling off did not return to its home deck as the manual describes for V2. [S][A] — [Anki forum thread](https://forums.ankiweb.net/t/v3-scheduler-filtered-decks-rescheduled-turned-off-ending-card-with-easy-does-not-return-card-to-original-deck/19787)

**Duolingo (review model documented; link from games to it not documented)**
- Duolingo's practice-modes post lists Match Madness as matching words between your language and the target language, timed ("Match all the words before time runs out!"), shown on the Leaderboards screen and framed as "Prove yourself". Side Quests are timed lessons ("Get every exercise correct in time to collect a star!", for when you are "feeling the need for speed"). The post does not mention Lightning Round. No learning rationale is given for either timed mode, and nothing says they feed the review model. [F][V] — [Duolingo blog: Ways to practice](https://blog.duolingo.com/ways-to-practice-in-duolingo)
- The same post lists a subscriber-only Practice Hub with "Mistakes practice" and vocabulary matching, and "Review a previous lesson", which it says strengthens memory. [F][V] — [Duolingo blog: Ways to practice](https://blog.duolingo.com/ways-to-practice-in-duolingo)
- Duolingo says its personalised practice uses spacing together with accuracy to pick which words and grammar to review, and that mistakes made in a lesson are reviewed at the end of that lesson. [S][V] — [Duolingo blog: Spaced repetition for learning](https://blog.duolingo.com/spaced-repetition-for-learning)
- Half-life regression (Settles & Meeder, ACL 2016, pp. 1848–1858) estimates the half-life of each word in a learner's memory; one summary reports it cut recall-prediction error by over 45% against baselines, and Duolingo's blog says its error is nearly half that of the Leitner system used in the first version. Code and data are public. [S] — [ACL Anthology P16-1174](https://aclanthology.org/P16-1174/); [duolingo/halflife-regression](https://www.github.com/duolingo/halflife-regression); [Duolingo blog: How we learn how you learn](https://blog.duolingo.com/how-we-learn-how-you-learn) [V]
- Birdbrain is described by Duolingo as a model that tracks what a learner knows in order to choose what to present next. [S][V] — [Duolingo blog: Introducing Birdbrain](https://blog.duolingo.com/learning-how-to-help-you-learn-introducing-birdbrain); [IEEE Spectrum: How Duolingo's AI learns what you need to learn](https://spectrum.ieee.org/duolingo)
- Criticism of Match Madness: a 2023 personal blog calls its difficulty ramp "ableist" and says speed rounds became the fastest XP source; other posts say later levels are very hard without paid timer boosts. [S][A] — [Teissler blog](https://teissler.micro.blog/2023/02/07/085233.html); [DuoPlanet newsletter](https://newsletter.duoplanet.com/posts/when-duolingo-makes-you-sweat-2)

**Memrise Speed Review**
- Memrise's help centre describes Speed Review as a test on the words you have learnt so far in the course that are ready to be reviewed; if the time runs out you lose one of three hearts. [S][V] — [Memrise help: What is Speed Review](https://memrise.zendesk.com/hc/en-us/articles/360015887997-What-is-Speed-Review) (fetch returned 403; from the search summary)
- Classic Review intervals are listed as 4 hours, 12 hours, 24 hours, 6 days, 12 days, 48 days, 96 days, 6 months, with a wrong answer resetting to the first. [S][V] — [Memrise help article](https://memrise.zendesk.com/hc/articles/360015889057)

**Quizlet Match**
- Quizlet's help centre says Match shows six pairs per game, so a larger set takes several games, and one second is added to your time for each incorrect match. Progress tracking is described as a feature of Learn. [S][V] — [Quizlet help: Studying on Quizlet](https://help.quizlet.com/hc/en-au/articles/360030841732-Studying-on-Quizlet)

### Inferences
- The two products that document the point (Anki, WaniKani) converge on the same design: extra practice is free, unlimited and leaves the schedule alone. Anki supplies the reason: a review done well before the due date carries little scheduling information, so counting it either does nothing or distorts intervals.
- This matches the app's existing rule that only the first answer to an issued scheduled item counts. A game should therefore be a non-issuing mode by default: it reads the item pool and FSRS state, and writes only to its own log.
- Quizlet Match's "+1 second per wrong match" is a useful precedent for an error penalty that needs no lives or hearts.
- The one defensible exception is a game round that *is* the scheduled review: if an item is due and the game asks it in a recall format equivalent to the normal card, the first answer could be issued through the normal session path. This is an inference from the app's rules, not something a product was found doing.

### Gaps
- No source found states whether Match Madness, Lightning Round or Side Quest answers update Birdbrain or the half-life model. Duolingo's public posts are silent on it.
- No source found states whether a Memrise Speed Review answer moves an item along its interval ladder (the help page could not be opened).
- Whether Quizlet Match affects Learn progress is not stated in the sources found; Gravity's status (retired or replaced by Blast) could not be confirmed.
- Clozemaster was not researched (no call left for it).
- The Settles & Meeder in-product engagement experiment was not verified: the search did not return the figure, so no number is given here. Read the PDF at aclanthology.org/P16-1174 before citing one.
- FSRS-specific: search summaries say FSRS-5 began updating difficulty and stability on same-day reviews with only a small benefit to prediction ([Expertium: Algorithm](https://expertium.github.io/Algorithm.html), [Benchmark](https://expertium.github.io/Benchmark.html)) [S], but the exact FSRS-6 same-day parameters were not found. The repo's own `fsrs.py` is the authority for what an early review would do there.

## 2. What does memory research say about extra practice outside the schedule?

### Takeaway
Extra same-session repetition gives a boost that fades within weeks, while the same number of correct recalls spread over sessions lasts far longer; so a game cannot replace a scheduled review, and its honest value is fluency, variety and re-exposure to items that just failed. Easy, fluent practice also inflates how well learners think they know material.

### Cited Findings
- Rohrer, Taylor, Pashler, Wixted & Cepeda (2005, Applied Cognitive Psychology 19, 361–374): two experiments, 218 college students learning geography facts or word definitions, final cued recall 1 to 9 weeks later. Overlearners recalled far more than low learners at 1 week, but the difference "decreased dramatically thereafter"; the authors call overlearning an inefficient strategy for long-lasting learning. [S] — [USF Digital Commons record](https://digitalcommons.usf.edu/psy_facpub/1772/); [full text, eScholarship](https://escholarship.org/content/qt0279q9m1/qt0279q9m1_noSplash_7ce80fae67b170e384c6129a176d14a7.pdf)
- Popular coverage of the same work says the overlearning benefit had disappeared by four weeks; a later Pashler & Rohrer review notes the duration varies with procedure. A related study found no overlearning effect on mathematics retention. [S] — [APS: Cramming doesn't work in the long run](https://www.psychologicalscience.org/news/releases/back-to-school-cramming-doesnt-work-in-the-long-run.html); [ERIC ED505637](https://files.eric.ed.gov/fulltext/ED505637.pdf)
- Successive relearning (Rawson, Dunlosky and colleagues): retrieval practice with feedback to a criterion, repeated across spaced sessions. One-week retention was 68% when items were recalled correctly once in each of three spaced sessions, against 26% when recalled three times in a single session (Rawson et al., 2018, as reported in a secondary summary). In the same line of work, the effect of a higher initial criterion (three correct recalls rather than one) was no longer significant after three relearning sessions. [S] — [Current Directions in Psychological Science, 2022](https://journals.sagepub.com/doi/full/10.1177/09637214221100484); [Educational Psychology Review, 2023](https://link.springer.com/article/10.1007/s10648-023-09809-2); [retrievalpractice.org summary](https://www.retrievalpractice.org/archive/2018/successive-relearning)
- Kornell & Bjork (2008): spacing helped induction even though massing created a sense of fluent learning; learners' preference for massing is attributed to judgments grounded in fluency. [S] — [Kornell & Bjork 2008, Psychological Science](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/07/Kornell_Bjork_2008_PsychScience.pdf)
- Kornell & Bjork (2008, Memory): letting learners drop flashcards they thought they knew had small but consistently negative effects on learning. [S] — [Kornell & Bjork 2008, Memory](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/07/Kornell_Bjork_2008_Memory.pdf)
- Bjork (1999) locates overconfidence in misreading the predictive value of signals available during learning; blocked practice can create an illusion of rapid learning. [S] — [Bjork 1999](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/07/Bjork_1999.pdf); [APS Observer: Desirable difficulties](https://www.psychologicalscience.org/observer/desirable-difficulties)
- Transfer-appropriate processing (Morris, Bransford & Franks, 1977): transfer is stronger when the processes used in practice resemble those needed at test (as described in secondary sources). [S] — [Adesope et al. 2017 meta-analysis, WSU copy](https://education.wsu.edu/documents/2018/01/rethinking-use-tests.pdf/)
- Pan & Rickard (2018) meta-analysis of transfer of test-enhanced learning: a medium-large effect (d = 0.58) for transfer across initial and final test formats; response congruency, elaborated retrieval practice and initial test performance strongly influence whether transfer is positive. [S] — [Pan & Rickard 2018, Psychological Bulletin](https://sc-pan.github.io/pdf/PR_2018.pdf)
- The evidence for format matching is mixed: one study found the pattern supported transfer-appropriate processing when the final test was free recall but the opposite in cued recall. [S] — [UT Austin thesis record](https://tdl-ir.tdl.org/handle/2152/44019)
- Response time carries information about memory strength: in a geography-facts system, after a correct answer the chance the next answer on the same item is correct falls roughly linearly from 95% for very fast answers to nearly 80% for slow ones; after an incorrect answer the trend is weaker and reversed (60% to 65%). [F] — [Pelánek et al. 2017, UMUAI (author copy)](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)

### Inferences
- A game that replays an item three more times in the same sitting is overlearning. It will look effective for a week and then vanish, so it must never earn the item a longer FSRS interval.
- Because fluent recognition feels like knowing, a matching game on mature items is the format most likely to mislead the learner. Mitigations that follow from the findings: prefer production (typed or constructed answers) where the scheduled card demands production; show game accuracy and scheduled-review accuracy as separate numbers; never present a game score as "mastery".
- Format variety transfers (d = 0.58 across formats), so a game that asks a known item in a new format is not wasted effort, provided the answer format stays close to what the learner must eventually do.
- Speed is a real signal, not just decoration: fast-and-correct predicts later success. That supports a fluency game on mature items whose measure is latency, kept out of the scheduler.

### Gaps
- Driskell, Willis & Copper (1992) overlearning meta-analysis was not retrieved; no figures from it are given.
- No study was found that tests unscheduled game practice inside an SRS product against scheduled review only.
- Interleaving evidence (Rohrer & Taylor) was not retrieved this session beyond the Kornell & Bjork induction result above.
- The recognition-versus-recall comparison in Adesope et al. (2017) was not extracted.

## 3. What should a game draw on, and where should it sit in a session?

### Takeaway
Product precedent favours three pools (recent mistakes, recently learned items, and already-known items) and avoids new items; research supports the first two as relearning and the third only as fluency practice. No direct evidence was found on warm-up versus cool-down placement.

### Cited Findings
- WaniKani Extra Study offers modes over recent lessons, recent mistakes and burned items (per the task brief and community threads; the official page could not be opened). [S][A] — [WaniKani Community: Extra Study mode](https://community.wanikani.com/t/extra-study-mode/56078?page=2)
- Anki's "Review forgotten cards" preset draws on cards answered Again within a chosen number of days. [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- Duolingo reviews a lesson's mistakes at the end of that lesson, and offers "Mistakes practice" in its Practice Hub. [S][V] — [Duolingo blog: Spaced repetition for learning](https://blog.duolingo.com/spaced-repetition-for-learning); [F][V] [Ways to practice](https://blog.duolingo.com/ways-to-practice-in-duolingo)
- Memrise Speed Review draws on words already learnt and ready for review. [S][V] — [Memrise help: What is Speed Review](https://memrise.zendesk.com/hc/en-us/articles/360015887997-What-is-Speed-Review)
- Anki defines a leech as a card failed in review 8 times (default; adjustable), then tags and suspends it; the manual notes leeches take far more time than other cards. Warnings repeat at half the threshold (12, 16, ...). Lapses are only counted once a card has graduated. [S] — [Anki manual: Leeches](https://docs.ankiweb.net/leeches.html)
- Opinion differs on the threshold: Hacking Chinese suggests lowering it, possibly to 5; a forum user argues a low threshold gives false positives. [S][A] — [Hacking Chinese](https://hackingchinese.com/?p=372); [Anki forum: Enhancing Anki's leech mechanism](https://forums.ankiweb.net/t/enhancing-ankis-leech-mechanism-a-suggestion/39707)
- Anki's manual says reviewing ahead "will not help with cards you have learned recently" and has little scheduling impact. [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- Adaptive choice of distractors mattered more than adaptive choice of the target item: in a randomised experiment (about 1,300,000 answers, roughly 20,000 learners), conditions with adaptively built options beat random options on learning curves, while "item selection does not seem to have a great impact on learning". Random options gave an 82% success rate ("learners can probably often guess the correct answer") against 78% for adaptive options with a 75% target. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- The same system builds distractors from the items most commonly confused with the target in open questions. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)

### Inferences
- A workable pool policy, ranked by evidence:
  1. **Today's misses** (items failed in the session just finished): this is relearning to criterion, the mechanism successive relearning relies on, and three products do it.
  2. **Weak items** (high lapse count, low FSRS stability relative to review count): precedent in Anki's leech handling; a game gives them a different format, which is where transfer evidence points.
  3. **Mature items for speed**: fluency only; label it as such.
  4. **Recently learned items**: precedent in WaniKani, but Anki's manual doubts early review helps scheduling, so treat as optional.
  5. **New items**: no precedent found; introducing items in a game would bypass the app's first-answer rule and its per-track new-item allowance.
- Due items are the awkward case. If a game shows a due item before its scheduled review, the review's first answer no longer measures unaided recall, and FSRS will overestimate stability. Either exclude items due today from games until they have been reviewed, or make the game the review (see section 1).
- The distractor finding is directly usable: in any multiple-choice or matching game, choosing confusable distractors does more for learning than clever target selection. The app can build a per-item confusion list from its own wrong answers.
- Placement: a cool-down position (after scheduled reviews) is the only one that cannot contaminate first answers and that has today's misses available. A warm-up is safe only on items not due today.

### Gaps
- No experimental evidence was found comparing warm-up and cool-down placement of games in a study session.
- No published evaluation of a "weak words" game was found; the precedents are product features without reported outcomes.

## 4. Adaptive difficulty: what works and how to implement it simply?

### Takeaway
An Elo-style rating per learner and per item, with a decaying update step and a guessing correction, is the simplest published method and fits in a few lines; published target success rates range from about 65% to 85% depending on what is optimised, so the target should be a setting, not a constant.

### Cited Findings
- Pelánek (2016, Computers & Education) treats each answer as a match between student and item; the paper presents the method as simple, robust and cheap to implement ("a way to implement adaptive behaviour quickly and cheaply"), with a single meta-parameter where other student models have more. [F] — [Pelánek 2016 (accepted manuscript)](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Guessing correction for a question with k options: P(correct) = 1/k + (1 − 1/k) / (1 + e^−(θ − d)). [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Instead of a fixed K (the paper cites K = 0.4 in earlier work), use an uncertainty function U(n) = a / (1 + b·n), n being the number of previous answers; a grid search gave a = 1, b = 0.05, and the paper recommends this as "a good starting point". It gives fast coarse estimates after a few answers and stability later. Different functions for items and students may be useful. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Response time can enter the update. Math Garden's "high speed, high stakes" rule scores an answer as S = (2·correct − 1)(a·d − a·t), d being the time limit and t the response time: fast answers carry high stakes either way, and the score tends to zero as time runs out. The paper says this suits interfaces that show the deadline, as Math Garden does. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf); original: [Klinkenberg, Straatemeier & van der Maas 2011, Computers & Education 57, 1813–1824](https://dare.uva.nl/id/de65bb65-d198-4dbc-ac7b-bc25ca23e627) [S]
- The Outline Maps system uses a target success rate "(e.g., 75 %)" and selects questions so achieved performance stays close to it. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Difficulty can be tuned by the number of options: Psuccess = Pguess + (1 − Pguess)·Pest, so the system picks the option count that brings Psuccess closest to the target. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- Target-rate experiment (targets 50%, 65%, 80%, 95%; almost 3,300,000 answers, roughly 37,000 learners): harder practice appeared better for learning, the main gap being between the 95% condition and the rest; easier questions raised engagement at the start (survival after 10 answers ordered by ease) while harder ones retained slightly more later and had a higher return rate. Learners' "Appropriate" ratings peaked at an achieved success rate between 60% and 70%, so the authors suggest about 65% for this kind of application. The authors caution about attrition bias and that real success rates only ranged from 65% to 90%. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- A contrasting Math Garden study (Jansen et al., 2013, as described by Pelánek et al.) compared targets of 60%, 75% and 90% and found the easiest condition led to the best learning, mediated by the number of problems solved. Lomas et al. (2013) found engagement fell monotonically with difficulty in a number-line game. [F, as reported in] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- A later study reports Math Garden learners averaging 75% correct regardless of skill, because problems adapt. [S] — [PMC6480732](https://pmc.ncbi.nlm.nih.gov/articles/PMC6480732)
- Wilson, Shenhav, Straccia & Cohen (2019, Nature Communications): for a class of gradient-descent learners on binary classification, the optimal training error rate is about 15.87% (about 85% accuracy). The result concerns simple two-choice tasks; Wilson declined to extend it to, for example, course grades. [S] — [PMC6831579](https://pmc.ncbi.nlm.nih.gov/articles/PMC6831579); [University of Arizona news](https://news.arizona.edu/news/learning-optimized-when-we-fail-15-time)
- Caveats on Elo: a 2026 simulation paper found Elo ratings are generally not unbiased and their variance depends on context; Pelánek's own paper notes estimates are good under random item selection and examines bias under adaptive selection. A 2024 study found Elo comparable to logistic regression for predicting exam outcomes on a medical training platform. [S] — [PMC12784335](https://pmc.ncbi.nlm.nih.gov/articles/PMC12784335); [arXiv 2403.07908](https://arxiv.org/html/2403.07908v1); [F] [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)

### Inferences
- Minimal implementation for a single-player app (follows the cited equations; the standard Elo update is θ ← θ + K·(correct − P), d ← d − K·(correct − P), with K = U(n)):
  - one skill number per learner per game or domain, one difficulty number per item, each with an answer count;
  - P from the shifted logistic with k = number of options (k → ∞ for typed answers);
  - K = 1 / (1 + 0.05·n);
  - pick the next item whose P is nearest the target.
- With one user there is no population to calibrate item difficulty. Seed item difficulty from data the app already has (FSRS difficulty and stability, lapse count), and let the learner's own answers move it. This is an inference; the papers assume many learners.
- The published targets disagree because they optimise different things: 85% is a theoretical optimum for simple classifiers, 75% is Math Garden's working value, about 65% felt "appropriate" to voluntary adult learners, and easier settings keep beginners in their first ten questions. A sensible default for a short game is about 75–80%, easier in the first round of a session, exposed as a setting.
- An even simpler staircase (shorten the deadline or add an option after n correct in a row, relax after a miss) converges on a fixed success rate without any model; the brief asked about it but no source was retrieved for the exact rule (see Gaps).
- Adaptive deadlines: set the per-item time limit from the learner's own recent median response time for that format rather than a fixed number, so the timer adapts to typing speed and script. Inference from the response-time findings; no source gave a formula.

### Gaps
- Staircase procedures (for example the n-down/1-up rules and the success rates they converge on) were not retrieved; no citation is given.
- The Klinkenberg et al. (2011) paper was not opened; its rule is quoted from Pelánek (2016).
- No source found on adapting response deadlines to individual motor or typing speed.

## 5. Reward design that supports learning without manipulation

### Takeaway
Gamification shows small positive average effects on learning with shaky evidence on motivation, and the mechanics regulators and critics object to (paid loot boxes with hidden odds, endless treadmills, pressure and scarcity cues, energy gates) are mostly monetisation devices that an offline app has no reason to copy. Self-referenced feedback (personal bests, visible progress) is the safe core, but direct evidence for it over points was not retrieved.

### Cited Findings
- Sailer & Homner (2020) meta-analysis: gamification had small positive effects on cognitive (g = .49, 95% CI [0.30, 0.69], k = 19), motivational (g = .36, 95% CI [0.18, 0.54], k = 16) and behavioural learning outcomes; the cognitive effect was stable among rigorous studies, the motivational and behavioural effects less so. Competition combined with collaboration was particularly effective for behavioural outcomes. [S] — [Sailer & Homner 2020, Educational Psychology Review](https://link.springer.com/article/10.1007/s10648-019-09498-w)
- A 2023 meta-analysis of 35 interventions reported a small overall effect favouring gamified learning (Hedges' g = 0.257) and lists findings on intrinsic motivation as inconsistent. [S] — [ETR&D 2023](https://link.springer.com/article/10.1007/s11423-023-10337-7)
- The FTC staff report "Bringing Dark Patterns to Light" (September 2022) covers e-commerce, cookie banners, children's apps and subscription sales. [S] — [FTC staff report PDF](https://www.ftc.gov/system/files/ftc_gov/pdf/P214800%20Dark%20Patterns%20Report%209.14.2022%20-%20FINAL.pdf)
- A commissioner's statement accompanying the report (a commissioner's view, not a staff finding) points to "endless treadmill" gaming features as manipulative design aimed at children and teens. [S] — [FTC: statement on dark patterns](https://www.ftc.gov/system/files/ftc_gov/pdf/rks-statement-dark-patterns.pdf)
- In its 2025 guidance on the HoYoverse (Genshin Impact) settlement, the FTC alleged confusing virtual-currency systems exchanged for loot boxes and deception about the low odds of desirable prizes. [S] — [FTC business blog, January 2025](https://ftc.gov/business-guidance/blog/2025/01/level-tips-businesses-ftcs-settlement-genshin-impact-developer-hoyoverse)
- The UK CMA's "Online Choice Architecture" discussion paper (CMA155, April 2022) and evidence review set out 21 practices grouped as choice structure, choice information and choice pressure; it notes scarcity cues can exploit attention, and the CMA has written to online businesses about urgency claims. A commentary reports the CMA's view that making consumers aware is not always enough to protect them. [S] — [CMA discussion paper](https://assets.publishing.service.gov.uk/media/624c27c68fa8f527710aaf58/Online_choice_architecture_discussion_paper.pdf); [CMA evidence review](https://gov.uk/government/publications/online-choice-architecture-how-digital-design-can-harm-competition-and-consumers/evidence-review-of-online-choice-architecture-and-consumer-and-competition-harm)
- Duolingo's Energy system (2025) replaced Hearts: free users start with 25 energy units that drain with every exercise, so a perfect lesson still costs energy; unlimited energy is a subscriber perk. Duolingo says Energy helps more learners finish lessons. [S][V for Duolingo's claim] — [Duolingo blog: Energy](https://blog.duolingo.com/duolingo-energy/); [Android Authority](https://www.androidauthority.com/quitting-duolingo-energy-system-3599842/)
- Reaction: critics call it "manufactured difficulty" that penalises accurate learners and exists to push subscriptions; petitions asked for its removal; some reviewers say the limit keeps them focused. [S][A] — [UX Collective](https://uxdesign.cc/duolingos-small-ui-switch-that-changes-everything-fae257203633); [Change.org petition](https://www.change.org/p/duolingo-hearts-not-energy); [PCWorld](https://www.pcworld.com/article/2924235/duolingo-got-easier-when-i-paid-for-it-that-was-the-problem.html)
- Duolingo streak experiments: offering the Streak Wager raised retention significantly at day 1, 7 and 14, with day 7 the largest at +14%; separating the daily goal from the streak raised day-14 retention by 3.3%, daily active learners by 1%, and the share of daily learners on a streak by 10.5% within 20 days (relative changes). Duolingo later allowed two Streak Freezes to be equipped. These are retention measures, not learning measures. [S][V] — [Duolingo: How streaks keep learners committed](https://making.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals); [Duolingo blog: Improving the streak](https://blog.duolingo.com/improving-the-streak)
- One long-term user's review called Duolingo's constant repetition tiresome and wished for a version without the engagement features. [S][A] — [daverupert.com](https://daverupert.com/2024/02/duolingo/)
- Leaderboard evidence is mixed: a 2025 chapter citing Bai et al. (2021) says a higher position motivates on public boards, while anonymous boards relate to better cognitive outcomes. [S] — [SAGE Open 2026 article](https://journals.sagepub.com/doi/10.1177/21582440261421375)

### Inferences
- Every objection in the regulatory sources depends on money, hidden odds or pressure on a purchase. An offline, free, single-player app can use chance for colour without the harm, but the project's own rule ("every number the player is affected by must appear in a ledger") implies any random reward should show its odds and never be the only route to anything.
- Energy and hearts ration practice. In a study app that has no revenue reason, rationing practice is pure cost; Quizlet's time penalty and a simple "round over, here is what you missed" achieve the same tension.
- Streak evidence from Duolingo measures return visits, not learning. The app already counts a streak and has a holiday mode (`seclusion`); a humane streak follows from that: forgiving, pausable, never phrased as loss or guilt.
- For the sect layer: the project rule "the sect must not depend on study" extends naturally to games. A game may add the same kind of bonus study adds (Master qi, insight, mood) but should be capped per day and must not gate progress, or play becomes a chore and the "endless treadmill" critique applies.
- Safe reward set for build planning: per-game personal best (speed and accuracy shown separately), a session summary of items recovered from "missed today", a visible daily cap with an explicit "done for today" state, and small capped sect bonuses.

### Gaps
- Hanus & Fox (2015) was not retrieved; its reported negative effect of badges and leaderboards on motivation is unverified here.
- No study retrieved comparing personal-best or mastery feedback against points or leaderboards.
- The FTC staff report's text was not opened: whether it discusses loot boxes or streaks directly is unconfirmed (search results suggest it does not).
- UK loot-box guidance, the EU dark-patterns study, the Deceptive Design pattern library and Eyal's "Hooked" (and its critiques) were not retrieved.
- No evidence found on streak freezes' effect on learning or wellbeing, only vendor retention figures.
- Nielsen Norman Group material on gamification was not retrieved.

## 6. Session design: micro-sessions, pacing, stop cues, caps

### Takeaway
Very little directly relevant evidence was retrieved. What exists says learners are most likely to quit in the first ten questions when material is hard, that item count per round in shipping products is small (six pairs in Quizlet Match), and that Anki warns against making extra early practice a habit.

### Cited Findings
- Early drop-off depends on difficulty: survival after 10 answers was ordered by how easy the condition was; by 150 answers the conditions were similar, with slightly better results for harder questions, and the return rate rose with difficulty. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- That system asks learners "How difficult are the questions?" (Too Easy / Appropriate / Too Difficult) after 30 answers. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- Quizlet Match is six pairs per game; larger sets take several games. [S][V] — [Quizlet help](https://help.quizlet.com/hc/en-au/articles/360030841732-Studying-on-Quizlet)
- Memrise Speed Review ends on three lost hearts. [S][V] — [Memrise help](https://memrise.zendesk.com/hc/en-us/articles/360015887997-What-is-Speed-Review)
- Anki: review-ahead "is not appropriate for repeated use". [F] — [Anki manual: Filtered decks](https://docs.ankiweb.net/filtered-decks.html)
- Jansen et al. (2013), as reported: easier practice led to more problems solved, and that volume mediated the learning gain. [F, as reported in] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- A commissioner's FTC statement names "endless treadmill" features as manipulative. [S] — [FTC statement](https://www.ftc.gov/system/files/ftc_gov/pdf/rks-statement-dark-patterns.pdf)

### Inferences
- Start each round easy and ramp: the first ten items decide whether the learner stays, and difficulty costs most there.
- Rounds of roughly 6–12 items give a 1–3 minute unit consistent with shipping products; this length is a product convention, not a research finding.
- Build a stop cue into the game: a round ends on a summary screen with no auto-start, the pool is finite ("today's misses: 0 left"), and a daily cap on rewarded rounds makes "one more round" a free choice rather than a paid pull. Unrewarded play can stay unlimited, as in WaniKani.
- A single in-app difficulty question after about 30 answers is a cheap calibration signal for a one-user app.

### Gaps
- No evidence retrieved on optimal session length, fatigue within study sessions, or where learners drop off in commercial SRS apps.
- No research retrieved on stop cues or daily caps in learning software specifically.
- The claim that 1–3 minute micro-sessions aid learning (as opposed to retention metrics) is unsupported by anything found.

## 7. Game feel on a web page with no assets, and accessibility

### Takeaway
The evidence that "juice" improves performance is weak (the one tile-matching experiment found no significant difference), so polish should be modest, optional and never a substitute for clear feedback; timing must be adjustable or switchable off to meet WCAG 2.2.1.

### Cited Findings
- Juul & Begy (2016), "Good Feedback for Bad Players?", tested a tile-matching game in juicy and non-juicy versions and found no significant differences; later authors note it did not use standardised measures of player experience. [S] — [Hicks et al. 2019, as summarised](https://unpaywall.org/10.1145%2F3311350.3347171); [Aalborg thesis discussing the study](https://projekter.aau.dk/projekter/files/260041471/MASTER_of_Juiciness__1_.pdf)
- Hicks et al. (2019), "Juicy Game Design: Understanding the Impact of Visual Embellishments on Player Experience": two studies (40 participants on two research games; 32 on Quake 3 Arena). Results concern player experience, not performance. An earlier framework paper drew on a survey of 17 developers. [S] — [Hicks et al. 2019](https://unpaywall.org/10.1145%2F3311350.3347171); [Good Game Feel framework, DiGRA](https://dl.digra.org/index.php/dl/article/view/936)
- WCAG 2.2 Success Criterion 2.2.1 Timing Adjustable (Level A): for each time limit, at least one of: the user can turn it off before encountering it; adjust it "over a wide range that is at least ten times the length of the default setting"; be warned and given "at least 20 seconds to extend the time limit with a simple action"; or an exception applies (real-time event; "the time limit is essential and extending it would invalidate the activity"; longer than 20 hours). [F] — [W3C: Understanding SC 2.2.1](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)
- The Understanding document does not mention games; on tests it notes that where user control would invalidate the outcome, a third party can control time limits (for example, double time on a test). [F] — [W3C: Understanding SC 2.2.1](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)
- A learner criticised Match Madness's time pressure as ableist. [S][A] — [Teissler blog](https://teissler.micro.blog/2023/02/07/085233.html)
- Math Garden shows the deadline in the interface and ties scoring to it. [F, as reported in] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)

### Inferences
- A practice game in a study app does not obviously qualify for the "essential" exception, so the conservative reading is: every timed game ships with an untimed mode chosen before play, plus a timer-scale setting. An untimed mode can still score accuracy and streak-within-round.
- Because juice has not been shown to improve performance, spend the effort on feedback that carries information: what was right, what the right answer was, how fast. CSS transitions and the Web Audio API are enough for an asset-free page and keep the app offline; this is an engineering inference, not a cited finding.
- Feedback should never rely on colour alone (pair it with an icon and a word), and animation should be reduced or removed when the user's system asks for reduced motion. These follow WCAG's use-of-colour and motion criteria, which were not opened this session (see Gaps).
- The project constraint applies: the owner prefers the painted lantern-night palette and rejected CSS-drawn markers, so game feedback should use the existing palette and typography rather than new bright vector shapes.

### Gaps
- Swink's "Game Feel", the "Juice it or lose it" talk, Schell and Koster were not retrieved; nothing is attributed to them.
- WCAG criteria for use of colour (1.4.1), animation from interactions (2.3.3), target size (2.5.8) and keyboard (2.1.1), and the `prefers-reduced-motion` media query documentation, were not opened; exact thresholds (for example minimum target size in CSS pixels) are not stated here and must be looked up.
- No performance results were found for Hicks et al.; whether juice affects learning in educational games is unanswered by what was retrieved.

## 8. Measuring whether a minigame helps, with one user

### Takeaway
Published in-product experiments are population A/B tests measuring retention or engagement, which a one-user offline app cannot reproduce; the workable substitute is a within-learner comparison in which the app randomly withholds some eligible items from games and later compares first-try accuracy on their scheduled reviews.

### Cited Findings
- Pelánek et al. ran randomised trials assigning learners to conditions and measured both engagement (survival after 10 and 150 answers, return rate, subjective difficulty rating) and learning (learning curves on reference questions), with explicit warnings that attrition bias complicates the learning comparison. Datasets are public. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- To measure learning they inserted open "reference" questions about a randomly chosen item, excluded from the adaptive logic. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)
- Duolingo's published experiments report retention and activity (for example +14% day-7 retention from the Streak Wager), not learning outcomes. [S][V] — [Duolingo: How streaks keep learners committed](https://making.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals)
- Half-life regression was evaluated on predicting recall and released with data and code. [S] — [ACL Anthology P16-1174](https://aclanthology.org/P16-1174/); [GitHub](https://www.github.com/duolingo/halflife-regression)
- Overlearning gains shrink sharply after the first week, so a measurement taken soon after play overstates the benefit. [S] — [Rohrer et al. 2005](https://digitalcommons.usf.edu/psy_facpub/1772/)
- Response time on a correct answer predicts the next answer's correctness (95% down to about 80%). [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)

### Inferences
- Within-learner, item-level randomisation is the alternative to A/B: when the game builds its pool, hold back a random fraction of eligible items (for example one in four) as controls. Later, compare first-try accuracy on the next *scheduled* review of played and held-back items. The unit of randomisation is the item, so one user is enough.
- Guard against the obvious confounds: compare only items that were eligible at the same time (same pool, same day); stratify or match on FSRS retrievability at the time of the scheduled review, since items seen in a game were "seen" more recently; and look only at reviews at least a week after play, given the fade found by Rohrer et al.
- Secondary measures available offline: lapse rate over the following month for played versus held-back items; response time on scheduled reviews; and whether "today's misses" that were replayed are more often correct at their next review than misses that were not.
- Be honest in the UI about power: with one learner and a few hundred items the comparison is noisy. Show counts alongside percentages and call the result an indication.
- A game log kept separate from the review log (item id, time, format, correct, latency, whether held back) is the only data needed, and it never touches FSRS.

### Gaps
- No published single-subject or within-learner evaluation of a study-app minigame was found; the design above is inferred.
- No Duolingo report was found that measures the learning effect of Match Madness or any timed mode.
- The Settles & Meeder in-product experiment figures were not verified (see section 1).

## 9. Applying the same integration to IT-certificate study

### Takeaway
No source was retrieved on games for certification study specifically; the fact-practice research transfers directly to factual associations, the arithmetic-fluency research (Math Garden) transfers to procedures, and nothing found supports speed games for scenario judgement.

### Cited Findings
- Elo-based adaptive practice has been deployed for factual domains beyond geography: anatomy for medical students, driving-licence test practice, grammar, vocabulary. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Pelánek names "company vocational training" as a setting where Elo is attractive because expert-built systems are not feasible. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- For basic arithmetic, response time is "an important indicator of knowledge", and Math Garden and MatMat use Elo extensions that include it. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- The paper cautions that more complex domains, with prerequisite relations among skills, need more involved student models or a novel extension. [F] — [Pelánek 2016](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf)
- Elo predicted exam outcomes about as well as logistic regression on a medical training platform. [S] — [arXiv 2403.07908](https://arxiv.org/html/2403.07908v1)
- Overlearning showed no retention benefit for mathematics in a related study. [S] — [ERIC ED505637](https://files.eric.ed.gov/fulltext/ED505637.pdf)
- Transfer depends on response congruency and elaborated retrieval practice (Pan & Rickard, 2018). [S] — [Pan & Rickard 2018](https://sc-pan.github.io/pdf/PR_2018.pdf)
- Adaptive, confusable distractors improved learning over random ones. [F] — [Pelánek et al. 2017, UMUAI](https://www.fi.muni.cz/~xpelanek/publications/umuai-adaptive-practice.pdf)

### Inferences
- **Factual associations (port ↔ protocol, acronym ↔ meaning):** the same game as vocabulary. Matching and timed recall both fit; distractors should be the confusable neighbours (for example ports the learner has previously mixed up), which the evidence says matters more than which target is picked.
- **Procedures (subnetting):** generated problems, as the app's `drills.py` already does, so there is no fixed item to schedule and no first-answer rule to protect. Here speed is a legitimate measure, on the Math Garden model, with an Elo-style rating per problem type (prefix length, question kind) instead of per item. The mathematics overlearning result suggests short spaced bouts, not long single sessions.
- **Scenario judgement ("most correct answer" items):** a speed game conflicts with the reading these stems need, and the app's courses are deliberately harder than the exam. If gamified at all, use untimed formats that add elaboration, such as sorting options from best to worst or matching each wrong option to why it is wrong, drawing on the per-option explanations the packs already carry. This is inference; no evidence was found either way.
- Scenario items are few and memorable, so replaying them in a game risks the learner recalling the answer letter. Keep them out of game pools, or build game prompts from their underlying facts instead.

### Gaps
- No research or product precedent was retrieved on minigames for IT-certification study (ports, subnetting, scenario questions).
- No evidence found on whether time pressure harms or helps scenario-judgement items.

## Method note

About 27 search and fetch calls were used. Two papers were read in full text from the authors' copies (Pelánek 2016; Pelánek et al. 2017), along with the Anki manual page, the W3C Understanding page for 2.2.1 and Duolingo's practice-modes post. Everything else is marked [S] and comes from search summaries. Three pages could not be opened (WaniKani knowledge base 404, Memrise help 403, and no attempt was made on the FTC and CMA PDFs).
