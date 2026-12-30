#!/usr/bin/env python3
# A published puzzle's flagged lights are solved again with its answers left in
# place (tools/resolve_flagged.py): never committed blank; a new answer replaces
# the old one, with its new hint, only where it fits every crossing and the file
# validates; otherwise the old answer and hint stand; either way the light is
# settled and never asked again.
#
#     python3 tests/test_resolve_flagged.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import subprocess
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import provenance, reopen_answers as R, resolve_flagged as F, second_look as S, solve_packet
import puzzle_io
from groups import entry_id
from _check import indented as check, fails

base = puzzle_io.read_puzzle_file(Path("tools/fixtures/times-17379-model-solved.json"))
OLD_HINT = {"definitions": [{"text": "x", "at": 0, "meaning": "old"}]}
NEW_HINT = {"definitions": [{"text": "x", "at": 0, "meaning": "new"}]}
head = copy.deepcopy(base)
by = {entry_id(e): e for e in head["entries"]}
for eid in ("12-across", "16-across"):
    by[eid]["annotation"] = copy.deepcopy(OLD_HINT)
old16 = by["16-across"]["solution"]
head["solutions"] = {**head["solutions"], "looked": {
    "12-across": {"answer": "LEAP", "sure": 60, "flag": True},
    "16-across": {"answer": "JUMPS", "sure": 90, "flag": True}}}
check("the fixture is a published puzzle: every light answered", puzzle_io.puzzle_is_solved(head))
check("both flagged lights are pending", F.pending_lights(head) == ["12-across", "16-across"])
altered = copy.deepcopy(head)
{entry_id(e): e for e in altered["entries"]}["12-across"]["alteration"] = {"from": "LEAP"}
check("a light the theme alters is never re-solved: no file may hold it blank", F.pending_lights(altered) == ["16-across"])

free = next(i for i, c in enumerate(S.cells(by["16-across"]))
            if not any(c in S.cells(o) for o in head["entries"] if o is not by["16-across"]))
new16 = old16[:free] + ("Q" if old16[free] != "Q" else "Z") + old16[free + 1:]
crossed = next(i for i in range(len(old16)) if i != free
               and any(S.cells(by["16-across"])[i] in S.cells(o) for o in head["entries"] if o is not by["16-across"]))
clash16 = old16[:crossed] + ("Q" if old16[crossed] != "Q" else "Z") + old16[crossed + 1:]

def run_with(answers, hints=True):
    """The file a re-solve run leaves: the open lights answered and hinted."""
    r = copy.deepcopy(head)
    for e in r["entries"]:
        if entry_id(e) in answers:
            e["solution"] = answers[entry_id(e)]
            e.pop("annotation", None)
            if hints:
                e["annotation"] = copy.deepcopy(NEW_HINT)
    return r

def validator(path, puzzle):
    """Stands in for validate_annotations.run_errors: refuses a 16-across hint that is not the old one."""
    e = {entry_id(x): x for x in puzzle["entries"]}["16-across"]
    return [] if e.get("annotation") == OLD_HINT else ["16A: the hint does not parse"]

def entry(p, eid):
    return {entry_id(e): e for e in p["entries"]}[eid]

# 1. The re-solve blanks the working file only; what is committed stays solved.
working = R.reopen(copy.deepcopy(head), F.pending_lights(head), force=True)
check("begin blanks the lights in the working file",
      "solution" not in entry(working, "12-across") and "solution" not in entry(working, "16-across")
      and working["solutions"]["reopened"]["12-across"] == entry(head, "12-across")["solution"]
      and working["solutions"]["reopened"]["16-across"] == old16)
check("HEAD's file is untouched, so the puzzle stays published", puzzle_io.puzzle_is_solved(head))
packet = solve_packet.packet({"name": "T", **working})
check("the re-solve's packet shows them open with neutral words, no second answer",
      packet.count("unsure or differed") == 2 and "LEAP" not in packet and "JUMPS" not in packet
      and packet.count("no parse") == 1)   # the fixture's own reopened 10-across, not these

