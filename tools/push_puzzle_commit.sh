#!/bin/bash
# Publish one local commit to origin/master without touching the working tree.
#
#     tools/push_puzzle_commit.sh [<commit>]     # default HEAD
#     tools/push_puzzle_commit.sh --run          # every commit origin/master lacks
#     PUSH_NOW=1 tools/push_puzzle_commit.sh     # skip the batch window, push now
#     tools/push_puzzle_commit.sh --flush        # push the waiting batch once its window opens
#     tools/push_puzzle_commit.sh --set-aside <commit> [<tip>]   # it conflicts: keep what master lacks of it, and go on
#     tools/push_puzzle_commit.sh --sync-target  # what a tree should reset onto: the batch or origin/master
#
# The commit's own change (its diff from its first parent) is replayed onto
# origin/master in memory with `git merge-tree`, committed there with the
# original message and author, and pushed. No stash, no rebase, no checkout, so
# annotators still writing into this tree can never make it fail, and nothing
# they have in flight is ever picked up or set aside. The local commit stays
# where it is; the next `git rebase origin/master`, run when the tree is quiet,
# drops it as patch-identical to the one pushed here.
#
# Batching: every push starts 9 CI jobs, and the burn pushing each puzzle alone
# (244 pushes an hour, 10-21) backed Actions up four hours. So pushes from this
# machine go out at most once per PUSH_BATCH_SECS (600; 300 until 12-03, when
# ~27 pushes an hour cancelled all but 2 of 60 site deploys in 4h), or per the clone's own
# `git config ct.pushBatchSecs`, which a running pusher takes up at its next push. A commit that comes
# inside the window is replayed onto the batch, refs/push-batch/tip in the
# shared git dir (a chain of replayed commits on top of origin/master), instead
# of onto origin, and this exits 0 at once: the work is safe in the shared ref
# even if the caller then resets its tree. A detached flusher (--flush, one at
# a time) pushes the whole batch in one push when the window opens, so the
# last commit of a run is never stranded. If origin moved under the batch (a
# push from elsewhere), the flusher replays each batched commit onto it; one
# that no longer replays is set aside. Conflicts with the batch itself are found at once, as with origin.
#
# Set aside (set_aside): a commit that will not replay is kept as refs/push-batch/conflicts/<commit>, the room is
# told once, by name, and the commits after it go on. A change master already holds, or held and has since
# written over, is no conflict (tools/already_landed.py): master's side stands and nothing is said. The ref goes when
# the commit is published after all.
#
# Before each push (tools/push_checks.py --hold), a changed puzzle's keys are put in the
# schema's order, a `seeClue` stamp the batch left stale is cleared, a changed puzzle that would turn CI's validator or schema check red goes back
# to origin/master's copy, and a source correction row it adds or edits that its
# puzzle file does not show is taken out: each by a commit on top, so the commits
# pushed stay patch-identical to the callers' own, and the rest goes out. The
# whole push is never refused for one puzzle or row.
#
# PUSH_WITH="<sha> <branch> <the sha the branch must be at, or nothing for no branch>" (with PUSH_NOW=1;
# tools/cloud_publish.sh) moves a second branch in the same atomic push: both move or neither does. The commit
# then goes out whole or not at all: a puzzle that conflicts or anything held fails it (exit 1 or
# CONFLICT) with nothing pushed, and so does the second branch having moved.
#
# A commit that deletes a puzzle folded into an original waits while that original's `source.reprintedIn` credit is
# not going out (tools/drop_credit.py): it exits CONFLICT too.
#
# Master moves about once a minute, so what stands between a fetch and its push is kept to seconds. The fetch and the push
# go past the clone's other refs (tools/push_store.sh). Checks that had to be asked in full, minutes on a loaded machine,
# are not followed by a push that is late already: master is fetched once more first. From then on the commits
# move to a newer master in one step (tools/replay_apart.py), the checks look at what arrived (check_rows), and the
# clone's other pushers wait (take_turn). Each try's times go to stderr.
#
# A 3-way merge rather than copying this commit's blobs over origin/master, so
# an edit someone else pushed to the same file in the meantime is merged, or
# refused as a conflict, instead of silently reverted.
#
# A rejected push (origin moved) or a lost race on the shared
# refs/remotes/origin/master (a sibling worktree fetching) is retried against a
# fresh fetch. A conflict exits CONFLICT (3), read off merge-tree's
# own status (1: conflicts), so a caller can set the commit aside and go on to
# the next (tools/durable.sh). Anything else exits
# non-zero (1, 2) with git's own words on stderr, or, where git had none, a line
# saying how it ended (exit code, signal, timeout). A git killed by a signal is
# tried again, as a lost race is. The one conflict settled instead of refused is a
# promotion racing a re-read of its clues-only file (modify/delete on
# clues_only/X.json): tools/resolve_promotion_conflict.py keeps the promoted
# puzzle, drops the clues-only copy, and carries the re-read's clue text in
# where the filed clue was never corrected. Another is a conflict made only of
# puzzles/*.blog sidecars (cached blog pages): origin's copy is kept.
set -uo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/yield_cpu.sh"
CONFLICT=3
# Commits are Paul's. HOME may carry no git identity (the desktop's does not), and
# commit-tree dies "Committer identity unknown" without one: default it, keep any set.
export GIT_COMMITTER_NAME="${GIT_COMMITTER_NAME:-Paul Tarjan}"
export GIT_COMMITTER_EMAIL="${GIT_COMMITTER_EMAIL:-github@paulisageek.com}"
here="$(cd "$(dirname "$0")" && pwd)"
common=$(git rev-parse --path-format=absolute --git-common-dir) || exit 1
. "$here/push_store.sh"
BATCH_REF=refs/push-batch/tip
# The oldest master commit a commit of the waiting batch was made on (made_on).
BATCH_FROM=refs/push-batch/from
BATCH_SECS=${PUSH_BATCH_SECS:-$(git config --get ct.pushBatchSecs || echo 600)}
stamp="$common/push_batch.last"

# Pushers on this machine (burn, daily units, re-date batches) take turns from
# fetch to push: unserialised, a 100-commit batch starved a daily unit through
# all ten attempts (10-13). flock(2) via python, since macOS ships no flock(1);
# the lock rides on fd 9 and drops when this script exits.
take_lock() {
  exec 9>>"$common/push_puzzle_commit.lock"
  python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX)'
  # BATCH_REF is written only under fd 9, which a running git child holds too. So git's own lock file on
  # it is a killed git's here (12-17: a container restart left one, and no later commit could join the batch).
  rm -f "$common/$BATCH_REF.lock" "$common/$BATCH_FROM.lock"
}

