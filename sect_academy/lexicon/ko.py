"""Korean -> English lookup (data: ``sect_academy/dict/ko/``; English Wiktionary via kaikki.org, CC BY-SA 4.0).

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
* a 하다, 되다, 드리다, 받다 or 시키다 verb (or a 스럽다 adjective) the data lacks is read as its noun (취직하다,
  지연됐어요, 부탁드립니다, 상속받으면); a -아/어지다 verb it lacks, as the verb it is made on (따뜻해져요 -> 따뜻하다);
* every analysis that reaches a real entry is ranked by how much it had to assume; the best is the answer,
  the next ones are listed under "also".

A word of the courses that the data has no entry for, and no rule reaches, has our own gloss in
``dict/ko/core_ko_en.tsv`` (src "core").

All of this is done on Hangul jamo by Unicode arithmetic (a syllable is 0xAC00 + (initial*21 + vowel)*28 +
final). ``romanise`` gives Revised Romanization of the standard pronunciation (liaison, nasalisation, aspiration,
ㄹ assimilation, palatalisation, the double finals), for headwords the data has no romanisation for and for the
tapped word itself; what cannot be read off the spelling (ㄴ-insertion, 판단력 pandannyeok, 첫인상 cheodinsang) is
in short word lists.
"""
from __future__ import annotations

import re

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
    "였습니다": ("V", "was (copula, past formal)"), "이야": ("C", "is (copula, casual)"), "야": ("V", "is (copula, casual)"),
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
            if not _fits(noun, PARTICLES[p][0]):
                continue
            out.append((noun, [p]))
            for n2, ps in _strip_particles(noun, depth + 1):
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
    "니": "question (-니)", "냐": "question (-냐)", "는지": "whether (-는지)", "은지": "whether (-은지)", "ㄴ지": "whether (-ㄴ지)",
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
# -나 is also how 만나, 지나 end, and the particle 나 ("or"): it comes after every other reading (비나 눈 is 비 + 나)
_LATER = {**dict.fromkeys(B1_STEM_TAILS, 0.05), **dict.fromkeys(B2_STEM_TAILS, 0.05), "나": 0.55}
STEM_TAILS.update(B1_STEM_TAILS)
STEM_TAILS.update(B2_STEM_TAILS)
# endings after the infinitive (the -아/-어 form: 먹어, 가, 해, 봐)
INF_TAILS: dict[str, str] = {
    "요": "polite (-아요/-어요)", "": "informal (-아/-어)", "서": "so / and then (-아서)", "서요": "so (-아서요)",
    "도": "even if (-아도)", "도요": "even if (-아도요)", "야": "must / only if (-아야)", "야지": "should (-아야지)",
    "야지요": "should (-아야지요)", "야겠어요": "will have to (-아야겠어요)", "라": "command (-아라)", "주세요": "please (-아 주세요)",
    "야겠네요": "will have to (-아야겠네요)", "야겠다": "will have to (-아야겠다)", "야겠어": "will have to (-아야겠어)",
    "서야": "only if; can it be right to …? (-아서야)", "서는": "(-아서는 안 되다: must not)",
}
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
}
_STEM_ORDER = sorted(STEM_TAILS, key=len, reverse=True)
_INF_ORDER = sorted(INF_TAILS, key=len, reverse=True)
_PAST_ORDER = sorted(PAST_TAILS, key=len, reverse=True)
_JAMO_FINALS = set(T_J[1:])
# ㄷ-irregular verbs where the ㄷ reading is the usual one (들어요 is "listen" far more often than "lift")
PREFER = {"듣다", "걷다", "묻다", "깨닫다", "싣다", "모르다", "덥다", "춥다", "쉽다", "어렵다", "고맙다", "반갑다", "돕다"}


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


def verb_analyses(w: str) -> list[tuple[str, float, str]]:
    """(dictionary form in -다, cost, what was taken off) for every way ``w`` is a stem and an ending."""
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
                add(_honorific(_inf_stems(inf)), 1.0, PAST_TAILS[rest])
            break
    for tail in _INF_ORDER:
        for inf in _cut(w, tail) if tail else [w]:
            add(_honorific(_inf_stems(inf)), 1.0 if tail else 1.4, INF_TAILS[tail])
    for tail in _STEM_ORDER:
        for stem in _cut(w, tail):
            add(_honorific(_stem_variants(stem, tail)), 1.0 + _LATER.get(tail, 0.0), STEM_TAILS[tail])
    return out


# A noun that becomes a verb with 하다, 되다 or 드리다 after it: Wiktionary has the noun far more often than the verb
# (취직, 지연, 부탁 but not 취직하다, 지연되다, 부탁드리다); so with 받다, 시키다 and the adjective suffix 스럽다
# (상속받다, 오염시키다, 부담스럽다)
_LIGHT = {"하다": "noun + 하다 (do …)", "되다": "noun + 되다 (be …ed)", "드리다": "noun + 드리다 (do … for someone, humble)",
          "받다": "noun + 받다 (receive …, be …ed)", "시키다": "noun + 시키다 (make …, cause to …)",
          "스럽다": "noun + 스럽다 (full of …, …-like)"}


def _light(key: str) -> tuple[str, str] | None:
    """취직하다 -> (취직, "noun + 하다 (do …)"): the noun (two syllables or more) such a verb is made from. For the
    others the noun must be a headword: 도와드리다 is 돕다 + 드리다, not a noun."""
    for tail, label in _LIGHT.items():
        noun = key[: -len(tail)]
        if key.endswith(tail) and len(noun) >= 2 and (tail == "하다" or noun in dictionary().lem or noun in CORE):
            return noun, label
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


