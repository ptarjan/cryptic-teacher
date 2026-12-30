#!/bin/bash
# A scheduled run's push meets a conflict: does it cost more than the conflicting commit?
#
#     bash tests/test_push_skip.sh
#
# Rebuilds 2026-12-26's daily units in a scratch repo: master answers and annotates a puzzle
# the run also answered. Without PUSH_SKIP_CONFLICTS the push fails; with it, the run's other
# commits land, master's puzzle stands, and the commit left out is named. A puzzle whose two
# sides changed different fields is merged by tools/json_merge.py, not left out.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { got_want_indented "$@"; }

sand=$(mktemp -d)
trap 'rm -rf "$sand"' EXIT
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset GITHUB_ACTIONS GITHUB_STEP_SUMMARY CI_WAIT PUSH_SKIP_CONFLICTS

puzzle() { # puzzle <file> <origin of the answer> <answer> <annotation or ""> [<setter>]
  python3 - "$@" <<'EOF'
import json, sys
path, origin, answer, note = sys.argv[1:5]
entry = {"number": 1, "direction": "across", "clue": "Pet (3)", "solution": answer}
if note:
    entry["annotation"] = {"note": note}
held = {"id": "x-1", "entries": [entry], "solutions": {"origin": origin}}
if sys.argv[5:]:
    held["setter"] = sys.argv[5]
with open(path, "w") as f:
    f.write(json.dumps(held, indent=1) + "\n")
EOF
}
said() { python3 -c 'import json,sys; d=json.load(sys.stdin); e=d["entries"][0]; print(d["solutions"]["origin"], e["solution"], (e.get("annotation") or {}).get("note"), d.get("setter"))'; }

git init -q --bare "$sand/origin.git"
git --git-dir "$sand/origin.git" symbolic-ref HEAD refs/heads/master
git clone -q "$sand/origin.git" "$sand/seed" 2>/dev/null
cd "$sand/seed" || exit 1
git symbolic-ref HEAD refs/heads/master
mkdir -p tools/data puzzles/x
cp "$REPO"/tools/*.py "$REPO/tools/push_checked.sh" "$REPO/tools/index_lock.sh" "$REPO/tools/push_store.sh" tools/
cp "$REPO/tools/data/puzzle.schema.json" tools/data/
cp "$REPO/.gitattributes" .
# The checks on a push are their own tests'.
echo "raise SystemExit(0)" > tools/push_checks.py
echo "__pycache__/" > .gitignore
puzzle puzzles/x/x-1.json unsolved "" ""
puzzle puzzles/x/x-2.json unsolved "" ""
git add -A && git commit -q -m seed && git push -q origin HEAD:master

git clone -q "$sand/origin.git" "$sand/run"
git clone -q "$sand/origin.git" "$sand/strict"
# Master moves: x-1 answered by a model and annotated, x-2 changed only in its setter.
puzzle puzzles/x/x-1.json model CAT "from the burn"
puzzle puzzles/x/x-2.json unsolved "" "" Ada
git commit -q -am "Annotate 2 puzzles" && git push -q origin HEAD:master

run_commits() {
  puzzle puzzles/x/x-1.json blog CAT ""
  git commit -q -am "Update x-1"
  echo '{}' > snitch.json && git add snitch.json && git commit -q -m "Daily ratings: snitch"
  puzzle puzzles/x/x-2.json unsolved DOG ""
  git commit -q -am "Update x-2"
}

cd "$sand/strict" || exit 1
run_commits
before=$(git rev-parse HEAD)
out=$(tools/push_checked.sh 2>"$sand/strict.err"); rc=$?
check "by default a conflict fails the push" "$rc $out" \
  "3 FAILED rebase conflict in puzzles/x/x-1.json ($(git log -1 --format='%h "%s"' HEAD~2)); nothing pushed, the commits are kept"
check "and leaves the commits where they were" "$(git rev-parse HEAD)" "$before"

cd "$sand/run" || exit 1
run_commits
out=$(PUSH_SKIP_CONFLICTS=1 tools/push_checked.sh 2>"$sand/run.err"); rc=$?
check "opted in, the push succeeds" "$rc ${out%% *}" "0 PUSHED"
git fetch -q origin master
check "the other commits land" "$(git log --format=%s -3 origin/master | tr '\n' ';')" \
  "Update x-2;Daily ratings: snitch;Annotate 2 puzzles;"
check "master's puzzle stands whole" "$(git show origin/master:puzzles/x/x-1.json | said)" "model CAT from the burn None"
check "different fields of one puzzle are merged" "$(git show origin/master:puzzles/x/x-2.json | said)" "unsolved DOG None Ada"
warned=$(grep '^::warning::push_checked: skipped commit' "$sand/run.err")
check "one commit is named as left out" "$(printf '%s\n' "$warned" | grep -c .)" 1
case "$warned" in
  *'"Update x-1"'*puzzles/x/x-1.json*) echo "  ok: with its subject and file" ;;
  *) check "with its subject and file" "$warned" 'Update x-1 ... puzzles/x/x-1.json' ;;
esac

[ "$fails" = 0 ] || { cat "$sand/run.err"; echo "$fails failed"; exit 1; }
