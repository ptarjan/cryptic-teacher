#!/bin/bash
# Which tree does a scheduled job end up running in? Checked by running one.
#
# tools/nightly_worktree.sh has two outcomes — its own worktree, or nothing at
# all — and they differ only in what the job then reads out of the tree, so
# neither announces itself as wrong. There is no third: the main checkout is
# refused in every state, because a job sharing a tree with a person wedges it.
#
# Run standalone or from tools/smoke_test.js.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$ROOT/tests/_check.sh"
check() { got_want "$@"; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git config --global --get init.defaultBranch >/dev/null 2>&1 || true

# A repo with an origin, and a job that reports nothing but the tree it woke up
# in. The two builders stand in for the generated output the helper rebuilds
# after a reset; each leaves a marker in the tree it was run from.
git init -q --bare "$tmp/origin.git"
git init -q "$tmp/main"
mkdir -p "$tmp/main/tools"
cp "$ROOT/tools/nightly_worktree.sh" "$ROOT/tools/same_history.sh" "$ROOT/tools/unstage_unparsable.sh" "$ROOT/tools/commit_puzzles.sh" "$ROOT/tools/drop_clues_only_twin.py" "$ROOT/tools/commit_subject.py" "$ROOT/tools/renamed_ids.py" "$ROOT/tools/gitlog_cache.py" "$ROOT/tools/gitio.py" "$ROOT/tools/alert.sh" "$ROOT/tools/puzzle_worker.sh" "$ROOT/tools/index_lock.sh" "$ROOT/tools/low_cpu.sh" "$ROOT/tools/json_merge.py" "$ROOT/tools/drop_credit.py" "$ROOT/tools/reapply_annotation.py" "$ROOT/tools/puzzle_schema.py" "$ROOT/tools/push_puzzle_commit.sh" "$ROOT/tools/push_store.sh" "$ROOT/tools/yield_cpu.sh" "$tmp/main/tools/"
mkdir -p "$tmp/main/tools/data" && cp "$ROOT/tools/data/puzzle.schema.json" "$tmp/main/tools/data/"
for stub in fetch_puzzle build_abbreviations; do
  printf '%s\n' '#!/usr/bin/env python3' 'import os, sys' \
    'open(os.path.basename(sys.argv[0]) + ".ran", "w").close()' \
    > "$tmp/main/tools/$stub.py"
done
cat > "$tmp/main/tools/faketask.sh" <<'JOB'
#!/bin/bash
. "$(dirname "$0")/../tools/nightly_worktree.sh"
echo "RAN IN $(cd "$(dirname "$0")/.." && pwd)"
JOB
chmod +x "$tmp/main/tools/faketask.sh"
printf ".*.tree.lock\n__pycache__/\n" > "$tmp/main/.gitignore"
git -C "$tmp/main" add -A
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm init
git -C "$tmp/main" remote add origin "$tmp/origin.git"
git -C "$tmp/main" push -q origin HEAD:master
git -C "$tmp/main" branch -q -M master
git -C "$tmp/main" fetch -q origin master

run() { # run() <worktree-root> -> the job's output, stderr folded in
  ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$1" \
    bash "$tmp/main/tools/faketask.sh" 2>&1
}

# 1. The happy path, and the baseline the next two are read against.
got="$(run "$tmp/trees" | grep '^RAN IN ')"
check "a job gets its own worktree" "$got" "RAN IN $tmp/trees/faketask"

# Generated output is gitignored, so the reset that pins the tree to
# origin/master deletes it and a tree made tonight never had it. The job reads
# it — and stamps pages that name it by content hash — long before its own
# build step, so a tree handed over without it fails the job, not the helper.
for built in fetch_puzzle.py.ran build_abbreviations.py.ran; do
  check "the worktree has its $built rebuilt after the reset" \
    "$([ -e "$tmp/trees/faketask/$built" ] && echo yes || echo no)" "yes"
done

# A job that reads none of them at start (CT_GENERATED=none) gets no rebuild,
# and one that needs them on some later path builds them there (ct_generated).
cat > "$tmp/main/tools/lazytask.sh" <<'JOB'
#!/bin/bash
CT_GENERATED=none
. "$(dirname "$0")/../tools/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
echo "AT START $(ls ./*.ran 2>/dev/null | wc -l | tr -d ' ')"
ct_generated "$PWD"
echo "ON DEMAND $(ls ./*.ran 2>/dev/null | wc -l | tr -d ' ')"
JOB
git -C "$tmp/main" add tools/lazytask.sh
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm lazytask
git -C "$tmp/main" push -q origin HEAD:master
got="$(ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/trees" bash "$tmp/main/tools/lazytask.sh" 2>&1 | grep -E '^(AT START|ON DEMAND)' | tr '\n' ' ')"
check "CT_GENERATED=none skips the start rebuild; ct_generated builds them later" "$got" "AT START 0 ON DEMAND 2 "

