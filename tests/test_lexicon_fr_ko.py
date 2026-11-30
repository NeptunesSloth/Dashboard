"""French and Korean lookup: elisions, inversions, inflections, particles, endings, romanisation, My words."""
import re
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from nereid import lexicon, packs, reader, state
from nereid.app import app
from nereid.lexicon import fr, ko

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import lexicon_hit_rate  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    state.reset_for_tests()
    reader.reset_for_tests()
    yield
    state.reset_for_tests()
    reader.reset_for_tests()


def look(w, lang):
    r = client.get("/api/dict", params={"w": w, "lang": lang})
    assert r.status_code == 200
    return r.json()


# ---------------------------------------------------------------- French
@pytest.mark.parametrize("word,lemma", [
    ("l'homme", "homme"), ("L’homme", "homme"), ("qu'il", "il"), ("lorsqu'elle", "elle"), ("d'être", "être"),
    ("s'appelle", "appeler"), ("l'", "le"), ("qu'", "que"),                        # elisions
    ("dit-il", "dire"), ("va-t-on", "aller"), ("allez-vous", "aller"), ("donne-moi", "donner"),   # inversions
    ("chevaux", "cheval"), ("nationaux", "national"), ("belles", "beau"), ("heureuse", "heureux"),
    ("heureuses", "heureux"), ("chats", "chat"), ("enfants", "enfant"),              # plurals and feminines
    ("allons", "aller"), ("fut", "être"), ("irons", "aller"), ("faisaient", "faire"), ("est", "être"),
    ("suis", "être"), ("vais", "aller"), ("mangé", "manger"),                       # conjugated verbs
    ("aujourd'hui", "aujourd'hui"), ("peut-être", "peut-être"),                      # known whole
    ("ecole", "école"), ("Ça", "ça"),                                                # accents, case
])
def test_french_lookup_finds_the_dictionary_form(word, lemma):
    r = look(word, "fr")
    assert r["available"] and r["found"] and r["lemma"] == lemma, r
    assert r["senses"] and not r["weak"]
    assert "Wiktionary" in r["credit"] and "CC BY-SA" in r["credit"]


def test_french_readings_and_alternatives():
    est = look("est", "fr")
    assert est["how"] == "form" and est["path"] == ["est", "être"] and "est" in [a["lemma"] for a in est["also"]]
    assert look("l'été", "fr")["lemma"] == "été" and "summer" in look("l'été", "fr")["senses"][0]["text"]
    assert look("l'homme", "fr")["how"] == "elision" and "le / la" in look("l'homme", "fr")["gram"]
    assert look("dit-il", "fr")["how"] == "inversion"
    assert look("plus", "fr")["lemma"] == "plus"                    # not plaire
    assert not look("xyzzyqq", "fr")["found"]


def test_french_segment_splits_elisions_and_inversions():
    text = "L'homme dit-il : « Va-t-on chez l'ami qu'il aime aujourd'hui ? » Peut-être."
    toks = client.post("/api/dict/segment", json={"lang": "fr", "text": text}).json()["tokens"]
    assert "".join(t["t"] for t in toks) == text
    assert [t["k"] for t in toks if t["k"]] == ["l'", "homme", "dit", "il", "va", "on", "chez", "l'", "ami", "qu'", "il",
                                               "aime", "aujourd'hui", "peut-être"]
    assert {"t": "-t-", "k": None} in toks


def test_french_search_both_ways():
    r = client.get("/api/dict/search", params={"q": "house", "dir": "en", "lang": "fr"}).json()
    assert r["available"] and r["results"][0]["w"] == "maison"
    assert client.get("/api/dict/search", params={"q": "dog", "dir": "en", "lang": "fr"}).json()["results"][0]["w"] == "chien"
    r = client.get("/api/dict/search", params={"q": "chev", "lang": "fr"}).json()
    assert any(x["w"] == "cheval" for x in r["results"]) and len(r["results"]) <= 40
    assert client.get("/api/dict/search", params={"q": "chevaux", "lang": "fr"}).json()["results"][0]["w"] == "cheval"


