"""Tables written from memory, and CompTIA's acronym lists.

Two kinds of practice, both graded here and neither ever scheduled (no card is read or written, nothing is counted):

* **Tables from memory.** What instructors teach for the exam: write the subnet chart and the port table onto the
  scratch sheet from nothing. A table is a blank grid; every cell is typed and graded on its own (``grade_cell``), the
  page marks each cell and shows the right value in a wrong one, and "the whole table again" until it is clean.
  Tables: the subnet chart /24 to /30 and /16 to /23 (mask, block size, addresses, usable hosts; or the prefix
  column blank instead), the powers of two 2^1 to 2^16, and the port table of one course, in blocks of about ten,
  given the service (fill port and transport) or given the port (fill service and transport).
  The port table is ``drills.PORTS`` (so the drill, the runs and the table never disagree) limited to the ports a
  course itself teaches: ``TAUGHT`` names, per course and port, the item that teaches it (``teaches`` checks it;
  ``tests/test_tables_acronyms.py`` holds every entry).
* **The official acronym lists** (``acronyms/``, CompTIA's, as printed; README there). Rounds of 20, typed, one way
  or the other (acronym -> spelled-out form, graded forgivingly; spelled-out form -> acronym, exact, case-blind); a
  first-time miss comes back once at the end of the round. "Next" works through the list in order over days (the
  position is kept per list), "Missed" redoes only the ones missed last time.

The one thing kept (``state["tables"]``, ``sanitize``): per table the day it was last written clean and how many
tries that took, and per list the position and the acronyms missed and not yet put right. Nothing here is an answer
to a study session, so undo has nothing to restore.
"""
from __future__ import annotations

import ipaddress
import random
import re
import time
import unicodedata
import uuid
from pathlib import Path

import yaml
from fastapi import APIRouter
from pydantic import BaseModel

from . import drills, engine, games, packs, state

HERE = Path(__file__).parent
ACR_DIR = HERE / "acronyms"
ROUND = 20                      # acronyms in a round (before the misses come back)
BLOCK = 10                      # rows in a block of the port table (about: the blocks are made even)
CAP_TABLES, CAP_MISSED = 200, 400
MIN_PORTS = 8                   # a course that teaches fewer ports has no port table

# ---------------------------------------------------------------------------
# the subnet chart and the powers of two
# ---------------------------------------------------------------------------
SUBNET = {"subnet24": (24, 30), "subnet16": (16, 23)}
COLS = {"prefix": "Prefix", "mask": "Mask", "block": "Block size", "addrs": "Addresses", "hosts": "Usable hosts"}
NAMES = {"subnet24": "The subnet chart, /24 to /30", "subnet16": "The subnet chart, /16 to /23",
         "subnet24p": "The subnet chart, /24 to /30, prefix blank", "subnet16p": "The subnet chart, /16 to /23, prefix blank",
         "powers": "Powers of two, 2^1 to 2^16"}


def _subnet_rows(lo: int, hi: int) -> list[dict]:
    rows = []
    for p in range(lo, hi + 1):
        net = ipaddress.IPv4Network(f"0.0.0.0/{p}")
        octet_end = 32 if p >= 24 else 24          # the block counts in the octet the mask ends in: 4th from /24, 3rd for /16-/23
        rows.append({"prefix": p, "mask": str(net.netmask), "block": 2 ** (octet_end - p), "addrs": 2 ** (32 - p), "hosts": 2 ** (32 - p) - 2})
    return rows


def _subnet_table(key: str, r: random.Random) -> dict:
    lo, hi = SUBNET[key.rstrip("p")]
    rows = _subnet_rows(lo, hi)
    third = lo == 16
    cols = ["prefix", "mask", "block", "addrs", "hosts"]
    heads = [COLS[c] if c != "block" else f"Block size ({'3rd' if third else '4th'} octet)" for c in cols]
    blank = ["prefix"] if key.endswith("p") else ["mask", "block", "addrs", "hosts"]
    if key.endswith("p"):
        r.shuffle(rows)                             # the prefixes from the rest, not from the order
    out = []
    for row in rows:
        cells = []
        for c in cols:
            v = row[c]
            kind = "prefix" if c == "prefix" else "mask" if c == "mask" else "number"
            show = f"/{v}" if c == "prefix" else f"{v:,}" if isinstance(v, int) else v
            cells.append({"kind": kind, "want": str(v), "show": show, "blank": c in blank})
        out.append(cells)
    return {"cols": heads, "rows": out}


