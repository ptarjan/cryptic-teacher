#!/usr/bin/env python3
"""What the worker does next with what a run left, as tables: the first row whose test holds is the verdict.

    printf 'first\\0ok\\0' | python3 tools/worker_verdict.py    # the verdict, its message, and "loud" or nothing
    ... | python3 tools/worker_verdict.py apply                 # by another table than TABLE (TABLES)

The function of tools/puzzle_worker.sh a table is for finds the facts out and acts on the verdict; it decides nothing
itself. _worker_finish has TABLE, what becomes of a finished hint run; worker_apply has APPLY, of a finished solve's
fill and hints; worker_commit has COMMIT, of a `git commit` that failed; the burn's handle_failed_run
(tools/prereset_backfill.sh) has FAILED, of a run that did. Three lines come back: the verdict, what to say of it, and
"loud" when that is also an alert.

A fact can cost a paid call or change the tree, so the shell does not find them all out first. It names in `unseen`
those it has not looked at, and a verdict `ask:FACT` sends it to look at that one and come back. A fact neither given
nor named there is not so. `unknown` is no verdict: the shell then ships nothing.

The facts come on stdin, name NUL value NUL, as the shell came to know them. TABLE's:

    unseen         the facts not looked at yet
    what           the job ("Annotate", "Backfill features for"...)
    withdrawn      why the run took its work back (worker_withdrawn), before or after its fix run
    untouched      the run left the puzzle's file as committed; looked at before any check
    disk_refused   the run's log says the media disk refused it a file
    disk_away      the media disk is away (downloads.py --away)
    turn_limit     the run was a bag stopped by its turn limit
    first          ok | failed: the validation of what the run left, `log` the lines of its log that matter
    deferred       that validation stopped at the media disk, which has an alarm of its own
    fixed, fix_rc  the fix run was made, and its exit status
    second         ok | failed: the validation after the fix run, with `log2`
    wants          the clues that wait for a preamble the puzzle lacks (await_preamble.py --which)
    keep_cutoff    the caller resumes a cut-off fix run (WORKER_KEEP_CUTOFF_FIX)
    api_refused    the API refused the fix run's conversation
    session        the conversation can be resumed
    reopen         the answers to solve again (reopen_answers.py --which)
    reopened       they were put back to be solved
    deploys        the deploy's rules pass a file whose only errors are blank clues
    drops          the clues whose hints were dropped to save the rest, `log3` the validation after that
    undrop         (only ever asked) the file is as it was before the drop
    judge          discard_alert.py's word on `log2`: retry, silent, ledger or alert
    judge_left     (only ever asked) `judge` is now its word on `log3`
    look           the lights the second look doubts
    look_reopened  they were put back to be solved
    unchanged      the finished file is as committed
    blog_kept      how many clues a blog re-check kept ours on
    rows           the puzzle has queue rows to commit

APPLY's, whose verdicts are worker_apply's ways out (it says what each returns):

    withdrawn      why the run took its work back
    unread         its fill was filed and the preamble it withdrew over read (worker_file_unread)
    no_fill        it wrote no fill
    applied        the exit status of the applier's check of the fill (tools/apply_solution.py)
    said           what the checks printed so far
    filed          the preamble the fill left definitions to was read, and both filed (worker_read_filed)
    hints          the exit status of putting the hints back (annotate_check.py; 2: they did not land)
    hints_mended   the conversation is to be resumed to mend those hints (worker_mend_hints)
    mended         so too to mend the fill, or to write it (worker_mendable)

COMMIT's: `exit` and `said`, git's; `try`, which of the shell's five this was; `killed`, how many before it were.

FAILED's: `exit`, that the run failed; `flagged`, the API refused its conversation; `turn_limit`, it was a bag that ran
out of turns.

Imports the standard library only, and little of it: it starts once for a run with nothing wrong.
"""
import re
import sys
from collections import namedtuple


def errors(log):
    return [line for line in log.splitlines() if line.startswith("  ERROR")]


