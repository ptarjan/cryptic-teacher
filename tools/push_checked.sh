#!/bin/bash
# Ship local work to origin/master: optional commit, checks, then fetch, replay and push.
#
#     tools/push_checked.sh [-m "<message>"] [--wait]
#
#     tools/push_checked.sh                 # push commits in origin/master..HEAD
#     tools/push_checked.sh -m "msg"        # commit what is staged first, then push
#     tools/push_checked.sh --wait          # then block on tools/ci_wait.sh (or CI_WAIT=1)
#
# -m commits only the staged changes (nothing is staged for you). With nothing staged
# and nothing unpushed it says so and fails.
# First tools/push_checks.py reads the files the unpushed commits change (once, not again per try); what it
# refuses is not pushed. Then, one tree of this clone at a time (a lock), a try fetches master, replays the
# commits onto it and pushes them, up to PUSH_TRIES (default 3) times: a try is lost only to a pusher elsewhere
# (a scheduled workflow) that lands between its fetch and its push. A conflict is reported, and any failure
# leaves the commits and the tree as they were.
#
# A try is a few seconds, whatever the server's load: it works on git objects alone (`git merge-tree`, as
# tools/push_puzzle_commit.sh does), with no index read and no file written, and fetches past the clone's other
# refs (`remote` below). The tree moves to what was pushed once, at the end. Each try's times go to stderr.
#
# The scheduled workflows that commit fetched data call this with PUSH_TRIES=8 and
# nothing else: this script is the only place the retry policy lives. Run
# under GitHub Actions it also writes the failure as an ::error:: annotation.
#
# PUSH_SKIP_CONFLICTS=1, only for scheduled workflows whose commits a later run fetches
# again (daily-units, fetch-puzzles): a commit that conflicts, .gitattributes'
# field-level merge drivers (tools/json_merge.py) included, is left out whole, the
# rest replayed and pushed. Each one left out is named, with its files, in a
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

common=$(git rev-parse --path-format=absolute --git-common-dir) || fail 1 "not a git repository"

# lap: the seconds since the last lap, into $took.
clock=${EPOCHREALTIME/[.,]/}
lap() {
  local now=${EPOCHREALTIME/[.,]/}
  took=$(((now - clock) / 100000))
  took="$((took / 10)).$((took % 10))s" clock=$now
}

# remote <git args>: git on master's side. Trees that share one clone share its hundreds of refs, and a fetch there reads
# the commit of each (33 s of a 51 s fetch, the server's disk busy), reads the whole index, and loses the lock on
# origin/master to any other tree's fetch. So there it runs in a git folder of this tree's own, holding one ref, master,
# over the clone's object store. A lone clone (a workflow's, often shallow) has none of that and uses itself.
own="" from=origin to=origin
if [ -d "$common/worktrees" ] && [ ! -e "$common/shallow" ]; then
  own=$(git rev-parse --path-format=absolute --git-path push-store)
  from=$(git remote get-url origin) && to=$(git remote get-url --push origin) || fail 1 "no remote named origin"
  [ -f "$own/HEAD" ] || git init -q --bare --template= "$own" >&2 || fail 1 "could not make $own"
fi
remote() {
  # fd 9 is the turn (take_turn): nothing git leaves running may keep it.
  if [ -n "$own" ]; then
    GIT_DIR="$own" GIT_OBJECT_DIRECTORY="$common/objects" git -c gc.auto=0 -c maintenance.auto=false "$@" 9>&-
  else
    git "$@" 9>&-
  fi
}
# A ref's lock is waited out, or cleared when its git is dead (with_refs).
. "$here/index_lock.sh"
REF_DIR=$own
# Fetches start from what the clone already has of master.
if [ -n "$own" ] && seen=$(git rev-parse -q --verify refs/remotes/origin/master); then
  with_refs remote update-ref refs/heads/master "$seen" >&2
fi

# fetch_master: $onto becomes master's tip. By fetch-pack, which `git fetch` runs too: it leaves out the walk of every
# tree that came (up to 60 s of cold disk, while master moves on). The ref moves only once the whole pack is in, and
# fetch-pack asks again for whatever no ref reaches, so a fetch cut short is made good by the next.
fetch_master() {
  local got
  if [ -n "$own" ]; then
    got=$(remote fetch-pack -q --thin --no-progress "$from" refs/heads/master) &&
      onto=$(awk '$2 == "refs/heads/master" {print $1}' <<<"$got") && [ -n "$onto" ] &&
      with_refs remote update-ref refs/heads/master "$onto" >&2
  else
    with_refs remote fetch -q origin master >&2 && onto=$(git rev-parse --verify FETCH_HEAD)
  fi
}

