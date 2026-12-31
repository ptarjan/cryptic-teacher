#!/usr/bin/env python3
"""tools/gale_read.py: what every Gale page reader does the same way, tested once and through each reader's own unit.

    python3 tests/test_gale_read.py
"""
import contextlib
import datetime
import io
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as jumbo
import gale_mephisto_read as mephisto
import gale_read as g
import gale_tls_read as tls
import vlm_reader
from _check import quiet_want_got as check, fails

D = datetime.date
check("each paper's citation is its own", [(392, D(2002, 3, 9)), None, None],
      [m.cite_of('"Jumbo Crossword 392." Times, 9 Mar. 2002, p. 68') for m in (jumbo, tls)] + [tls.cite_of("")])
check("a TLS citation's typed number under 90 stands", (88, D(1991, 2, 22)),
      tls.cite_of('"TLS Crossword 88." Times Literary Supplement, 22 Feb. 1991, p. 20'))
check("one read off a page does not", None, tls.figure("88"))

# which row stands, and why a page is read again: the same answer whichever reader asks
V = 7
crash = {"file": "a.pdf", "failed": "crashed: X", "attempts": g.CRASH_LIMIT, "crashFix": g.CRASH_FIX, "version": V}
check("a verdict stands, at its version only", [True, False, False],
      [g.standing({"version": V}, V), g.standing({"version": V - 1}, V), g.standing(None, V)])
check("a crash at the limit stands until its CRASH_FIX moves", [True, False, False],
      [g.standing(crash, V), g.standing({**crash, "crashFix": g.CRASH_FIX - 1}, V), g.standing({**crash, "attempts": 1}, V)])
for m in (jumbo, mephisto, tls):
    check(f"{m.SERIES}: a crash a fix re-dues is a fix reread", g.STAMP_REREAD,
          m.due_reason({**crash, "crashFix": g.CRASH_FIX - 1, "version": m.VERSION}))
    check(f"{m.SERIES}: a page with no row was never read", g.NEVER_READ, m.due_reason(None))


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def unit(m, reader, name="GALE_X1.pdf", before=(), times=1):
    """The rows `m`'s ledger holds after `times` units of page `name`, its reader stubbed (a raise of a unit is passed on)."""
    attr = "read_page_numbered" if m is jumbo else "read_page"
    real = getattr(m, attr)
    with tempfile.TemporaryDirectory() as d:
        saved, store = Path(d) / "saved", Path(d) / "store"
        saved.mkdir()
        (saved / name).touch()
        for r in before:
            m.append_row(r, store)
        setattr(m, attr, reader)
        try:
            with quiet():
                got = [m.read_unit(m.PREFIX + name, saved, store) for _ in range(times)]
        finally:
            setattr(m, attr, real)
            rows = [json.loads(x) for x in (store / m.LEDGER).read_text().splitlines()] if (store / m.LEDGER).exists() else []
        return got, rows


def boom(*a, **k):
    raise KeyError("7-down")


for m in (jumbo, mephisto, tls):
    got, rows = unit(m, boom, times=g.CRASH_LIMIT + 1)
    check(f"{m.SERIES}: a page that always raises is tried CRASH_LIMIT times", ["failed"] * g.CRASH_LIMIT + ["current"], got)
    check(f"{m.SERIES}: only the last crash row has the version", [None] * (g.CRASH_LIMIT - 1) + [m.VERSION], [r["version"] for r in rows])

    def refused(*a, **k):
        return {"file": "GALE_X1.pdf", "refused": "no clue lists"}, None
    got, rows = unit(m, refused)
    check(f"{m.SERIES}: a refusal is a row at its version", (["read"], [m.VERSION], [g.UNREADABLE_FIX]),
          (got, [r["version"] for r in rows], [r["unreadableFix"] for r in rows]))

    # a read that lost the VLM it wanted, though it raised nothing, is no verdict (the Mephisto's rule alone before)
    kept, env = vlm_reader._MISSED[0], os.environ.get(vlm_reader.DEFER_ENV)
    vlm_reader._MISSED[0], os.environ[vlm_reader.DEFER_ENV] = True, "1"
    try:
        unit(m, refused)
        down = "recorded"
    except vlm_reader.Down:
        down = "deferred"
    finally:
        vlm_reader._MISSED[0] = kept
        os.environ.pop(vlm_reader.DEFER_ENV) if env is None else os.environ.__setitem__(vlm_reader.DEFER_ENV, env)
    check(f"{m.SERIES}: a read that lost the VLM is deferred", "deferred", down)

