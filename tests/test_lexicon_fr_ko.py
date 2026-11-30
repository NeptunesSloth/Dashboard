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
    assert 10 <= len(ko.CORE) <= 250 and not set(ko.CORE) & set(d.lem)          # never a second opinion
    # ... but for the few words the data has only in another sense (its S lines): that sense comes first
    assert 1 <= len(ko.MORE) <= 10 and set(ko.MORE) <= set(d.lem) and not set(ko.MORE) & set(ko.CORE)
    for word, text, other in [("기생", "gisaeng", "parasitism"), ("너", "you", "four"), ("애", "child", "effort"),
                              ("밤새", "all night", "bird")]:
        senses = ko.lookup(word, {})["senses"]
        assert senses[0]["src"] == "core" and text in senses[0]["text"] and other in senses[1]["text"], word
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


# ---------------------------------------------------------------- Korean: the shelf's stories (1920s-30s)
def ko_found(word, lemma, gram):
    r = ko.lookup(word, {})
    assert r["found"] and not r["weak"] and r["lemma"] == lemma and gram in r["gram"], (word, r["lemma"], r["gram"])
    return r


@pytest.mark.parametrize("word,lemma,gram", [
    # -(으)나 "but", and the written 하였- of 하다 (the form table files 하였다 under the rare 하이다)
    ("하였으나", "하다", "-으나"), ("있으나", "있다", "-으나"), ("했으나", "하다", "-으나"), ("나았으나", "낫다", "past"),
    ("하였다", "하다", "past plain"), ("하였습니다", "하다", "past formal polite"),
    # questions: -느냐, -(으)냐, -더냐, and reported -냐는
    ("있느냐", "있다", "-느냐"), ("좋으냐", "좋다", "-으냐"), ("어떻더냐", "어떻다", "-더냐"), ("되었냐는", "되다", "-냐는"),
    # reported -다는 / -단 and what one tells: -다네, -단다, -답니다, -다던, -다느니보다, -(으)란
    ("쉽다는", "쉽다", "-다는"), ("모른다는", "모르다", "-ㄴ다는"), ("먹는다는", "먹다", "-는다는"),
    ("모른단", "모르다", "-ㄴ단"), ("좋단", "좋다", "-단"), ("왔단", "오다", "past"), ("있다네", "있다", "-다네"),
    ("간다네", "가다", "-ㄴ다네"), ("죽었다네", "죽다", "past"), ("있단다", "있다", "-단다"),
    ("넘는답니다", "넘다", "-는답니다"), ("앓는다던", "앓다", "-는다던"), ("생겼다느니보다", "생기다", "-다느니보다"),
    ("되란", "되다", "-란"), ("얻었다든가", "얻다", "-다든가"),
    # exclamations: -구나, -군, -구려, -구먼 (after a verb's present: -는구나, -는군)
    ("같구나", "같다", "-구나"), ("시작하는구나", "시작하다", "-는구나"), ("앉았구나", "앉다", "past"),
    ("신었군", "신다", "-군"), ("먹는군", "먹다", "-는군"), ("올라오셨구려", "올라오다", "-구려"),
    ("놓치겠구먼", "놓치다", "-구먼"),
    # the written and poetic style: -노라, -느니라, -(으)리라, -(으)랴, -(으)련만, -건마는, -지마는, -(으)ㄹ는지, -ㄴ즉,
    # -(으)매, -소, -거늘, -도다, -(으)리오
    ("부르노라", "부르다", "-노라"), ("잊었노라", "잊다", "-노라"), ("있노라니까", "있다", "-노라니까"),
    ("하느니라", "하다", "-느니라"), ("모르리라", "모르다", "-리라"), ("있으리라는", "있다", "-으리라는"),
    ("있으랴", "있다", "-으랴"), ("좋으련만", "좋다", "-으련만"), ("나으련만", "낫다", "ㅅ irregular"),
    ("않았건마는", "않다", "-건마는"), ("왔지마는", "오다", "-지마는"), ("될는지", "되다", "-ㄹ는지"),
    ("본즉", "보다", "-ㄴ즉"), ("생각하매", "생각하다", "-매"), ("들으매", "듣다", "-으매"), ("있소", "있다", "-소"),
    ("썼소", "쓰다", "-소"), ("덮였거늘", "덮이다", "-거늘"), ("기뻐하는도다", "기뻐하다", "-는도다"),
    ("있으리요", "있다", "-으리요"),
    # and the rest: -던지, -던가, -(으)ㄴ걸, -(으)려(는), -(으)려야, -렵니까, -듯이, -면서도, -나마, -리만큼, -ㄹ망정, -거라,
    # -세, -(으)십시오, -시옵소서, -우리다, -는지라, -는대야, -음, -지를, -라오, -게도, -자면, -기로니, -려다가, -올시다
    ("피곤하였던지", "피곤하다", "-던지"), ("있던가", "있다", "-던가"), ("큰걸요", "크다", "-ㄴ걸요"),
    ("있는걸", "있다", "-는걸"), ("먹으려는", "먹다", "-으려는"), ("고치려", "고치다", "-려"),
    ("모으려야", "모으다", "-려야"), ("구경하시렵니까", "구경하다", "-렵니까"), ("버리듯이", "버리다", "-듯이"),
    ("알면서도", "알다", "-면서도"), ("못하나마", "못하다", "-나마"), ("하리만큼", "하다", "-리만큼"),
    ("못할망정", "못하다", "-ㄹ망정"), ("일어나거라", "일어나다", "-거라"), ("떠나세", "떠나다", "-세"),
    ("대피하십시오", "대피", "-십시오"), ("가시옵소서", "가다", "-시옵소서"), ("뿌리우리다", "뿌리다", "-우리다"),
    ("쓰였는지라", "쓰이다", "-는지라"), ("얻는대야", "얻다", "-는대야"), ("먹음", "먹다", "-음"),
    ("일어나지를", "일어나다", "-지를"), ("아니라오", "아니다", "-라오"), ("이상하게도", "이상하다", "-게도"),
    ("말하자면", "말하다", "-자면"), ("구차하기로니", "구차하다", "-기로니"), ("들려다가", "들다", "-려다가"),
    ("아니올시다", "아니다", "-올시다"), ("하든지", "하다", "-든지"), ("가든지", "가다", "-든지"),
    # -겠-, the past and the past perfect before any ending; -아야겠-; -아다(가)
    ("남았겠니", "남다", "-었겠-"), ("견디겠다는", "견디다", "-겠-"), ("하였었다", "하다", "past perfect"),
    ("정해야겠는데", "정하다", "-아야겠-"), ("찾아다", "찾다", "-아다"), ("잡아다가", "잡다", "-아다가"),
])
def test_korean_endings_of_the_shelfs_older_style(word, lemma, gram):
    ko_found(word, lemma, gram)


