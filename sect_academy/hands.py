"""Hands-on questions for the certificate courses: the ``table``, ``lines``, ``match`` and ``cli`` item types.

They stand for the exams' performance-based questions (CompTIA) and simulations (Cisco). The learner calls them
"hands-on" questions. Each is one card, scheduled like an ``mcq``, asked in the form it is written (its mode is its
type), graded here and all-or-nothing: right only when every part is right. A result says which parts were right
(``parts``) so the page can mark each one, and what was expected.

    table  {q, cols [2-6 headers], rows [1-10 rows of len(cols) cells], why, exhibit?, domain?}
           a cell is fixed text, or a blank {ans: "443" (or a list of equally right values), from: [2-8 choices]}
    lines  {q, lines [4-30 lines of a log or tool output], answers [indexes], pick (= len(answers)), why, domain?}
    match  {q, pairs [3-8 [left, right]], decoys? [0-4 more right-hand targets], why, exhibit?, domain?}
    cli    {q, prompt ("R1(config)#"), steps [each a list of accepted forms of one command], any_order? [[i, j], ...],
            shell? (ios | linux | windows), why, exhibit?, domain?}   — read and graded by cli.py

``domain`` (optional) is the exam domain the question counts toward in a mock exam; without it, the unit's.
``exhibit`` (optional) is a few lines of text shown above the question in a monospace block (a routing table,
a show command's output).

What the page sends back is a list of strings: a value per blank in reading order (table), the indexes of the
lines chosen (lines), a target per left-hand item (match), or the lines typed (cli).
"""
from __future__ import annotations

import random
import re

from . import cli

TYPES = ("table", "lines", "match", "cli")
_COMMON = {"id", "type", "q", "why", "domain"}
_KEYS = {"table": _COMMON | {"cols", "rows", "exhibit"}, "lines": _COMMON | {"lines", "answers", "pick"},
         "match": _COMMON | {"pairs", "decoys", "exhibit"},
         "cli": _COMMON | {"prompt", "steps", "any_order", "shell", "exhibit"}}
_NUMBERS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _s(v) -> str:
    return v.strip() if isinstance(v, str) else ""


