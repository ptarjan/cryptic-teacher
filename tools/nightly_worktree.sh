#!/bin/bash
# Move a scheduled job into a checkout of its own, then hand control back.
#
# Sourced as the FIRST thing a scheduled script does. It re-execs that script
# from a private git worktree pinned to origin/master, so a job that runs for
# two hours never shares a working tree with a person editing the repo.
#
# WHY. The main checkout has other writers: people, agents and the other
# jobs. A job running there would make every one of these true at once:
#
#   * A half-written feature sitting unstaged looks, to the job, exactly like
#     something the job changed, and gets swallowed into the job's commit.
#   * The reverse: while the job is mid-run, its half-fetched puzzle
#     files are in the tree, so a person cannot commit their own work
#     either. The asset stamps span both sets of files, so a partial commit
#     ships an index.html pointing at puzzles/idx files that aren't there.
#   * `git pull --rebase --autostash` before a push stashes whatever the other
#     writer has in flight, out from under them.
#
# None of that is a bug in the checks. It is one working tree with two writers,
# and the fix is two working trees. A worktree shares the object store, so this
# costs no extra clone and no extra fetch — and because every run starts at
# `reset --hard origin/master`, a run that died halfway leaves nothing for the
# next one to trip over.
#
# What the job gets: a tree containing exactly what it changes, so it can stage
# with `git add -A` rather than keep a list of the files it touched.
#
# Untracked state is deliberately NOT copied. It is symlinked back to the main
# checkout, so the usage cache, the alert dedupe and the CLI's settings stay one
# thing across every tree — otherwise the same alert fires from each job and
# the quota reading is measured once per tree.
#
# Logs do not move: the scheduler owns the redirect (each plugin manifest's
# `log`, under household-plugins/), and it names a file in the main checkout.
# Where the script ran from does not change where its output lands — which is
# why they are also trimmed from here.
#
# There is no fallback. If the worktree cannot be had the job stops and says so,
# because the only other tree is the one all of this exists to stay out of.
#
# A job that only reads code (its imports and data all under a few folders, no
# commit of its own) sets CT_SNAPSHOT (a folder, then optionally git pathspecs
# within it; they must take in its entry script and this one) instead: that
# part of origin/master are unpacked into a folder that is not a tree
# (`git archive`), the job runs there and the folder goes. No checkout, index,
# reset or fast-forward to pay for, so seconds where a tree is minutes on a busy
# machine. Such a job has no git there: it reads history from $CT_MAIN_CHECKOUT
# at $CT_SNAPSHOT_REV, the commit it runs.
#
# Set CT_NO_WORKTREE=1 to run in place — for testing a change to one of these
# scripts before it is pushed, since the worktree only ever runs committed code.

# The job's own second sourcing, from its snapshot: all of this is done.
if [ -n "${CT_SNAPSHOT_REV:-}" ] && [ ! -e "$(dirname "${BASH_SOURCE[0]}")/../.git" ]; then
  return 0
fi

# The tree is leased to one run of a job at a time, however the run was
# started: the reset below discards whatever a live run has not committed yet,
# and a run started inside the worktree (CT_IN_WORKTREE=1) or in place
# (CT_NO_WORKTREE=1) writes there just the same. The lock file lives in the main
# checkout, found through the shared .git from any tree. fd 9 survives the exec,
# so a run that inherits it already holds the lease and keeps it until the run
# and every child it started have exited.
# CT_JOB names the tree instead of the script: tools/unit_queue.py runs each
# unit of a queue in one of its trees (<job>-1, <job>-2 ...), holding that
# tree's lease on fd 9 when it starts the unit. Read here and again after the
# re-exec below, then kept from the job's children, which choose their own.
_ct_job="${CT_JOB:-$(basename "$0" .sh)}"
_ct_lease="$(cd "$(dirname "${BASH_SOURCE[0]}")" &&
  dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/.$_ct_job.tree.lock"
if [ "$(readlink "/proc/$$/fd/9" 2>/dev/null)" != "$_ct_lease" ]; then
  exec 9>"$_ct_lease"
fi
if ! flock -n 9; then
  # Said once per busy stretch: every hourly fire used to repeat it.
  [ -e "$_ct_lease.said" ] || { echo "$(date '+%F %H:%M') another $_ct_job run holds its tree — leaving it alone"; : >"$_ct_lease.said"; }
  exit "${CT_LEASE_BUSY_RC:-0}"
fi
rm -f "$_ct_lease.said"
if [ "${CT_IN_WORKTREE:-0}" = 1 ]; then export -n CT_JOB CT_LEASE_BUSY_RC; fi

# A tick (CT_TICK=1, unexported) with no share of the machine ends here, its work left for the next one, instead of
# being killed at its limit halfway (tools/tick_turn.py, which also lets one through after a while). It asks once
# and does not wait: waiting used up the tick's own limit.
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ "${CT_NO_WORKTREE:-0}" != 1 ] && [ "${CT_TICK:-0}" = 1 ]; then
  python3 "$(dirname "${BASH_SOURCE[0]}")/tick_turn.py" "$HOME/.cache/cryptic-teacher/$_ct_job.put-off"
  [ $? != 3 ] || exit "${CT_LEASE_BUSY_RC:-0}"
fi

# Memory pressure gate (as tools/prereset_backfill.sh pool_launch): while the
# machine is refaulting file cache (PSI some avg10 above 1) a new tree reset and
# its job only deepen it, so hold the start, bounded (CT_PSI_MAX_SECS, 120). Not
# for the daily_update tick itself, which must return in seconds, and once only
# (the re-exec into the worktree has CT_IN_WORKTREE=1 and skips it).
if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ "$_ct_job" != daily_update ] && [ "${CT_TICK:-0}" != 1 ]; then
  _ct_psi_waited=0
  while [ "$_ct_psi_waited" -lt "${CT_PSI_MAX_SECS:-120}" ] &&
    awk -v max="${CT_PSI_HOLD:-1}" '/^some/ { split($2, a, "="); exit !(a[2] > max) }' /proc/pressure/memory 2>/dev/null; do
    sleep 10
    _ct_psi_waited=$((_ct_psi_waited + 10))
  done
fi

