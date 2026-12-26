#!/usr/bin/env python3
"""What happens to a finished hint run, as one table: the first row of TABLE whose test holds is the verdict.

    printf 'first\\0ok\\0' | python3 tools/worker_verdict.py    # line 1 the verdict, line 2 its message

A SHADOW. tools/puzzle_worker.sh _worker_finish decides, and logs its verdict beside this one's (worker_shadow) in
.prereset.verdict.log of the main checkout, marked `same` or `DIFFERENT`. A crash or a timeout here is a DIFFERENT
line with python=none. After a day, how many of each, and the ones to read:

    awk '{n[$3]++} END {for (m in n) print m, n[m]}' .prereset.verdict.log
    awk '$3 == "DIFFERENT"' .prereset.verdict.log

The facts come on stdin, name NUL value NUL, as the shell came to know them; one not given is not so:

    what           the job ("Annotate", "Backfill features for"...)
    withdrawn      why the run took its work back (worker_withdrawn), before or after its fix run
    untouched      the run left the puzzle's file as committed; looked at before any check
    disk_refused   the run's log says the media disk refused it a file
    disk_away      the media disk is away (downloads.py --away)
    turn_limit     the run was a bag stopped by its turn limit
    first          ok | failed: the validation of what the run left, `log` the lines of its log that matter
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
    judge          discard_alert.py's word: retry, silent, ledger or alert
    look           the lights the second look doubts
    look_reopened  they were put back to be solved
    unchanged      the finished file is as committed
    blog_kept      how many clues a blog re-check kept ours on
    rows           the puzzle has queue rows to commit

Imports the standard library only, and little of it: it starts once or twice for every finished run.
"""
import re
import sys


def errors(log):
    return [line for line in log.splitlines() if line.startswith("  ERROR")]


def only_blanks(log):
    """puzzle_worker.sh worker_only_blanks, but for its question to the deploy's rules (`deploys`)."""
    errs = errors(log)
    return (bool(errs) and all(re.match(r"  ERROR: \d+[AD](,\d+[AD])*: no annotation\.", e) for e in errs)
            and bool(re.search(r"^[^ \n].*: [1-9]\d*/\d+ annotated", log, re.MULTILINE)))


class Facts(dict):
    def __missing__(self, name):
        return ""

    @property
    def failed(self):
        """Still failing after the fix run."""
        return self["second"] == "failed"

    @property
    def partial(self):
        """What is left validates but for blank clues, and no answer waits to be solved again."""
        return bool(self.failed and not self["reopen"] and self["deploys"]
                    and only_blanks(self["log3"] if self["drops"] else self["log2"]))

    @property
    def cut_off(self):
        return bool(self["fix_rc"] not in ("", "0") and self["keep_cutoff"] and not self["api_refused"]
                    and self["session"])

    @property
    def error(self):
        """The first error of the last look."""
        return next(iter(errors(self["log2"] or self["log"])), "").strip()[:200]


#: verdict, its test, its message. In order: the first that holds is the answer.
TABLE = [
    ("withdraw", lambda f: f["withdrawn"],
     "the run withdrew its own work, so nothing it wrote ships: {withdrawn}"),
    ("put-back", lambda f: f["untouched"] and (f["disk_refused"] or f["disk_away"]),
     "the media disk did not serve the run and it changed nothing: deferred, not recorded, it stays due"),

    # The first look failed, and no fix run was made yet.
    ("await-preamble", lambda f: f["first"] == "failed" and not f["fixed"] and f["wants"],
     "awaits its preamble ({wants})"),
    ("put-back", lambda f: f["first"] == "failed" and not f["fixed"] and f["turn_limit"],
     "was mid-edit when the bag hit its turn limit: file put back, it stays due"),
    ("put-back", lambda f: f["first"] == "failed" and not f["fixed"] and not errors(f["log"]),
     "the validator failed without naming a clue: file put back, it stays due"),
    ("fix", lambda f: f["first"] == "failed" and not f["fixed"],
     "did not validate: the errors go back to the run: {error}"),

    # The second look failed too.
    ("resume", lambda f: f.failed and f.cut_off,
     "its fix run was cut off (exit {fix_rc}) and the file still fails: the conversation is kept to resume"),
    ("reopen", lambda f: f.failed and f["reopen"] and f["reopened"],
     "answers it could not parse go back to be solved again: {reopen}"),
    ("await-preamble", lambda f: f.failed and f["wants"],
     "awaits its preamble ({wants})"),
    ("retry", lambda f: f.failed and not f.partial and f["judge"] == "retry",
     "discarded once: left unparked for one more try, no alert"),
    ("park", lambda f: f.failed and not f.partial,
     "discarded, it did not validate, and parked on its inputs: {error}"),

    # What is left ships, unless the second look sends a light back or there is nothing to commit.
    ("reopen", lambda f: f["look"] and f["look_reopened"],
     "the second look doubts these lights, so they are solved again: {look}"),
    ("ship-rows", lambda f: f["unchanged"] and (f["blog_kept"] or f["rows"]),
     "the puzzle's file did not change, its rows of the tables are committed"),
    ("no-change", lambda f: f["unchanged"],
     "{what} produced no change"),
    ("ship-partial", lambda f: f.partial and f["drops"],
     "clues still failing ({drops}) dropped, the hints that validated ship: {error}"),
    ("ship-partial", lambda f: f.partial,
     "only blank clues failed, the hints that validated ship: {error}"),
    ("ship", lambda f: f["first"] == "ok" or f["second"] == "ok",
     "{what} validated"),
]


def decide(facts):
    """(verdict, message) for `facts`, a dict of strings."""
    f = Facts(facts)
    for verdict, holds, message in TABLE:
        if holds(f):
            said = message.format_map(Facts(f, error=f.error))
            return verdict, " ".join(said.split())
    return "unknown", "no row of the table fits these facts"


def read(data):
    parts = data.decode("utf-8", "replace").split("\0")
    return dict(zip(parts[::2], parts[1::2]))


if __name__ == "__main__":
    print(*decide(read(sys.stdin.buffer.read())), sep="\n")
