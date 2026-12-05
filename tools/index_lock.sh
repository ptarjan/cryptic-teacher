# shellcheck shell=bash
# A stale .git/index.lock: how to tell one from a live git's. Sourced by
# tools/puzzle_worker.sh (clear_stale_index_lock) and tools/nightly_worktree.sh
# (_ct_follow_origin), so both apply one rule.
#
# A git command keeps index.lock for the length of one command, so one still
# there after two minutes belongs to a git that was killed (10-17 10:04:56: an
# empty lock, no git alive; 12-05 17:30: the OOM killer took a fast-forward).
# One past CT_LOCK_MIN_AGE_SECS (10) is stale as soon as no git process is alive
# in the tree (tree_has_live_git); the two minutes remain the limit for a lock
# whose holder cannot be told (no /proc to read the processes' directories).

# tree_has_live_git [tree]: 0 when a git process belongs to the tree (default:
# the current directory's), or when that cannot be told. Worktrees share one
# common dir but each has its own index, so a git working in another worktree
# of the same repository is not this tree's: a worktree nested inside the tree
# (the main checkout holds .claude/worktrees/*) is left out, both as a
# process's directory and as a path on its command line.
tree_has_live_git() {
  local top pid comm cwd cmd line nest
  local -a nested=()
  top=$(git -C "${1:-.}" rev-parse --show-toplevel 2>/dev/null) || return 0
  top=$(cd "$top" && pwd -P) || return 0
  [ -d /proc/self ] || return 0   # cannot tell whose git it is: assume live
  while IFS= read -r line; do
    case "$line" in "worktree $top/"*) nested+=("${line#worktree }") ;; esac
  done < <(git -C "$top" worktree list --porcelain 2>/dev/null)
  while read -r pid comm; do
    case "$comm" in git|git-*) ;; *) continue ;; esac
    cwd=$(readlink "/proc/$pid/cwd" 2>/dev/null) || continue
    cmd=$(tr '\0' ' ' <"/proc/$pid/cmdline" 2>/dev/null)
    for nest in ${nested[@]+"${nested[@]}"}; do
      case "$cwd/" in "$nest"/*) cwd=/ ;; esac
      cmd=${cmd//"$nest"/}
    done
    case "$cwd/" in "$top"/*) return 0 ;; esac
    grep -qF -- "$top" <<<"$cmd" && return 0
  done < <(ps -eo pid=,comm=)
  return 1
}

# index_lock_stale <lock> [tree]: 0 when the lock file is old enough, and no
# git of the tree is alive, to be a dead git's.
index_lock_stale() {
  local age
  [ -e "$1" ] || return 1
  age=$(( $(date +%s) - $(stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null || date +%s) ))
  [ "$age" -ge 120 ] ||
    { [ "$age" -ge "${CT_LOCK_MIN_AGE_SECS:-10}" ] && ! tree_has_live_git "${2:-.}"; }
}