# pronouns and the commonest nouns: with a particle on, they beat a verb form spelled the same (나는 "I + topic",
# not 날다 "to fly"; 저는, 제가, 이건, 거기에)
COMMON_NOUNS = {"나", "저", "너", "우리", "저희", "그", "그녀", "이", "거", "것", "이것", "그것", "저것", "뭐", "무엇", "누구",
                "여기", "거기", "저기", "어디", "언제", "지금", "오늘", "내일", "어제", "제", "내", "네", "때", "집", "물", "말",
                "돈", "일", "날", "씨", "분", "사람", "친구", "학교", "회사", "시간", "이름", "한국", "한국어", "영어", "밥", "책", "차"}

# endings that mark a word as a verb (so a verb reading beats a noun spelled the same: 가요 "go", not "song")
VERB_LIKE = {"할", "갈", "볼", "올", "될", "할까", "갈까"}      # far more often a verb (-ㄹ) than the noun spelled so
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


def _tsv(name: str) -> dict[str, str]:
    out: dict[str, str] = {}
    path = kaikki.DICT_ROOT / LANG / name
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            p = line.split("\t")
            if len(p) == 3 and p[0] == "L":
                out.setdefault(p[1], p[2])
    return out


# our own glosses (``dict/ko/core_ko_en.tsv``, src "core") for words of the courses that the Wiktionary data has no
# entry for and no rule here reaches (분실물, 인분): never a second opinion on a word the data has
CORE: dict[str, str] = _tsv("core_ko_en.tsv")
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
    for noun, ps in _strip_particles(word):
        # 그래요 is 그렇다, 이래요 이렇다: never 그 + 래요 first; 나라는 is 나라 + 는, not 나 + 라는
        common = (noun in COMMON_NOUNS and "래요" not in ps
                  and not (ps[0][1:] in PARTICLES and noun + ps[0][0] in dictionary().lem))
        cost = 0.1 * len(ps) if common else 0.9 * len(ps) + (0.6 if len(noun) == 1 else 0.0)
        cost += 0.1 if word in VERB_NA else 0.0
        label = " + ".join(f"{p}: {PARTICLES[p][1]}" for p in ps)
        out.append((noun, "particle", label, cost))
        if len(ps) == 1 and noun.endswith("지") and len(noun) >= 3:     # 커졌는지를, 판단하는지에: -지 with a particle
            for key, c, lab in verb_analyses(noun):
                out.append((key, "ending", f"{lab} + {label}", c + 0.3))
    if (verbal or word in VERB_LIKE) and word not in dictionary().phrases:
        out[0] = (word, "exact", "", 1.6)             # 가요 is "song", but far more often "goes"; 할 "will do", not "a tenth"
    seen: dict[str, int] = {}
    uniq: list[tuple[str, str, str, float]] = []
    for c in out:
        if c[0] in seen:
            i = seen[c[0]]
            if c[3] < uniq[i][3]:
                uniq[i] = c
            continue
        seen[c[0]] = len(uniq)
        uniq.append(c)
    return sorted(uniq, key=lambda c: c[3])


def _senses(key: str, mine: dict) -> list[dict]:
    d = dictionary()
    out = []
    if key in mine:
        out.append({"src": "mine", "text": mine[key]})
    if key in CORE:
        out.append({"src": "core", "text": CORE[key]})
    # one sense per Wiktionary entry, the usual word first (시장: market, mayor, hunger)
    wik = [{"src": "wiktionary", "text": t, "pos": p} for p, t in d.senses(key)]
    if wik and (key in _DIGIT or key in _UNIT or key == "만") and not any(s["pos"] == "num" for s in wik):
        n = _DIGIT.get(key) or _UNIT.get(key) or 10000
        num = {"src": "rule", "text": f"{n:,} (Sino-Korean number)", "pos": "num"}
        wik.insert(0 if key in SINO_FIRST else 1, num)
    out += wik
    return out


_NOMINAL = {"noun", "name", "num", "counter", "pron"}


def _strong(senses: list[dict]) -> bool:
    return any(s["src"] != "wiktionary" or not _WEAK.match(s["text"]) for s in senses)


def lookup(raw, mine: dict | None = None) -> dict:
    """Look an eojeol up. -> {found, word, lemma, path, how, gram, rom, lemma_rom, senses, also, weak}."""
    word = norm_word(raw)
    if not word:
        return {"ok": True, "found": False, "word": "", "senses": [], "also": [], "credit": CREDIT}
    mine = mine or {}
    d = dictionary()
    hits: list[tuple[float, int, dict]] = []
    n = 0
    cands = candidates(word)
    labels = {k: g for k, h, g, _ in sorted(cands, key=lambda c: c[3]) if h == "ending" and "noun + " not in g}
    for key, how, gram, cost in cands:
        tries = [(key, how, gram, cost)]
        if how != "particle" or key not in d.lem or not _strong(_senses(key, {})):
            for i, lem in enumerate(d.lemmas_of(key)):
                if lem == key:
                    continue
                if how == "exact":             # a conjugation Wiktionary lists: the surest reading of all
                    c = 0.3 + 0.05 * i - (0.1 if lem in PREFER else 0.0)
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
        out["weak"] = not _strong(ranked[0]["senses"])
        out["also"] = ranked[1:4]
    else:
        out.update(found=False, lemma="", path=[word], how="", gram="", senses=[], also=[], weak=False, lemma_rom="")
    return out


def search(q, direction: str = "from", mine: dict | None = None, limit: int = 40) -> list[dict]:
    """Korean -> English by headword (Hangul, or its romanisation), or English -> Korean by gloss."""
    return kaikki.search(dictionary(), q, direction, mine or {}, limit, norm_word, lookup, _WEAK, ascii_rom=True)