def _powers_table() -> dict:
    return {"cols": ["Power", "Value"],
            "rows": [[{"kind": "text", "want": f"2^{n}", "show": f"2^{n}", "blank": False},
                      {"kind": "number", "want": str(2 ** n), "show": f"{2 ** n:,}", "blank": True}] for n in range(1, 17)]}


# ---------------------------------------------------------------------------
# the port table: drills.PORTS, limited to what each course teaches
# ---------------------------------------------------------------------------
# course -> port -> the item of that course that states the port for the service (checked by ``teaches``)
TAUGHT: dict[str, dict[int, str]] = {
    "network-plus": {20: "np-1b-ftp", 21: "np-1b-ftp", 22: "np-1b-ssh", 23: "np-1b-telnet", 25: "np-1b-smtp", 49: "np-4-tacacs",
                     53: "np-1b-dns", 67: "np-1b-dhcp", 68: "np-1b-dhcp", 69: "np-1e-m05", 80: "np-h-14", 110: "np-h-14",
                     123: "np-3-ntp", 143: "np-1e-q19", 161: "np-1b-snmp", 162: "np-1b-snmp", 389: "np-4-ldap", 443: "np-1b-https",
                     445: "np-1e-q22", 514: "np-3c-q05", 587: "np-1b-smtp", 636: "np-1e-m03", 1433: "np-1e-q22", 1812: "np-4-radius",
                     1813: "np-4-radius", 3306: "np-h-14", 3389: "np-1b-rdp", 5060: "np-1e-q29", 5061: "np-1e-q29"},
    "security-plus": {21: "sp-3d-q17", 22: "sp-h-12", 23: "sp-h-01", 80: "sp-h-01", 161: "sp-h-12", 389: "sp-4c-ldap", 443: "sp-h-01",
                      587: "sp-h-15", 636: "sp-4e-q03", 993: "sp-h-12", 1433: "sp-h-15", 3389: "sp-h-01"},
    "a-plus-core1": {20: "ap1-2a-ftp", 21: "ap1-2a-ftp", 22: "ap1-2a-ssh", 23: "ap1-h-04", 25: "ap1-2a-smtp", 53: "ap1-2x-dns",
                     67: "ap1-2x-dhcp", 68: "ap1-2x-dhcp", 80: "ap1-2x-q01", 110: "ap1-2a-pop3", 143: "ap1-2a-imap", 389: "ap1-2a-ldap",
                     443: "ap1-2x-q01", 445: "ap1-2a-smb", 3389: "ap1-2a-rdp"},
    "ccna": {20: "cn-4x-m03", 21: "cn-v2d-m01", 22: "cn-v2d-m01", 23: "cn-5x-q14", 25: "cn-v2d-o02", 49: "cn-v2d-q32", 67: "cn-5x-q17",
             69: "cn-v2d-m01", 80: "cn-v2d-m01", 162: "cn-4x-q15", 443: "cn-h-23", 1812: "cn-v2d-q04", 1813: "cn-v2d-q04"},
    "cysa-plus": {22: "cy-h-09", 23: "cy-2b-q02", 53: "cy-1z2-q05", 80: "cy-2x-q27", 123: "cy-2y-q02", 161: "cy-2b-q02",
                  445: "cy-1x-q20", 3306: "cy-h-09", 3389: "cy-1x-q16"},
    "isc2-cc": {21: "cc-4c-q24", 22: "cc-4-q02", 23: "cc-4c-q04", 25: "cc-4b-q03", 53: "cc-4b-q01", 67: "cc-4b-q01", 80: "cc-4-q01",
                443: "cc-4-q01", 3389: "cc-4b-q02"},
}
# the words that name each service in an item (a port's item must name it in the same sentence)
_KEYS = {"Microsoft SQL Server": r"SQL Server", "SSH / SFTP": r"SSH|SFTP", "SIP over TLS": r"SIP", "SMTP submission (STARTTLS)": r"SMTP|submi",
         "DHCP server": r"DHCP", "DHCP client": r"DHCP", "FTP data": r"FTP", "FTP control": r"FTP", "SNMP traps": r"SNMP|trap",
         "RADIUS authentication": r"RADIUS", "RADIUS accounting": r"RADIUS", "Syslog": r"syslog"}