# ---------------------------------------------------------------- Korean
@pytest.mark.parametrize("word,lemma,how", [
    ("학교에서", "학교", "particle"), ("친구를", "친구", "particle"), ("사람이에요", "사람", "particle"),
    ("친구들에게는", "친구", "particle"), ("나는", "나", "particle"), ("저는", "저", "particle"),
    ("먹었어요", "먹다", "form"), ("공부했습니다", "공부하다", "form"), ("가요", "가다", "form"),
    ("더워요", "덥다", "form"), ("몰라요", "모르다", "form"), ("써요", "쓰다", "form"), ("봐요", "보다", "form"),
    ("줘요", "주다", "form"), ("해요", "하다", "form"), ("돼요", "되다", "form"), ("들어요", "듣다", "form"),
    ("가셨어요", "가다", "form"), ("마셔요", "마시다", "form"), ("감사합니다", "감사합니다", "exact"),
])
def test_korean_lookup_takes_off_particles_and_endings(word, lemma, how):
    r = look(word, "ko")
    assert r["found"] and r["lemma"] == lemma and r["how"] == how, r
    assert r["senses"] and not r["weak"]


def test_korean_rules_without_the_form_table(monkeypatch):
    """The ending rules alone (the form table emptied) still reach the dictionary form, with the grammar named."""
    d = ko.dictionary()
    monkeypatch.setattr(d, "frm", {})
    for word, lemma, gram in [("먹었어요", "먹다", "past polite"), ("공부했습니다", "공부하다", "past formal polite"),
                              ("더워요", "덥다", "ㅂ irregular"), ("몰라요", "모르다", "르 irregular"),
                              ("써요", "쓰다", "ㅡ dropped"), ("나아요", "낫다", "ㅅ irregular"),
                              ("먹고", "먹다", "and"), ("만드세요", "만들다", "ㄹ dropped"), ("그래서", "그렇다", "ㅎ irregular")]:
        r = ko.lookup(word, {})
        hit = [r] + r["also"]
        assert any(h["lemma"] == lemma and gram in h["gram"] for h in hit), (word, r)
    both = ko.lookup("들어요", {})                   # ㄷ irregular: both readings, the usual one first
    assert both["lemma"] == "듣다" and "들다" in [a["lemma"] for a in both["also"]]


@pytest.mark.parametrize("word,lemma,gram", [
    # reported speech (B1 unit 9): -ㄴ/는다고, -다고, -냐고 / -느냐고, -(으)라고, -자고 ...
    ("간다고", "가다", "-ㄴ다고"), ("먹는다고", "먹다", "-는다고"), ("바쁘다고", "바쁘다", "-다고"), ("갔다고", "가다", "-었다고"),
    ("가냐고", "가다", "-냐고"), ("먹느냐고", "먹다", "-느냐고"), ("좋으냐고", "좋다", "-으냐고"), ("갔냐고", "가다", "-었냐고"),
    ("기다리라고", "기다리다", "-라고"), ("먹으라고", "먹다", "-으라고"), ("가자고", "가다", "-자고"),
    # ... and the short forms -대요, -냬요, -(으)래요, -재요
    ("간대요", "가다", "-ㄴ대요"), ("먹는대요", "먹다", "-는대요"), ("바쁘대요", "바쁘다", "-대요"), ("갔대요", "가다", "-었대요"),
    ("가냬요", "가다", "-냬요"), ("갔냬요", "가다", "-었냬요"), ("쉬래요", "쉬다", "-래요"), ("먹으래요", "먹다", "-으래요"),
    ("먹재요", "먹다", "-재요"),
    # -거든(요), -(으)면서
    ("많거든요", "많다", "-거든요"), ("가거든", "가다", "-거든"), ("갔거든요", "가다", "-었거든요"),
    ("보면서", "보다", "-면서"), ("먹으면서", "먹다", "-으면서"), ("들으면서", "듣다", "ㄷ irregular"),
    # -(으)ㄴ가 / -나 (보다)
    ("바쁜가", "바쁘다", "-ㄴ가"), ("좋은가", "좋다", "-은가"), ("먹나", "먹다", "-나"), ("바뀌었나", "바뀌다", "-었나"),
    # -(으)ㄹ게 / -(으)ㄹ래, with and without 요
    ("먹을게", "먹다", "-을게"), ("할게", "하다", "-ㄹ게"), ("먹을게요", "먹다", "-을게요"), ("할게요", "하다", "-ㄹ게요"),
    ("먹을래", "먹다", "-을래"), ("할래", "하다", "-ㄹ래"), ("먹을래요", "먹다", "-을래요"), ("할래요", "하다", "-ㄹ래요"),
    # what the speaker saw, and what the listener knows
    ("가더라고요", "가다", "-더라고요"), ("갔더라고요", "가다", "-었더라고요"), ("좋던데요", "좋다", "-던데요"),
    ("알잖아요", "알다", "-잖아요"), ("했잖아요", "하다", "-었잖아요"), ("좋네요", "좋다", "-네요"), ("갔네요", "가다", "-었네요"),
    ("좋군요", "좋다", "-군요"), ("갔군요", "가다", "-었군요"),
])
def test_korean_lookup_takes_off_the_endings_of_b1(word, lemma, gram, monkeypatch):
    """By the ending rules alone (the form table emptied): the dictionary form, and ``gram`` naming the ending."""
    monkeypatch.setattr(ko.dictionary(), "frm", {})
    r = ko.lookup(word, {})
    assert r["found"] and r["lemma"] == lemma and r["how"] == "ending" and gram in r["gram"] and not r["weak"], r