# The merge driver and clean filter .gitattributes names for the keyed JSON
# data files. Repo config is shared by every worktree of the checkout, so
# registering them on each run covers the jobs, the people and the agents
# rebasing and committing alongside them.
# Written only when the value differs: git takes .git/config.lock for every
# write, and two jobs starting together collide on it ("could not lock config
# file") although the value is already right.
# A network git call (fetch, push) cut off after CT_NET_TIMEOUT seconds (120): after a network
# blip the ssh to github.com can stall with no end (10-23 12:46: a relaunch's fetch hung 4.5 min).
# A timeout is that call failing (status 124), and each caller carries on as from a failed one.
_ct_net() {  # _ct_net <command...>
  if command -v timeout >/dev/null 2>&1; then timeout "${CT_NET_TIMEOUT:-120}" "$@"; else "$@"; fi
}
# A fetch into the shared refs: a ref's lock is waited out, or cleared when its git is dead (tools/index_lock.sh).
_ct_fetch() { if declare -F with_refs >/dev/null; then with_refs _ct_net git "$@"; else _ct_net git "$@"; fi; }
_ct_cfg() {  # _ct_cfg <key> <value>
  local d; d="$(dirname "${BASH_SOURCE[0]}")"
  [ "$(git -C "$d" config --get "$1")" = "$2" ] || git -C "$d" config "$1" "$2"
}
_ct_cfg merge.json-keys.name "per-key JSON merge (tools/json_merge.py)"
_ct_cfg merge.json-keys.driver "python3 tools/json_merge.py %O %A %B"
_ct_cfg filter.json-keys.clean "python3 tools/json_merge.py --clean"
_ct_cfg merge.puzzle-json.name "per-entry puzzle merge (tools/json_merge.py --puzzle)"
_ct_cfg merge.puzzle-json.driver "python3 tools/json_merge.py --puzzle %O %A %B"

