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
#
# The locks of refs (refs/**/*.lock, packed-refs.lock) are cleared by the same rule (clear_ref_locks), but they are the
# whole clone's: a git of any of its worktrees may hold one. On a busy host some git of some worktree always runs, so
# what counts is one that was running when the lock was made and that writes refs at all. 2026-12-29 20:16: a fetch was
# killed, and until 20:36 its locks failed every fetch and push of every tree.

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

# clone_git_since <common git dir> <seconds>: 0 when a git that may write a ref of the clone has run for that long.
clone_git_since() {
  local pid secs comm cwd line place verb
  local -a places=("$1") words
  while IFS= read -r line; do
    case "$line" in "worktree "*) places+=("${line#worktree }") ;; esac
  done < <(git --git-dir="$1" worktree list --porcelain 2>/dev/null)
  while read -r pid secs comm; do
    # ps counts whole seconds, and so does the lock's age: two of slack, for the side of a live one.
    [ "$comm" = git ] && [ $((secs + 2)) -ge "$2" ] || continue
    cwd=$(readlink "/proc/$pid/cwd" 2>/dev/null) || continue
    mapfile -d '' -t words <"/proc/$pid/cmdline" 2>/dev/null
    verb=""
    for ((line = 1; line < ${#words[@]}; line++)); do
      case "${words[line]}" in
        -C|-c|--git-dir|--work-tree|--namespace) line=$((line + 1)) ;;
        -*) ;;
        *) verb=${words[line]}; break ;;
      esac
    done
    # Those that write no ref: the children a killed fetch leaves for a moment, and a cat-file kept open for hours.
    case "$verb" in
      cat-file|diff|diff-files|diff-index|diff-tree|for-each-ref|grep|index-pack|log|ls-files|ls-remote|ls-tree|merge-base|pack-objects|\
        remote-http|remote-https|rev-list|rev-parse|show|status|unpack-objects|upload-pack) continue ;;
    esac
    for place in "${places[@]}"; do
      case "$cwd/" in "$place"/*) return 0 ;; esac
      case "${words[*]}" in *"$place"*) return 0 ;; esac
    done
  done < <(ps -eo pid=,etimes=,comm=)
  return 1
}

# clear_ref_locks [git dir]: remove the ref locks of dead gits, of any ref of the clone, or of `git dir`, a folder of
# refs of its own over the clone's objects (push_checked.sh). 0 when it removed one.
clear_ref_locks() {
  local common dir lock was age cleared=1
  common=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return 1
  common=$(cd "$common" && pwd -P) || return 1
  dir=${1:-$common}
  while IFS= read -r lock; do
    was=$(stat -c '%i %Y' "$lock" 2>/dev/null || stat -f '%i %m' "$lock" 2>/dev/null) || continue
    age=$(($(date +%s) - ${was#* }))
    if [ -d /proc/self ]; then
      [ "$age" -ge "${CT_LOCK_MIN_AGE_SECS:-10}" ] && ! clone_git_since "$common" "$age" || continue
    else
      [ "$age" -ge 120 ] || continue
    fi
    # Still the one that was judged: another tree may have cleared it, and a live git taken the ref since.
    [ "$(stat -c '%i %Y' "$lock" 2>/dev/null || stat -f '%i %m' "$lock" 2>/dev/null)" = "$was" ] && rm -f "$lock" || continue
    echo "cleared a dead git's ref lock, ${age}s old: ${lock#"$dir"/}" >&2
    cleared=0
  done < <(find "$dir/refs" "$dir/packed-refs.lock" -name '*.lock' -type f 2>/dev/null)
  return "$cleared"
}

# ref_refused <what git said>: whether it failed for a ref's lock, a dead git's or a live one's, or for a ref another
# git moved meanwhile.
ref_refused() { grep -qE "cannot lock ref|Unable to create '[^']*(/refs/[^']*|/packed-refs)\.lock'" <<<"$1"; }

# with_refs <command...>: a git that writes refs, run again when one was refused it: at once when the lock was a dead
# git's, else once the live one is done with it, waited for as long as for the index (CT_LOCK_WAIT_SECS). $REF_DIR: the
# folder of refs it writes, when that is not the clone's.
with_refs() {
  local said rc until=$((SECONDS + ${CT_LOCK_WAIT_SECS:-130}))
  while :; do
    { said=$("$@" 2>&1 >&3 3>&-); rc=$?; } 3>&1
    if [ "$rc" = 0 ] || ! ref_refused "$said" || [ "$SECONDS" -ge "$until" ]; then break; fi
    clear_ref_locks ${REF_DIR:+"$REF_DIR"} || sleep 1
  done
  [ -z "$said" ] || printf '%s\n' "$said" >&2
  return "$rc"
}
