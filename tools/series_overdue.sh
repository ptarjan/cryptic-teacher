#!/bin/bash
# The scheduled entry point for tools/series_overdue.py: runs it from a
# snapshot of origin/master, so a fix that is pushed is the code the next run
# runs (see tools/nightly_worktree.sh). Arguments pass through. It reads the
# live puzzle index only and needs only the scripts in tools/ and its ignore list,
# so it makes no tree.
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_SNAPSHOT="tools :(glob)*.py :(glob)*.sh series_overdue_ignore.txt"
. "$(dirname "$0")/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
exec python3 tools/series_overdue.py "$@"