# a solution unit that always raises is given up at the limit, whichever paper's


def solved(attempts):
    verdict = {"number": 1, "version": 4}
    with quiet():
        g.take_solution(verdict, {"attempts": attempts, "tried": ["a"]}, ["b"], boom, None, {}, "tools/x.py")
    return verdict.get("version"), verdict["attempts"], verdict["tried"]


check("a crashed solve stays due", (None, 1, ["a", "b"]), solved(0))
check("until the limit", (4, g.CRASH_LIMIT, ["a", "b"]), solved(g.CRASH_LIMIT - 1))

# ------------------------------------------------------------ the write gate asked before a page is called whole (GATE_FIX)
ROWS = {"1-across": 5, "4-across": 6, "1-down": 5, "2-down": 6}
GATE_LAID = {
    "1-across": ("Person running establishment brings repose to outskirts of the old city", "5", None),
    "4-across": ("Cafe's optional extra", "6", None),
    "1-down": ("Loose woman turned up in the basin", "5", None),
    "2-down": ("Whole thing being held together by engineers", "6", None)}


def gate_build(laid):
    return {"id": "timesjumbo-99999", "number": 99999, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n, "position": {"x": 0, "y": 0},
         "clue": {"text": laid[k][0], "enumeration": str(laid[k][1])} if laid[k][0] else {"missing": True}} for k, n in ROWS.items()]}


def fake_gate(puzzle, tool):
    """The gate's own clue checks (interleaved, repeated clues) on the bare puzzle: no grid to draw for a test."""
    import puzzle_integrity
    flags, new = [], {**puzzle, "source": {"retrievedFrom": "newspaper"}}
    puzzle_integrity.check_duplicated_clues(new, flags)
    puzzle_integrity.check_new_interleaved(None, new, flags)
    puzzle_integrity.check_new_punctuation(None, new, flags)
    return puzzle_integrity.blankable_lights(flags), None


def gated(laid, *lays, blank=()):
    real, g.scan_queue.gate_flaws = g.scan_queue.gate_flaws, fake_gate
    try:
        out, left, why = g.gate_checked(laid, dict.fromkeys(blank, "x"), ROWS, gate_build, "tools/gale_jumbo_read.py", lambda: lays)
    finally:
        g.scan_queue.gate_flaws = real
    return {k: v[0] for k, v in out.items() if v[0] != GATE_LAID[k][0]}, left, sorted(why)


clean = GATE_LAID["1-across"]
glued = {**GATE_LAID, "1-across": (clean[0] + " Cafe's optional extra", "5", None)}
print_ = {"1-across": (clean[0] + " (5)", "5", None)}
check("clues the gate passes are left alone", ({}, {}, []), gated(GATE_LAID))
check("a clue run into its neighbour's takes the clue two engines print", ({}, {}, []), gated(glued, ("ch", print_), ("times", print_)))
got = gated(glued, ("ch", print_), ("en5", print_), ("times", glued))
check("one engine's word is not enough: the light is blank for a reread", ({"1-across": ""}, ["1-across"]), (got[0], got[2]))
check("...in its own lines", True, got[1]["1-across"].startswith(jumbo.DISPUTE_WHYS))
short = {"1-across": (clean[0] + " (4)", "4", None)}
check("nor a clue whose count does not fill the light", ["1-across"], gated(glued, ("ch", short), ("times", short))[2])
twice = {**GATE_LAID, "4-across": (clean[0], None, None)}
got = gated(twice)
check("a clue on two lights stays on the one its count fills", ({"4-across": ""}, ["4-across"]), (got[0], got[2]))
check("...and the other's own line is looked for", True, got[1]["4-across"].startswith(jumbo.LOST_WHYS))