# 2. A new answer that fits and whose hint validates replaces the old one, with its hint.
ok = lambda path, p: []
out, moved = F.merge_plan(head, run_with({"12-across": entry(head, "12-across")["solution"], "16-across": new16}), "p", ok)
check("the new answer replaces the old, with its new hint",
      entry(out, "16-across")["solution"] == new16 and entry(out, "16-across")["annotation"] == NEW_HINT
      and moved["16-across"] == (old16, new16))
check("the light that came back the same is kept with its old hint",
      entry(out, "12-across")["annotation"] == OLD_HINT and moved["12-across"][0] == moved["12-across"][1])
check("still solved and published", puzzle_io.puzzle_is_solved(out))
check("both are settled: now is the answer it ends with, reopened the answer it had",
      out["solutions"]["looked"]["16-across"]["now"] == new16 and out["solutions"]["reopened"]["16-across"] == old16
      and out["solutions"]["looked"]["12-across"]["now"] == entry(head, "12-across")["solution"]
      and not provenance.check_answer_detail(out))
check("nothing is asked again", F.pending_lights(out) == [] and "16-across" not in
      [entry_id(e) for e in S.definition_lights(out)])

# 3. A new answer whose hint fails validation: the old answer and hint stand.
out, moved = F.merge_plan(head, run_with({"12-across": entry(head, "12-across")["solution"], "16-across": new16}), "p", validator)
check("the old answer and its hint are untouched",
      entry(out, "16-across")["solution"] == old16 and entry(out, "16-across")["annotation"] == OLD_HINT)
check("the light is settled as kept", out["solutions"]["looked"]["16-across"]["now"] == old16 and moved["16-across"] == (old16, old16))
check("the rest of the file is HEAD's",
      all(entry(out, entry_id(e)) == e for e in head["entries"] if entry_id(e) != "16-across"))

# 4. A new answer that disagrees with a crossing, or has no hint, or the wrong length, is not taken.
for why, answers, hints in (("a clashing crossing letter", clash16, True), ("no hint", new16, False),
                            ("the wrong length", new16 + "S", True)):
    out, moved = F.merge_plan(head, run_with({"12-across": entry(head, "12-across")["solution"], "16-across": answers}, hints), "p", ok)
    check(f"{why}: the old answer stands and the light is settled",
          entry(out, "16-across")["solution"] == old16 and entry(out, "16-across")["annotation"] == OLD_HINT
          and out["solutions"]["looked"]["16-across"]["now"] == old16)

# 5. A run that came to nothing settles them kept, on HEAD's file.
out, moved = F.settled(head, {"12-across": entry(head, "12-across")["solution"], "16-across": old16},
                       {"12-across": entry(head, "12-across")["solution"], "16-across": old16}), None
check("keep: answers and hints are HEAD's, both settled",
      all(entry(out, e)["annotation"] == OLD_HINT for e in ("12-across", "16-across")) and F.pending_lights(out) == []
      and puzzle_io.puzzle_is_solved(out))

# 6. The log feeds it; a puzzle tried MAX_BEGINS times is not tried again.
S.committed_puzzle = lambda pid, rel=None: head
S.committed_path = lambda pid: None
S.published = lambda pid: True
lines = [json.dumps({"id": "a-1", "held": ["12-across"]}), json.dumps({"id": "a-2", "flagged": ["12-across"]}),
         json.dumps({"id": "a-3", "held": ["12-across"]})]
lines += [json.dumps({"id": "a-3", "resolve": "begin"})] * F.MAX_BEGINS
check("the log's held puzzles are the candidates, newest first, not one tried twice already",
      F.pending_ids(5, lines) == ["a-1"])

