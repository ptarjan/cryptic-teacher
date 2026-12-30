# Git on master's side, for the scripts that push from a clone many trees share. Sourced with $common, the clone's git
# folder, set (push_checked.sh, push_puzzle_commit.sh).
#
# Trees that share one clone share its hundreds of refs, and a fetch there reads the commit of each (33 s of a 51 s
# fetch, the server's disk busy), walks every tree that came, and loses the lock on origin/master to any other tree's
# fetch. So there `remote` runs in a git folder of this tree's own, holding one ref, master, over the clone's object
# store. A lone clone (a workflow's, often shallow) has none of that and uses itself.
. "$here/index_lock.sh"

# whole_history: whether the clone holds the parents of its shallow commits, all of them. A runner's clone does not. A
# full one that a --depth fetch marked shallow does (it lost its commit graph for it: every fetch and push four times as
# slow, 12-30), and the folder of its own, which has no such mark, reads it as the full one it is.
whole_history() {
  local c p
  [ -e "$common/shallow" ] || return 0
  while read -r c; do
    for p in $(git cat-file commit "$c" 2>/dev/null | sed -n '/^$/q; s/^parent //p'); do
      git cat-file -e "$p" 2>/dev/null || return 1
    done
  done <"$common/shallow"
}

own="" pull_url=origin push_url=origin
# open_store: set the folder up. $CUTOFF, when set, is the seconds a git of `remote` may take.
open_store() {
  local seen
  [ -d "$common/worktrees" ] && whole_history || return 0
  pull_url=$(git remote get-url origin) && push_url=$(git remote get-url --push origin) || return 1
  own=$(git rev-parse --path-format=absolute --git-path push-store) || return 1
  [ -f "$own/HEAD" ] || git init -q --bare --template= "$own" >&2 || return 1
  # Fetches start from what the clone already has of master.
  if seen=$(git rev-parse -q --verify refs/remotes/origin/master); then
    REF_DIR=$own with_refs remote update-ref refs/heads/master "$seen" >&2
  fi
}

# remote <git args>: git on master's side. The turns (fds 9 and 7) are not for what git leaves running to keep.
remote() {
  local cut=()
  [ -z "${CUTOFF:-}" ] || ! command -v timeout >/dev/null 2>&1 || cut=(timeout "$CUTOFF")
  if [ -n "$own" ]; then
    GIT_DIR="$own" GIT_OBJECT_DIRECTORY="$common/objects" "${cut[@]}" git -c gc.auto=0 -c maintenance.auto=false "$@" 9>&- 7>&-
  else
    "${cut[@]}" git "$@" 9>&- 7>&-
  fi
}

# fetch_master: $onto becomes master's tip. By fetch-pack, which `git fetch` runs too: it leaves out the walk of every
# tree that came (up to 60 s of cold disk, while master moves on). The ref moves only once the whole pack is in, and
# fetch-pack asks again for whatever no ref reaches, so a fetch cut short is made good by the next.
fetch_master() {
  local got
  if [ -n "$own" ]; then
    got=$(remote fetch-pack -q --thin --no-progress "$pull_url" refs/heads/master) || return
    onto=$(awk '$2 == "refs/heads/master" {print $1}' <<<"$got")
    [ -n "$onto" ] && REF_DIR=$own with_refs remote update-ref refs/heads/master "$onto" >&2
  else
    with_refs remote fetch -q origin master >&2 && onto=$(git rev-parse --verify FETCH_HEAD)
  fi
}

# note_master <sha> <what origin/master was>: git notes a fetch or a push itself only for a remote it knows by name. Not
# over a ref that moved meanwhile, which is newer.
note_master() {
  [ -z "$own" ] || git update-ref refs/remotes/origin/master "$1" "$2" 2>/dev/null || true
}

# take_turn <fd>: hold the clone's push lock on <fd>, 9 or 7, until it is closed, so its trees do not make each other's
# tries stale. flock(2) by python, as macOS has no flock(1). A tree stuck in its push must not stop the rest: after
# PUSH_TURN_WAIT seconds this one goes on without the lock, where the worst is a lost try.
take_turn() {
  if [ "$1" = 9 ]; then exec 9>>"$common/push_checked.lock"; else exec 7>>"$common/push_checked.lock"; fi
  python3 -c '
import fcntl, signal, sys
fd = int(sys.argv[2])
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("waiting for another tree to finish its push", file=sys.stderr, flush=True)
    signal.signal(signal.SIGALRM, lambda *_: sys.exit(1))
    signal.alarm(int(sys.argv[1]))
    fcntl.flock(fd, fcntl.LOCK_EX)
' "${PUSH_TURN_WAIT:-300}" "$1" || echo "no turn in ${PUSH_TURN_WAIT:-300}s; pushing without it" >&2
}

# lap: the seconds since the last lap, into $took.
clock=${EPOCHREALTIME/[.,]/}
lap() {
  local now=${EPOCHREALTIME/[.,]/}
  took=$(((now - clock) / 100000))
  took="$((took / 10)).$((took % 10))s" clock=$now
}
