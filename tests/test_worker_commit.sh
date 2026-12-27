#!/bin/bash
# Does worker_commit commit only its own paths, and say why when it cannot?
#
#     bash tests/test_worker_commit.sh
#
# worker_commit is read out of tools/puzzle_worker.sh into a scratch repo.
# 1. The commit comes from the index: a tracked file edited but not staged
#    (a sibling's rows in a shared table) stays out and stays edited.
# 2. A held index.lock that clears within the retries: the commit lands.
# 3. A commit with nothing staged (-q makes git say nothing): the alert must
#    carry a reason, not end at its colon.
# 4. git killed by SIGBUS (exit 135) is tried again and the commit lands.
# 5. Three kills in a row: the alert comes only after the third try.
# 6. A puzzle file master deleted that sits staged is never committed by a
#    commit that does not name it (ftcryptic-2420, book-22150).
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/puzzle_worker.sh"
block="$(sed -n '/^worker_commit() {/,/^}/p' "$SCRIPT")"
if [ -z "$block" ]; then echo "FAIL tools/puzzle_worker.sh no longer defines worker_commit()"; exit 1; fi
eval "$block"
# What it asks when git refuses (tools/worker_verdict.py).
for f in worker_seen worker_ask; do eval "$(sed -n "/^$f() {/,/}\$/p" "$SCRIPT" | awk '{print} /^}/ || (NR == 1 && /}/) {exit}')"; done
WORKER_TOOLS="$REPO/tools"
fails=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fails=$((fails + 1)); }

ALERTS=""
alert() { ALERTS="$ALERTS$*"$'\n'; }
index_unlock() { :; }
clear_stale_index_lock() { rm -f "$(git rev-parse --git-path index.lock)"; }
python3() { echo "Trailer: test"; }   # provenance.py trailer
WORKER_JOB="test burn"
tree="$(mktemp -d)"
mkdir -p "$tree/tools"
printf '#!/bin/sh\nexit 0\n' >"$tree/tools/push_puzzle_commit.sh"
chmod +x "$tree/tools/push_puzzle_commit.sh"
cd "$tree" || exit 1
git init -q
git config user.name "worker commit test"
git config user.email "worker-commit-test@example.invalid"
git add tools
git commit -q -m base

# 1. the commit is the index: a file edited but not staged is not swept in
# (a path-limited commit would take its working-tree content)
echo a >azed-2778.json
git add azed-2778.json
git commit -q -m sibling
echo changed >azed-2778.json
echo b >book-12035.json
git add book-12035.json
worker_commit "Annotate book-12035" book-12035.json
files="$(git show --name-only --format= HEAD | tr '\n' ' ')"
[ "$files" = "book-12035.json " ] && ok "commit holds only what was staged" || bad "commit held: $files"
[ "$(git diff --name-only)" = "azed-2778.json" ] && ok "the unstaged working-tree edit is left alone" ||
  bad "working tree state: $(git diff --name-only)"
git checkout -q -- azed-2778.json

# 2. a lock held at the first try is cleared and the commit retried
echo c >p3.json
git add p3.json
: >"$(git rev-parse --git-path index.lock)"
worker_commit "Annotate p3" p3.json
[ "$(git log -1 --format=%s)" = "Annotate p3" ] && ok "a held index.lock is waited out, then the commit lands" ||
  bad "after a held lock HEAD is: $(git log -1 --format=%s); alerts: $ALERTS"

# 3. nothing staged: the refusal carries a reason
ALERTS=""
worker_commit "Annotate p3 again" p3.json
case "$ALERTS" in
  *"could not commit Annotate p3 again"*": "?*) ok "an empty refusal still carries a reason: ${ALERTS:0:200}" ;;
  *) bad "alert has no reason: '$ALERTS'" ;;
esac
[ -n "$(printf '%s' "$ALERTS" | sed 's/.*fix\(ed\)*: //' | tr -d '[:space:]')" ] && ok "text after the colon is not empty" || bad "text after the colon is empty"

# 4. a git killed by SIGBUS (135) is tried again; each retry logs the signal
# git runs in a $(...) subshell, so the kill count lives in a file.
SIGNAL_RETRY_WAIT=0
kills="$tree/kills"
git() {
  if [ "$1" = commit ] && [ "$(cat "$kills")" -gt 0 ]; then
    echo $(($(cat "$kills") - 1)) >"$kills"
    return 135
  fi
  command git "$@"
}
echo c4 >p4.json
command git add p4.json
echo 2 >"$kills"
ALERTS=""
err="$(worker_commit "Annotate p4" p4.json 2>&1 >/dev/null)"
[ "$(command git log -1 --format=%s)" = "Annotate p4" ] && ok "two SIGBUS kills, then the commit lands" ||
  bad "after two kills HEAD is: $(command git log -1 --format=%s); alerts: $ALERTS"
