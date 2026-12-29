#!/bin/bash
# Read the archive.org crossword books nobody has read yet, as a queue of small
# units (tools/unit_queue.py, tools/book_units.py): one book's read each.
#
#     tools/acquire_books.sh                 # a tick: start every due unit, detached; returns in seconds
#     tools/acquire_books.sh --reads [DIR]   # file the saved book texts, then read every due book (no login)
#     tools/acquire_books.sh unit <key>      # one unit, in a tree of its own (what a tick starts)
#     python3 tools/unit_queue.py status books
#
# The unit: read:<id> reads one book from its text on disk, its grid searches
# on the desktop when it answers. It has its own lock, time limit and worktree,
# so one slow book holds up only itself.
#
# NO UNIT BORROWS. The books' texts are borrowed by the room, through a Chrome
# tab the vault signed in to archive.org (tools/borrow_book_texts.py), which
# takes one loan at a time and returns each; `--reads` files what it saved and
# reads every due book. Nothing here holds a login or asks for a loan; the tick
# only wakes the room when books are queued (book_queue.py --wake-due).
#
# WHICH BOOK: tools/book_queue.py, best first — see its header for why "unread"
# means no puzzles at all rather than a fraction of an estimate.
#
# Scheduled by household-plugins/cryptic-books/plugin.toml, symlinked from
# ~/.config/household/plugins/cryptic-books; after an edit run
# `tools/plugins.py --write` in the household repo. Never a second cron.
set -uo pipefail
# A read yields to the bridge. The tick, seconds of planning, keeps the scheduler's
# priority: at the lowest its tree's setup alone took over its limit (2026-12-27).
# The units it starts lower themselves here and in tools/unit_queue.py.
# A setsid'd job is its own autogroup, which the CPU is shared between by the
# group's nice: renice alone only ranks it inside the group, so lower both.
[ $# -eq 0 ] || /app/tools/deprioritize.sh -q 19 $$ 2>/dev/null || renice -n 19 $$ >/dev/null
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
# --reads [DIR]: no login at all. Files the texts tools/borrow_book_texts.py saved
# in DIR (book_queue.py --adopt), then reads, files and pushes every book whose
# text is on disk and due, one `unit read:<id>` at a time through the same units a
# tick starts (tools/unit_queue.py run: lock, tree, time limit, ledger; `unit
# read:<id>` below). The borrowing is tools/borrow_book_texts.py, which drives a
# tab the owner signed in to archive.org with the vault; nothing here holds a login.
if [ "${1:-}" = --reads ]; then
  tools_dir="$REPO/tools"
  read -r read_secs < <(PYTHONPATH="$tools_dir" python3 -c 'import book_units as b; print(b.READ_SECONDS)') || exit 1
  [ -z "${2:-}" ] || python3 "$tools_dir/book_queue.py" --adopt "$2" || exit 1
  for b in $(python3 "$tools_dir/book_queue.py" --reread); do
    python3 "$tools_dir/unit_queue.py" run --timeout "$read_secs" --cls read books "read:$b" -- \
      bash "$REPO/tools/acquire_books.sh" unit "read:$b" || echo "reads: read of $b exited $?" >&2
  done
  echo "reads: nothing more due"
  exit 0
fi
# The tick has no archive.org login (the login is in the vault, which answers only
# a room's session), so it takes no loan and wakes the room,
# once per new set of queued books, with the steps to borrow and read them.
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ $# -eq 0 ] && [ -z "${UNIT_QUEUE_DRY:-}" ] &&
   python3 "$REPO/tools/book_queue.py" --wake-due; then
  if python3 "$REPO/tools/wake_room.py" --path >/dev/null && python3 "$REPO/tools/wake_room.py" -c cryptic-crosswords \
    "Books waiting ($(python3 "$REPO/tools/book_queue.py" --count) queued) and the tick has no archive.org login (it is in the vault). In cryptic-teacher: (1) sign a Chrome tab in to archive.org with 'secret.py signin internet-archive' (the spare tab of the shared Chrome, never a third: the anagrammer job holds the other); (2) run 'python3 tools/borrow_book_texts.py --tab <that tab id> --out <scratch dir> <ids from python3 tools/book_queue.py | cut -f1>' (drives that tab only, takes one loan at a time, returns each); (3) run 'tools/acquire_books.sh --reads <scratch dir>' as a tracked job (household tools/track-job.sh; bare setsid is refused): it files the texts and reads every due book with no login. It alerts on its own if it fails. Report only then."; then
    python3 "$REPO/tools/book_queue.py" --wake-done
  fi
fi

# A tick runs in the tree acquire_books and reads only the ledgers; a unit
# reads and files puzzle files and the clue index, never
# puzzles/index.* or abbreviations.js, so neither rebuilds a generated file.
# A unit runs in one of book_units.py's trees,
# acquire_book-1 .. -SLOTS, leased to it by tools/unit_queue.py (CT_JOB). What a
# dropped read filed is pushed by the next unit to take its tree
# (CT_SALVAGE_PATHS), and while a read runs it is committed every few minutes
# (tools/durable.sh).
# Most ticks start nothing (tools/unit_queue.py why_run): stop before the
# worktree setup, a fetch, a follow and a reset of the whole tree (~3 s of
# CPU). A full tick still runs every FULL_EVERY, which carries a pushed fix in.
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ $# -eq 0 ] && [ -z "${UNIT_QUEUE_DRY:-}" ]; then
  python3 "$REPO/tools/unit_queue.py" idle books && exit 0
fi
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_GENERATED=none
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_SALVAGE_PATHS="puzzles clues_only"
# A tick only plans (tools/book_units.py: the queue's ledger and
# tools/book_queue.py) and files nothing, so its tree holds no puzzles/; a unit
# files from its own full tree, acquire_book-N.
if [ $# -eq 0 ]; then
  # shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
  CT_SPARSE="tools"
  # shellcheck disable=SC2034
  CT_SALVAGE_PATHS=""
  # shellcheck disable=SC2034  # put off while the machine is starved; the main checkout is followed by longer jobs
  CT_TICK=1 CT_NO_FOLLOW=1
fi
# A unit the queue did not start takes a tree of its own: in the tick's it wrote every puzzle out
# as a second copy, for the next tick to delete, and held every tick up for as long as it ran.
[ "${1:-}" = unit ] && [ "${CT_IN_WORKTREE:-0}" != 1 ] && export CT_JOB="${CT_JOB:-acquire_hand}"
. "$(dirname "$0")/nightly_worktree.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
. "$REPO/tools/alert.sh"
# shellcheck disable=SC2034  # read by the sourced durable.sh
DURABLE_PATHS=(puzzles clues_only)
. "$REPO/tools/durable.sh"

if [ $# -eq 0 ]; then
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') acquire_books tick"
  exec python3 tools/unit_queue.py tick books ${UNIT_QUEUE_DRY:+--dry-run}
fi
[ "$1" = unit ] && [ -n "${2:-}" ] || { echo "usage: acquire_books.sh [unit <key>]" >&2; exit 2; }
key="$2"

# Why this run is failing, said on stderr as its LAST line: the bridge
# (household tools/plugin-run.py) reports a non-zero exit with the last line the
# job wrote to stderr, and the tools this calls write their success lines there
# too. fail() sets it; a path out that did not still names its exit status.
FAIL_REASON=""
fail() {  # fail <message>: alert with it, and exit 1 with it on stderr
  alert "$1"
  FAIL_REASON="$1"
  exit 1
}
on_exit() {
  local rc=$?
  if [ "$rc" != 0 ]; then
    echo "acquire_books: ${FAIL_REASON:-exited $rc with no reason recorded; the lines above in .books.log say why}" >&2
  fi
}
trap on_exit EXIT

echo "=== $(date '+%Y-%m-%d %H:%M:%S') acquire_books $key"

# Commit what a read filed, plus the read ledger, and push. Prints the count.
# One retry: the daily units, the burn and the other book units push to the
# same branch, so losing a race is ordinary and being unable to push twice is not.
publish() {  # publish <subject>
  local n
  n="$(git status --porcelain -uall -- puzzles/ clues_only/ | wc -l | tr -d ' ')"
  echo "filed $n puzzles"
  # tools/durable.sh commits each puzzle and each clues-only file on its own
  # ("File <id>"), then the read ledger under <subject>, and pushes them one by
  # one with tools/push_puzzle_commit.sh.
  local DURABLE_PATHS=(puzzles clues_only tools/data/book_reads.json)
  durable_checkpoint "$1" || durable_checkpoint "$1" || return 1
  echo "pushed"
}

# The grid searches run on Paul's desktop when it answers (tools/ocr_remote.py,
# which yields it the moment he games); OCR_REMOTE= keeps them here.
export OCR_REMOTE="${OCR_REMOTE-$(python3 "$(dirname "$0")/desktop_hosts.py" remote)}"

case "$key" in
  read:*)
    book="${key#read:}"
    # A read is capped at 90 minutes. acquire_book.py skips every leaf already
    # filed, and puzzles are filed as each search lands, so a cut-short read
    # keeps what it derived; it is recorded as read all the same, or the same
    # book would come back every tick forever.
    echo "reading $book from its text on disk"
    title="$(python3 tools/book_queue.py --title "$book")"
    durable_run "Read $title (so far)" \
      timeout 5400 nice -n 19 python3 tools/acquire_book.py "$book" --file --puzzle-dir puzzles --jobs 2
    read_rc=$?
    # 5 is EXIT_NO_PUZZLES: the text holds no puzzle region the reader finds;
    # acquire_book.py recorded a no_puzzles row, so it is not due again. Not a
    # failure: publish the ledger.
    if [ "$read_rc" = 5 ]; then
      echo "$book: no puzzle region in its text; recorded in tools/data/book_reads.json"
      read_rc=0
    fi
    if [ "$read_rc" = 124 ]; then
      echo "read of $book cut short at 90 minutes; recorded as read"
      python3 -c 'import sys; sys.path.insert(0, "tools"); import book_queue as q; q.record_read(sys.argv[1], None, None)' "$book"
      read_rc=0
    fi
    publish "Read $title" ||
      fail "read $book but could not commit or push its puzzles — the next unit to take this tree salvages them. See .books.log."
    exit "$read_rc" ;;
esac
fail "acquire_books.sh: no unit $key"