def _strings(v) -> list[str]:
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [t for x in v.values() for t in _strings(x)]
    if isinstance(v, list):
        return [t for x in v for t in _strings(x)]
    return []


def teaches(item: dict, name: str, port: int) -> bool:
    """True when one sentence of the item (or a concept's term with its definition) states the port beside the
    service: "TCP 445 is SMB", "SSH: ... on TCP port 22", "23/tcp open telnet". Wrong options are not read."""
    key = re.compile(_KEYS.get(name, re.escape(re.sub(r"\s*\(.*?\)", "", name))), re.I)
    n = str(port)
    rx = re.compile(rf"(?i)(\bports?\s+(?:\d+\s*(?:,|and|or|/)\s*)*{n}\b|\b(?:tcp|udp)(?:\s+and\s+udp|\s+or\s+udp|/udp)?(?:\s+ports?)?\s+(?:\d+\s*(?:,|and|or|/)\s*)*{n}\b"
                    rf"|\b{n}/(?:tcp|udp)\b|\beq\s+{n}\b|\b{n}\s+(?:is|for|and\s+\d+\s+(?:are|for))\b|\(\s*{n}\s*\)|\b(?:on|uses?|to)\s+{n}\b)")
    pre = (str(item.get("term", "")) + ": ") if item.get("type") == "concept" else ""
    for k, v in item.items():
        if k in ("id", "pack", "unit", "choices", "from", "decoys"):
            continue
        for s in _strings(v):
            for seg in re.split(r"(?<=[.;?!])\s+|\s+-\s+", s):
                seg = pre + seg
                if rx.search(seg) and key.search(seg):
                    return True
    return False


def port_rows(course: str) -> list[tuple[str, int, str]]:
    """(service, port, transport) of drills.PORTS that this course teaches, by port."""
    have = TAUGHT.get(course, {})
    return sorted([p for p in drills.PORTS if p[1] in have], key=lambda p: p[1])


def port_courses() -> list[str]:
    return [c for c in TAUGHT if packs.get(c) and len(port_rows(c)) >= MIN_PORTS]