def test_an_older_reading_is_not_displaced_by_a_b1_ending():
    """자라고 is 자라다 + 고 before it is 자다 + 라고; 그래요 is 그렇다, not 그 + 래요; 비나 is 비 + 나 ("or")."""
    for word, lemma in [("자라고", "자라다"), ("살게", "살다"), ("그래요", "그렇다"), ("이래요", "이렇다"), ("기대요", "기대다"),
                        ("달래요", "달래다"), ("만나", "만나다"), ("비나", "비"), ("하나", "하나"), ("누나", "누나"),
                        ("의사라고", "의사"), ("시대요", "시대"), ("빨래요", "빨래")]:
        assert ko.lookup(word, {})["lemma"] == lemma, word
    for word, lemma in [("자라고", "자다"), ("살게", "사다"), ("하나", "하다")]:      # the new reading is offered under "also"
        assert lemma in [a["lemma"] for a in ko.lookup(word, {})["also"]], word
    assert ko.lookup("오나", {})["lemma"] == "오다"                 # 비가 오나 봐요: the verb, not 오 "five" + 나 "or"


@pytest.mark.parametrize("word,lemma,gram", [
    # B2: -고자, -는데도, -느니, -다니, -다니까요, -더라, -더라도, -기는커녕, -(으)ㄴ/는다면, -느라고, -자마자, -(으)ㄹ수록 ...
    ("되고자", "되다", "-고자"), ("말하고자", "말하다", "-고자"), ("먹는데도", "먹다", "-는데도"),
    ("바쁜데도", "바쁘다", "-ㄴ데도"), ("잤는데도", "자다", "-었는데도"), ("기다리느니", "기다리다", "-느니"),
    ("버리다니", "버리다", "-다니"), ("떠난다니", "떠나다", "-ㄴ다니"), ("했다니요", "하다", "-었다니요"),
    ("괜찮다니까요", "괜찮다", "-다니까요"), ("간다니까요", "가다", "-ㄴ다니까요"), ("맛있더라", "맛있다", "-더라"),
    ("있더라도", "있다", "-더라도"), ("모으기는커녕", "모으다", "-기는커녕"), ("태어난다면", "태어나다", "-ㄴ다면"),
    ("먹는다면", "먹다", "-는다면"), ("있다면", "있다", "-다면"), ("쓰느라고", "쓰다", "-느라고"),
    ("나오자마자", "나오다", "-자마자"), ("배울수록", "배우다", "-ㄹ수록"), ("할지", "하다", "-ㄹ지"), ("뽑을지", "뽑다", "-을지"),
    ("빠르긴", "빠르다", "-긴"), ("훔치지는", "훔치다", "-지는"), ("싸길래", "싸다", "-길래"), ("갔더니", "가다", "-었더니"),
    ("출발했더라면", "출발하다", "-었더라면"), ("바꿨어야", "바꾸다", "-었어야"), ("모아야겠네요", "모으다", "-아야겠네요"),
    ("가야겠어", "가다", "-아야겠어"), ("먹어야겠다", "먹다", "-아야겠다"),
    ("간다면서요", "가다", "-ㄴ다면서요"), ("가벼우며", "가볍다", "-며"),
    # C1: -거니와, -(으)ㄹ지언정, -(으)ㄴ들, -노라면, -건만, -기에 (망정이지), -다시피, -(으)므로, -(으)ㄹ뿐더러, -되, -고서야
    ("좋거니와", "좋다", "-거니와"), ("굶을지언정", "굶다", "-을지언정"), ("불편할지언정", "불편하다", "-ㄹ지언정"),
    ("힘드실지언정", "힘들다", "-ㄹ지언정"), ("후회한들", "후회하다", "-ㄴ들"), ("뛴들", "뛰다", "-ㄴ들"),
    ("많은들", "많다", "-은들"),
    ("기다리노라면", "기다리다", "-노라면"), ("왔건만", "오다", "-었건만"), ("있건만", "있다", "-건만"),
    ("확인했기에", "확인하다", "-었기에"), ("살다시피", "살다", "-다시피"), ("아시다시피", "알다", "-다시피"),
    ("부족하므로", "부족하다", "-므로"), ("새로울뿐더러", "새롭다", "-ㄹ뿐더러"), ("낮추되", "낮추다", "-되"),
    ("잃고서야", "잃다", "-고서야"),
])
def test_korean_lookup_takes_off_the_endings_of_b2_and_c1(word, lemma, gram, monkeypatch):
    """By the ending rules alone (the form table emptied), as for B1."""
    monkeypatch.setattr(ko.dictionary(), "frm", {})
    r = ko.lookup(word, {})
    assert r["found"] and r["lemma"] == lemma and r["how"] == "ending" and gram in r["gram"] and not r["weak"], r