# window_left: seconds until the next push may go (<= 0: now).
window_left() {
  [ -n "${PUSH_NOW:-}" ] && { echo 0; return; }
  echo $(( $(cat "$stamp" 2>/dev/null || echo 0) + BATCH_SECS - $(date +%s) ))
}

# make_commit <tree> <parent> <commit>: <commit>'s message and author on <tree>.
# commit-tree ignores commit.gpgsign, so a republished commit signs only when asked.
# Rows an old-layout commit merged into a ledger file since cut finer go to their own files first.
make_commit() {
  local sign=() tree="$1"
  if ! git diff-tree -r --quiet "$3^" "$3" -- tools/data/{source_clue_wrong,source_answer_wrong,blog_disagree}/; then
    tree=$(python3 "$here/legacy_table.py" --rehome "$3" "$1") || {
      echo "push_puzzle_commit: legacy_table.py --rehome failed for $(git log -1 --format=%s "$3")" >&2; return 1; }
  fi
  [ "$(git config --bool commit.gpgsign)" = true ] && sign=(-S)
  git log -1 --format=%B "$3" |
    GIT_AUTHOR_NAME=$(git log -1 --format=%an "$3") \
    GIT_AUTHOR_EMAIL=$(git log -1 --format=%ae "$3") \
    GIT_AUTHOR_DATE=$(git log -1 --format=%aD "$3") \
    git commit-tree "${sign[@]}" "$tree" -p "$2"
  local rc=$?
  [ "$rc" = 0 ] || echo "push_puzzle_commit: git commit-tree for $(git log -1 --format=%s "$3") $(how_it_ended "$rc")" >&2
  return "$rc"
}

# hold_drops <parent> <onto> <commit> <tree>: a puzzle <commit> deletes stays while the original that should credit it
# is not in <tree> (tools/drop_credit.py). HELD_TREE is what may go out. 0: <tree> as it is; 3: something is held,
# HELD_TREE empty when that is all the commit had; 1: the check failed.
hold_drops() {
  HELD_TREE=$4
  [ -n "$(git diff-tree -r --no-renames --diff-filter=D --name-only "$1" "$3" -- puzzles)" ] || return 0
  local t rc
  t=$(python3 "$here/drop_credit.py" "$@"); rc=$?
  [ "$rc" = 3 ] && { HELD_TREE=""; return 3; }
  [ "$rc" = 0 ] || { echo "push_puzzle_commit: drop_credit.py $(how_it_ended "$rc")" >&2; return 1; }
  [ "$t" = "$4" ] && return 0
  HELD_TREE=$t
  return 3
}

# without_filed <parent> <onto> <commit> <tree>: <tree> without the clues-only copies <commit> adds of puzzles filed
# since its tree was made (tools/drop_clues_only_twin.py --replayed): they conflict with nothing.
without_filed() {
  local named twins=()
  [ -n "$(git diff-tree -r --no-renames --diff-filter=A --name-only "$1" "$3" -- clues_only)" ] || { echo "$4"; return 0; }
  named=$(python3 "$here/drop_clues_only_twin.py" --replayed "$1" "$3" "$4") || {
    echo "push_puzzle_commit: drop_clues_only_twin.py --replayed failed for $(git log -1 --format=%s "$3")" >&2; return 1; }
  [ -n "$named" ] || { echo "$4"; return 0; }
  mapfile -t twins <<<"$named"
  echo "push_puzzle_commit: left out ${twins[*]} of $(git log -1 --format=%s "$3"): the puzzle is filed" >&2
  onto_side "$4" "$2" "${twins[@]}"
}

# batch_commit <parent> <prev> <commit, followed> <tree> <commit>: the batch's tip with <commit> replayed as <tree>.
batch_commit() {
  local tree
  tree=$(without_filed "$1" "$2" "$3" "$4") || return 1
  hold_drops "$1" "$2" "$3" "$tree"
  [ $? = 1 ] && return 1
  if [ -z "$HELD_TREE" ] || [ "$HELD_TREE" = "$(git rev-parse "$2^{tree}")" ]; then echo "$2"; return 0; fi
  make_commit "$HELD_TREE" "$2" "$5"
}

# followed <parent> <onto> <commit>: the "parent commit" to merge onto <onto>: themselves, or, where the commit edits a
# puzzle <onto> has moved, stand-ins holding it at its new path (tools/follow_renames.py). Every merge here is with git's
# rename guess off (-X no-renames): a guess paired one puzzle with another and merged its hints into it (12-27).
followed() {
  [ -f "$here/follow_renames.py" ] && python3 "$here/follow_renames.py" "$1" "$2" "$3" && return 0
  echo "$1 $3"
}

# onto_for <base>: what to build on, the batch when one waits, else <base>
# (origin/master). A batch origin moved under is replayed onto <base> first.
onto_for() {
  local base="$1" tip old c t prev rc cpaths p m
  tip=$(git rev-parse -q --verify "$BATCH_REF") || { echo "$base"; return 0; }
  if git merge-base --is-ancestor "$base" "$tip"; then echo "$tip"; return 0; fi
  old=$(git merge-base "$base" "$tip") || return 1
  if prev=$(moved "$old" "$base" "$tip"); then
    # Nothing was left out of it, so the batch is this from now on, and a later run starts from here.
    [ "$prev" = "$base" ] || git update-ref "$BATCH_REF" "$prev" "$tip" || return 1
    echo "$prev"; return 0
  fi
  prev=$base
  for c in $(git rev-list --reverse "$old..$tip"); do
    read -r p m <<<"$(followed "$c^" "$prev" "$c")"
    t=$(git merge-tree --write-tree -X no-renames --merge-base "$p" "$prev" "$m" 2>/dev/null); rc=$?
    if [ "$rc" = 0 ]; then
      [ "$t" = "$(git rev-parse "$prev^{tree}")" ] && continue
      prev=$(batch_commit "$p" "$prev" "$m" "$t" "$c") || return 1
    elif [ "$rc" != 1 ]; then
      # Not a conflict (1) but git failing, so not parked as one.
      echo "push_puzzle_commit: git merge-tree replaying batched $(git log -1 --format=%s "$c") $(how_it_ended "$rc")" >&2
      return 1
    elif mapfile -t cpaths < <(conflict_paths "$t") &&
         settle_conflict "$p" "$prev" "$m" "$(printf '%s\n' "$t" | head -1)" "${cpaths[@]}"; then
      t=$SETTLED_TREE
      [ "$t" = "$(git rev-parse "$prev^{tree}")" ] && continue
      prev=$(batch_commit "$p" "$prev" "$m" "$t" "$c") || return 1
    else
      # Its puzzles that do not conflict are published, as a lone commit's are (12-07: 30 of 33 puzzles were
      # parked with 3 an annotation had reached first).
      if t=$(parent="$p" commit="$m" partial_replay "$REST_CTREE" "$prev" "${REST_PATHS[@]}") &&
         [ "$t" != "$(git rev-parse "$prev^{tree}")" ]; then
        prev=$(batch_commit "$p" "$prev" "$m" "$t" "$c") || return 1
        echo "push_puzzle_commit: batched $(git log -1 --format=%s "$c") kept without: ${REST_PATHS[*]}" >&2
      fi
      # onto_for runs inside $(...): anything printed on stdout would be taken for the tree.
      set_aside "$c" "${REST_PATHS[@]}" >&2 || return 1
    fi
  done
  echo "$prev"
}