@pytest.mark.parametrize("word,lemma,gram", [
    # the copula in any of its forms, its 이 left out after a vowel or written on the noun, 말야 = 말이야
    ("웬일이냐", "웬일", "-냐"), ("이것이냐", "이것", "-냐"), ("목소리다", "목소리", "목소리다 = 목소리이다"),
    ("얼마였습니까", "얼마", "얼마였습니까 = 얼마이었습니까"), ("말야", "말", "말야 = 말이야"), ("사람이었었다", "사람", "past perfect"),
    ("처녀였었다", "처녀", "처녀였었다 = 처녀이었었다"), ("것이올시다", "것", "-올시다"), ("터인데", "터", "-ㄴ데"),
    ("함이리라", "하다", "-ㅁ"), ("일어남이라", "일어나다", "-ㅁ"), ("신성이니", "신성", "이니"), ("길이라", "길", "이라"),
    ("것이랍니다", "것", "이랍니다"), ("여관이라야", "여관", "이라야"), ("이마라든지", "이마", "라든지"),
    ("말씀이오", "말씀", "이오"), ("겨울이로구나", "겨울", "로구나"),
    # the particles of the shelf: 서 for 에서, the vocative, -(이)며, 께선, -든, -이서, -삼아, -선가, and the suffixes
    ("어디서", "어디", "서:"), ("시골서", "시골", "서:"), ("이놈아", "이놈", "아:"), ("천사여", "천사", "여:"),
    ("이름이어", "이름", "이어:"), ("이야기며", "이야기", "며:"), ("어머니께선", "어머니", "께선"), ("언제든", "언제", "든:"),
    ("둘이서", "둘", "이서"), ("구경삼아", "구경", "삼아"), ("어디선가", "어디", "선가"), ("집에선가", "집", "에선가"),
    ("원짜리", "원", "짜리"), ("숙명적", "숙명", "적:"), ("경련적으로", "경련", "적:"), ("인력거꾼의", "인력거", "꾼:"),
    ("자기네", "자기", "네:"), ("아직껏", "아직", "껏"), ("원어치를", "원", "어치"), ("녀석들이라", "녀석", "이라"),
    # a verb with another after its -아/어 form, as one word
    ("소스라쳐버린다", "소스라치다", "-아/어 버리다"), ("지내온", "지내다", "-아/어 오다"), ("해본", "하다", "-아/어 보다"),
    ("덮어줍니다", "덮다", "-아/어 주다"), ("붙어있어요", "붙다", "-아/어 있다"), ("남아있는", "남다", "-아/어 있다"),
    ("넘쳐흐른다", "넘치다", "-아/어 흐르다"), ("지내와요", "지내다", "-아/어 오다"), ("틀어올리지를", "틀다", "-아/어 올리다"),
    ("가까와올수록", "가깝다", "-아/어 오다"),                          # 가까와: the ㅂ irregular's older -와
    ("뛰어나갔다", "뛰다", "-아/어 나가다"), ("휘저어보아야", "휘젓다", "ㅅ irregular"),   # not 뛰어나다 + 가다
    # adverbs in -히 / -이, and the adjectives a noun makes with 없다, 있다, 같다, 답다, 만하다, 스럽다
    ("부지런히", "부지런하다", "adverb (-히)"), ("넉넉히", "넉넉하다", "adverb (-히)"),
    ("한결같이", "한결같다", "adverb (-이)"), ("외로이", "외롭다", "ㅂ irregular"), ("소리없이", "소리", "noun + 없다"),
    ("흥미있게", "흥미", "noun + 있다"), ("무덤같은", "무덤", "noun + 같다"), ("처녀다운", "처녀", "noun + 답다"),
    ("집채만한", "집채", "noun + 만하다"), ("시원스럽고", "시원하다", "on the root of 시원하다"),
])
def test_korean_copula_particles_and_compound_verbs_of_the_shelf(word, lemma, gram):
    r = ko_found(word, lemma, gram)
    assert r["path"][0] == word