# A job's publish rebases its own tree, which can rewrite the running script.
# Bash reads a script file as it goes, so the rest of the run must come from
# the script as it was when the run began.
cat > "$tmp/main/tools/selfedit.sh" <<'JOB'
#!/bin/bash
. "$(dirname "$0")/../tools/nightly_worktree.sh"
printf '%s\n' '#!/bin/bash' '# a first line much longer than the one it replaces, as a rebase brings it ...' \
  'echo "THE REWRITE RAN"' 'exit' > "$0"
JOB
# Longer than bash's read buffer, so the rest is read from the file later.
for _ in $(seq 400); do echo "# padding padding padding padding padding padding" >> "$tmp/main/tools/selfedit.sh"; done
echo 'echo "THE ORIGINAL FINISHED"' >> "$tmp/main/tools/selfedit.sh"
git -C "$tmp/main" add tools/selfedit.sh
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm selfedit
git -C "$tmp/main" push -q origin HEAD:master
got="$(ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/trees" timeout 20 \
  bash "$tmp/main/tools/selfedit.sh" 2>&1 | grep -v '^===')"
check "a run whose script is rewritten mid-run finishes as it began" "$got" "THE ORIGINAL FINISHED"
git -C "$tmp/main" rm -q tools/selfedit.sh
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm "no selfedit"
git -C "$tmp/main" push -q origin HEAD:master

# 2. An index.lock outlives the process that took it — nothing in git ever
#    clears one — so a single crashed command otherwise fails every future run
#    of the job in the same way, forever.
lock="$(git -C "$tmp/trees/faketask" rev-parse --git-dir)/index.lock"
: > "$lock"
touch -t 200001010000 "$lock"
out="$(run "$tmp/trees")"
check "a stale index.lock is cleared, not waited on" \
  "$(echo "$out" | grep -c 'clearing an old index.lock')" "1"
check "and the job still gets its worktree" \
  "$(echo "$out" | grep '^RAN IN ')" "RAN IN $tmp/trees/faketask"

# 2a. sparse-checkout's own lock is left behind the same way, and fails every narrowing after it.
lock="$(git -C "$tmp/trees/faketask" rev-parse --path-format=absolute --git-path info/sparse-checkout).lock"
mkdir -p "${lock%/*}"
: > "$lock"
touch -t 200001010000 "$lock"
out="$(run "$tmp/trees")"
check "a stale sparse-checkout.lock is cleared too" \
  "$(echo "$out" | grep -c 'clearing an old sparse-checkout.lock')/$([ -e "$lock" ] && echo held || echo gone)" "1/gone"

# 2b. A run in flight holds its tree. A second fire must not reset it: the reset
#     discards everything the live run has written but not yet committed.
echo inflight >> "$tmp/trees/faketask/tools/faketask.sh"
exec 8>"$tmp/main/.faketask.tree.lock"
flock -n 8
out="$(run "$tmp/trees")"
exec 8>&-
check "a second fire leaves a held tree alone" "$(echo "$out" | grep -c '^RAN IN ')" "0"
check "and the live run's uncommitted edit survives" \
  "$(grep -c inflight "$tmp/trees/faketask/tools/faketask.sh")" "1"
git -C "$tmp/trees/faketask" checkout -q -- tools/faketask.sh

# 2c. Starting the job from inside its worktree, or in place, skips the reset
#     but writes to the same tree, so it needs the same lease. A hand start of
#     the burn that bypassed it would lose annotations.
exec 8>"$tmp/main/.faketask.tree.lock"
flock -n 8
for how in CT_IN_WORKTREE CT_NO_WORKTREE; do
  out="$(env "$how=1" ALERT_ENV_FILE=/nonexistent \
    bash "$tmp/trees/faketask/tools/faketask.sh" 2>&1)"
  check "a $how=1 start leaves a held tree alone" "$(echo "$out" | grep -c '^RAN IN ')" "0"
