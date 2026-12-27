#!/bin/bash
# The scheduled entry point for tools/gale_inbox.py (the cryptic-gale-inbox
# plugin): runs it from a worktree at origin/master (tools/nightly_worktree.sh).
# A tick publishes the Times progress page and
# starts the full pass for editions tools/gale_fetch.py laid out; it reads no
# generated file, so nothing is rebuilt. Arguments pass through.
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_GENERATED=none
# The tick reads tools/ and the filed Times puzzles' dates, no other puzzle: a whole tree was reset, and its 97k
# puzzles shared with the main checkout again (95 s), out of the tick's own time.
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_SPARSE="tools puzzles/times"
# Most minutes have nothing to do (tools/gale_idle.py): stop before the
# worktree setup, ~20 processes and a reset of the whole tree. A full tick
# still runs every 15 minutes, which is what brings a pushed fix here.
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ "$*" = sync ]; then
  python3 "$(dirname "$0")/gale_idle.py" && exit 0
  # A machine with a small footprint (tools/footprint.py): not beside the coverage
  # job, nor short of memory. The next minute asks again.
  python3 "$(dirname "$0")/footprint.py" turn 0 $$ || exit 0
  mkdir -p ~/.cache/gale_inbox && touch ~/.cache/gale_inbox/full_tick.stamp
fi
. "$(dirname "$0")/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
# A Listener page's read runs on the desktop (tools/ocr_remote.py) while
# it is idle; OCR_REMOTE= keeps it here.
export OCR_REMOTE="${OCR_REMOTE-$(python3 "$(dirname "$0")/desktop_hosts.py" remote)}"
# A sync tick ends 75 when the media disk is away ("deferred: media disk not
# mounted", tools/downloads.py): it never began and the next tick retries, so
# it ends 0 (the line stays in the log) rather than wake the room every minute.
# Any other status, and any other argument, passes through. A file the disk refuses
# this account ends 75 as well; downloads.py alerts that itself.
tick_status() {  # tick_status <args> <status>
  [ "$1" = sync ] && [ "$2" -eq 75 ] && return 0
  return "$2"
}
tools/low_cpu.sh python3 tools/gale_inbox.py "$@"
tick_status "$*" $?
exit $?