@pytest.mark.parametrize("word,modern,lemma,gram", [
    ("기쁘겠읍니까", "기쁘겠습니까", "기쁘다", "before 1988 (-읍니다"), ("세째", "셋째", "셋째", "before 1988"),
    ("곱배기", "곱빼기", "곱빼기", "before 1988"),
    ("일찌기", "일찍이", "일찍이", "before 1988"), ("어떻드냐", "어떻더냐", "어떻다", "-드- for -더-"),
    ("다녀옵시요", "다녀옵시오", "다녀오다", "-시요 for -시오"), ("남비에", "냄비에", "냄비", "older spelling"),
    ("아니오", "아니요", "아니요", "older spelling"), ("서울꺼정", "서울까지", "서울", "dialect form of 까지"),
    ("애들보담", "애들보다", "애", "older form of 보다"), ("고만두고", "그만두고", "그만두다", "고만-"),
    ("형님두", "형님도", "형님", "spoken -두"), ("않구", "않고", "않다", "spoken -구"), ("어디루", "어디로", "어디", "spoken -루"),
    ("해두", "해도", "하다", "spoken -두"), ("아직두", "아직도", "아직도", "spoken -두"), ("말라구", "말라고", "말다", "spoken -구"),
])
def test_korean_older_spellings_are_read_as_the_modern_one(word, modern, lemma, gram):
    """Only a word nothing else reads is respelled; the result says what it was read as."""
    r = ko_found(word, lemma, gram)
    assert r["modern"] == modern and r["path"][:2] == [word, modern] and f"read as {modern}" in r["gram"]
    assert r["rom"] == ko.romanise(word)


@pytest.mark.parametrize("word,full,lemma,gram", [
    ("똑똑치", "똑똑하지", "똑똑하다", "하 contracted (똑똑치 = 똑똑하지)"), ("생각지", "생각하지", "생각하다", "하 contracted"),
    ("탈출케", "탈출하게", "탈출하다", "하 contracted"), ("넉넉지는", "넉넉하지는", "넉넉하다", "하 contracted"),
    ("텐데", "터인데", "터", "텐 = 터인"), ("테니까", "터이니까", "터", "테 = 터이"), ("자꾸자꾸", "자꾸", "자꾸", "said twice"),
    ("오래오래", "오래", "오래", "said twice"), ("곱디고운", "고운", "곱다", "-디-"), ("갑시다그려", "갑시다", "가다", "그려"),
    ("능청스런", "능청스러운", "능청스럽다", "short for 스러운"),
])
def test_korean_short_forms_of_todays_korean_are_no_old_spellings(word, full, lemma, gram):
    """텐데, 생각지, 오래오래 are today's Korean: taken apart and said so, but with no ``modern`` and no "read as"."""
    r = ko_found(word, lemma, gram)
    assert "modern" not in r and "read as" not in r["gram"] and r["path"][:2] == [word, full]


