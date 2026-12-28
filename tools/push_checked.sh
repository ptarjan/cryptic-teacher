#!/bin/bash
# Ship local work to origin/master: optional commit, fetch, push, rebase-retry.
#
#     tools/push_checked.sh [-m "<message>"] [--wait]
#
#     tools/push_checked.sh                 # push commits in origin/master..HEAD
#     tools/push_checked.sh -m "msg"        # commit what is staged first, then push
#     tools/push_checked.sh --wait          # then block on tools/ci_wait.sh (or CI_WAIT=1)
#
# -m commits only the staged changes (nothing is staged for you). With nothing staged
# and nothing unpushed it says so and fails. The push is `git push origin HEAD:master`.
# First tools/push_checks.py reads the files the unpushed commits change (a few seconds,
# once, not again per rebase); what it refuses is not pushed. On a non-fast-forward reject it fetches, runs
# `git rebase FETCH_HEAD` and retries, up to PUSH_TRIES (default 3) pushes, pausing
# 1..PUSH_BACKOFF_MAX seconds (default 5) before each retry so jobs that lost the
# same race do not collide again; a rebase conflict is aborted cleanly and reported.
# The scheduled workflows that commit fetched data call this with PUSH_TRIES=8 and
# nothing else: this script is the only place the rebase/retry policy lives. Run
# under GitHub Actions it also writes the failure as an ::error:: annotation.
#
# PUSH_SKIP_CONFLICTS=1, only for scheduled workflows whose commits a later run fetches
# again (daily-units, fetch-puzzles): the rebase runs with .gitattributes' field-level
# merge drivers (tools/json_merge.py), and a commit that still conflicts is left out
# whole, the rest rebased and pushed. Each one left out is named, with its files, in a
# ::warning::. No conflict is resolved by taking a file from one side.
#
# A puzzle these commits file that copies one pushed since they were made (a Canberra Times reprint and its Guardian
# original, each filed in its own tree) is folded into it in a commit on top, or, where it cannot be, left off master
# with an alert naming both (tools/push_fold.py). The rest goes out.
#
# The last stdout line is always exactly `PUSHED <short-sha>` (exit 0) or
# `FAILED <reason>` (non-zero exit).
#
# Puzzle commits go through tools/push_puzzle_commit.sh instead.
#
# A rule edit that newly flags committed puzzles is not requeued here: the deploy's full
# check (pages.yml, "Requeue what the rules newly flag") raises their allowances and
# queues the clues as a commit of its own (tools/requeue_drift.py --publish). By hand:
# python3 tools/requeue_drift.py --write.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

fail() { # fail <code> <reason>
  [ -z "${GITHUB_ACTIONS:-}" ] || echo "::error::push_checked: $2" >&2
  echo "FAILED $2"
  exit "$1"
}

msg=""
have_msg=0
wait_ci=0
[ "${CI_WAIT:-}" = "1" ] && wait_ci=1
while [ $# -gt 0 ]; do
  case "$1" in
    -m) [ $# -ge 2 ] || fail 2 "-m needs a message"; msg="$2"; have_msg=1; shift 2 ;;
    --wait) wait_ci=1; shift ;;
    *) fail 2 "unknown argument: $1" ;;
  esac
done

# Every tree shares the origin/master ref, so a fetch loses to another tree's at the same moment.
for try in 1 2 3; do
  git fetch -q origin master >&2 && break
  [ "$try" = 3 ] && fail 1 "git fetch failed"
  sleep 2
done

if [ "$have_msg" = 1 ]; then
  if git diff --cached --quiet; then
    if [ -z "$(git rev-list origin/master..HEAD)" ]; then
      fail 1 "nothing staged and nothing unpushed"
    fi
    echo "nothing staged; pushing the unpushed commits" >&2
  else
    # A puzzle filed with its grid takes its clues-only copy with it in the same commit.
    added=()
    mapfile -t added < <(git diff --cached --name-only --diff-filter=A -- puzzles | grep '\.json$')
    if [ "${#added[@]}" -gt 0 ] && [ -f "$here/drop_clues_only_twin.py" ]; then
      python3 "$here/drop_clues_only_twin.py" "${added[@]}" >&2   # a kept copy is refused by push_checks
    fi
    git commit -q -m "$msg" >&2 || fail 1 "git commit failed"
  fi
fi

if [ -z "$(git rev-list origin/master..HEAD)" ]; then
  echo "nothing to push" >&2
else
  git log --format='%h %s' origin/master..HEAD >&2
  python3 "$here/push_checks.py" origin/master >&2 || fail 4 "push_checks refused the commits (see above)"
fi