@pytest.mark.parametrize("word,lemma,gram", [
    # particles: -(이)야말로, -치고, -(이)나마, -(이)라도, -끼리, -만큼, -은커녕, and the spoken topic ㄴ (그건 = 그것은)
    ("건강이야말로", "건강", "이야말로"), ("저야말로", "저", "야말로"), ("처음치고는", "처음", "치고"),
    ("사람치고", "사람", "치고"), ("조금이나마", "조금", "이나마"), ("방이나마", "방", "이나마"), ("빵이라도", "빵", "이라도"),
    ("커피라도", "커피", "라도"), ("가족끼리", "가족", "끼리"), ("건강만큼", "건강", "만큼"), ("칭찬은커녕", "칭찬", "커녕"),
    ("그건", "그거", "ㄴ: topic"), ("이건", "이거", "ㄴ: topic"), ("친구란", "친구", "란"),
    # the copula after a noun: 망정이지 (-기에 망정이지), 마당에 (-는 마당에), 문제이다 (written after a vowel too) ...
    ("망정이지", "망정", "이지"), ("마당에", "마당", "에"), ("문제이다", "문제", "이다"), ("추세잖아요", "추세", "잖아요"),
    ("북한이거든요", "북한", "이거든요"), ("사람인지", "사람", "인지"), ("책임일까", "책임", "일까"),
    ("공휴일이니까", "공휴일", "이니까"), ("유기견이었대요", "유기견", "이었대요"),
    # nouns that make verbs with 받다, 시키다, 스럽다
    ("상속받으면", "상속", "noun + 받다"), ("오염시키고", "오염", "noun + 시키다"), ("부담스러워요", "부담", "noun + 스럽다"),
    # -아/어지다, "become": the stem it is made on, where the data has no -지다 verb
    ("따뜻해져요", "따뜻하다", "-아/어지다"), ("어려워졌다", "어렵다", "-아/어지다"), ("길어지고", "길다", "-아/어지다"),
    ("지어진", "짓다", "-아/어지다"), ("심각해지자", "심각하다", "-아/어지다"),
    # an ending in -지 with a particle on
    ("판단하는지에", "판단하다", "-는지"), ("커졌는지를", "커지다", "whether"),
])
def test_korean_particles_copula_and_derived_verbs_of_b2_and_c1(word, lemma, gram):
    r = look(word, "ko")
    assert r["found"] and r["lemma"] == lemma and gram in r["gram"] and not r["weak"], r


def test_a_new_reading_does_not_displace_an_older_one():
    """나라는 is 나라 + 는 (not 나 + 라는), 나는 still 나 + 는; a verb ending never lands on a noun spelled like a stem
    + 다 while a verb fits (아네요 is 알다, not 아다); 단가 and 한지 are the course's nouns, the verb readings after."""
    for word, lemma in [("나라는", "나라"), ("나는", "나"), ("저는", "저"), ("아네요", "알다"), ("내세요", "내다"),
                        ("바다가", "바다"), ("단가", "단가"), ("한지", "한지"), ("살지도", "살다"), ("가셨어요", "가다")]:
        assert ko.lookup(word, {})["lemma"] == lemma, word
    assert "달다" in [a["lemma"] for a in ko.lookup("단가", {})["also"]]
    assert "하다" in [a["lemma"] for a in ko.lookup("한지", {})["also"]]