def test_korean_spoken_forms_are_not_read_as_other_words():
    """-구 / -두 / -루 are read as -고 / -도 / -로 only where that ending or particle comes out, or an adverb."""
    r = ko.lookup("열두", {})                                   # twelve: not 열도 "an archipelago"
    assert r["lemma"] == "열두" and "twelve" in r["senses"][0]["text"] and "modern" not in r
    assert ko.lookup("해도", {})["lemma"] == "하다"              # "even if one does", not "a sea chart"
    for word in ("갈라구", "에이구"):                            # 가려고 or 갈다 + 라고; an interjection, not 에이 + (이)고
        assert not ko.lookup(word, {})["found"], word
    assert not ko.lookup("둘러치느라고", {})["found"]            # the verb 둘러치다: no 하 is contracted in it


def ko_guess(word, lemma, gram=""):
    r = ko.lookup(word, {})
    assert r["found"] and r["weak"] and r["gram"].startswith(ko.GUESS) and r["lemma"] == lemma and gram in r["gram"], (
        word, r["lemma"], r["gram"])
    return r


def test_korean_initials_numbers_and_bare_particles():
    for word, lemma, gram in [("b여사의", "여사", "B: an initial"), ("c여학교에서", "여학교", "C: an initial"),
                              ("b사감이", "사감", "B: an initial"), ("t는", "는", "는: topic"), ("라고", "라고", "quoting"),
                              ("에게는", "에게는", "에게: to (a person) + 는: topic")]:
        ko_found(word, lemma, gram)
    assert ko.lookup("t의", {})["senses"][0]["text"] == "의: of / 's"          # the particle, not 의 "righteousness"
    for word, text in [("칠팔십", "70 or 80"), ("삼사", "3 or 4"), ("십여", "10-odd"), ("삼십여", "30-odd")]:
        r = ko.lookup(word, {})
        assert r["how"] == "number" and r["senses"][0]["text"].startswith(text), word
    assert not ko.lookup("k군", {})["found"]                # 군 here is "Mr.", which the data does not have
    assert not ko.lookup("김군", {})["found"]               # a name
    # a letter before any other word is part of that word, not a name; an ending by itself is not read
    for word in ("T셔츠", "U턴", "K리그", "S라인", "E메일", "은지", "다고"):
        assert not ko.lookup(word, {})["found"], word


def test_a_korean_reading_that_is_a_guess_says_so_and_is_weak():
    """What a rule can only guess is marked: the note, which the card shows as it is, begins with "a guess:", and the
    result is weak (the card marks a weak reading; the hit rate does not count it)."""
    # a compound noun the data does not list, a prefix: one in six of those read in the shelf was another word
    for word, lemma, gram in [("연못가에서", "연못", "연못 + 가"), ("두붓물이", "두부", "두부 + 물"),
                              ("시골쥐가", "시골", "시골 + 쥐"), ("나뭇짐을", "나무", "나무 + 짐"),
                              ("맨가슴에", "가슴", "맨- (bare)"), ("금모래", "모래", "금- (gold)"),
                              ("기생집에", "기생", "기생 + 집"), ("자주빛", "자주", "자주 + 빛"),
                              ("장고소리와", "장고", "장고 + 소리"), ("전주집에는", "전주", "전주 + 집"),
                              ("금학기에", "학기", "금- (gold)")]:        # 금학기 is "this term"
        ko_guess(word, lemma, gram)
    assert "gisaeng" in ko.lookup("기생집에", {})["senses"][0]["text"]
    assert not ko.lookup("은전이", {})["found"]              # 은전 + 이, not 은 + 전이 "transition"
    # the copula with its 이 left out or written on the noun (not 였, 야 after a consonant or the plain 다), and its
    # full form on a noun that is a verb's stem too
    for word, lemma, gram in [("편지고", "편지", "편지고 = 편지이고"), ("정도면", "정도", "정도면 = 정도이면"),
                              ("하룬들", "하루", "하룬들 = 하루인들"), ("전일세", "전이", "전일세"),
                              ("가이므로", "가이", "가이므로"), ("무언지", "무어", "무어인지"),
                              ("무어겠소", "무어", "무어이겠소"), ("금세기", "세기", "금-"),
                              ("서리인", "서리", "copula"), ("내이며", "내", "copula"), ("세이고", "세", "copula")]:
        ko_guess(word, lemma, gram)
    for word, lemma in [("목소리다", "목소리"), ("처녀였었다", "처녀"), ("눈치여서", "눈치"), ("말야", "말"),
                        ("어디신가요", "어디"), ("사이니까", "사이"), ("꼬리인", "꼬리"), ("누구인지", "누구")]:
        ko_found(word, lemma, "copula 이다 (is)")
    # a compound verb on a form that is two verbs' (걸어 = 걷다, 걸다): both are offered
    for word, lemma, other in [("걸아가면서", "걸다", "걷다"), ("길어대고", "길다", "긷다"), ("불어오른", "불다", "붇다")]:
        r = ko_guess(word, lemma, f"{other}'s form as well as {lemma}'s")
        assert r["also"][0]["lemma"] == other
    ko_found("들어앉게", "들다", "-아/어 앉다")                # 들어 before a verb of place is 들다,
    ko_found("들어봅시다", "듣다", "-아/어 보다")               # before 보다 / 주다 it is 듣다 (not 주워듣다 "to overhear")
    # an adverb in -히 on a noun, where the data has neither the adverb nor its 하다 adjective
    ko_guess("경멸히", "경멸", "adverb (-히)")
    ko_found("가만가만히", "가만가만", "adverb (-히)")           # 가만가만 is an adverb itself


