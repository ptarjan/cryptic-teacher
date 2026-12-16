#!/bin/bash
# Publish what a laptop collect filed into its side tree, by the queue's own route (tools/durable.sh's checkpoint:
# "Update N puzzles"/"File <id>" commits, tools/push_puzzle_commit.sh replaying each onto origin/master by a 3-way
# merge; one that conflicts is set aside and its source asked for again, scan_queue.py conflicted).
#
#     tools/laptop_publish.sh <tree>       # <tree>: the worktree laptop_ocr.py collect files into
#
# refs/laptop-published (shared git dir) marks the last commit of <tree> already settled, so a tree far behind origin
# does not push its history; set it once (git update-ref refs/laptop-published HEAD) before the first run.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${1:?tree}" || exit 9
marker=refs/laptop-published
git rev-parse -q --verify "$marker" >/dev/null || { echo "laptop_publish: $marker is not set in $PWD" >&2; exit 9; }
DURABLE_PATHS=(puzzles clues_only)
. "$here/durable.sh"
_durable_pushed="$(git rev-parse "$marker")"
durable_checkpoint "Laptop reads"
rc=$?
# Commits settled (pushed or set aside) move the marker; a failed push stays ahead of it for the next run.
git update-ref "$marker" "$_durable_pushed"
exit $rc
