#!/usr/bin/env python3
"""tools/pile_track.py on its own clock: events land on the right pile, and only a pile that truly stands still, where
a record of its work reaches here, wakes its owner, once a spell."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import coverage_plans
import pile_notes
import pile_track as pt

assert _path
T, MIN = 1_800_000_000, 60


def fresh(**piles):
    return {"marks": {}, "moved": {}, "counted_at": T - 86400,
            "piles": {name.replace("__", "/").replace("_", "-"): {"n": n, "work": T, "done": T} for name, n in piles.items()}}


def heard(state, now):
    got = []
    pt.wake(state, now, tell=lambda text, room, quiet: got.append((room, text)) or 0)
    return got


# New lines only, a half-written one left for later, a rewritten file read again.
with tempfile.TemporaryDirectory() as d:
    log, marks = Path(d) / "log", {}
    log.write_text('{"a":1}\n\n{"a":2}\n{"a"')
    assert pt.new_lines(log, marks) == [{"a": 1}, {"a": 2}]
    assert pt.new_lines(log, marks) == []
    log.write_text(log.read_text() + ":3}\n")
    assert pt.new_lines(log, marks) == [{"a": 3}]
    log.write_text('{"a":4}\n')
    assert pt.new_lines(log, marks) == [{"a": 4}]
    assert pt.new_lines(Path(d) / "none", marks) == []
    # A download only names its document: the lookup before it says which of the Sunday's two crosswords it is.
    pt.DOCS, pt.FETCHED = Path(d) / "docs", Path(d) / "fetched"
    pt.DOCS.write_text("".join(json.dumps({"_key": k, "_val": {"at": T, **v}}) + "\n" for k, v in (
        ("INDA/inda-prize/1991-06-09", {"doc": "A1", "kind": "inda-prize"}), ("TGRH/1958-06-28", {"why": "none"}))))
    pt.FETCHED.write_text("".join(json.dumps({"_key": k, "_val": {"at": T, "date": "1991-06-09", "prod": "INDA"}}) + "\n"
                                  for k in ("A1", "B2")))
    assert [(e["paper"], e["action"]) for e in pt.gale_events({}, {})] == [
        ("indysunday", "lookup"), ("telegraph", "lookup"), ("indysunday", "download"), ("beelzebub", "download")]
    # A page laid out from archive.org names its paper by its item.
    pt.EDITIONS = Path(d) / "editions"
    pt.EDITIONS.write_text("".join(json.dumps({"edition": e, "at": T}) + "\n" for e in ("NationScans1950/1950-02-04", "Other1/x")))
    assert pt.edition_events({}) == [{"at": T, "paper": "nation", "key": "1950-02-04", "action": "download"}]
    # A tool's own note lands on the pile it names, and is dropped where no tracker keeps a folder.
    pile_notes.STORE, pile_notes.NOTES = Path(d) / "store", Path(d) / "store" / "notes"
    assert not pile_notes.add("azed", "copy")
    pile_notes.STORE.mkdir()
    assert pile_notes.add("azed", "copy", key=None)
    pt.NOTES = pile_notes.NOTES
    (ev,) = pt.noted_events({})
    assert (ev["paper"], ev["pile"], ev["action"], ev["noted"]) == ("azed", "copy", "read", True), ev
    # The desktop's days: every file is read on from where it was, and its queue says what waits.
    pt.FEED = Path(d) / "feed"
    assert pt.feed_events({}) == []
    pt.FEED.mkdir()
    for day, row in (("26", {"at": T, "kind": "page", "paper": "tls", "number": 7, "action": "filed", "cause": None}),
                     ("27", {"at": T + 9, "kind": "queue", "paper": "ft", "waiting": 3, "starts": T + 7200})):
        (pt.FEED / f"events-2026-12-{day}.jsonl").write_text(json.dumps(row) + "\n")
    marks = {}
    assert [(e["paper"], e["action"], e.get("key"), e.get("until")) for e in pt.feed_events(marks)] == [
        ("tls", "read", 7, None), ("ftcryptic", "queue", None, T + 7200)]
    assert pt.feed_events(marks) == []

# A downloaded page leaves its pile for the unread ones, and the map follows it to the commit that files it.
state, where = fresh(telegraph__download=2, telegraph__unlisted=5, telegraph__read=1), {"telegraph": {"1958-06-28": "unlisted"}}
pt.record(state, where, {"at": T + 5, "paper": "telegraph", "key": "1958-06-28", "action": "download"})
assert [state["piles"][f"telegraph/{k}"]["n"] for k in ("download", "unlisted", "read")] == [2, 4, 2]
pt.record(state, where, {"at": T + 6, "paper": "telegraph", "key": "1958-06-28", "number": 9, "action": "filed", "to": "hints"})
assert state["piles"]["telegraph/read"] == {"n": 1, "work": T + 6, "done": T + 6, "hours": {str(T // 3600): 1}}
assert state["piles"]["telegraph/hints"]["n"] == 1
assert state["piles"]["telegraph/unlisted"]["done"] == T + 5
# A lookup that finds nothing is work, and finishes none; one for a puzzle filed already is no pile's.
pt.record(state, where, {"at": T + 7, "paper": "telegraph", "key": "1958-06-28", "action": "lookup"})
assert state["piles"]["telegraph/unlisted"]["work"] == T + 5
where["telegraph"]["1960-01-01"] = "unlisted"
pt.record(state, where, {"at": T + 8, "paper": "telegraph", "key": "1960-01-01", "action": "lookup"})
assert (state["piles"]["telegraph/unlisted"]["work"], state["piles"]["telegraph/unlisted"]["done"]) == (T + 8, T + 5)

# Idle after an hour, not before; told once a spell, again after three hours, and at once in a new spell.
state = fresh(ftcryptic__own_page=16)
assert not heard(state, T + 59 * MIN)
(room, text), = heard(state, T + 61 * MIN)
assert room == pt.SITE, room
assert "ftcryptic own-page: 16 puzzles" in text, text
assert not heard(state, T + 200 * MIN)
assert heard(state, T + 245 * MIN)
state["piles"]["ftcryptic/own-page"]["work"] = T + 250 * MIN
assert not heard(state, T + 300 * MIN)
assert heard(state, T + 311 * MIN)
# A time to wait for holds it, a passed one does not; an empty pile and a special form never alarm.
state = fresh(ftcryptic__own_page=16, nation__form=3, times__read=0)
pt.record(state, {}, {"at": T, "paper": "ftcryptic", "pile": "own-page", "action": "wait", "until": T + 90 * MIN, "why": "x"})
assert not heard(state, T + 80 * MIN)
assert len(heard(state, T + 91 * MIN)) == 1
# A start time that slips holds a pile only until the first one given; work done sets it free to be given anew.
state = fresh(times__reread=8)
for at, until in ((0, 120), (50, 600), (100, 700), (121, 900)):
    pt.record(state, {}, {"at": T + at * MIN, "paper": "times", "action": "queue", "until": T + until * MIN, "feed": True})
assert pt.statuses(state, T + 119 * MIN) == {"times/reread": "wait"}
assert pt.statuses(state, T + 122 * MIN) == {"times/reread": "idle"}
pt.record(state, {}, {"at": T + 122 * MIN, "paper": "times", "key": 3, "action": "read", "feed": True})
pt.record(state, {}, {"at": T + 123 * MIN, "paper": "times", "action": "queue", "until": T + 900 * MIN, "feed": True})
assert pt.statuses(state, T + 300 * MIN) == {"times/reread": "wait"}
# An owner's own wait is not moved by the queue's lines.
pt.record(state, {}, {"at": T + 124 * MIN, "paper": "times", "pile": "reread", "action": "wait", "until": T + 500 * MIN, "why": "x"})
pt.record(state, {}, {"at": T + 125 * MIN, "paper": "times", "action": "queue", "until": T + 130 * MIN, "feed": True})
assert state["piles"]["times/reread"]["until"] == T + 500 * MIN
# An estimated start holds the alarm, and is never the page's forecast.
state["piles"]["times/reread"]["estimated"] = True
assert pt.public(state, T + 300 * MIN)["piles"]["times"]["reread"]["is"] == "turn"
assert "until" not in pt.public(state, T + 300 * MIN)["piles"]["times"]["reread"]
# The fetcher takes one paper at a time: the others wait their turn, for three hours.
state = fresh(telegraph__unlisted=5, indysunday__download=9)
state["piles"]["indysunday/download"]["work"] = T + 100 * MIN
assert pt.statuses(state, T + 120 * MIN) == {"telegraph/unlisted": "turn", "indysunday/download": "working"}
assert not heard(state, T + 120 * MIN)
state["piles"]["indysunday/download"]["work"] = T + 181 * MIN
assert "telegraph unlisted" in heard(state, T + 182 * MIN)[0][1]
# With no nightly map a fetch may be any of its paper's fetched piles': none is idle, and the page is told of the likeliest.
state = fresh(telegraph__unlisted=5, telegraph__download=2)
pt.record(state, {}, {"at": T + 9, "paper": "telegraph", "key": "1958-06-28", "action": "download"})
assert [pt.last_touch(state["piles"][f"telegraph/{k}"]) for k in ("unlisted", "download")] == [T + 9] * 2
assert [state["piles"][f"telegraph/{k}"]["work"] for k in ("unlisted", "download")] == [T + 9, T]
assert [state["piles"][f"telegraph/{k}"]["n"] for k in ("unlisted", "download")] == [4, 2]
# A long list names its smaller piles without a line each.
many = heard({**fresh(), "piles": {f"{s}/unlisted": {"n": i + 1} for i, s in enumerate(sorted(pt.FETCH_PAPERS))}
              | {f"{s}/hints": {"n": 1} for s in ("azed", "book", "nation", "cryptic", "genius", "cyclops")}}, T)[0][1]
assert many.count("\n- ") == pt.LISTED and "And " in many and "smaller: " in many, many
# No record reaches here: said to be so, and alarms only after a day with nothing finished.
state = fresh(azed__copy=219)
assert pt.statuses(state, T + 120 * MIN) == {"azed/copy": "dark"}
assert not heard(state, T + 120 * MIN)
assert "no record" in heard(state, T + 25 * 60 * MIN)[0][1]
# The reader's piles never alarm while its feed never wrote or is down; a feed that stopped is told once.
state = fresh(telegraph__reread=8)
assert pt.statuses(state, T + 48 * 60 * MIN) == {"telegraph/reread": "dark"}
assert not heard(state, T + 48 * 60 * MIN)
pt.record(state, {}, {"at": T, "paper": "telegraph", "action": "queue", "until": None, "feed": True})
assert [r for r, _ in heard(state, T + 61 * MIN)] == [pt.SITE]
assert not heard(state, T + 90 * MIN)
# Back up, it says nothing of what was read while it was down: only an hour of it silent on a pile is idle.
for at in (85, 140, 146):
    pt.record(state, {}, {"at": T + at * MIN, "paper": "telegraph", "action": "queue", "until": None, "feed": True})
assert pt.statuses(state, T + 90 * MIN) == {"telegraph/reread": "dark"}
assert pt.statuses(state, T + 146 * MIN) == {"telegraph/reread": "idle"}
assert [r for r, _ in heard(state, T + 146 * MIN)] == [coverage_plans.SCANS]

# What the page gets holds times and sizes only.
state = fresh(ftcryptic__own_page=16)
state["piles"]["ftcryptic/own-page"].update(until=T + 9000, why="a private reason")
assert pt.public(state, T + 4000) == {"at": T + 4000, "piles": {"ftcryptic": {"own-page": {
    "is": "wait", "work": T, "done": T, "until": T + 9000}}}}

# A wait nobody has checked for three hours is asked about, whatever its end: one wake a room, the largest first.
state = fresh(azed__copy=57, book__book=900, nation__form=3, telegraph__reread=8)
for paper, pile in (("azed", "copy"), ("book", "book"), ("nation", "form")):
    pt.record(state, {}, {"at": T, "paper": paper, "pile": pile, "action": "wait", "until": T + 9000 * MIN, "why": f"{paper} why"})
pt.record(state, {}, {"at": T, "paper": "telegraph", "action": "queue", "until": T + 9000 * MIN, "feed": True})
for pile in state["piles"].values():
    pile["work"] = pile["done"] = T - 9000 * MIN
# The silent feed was told of already, so only the unchecked waits are heard.
state["feed_told"] = pt.last_word(state)
assert not heard(state, T + 179 * MIN)
got = dict(heard(state, T + 180 * MIN))
assert set(got) == {pt.SITE, pt.SCANS}, got
assert got[pt.SITE].index("book book: 900") < got[pt.SITE].index("azed copy: 57") and "azed why" in got[pt.SITE]
assert "nation" not in got[pt.SITE] and "queue's" in got[pt.SCANS], got
assert not heard(state, T + 359 * MIN)
# A check answers for three hours, moves no end and is no work; an unanswered pile is asked about again.
pt.record(state, {}, {"at": T + 200 * MIN, "paper": "book", "pile": "book", "action": "checked", "found": "the log"})
assert (state["piles"]["book/book"]["until"], state["piles"]["book/book"]["work"]) == (T + 9000 * MIN, T - 9000 * MIN)
text = dict(heard(state, T + 360 * MIN))[pt.SITE]
assert "azed copy" in text and "book book" not in text, text
assert "book book" in dict(heard(state, T + 540 * MIN))[pt.SITE]
# A state from before checks were kept: due at once. A wake that fails is tried again.
del state["piles"]["azed/copy"]["checked"]
state["rechecked"] = {}
pt.wake(state, T + 1, tell=lambda text, room, quiet: 1)
assert state["rechecked"] == {}
assert "last checked never" in dict(heard(state, T + 1))[pt.SITE]
# An ended wait's reason does not pass to the queue's next start.
state = fresh(times__reread=8)
pt.record(state, {}, {"at": T, "paper": "times", "pile": "reread", "action": "wait", "until": T + MIN, "why": "old"})
pt.record(state, {}, {"at": T + 2 * MIN, "paper": "times", "action": "queue", "until": T + 900 * MIN, "feed": True})
assert "why" not in state["piles"]["times/reread"]

# A pile well past the size its wait's reason was given at no longer waits behind it, and its owner is asked at once,
# though the pile is being worked on; a new `wait`, or a check at the new size, answers for what is there now.
state = fresh(ftcryptic__hints=3, nation__hints=40)
state["feed_told"] = pt.last_word(state)
for paper in ("ftcryptic", "nation"):
    pt.record(state, {}, {"at": T, "paper": paper, "pile": "hints", "action": "wait", "until": T + 9000 * MIN, "why": f"{paper} why"})
state["piles"]["ftcryptic/hints"]["n"], state["piles"]["nation/hints"]["n"] = 12, 80   # 9 over; twice, not more
assert set(pt.statuses(state, T + 70 * MIN).values()) == {"wait"} and not heard(state, T + 70 * MIN)
state["piles"]["ftcryptic/hints"]["n"] = 513
assert pt.statuses(state, T + 70 * MIN) == {"ftcryptic/hints": "idle", "nation/hints": "wait"}
assert "until" not in pt.public(state, T + 70 * MIN)["piles"]["ftcryptic"]["hints"]
text = dict(heard(state, T + 10 * MIN))[pt.SITE]
assert "ftcryptic hints: 513" in text and "given for 3," in text and "nation" not in text, text
assert not heard(state, T + 20 * MIN), "asked once in RECHECK"
pt.record(state, {}, {"at": T + 30 * MIN, "paper": "ftcryptic", "pile": "hints", "action": "checked", "found": "all are queued"})
assert pt.statuses(state, T + 70 * MIN)["ftcryptic/hints"] == "wait"
# A reason says itself how many it is of, where its writer counted them.
pt.record(state, {}, {"at": T, "paper": "nation", "pile": "hints", "action": "wait", "until": T + 9000 * MIN, "why": "x", "of": 3})
assert pt.statuses(state, T + 70 * MIN)["nation/hints"] == "idle"
# A hand count puts a size right until the next count: it stays among the moves that count is put under.
pt.record(state, {}, {"at": T + MIN, "paper": "nation", "pile": "hints", "action": "checked", "found": "x", "size": 4})
assert state["piles"]["nation/hints"]["n"] == 4 and state["piles"]["nation/hints"]["sized"] == 4 and state["moves"][-1][1] == "nation/hints"
# One given before the first count has no size to judge by.
state = fresh(azed__hints=0)
pt.record(state, {}, {"at": T, "paper": "azed", "pile": "hints", "action": "wait", "until": T + 9000 * MIN, "why": "x"})
state["piles"]["azed/hints"]["n"] = 57
assert pt.statuses(state, T + 70 * MIN) == {"azed/hints": "wait"}

# A day's row counted again sets the sizes again, though the night's own piles are the same.
progress, held = pt.progress, {n: getattr(pt.progress, n) for n in ("load_counts", "load", "clue_lists")}
row = {"tls": [30, 20, 10, 9, 8, None, None, None]}
progress.load_counts = lambda: {"at": "x", "piles": {}, "series": {}}
progress.load = lambda: {"2026-12-27": row}
progress.clue_lists = lambda: {"tls": 0}
state, at, pt.row_at = {"piles": {}}, pt.row_at, lambda: T - 60
pt.counted(state, T)
assert state["piles"]["tls/hints"]["n"] == 1
# The count had filed 20 and the row, older, 10: those ten are no unexplained puzzles, and the other ten of 30 still are.
assert state["piles"]["tls/unsorted"]["n"] == 10, state
# Mended counting code sets them again too, on the same data.
state["counted"] = state["counted"].rsplit("[", 1)[0] + "[0, 0]"
state["piles"]["tls/unsorted"]["n"] = 99
pt.counted(state, T)
assert state["piles"]["tls/unsorted"]["n"] == 10, state
state["piles"]["tls/hints"]["n"] = 7
pt.counted(state, T)
assert state["piles"]["tls/hints"]["n"] == 7, "the same count is taken once"
row["tls"][4] = 9
pt.counted(state, T)
assert state["piles"]["tls/hints"]["n"] == 0
# What moved since that row was counted stands on top of it; what moved before is in it.
state = {"piles": {}}
row["tls"][4] = 8   # one of nine waits for hints
pt.counted(state, T)
for minute in (1, 30, 40, 50):
    pt.record(state, {}, {"at": T + minute * MIN, "paper": "tls", "pile": "answers", "action": "filed", "to": "hints"})
assert state["piles"]["tls/hints"]["n"] == 5
row["tls"][3], row["tls"][4], pt.row_at = 10, 9, lambda: T + 2 * MIN   # counted again: the first is in it
pt.counted(state, T + 60 * MIN)
assert (state["piles"]["tls/hints"]["n"], len(state["moves"])) == (4, 6), state
# A ledger counted after that row does not take what was solved between the two for waiting still.
with tempfile.TemporaryDirectory() as d:
    kept, pt.PILES = pt.PILES, Path(d) / "piles.json"
    pt.PILES.write_text(json.dumps({"at": T + 45 * MIN}))
    state = {"piles": {}, "moves": [[T + 30 * MIN, "tls/hints", 1], [T + 30 * MIN, "tls/read", 1]]}
    pt.counted(state, T + 60 * MIN)
    assert [m[1] for m in state["moves"]] == ["tls/hints"] and state["piles"]["tls/hints"]["n"] == 2, state
    pt.record(state, {}, {"at": T + 40 * MIN, "paper": "tls", "pile": "read", "action": "filed", "to": "hints"})
    assert state["piles"]["tls/hints"]["n"] == 3 and len(state["moves"]) == 2, state
    pt.PILES = kept
pt.row_at = at
for name, was in held.items():
    setattr(progress, name, was)

# Code looks again within the half hour for a pile it did not look at, or whose size moved since; not for the same again.
looks, kept = [], (pt.pile_reasons.of_hints, pt.pile_reasons.pause)
pt.pile_reasons.of_hints = lambda state, now, paused=None: looks.append(paused) or ({"tls/answers": {"tls-1": None}}, now)
pt.pile_reasons.pause = lambda state, now: (T, T + 9000 * MIN)
state = fresh(tls__answers=1)
for minute, size, want in ((70, 1, 1), (75, 1, 1), (80, 6, 2), (85, 6, 2), (101, 6, 3)):
    state["piles"]["tls/answers"]["n"] = size
    pt.account(state, T + minute * MIN)
    assert len(looks) == want, (minute, looks)
assert looks[0] and state["piles"]["tls/answers"]["open"] == ["tls-1"]
assert pt.statuses(state, T + 101 * MIN)["tls/answers"] == "idle", "a paused burn hides no puzzle without a reason"
pt.pile_reasons.of_hints, pt.pile_reasons.pause = kept

# A day whose ledger is not saved once its last try is over is told once, and again only if the wake failed.
with tempfile.TemporaryDirectory() as d:
    held, pt.PILES = pt.PILES, Path(d) / "piles.json"
    said, state = [], {}

    def clock(at, day=6):
        return time.mktime((2026, 10, day, *map(int, at.split(":")), 0, 0, 0, -1))

    def ledger(now, rc=0):
        pt.ledger_missing(state, now, tell=lambda text, room, quiet: said.append(room) or rc)
        return len(said)
    assert ledger(clock("14:44")) == 0, "the last try may still be running"
    assert ledger(clock("14:46"), rc=1) == 1 and ledger(clock("14:50")) == 2 and ledger(clock("23:00")) == 2
    assert said == [pt.SITE] * 2
    (Path(d) / "2026-10-07.json").write_text("{}")
    assert ledger(clock("15:00", 7)) == 2, "saved"
    pt.PILES = held
    # A try with the day's ledger saved ends before the launcher, which here would fail.
    (Path(d) / "coverage_try.sh").write_text((Path(pt.__file__).parent / "coverage_try.sh").read_text())
    (Path(d) / "coverage.sh").write_text("#!/bin/bash\necho launched $1; exit 7\n")
    (Path(d) / "coverage.sh").chmod(0o755)

    def attempt():
        return subprocess.run(["bash", str(Path(d) / "coverage_try.sh"), "daily"], capture_output=True, text=True,
                              env={**os.environ, "COVERAGE_STATE": d})
    run = attempt()
    assert (run.returncode, run.stdout) == (7, "launched daily\n"), run
    (Path(d) / f"{time.strftime('%Y-%m-%d')}.json").write_text("{}")
    run = attempt()
    assert run.returncode == 0 and "launched" not in run.stdout, run

# `note` and `wait` say so, and exit 1, where there is no store to record in.
with tempfile.TemporaryDirectory() as d:
    for store, code in ((Path(d) / "missing", 1), (Path(d), 0)):
        for cmd in (["note"], ["wait", "--until", "2026-12-27T09:00", "--why", "a fix"],
                    ["checked", "--found", "the queue"]):
            run = subprocess.run([sys.executable, pt.__file__, cmd[0], "azed", "copy", *cmd[1:]], capture_output=True,
                                 text=True, env={**os.environ, "PILE_TRACK_STATE": str(store)})
            assert run.returncode == code, (cmd, run.stderr)
            assert (str(store) in run.stderr) == bool(code)
    assert [json.loads(x)["action"] for x in (Path(d) / "notes.jsonl").read_text().splitlines()] == ["read", "wait", "checked"]
    for bad in (["azed"], ["azed", "nopile"], ["azed", "copy", "--found", " "]):
        run = subprocess.run([sys.executable, pt.__file__, "checked", "--found", "x", *bad], capture_output=True,
                             env={**os.environ, "PILE_TRACK_STATE": d})
        assert run.returncode == 2, bad
print("ok")
