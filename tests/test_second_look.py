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
import puzzle_io
from groups import entry_id
from _check import indented as check, fails

_published, _committed = S.published, S.committed_puzzle
S.published = lambda pid: False   # the fixture is no file of this tree: these tests are of a puzzle not yet published
base = puzzle_io.read_puzzle_file(Path("tools/fixtures/times-17379-model-solved.json"))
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

# Listener 3507's 24 down: SWEAT and NORSE jumbled in one light, each with its own clue.
shared = copy.deepcopy(base)
next(e for e in shared["entries"] if entry_id(e) == "12-across")["alsoClued"] = [{"text": "Another clue"}]
check("a light that holds the answers of two clues is not looked at",
      [entry_id(e) for e in S.definition_lights(shared)] == ["16-across"])

# Listener 531's 36 across: "See 9D.", which prints "the s36As repair". Shown the pointer alone, the second solver said ALL.
for said, want in (("See 9D.", ["16-across"]), ("See 2 (6)", ["16-across"]), ("See 5, perhaps, in church", ["12-across", "16-across"])):
    points = copy.deepcopy(base)
    next(e for e in points["entries"] if entry_id(e) == "12-across")["clue"]["text"] = said
    check(f"a light is looked at unless its clue only points at another: {said}",
          [entry_id(e) for e in S.definition_lights(points)] == want)

# Listener 3342's 20 across: "Team C", whose letters are a row of the league table the preamble describes. Shown the clue
# alone, the second solver said CLIQUE and the right answer, POINTE, was blanked.
themed = copy.deepcopy(base)
next(e for e in themed["entries"] if entry_id(e) == "12-across")["annotation"] = {"definedByPreamble": True}
check("a light the preamble defines is not looked at",
      [entry_id(e) for e in S.definition_lights(themed)] == ["16-across"])

# What the second solver is shown: the clue, its enumeration and crossing letters.
text = S.prompt_text(base, S.definition_lights(base))
lines = text.split("\n")
check("one line a light: id, clue, enumeration, pattern",
      len(lines) == 2 and all(l.count(" | ") == 2 for l in lines))
# Listener 55's 33 across, CETO: "Origin of 30 down." Shown no 30 down, which is MEDUSA, the second solver said CERO.
for said, want in (("Origin of 19 across", "Origin of 19 across [19 across: %s] (" % by["19-across"]["solution"]),
                   ("Origin of 19ac.", "[19 across: %s] (" % by["19-across"]["solution"]),
                   ("Like 16 across", 'Like 16 across [16 across: "%s"] (' % by["16-across"]["clue"]["text"]),
                   ("Like 12 across", "Like 12 across ("), ("Origin of 99 down", "Origin of 99 down ("),
                   ("19 responsible for it", "19 responsible for it [19 across: %s] (" % by["19-across"]["solution"]),
                   ("Wicked product (19, two words)", "Wicked product (19, two words) ("), ("Made in 1900", "Made in 1900 (")):
    names = copy.deepcopy(base)
    next(e for e in names["entries"] if entry_id(e) == "12-across")["clue"]["text"] = said
    shown = S.prompt_text(names, S.definition_lights(names))
    check(f"a clue that names another light is shown with it, and never the answer to one asked about: {said}",
          want in shown.split("\n")[0] and "JUMP" not in shown and "PARENTAL" not in shown)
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
# Listener 974's 26 across, PHOEBEMERYLL: the second solver's PHOEBEMERYL, 93 sure, does not fill the light.
check("our word with a letter dropped or added is not a different word",
      flags(("PARENTL", 93), ("JUMPS", 93))[0] == [])
check("but is flagged at 70 or less", flags(("PARENTL", 70), ("JUMP", 99))[0] == ["12-across"])
check("a word of another length, or one that fits with a letter changed, is a different word",
      flags(("PARENT", 99), ("PUMP", 99))[0] == ["12-across", "16-across"])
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

