#!/bin/bash
# tools/ci_commit.sh, the CI jobs' commit: the bot's name, one "File <id>" per new
# puzzle, the rest under the job's subject with its trailer, --staged taking only
# what was staged, and a failing step inside it failing the call. In a scratch repo.
#
#     bash tests/test_ci_commit.sh
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
here="$(cd "$(dirname "$0")/../tools" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
. "$here/../tests/_check.sh"
check() { want_got "$@"; }
export HOME="$tmp/home" GIT_CONFIG_NOSYSTEM=1
unset GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL
mkdir -p "$HOME" "$tmp/r/tools" "$tmp/r/puzzles/x/2017"
cd "$tmp/r" || exit 1
git init -q -b master .
cp "$here"/{ci_commit.sh,commit_puzzles.sh,commit_subject.py,renamed_ids.py,gitlog_cache.py,gitio.py} tools/ || exit 1
printf 'print("Trailer: t")\n' >tools/provenance.py
echo base >ledger.txt

tools/ci_commit.sh
check "the name alone commits nothing" "" "$(git log --oneline 2>/dev/null)"
check "and is the bot's" "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>" \
      "$(git config user.name) <$(git config user.email)>"
git add -A && git commit -q -m base

echo '{"id": "x-1"}' >puzzles/x/2017/x-1.json
echo more >>ledger.txt
out=$(tools/ci_commit.sh "Daily x blog" "daily blog x" 2>&1)
check "it succeeds, saying nothing is left" "0 " "$? $out"
check "the new puzzle has its own commit, the rest the subject" "Daily x blog|File x-1|base|" "$(git log --format=%s | tr '\n' '|')"
check "with the trailer" "Trailer: t" "$(git log -1 --format=%b)"
check "by the bot" "github-actions[bot]" "$(git log -1 --format=%an)"

echo again >>ledger.txt
echo stray >stray.txt
git add ledger.txt
tools/ci_commit.sh --staged "daily ratings"
check "--staged commits what was staged" "daily ratings ledger.txt" "$(git log -1 --format=%s) $(git show --format= --name-only HEAD)"
check "and leaves the rest" "?? stray.txt" "$(git status --porcelain)"
before=$(git rev-parse HEAD)
tools/ci_commit.sh --staged "nothing"
check "nothing staged commits nothing" "0 $before" "$? $(git rev-parse HEAD)"

mkdir -p tools/data
printf '{\n "x-3": "a round grid",\n "x-33": "sums"\n}\n' >tools/data/form_parked.json
git add tools/data && git commit -q -m parked
echo '{"id": "x-3"}' >puzzles/x/2017/x-3.json
printf '{\n "x-33": "sums"\n}\n' >tools/data/form_parked.json
git add puzzles
tools/ci_commit.sh --staged "Daily x"
check "a parked puzzle's commit drops its row" "puzzles/x/2017/x-3.json tools/data/form_parked.json " \
      "$(git show --format= --name-only HEAD | tr '\n' ' ')"
echo '{"id": "x-4"}' >puzzles/x/2017/x-4.json
git add puzzles
tools/ci_commit.sh --staged "Daily x"
check "another puzzle's commit leaves the list alone" "puzzles/x/2017/x-4.json" "$(git show --format= --name-only HEAD)"
before=$(git rev-parse HEAD)

echo '{"id": "x-2"}' >puzzles/x-2.json
tools/ci_commit.sh "Daily x" >/dev/null 2>&1
check "a refusal of commit_puzzles.sh fails the call, committing nothing" "1 $before" "$? $(git rev-parse HEAD)"

[ "$fails" = 0 ] || { echo "$fails failure(s)"; exit 1; }
