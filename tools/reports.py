#!/usr/bin/env python3
"""Read what people have sent from the site — bad hints, and feedback on the site.

  python3 tools/reports.py                 # everything, newest first
  python3 tools/reports.py --since 7       # the last week
  python3 tools/reports.py --done r:2026-08-28:...   # mark one dealt with

WHY THERE IS NO ENDPOINT FOR THIS. The reports go into the same KV namespace as
the saves, written by POST /r on the sync worker, and they are read here through
wrangler with the account's own credentials. A GET route would mean anybody who
guessed the path could read what strangers typed into a text box, and there is
no login on that worker to put in front of it — the sync code is the only
identity it has, and that is deliberately not an identity.

A record is what the reporter chose to send plus the day: the puzzle, the clue,
which rung was open, and their sentence. No address, no code, no clock finer
than the date. Same posture as the event counting next to it, for the same
reason — there is nothing here to join two reports into one person with.

A report stays in the list until somebody has dealt with it, so the list IS the
queue; --done takes the key printed under each one. It writes the key to
.reports_done in the main checkout and touches nothing online: a delete would be
permanent and need the owner's vault approval every time. --all lists the
dealt-with ones too. Reports expire from KV after a year by themselves.

ONE REPORT IS A SAMPLE, NOT AN INCIDENT. Nobody reports the second clue with the
same fault; they close the tab. So fixing the clue named here is half the job —
the other half is measuring the shape across every walkthrough in puzzles/, and
if it is tight enough to match without false positives, adding it to
tools/validate_annotations.py and tools/annotate_prompt.md so it cannot come
back. Where the shape is real but too fuzzy to match, say so in the commit
and fix the one clue: a judgement call recorded is not the same as a fault
ignored.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import kv

PREFIX = "r:"


def done_file():
    """The dealt-with list, one for every worktree: beside the shared .git."""
    if os.environ.get("REPORTS_DONE_FILE"):
        return Path(os.environ["REPORTS_DONE_FILE"])
    main = os.environ.get("CT_MAIN_CHECKOUT")
    if not main:
        git = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             cwd=Path(__file__).resolve().parent, check=True,
                             capture_output=True, text=True).stdout.strip()
        main = Path(git).parent
    return Path(main) / ".reports_done"


def done_keys():
    f = done_file()
    return set(f.read_text().split()) if f.exists() else set()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", type=int, metavar="DAYS",
                    help="only reports from the last DAYS days")
    ap.add_argument("--done", metavar="KEY", help="mark one report dealt with, by the key printed under it")
    ap.add_argument("--all", action="store_true", help="list the dealt-with reports too")
    args = ap.parse_args()

    if args.done:
        if not args.done.startswith(PREFIX):
            args.done = PREFIX + args.done
        # A mistyped key would mark nothing and leave the report queued.
        if not re.fullmatch(r"r:\d{4}-\d\d-\d\d:[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", args.done):
            raise SystemExit(f"{args.done} is not a report key: copy the whole r: line printed "
                             "under the report (tools/reports.py lists them)")
        if args.done not in done_keys():
            with done_file().open("a") as f:
                f.write(args.done + "\n")
        print(f"marked dealt with: {args.done}")
        return 0

    keys = [k["name"] for k in kv.list_keys(prefix=PREFIX)]
    done = done_keys()
    if not args.all:
        keys = [k for k in keys if k not in done]
    if args.since:
        cutoff = (datetime.date.today() - datetime.timedelta(days=args.since)).isoformat()
        keys = [k for k in keys if k.split(":")[1] >= cutoff]
    if not keys:
        print("no bad-hint reports" + (f" in the last {args.since} days" if args.since else ""))
        return 0

    for key in sorted(keys, reverse=True):
        r = json.loads(kv.get_key(key))
        # rung "site" and no clue is the footer's feedback box, not a bad hint:
        # it is about the page, so there is no clue to go and look at and the
        # line has to say so rather than printing a puzzle id on its own.
        if r.get("rung") == "site" and not r.get("clue"):
            where = " ".join(x for x in ("ABOUT THE SITE", r.get("puzzle")) if x)
        else:
            where = " ".join(x for x in (r.get("puzzle"), r.get("clue"),
                                         f"({r['rung']})" if r.get("rung") else "") if x)
        print(f"\n{r.get('day', '?')}  {where}\n  {r.get('note', '')}\n  {key}"
              + ("  (dealt with)" if key in done else ""))
    print(f"\n{len(keys)} report(s). Fix one, then: python3 tools/reports.py --done <key>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