# The main checkout is nobody's editor window: the plugin manifests and the
# entry points the scheduler names are read from it, so it follows origin/master
# at every job start, whichever tree the job was started from. Its tracked files
# change only by this fast-forward. Two kinds of local edit are provably nothing
# and are put back so they cannot block it: a file already holding
# origin/master's content (a manifest edited live, then committed), and an
# index.html that differs from HEAD only by asset stamps (stamping is the deploy
# workflow's build step). Anything else — another edit, a branch, a local commit
# — leaves it behind, and that wakes the room: every job reading it runs old
# code until it moves. The alert text names no count, so it repeats only on
# alert.sh's schedule while the cause is unchanged.
#
# A fast-forward killed partway (the OOM killer, 12-05 17:30) leaves its own
# wreckage, healed at the next start without a person: an index.lock no live git
# holds, tracked files already holding origin/master's content or cut short (a
# strict prefix of it), and untracked files origin/master adds, identical or cut
# short. The lock and the untracked files are moved aside under
# $common/ct-aside/<time>, the tracked ones put back with one checkout.
#
# Lock contention is not a stuck checkout: a long git process in the shared repo
# can hold a lock past the retries, and the next start fast-forwards anyway. So
# a failure that is only a lock is counted in $common/ct-follow-behind and
# alerts, with its own message, once the checkout has stayed behind for
# CT_FF_LOCK_STARTS (3) starts running; any success or any other cause clears it.
# _ct_cut_short <tree> <commit> <path>: 0 when the file in the tree is a strict
# byte prefix (an empty file included) of the commit's version of it.
_ct_cut_short() {
  local f="$1/$3" have want
  [ -f "$f" ] && [ ! -L "$f" ] || return 1
  want="$(git -C "$1" cat-file -s "$2:$3" 2>/dev/null)" || return 1
  have="$(wc -c <"$f")"
  [ "$((have + 0))" -lt "$want" ] || return 1
  cmp -s -n "$((have + 0))" "$f" <(git -C "$1" cat-file blob "$2:$3")
}
_ct_follow_origin() {
  local common home path cur want lock aside edits why clobber target locked=0 count state msg
  local -a putback
  common="$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --path-format=absolute --git-common-dir)"
  home="$(dirname "$common")"
  # One job at a time; a job that finds another mid-update leaves it to that one.
  exec 7>"$common/ct-follow-origin.lock"
  flock -w 60 7 || { exec 7>&-; return 0; }
  if [ "$(git -C "$home" symbolic-ref -q --short HEAD)" = master ]; then
    # Every worktree's push moves origin/master in this shared repo, so every
    # comparison below, the merge and the alert aim at this one commit.
    target="$(git -C "$home" rev-parse -q --verify origin/master)"
    # An index.lock no live git of this checkout holds is a killed git's (the
    # fast-forward itself, killed by the OOM killer 12-05 17:30): every checkout
    # and merge below would fail on it, and nothing else clears it. The rule is
    # the puzzle worker's (tools/index_lock.sh); other worktrees' gits share this
    # common dir but not this index, and are not counted. Moved aside, not
    # deleted, beside the files set aside below.
    . "$(dirname "${BASH_SOURCE[0]}")/index_lock.sh"
    lock="$(git -C "$home" rev-parse --path-format=absolute --git-path index.lock)"
    aside="$common/ct-aside/$(date +%Y%m%d-%H%M%S)"
    if index_lock_stale "$lock" "$home"; then
      mkdir -p "$aside" && mv -f "$lock" "$aside/index.lock" &&
        echo "WORKTREE: moved aside a stale index.lock in $home (no live git behind it) to $aside" >&2
    fi
    # What a killed fast-forward left. Files it had already written hold
    # origin/master's content; the one it was writing is cut short, a strict byte
    # prefix of origin/master's version; untracked files it added are identical
    # to origin/master's (or cut short) and would stop the merge.
    putback=()
    while IFS= read -r path; do
      [ -n "$path" ] && [ -f "$home/$path" ] || continue
      want="$(git -C "$home" rev-parse -q --verify "$target:$path")"
      cur="$(git -C "$home" hash-object -- "$path")"
      # A write cut short counts only in a file the merge changes (its target
      # version differs from HEAD's), so only the merge could have written it.
      # An empty file is a prefix of everything: a killed write leaves one when
      # it died just after truncating, but a person emptying a file leaves one
      # too. Where the merge changes the file anyway the empty one is put back
      # (the merge would overwrite it, and what a person emptied is one commit's
      # version away); anywhere else it is a local edit and alerts as before.
      if [ -n "$want" ] &&
         { [ "$cur" = "$want" ] ||
           { [ "$want" != "$(git -C "$home" rev-parse -q --verify "HEAD:$path")" ] &&
             _ct_cut_short "$home" "$target" "$path"; }; } ||
         { [ "$path" = index.html ] &&
           [ "$(cd "$home" && python3 -c 'import sys; sys.path.insert(0, "tools"); import stamp_assets as s
sys.stdout.buffer.write(s.unstamp(s.INDEX_HTML.read_text(encoding="utf-8")).encode("utf-8"))' 2>/dev/null |
                git -C "$home" hash-object --path index.html --stdin)" = \
             "$(git -C "$home" rev-parse -q --verify HEAD:index.html)" ]; }; then
        putback+=("$path")
      fi
    done < <([ -n "$target" ] && git -C "$home" diff --name-only HEAD --)
    # One checkout for the whole list (each one takes index.lock).
    if [ "${#putback[@]}" -gt 0 ] &&
       printf '%s\0' "${putback[@]}" |
         git --literal-pathspecs -C "$home" checkout -q --pathspec-from-file=- --pathspec-file-nul; then
      echo "WORKTREE: put back ${#putback[@]} file(s) in $home ($(printf '%s ' "${putback[@]:0:4}")...) — their edit was already on origin/master, cut short, or only asset stamps" >&2
    fi
    # An untracked file origin/master adds, already there with the same content
    # (or cut short), is what the same merge wrote before it died, and would
    # stop it ("would be overwritten"). Set aside, not deleted. Any other
    # untracked file origin/master adds stays, and alerts below.
    while IFS= read -r path; do
      [ -n "$path" ] && [ -f "$home/$path" ] && [ ! -L "$home/$path" ] || continue
      [ "$(git -C "$home" hash-object --no-filters -- "$path")" = "$(git -C "$home" rev-parse -q --verify "$target:$path")" ] ||
        _ct_cut_short "$home" "$target" "$path" || continue
      mkdir -p "$aside/$(dirname "$path")" && mv -f "$home/$path" "$aside/$path" &&
        echo "WORKTREE: moved aside untracked $path in $home (what origin/master adds, left by a cut-off fast-forward) to $aside" >&2
    done < <([ -n "$target" ] && comm -12 <(git -C "$home" ls-files --others --exclude-standard | sort) \
                                         <(git -C "$home" diff --name-only --diff-filter=A HEAD "$target" | sort))
    # A commit, fetch or push holds index.lock, HEAD.lock or a ref lock for a
    # moment; wait any of them out, and keep git's own words for the alert.
    # A push landing after the merge is no failure to move: the target is fixed.
    ff_err=""
    for _ in 1 2 3 4 5 6; do
      git -C "$home" merge-base --is-ancestor "$target" HEAD && break
      ff_err="$(git -C "$home" merge -q --ff-only "$target" 2>&1)" && break
      compgen -G "$common/index.lock" >/dev/null || compgen -G "$common/HEAD.lock" >/dev/null ||
        compgen -G "$common/refs/heads/master.lock" >/dev/null ||
        grep -qi "lock" <<<"$ff_err" || break
      sleep "${CT_FF_RETRY_SLEEP:-5}"
    done
  fi
  state="$common/ct-follow-behind"
  if git -C "$home" merge-base --is-ancestor "${target:-origin/master}" HEAD; then
    rm -f "$state"
  else
    edits="$(git -C "$home" diff --name-only HEAD -- | head -8 | tr '\n' ' ')"
    clobber="$(comm -12 <(git -C "$home" ls-files --others --exclude-standard | sort) \
                        <(git -C "$home" diff --name-only --diff-filter=A HEAD "${target:-origin/master}" | sort) | head -8 | tr '\n' ' ')"
    if [ "$(git -C "$home" symbolic-ref -q --short HEAD)" != master ]; then
      why="HEAD is $(git -C "$home" symbolic-ref -q --short HEAD || echo detached), not master"
    elif ! git -C "$home" merge-base --is-ancestor HEAD origin/master; then
      why="master has local commits origin/master does not"
    elif [ -n "$edits" ]; then
      why="uncommitted edits to tracked files: $edits"
    elif [ -n "$clobber" ]; then
      why="untracked files origin/master would overwrite: $clobber"
    else
      why="git merge --ff-only failed: $(tail -1 <<<"${ff_err:-no output}")"
      grep -qi "lock" <<<"${ff_err:-}" && locked=1
    fi
    if [ "$locked" = 1 ]; then
      count=$(( $(cat "$state" 2>/dev/null || echo 0) + 1 ))
      echo "$count" > "$state"
      echo "WORKTREE: $home could not fast-forward to origin/master, git was busy ($count start(s) running): $why" >&2
      [ "$count" -ge "${CT_FF_LOCK_STARTS:-3}" ] || { exec 7>&-; return 0; }
      msg="the main checkout $home has stayed behind origin/master for $count job starts in a row, each time because another git process held a lock in the repository ($why). Nothing is wrong with the checkout's contents; look for a git process that never finishes or a stale lock file under $common (index.lock, HEAD.lock, refs/heads/master.lock). Every scheduled job reads its manifest and entry script from there, so they run old code until it moves."
      . "$home/tools/alert.sh" 2>/dev/null && alert "$msg"
      exec 7>&-
      return 0
    fi
    rm -f "$state"
    echo "WORKTREE: $home cannot fast-forward to origin/master: $why" >&2
    . "$home/tools/alert.sh" 2>/dev/null &&
      alert "the main checkout $home is behind origin/master and a job start could not fast-forward it — $why. Every scheduled job reads its manifest and entry script from there, so they run old code until it moves. Commit those changes from a worktree and put the checkout back (\`git -C $home checkout -- <file>\`); the next job start fast-forwards it."
  fi
  exec 7>&-
}

[ -f "$(dirname "${BASH_SOURCE[0]}")/yield_cpu.sh" ] && . "$(dirname "${BASH_SOURCE[0]}")/yield_cpu.sh"
[ -f "$(dirname "${BASH_SOURCE[0]}")/index_lock.sh" ] && . "$(dirname "${BASH_SOURCE[0]}")/index_lock.sh"

# _ct_run_snapshot <job's args...>: see CT_SNAPSHOT above. Exits with the job's code.
_ct_run_snapshot() {
  local main snap rev folder only rc=0 from=$SECONDS
  read -r folder only <<<"$CT_SNAPSHOT"
  main="$(dirname "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --path-format=absolute --git-common-dir)")"
  snap="${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}/$_ct_job.snapshot"
  _ct_fetch -C "$main" fetch -q origin master ||
    echo "WORKTREE: fetch failed or timed out — working from whatever origin/master was last known" >&2
  rm -rf "$snap"
  # The folder's own tree is archived: given paths, git walks the whole repo to match them.
  # shellcheck disable=SC2086  # the pathspecs are a word list
  if ! { rev="$(git -C "$main" rev-parse --verify -q origin/master)" && mkdir -p "$snap" &&
         (set -o pipefail; set -f; git -C "$main" archive --prefix="$folder/" "$rev:$folder" $only | tar -x -C "$snap"); }; then
    echo "WORKTREE: could not unpack origin/master into $snap — stopping without running." >&2
    . "$main/tools/alert.sh" 2>/dev/null &&
      alert "$_ct_job could not unpack origin/master into $snap and did not run. Nothing was spent."
    rm -rf "$snap"
    exit 1
  fi
  echo "=== running in $snap @ ${rev:0:11} (ready in $((SECONDS - from))s) ==="
  CT_SNAPSHOT_REV="$rev" CT_MAIN_CHECKOUT="$main" CT_IN_WORKTREE=1 \
    /bin/bash -c '. "$0"' "$snap/tools/$(basename "$0")" "$@" || rc=$?
  rm -rf "$snap"
  exit "$rc"
}
if [ -n "${CT_SNAPSHOT:-}" ] && [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ "${CT_NO_WORKTREE:-0}" != 1 ]; then
  _ct_run_snapshot "$@"