def test_a_quote_inside_an_eojeol_is_left_out_of_the_key():
    text = "김소월의 '진달래꽃'은 '김민수 올림'이라고"
    toks = ko.segment(text)
    assert "".join(t["t"] for t in toks) == text
    assert [t["k"] for t in toks if t["k"]] == ["김소월의", "진달래꽃은", "김민수", "올림이라고"]
    assert look("올림'이라고", "ko")["lemma"] == "올림"


@pytest.mark.parametrize("word,lemma,how,gram", [
    ("부장님", "부장", "particle", "님: honorific"), ("부장님께서는", "부장", "particle", "님: honorific"),
    ("사장님이", "사장", "particle", "님: honorific"), ("선생님", "선생님", "exact", ""),     # a headword stays whole
    ("취직하다", "취직", "ending", "noun + 하다"), ("감동하다", "감동", "ending", "noun + 하다"),
    ("지연되다", "지연", "ending", "noun + 되다"), ("지연됐어요", "지연", "ending", "noun + 되다"),
    ("부탁드립니다", "부탁", "ending", "noun + 드리다"), ("부탁드려요", "부탁", "ending", "noun + 드리다"),
    ("학생이래요", "학생", "particle", "이래요"), ("학생이기", "학생", "particle", "이기"),
    ("분실물", "분실물", "exact", ""), ("인분에", "인분", "particle", "에:"), ("여쭤볼게요", "여쭤보다", "ending", "-ㄹ게요"),
])
def test_korean_titles_noun_verbs_and_our_own_glosses(word, lemma, how, gram):
    """님 comes off a title; a 하다 / 되다 / 드리다 verb the data lacks is read as its noun; a course word the
    data has no entry for at all has our own gloss (``dict/ko/core_ko_en.tsv``, src "core")."""
    r = look(word, "ko")
    assert r["found"] and r["lemma"] == lemma and r["how"] == how and gram in r["gram"] and not r["weak"], r


def test_our_own_korean_glosses_only_fill_gaps():
    d = ko.dictionary()
    assert 10 <= len(ko.CORE) <= 100 and not set(ko.CORE) & set(d.lem)          # never a second opinion
    r = look("분실물", "ko")
    assert r["senses"][0]["src"] == "core" and "lost property" in r["senses"][0]["text"] and r["lemma_rom"] == "bunsilmul"
    assert client.get("/api/dict/search", params={"q": "분실물", "lang": "ko"}).json()["results"][0]["w"] == "분실물"


def test_a_listed_compound_is_shown_with_the_romanisers_reading():
    """Wiktionary's romanisation leaves out most added sounds (집안일 jibanil, 지하철역 jihacheoryeok). For a word the
    romaniser's lists know, the card shows what the course teaches; any other headword keeps the data's."""
    d = ko.dictionary()
    for word, rom in [("집안일", "jibannil"), ("지하철역", "jihacheollyeok"), ("알약", "allyak"), ("겉옷", "geodot")]:
        assert d.rom[word] != rom and look(word, "ko")["lemma_rom"] == rom == ko.romanise(word), word
    assert look("학교", "ko")["lemma_rom"] == d.rom["학교"] == "hakgyo"


def test_korean_grammar_note_and_romanisation():
    r = look("먹었어요", "ko")
    assert r["path"] == ["먹었어요", "먹다"] and r["gram"].startswith("past polite")
    assert r["rom"] == "meogeosseoyo" and r["lemma_rom"] == "meokda"
    assert "에서" in look("학교에서", "ko")["gram"]
    assert look("오천", "ko")["senses"][0]["text"] == "5,000" and ko.sino_number("이십오") == 25


def test_romanisation_matches_the_course():
    """Revised Romanization with sound changes, against every rom / ex_rom the Korean course gives."""
    pairs = []

    def walk(o):
        if isinstance(o, dict):
            for a, b in (("l2", "rom"), ("ex", "ex_rom")):
                if isinstance(o.get(a), str) and isinstance(o.get(b), str) and len(o[a]) > 1:
                    pairs.append((o[a], o[b]))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(yaml.safe_load((Path(packs.PACK_DIR) / "korean_a1.yaml").read_text(encoding="utf-8")))
    key = lambda s: re.sub(r"[^a-z]", "", s.lower())                       # noqa: E731
    bad = [(a, b, ko.romanise(a)) for a, b in pairs if key(ko.romanise(a)) != key(b)]
    assert len(pairs) > 300 and not bad, bad[:5]
    for w, r in [("국립", "gungnip"), ("신라", "silla"), ("같이", "gachi"), ("좋다", "jota"), ("싫어해요", "sireohaeyo")]:
        assert ko.romanise(w) == r


