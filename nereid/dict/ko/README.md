# Korean → English dictionary

`ko_en.tsv.gz` is the offline dictionary the reader looks Korean words up in
(gzip of a UTF-8 text file, one entry per line, tab-separated, sorted):

    L <tab> lemma <tab> gloss <tab> romanisation           (32,750 lines)
    F <tab> form  <tab> lemma[|lemma]                       (321,173 lines: conjugated verb and
                                                             adjective forms, contractions)
    P <tab> headword                                        set phrases and interjections
                                                             (감사합니다): read whole, not as a verb form

About 1.8 MB gzipped.

**Source:** English Wiktionary, by the Wiktionary contributors, as extracted by
wiktextract and published by kaikki.org:
https://kaikki.org/dictionary/Korean/kaikki.org-dictionary-Korean.jsonl
(file dated 30 October 2026, fetched 26 November 2026).

**Licence:** Creative Commons Attribution-ShareAlike 4.0 International
(CC BY-SA 4.0), https://creativecommons.org/licenses/by-sa/4.0/ (Wiktionary
text is also available under the GFDL). `ko_en.tsv.gz` is distributed under
that licence, not under the rest of this repository's terms: you may share and
adapt it with attribution, and anything you build from it must carry the same
licence. The reader shows the credit line with every result.

The gloss is one section per Wiktionary entry, so each homograph shows: 눈 is
`noun: eye … | noun: snow | noun: bud`. Kaikki has no frequencies, so a short
curated list (`KO_FIRST` in the build script, ~80 words) puts the everyday
homograph first (시장: market, mayor, hunger; 네: yes before four; 저: I before
that); dialect-only homographs (시장 "now", Hamgyong) are dropped beside a
standard one.

**How it was built:** `python scripts/build_dict_kaikki.py ko` streams the
JSONL (about 210 MB) line by line, never storing it, and keeps:

- Hangul headwords only (hanja-only entries are dropped; the reader looks up
  Hangul), up to 4 senses for the first entry and 2 for each other, trimmed as
  for French;
- the romanisation from the entry's `romanization` form (Wiktionary's Revised
  Romanization); where an entry has none, `lexicon/ko.py`'s rule-based
  romaniser fills it in (it agrees with every `rom` and `ex_rom` in the Korean
  course);
- the conjugation tables Wiktionary gives for verbs and adjectives (먹었어요 →
  먹다, 들어요 → 듣다|들다) as `F` lines;
- place names (서울, 한국, 미국); people's names are dropped.

**Known gaps:** the form table only covers verbs that have a conjugation table
on Wiktionary, and only the forms in it; everything else is reached by the
particle and ending rules in `lexicon/ko.py`, which can be wrong on
homographs (삽니다 is 사다 "buy" first, 살다 "live" under "Also"; 할, 갈, 볼
are read as verbs, not the nouns "tenth", "reed", "cheek"). No frequency data
beyond the curated homograph list. Personal names (민수)
are not in it. Glosses are Wiktionary's. Many 하다 / 되다 / 드리다 verbs have
only their noun here (취직, 지연, 부탁): the lookup reads the verb as that noun
and says so. Wiktionary's romanisation seldom writes an added n (집안일
*jibanil*, 지하철역 *jihacheoryeok*): for the compounds in the romaniser's word
lists the lookup shows the romaniser's (*jibannil*, *jihacheollyeok*), which is
what the course teaches.

## `core_ko_en.tsv`: our own glosses

`core_ko_en.tsv` (`L <tab> word <tab> gloss`, under two hundred and fifty
lines, our own, under this repository's terms, not Wiktionary's) holds words
the Korean courses use that `ko_en.tsv.gz` has no entry for and no rule
reaches: 분실물, 인분, 기차표, 여쭤보다 …, and from C1 the words of its themes
(금리, 안보, 정체성, 유언장, 절충안 …) and of its grammar (둥 of -는 둥 마는 둥,
십상 of -기 십상이다, 나위 of -(으)ㄹ 나위도 없다, 그지없다); after them, the common
modern words of the Korean stories on the starter shelf that the data lacks
(즈음, 어느덧, 다시금, 괴상하다, 하염없다, 방바닥, 읍내, 한몫 …); and last the
words a rule reached wrongly because the data lacks them, each found by reading
the lookup's answer in its sentence: a compound that does not mean its parts
(빌려주다 "to lend" is no 빌리다 "borrow" + 주다; 쳐들다, 물러가다, 자아내다),
a word that looks like a shorter one with an ending or a particle (원고지,
진단서, 육아, 아무거나, 열두, 흘기다, 세들다), a 하다 adjective whose root is
another noun's spelling (초연하다, 심상하다, 멍멍하다, 유심히). Never a name, a
dialect word or a one-off sound word. The lookup shows such a gloss with the
source "Core". Rules for an `L` line: only a word the data does not have (a
test refuses a second opinion on a headword), written in the dictionary form,
with a gloss that agrees with the course item that teaches the word (for a
shelf word, with how the stories use it).

The few `S <tab> word <tab> gloss` lines at the end are the other case: a word
the data **has**, but only in a sense a learner seldom meets, so that the card
was wrong for the everyday word (기생 only as "parasitism", 너 only as "four",
애 only as "anxiety", 밤새 only as "a nocturnal bird"). The `S` gloss is the
missing sense, shown first, with the data's own after it; a test holds that
every `S` word is a headword of the data, that there are at most ten, and that
both senses show.

The file is read by `lookup` and so by the headword search; the English →
Korean search goes through the Wiktionary glosses only. `ko_en.tsv.gz` itself
is never edited by hand: it is rebuilt by the script.

**What the rules do when they are not sure.** A reading that is only a guess
has a grammar note that begins "a guess:" and is `weak`, so the hit rate does
not count it: a compound noun the data does not list (연못가 = 연못 + 가), a
noun after 금- / 은- / 쇠- / 맨-, the copula with its 이 left out (편지고), a
compound verb on a form two verbs share (걸어 = 걷다 or 걸다), an adverb in -히
read as a noun. Checked on every word of the courses and the shelf that the
shelf's rules newly read (1,076), these were wrong more than one time in
twenty with nothing in the word to tell which; the other rules were kept to
where they hold (서 for 에서 only after a word for a place, the vocative 아 only
after a word one calls someone by, a letter for a name only before a title)
and a word they still misread is left unanswered. On the Korean shelf 90.3% of
word tokens get a sure answer, 90.8% with the guesses.

Your own entries live in the state file, not here.