def only_blanks(log):
    """Whether a validation failed for clues left blank alone (check_every_clue_is_annotated's one line), with a hint
    elsewhere to ship. Whether the deploy's rules pass such a file, where a hole is queued, is `deploys`."""
    errs = errors(log)
    return (bool(errs) and all(re.match(r"  ERROR: \d+[AD](,\d+[AD])*: no annotation\.", e) for e in errs)
            and bool(re.search(r"^[^ \n].*: [1-9]\d*/\d+ annotated", log, re.MULTILINE)))


class Facts(dict):
    def __missing__(self, name):
        return ""

    def open(self, name):
        """The shell has not looked at this one yet."""
        return name in self["unseen"].split()

    @property
    def failed(self):
        """Still failing after the fix run."""
        return self["second"] == "failed"

    @property
    def blanks(self):
        """What is left fails for blank clues alone, and no answer waits to be solved again."""
        return bool(self.failed and not self["reopen"]
                    and only_blanks(self["log3"] if self["drops"] else self["log2"]))

    @property
    def partial(self):
        """What is left can ship without the clues that failed."""
        return bool(self["deploys"] and self.blanks)

    @property
    def unnamed(self):
        """Clues were dropped to get there though the second validation named none: it did not say what is wrong, so
        the puzzle is judged on what is left of it instead of shipped."""
        return bool(self.partial and self["drops"] and not errors(self["log2"]))

    @property
    def cut_off(self):
        return bool(self["fix_rc"] not in ("", "0") and self["keep_cutoff"] and not self["api_refused"]
                    and self["session"])

    @property
    def error(self):
        """The first error of the last look."""
        last = self["log3"] if self.unnamed else self["log2"] or self["log"]
        return next(iter(errors(last)), "").strip()[:200]


def never(f):
    return False


#: A verdict, its test, its message, and whether it is an alert too.
Row = namedtuple("Row", "verdict holds says loud", defaults=(never,))


def ask(fact, when, says="", loud=never):
    """The row that sends the shell to find `fact` out, when it matters and is not known."""
    return Row(f"ask:{fact}", lambda f: f.open(fact) and when(f), says, loud)


def alerts(f):
    return f["judge"] == "alert"