@pytest.mark.parametrize("rule,cases", [
    ("ㄷ + the suffix 히 is said 치 (표준 발음법 17), so 혀 = 히 + 어 is 쳐; 맏형 is 맏 + 형, not that suffix",
     {"닫히다": "dachida", "닫혀요": "dachyeoyo", "닫혔어요": "dachyeosseoyo", "닫힌": "dachin", "닫힙니다": "dachimnida",
      "묻히다": "muchida", "굳히다": "guchida", "갇히다": "gachida", "맏형": "matyeong", "못해요": "motaeyo"}),
    ("ㄷ, ㅌ before 이 are j, ch, and before 여 = 이 + 어 too; before any other vowel they move over unchanged",
     {"같이": "gachi", "굳이": "guji", "해돋이": "haedoji", "끝이": "kkeuchi", "붙여요": "buchyeoyo", "같아요": "gatayo",
      "닫아요": "dadayo", "믿어요": "mideoyo"}),
    ("a stem's ㄺ is said ㄹ before ㄱ (표준 발음법 11), ㄱ before any other consonant, and both letters before a vowel",
     {"밝고": "balgo", "읽고": "ilgo", "맑게": "malge", "읽기": "ilgi", "읽거나": "ilgeona", "읽겠어요": "ilgesseoyo",
      "늙고": "neulgo", "굵기": "gulgi", "읽다": "ikda", "읽지": "ikji", "읽는": "ingneun", "밝네요": "bangneyo",
      "읽어요": "ilgeoyo", "밝아요": "balgayo"}),
    ("a noun in ㄺ keeps ㄱ before ㄱ: the romaniser knows a stem by its last syllable (읽 밝 맑 …), a noun by another",
     {"닭": "dak", "흙과": "heukgwa", "닭고기": "dakgogi", "닭과": "dakgwa", "닭이": "dalgi", "흙이": "heulgi", "닭하고": "dakago"}),
    ("a stem's double final before ㅎ keeps its first letter and the second joins the ㅎ (표준 발음법 12)",
     {"읽히다": "ilkida", "앉히다": "anchida", "넓히다": "neolpida", "밝히다": "balkida", "밟히다": "balpida",
      "밝혀요": "balkyeoyo", "얹히다": "eonchida", "얽히다": "eolkida", "여덟하고": "yeodeolhago"}),
    ("밟 is said 밥 before a consonant, the one exception to ㄼ = ㄹ (표준 발음법 10); 넓 is 넙 in 넓적-, 넓죽-, 넓둥-",
     {"밟다": "bapda", "밟고": "bapgo", "밟지": "bapji", "밟는": "bamneun", "밟아요": "balbayo", "넓다": "neolda",
      "짧다": "jjalda", "짧게": "jjalge", "여덟": "yeodeol", "넓적다리": "neopjeokdari", "넓어요": "neolbeoyo"}),
    ("Sino-Korean ㄴ + ㄹ is ll; in the listed words (a one-syllable ending on a free word) it is nn (표준 발음법 20)",
     {"판단력": "pandannyeok", "생산량": "saengsannyang", "의견란": "uigyeonnan", "등산로": "deungsanno",
      "입원료": "ibwonnyo", "결단력": "gyeoldannyeok", "판단력이": "pandannyeogi", "신라": "silla", "연락": "yeollak",
      "편리해요": "pyeollihaeyo", "한라산": "hallasan", "난로": "nallo", "권력": "gwollyeok"}),
    ("ㄴ-insertion in the listed compounds (표준 발음법 29): the added n then follows the usual rules",
     {"집안일": "jibannil", "한입": "hannip", "부엌일": "bueongnil", "늦여름": "neunnyeoreum", "영업용": "yeongeomnyong",
      "식용유": "sigyongnyu", "색연필": "saengnyeonpil", "꽃잎": "kkonnip", "나뭇잎": "namunnip", "알약": "allyak",
      "서울역": "seoullyeok", "담요": "damnyo", "십육": "simnyuk", "이십육": "isimnyuk", "집안일을": "jibannireul",
      "일일이": "illiri", "신혼여행": "sinhonnyeohaeng", "옛날이야기": "yennalliyagi"}),
    ("... and not in a word that only looks like one: the copula 일 / 입니다 and the polite 요 after another noun",
     {"마지막일": "majimagil", "제한입니다": "jehanimnida", "한입니다": "hanimnida", "농담요": "nongdamyo",
      "큰일": "keunil", "생일": "saengil", "금요일": "geumyoil", "할인": "harin", "동영상": "dongyeongsang"}),
    ("a final before a vowel-initial word inside a compound is first reduced to its end sound (표준 발음법 15): "
     "always before 없다, otherwise in the listed compounds; 맛있다 and 멋있다 stay as the course writes them",
     {"맛없다": "madeopda", "맛없어요": "madeopseoyo", "맛없는": "madeomneun", "첫인상": "cheodinsang", "겉옷": "geodot",
      "끝없이": "kkeudeopsi", "값어치": "gabeochi", "곧이어": "godieo", "맛있다": "masitda", "맛있어요": "masisseoyo",
      "멋있다": "meositda", "재미없어요": "jaemieopseoyo", "상관없어요": "sanggwaneopseoyo", "소용없다": "soyongeopda",
      "옷이": "osi", "옷을": "oseul", "꽃이": "kkochi"}),
])
def test_romanisation_sound_rules(rule, cases):
    """Revised Romanization of the standard pronunciation: each rule the romaniser knows beyond liaison, nasal
    sounds and ㅎ, with the cases that show where it applies and where it must not."""
    bad = {w: (ko.romanise(w), r) for w, r in cases.items() if ko.romanise(w) != r}
    assert not bad, (rule, bad)


