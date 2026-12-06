#!/usr/bin/env python3
# Is an answers-only fix reason asked again of a row's last full read once its answers-only read has run?
#
#     python3 tests/test_answers_only_replay.py
#
# fix_reason asks a row whose last read was answers-only twice: as it stands, then as of the full read it carries
# (edition_commit.full_row). That full read is older than the reason's stamp, so an answers-only reason ("held puzzle's
# blank lights", "solution grid refused for its blocks") stayed due after its own answers-only read, and every such
# edition was read a second time, whole (12-06: 43 of 179 editions, 2 of the 44 repeats from 08:00 UTC wrote an answer).
# Pure functions on made-up rows; the older specific reasons are stubbed.
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import edition_commit as ec
import file_archive_org_puzzles as f
import fix_reasons

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r:.200}, got {got!r:.200})"))
    fails += not ok


reg = fix_reasons.registered()
held = reg["20261231_2359_held_completion"]
reframed = reg["20261231_2359_reframed_grid"]
plain = next(r for r in reg.values() if not r.solution_fix and r.due is not None)
stamp = fix_reasons._utc(fix_reasons.STAMPS[held.text])
check("the registry keeps each module's REREAD stamp, as a time", True, stamp is not None and held.text in fix_reasons.STAMPS)


def at(hours):
    return (stamp + datetime.timedelta(hours=hours)).isoformat()


with open(os.path.join(ROOT, "tools", "data", "held_completion.json"), encoding="utf-8") as fh:
    listed = json.load(fh)[0]
verdict = {"id": listed, "solutionFrom": "1990-01-03 leaf 3"}
full = {"edition": "GaleFT1990UKEnglish/1990-01-02", "inputs": {}, "readAt": at(-24), "verdicts": [dict(verdict)]}


def answers_only(read_at):
    """`full` read again answers-only at `read_at`: the row carries the full read, as ledger rows do."""
    return {**full, "readAt": read_at, "verdicts": [{**verdict, "answersOnly": True}],
            "fullRead": {"readAt": full["readAt"], "verdicts": full["verdicts"]}}


real_spec = f.specific_fix_reason
f.specific_fix_reason = lambda row, own=False: None

# The cause: the full read an answers-only row carries is due for the reason on its own terms.
after, before = answers_only(at(1)), answers_only(at(-1))
replay = ec.full_row(after)
check("full_row of an answers-only row after the stamp: the full read's verdicts, read before it, the real time kept",
      (full["readAt"], at(1)), (replay["readAt"], replay["answersOnlyAt"]))
check("the reason itself is due on that replay (its due() knows nothing of the answers-only read)", True, bool(held.due(replay)))
check("... and not on the answers-only row as it stands", False, bool(held.due(after)))

# The rule.
check("answered_since: an answers-only reason, its answers-only read at or after its stamp",
      [True, True, False],
      [fix_reasons.answered_since(held, ec.full_row(after)),
       fix_reasons.answered_since(held, ec.full_row(answers_only(at(0)))),
       fix_reasons.answered_since(held, ec.full_row(before))])
check("... any answers-only reason of the registry, by its own stamp", True,
      fix_reasons.answered_since(reframed, ec.full_row(answers_only("2999-01-01T00:00:00+00:00"))))
check("... not for a row that is its own last read (no answersOnlyAt), nor a reason that reads the page whole",
      [False, False],
      [fix_reasons.answered_since(held, full),
       fix_reasons.answered_since(plain, ec.full_row(answers_only("2999-01-01T00:00:00+00:00")))])
check("... a read time that is no time answers False, not an error; a stamp that is none is no time",
      [False, None],
      [fix_reasons.answered_since(held, {"answersOnlyAt": "soon"}), fix_reasons._utc("soon")])

# The registry's due(), the first ask of a row and the second.
check("due(): the full read is due before any answers-only read", True, fix_reasons.due(full) is not None)
check("due(): the replay of an answers-only read BEFORE the stamp is still due (that read was not this fix's)", True,
      fix_reasons.due(ec.full_row(before)) is not None)
check("due(): the replay of an answers-only read after the stamp is no longer due for the reason",
      True, fix_reasons.due(replay) != held.text)

# fix_reason, which asks both.
check("fix_reason: a row whose answers-only read ran after the stamp is not asked again for the reason",
      True, f.fix_reason(after) != held.text)
check("fix_reason: one whose answers-only read ran before it still is, as of the full read it carries",
      True, f.fix_reason(before) is not None)
check("fix_reason: the full read stands due", True, f.fix_reason(full) is not None)

f.specific_fix_reason = real_spec
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
