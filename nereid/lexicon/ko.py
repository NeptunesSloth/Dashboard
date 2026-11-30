"""Korean -> English lookup (data: ``nereid/dict/ko/``; English Wiktionary via kaikki.org, CC BY-SA 4.0).

Korean is written in eojeol: a word with its particles and endings attached, spaces between. ``lookup`` takes
one eojeol back to a dictionary entry the way a learner would:

* **particles** come off the end of a noun (학교에서 -> 학교 + 에서), longest first and up to three stacked
  (친구들에게는), each checked against the batchim it needs (은 after a consonant, 는 after a vowel);
  the copula (이에요, 예요, 입니다 ...) is treated the same way, and so is 님 after a title (부장님께서는);
* **verb and adjective endings** come off a stem, which is then given its dictionary form in -다: polite,
  formal, past, honorific, future and connective endings (먹었어요 -> 먹다, "past polite"), 하다 verbs
  (공부했습니다 -> 공부하다), contracted vowels (가요, 봐요, 줘요, 해요, 돼요) and the common irregular
  verbs (ㅂ 더워요 -> 덥다, ㄷ 들어요 -> 듣다 or 들다, ㅡ 써요 -> 쓰다, 르 몰라요 -> 모르다, ㅅ 나아요 -> 낫다,
  ㅎ 그래요 -> 그렇다, ㄹ 삽니다 -> 살다); the endings of the B1 course too: reported speech (간다고, 가냐고,
  가라고, 가자고, and short 간대요, 가냬요, 가래요, 가재요), -거든요, -(으)면서, -(으)ㄴ가 / -나 (보다),
  -(으)ㄹ게, -(으)ㄹ래, -더라고요, -던데요, -잖아요; and of B2 and C1 (-고자, -는데도, -느니, -다니(까요), -더라(도),
  -기는커녕, -(으)ㄴ/는다면, -거니와, -(으)ㄹ지언정, -(으)ㄴ들, -노라면, -건만, -다시피, -(으)므로, -되, -고서야 ...),
  with the particles of those levels (-(이)야말로, -치고, -(이)나마, -(이)라도, 그건 = 그거 + ㄴ);
* and of the older written style of the shelf's stories (1920s-30s, in modern spelling) and the speech in them:
  -(으)나 "but", -느냐 / -더냐, -다는 / -단 / -다네 / -답니다, -구나, -구려, -노라, -(으)리라, -(으)랴, -(으)련만,
  -(으)ㄹ는지, -소, -(으)매 ..., before which -겠-, the past and the past perfect -었었- come off as well (되었냐는,
  하였었다, 남았겠니); the 하였- of written Korean is 하다 (하였다, 하였으나), never the rare 하이다;
* the copula 이다 after a noun in any of its forms, its 이 often left out after a vowel (사람이었었다, 웬일이냐,
  목소리다 = 목소리이다, 처녀였었다, 말야 = 말이야), and the particles of that style: 서 for 에서 after a word for a
  place (어디서, 시골서), the vocative after a word one calls someone by (이놈아, 천사여), -(이)며, and the suffixes
  -짜리, -적, -꾼, -네;
* a verb with another after its -아/어 form, written as one word (소스라쳐버린다 -> 소스라치다 + -아/어 버리다,
  지내온, 해본, 덮어줍니다, 붙어있어요), and an adverb in -히 / -이 by the adjective it is made from (부지런히 ->
  부지런하다, 소리없이 -> 소리 + 없다);
* a word nothing above reaches is tried once more as a modern reader would read it, and the result says so (its
  ``modern``, and "read as …"): the spelling before 1988 (기쁘겠읍니까 -> 기쁘겠습니까, 세째 -> 셋째, 웃- -> 윗-,
  곱배기 -> 곱빼기; 가까와 needs none, -와 being the ㅂ irregular's), and the spoken -구 / -두 / -루 for -고 / -도 /
  -로 where that ending or particle comes out (끊구, 걱정두, 어디루; 열두 is twelve). Today's own short forms are
  written out the same way, with no ``modern``: 하 contracted (똑똑치 = 똑똑하지, 탈출케 = 탈출하게, 생각지 =
  생각하지), 텐데 = 터인데, an adverb said twice (자꾸자꾸), 크디큰, the old-fashioned 그려 after an ending
  (갑시다그려). Then a letter standing for a name before a title (B사감이), a number given as a round one (칠팔십);
* **a reading that is only a guess says so**: its grammar note begins "a guess:" and the result is ``weak`` (``GUESS``).
  These are the readings that a check of every newly read word of the shelf and the courses found wrong more than
  about one time in twenty, with nothing in the word to tell right from wrong: a compound noun the data does not list
  (연못가 = 연못 + 가; 복사꽃 was read as a copy) or a noun after 금-, 은-, 쇠-, 맨- (금모래; 금학기 is no gold), the
  copula with its 이 left out before anything but 였 / 야 / the plain 다 (편지고; 원고지 is paper), a compound verb on
  a form two verbs share (걸어 = 걷다 or 걸다), an adverb in -히 read as a noun (경멸히; 유심히 is no SIM card);
* a 하다, 되다, 드리다, 받다 or 시키다 verb (or a 스럽다 adjective) the data lacks is read as its noun (취직하다,
  지연됐어요, 부탁드립니다, 상속받으면), and so is one in 없다, 있다, 같다 or 답다 (소리없이, 흥미있게, 처녀다운);
  a -아/어지다 verb it lacks, as the verb it is made on (따뜻해져요 -> 따뜻하다);
* every analysis that reaches a real entry is ranked by how much it had to assume; the best is the answer,
  the next ones are listed under "also".

A word of the courses, or a common word of the shelf's stories, that the data has no entry for, and no rule
reaches (or a rule reaches wrongly: 빌려주다 is "to lend", 쳐들다 "to lift"), has our own gloss in
``dict/ko/core_ko_en.tsv`` (src "core"); so have, before the data's own sense, a few words it has only in another
sense (기생, 너). A word a rule misreads and nothing can tell it so is left unanswered (``_UNREAD``).

All of this is done on Hangul jamo by Unicode arithmetic (a syllable is 0xAC00 + (initial*21 + vowel)*28 +
final). ``romanise`` gives Revised Romanization of the standard pronunciation (liaison, nasalisation, aspiration,
ㄹ assimilation, palatalisation, the double finals), for headwords the data has no romanisation for and for the
tapped word itself; what cannot be read off the spelling (ㄴ-insertion, 판단력 pandannyeok, 첫인상 cheodinsang) is
in short word lists.
"""
from __future__ import annotations

import re
from functools import lru_cache

from . import generic_norm, kaikki, simple_segment

LANG, NAME, SPEECH = "ko", "Korean", "ko-KR"
CREDIT = "Source: English Wiktionary (CC BY-SA 4.0), Wiktionary contributors, via kaikki.org."

# ---------------------------------------------------------------------------
# jamo
# ---------------------------------------------------------------------------
L_J = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
V_J = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
T_J = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ",
       "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
_BASE = 0xAC00


def is_syl(ch: str) -> bool:
    return len(ch) == 1 and 0xAC00 <= ord(ch) <= 0xD7A3


def jamo(ch: str) -> tuple[str, str, str]:
    """A syllable as (initial, vowel, final) compatibility jamo; final is "" when there is none."""
    n = ord(ch) - _BASE
    return L_J[n // 588], V_J[(n % 588) // 28], T_J[n % 28]


def syl(lead: str, vowel: str, final: str = "") -> str:
    return chr(_BASE + (L_J.index(lead) * 21 + V_J.index(vowel)) * 28 + T_J.index(final))


def final(ch: str) -> str:
    return jamo(ch)[2] if is_syl(ch) else ""


def with_final(ch: str, f: str) -> str:
    lead, v, _ = jamo(ch)
    return syl(lead, v, f)


def with_vowel(ch: str, v: str) -> str:
    lead, _, f = jamo(ch)
    return syl(lead, v, f)


def hangul(s: str) -> bool:
    return bool(s) and all(is_syl(c) for c in s)


# ---------------------------------------------------------------------------
# Revised Romanization
# ---------------------------------------------------------------------------
_INI = dict(zip(L_J, ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]))
_VOW = dict(zip(V_J, ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi",
                      "yu", "eu", "ui", "i"]))
# a final as it sounds before a pause or a consonant: its representative sound
_REP = {"": "", "ㄱ": "ㄱ", "ㄲ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ", "ㅋ": "ㄱ", "ㄴ": "ㄴ", "ㄵ": "ㄴ", "ㄶ": "ㄴ",
        "ㄷ": "ㄷ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ", "ㄹ": "ㄹ", "ㄼ": "ㄹ",
        "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ", "ㅁ": "ㅁ", "ㄻ": "ㅁ", "ㅂ": "ㅂ", "ㅍ": "ㅂ", "ㅄ": "ㅂ", "ㄿ": "ㅂ", "ㅇ": "ㅇ"}
_FIN = {"": "", "ㄱ": "k", "ㄴ": "n", "ㄷ": "t", "ㄹ": "l", "ㅁ": "m", "ㅂ": "p", "ㅇ": "ng"}
# before a vowel a final moves over: (what stays, what moves)
_SPLIT = {"ㄳ": ("ㄱ", "ㅅ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("", "ㄴ"), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"), "ㄼ": ("ㄹ", "ㅂ"),
          "ㄽ": ("ㄹ", "ㅅ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅀ": ("", "ㄹ"), "ㅄ": ("ㅂ", "ㅅ"), "ㅎ": ("", ""),
          "ㅇ": ("ㅇ", "ㅇ")}
_ASP = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}


# The words in the four lists below are said in a way their spelling does not give. Each is a fact about that
# word, not a rule of spelling, so the words are listed: {compound: the syllable that changes}.

# ㄴ-insertion (표준 발음법 29): in some compounds a second part that begins with i or y is said with an added n,
# which then follows the usual rules (알약 al-lyak, 색연필 saeng-nyeon-pil, 꽃잎 kkon-nip): the syllable the n is
# added to. These hold wherever the compound stands in a word (십육 in 이십육, 장염 in 위장염).
_N_INSERT = {
    "알약": 1, "물약": 1, "내복약": 2, "소독약": 2, "구급약": 2, "두통약": 2, "서울역": 2, "지하철역": 3, "전철역": 2,
    "종착역": 2, "부산역": 2, "강남역": 2, "시청역": 2, "색연필": 1, "한여름": 1, "늦여름": 1, "첫여름": 1, "꽃잎": 1,
    "깻잎": 1, "나뭇잎": 2, "풀잎": 1, "솔잎": 1, "단풍잎": 2, "은행잎": 2, "솜이불": 1, "홑이불": 1, "식용유": 2,
    "찻잎": 1, "휘발유": 2, "윤활유": 2, "영업용": 2, "눈요기": 1, "물엿": 1, "옛날이야기": 2, "옛이야기": 1, "낯익": 1,
    "짓이기": 1, "일일이": 1, "올여름": 1, "신혼여행": 2, "남존여비": 2, "직행열차": 2, "급행열차": 2, "백분율": 2,
    "불문율": 2, "태평양": 2, "장염": 1, "관절염": 2, "십육": 1, "열여섯": 1, "열여덟": 1, "스물여섯": 2,
    "스물여덟": 2, "서른여섯": 2, "서른여덟": 2,
}
# ... and these only where the compound begins the word, because their second part is spelled like something that
# follows any noun: 일 "will be" and 입니다 (the copula), the polite 요. 마지막일 is 마지막 + 일 (majimagil), not
# 막일; 농담요 is 농담 + 요, not 담요. Not listed at all, since the other reading is the commoner one: 큰일
# (keunil, "a serious matter"), 밤일, 낮일.
_N_INSERT_START = {"담요": 1, "한입": 1, "맨입": 1, "볼일": 1, "막일": 1, "집안일": 2, "부엌일": 2, "밭일": 1,
                   "바깥일": 2, "앞일": 1, "뒷일": 1, "옛일": 1, "훗일": 1, "허드렛일": 3, "나랏일": 2}
# Sino-Korean ㄴ + ㄹ is ll (신라 silla, 연락 yeollak), but nn where a one-syllable ending in ㄹ (력 량 란 로 료 론 령
# 례 류) is added to a word that stands by itself (표준 발음법 20, 다만): the syllable whose ㄹ is said ㄴ. Which
# words do this cannot be read off the spelling (신선로 is sinseollo, 대관령 daegwallyeong).
_NN = {"판단력": 2, "결단력": 2, "생산력": 2, "정신력": 2, "표현력": 2, "추진력": 2, "공권력": 2, "생산량": 2, "발전량": 2,
       "주문량": 2, "의견란": 2, "구인란": 2, "임진란": 2, "등산로": 2, "횡단로": 2, "신문로": 2, "입원료": 2, "출연료": 2,
       "보관료": 2, "향신료": 2, "이원론": 2, "음운론": 2, "무신론": 2, "유신론": 2, "범신론": 2, "동원령": 2, "상견례": 2,
       "구근류": 2}
# A final before a second part that begins with a vowel and is a word in itself (표준 발음법 15): the final is first
# reduced to the sound it has at the end of a word, and that sound moves over: 첫인상 cheot + insang = cheodinsang,
# 겉옷 geodot. The syllable whose final it is; looked for at the start of a word. (Before 없다 it is a rule, below.)
# 맛있다 and 멋있다 are left as the course writes them (masitda, meositda: the standard allows both), and nothing is
# done across a space: 옷 안 is said od an and written ot an, as every other pair of words is (몇 월 myeot wol).
_LINK = {"첫인상": 0, "첫인사": 0, "첫아이": 0, "첫아들": 0, "겉옷": 0, "윗옷": 0, "웃옷": 0, "웃어른": 0, "헛웃음": 0,
         "값어치": 0, "값있": 0, "뜻있": 0, "곧이어": 0}
# Verb and adjective stems that end in ㄺ or ㄼ, by their last syllable. A noun in ㄺ / ㄼ ends in another one
# (닭, 흙, 칡, 삵, 기슭; 여덟), so the syllable tells the two apart.
_LG_STEM = frozenset("갉굵긁낡늙맑묽밝붉얽옭읽")
_LB_STEM = frozenset("넓떫밟섧얇엷짧")


def _listed(w: str, words: dict[str, int], start: bool = False):
    """The place in ``w`` of the marked syllable of each listed compound it holds (or, ``start``, begins with)."""
    for word, at in words.items():
        k = (0 if w.startswith(word) else -1) if start else w.find(word)
        if k >= 0:
            yield k + at


def _syllables(w: str) -> list[list[str]]:
    """``w`` as [initial, vowel, final] per syllable, after the changes that belong to a word, not to its letters."""
    sy = [list(jamo(c)) for c in w]
    for i in (*_listed(w, _N_INSERT), *_listed(w, _N_INSERT_START, True)):
        if sy[i][0] == "ㅇ" and w[i:i + 2] != "입니":           # 한입 a mouthful; 한 + 입니다 is not it
            sy[i][0] = "ㄴ"
    for i in _listed(w, _NN):
        if sy[i][0] == "ㄹ":
            sy[i][0] = "ㄴ"
    # 없다 is always a word in itself, so the same holds before every 없: 맛없다 madeopda, 끝없이 kkeudeopsi,
    # 값없다 gabeopda (a final that is already its own end sound moves as it is: 상관없다 sanggwaneopda)
    for i in {*_listed(w, _LINK, True), *(i for i in range(len(w) - 1) if w[i + 1] == "없")}:
        f = sy[i][2]
        if f and sy[i + 1][0] == "ㅇ" and _REP[f] != "ㅇ" and f not in ("ㅎ", "ㄶ", "ㅀ"):
            sy[i + 1][0], sy[i][2] = _REP[f], ""
    for i, c in enumerate(w):
        # 표준 발음법 10: 밟 is said 밥 before a consonant (밟다 bapda, 밟는 bamneun), 넓 is 넙 in 넓적-, 넓죽-, 넓둥-
        if c == "밟" and (sy[i + 1][0] if i + 1 < len(sy) else "") not in ("ㅇ", "ㅎ"):
            sy[i][2] = "ㅂ"
        elif c == "넓" and w[i + 1:i + 2] in ("적", "죽", "둥"):
            sy[i][2] = "ㅂ"
    return sy


