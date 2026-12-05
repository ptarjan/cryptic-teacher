#!/bin/bash
# Does a sync tick of tools/gale_inbox.sh end quietly when the media disk is away?
#
#     bash tests/test_gale_inbox_status.sh
#
# The tick ends 75 ("deferred: media disk not mounted") while the share is down;
# every such exit woke the room. Only that status on `sync` becomes 0.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fails=0
check() {  # check <what> <expected> <got>
  if [ "$2" = "$3" ]; then echo "ok   $1"; else
    echo "FAIL $1: expected [$2], got [$3]"; fails=$((fails + 1)); fi
}
block="$(sed -n '/^tick_status() {/,/^}/p' "$REPO/tools/gale_inbox.sh")"
if [ -z "$block" ]; then
  echo "FAIL tools/gale_inbox.sh no longer defines tick_status()"
  exit 1
fi
eval "$block"
st() { tick_status "$@"; echo $?; }
check "sync deferred (75) ends 0" 0 "$(st sync 75)"
check "sync ok stays 0" 0 "$(st sync 0)"
check "sync failure 1 passes through" 1 "$(st sync 1)"
check "sync 2 passes through" 2 "$(st sync 2)"
check "another command's 75 passes through" 75 "$(st "sync --force" 75)"
check "no-argument 75 passes through" 75 "$(st "" 75)"
exit $((fails > 0))
