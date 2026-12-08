#!/bin/bash
# Read the archive.org crossword books nobody has read yet, as a queue of small
# units (tools/unit_queue.py, tools/book_units.py): one loan or one book each.
#
#     tools/acquire_books.sh                 # a tick: start every due unit, detached; returns in seconds
#     tools/acquire_books.sh --drain         # borrow and read every queued book in turn, then exit
#     tools/acquire_books.sh unit <key>      # one unit, in a tree of its own (what a tick starts)
#     python3 tools/unit_queue.py status books
#
# The units: borrow:<id> takes one loan, fetches that book's text onto disk
# and returns the loan (minutes); read:<id> reads one book from its text on
# disk, its grid searches on the desktop when it answers.
# Each has its own lock, time limit and worktree, so one slow book holds up
# only itself, and a book borrowed now is read at the next tick rather than
# behind every other read.
#
# WHY THE LOANS ARE ASKED FOR ON A SCHEDULE AND NOT IN A LOOP. The only thing
# standing between the books and the corpus is archive.org's lending limit.
# That limit counts loans TAKEN over a period archive.org does not publish, it
# is not cleared by returning anything, and the account has been refused for
# hours while holding zero loans — so there is no interval a script can wait
# out and no counter it can read. The only way to learn whether the account may
# borrow again is to ask. Asking costs one request and takes no loan, so a
# borrow unit asks, and a refusal is not a failure: it is the answer "not yet",
# and tools/book_units.py asks again an hour later (REFUSAL_WAIT), taking at
# most BORROWS_PER_HOUR loans an hour.
#
# WHICH BOOK: tools/book_queue.py, best first — see its header for why "unread"
# means no puzzles at all rather than a fraction of an estimate.
#
# THE LOAN IS ALWAYS RETURNED. tools/fetch_ia_book.py's borrowed() returns it on
# normal exit, exception and Ctrl-C alike, so a borrow unit cannot strand one;
# the reconcile in its EXIT trap is for the case that context manager never gets
# to run — the process killed outright, the container stopped mid-fetch. It
# reads the loan ledger and returns anything left open, and it is the only
# reason this job can be killed at any moment without owing archive.org a book.
# Only a borrow unit runs it: loans are taken one at a time (book_units.py
# LIMITS), so whatever is open when one starts or ends is nobody's.
#
# Scheduled by household-plugins/cryptic-books/plugin.toml, symlinked from
# ~/.config/household/plugins/cryptic-books; after an edit run
# `tools/plugins.py --write` in the household repo. Never a second cron.
set -uo pipefail
# The whole job yields to the bridge.
# A setsid'd job is its own autogroup, which the CPU is shared between by the
# group's nice: renice alone only ranks it inside the group, so lower both.
/app/tools/deprioritize.sh -q 19 $$ 2>/dev/null || renice -n 19 $$ >/dev/null
REPO="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO" || exit 1
# --drain: every queued book, one loan at a time, through the same units a tick
# starts (tools/unit_queue.py run: lock, tree, time limit, ledger), each book
# borrowed and returned, then read, filed and pushed by `unit borrow:<id>` and
# `unit read:<id>` below. For the room, which has the archive.org login in its
# environment (IA_USERNAME, IA_PASSWORD; the tick has no vault token and so no
# login, and wakes the room with this command instead). A refusal from
# archive.org (exit 3) is waited out as a tick would, book_units.REFUSAL_WAIT,
# and the same book asked again; three in a row end the drain. A book whose
# unit failed otherwise is skipped for the rest of this drain.
#
# --reads [DIR]: no login at all. Files the texts tools/borrow_book_texts.py saved
# in DIR (book_queue.py --adopt), then reads, files and pushes every book whose
# text is on disk and due, one `unit read:<id>` at a time. That is the route that
# keeps the password out of everything but the one borrowing script.
if [ "${1:-}" = --drain ] || [ "${1:-}" = --reads ]; then
  tools_dir="$REPO/tools"
  read -r borrow_secs read_secs refusal_wait < <(PYTHONPATH="$tools_dir" python3 -c \
    'import book_units as b; print(b.BORROW_SECONDS, b.READ_SECONDS, b.REFUSAL_WAIT)') || exit 1
  run_unit() {  # run_unit <key> <seconds> <class>
    python3 "$tools_dir/unit_queue.py" run --timeout "$2" --cls "$3" books "$1" -- bash "$REPO/tools/acquire_books.sh" unit "$1"
  }
  read_due() {  # every due read whose text is on disk, once per drain
    local b
    for b in $(python3 "$tools_dir/book_queue.py" --reread); do
      case "$tried" in *" read:$b "*) continue ;; esac
      tried="${tried}read:$b "
      run_unit "read:$b" "$read_secs" read || echo "drain: read of $b exited $?" >&2
    done
  }
  tried=" "
  if [ "$1" = --reads ]; then
    [ -z "${2:-}" ] || python3 "$tools_dir/book_queue.py" --adopt "$2" || exit 1
    read_due
    echo "reads: nothing more due"
    exit 0
  fi
  python3 "$tools_dir/book_queue.py" --login ||
    { echo "acquire_books.sh --drain: no archive.org login: set IA_USERNAME and IA_PASSWORD (or IA_CREDS)" >&2; exit 2; }
  refused=0
  while :; do
    id=""
    for c in $(python3 "$tools_dir/book_queue.py" | cut -f1); do
      case "$tried" in *" $c "*) ;; *) id="$c"; break ;; esac
    done
    [ -n "$id" ] || break
    echo "=== drain: $id ($(python3 "$tools_dir/book_queue.py" --count) queued)"
    run_unit "borrow:$id" "$borrow_secs" loan
    rc=$?
    if [ "$rc" = 3 ]; then
      refused=$((refused + 1))
      [ "$refused" -lt 3 ] || { echo "drain: archive.org refused a loan $refused times running; stopping" >&2; exit 3; }
      echo "drain: refused; asking again in $refusal_wait s"
      sleep "$refusal_wait"
      continue
    fi
    refused=0
    tried="$tried$id "
    [ "$rc" = 0 ] || { echo "drain: borrow of $id exited $rc; skipped for this drain" >&2; continue; }
    read_due
  done
  read_due
  echo "drain: queue empty"
  exit 0