def _romanise_word(w: str) -> str:
    # 요 after a consonant (거든요, 잠깐만요, 정말요) is said with an added n or l (geodeunnyo, jeongmallyo). The course
    # writes it as it is spelled: jamkkanmanyo, geodeunyo, jeongmaryo. So 요 is never in the lists above; a test pins it.
    sy = _syllables(w)
    out = []
    for i, (lead, v, f) in enumerate(sy):
        nxt = sy[i + 1] if i + 1 < len(sy) else None
        if nxt is not None and f:
            n = nxt[0]
            if n == "ㅇ":                                    # liaison: the final moves to the next syllable
                if f in _SPLIT:
                    stay, move = _SPLIT[f]
                    f = stay
                    if move and move != "ㅇ":
                        nxt[0] = move
                else:
                    # palatalisation (표준 발음법 17): ㄷ, ㅌ before 이, and before 여 = 이 + 어: 같이 gachi, 굳이 guji,
                    # 붙여요 buchyeoyo
                    if f in ("ㄷ", "ㅌ") and nxt[1] in ("ㅣ", "ㅕ"):
                        nxt[0] = "ㅈ" if f == "ㄷ" else "ㅊ"
                    else:
                        nxt[0] = f
                    f = ""
            elif n == "ㅎ" and (f == "ㄵ" or (f == "ㄺ" and w[i] in _LG_STEM) or (f == "ㄼ" and w[i] in _LB_STEM)):
                # a stem's double final keeps its first letter, the second joins ㅎ (표준 발음법 12): 앉히다 anchida,
                # 읽히다 ilkida, 밝히다 balkida, 넓히다 neolpida, 밟히다 balpida (a noun: 닭하고 dakago)
                nxt[0] = {"ㄵ": "ㅊ", "ㄺ": "ㅋ", "ㄼ": "ㅍ"}[f]
                f = "ㄴ" if f == "ㄵ" else "ㄹ"
            elif n == "ㅎ" and _REP[f] in ("ㄱ", "ㄷ", "ㅂ") and f not in ("ㅎ", "ㄶ", "ㅀ"):
                if f == "ㄷ" and nxt[1] in ("ㅣ", "ㅕ") and nxt[2] != "ㅇ":
                    # ㄷ + the suffix 히 is 치 (표준 발음법 17): 닫히다 dachida, 닫혀요 dachyeoyo, 묻힌 muchin. The one
                    # word where ㄷ meets another 혀 is 맏형 (matyeong), told by its final ㅇ.
                    nxt[0] = "ㅊ"
                else:
                    nxt[0] = "ㅊ" if f == "ㅈ" else _ASP[_REP[f]]
                f = ""                                        # aspiration: 축하 chuka
            elif f == "ㄺ" and n == "ㄱ" and w[i] in _LG_STEM:
                # a stem's ㄺ is ㄹ before ㄱ (표준 발음법 11): 읽고 ilgo, 맑게 malge. A noun keeps ㄱ: 닭과 dakgwa
                f = "ㄹ"
            elif f in ("ㅎ", "ㄶ", "ㅀ") and n in ("ㄱ", "ㄷ", "ㅈ"):
                nxt[0] = _ASP[n]                              # 좋다 jota, 않다 anta
                f = {"ㅎ": "", "ㄶ": "ㄴ", "ㅀ": "ㄹ"}[f]
            elif f in ("ㅎ", "ㄶ", "ㅀ") and n == "ㅅ":
                nxt[0] = "ㅆ"
                f = {"ㅎ": "", "ㄶ": "ㄴ", "ㅀ": "ㄹ"}[f]
            elif f in ("ㅅ", "ㅆ") and n in ("ㅅ", "ㅆ"):
                nxt[0], f = "ㅆ", ""                          # 겠습니다 gesseumnida
            elif f == "ㅎ" and n == "ㄴ":
                f = "ㄴ"
            r = _REP[f]
            if n in ("ㄴ", "ㅁ") and nxt[0] == n:            # nasalisation: 합니다 hamnida, 국물 gungmul
                r = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}.get(r, r)
                if r == "ㄹ" and n == "ㄴ":
                    nxt[0] = "ㄹ"                            # 설날 seollal
            elif n == "ㄹ" and nxt[0] == "ㄹ":
                if r == "ㄴ":
                    r = "ㄹ"                                  # 신라 silla
                elif r in ("ㅁ", "ㅇ"):
                    nxt[0] = "ㄴ"                             # 심리 simni, 종로 jongno
                elif r in ("ㄱ", "ㄷ", "ㅂ"):
                    r = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}[r]
                    nxt[0] = "ㄴ"                             # 국립 gungnip
            f = r
        ini = "l" if (lead == "ㄹ" and out and out[-1].endswith("l")) else _INI[lead]
        out.append(ini + _VOW[v] + _FIN[_REP[f]])
    return "".join(out)


def romanise(s: str) -> str:
    """Revised Romanization of Hangul text; anything else is kept as it is."""
    if not isinstance(s, str):
        return ""
    return re.sub(r"[가-힣]+", lambda m: _romanise_word(m.group(0)), s[:400])


def _listed_word(w: str) -> bool:
    """Is ``w`` (or its beginning) one of the words the lists above say how to pronounce?"""
    return any(True for _ in (*_listed(w, _N_INSERT), *_listed(w, _N_INSERT_START, True), *_listed(w, _NN),
                              *_listed(w, _LINK, True)))


# ---------------------------------------------------------------------------
# particles (and the copula), with the batchim they follow: C after a consonant, V after a vowel, A either
# ---------------------------------------------------------------------------
PARTICLES: dict[str, tuple[str, str]] = {
    "은": ("C", "topic"), "는": ("V", "topic"), "이": ("C", "subject"), "가": ("V", "subject"),
    "을": ("C", "object"), "를": ("V", "object"), "ㄹ": ("V", "object (spoken)"),
    "과": ("C", "and / with"), "와": ("V", "and / with"), "하고": ("A", "and / with"),
    "이랑": ("C", "and / with (casual)"), "랑": ("V", "and / with (casual)"),
    "으로": ("C", "to / toward / by means of"), "로": ("VL", "to / toward / by means of"),
    "으로서": ("C", "as (a role)"), "로서": ("VL", "as (a role)"), "으로써": ("C", "by means of"), "로써": ("VL", "by means of"),
    "에": ("A", "at / in / to (place, time)"), "에서": ("A", "at / in / from (where it happens)"),
    "에게": ("A", "to (a person)"), "한테": ("A", "to (a person, casual)"), "께": ("A", "to (a person, honorific)"),
    "에게서": ("A", "from (a person)"), "한테서": ("A", "from (a person)"), "께서": ("A", "subject (honorific)"),
    "도": ("A", "also / too / even"), "만": ("A", "only"), "의": ("A", "of / 's"), "까지": ("A", "until / as far as"),
    "부터": ("A", "from / starting at"), "보다": ("A", "than"), "처럼": ("A", "like"), "같이": ("A", "like / together"),
    "마다": ("A", "every"), "밖에": ("A", "nothing but (with a negative)"), "쯤": ("A", "about / around"),
    "씩": ("A", "each / apiece"), "들": ("A", "plural"), "요": ("A", "polite"), "이요": ("C", "polite"),
    "이나": ("C", "or / as many as"), "나": ("V", "or / as many as"), "조차": ("A", "even"), "마저": ("A", "even"),
    "뿐": ("A", "only"), "대로": ("A", "according to"), "엔": ("A", "at / in (topic)"), "에선": ("A", "at / in (topic)"),
    "에다": ("A", "onto / into"), "에다가": ("A", "onto / into"), "한테는": ("A", "to (a person, topic)"),
    "께서는": ("A", "subject (honorific topic)"), "이든지": ("C", "whichever"), "든지": ("V", "whichever"),
    # the particles of B2 and C1
    "끼리": ("A", "among (ourselves / themselves), as a group (-끼리)"), "만큼": ("A", "as … as (-만큼)"),
    "이야말로": ("C", "precisely, if anything (-이야말로)"), "야말로": ("V", "precisely, if anything (-야말로)"),
    "치고": ("A", "for a …, considering it is (-치고)"), "이나마": ("C", "even if only (-이나마)"),
    "나마": ("V", "even if only (-나마)"), "이라도": ("C", "at least, even if only (-이라도)"),
    "라도": ("V", "at least, even if only (-라도)"), "커녕": ("A", "let alone, far from (-은커녕)"),
    "이란": ("C", "as for, what is called (-이란)"), "란": ("V", "as for, what is called (-란)"),
    "이라는": ("C", "called (-이라는)"), "라는": ("V", "called (-라는)"),
    "ㄴ": ("V", "topic (spoken, = 는: 그건, 여긴)"),
    "이에요": ("C", "is (copula, polite)"), "예요": ("V", "is (copula, polite)"), "입니다": ("A", "is (copula, formal)"),
    "입니까": ("A", "is it? (copula, formal)"), "이었어요": ("C", "was (copula, past polite)"),
    "였어요": ("V", "was (copula, past polite)"), "이었습니다": ("C", "was (copula, past formal)"),
    "였습니다": ("V", "was (copula, past formal)"), "이야": ("C", "is (copula, casual)"),
    "야": ("V", "is (copula, casual); or calling someone (얘야); or stress: only, at least (이제야 = only now)"),
    "이다": ("A", "is (copula, plain)"), "이고": ("C", "is, and (copula)"), "이지만": ("C", "is, but (copula)"),
    "인데": ("C", "is, and/but (copula)"), "인데요": ("C", "is (copula, soft)"), "이라서": ("C", "because it is"),
    "라서": ("V", "because it is"), "이라고": ("C", "called / that it is"), "라고": ("V", "called / that it is"),
    "이세요": ("C", "is (copula, honorific)"), "세요": ("V", "is (copula, honorific)"), "인가요": ("C", "is it? (copula)"),
    "인가": ("C", "is it? (copula)"), "가요": ("V", "is it? (copula)"), "이죠": ("C", "is, right? (copula)"),
    "죠": ("V", "is, right? (copula)"), "이지요": ("C", "is, right? (copula)"), "지요": ("V", "is, right? (copula)"),
    "일까요": ("C", "could it be? (copula)"), "일": ("C", "to be (copula, future)"), "인": ("C", "being (copula)"),
    "이면": ("C", "if it is (copula)"), "이라면": ("C", "if it is (copula)"), "라면": ("V", "if it is (copula)"),
    "이네요": ("C", "is! (copula)"), "네요": ("V", "is! (copula)"),
    "이래요": ("C", "they say it is (copula, = 이라고 해요)"), "래요": ("V", "they say it is (copula, = 라고 해요)"),
    "이기": ("C", "being (copula, -기: 학생이기 때문에)"), "이십니다": ("C", "is (copula, honorific formal)"),
    "이었다": ("C", "was (copula, plain)"), "였다": ("V", "was (copula, plain)"), "이지": ("C", "is, … isn't it (copula)"),
    "이니까": ("C", "because it is (copula)"), "이거든요": ("C", "is, you see (copula)"), "일까": ("C", "could it be? (copula)"),
    "이잖아요": ("C", "is, you know (copula)"), "잖아요": ("V", "is, you know (copula)"), "인지": ("C", "whether it is (copula)"),
    "이었대요": ("C", "they say it was (copula)"), "였대요": ("V", "they say it was (copula)"),
    # not a particle, but it comes off a noun in the same way and particles follow it: 부장님, 사장님께서는
    "님": ("A", "honorific, after a title or a name (-님)"),
}
# The particles of the older written style of the shelf's stories, and of the speech in them, with the suffixes
# that come off a noun the same way. Tried a hair later than the ones above (``_PART_LATER``).
SHELF_PARTICLES: dict[str, tuple[str, str]] = {
    "서": ("A", "at / in / from (= 에서: 어디서, 시골서); after 혼자: by (oneself)"),
    "다": ("V", "onto, at, to (= 에다: 어디다 두었니); or is (the copula, its 이 left out)"),
    "다가": ("V", "onto, at, to (= 에다가: 어디다가)"),
    "께선": ("A", "subject (honorific topic, = 께서는)"),
    "아": ("C", "calling someone (-아: 이놈아, 놈들아)"), "여": ("V", "O …! (calling, poetic); after a number: -odd (십여)"),
    "이여": ("C", "O …! (calling, poetic)"), "이어": ("C", "O …! (calling; an older spelling of 이여)"),
    "이며": ("C", "and, as well as (-이며)"), "며": ("V", "and, as well as (-며)"),
    # the copula, where the form it takes says more than its ending would (the rest: ``_copula``)
    "이라": ("C", "is, and so (copula, -이라: 처음 길이라 = it being the first trip)"),
    "라": ("V", "is, and so (copula, -라)"), "이니": ("A", "is, so; … or … (copula, -이니: 신성이니 자유이니)"),
    "이라니": ("C", "to think it is …! (copula, -이라니)"), "라니": ("V", "to think it is …! (copula, -라니)"),
    "이로구나": ("C", "oh, it is … (copula, -로구나)"), "로구나": ("V", "oh, it is … (copula, -로구나)"),
    "이랍니다": ("C", "it is, they say / you see (copula, -이랍니다)"), "랍니다": ("V", "it is, they say / you see (-랍니다)"),
    "이오": ("C", "is (copula, plain-polite, old-fashioned -이오)"),
    "이라든지": ("C", "or, for example (-이라든지)"), "라든지": ("V", "or, for example (-라든지)"),
    "이라야": ("C", "only if it is (copula, -이라야)"), "라야": ("V", "only if it is (copula, -라야)"),
    "이든": ("C", "any, whichever (-이든 = -이든지)"), "든": ("V", "any, whichever (-든 = -든지: 언제든, 누구든)"),
    "이서": ("C", "as a group of (-이서: 둘이서 = the two together)"),
    "선가": ("A", "from … perhaps (-서인가: 어디선가 = from somewhere)"),
    "에선가": ("A", "at / in … perhaps (-에서인가: 집에선가 = at home, maybe)"),
    "삼아": ("A", "as, by way of (-삼아: 구경삼아 = for the sight of it)"),
    # suffixes: on the noun itself, particles after them (경련적으로, 인력거꾼의)
    "짜리": ("A", "worth …, a … one (-짜리: 십 전짜리 = a ten-jeon coin)"),
    "투성이": ("A", "covered in …, full of … (-투성이)"), "만치": ("A", "as … as (-만치 = 만큼)"),
    "네": ("A", "… and family, … and their kind (-네: 자기네, 서방네)"),
    "꾼": ("A", "one who does …, a …-er (-꾼: 인력거꾼)"),
    "적": ("A", "-ic, -al: an adjectival noun (-적: 숙명적 = fateful, 기계적으로 = mechanically)"),
    "껏": ("A", "as … as one can; up to (-껏: 힘껏 = with all one's strength, 아직껏 = until now)"),
    "어치": ("A", "worth (-어치: 천 원어치 = a thousand won's worth)"),
}
PARTICLES.update(SHELF_PARTICLES)
_PART_LATER = {"서": 0.7, "아": 0.5, "여": 0.5, "네": 0.5, "다": 0.0, "다가": 0.0}   # 위로서 is 위 + 로서 before 위로 + 서
_PART_LATER.update({p: 0.4 for p in SHELF_PARTICLES if p not in _PART_LATER})   # 그리며 is 그리다 + 며
# what may stand only last (a vocative, a copula form: 나라를 is never 나 + 라 + 를) or only right on the noun (a
# suffix, 서: 학생이어서 is never 학생 + 이어 + 서)
_LAST_ONLY = {"아", "여", "이여", "이어", "이며", "며", "이라", "라", "이니", "이라니", "라니", "이로구나", "로구나",
              "이랍니다", "랍니다", "이오", "이라든지", "라든지", "이든", "든", "이라야", "라야"}