BLOCKED = "refusing to write timesjumbo-1: SHAPE 1-down: clue ends on the whole of 2-down's clue"
check("a page the gate refused for its clues is due once, not one it refused for its date or a copy, nor a written one; "
      "one filed with gaps is due once more",
      [True, False, False, False, False, True, False],
      [g.gate_due(r) for r in ({"refusedWrite": BLOCKED}, {"refusedWrite": BLOCKED, "gateFix": g.GATE_FIX},
                               {"refusedWrite": BLOCKED, "wrote": True},
                               {"refusedWrite": "refusing to write mephisto-760: DATE dated 1973-10-28, not after"},
                               {"refusedWrite": "requested tls-691 but the page served the clues of tls-671"},
                               {"wrote": True, "gated": {"1-down": "x"}, "gateFix": g.GATE_FIX},
                               {"wrote": True, "gated": {"1-down": "x"}, "gateFix": g.GATE_FIX, "gapsRead": g.GATE_FIX})])
for m in (jumbo, mephisto, tls):
    row = {"file": "GALE_X1.pdf", "whole": True, "version": m.VERSION, "refusedWrite": BLOCKED}
    check(f"{m.SERIES}: such a page is not done, and is a fix reread", (False, g.STAMP_REREAD), (bool(m.read_done(row)), m.due_reason(row)))

# a page filed without the clues the gate refused: those lights stay blank, it is read once more, and a clue read then goes in
import fetch_puzzle


def gap_reads(m, *readings):
    """(the held clues, whether the page was done, the reads made) after each of `readings` ({light: text}, "" for a clue
    the gate refused) of one page by `m`'s own unit, the filed puzzle a temp file."""
    attr, left, out = "read_page_numbered" if m is jumbo else "read_page", list(readings), []
    real = fetch_puzzle.puzzle_path, g.scan_queue.file_puzzle, g.unreadable_blanked, getattr(m, attr)
    with tempfile.TemporaryDirectory() as d:
        target, saved, store = Path(d) / "p.json", Path(d) / "saved", Path(d) / "store"
        saved.mkdir()
        (saved / "GALE_X1.pdf").touch()

        def read(*a, **k):
            laid = {k: (t, "5" if ROWS[k] == 5 else "6", None) for k, t in left.pop(0).items()}
            blank = sorted(k for k, v in laid.items() if not v[0])
            verdict = {"file": "GALE_X1.pdf", "number": 99999, "lights": 4, "agreed": 4 - len(blank), "whole": not blank, "blank": blank,
                       "why": dict.fromkeys(blank, g.GATE_WHY + "x"), **({"gated": dict.fromkeys(blank, "x")} if blank else {})}
            jumbo.lost_reread(verdict, [], laid, {}, ROWS, None)
            return {**verdict, "vlmColumns": 1, "printedFix": jumbo.PRINTED_FIX, "vlmPickFix": jumbo.VLM_PICK_FIX,
                    "stripFix": jumbo.STRIP_FIX, "resumeFix": jumbo.RESUME_FIX, "originFix": jumbo.ORIGIN_FIX}, gate_build(laid)

        def write(w, tool, path, puzzle, verdict, blank_flawed=False):
            Path(path).write_text(json.dumps(puzzle))
            verdict["wrote"] = True
            return True
        fetch_puzzle.puzzle_path, g.scan_queue.file_puzzle = (lambda *a: target), write
        g.unreadable_blanked = lambda puzzle, gated=(): (puzzle, sorted(gated))
        setattr(m, attr, read)
        try:
            with quiet():
                while left:
                    if m.read_unit("GALE_X1.pdf", saved, store) == "current":
                        break
                    clues = target.exists() and {f"{e['number']}-{e['direction']}": e["clue"].get("text", "") for e in json.loads(target.read_text())["entries"]}
                    out.append((clues, m.read_unit("GALE_X1.pdf", saved, store) == "current" if not left else None))
        finally:
            fetch_puzzle.puzzle_path, g.scan_queue.file_puzzle, g.unreadable_blanked = real[:3]
            setattr(m, attr, real[3])
    return out


whole = {k: v[0] for k, v in GATE_LAID.items()}
gap = {**whole, "4-across": ""}
for m in (jumbo, tls):
    check(f"{m.SERIES}: a light the gate refused is filed blank and filled by the next read", [(gap, None), (whole, True)], gap_reads(m, gap, whole))
    check(f"{m.SERIES}: ...which is the only one more", [(gap, None), (gap, True)], gap_reads(m, gap, gap))
