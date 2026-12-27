#!/usr/bin/env python3
# The tables of tools/worker_verdict.py: every verdict from its facts, the order of the rows, and what a fact left out
# means. tests/test_worker_verdict.sh, test_worker_apply.sh, test_worker_commit.sh and
# test_failed_run.sh run the shell that gathers the facts.
#
#     python3 tests/test_worker_verdict.py
import subprocess
import sys
from pathlib import Path

from _check import fails
from _check import plain as check

TOOL = Path(__file__).resolve().parent.parent / "tools" / "worker_verdict.py"
sys.path.insert(0, str(TOOL.parent))
import worker_verdict as V

BAD = "times-1: 3/4 annotated — FAIL\n  ERROR: 5D: block gives II"
BLANK = "times-1: 3/4 annotated — FAIL\n  ERROR: 5D,7A: no annotation. Every clue"
BOTH = BLANK + "\n  ERROR: 9A: block gives II"
NONE = "times-1: 0/4 annotated — FAIL\n  ERROR: 5D: no annotation."
FIRST = {"what": "Annotate", "first": "failed", "log": BAD}
FIXED = {**FIRST, "fixed": "1", "fix_rc": "0"}
SECOND = {**FIXED, "second": "failed", "log2": BAD}
CUT = {**SECOND, "fix_rc": "1", "keep_cutoff": "1", "session": "1"}
OK = {"what": "Annotate", "first": "ok"}
#: What a run whose fix run failed too has not looked at yet.
UNSEEN = "reopen reopened wants deploys drops undrop judge judge_left look look_reopened unchanged rows"


def seen(facts, *names):
    """`facts` with only `names` looked at."""
    return {**facts, "unseen": " ".join(n for n in UNSEEN.split() if n not in names)}


PRE = ("reopen", "reopened", "wants")
SHIPS = {**SECOND, "log2": BLANK, "deploys": "1"}
DROPPED = {**SECOND, "drops": "5-down", "log3": BLANK, "deploys": "1"}

