#!/bin/bash
# The pre-reset backfill's archive extend, run only when the annotate queue is dry:
#
#     bash tests/test_prereset_extend.sh
#
# extend_when_dry is read out of tools/prereset_backfill.sh with the fetch and git stubbed. It must
# hand the main queue back (POOL_YIELD) for a fetched puzzle or for work landing mid-fetch, telling
# the fetch to stop, and leave the tail pools running when there is neither. The clock the new-work
# check runs on is stubbed with it.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$REPO/tools/prereset_backfill.sh"
. "$REPO/tests/_check.sh"

block="$(sed -n '/^extend_when_dry() {/,/^}/p' "$SCRIPT")"
[ -n "$block" ] || { echo "FAIL tools/prereset_backfill.sh no longer defines extend_when_dry()"; exit 1; }
eval "$block"

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/tools"; cd "$tmp" || exit 1
RUNS=$tmp DRY_RUN=0 EXTEND_POLL_SECS=0.05
past_deadline() { return 1; }
git() { cat "$tmp/head"; }
pool_new_work_due() { [ "$NEW" = 1 ]; }
# The stub fetch: waits for the stop file when WAIT=1, moves HEAD when FETCH=1.
cat > tools/publish_fetched.sh <<'STUB'
#!/bin/bash
if [ "$WAIT" = 1 ]; then
  until [ -e "$CT_EXTEND_STOP" ]; do sleep 0.05; done
  echo stopped > told
fi
[ "$FETCH" = 1 ] && echo b > head
exit 0
STUB
chmod +x tools/publish_fetched.sh

run() {  # run <WAIT> <FETCH> <new work?>
  echo a > head; rm -f told; POOL_YIELD=0 NEW=$3
  export WAIT=$1 FETCH=$2
  extend_when_dry >/dev/null
}

run 0 0 0; want_got "nothing fetched: the tail pools go on" 0 "$POOL_YIELD"
run 0 1 0; want_got "a fetched puzzle hands back the main queue" 1 "$POOL_YIELD"
run 1 0 1; want_got "work landing mid-fetch hands back the main queue" 1 "$POOL_YIELD"
want_got "and tells the fetch to stop" stopped "$(cat told 2>/dev/null)"
want_got "the fetch is started from the dry queue alone" 1 \
  "$(grep -c 'publish_fetched.sh python3 tools/extend_archive.py' "$SCRIPT")"

[ "$fails" = 0 ] && echo "all ok" || { echo "$fails failed"; exit 1; }
