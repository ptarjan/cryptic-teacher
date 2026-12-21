#!/usr/bin/env bash
# Run a script on a GitHub runner and time it there (.github/workflows/ci-lab.yml).
#
#     tools/ci_lab.sh [-j N] [-r RUNNER] LABEL SCRIPT   # start N copies (LAB_JOB is 0..N-1) on
#                     # RUNNER (ubuntu-latest unless said); prints the run id
#
# The script runs with bash in an empty workspace beside .lab/ (this repo's .github only), with
# TOKEN (read only) and the cache service's credentials; a job that wants the tree fetches it.
# At most ~48 KB once compressed.
set -euo pipefail
jobs=1 runner=ubuntu-latest
while [ $# -gt 2 ]; do
  case "$1" in -j) jobs=$2 ;; -r) runner=$2 ;; *) break ;; esac
  shift 2
done
[ $# -eq 2 ] || { echo "usage: $0 [-j N] [-r RUNNER] LABEL SCRIPT" >&2; exit 2; }
list=$(python3 -c 'import json, sys; print(json.dumps(list(range(int(sys.argv[1])))))' "$jobs")
since=$(date -u +%Y-%m-%dT%H:%M:%SZ)
gh workflow run ci-lab.yml --ref master -f label="$1" -f jobs="$list" -f runner="$runner" -f script="$(gzip -9c "$2" | base64 -w0)" >&2
for _ in 1 2 3 4 5 6 7 8 9 10; do
  id=$(gh run list --workflow ci-lab.yml -L 5 --json databaseId,createdAt,displayTitle \
    --jq "[.[] | select(.createdAt >= \"$since\" and .displayTitle == \"CI lab: $1\")][0].databaseId // empty")
  [ -z "$id" ] || { echo "$id"; exit 0; }
  sleep 2
done
echo "ci_lab: started, but its run is not listed yet: gh run list --workflow ci-lab.yml" >&2
exit 1