DROPPED = "clues still failing ({drops}) dropped — shipping the hints that validated, those clues left due"
#: In order: the first that holds is the answer. Every fact a row reads was asked for in a row above it.
TABLE = [
    Row("withdraw", lambda f: f["withdrawn"],
        "the run withdrew its own work, so nothing it wrote ships: {withdrawn}"),
    Row("put-back", lambda f: f["untouched"] and (f["disk_refused"] or f["disk_away"]),
        "the media disk did not serve the run and {what} changed nothing: deferred, not recorded, it stays due"),

    # The first look failed, and no fix run was made yet. Only a preamble the puzzle lacks: no fix run can mend it.
    Row("await-preamble", lambda f: f["first"] == "failed" and not f["fixed"] and f["wants"],
        "awaits its preamble ({wants})"),
    # Cut off mid-edit: no fix run into that bloated conversation.
    Row("put-back", lambda f: f["first"] == "failed" and not f["fixed"] and f["turn_limit"],
        "was mid-edit when the bag hit its turn limit — file put back, it stays due"),
    # The validator died before it checked a clue: no fix run can mend that, and the puzzle is not at fault.
    Row("put-back", lambda f: f["first"] == "failed" and not f["fixed"] and not errors(f["log"]),
        "the validator failed without naming a clue — file put back, it stays due", lambda f: not f["deferred"]),
    Row("fix", lambda f: f["first"] == "failed" and not f["fixed"],
        "did not validate: the errors go back to the run: {error}"),

    # The second look failed too. A fix run that died before it could answer is no evidence that the clues cannot be
    # fixed (the API's refusal of the conversation is, as resuming it is refused again).
    Row("resume", lambda f: f.failed and f.cut_off,
        "its fix run was cut off (exit {fix_rc}) and the file still fails — keeping the conversation to resume"),
    # An answer the run could not parse may be the wrong word, and a failure record would hold it until its inputs
    # change, which is never: it is solved again, once.
    ask("reopen", lambda f: f.failed),
    ask("reopened", lambda f: f.failed and f["reopen"]),
    Row("reopen", lambda f: f.failed and f["reopen"] and f["reopened"],
        "answers it could not parse go back to be solved again: {reopen}"),
    ask("wants", lambda f: f.failed),
    Row("await-preamble", lambda f: f.failed and f["wants"],
        "awaits its preamble ({wants})"),
    # One clue no run can parse must not discard every other hint with it: what validates ships, less the clues that
    # still fail when they are more than blank. An error that names no clue is the puzzle's, and drops nothing.
    ask("deploys", lambda f: f.blanks),
    ask("drops", lambda f: f.failed and not f.partial and not f["reopen"]),
    ask("undrop", lambda f: f.failed and not f.partial and f["drops"]),
    ask("judge", lambda f: f.failed and (not f.partial or f["drops"])),
    ask("judge_left", lambda f: f.unnamed, DROPPED, alerts),
    Row("retry", lambda f: f.failed and (not f.partial or f.unnamed) and f["judge"] == "retry",
        "discarded once — left unparked for one more try, no alert"),
    Row("park", lambda f: f.failed and (not f.partial or f.unnamed),
        "discarded, it did not validate, and parked on its inputs: {error}", alerts),
    ask("look", lambda f: f.partial and f["drops"], DROPPED, alerts),
    ask("look", lambda f: f.partial,
        "only blank clues failed — shipping the hints that validated, the blanks left pending"),

    # What is left ships, unless the second look sends a light back or there is nothing to commit.
    ask("look_reopened", lambda f: f["look"]),
    Row("reopen", lambda f: f["look"] and f["look_reopened"],
        "the second look doubts these lights, so they are solved again: {look}"),
    ask("unchanged", lambda f: True),
    ask("rows", lambda f: f["unchanged"] and not f["blog_kept"]),
    Row("ship-rows", lambda f: f["unchanged"] and (f["blog_kept"] or f["rows"]),
        "the puzzle's file did not change, its rows of the tables are committed"),
    Row("no-change", lambda f: f["unchanged"],
        "{what} produced no change"),
    Row("ship-partial", lambda f: f.partial and f["drops"],
        "clues still failing ({drops}) dropped, the hints that validated ship: {error}"),
    Row("ship-partial", lambda f: f.partial,
        "only blank clues failed, the hints that validated ship: {error}"),
    Row("ship", lambda f: f["first"] == "ok" or f["second"] == "ok",
        "{what} validated"),
]


MEDIA_AWAY = "75"   # downloads.py: the media disk is away, or refused a file; the fill was not judged


def took(f):
    """The applier took the fill."""
    return f["applied"] == "0"


def left(f):
    """A clues-only fill that leaves definitions blank for a preamble no one has read: without its grants the hints
    cannot be judged (apply_solution.UNREAD_NOTE)."""
    return took(f) and bool(re.search(r"^left to the preamble's reading:", f["said"], re.MULTILINE))