#: the case, its facts, the verdict, words its message has.
CASES = [
    ("a run that took its work back", {**OK, "withdrawn": "9A beat me"}, "withdraw", "9A beat me"),
    ("its fix run did", {**FIXED, "withdrawn": "no"}, "withdraw", "withdrew"),
    ("the disk refused a file and nothing changed", {"untouched": "1", "disk_refused": "1"}, "put-back", "media disk"),
    ("the disk is away and nothing changed", {"untouched": "1", "disk_away": "1"}, "put-back", "media disk"),
    ("the disk is away but the run wrote", {**OK, "disk_away": "1"}, "ship", "validated"),
    ("nothing changed and the disk serves", {**OK, "untouched": "1", "unchanged": "1"}, "no-change", "Annotate produced"),

    ("only a preamble is lacking", {**FIRST, "wants": "1D 4D"}, "await-preamble", "1D 4D"),
    ("so too when the bag hit its limit", {**FIRST, "wants": "1D", "turn_limit": "1"}, "await-preamble", "1D"),
    ("mid-edit at the turn limit", {**FIRST, "turn_limit": "1"}, "put-back", "turn limit"),
    ("the validator died", {**FIRST, "log": "Traceback"}, "put-back", "without naming a clue"),
    ("the validator printed nothing", {**FIRST, "log": ""}, "put-back", "without naming a clue"),
    ("a clue fails", FIRST, "fix", "5D: block gives II"),
    ("the fix run mended it", {**FIXED, "second": "ok"}, "ship", "validated"),

    ("a cut-off fix run", CUT, "resume", "exit 1"),
    ("nobody resumes it", {**CUT, "keep_cutoff": ""}, "park", "5D"),
    ("the API refused it", {**CUT, "api_refused": "1"}, "park", "5D"),
    ("its conversation is gone", {**CUT, "session": ""}, "park", "5D"),
    ("the fix run ended by itself", {**CUT, "fix_rc": "0"}, "park", "5D"),
    ("an answer to solve again", {**SECOND, "reopen": "5-down", "reopened": "1"}, "reopen", "5-down"),
    ("which could not be reopened", {**SECOND, "reopen": "5-down", "judge": "alert"}, "park", "5D"),
    ("and then waits for a preamble", {**SECOND, "reopen": "5-down", "wants": "5D"}, "await-preamble", "5D"),
    ("a preamble lacking after the fix run", {**SECOND, "wants": "1D"}, "await-preamble", "1D"),
    ("the first discard", {**SECOND, "judge": "retry"}, "retry", "one more try"),
    ("the second", {**SECOND, "judge": "alert"}, "park", "5D: block gives II"),
    ("a class seen before", {**SECOND, "judge": "ledger"}, "park", "parked"),
    ("one no rerun can mend", {**SECOND, "judge": "silent"}, "park", "parked"),

    ("only blanks failed", {**SECOND, "log2": BLANK, "deploys": "1"}, "ship-partial", "only blank clues"),
    ("blanks the deploy refuses", {**SECOND, "log2": BLANK, "judge": "alert"}, "park", "no annotation"),
    ("a blank beside another error", {**SECOND, "log2": BOTH, "deploys": "1"}, "park", "no annotation"),
    ("no hint at all", {**SECOND, "log2": NONE, "deploys": "1"}, "park", "no annotation"),
    ("blanks of an answer that would not reopen", {**SECOND, "log2": BLANK, "deploys": "1", "reopen": "5-down"}, "park", ""),
    ("the failing clues dropped", {**SECOND, "drops": "5-down", "log3": BLANK, "deploys": "1", "judge": "retry"},
     "ship-partial", "(5-down) dropped"),
    ("dropped, and it still fails", {**SECOND, "drops": "5-down", "log3": BOTH, "judge": "retry"}, "retry", ""),

    ("the second look sends a light back", {**OK, "look": "12-across", "look_reopened": "1"}, "reopen", "12-across"),
    ("which could not be reopened, so it ships", {**OK, "look": "12-across"}, "ship", ""),
    ("only its rows changed", {**OK, "unchanged": "1", "rows": "1"}, "ship-rows", "rows"),
    ("ours stands against the blog", {**OK, "unchanged": "1", "blog_kept": "2"}, "ship-rows", "rows"),
    ("clues dropped back to the file as committed",
     {**SECOND, "drops": "5-down", "log3": BLANK, "deploys": "1", "unchanged": "1"}, "no-change", ""),
    ("a sound run", OK, "ship", "Annotate validated"),
    ("no facts", {}, "unknown", "no row"),

    # What the shell is sent to find out, in the order it comes to it. A first look needs nothing more.
    ("a fix run needs no other fact", seen(FIRST), "fix", "5D"),
    ("nor does a cut-off one", seen(CUT), "resume", "exit 1"),
    ("may its answers be wrong", seen(SECOND), "ask:reopen", ""),
    ("they may: put them back", seen({**SECOND, "reopen": "5-down"}, "reopen"), "ask:reopened", ""),
    ("they went back", seen({**SECOND, "reopen": "5-down", "reopened": "1"}, "reopen", "reopened"), "reopen", "5-down"),
    ("they did not", seen({**SECOND, "reopen": "5-down"}, "reopen", "reopened"), "ask:wants", ""),
    ("nothing is dropped from a file already put back", seen({**SECOND, "log2": BLANK, "reopen": "5-down"}, *PRE), "ask:judge", ""),
    ("no answer to put back", seen(SECOND, "reopen"), "ask:wants", ""),
    ("only blanks: would the deploy take it", seen({**SECOND, "log2": BLANK}, *PRE), "ask:deploys", ""),
    ("it would", seen(SHIPS, *PRE, "deploys"), "ask:look", "the blanks left pending"),
    ("it would not", seen({**SECOND, "log2": BLANK}, *PRE, "deploys"), "ask:drops", ""),
    ("not only blanks", seen(SECOND, *PRE), "ask:drops", ""),
    ("nothing could be dropped", seen(SECOND, *PRE, "drops"), "ask:judge", ""),
    ("dropped, and blanks are left", seen({**DROPPED, "deploys": ""}, *PRE, "drops"), "ask:deploys", ""),
    ("dropped, and more is left", seen({**DROPPED, "log3": BOTH, "deploys": ""}, *PRE, "drops"), "ask:undrop", ""),
    ("dropped, and the deploy refuses it", seen({**DROPPED, "deploys": ""}, *PRE, "drops", "deploys"), "ask:undrop", ""),
    ("which is then judged as it was", seen({**DROPPED, "deploys": ""}, *PRE, "drops", "deploys", "undrop"), "ask:judge", ""),
    ("dropped, and the rest ships: is it parked", seen(DROPPED, *PRE, "drops", "deploys"), "ask:judge", ""),
    ("the second look at what is left", seen({**DROPPED, "judge": "retry"}, *PRE, "drops", "deploys", "judge"),
     "ask:look", "(5-down) dropped"),
    ("dropped, though the validator had named no clue", seen({**DROPPED, "log2": "Traceback", "judge": "retry"}, *PRE, "drops", "deploys", "judge"),
     "ask:judge_left", "(5-down) dropped"),
    ("what is left is judged, not shipped", {**DROPPED, "log2": "Traceback", "judge": "alert"}, "park", "no annotation"),
    ("and may be tried once more", {**DROPPED, "log2": "Traceback", "judge": "retry"}, "retry", ""),
    ("a light it doubts", {**OK, "look": "12-across", "unseen": "look_reopened unchanged rows"}, "ask:look_reopened", ""),
    ("which is solved again", {**OK, "look": "12-across", "look_reopened": "1", "unseen": "unchanged rows"}, "reopen", ""),
    ("which stays", {**OK, "look": "12-across", "unseen": "unchanged rows"}, "ask:unchanged", ""),
    ("a changed file has no need of its rows", {**OK, "unseen": "rows"}, "ship", ""),
    ("an unchanged one does", {**OK, "unchanged": "1", "unseen": "rows"}, "ask:rows", ""),
    ("but for a blog's re-check", {**OK, "unchanged": "1", "blog_kept": "2", "unseen": "rows"}, "ship-rows", ""),
]
for label, facts, verdict, words in CASES:
    got, said = V.decide(facts)
    check(f"{label}: {verdict} (got {got}: {said})", got == verdict and words in said and "\n" not in said)