check("mephisto: a page with a light the gate refused files nothing, and waits for the next CUT_FIX", [(False, None)],
      gap_reads(mephisto, gap, whole))
other = gate_build({**GATE_LAID, "1-down": ("Quite another clue altogether, my friend", "5", None)})
check("a reading of another page fills nothing", {}, g.gaps_filled(gate_build({**GATE_LAID, "4-across": ("", None, None)}), other))

# every reread's stamp is set in one place, with a blank light or none
v = {"agreed": 30}
jumbo.lost_reread(v, [], {"1-across": ("A clue", "5", None)}, {}, {"1-across": 5}, None)
row = {**v, "version": 5, "lights": 30, "blank": [], "why": {}, "whole": False}
check("a read with no blank light is not due again for its rereads", [False] * 4,
      [f(row) for f in (jumbo.dispute_due, jumbo.lost_short_due, jumbo.lost_many_due, jumbo.lost_due)])
check("the row without the stamps was", True, jumbo.dispute_due({k: x for k, x in row.items() if k != "disputeFix"}))
with tempfile.TemporaryDirectory() as d:
    old = {"file": "GALE_X1.pdf", "number": 1, "lights": 30, "agreed": 30, "blank": [], "why": {}, "whole": False, "version": 5}
    mephisto.append_row(old, Path(d))
    kept = mephisto.stamped({**row, "file": "GALE_X1.pdf", "number": 1, "blank": ["1-down"]}, Path(d))
    check("the better earlier row kept takes the stamps of the rereads made", ([], False), (kept["blank"], jumbo.dispute_due(kept)))
with tempfile.TemporaryDirectory() as d:
    mephisto.append_row({**old, "refusedWrite": BLOCKED}, Path(d))
    kept = mephisto.stamped({**row, "file": "GALE_X1.pdf", "number": 1, "blank": ["1-down"]}, Path(d))
    check("a row the gate refused is no better row", ["1-down"], kept["blank"])

# a page whose puzzle is filed with every clue is not read again; one short of a clue, of another date, or asked for is
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    import fetch_puzzle
    import puzzle_paths
    real, fetch_puzzle.puzzle_path = fetch_puzzle.puzzle_path, lambda series, n: tmp / f"{series}-{n}.json"
    files, puzzle_paths.puzzle_files = puzzle_paths.puzzle_files, lambda *series: sorted(tmp.glob("mephisto-*.json"))
    try:
        rows = []
        for n, text, day in ((1, "A clue", "1977-05-01"), (2, "", "1977-05-08"), (3, "A clue", "1999-01-01")):
            (tmp / f"mephisto-{n}.json").write_text(json.dumps({"date": day, "entries": [{"clue": {"text": text}}]}))
            rows.append({"file": f"{n}.pdf", "number": str(n), "date": f"1977-05-{7 * n - 6:02d}"})
            (tmp / f"{n}.pdf").write_text("")
        (tmp / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [*rows, {"file": "1.pdf", "failed": "crashed"}]))
        filed = g.filed_whole("mephisto", tmp / "ledger.jsonl")
        check("only the puzzle filed whole on its date ends its page, a later crash row or not", {"1.pdf"}, filed)
        pages = sorted(tmp.glob("*.pdf"))
        (tmp / "mephisto-4.json").write_text(json.dumps({"date": "1977-05-22", "entries": [{"clue": {"text": "A clue"}}],
            "source": {"url": "https://link.gale.com/apps/doc/FP1800718776/STHA?sid=bookmark-STHA"}}))
        check("nor is the page a whole puzzle links, whatever its reads said", {"1.pdf", "GALE_FP1800718776.pdf"},
              g.filed_whole("mephisto", tmp / "ledger.jsonl"))
        check("its page is not planned", {"p:2.pdf", "p:3.pdf"},
              {u["rel"] for u in g.plan_pages("p:", pages, lambda n: False, lambda n: g.STAMP_REREAD, filed)})
        check("one asked for by name still is", 3,
              len(g.plan_pages("p:", pages, lambda n: False, lambda n: jumbo.ASKED_REASON, filed)))
    finally:
        fetch_puzzle.puzzle_path = real
        puzzle_paths.puzzle_files = files

if fails:
    sys.exit(f"{len(fails)} failed")
print("ok")