# 6b. One found settled is not read again until its committed file is another.
real = {n: getattr(S, n) for n in ("ROOT", "log_path", "committed_path", "committed_puzzle")}
with tempfile.TemporaryDirectory() as d:
    repo = Path(d)

    def git(*args):
        subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)

    def commit(pid, puzzle):
        (repo / f"{pid}.json").write_text(json.dumps(puzzle))
        git("add", "-A")
        git("commit", "-q", "-m", pid)
    git("init", "-q")
    done = F.settled(head, {"12-across": "", "16-across": ""}, {"12-across": entry(head, "12-across")["solution"], "16-across": old16})
    commit("a-1", head)
    commit("a-2", done)
    asked = []
    S.ROOT, S.log_path = repo, lambda: repo / ".second_look.jsonl"
    S.committed_path = lambda pid: asked.append(pid) or f"{pid}.json"
    S.committed_puzzle = lambda pid, rel=None: json.loads((repo / rel).read_text())
    lines = [json.dumps({"id": p, "held": ["12-across"]}) for p in ("a-1", "a-2")]
    got = [(F.pending_ids(5, lines), asked.copy(), asked.clear())[:2] for _ in range(2)]
    check("both are read once, then only the one with a light left", got == [(["a-1"], ["a-2", "a-1"]), (["a-1"], ["a-1"])])
    commit("a-2", head)
    check("a file committed since is judged again", F.pending_ids(5, lines) == ["a-2", "a-1"])
for name, was in real.items():
    setattr(S, name, was)

# 7. A changed light goes to a model-solved reprint partner that holds the old answer (and its hint).
merged, _ = F.merge_plan(head, run_with({"12-across": entry(head, "12-across")["solution"], "16-across": new16}), "p", ok)
twin = copy.deepcopy(base)
twin["id"] = "twin-1"
for e in twin["entries"]:
    if entry_id(e) == "16-across":
        e["annotation"] = copy.deepcopy(OLD_HINT)
got = F.carried_corrections(head, merged, {"twin-1": ("p", twin)}, ok)["twin-1"][1]
check("the partner takes the new answer and its new hint",
      entry(got, "16-across")["solution"] == new16 and entry(got, "16-across")["annotation"] == NEW_HINT)
check("its record says so, so the sweep does not look again",
      got["solutions"]["looked"]["16-across"]["now"] == new16 and got["solutions"]["reopened"]["16-across"] == old16
      and "16-across" not in [entry_id(e) for e in S.definition_lights(got)])
check("every other light of the partner is as it was",
      all(entry(got, entry_id(e)) == e for e in twin["entries"] if entry_id(e) != "16-across"))
check("the unchanged light travels nowhere", entry(got, "12-across") == entry(twin, "12-across"))
other = copy.deepcopy(twin)
entry(other, "16-across")["solution"] = clash16
check("a light holding neither the old nor the new answer is not touched",
      F.carried_corrections(head, merged, {"twin-1": ("p", other)}, ok) == {})
pub = copy.deepcopy(twin)
pub["solutions"] = {"origin": "published"}
check("a published key is never overwritten", F.carried_corrections(head, merged, {"twin-1": ("p", pub)}, ok) == {})
moved_twin = copy.deepcopy(twin)
entry(moved_twin, "16-across")["clue"] = {**entry(moved_twin, "16-across")["clue"], "text": "another clue"}
check("another clue text is skipped", F.carried_corrections(head, merged, {"twin-1": ("p", moved_twin)}, ok) == {})
regrid = copy.deepcopy(twin)
regrid["dimensions"] = {"cols": 99, "rows": 99}
check("another grid is skipped", F.carried_corrections(head, merged, {"twin-1": ("p", regrid)}, ok) == {})
check("a partner that would fail the validator is left as it was",
      F.carried_corrections(head, merged, {"twin-1": ("p", twin)}, lambda path, p: [] if p is twin else ["16A: bad"]) == {})
check("no change, nothing carried", F.carried_corrections(head, head, {"twin-1": ("p", twin)}, ok) == {})

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