[ "$(printf '%s\n' "$err" | grep -c 'killed by SIGBUS')" = 2 ] && ok "each retry logs one line naming SIGBUS" ||
  bad "stderr was: $err"

# 5. three kills in a row: failure is reported only after the last try
echo c5 >p5.json
command git add p5.json
echo 3 >"$kills"
ALERTS=""
worker_commit "Annotate p5" p5.json 2>/dev/null
[ "$(command git log -1 --format=%s)" = "Annotate p4" ] && ok "three kills: nothing committed" || bad "HEAD moved after three kills"
case "$ALERTS" in
  *"could not commit Annotate p5"*"exited 135"*) ok "the alert comes only after the third try" ;;
  *) bad "alert: '$ALERTS'" ;;
esac
[ "$(cat "$kills")" = 0 ] && ok "exactly three tries were made" || bad "kills left: $(cat "$kills")"

# 5b. held locks and kills mixed, and what is tried no more: each `git commit` takes the next of $turns
turns="$tree/turns"
git() {
  local turn
  [ "$1" = commit ] || { command git "$@"; return; }
  turn=$(head -n 1 "$turns"); sed -i 1d "$turns"
  case "$turn" in
    lock) echo "fatal: Unable to create '.git/index.lock': File exists."; return 128 ;;
    kill) return 135 ;;
    no) echo "a hook said no"; return 1 ;;
    *) command git "$@" ;;
  esac
}
mixed() {   # left-over-turns outcome turns...
  local left="$1" want="$2" got
  shift 2
  n=$((${n:-0} + 1))
  echo "$n" >"m$n.json"; command git add "m$n.json"
  printf '%s\n' "$@" >"$turns"
  ALERTS=""
  worker_commit "Mixed $n" "m$n.json" 2>/dev/null
  [ "$(command git log -1 --format=%s)" = "Mixed $n" ] && got=landed || got=refused
  got="$(wc -l <"$turns" | tr -d ' ') $got$([ -z "$ALERTS" ] || echo " alerted")"
  [ "$got" = "$left $want" ] && ok "$*: $want" || bad "$*: $got, not $left $want"
}
mixed 0 landed kill lock kill lock ok
mixed 1 "refused alerted" lock no ok
mixed 1 "refused alerted" kill lock kill lock kill ok
mixed 1 "refused alerted" lock lock lock lock lock ok
mixed 0 landed lock lock lock lock ok
WORKER_TOOLS="$tree/none"
mixed 1 "refused alerted" lock ok
case "$ALERTS" in *"not tried again: tools/worker_verdict.py ended with exit"*) ok "no verdict: not tried again, and the alert says why" ;; *) bad "alert: '$ALERTS'" ;; esac
[ -z "$(command git diff --cached --name-only)" ] && ok "nothing of it is left staged" || bad "staged: $(command git diff --cached --name-only)"
WORKER_TOOLS="$REPO/tools"
unset -f git

# 6. a puzzle file origin deleted, staged again by a stale tree, stays out
mkdir -p puzzles/book/2001 puzzles/ftcryptic/2006
echo old >puzzles/book/2001/book-22150.json
echo mine >puzzles/ftcryptic/2006/ftcryptic-12071.json
command git add puzzles
command git commit -q -m "had it"
command git rm -q puzzles/book/2001/book-22150.json
command git commit -q -m "master deletes it"
mkdir -p puzzles/book/2001
echo old >puzzles/book/2001/book-22150.json
echo annotated >puzzles/ftcryptic/2006/ftcryptic-12071.json
command git add puzzles
worker_commit "Annotate ftcryptic-12071" puzzles/ftcryptic/2006/ftcryptic-12071.json 2>/dev/null
files="$(command git show --name-only --format= HEAD | tr '\n' ' ')"
[ "$files" = "puzzles/ftcryptic/2006/ftcryptic-12071.json " ] && ok "a deleted puzzle is not re-added by another's commit" ||
  bad "commit held: $files"
[ -z "$(command git diff --cached --name-only)" ] && ok "the stray is unstaged, not left for the next commit" ||
  bad "still staged: $(command git diff --cached --name-only)"

cd / || exit 1
rm -rf "$tree"
[ "$fails" = 0 ] && echo "worker_commit: all checks passed" || { echo "$fails failed"; exit 1; }