def test_the_listed_words_have_the_shape_their_list_is_about():
    """A typo in a list would silently do nothing: every entry marks the syllable the rule is about."""
    iy = set("ㅣㅑㅕㅛㅠㅒㅖ")
    for word, at in {**ko._N_INSERT, **ko._N_INSERT_START}.items():
        lead, vowel, _ = ko.jamo(word[at])
        assert lead == "ㅇ" and vowel in iy and ko.final(word[at - 1]), word       # consonant + i / y
    for word, at in ko._NN.items():
        assert ko.jamo(word[at])[0] == "ㄹ" and ko.final(word[at - 1]) == "ㄴ", word
    for word, at in ko._LINK.items():
        assert ko.final(word[at]) and ko.jamo(word[at + 1])[0] == "ㅇ", word
    assert not set(ko._N_INSERT) & set(ko._N_INSERT_START)
    assert all(ko.final(c) == "ㄺ" for c in ko._LG_STEM) and all(ko.final(c) == "ㄼ" for c in ko._LB_STEM)
    d = ko.dictionary()                              # every ㄺ / ㄼ stem the dictionary has is in the sets
    for k in d.keys:
        if len(k) >= 2 and k.endswith("다") and ko.hangul(k) and ko.final(k[-2]) in ("ㄺ", "ㄼ") and k != "갋다":
            assert k[-2] in ko._LG_STEM | ko._LB_STEM, k


def test_polite_yo_after_a_consonant_is_written_as_it_is_spelled():
    """거든요 is said [거든뇨] and 정말요 [정말료], with an added n or l. The course does not write that sound
    (A2 잠깐만요 = jamkkanmanyo): the romaniser must keep to the course, or typed answers stop matching."""
    for w, r in [("잠깐만요", "jamkkanmanyo"), ("거든요", "geodeunyo"), ("많거든요", "mankeodeunyo"), ("그럼요", "geureomyo"),
                 ("아직요", "ajigyo"), ("정말요", "jeongmaryo"), ("진짜요", "jinjjayo")]:
        assert ko.romanise(w) == r, w
    packs.load_all()
    assert packs.item_index()["ko2-05-jamkkanmanyo"]["rom"] == "jamkkanmanyo"


def test_romanisation_is_word_by_word():
    """A sound change never crosses a space: 옷 안 is said [오단] and 몇 월 [며둴], and both are written as two
    words, each as it is said alone (the course: 몇 월 = myeot wol)."""
    for w, r in [("옷 안", "ot an"), ("몇 월", "myeot wol"), ("못 해요", "mot haeyo"), ("한 일", "han il"), ("할 일", "hal il")]:
        assert ko.romanise(w) == r, w