fi
. "$(dirname "${BASH_SOURCE[0]}")/unstage_unparsable.sh"
. "$(dirname "${BASH_SOURCE[0]}")/commit_puzzles.sh"

# _ct_salvage <tree> <job>: commit what a dropped run left under
# CT_SALVAGE_PATHS (a .json that does not parse, a write cut off, is left
# out), then push every commit the tree has that origin/master lacks with
# tools/push_puzzle_commit.sh. One that conflicts with origin/master and
# whose puzzles all ask a re-read (scan_queue.py conflicted, as
# tools/durable.sh does) is dropped; any other commit that will not push is
# kept on the branch salvage/<job>-<time> and the room is told; the reset then
# goes ahead.
_ct_salvage() {
  local tree="$1" job="$2" c failed=0 msg lock out tools said rc
  tools="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  # A run killed mid-git leaves its lock, and mid-rebase its rebase: the
  # lease says no run of this job is live, so one older than a minute is dead.
  lock="$(git -C "$tree" rev-parse --git-dir)/index.lock"
  [ -f "$lock" ] && [ -z "$(find "$lock" -mmin -1)" ] && rm -f "$lock"
  git -C "$tree" rebase --abort >/dev/null 2>&1
  for c in $CT_SALVAGE_PATHS; do
    [ -e "$tree/$c" ] || continue
    git -C "$tree" add -- "$c" || return 1
  done
  ct_unstage_unparsable "$tree"
  ct_unstage_refused "$tree"
  ct_unstage_rows "$tree"
  if ! git -C "$tree" diff --cached --quiet; then
    (cd "$tree" && ct_commit_puzzles "$job: salvaged from a run that was dropped") || return 1
  fi
  if ! git -C "$tree" diff --cached --quiet; then
    git -C "$tree" commit -q -m "$job: salvaged from a run that was dropped" || return 1
  fi
  # Oldest first; one origin/master already holds as the same patch (pushed
  # by tools/push_puzzle_commit.sh, which leaves the local commit) is skipped.
  for c in $(git -C "$tree" cherry origin/master HEAD | sed -n 's/^+ //p'); do
    msg=$(git -C "$tree" log -1 --format=%s "$c")
    # This start's code, not the dropped tree's: a fix to the push lands
    # on the run it is for.
    said=$(cd "$tree" && bash "$tools/push_puzzle_commit.sh" "$c" 2>&1)
    rc=$?
    [ "$rc" = 0 ] || printf 'WORKTREE: %s did not all push (rc=%s):\n%s\n' "$msg" "$rc" "$(tail -8 <<<"$said")" >&2
    case $rc in
      0) echo "WORKTREE: salvaged and pushed: $msg" >&2 ;;
      3) if out=$(cd "$tree" && python3 "$tools/scan_queue.py" conflicted "$c" 2>&1); then
           echo "WORKTREE: $msg conflicts with origin/master; origin's version stands and the source is read again: $out" >&2
         else
           failed=1
         fi ;;
      *) failed=1 ;;
    esac
  done
  # Nothing is lost when origin/master already holds every file those commits
  # touched as HEAD has it (pushed by another path as different commits).
  if [ "$failed" = 1 ] && git -C "$tree" diff --quiet origin/master HEAD -- \
      $(git -C "$tree" log --format= --name-only origin/master..HEAD | sort -u); then
    echo "WORKTREE: a dropped run's commits are already on origin/master" >&2
    failed=0
  fi
  if [ "$failed" = 1 ]; then
    c="salvage/$job-$(date +%Y%m%d-%H%M%S)"
    git -C "$tree" branch -q "$c" HEAD || return 1
    echo "WORKTREE: a dropped run's commit would not push; kept on branch $c" >&2
    . "$(dirname "${BASH_SOURCE[0]}")/alert.sh" 2>/dev/null &&
      alert "$job: a dropped run left commits that would not push onto origin/master (a conflict?). They are kept on local branch $c; cherry-pick them from a worktree."
  fi
  return 0
}

# ct_generated <tree>: rebuild the tree's generated files (puzzles/index.*,
# the puzzle shims, abbreviations.js) unless HEAD is where the last fully
# successful rebuild stamped them. A full rebuild reads every puzzle (63k
# files), ~2000 CPU-s whenever the code a row reaches moved, so it starts
# from the index the deploy built (--reindex-from-deploy: CI's rows, only
# the puzzles changed since made here) and falls back to --reindex-changed.
# Untracked files survive a reset, so a stamp at HEAD means they are current.
ct_generated() {
  local tree="$1" head stamp ok=1
  head="$(git -C "$tree" rev-parse HEAD)"
  stamp="$(git -C "$tree" rev-parse --absolute-git-dir)/generated.stamp"
  [ "$(cat "$stamp" 2>/dev/null)" = "$head" ] && [ -e "$tree/puzzles/index.json" ] && return 0
  # One rebuild at a time across every tree: each reads the whole corpus
  # into memory in several processes, and the unit queues start several
  # trees at once. Nice 19 on two cores (tools/low_cpu.sh: plain nice does
  # nothing in the container), so it never outruns the OCR units and the burn.
  exec 6>"$(git -C "$tree" rev-parse --path-format=absolute --git-common-dir)/ct-generated.lock"
  flock 6
  rm -f "$stamp"
  (cd "$tree" && CT_JOBS=2 tools/low_cpu.sh python3 tools/fetch_puzzle.py --reindex-from-deploy >/dev/null) ||
    { ok=0; echo "WORKTREE: could not rebuild puzzles/index.* in $tree — the job will read a stale or missing manifest" >&2; }
  (cd "$tree" && nice -n 19 python3 tools/build_abbreviations.py >/dev/null) ||
    { ok=0; echo "WORKTREE: could not rebuild abbreviations.js in $tree — every tool that stamps a page referencing it will stop" >&2; }
  [ "$ok" = 1 ] && printf '%s\n' "$head" >"$stamp"
  exec 6>&-
  return 0
}

# Where a tree's setup spends its time: _ct_lap <step> after each, said at the end when it took over
# CT_LAP_SAY seconds in all. On a busy disk a setup has taken 12 minutes, and nothing said in what.
_ct_laps="" _ct_lap_at=$SECONDS _ct_lap_from=$SECONDS
_ct_lap() { _ct_laps="$_ct_laps $1 $((SECONDS - _ct_lap_at))s"; _ct_lap_at=$SECONDS; }