# A call made ahead (--ask) answers the look about the very text it was made on, and no other.
import tempfile
_files = {"t-1": base, "t-2": again}   # t-2 has no light left
_was = puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle
fetch_puzzle.resolve_puzzle = lambda pid: pid if pid in _files else (_ for _ in ()).throw(SystemExit("no such puzzle"))
puzzle_io.read_puzzle_file = lambda path: copy.deepcopy(_files[path])
with tempfile.TemporaryDirectory() as tmp:
    kept = os.path.join(tmp, "asked")
    os.environ["CT_SECOND_LOOK_SPOOL"] = os.path.join(tmp, "spool")
    ahead, late = asker(("PARENTAL", 60), ("JUMP", 90)), asker(("LEAP", 99), ("LEAP", 99))
    S.ask_ahead(["t-2", "gone"], kept, ahead)
    check("nothing to ask, or no puzzle: no call and no file", not ahead.calls and not os.path.exists(kept))
    S.ask_ahead(["t-1", "t-2"], kept, ahead)
    check("the call made ahead shows what the look's own shows", ahead.calls == [text])
    out, rep = S.look(copy.deepcopy(base), S.asked(kept, late))
    check("its reply is the look's, no second call", not late.calls and rep["flagged"] == ["12-across"]
          and out == flags(("PARENTAL", 60), ("JUMP", 90))[1] and rep["cost"] == 0.01)
    changed = copy.deepcopy(base)
    next(e for e in changed["entries"] if entry_id(e) == "12-across")["clue"]["text"] = "mended since"
    S.look(changed, S.asked(kept, late))
    check("a clue changed since is asked about afresh", len(late.calls) == 1 and "mended since" in late.calls[0])
    S.look(copy.deepcopy(base), S.asked(os.path.join(tmp, "none"), late))
    check("with no such file the look makes its own call", len(late.calls) == 2)
    S.ask_ahead(["t-1"], kept, late)
    check("a reply already there (the cloud's) is not asked for again", len(late.calls) == 2)
    os.unlink(kept)
    S.ask_ahead(["t-1"], kept, boom)
    shipped, rep = S.look(copy.deepcopy(base), S.asked(kept, late))
    check("a call that failed ahead is a failed call: the puzzle ships as it was, not asked twice",
          shipped == base and "TimeoutError" in rep["failed"] and len(late.calls) == 2)
puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle = _was

# Askers that wait at the same time share a call: while the first is out, the rest gather for the next.
import threading
import time
with tempfile.TemporaryDirectory() as tmp:
    os.environ["CT_SECOND_LOOK_SPOOL"] = tmp
    S.ASK_AT_ONCE, asks, out_now, go = 1, [], threading.Event(), threading.Event()
    def slow(t):
        asks.append(t)
        out_now.set()
        go.wait(60)
        return json.dumps([{"id": n, "answer": line.split(" | ")[1].split()[0], "sure": 90}
                           for n, line in enumerate(t.split("\n"))]), 0.03 * (t.count("\n") + 1)
    said = {}
    def one(name, text):
        said[name] = S.together([text], slow, poll=0.01)[0]
    threads = [threading.Thread(target=one, args=("a", "0 | A0 x | ?"))]
    threads[0].start()
    out_now.wait(60)
    with open(os.path.join(tmp, "0-dead-0.want"), "w") as f:   # its asker is gone: nobody holds it
        f.write("0 | DEAD x | ?")
    for name, text in (("b", "0 | B0 x | ?\n1 | B1 x | ?"), ("c", "0 | C0 x | ?"), ("odd", "a clue\nof two lines")):
        threads.append(threading.Thread(target=one, args=(name, text)))
        threads[-1].start()
        while len([n for n in os.listdir(tmp) if n.endswith(".want")]) < len(threads):
            time.sleep(0.01)
    go.set()
    for t in threads:
        t.join(60)
    check("one call for all that waited, numbered on, none for an asker that is gone",
          asks[:2] == ["0 | A0 x | ?", "0 | B0 x | ?\n1 | B1 x | ?\n2 | C0 x | ?"])
    check("each gets its own lights' replies, numbered as it asked, and its share of the cost",
          [[(r["id"], r["answer"]) for r in S.parse_replies(said[n]["reply"])] for n in "abc"]
          == [[(0, "A0")], [(0, "B0"), (1, "B1")], [(0, "C0")]] and [said[n]["cost"] for n in "abc"] == [0.03, 0.06, 0.03])
    check("a text that is not a line a light has a call to itself", said["odd"]["text"] == "a clue\nof two lines")
    check("nothing is left behind", [n for n in os.listdir(tmp) if not n.startswith("slot-")] == [])
    S.ASK_AT_ONCE = 3

