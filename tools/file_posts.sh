#!/bin/bash
# On a GitHub runner, in a fresh checkout of master (.github/workflows/burn-facts.yml): write into the puzzles the answers
# their cached fifteensquared posts give, every one that waits for them in one pass, and push them as one commit. Each
# goes through the checks of a daily filing (tools/apply_blog_answers.py --partial) and the push's own.
#
# The tree is left on master as pushed. When something fails it is left as it was found, the exit code is 1, and home
# files what is still wanted (cloud_burn.py posts).
#
#     tools/file_posts.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
before=$(git rev-parse HEAD)
failed=""
for series in $(PYTHONPATH=tools python3 -c 'import apply_blog_answers; print(*apply_blog_answers.CACHE_SERIES)'); do
  # A series that fails part way has whole puzzles written, each checked on its own; the others go on.
  python3 tools/apply_blog_answers.py --series "$series" --partial --no-reindex || failed="$failed $series"
done
[ -z "$failed" ] || echo "::warning::the posts of these series were not read to the end:$failed"
n=$(git status --porcelain -- puzzles | wc -l)
if [ "$n" -gt 0 ]; then
  if ! { tools/ci_commit.sh "File the blog's answers to $((n)) puzzles" &&
         env -u GH_TOKEN PUSH_TRIES=8 PUSH_SKIP_CONFLICTS=1 tools/push_checked.sh; }; then
    echo "::warning::the blog's answers to $((n)) puzzles were not pushed"
    git reset -q --hard "$before"
    exit 1
  fi
  # A push made with a workflow's own token starts no other workflow; a dispatch does.
  gh workflow run check.yml --ref master -f before="$before" || echo "::warning::check.yml did not start for the push after $before"
fi
[ -z "$failed" ]