done
exec 8>&-
out="$(CT_IN_WORKTREE=1 ALERT_ENV_FILE=/nonexistent bash "$tmp/trees/faketask/tools/faketask.sh" 2>&1)"
check "and runs once the lease is free" "$(echo "$out" | grep '^RAN IN ')" "RAN IN $tmp/trees/faketask"

# 3. With no worktree to be had, nothing runs. The main checkout is the only
#    other tree, and it is refused in the state that looks safest too: clean and
#    at origin/master is a snapshot, and says nothing about the edit that lands
#    while the job is mid-rebase.
: > "$tmp/blocked"   # a file where the worktree root wants a directory
out="$(run "$tmp/blocked/trees")"
check "a clean checkout at origin/master is refused" \
  "$(echo "$out" | grep -c 'stopping without running')" "1"
check "and nothing runs there" "$(echo "$out" | grep -c '^RAN IN ')" "0"

# 4. Behind origin/master it is refused for a second reason as well: a job that
#    plans from a stale corpus hands out work that is already pushed.
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -q --allow-empty -m ahead
git -C "$tmp/main" push -q origin master
git -C "$tmp/main" reset -q --hard HEAD~1
out="$(run "$tmp/blocked/trees")"
check "a checkout behind origin/master is refused" \
  "$(echo "$out" | grep -c '^RAN IN ')" "0"

# 5. And dirty, for a third: the job would sweep somebody's unstaged work into
#    its own commit.
git -C "$tmp/main" merge -q --ff-only origin/master
echo dirt >> "$tmp/main/tools/faketask.sh"
out="$(run "$tmp/blocked/trees")"
check "a dirty checkout is refused" \
  "$(echo "$out" | grep -c '^RAN IN ')" "0"
git -C "$tmp/main" checkout -q -- tools/faketask.sh

# 6. The main checkout follows origin/master at every job start. A local edit
#    that is provably nothing — origin/master's own content, or index.html
#    differing only by asset stamps — is put back rather than left to block it;
#    any other edit leaves it behind and says so in an alert.
git clone -q -b master "$tmp/origin.git" "$tmp/other"
upstream() { # upstream <file> <content>: commit and push from another clone
  printf '%s\n' "$2" > "$tmp/other/$1"
  git -C "$tmp/other" add -A
  git -C "$tmp/other" -c user.email=t@t -c user.name=t commit -qm "$1"
  git -C "$tmp/other" push -q origin HEAD:master
}
at_origin() { git -C "$tmp/main" fetch -q origin master
  [ "$(git -C "$tmp/main" rev-parse HEAD)" = "$(git -C "$tmp/main" rev-parse origin/master)" ] && echo yes || echo no; }
git -C "$tmp/main" checkout -q master
git -C "$tmp/main" merge -q --ff-only origin/master
cp "$ROOT/tools/stamp_assets.py" "$tmp/other/tools/"
printf 'x\n' > "$tmp/other/idx.js"
upstream index.html '<script src="idx.js"></script>'
upstream manifest.toml 'schedule = "twice a day"'
out="$(run "$tmp/trees")"
check "a clean checkout behind origin/master is fast-forwarded" "$(at_origin)" yes

upstream manifest.toml 'schedule = "hourly"'
printf '%s\n' 'schedule = "hourly"' > "$tmp/main/manifest.toml"
out="$(run "$tmp/trees")"
check "an edit origin/master already holds does not block it" "$(at_origin)" yes
check "and raises no alert" "$(echo "$out" | grep -c '^ALERT: ')" 0

upstream index.html '<script src="idx.js"></script>
<p>new</p>'
(cd "$tmp/main" && python3 tools/stamp_assets.py >/dev/null 2>&1)
check "the stamp really dirtied index.html" "$(git -C "$tmp/main" diff --name-only)" index.html
out="$(run "$tmp/trees")"
check "asset stamps in index.html do not block it" "$(at_origin)" yes
check "and leave it as stored" "$(git -C "$tmp/main" status --porcelain --untracked-files=no)" ""