_FIRST_ONLY = {"서", "짜리", "투성이", "네", "꾼", "적", "어치", "다", "다가"}
# ... of these, the copula's forms may follow the plural 들 (녀석들이라, 사람들이니), and these few want a noun of two
# syllables or more: 정적 "silence" is not 정 + -적, 동서 not 동 + 서, 복네 (a name) not 복 + -네
_COPULA_PARTS = {"이라", "라", "이니", "이며", "며", "이라니", "라니", "이로구나", "로구나", "이랍니다", "랍니다", "이오",
                 "이라야", "라야", "이라든지", "라든지"}
_LONG_NOUN = {"서", "네", "적"}
# Some of them are right only after certain nouns, and are not offered after any other (a wrong reading is worse than
# none: 진단서 is a certificate, not 진단 + 서; 육아 is childcare, not 육 + 아; 장가든 is 장가들다; 오리짜리 is 오 리):
# 서 for 에서 after a word for a place (or a place's name), and then only 는 / 도 / 만 … after it, never 가 or 를
_PLACES = frozenset("""어디 여기 거기 저기 여기저기 멀리 가까이 가운데 한가운데 아래 사이 높이 혼자 서울 시골 고을 마을 동네 읍내
    고향 타향 외국 이곳 그곳 저곳 이쪽 그쪽 저쪽 근처 도중 중간 길가 바깥 마당 부엌 한데 먼데 문밖 공중 장터 세상""".split())
_AFTER_SEO = {"는", "도", "만", "부터", "까지", "처럼", "요", "의", "나", "야"}
# the vocative 아 after a word one calls someone by, or after the plural 들 (놈들아, 얘들아)
_CALLED = frozenset("""놈 년 님 임 벗 달 별 이놈 이년 저놈 그놈 요놈 고놈 녀석 자식 사람 아들 동생 바람 구름 하늘 세월 청춘 조국
    동무 강물 소년 당신""".split())
# 든 (= 든지) after a question word (언제든, 누구든, 어디까지든); after a consonant it is 이든, which nothing else is
_WH = {"언제", "누구", "어디", "무엇", "뭐", "무어", "얼마", "어느", "아무"}
# 짜리 after a unit of money, age, number or size (십 전짜리, 열 살짜리, 두 칸짜리)
_UNITS = frozenset("원 전 푼 냥 환 달러 센트 엔 살 개 장 권 층 평 칸 명 근 되 말 자 치 벌 병 잔 대 채 호 급 학년 인분".split())
# 다 / 다가 for 에다 / 에다가 after these four (어디다 두었니, 여기다가)
_EDA = {"어디", "여기", "거기", "저기"}
_PARTS = sorted(PARTICLES, key=len, reverse=True)
_PART_FIRST = {"ㄹ", "ㄴ"}       # a particle written as a final on the noun (날 = 나 + ㄹ, 그건 = 그거 + ㄴ)
# the spoken topic ㄴ is taken off only these (난, 전, 넌 are headwords of their own, and an ㄴ on any other noun is
# far more often a verb's -ㄴ)
_SHORT_TOPIC = {"거", "이거", "그거", "저거", "여기", "거기", "저기"}


def _fits(noun: str, need: str) -> bool:
    if need == "A":
        return True
    f = final(noun[-1])
    if need == "C":
        return bool(f)
    if need == "VL":
        return not f or f == "ㄹ"
    return not f


def _takes(noun: str, p: str) -> bool:
    """May the particle ``p`` stand right on ``noun``? (Only the few particles that are picky.)"""
    if p == "서":
        return noun in _PLACES or any(pos == "name" for pos, _ in dictionary().senses(noun))
    if p == "아":
        return noun in _CALLED or (len(noun) >= 2 and noun.endswith("들"))
    if p == "든":
        return noun in _WH
    if p == "짜리":
        return noun in _UNITS
    if p in ("다", "다가"):
        return noun in _EDA
    return True


def _strip_particles(w: str, depth: int = 0) -> list[tuple[str, list[str]]]:
    """(noun, [particle, ...]) for every way the end of ``w`` is particles; the noun is left of them."""
    out: list[tuple[str, list[str]]] = []
    if depth >= 3 or len(w) < 2:
        return out
    for p in _PARTS:
        if p in _PART_FIRST:
            f = final(w[-1])
            if f == p and len(w) >= 2:
                noun = w[:-1] + with_final(w[-1], "")
                if p == "ㄴ" and noun not in _SHORT_TOPIC:
                    continue
                out.append((noun, [p]))
            continue
        if w.endswith(p) and len(w) > len(p):
            noun = w[: -len(p)]
            if not _fits(noun, PARTICLES[p][0]) or (p in _LONG_NOUN and len(noun) < 2):
                continue
            if _takes(noun, p):
                out.append((noun, [p]))
            if p in _FIRST_ONLY:
                continue
            for n2, ps in _strip_particles(noun, depth + 1):
                if ps[-1] not in _LAST_ONLY and (p not in _COPULA_PARTS or ps == ["들"]) \
                        and (p != "아" or ps == ["들"]) and (p != "든" or n2 in _WH) \
                        and (ps[-1] != "서" or p in _AFTER_SEO) and ps[-1] not in ("다", "다가"):
                    out.append((n2, ps + [p]))
    return out