APPLY = [
    # A puzzle held as its clues alone that the run could not hint for want of its preamble's reading: its fill is
    # filed and the preamble read, and the hints wait for the next run. Any other withdrawn run ships neither.
    ask("unread", lambda f: f["withdrawn"]),
    Row("filed", lambda f: f["withdrawn"] and f["unread"], "its fill is filed and its preamble read"),
    Row("withdraw", lambda f: f["withdrawn"], "withdrawn by the run: {withdrawn}"),

    # No verdict on the puzzle: nothing is recorded, and the next launch applies the fill before any model call.
    Row("keep", lambda f: f["applied"] == MEDIA_AWAY,
        "the media disk did not serve the check, so the fill is kept and applied at the next launch"),
    ask("filed", left),
    Row("filed", lambda f: left(f) and f["filed"], "its fill is filed and its preamble read"),
    Row("withdraw-unread", left, "its fill left definitions blank for a preamble that could not be read"),
    # The hints' validation is _worker_finish's to act on. Hints that did not land at all leave the fill without them.
    ask("hints", took),
    Row("land", lambda f: took(f) and f["hints"] not in ("", "2"), "the fill and its hints are in"),
    ask("hints_mended", took),
    Row("resume", lambda f: f["hints_mended"], "its hints did not land: its conversation mends them"),
    # A validator error is a verdict on what the run wrote, so the puzzle is not solved again until its inputs change.
    # Without one (no session to land them as, a stop that is ours to fix) the fill was good, and it is solved again.
    Row("refuse-hints", lambda f: took(f) and errors(f["said"]), "its hints were refused"),
    Row("lose-hints", took, "its hints did not land"),

    ask("mended", lambda f: f["no_fill"] or f["applied"]),
    Row("resume", lambda f: f["mended"], "its conversation mends its fill"),
    # No fill at all means the CLI stopped, and its last words say whether that was transient.
    Row("no-fill", lambda f: f["no_fill"], "it wrote no fill"),
    # The run read an older file: no verdict on the puzzle.
    Row("answered", lambda f: f["applied"] and "already has published solutions" in f["said"], "answered meanwhile"),
    # Such answers are mended, not solved again, if the puzzle comes due (failed_inputs.GRID_REFUSED).
    Row("refuse-grid", lambda f: f["applied"] and re.search("no single grid holds these answers|"
                                                            "the answers fit no single grid", f["said"]),
        "no grid holds its answers"),
    Row("refuse", lambda f: f["applied"], "the applier refused its fill"),
]

COMMIT = [
    # A git killed by a signal (SIGBUS leaves finished puzzles staged and says nothing) most likely had a pack or the
    # index replaced under its mmap by a gc elsewhere; the same commit a few minutes later landed. Three tries in all.
    Row("again", lambda f: int(f["exit"]) > 128 and int(f["killed"]) < 2, "killed: tried again"),
    Row("refuse", lambda f: int(f["exit"]) > 128, "killed three times"),
    # A status or a sync elsewhere in the tree holds index.lock for a moment.
    Row("wait", lambda f: "index.lock" in f["said"] and int(f["try"]) < 5, "index.lock is held"),
    Row("refuse", lambda f: f["exit"], "git refused it"),
]

FAILED = [
    # The API refusing the conversation itself is no lockout, and no failure of the wave.
    Row("forget", lambda f: f["flagged"], "the API refused its conversation"),
    # Nor is a bag out of turns: what it finished ships, the rest goes back in the queue for a fresh bag, never resumed
    # into this conversation.
    Row("land", lambda f: f["turn_limit"], "the bag ran out of turns"),
    Row("resume", lambda f: f["exit"], "cut off: its conversation is kept to resume"),
]

TABLES = {"finish": TABLE, "apply": APPLY, "commit": COMMIT, "failed": FAILED}


def find(facts, table=TABLE):
    """The first row that holds, or None."""
    return next((row for row in table if row.holds(facts)), None)


def decide(facts, table=TABLE):
    """(verdict, message) for `facts`, a dict of strings."""
    f = Facts(facts)
    row = find(f, table)
    if row is None:
        return "unknown", "no row of the table fits these facts"
    said = row.says.format_map(Facts(f, error=f.error))
    return row.verdict, " ".join(said.split())


def loud(facts, table=TABLE):
    """Whether that verdict is an alert too."""
    f = Facts(facts)
    row = find(f, table)
    return bool(row and row.loud(f))


def read(data):
    parts = data.decode("utf-8", "replace").split("\0")
    return dict(zip(parts[::2], parts[1::2]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # whatever the locale: a message quotes the log
    given, chosen = read(sys.stdin.buffer.read()), TABLES[sys.argv[1] if sys.argv[1:] else "finish"]
    print(*decide(given, chosen), "loud" if loud(given, chosen) else "", sep="\n")
