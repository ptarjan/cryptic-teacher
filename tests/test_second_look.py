#!/usr/bin/env python3
# The blind second look at a cold solve's cryptic and double definitions
# (tools/second_look.py): what it flags, that it never shows our answer, that a
# failed call ships the puzzle untouched, that a light is looked at once, and
# that the reopen route accepts a flagged light (and only that).
#
#     python3 tests/test_second_look.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
from pathlib import Path

import _path  # puts tools/ on sys.path
import fetch_puzzle, provenance, reopen_answers as R, second_look as S
from groups import entry_id

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

_published = S.published
S.published = lambda pid: False   # the fixture is no file of this tree: these tests are of a puzzle not yet published
base = fetch_puzzle.read_puzzle_file(Path("tools/fixtures/times-17379-model-solved.json"))
by = {entry_id(e): e for e in base["entries"]}
DEFS = [{"text": "x", "at": 0, "meaning": "m"}]
for eid, wp in (("12-across", None), ("16-across", {"op": "cryptic"}), ("19-across", {"op": "charade"}),
                ("10-across", None), ("1-across", None), ("22-down", None)):
    by[eid]["annotation"] = {"definitions": DEFS, **({"wordplay": wp} if wp else {})}
by["22-down"]["group"] = ["22-down", "23-across"]
check("the fixture's answers are a model's", provenance.solution_origin_from_file(base) == "model")

ids = [entry_id(e) for e in S.definition_lights(base)]
check("a dd and a cryptic definition are looked at", ids == ["12-across", "16-across"])
check("not a charade, not a reopened light, not a printed one, not a linked answer",
      not {"19-across", "10-across", "1-across", "22-down"} & set(ids))

# What the second solver is shown: the clue, its enumeration and crossing letters.
text = S.prompt_text(base, S.definition_lights(base))
lines = text.split("\n")
check("one line a light: id, clue, enumeration, pattern",
      len(lines) == 2 and all(l.count(" | ") == 2 for l in lines))
free = next(i for i, c in enumerate(S.cells(by["16-across"]))
            if not any(c in S.cells(o) for o in base["entries"] if o is not by["16-across"]))
patt = S.pattern(base, by["16-across"])
check("a cell nothing crosses is ? and never our letter", patt[free] == "?")
check("our answer to an unchecked light is not in the text",
      "JUMP" not in text and "PARENTAL" not in text and "definitions" not in text and "meaning" not in text)
check("the pattern is built from the other lights only",
      S.pattern({**base, "entries": [{**e, "solution": "ZZZZZZZZZZZZZZZZZZZZ"} if e is by["16-across"] else e
                                     for e in base["entries"]]}, by["16-across"]) == patt)
check("the prompt is the measured one", S.SYSTEM_PROMPT.startswith("You are an expert solver of British cryptic")
      and "Letters in the pattern are very probably right." in S.SYSTEM_PROMPT and "PARENTAL" not in S.SYSTEM_PROMPT)

def asker(*replies):
    calls = []
    def ask(t):
        calls.append(t)
        return json.dumps([{"id": n, "answer": a, "sure": s} for n, (a, s) in enumerate(replies)]), 0.01
    ask.calls = calls
    return ask

def flags(*replies, puzzle=base):
    out, rep = S.look(copy.deepcopy(puzzle), asker(*replies))
    return rep["flagged"], out

check("the same word at 71 is not flagged", flags(("PARENTAL", 71), ("JUMP", 99))[0] == [])
check("the same word at 70 or less is flagged", flags(("PARENTAL", 70), ("JUMP", 99))[0] == ["12-across"])
check("a different word is flagged however sure", flags(("PARENTAL", 99), ("LEAP", 99))[0] == ["16-across"])
check("a word with spaces and case is read as letters", flags(("parental", 90), ("J U M P", 90))[0] == [])
out = flags(("PARENTAL", 60), ("JUMP", 90))[1]
check("each light looked at is recorded with its answer, surety and flag",
      provenance.solution_detail(out)["looked"] == {"12-across": {"answer": "PARENTAL", "sure": 60, "flag": True},
                                                    "16-across": {"answer": "JUMP", "sure": 90, "flag": False}}
      and not provenance.check_answer_detail(out))

# A call that fails, is slow or garbled never holds the puzzle.
def boom(t):
    raise TimeoutError("slow")