fi
# The tick has no archive.org login (the vault answers only a room's session),
# so it asks for no loan (book_units.plan) and wakes the room, once per new set
# of queued books, to run the drain.
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ $# -eq 0 ] && [ -z "${UNIT_QUEUE_DRY:-}" ] &&
   python3 "$REPO/tools/book_queue.py" --wake-due; then
  wake="${HOUSEHOLD_WAKE:-/home/household/github/household/tools/wake.sh}"
  if [ -x "$wake" ] && "$wake" -c cryptic-crosswords \
    "Books waiting ($(python3 "$REPO/tools/book_queue.py" --count) queued) and the tick has no archive.org login (no vault token): borrow them with tools/borrow_book_texts.py (the vault login on its stdin only; queued ids from 'python3 tools/book_queue.py | cut -f1', --out a scratch dir), then run 'tools/acquire_books.sh --reads <that dir>' in cryptic-teacher as a tracked job (household tools/track-job.sh; bare setsid is refused): it files the texts and reads every due book with no login. It alerts on its own if it fails. Report only then."; then
    python3 "$REPO/tools/book_queue.py" --wake-done
  fi
fi

# A tick runs in the tree acquire_books and reads only the ledgers; a unit
# borrows, reads and files puzzle files and the clue index, never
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
# A borrow unit returns anything left open, on every path out of it.
on_exit() {
  local rc=$?
  case "$key" in borrow:*) python3 "$REPO/tools/fetch_ia_book.py" --loans 2>&1 | sed "s/^/loans: /" ;; esac
  if [ "$rc" != 0 ] && [ "$rc" != 3 ]; then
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

# BORROW: one book's text onto disk, the loan returned as soon as its pages are
# read (minutes). Only the text needs a loan; a read unit takes it from disk.
# 4 is EXIT_NOT_LENDABLE: archive.org lends the book to no one, so
# acquire_book.py wrote it out of the queue (book_queue.record_not_lendable);
# that is published, and the next tick asks for the next book. No loan was
# taken. 3 is EXIT_LENDING_LIMIT, the account's refusal (below). Any other
# failure alerts with what acquire_book.py said it stopped on: its stage-1
# report's status and reason, or, when it died before writing one, the last
# line it printed on stderr; the unit is retried later.
borrow_failure() {  # borrow_failure <id> <started epoch> <stderr file>
  python3 - "$@" <<'PY'
import json, sys
sys.path.insert(0, "tools")
from acquire_book import DEFAULT_OUT
report = DEFAULT_OUT / sys.argv[1] / "report.json"
try:
    r = (json.loads(report.read_text(encoding="utf-8"))
         if report.stat().st_mtime >= int(sys.argv[2]) else {})
except (OSError, ValueError):
    r = {}
if r.get("status"):
    print(f"{r['status']}: {r.get('reason', '')}")
else:
    with open(sys.argv[3], errors="replace") as f:
        lines = [line for line in f.read().splitlines() if line.strip()]
    print("no report written; it said: " + (lines[-1] if lines else "nothing on stderr"))
PY
}