def port_blocks(course: str) -> list[list[tuple[str, int, str]]]:
    rows = port_rows(course)
    n = max(1, round(len(rows) / BLOCK))
    size = -(-len(rows) // n)
    return [rows[i:i + size] for i in range(0, len(rows), size)]


def _transport(proto: str) -> str:
    return "Both" if proto == "TCP and UDP" else proto


def _ports_table(course: str, way: str, block: int) -> dict | None:
    blocks = port_blocks(course)
    if not 0 <= block < len(blocks):
        return None
    rows = []
    for name, port, proto in blocks[block]:
        svc = {"kind": "service", "want": name, "show": name, "blank": way == "port"}
        prt = {"kind": "port", "want": str(port), "show": str(port), "blank": way == "service"}
        tr = {"kind": "transport", "want": _transport(proto), "show": _transport(proto), "blank": True}
        if port in drills.BOTH_TOO:                  # TCP as taught, and UDP on the port is true too: Both is right as well
            tr.update(both_ok=True, show=f"{tr['show']} (or Both)")
        rows.append([svc, prt, tr] if way == "service" else [prt, svc, tr])
    return {"cols": ["Service", "Port", "Transport"] if way == "service" else ["Port", "Service", "Transport"], "rows": rows}


# ---------------------------------------------------------------------------
# grading a cell
# ---------------------------------------------------------------------------
# A number is plain digits, or digits in thousands groups: one to three, then groups of exactly three, all split by
# the same one mark (a comma, a dot, a space, an apostrophe or an underscore): "1,024", "1 024", "1.024", "65.534".
# A mark anywhere else is not a grouping: "6.4" is not 64, nor "1,0,24" 1024.
_GROUPED = re.compile(r"\d{1,3}(?:([,.'_ ])\d{3})(?:\1\d{3})*")


def _digits(given: str) -> int | None:
    got = re.sub(r"\s", " ", unicodedata.normalize("NFKC", given).strip()).replace("’", "'")     # (a no-break or thin space is a space)
    if not got.isascii():
        return None
    if not got.isdigit() and not _GROUPED.fullmatch(got):
        return None
    got = re.sub(r"\D", "", got)
    return int(got) if len(got) <= 12 else None


def _svc(s: str) -> str:
    return re.sub(r"[\s/_-]+", " ", unicodedata.normalize("NFKC", s).lower()).strip()


def grade_cell(cell: dict, given) -> bool:
    """One typed cell. A number: digits, with or without thousands separators in their own places (``_GROUPED``). A mask: dotted decimal, exactly (a
    mask cell asks for the mask, so /26 is not it). A prefix: 26 or /26. A transport: TCP, UDP, or Both (also
    "TCP and UDP", "TCP/UDP"). A service: any of its spellings (``games._port_forms``: "SSH" or "SFTP" for 22),
    case and spacing aside."""
    given = unicodedata.normalize("NFKC", given).strip() if isinstance(given, str) else ""     # full-width digits, dots, slash
    if not given or len(given) > 60:
        return False
    kind, want = cell["kind"], cell["want"]
    if kind in ("number", "port"):
        return _digits(given) == int(want)
    if kind == "prefix":
        m = re.fullmatch(r"/?\s*(\d{1,2})", given)
        return bool(m) and int(m.group(1)) == int(want)
    if kind == "mask":
        parts = re.split(r"\s*\.\s*", given)
        return len(parts) == 4 and all(p.isdigit() and len(p) <= 3 for p in parts) and ".".join(str(int(p)) for p in parts) == want
    if kind == "transport":
        g = re.sub(r"[^a-z]", "", given.lower())
        if want == "Both" or cell.get("both_ok"):
            if g in ("both", "tcpandudp", "udpandtcp", "tcpudp", "udptcp"):
                return True
        if want == "Both":
            return False
        return g == want.lower()
    if kind == "service":
        exact, _loose = games._port_forms(want)
        return _svc(given) in {_svc(f) for f in exact}
    return False


# ---------------------------------------------------------------------------
# the acronym lists
# ---------------------------------------------------------------------------
_lists: dict[str, dict] | None = None


def _read_text(path: Path) -> str:
    """A data file as text: UTF-8 with or without a byte-order mark, any line endings (a copy saved on Windows)."""
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def lists() -> dict[str, dict]:
    """list id (the course id) -> {title, exam, code, doc, rows: [(acronym, printed form)], taught: [(acronym, form)],
    fixed: {printed acronym: {acronym, full, source}}, notes}. ``rows`` is the record of the source, as printed;
    ``taught`` is what the drill asks and shows: the print, or its correction from corrections.yaml."""
    global _lists
    if _lists is None:
        meta = yaml.safe_load(_read_text(ACR_DIR / "index.yaml")) or {}
        fixes = yaml.safe_load(_read_text(ACR_DIR / "corrections.yaml")) or {}
        out = {}
        for lid, m in meta.items():
            rows = []
            for ln in _read_text(ACR_DIR / f"{lid}.tsv").split("\n"):
                if ln.strip():
                    a, _, d = ln.partition("\t")
                    rows.append((a.strip(), d.strip()))
            fixed = {str(a): {"acronym": str(f.get("acronym") or a), "full": str(f.get("full") or dict(rows).get(a, "")),
                              "source": str(f.get("source", ""))} for a, f in (fixes.get(lid) or {}).items()}
            taught = [(fixed[a]["acronym"], fixed[a]["full"]) if a in fixed else (a, d) for a, d in rows]
            out[lid] = {**{k: str(m.get(k, "")) for k in ("title", "exam", "code", "doc")}, "rows": rows, "taught": taught,
                        "fixed": fixed, "notes": m.get("notes") or {}}
        _lists = out
    return _lists


_BRIT = [(re.compile(r"isation$"), "ization"), (re.compile(r"is(e|ed|es|ing)$"), r"iz\1"), (re.compile(r"yse$"), "yze"),
         (re.compile(r"our$"), "or"), (re.compile(r"tre$"), "ter"), (re.compile(r"ence$"), "ense")]


def _word(w: str) -> str:
    for rx, to in _BRIT:
        w = rx.sub(to, w)
    if len(w) > 3 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    return w


def _fwords(s: str) -> list[str]:
    s = unicodedata.normalize("NFKC", str(s or "")).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9+]+", " ", s)
    return [_word(w) for w in s.split() if w != "and"]