shipped, rep = S.look(copy.deepcopy(base), boom)
check("a failed call changes nothing and says why", shipped == base and rep["checked"] == 0 and "TimeoutError" in rep["failed"])
shipped, rep = S.look(copy.deepcopy(base), lambda t: ("no json at all", None))
check("an unparseable reply records nothing", shipped == base and rep["flagged"] == [] and rep["checked"] == 0)
shipped, rep = S.look(copy.deepcopy(base), lambda t: ('[{"id": 0, "answer": "PARENTAL", "sure": "high"}, {"id": 1, "answer": "JUMP", "sure": 80}]', 0))
check("a reply with no surety is left unlooked, the rest recorded",
      list(provenance.solution_detail(shipped)["looked"]) == ["16-across"] and rep["unanswered"] == 1)
check("a quote left unescaped in a parse still reads",
      [r["answer"] for r in S.parse_replies('[{"id": 0, "answer": "A", "parse": "the "x" bit", "sure": 80}]')] == ["A"])

# Once only: a looked light is not asked again.
ask = asker(("PARENTAL", 60), ("JUMP", 90))
again, _ = S.look(copy.deepcopy(base), ask)
second, rep = S.look(again, ask)
check("a second look finds nothing left to ask", len(ask.calls) == 1 and rep["eligible"] == 0)

# The reopen route accepts a flagged light, and only that.
# The fixture's other lights have no annotation, so --which lists those as unparsed.
def listed(p):
    return [i for i in R.reopenable(p) if i in ("12-across", "16-across")]
flagged_puzzle = flags(("PARENTAL", 60), ("JUMP", 90))[1]
check("--which lists the flagged light, not the unflagged one", listed(flagged_puzzle) == ["12-across"])
back = R.reopen(copy.deepcopy(flagged_puzzle), ["12-across"])
check("it is blanked once and kept in solutions.reopened",
      "solution" not in {entry_id(e): e for e in back["entries"]}["12-across"]
      and back["solutions"]["reopened"]["12-across"] == "PARENTAL"
      and back["solutions"]["looked"]["12-across"]["flag"] is True)
try:
    R.reopen(copy.deepcopy(flagged_puzzle), ["16-across"])
    check("an unflagged light is refused", False)
except SystemExit:
    check("an unflagged light is refused", True)

# Settled once the re-solve is in: the word that stands, and the word that changes.
solved = copy.deepcopy(back)
{entry_id(e): e for e in solved["entries"]}["12-across"]["solution"] = "PARENTAL"
settled, done = S.settle(solved)
check("a stood answer is recorded as unchanged", done == [{"light": "12-across", "was": "PARENTAL", "now": "PARENTAL"}]
      and settled["solutions"]["looked"]["12-across"]["now"] == "PARENTAL" and not provenance.check_answer_detail(settled))
check("settled once", S.settle(settled)[1] == [])
check("a stood light is not doubted or reopened again", listed(settled) == [])

# The re-solve's packet: a flagged light gets neutral words, never the second answer,
# and a light reopened for want of a parse keeps its own.
import solve_packet
def pk(p):
    return solve_packet.packet({"name": "T", **p})
asked = flags(("LEAP", 60), ("JUMP", 90))[1]   # 12-across differs: flagged, and so reopened
sent = R.reopen(copy.deepcopy(asked), ["12-across"])
line = next((l for l in pk(sent).split("\n") if "second solver" in l), "")
check("a flagged light's packet line says a second solver was unsure or differed, and keeping is fine",
      "unsure or differed" in line and "keeping PARENTAL is fine" in line and "Decide afresh" in line)
check("the packet never shows the second solver's answer or surety", "LEAP" not in pk(sent) and "60" not in line)
check("a flagged light is not told no parse was found", "no parse" not in pk(sent) and "derive" not in pk(sent))
noparse = copy.deepcopy(base)
noparse["solutions"] = {**noparse["solutions"], "reopened": {"16-across": "JUMP"}}
{entry_id(e): e for e in noparse["entries"]}["16-across"].pop("solution")
check("a light reopened for no parse keeps the old wording",
      "was sent back: no parse of this clue was found for it. Keep it only if you can derive it" in pk(noparse))
both = copy.deepcopy(sent)
both["solutions"]["reopened"]["16-across"] = "JUMP"
{entry_id(e): e for e in both["entries"]}["16-across"].pop("solution")
check("both kinds in one packet each get their own line",
      pk(both).count("second solver") == 1 and pk(both).count("no parse") == 1)

