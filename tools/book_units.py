#!/usr/bin/env python3
"""The archive.org books' queue (tools/unit_queue.py): one book's read a unit.

tools/acquire_books.sh with no argument is the tick; each unit runs
`tools/acquire_books.sh unit <key>` in one of SLOTS trees:
  * read:<id>    one book read from its text on disk, its grid searches on the
                 desktop (tools/ocr_remote.py): each book tools/book_queue.py
                 --reread lists, READS at once, so one slow book holds up only
                 itself and a book just borrowed is read at the next tick.
No unit borrows: the loans are taken by the room, through a vault-signed-in
Chrome tab (tools/borrow_book_texts.py), and the tick only wakes it
(tools/book_queue.py --wake-due).
"""
import datetime
import subprocess
import sys
from pathlib import Path

import book_mends
import book_queue as queue
from unit_queue import Unit, main_checkout

TOOLS = Path(__file__).resolve().parent

LOG = ".books.log"
#: plan() reads only the ledger and tools/book_queue.py, so
#: unit_queue.why_run can ask it before the tick's worktree exists.
SELF_PLANNING = True
SLOTS = 3
TREE = "acquire_book"
READS = 2
LIMITS = {"read": READS}
#: Started from the main checkout, as the scheduler starts the tick:
#: tools/nightly_worktree.sh takes the checkout a script runs from as the one
#: whose state (CT_MAIN_CHECKOUT, the shared files) every tree links to.
SCRIPT = "tools/acquire_books.sh"
#: A read's own cap is 90 minutes inside the unit (acquire_books.sh); this is
#: the unit's, past which its process group is killed.
READ_SECONDS = 5400 + 900


def unit(key, **kw):
    """The unit of `key`, as a tick starts it and as one started by hand (unit_queue.hand)."""
    return Unit(key=key, argv=["bash", str(main_checkout() / SCRIPT), "unit", key], timeout=READ_SECONDS, cls="read", **kw)


def listed(*args):
    run = subprocess.run([sys.executable, str(TOOLS / "book_queue.py"), *args], capture_output=True, text=True, check=False,
                         cwd=str(TOOLS.parent))
    return run.returncode, run.stdout.split()


def plan(ledger, now):
    out = []
    _, due = listed("--reread")
    for book in due:
        # A book is due since its newest mend or the last reader change (book_queue.due). One not read since is due now, not a day
        # after its last read (12-27: five mended books stood till the next morning); after that a read that left it due waits its day.
        key = f"read:{book}"
        started = (ledger.last_start.get(key) or {}).get("at", 0)
        asked = datetime.datetime.fromisoformat(max(queue.REREAD_BEFORE, book_mends.since(book))).timestamp()
        out.append(unit(key, every=0 if started < asked else None,
                        why="its text is on disk and it is due"))
    return out