@pytest.mark.parametrize("word,lemma,text,gram", [
    # words the data lacks, which a rule had read as another word: our own gloss
    ("복사꽃이", "복사꽃", "peach", "이:"), ("새앙쥐", "새앙쥐", "mouse", ""), ("초연히", "초연하다", "dejected", "adverb (-히)"),
    ("멍멍히", "멍멍하다", "dazed", "adverb (-히)"), ("심상히", "심상하다", "ordinary", "adverb (-히)"),
    ("유심히", "유심히", "attentively", ""), ("똑똑히", "똑똑히", "clearly", ""), ("빤히", "빤히", "fixedly", ""),
    ("흘기고", "흘기다", "glare", "-고"), ("채이고", "채이다", "kicked", "-고"), ("세든", "세들다", "rent", "ㄹ dropped"),
    ("장가든", "장가들다", "married", "ㄹ dropped"), ("쳐들고", "쳐들다", "lift", "-고"), ("꺼들어", "꺼들다", "pull up", ""),
    ("걷어올린다", "걷어올리다", "roll up", "plain form"), ("빼나게", "빼나다", "outstanding", "-게"),
    ("물러가며", "물러가다", "withdraw", "-며"), ("물러오다가", "물러오다", "draw back", "-다가"),
    ("자아낼", "자아내다", "evoke", "-ㄹ"), ("빌려줬어요", "빌려주다", "lend", "past polite"),
    ("원고지", "원고지", "manuscript paper", ""), ("진단서가", "진단서", "certificate", "가:"),
    ("내역서만", "내역서", "statement", "만:"), ("육아", "육아", "childcare", ""), ("아무거나", "아무거나", "anything", ""),
    ("되려", "되려", "on the contrary", ""), ("감상적으로", "감상적", "sentimental", "으로:"),
    ("저만치", "저만치", "over there", ""), ("번쩍이며", "번쩍이다", "flash", "-며"), ("거리면서", "거리다", "keep doing", "-면서"),
    ("동부인", "동부인", "wife", ""), ("이상스런", "이상스럽다", "strange", "스런"), ("진달래꽃은", "진달래꽃", "azalea", "은:"),
    ("금도끼를", "금도끼", "golden axe", "를:"), ("쯤", "쯤", "about", ""), ("밤새껏", "밤새", "all night", "껏:"),
    ("너두", "너", "you", "spoken -두"), ("애들보담", "애", "child", "보다"),
    # an ending the lookup lacked, or a truer note on one it had
    ("주거니", "주다", "to give", "-거니"), ("솟아나리다", "솟다", "to rise", "-리다"),
    ("내려오면서는", "내려오다", "to come down", "-면서는"), ("닥치느니만치", "닥치다", "to draw near", "-느니만치"),
    ("봤자", "보다", "to see", "-았자"), ("좋았느니", "좋다", "to be good", "-었느니"), ("깨어보니", "깨다", "wake", "as, when, since"),
    ("있는걸", "있다", "to be", "-는 것을"), ("먹다가", "먹다", "to eat", "-다가"), ("좋다는", "좋다", "to be good", "-다는"),
    # the rule that read it kept to where it holds
    ("펴보구려", "펴다", "unfold", "-아/어 보다"), ("판대야", "팔다", "sell", "-ㄴ대야"), ("일이십니까", "일", "work", "copula"),
    ("일이니", "일", "work", "copula"), ("게로구나", "것", "thing", "게 = 것이"), ("함이라", "하다", "to do", "-ㅁ"),
    ("어디다", "어디", "where", "에다"), ("집이게", "집", "home", "do you suppose"), ("이애야", "얘", "", "calling someone"),
    ("들어오게그려", "들어오다", "to enter", "a command to a friend"), ("들어봅시다그려", "듣다", "to listen", "-아/어 보다"),
])
def test_korean_readings_that_were_wrong_are_right(word, lemma, text, gram):
    r = ko_found(word, lemma, gram)
    assert text in r["senses"][0]["text"], (word, r["senses"][0]["text"])