for try in 1 2 3; do
  fetch_master && break
  [ "$try" = 3 ] && fail 1 "git fetch failed"
  sleep 2
done

if [ "$have_msg" = 1 ]; then
  if git diff --cached --quiet; then
    if [ -z "$(git rev-list "$onto..HEAD")" ]; then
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

if [ -z "$(git rev-list "$onto..HEAD")" ]; then
  echo "nothing to push" >&2
else
  git log --format='%h %s' "$onto..HEAD" >&2
  python3 "$here/push_checks.py" "$onto" >&2 || fail 4 "push_checks refused the commits (see above)"
fi

# The commits as made, and the master commit they were made on.
mine=$(git rev-parse HEAD)
since=$(git merge-base "$mine" "$onto") || fail 1 "these commits share no history with master"
# Commits of puzzles merge with git's rename guess off: it pairs one puzzle with another (tools/follow_renames.py).
guess=()
git diff-tree -r --quiet "$since" "$mine" -- puzzles || guess=(-X no-renames)

# take_turn: hold the clone's push lock (fd 9) until it is closed, so its trees do not make each other's tries stale.
# flock(2) by python, as macOS has no flock(1). A tree stuck in its push must not stop the rest: after PUSH_TURN_WAIT
# seconds this one goes on without the lock, where the worst is a lost try.
take_turn() {
  exec 9>>"$common/push_checked.lock"
  python3 -c '
import fcntl, signal, sys
try:
    fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("push_checked: waiting for another tree to finish its push", file=sys.stderr, flush=True)
    signal.signal(signal.SIGALRM, lambda *_: sys.exit(1))
    signal.alarm(int(sys.argv[1]))
    fcntl.flock(9, fcntl.LOCK_EX)
' "${PUSH_TURN_WAIT:-300}" || echo "push_checked: no turn in ${PUSH_TURN_WAIT:-300}s; pushing without it" >&2
}

# recommit <commit> <tree> <parent>: <commit>'s author and message on <tree>.
recommit() {
  local who sign=()
  mapfile -t who < <(git log -1 --date=raw --format='%an%n%ae%n@%ad' "$1")
  [ "$(git config --bool commit.gpgsign)" != true ] || sign=(-S)
  git cat-file commit "$1" | sed '1,/^$/d' |
    GIT_AUTHOR_NAME=${who[0]} GIT_AUTHOR_EMAIL=${who[1]} GIT_AUTHOR_DATE=${who[2]} \
      git commit-tree "${sign[@]}" "$2" -p "$3"
}