if [ "${CT_IN_WORKTREE:-0}" != 1 ] && [ "${CT_NO_WORKTREE:-0}" != 1 ]; then
  _ct_main="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  # A job started from another job's worktree (corpus_queue.py launches the
  # full pass from its own tree) sources this from that tree, which is not the
  # main checkout: git's common dir names the real one. Taking the tree for it
  # pointed the pass's CT_MAIN_CHECKOUT at ~/.cryptic-teacher/corpus_queue,
  # where the burn's plan (.prereset.width) never is, so the burn-first gate
  # never held a unit back however starved the burn was (2026-10-14).
  _ct_common="$(git -C "$_ct_main" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)"
  case "$_ct_common" in */.git) [ -d "${_ct_common%/.git}" ] && _ct_main="${_ct_common%/.git}" ;; esac
  _ct_tree="${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}/$_ct_job"

  # Trim the jobs' logs before the run writes to them. They all live in the
  # main checkout whichever tree the job runs from, so they are trimmed together
  # here, at the one point every scheduled job passes through.
  #
  # Truncating in place is the rotation that works: the scheduler holds the log open
  # in append mode for the whole run, so renaming it sends tonight's output to
  # the renamed file, while an append write after a truncate lands at the new
  # end. A log is read when something failed, and what failed is recent.
  for _ct_log in "$_ct_main"/.*.log; do
    [ -f "$_ct_log" ] || continue
    [ "$(wc -c <"$_ct_log")" -gt "${CT_LOG_MAX_BYTES:-2000000}" ] || continue
    if tail -c "${CT_LOG_KEEP_BYTES:-1000000}" "$_ct_log" >"$_ct_log.trim"; then
      cat "$_ct_log.trim" >"$_ct_log"
      echo "=== trimmed $(basename "$_ct_log") to its last $(wc -c <"$_ct_log" | tr -d ' ') bytes ==="
    fi
    rm -f "$_ct_log.trim"
  done

  # A small footprint (tools/footprint.py) makes no tree while the disk is under
  # its floor: said once, no alert, and the next start tries again.
  if [ ! -e "$_ct_tree/.git" ] && [ -f "$_ct_main/tools/footprint.py" ] &&
    python3 "$_ct_main/tools/footprint.py" short "${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}"; then
    [ -e "$_ct_lease.nodisk" ] || { echo "WORKTREE: the disk is under the free-space floor, so $_ct_tree is not made"; : >"$_ct_lease.nodisk"; }
    exit "${CT_LEASE_BUSY_RC:-0}"
  fi
  rm -f "$_ct_lease.nodisk"

  _ct_small() { [ -f "$_ct_main/tools/footprint.py" ] && python3 "$_ct_main/tools/footprint.py" on; }
  _ct_link() {  # _ct_link fill|refresh: tools/link_tree.py on this tree; fails with the switch off
    [ -f "$_ct_main/tools/link_tree.py" ] && [ -f "$_ct_main/tools/footprint.py" ] &&
      python3 "$_ct_main/tools/footprint.py" on &&
      python3 "$_ct_main/tools/link_tree.py" "$1" "$_ct_main" "$_ct_tree" 9>&-
  }
  # A tree whose puzzles were not linked, checked out whole. On a small footprint only where the disk has
  # ample room (tools/footprint.py, `whole`); otherwise whole trees would fill it.
  _ct_whole_tree() {
    if ! _ct_small; then git -C "$_ct_tree" reset -q --hard; return; fi
    python3 "$_ct_main/tools/footprint.py" whole "$_ct_tree" && git -C "$_ct_tree" reset -q --hard || return 1
    echo "WORKTREE: made $_ct_tree a whole tree: it cannot share the main checkout's puzzles, and the disk has ample room" >&2
  }
  _ct_make_tree() {
    # Quiet: the first run checks out 45k files and the progress meter writes a
    # line per percent into a log somebody has to read a failure out of.
    # A sparse job (CT_SPARSE set) is made without a checkout and narrowed below,
    # so its first run never writes the 97k puzzle files it will not read.
    # One add at a time: git reads every other tree's record as it adds one, and
    # dies on a record another add has half written ("failed to read .../commondir").
    # The lock covers the record alone; a full tree's files are written after it.
    # A small footprint links the puzzles to the main checkout's (tools/link_tree.py). Where that
    # cannot be done and the disk is not roomy (_ct_whole_tree) the job stops. The empty tree is tried again next run.
    { (
      flock -w 60 5 || exit 1
      git -C "$_ct_main" worktree add -q --detach --no-checkout "$_ct_tree" origin/master 5>&-
    ) 5>"$(git -C "$_ct_main" rev-parse --path-format=absolute --git-common-dir)/ct-worktree-add.lock" &&
      { [ -n "${CT_SPARSE:-}" ] || _ct_link fill || _ct_whole_tree; }; } || {
      echo "WORKTREE: cannot create $_ct_tree" >&2
      _ct_tree=""
    }
  }
  if [ ! -d "$_ct_tree/.git" ] && [ ! -f "$_ct_tree/.git" ]; then _ct_make_tree; fi

  # A tree added and never checked out (its start was killed) is still to be filled.
  if [ -n "$_ct_tree" ] && [ -z "${CT_SPARSE:-}" ] &&
    [ ! -e "$(git -C "$_ct_tree" rev-parse --path-format=absolute --git-path index)" ]; then
    _ct_link fill || ! _ct_small || _ct_whole_tree || {
      echo "WORKTREE: $_ct_tree cannot share the main checkout's puzzles, and this machine has no room for a whole tree" >&2
      _ct_tree=""
    }
  fi

  # A sparse tree holds only the directories the job reads. A job names them in
  # CT_SPARSE (space-separated, cone mode; the repo root's files always stay) before
  # sourcing this; most of the repo's 1.5 GB is puzzles/, which the small jobs
  # never open. An existing full tree converts in place on its next run, and a
  # job that drops CT_SPARSE gets its full tree back. A job whose reads cannot be
  # pinned down leaves CT_SPARSE unset: a full checkout is the safe default.
  # sparse-checkout keeps its settings in the tree's own config.worktree, so the
  # main checkout and the other trees are not narrowed.
  # Puzzles and the raw fetch caches are untracked or live in puzzles/, and a
  # sparse set never deletes an untracked file: nothing fetched is lost.
  # A widening cut off halfway (a `disable` killed partway) leaves files outside the cone while the
  # list still reads narrow. Git then hashes each of them at every status and reset: 84k held a tick past its
  # 600 s limit (2026-12-29). Deleted unread, so a run killed partway has less to do next time. Only in a
  # tick's tree with nothing to salvage: it files nothing, and the reset would discard an edit there anyway.
  _ct_drop_strays() {
    [ "${CT_TICK:-0}" = 1 ] && [ -z "${CT_SALVAGE_PATHS:-}" ] || return 0
    local d gone strays=()
    while IFS= read -r d; do
      case " .claude $CT_SPARSE " in *" $d "* | *" $d/"*) continue ;; esac
      [ -d "$_ct_tree/$d" ] && [ ! -L "$_ct_tree/$d" ] && strays+=("$d")
    done < <(git -C "$_ct_tree" ls-tree -d --name-only HEAD 2>/dev/null)
    [ ${#strays[@]} -gt 0 ] || return 0
    # expectFilesOutsideOfPatterns: list the index without a stat of every entry first.
    gone="$(cd "$_ct_tree" && git -c sparse.expectFilesOutsideOfPatterns=true ls-files -z -- "${strays[@]}" |
      xargs -0 -r rm -fv -- | wc -l)"
    (cd "$_ct_tree" && find "${strays[@]}" -depth -type d -empty -delete)
    [ "$gone" -gt 0 ] || return 0
    echo "WORKTREE: removed $((gone)) files left outside the narrow tree $_ct_tree" >&2
    git -C "$_ct_tree" sparse-checkout reapply >/dev/null 2>&1 ||
      echo "WORKTREE: sparse-checkout reapply failed in $_ct_tree" >&2
  }
  _ct_narrow() {
    if [ -n "${CT_SPARSE:-}" ]; then
      # .claude is in the cone: it holds a tracked file, so the share link made
      # below for a tree without it read as that file deleted, and no sparse
      # tree counted as clean (CT_REMOVE_TREE and tree_sweep kept them all).
      [ -L "$_ct_tree/.claude" ] && rm -f "$_ct_tree/.claude"
      # Narrowed to these already: `set` would visit every one of the index's 100k entries and write it again, each
      # start (25-110 s of a tick's setup on a busy host, 2026-12-27); asking takes a third of a second.
      # shellcheck disable=SC2086  # CT_SPARSE is a word list
      if ! { [ -e "$(_ct_index)" ] &&
        [ "$(git -C "$_ct_tree" sparse-checkout list 2>/dev/null | sort)" = "$(printf '%s\n' .claude $CT_SPARSE | sort)" ]; }; then
        # shellcheck disable=SC2086  # CT_SPARSE is a word list
        git -C "$_ct_tree" sparse-checkout set --cone .claude $CT_SPARSE >/dev/null 2>&1 ||
          echo "WORKTREE: sparse-checkout set failed in $_ct_tree — it stays as it is" >&2
      fi
      _ct_drop_strays
    elif [ "$(git -C "$_ct_tree" config --worktree --get core.sparseCheckout 2>/dev/null)" = true ]; then
      # git writes every puzzle out as the tree's own: without the stamp, this start's refresh shares them again.
      rm -f "$(git -C "$_ct_tree" rev-parse --absolute-git-dir)/ct-linked"
      git -C "$_ct_tree" sparse-checkout disable >/dev/null 2>&1 || true
    fi
  }
  # The index file of the tree, and whether git can read it. A job killed while its tree was being made
  # leaves none, and one killed while git wrote it, or a disk that lost it, leaves one git refuses.
  _ct_index() { git -C "$_ct_tree" rev-parse --path-format=absolute --git-path index; }
  _ct_index_reads() { [ -e "$(_ct_index)" ] && git --no-optional-locks -C "$_ct_tree" ls-files --cached -- .gitattributes >/dev/null 2>&1; }
  # The tree given up on and made afresh: only when its HEAD holds no commit origin/master lacks. A tree
  # its job removes anyway goes; any other is moved aside, for what it holds untracked.
  _ct_remake_tree() {
    local lacks aside
    lacks="$(git -C "$_ct_tree" cherry origin/master HEAD 2>/dev/null)" && [ -z "$lacks" ] || return 1
    if [ "${CT_REMOVE_TREE:-0}" = 1 ]; then
      rm -rf "$_ct_tree"
    else
      aside="$_ct_tree.broken-$(date +%Y%m%d-%H%M%S)"
      mv "$_ct_tree" "$aside" || return 1
      echo "WORKTREE: $_ct_tree could not be checked out; moved aside to $aside" >&2
    fi
    git -C "$_ct_main" worktree prune >/dev/null 2>&1
    echo "WORKTREE: making $_ct_tree again" >&2
    _ct_make_tree
    [ -n "$_ct_tree" ] && _ct_narrow && { [ -e "$(_ct_index)" ] || git -C "$_ct_tree" reset -q --hard; }
  }
  if [ -n "$_ct_tree" ]; then
    # A killed git's lock, before anything takes the index: it fails the narrowing, the first checkout and the
    # reset alike. The lease says no run of this job is live, and index_lock_stale that no git is.
    . "$_ct_main/tools/index_lock.sh"
    # sparse-checkout takes a lock of its own, and one left behind fails every narrowing after it.
    for _ct_lock in "$(git -C "$_ct_tree" rev-parse --path-format=absolute --git-path info/sparse-checkout).lock" "$(_ct_index).lock"; do
      if index_lock_stale "$_ct_lock" "$_ct_tree"; then
        echo "WORKTREE: clearing an old ${_ct_lock##*/} from $(date -r "$_ct_lock" '+%H:%M') with no live git behind it" >&2
        rm -f "$_ct_lock"
      fi
    done
    if ! _ct_index_reads; then
      # An index git cannot read is made again from HEAD, the files left as they are, so a dropped run's
      # edits still show as edits to what sets them aside and salvages them below.
      if [ -e "$(_ct_index)" ]; then
        echo "WORKTREE: the index of $_ct_tree cannot be read; making it again from HEAD" >&2
        mv -f "$(_ct_index)" "$(_ct_index).unreadable"
        git -C "$_ct_tree" reset -q --mixed || rm -f "$(_ct_index)"
      fi
    fi
    _ct_narrow
    # A tree just added with --no-checkout has no index, and git then reads every
    # file of HEAD as staged for deletion: the salvage below would commit a "Drop"
    # for each puzzle, and the next run push them. It has nothing to salvage.
    if [ ! -e "$(git -C "$_ct_tree" rev-parse --path-format=absolute --git-path index)" ]; then
      git -C "$_ct_tree" reset -q --hard || _ct_remake_tree || {
        echo "WORKTREE: cannot check out $_ct_tree" >&2
        _ct_tree=""
      }
    fi
  fi

  if [ -n "$_ct_tree" ]; then
    # Objects come through the main checkout because that is where the remote
    # is configured; the worktree shares the store, so the fetch is one fetch.
    _ct_lap tree
    _ct_fetch -C "$_ct_main" fetch -q origin master || {
      echo "WORKTREE: fetch failed or timed out — working from whatever origin/master was last known" >&2
    }
    _ct_lap fetch
    # CT_NO_FOLLOW: a small unit's start leaves the main checkout to the jobs that take minutes anyway.
    [ "${CT_NO_FOLLOW:-0}" = 1 ] || _ct_follow_origin
    _ct_lap follow
    # A run the reset below would rob of its edits, stopped by a restart or its
    # unit's time limit, has them set aside beside its record first, for the
    # next launch of its puzzle to put back (tools/puzzle_worker.sh).
    ( . "$_ct_main/tools/puzzle_worker.sh" && worker_set_aside_tree "$_ct_tree" )
    # A job that files into git as it goes (tools/durable.sh) sets
    # CT_SALVAGE_PATHS: any local commit a dropped run (SIGKILL, OOM, reboot,
    # a failed push) left, and what it filed under those paths uncommitted
    # (none when set empty), is pushed here before the reset below discards it.
    if [ -n "${CT_SALVAGE_PATHS+set}" ]; then
      _ct_salvage "$_ct_tree" "$_ct_job" || {
        echo "WORKTREE: cannot salvage $_ct_tree — the dropped run's work is parked, not reset" >&2
        _ct_tree=""
      }
    fi
    # What the tree is reset to. A job that salvages (CT_SALVAGE_PATHS: the burn) has just handed its
    # commits to tools/push_puzzle_commit.sh, which holds them in its batch (refs/push-batch/tip) until
    # the window opens, up to PUSH_BATCH_SECS later: they are not on origin/master yet. Reset to
    # origin/master alone, the tree lost every puzzle the last burn had annotated and not yet pushed,
    # read them as un-annotated, queued them and paid for each a second time (12-10: 187 of the 189
    # puzzles the burn started twice had been salvaged into the batch at the previous burn's end;
    # tools/durable.sh and the burn's sync_tree move onto the same --sync-target mid-run).
    _ct_lap salvage
    _ct_onto=origin/master
    if [ -n "${CT_SALVAGE_PATHS+set}" ] && [ -n "$_ct_tree" ]; then
      _ct_pp="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/push_puzzle_commit.sh"
      _ct_onto=$(cd "$_ct_tree" && bash "$_ct_pp" --sync-target 2>/dev/null) || _ct_onto=origin/master
      [ -n "$_ct_onto" ] || _ct_onto=origin/master
    fi
    # Tracked files back to the branch, untracked state left alone. A leftover
    # from a crashed run is discarded here rather than committed tonight.
    # Already there and clean (the common case on a relaunch) is left alone:
    # the reset rewrites the index of a 57k-file tree, ~55 MB/min of reads.
    if [ "$(git --no-optional-locks -C "$_ct_tree" rev-parse HEAD)" = "$(git --no-optional-locks -C "$_ct_tree" rev-parse "$_ct_onto")" ] &&
      git --no-optional-locks -C "$_ct_tree" diff-index --quiet HEAD -- 2>/dev/null; then
      :
    elif ! git -C "$_ct_tree" reset -q --hard "$_ct_onto"; then
      # A lock taken since the one cleared above: a git that ended meanwhile, or one killed.
      if index_lock_stale "$_ct_lock" "$_ct_tree"; then
        echo "WORKTREE: clearing an old index.lock from $(date -r "$_ct_lock" '+%H:%M') with no live git behind it" >&2
        rm -f "$_ct_lock"
      fi
      git -C "$_ct_tree" reset -q --hard "$_ct_onto" || {
        echo "WORKTREE: cannot reset $_ct_tree" >&2
        _ct_tree=""
      }
    fi
  fi

  if [ -n "$_ct_tree" ]; then
    # A small footprint shares again, once a day, the puzzles both checkouts have replaced since.
    _ct_lap reset
    [ -n "${CT_SPARSE:-}" ] || _ct_link refresh || true
    _ct_lap link
    # When this tree last started a run: tools/tree_sweep.py removes a tree, when the disk is short,
    # whose job has not run for a while, and this is the clock it reads.
    touch "$(git -C "$_ct_tree" rev-parse --absolute-git-dir)/ct-last-run" 2>/dev/null || true
    # A split index: the 10 MB index (45k files) was rewritten whole by every
    # git add, reset, commit and checkout of every puzzle, ~1 GB an hour of SSD
    # writes from the burn alone. Split, a change writes only the few entries
    # that differ from a shared base file. Idempotent; best effort.
    git -C "$_ct_tree" update-index --split-index >/dev/null 2>&1 || true
    # Git keeps a replaced shared base file two weeks by default; one ~10 MB
    # base is made every few minutes per busy tree (2+ GB a day under .git/
    # worktrees/). Drop the unreferenced ones after an hour. "now" raced: one git
    # process wrote a new base and deleted the old one while another still read
    # an index naming it ("sharedindex.<sha>: index file open failed"). An hour
    # outlasts any git process and still stops the leak (a new base is rare, see
    # maxPercentChange below).
    git -C "$_ct_tree" config splitIndex.sharedIndexExpire 1.hour.ago >/dev/null 2>&1 || true
    # The split index's delta holds every entry changed since its base and is
    # written whole by each git add/commit/reset, so at git's default of 20% it
    # grows large; at 2% it stays small and a new 10 MB base is made only every
    # ~90 puzzle commits, ~15x less written. (The ~3 MB index measured 10-25 was
    # mostly the untracked cache, not this delta: see untrackedCache below.)
    git -C "$_ct_tree" config splitIndex.maxPercentChange 2 >/dev/null 2>&1 || true
    # The index also carries the untracked cache (UNTR extension) when the shared
    # config has core.untrackedCache=true. Measured 10-25 on the burn tree: a
    # 2.77 MB index was 2.61 MB UNTR and only ~0.13 MB split delta, rewritten
    # whole ~83 times per 10 min, ~1.4 GB/h. "keep" leaves the main checkout's
    # own cache alone (shared config) and drops it here: the index fell to 156 KB.
    git -C "$_ct_tree" config core.untrackedCache keep >/dev/null 2>&1 || true
    git -C "$_ct_tree" update-index --no-untracked-cache >/dev/null 2>&1 || true
    # The puzzle shims (puzzles/<id>.js[.gz], untracked build output) were ~3 GB
    # of every tree that had rebuilt them. Only a node harness reads one, and it
    # makes what it lacks (tools/reindex.js), so the last run's go here and
    # CT_SHIMS_ON_DEMAND (tools/fetch_puzzle.py) has the rebuild make none back.
    if [ -d "$_ct_tree/puzzles" ]; then
      find "$_ct_tree/puzzles" -maxdepth 1 -type f \( -name '*.js' -o -name '*.js.gz' \) -delete 2>/dev/null || true
    fi
    export CT_SHIMS_ON_DEMAND=1
    # The generated files are not tracked, so a tree just reset to origin/master
    # has either none of them (a tree made tonight) or the ones the last run
    # left, describing files the reset has since changed. A job that reads
    # them — and every page in the tree names them by content hash — does so
    # long before its own build step, so they are rebuilt once, here, where
    # the tree changed. A script that reads none of them sets
    # CT_GENERATED=none (unexported) before sourcing this and gets no rebuild;
    # one that needs them only on some path calls ct_generated there.
    _ct_lap index
    [ "${CT_GENERATED:-}" = none ] || ct_generated "$_ct_tree"
    # One copy of each, in the main checkout, reached from everywhere.
    # tools/data/minutecryptic/ is the Minute Cryptic archive: its daily
    # clue is offered only on the day, so every tree a daily unit runs in
    # must write to the one copy.
    for _ct_share in .claude .alert-state .usage_cache.json tools/data/minutecryptic; do
      { [ -e "$_ct_tree/$_ct_share" ] || [ -L "$_ct_tree/$_ct_share" ]; } && continue
      [ -e "$_ct_main/$_ct_share" ] || continue
      ln -s "$_ct_main/$_ct_share" "$_ct_tree/$_ct_share"
    done
    _ct_lap generated
    [ $((SECONDS - _ct_lap_from)) -lt "${CT_LAP_SAY:-30}" ] ||
      echo "WORKTREE: setup of $_ct_tree took $((SECONDS - _ct_lap_from))s:$_ct_laps"
    # The unit's limit counts from here (tools/unit_queue.py UNIT_READY), and so does its soft deadline.
    if [ -n "${UNIT_READY:-}" ]; then
      : >"$UNIT_READY"
      [ -z "${CT_UNIT_DEADLINE:-}" ] || export CT_UNIT_DEADLINE=$((CT_UNIT_DEADLINE + SECONDS - _ct_lap_from))
    fi
    export CT_IN_WORKTREE=1
    export CT_MAIN_CHECKOUT="$_ct_main"
    echo "=== running in $_ct_tree @ $(git -C "$_ct_tree" rev-parse --short HEAD) ==="
    # Sourced, not run: bash reads a script FILE as it goes, and the job's own
    # publish rebases this tree, so a rebase that rewrites the script would
    # resume the new file at the old byte offset. `.` reads the whole file
    # before running any of it. $0 stays the tree's path for dirname "$0".
    if [ "${CT_REMOVE_TREE:-0}" != 1 ]; then
      exec /bin/bash -c '. "$0"' "$_ct_tree/tools/$(basename "$0")" "$@"
    fi
    # A job that sets CT_REMOVE_TREE=1 has a tree that rebuilds in seconds (a
    # sparse one), so it is not kept between runs: the job runs as a child,
    # not exec'd, and the tree goes when it ends. Only when nothing is left in
    # it that the next run's reset would have saved: no commit origin/master
    # lacks, and no edit to a tracked file. `git worktree prune` then drops the
    # record, or the next `worktree add` fails "could not get its own worktree".
    _ct_rc=0
    /bin/bash -c '. "$0"' "$_ct_tree/tools/$(basename "$0")" "$@" || _ct_rc=$?
    if [ -z "$(git -C "$_ct_tree" cherry origin/master HEAD 2>/dev/null)" ] &&
       [ -z "$(git -C "$_ct_tree" status --porcelain --untracked-files=no 2>/dev/null)" ]; then
      rm -rf "$_ct_tree"
      git -C "$_ct_main" worktree prune >/dev/null 2>&1 || true
    fi
    exit "$_ct_rc"
  fi

  # No worktree, no run. The main checkout is not a fallback: it has other
  # writers, and "clean and at origin/master" is a snapshot, not a lease —
  # it says nothing about the edit that lands a minute later. A job that rebases
  # over one wedges that tree with a conflict it cannot resolve and throws away
  # the annotation it just paid for. Stopping costs one window; the next run
  # clears whatever was stuck and gets its worktree back.
  echo "WORKTREE: no worktree for $_ct_job under ${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher} — stopping without running." >&2
  . "$_ct_main/tools/alert.sh" 2>/dev/null &&
    alert "$_ct_job could not get its own worktree and will not run in the main checkout. Nothing ran and nothing was spent. Fix the worktree under ${CT_WORKTREE_ROOT:-$HOME/.cryptic-teacher}."
  exit 1