# A bag: the lights of several puzzles in ONE call, the lines numbered on across them,
# the replies split back by puzzle.
def other(pid):
    p = copy.deepcopy(base)
    p["id"] = pid
    return p
bag = [copy.deepcopy(base), other("t-2"), other("t-3")]
bag_text = []
def bag_ask(*replies, cost=0.06):
    def ask(t):
        bag_text.append(t)
        return json.dumps([{"id": n, "answer": a, "sure": s} for n, (a, s) in enumerate(replies)]), cost
    return ask
res, failed = S.look_bag(bag, bag_ask(("PARENTAL", 90), ("JUMP", 90), ("PARENTAL", 90), ("LEAP", 90),
                                       ("PARENTAL", 50), ("JUMP", 90)))
check("one call for the whole bag", len(bag_text) == 1 and not failed)
check("its lines number on across the puzzles, 0 to 5",
      [l.split(" | ")[0] for l in bag_text[0].split("\n")] == ["0", "1", "2", "3", "4", "5"])
check("a bag's text is each puzzle's own lines, numbered on",
      bag_text[0] == "\n".join([S.prompt_text(base, S.definition_lights(base)),
                                S.prompt_text(bag[1], S.definition_lights(bag[1]), 2),
                                S.prompt_text(bag[2], S.definition_lights(bag[2]), 4)]))
check("each puzzle gets its own replies and flags",
      [r["flagged"] for _, r in res] == [[], ["16-across"], ["12-across"]]
      and [r["checked"] for _, r in res] == [2, 2, 2])
check("each puzzle's looked is its own", provenance.solution_detail(res[1][0])["looked"]["16-across"]["answer"] == "LEAP"
      and provenance.solution_detail(res[2][0])["looked"]["12-across"]["sure"] == 50)
check("each puzzle carries its share of the call's cost and the bag's size",
      [r["cost"] for _, r in res] == [0.02, 0.02, 0.02] and res[0][1]["bag"] == {"puzzles": 3, "lights": 6})
# Replies missing for a puzzle leave only those lights unlooked.
res, failed = S.look_bag([copy.deepcopy(base), other("t-2")], lambda t: (json.dumps(
    [{"id": 0, "answer": "PARENTAL", "sure": 90}, {"id": 3, "answer": "JUMP", "sure": 90}]), 0.04))
check("a light with no reply is unlooked, the others of the bag recorded",
      [r["checked"] for _, r in res] == [1, 1] and [r.get("unanswered") for _, r in res] == [1, 1]
      and list(provenance.solution_detail(res[0][0])["looked"]) == ["12-across"]
      and list(provenance.solution_detail(res[1][0])["looked"]) == ["16-across"])
res, failed = S.look_bag([copy.deepcopy(base), other("t-2")], lambda t: (json.dumps(
    [{"id": 2, "answer": "PARENTAL", "sure": 90}, {"id": 3, "answer": "JUMP", "sure": 90}]), 0.04))
check("a puzzle with no reply at all is left as it was and the other recorded",
      res[0][0] == base and res[0][1]["checked"] == 0 and res[1][1]["checked"] == 2)
# A failed call leaves every puzzle in the bag unlooked: one failed call.
res, failed = S.look_bag([copy.deepcopy(base), other("t-2")], boom)
check("a failed call leaves every puzzle unlooked, says so for each, and is one failure",
      failed is True and res[0][0] == base and all("TimeoutError" in r["failed"] and r["checked"] == 0 for _, r in res))