upstream manifest.toml 'schedule = "daily"'
printf '%s\n' 'schedule = "by hand"' > "$tmp/main/manifest.toml"
out="$(run "$tmp/trees")"
check "a real edit is left where it is" "$(cat "$tmp/main/manifest.toml")" 'schedule = "by hand"'
check "and it wakes the room naming the file" \
  "$(echo "$out" | grep '^ALERT: ' | grep -c 'uncommitted edits to tracked files: manifest.toml')" 1
check "and the job still runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
git -C "$tmp/main" checkout -q -- manifest.toml
out="$(run "$tmp/trees")"
check "once it is put back the next start fast-forwards" "$(at_origin)" yes

# 6b. A lock held on the main checkout is contention, not a stuck checkout: it
#     stays quiet for the first starts, then alerts with its own message once
#     the checkout has stayed behind CT_FF_LOCK_STARTS starts, and a start that
#     gets through clears the count.
upstream manifest.toml 'schedule = "weekly"'
touch "$tmp/main/.git/index.lock"
export CT_FF_RETRY_SLEEP=0 CT_FF_LOCK_STARTS=3
export CT_LOCK_MIN_AGE_SECS=100000   # this lock must stay "fresh" however slow the runs are
out="$(run "$tmp/trees")"
check "a lock-blocked start raises no alert" "$(echo "$out" | grep -c '^ALERT: ')" 0
check "and the job still runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
out="$(run "$tmp/trees")"
check "nor does the second" "$(echo "$out" | grep -c '^ALERT: ')" 0
out="$(run "$tmp/trees")"
check "the third in a row alerts about the lock" \
  "$(echo "$out" | grep '^ALERT: ' | grep -c 'held a lock')" 1
check "without the local-changes advice" \
  "$(echo "$out" | grep '^ALERT: ' | grep -c 'Commit those changes')" 0
rm -f "$tmp/main/.git/index.lock"
out="$(run "$tmp/trees")"
check "once the lock is gone it fast-forwards" "$(at_origin)" yes
check "and clears the count" "$(test -e "$tmp/main/.git/ct-follow-behind" && echo kept || echo gone)" gone
unset CT_FF_RETRY_SLEEP CT_FF_LOCK_STARTS CT_LOCK_MIN_AGE_SECS

# 6c. A fast-forward killed partway (the OOM killer) leaves: an empty index.lock
#     no git holds, tracked files already holding origin/master's content, one
#     cut short (a strict prefix), one emptied, and untracked files origin/master
#     adds, identical or cut short. The next start heals all of it, to the same
#     commit, clean, and sets the untracked files and the lock aside.
body() { awk -v n="$2" 'BEGIN { for (i = 0; i < n; i++) printf "line %s of %s\n", i, "'"$1"'" }'; }
for i in 1 2 3 4 5 6; do body "t$i" 40 > "$tmp/other/t$i.txt"; done
body keep 10 > "$tmp/other/keep.txt"
git -C "$tmp/other" add -A
git -C "$tmp/other" -c user.email=t@t -c user.name=t commit -qm "tracked files"
git -C "$tmp/other" push -q origin HEAD:master
out="$(run "$tmp/trees")"
check "setup: main holds the tracked files" "$(at_origin)" yes
for i in 1 2 3 4 5 6; do body "t$i" 80 > "$tmp/other/t$i.txt"; done
body n1 30 > "$tmp/other/n1.txt"
body n2 30 > "$tmp/other/n2.txt"
body n3 30 > "$tmp/other/n3.txt"
git -C "$tmp/other" add -A
git -C "$tmp/other" -c user.email=t@t -c user.name=t commit -qm "grow them"
git -C "$tmp/other" push -q origin HEAD:master
git -C "$tmp/main" fetch -q origin master
for i in 1 2 3; do git -C "$tmp/main" show "origin/master:t$i.txt" > "$tmp/main/t$i.txt"; done  # written whole
git -C "$tmp/main" show origin/master:t4.txt | head -c 700 > "$tmp/main/t4.txt"                  # cut short
: > "$tmp/main/t5.txt"                                                                          # emptied
git -C "$tmp/main" show origin/master:n1.txt > "$tmp/main/n1.txt"                               # untracked, identical
git -C "$tmp/main" show origin/master:n2.txt | head -c 100 > "$tmp/main/n2.txt"                 # untracked, cut short
: > "$tmp/main/.git/index.lock"
touch -d '10 minutes ago' "$tmp/main/.git/index.lock"
out="$(run "$tmp/trees")"
check "a killed fast-forward's wreckage ends at origin/master" "$(at_origin)" yes
check "and the checkout is clean" "$(git -C "$tmp/main" status --porcelain)" ""
check "the stale index.lock is gone" "$(test -e "$tmp/main/.git/index.lock" && echo kept || echo gone)" gone
check "it and the untracked files are set aside, not deleted" \
  "$(cd "$tmp/main/.git/ct-aside" && find . -type f | sed 's#^\./[^/]*/##' | sort | tr '\n' ' ')" "index.lock n1.txt n2.txt "