# The drivers are named per command: a runner's clone has none configured, so git would
# line-merge the puzzle files.
merge_git() {
  # Commits of puzzles rebase with git's rename guess off: it pairs one puzzle with another (tools/follow_renames.py).
  local guess=()
  [ -z "$(git diff --name-only origin/master...HEAD -- puzzles 2>/dev/null)" ] || guess=(-c merge.renames=false)
  git "${guess[@]}" -c "merge.puzzle-json.driver=python3 '$here/json_merge.py' --puzzle %O %A %B" \
      -c "merge.json-keys.driver=python3 '$here/json_merge.py' %O %A %B" "$@"
}

abort_rebase() {
  git rebase --abort >&2 2>/dev/null
  fail 3 "rebase conflict, aborted"
}

# rebase_skipping <onto>: rebase, leaving out each commit that conflicts.
rebase_skipping() {
  local files said
  merge_git rebase -q "$1" >&2 && return 0
  while [ -d "$(git rev-parse --git-path rebase-merge)" ]; do
    files="$(git diff --name-only --diff-filter=U | tr '\n' ' ')"
    # No conflicted file: it stopped for some other reason, which is not ours to skip.
    [ -n "$files" ] || abort_rebase
    said="skipped commit $(git log -1 --format='%h "%s"' REBASE_HEAD), not pushed."
    said="$said Conflicted: $files"
    said="$said(all its files: $(git diff-tree --no-commit-id --name-only -r REBASE_HEAD | tr '\n' ' '))"
    echo "::warning::push_checked: $said" >&2
    [ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "- push_checked: $said" >> "$GITHUB_STEP_SUMMARY"
    merge_git rebase --skip >&2 && return 0
  done
  fail 3 "rebase failed"
}

# fold_met <base>: the unpushed commits on <base>, with the puzzles that copy one pushed since they were made ($since)
# folded, or held out and named in $held (tools/push_fold.py, as the puzzle filers' push asks it). $unfolded is what HEAD
# was: another try starts from there. A check that fails leaves the commits as they are.
held="" unfolded=""
fold_met() {
  local out sha
  held="" unfolded=""
  [ -f "$here/push_fold.py" ] && [ -n "$since" ] || return 0
  git diff --quiet "$1" HEAD -- puzzles && return 0
  if ! out=$(python3 "$here/push_fold.py" "$1" HEAD "$since") ||
     ! sha=$(git rev-parse -q --verify "$(head -n 1 <<<"$out")^{commit}"); then
    echo "push_fold.py gave no commit; pushing without it" >&2; return 0
  fi
  [ "$sha" != "$(git rev-parse HEAD)" ] || return 0
  unfolded=$(git rev-parse HEAD)
  git merge -q --ff-only "$sha" >&2 || fail 3 "the fold $sha does not go onto this tree"
  held=$(sed 1d <<<"$out")
}

# tell_held: once pushed, name each puzzle held out.
tell_held() {
  [ -n "$held" ] || return 0
  local kept="refs/push-held/$unfolded"
  git update-ref "$kept" "$unfolded"
  sed 's/^/::warning::push_checked: /' <<<"$held" >&2
  ( . "$here/alert.sh" && ALERT_KEY="push-rows $held" alert "push_checked: puzzles that copy another filed meanwhile were left off master; they are in $kept, and the rest went out.
$held" ) >&2 || true
}

since=$(git merge-base HEAD origin/master 2>/dev/null)
# Commits on master's tip may have been made before it moved there (their tree was rebased by hand).
[ "$since" != "$(git rev-parse origin/master)" ] || fold_met "$since"
tries="${PUSH_TRIES:-3}"
n=0
while :; do
  n=$((n + 1))
  if git push -q origin HEAD:master >&2; then
    break
  fi
  [ "$n" -lt "$tries" ] || fail 1 "push rejected after $n tries"
  echo "push $n of $tries rejected; rebasing onto the new tip" >&2
  sleep $((RANDOM % ${PUSH_BACKOFF_MAX:-5} + 1))
  # fetch + rebase FETCH_HEAD, not pull: pull --rebase fails in a detached lease tree
  # ("no candidate for rebasing").
  git fetch -q origin master >&2 || { echo "fetch failed; trying again" >&2; continue; }
  onto=$(git rev-parse FETCH_HEAD)
  [ -z "$unfolded" ] || git reset -q --keep "$unfolded" >&2 || fail 3 "could not go back to $unfolded"
  if [ "${PUSH_SKIP_CONFLICTS:-}" = 1 ]; then
    rebase_skipping "$onto"
  else
    git rebase -q "$onto" >&2 || abort_rebase
  fi
  fold_met "$onto"
done
tell_held

# Opt-in only, so burn and other automated callers never block: --wait or CI_WAIT=1.
if [ "$wait_ci" = 1 ]; then
  "$here/ci_wait.sh" "$(git rev-parse HEAD)" >&2 || fail $? "ci_wait failed"
fi
echo "PUSHED $(git rev-parse --short HEAD)"