def _text(v) -> str | None:
    """A cell or choice as text: a string or a number (YAML reads 443 as a number); never a yes/no that YAML
    has turned into true/false, never empty."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return str(v)
    return v.strip() if isinstance(v, str) and v.strip() else None


def _strings(v, lo: int, hi: int, longest: int = 240) -> list[str] | None:
    if not isinstance(v, list) or not lo <= len(v) <= hi:
        return None
    out = [_text(x) for x in v]
    return out if all(x is not None and len(x) <= longest for x in out) else None


# ---------------------------------------------------------------------------
# validation (called by packs._validate_units)
# ---------------------------------------------------------------------------
def validate(it: dict, iid: str, err, domains: set[str]) -> None:
    t = it["type"]
    extra = set(it) - _KEYS[t]
    if extra:
        err(f"item {iid}: a {t} item has no {sorted(extra)} (it has {', '.join(sorted(_KEYS[t] - {'id', 'type'}))})")
    if not _s(it.get("q")) or not _s(it.get("why")):
        err(f"item {iid}: needs q (the task) and why (the explanation)")
    if "domain" in it and str(it.get("domain")) not in domains:
        err(f"item {iid}: domain {it.get('domain')!r} not in exam.domains")
    ex = it.get("exhibit")
    if "exhibit" in it and not (isinstance(ex, list) and 1 <= len(ex) <= 30 and all(isinstance(x, str) and len(x) <= 200 for x in ex)
                                and any(x.strip() for x in ex)):
        err(f"item {iid}: exhibit is a list of 1-30 lines of text (each at most 200 characters; quote each)")
    {"table": _check_table, "lines": _check_lines, "match": _check_match, "cli": _check_cli}[t](it, iid, err)


def _check_table(it: dict, iid: str, err) -> None:
    cols = _strings(it.get("cols"), 2, 6, 60)
    if cols is None:
        err(f"item {iid}: cols must be 2-6 column headers")
        return
    if len({c.lower() for c in cols}) != len(cols):
        err(f"item {iid}: two columns have the same header")
    rows = it.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10:
        err(f"item {iid}: rows must be 1-10 rows")
        return
    blanks = 0
    for r, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(cols):
            err(f"item {iid}: row {r} must have {len(cols)} cells, one per column")
            continue
        for c, cell in enumerate(row):
            where = f"item {iid}: row {r}, column {cols[c]!r}"
            if isinstance(cell, dict):
                blanks += 1
                if set(cell) - {"ans", "from"}:
                    err(f"{where}: a blank has only ans and from")
                opts = _strings(cell.get("from"), 2, 8, 80)
                if opts is None:
                    err(f"{where}: from must list 2-8 choices (quote yes / no / on / off: YAML reads them as true / false)")
                    continue
                if len({o.lower() for o in opts}) != len(opts):
                    err(f"{where}: two choices are the same")
                ans = cell.get("ans")
                ans = _strings(ans, 1, 3, 80) if isinstance(ans, list) else ([_text(ans)] if _text(ans) is not None else None)
                if not ans:
                    err(f"{where}: needs ans (the right choice, or a list of equally right ones)")
                elif any(a not in opts for a in ans):
                    err(f"{where}: ans {ans} must be among its choices {opts}")
                elif len(ans) == len(opts):
                    err(f"{where}: every choice is right")
            elif _text(cell) is None and cell != "":
                err(f"{where}: a fixed cell is text or a number (or a blank {{ans, from}})")
    if not blanks:
        err(f"item {iid}: a table needs at least one blank cell {{ans, from}}")
    elif blanks > 20:
        err(f"item {iid}: at most 20 blank cells")


def _check_lines(it: dict, iid: str, err) -> None:
    lines = it.get("lines")
    if not isinstance(lines, list) or not 4 <= len(lines) <= 30 or not all(isinstance(x, str) and x.strip() and len(x) <= 240 for x in lines):
        err(f"item {iid}: lines must be 4-30 lines of text (quote each: a log line holds colons), each at most 240 characters")
        return
    ans = it.get("answers")
    if not isinstance(ans, list) or not 1 <= len(ans) <= 6 or len(set(map(str, ans))) != len(ans) \
            or not all(isinstance(a, int) and not isinstance(a, bool) and 0 <= a < len(lines) for a in ans):
        err(f"item {iid}: answers must be 1-6 different line indexes (0 is the first line)")
        return
    if len(ans) >= len(lines):
        err(f"item {iid}: not every line can be an answer")
    pick = it.get("pick")
    if pick != len(ans) or isinstance(pick, bool):
        err(f"item {iid}: pick must say how many lines to choose: {len(ans)}, one per answer")
    elif pick >= 2 and not re.search(rf"\b({pick}|{_NUMBERS[pick]})\b", str(it.get("q", "")), re.I):
        err(f"item {iid}: the task must say how many lines to choose ({_NUMBERS[pick].upper()})")


def _check_match(it: dict, iid: str, err) -> None:
    pairs = it.get("pairs")
    if not isinstance(pairs, list) or not 3 <= len(pairs) <= 8:
        err(f"item {iid}: pairs must be 3-8 [left, right] pairs")
        return
    lefts, rights = [], []
    for n, p in enumerate(pairs):
        two = _strings(p, 2, 2, 120)
        if two is None:
            err(f"item {iid}: pair {n} must be [left, right], two pieces of text")
            continue
        lefts.append(two[0])
        rights.append(two[1])
    if len({x.lower() for x in lefts}) != len(lefts):
        err(f"item {iid}: a left-hand item is there twice")
    decoys = it.get("decoys", [])
    ds = _strings(decoys, 0, 4, 120)
    if ds is None:
        err(f"item {iid}: decoys must be a list of 0-4 more right-hand targets")
        return
    if len({x.lower() for x in ds}) != len(ds) or {x.lower() for x in ds} & {x.lower() for x in rights}:
        err(f"item {iid}: a decoy repeats another target")
    if len({x.lower() for x in rights}) + len(ds) > 10:
        err(f"item {iid}: at most 10 targets in all")


def _check_cli(it: dict, iid: str, err) -> None:
    shell = it.get("shell", "ios")
    if shell not in cli.SHELLS:
        err(f"item {iid}: shell is one of {cli.SHELLS}")
        return
    if not _s(it.get("prompt")) or len(_s(it.get("prompt"))) > 40:
        err(f"item {iid}: needs prompt (what the terminal shows before a command: R1(config)#, admin@web01:~$)")
        return
    steps = it.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 20:
        err(f"item {iid}: steps must be 1-20 commands")
        return
    for n, st in enumerate(steps):
        forms = [st] if isinstance(st, str) else st
        if _strings(forms, 1, 12, cli.MAX_LINE) is None or not all(isinstance(f, str) for f in forms):
            err(f"item {iid}: step {n} is a command, or a list of 1-12 accepted forms of one command")
            return
    groups = it.get("any_order", [])
    seen: set[int] = set()
    if not isinstance(groups, list):
        err(f"item {iid}: any_order is a list of runs of step indexes, e.g. [[1, 2]]")
        return
    for g in groups:
        if not isinstance(g, list) or len(g) < 2 or not all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(steps) for i in g):
            err(f"item {iid}: any_order {g!r}: a run of two or more step indexes")
            continue
        if sorted(g) != list(range(min(g), min(g) + len(g))):
            err(f"item {iid}: any_order {g!r}: the steps must follow one another (e.g. [1, 2, 3])")
        if seen & set(g):
            err(f"item {iid}: any_order {g!r}: a step is in two runs")
        seen |= set(g)
    for e in cli.problems(it):
        err(f"item {iid}: {e}")


# ---------------------------------------------------------------------------
# the exercise: what the page is given (never an answer)
# ---------------------------------------------------------------------------
def _natural(s: str):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", s) if x]


def _blanks(it: dict) -> list[tuple[int, int, list[str], list[str]]]:
    """Every blank cell in reading order: (row, column, accepted values, choices)."""
    out = []
    for r, row in enumerate(it["rows"]):
        for c, cell in enumerate(row):
            if isinstance(cell, dict):
                ans = cell["ans"] if isinstance(cell["ans"], list) else [cell["ans"]]
                out.append((r, c, [_text(a) for a in ans], [_text(o) for o in cell["from"]]))
    return out


def _targets(it: dict) -> list[str]:
    return list(dict.fromkeys([_text(p[1]) for p in it["pairs"]] + [_text(d) for d in it.get("decoys", [])]))


def exercise(ex: dict, it: dict, rng: random.Random) -> None:
    t = it["type"]
    ex.update(prompt=it["q"], hands=True)
    if it.get("exhibit"):
        ex["exhibit"] = [str(x) for x in it["exhibit"]]
    if t == "table":
        k = 0
        rows = []
        for row in it["rows"]:
            out = []
            for cell in row:
                if isinstance(cell, dict):
                    out.append({"b": k, "from": sorted((_text(o) for o in cell["from"]), key=_natural)})
                    k += 1
                else:
                    out.append({"t": _text(cell) or ""})
            rows.append(out)
        ex.update(ask="Choose a value for each empty cell", cols=[str(c) for c in it["cols"]], rows=rows, blanks=k)
    elif t == "lines":
        n = int(it["pick"])
        ex.update(ask=f"Choose the {_NUMBERS.get(n, str(n))} lines" if n > 1 else "Choose the line", log=list(it["lines"]), pick=n)
    elif t == "match":
        targets = _targets(it)
        rng.shuffle(targets)
        ex.update(ask="Match each item to one on the right. A choice may be used once, more than once, or not at all.",
                  left=[_text(p[0]) for p in it["pairs"]], targets=targets)
    else:
        shell = it.get("shell", "ios")
        ex.update(ask="Type the commands, one a line" + (": exit, end and show commands are fine, they are not marked" if shell == "ios" else ""),
                  term={"prompt": it["prompt"], "shell": shell})


# ---------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------
def _given(answer, n: int | None = None) -> list[str]:
    vals = [str(a).strip() if isinstance(a, (str, int)) and not isinstance(a, bool) else "" for a in answer] if isinstance(answer, (list, tuple)) else []
    return vals if n is None else (vals + [""] * n)[:n]


def check(it: dict, answer) -> dict:
    """Grade an answer -> {correct, flag, expected (a short text), expected_list (the key, as the page sends it),
    parts (one per part, each with ok), typed (cli: each line typed, marked)}."""
    t = it["type"]
    out: dict = {"flag": None, "expected": answer_text(it), "expected_list": key(it)}
    if t == "table":
        cells = _blanks(it)
        given = _given(answer, len(cells))
        parts = [{"n": k, "row": r, "col": c, "given": g, "expected": ok_vals, "ok": g in ok_vals}
                 for k, ((r, c, ok_vals, _), g) in enumerate(zip(cells, given))]
    elif t == "lines":
        want = {int(a) for a in it["answers"]}
        picked = {int(g) for g in _given(answer) if g.isdigit() and int(g) < len(it["lines"])}
        parts = [{"n": i, "picked": i in picked, "want": i in want, "ok": (i in picked) == (i in want)}
                 for i in sorted(want | picked)]
    elif t == "match":
        given = _given(answer, len(it["pairs"]))
        parts = [{"n": i, "left": _text(p[0]), "given": g, "expected": _text(p[1]), "ok": g == _text(p[1])}
                 for i, (p, g) in enumerate(zip(it["pairs"], given))]
    else:
        res = cli.grade(it, _given(answer)[:cli.MAX_LINES])
        out.update(correct=res["correct"], parts=res["steps"], typed=res["typed"])
        return out
    out.update(correct=all(p["ok"] for p in parts), parts=parts)
    return out


def key(it: dict) -> list[str]:
    """The right answer, in the shape the page sends it."""
    t = it["type"]
    if t == "table":
        return [ok_vals[0] for _, _, ok_vals, _ in _blanks(it)]
    if t == "lines":
        return [str(a) for a in sorted(it["answers"])]
    if t == "match":
        return [_text(p[1]) for p in it["pairs"]]
    return [forms[0] for forms in cli.step_forms(it)]


def _row_label(it: dict, r: int) -> str:
    """A row by its first cell ("Sales", "10.20.30.77"; a bare number with its header: "Rule 1")."""
    first = it["rows"][r][0]
    text = _text(first) if not isinstance(first, dict) else None
    if not text:
        return f"Row {r + 1}"
    return f"{it['cols'][0]} {text}" if re.fullmatch(r"\d+", text) else text


def _by_row(it: dict, values: list[str]) -> str:
    """One short line for a table's blanks: "Rule 1: Service TCP 443, Action Allow; …" (the column is left out when
    every blank is in the same one)."""
    cells = _blanks(it)
    one_col = len({c for _, c, _, _ in cells}) == 1
    by_row: dict[int, list[str]] = {}
    for (r, c, _, _), v in zip(cells, values):
        by_row.setdefault(r, []).append(v if one_col else f"{it['cols'][c]} {v}")
    return "; ".join(f"{_row_label(it, r)}: {', '.join(v)}" for r, v in by_row.items())


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def answer_text(it: dict) -> str:
    """The right answer as one short line, for the review lists (Library, Progress, a test's review)."""
    t = it["type"]
    if t == "table":
        return _by_row(it, [" or ".join(ok_vals) for _, _, ok_vals, _ in _blanks(it)])
    if t == "lines":
        return f"Line{'s' if len(it['answers']) > 1 else ''} {_and([str(a + 1) for a in sorted(it['answers'])])}"
    if t == "match":
        return "; ".join(f"{_text(p[0])} → {_text(p[1])}" for p in it["pairs"])
    return "; ".join(forms[0] for forms in cli.step_forms(it))


def given_text(it: dict, given) -> str:
    """What the learner answered, as one short line (the review lists)."""
    t = it["type"]
    if t == "table":
        vals = _given(given, len(_blanks(it)))
        return _by_row(it, [g or "—" for g in vals]) if any(vals) else ""
    if t == "lines":
        picked = sorted({int(g) for g in _given(given) if g.isdigit() and int(g) < len(it["lines"])})
        return f"Line{'s' if len(picked) > 1 else ''} {_and([str(i + 1) for i in picked])}" if picked else ""
    if t == "match":
        vals = _given(given, len(it["pairs"]))
        return "; ".join(f"{_text(p[0])} → {g or '—'}" for p, g in zip(it["pairs"], vals)) if any(vals) else ""
    return "; ".join(x for x in _given(given) if x)
