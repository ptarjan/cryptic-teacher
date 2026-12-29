#!/bin/bash
# The scheduled entry point for tools/annotate_audit.py: runs it from a
# snapshot of origin/master, so a fix that is pushed is the code the next audit
# runs (see tools/nightly_worktree.sh). Arguments pass through. It only reads,
# and needs only the scripts in tools/ (its imports are all there), so it makes
# no tree and unpacks none of the data under tools/.
# shellcheck disable=SC2034  # read by the sourced nightly_worktree.sh
CT_SNAPSHOT=":(glob)tools/*.py :(glob)tools/*.sh"
. "$(dirname "$0")/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
exec python3 tools/annotate_audit.py "$@"