def fold(s: str) -> str:
    """A spelled-out form as it is compared: case, hyphens, spaces, punctuation, "and" / "&", a plural s and British
    or American spelling (-ise/-ize, -our/-or, -tre/-ter, -ence/-ense, -yse/-yze) all set aside."""
    return "".join(_fwords(s))


SLIP_MIN = 8                    # a slip is forgiven only inside a word of at least this many letters
# Words one slip from a word of the lists that name something else: never taken for a slip (with every word of the
# lists and of the certificate courses, ``_vocab``). Most pairs that matter are two or more edits apart and fail anyway.
CONFUSABLE = ("internet intranet inter intra interior internal transfer transport transmit transmission simple single "
              "secure security access address authentication authorization identity identify directory director "
              "extended extender emergency emergence distributed distribute prediction predication anonymous autonomous "
              "service server computing computer media medium").split()
_vocab_cache: set[str] | None = None


def _vocab() -> set[str]:
    """Every word (folded) of the acronym lists, their accepted forms and the certificate courses' items: a slip
    that lands on one of these is a different word, not a slip."""
    global _vocab_cache
    if _vocab_cache is None:
        v = {_word(w) for w in CONFUSABLE}
        for lst in lists().values():
            for _, d in [*lst["rows"], *lst["taught"]]:
                v.update(_fwords(d))
            for note in lst["notes"].values():
                for x in note.get("also", []):
                    v.update(_fwords(x))
        for pid in packs.load_all():
            p = packs.get(pid) or {}
            if not p.get("exam"):
                continue
            for u in p.get("units", []):
                for it in u.get("items", []):
                    for t in _strings(it):
                        v.update(_fwords(t))
        _vocab_cache = v
    return _vocab_cache


def _slip(given: list[str], form: list[str]) -> bool:
    """One slip in one long word, the rest as it should be (spaces and hyphens aside), and the slipped word not itself
    a word of the lists or the courses ("Intranet" for "Internet", "Director" for "Directory" are other words, never
    slips)."""
    g, f = "".join(given), "".join(form)
    if len(f) < 10 or not engine._edit1(g, f):
        return False
    p = next((k for k in range(min(len(g), len(f))) if g[k] != f[k]), min(len(g), len(f)))
    start, w = 0, form[-1]
    for k, x in enumerate(form):                 # the word of the form the slip is in
        if p < start + len(x) or k == len(form) - 1:
            w = x
            break
        start += len(x)
    if len(w) < SLIP_MIN:
        return False
    mine = g[start:start + len(w) + len(g) - len(f)]
    return mine not in _vocab() and _word(mine) not in _vocab()


def _variants(printed: str) -> list[str]:
    """The printed form, with a bracketed part left out or written in ("Advanced RISC [Reduced Instruction Set
    Computer] Machine": either way) and a company's ", Inc." left off."""
    out = {printed}
    for o, c in (("[", "]"), ("(", ")")):
        for v in list(out):
            if o in v:
                out.add(re.sub(rf"\s*\{o}[^\{c}]*\{c}", "", v))
                out.add(v.replace(o, " ").replace(c, " "))
    out |= {re.sub(r",?\s*Inc\.?$", "", v) for v in out}
    return [v for v in out if v.strip()]


def _acr(s: str) -> str:
    return re.sub(r"[^A-Z0-9+]", "", unicodedata.normalize("NFKC", str(s or "")).upper())


