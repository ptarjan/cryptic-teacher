#!/bin/bash
# A git killed in a fetch leaves its ref locks in the shared git dir, and every later fetch and push fails on them
# (2026-12-29, 20:16-20:36). Does each shared fetch clear a dead git's lock, of any ref, and leave a live one's?
#
#     bash tests/test_ref_lock.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }
tmp="$(cd "$(mktemp -d)" && pwd -P)"
held=""
trap '[ -z "$held" ] || kill "$held" 2>/dev/null; rm -rf "$tmp"' EXIT
export HOME="$tmp/home" PUSH_BATCH_SECS=0
unset GITHUB_ACTIONS GITHUB_STEP_SUMMARY CI_WAIT
mkdir -p "$HOME" "$tmp/tools"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master; git config --global advice.detachedHead false
git config --global maintenance.auto false
ln -s "$REPO"/tools/* "$tmp/tools/"
rm "$tmp/tools/push_checks.py"
echo "raise SystemExit(0)" >"$tmp/tools/push_checks.py"
. "$REPO/tools/index_lock.sh"

git init -q --bare "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/main" 2>/dev/null
cd "$tmp/main" || exit 1
echo one >a.txt && git add a.txt && git commit -qm seed && git push -q origin HEAD:master
git worktree add -q --detach "$tmp/tree" origin/master
git clone -q "$tmp/origin.git" "$tmp/lone"
git clone -q "$tmp/origin.git" "$tmp/other"
refs="$tmp/main/.git/refs/remotes/origin"
rival() { ( cd "$tmp/other" && git pull -q && echo x >>b.txt && git add b.txt && git commit -qm rival && git push -q origin HEAD:master ); }
old() { : >"$1" && touch -d '-60 seconds' "$1"; }
there() { if [ -e "$1" ]; then echo there; else echo gone; fi; }

echo "a dead git's locks, whatever the ref:"
cd "$tmp/tree" || exit 1
mkdir -p "$tmp/main/.git/refs/cloud-burn"
old "$refs/master.lock"; old "$tmp/main/.git/refs/cloud-burn/1229-b.lock"; old "$tmp/main/.git/packed-refs.lock"
rival
git fetch -q origin master 2>/dev/null
check "git alone fails on them" 1 "$(($? > 0))"
with_refs git fetch -q origin master 2>/dev/null
check "the fetch goes through" "0 $(git -C "$tmp/other" rev-parse HEAD)" "$? $(git rev-parse origin/master)"
check "the lock of origin/master is gone" gone "$(there "$refs/master.lock")"
check "and a batch's" gone "$(there "$tmp/main/.git/refs/cloud-burn/1229-b.lock")"
check "and packed-refs'" gone "$(there "$tmp/main/.git/packed-refs.lock")"

echo "a lock just made may be a live git's:"
: >"$refs/master.lock"
clear_ref_locks 2>/dev/null
check "it stays" there "$(there "$refs/master.lock")"
rm -f "$refs/master.lock"

# A git that holds a ref transaction open, in another worktree of the clone than the one that asks.
mkfifo "$tmp/say"
( cd "$tmp/main" && exec git update-ref --stdin <"$tmp/say" >/dev/null ) & held=$!
exec 5>"$tmp/say"
printf 'start\nupdate refs/remotes/origin/slow %s\nprepare\n' "$(git rev-parse HEAD)" >&5
for _ in $(seq 100); do [ ! -e "$refs/slow.lock" ] || break; sleep 0.1; done
echo "a live git's lock:"
CT_LOCK_MIN_AGE_SECS=0 clear_ref_locks 2>/dev/null
check "it stays" there "$(there "$refs/slow.lock")"
sleep 3
CT_LOCK_MIN_AGE_SECS=0 clear_ref_locks 2>/dev/null
check "and later, too" there "$(there "$refs/slow.lock")"
echo "a lock older than every live git is a dead one's:"
old "$refs/master.lock"
clear_ref_locks 2>/dev/null
check "it goes while another git lives" "gone there" "$(there "$refs/master.lock") $(there "$refs/slow.lock")"
echo "a git that meets a live one's lock waits for it:"
( sleep 2; printf 'commit\n' >&5 ) &
CT_LOCK_MIN_AGE_SECS=0 with_refs git update-ref refs/remotes/origin/slow "$(git rev-parse origin/master)" 2>"$tmp/said"
check "it goes through once that is done" "0 $(git rev-parse origin/master)" "$? $(git rev-parse origin/slow)"
check "nothing was cleared" 0 "$(grep -c cleared "$tmp/said")"
exec 5>&-
wait "$held"; held=""

echo "with_refs is the command it runs:"
check "its output comes through" "out" "$(with_refs bash -c 'echo out; echo err >&2' 2>/dev/null)"
check "and what it says" "err" "$(with_refs bash -c 'echo out; echo err >&2' 2>&1 >/dev/null)"
with_refs bash -c 'echo x >>"$0"; exit 7' "$tmp/n"
check "another failure is not tried again" "7 1" "$? $(grep -c x "$tmp/n")"

echo "each pusher over a dead git's locks:"
commit() { echo "$1" >>"$1.txt" && git add "$1.txt" && git commit -qm "$1"; }
landed() { git -C "$tmp/origin.git" log --format=%s -n 9 master | grep -cx "$1"; }
cd "$tmp/lone" && commit lone && old .git/refs/remotes/origin/master.lock && rival
"$tmp/tools/push_checked.sh" >"$tmp/log" 2>&1 || cat "$tmp/log"
check "push_checked.sh in a lone clone" 1 "$(landed lone)"
cd "$tmp/tree" && git checkout -q --detach origin/master && commit shared
own=$(git rev-parse --path-format=absolute --git-path push-store)
git init -q --bare "$own" && old "$own/refs/heads/master.lock"
"$tmp/tools/push_checked.sh" >"$tmp/log" 2>&1 || cat "$tmp/log"
check "push_checked.sh in a tree of a shared one" 1 "$(landed shared)"
git fetch -q origin master && git checkout -q --detach origin/master && commit puzzle && old "$refs/master.lock" && rival
"$REPO/tools/push_puzzle_commit.sh" HEAD >"$tmp/log" 2>&1 || cat "$tmp/log"
check "push_puzzle_commit.sh" 1 "$(landed puzzle)"

exit $((fails > 0))
