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

FAILS = []


def check(what, want, got):
    if want != got:
        FAILS.append(what)
        print(f"FAIL {what}: wanted {want!r}, got {got!r}")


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

if FAILS:
    sys.exit(f"{len(FAILS)} failed")
print("ok")