check "all the tracked ones came back in one checkout" "$(echo "$out" | grep -c 'put back [0-9]* file')" 1
check "and no alert was raised" "$(echo "$out" | grep -c '^ALERT: ')" 0
rm -rf "$tmp/main/.git/ct-aside"

# A local edit and a differing untracked file are left alone: the start still
# alerts, and the checkout stays behind.
for i in 1 2; do body "t$i" 120 > "$tmp/other/t$i.txt"; done
body n4 30 > "$tmp/other/n4.txt"
git -C "$tmp/other" add -A
git -C "$tmp/other" -c user.email=t@t -c user.name=t commit -qm "grow again"
git -C "$tmp/other" push -q origin HEAD:master
printf 'my edit\n' > "$tmp/main/t1.txt"
git -C "$tmp/main" show origin/master:t2.txt | head -c 50 | sed 's/line/LINE/' > "$tmp/main/t2.txt"
echo mine > "$tmp/main/n4.txt"
: > "$tmp/main/keep.txt"
touch -d '10 minutes ago' "$tmp/main/keep.txt"
out="$(run "$tmp/trees")"
check "a real edit is not put back" "$(cat "$tmp/main/t1.txt")" "my edit"
check "a changed prefix is not a cut-short write" "$(head -c 4 "$tmp/main/t2.txt")" "LINE"
check "a differing untracked file stays" "$(cat "$tmp/main/n4.txt")" mine
check "and the checkout stays behind" "$(at_origin)" no
check "with the alert naming the edits" \
  "$(echo "$out" | grep '^ALERT: ' | grep -c 'uncommitted edits to tracked files')" 1
check "and nothing set aside" "$(test -e "$tmp/main/.git/ct-aside" && echo some || echo none)" none
git -C "$tmp/main" checkout -q -- t1.txt t2.txt
rm -f "$tmp/main/n4.txt"
out="$(run "$tmp/trees")"
check "setup undone: it fast-forwards" "$(at_origin)" yes
check "an emptied file the merge does not change stays emptied" "$(wc -c < "$tmp/main/keep.txt" | tr -d ' ')" 0
git -C "$tmp/main" checkout -q -- keep.txt

# The liveness rule counts this checkout's gits, not another worktree's of the
# same repository (the main checkout holds .claude/worktrees/*).
. "$ROOT/tools/index_lock.sh"
git -C "$tmp/main" worktree add -q --detach "$tmp/main/.claude/wt" >/dev/null 2>&1
mkfifo "$tmp/hold"; exec 8<>"$tmp/hold"
git -C "$tmp/main/.claude/wt" cat-file --batch <"$tmp/hold" >/dev/null & nested_pid=$!
sleep 1
tree_has_live_git "$tmp/main"; check "a git in a nested worktree is not the checkout's" "$?" 1
git -C "$tmp/main" cat-file --batch <"$tmp/hold" >/dev/null & own_pid=$!
sleep 1
tree_has_live_git "$tmp/main"; check "a git in the checkout itself is" "$?" 0
kill "$nested_pid" "$own_pid" 2>/dev/null; exec 8>&-
git -C "$tmp/main" worktree remove --force "$tmp/main/.claude/wt"
rm -rf "$tmp/main/.claude"

# 6. An existing tree is reused, not re-cut: after origin moves, the next start
#    fetches and resets the same worktree to it. A file the reset does not
#    touch (an untracked one, like fetched data) is still there afterwards.
echo kept > "$tmp/trees/faketask/reuse.sentinel"
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -q --allow-empty -m moved
git -C "$tmp/main" push -q origin HEAD:master
out="$(run "$tmp/trees")"
check "a start reuses the existing tree" "$(cat "$tmp/trees/faketask/reuse.sentinel" 2>/dev/null)" "kept"
check "and moves it to the new origin/master" \
  "$(git -C "$tmp/trees/faketask" rev-parse HEAD)" "$(git -C "$tmp/main" rev-parse origin/master)"