check("a bag with no light to look at makes no call",
      S.look_bag([{**copy.deepcopy(base), "numeric": True}], boom) == ([({**copy.deepcopy(base), "numeric": True}, {"id": base["id"], "checked": 0, "flagged": [], "eligible": 0})], False))
check("a call's time grows with its lights: a puzzle's few are TIMEOUT, 41 get more",
      S.call_timeout("a\nb\nc\nd") == S.TIMEOUT and S.call_timeout("\n".join("x" * 41)) > S.TIMEOUT
      and S.call_timeout("\n".join("x" * 41)) == S.TIMEOUT + S.TIMEOUT_EXTRA * 31)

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
check("and is handed on to be reopened", S.may_go_back(flagged_pub, ["12-across"]) == ["12-across"])
_by_fill = R.full_squares.filed_by_fill
R.full_squares.filed_by_fill = lambda before, now: True
check("not on a grid whose whole fill proved its squares: the reopening would refuse it",
      S.may_go_back(flagged_pub, ["12-across"]) == [])
R.full_squares.filed_by_fill = _by_fill
# HEAD alone says so, whether or not the tree has the file: a grid promoted from a clues-only
# record has none once its run is discarded, and the light just flagged was refused (book-9058).
S.committed_puzzle = _committed
import subprocess
with tempfile.TemporaryDirectory() as tmp:
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp, check=True,
                                    capture_output=True)
    held = Path(tmp, "puzzles/book/2005/book-1.json")
    held.parent.mkdir(parents=True)
    held.write_text(json.dumps(solved_head))
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "x")
    held.unlink()
    root, S.ROOT = S.ROOT, Path(tmp)
    check("a puzzle in HEAD whose file the tree lacks is published", S.published("book-1") is True)
    check("one in neither HEAD nor the tree is not", S.published("book-9058") is False)
    promoted = {**copy.deepcopy(flagged_puzzle), "id": "book-9058"}
    check("so its flagged light goes back", "solution" not in {
        entry_id(e): e for e in R.reopen(copy.deepcopy(promoted), ["12-across"], promoted)["entries"]}["12-across"])
    S.ROOT = Path(tmp, "nowhere")
    check("no HEAD to read says published", S.published("book-9058") is True)
    S.ROOT = root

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
    _read, _resolve = puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle
    puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle = fake_read, lambda pid: pid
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
        puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle = _read, _resolve
        del os.environ["CT_MAIN_CHECKOUT"]

# The sweep's bags: puzzles (2 lights each here) filled in newest first until a bag holds
# `size` lights; a puzzle is never split; the last bag may be short; the count bounds them.
with tempfile.TemporaryDirectory() as tmp:
    os.environ["CT_MAIN_CHECKOUT"] = tmp
    rows = [{"id": f"p-{n}", "date": f"2026-01-{n:02d}", "annotated": True, "hasSolutions": True,
             "solutionsUnofficial": True} for n in range(1, 9)]
    has = {"p-8", "p-7", "p-6", "p-4", "p-2"}
    _read, _resolve = puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle
    puzzle_io.read_puzzle_file = lambda path: copy.deepcopy(base) if path in has else {**copy.deepcopy(base), "numeric": True}
    fetch_puzzle.resolve_puzzle = lambda pid: pid
    try:
        check("a bag is filled to its size, the next one started",
              P.second_look_bags(2, size=4, rows=rows) == [["p-8", "p-7"], ["p-6", "p-4"]])
        check("the count bounds the bags", P.second_look_bags(1, size=4, rows=rows) == [["p-8", "p-7"]])
        check("ids in hand are skipped, and a short last bag is kept",
              P.second_look_bags(3, size=4, rows=rows, skip=["p-8"]) == [["p-7", "p-6"], ["p-4", "p-2"]])
        check("a bag may run over, never splits a puzzle", P.second_look_bags(1, size=3, rows=rows) == [["p-8", "p-7"]])
        check("the default size is the measured one", S.BAG_LIGHTS == 41)
    finally:
        puzzle_io.read_puzzle_file, fetch_puzzle.resolve_puzzle = _read, _resolve
        del os.environ["CT_MAIN_CHECKOUT"]

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
