#!/usr/bin/env bash
# Fetches the puzzle files tools/light_index.py asks for, beside it: the build has no network and no credentials
# (.github/offline.sh), and this has both and reads nothing but names.
#
#   TOKEN=... bash tools/light_puzzles.sh DIR    # until DIR/stop is there
#
# A question is DIR/NAME.want, "<blob id> <path>" a line. The blobs are fetched by their ids in one request, the files
# written off the git index (its entries are the commit's), and DIR/NAME.done is made, with what went wrong, if it did.
set -uo pipefail
dir=$1
# The credentials travel in the environment, never on a command line.
if [ -n "${TOKEN:-}" ]; then
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0="http.${GITHUB_SERVER_URL:-https://github.com}/.extraheader"
  GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$TOKEN" | base64 -w0)"
  export GIT_CONFIG_VALUE_0
fi
unset TOKEN
while [ ! -e "$dir/stop" ]; do
  for want in "$dir"/*.want; do
    [ -e "$want" ] || continue
    # The checkout's own fetch brought most of what the push changed: only what git lacks is asked for.
    if { cut -d' ' -f1 "$want" | sort -u | GIT_NO_LAZY_FETCH=1 git cat-file --batch-check | sed -n 's/ missing$//p' > "$want.ids"
         [ ! -s "$want.ids" ] ||
           git -c fetch.negotiationAlgorithm=noop fetch -q --no-tags --no-write-fetch-head --filter=blob:none --stdin origin < "$want.ids" &&
         cut -d' ' -f2- "$want" | tr '\n' '\0' | git checkout-index -f -z --ignore-skip-worktree-bits --stdin; } \
         > "$want.log" 2>&1; then :; else echo "light_puzzles: failed" >> "$want.log"; fi
    cat "$want.log"
    mv "$want.log" "${want%.want}.done"
    rm -f "$want" "$want.ids"
  done
  sleep 0.05
done