rm -f "$tmp/trees/faketask/reuse.sentinel"

# 7. A job that salvages (the burn) hands its unpushed commits to tools/push_puzzle_commit.sh, which holds
#    them in its batch (refs/push-batch/tip) until the window opens: they are not on origin/master yet.
#    The next start must put the tree on the batch, not on origin/master alone. 12-10: the burn restarted
#    with 187 puzzles it had annotated minutes before sitting in the batch, the reset dropped their
#    files from the tree, the plan read them as un-annotated and the burn paid for each a second time.
cat > "$tmp/main/tools/salvagetask.sh" <<'JOB'
#!/bin/bash
CT_SALVAGE_PATHS=""
. "$(dirname "$0")/../tools/nightly_worktree.sh"
echo "RAN IN $(cd "$(dirname "$0")/.." && pwd)"
JOB
chmod +x "$tmp/main/tools/salvagetask.sh"
git -C "$tmp/main" add -A
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm "salvage task"
git -C "$tmp/main" push -q origin HEAD:master
srun() { ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$1" bash "$tmp/main/tools/salvagetask.sh" 2>&1; }
out="$(srun "$tmp/trees")"
check "setup: the salvaging job has its tree" "$(echo "$out" | grep -c '^RAN IN ')" 1
st="$tmp/trees/salvagetask"
mkdir -p "$st/puzzles/s"
echo '{"annotated": true}' > "$st/puzzles/s/batched-1.json"
git -C "$st" add -- puzzles/s/batched-1.json
git -C "$st" -c user.email=t@t -c user.name=t commit -qm "Annotate batched-1" -- puzzles/s/batched-1.json
# What push_puzzle_commit.sh leaves when its window is closed: the replayed commit on the batch ref.
git -C "$st" update-ref refs/push-batch/tip HEAD
git -C "$st" reset -q --hard origin/master
check "setup: the batch holds a puzzle origin/master lacks" \
  "$(git -C "$st" cat-file -e origin/master:puzzles/s/batched-1.json 2>/dev/null && echo on || echo off)" off
out="$(srun "$tmp/trees")"
check "a salvaging job's tree starts on the batch" "$(git -C "$st" rev-parse HEAD)" "$(git -C "$st" rev-parse refs/push-batch/tip)"
check "so the puzzle the last run annotated is still in it" "$(test -f "$st/puzzles/s/batched-1.json" && echo yes || echo no)" yes
check "and the job runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
# A job that does not salvage is unchanged: origin/master.
out="$(run "$tmp/trees")"
check "a job that salvages nothing starts on origin/master" \
  "$(git -C "$tmp/trees/faketask" rev-parse HEAD)" "$(git -C "$tmp/main" rev-parse origin/master)"
# A batch origin has moved under falls back to origin/master (the first offer replays it).
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -q --allow-empty -m "moved again"
git -C "$tmp/main" push -q origin HEAD:master
out="$(srun "$tmp/trees")"
check "a batch that origin/master has moved past is not used as it stands" \
  "$(git -C "$st" rev-parse HEAD)" "$(git -C "$tmp/main" rev-parse origin/master)"

# 8. A sparse job that salvages, in a tree made this minute: the tree has no index yet, so every
#    puzzle reads as deleted, and salvaging that commits (and next time pushes) a "Drop" of each one.
# The last start of 7 pushed its batch, so main catches up before it pushes this task.
git -C "$tmp/main" fetch -q origin master
git -C "$tmp/main" merge -q --ff-only origin/master
sed 's/^CT_SALVAGE_PATHS=""$/CT_SALVAGE_PATHS=""; CT_SPARSE=tools/' "$tmp/main/tools/salvagetask.sh" > "$tmp/main/tools/sparsetask.sh"
chmod +x "$tmp/main/tools/sparsetask.sh"
mkdir -p "$tmp/main/puzzles/s/2001"
echo '{"id": "s-1"}' > "$tmp/main/puzzles/s/2001/s-1.json"
git -C "$tmp/main" add -A
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm "sparse task"
git -C "$tmp/main" push -q origin HEAD:master
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
out="$(ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/trees" bash "$tmp/main/tools/sparsetask.sh" 2>&1)"
sp="$tmp/trees/sparsetask"
check "a new sparse salvaging job runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
check "and drops no puzzle" "$(git -C "$sp" reflog --format=%gs | grep -c 'Drop')" 0
check "and is on origin/master, clean" \
  "$(git -C "$sp" rev-parse HEAD) $(git -C "$sp" status --porcelain --untracked-files=no | wc -l | tr -d ' ')" "$(git -C "$tmp/origin.git" rev-parse master) 0"