# 3 is EXIT_LENDING_LIMIT: the account is over its allowance, which says
# nothing about this book. Silent for the first refusals, once at about ten
# days of them, then about monthly while it lasts, and once when it clears.
# The thresholds count refusals; tools/book_units.py asks once an hour after
# one (REFUSAL_WAIT), so RUN_HOURS turns them into days and must match it.
STREAK_FILE="${XDG_STATE_HOME:-$HOME/.local/state}/cryptic-teacher/lending-refusals"
streak_write() {
  mkdir -p "$(dirname "$STREAK_FILE")" 2>/dev/null || true
  printf '%s\n' "$1" > "$STREAK_FILE" 2>/dev/null || true
}
RUN_HOURS=1            # book_units.py REFUSAL_WAIT
STREAK_ALERT_AT=240    # so: about ten days of refusals
STREAK_ALERT_EVERY=720 # and about a month between reminders after that

case "$key" in
  borrow:*)
    id="${key#borrow:}"
    streak="$(cat "$STREAK_FILE" 2>/dev/null || echo 0)"
    case "$streak" in ''|*[!0-9]*) streak=0 ;; esac
    # Whatever an earlier borrow left open (one killed outright) first.
    python3 tools/fetch_ia_book.py --loans 2>&1 | sed "s/^/loans: /"
    echo "borrowing $id ($(python3 tools/book_queue.py --count) queued)"
    borrow_err="$(mktemp "${TMPDIR:-/tmp}/acquire-books-err.XXXXXX")"
    started="$(date +%s)"
    nice -n 19 python3 tools/acquire_book.py "$id" --text-only 2>"$borrow_err"
    rc=$?
    cat "$borrow_err" >&2
    if [ "$rc" = 4 ]; then
      rm -f "$borrow_err"
      echo "$id: archive.org lends it to no one; out of the queue for good (tools/data/book_reads.json)"
      publish "Drop $(python3 tools/book_queue.py --title "$id") from the book queue: archive.org lends it to no one" ||
        alert "dropped $id from the book queue (archive.org lends it to no one) but could not push the ledger — it is in $PWD. See .books.log."
      exit 0
    fi
    if [ "$rc" = 3 ]; then
      rm -f "$borrow_err"
      streak=$((streak + 1))
      streak_write "$streak"
      echo "lending limit — no loan taken, nothing filed; asked again in an hour (refusal $streak in a row)"
      if [ "$streak" = "$STREAK_ALERT_AT" ] ||
         { [ "$streak" -gt "$STREAK_ALERT_AT" ] &&
           [ $((streak % STREAK_ALERT_EVERY)) = 0 ]; }
      then
        alert "archive.org has refused this account a loan $streak times in a row, so $(python3 tools/book_queue.py --count) registered books are still at zero puzzles and nothing here will change that. Every one of them reports a free copy — the block is on the account, not the books, and archive.org holds no loan of ours. Its own answer is \"Please try again later or contact info@archive.org\", and later has now been about $((streak * RUN_HOURS / 24)) day(s). Write to them, or accept that the book shelf stops here."
      fi
      exit 3
    fi
    if [ "$rc" != 0 ]; then
      why="$(borrow_failure "$id" "$started" "$borrow_err")"
      rm -f "$borrow_err"
      fail "borrowing $id off archive.org failed (exit $rc), and it is asked for again later: ${why:0:600}"
    fi
    rm -f "$borrow_err"
    if [ "$streak" -ge "$STREAK_ALERT_AT" ]; then
      ALERT_ICON="✅" alert "archive.org is lending to this account again after $streak refusals — the book job borrowed $id and will work through the remaining queue."
    fi
    streak_write 0
    echo "$id: its text is on disk; the next tick starts its read"
    exit 0 ;;
  read:*)
    book="${key#read:}"
    # A read is capped at 90 minutes. acquire_book.py skips every leaf already
    # filed, and puzzles are filed as each search lands, so a cut-short read
    # keeps what it derived; it is recorded as read all the same, or the same
    # book would come back every tick forever.
    echo "reading $book from its text on disk"
    title="$(python3 tools/book_queue.py --title "$book")"
    durable_run "Read $title (so far)" \
      timeout 5400 nice -n 19 python3 tools/acquire_book.py "$book" --file --puzzle-dir puzzles --jobs 2 --no-borrow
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