# left_out <commit> <file>...: name a commit that conflicts and is not pushed.
left_out() {
  local said
  said="skipped commit $(git log -1 --format='%h "%s"' "$1"), not pushed. Conflicted: ${*:2} "
  said="$said(all its files: $(git diff-tree --no-commit-id --name-only -r "$1" | tr '\n' ' '))"
  echo "::warning::push_checked: $said" >&2
  [ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "- push_checked: $said" >> "$GITHUB_STEP_SUMMARY"
}

# replay: $tip becomes its commits since $base on $onto, and $base is $onto. As `git rebase` does, it leaves out merges,
# a commit master already has and one that changes nothing there. The merge drivers are named per command: a runner's
# clone has none configured, so git would line-merge the puzzle files. Where git fails, both stay as they were.
replay() {
  local c commits merged rc tree files prev=$onto
  [ "$base" != "$onto" ] || return 0
  commits=$(git rev-list --reverse --topo-order --no-merges --right-only --cherry-pick "$onto...$tip") || return 1
  for c in $commits; do
    merged=$(git -c "merge.puzzle-json.driver=python3 '$here/json_merge.py' --puzzle %O %A %B" \
                 -c "merge.json-keys.driver=python3 '$here/json_merge.py' %O %A %B" \
                 merge-tree --write-tree --name-only "${guess[@]}" --merge-base "$c^" "$prev" "$c"); rc=$?
    tree=${merged%%$'\n'*}
    if [ "$rc" = 1 ]; then
      mapfile -t files < <(sed -n '2,/^$/{/./p}' <<<"$merged")
      [ "${PUSH_SKIP_CONFLICTS:-}" = 1 ] ||
        fail 3 "rebase conflict in ${files[*]} ($(git log -1 --format='%h "%s"' "$c")); nothing pushed, the commits are kept"
      left_out "$c" "${files[@]}"
      continue
    fi
    [ "$rc" = 0 ] || { echo "push_checked: git merge-tree ended $rc on $c" >&2; return 1; }
    if [ "$tree" = "$(git rev-parse "$prev^{tree}")" ] &&
       [ "$(git rev-parse "$c^{tree}")" != "$(git rev-parse "$c^^{tree}")" ]; then
      continue
    fi
    prev=$(recommit "$c" "$tree" "$prev") || return 1
  done
  tip=$prev base=$onto
}

# fold_met: $out is $tip, with the puzzles that copy one pushed since they were made ($since) folded, or held out and
# named in $held (tools/push_fold.py, as the puzzle filers' push asks it). A check that fails leaves the commits as they are.
fold_met() {
  local said sha
  held="" out=$tip
  [ -f "$here/push_fold.py" ] || return 0
  git diff-tree -r --quiet "$onto" "$tip" -- puzzles && return 0
  if ! said=$(python3 "$here/push_fold.py" "$onto" "$tip" "$since") ||
     ! sha=$(git rev-parse -q --verify "$(head -n 1 <<<"$said")^{commit}"); then
    echo "push_fold.py gave no commit; pushing without it" >&2; return 0
  fi
  [ "$sha" != "$tip" ] || return 0
  out=$sha
  held=$(sed 1d <<<"$said")
}

# tell_held: once pushed, name each puzzle held out.
tell_held() {
  [ -n "$held" ] || return 0
  local kept="refs/push-held/$tip"
  git update-ref "$kept" "$tip"
  sed 's/^/::warning::push_checked: /' <<<"$held" >&2
  ( . "$here/alert.sh" && ALERT_KEY="push-rows $held" alert "push_checked: puzzles that copy another filed meanwhile were left off master; they are in $kept, and the rest went out.
$held" ) >&2 || true
}

# one_try: fetch, replay, fold, push. $why is what stopped it.
one_try() {
  local times rc
  why="git fetch failed"; fetch_master || { sleep "$n"; return 1; }
  # Refused with master where it was: no race, so not asked again at once.
  [ "$onto" != "$refused_on" ] || sleep "$n"
  lap; times="fetch $took"
  why="git could not replay the commits"; replay || return 1
  lap; times="$times, replay $took"
  fold_met
  lap; times="$times, fold $took"
  why="push rejected"
  seen=$(git rev-parse -q --verify refs/remotes/origin/master)
  remote push -q "$to" "$out:refs/heads/master" >&2; rc=$?
  lap; times="$times, push $took"
  [ "$rc" = 0 ] || { refused_on=$onto; times="$times, rejected"; }
  echo "push_checked: try $n of $tries: $times" >&2
  return "$rc"
}

tip=$mine base=$since refused_on="" n=1
tries="${PUSH_TRIES:-3}"
lap; echo "push_checked: commit and checks $took" >&2
take_turn
lap; echo "push_checked: its turn after $took" >&2
until one_try; do
  [ "$n" -lt "$tries" ] || fail 1 "$why after $n tries; the commits are kept"
  n=$((n + 1))
done
exec 9>&-

# git's own push notes this for a remote it knows by name. Not over a ref that moved meanwhile, which is newer.
[ -z "$own" ] || git update-ref refs/remotes/origin/master "$out" "$seen" 2>/dev/null || true
# move_tree: HEAD, the index and the files go from $mine to $out. Edits in the tree stay; where they are in files the push
# changed, nothing moves. As `git reset --keep`, less its read of every folder of the new commit (97 s of cold disk; this
# reads those that differ).
move_tree() {
  git read-tree -m -u "$mine" "$out" && git update-ref -m "push_checked: replayed on master" HEAD "$out" "$mine"
}
if [ "$out" != "$mine" ]; then
  echo "push_checked: pushed $(git rev-parse --short "$out"); moving this tree to it" >&2
  # A file touched but not changed looks like an edit until the index is refreshed.
  move_tree 2>/dev/null || { git update-index -q --refresh >/dev/null; move_tree >&2; } ||
    echo "push_checked: this tree has edits in the way and stays on $(git rev-parse --short HEAD)" >&2
  lap; echo "push_checked: tree moved in $took" >&2
fi
tell_held

# Opt-in only, so burn and other automated callers never block: --wait or CI_WAIT=1.
if [ "$wait_ci" = 1 ]; then
  "$here/ci_wait.sh" "$out" >&2 || fail $? "ci_wait failed"
fi
echo "PUSHED $(git rev-parse --short $out)"