check "and leaves puzzles/ out of the tree" "$([ -e "$sp/puzzles" ] && echo yes || echo no)" no

# 8a. A tick's narrow tree that a cut-off widening left files in, its list still narrow: they go.
sed 's/CT_SPARSE=tools$/CT_SPARSE=tools; CT_TICK=1/' "$tmp/main/tools/sparsetask.sh" > "$tmp/main/tools/ticktask.sh"
chmod +x "$tmp/main/tools/ticktask.sh"
git -C "$tmp/main" add tools/ticktask.sh && git -C "$tmp/main" commit -qm "tick task" && git -C "$tmp/main" push -q origin HEAD:master
tick() { HOME="$tmp/home" ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/trees" bash "$tmp/main/tools/ticktask.sh" 2>&1; }
tk="$tmp/trees/ticktask"
out="$(tick)"
mkdir -p "$tk/puzzles/s/2001"
git -C "$tk" show HEAD:puzzles/s/2001/s-1.json > "$tk/puzzles/s/2001/s-1.json"
out="$(tick)"
check "files a cut-off widening left in a tick's narrow tree are removed" \
  "$(echo "$out" | grep -c 'removed 1 files left outside') $([ -e "$tk/puzzles" ] && echo yes || echo no)" "1 no"
check "and the tree is clean, the file still tracked" \
  "$(git -C "$tk" status --porcelain --untracked-files=no | wc -l | tr -d ' ') $(git -C "$tk" ls-files -t puzzles | cut -c1 | sort -u)" "0 S"

# 9. A tree whose making, or whose git, was killed: no index, an index git cannot read, the dead git's
#    lock. Each is mended or made again, and the job runs; a commit origin/master lacks is never dropped for it.
again() { ALERT_ENV_FILE=/nonexistent CT_LOCK_MIN_AGE_SECS=0 CT_WORKTREE_ROOT="$tmp/trees" bash "$tmp/main/tools/sparsetask.sh" 2>&1; }
state() { echo "$(git -C "$sp" rev-parse HEAD) $(git -C "$sp" status --porcelain --untracked-files=no | wc -l | tr -d ' ')"; }
index="$(git -C "$sp" rev-parse --path-format=absolute --git-path index)"
want="$(git -C "$tmp/origin.git" rev-parse master) 0"

rm -f "$index" "$sp/tools/alert.sh"; : >"$index.lock"; touch -d '10 minutes ago' "$index.lock"
out="$(again)"
check "a half-made tree, no index and a dead lock, runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
check "and is whole again" "$(state)" "$want"
check "and still leaves puzzles/ out" "$([ -e "$sp/puzzles" ] && echo yes || echo no)" no

: >"$index.lock"; echo "upstream" >"$tmp/main/tools/new.txt"   # killed seconds ago, its index whole
git -C "$tmp/main" add tools/new.txt && git -C "$tmp/main" commit -qm "new" && git -C "$tmp/main" push -q origin HEAD:master
want="$(git -C "$tmp/origin.git" rev-parse master) 0"
out="$(again)"
check "a lock left seconds ago by a git that is gone stops no run" \
  "$(echo "$out" | grep -c '^RAN IN ') $(echo "$out" | grep -c 'clearing an old index.lock') $(state)" "1 1 $want"

echo "not an index" >"$index"
out="$(again)"
check "a tree whose index cannot be read runs" "$(echo "$out" | grep -c '^RAN IN ')" 1
check "and is whole again" "$(state)" "$want"

rm -f "$index"; mkdir "$index.lock"   # no checkout can work in this tree at all
out="$(again)"
check "a tree that cannot be checked out is made again" \
  "$(echo "$out" | grep -c '^RAN IN ') $(echo "$out" | grep -c 'making .* again$')" "1 1"
check "and is whole" "$(state)" "$want"
check "and what it was is kept beside it" "$(compgen -G "$sp.broken-*" | wc -l | tr -d ' ')" 1

index="$(git -C "$sp" rev-parse --path-format=absolute --git-path index)"
echo unpushed >"$sp/tools/unpushed.txt"
git -C "$sp" add tools/unpushed.txt
git -C "$sp" commit -q -m "unpushed work"
own="$(git -C "$sp" rev-parse HEAD)"
rm -f "$index"; mkdir "$index.lock"
out="$(again)"
check "one with a commit origin/master lacks is left, and does not run" \
  "$(echo "$out" | grep -c '^RAN IN ') $(echo "$out" | grep -c 'no worktree for') $(git -C "$sp" rev-parse HEAD)" "0 1 $own"


# 10. A job that only reads code (CT_SNAPSHOT) runs what was pushed from a folder that is no tree, and it goes.
cat > "$tmp/main/tools/snaptask.sh" <<'JOB'
#!/bin/bash
CT_SNAPSHOT=tools
. "$(dirname "$0")/nightly_worktree.sh"
cd "$(dirname "$0")/.." || exit 1
echo "RAN IN $PWD at $CT_SNAPSHOT_REV git=$([ -e .git ] && echo yes || echo no) says=$(cat tools/said)"
exit 3
JOB
git -C "$tmp/main" fetch -q origin master
git -C "$tmp/main" reset -q --hard origin/master
echo pushed > "$tmp/main/tools/said"
git -C "$tmp/main" add tools/snaptask.sh tools/said
git -C "$tmp/main" -c user.email=t@t -c user.name=t commit -qm snaptask
git -C "$tmp/main" push -q origin HEAD:master
echo "not pushed" > "$tmp/main/tools/said"
out="$(ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/trees" bash "$tmp/main/tools/snaptask.sh" 2>&1)"
rc=$?
check "a snapshot job runs what was pushed, outside any tree, and its code comes back" \
  "$rc $(echo "$out" | grep '^RAN IN ')" \
  "3 RAN IN $tmp/trees/snaptask.snapshot at $(git -C "$tmp/origin.git" rev-parse master) git=no says=pushed"