# ---------------------------------------------------------------------------
# verb and adjective endings
# ---------------------------------------------------------------------------
# endings after the bare stem: suffix -> label. A suffix may start with a final jamo (ㄴ, ㄹ, ㅂ) written on the
# stem's last syllable, or with 으 after a consonant stem.
STEM_TAILS: dict[str, str] = {
    "습니다": "formal polite", "습니까": "formal polite question", "ㅂ니다": "formal polite",
    "ㅂ니까": "formal polite question", "읍시다": "let's (formal)", "ㅂ시다": "let's (formal)",
    "고": "and (-고)", "고요": "and (-고요)", "지만": "but (-지만)", "지요": "…, right? (-지요)", "죠": "…, right? (-죠)",
    "지": "(-지)", "지마": "don't (-지 마)", "는": "that … (present, -는)", "는데": "and / but (-는데)",
    "는데요": "softened statement (-는데요)", "은데": "and / but (-은데)", "ㄴ데": "and / but (-ㄴ데)",
    "은데요": "softened statement (-은데요)", "ㄴ데요": "softened statement (-ㄴ데요)", "네요": "oh, … (-네요)",
    "네": "oh, … (-네)", "는군요": "I see, … (-군요)", "군요": "I see, … (-군요)", "게": "so that / -ly (-게)",
    "기": "-ing (-기)", "기로": "decide to (-기로)", "기에": "because (-기에)", "기는": "-ing (-기는)",
    "다": "plain form", "는다": "plain form (present)", "ㄴ다": "plain form (present)", "자": "let's (-자)",
    "면": "if / when (-면)", "으면": "if / when (-으면)", "니까": "because (-니까)", "으니까": "because (-으니까)",
    "러": "in order to (-러)", "으러": "in order to (-으러)", "려고": "intending to (-려고)", "으려고": "intending to (-으려고)",
    "려면": "in order to (-려면)", "으려면": "in order to (-으려면)",
    "은": "that … (past / description, -은)", "ㄴ": "that … (past / description, -ㄴ)",
    "을": "that will … (-을)", "ㄹ": "that will … (-ㄹ)", "을까요": "shall we …? (-을까요)", "ㄹ까요": "shall we …? (-ㄹ까요)",
    "을까": "shall I …? (-을까)", "ㄹ까": "shall I …? (-ㄹ까)", "을게요": "I will (-을게요)", "ㄹ게요": "I will (-ㄹ게요)",
    "을래요": "I want to (-을래요)", "ㄹ래요": "I want to (-ㄹ래요)", "을까봐": "in case (-을까 봐)",
    "거나": "or (-거나)", "도록": "so that (-도록)", "던": "that used to (-던)", "나요": "question (-나요)",
    "니": "question (-니); in writing also: as, when, since (-니 = -으니)", "냐": "question (-냐)",
    "는지": "whether (-는지)", "은지": "whether (-은지)", "ㄴ지": "whether (-ㄴ지)",
    "세요": "polite request / honorific (-세요)", "으세요": "polite request / honorific (-으세요)",
    "셨어요": "honorific past polite", "으셨어요": "honorific past polite", "십니다": "honorific formal",
    "으십니다": "honorific formal", "십니까": "honorific formal question", "으십니까": "honorific formal question",
    "시고": "honorific, and", "으시고": "honorific, and", "셔서": "honorific, so", "으셔서": "honorific, so",
    "셨습니다": "honorific past formal", "으셨습니다": "honorific past formal", "실": "honorific (-실)", "으실": "honorific (-으실)",
    "신": "honorific (-신)", "으신": "honorific (-으신)", "시는": "honorific (-시는)", "으시는": "honorific (-으시는)",
    "시면": "honorific, if", "으시면": "honorific, if", "시죠": "honorific, …right? / please",
    "겠어요": "will / must (-겠-), polite", "겠습니다": "will (-겠-), formal", "겠다": "will (-겠-)", "겠어": "will (-겠-)",
    "겠네요": "must be (-겠네요)", "겠죠": "will …, right? (-겠죠)", "겠지요": "will …, right? (-겠지요)",
    "고있어요": "is …-ing", "잖아요": "you know (-잖아요)",
    # -지 and -기 with a particle on: 훔치지는 (않다), 살지도 (않다), 빠르긴 (하다), 나오기가 (무섭게)
    "지는": "(-지는: …지는 않다)", "지도": "(-지도: not even …)", "긴": "-ing, as for (-긴 = -기는)",
    "기가": "-ing (-기가)", "기를": "-ing (-기를)", "기도": "-ing, also (-기도)",
}
# The endings of the B1 course, after the bare stem like the ones above. Kept apart because they are tried a hair
# later (``_LATER``): a word that an older ending also explains is read as it was before these were added (자라고 is
# 자라다 + 고 first, then 자다 + 라고; 살게 is 살다 + 게, then 사다 + ㄹ게; 기대요 is 기대다 + 요, then 기다 + 대요).
B1_STEM_TAILS: dict[str, str] = {
    # reported speech: -다고, -냐고, -(으)라고, -자고 (하다), and the short forms -대요, -냬요, -(으)래요, -재요
    "다고": "that … (reported, -다고)", "ㄴ다고": "that … (reported, -ㄴ다고)", "는다고": "that … (reported, -는다고)",
    "냐고": "whether … (reported question, -냐고)", "느냐고": "whether … (reported question, -느냐고)",
    "으냐고": "whether … (reported question, -으냐고)", "라고": "to … (reported order or request, -라고)",
    "으라고": "to … (reported order or request, -으라고)", "자고": "let's … (reported suggestion, -자고)",
    "대요": "they say … (-대요 = -다고 해요)", "ㄴ대요": "they say … (-ㄴ대요 = -ㄴ다고 해요)",
    "는대요": "they say … (-는대요 = -는다고 해요)", "냬요": "… asks whether (-냬요 = -냐고 해요)",
    "으냬요": "… asks whether (-으냬요 = -으냐고 해요)", "래요": "… says to (-래요 = -라고 해요)",
    "으래요": "… says to (-으래요 = -으라고 해요)", "재요": "… suggests we (-재요 = -자고 해요)",
    "거든요": "because, you see (-거든요)", "거든": "if / because, you see (-거든)",
    "면서": "while (-면서)", "으면서": "while (-으면서)",
    "ㄴ가": "is it …? / it seems (-ㄴ가, -ㄴ가 보다)", "은가": "is it …? / it seems (-은가, -은가 보다)",
    "는가": "does it …? / it seems (-는가, -는가 보다)", "나": "does it …? / it seems (-나, -나 보다)",
    "ㄴ가요": "question (-ㄴ가요)", "은가요": "question (-은가요)",
    "을게": "I will (-을게)", "ㄹ게": "I will (-ㄹ게)", "을래": "I want to (-을래)", "ㄹ래": "I want to (-ㄹ래)",
    "더라고요": "I found that … (-더라고요)", "더라고": "I found that … (-더라고)", "던데요": "… I noticed (-던데요)",
    "던데": "… I noticed (-던데)", "잖아": "you know (-잖아)", "겠습니까": "will you …? (-겠-), formal",
}
# The endings of the B2 and C1 courses, tried a hair later in the same way.
B2_STEM_TAILS: dict[str, str] = {
    "느라고": "because (busy) …-ing (-느라고)", "느라": "because (busy) …-ing (-느라)", "자마자": "as soon as (-자마자)",
    "ㄹ수록": "the more … (-ㄹ수록)", "을수록": "the more … (-을수록)", "ㄹ지": "whether (-ㄹ지)", "을지": "whether (-을지)",
    "ㄹ지도": "might (-ㄹ지도 모르다)", "을지도": "might (-을지도 모르다)", "ㄹ걸요": "probably, I bet (-ㄹ걸요)",
    "을걸요": "probably, I bet (-을걸요)", "길래": "since, seeing that (-길래)", "더니": "and then, now (-더니)",
    "더라": "I found that … (-더라)", "더라도": "even if (-더라도)", "고자": "in order to, wishing to (-고자)",
    "다면": "if (-다면)", "ㄴ다면": "if (-ㄴ다면)", "는다면": "if (-는다면)",
    "다면서요": "I hear that …, is that so? (-다면서요)", "ㄴ다면서요": "I hear that …, is that so? (-ㄴ다면서요)",
    "는다면서요": "I hear that …, is that so? (-는다면서요)", "다니": "to think that …! (-다니)",
    "ㄴ다니": "to think that …! (-ㄴ다니)", "는다니": "to think that …! (-는다니)", "다니요": "what, …? (-다니요)",
    "다니까": "I'm telling you (-다니까)", "다니까요": "I'm telling you (-다니까요)",
    "ㄴ다니까요": "I'm telling you (-ㄴ다니까요)", "는다니까요": "I'm telling you (-는다니까요)",
    "느니": "rather than (-느니)", "는데도": "even though (-는데도)", "은데도": "even though (-은데도)",
    "ㄴ데도": "even though (-ㄴ데도)", "기는커녕": "far from …-ing (-기는커녕)", "다기보다는": "rather than … (-다기보다는)",
    "다가": "while, and then (-다가)", "다가는": "if … goes on (-다가는)", "며": "and, while (-며)", "으며": "and, while (-으며)",
    # C1
    "되": "but, on condition that (-되)", "으되": "but, on condition that (-으되)",
    "다시피": "practically, as (-다시피: 살다시피 하다; 알다시피, as you know)", "므로": "because (written, -므로)",
    "으므로": "because (written, -으므로)", "ㄹ뿐더러": "not only … but also (-ㄹ뿐더러)",
    "을뿐더러": "not only … but also (-을뿐더러)", "노라면": "if one goes on … (-노라면)", "ㄴ들": "even if … (-ㄴ들)",
    "은들": "even if … (-은들)", "건만": "and yet (-건만)", "거니와": "and what is more (-거니와)",
    "ㄹ지언정": "even if …, rather (-ㄹ지언정)", "을지언정": "even if …, rather (-을지언정)",
    "고서야": "only after (-고서야)", "고서": "after (-고서)",
}
# The endings of the older written style of the shelf's stories (1920s-30s) and of the speech in them, tried a hair
# later still. Each may follow -겠- and the past (되었냐는, 남았겠니: ``_markers``).
SHELF_STEM_TAILS: dict[str, str] = {
    "으나": "but (written, -으나)", "으니": "as, since; … and … (-으니)",
    "느냐": "question (-느냐)", "으냐": "question (-으냐)", "더냐": "did …? (what one saw, -더냐)",
    "냐는": "whether … (reported question, -냐는)", "느냐는": "whether … (reported question, -느냐는)",
    "으냐는": "whether … (reported question, -으냐는)", "다는": "that … (reported, -다는)",
    "ㄴ다는": "that … (reported, -ㄴ다는)", "는다는": "that … (reported, -는다는)",
    "단": "that … (-단 = -다는: -단 말이다)", "ㄴ단": "that … (-ㄴ단 = -ㄴ다는)", "는단": "that … (-는단 = -는다는)",
    "다네": "…, I tell you (-다네)", "ㄴ다네": "…, I tell you (-ㄴ다네)", "는다네": "…, I tell you (-는다네)",
    "단다": "…, you know (-단다)", "ㄴ단다": "…, you know (-ㄴ단다)", "는단다": "…, you know (-는단다)",
    "답니다": "…, they say / you see (-답니다)", "ㄴ답니다": "…, they say / you see (-ㄴ답니다)",
    "는답니다": "…, they say / you see (-는답니다)", "다느니": "saying that … (-다느니)",
    "ㄴ다느니": "saying that … (-ㄴ다느니)", "는다느니": "saying that … (-는다느니)",
    "구나": "oh, … (-구나)", "는구나": "oh, … (-는구나)", "군": "I see, … (-군)", "는군": "I see, … (-는군)",
    "구려": "…, I see; do … (-구려, old-fashioned)", "구먼": "I see, … (-구먼)", "는구먼": "I see, … (-는구먼)",
    "노라": "I … (-노라, poetic)", "노라니까": "as I was …-ing (-노라니까)", "느니라": "it is so (-느니라, old-fashioned)",
    "리라": "will …, surely (-리라, written)", "으리라": "will …, surely (-으리라, written)",
    "랴": "how could …? (-랴)", "으랴": "how could …? (-으랴)",
    "련만": "would …, but (-련만)", "으련만": "would …, but (-으련만)",
    "건마는": "and yet (-건마는 = -건만)", "지마는": "but (-지마는 = -지만)",
    "ㄹ는지": "whether … will (-ㄹ는지)", "을는지": "whether … will (-을는지)",
    "ㄴ즉": "since, when (written, -ㄴ즉)", "은즉": "since, when (written, -은즉)",
    "매": "as, since (written, -매)", "으매": "as, since (written, -으매)",
    "소": "(-소: a plain-polite statement or question, old-fashioned)",
    "던지": "whether … (-던지)", "던가": "was it …? (-던가)",
    "ㄴ걸": "…, you know (-ㄴ걸); or -ㄴ 것을, the thing that …", "은걸": "…, you know (-은걸); or -은 것을, the thing that …",
    "는걸": "…, you know (-는걸); or -는 것을, the thing that …",
    "ㄴ걸요": "…, you know (-ㄴ걸요)", "은걸요": "…, you know (-은걸요)", "는걸요": "…, you know (-는걸요)",
    "ㄹ걸": "probably, I bet (-ㄹ걸)", "을걸": "probably, I bet (-을걸)",
    "려": "intending to (-려 = -려고)", "으려": "intending to (-으려 = -으려고)",
    "려는": "intending to (-려는)", "으려는": "intending to (-으려는)",
    "려야": "however one tries to (-려야)", "으려야": "however one tries to (-으려야)",
    "렵니까": "do you mean to …? (-렵니까)", "으렵니까": "do you mean to …? (-으렵니까)",
    "듯이": "as if (-듯이)", "듯": "as if (-듯)", "면서도": "while, even though (-면서도)",
    "으면서도": "while, even though (-으면서도)", "나마": "though, if only (-나마)", "으나마": "though, if only (-으나마)",
    "리만큼": "so much that (-리만큼)", "으리만큼": "so much that (-으리만큼)",
    "ㄹ망정": "even though (-ㄹ망정)", "을망정": "even though (-을망정)",
    "거늘": "since; and yet (-거늘, written)", "도다": "…! (-도다, poetic)", "는도다": "…! (-는도다, poetic)",
    "거라": "do … (a command, -거라)", "세": "let's (-세, to a junior)",
    "십시오": "please (formal, -십시오)", "으십시오": "please (formal, -으십시오)", "ㅂ시오": "please (formal, -ㅂ시오)",
    "옵소서": "please (most respectful, -옵소서)", "소서": "please (most respectful, -소서)",
    "오리다": "I will (-오리다, old-fashioned)", "우리다": "I will (-우리다, an older -오리다)",
    "는지라": "since, as (written, -는지라)", "ㄴ지라": "since, as (written, -ㄴ지라)", "은지라": "since, as (written, -은지라)",
    "대야": "even if … (-대야)", "ㄴ대야": "even if … (-ㄴ대야)", "는대야": "even if … (-는대야)",
    "더래도": "even if (-더래도 = -더라도)", "지를": "(-지를: …지를 않다)",
    "음": "-ing, the fact of …-ing (-음)", "ㅁ": "-ing, the fact of …-ing (-ㅁ)",
    "ㄹ세": "is (-ㄹ세, to a junior: 일세, 아닐세)", "올시다": "is (formal, old-fashioned -올시다: 아니올시다)",
    "라오": "it is, I tell you (-라오, old-fashioned)", "게도": "-ly, …ly enough (-게도: 이상하게도 = strangely)",
    "자면": "if one were to (-자면: 말하자면 = so to speak)", "다던": "that … (reported, -다던)",
    "ㄴ다던": "that … (reported, -ㄴ다던)", "는다던": "that … (reported, -는다던)",
    "리라는": "that … would (-리라는)", "으리라는": "that … would (-으리라는)",
    "다느니보다": "rather than say … (-다느니보다)", "ㄴ다느니보다": "rather than say … (-ㄴ다느니보다)",
    "는다느니보다": "rather than say … (-는다느니보다)", "란": "to … (-란 = -라는)", "으란": "to … (-으란 = -으라는)",
    "리오": "how could …? (-리오, old-fashioned)", "으리오": "how could …? (-으리오, old-fashioned)",
    "리요": "how could …? (-리요, an older -리오)", "으리요": "how could …? (-으리요, an older -으리오)",
    "기로니": "even if (-기로니 = -기로서니)", "시옵소서": "please (most respectful, -시옵소서)",
    "든지": "whether …, or (-든지)", "든": "whether …, or (-든 = -든지)", "다든가": "or …, for one (-다든가)",
    "ㄴ다든가": "or …, for one (-ㄴ다든가)", "는다든가": "or …, for one (-는다든가)",
    "려다가": "was about to …, but then (-려다가)", "으려다가": "was about to …, but then (-으려다가)",
    "면서는": "while, as for when (-면서는)", "으면서는": "while, as for when (-으면서는)",
    "느니만치": "as much as, in that (-느니만치 = -느니만큼)", "느니만큼": "as much as, in that (-느니만큼)",
    "거니": "(-거니: 주거니 받거니 = giving and taking by turns; … thinking that)",
    "리다": "I will; it will (-리다, old-fashioned)", "으리다": "I will; it will (-으리다, old-fashioned)",
}
# -소 follows a consonant (있소, 같소; after a vowel it is -오); -든(지) is not read after the past (어쨌든 is a word)
_AFTER_FINAL = {"소"}
_NOT_PAST = {"든", "든지"}
# these follow an adjective, the past or -겠- as they are, a verb's present only as -는군, -는구나, -ㄴ다네 …
_DESCRIBING = tuple(SHELF_STEM_TAILS[t] for t in ("군", "구나", "구먼", "다네", "단다", "답니다", "다는", "단", "다느니",
                                                 "다던", "다느니보다", "다든가"))
# -나 is also how 만나, 지나 end, and the particle 나 ("or"): it comes after every other reading (비나 눈 is 비 + 나)
_LATER = {**dict.fromkeys(B1_STEM_TAILS, 0.05), **dict.fromkeys(B2_STEM_TAILS, 0.05), "나": 0.55}
STEM_TAILS.update(B1_STEM_TAILS)
STEM_TAILS.update(B2_STEM_TAILS)
SHELF_STEM_TAILS = {k: v for k, v in SHELF_STEM_TAILS.items() if k not in STEM_TAILS}
# 든 after every -ㄴ form of a verb in 들다 (세든 is 세들다, 멍든 멍들다, 장가든 장가들다)
_LATER.update({**dict.fromkeys(SHELF_STEM_TAILS, 0.1), "음": 0.3, "ㅁ": 0.3, "세": 0.3, "군": 0.2, "든": 0.3})
STEM_TAILS.update(SHELF_STEM_TAILS)
# endings after the infinitive (the -아/-어 form: 먹어, 가, 해, 봐)
INF_TAILS: dict[str, str] = {
    "요": "polite (-아요/-어요)", "": "informal (-아/-어)", "서": "so / and then (-아서)", "서요": "so (-아서요)",
    "도": "even if (-아도)", "도요": "even if (-아도요)", "야": "must / only if (-아야)", "야지": "should (-아야지)",
    "야지요": "should (-아야지요)", "야겠어요": "will have to (-아야겠어요)", "라": "command (-아라)", "주세요": "please (-아 주세요)",
    "야겠네요": "will have to (-아야겠네요)", "야겠다": "will have to (-아야겠다)", "야겠어": "will have to (-아야겠어)",
    "서야": "only if; can it be right to …? (-아서야)", "서는": "(-아서는 안 되다: must not)",
    # the shelf's stories: 찾아다 (주다), 잡아다가 — … and bring it / take it
    "다": "… and bring it / take it (-아다)", "다가": "… and bring it / take it (-아다가)",
}
_INF_LATER = {"다": 0.2, "다가": 0.2}
# endings after the past marker ㅆ (먹었 = 먹어 + ㅆ)
PAST_TAILS: dict[str, str] = {
    "어요": "past polite", "어": "past informal", "습니다": "past formal polite", "습니까": "past formal question",
    "다": "past plain", "고": "past, and", "지만": "past, but", "는데": "past, and / but", "는데요": "past, softened",
    "을": "past (-었을)", "던": "past (-었던)", "네요": "past, oh … (-었네요)", "죠": "past, … right?", "지요": "past, … right?",
    "으면": "past, if", "을까요": "past, do you think …?", "겠어요": "past, must have", "겠네요": "past, must have",
    "나요": "past question", "니": "past question", "으니까": "past, because", "으니까요": "past, because (-었으니까요)", "기": "past (-었기)", "어서": "past, so",
    "는지": "past, whether",
    # the B1 course: reported speech and the endings of what the speaker saw or expects the listener to know
    "다고": "past, that … (reported, -었다고)", "냐고": "past, whether … (reported question, -었냐고)",
    "느냐고": "past, whether … (reported question, -었느냐고)", "대요": "past, they say … (-었대요 = -었다고 해요)",
    "냬요": "past, … asks whether (-었냬요 = -었냐고 해요)", "거든요": "past, because, you see (-었거든요)",
    "거든": "past, if / because, you see (-었거든)", "나": "past, did it …? / it seems (-었나, -었나 보다)",
    "더라고요": "past, I found that … (-었더라고요)", "더라고": "past, I found that … (-었더라고)",
    "던데요": "past, … I noticed (-었던데요)", "던데": "past, … I noticed (-었던데)", "잖아요": "past, you know (-었잖아요)",
    "잖아": "past, you know (-었잖아)", "군요": "past, I see, … (-었군요)",
    # the B2 and C1 courses
    "어야": "past, should have (-었어야)", "더라면": "past, if … had (-었더라면)", "더라": "past, I found that … (-었더라)",
    "더라도": "past, even if (-었더라도)", "더니": "past, and then (-었더니)", "다가": "past, and then (-었다가)",
    "다면": "past, if (-었다면)", "다니": "past, to think that …! (-었다니)", "다니요": "past, what, …? (-었다니요)",
    "다니까요": "past, I'm telling you (-었다니까요)", "는데도": "past, even though (-었는데도)",
    "을지": "past, whether (-었을지)", "을지도": "past, might have (-었을지도)", "을걸요": "past, probably (-었을걸요)",
    "다기보다는": "past, rather than (-었다기보다는)", "다시피": "past, as (-었다시피)", "으니": "past, as, since (-었으니)",
    "기에": "past, because (-었기에)", "으므로": "past, because (written, -었으므로)", "으며": "past, and (-었으며)",
    "건만": "past, and yet (-었건만)", "거니와": "past, and what is more (-었거니와)",
    "을뿐더러": "past, not only … but also (-었을뿐더러)",
    # 해 봤자, 많았자: -았자 is not "let's"; 좋았느니: not "rather than"
    "자": "past, even if, at the most (-았자 / -었자: 해 봤자 = even if one tries)",
    "느니": "past, …, I tell you (-었느니, old-fashioned)",
}
_STEM_ORDER = sorted(STEM_TAILS, key=len, reverse=True)
_INF_ORDER = sorted(INF_TAILS, key=len, reverse=True)
_PAST_ORDER = sorted(PAST_TAILS, key=len, reverse=True)
_JAMO_FINALS = set(T_J[1:])


