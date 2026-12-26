#!/bin/bash
# The CI jobs' commit, under the Actions bot's name (kept in this checkout's
# .git/config, so the tools' own commits and replays later in the job carry it).
#
#   tools/ci_commit.sh                     the name only, before a tool that commits
#   tools/ci_commit.sh SUBJECT [JOB]       stage everything: one commit per new puzzle
#                                          (tools/commit_puzzles.sh JOB), the rest as SUBJECT
#   tools/ci_commit.sh --staged SUBJECT    commit only what is already staged, as SUBJECT
#
# JOB, when not given, is SUBJECT with its "Daily" lowered. With nothing staged nothing
# is committed. It never pushes: tools/push_checked.sh is the only pusher.
set -euo pipefail
here=$(dirname "$0")
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
[ $# -gt 0 ] || exit 0

commit_staged() {  # commit_staged SUBJECT
  git diff --cached --quiet && return 0
  git commit -q -m "$(printf '%s\n\n%s' "$1" "$(python3 "$here/provenance.py" trailer)")"
}

if [ "$1" = --staged ]; then
  commit_staged "$2"
  exit
fi
subject=$1
job=${2:-${subject/#Daily/daily}}
git add -A
python3 "$here/renamed_ids.py" --stage
"$here/commit_puzzles.sh" "$job"
commit_staged "$subject"
left=$(git status --porcelain)
[ -z "$left" ] || echo "::warning::left behind after $subject: $left"