def grade_acronym(lst: dict, i: int, way: str, given) -> dict:
    """{correct, flag, expected, also, note, acronym, full}. The entry is asked and shown as taught (the print, or
    its correction); the printed form is always accepted too, and a corrected entry says what the list prints.
    way "a2e": the spelled-out form, forgiving as ``fold`` says, one slip forgiven inside one long word (flag
    "typo"; ``_slip``). way "e2a": the acronym, exact but for case, spaces and dots ("PCI DSS", "S.M.A.R.T")."""
    acr_p, printed = lst["rows"][i]
    acr, full = lst["taught"][i]
    note = lst["notes"].get(acr_p) or {}
    fix = lst["fixed"].get(acr_p)
    also = [str(x) for x in note.get("also", [])]
    also_acr = [str(x) for x in note.get("also_acr", [])]
    said = str(note.get("note", ""))
    if fix:
        if full != printed:
            also = [printed, *also]
        if acr != acr_p:
            also_acr = [acr_p, *also_acr]
        shown = (f"{acr_p}, {printed}" if full != printed else acr_p) if acr != acr_p else printed
        said = f"CompTIA's list prints: {shown}" + (f". {said}" if said else "")
    given = given if isinstance(given, str) else ""
    res = {"correct": False, "flag": None, "expected": full if way == "a2e" else acr, "also": also if way == "a2e" else also_acr,
           "note": said, "acronym": acr, "full": full}
    if way == "e2a":
        got = _acr(given)
        same = {_acr(a) for a, d in lst["taught"] if fold(d) == fold(full)} | {_acr(x) for x in [acr_p, *also_acr]}
        res["correct"] = bool(got) and got in same
        return res
    got = _fwords(given)
    if not got:
        return res
    forms = [_fwords(v) for p in [full, *also] for v in _variants(p)]
    if "".join(got) in {"".join(f) for f in forms}:
        res["correct"] = True
    elif any(_slip(got, f) for f in forms):
        res["correct"], res["flag"] = True, "typo"
    return res


# ---------------------------------------------------------------------------
# what is kept: state["tables"]
# ---------------------------------------------------------------------------
_KEY = re.compile(r"^[a-z0-9:+-]{1,64}$")


def blank() -> dict:
    return {"clean": {},      # table key -> {"day": "YYYY-MM-DD", "tries": n}: last written clean, and in how many tries
            "acr": {}}        # list id -> {"pos": next index in order, "missed": [acronyms missed and not yet put right]}


