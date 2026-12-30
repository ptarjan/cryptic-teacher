#!/bin/bash
# tools/push_puzzle_commit.sh when master moves before its push: is a change found clean, held in part, or whose check
# could not answer, pushed again without asking the checks again? Is one that files a puzzle asked again only when master filed one?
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
import os, subprocess, sys
open(os.environ["T"] + "/asked", "a").write("x\n")
if os.environ.get("CHECK_FAILS"):
    sys.exit(1)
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
if [ "${1:-}" = push ] && [ -n "${RIVAL:-}" ] && [ "$(wc -l <"$T/lost")" -lt 3 ]; then
  echo x >>"$T/lost"
  file=${RIVAL/N/$(wc -l <"$T/lost" | tr -d ' ')}
  ( cd "$T/rival" && "$GIT" fetch -q origin && "$GIT" reset -q --hard origin/master && mkdir -p "$(dirname "$file")" &&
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
  want_got "$1: times asked" "$2" "$(wc -l <"$tmp/asked" | tr -d ' ')"
}
asked "a change that files nothing" 1 notes.txt puzzles/b/b-N.json
asked "a filed puzzle, master moving elsewhere" 1 puzzles/a/a-2.json rival.txt
asked "a filed puzzle, master filing others" 4 puzzles/a/a-3.json puzzles/c/c-N.json
export CHECK_HOLDS=1
n=$((n + 1)); : >"$tmp/asked"; : >"$tmp/lost"
git fetch -q origin; git reset -q --hard origin/master
echo held >>notes.txt; git commit -qam "Mine $n"
RIVAL=rival.txt PATH="$tmp/bin:$PATH" bash "$tmp/tools/push_puzzle_commit.sh" >"$tmp/log" 2>&1 || cat "$tmp/log"
want_got "a change held in part: tries lost" 3 "$(wc -l <"$tmp/lost" | tr -d ' ')"
want_got "a change held in part: times asked" 1 "$(wc -l <"$tmp/asked" | tr -d ' ')"
want_got "a change held in part: what the check added is on master" mended "$(git --git-dir "$tmp/origin.git" show master:mended.txt)"
unset CHECK_HOLDS

CHECK_FAILS=1
export CHECK_FAILS
asked "a check that cannot answer" 1 notes.txt rival.txt

exit $((fails > 0))