rows = {next((i for i, row in enumerate(V.TABLE) if row.holds(V.Facts(facts))), None) for _, facts, _, _ in CASES}
check("every row of the table answers for some case above", rows == {None, *range(len(V.TABLE))})

# A finished solve: its fill, then its hints.
WITHDREW = {"withdrawn": "the preamble"}
TOOK = {"applied": "0", "said": "wrote 2 solutions"}
LEFT = {**TOOK, "said": "wrote 2 solutions\nleft to the preamble's reading: 5-across"}
STOPPED = {**TOOK, "hints": "2", "said": "wrote 2 solutions\nannotate_check: STOPPED"}
REFUSED = {"applied": "1", "said": "REJECTED — 1 problem(s)\n  1-across: crossing disagrees"}
APPLY = [
    ("a withdrawn run: was its preamble unread", {**WITHDREW, "unseen": "unread"}, "ask:unread"),
    ("it was, and its fill is filed", {**WITHDREW, "unread": "1"}, "filed"),
    ("it was not", WITHDREW, "withdraw"),
    ("the media disk is away", {"applied": "75", "said": "deferred: x", "unseen": "mended"}, "keep"),
    ("definitions left to a preamble", {**LEFT, "unseen": "filed hints"}, "ask:filed"),
    ("which was read", {**LEFT, "filed": "1", "unseen": "hints"}, "filed"),
    ("which could not be", {**LEFT, "unseen": "hints"}, "withdraw-unread"),
    ("said of the preamble elsewhere on a line", {**TOOK, "said": "x: left to the preamble's reading: 5", "unseen": "filed hints"}, "ask:hints"),
    ("a fill the applier took", {**TOOK, "unseen": "filed hints hints_mended"}, "ask:hints"),
    ("its hints land", {**TOOK, "hints": "0", "unseen": "hints_mended"}, "land"),
    ("with errors, for the finish to judge", {**TOOK, "hints": "1", "unseen": "hints_mended"}, "land"),
    ("they did not", {**STOPPED, "unseen": "hints_mended"}, "ask:hints_mended"),
    ("the conversation mends them", {**STOPPED, "hints_mended": "1"}, "resume"),
    ("it cannot", STOPPED, "lose-hints"),
    ("the validator refused them", {**STOPPED, "said": "  ERROR: 14A: no annotation."}, "refuse-hints"),
    ("hints no one put back never land", TOOK, "lose-hints"),
    ("a refused fill", {**REFUSED, "unseen": "mended"}, "ask:mended"),
    ("the conversation mends it", {**REFUSED, "mended": "1"}, "resume"),
    ("it cannot either", REFUSED, "refuse"),
    ("an error is no reason of its own here", {**REFUSED, "said": "  ERROR: x"}, "refuse"),
    ("no grid holds the answers", {**REFUSED, "said": "  no single grid holds these answers"}, "refuse-grid"),
    ("nor the printed one", {**REFUSED, "said": "x: the answers fit no single grid"}, "refuse-grid"),
    ("answered meanwhile", {**REFUSED, "said": "x-1 already has published solutions — refusing to overwrite"}, "answered"),
    ("no fill", {"no_fill": "1", "unseen": "mended"}, "ask:mended"),
    ("nor will there be one", {"no_fill": "1"}, "no-fill"),
    ("no facts", {}, "unknown"),
]
# A `git commit` that failed.
KILLED = {"exit": "135", "said": "", "try": "1", "killed": "0"}
LOCKED = {"exit": "128", "said": "fatal: Unable to create '.git/index.lock': File exists.", "try": "1", "killed": "0"}
COMMIT = [
    ("killed by a signal", KILLED, "again"),
    ("twice", {**KILLED, "try": "2", "killed": "1"}, "again"),
    ("three times", {**KILLED, "try": "3", "killed": "2"}, "refuse"),
    ("at a held lock", LOCKED, "wait"),
    ("the fifth time", {**LOCKED, "try": "5"}, "refuse"),
    ("another lock", {**LOCKED, "said": "HEAD.lock: File exists."}, "refuse"),
    ("nothing to commit", {**LOCKED, "exit": "1", "said": ""}, "refuse"),
]
# A run that failed.
FAILED = [
    ("cut off", {"exit": "1"}, "resume"),
    ("the API refused it", {"exit": "1", "flagged": "1"}, "forget"),
    ("whatever its turns", {"exit": "1", "flagged": "1", "turn_limit": "1"}, "forget"),
    ("a bag out of turns", {"exit": "1", "turn_limit": "1"}, "land"),
    ("no facts", {}, "unknown"),
]
for name, table, cases in (("apply", V.APPLY, APPLY), ("commit", V.COMMIT, COMMIT), ("failed", V.FAILED, FAILED)):
    for label, facts, verdict in cases:
        got = V.decide(facts, table)[0]
        check(f"{name}: {label}: {verdict} (got {got})", got == verdict)
    rows = {next((i for i, row in enumerate(table) if row.holds(V.Facts(facts))), None) for _, facts, _ in cases}
    check(f"{name}: every row of the table answers for some case above", rows - {None} == {*range(len(table))})

