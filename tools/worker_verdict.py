#!/usr/bin/env python3
"""What happens to a finished hint run, as one table: the first row of TABLE whose test holds is the verdict.

    printf 'first\\0ok\\0' | python3 tools/worker_verdict.py    # the verdict, its message, and "loud" or nothing

tools/puzzle_worker.sh _worker_finish finds the facts out and acts on the verdict; it decides nothing itself. Three
lines come back: the verdict, what to say of it, and "loud" when that is also an alert.

A fact can cost a paid call or change the tree, so the shell does not find them all out first. It names in `unseen`
those it has not looked at, and a verdict `ask:FACT` sends it to look at that one and come back. A fact neither given
nor named there is not so. `unknown` is no verdict: the shell then ships nothing.

The facts come on stdin, name NUL value NUL, as the shell came to know them:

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
    given = read(sys.stdin.buffer.read())
    print(*decide(given), "loud" if loud(given) else "", sep="\n")