# moved <old> <new> <tip>: the commits <old>..<tip> on the newer master commit <new>, where they need none of the settling
# below (tools/replay_apart.py).
moved() {
  [ -f "$here/replay_apart.py" ] && python3 "$here/replay_apart.py" "$@"
}

# again <base>: $sha becomes the last try's commits, moved to <base>. Fails where they need the whole replay, and before
# the first try.
LAST_BASE="" LAST_SHA=""
again() {
  [ -n "$LAST_SHA" ] || return 1
  if [ "$1" = "$LAST_BASE" ]; then sha=$LAST_SHA; else sha=$(moved "$LAST_BASE" "$1" "$LAST_SHA"); fi
}

# set_aside <commit> <path>...: keep a commit whose change to <path>... does not go onto master, and tell the room,
# once for a commit and the copies of it a batch replayed (one author date and subject).
set_aside() {
  local c="$1" subject told who
  shift
  subject=$(git log -1 --format=%s "$c")
  told=$(git for-each-ref --format='%(authordate:unix) %(subject)' refs/push-batch/conflicts/)
  git update-ref "refs/push-batch/conflicts/$c" "$c" || return 1
  echo "push_puzzle_commit: set aside \"$subject\", which conflicts with origin/master in $*; kept as refs/push-batch/conflicts/$c"
  grep -xF "$(git for-each-ref --format='%(authordate:unix) %(subject)' "refs/push-batch/conflicts/$c")" >/dev/null <<<"$told" && return 0
  who=$(printf '%s\n' "$@" | sed -n 's#^puzzles/.*/\([^/]*\)\.json$#\1#p' | paste -sd' ' -)
  ( . "$here/alert.sh" && alert "push_puzzle_commit: ${who:-\"$subject\"} is not all published: \"$subject\" conflicts with origin/master in $*. The rest goes on without it. Kept as refs/push-batch/conflicts/$c; replay it by hand: tools/push_puzzle_commit.sh $c" ) 2>/dev/null || true
}

# onto_side <conflicted tree> <onto> <path>...: the conflicted tree with each <path> as <onto> has it.
onto_side() {
  local ctree="$1" onto="$2" p entry idx
  shift 2
  idx="$(mktemp -d)/index"
  GIT_INDEX_FILE=$idx git read-tree "$ctree" || return 1
  for p in "$@"; do
    entry=$(git ls-tree "$onto" -- "$p" | awk '{print $1 "," $3}')
    if [ -n "$entry" ]; then GIT_INDEX_FILE=$idx git update-index --add --cacheinfo "$entry,$p" || return 1
    else GIT_INDEX_FILE=$idx git update-index --force-remove -- "$p" || return 1; fi
  done
  GIT_INDEX_FILE=$idx git write-tree
}

# legacy_queue_resolve <conflicted tree> <onto> <path>...: the conflicted tree
# with tools/data/shape_reannotate.json taken as <onto> has it (gone), when
# <onto> no longer has that file and it is among the conflicted paths. The
# repair queue moved to tools/data/shape_reannotate/<shard>.json (12-03); a
# burn commit made in a tree from before the move still edits the one file,
# a modify/delete conflict on every replay. Master's side is kept, as
# blog_resolve keeps origin's: the rows it drops were tried-marks only, so at
# worst a clue is tried once more. Fails (nothing printed) otherwise.
LEGACY_QUEUE=tools/data/shape_reannotate.json
legacy_queue_resolve() {
  local ctree="$1" base="$2" p hit="" idx
  shift 2
  for p in "$@"; do [ "$p" = "$LEGACY_QUEUE" ] && hit=1; done
  [ -n "$hit" ] || return 1
  [ -z "$(git ls-tree "$base" -- "$LEGACY_QUEUE")" ] || return 1
  idx="$(mktemp -d)/index"
  GIT_INDEX_FILE=$idx git read-tree "$ctree" || return 1
  GIT_INDEX_FILE=$idx git update-index --force-remove -- "$LEGACY_QUEUE" || return 1
  GIT_INDEX_FILE=$idx git write-tree
}