WARNED = "nation-3405 (K and P): 28/30 annotated — FAIL\n  warn: 29A: no annotation — solved twice\n  ERROR: 22D: no annotation. Every clue"
check("a warning of a blank clue is no error, whatever the puzzle's name holds",
      V.only_blanks(WARNED) and not V.only_blanks("nation-3405: 28/30 annotated"))

# Which verdicts are said out loud.
for label, facts, want in [
    ("a validator that died", {**FIRST, "log": "Traceback"}, True),
    ("but not of the media disk, which has its own alarm", {**FIRST, "log": "", "deferred": "1"}, False),
    ("nor a bag's turn limit", {**FIRST, "turn_limit": "1"}, False),
    ("a puzzle parked for a new class of error", {**SECOND, "judge": "alert"}, True),
    ("but not for one seen before", {**SECOND, "judge": "ledger"}, False),
    ("nor one no rerun can mend", {**SECOND, "judge": "silent"}, False),
    ("nor a first discard", {**SECOND, "judge": "retry"}, False),
    ("clues dropped for the second time", seen({**DROPPED, "judge": "alert"}, *PRE, "drops", "deploys", "judge"), True),
    ("but not for the first", seen({**DROPPED, "judge": "retry"}, *PRE, "drops", "deploys", "judge"), False),
    ("a sound run", OK, False),
    ("no facts", {}, False),
]:
    check(f"loud: {label}: {want}", V.loud(facts) is want)

told = subprocess.run([sys.executable, str(TOOL)], input=b"first\0failed\0log\0" + BAD.encode() + b"\0",
                      capture_output=True, check=False)
check("as the shell calls it: the verdict on one line, its message on the next, the third empty when it is no alert",
      told.returncode == 0 and told.stdout.decode().splitlines()[0] == "fix" and len(told.stdout.splitlines()) == 3
      and not told.stdout.splitlines()[2])
told = [subprocess.run([sys.executable, str(TOOL), *table], input=b"exit\0001\0said\0no\0", capture_output=True, check=False)
        for table in (["commit"], ["comit"])]
check("the table is the one named, and a name there is none for is no verdict",
      told[0].stdout.startswith(b"refuse\n") and told[1].returncode != 0 and not told[1].stdout)
sys.exit(1 if fails else 0)
