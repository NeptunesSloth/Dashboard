"""Tables written from memory and CompTIA's acronym lists (nereid/tables.py, static/tables.js).

Both are practice: graded on the server, never scheduled. The only thing kept is state["tables"]: per table the day
it was last written clean and in how many tries, per list the position and the acronyms missed."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nereid import drills, packs, state, tables
from nereid.app import app

client = TestClient(app)
OLD = Path(__file__).parent / "data" / "old_save_with_colony.json"
COUNTS = {"security-plus": 106, "network-plus": 199, "a-plus-core1": 200, "a-plus-core2": 200, "cysa-plus": 81}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("NEREID_FILE", ":memory:")
    monkeypatch.delenv("NEREID_TOKEN", raising=False)
    packs.load_all(force=True)
    state.reset_for_tests()
    tables._open.clear()
    yield
    state.reset_for_tests()


def _enrol(*courses):
    st = state.get()
    st["settings"]["courses"] = list(courses)


def _key(spec, r, c):
    return spec["rows"][r][c]


# ---------------------------------------------------------------- the cells
def test_every_kind_of_cell_is_graded_as_written():
    g = tables.grade_cell
    num = {"kind": "number", "want": "65534"}
    assert g(num, "65534") and g(num, "65,534") and g(num, "65 534") and g(num, " 65.534 ")
    assert not g(num, "65535") and not g(num, "") and not g(num, "6553４x") and not g(num, "2^16-2")
    # a grouping mark only where a thousands group begins (the tests hunter: "6.4" was taken for 64)
    n64, k = {"kind": "number", "want": "64"}, {"kind": "number", "want": "1024"}
    assert g(n64, "64") and g(n64, "６４") and not g(n64, "6.4") and not g(n64, "6,4") and not g(n64, "6 4")
    assert all(g(k, x) for x in ("1024", "1,024", "1 024", "1.024", "1'024", "1’024", "1\u00a0024", "1\u202f024", "1_024"))
    assert not any(g(k, x) for x in ("1,0,24", "10,24", "1.02.4", "1,024.", ",1024", "1, 024"))
    big = {"kind": "number", "want": "16777214"}
    assert g(big, "16,777,214") and g(big, "16.777.214") and not g(big, "16,777.214") and not g(big, "1677,7214")
    mask = {"kind": "mask", "want": "255.255.255.192"}
    assert g(mask, "255.255.255.192") and g(mask, " 255.255.255.192 ")
    assert not g(mask, "/26") and not g(mask, "26") and not g(mask, "255.255.255.128") and not g(mask, "255.255.255")
    pre = {"kind": "prefix", "want": "26"}
    assert g(pre, "/26") and g(pre, "26") and not g(pre, "/27") and not g(pre, "255.255.255.192")
    both = {"kind": "transport", "want": "Both"}
    assert all(g(both, x) for x in ("Both", "both", "TCP and UDP", "tcp/udp", "UDP and TCP"))
    assert not g(both, "TCP") and not g(both, "UDP")
    tcp = {"kind": "transport", "want": "TCP"}
    assert g(tcp, "tcp") and not g(tcp, "both") and not g(tcp, "udp")
    port = {"kind": "port", "want": "3389"}
    assert g(port, "3389") and not g(port, "3388")
    ssh = {"kind": "service", "want": "SSH / SFTP"}
    assert g(ssh, "SSH") and g(ssh, "sftp") and g(ssh, "ssh/sftp") and not g(ssh, "Telnet")
    ftp = {"kind": "service", "want": "FTP data"}
    assert g(ftp, "ftp data") and g(ftp, "FTP-data") and not g(ftp, "FTP control")


def test_the_subnet_charts_are_right():
    rows = {r["prefix"]: r for r in tables._subnet_rows(16, 30)}
    assert rows[24] == {"prefix": 24, "mask": "255.255.255.0", "block": 256, "addrs": 256, "hosts": 254}
    assert rows[26] == {"prefix": 26, "mask": "255.255.255.192", "block": 64, "addrs": 64, "hosts": 62}
    assert rows[30] == {"prefix": 30, "mask": "255.255.255.252", "block": 4, "addrs": 4, "hosts": 2}
    assert rows[16] == {"prefix": 16, "mask": "255.255.0.0", "block": 256, "addrs": 65536, "hosts": 65534}
    assert rows[22] == {"prefix": 22, "mask": "255.255.252.0", "block": 4, "addrs": 1024, "hosts": 1022}
    assert rows[23]["block"] == 2 and rows[17]["mask"] == "255.255.128.0"
    t = tables._subnet_table("subnet24", tables.random.Random(1))
    assert len(t["rows"]) == 7 and [c["blank"] for c in t["rows"][0]] == [False, True, True, True, True]
    p = tables._subnet_table("subnet16p", tables.random.Random(1))
    assert len(p["rows"]) == 8 and all([c["blank"] for c in row] == [True, False, False, False, False] for row in p["rows"])
    pw = tables._powers_table()
    assert len(pw["rows"]) == 16 and pw["rows"][-1][1]["want"] == "65536" and pw["rows"][0][1]["want"] == "2"


def _fill(t, spec, wrong_at=None):
    cells = []
    for r, row in enumerate(spec["rows"]):
        cells.append([c["want"] if c["blank"] else "" for c in row])
    if wrong_at:
        r, c = wrong_at
        cells[r][c] = "1"
    return cells


def test_a_table_is_marked_cell_by_cell_and_kept_once_clean():
    _enrol("network-plus")
    t = client.post("/api/tables/start", json={"table": "subnet24"}).json()
    assert t["ok"] and t["cols"][0] == "Prefix" and t["last"] is None
    assert all("want" not in str(c) for row in t["rows"] for c in row)          # the page is never given an answer
    spec = tables._open[t["table"]]["spec"]
    before = copy.deepcopy({k: v for k, v in state.get().items() if k != "tables"})
    res = client.post("/api/tables/check", json={"id": t["table"], "cells": _fill(t, spec, wrong_at=(2, 3))}).json()
    assert not res["clean"] and res["right"] == res["total"] - 1 == 27 and res["tries"] == 1
    m = res["marks"][2][3]
    assert m == {"ok": False, "given": "1", "expected": "64"} and res["marks"][2][0] is None
    assert state.get()["tables"]["clean"] == {}
    res = client.post("/api/tables/check", json={"id": t["table"], "cells": _fill(t, spec)}).json()
    assert res["clean"] and res["tries"] == 2
    rec = state.get()["tables"]["clean"]["subnet24"]
    assert rec["tries"] == 2 and len(rec["day"]) == 10
    # practice only: nothing else in the state moved (no card, no day, no streak, no mistake)
    assert {k: v for k, v in state.get().items() if k != "tables"} == before
    again = client.post("/api/tables/start", json={"table": "subnet24"}).json()
    assert again["last"] == {"days": 0, "tries": 2}
    ov = client.get("/api/tables").json()
    assert next(s for s in ov["subnet"] if s["key"] == "subnet24")["last"] == {"days": 0, "tries": 2}


# ---------------------------------------------------------------- the port table
def test_every_port_in_a_port_table_is_taught_by_an_item_of_that_course():
    idx = packs.item_index()
    names = {p: n for n, p, _ in drills.PORTS}
    assert set(tables.port_courses()) >= {"network-plus", "security-plus", "a-plus-core1", "ccna"}
    for course, ports in tables.TAUGHT.items():
        for port, iid in ports.items():
            assert port in names, (course, port)                         # only drills.PORTS: the two never disagree
            it = idx[iid]
            assert it["pack"] == course, (course, port, iid)
            assert tables.teaches(it, names[port], port), (course, port, iid)
    # and the evidence check is strict: an item that lists a port only as a wrong option does not teach it
    assert not tables.teaches({"type": "mcq", "q": "Which port?", "choices": ["TCP 3306", "TCP 1433"], "why": "Rule 3 opens SQL Server."}, "MySQL", 3306)
    assert not tables.teaches({"type": "mcq", "q": "switchport voice vlan 20 on an FTP server"}, "FTP data", 20)


def test_the_port_table_comes_in_blocks_of_about_ten_both_ways():
    _enrol("network-plus", "security-plus")
    blocks = tables.port_blocks("network-plus")
    assert [len(b) for b in blocks] == [10, 10, 9] and blocks[0][0][1] == 20
    assert sum(len(b) for b in blocks) == len(tables.TAUGHT["network-plus"])
    t = client.post("/api/tables/start", json={"table": "ports", "course": "network-plus", "way": "service", "block": 0}).json()
    assert t["cols"] == ["Service", "Port", "Transport"] and t["rows"][0][0] == {"t": "FTP data"} and t["rows"][0][1]["blank"]
    spec = tables._open[t["table"]]["spec"]
    res = client.post("/api/tables/check", json={"id": t["table"], "cells": _fill(t, spec)}).json()
    assert res["clean"] and "ports:network-plus:service:0" in state.get()["tables"]["clean"]
    u = client.post("/api/tables/start", json={"table": "ports", "course": "network-plus", "way": "port", "block": 2}).json()
    assert u["cols"][0] == "Port" and u["rows"][-1][0] == {"t": "5061"}
    assert not client.post("/api/tables/start", json={"table": "ports", "course": "cissp", "way": "port"}).json()["ok"]
    assert not client.post("/api/tables/start", json={"table": "ports", "course": "network-plus", "block": 9}).json()["ok"]
    ov = client.get("/api/tables").json()
    assert [p["course"] for p in ov["ports"]] == ["network-plus", "security-plus"]


# ---------------------------------------------------------------- the acronym lists
def test_the_lists_shape():
    ls = tables.lists()
    assert {k: len(v["rows"]) for k, v in ls.items()} == COUNTS
    for lid, lst in ls.items():
        acrs = [a for a, _ in lst["rows"]]
        assert len(set(acrs)) == len(acrs), lid
        for a, d in lst["rows"]:
            assert a and d and a.isascii() and a == a.strip() and "\t" not in d, (lid, a)
            assert all(ord(ch) >= 32 for ch in a + d), (lid, a)
        assert lst["code"] and lst["doc"] and lst["title"]
        for a, note in lst["notes"].items():
            assert a in acrs, (lid, a)
            assert set(note) <= {"also", "also_acr", "note"}
    assert packs.get("ccna") and "ccna" not in ls and "isc2-cc" not in ls and "cissp" not in ls       # no list Cisco or ISC2 never published
    # entries kept as printed, misprints included
    rows = dict(ls["network-plus"]["rows"])
    assert "TACAS+" in rows and rows["BNC"] == "Bayonet Neill–Concelman"
    assert dict(ls["a-plus-core1"]["rows"])["NAT"] == "Network Access Translation"


def _ix(lid, acr):
    return [a for a, _ in tables.lists()[lid]["rows"]].index(acr)


def test_spelled_out_forms_are_graded_forgivingly():
    lst = tables.lists()["security-plus"]
    ok = lambda a, s: tables.grade_acronym(lst, _ix("security-plus", a), "a2e", s)   # noqa: E731
    assert ok("CIA", "confidentiality integrity availability")["correct"]
    assert ok("CIA", "Confidentiality, Integrity & Availability")["correct"]
    assert ok("MFA", "multi-factor authentication")["correct"]
    assert ok("SSO", "single signon")["correct"] and ok("SSO", "Single Sign On")["correct"]
    assert ok("SOC", "security operations centre")["correct"]                      # British spelling
    assert ok("BYOD", "Bring your own devices")["correct"]                          # a plural s
    r = ok("CAPTCHA", "completly automated public turing test to tell computers and humans apart")
    assert r["correct"] and r["flag"] == "typo"
    assert not ok("CAPTCHA", "completely automated public turing test to tell computers and humans apar")["correct"]   # a short word
    assert not ok("DoS", "distributed denial of service")["correct"]
    assert not ok("AI", "artifical")["correct"] and not ok("AI", "")["correct"]
    lst1 = tables.lists()["a-plus-core1"]
    one = lambda a, s: tables.grade_acronym(lst1, _ix("a-plus-core1", a), "a2e", s)   # noqa: E731
    assert one("ARM", "Advanced RISC Machine")["correct"] and one("ARM", "Advanced RISC Reduced Instruction Set Computer Machine")["correct"]
    assert one("AMD", "Advanced Micro Devices")["correct"]
    nat = one("NAT", "network address translation")
    assert nat["correct"] and nat["expected"] == nat["full"] == "Network Address Translation" and nat["also"] == ["Network Access Translation"]
    assert nat["note"] == "CompTIA's list prints: Network Access Translation"
    assert one("NAT", "Network Access Translation")["correct"]                    # the print is accepted too
    assert one("OTP", "one-time passcode")["correct"] and one("OTP", "one time password")["correct"]


def test_acronyms_are_exact_but_for_case():
    lst = tables.lists()["a-plus-core1"]
    to = lambda a, s: tables.grade_acronym(lst, _ix("a-plus-core1", a), "e2a", s)["correct"]   # noqa: E731
    assert to("DoS", "DOS") and to("DoS", "dos") and not to("DDoS", "DoS")
    assert to("S.M.A.R.T", "SMART") and to("USB-C", "usb-c") and to("XXS", "XXS") and to("XXS", "XSS")
    assert tables.grade_acronym(lst, _ix("a-plus-core1", "XXS"), "e2a", "x")["expected"] == "XSS"
    assert not to("SATA", "eSATA") and not to("TACACS", "TACACS+")
    np = tables.lists()["network-plus"]
    assert tables.grade_acronym(np, _ix("network-plus", "PCI DSS"), "e2a", "pci dss")["correct"]
    assert tables.grade_acronym(np, _ix("network-plus", "TACAS+"), "e2a", "TACACS+")["correct"]


def test_a_round_repeats_its_misses_and_keeps_its_place():
    _enrol("security-plus", "network-plus")
    before = copy.deepcopy({k: v for k, v in state.get().items() if k != "tables"})
    d = client.post("/api/acronyms/start", json={"list": "security-plus", "way": "e2a", "mode": "next"}).json()
    assert d["ok"] and len(d["questions"]) == 20 and d["from"] == 1 and d["to"] == 20
    rows = tables.lists()["security-plus"]["rows"]
    n_extra = 0
    for n, q in enumerate(d["questions"]):
        acr = rows[q["i"]][0]
        res = client.post("/api/acronyms/answer", json={"id": d["round"], "n": n, "answer": "zz" if n in (3, 7) else acr}).json()
        assert res["correct"] == (n not in (3, 7))
        if n in (3, 7):
            assert res["again"]["i"] == q["i"]
            n_extra += 1
    assert n_extra == 2
    rec = state.get()["tables"]["acr"]["security-plus"]
    assert rec["pos"] == 20 and rec["missed"] == [rows[3][0], rows[7][0]]
    # the repeats: answering them right puts them right
    res = client.post("/api/acronyms/answer", json={"id": d["round"], "n": 20, "answer": rows[3][0]}).json()
    assert res["correct"] and "again" not in res
    res = client.post("/api/acronyms/answer", json={"id": d["round"], "n": 21, "answer": "nope"}).json()
    assert not res["correct"] and "again" not in res and res["finished"]
    assert state.get()["tables"]["acr"]["security-plus"]["missed"] == [rows[3][0], rows[7][0]]   # a repeat is practice
    nxt = client.post("/api/acronyms/start", json={"list": "security-plus", "way": "a2e", "mode": "next"}).json()
    assert nxt["from"] == 21 and nxt["questions"][0]["q"] == rows[20][0]
    m = client.post("/api/acronyms/start", json={"list": "security-plus", "way": "e2a", "mode": "missed"}).json()
    assert sorted(q["i"] for q in m["questions"]) == [3, 7]
    k = next(n for n, q in enumerate(m["questions"]) if q["i"] == 3)
    client.post("/api/acronyms/answer", json={"id": m["round"], "n": k, "answer": rows[3][0]})
    assert state.get()["tables"]["acr"]["security-plus"]["missed"] == [rows[7][0]]
    assert {k: v for k, v in state.get().items() if k != "tables"} == before    # nothing scheduled, nothing counted
    ov = client.get("/api/tables").json()
    assert {a["list"] for a in ov["acronyms"]} == {"security-plus", "network-plus"}
    assert next(a for a in ov["acronyms"] if a["list"] == "security-plus") == {
        "list": "security-plus", "title": "Security+ acronyms", "exam": "CompTIA Security+", "code": "SY0-801", "count": 106, "pos": 20, "missed": 1}


def test_the_last_round_wraps_to_the_start():
    _enrol("cysa-plus")
    state.get()["tables"]["acr"]["cysa-plus"] = {"pos": 81, "missed": []}
    d = client.post("/api/acronyms/start", json={"list": "cysa-plus", "way": "a2e", "mode": "next"}).json()
    assert d["wrapped"] and d["from"] == 1
    state.get()["tables"]["acr"]["cysa-plus"] = {"pos": 80, "missed": []}
    d = client.post("/api/acronyms/start", json={"list": "cysa-plus", "way": "a2e", "mode": "next"}).json()
    assert len(d["questions"]) == 1 and d["to"] == 81
    assert not client.post("/api/acronyms/start", json={"list": "cysa-plus", "mode": "missed"}).json()["ok"]
    assert not client.post("/api/acronyms/start", json={"list": "ccna"}).json()["ok"]


# ---------------------------------------------------------------- the state
def test_the_record_is_sanitised_and_bounded():
    raw = {"clean": {"subnet24": {"day": "2026-11-01", "tries": 3}, "bad key!": {"day": "2026-11-01"}, "powers": {"day": "yesterday"},
                     **{f"ports:x:service:{i}": {"day": "2026-01-01", "tries": 1} for i in range(400)}},
           "acr": {"security-plus": {"pos": -5, "missed": ["CIA", "CIA", 7, "x" * 40, *[f"A{i}" for i in range(900)]]}, "x": "nope"},
           "junk": 1}
    out = tables.sanitize(raw)
    assert set(out) == {"clean", "acr"} and len(out["clean"]) == tables.CAP_TABLES
    assert "bad key!" not in out["clean"] and "powers" not in out["clean"]
    sp = out["acr"]["security-plus"]
    assert sp["pos"] == 0 and sp["missed"][0] == "CIA" and sp["missed"].count("CIA") == 1 and len(sp["missed"]) == tables.CAP_MISSED
    assert "x" not in out["acr"]
    assert tables.sanitize(None) == tables.blank() and tables.sanitize([1]) == tables.blank()
    st = state.sanitize({"cards": {}, "tables": raw})
    assert st["tables"] == out


def test_an_old_save_loads_unchanged_and_gains_an_empty_record():
    old = json.loads(OLD.read_text(encoding="utf-8"))
    a = state.sanitize(copy.deepcopy(old))
    assert a["tables"] == {"clean": {}, "acr": {}}
    b = state.sanitize(json.loads(json.dumps(a)))
    assert b == a
    # and a save with the record keeps it through a round trip
    a["tables"] = {"clean": {"powers": {"day": "2026-11-20", "tries": 1}}, "acr": {"network-plus": {"pos": 40, "missed": ["TACAS+"]}}}
    assert state.sanitize(json.loads(json.dumps(a)))["tables"] == a["tables"]


def test_the_page_is_served_and_cached():
    assert client.get("/tables.js").status_code == 200
    sw = (Path(__file__).parent.parent / "nereid" / "static" / "sw.js").read_text(encoding="utf-8")
    assert "'/tables.js'" in sw


# ---------------------------------------------------------------- what is taught where the list has a misprint
def test_misprints_are_taught_in_their_established_form_and_the_print_is_named():
    ls = tables.lists()
    taught = {lid: dict(lst["taught"]) for lid, lst in ls.items()}
    want = {("security-plus", "PDF"): "Portable Document Format", ("security-plus", "SAML"): "Security Assertion Markup Language",
            ("network-plus", "WAP"): "Wireless Access Point", ("network-plus", "IGP"): "Interior Gateway Protocol",
            ("network-plus", "VTP"): "VLAN Trunking Protocol", ("network-plus", "PCI DSS"): "Payment Card Industry Data Security Standard",
            ("a-plus-core1", "HDMI"): "High-Definition Multimedia Interface", ("a-plus-core1", "IMAP"): "Internet Message Access Protocol",
            ("a-plus-core2", "RADIUS"): "Remote Authentication Dial-in User Service", ("a-plus-core2", "CAC"): "Common Access Card",
            ("a-plus-core2", "WISP"): "Wireless Internet Service Provider", ("a-plus-core1", "VNC"): "Virtual Network Computing",
            ("cysa-plus", "ASN"): "Autonomous System Number", ("cysa-plus", "EPSS"): "Exploit Prediction Scoring System",
            ("cysa-plus", "DKIM"): "DomainKeys Identified Mail"}
    for (lid, acr), full in want.items():
        assert taught[lid][acr] == full, (lid, acr)
    assert "TACACS+" in taught["network-plus"] and "TACAS+" not in taught["network-plus"] and "XSS" in taught["a-plus-core1"]
    # CompTIA's own choices stay as printed, the other form accepted
    assert taught["cysa-plus"]["DNS"] == "Domain Name Service" and taught["network-plus"]["LC"] == "Local Connector"
    assert taught["a-plus-core1"]["SPICE"] != taught["a-plus-core2"]["SPICE"]
    for lid, lst in ls.items():
        acrs = [a for a, _ in lst["rows"]]
        assert len(lst["taught"]) == len(lst["rows"]), lid
        for a, f in lst["fixed"].items():
            assert a in acrs and f["source"], (lid, a)                      # every correction names its source
            i = acrs.index(a)
            assert f["acronym"] != a or f["full"] != lst["rows"][i][1], (lid, a)    # a correction changes something
            res = tables.grade_acronym(lst, i, "a2e", lst["rows"][i][1])
            assert res["correct"] and res["note"].startswith("CompTIA's list prints: "), (lid, a)     # the print: right, and named
            assert tables.grade_acronym(lst, i, "e2a", a)["correct"], (lid, a)
        assert not set(lst["fixed"]) & (set(lst["notes"]) - {"EPSS"}), lid  # a correction is not also a kept-as-printed note
    # an acronym corrected in one list is taught the same way in every list that has it
    fixed = {f["acronym"]: f["full"] for lst in ls.values() for f in lst["fixed"].values()}
    for lid, lst in ls.items():
        for a, d in lst["taught"]:
            if a in fixed:
                assert tables.fold(d) == tables.fold(fixed[a]), (lid, a, d, fixed[a])


def test_a_round_asks_the_corrected_acronym():
    _enrol("network-plus")
    st = state.get()
    st["tables"]["acr"]["network-plus"] = {"pos": _ix("network-plus", "TACAS+"), "missed": []}
    d = client.post("/api/acronyms/start", json={"list": "network-plus", "way": "a2e", "mode": "next"}).json()
    assert d["questions"][0]["q"] == "TACACS+"
    res = client.post("/api/acronyms/answer", json={"id": d["round"], "n": 0, "answer": "Terminal Access Controller Access-Control System Plus"}).json()
    assert res["correct"] and res["acronym"] == "TACACS+" and res["note"] == "CompTIA's list prints: TACAS+"


def test_one_slip_never_turns_one_term_into_another():
    ls = tables.lists()

    def g(lid, acr, s):
        lst = ls[lid]
        return tables.grade_acronym(lst, [a for a, _ in lst["rows"]].index(acr), "a2e", s)
    wrong = [("security-plus", "IP", "Intranet Protocol"), ("network-plus", "CIDR", "Classless Intra-domain Routing"),
             ("network-plus", "NAC", "Network Address Control"), ("security-plus", "MFA", "Multifactor Authorization"),
             ("network-plus", "FTP", "File Transport Protocol"), ("network-plus", "SMTP", "Single Mail Transfer Protocol"),
             ("network-plus", "SSH", "Security Shell"), ("security-plus", "TLS", "Transfer Layer Security"),
             ("security-plus", "LDAP", "Lightweight Director Access Protocol"), ("network-plus", "IAM", "Identify and Access Management"),
             ("security-plus", "XDR", "Extender Detection and Response"), ("cysa-plus", "CERT", "Computer Emergence Response Team"),
             ("security-plus", "DDoS", "Distribute Denial of Service"), ("cysa-plus", "ASN", "Autonomous System Numbers Anonymous")]
    for lid, acr, s in wrong:
        assert not g(lid, acr, s)["correct"], (lid, acr, s)
    slips = [("security-plus", "LDAP", "Lightweight Directroy Access Protocol"), ("security-plus", "MFA", "Multi-factor Authentikation"),
             ("security-plus", "CVE", "Common Vulnerabilites and Exposures"), ("network-plus", "DHCP", "Dynamic Host Configuraton Protocol")]
    for lid, acr, s in slips:
        r = g(lid, acr, s)
        assert r["correct"] and r["flag"] == "typo", (lid, acr, s)
    assert not g("security-plus", "SSO", "Single Sing-on")["correct"]          # a slip in a short word is not forgiven


def test_the_lists_load_with_windows_line_endings_and_a_byte_order_mark(tmp_path, monkeypatch):
    for f in tables.ACR_DIR.iterdir():
        if f.suffix in (".tsv", ".yaml"):
            (tmp_path / f.name).write_bytes(b"\xef\xbb\xbf" + f.read_bytes().replace(b"\n", b"\r\n"))
    want = tables.lists()
    monkeypatch.setattr(tables, "ACR_DIR", tmp_path)
    monkeypatch.setattr(tables, "_lists", None)
    got = tables.lists()
    assert got == want
    monkeypatch.setattr(tables, "_lists", None)


def test_a_transport_that_is_true_both_ways_is_never_marked_wrong():
    assert drills.BOTH_TOO == {389, 443, 3389}
    for course in ("network-plus", "a-plus-core1"):
        spec = tables._ports_table(course, "service", next(i for i, b in enumerate(tables.port_blocks(course)) if any(p == 3389 for _, p, _ in b)))
        rdp = next(row[2] for row in spec["rows"] if row[1]["want"] == "3389")
        assert tables.grade_cell(rdp, "TCP") and tables.grade_cell(rdp, "Both") and tables.grade_cell(rdp, "tcp/udp")
        assert not tables.grade_cell(rdp, "UDP") and rdp["show"] == "TCP (or Both)"
    dns = {"kind": "transport", "want": "Both"}
    assert not tables.grade_cell(dns, "UDP")
    telnet = {"kind": "transport", "want": "TCP"}
    assert not tables.grade_cell(telnet, "Both")
    # the port run asks the same: "both" for RDP is right there too
    from nereid import games
    r = tables.random.Random(0)
    for _ in range(4000):
        q = games._port_q(r, {})
        if q["q"].startswith("Does RDP"):
            assert "tcp" in q["a"] and "both" in q["a"]
            break
    else:
        raise AssertionError("no RDP transport question drawn")


def test_cells_take_full_width_and_spaced_input():
    g = tables.grade_cell
    assert g({"kind": "mask", "want": "255.255.255.192"}, "２５５．２５５．２５５．１９２")
    assert g({"kind": "prefix", "want": "26"}, "／２６") and g({"kind": "prefix", "want": "26"}, "/ 26")
    assert g({"kind": "number", "want": "1024"}, "１,０２４") and g({"kind": "number", "want": "64"}, "064")
    assert g({"kind": "mask", "want": "255.255.255.0"}, "255.255.255.000") and not g({"kind": "mask", "want": "255.255.255.0"}, "255.255.255.0.")