# queue_shard_resolve <conflicted tree> <onto> <commit> <path>...: the conflicted tree with each conflicted
# repair-queue shard that one side deleted taken as <onto> has it. A shard goes with its last row, so a commit
# that empties one another push adds rows to (or the reverse) is a modify/delete conflict no merge driver sees
# (12-08 telegraph-06). <onto>'s side for the reason above. Prints the tree, then the settled paths, one per
# line; fails when there are none.
queue_shard_resolve() {
  local ctree="$1" onto="$2" commit="$3" p hits=()
  shift 3
  for p in "$@"; do
    case "$p" in tools/data/shape_reannotate/*.json) ;; *) continue ;; esac
    [ -n "$(git ls-tree "$onto" -- "$p")" ] && [ -n "$(git ls-tree "$commit" -- "$p")" ] && continue
    hits+=("$p")
  done
  [ "${#hits[@]}" -gt 0 ] || return 1
  onto_side "$ctree" "$onto" "${hits[@]}" || return 1
  printf '%s\n' "${hits[@]}"
}

# conflict_paths <merge-tree output>: its conflicted paths, one per line.
conflict_paths() {
  printf '%s\n' "$1" | sed -n '2,/^$/p' | grep $'\t' | cut -f2 | sort -u
}

# schedule_flush: start the detached flusher (a no-op when one is waiting).
schedule_flush() {
  [ "${PUSH_BATCH_FLUSHER:-1}" = 0 ] && return 0
  local run=(nohup)
  command -v setsid >/dev/null && run=(setsid nohup)
  # Nothing between here and the flusher may keep fd 9 (the push lock) open,
  # or the flusher waits on it forever.
  ( exec 9>&- 8>&- 7>&-
    # The main checkout, not its .git: git's safe.directory lists the checkout,
    # and from inside .git it refuses ("dubious ownership") on this box.
    cd "$common/.." || exit 1
    "${run[@]}" bash "$here/push_puzzle_commit.sh" --flush >>"$common/push_batch.log" 2>&1 </dev/null & )
}

# made_on [<rev>]: the older of <rev> and BATCH_FROM, the master commits a push's commits were made on. A replayed
# commit's parent no longer says it, and what master has filed since is what tools/push_fold.py compares it with.
made_on() {
  local from
  from=$(git rev-parse -q --verify "$BATCH_FROM") || { echo "${1:-}"; return 0; }
  if [ -n "${1:-}" ] && [ "$(git log -1 --format=%ct "$1")" -lt "$(git log -1 --format=%ct "$from")" ]; then echo "$1"; else echo "$from"; fi
}

# drop_batch: the batch is out, or empty.
drop_batch() {
  git update-ref -d "$BATCH_REF" 2>/dev/null
  git update-ref -d "$BATCH_FROM" 2>/dev/null
}

# new_record: forget what the checks of the push before found (tools/push_record.py). Each change is asked by the code
# of its own time, and a flusher outlives many.
export CT_PUSH_RECORD=""   # not the folder of the push this one was started from, which takes it away
new_record() {
  GONE_ROUND=""
  [ -d "$CT_PUSH_RECORD" ] || { CT_PUSH_RECORD=$(mktemp -d) && trap 'rm -rf "$CT_PUSH_RECORD"' EXIT; } || return 0
  rm -f "$CT_PUSH_RECORD"/{known,phase}
}

# answered: how many puzzles this push's checks have an answer for.
# Succeeds before the first answer too, where there is no file yet: ask() loops on it.
answered() { { cat "$CT_PUSH_RECORD/known" 2>/dev/null || true; } | wc -l | tr -d ' '; }

# run_check <a check of tools/> <its args>: it, for CT_ROWS_TIMEOUT seconds at most. It may outlive this script
# (yield_cpu.own_share), so it gets none of its locks.
CHECK_SECS=${CT_ROWS_TIMEOUT:-120}
run_check() {
  local cut=()
  ! command -v timeout >/dev/null 2>&1 || cut=(timeout -k 10 "$CHECK_SECS")
  GIT_AUTHOR_NAME="${GIT_AUTHOR_NAME:-$GIT_COMMITTER_NAME}" GIT_AUTHOR_EMAIL="${GIT_AUTHOR_EMAIL:-$GIT_COMMITTER_EMAIL}" \
    "${cut[@]}" python3 "$here/$1" "${@:2}" 9>&- 8>&- 7>&-
}

# ask <a check of tools/> <its args>: PUSH_SHA becomes the commit it answers with, ROW_REPORT gains what it held out.
# One that is cut off is asked on for as long as each ask answers for another puzzle: the limit is on standing still,
# not on the size of the push. One that stands still, or fails, is asked for all but the puzzles still unanswered.
ask() {
  local out rc before
  while before=$(answered); do
    out=$(run_check "$@"); rc=$?
    [ "$rc" = 124 ] || [ "$rc" = 137 ] || break
    echo "push_puzzle_commit: $1 $(how_it_ended "$rc" "$CHECK_SECS") in $(cat "$CT_PUSH_RECORD/phase" 2>/dev/null || echo "its start"), $(answered) puzzle(s) answered" >&2
    [ "$(answered)" -gt "$before" ] || break
  done
  if ! answer_of "$rc" "$out" && [ "$1 $2" = "push_checks.py --hold" ]; then
    echo "push_puzzle_commit: $1 $(how_it_ended "$rc" "$CHECK_SECS"); asking all of it but the puzzles the validator has not answered for" >&2
    out=$(run_check push_checks.py --quick "${@:3}"); rc=$?
  fi
  if ! answer_of "$rc" "$out"; then
    echo "push_puzzle_commit: $1 $(how_it_ended "$rc" "$CHECK_SECS"); pushing it unchecked" >&2
    return 0
  fi
  PUSH_SHA=$(head -n 1 <<<"$out")
  ROW_REPORT=$(printf '%s\n%s\n' "$ROW_REPORT" "$(sed 1d <<<"$out")" | sed '/^$/d')
}

# answer_of <rc> <out>: whether a check that ended so named a commit to push.
answer_of() {
  [ "$1" = 0 ] && git rev-parse -q --verify "$(head -n 1 <<<"$2")^{commit}" >/dev/null
}

# check_rows <sha> <base> [<since>]: the puzzles and correction rows <base>..<sha> answers
# for, folded with the copies of them pushed after <since> (tools/push_fold.py) and
# checked (tools/push_checks.py --hold) before it is pushed.
# Sets PUSH_SHA to what to push and ROW_REPORT to what was held out of it or
# going out wrong. Never fails: an unchecked push beats a stalled burn or filer.
# A push that lost the race comes back with the same change on a newer master. It is not asked again, even where a
# check ran out of time: what the checks put on top of it (a mend, a hold) is replayed onto the new commit and their
# report kept, so that only a fetch and a replay stand between it and its next push. The
# checks take longer than master stays still (12-29: 8 races lost in a row, then a push that went round for 40 minutes
# holding the lock). Only a change that files something has more to be asked, and only when master filed something
# meanwhile, which may be a copy of it (tools/push_fold.py) or its neighbour by date: that is asked of what arrived alone
# (arrived), and the whole again where it finds anything. The whole asked again is short: the validator's answers on
# the puzzles that are still the same are kept (tools/push_record.py).
ASKED_CHANGE="" ASKED_BASE="" ASKED_SHA="" ASKED_PUSH="" ASKED_REPORT=""
check_rows() {
  local change
  ASKED_IN_FULL=""
  change=$(git diff-tree -r --no-renames "$2" "$1") || { PUSH_SHA="$1" ROW_REPORT=""; return 0; }
  if [ -n "$ASKED_BASE" ] && [ "$change" = "$ASKED_CHANGE" ] && answer_again "$1"; then
    { files_puzzles "$2" "$1" && files_puzzles "$ASKED_BASE" "$2"; } || return 0
    if arrived "$2" "$PUSH_SHA" "$ASKED_BASE"; then
      ASKED_BASE=$2 ASKED_SHA=$1 ASKED_PUSH=$PUSH_SHA
      return 0
    fi
  fi
  PUSH_SHA="$1" ROW_REPORT="" ASKED_IN_FULL=1
  exec 7>&-   # nobody waits for a turn that is minutes away
  [ ! -f "$here/push_fold.py" ] || git diff-tree -r --quiet "$2" "$1" -- puzzles tools/data || ask push_fold.py "$2" "$1" "${3:-$2}"
  [ ! -f "$here/push_checks.py" ] || ask push_checks.py --hold "$2" "$PUSH_SHA"
  ASKED_CHANGE=$change ASKED_BASE=$2 ASKED_SHA=$1 ASKED_PUSH=$PUSH_SHA ASKED_REPORT=$ROW_REPORT
}

# arrived <base> <sha> <asked>: whether what master gained from <asked> to <base> leaves the checks' answer on <sha> as it
# was: no copy of a puzzle in it, no date, clues-only copy or correction row that says otherwise now.
arrived() {
  local check
  for check in push_fold.py push_checks.py; do
    [ ! -f "$here/$check" ] || run_check "$check" --arrived "$@" >&2 || return 1
  done
}

# answer_again <sha>: the checks' last answer, put on <sha>: the commits they added, replayed, and their report.
# Fails, so that they are asked, when one does not replay.
answer_again() {
  local added commits tree sha="$1"
  commits=$(git rev-list --reverse "$ASKED_SHA..$ASKED_PUSH") || return 1
  # A check that rewrote the commits (a banned picture taken out of one) is asked again: replaying would not take it out.
  [ "$ASKED_PUSH" = "$ASKED_SHA" ] ||
    { [ -n "$commits" ] && [ "$(git rev-parse "${commits%%$'\n'*}^")" = "$ASKED_SHA" ]; } || return 1
  for added in $commits; do
    tree=$(git merge-tree --write-tree -X no-renames --merge-base "$added^" "$sha" "$added") || return 1
    sha=$(git log -1 --format=%B "$added" | git commit-tree "$tree" -p "$sha") || return 1
  done
  PUSH_SHA=$sha ROW_REPORT=$ASKED_REPORT
}

# files_puzzles <from> <to>: whether <to> has a puzzle file <from> lacks.
files_puzzles() {
  [ -n "$(git diff-tree -r --no-renames --diff-filter=A --name-only "$1" "$2" -- puzzles)" ]
}

# report_rows <sha>: once the push is out, say what check_rows found. What was held
# is still in <sha>, which refs/push-held/<sha> keeps.
report_rows() {
  [ -n "$ROW_REPORT" ] || return 0
  local kept="" count shown
  if [ "$PUSH_SHA" != "$1" ] && git update-ref "refs/push-held/$1" "$1"; then
    kept=" What was held is in refs/push-held/$1; the rest went out."
  fi
  printf 'push_puzzle_commit: puzzles or correction rows that would turn CI red.%s\n%s\n' "$kept" "$ROW_REPORT" >&2
  count=$(wc -l <<<"$ROW_REPORT")
  shown=$(head -n 10 <<<"$ROW_REPORT")
  [ "$count" -le 10 ] || shown="$shown
and $((count - 10)) more, in the pusher's log"
  ( . "$here/alert.sh" && ALERT_KEY="push-rows $ROW_REPORT" alert "push_puzzle_commit: puzzles or correction rows that would turn CI red.$kept A \"held:\" one was left off master: add it again once fixed. An \"on master:\" row was pushed, and CI stays red until the row or the file is fixed.
$shown" ) >&2 9>&- || true
}

# publish <sha> <base> [<the master commit its newest commit was made on>]: push <sha> if the window is open, else hold it as the
# batch. 0: pushed or held; 2: lost a race, fetch and rebuild; 1: failed.
publish() {
  local sha="$1" base="$2" since out left with=()
  since=$(made_on "${3:-}")
  if [ -n "${PUSH_WITH:-}" ]; then
    local new branch old
    read -r new branch old <<<"$PUSH_WITH"
    [ "$sha" != "$base" ] || return 1
    with=(--atomic "--force-with-lease=refs/heads/$branch:$old" "$new:refs/heads/$branch")
  elif [ "$sha" = "$base" ]; then drop_batch; return 0; fi
  left=$(window_left)
  if [ "$left" -gt 0 ]; then
    [ -z "$since" ] || git update-ref "$BATCH_FROM" "$since" || return 1
    git update-ref "$BATCH_REF" "$sha" || return 1
    echo "push_puzzle_commit: batched $(git rev-list --count "$base..$sha") commit(s); pushing in ${left}s" >&2
    schedule_flush
    return 0
  fi
  local rc seen started=$SECONDS
  LAST_BASE=$base LAST_SHA=$sha
  check_rows "$sha" "$base" "$since"
  lap; times="$times, checks $took"
  if [ -n "${PUSH_WITH:-}" ] && [ -n "$ROW_REPORT" ]; then
    printf 'push_puzzle_commit: not pushed, puzzles or correction rows that would turn CI red:\n%s\n' "$ROW_REPORT" >&2
    return 1
  fi
  # Once: the next ask is as short as it gets, and a try that may lose beats a fetch more.
  if [ -n "$ASKED_IN_FULL" ] && [ -z "$GONE_ROUND" ] && [ $((SECONDS - started)) -gt "${PUSH_STALE_SECS:-10}" ]; then
    GONE_ROUND=1
    echo "push_puzzle_commit: $times; checked, and taking master's newest before the push" >&2
    return 2
  fi
  seen=$(git rev-parse -q --verify refs/remotes/origin/master)
  out=$(net_git push -q --no-verify "${with[@]:0:2}" "$push_url" "$PUSH_SHA:refs/heads/master" "${with[@]:2}" 2>&1); rc=$?
  exec 7>&-
  lap; times="$times, push $took"
  if [ "$rc" = 0 ]; then
    echo "push_puzzle_commit: $times; pushed $(git rev-list --count "$base..$PUSH_SHA") commit(s)" >&2
    note_master "$PUSH_SHA" "$seen"
    date +%s >"$stamp"
    drop_batch
    report_rows "$sha"
    return 0
  fi
  git_failed "$rc" "$out" "git push to origin/master"
  # Killed by a signal, the push may or may not have landed: the rebuild
  # against a fresh fetch finds out ("origin/master already has").
  if [ "$rc" -gt 128 ] || cut_off_once "$rc"; then echo "push_puzzle_commit: trying again" >&2; return 2; fi
  if [ -n "${PUSH_WITH:-}" ] && grep "stale info" >/dev/null <<<"$out"; then return 1; fi
  if ref_refused "$out"; then clear_ref_locks
  else printf '%s' "$out" | grep -E "rejected|fetch first|non-fast-forward" >/dev/null || return 1; fi
  echo "push_puzzle_commit: $times; origin/master moved under us, rebuilding" >&2
  return 2
}

# net_git <args...>: git, cut off after CT_NET_TIMEOUT seconds (300: on a loaded machine a good push took over 120, 12-29): a stalled ssh to
# github.com (10-23) would hold the checkpoint, and the job's move to master, for good.
# Cut off (124) is tried once more (cut_off_once), then failed, and the commit goes with the next checkpoint.
net_git() {
  CUTOFF="${CT_NET_TIMEOUT:-300}" remote "$@"
}

# cut_off_once <rc>: whether <rc> is a git cut off by net_git, for the first time in this run. A loaded machine can be
# slow once (12-29); a github.com that does not answer would hold the push lock through ten tries.
CUT_OFF=0
cut_off_once() {
  [ "$1" = 124 ] || return 1
  CUT_OFF=$((CUT_OFF + 1))
  [ "$CUT_OFF" = 1 ]
}

# how_it_ended <rc> [<its limit>]: "timed out after 120s", "was killed by SIGBUS (exit 135)"
# or "exited 1", for a message about a git (limit CT_NET_TIMEOUT) or a check that failed.
how_it_ended() {
  if [ "$1" = 124 ]; then echo "timed out after ${2:-${CT_NET_TIMEOUT:-300}}s"
  elif [ "$1" -gt 128 ]; then echo "was killed by SIG$(kill -l "$(($1 - 128))" 2>/dev/null || echo "?") (exit $1)"
  else echo "exited $1"; fi
}

# git_failed <rc> <out> <what>: print git's own words, or, when it had none,
# one line saying how <what> ended. Every failure leaves a reason in the log:
# 10-31 the burn's fetches failed wordless, fast, seven times in a night, and
# all the log got was an empty line before "could not push". A git killed by
# a signal says nothing (10-17: a commit died of SIGBUS, a pack repacked under
# its mmap by a gc in a sibling worktree of the shared object store).
# A signal or a timeout is named even when there was output: the shell's own
# "Bus error" line can land in $out (CI 10-31), which says nothing of which git.
git_failed() {
  if [ -z "$2" ]; then echo "push_puzzle_commit: $3 $(how_it_ended "$1") and said nothing" >&2; return; fi
  printf '%s\n' "$2" >&2
  if [ "$1" -gt 128 ] || [ "$1" = 124 ]; then echo "push_puzzle_commit: $3 $(how_it_ended "$1")" >&2; fi
}

# fetch_base: fetch origin/master into $base; 0 ok, 2 try again (lost a ref
# race, or git was killed by a signal or cut off once), 1 failed.
fetch_base() {
  local out rc seen onto
  # A second try is made in turn with the clone's other pushers (push_checked.sh), who would make it late again.
  [ -z "$LAST_SHA" ] || take_turn 7
  lap
  if [ -n "$own" ]; then
    seen=$(git rev-parse -q --verify refs/remotes/origin/master)
    out=$(CUTOFF="${CT_NET_TIMEOUT:-300}" fetch_master 2>&1); rc=$?
  else
    out=$(net_git fetch -q origin master 2>&1); rc=$?
  fi
  lap; times="fetch $took"
  if [ "$rc" != 0 ]; then
    exec 7>&-
    git_failed "$rc" "$out" "git fetch origin master"
    ref_refused "$out" && { clear_ref_locks; return 2; }
    [ "$rc" -gt 128 ] && return 2
    cut_off_once "$rc" && return 2
    return 1
  fi
  if [ -n "$own" ]; then
    base=$(remote rev-parse --verify refs/heads/master) || return 1
    note_master "$base" "$seen"
  else
    base=$(git rev-parse origin/master)
  fi
}

# flush_once: under the lock, push the batch (or hold it again if another
# push just went). 0 done, 1 failed.
flush_once() {
  local attempt rc onto sha
  take_lock
  new_record
  LAST_BASE="" LAST_SHA=""
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    fetch_base; rc=$?
    [ $rc = 1 ] && break
    [ $rc = 2 ] && { sleep "$attempt"; continue; }
    if again "$base"; then onto=$sha; else onto=$(onto_for "$base") || break; fi
    lap; times="$times, replay $took"
    publish "$onto" "$base"; rc=$?
    [ $rc = 0 ] && { exec 9>&- 7>&-; return 0; }
    [ $rc = 1 ] && break
    sleep "$((RANDOM % 3 + 1))"
  done
  exec 9>&- 7>&-
  return 1
}

# The flusher: one at a time (fd 8). Sleeps until the window opens, pushes,
# and goes round while a batch waits. Re-checks after letting go of its lock,
# so a commit batched as it exits always finds a flusher.
flush() {
  local fails=0 left
  while :; do
    exec 8>>"$common/push_batch_flush.lock"
    python3 -c 'import fcntl; fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)' 2>/dev/null || exit 0
    while git rev-parse -q --verify "$BATCH_REF" >/dev/null; do
      left=$(window_left)
      [ "$left" -gt 0 ] && { sleep "$left"; continue; }
      if flush_once; then fails=0; continue; fi
      fails=$((fails + 1))
      [ "$fails" = 10 ] && { ( . "$here/alert.sh" && alert "push_puzzle_commit --flush has failed 10 times in a row to push the batch at $BATCH_REF ($(git rev-list --count origin/master.."$BATCH_REF") commits wait); see $common/push_batch.log" ) || true; }
      sleep 60
    done
    exec 8>&-
    git rev-parse -q --verify "$BATCH_REF" >/dev/null || exit 0
  done
}

# partial_replay <conflicted tree> <onto> <path>...: <onto>'s tree with the
# clean merges of the conflicted tree and the conflicted paths left as <onto>
# has them. Only for a commit of two or more puzzle files whose conflicts are
# all puzzle files too; fails (nothing printed) otherwise.
partial_replay() {
  local ctree="$1" base="$2" p
  shift 2
  for p in "$@"; do
    case "$p" in puzzles/*.json) ;; *) return 1 ;; esac
  done
  [ "$(git diff-tree --no-commit-id --name-only -r "$parent" "$commit" -- 'puzzles/*.json' | wc -l)" -ge 2 ] || return 1
  # The left-out puzzles' rows of tools/data/ are left out with them.
  ctree=$(onto_side "$ctree" "$base" "$@") || return 1
  python3 "$here/reapply_annotation.py" --origin-rows "$parent" "$base" "$commit" "$ctree" "$@"
}

# blog_resolve <conflicted tree> <onto> <path>...: <onto>'s tree with the
# conflicted-tree's clean merges and every conflicted path taken as <onto> (the
# batch or origin/master) has it. A .blog sidecar is a cached copy of a blog
# page, so either side is as good as the other; origin's is kept because it was
# fetched by whoever pushed first and replaying ours would only re-cache the
# same page (11-05: the daily fetch and blog-facts both added telegraph-31388
# and toughie-3786). Fails (nothing printed) when any path is not a .blog.
blog_resolve() {
  local ctree="$1" base="$2" p
  shift 2
  [ "$#" -gt 0 ] || return 1
  for p in "$@"; do
    case "$p" in puzzles/*.blog) ;; *) return 1 ;; esac
  done
  onto_side "$ctree" "$base" "$@"
}

# settle_conflict <parent> <onto> <commit> <conflicted tree> <path>...: the
# one list of resolvers for a commit whose replay onto <onto> conflicts, used
# for a lone commit (main loop) and for each commit of a waiting batch
# (onto_for), so a batched commit is settled as a lone one is. In order: the
# legacy queue's removal, a queue shard one side emptied, what master already holds (already_landed.py), resolve_promotion_conflict.py, reapply_annotation.py,
# blog_resolve. Succeeds with the settled tree in SETTLED_TREE; fails with what
# the legacy step left in REST_CTREE and REST_PATHS (for partial_replay). Not
# to be run in a subshell, which would lose those.
settle_conflict() {
  local parent="$1" onto="$2" commit="$3" settled legacy=()
  REST_CTREE="$4"
  shift 4
  REST_PATHS=("$@")
  # A commit from before the queue's move editing its old one file, which
  # origin removed: origin's side, and the rest goes on to the resolvers.
  if settled=$(legacy_queue_resolve "$REST_CTREE" "$onto" "${REST_PATHS[@]}"); then
    echo "push_puzzle_commit: kept origin/master's removal of $LEGACY_QUEUE in $(git log -1 --format=%s "$commit")" >&2
    REST_CTREE=$settled
    mapfile -t REST_PATHS < <(printf '%s\n' "${REST_PATHS[@]}" | grep -vx "$LEGACY_QUEUE")
  fi
  # A queue shard one side emptied (deleted) and the other changed: origin's side.
  if settled=$(queue_shard_resolve "$REST_CTREE" "$onto" "$commit" "${REST_PATHS[@]}"); then
    echo "push_puzzle_commit: kept origin/master's side of $(sed 1d <<<"$settled" | tr '\n' ' ')in $(git log -1 --format=%s "$commit")" >&2
    REST_CTREE=$(head -1 <<<"$settled")
    mapfile -t REST_PATHS < <(printf '%s\n' "${REST_PATHS[@]}" | grep -vxF "$(sed 1d <<<"$settled")")
  fi
  # A commit from before a ledger was sharded (source_answer_wrong, 12-07) editing its one file, which
  # origin removed, or editing a shard since cut finer: its rows are folded into the shards, none are lost
  # (tools/legacy_table.py).
  local f
  while IFS= read -r f; do
    [ -n "$(git ls-tree "$onto" -- "$f")" ] || legacy+=("$f")
  done < <(printf '%s\n' "${REST_PATHS[@]}" | grep -E '^tools/data/([a-z_]+|(source_clue_wrong|source_answer_wrong|blog_disagree)/[a-z0-9-]+)\.json$')
  if [ "${#legacy[@]}" -gt 0 ] &&
     settled=$(python3 "$here/legacy_table.py" "$parent" "$commit" "$REST_CTREE" "${legacy[@]}"); then
    echo "push_puzzle_commit: folded ${legacy[*]} of $(git log -1 --format=%s "$commit") into its shards" >&2
    REST_CTREE=$settled
    mapfile -t REST_PATHS < <(printf '%s\n' "${REST_PATHS[@]}" | grep -vxF "$(printf '%s\n' "${legacy[@]}")")
  fi
  # A path whose change master already holds, or held before something newer: master's side, and with a puzzle its
  # rows of tools/data/, which the merge gave to the replayed side.
  local lacking held=() pids=()
  if [ "${#REST_PATHS[@]}" -gt 0 ] &&
     lacking=$(python3 "$here/already_landed.py" "$parent" "$onto" "$commit" "" "${REST_PATHS[@]}"); then
    mapfile -t held < <(comm -23 <(printf '%s\n' "${REST_PATHS[@]}" | LC_ALL=C sort) <(printf '%s\n' "$lacking" | LC_ALL=C sort))
    mapfile -t pids < <(printf '%s\n' "${held[@]}" | grep '^puzzles/.*\.json$')
    if [ "${#held[@]}" -gt 0 ] && settled=$(onto_side "$REST_CTREE" "$onto" "${held[@]}") &&
       { [ "${#pids[@]}" = 0 ] ||
         settled=$(python3 "$here/reapply_annotation.py" --origin-rows "$parent" "$onto" "$commit" "$settled" "${pids[@]}"); }; then
      echo "push_puzzle_commit: origin/master already has ${held[*]} of $(git log -1 --format=%s "$commit")" >&2
      REST_CTREE=$settled
      mapfile -t REST_PATHS < <(printf '%s' "$lacking")
    fi
  fi
  if [ "${#REST_PATHS[@]}" = 0 ]; then
    SETTLED_TREE=$REST_CTREE; return 0
  # A promotion racing a re-read of the same clues-only file (one side
  # deletes clues_only/X.json, the other re-writes it) is settled by
  # keeping the promoted puzzle.
  elif settled=$(python3 "$here/resolve_promotion_conflict.py" \
       "$parent" "$onto" "$commit" "$REST_CTREE" "${REST_PATHS[@]}"); then
    SETTLED_TREE=$settled; return 0
  # Origin changed other fields of the same puzzle (a re-date, a setter,
  # a re-read clue): the commit's annotation goes onto origin's file.
  elif settled=$(python3 "$here/reapply_annotation.py" \
       "$parent" "$onto" "$commit" "$REST_CTREE" "${REST_PATHS[@]}"); then
    SETTLED_TREE=$settled; return 0
  # Only .blog sidecars collided (cached blog pages): origin's copy stands.
  elif settled=$(blog_resolve "$REST_CTREE" "$onto" "${REST_PATHS[@]}"); then
    echo "push_puzzle_commit: kept origin/master's copy of ${REST_PATHS[*]}" >&2
    SETTLED_TREE=$settled; return 0
  fi
  return 1
}

# Below every function: --flush replays the batch too, and needs settle_conflict.
case "${1:-}" in
  --flush) open_store || exit 1; flush; exit 0 ;;
  --sync-target)
    tip=$(git rev-parse -q --verify "$BATCH_REF") && git merge-base --is-ancestor origin/master "$tip" &&
      { echo "$tip"; exit 0; }
    git rev-parse origin/master; exit $? ;;
  --set-aside)
    # What of it is not on master, or on the batch that waits; nothing left is nothing to keep. A file as <tip>
    # leaves it was taken over by a later commit of the same line, which is out.
    c=$(git rev-parse --verify -q "$2^{commit}") || exit 2
    onto=$(bash "$here/push_puzzle_commit.sh" --sync-target) || exit 1
    mapfile -t changed < <(git diff-tree -r --no-renames --no-commit-id --name-only "$c")
    lacking=$(python3 "$here/already_landed.py" "$c^" "$onto" "$c" "${3:-}" "${changed[@]}") || exit 1
    [ -n "$lacking" ] || { echo "push_puzzle_commit: origin/master already has $(git log -1 --format=%s "$c")" >&2; exit 0; }
    mapfile -t changed <<<"$lacking"
    set_aside "$c" "${changed[@]}" >&2
    exit $? ;;
  --run)
    # Every commit HEAD has that origin/master lacks, each published as above, oldest first, so one that cannot go
    # never holds back the rest. 0: all are out or batched; 3: something was left out; 1: a push failed.
    open_store || exit 1
    fetch_base
    run_rc=0
    for c in $(git cherry origin/master HEAD | sed -n 's/^+ //p'); do
      bash "$here/push_puzzle_commit.sh" "$c"
      case $? in
        0) ;;
        "$CONFLICT") [ "$run_rc" = 1 ] || run_rc=$CONFLICT ;;
        *) run_rc=1 ;;
      esac
    done
    exit "$run_rc" ;;
esac

open_store || exit 1
take_lock
new_record

commit=$(git rev-parse --verify -q "${1:-HEAD}^{commit}") || {
  echo "push_puzzle_commit: no such commit: ${1:-HEAD}" >&2; exit 2; }
parent=$(git rev-parse --verify -q "$commit^") || {
  echo "push_puzzle_commit: $commit has no parent to diff against" >&2; exit 2; }

# out <sha>: publish it, and leave when it is out, or cannot go.
out() {
  lap; times="$times, replay $took"
  publish "$1" "$base" "$made"; rc=$?
  if [ $rc = 0 ]; then
    [ "$final" != 0 ] || git update-ref -d "refs/push-batch/conflicts/$commit"
    exit "$final"
  fi
  [ $rc = 1 ] && exit 1
  echo "push_puzzle_commit: attempt $attempt did not go out" >&2
  sleep "$((RANDOM % 3 + 1))"
}

final=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  fetch_base; rc=$?
  [ $rc = 1 ] && exit 1
  [ $rc = 2 ] && { sleep "$attempt"; continue; }
  if again "$base"; then out "$sha"; continue; fi
  final=0 made=$(git merge-base "$parent" "$base")
  # The batch waiting to push, when there is one, else origin/master: the
  # commit replays onto that, so it conflicts now rather than at the flush.
  onto=$(onto_for "$base") || exit 1
  # Already waiting in the batch, as itself or as the copy replayed when origin moved. Asked by
  # patch, not by tree: a reopen and the annotation that puts the clue back undo each other, so
  # each replays cleanly again, and every sync doubled the pair (12-08: times-1914, 8 of each).
  if [ "$onto" != "$base" ] && { git merge-base --is-ancestor "$commit" "$onto" ||
       git cherry "$onto" "$commit" "$parent" | grep '^- ' >/dev/null; }; then
    tree=$(git rev-parse "$onto^{tree}"); rc=0
  else
    read -r from change <<<"$(followed "$parent" "$onto" "$commit")"
    tree=$(git merge-tree --write-tree -X no-renames --merge-base "$from" "$onto" "$change"); rc=$?
  fi
  case $rc in
    0) ;;
    1) # A promotion racing a re-read of the same clues-only file (one side
       # deletes clues_only/X.json, the other re-writes it) is settled by
       # keeping the promoted puzzle; anything else is refused as before.
       mapfile -t paths < <(conflict_paths "$tree")
       if settle_conflict "$from" "$onto" "$change" "$(printf '%s\n' "$tree" | head -1)" "${paths[@]}"; then
         tree=$SETTLED_TREE
       else
         echo "push_puzzle_commit: $(git log -1 --format=%s "$commit") conflicts with origin/master:" >&2
         printf '%s\n' "$tree" | tail -n +2 >&2
         # A batch commit (several puzzles, one "Annotate N puzzles: ..."): the
         # puzzles that do not conflict are published anyway, and the conflicted
         # ones keep the commit failing (CONFLICT) as a lone one would, so one
         # bad puzzle never holds the rest of its batch back.
         [ -z "${PUSH_WITH:-}" ] || exit "$CONFLICT"
         ctree=$REST_CTREE; paths=("${REST_PATHS[@]}")
         partial_tree=$(parent="$from" commit="$change" partial_replay "$ctree" "$onto" "${paths[@]}") || exit "$CONFLICT"
         if [ "$partial_tree" = "$(git rev-parse "$onto^{tree}")" ]; then exit "$CONFLICT"; fi
         echo "push_puzzle_commit: publishing the rest of the batch without: ${paths[*]}" >&2
         tree=$partial_tree
         final=$CONFLICT
       fi ;;
    *) echo "push_puzzle_commit: git merge-tree replaying $(git log -1 --format=%s "$commit") $(how_it_ended "$rc")" >&2
       [ "$rc" -gt 128 ] || exit 1
       sleep "$attempt"; continue ;;
  esac
  if [ "$tree" != "$(git rev-parse "$onto^{tree}")" ]; then
    tree=$(without_filed "$from" "$onto" "$change" "$tree") || exit 1
    hold_drops "$from" "$onto" "$change" "$tree"; rc=$?
    [ "$rc" = 1 ] && exit 1
    if [ "$rc" = "$CONFLICT" ]; then
      [ -n "$HELD_TREE" ] && [ -z "${PUSH_WITH:-}" ] || exit "$CONFLICT"
      tree=$HELD_TREE
      final=$CONFLICT
    fi
  fi
  if [ "$tree" = "$(git rev-parse "$onto^{tree}")" ]; then
    echo "push_puzzle_commit: origin/master already has $(git log -1 --format=%s "$commit")" >&2
    sha=$onto
  else
    sha=$(make_commit "$tree" "$onto" "$commit") || exit 1
  fi
  out "$sha"
done
echo "push_puzzle_commit: gave up on $(git log -1 --format=%s "$commit") after 10 attempts (see above)" >&2
exit 1