def _by_last_letter(tails: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """``tails`` (in their order) by the last letter each needs at the end of the word, so that a word is tried
    against the few that can fit it and not against all 350. One that is only a final on the stem (ㄴ, ㄹ, ㅁ) fits
    any word: it is in every list, and the second value holds those alone."""
    def last(t: str) -> str:
        return (t[1:] if t[0] in _JAMO_FINALS else t)[-1:]
    return ({ch: [t for t in tails if last(t) in ("", ch)] for ch in {last(t) for t in tails} - {""}},
            [t for t in tails if not last(t)])


_STEM_BY, _STEM_ANY = _by_last_letter(_STEM_ORDER)
# ㄷ-irregular verbs where the ㄷ reading is the usual one (들어요 is "listen" far more often than "lift"); 파는, 판다
# are 팔다 "to sell" far more often than 파다 "to dig"
PREFER = {"듣다", "걷다", "묻다", "깨닫다", "싣다", "모르다", "덥다", "춥다", "쉽다", "어렵다", "고맙다", "반갑다", "돕다",
          "팔다"}


def _cut(w: str, tail: str) -> list[str]:
    """What is left of ``w`` before ``tail`` (a tail may begin with a final written on the previous syllable)."""
    if not tail:
        return [w]
    if tail[0] in _JAMO_FINALS:
        rest = tail[1:]
        if len(w) <= len(rest) or (rest and not w.endswith(rest)):
            return []
        head = w[: len(w) - len(rest)]
        if not is_syl(head[-1]) or final(head[-1]) != tail[0]:
            return []
        return [head[:-1] + with_final(head[-1], "")]
    if w.endswith(tail) and len(w) > len(tail):
        return [w[: -len(tail)]]
    return []


def _stem_variants(stem: str, tail: str) -> list[tuple[str, float, str]]:
    """Stems a bare-stem ending may have left: the stem itself, an ㄹ or ㅎ dropped before ㄴ/ㅂ/ㅅ, an ㄷ/ㅂ/ㅅ
    changed before 으."""
    out = [(stem, 0.0, "")]
    if not stem or not hangul(stem):
        return out
    last = stem[-1]
    f = final(last)
    if not f and (tail[:1] in ("ㄴ", "ㅂ", "ㄹ")
                  or tail.startswith(("세", "셨", "십", "시", "신", "실", "니", "네", "는", "나", "냐", "느", "노"))):
        out.append((stem[:-1] + with_final(last, "ㄹ"), 0.2, "ㄹ dropped"))        # 삽니다 살다, 만드세요 만들다, 아는 알다
    if not f and tail[:1] in ("ㄴ", "ㄹ", "면", "니") or (not f and tail.startswith(("네", "은"))):
        out.append((stem[:-1] + with_final(last, "ㅎ"), 0.4, "ㅎ irregular"))      # 그런 그렇다, 빨간 빨갛다
    if tail.startswith("으"):
        if f == "ㄹ":
            out.append((stem[:-1] + with_final(last, "ㄷ"), 0.3, "ㄷ irregular"))  # 들으면 듣다
        if not f:
            out.append((stem[:-1] + with_final(last, "ㅅ"), 0.4, "ㅅ irregular"))  # 나으면 낫다
    if not f and last == "우" and len(stem) >= 2 and not final(stem[-2]) and not tail.startswith("으"):
        out.append((stem[:-2] + with_final(stem[-2], "ㅂ"), 0.3, "ㅂ irregular"))   # 더우면 덥다, 추운 춥다
    return out


def _inf_stems(inf: str) -> list[tuple[str, float, str]]:
    """Stems an infinitive (-아/-어 form) may come from, with what each assumes."""
    if not hangul(inf):
        return []
    last = inf[-1]
    lead, v, f = jamo(last)
    if f:
        return []
    prev = inf[-2] if len(inf) >= 2 else ""
    base = inf[:-1]
    out: list[tuple[str, float, str]] = []
    if last == "해":
        out.append((base + "하", 0.0, "하다 verb"))
    if last == "돼":
        out.append((base + "되", 0.0, ""))
    if lead == "ㅇ" and v in ("ㅏ", "ㅓ") and prev:
        if final(prev):
            out.append((base, 0.0, ""))                                          # 먹어 먹, 앉아 앉, 있어 있
            if final(prev) == "ㄹ":
                out.append((base[:-1] + with_final(prev, "ㄷ"), 0.3, "ㄷ irregular"))   # 들어 듣
        else:
            out.append((base, 0.1, ""))                                          # 주어 주, 되어 되
            out.append((base[:-1] + with_final(prev, "ㅅ"), 0.4, "ㅅ irregular"))   # 나아 낫, 지어 짓
            out.append((base + "으", 0.3, "ㅡ dropped"))                           # 모아 모으
    if lead == "ㅇ" and v == "ㅕ" and prev == "하":
        out.append((base, 0.0, "하다 verb"))                                       # 하여
    if v == "ㅏ" or v == "ㅓ":
        if not (lead == "ㅇ" and prev):
            out.append((inf, 0.0, ""))                                           # 가 가, 서 서, 만나 만나
        if lead == "ㄹ" and prev and final(prev) == "ㄹ":
            out.append((base[:-1] + with_final(prev, "") + syl("ㄹ", "ㅡ"), 0.2, "르 irregular"))   # 몰라 모르, 불러 부르
        if lead != "ㅇ":
            out.append((base + with_vowel(last, "ㅡ"), 0.3, "ㅡ dropped"))          # 써 쓰, 바빠 바쁘, 예뻐 예쁘
    if v == "ㅘ":
        out.append((base + with_vowel(last, "ㅗ"), 0.0, ""))                       # 봐 보, 와 오
        if lead == "ㅇ" and prev and not final(prev):
            out.append((base[:-1] + with_final(prev, "ㅂ"), 0.3, "ㅂ irregular"))   # 도와 돕
    if v == "ㅝ":
        out.append((base + with_vowel(last, "ㅜ"), 0.0, ""))                       # 줘 주, 배워 배우
        if lead == "ㅇ" and prev and not final(prev):
            out.append((base[:-1] + with_final(prev, "ㅂ"), 0.2, "ㅂ irregular"))   # 더워 덥, 고마워 고맙
    if v == "ㅕ":
        out.append((base + with_vowel(last, "ㅣ"), 0.0, ""))                       # 마셔 마시, 기다려 기다리
        out.append((inf, 0.2, ""))                                               # 켜 켜
    if v == "ㅐ" and last != "해":
        out.append((inf, 0.0, ""))                                               # 보내 보내
        for vv in ("ㅓ", "ㅏ"):
            out.append((base + syl(lead, vv, "ㅎ"), 0.4, "ㅎ irregular"))          # 그래 그렇, 빨개 빨갛
    if v == "ㅙ":
        out.append((base + with_vowel(last, "ㅚ"), 0.0, ""))                       # 봬 뵈
    if v in ("ㅔ", "ㅖ", "ㅟ", "ㅚ", "ㅢ"):
        out.append((inf, 0.1, ""))
    return out


def _honorific(stems: list[tuple[str, float, str]]) -> list[tuple[str, float, str]]:
    """가시 -> 가, 읽으시 -> 읽, 아시 -> 알: the honorific -시- taken off a stem (an ㄹ stem drops its ㄹ before it)."""
    out = list(stems)
    for s, c, n in stems:
        if len(s) >= 2 and s.endswith("시"):
            b = s[:-1]
            if b.endswith("으") and len(b) >= 2:
                out.append((b[:-1], c + 0.3, "honorific"))
            out.append((b, c + 0.3, "honorific"))
            if is_syl(b[-1]) and not final(b[-1]):
                out.append((b[:-1] + with_final(b[-1], "ㄹ"), c + 0.5, "honorific; ㄹ dropped"))   # 아시다시피 알다
    return out


_WILL = "will / must (-겠-)"


def _note(old: str, new: str) -> str:
    return f"{new}; {old}" if old else new


def _markers(stems: list[tuple[str, float, str]], past: bool = False) -> list[tuple[str, float, str]]:
    """The tense markers a stem may still carry before its ending: 가겠 -> 가 (-겠-), 되었 -> 되 (the past before any
    ending: 되었냐는), 남았겠 -> 남 (past and -겠-); after the past ending's own ㅆ, 하였었 -> 하 (past perfect)."""
    out = list(stems)
    for s, c, n in stems:
        if not s or not hangul(s) or s == "겠":
            continue
        if s.endswith("겠"):
            base = s[:-1]
            out.append((base, c + 0.1, n if _WILL in n else _note(n, _WILL)))
            if len(base) >= 2 and base.endswith("야"):           # 정해야겠는데: -아야겠-, must
                for s2, c2, n2 in _inf_stems(base[:-1]):
                    out.append((s2, c + c2 + 0.1, _note(n2, "will have to (-아야겠-)")))
            if final(base[-1]) == "ㅆ":
                for s2, c2, n2 in _inf_stems(base[:-1] + with_final(base[-1], "")):
                    out.append((s2, c + c2 + 0.1, _note(n2, "past; will / must (-었겠-)")))
        elif final(s[-1]) == "ㅆ" and s[-1] != "있":              # 있 is a stem of its own (있다, 재미있다)
            for s2, c2, n2 in _inf_stems(s[:-1] + with_final(s[-1], "")):
                out.append((s2, c + c2 + 0.1, _note(n2, "past perfect (-었었-)" if past else "past")))
    return out


@lru_cache(maxsize=512)
def verb_analyses(w: str) -> list[tuple[str, float, str]]:
    """(dictionary form in -다, cost, what was taken off) for every way ``w`` is a stem and an ending. (Kept for the
    next call with the same word, the copula's forms above all: a caller reads the list and never changes it.)"""
    out: list[tuple[str, float, str]] = []
    if not hangul(w):
        return out

    def add(stems, cost, label):
        for s, c, note in stems:
            if s and hangul(s) and s + "다" != w:
                out.append((s + "다", cost + c, f"{label}; {note}" if note else label))

    # past: a syllable with the final ㅆ, then a past ending
    for i in range(len(w) - 1, -1, -1):
        if final(w[i]) == "ㅆ":
            rest = w[i + 1:]
            if rest in PAST_TAILS:
                inf = w[:i] + with_final(w[i], "")
                add(_honorific(_markers(_inf_stems(inf), past=True)), 1.0, PAST_TAILS[rest])
            break
    for tail in _INF_ORDER:
        for inf in _cut(w, tail) if tail else [w]:
            add(_honorific(_markers(_inf_stems(inf))), (1.0 if tail else 1.4) + _INF_LATER.get(tail, 0.0),
                INF_TAILS[tail])
    for tail in _STEM_BY.get(w[-1], _STEM_ANY):
        for stem in _cut(w, tail):
            if (tail in _AFTER_FINAL and not final(stem[-1])) or (tail in _NOT_PAST and final(stem[-1]) == "ㅆ"):
                continue
            # a stem in ㅆ is the past, one in 겠 has -겠-: 썼네요 reaches 쓰다 through the form 썼다, and says so
            stems = [(s, c, _note(n, "past")) if final(s[-1]) == "ㅆ" and s[-1] not in "있겠"
                     else (s, c, _note(n, _WILL)) if len(s) >= 2 and s[-1] == "겠" else (s, c, n)
                     for s, c, n in _stem_variants(stem, tail)]
            if tail in SHELF_STEM_TAILS:
                # -으- never follows a vowel (나으련만 is 낫다, ㅅ irregular, not 나다); a tail the past has its own
                # entry for (으니) is left to that entry (오셨으니)
                stems = [(s, c, n) for s, c, n in stems if not (tail[0] == "으" and not final(s[-1]) and not n)
                         and not (tail in PAST_TAILS and final(s[-1]) == "ㅆ" and s[-1] not in "있겠")]
            add(_honorific(_markers(stems)), 1.0 + _LATER.get(tail, 0.0), STEM_TAILS[tail])
    return out


# A reading that is only a guess says so: its grammar note, which the card shows as it is, begins with this, and the
# result is ``weak`` (the card marks a weak reading, the hit rate does not count it). A rule's reading is a guess
# where a check of every word it newly read in the course and the shelf found it wrong more than about one time in
# twenty, and nothing in the word itself tells the right readings from the wrong ones.
GUESS = "a guess: "


# A noun that becomes a verb with 하다, 되다 or 드리다 after it: Wiktionary has the noun far more often than the verb
# (취직, 지연, 부탁 but not 취직하다, 지연되다, 부탁드리다); so with 받다, 시키다 and the adjective suffix 스럽다
# (상속받다, 오염시키다, 부담스럽다)
_LIGHT = {"하다": "noun + 하다 (do …)", "되다": "noun + 되다 (be …ed)", "드리다": "noun + 드리다 (do … for someone, humble)",
          "받다": "noun + 받다 (receive …, be …ed)", "시키다": "noun + 시키다 (make …, cause to …)",
          "스럽다": "noun + 스럽다 (full of …, …-like)",
          # and the adjectives a noun makes with 없다, 있다, 같다, 답다 (소리없이, 흥미있게, 무덤같은, 처녀다운)
          "없다": "noun + 없다 (without …, no …)", "있다": "noun + 있다 (with …, having …)",
          "같다": "noun + 같다 (like …)", "답다": "noun + 답다 (like a true …, worthy of …)",
          "만하다": "noun + 만하다 (as big as …)"}


def _light(key: str) -> tuple[str, str] | None:
    """취직하다 -> (취직, "noun + 하다 (do …)"): the noun (two syllables or more) such a verb is made from. For the
    others the noun must be a headword: 도와드리다 is 돕다 + 드리다, not a noun."""
    if key.endswith("만하다") and len(key) >= 5 and key[:-3] in dictionary().lem:     # 집채만하다: 집채 + 만하다
        return key[:-3], _LIGHT["만하다"]
    for tail, label in _LIGHT.items():
        noun = key[: -len(tail)]
        if key.endswith(tail) and len(noun) >= 2 and (tail == "하다" or noun in dictionary().lem or noun in CORE):
            return noun, label
        if tail == "스럽다" and key.endswith(tail) and len(noun) >= 2 and (noun + "하다" in dictionary().lem
                                                                        or noun + "하다" in CORE):
            return noun + "하다", f"…스럽다 (…-like), on the root of {noun}하다"    # 시원스럽다, 얌전스럽다
    return None


def _become(key: str) -> list[tuple[str, float, str]]:
    """따뜻해지다 -> 따뜻하다, 어려워지다 -> 어렵다, 지어지다 -> 짓다: the -아/어지다 of "become …" (and of the passive),
    for a verb in -지다 the data does not have."""
    d = dictionary()
    inf = key[:-2]                                  # the -아/-어 form: the form table knows most (지어 is 짓다 first)
    if len(key) < 3 or not key.endswith("지다") or d.known(key) or not hangul(inf) or final(inf[-1]) \
            or jamo(inf[-1])[1] not in "ㅏㅓㅐㅕㅘㅝㅙ":
        return []
    out = [(lem, 0.2 + 0.05 * i, "-아/어지다 (become …)") for i, lem in enumerate(d.lemmas_of(inf)) if lem.endswith("다")]
    return out + [(s + "다", c + 0.3, "-아/어지다 (become …)" + (f"; {n}" if n else "")) for s, c, n in _inf_stems(inf)]


def _adverb(word: str) -> list[tuple[str, float, str]]:
    """부지런히 -> 부지런하다, 깨끗이 -> 깨끗하다, 소리없이 -> 소리없다, 외로이 -> 외롭다: an adverb in -히 / -이 by
    the adjective it is made from (the data lists few such adverbs)."""
    if len(word) < 2 or not hangul(word) or word[-1] not in "히이":
        return []
    stem = word[:-1]
    f = final(stem[-1])
    if word[-1] == "히":
        return [(stem + "하다", 1.2, f"adverb (-히) of {stem}하다")]
    out = []
    if f == "ㅅ" and len(stem) >= 2:                # 깨끗이, 버젓이, 또렷또렷이: a 하다 adjective whose stem ends in ㅅ
        # (one syllable is a noun and its particle: 못이, 뜻이)
        out.append((stem + "하다", 1.3, f"adverb (-이) of {stem}하다"))
    if stem[-1] in ("없", "같"):                     # 하염없이, 한결같이
        out.append((stem + "다", 1.2, f"adverb (-이) of {stem}다"))
    if not f and len(stem) >= 2:                    # 외로이, 가벼이, 새로이: an ㅂ-irregular adjective
        adj = stem[:-1] + with_final(stem[-1], "ㅂ") + "다"
        out.append((adj, 1.3, f"adverb (-이) of {adj}; ㅂ irregular"))
    return out


# A verb after another's -아/어 form, written as one word: the auxiliary verbs (보조 용언), and the second verbs of
# compounds the data does not list, with what each adds (소스라쳐버린다 = 소스라치다 + 버리다, 지내온 = 지내다 + 오다)
AUX: dict[str, str] = {
    "버리다": "… completely, end up …-ing", "주다": "… for someone", "드리다": "… for someone (humble)",
    "달다": "… for me (asking)", "보다": "try …-ing", "보이다": "look …, seem", "오다": "come …-ing, have been …-ing",
    "가다": "go on …-ing, … away", "놓다": "… and leave it so", "두다": "… and keep it so",
    "있다": "be …-ed, be in the state", "내다": "… through, … out", "대다": "keep …-ing", "가지다": "having …, and then",
    "먹다": "… away, … for oneself", "들다": "… in, set upon", "넣다": "… in, into", "서다": "… and stand",
    "앉다": "… and sit", "오르다": "… up", "내리다": "… down", "다니다": "… about", "나다": "… out, forth",
    "나가다": "… out, away", "나오다": "… out, toward here", "던지다": "… and throw", "넘기다": "… over",
    "흐르다": "… and flow", "보내다": "… and send off", "올리다": "… up",
}


# The verbs whose -아/어 form is spelled like an ㄹ verb's (걸어 = 걷다 or 걸다, 길어 = 긷다 or 길다, 불어 = 붇다 or 불다):
# which of the two a compound is made on, the spelling does not say
_D_IRREGULAR = {"듣다", "걷다", "묻다", "싣다", "깨닫다", "긷다", "붇다", "눋다", "일컫다"}
# ... but for 들어: 듣다 before a verb of trying or of doing a favour (들어 보세요, 들어주다), 들다 before any other
# (들어앉다, 들어 올리다)
_LISTEN = {"보다", "주다", "드리다", "달다"}


def _aux(word: str) -> list[tuple[str, float, str, tuple[str, str] | None]]:
    """(main verb in -다, cost, grammar note, its noun if the data has only that) for every way ``word`` is a verb's
    -아/어 form and another verb of ``AUX`` after it. Tried after every reading of the word as it stands (the data
    lists the common compounds: 잃어버리다, 돌아오다)."""
    d = dictionary()
    out: list[tuple[str, float, str, tuple[str, str] | None]] = []
    if len(word) < 2 or not hangul(word):
        return out
    for k in range(1, len(word)):
        inf, rest = word[:k], word[k:]
        if final(inf[-1]) or jamo(inf[-1])[1] not in "ㅏㅓㅐㅕㅘㅝㅙ":
            continue
        found = [(rest, 0.0, "")] if rest in AUX else []
        found += [(lem, 0.3, "") for lem in d.lemmas_of(rest) if lem in AUX]
        found += [(lem, c - 1.0, lab) for lem, c, lab in verb_analyses(rest) if lem in AUX]
        # 달다 "do … for me" is only ever 달라(고), 다오, 다고: 켜달고 is 켜 + 달고 "lit and hung"
        found = [f for f in found if f[0] != "달다" or rest.startswith(("달라", "달란", "달래", "다오", "다고"))]
        if not found:
            continue
        table = [lem for lem in d.lemmas_of(inf) if lem.endswith("다")]
        mains: list[tuple[str, float, str, tuple[str, str] | None]] = []
        for s, c, note in _inf_stems(inf):
            main = s + "다"
            if main == "이다" or (not note and inf[-1] in "아어" and s[-1:] and not final(s[-1])
                                  and jamo(s[-1])[1] == jamo(inf[-1])[1]):
                continue                            # 여보게 is no 이다 + 보다; 자아내다: 자아 is 잣다's, never 자다's
            light = None
            if main not in d.lem:
                light = _light(main)                # 도둑질하여가지고: 도둑질하다, which the data has as 도둑질
                if not light or (light[0] not in d.lem and light[0] not in CORE):
                    continue
            if main in table:                       # the form table knows the form: its order (펴 is 펴다, then 피다)
                c = 0.05 * table.index(main)
            mains.append((main, c, note, light))
        # a form that is an ㄷ verb's and an ㄹ verb's (걸어: 걷다, 걸다), both in the data: either, a guess
        d_verb = next((m[0] for m in mains if m[0] in _D_IRREGULAR and m[0] != "듣다"), "")
        l_verb = d_verb[:-2] + with_final(d_verb[-2], "ㄹ") + "다" if d_verb else ""
        unsure = bool(d_verb) and any(m[0] == l_verb for m in mains)
        for main, c, note, light in mains:
            for aux, c2, lab in found:
                if main == aux or (inf == "들어" and main == ("들다" if aux in _LISTEN else "듣다")):
                    continue                        # 가갔니 is no 가다 + 가다
                g = f"-아/어 {aux} ({AUX[aux]})" + (f"; {lab}" if lab else "") + (f"; {note}" if note else "")
                if unsure and main in (d_verb, l_verb):
                    g = f"{GUESS}{g}; {inf} is {d_verb}'s form as well as {l_verb}'s: which verb it is here is not sure"
                # 뛰어나갔다 is 뛰다 + 나가다 before 뛰어나다 + 가다: the longer second verb first
                out.append((main, 1.6 + c + c2 - 0.1 * (len(aux) - 2), g, light))
    return out


# the syllables the copula's endings begin with where its 이 is left out after a vowel (양과자 is no 양과 + (이)자,
# 금세기 no 금세 + (이)기, 장가든 no 장가 + (이)든)
_SHORT_COPULA = frozenset("다고니냐라며면지야요나래랴므거건던구군네세시신십셨겠")
# ... its honorific forms (-시-) only after a question word (어디신가요, 누구십니까): 그대신 is 그 대신
_SHORT_HONORIFIC = {"어디", "누구", "언제", "얼마", "무엇", "뭐", "무어"}
# what an ending says of the copula, where that differs from what it says of a verb
_COPULA_LABEL = {"so that / -ly (-게)": "…, do you suppose? (-게, asking the listener to guess: 뉘 집이게)"}
# the copula's forms that no ending rule gives (이야, not 이어, is its informal form)
_COPULA_SELF = {"이다": "plain form", "이야": "casual (-야)"}


def _copula(word: str) -> list[tuple[str, str, str, float]]:
    """Candidates (key, how, grammar note, cost) for every way ``word`` is a noun and the copula 이다 in one of its
    forms (사람이었었다, 웬일이냐, 신성이니). After a vowel its 이 is often left out (목소리다 = 목소리이다,
    처녀였었다) or written as a final on the noun (하룬들 = 하루인들, 호욀세 = 호외일세); in speech 말야 is 말이야.
    The noun may be a verb's -ㅁ / -음 form (함이리라, 뛰어나왔음이리라: written Korean's "it must be that …")."""
    d = dictionary()
    out: list[tuple[str, str, str, float]] = []
    if len(word) < 2 or not hangul(word):
        return out

    for i in range(1, len(word)):
        noun, rest = word[:i], word[i:]
        splits = []                                   # (noun, the copula written out in full, short)
        lead, v, f = jamo(rest[0])
        if lead == "ㅇ" and v == "ㅣ" and f in ("", "ㄴ", "ㄹ", "ㅁ", "ㅂ"):
            splits.append((noun, rest, False))
        elif not final(noun[-1]):
            if lead == "ㅇ" and v in ("ㅕ", "ㅖ"):        # 였 = 이었, 여서 = 이어서, 예요 = 이에요
                splits.append((noun, "이" + syl("ㅇ", "ㅓ" if v == "ㅕ" else "ㅔ", f) + rest[1:], True))
            elif rest[0] in _SHORT_COPULA:               # 목소리다, 편지고, 신성이니 / 자유니, 상태면, 어디신가요
                splits.append((noun, "이" + rest, True))
        elif rest == "야":                             # spoken: 말야 = 말이야
            splits.append((noun, "이야", True))
        f = final(word[i - 1])
        if f in ("ㄴ", "ㄹ", "ㅁ", "ㅂ") and i >= 2:      # 하룬들 = 하루 + 인들, 호욀세 = 호외 + 일세
            splits.append((word[:i - 1] + with_final(word[i - 1], ""), syl("ㅇ", "ㅣ", f) + rest, "final"))
        for noun, full, short in splits:
            if not noun or (short and len(noun) < 2 and full != "이야"):   # 라고 is never 라 "la" + (이)고
                continue
            if short is True and full[1] in "시신십셨" and noun not in _SHORT_HONORIFIC:
                continue
            verbal = [a for a in verb_analyses(noun) if a[2].startswith("-ing, the fact of")] \
                if final(noun[-1]) == "ㅁ" and not short else []
            if not verbal and not _nominal(noun):
                continue
            if full.startswith(("이는", "이느")):           # the copula never takes -는 (인데, 인지: not 이는데)
                continue
            senses = d.senses(noun)
            if not short and (noun + "이" in d.lem or noun + "이" in CORE) and senses \
                    and all(p == "name" for p, _ in senses):
                continue                                  # 사나이게 is 사나이, not the city of 사나 + 이게
            ana = [("이다", 1.0, _COPULA_SELF[full])] if full in _COPULA_SELF \
                else [a for a in verb_analyses(full) if a[0] == "이다"]
            # Where the 이 is left out the word shows nothing of the copula but an ending, and a noun with a syllable
            # after it is as often a longer word the data lacks (원고지, 금세기, 흘기고 of 흘기다): a guess. Not where
            # the form can be nothing else (처녀였었다: 였 = 이었; 말야 after a consonant), is the plain 다 that ends
            # a sentence (목소리다), or is honorific after a question word (어디신가요). A guess too: 이 written on
            # the noun as a final (전일세 is 전 + 일세, though 하룬들 is 하루), and the full form after a vowel on a
            # noun that is a verb's stem as well: that verb's own form in an older spelling (내이며 = 내며, 서리인 =
            # 서린) as often as the copula (십육 세이고)
            easy = noun in COMMON_NOUNS                    # 일이니 is 일 + 이니, not 일이 "one or two" + 니
            guess = short == "final" or (short is True and rest not in ("야", "다") and rest[0] not in "시신십셨"
                                         and jamo(rest[0])[:2] not in (("ㅇ", "ㅕ"), ("ㅇ", "ㅖ")))
            guess = guess and not easy                     # 누구냐, 친구니까: the commonest nouns are themselves
            if not short and not final(noun[-1]) and any(p in ("verb", "adj") for p, _ in d.senses(noun + "다")):
                guess = True
            for _, c, lab in ana:
                lab = _COPULA_LABEL.get(lab, lab)
                cost = c + 0.3 + (0.65 if short == "final" else 0.4 if short else 0.0)
                if not short and noun + "이" in d.lem and not easy:   # 고양이다: 고양이 + 다 before 고양 + 이다
                    cost += 0.3
                how = f", {word} = {noun}{full}" if short else ""
                if _nominal(noun):
                    out.append((noun, "particle", f"{GUESS if guess else ''}copula 이다 (is){how}: {lab}",
                                cost + (0.6 if len(noun) == 1 and not easy else 0.0)))
                for lem, vc, vlab in verbal:
                    # 일어남이라 = 일어나다 + -ㅁ + 이라; a noun the data has comes first (셈이니 is 셈 + 이니, not 세다),
                    # but for 하다 (함이리라: 하다 + -ㅁ, before 함 "a box")
                    vcost = cost + vc - 1.0 if not _nominal(noun) or lem == "하다" else cost + vc - 0.4
                    out.append((lem, "ending", f"{vlab} + copula 이다 (is): {lab}", vcost))
    return out


# pronouns and the commonest nouns: with a particle on, they beat a verb form spelled the same (나는 "I + topic",
# not 날다 "to fly"; 저는, 제가, 이건, 거기에)
COMMON_NOUNS = {"나", "저", "너", "우리", "저희", "그", "그녀", "이", "거", "것", "이것", "그것", "저것", "뭐", "무엇", "누구",
                "여기", "거기", "저기", "어디", "언제", "지금", "오늘", "내일", "어제", "제", "내", "네", "때", "집", "물", "말",
                "돈", "일", "날", "씨", "분", "사람", "친구", "학교", "회사", "시간", "이름", "한국", "한국어", "영어", "밥", "책", "차",
                "사이"}

# endings that mark a word as a verb (so a verb reading beats a noun spelled the same: 가요 "go", not "song")
# far more often a verb (-ㄹ; 해도 "even if one does") than the noun spelled so (해도 "a sea chart")
VERB_LIKE = {"할", "갈", "볼", "올", "될", "할까", "갈까", "해도"}
VERB_NA = {"오나", "보나", "자나", "주나"}                    # 오나 (봐요) is 오다 + 나 far more often than 오 "five" + 나 "or"
# Sino-Korean digits: the number is a sense of its own (Wiktionary files most of them under the hanja); first where
# the other meaning is rare (육 "meat", 칠 "lacquer"), second where it is common (팔 "arm", 일 "work")
SINO_FIRST = {"육", "칠", "삼", "오", "십", "구"}
_VERBAL = re.compile(r"(?:요|니다|니까|ㅆ어|습니다)$")


def norm_word(w) -> str:
    """No apostrophe is ever part of a Korean word: a quoted title keeps its particle (김소월의 '진달래꽃'은)."""
    return generic_norm(w).replace("'", "")


def segment(text: str) -> list[dict]:
    """Korean is written with spaces between eojeol: split on them and on punctuation. A closing quote inside an
    eojeol ('진달래꽃'은) stays in the token's text and is left out of its key (진달래꽃은)."""
    toks = simple_segment(text)
    for t in toks:
        if t["k"] and "'" in t["k"]:
            t["k"] = t["k"].replace("'", "") or None
    return toks


TABLE = kaikki.Table(LANG)


def _tsv(name: str, kind: str = "L") -> dict[str, str]:
    out: dict[str, str] = {}
    path = kaikki.DICT_ROOT / LANG / name
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            p = line.split("\t")
            if len(p) == 3 and p[0] == kind:
                out.setdefault(p[1], p[2])
    return out


# our own glosses (``dict/ko/core_ko_en.tsv``, src "core") for words of the courses that the Wiktionary data has no
# entry for and no rule here reaches (분실물, 인분): never a second opinion on a word the data has
CORE: dict[str, str] = _tsv("core_ko_en.tsv")
# ... and, in the same file (its S lines), the few words the data has only in another sense than the one a learner
# meets (기생 only as "parasitism", 너 only as "four"): that sense, shown before the data's own
MORE: dict[str, str] = _tsv("core_ko_en.tsv", "S")
# a gloss that is only a name, or only says which word this is a form of ("topic-marked form of 나"), is weak
_WEAK = re.compile(r"^(?:(?:(?:a |an )?(?:korean )?(?:male |female )?(?:given name|surname|family name)[^;]*|"
                   r"[^;]*\b(?:marked|tense|honorific|polite|informal|formal|plain|indicative|assertive|interrogative|"
                   r"imperative|propositive|connective|adnominal|past|future|present) form of\b[^;]*)(?:; |$))+$", re.I)


def dictionary() -> kaikki.Table:
    return TABLE.load()


_DIGIT = dict(zip("일이삼사오육칠팔구", range(1, 10)))
_UNIT = {"십": 10, "백": 100, "천": 1000}


def sino_number(w: str) -> int | None:
    """오천 -> 5000, 이십오 -> 25, 삼백 -> 300, 만 -> 10000: Sino-Korean numbers written in Hangul (two syllables or more)."""
    if len(w) < 2 or len(w) > 12 or any(c not in _DIGIT and c not in _UNIT and c != "만" for c in w):
        return None
    total = section = 0
    digit = None
    last_unit = 10 ** 9
    for c in w:
        if c in _DIGIT:
            if digit is not None:
                return None
            digit = _DIGIT[c]
        elif c in _UNIT:
            u = _UNIT[c]
            if u >= last_unit:
                return None
            section += (digit or 1) * u
            digit, last_unit = None, u
        else:                                       # 만
            section += digit or 0
            total += (section or 1) * 10000
            section, digit, last_unit = 0, None, 10 ** 9
    return total + section + (digit or 0)


def candidates(word: str) -> list[tuple[str, str, str, float]]:
    """(key, how, grammar note, cost) to try for a normalised word, cheapest first."""
    out: list[tuple[str, str, str, float]] = []
    verbal = bool(_VERBAL.search(word)) or any(final(c) == "ㅆ" for c in word[-3:-1])
    out.append((word, "exact", "", 0.0))
    light = _light(word)
    if light and not dictionary().known(word):                       # the dictionary form itself: 취직하다, 지연되다
        out.append((light[0], "ending", f"plain form; {light[1]}", 2.2))
    for key, cost, label in [(word, 1.0, "plain form")] + verb_analyses(word):
        if key != word:
            out.append((key, "ending", label, cost - (0.6 if key in PREFER else 0.0)))
            light = _light(key)
            if light:                                                 # a 하다 / 되다 verb the data lacks: its noun
                out.append((light[0], "ending", f"{label}; {light[1]}", cost + 1.2))
        for key2, c2, label2 in _become(key):                         # 따뜻해져요 -> 따뜻해지다 -> 따뜻하다
            out.append((key2, "ending", f"{label}; {label2}", cost + c2))
            light = _light(key2)
            if light and not dictionary().known(key2):                # 불리해지다 -> 불리하다 -> 불리
                out.append((light[0], "ending", f"{label}; {label2}; {light[1]}", cost + c2 + 1.2))
    later: list[tuple[str, str, str, float]] = []
    for noun, ps in _strip_particles(word):
        # 그래요 is 그렇다, 이래요 이렇다: never 그 + 래요 first; 나라는 is 나라 + 는, not 나 + 라는
        common = (noun in COMMON_NOUNS and "래요" not in ps and not any(p in SHELF_PARTICLES for p in ps)
                  and not (ps[0][1:] in PARTICLES and noun + ps[0][0] in dictionary().lem))
        cost = 0.1 * len(ps) if common else 0.9 * len(ps) + (0.6 if len(noun) == 1 else 0.0)
        cost += (0.1 if word in VERB_NA else 0.0) + sum(_PART_LATER.get(p, 0.0) for p in ps)
        if ps[0] in SHELF_PARTICLES and "이" + ps[0] in PARTICLES and noun.endswith("이") and noun[:-1] in dictionary().lem:
            cost += 0.8                       # 길이라 is 길 + 이라 before it is 길이 "length" + 라
        label = " + ".join(f"{p}: {PARTICLES[p][1]}" for p in ps)
        out.append((noun, "particle", label, cost))
        if noun == "게" and ps[0] in ("로구나", "라", "랍니다", "라니"):     # 쉰 게로구나 = 쉰 것이로구나, not a crab
            out.append(("것", "particle", f"게 = 것이 (것 + 이); {label}", cost - 0.3))
        elif noun == "함" and ps[0] in ("이라", "이니", "이오", "이며", "이라니", "이랍니다", "이로구나"):
            # 장만하려 함이라: 하다 + -ㅁ + the copula, before 함 "a box" (as 함이리라 is)
            out.append(("하다", "ending", f"-ing, the fact of …-ing (-ㅁ) + {label}", cost - 0.3))
        if len(ps) == 1 and noun.endswith("지") and len(noun) >= 3:     # 커졌는지를, 판단하는지에: -지 with a particle
            for key, c, lab in verb_analyses(noun):
                out.append((key, "ending", f"{lab} + {label}", c + 0.3))
        elif len(ps) == 1 and len(noun) >= 2 and (final(noun[-1]) == "ㅁ" or noun.endswith("기")) and not _nominal(noun):
            # 정결함을, 거나해짐을, 하학하기가: a verb's -ㅁ / -음 / -기 form with a particle
            for key, c, lab in verb_analyses(noun):
                if lab.startswith(("-ing, the fact of", "-ing (-기)")):
                    later.append((key, "ending", f"{lab} + {label}", c + 0.3))
        elif len(ps) == 1 and len(noun) >= 3 and noun.endswith(("고", "느니")) and noun not in dictionary().lem:
            # 길다고는, 생겼다느니보다: a reported ending with a particle on
            for key, c, lab in verb_analyses(noun):
                if "(reported" in lab or "-느니" in lab:
                    later.append((key, "ending", f"{lab} + {label}", c + 0.3))
    # the readings of the shelf's older style come after all the others: where they cost the same, the others win
    out += later
    for key, cost, label in _adverb(word):                            # 부지런히 -> 부지런하다
        out.append((key, "ending", label, cost))
        light = _light(key)
        if light and not dictionary().known(key):                     # 소리없이 -> 소리없다 -> 소리
            # 가만가만히 is the adverb 가만가만 + 히, 소리없이 is 소리 + 없다; but the noun of a 하다 adjective the
            # data lacks is a guess, as often another word spelled the same (유심히 is no 유심 "SIM card")
            sure = key.endswith(("없다", "같다")) or any(p == "adv" for p, _ in dictionary().senses(light[0]))
            out.append((light[0], "ending", f"{'' if sure else GUESS}{label}; {light[1]}", cost + 1.2))
    for key, cost, label, light in _aux(word):                        # 소스라쳐버린다 -> 소스라치다
        out.append((light[0], "ending", f"{label}; {light[1]}", cost + 1.2) if light else (key, "ending", label, cost))
    out += _copula(word)                                              # 웬일이냐, 목소리다, 하룬들
    if (verbal or word in VERB_LIKE) and word not in dictionary().phrases:
        out[0] = (word, "exact", "", 1.6)             # 가요 is "song", but far more often "goes"; 할 "will do", not "a tenth"
    seen: dict[str, int] = {}
    uniq: list[tuple[str, str, str, float]] = []
    for c in out:
        if c[0] in seen:
            i = seen[c[0]]
            # 먹다가 is 먹다 + -다가, not the verb 먹다 with the subject particle 가: where a verb's dictionary form
            # is reached both ways, the ending is the reading
            if c[3] < uniq[i][3] and not (uniq[i][1] == "ending" and c[1] == "particle" and _verb_word(c[0])
                                          and not _verb_only_ending(c[0], uniq[i][2])):
                uniq[i] = c
            continue
        seen[c[0]] = len(uniq)
        uniq.append(c)
    return sorted(uniq, key=lambda c: c[3])


def _verb_only_ending(lem: str, gram: str) -> bool:
    """Is ``gram`` an ending that an adjective, the past or -겠- takes as it is (-군, -구나, -다는 …) on the bare stem
    of a verb, which takes -는군, -ㄴ다는? 박군 is not 박다 + -군."""
    if not gram.startswith(_DESCRIBING) or "past" in gram or "-겠-" in gram:
        return False
    if lem in CORE:
        return not CORE[lem].startswith("to be ")
    return not any(p == "adj" for p, _ in dictionary().senses(lem))


def _verb_word(key: str) -> bool:
    """Is ``key`` the dictionary form of a verb or an adjective, and nothing else?"""
    if not key.endswith("다"):
        return False
    if key in CORE:
        return bool(_TO.match(CORE[key]))
    senses = dictionary().senses(key)
    return bool(senses) and all(p in ("verb", "adj") for p, _ in senses)


def _senses(key: str, mine: dict) -> list[dict]:
    d = dictionary()
    out = []
    if key in mine:
        out.append({"src": "mine", "text": mine[key]})
    if key in CORE or key in MORE:
        out.append({"src": "core", "text": CORE.get(key) or MORE[key]})
    # one sense per Wiktionary entry, the usual word first (시장: market, mayor, hunger)
    wik = [{"src": "wiktionary", "text": t, "pos": p} for p, t in d.senses(key)]
    if wik and (key in _DIGIT or key in _UNIT or key == "만") and not any(s["pos"] == "num" for s in wik):
        n = _DIGIT.get(key) or _UNIT.get(key) or 10000
        num = {"src": "rule", "text": f"{n:,} (Sino-Korean number)", "pos": "num"}
        wik.insert(0 if key in SINO_FIRST else 1, num)
    out += wik
    return out


_NOMINAL = {"noun", "name", "num", "counter", "pron"}
_TO = re.compile(r"(?:\([^)]*\) )?to ")              # how our own gloss of a verb or an adjective begins


def _strong(senses: list[dict]) -> bool:
    return any(s["src"] != "wiktionary" or not _WEAK.match(s["text"]) for s in senses)


# Rare verbs the form table files common forms under, which any other reading comes before: 하였다, 하였습니다,
# 하여서 are 하다 (the 하였- of written Korean), not 하이다 "to make (someone) do", which the table lists them under
# alone; 썼소, 썰게요 are 쓰다, 썰다, not 써다 "to saw"
_RARE = {"하이다", "써다"}
# a form the table files under a verb it is no form of (들어보다 is 듣다 + 보다, not 주워듣다 "to overhear")
_MISFILED = {("들어보다", "주워듣다")}
# Words a rule reads wrongly, where nothing in the word tells the rule so: left unanswered. 낫세 is 나쎄 "(that) age",
# not 낫다 + -세; 부락스런 is no 부락 "village" + 스럽다
_UNREAD = {"낫세", "부락스런", "부락스러운"}

# Spellings a modern reader meets in these transcriptions of the 1920s-30s (and in their speech), read as the modern
# spelling when the word as written is not found, never otherwise: (written, modern, where, what it is). ``where`` is
# "in" (anywhere), "start" or "end" of the word. The result carries ``modern`` and says "read as …".
_RESPELL: list[tuple[str, str, str, str]] = [
    ("읍니", "습니", "in", "the spelling before 1988 (-읍니다 for -습니다)"),
    ("세째", "셋째", "start", "the spelling before 1988"), ("네째", "넷째", "start", "the spelling before 1988"),
    ("웃", "윗", "start", "the spelling before 1988 (웃- for 윗-)"),
    ("드냐", "더냐", "in", "an older spelling (-드- for -더-)"), ("드니", "더니", "in", "an older spelling (-드- for -더-)"),
    ("드라", "더라", "in", "an older spelling (-드- for -더-)"), ("시요", "시오", "end", "an older spelling (-시요 for -시오)"),
    ("꺼정", "까지", "end", "an older or dialect form of 까지"), ("보담", "보다", "end", "an older form of 보다 (than)"),
    ("남비", "냄비", "start", "an older spelling"), ("짖궂", "짓궂", "start", "an older spelling"),
    ("어떻해", "어떡해", "start", "a common misspelling"), ("자미", "재미", "start", "an older form"),
    ("설흔", "서른", "start", "an older spelling"), ("왼종일", "온종일", "start", "an older form (왼- for 온-, whole)"),
    ("왼몸", "온몸", "start", "an older form (왼- for 온-, whole)"), ("막걸이", "막걸리", "start", "an older spelling"),
    ("이애", "얘", "start", "an older spelling (이애 = 이 아이)"), ("다달아", "다다라", "start", "an older spelling"),
    ("다달았", "다다랐", "start", "an older spelling"), ("일찌기", "일찍이", "start", "the spelling before 1988"),
    ("으례히", "으레", "start", "an older spelling"), ("으례", "으레", "start", "an older spelling"),
    ("곱배기", "곱빼기", "start", "the spelling before 1988"), ("아니오", "아니요", "start", "an older spelling"),
    ("고만", "그만", "start", "고만-, a smaller-sounding 그만-"),
]
# The spoken -구 / -두 / -루 for -고 / -도 / -로, read the same way, but only where what comes out is that ending or
# particle on a word (끊구 = 끊고, 걱정두 = 걱정도, 어디루 = 어디로) or an adverb (아직두, 그래두, 바루): 열두 is twelve,
# not 열도 "an archipelago"
_SPOKEN: list[tuple[str, str, str]] = [
    ("구", "고", "spoken -구 for -고"), ("구요", "고요", "spoken -구 for -고"), ("구는", "고는", "spoken -구 for -고"),
    ("두", "도", "spoken -두 for -도"), ("루", "로", "spoken -루 for -로"),
]
# Forms of today's Korean that the rules above do not take apart: said as what they are short for, with no
# ``modern`` (they are not old spellings). 터 and the copula run together (-ㄹ 테니까, -ㄹ 텐데); 스런 for 스러운
_SHORT: list[tuple[str, str, str, str]] = [
    ("테", "터이", "start", "테 = 터이 (터, what one means or expects, + the copula: -ㄹ 테니 = since … will)"),
    ("텐", "터인", "start", "텐 = 터인 (터, what one means or expects, + the copula: -ㄹ 텐데 = … would, must …, but)"),
    ("텔", "터일", "start", "텔 = 터일 (터, what one means or expects, + the copula)"),
    ("스런", "스러운", "end", "스런, short for 스러운"),
]
# 하 contracted (한글 맞춤법 40): its ㅎ joins the next consonant (똑똑치 = 똑똑하지, 억제키 = 억제하기, 탈출케 =
# 탈출하게), or after ㄱ, ㄷ, ㅂ, ㅅ it goes altogether (생각지 = 생각하지, 넉넉지 = 넉넉하지): at the end of the word, or
# with one of these particles after it (넉넉지는, 시원치도). 둘러치느라고 is the verb 둘러치다
_HA = {"치": "하지", "키": "하기", "케": "하게", "타": "하다"}
_AFTER_HA = {"는", "도", "만", "를", "요", "가", "에", "로", "고"}


def _respellings(word: str) -> list[tuple[str, str, str]]:
    """(the word as a modern reader reads it, what was changed, kind) for each change that applies to ``word``. The
    kind is "old" (an older or dialect spelling), "spoken" (-구, -두, -루) or "same" (today's Korean, written out)."""
    out: list[tuple[str, str, str]] = []
    if not hangul(word):
        return out
    for old, new, where, what in _RESPELL + _SHORT:
        kind = "same" if (old, new, where, what) in _SHORT else "old"
        if where == "start" and word.startswith(old):
            out.append((new + word[len(old):], what, kind))
        elif where == "end" and word.endswith(old) and len(word) > len(old):
            out.append((word[:-len(old)] + new, what, kind))
        elif where == "in" and old in word[1:]:
            out.append((word[0] + word[1:].replace(old, new), what, kind))
    for old, new, what in _SPOKEN:
        if word.endswith(old) and len(word) > len(old):
            out.append((word[:-len(old)] + new, what, "spoken"))
    for k in range(1, len(word)):
        c = word[k]
        if (c in _HA or (c == "지" and final(word[k - 1]) in ("ㄱ", "ㄷ", "ㅂ", "ㅅ"))) \
                and (k == len(word) - 1 or word[k + 1:] in _AFTER_HA):
            w2 = word[:k] + _HA.get(c, "하지") + word[k + 1:]
            out.append((w2, f"하 contracted ({word} = {w2})", "same"))
    if word.endswith("그려") and len(word) > 3:          # 갑시다그려, 계십니다그려: an old-fashioned emphasis
        out.append((word[:-2], f"{word[:-2]} + 그려 (after an ending: an old-fashioned emphasis)", "same"))
    for n in range(2, len(word) // 2 + 1):              # 자꾸자꾸, 깊이깊이, 날마다날마다: an adverb said twice
        if word[:n] == word[n:2 * n] and any(p == "adv" for p, _ in dictionary().senses(word[:n])):
            out.append((word[n:], f"{word[:n]} said twice for weight", "same"))   # (not a sound word: 추적추적)
    k = word.find("디", 1)                               # 크디큰, 곱디고운, 가늘디가는: the adjective twice, "very"
    if 0 < k < len(word) - 1 and jamo(word[k + 1])[:2] == jamo(word[0])[:2]:
        out.append((word[k + 1:], "-디- between an adjective and itself: very (크디큰 = very big)", "same"))
    return out


# verbs whose -려고 is said -ㄹ라구 as often as an ㄹ verb's -라고 is spelled so (갈라구 = 가려고, or 갈다 + 라고)
_RYEO = {"가다", "사다", "자다", "나다", "주다", "서다", "파다", "타다", "쓰다", "지다", "치다", "까다", "기다"}


def _spoken_ok(w2: str, r: dict) -> bool:
    """Is ``r``, what the spoken -구 / -두 / -루 form was read as, a reading of that ending or particle?"""
    if r["lemma"] == w2:                                # the whole word is a headword: only an adverb (아직도, 바로)
        return any(x.get("pos") in ("adv", "conj", "intj") for x in r["senses"])
    if "reported order or request" in r["gram"] and len(w2) >= 3 and final(w2[-3]) == "ㄹ":
        return w2[:-3] + with_final(w2[-3], "") + "다" not in _RYEO
    return True


# The second half of a compound noun the data does not list, with what it adds (진달래꽃, 연못가, 두붓물, 시골쥐),
# and a prefix it seldom lists with its noun (금도끼 a gold axe, 은방울, 쇠도끼, 맨가슴): tried only for a word
# nothing else reads, and only with a first noun of two syllables or more
_HEADS = {"꽃": "flower", "잎": "leaf", "풀": "grass", "물": "water",
          "가": "edge, side; after a Sino-Korean noun, one who does it (家: 문학가 = a man of letters)", "소리": "sound",
          "빛": "colour, light", "길": "road, way", "집": "house; inn, shop", "쥐": "mouse", "짐": "load, burden"}
_PREFIX = {"금": "gold", "은": "silver", "쇠": "iron", "맨": "bare"}
_INITIAL = re.compile(r"^([a-z])([가-힣]+)$")
# what a letter standing for a name is the name of: a person by title, a school, a firm, a place (B사감, C여학교).
# Any other word after a letter is a word with the letter in it (T셔츠, K리그, U턴), which this rule does not read
_TITLES = frozenset("""여사 사감 선생 선생님 박사 교수 부인 사장 과장 부장 기자 의원 학교 여학교 소학교 중학교 대학
    대학교 회사 은행 병원 신문 여관 호텔 상회 상점 그룹 전자 건설 마을 고을 동리""".split())


def _nominal(key: str) -> bool:
    return key in CORE or any(p in _NOMINAL for p, _ in dictionary().senses(key))


def _initial(word: str, mine: dict) -> dict | None:
    """B사감이, t는, k군: a letter standing for a name, and the Hangul after it (a title, a particle)."""
    m = _INITIAL.match(word)
    if not m:
        return None
    rest = m.group(2)
    r = _bare(rest) or lookup(rest, mine)                   # t는, t의, h란: the particles, not 의 "righteousness"
    if not r["found"] or r["weak"] or (r["how"] != "particle" or r["lemma"] != rest) and (
            len(r["lemma"]) < 2 or r["lemma"] not in _TITLES):
        return None                                         # k군, h장: a one-syllable title the data glosses otherwise
    what = f"{m.group(1).upper()}: an initial standing for a name"
    r.update(word=word, rom=m.group(1).upper() + " " + r["rom"], path=[word] + r["path"],
             gram=f"{what}; {r['gram']}" if r["gram"] else what)
    return r


def _parts(word: str, mine: dict) -> dict | None:
    """금모래 = 금 (gold) + 모래; 진달래꽃이었습니다 = 진달래 + 꽃 (flower) + 이었습니다; 두붓물 = 두부 + ㅅ + 물. Each
    is a guess (``GUESS``): of the compounds this read in the shelf, one in six was another word (복사꽃 is no copy,
    기생집 no parasitism, 금학기 no gold)."""
    if not hangul(word) or len(word) < 3:
        return None
    if word[0] in _PREFIX:
        r = _lookup(word[1:], mine)
        # 은전이 is 은전 + 이, not 은 + 전이: not where the rest is as well a one-syllable noun and its particle
        if r["found"] and not r["weak"] and len(r["lemma"]) >= 2 and _nominal(r["lemma"]) and not (
                r["lemma"] == word[1:] and any(len(n) == 1 for n, _ in _strip_particles(word[1:]))):
            what = f"{GUESS}{word[0]}- ({_PREFIX[word[0]]}) + {r['lemma']}"
            r.update(word=word, rom=romanise(word), path=[word] + r["path"], weak=True,
                     gram=f"{what}; {r['gram']}" if r["gram"] else what)
            return r
    for k in range(2, len(word)):
        for head, what in _HEADS.items():
            if not word.startswith(head, k):
                continue
            first = noun = word[:k]
            if not _nominal(first) and final(first[-1]) == "ㅅ":
                noun = first[:-1] + with_final(first[-1], "")                  # 두붓물, 보랏빛: the ㅅ between two nouns
            if not _nominal(noun) or (head == "가" and not final(first[-1])):
                continue                                                       # 아기가 is 아기 + the subject 가
            r = _lookup(word[k:], mine)
            senses = _senses(noun, mine)
            senses = [x for x in senses if x.get("pos", "noun") in _NOMINAL] or senses    # 자줏빛: 자주 "purple"
            if r["found"] and not r["weak"] and r["lemma"] == head and _strong(senses):
                g = f"{GUESS}{word[:k + len(head)]} = {noun} + {head} ({what})"
                d = dictionary()
                return {"ok": True, "found": True, "weak": True, "word": word, "rom": romanise(word), "credit": CREDIT,
                        "lemma": noun, "path": [word, noun], "how": "ending", "senses": senses, "also": [],
                        "gram": f"{g}; {r['gram']}" if r["gram"] else g,
                        "lemma_rom": romanise(noun) if _listed_word(noun) else d.rom.get(noun) or romanise(noun)}
    return None


def _about(word: str) -> dict | None:
    """칠팔십 = 70 or 80, 삼사 = 3 or 4, 십여 = ten-odd: a Sino-Korean number given as a round guess."""
    if len(word) < 2:
        return None
    text = ""
    a, b = _DIGIT.get(word[0]), _DIGIT.get(word[1])
    if a and b == a + 1 and (len(word) == 2 or word[2:] in _UNIT):
        u = _UNIT.get(word[2:], 1)
        text = f"{a * u:,} or {b * u:,}, about {a * u:,} to {b * u:,}"
    elif word.endswith("여") and sino_number(word[:-1]) is not None:
        text = f"{sino_number(word[:-1]):,}-odd, a little over {sino_number(word[:-1]):,}"
    elif word.endswith("여") and word[:-1] in _UNIT:
        text = f"{_UNIT[word[:-1]]:,}-odd, a little over {_UNIT[word[:-1]]:,}"
    if not text:
        return None
    return {"ok": True, "found": True, "weak": False, "word": word, "rom": romanise(word), "credit": CREDIT,
            "lemma": word, "path": [word], "how": "number", "gram": "Sino-Korean number, a round guess",
            "senses": [{"src": "rule", "text": text}], "also": [], "lemma_rom": romanise(word)}


# a particle or an ending by itself: one cut off by a quotation mark (”라고) or a bracket
_BARE = {"라고": "saying …, that … (the quoting particle -라고, after a quotation)",
         "이라고": "saying …, that … (the quoting particle -이라고, after a quotation)",
         "뿐더러": "not only …, but also (-ㄹ 뿐더러)"}


def lookup(raw, mine: dict | None = None) -> dict:
    """Look an eojeol up. -> {found, word, lemma, path, how, gram, rom, lemma_rom, senses, also, weak}; a word read
    as its modern spelling also has ``modern`` (기쁘겠읍니까 -> 기쁘겠습니까), and ``gram`` says what was changed."""
    word = norm_word(raw)
    if not word:
        return {"ok": True, "found": False, "word": "", "senses": [], "also": [], "credit": CREDIT}
    mine = mine or {}
    if word in _UNREAD and word not in mine:
        return {"ok": True, "found": False, "word": word, "rom": romanise(word), "lemma": "", "path": [word], "how": "",
                "gram": "", "senses": [], "also": [], "weak": False, "lemma_rom": "", "credit": CREDIT}
    out = _lookup(word, mine)
    if out["found"] and not out["weak"]:
        return out
    for w2, what, kind in _respellings(word):
        r = _lookup(w2, mine)
        if r["found"] and not r["weak"] and (kind != "spoken" or _spoken_ok(w2, r)):
            if kind != "same":
                what = f"{what}, read as {w2}"
                r["modern"] = w2
            elif word.endswith("그려") and r["gram"] == STEM_TAILS["게"]:
                r["gram"] = "do … (-게: a command to a friend or a junior, old-fashioned)"   # 들어오게그려
            r.update(word=word, rom=romanise(word), path=[word] + r["path"],
                     how="variant" if r["how"] == "exact" else r["how"],
                     gram=f"{what}; {r['gram']}" if r["gram"] else what)
            return r
    # what is sure first (a letter for a name, a round number); then a guess: the one the word's own readings gave,
    # else the compound
    r = _initial(word, mine) or _about(word)
    if r:
        return r
    if out["found"] and out["gram"].startswith(GUESS):
        return out
    return _parts(word, mine) or (not out["found"] and _bare(word)) or out


def _bare(word: str) -> dict | None:
    """A particle standing by itself (”라고, 에게는 after a bracket, the 는 of t는): what it does. (Not an ending by
    itself: 은지 is a name, 다고 a form of 달다.)"""
    chain = [word] if word in PARTICLES else next((
        [n] + ps for n, ps in _strip_particles(word) if n in PARTICLES and not any(p in _FIRST_ONLY for p in ps)), None)
    if word in _BARE:
        label = _BARE[word]
    elif chain and not any(p in _FIRST_ONLY for p in chain):
        label = " + ".join(f"{p}: {PARTICLES[p][1]}" for p in chain)
    else:
        return None
    return {"ok": True, "found": True, "weak": False, "word": word, "rom": romanise(word), "credit": CREDIT,
            "lemma": word, "path": [word], "how": "particle", "gram": label, "also": [],
            "senses": [{"src": "core", "text": label, "pos": "particle"}], "lemma_rom": romanise(word)}


def _lookup(word: str, mine: dict) -> dict:
    d = dictionary()
    hits: list[tuple[float, int, dict]] = []
    n = 0
    cands = candidates(word)
    labels = {k: g for k, h, g, _ in sorted(cands, key=lambda c: c[3]) if h == "ending" and "noun + " not in g}
    for key, how, gram, cost in cands:
        tries = [(key, how, gram, cost)]
        if how != "particle" or key not in d.lem or not _strong(_senses(key, {})):
            for i, lem in enumerate(d.lemmas_of(key)):
                if lem == key or (key, lem) in _MISFILED:
                    continue
                if how == "exact":             # a conjugation Wiktionary lists: the surest reading of all
                    c = 0.3 + 0.05 * i - (0.1 if lem in PREFER else 0.0) + (1.0 if lem in _RARE else 0.0)
                    tries.append((lem, "form", labels.get(lem, ""), c))
                elif key not in d.lem or not _strong(_senses(key, {})):
                    # 거 (a contraction of 것) or, after a particle came off, the verb a form belongs to: less sure
                    tries.append((lem, how, gram, cost + (0.5 if how == "particle" else 0.1)))
        for lem, h, g, c in tries:
            senses = _senses(lem, mine)
            if not senses:
                continue
            path = [word] if lem == word else ([word, key, lem] if key not in (word, lem) else [word, lem])
            if not _strong(senses):
                c += 5
            if lem in _RARE and h != "form":
                c += 1.0
            if h == "ending" and _verb_only_ending(lem, g):
                continue                       # 박군 is not 박다 + -군: a verb takes -는군 (먹는군), -군 an adjective
            if h == "ending" and "noun + " not in g and all(s.get("pos") in _NOMINAL for s in senses):
                c += 1.0                       # an ending on a stem that is only a noun (아시다시피 is 알다, not 아다)
            # the data's romanisation, unless the word lists know the word: Wiktionary writes few of the added
            # sounds (집안일 jibanil for jibannil, 지하철역 jihacheoryeok), and the course goes by the lists
            rom = romanise(lem) if _listed_word(lem) else d.rom.get(lem) or romanise(lem)
            hits.append((c, n, {"lemma": lem, "path": path, "how": h, "gram": g, "senses": senses, "lemma_rom": rom}))
            n += 1
    hits.sort(key=lambda x: (x[0], x[1]))
    out = {"ok": True, "word": word, "rom": romanise(word), "credit": CREDIT}
    num = sino_number(word)
    if num is not None and hits and word not in d.lem:
        # 삼만 is 30,000, not 삼 (hemp) + 만 (only): a number written out wins over taking it apart
        hits.append((0.25, -1, {"lemma": word, "path": [word], "how": "number", "gram": "Sino-Korean number",
                                "senses": [{"src": "rule", "text": f"{num:,}"}], "lemma_rom": romanise(word)}))
        hits.sort(key=lambda x: (x[0], x[1]))
    if num is not None and not hits:
        hits.append((0.0, 0, {"lemma": word, "path": [word], "how": "number", "gram": "Sino-Korean number",
                              "senses": [{"src": "rule", "text": f"{num:,}"}], "lemma_rom": romanise(word)}))
    seen: set[str] = set()
    ranked = []
    for _, _, h in hits:
        if h["lemma"] not in seen:
            seen.add(h["lemma"])
            ranked.append(h)
    if ranked:
        out.update(ranked[0])
        out["found"] = True
        out["weak"] = not _strong(ranked[0]["senses"]) or ranked[0]["gram"].startswith(GUESS)
        out["also"] = ranked[1:4]
    else:
        out.update(found=False, lemma="", path=[word], how="", gram="", senses=[], also=[], weak=False, lemma_rom="")
    return out


def search(q, direction: str = "from", mine: dict | None = None, limit: int = 40) -> list[dict]:
    """Korean -> English by headword (Hangul, or its romanisation), or English -> Korean by gloss."""
    return kaikki.search(dictionary(), q, direction, mine or {}, limit, norm_word, lookup, _WEAK, ascii_rom=True)