@pytest.mark.parametrize("word", [
    "낫세",            # 나쎄 "(that) age", not 낫다 + -세
    "부락스런",        # not 부락 "village" + 스럽다
    "그대신",          # 그 대신, not 그대 + (이)신
    "이리십니까",      # 이러십니까, not 이리 + the copula
    "사나이게",        # 사나이 + 게, not 사나 (Sanaa) + 이게
    "가갔니",          # 가겠니 in dialect, not 가다 + 가다
    "켜달고",          # 켜 + 달고 "lit and hung": 달다 "do it for me" is only 달라, 다오
    "응아",            # a baby's cry, not 응 + the vocative
    "오리짜리",        # 오 리 + 짜리, not a duck
])
def test_korean_words_a_rule_misread_are_left_unanswered(word):
    assert not ko.lookup(word, {})["found"], word
    assert ko.lookup("놈들아", {})["lemma"] == "놈" and ko.lookup("원짜리", {})["lemma"] == "원"


def test_korean_shelf_rules_leave_other_readings_alone():
    """The shelf's rules come after every older reading, and keep off words that only look like theirs."""
    for word, lemma in [("위로서", "위"), ("그리며", "그리다"), ("못이", "못"), ("뜻이", "뜻"), ("길인데", "길"),
                        ("전이다", "전"), ("일인가", "일"), ("아시다시피", "알다"), ("셈이니", "셈"), ("자기네", "자기"),
                        ("나라를", "나라"), ("나라는", "나라"), ("친구", "친구"), ("학교에서", "학교"), ("가서", "가다"),
                        ("보내요", "보내다"), ("오셨으니", "오다"), ("사인데", "사이"), ("썼네요", "쓰다")]:
        assert ko.lookup(word, {})["lemma"] == lemma, word
    assert "honorific" in ko.lookup("오셨으니", {})["gram"] and "modern" not in ko.lookup("친구", {})
    assert not ko.lookup("박군", {})["found"]               # not 박다 + -군: a verb's present takes -는군
    assert ko.lookup("라고", {})["lemma"] == "라고"          # not 라 "la" + (이)고
    assert ko.lookup("하였다", {})["also"][0]["lemma"] == "하이다"
    assert ko.lookup("어쨌든", {})["how"] == "exact" and ko.lookup("여보게", {})["lemma"] == "여보게"   # not 이다 + 보다
    for word, wrong in [("양과자", "양과"), ("정적", "정"), ("동서", "동"), ("복네", "복"), ("자빠져서", "자다"),
                        ("추적추적", "추적"), ("부들부들", "부들")]:     # (-이)자, -적, 서, -네, -아/어 빠지다, sound words
        assert ko.lookup(word, {}).get("lemma") != wrong, word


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


def test_hit_rate_on_the_korean_shelf():
    """The Korean stories and poems of the starter shelf (1920s-30s, in modern spelling), cut as the reader cuts a
    page: 84.7% before the rules of their older style, its respellings and our glosses of its common words, 90.3% after
    (90.8% with the readings that are only guesses counted: they are shown, and marked weak).
    What is left is mostly names (김 첨지, 복녀, 허 생원), hanja in brackets, dialect, sound words and rare words."""
    shelf = reader.load_shelf()
    texts = [p for e in shelf["entries"] if e["lang"] == "ko"
             for p in shelf["by_id"][e["id"]]["text"].split("\n") if p.strip()]
    rate, n, misses = lexicon_hit_rate.hit_rate("ko", texts)
    assert n > 20000 and rate >= 0.90, (rate, misses.most_common(10))