# --report counts what was looked at, flagged, re-solved and changed (was -> now).
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    for name, looked, reopened in (
            ("a", {"1-across": {"answer": "X", "sure": 90, "flag": False}}, {}),
            ("b", {"1-across": {"answer": "X", "sure": 50, "flag": True, "now": "PARENTAL"},
                   "2-down": {"answer": "Y", "sure": 40, "flag": True, "now": "LEAP"},
                   "3-down": {"answer": "Z", "sure": 40, "flag": True}},
             {"1-across": "PARENTAL", "2-down": "JUMP", "3-down": "OLD"})):
        Path(tmp, f"{name}.json").write_text(json.dumps({"solutions": {"looked": looked, "reopened": reopened}}))
    Path(tmp, "c.json").write_text(json.dumps({"solutions": {"origin": "model"}}))
    rep = S.report(tmp)
check("the report counts lights, flags, re-solves and changed answers",
      {k: rep[k] for k in ("puzzles", "lights", "flagged", "resolved", "changed")}
      == {"puzzles": 2, "lights": 4, "flagged": 3, "resolved": 2, "changed": 1})
check("it names each change, old -> new", rep["changes"] == [{"puzzle": "b", "light": "2-down", "was": "JUMP", "now": "LEAP"}])

# A published puzzle is never blanked by the second look: HEAD holds it solved.
S.published = _published
solved_head = copy.deepcopy(base)
S.committed_puzzle = lambda pid: solved_head
check("a puzzle HEAD holds with every answer is published", S.published("x") is True)
unsolved_head = copy.deepcopy(base)
unsolved_head["entries"][0].pop("solution")
S.committed_puzzle = lambda pid: unsolved_head
check("one HEAD holds with a light blank (solved in this run) is not", S.published("x") is False)
S.committed_puzzle = lambda pid: None
check("one HEAD has no file for was never published", S.published("x") is False)
def broken(pid):
    raise OSError("no git")
S.committed_puzzle = broken
check("a HEAD that cannot be read says published, the safe side", S.published("x") is True)
S.committed_puzzle = lambda pid: solved_head
flagged_pub = flags(("PARENTAL", 60), ("JUMP", 90))[1]
check("a published puzzle's flagged light is not listed to be reopened", listed(flagged_pub) == [])
S.committed_puzzle = lambda pid: unsolved_head
check("an unpublished one's still is", listed(flagged_pub) == ["12-across"])

# The sweep's picker: the whole index is reachable, a seen-empty id is never read twice, and
# a missing index is an error, not an empty list.
import tempfile
import prereset_plan as P
with tempfile.TemporaryDirectory() as tmp:
    os.environ["CT_MAIN_CHECKOUT"] = tmp
    rows = [{"id": f"p-{n}", "date": f"2026-01-{n:02d}", "annotated": True, "hasSolutions": True,
             "solutionsUnofficial": True} for n in range(1, 9)]
    has = {"p-8", "p-7", "p-2"}          # the files with a light left to look at
    reads = []
    def fake_read(path):
        reads.append(path)
        return copy.deepcopy(base) if path in has else {**copy.deepcopy(base), "numeric": True}
    _read, _resolve = fetch_puzzle.read_puzzle_file, fetch_puzzle.resolve_puzzle
    fetch_puzzle.read_puzzle_file, fetch_puzzle.resolve_puzzle = fake_read, lambda pid: pid
    try:
        check("the newest with a light left come first", P.second_look_ids(2, rows=rows) == ["p-8", "p-7"])
        reads.clear()
        got = P.second_look_ids(5, rows=rows, scan=3, skip=["p-8", "p-7"])
        check("ids in hand are skipped, and the scan is bounded", got == [] and reads == ["p-6", "p-5", "p-4"])
        reads.clear()
        got = P.second_look_ids(5, rows=rows, scan=3, skip=["p-8", "p-7"])
        check("the ones seen empty are not read again: the next call goes on to the older rows",
              got == ["p-2"] and reads == ["p-3", "p-2", "p-1"])
        try:
            P.second_look_ids(5, index_path=Path(tmp, "no-index.json"))
            check("no index is an error", False)
        except SystemExit as x:
            check("no index is an error, not an empty list", "no puzzle index" in str(x))
    finally:
        fetch_puzzle.read_puzzle_file, fetch_puzzle.resolve_puzzle = _read, _resolve
        del os.environ["CT_MAIN_CHECKOUT"]

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