def sanitize(raw) -> dict:
    out = blank()
    if not isinstance(raw, dict):
        return out
    cl = raw.get("clean")
    for k, v in list(cl.items() if isinstance(cl, dict) else [])[-CAP_TABLES:]:
        if isinstance(k, str) and _KEY.match(k) and isinstance(v, dict) and isinstance(v.get("day"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v["day"]):
            out["clean"][k] = {"day": v["day"], "tries": state._int(v.get("tries"), 1, 1, 999)}
    ac = raw.get("acr")
    for k, v in list(ac.items() if isinstance(ac, dict) else [])[:20]:
        if isinstance(k, str) and _KEY.match(k) and isinstance(v, dict):
            ms = v.get("missed")
            missed = list(dict.fromkeys(x for x in ms if isinstance(x, str) and 0 < len(x) <= 16))[:CAP_MISSED] if isinstance(ms, list) else []
            out["acr"][k] = {"pos": state._int(v.get("pos"), 0, 0, 10_000), "missed": missed}
    return out


def _t(st: dict) -> dict:
    t = st.get("tables")
    if not isinstance(t, dict) or "clean" not in t or "acr" not in t:
        t = st["tables"] = sanitize(t)
    return t


def _days_since(st: dict, day: str, now: float) -> int:
    import datetime as _dt
    try:
        return max(0, (_dt.date.fromisoformat(engine.day_of(st, now)) - _dt.date.fromisoformat(day)).days)
    except ValueError:
        return 0


def _last(st: dict, key: str, now: float) -> dict | None:
    rec = _t(st)["clean"].get(key)
    return {"days": _days_since(st, rec["day"], now), "tries": rec["tries"]} if rec else None


# ---------------------------------------------------------------------------
# the routes' logic
# ---------------------------------------------------------------------------
_open: dict[str, dict] = {}     # tables and rounds in flight (the answers stay here)


def _keep(entry: dict) -> str:
    oid = uuid.uuid4().hex[:12]
    for old in list(_open)[:-12]:
        _open.pop(old, None)
    _open[oid] = entry
    return oid


def _enrolled(st: dict) -> set[str]:
    return {c for c in st["settings"].get("courses", []) if isinstance(c, str)}


def overview(now: float | None = None) -> dict:
    """What the drills place offers: the tables with their last clean day, the port tables of the courses studied,
    and the acronym lists of the CompTIA courses studied."""
    now = time.time() if now is None else now
    st = state.get()
    mine = _enrolled(st)
    t = _t(st)
    subnet = [{"key": k, "name": NAMES[k], "last": _last(st, k, now)} for k in ("subnet24", "subnet16", "subnet24p", "subnet16p", "powers")]
    ports = []
    for c in port_courses():
        if c not in mine:
            continue
        blocks = port_blocks(c)
        ports.append({"course": c, "title": packs.get(c).get("title", c), "ports": len(port_rows(c)),
                      "blocks": [{"n": i, "from": b[0][1], "to": b[-1][1], "rows": len(b),
                                  "last": {w: _last(st, f"ports:{c}:{w}:{i}", now) for w in ("service", "port")}} for i, b in enumerate(blocks)]})
    acr = []
    for lid, lst in lists().items():
        if lid not in mine:
            continue
        rec = t["acr"].get(lid, {"pos": 0, "missed": []})
        acr.append({"list": lid, "title": lst["title"], "exam": lst["exam"], "code": lst["code"], "count": len(lst["rows"]),
                    "pos": min(rec["pos"], len(lst["rows"])), "missed": len(rec["missed"])})
    return {"ok": True, "subnet": subnet, "ports": ports, "acronyms": acr}


def start_table(key: str, course: str = "", way: str = "service", block: int = 0, seed: int | None = None) -> dict:
    r = random.Random(seed)
    if key in NAMES:
        spec = _powers_table() if key == "powers" else _subnet_table(key, r)
        name, rec = NAMES[key], key
    elif key == "ports":
        if course not in port_courses() or way not in ("service", "port"):
            return {"ok": False, "error": "No port table for that course."}
        spec = _ports_table(course, way, block)
        if spec is None:
            return {"ok": False, "error": "No such block."}
        rows = port_blocks(course)[block]
        name = f"{packs.get(course).get('title', course).split(' (')[0]} ports {rows[0][1]} to {rows[-1][1]}, {'given the service' if way == 'service' else 'given the port'}"
        rec = f"ports:{course}:{way}:{block}"
    else:
        return {"ok": False, "error": "No such table."}
    oid = _keep({"what": "table", "key": rec, "spec": spec, "tries": 0})
    with state.LOCK:
        last = _last(state.get(), rec, time.time())
    return {"ok": True, "table": oid, "name": name, "cols": spec["cols"], "last": last,
            "rows": [[{"blank": True, "kind": c["kind"]} if c["blank"] else {"t": c["show"]} for c in row] for row in spec["rows"]]}


def check_table(oid: str, cells, now: float | None = None) -> dict:
    """Grade every blank: ``cells`` is a list of rows, each a list of strings (a given cell's string is ignored)."""
    now = time.time() if now is None else now
    d = _open.get(oid)
    if not d or d["what"] != "table":
        return {"ok": False, "error": "This table has expired. Start it again."}
    cells = cells if isinstance(cells, list) else []
    d["tries"] += 1
    marks, right, total = [], 0, 0
    for r, row in enumerate(d["spec"]["rows"]):
        got_row = cells[r] if r < len(cells) and isinstance(cells[r], list) else []
        out = []
        for c, cell in enumerate(row):
            if not cell["blank"]:
                out.append(None)
                continue
            given = got_row[c] if c < len(got_row) and isinstance(got_row[c], str) else ""
            ok = grade_cell(cell, given[:60])
            right += ok
            total += 1
            out.append({"ok": ok, "given": given[:60], "expected": cell["show"]})
        marks.append(out)
    clean = right == total
    res = {"ok": True, "marks": marks, "right": right, "total": total, "clean": clean, "tries": d["tries"]}
    if clean:
        with state.LOCK:
            st = state.get()
            t = _t(st)
            t["clean"].pop(d["key"], None)
            t["clean"][d["key"]] = {"day": engine.day_of(st, now), "tries": d["tries"]}
            while len(t["clean"]) > CAP_TABLES:
                t["clean"].pop(next(iter(t["clean"])))
            state.save()
        d["tries"] = 0                    # the next go starts a new count
    return res


def start_acronyms(lid: str, way: str = "a2e", mode: str = "next", seed: int | None = None) -> dict:
    lst = lists().get(lid)
    if not lst or way not in ("a2e", "e2a") or mode not in ("next", "missed"):
        return {"ok": False, "error": "No such list."}
    with state.LOCK:
        rec = _t(state.get())["acr"].get(lid, {"pos": 0, "missed": []})
        pos, missed = rec["pos"], list(rec["missed"])
    n = len(lst["rows"])
    index = {a: i for i, (a, _) in enumerate(lst["rows"])}
    if mode == "missed":
        order = [index[a] for a in missed if a in index][:ROUND]
        if not order:
            return {"ok": False, "error": "Nothing missed last time."}
        random.Random(seed).shuffle(order)
        wrapped = False
    else:
        wrapped = pos >= n
        pos = 0 if wrapped else pos
        order = list(range(pos, min(n, pos + ROUND)))
    oid = _keep({"what": "acr", "list": lid, "way": way, "mode": mode, "order": order, "base": len(order), "done": {}, "pos_after": order[-1] + 1})
    return {"ok": True, "round": oid, "list": lid, "title": lst["title"], "way": way, "mode": mode, "count": n,
            "from": order[0] + 1 if mode == "next" else None, "to": order[-1] + 1 if mode == "next" else None, "wrapped": wrapped,
            "questions": [_ask(lst, i, way) for i in order]}


def _ask(lst: dict, i: int, way: str) -> dict:
    acr, full = lst["taught"][i]
    return {"i": i, "q": acr if way == "a2e" else full}


def answer_acronym(oid: str, n: int, given) -> dict:
    """``n``: the place of the question in the round (the repeats at the end included)."""
    d = _open.get(oid)
    if not d or d["what"] != "acr":
        return {"ok": False, "error": "This round has expired. Start a new one."}
    lst = lists()[d["list"]]
    if not isinstance(n, int) or not 0 <= n < len(d["order"]):
        return {"ok": False, "error": "No such question."}
    i = d["order"][n]
    res = grade_acronym(lst, i, d["way"], given[:200] if isinstance(given, str) else "")
    out = {"ok": True, **res}
    first = n not in d["done"]
    base = d["base"]
    if first:
        d["done"][n] = res["correct"]
        if n < base and not res["correct"]:          # a first-time miss comes back once at the end of the round
            d["order"].append(i)
            out["again"] = {"n": len(d["order"]) - 1, **_ask(lst, i, d["way"])}
    firsts = [d["done"][k] for k in range(base) if k in d["done"]]
    finished = len(d["done"]) == len(d["order"])
    out.update({"right": sum(1 for v in firsts if v), "asked": len(firsts), "total": base, "finished": finished})
    if first and n < base:
        with state.LOCK:
            st = state.get()
            t = _t(st)
            rec = t["acr"].setdefault(d["list"], {"pos": 0, "missed": []})
            acr = lst["rows"][i][0]
            missed = [a for a in rec["missed"] if a != acr]
            if not res["correct"]:
                missed.append(acr)
            rec["missed"] = missed[-CAP_MISSED:]
            if d["mode"] == "next" and len(firsts) == base:
                rec["pos"] = d["pos_after"]          # the whole round answered: the next one starts after it
            while len(t["acr"]) > 20:
                t["acr"].pop(next(iter(t["acr"])))
            state.save()
    return out


# ---------------------------------------------------------------------------
# routes (behind the same token guard as the rest: app.py includes ``api`` with it)
# ---------------------------------------------------------------------------
api = APIRouter()


class TableIn(BaseModel):
    table: str = ""
    course: str = ""
    way: str = "service"
    block: int = 0
    id: str = ""
    cells: list = []


class AcrIn(BaseModel):
    list: str = ""
    way: str = "a2e"
    mode: str = "next"
    id: str = ""
    n: int = 0
    answer: str = ""


@api.get("/api/tables")
def tables_overview():
    with state.LOCK:
        return overview()


@api.post("/api/tables/start")
def tables_start(body: TableIn):
    return start_table(body.table[:16], body.course[:64], body.way[:8], body.block)


@api.post("/api/tables/check")
def tables_check(body: TableIn):
    rows = [[str(c)[:60] if isinstance(c, (str, int)) else "" for c in row[:8]] if isinstance(row, list) else [] for row in body.cells[:40]]
    return check_table(body.id[:16], rows)


@api.post("/api/acronyms/start")
def acronyms_start(body: AcrIn):
    return start_acronyms(body.list[:32], body.way[:4], body.mode[:8])


@api.post("/api/acronyms/answer")
def acronyms_answer(body: AcrIn):
    return answer_acronym(body.id[:16], body.n, body.answer[:200])