def test_korean_search_both_ways():
    r = client.get("/api/dict/search", params={"q": "to eat", "dir": "en", "lang": "ko"}).json()
    assert r["results"][0]["w"] == "먹다" and r["results"][0]["rom"] == "meokda"
    r = client.get("/api/dict/search", params={"q": "학교", "lang": "ko"}).json()
    assert r["results"][0]["w"] == "학교" and len(r["results"]) <= 40
    r = client.get("/api/dict/search", params={"q": "hakgyo", "lang": "ko"}).json()    # by romanisation
    assert r["results"][0]["w"] == "학교"
    assert client.get("/api/dict/search", params={"q": "먹었어요", "lang": "ko"}).json()["results"][0]["w"] == "먹다"


# ---------------------------------------------------------------- both
def test_registry_and_speech():
    langs = client.get("/api/dict/langs").json()
    assert {"es", "fr", "ko"} <= set(langs["lookup"])
    for mod, speech in ((fr, "fr-FR"), (ko, "ko-KR")):
        for name in ("LANG", "NAME", "SPEECH", "CREDIT", "norm_word", "lookup", "search", "segment"):
            assert hasattr(mod, name), name
        assert mod.SPEECH == speech == lexicon.SPEECH[mod.LANG]
    voices = client.get("/voices.js").text                     # the speech tags live with the voice picker
    assert "fr: 'fr-FR'" in voices and "ko: 'ko-KR'" in voices


def test_my_words_ids_and_decks():
    packs.load_all(force=True)
    assert reader.my_item_id("fr", "chat") == "my-fr-chat"
    a, b = reader.my_item_id("fr", "été"), reader.my_item_id("fr", "ete")
    assert a != b and a.startswith("my-fr-ete-") and reader.my_item_id("fr", "été") == a
    k = reader.my_item_id("ko", "먹다")
    assert re.fullmatch(r"my-ko-[0-9a-f]{8}", k) and k == reader.my_item_id("ko", "먹다") != reader.my_item_id("ko", "가다")
    for lang, word, meaning in (("fr", "cheval", "horse"), ("ko", "먹다", "to eat")):
        r = client.post("/api/words", json={"lang": lang, "word": word, "meaning": meaning, "form": word, "ctx": ""})
        assert r.status_code == 200 and r.json()["course"] == f"my-{lang}"
    deck = packs.get("my-ko")
    item = deck["units"][0]["items"][0]
    assert deck["title"] == "My words (Korean)" and deck["lang"] == "ko-KR"
    assert item["l2"] == "먹다" and item["rom"] == "meokda"
    assert packs.get("my-fr")["units"][0]["items"][0]["id"] == "my-fr-cheval"
    assert look("먹었어요", "ko")["saved"] and look("chevaux", "fr")["saved"]


@pytest.mark.parametrize("lang", ["fr", "ko"])
@pytest.mark.parametrize("bad", ["", " ", "<script>", "a" * 300, "12345", "two words", "\x00\x01", "../../etc/passwd",
                                 "l'", "-", "'''", "---t---", "ㅂ니다", "​", "가" * 39])
def test_hostile_lookups_are_harmless(lang, bad):
    r = client.get("/api/dict", params={"w": bad[:200], "lang": lang})
    assert r.status_code == 200 and r.json()["ok"] and "<" not in r.json()["word"]
    s = client.get("/api/dict/search", params={"q": bad[:200], "lang": lang, "dir": "en"})
    assert s.status_code == 200
    seg = client.post("/api/dict/segment", json={"lang": lang, "text": bad}).json()
    assert "".join(t["t"] for t in seg["tokens"]) == reader.clean_text(bad, reader.MAX_SEGMENT)


# ---------------------------------------------------------------- real text
@pytest.mark.parametrize("lang,floor", [("fr", 0.97), ("ko", 0.97)])
def test_hit_rate_on_the_course_sentences(lang, floor):
    """Measured at 99.9% (fr) and 99.7% (ko) when built, ko 98.8% with C1 in (the misses mostly names); a fall
    below the floor means lookup or data broke."""
    texts = lexicon_hit_rate.sentences(lang)[::3]
    rate, n, misses = lexicon_hit_rate.hit_rate(lang, texts)
    assert n > 300 and rate >= floor, (rate, misses.most_common(10))


def test_hit_rate_on_the_korean_c1_sentences():
    """C1 measured at 99.6% (91.5% before its endings and our own glosses): -는 마당에, -거니와, -(으)ㄹ지언정 …"""
    rate, n, misses = lexicon_hit_rate.hit_rate("ko", lexicon_hit_rate.sentences("ko", "C1"))
    assert n > 2000 and rate >= 0.98, (rate, misses.most_common(10))
