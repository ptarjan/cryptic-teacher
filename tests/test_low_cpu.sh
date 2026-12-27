#!/usr/bin/env bash
# tools/low_cpu.sh: the command runs at nice 19, and where the caller's cgroup
# has a CPU share of its own it stays in the caller's session, so a time limit
# that kills the caller's process group reaches it.
#
#     bash tests/test_low_cpu.sh
set -euo pipefail
cd "$(dirname "$0")/.."
command -v setsid >/dev/null 2>&1 || { echo "low_cpu: no setsid here; skipped"; exit 0; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/cg/rooms/r"
: >"$tmp/cg/rooms/r/cpu.weight"
echo "0::/rooms/r" >"$tmp/grouped"
echo "0::/" >"$tmp/root"
export CT_CGROUP_ROOT="$tmp/cg"
fail() { echo "FAIL: $*"; exit 1; }
mine=$(ps -o sid= -p $$ | tr -d ' ')
# "<session> <nice>" of a command run by low_cpu.sh under cgroup file $1.
under() { CT_CGROUP_FILE="$tmp/$1" tools/low_cpu.sh sh -c 'echo $(ps -o sid= -p $$) $(ps -o ni= -p $$)'; }
read -r sid ni <<<"$(under grouped)"
[ "$sid" = "$mine" ] || fail "in a room's cgroup the command left the caller's session ($sid, not $mine)"
[ "$ni" = 19 ] || fail "in a room's cgroup the command ran at nice $ni"
read -r sid ni <<<"$(under root)"
[ "$sid" != "$mine" ] || fail "in the root cgroup the command got no session of its own"
[ "$ni" = 19 ] || fail "in the root cgroup the command ran at nice $ni"
echo "low_cpu: ok"