fi

# Retry one fetch+rebase+push attempt through the ref-lock race two worktrees
# of the SAME repo can hit on refs/remotes/origin/master: this job and its
# sibling (daily_update.sh's nightly run and prereset_backfill.sh's burn, or
# two runs of the same job) each keep their own worktree but share one
# .git, and so one refs/remotes/origin/master. A fetch or push that lands
# while the other is mid-fetch/push fails with "cannot lock ref
# 'refs/remotes/origin/master': is at X but expected Y" — the ref moved
# under us, not a real disagreement, so redoing the whole attempt against
# wherever it landed clears it.
#
# $1 names a function that performs one whole attempt (fetch, rebase, any
# conflict handling, push) and returns its exit status; everything it writes
# to stdout/stderr is preserved either way. The attempt returns
# PUSH_RACED (75) when its push was refused because origin moved after its
# fetch (push_or_raced below): another worktree published in between, so the
# attempt is redone against the new tip too. Any other failure returns
# immediately — retrying a real conflict would only spin.
PUSH_RACED=75
# git push origin HEAD:master, returning PUSH_RACED when the only refusal is
# that origin is no longer an ancestor of HEAD (another push landed since this
# attempt's fetch). Read from --porcelain, git's machine-readable push report.
push_or_raced() {
  local out rc
  # Never push a big file outside puzzles/ that is not allowlisted (tools/check_file_sizes.py).
  out=$(python3 tools/check_file_sizes.py --range origin/master HEAD 2>&1) && rc=0 || rc=$?
  [ "$rc" -eq 1 ] && { printf '%s\npush refused: file over the size limit\n' "$out" >&2; return 1; }
  # Inline, not tools/same_history.sh: tests source this file from trees without it.
  git merge-base HEAD origin/master >/dev/null 2>&1 \
    || { echo "HEAD shares no history with origin/master — this tree predates the history squash; hard-reset it to origin/master and redo the work" >&2; return 1; }
  out=$(git push --porcelain -q origin HEAD:master 2>&1)
  rc=$?
  [ "$rc" -eq 0 ] && return 0
  printf '%s\n' "$out" >&2
  # A here-string: under pipefail, grep -q closing a pipe early kills printf and hides the match.
  grep -qE '^!	[^	]*	\[rejected\] \((fetch first|non-fast-forward)\)$' <<< "$out" && return "$PUSH_RACED"
  return "$rc"
}

push_race_retry() {
  local fn="$1" attempt out rc
  # 12 attempts, jittered: the burn and the filers push every few seconds, and
  # five fixed-step tries lost that race (blog-facts, 10-11).
  for attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
    out=$("$fn" 2>&1)
    rc=$?
    [ -n "$out" ] && printf '%s\n' "$out" >&2
    [ "$rc" -eq 0 ] && return 0
    [ "$rc" -eq "$PUSH_RACED" ] || grep "cannot lock ref" <<< "$out" >/dev/null || return "$rc"
    echo "push race: origin/master moved under us (attempt $attempt) — retrying" >&2
    sleep "$(( (attempt < 4 ? attempt : 4) + RANDOM % 3 ))"
  done
  return "$rc"
}