check "and its folder goes" "$([ -e "$tmp/trees/snaptask.snapshot" ] && echo yes || echo no)" no

# 11. A small footprint whose tree cannot share puzzles (one disk mounted twice) makes a whole tree only where
# the disk has ample room, at the first making and for a tree added and never checked out. Both helpers are
# stand-ins: a runner has no such disk and no such room.
printf '%s\n' 'import os, sys' \
  'sys.exit({"on": 0, "short": 1, "whole": 0 if os.environ.get("ROOMY") else 1}[sys.argv[1]])' > "$tmp/main/tools/footprint.py"
echo 'raise SystemExit(1)' > "$tmp/main/tools/link_tree.py"
small() { ALERT_ENV_FILE=/nonexistent CT_WORKTREE_ROOT="$tmp/small" ROOMY="$1" bash "$tmp/main/tools/faketask.sh" 2>&1; }
said() { echo "$(echo "$1" | grep -c '^RAN IN ') $(echo "$1" | grep -c 'a whole tree: it cannot share')"; }
out="$(small "")"
check "without the room a tree that cannot be linked is not made, and says so" \
  "$(said "$out") $(echo "$out" | grep -c 'cannot create')" "0 0 1"
out="$(small "")"
check "nor is the empty one it left filled" "$(said "$out") $(echo "$out" | grep -c 'no room for a whole tree')" "0 0 1"
check "with the room the empty one is filled whole, and said" "$(said "$(small 1)")" "1 1"
check "and is whole" "$(git -C "$tmp/small/faketask" status --porcelain --untracked-files=no | wc -l | tr -d ' ')" 0
check "which is said once" "$(said "$(small 1)")" "1 0"
git -C "$tmp/main" worktree remove --force "$tmp/small/faketask"
check "with the room a new tree is made whole" "$(said "$(small 1)")" "1 1"
rm "$tmp/main/tools/footprint.py" "$tmp/main/tools/link_tree.py"

[ "$fails" = 0 ] && echo "NIGHTLY WORKTREE PASSED" || echo "$fails check(s) failed"
exit $((fails > 0))
