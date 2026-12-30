#!/bin/bash
# tools/push_puzzle_commit.sh when master moves before its push: is a change found clean, held in part, or whose check
# could not answer, pushed again without asking the checks again? Is one that files a puzzle asked again in full only
# where a look at what master filed meanwhile says so?
#
#     bash tests/test_push_asks_once.sh
#
# A git of our own ahead on PATH moves master just before the first three pushes, so each loses for certain.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home" T="$tmp" PUSH_BATCH_SECS=0 ALERT_ENV_FILE="$tmp/none/.env" ALERT_STATE_DIR="$tmp/alerts"
unset HOUSEHOLD_LIVE_CHECKOUT GITHUB_ACTIONS
mkdir -p "$HOME" "$tmp/bin" "$tmp/tools"
git config --global user.email t@example.com; git config --global user.name t
git config --global init.defaultBranch master; git config --global advice.detachedHead false
ln -s "$REPO"/tools/* "$tmp/tools/"
rm "$tmp/tools/push_checks.py" "$tmp/tools/push_fold.py"
# The check says each time it is asked; it answers with the commit it was given, or fails when told to.
cat >"$tmp/tools/push_checks.py" <<'PY'
import os, subprocess, sys, time
open(os.environ["T"] + "/asked", "a").write(sys.argv[1] + "\n")
if sys.argv[1] == "--arrived":
    sys.exit(1 if os.environ.get("ARRIVED") else 0)
if os.environ.get("CHECK_FAILS"):
    sys.exit(1)
# Too slow for its limit: each ask answers for one puzzle more, up to two.
if sys.argv[1] == "--hold" and (stalls := int(os.environ.get("CHECK_STALLS", 0))):
    with open(os.environ["CT_PUSH_RECORD"] + "/known", "a+") as known:
        known.seek(0)
        if (answered := len(known.readlines())) < 2:
            known.write("[]\n")
    if answered < stalls:
        time.sleep(30)
sha = sys.argv[3]
def git(*args, **how):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True, **how).stdout.strip()
if os.environ.get("CHECK_HOLDS"):
    # An index of this stub's own, which the git it runs inherits.
    os.environ["GIT_INDEX_FILE"] = os.environ.get("T") + "/index"
    git("read-tree", sha)
    git("update-index", "--add", "--cacheinfo", "100644," + git("hash-object", "-w", "--stdin", input="mended") + ",mended.txt")
    print(git("commit-tree", git("write-tree"), "-p", sha, "-m", "Mend"))
    print("held: something")
else:
    print(sha)
PY
git init -q --bare "$tmp/origin.git"
git clone -q "$tmp/origin.git" "$tmp/work" 2>/dev/null
cd "$tmp/work" || exit 1
mkdir -p puzzles/a; echo '{}' >puzzles/a/a-1.json; echo x >notes.txt
git add -A; git commit -qm seed; git push -q origin HEAD:master
git clone -q "$tmp/origin.git" "$tmp/rival"

GIT="$(command -v git)"; export GIT
cat >"$tmp/bin/git" <<'SH'
#!/bin/bash
if [[ " $* " == *" push -q "* ]] && [ -n "${RIVAL:-}" ] && [ "$(wc -l <"$T/lost")" -lt 3 ]; then
  echo x >>"$T/lost"
  file=${RIVAL/N/$(wc -l <"$T/lost" | tr -d ' ')}
  ( unset GIT_DIR GIT_OBJECT_DIRECTORY; cd "$T/rival" && "$GIT" fetch -q origin && "$GIT" reset -q --hard origin/master && mkdir -p "$(dirname "$file")" &&
    echo x >>"$file" && "$GIT" add "$file" && "$GIT" commit -qm Rival && "$GIT" push -q origin HEAD:master ) >&2
fi
exec "$GIT" "$@"
SH
chmod +x "$tmp/bin/git"

n=0
asked() { # asked <what> <times> <my file> <the rival's file>
  n=$((n + 1)); : >"$tmp/asked"; : >"$tmp/lost"
  git fetch -q origin; git reset -q --hard origin/master
  mkdir -p "$(dirname "$3")"; echo "mine $n" >>"$3"; git add -A; git commit -qm "Mine $n"
  RIVAL="$4" PATH="$tmp/bin:$PATH" bash "$tmp/tools/push_puzzle_commit.sh" >"$tmp/log" 2>&1 || cat "$tmp/log"
  want_got "$1: it is on master" "Mine $n" "$(git --git-dir "$tmp/origin.git" log -1 --format=%s master)"
  want_got "$1: tries lost" 3 "$(wc -l <"$tmp/lost" | tr -d ' ')"
  want_got "$1: times asked" "$2" "$(grep -c -e --hold "$tmp/asked")"
}
asked "a change that files nothing" 1 notes.txt puzzles/b/b-N.json
asked "a filed puzzle, master moving elsewhere" 1 puzzles/a/a-2.json rival.txt
asked "a filed puzzle, master filing others" 1 puzzles/a/a-3.json puzzles/c/c-N.json
want_got "a filed puzzle, master filing others: what arrived is looked at" 3 "$(grep -c -e --arrived "$tmp/asked")"
export ARRIVED=1
asked "a filed puzzle, master filing what bears on it" 4 puzzles/a/a-4.json puzzles/d/d-N.json
unset ARRIVED
export CHECK_HOLDS=1
n=$((n + 1)); : >"$tmp/asked"; : >"$tmp/lost"
git fetch -q origin; git reset -q --hard origin/master
echo held >>notes.txt; git commit -qam "Mine $n"
RIVAL=rival.txt PATH="$tmp/bin:$PATH" bash "$tmp/tools/push_puzzle_commit.sh" >"$tmp/log" 2>&1 || cat "$tmp/log"
want_got "a change held in part: tries lost" 3 "$(wc -l <"$tmp/lost" | tr -d ' ')"
want_got "a change held in part: times asked" 1 "$(grep -c -e --hold "$tmp/asked")"
want_got "a change held in part: what the check added is on master" mended "$(git --git-dir "$tmp/origin.git" show master:mended.txt)"
unset CHECK_HOLDS

CHECK_FAILS=1
export CHECK_FAILS
asked "a check that cannot answer" 1 notes.txt rival.txt
unset CHECK_FAILS

# A check cut off by its limit is asked on from the puzzles it answered for; one that answers for no more is asked for the rest.
if command -v timeout >/dev/null; then
  export CT_ROWS_TIMEOUT=2 CHECK_STALLS=2
  asked "a check cut off twice" 3 notes.txt rival.txt
  want_got "a check cut off twice: each says so, with its own limit" 2 "$(grep -c "push_checks.py timed out after 2s" "$tmp/log")"
  want_got "a check cut off twice: nothing goes out unchecked" 0 "$(grep -c -e --quick "$tmp/asked")$(grep "pushing it unchecked" "$tmp/log")"
  export CHECK_STALLS=9
  asked "a check that stands still" 3 notes.txt rival.txt
  want_got "a check that stands still: the rest is asked" 1 "$(grep -c -e --quick "$tmp/asked")"
  want_got "a check that stands still: not unchecked" "" "$(grep "pushing it unchecked" "$tmp/log")"
  unset CT_ROWS_TIMEOUT CHECK_STALLS
fi

# Checks slower than master stays still: master is fetched again before the push.
export PUSH_STALE_SECS=-1
asked "checks that took long" 1 notes.txt rival.txt
want_got "checks that took long: not followed by a late push" 1 "$(grep -c "taking master's newest" "$tmp/log")"
unset PUSH_STALE_SECS

# A tree of a clone that others share pushes from a git folder of its own, and loses races the same.
git worktree add -q --detach "$tmp/tree" origin/master
cd "$tmp/tree" || exit 1
asked "a tree of a shared clone" 1 puzzles/a/a-9.json puzzles/e/e-N.json
want_got "a tree of a shared clone: it pushed from its own git folder" 1 "$(find "$tmp/work/.git/worktrees" -name push-store | wc -l | tr -d ' ')"
want_got "a tree of a shared clone: origin/master is what it pushed" "$(git --git-dir "$tmp/origin.git" rev-parse master)" "$(git rev-parse origin/master)"

# tools/replay_apart.py: a chain moved to a newer master in one step.
apart() { python3 "$tmp/tools/replay_apart.py" "$@" 2>&1; }
git reset -q --hard origin/master
seq 9 >long.txt; git add -A; git commit -qm Long; base=$(git rev-parse HEAD)
echo one >one.txt; git add -A; git commit -qm One --author="A B <a@b.c>" --date=@1700000000
sed -i.bak s/9/nine/ long.txt; rm -f long.txt.bak; git commit -qam Two; tip=$(git rev-parse HEAD)
git reset -q --hard "$base"; echo x >theirs.txt; git add -A; git commit -qm Theirs; new=$(git rev-parse HEAD)
moved=$(apart "$base" "$new" "$tip")
want_got "a chain apart from what came: its commits" "Two One Theirs" "$(git log -3 --format=%s "$moved" | tr '\n' ' ' | sed 's/ $//')"
want_got "a chain apart from what came: its author" "A B <a@b.c> 1700000000" "$(git log -1 --format='%an <%ae> %at' "$moved^")"
want_got "a chain apart from what came: its files" "nine one x" "$(for f in long.txt one.txt theirs.txt; do git show "$moved:$f" | tail -1; done | tr '\n' ' ' | sed 's/ $//')"
sed -i.bak s/1/first/ long.txt; rm -f long.txt.bak; git commit -qam Near; near=$(git rev-parse HEAD)
want_got "a chain in one file with what came" "first nine" "$(git show "$(apart "$base" "$near" "$tip"):long.txt" | sed -n '1p;$p' | tr '\n' ' ' | sed 's/ $//')"
sed -i.bak s/9/IX/ long.txt; rm -f long.txt.bak; git commit -qam Clash
apart "$base" HEAD "$tip" >"$tmp/said"; want_got "a chain that conflicts is not its to settle" "3 " "$? $(cat "$tmp/said")"
git rm -q long.txt; git commit -qm Gone
apart "$base" HEAD "$tip" >"$tmp/said"; want_got "a chain whose file is gone is not its to settle" "3 " "$? $(cat "$tmp/said")"
git reset -q --hard "$base"; git rm -q puzzles/a/a-1.json; git commit -qm "Take out"; out=$(git rev-parse HEAD)
apart "$base" "$new" "$out" >"$tmp/said"; want_got "a puzzle taken out is not its to settle" "3 " "$? $(cat "$tmp/said")"

exit $((fails > 0))
