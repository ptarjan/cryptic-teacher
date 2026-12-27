#!/bin/bash
# The cloud side of a hint batch (tools/cloud_run.sh), run whole in a scratch clone with a stub worker:
# it refuses to run at home; it pushes each run's result to claude/burn-<batch> and nothing to master; the
# result is one home takes (tools/cloud_burn.py read_result); a refused fill is resumed once; runs cut off by
# a limit stop the batch; the report commit ends it; a bag is one run, resumed once for what does not validate.
#
#     bash tests/test_cloud_run.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

d="$(mktemp -d)"
trap 'rm -rf "$d"' EXIT
git init -q --bare -b master "$d/origin"
git clone -q "$d/origin" "$d/clone" 2>/dev/null
cd "$d/clone" || exit 1
git config user.name t && git config user.email t@example.com
mkdir tools
cp "$REPO/tools/cloud_run.sh" tools/
grep '^ANNOTATE_PROMPT=' "$REPO/tools/prereset_backfill.sh" >tools/prereset_backfill.sh
: >tools/claude_session.sh; : >tools/build_annotate_prompt.py; : >tools/annotate_check.py; : >tools/annotate_bag.py
# times-12's hints fail until a resume has mended them.
printf 'import os, sys\nif sys.argv[1] == "times-12" and not os.path.exists("tools/ok"): sys.exit("  ERROR: 1A: no")\n' >tools/validate_annotations.py
# The modules the script asks, the real ones.
printf 'import sys\nsys.path.insert(0, "%s")\nimport cloud_burn\nsys.exit(cloud_burn.main(sys.argv[1:]))\n' "$REPO/tools" >tools/cloud_burn.py
printf 'import re\nTRANSIENT = re.compile("weekly limit")\n' >tools/failed_inputs.py
printf 'def session_model(sid, pid): return "claude-opus-5-6"\n' >tools/apply_annotations.py
echo 'print("tools/data/other.json")' >tools/own_rows.py
printf 'import sys\nopen(sys.argv[2], "w").write(" ".join(sys.argv[3:]) + " | " + " ".join(open("applies").read().split()))\n' >tools/second_look.py
: >applies
mkdir tools/data; echo '{}' >tools/data/other.json
# The worker: times-2 is refused once and mended; times-4 onward meet the limit.
cat >tools/puzzle_worker.sh <<'EOF'
worker_runs() { mkdir -p "$PWD/runs"; echo "$PWD/runs"; }
worker_sid() { cut -d' ' -f1 "$1"; }
worker_annotate() {   # id log sidfile task note fill
  echo "01234567-89ab-cdef-0123-456789abcdef solve" >"$3"
  case "$1" in times-[4-9]*) echo "You've hit your weekly limit" >"$2"; return 1 ;; esac
  echo "ran $1${5:+ again: $5}" >"$2"
  if [ -n "${6:-}" ]; then echo "{\"fill\": \"$1${5:+ mended}\"}" >"$6"; echo '{}' >"tools/_ann_$1.json"; return; fi
  echo "$1: ${5:-$4}" >>"$PWD/turns"
  local m
  for m in $(cat "${3%.sid}.bag" 2>/dev/null || echo "$1"); do echo "mended: ${5:+yes}" >"tools/_ann_$m.json"; done
  [ -z "${5:-}" ] || : >tools/ok
}
# What reads a preamble with a model at home, once a puzzle held as its clues alone has its grid.
worker_read_filed() { echo "$1" >>readings; return 0; }
worker_bag_task() { echo "bag of $(xargs <"$1")"; }
worker_validate_errors() { cat "$1"; }
worker_apply() { echo "$1" >>applies; [ "$1" != times-3 ] || { worker_read_filed "$1"; return 5; }; [ "$1" = times-2 ] && ! grep -q again "$3" && { echo "mend it" >"$6"; return 3; }; return 0; }
EOF
git add -A && git commit -qm base && git push -q origin HEAD:master
master=$(git rev-parse HEAD)
export TMPDIR="$d/tmp" CT_CLOUD_WAIT=0.2 CT_CLOUD_WIDTH=1
mkdir "$TMPDIR"

unset CLAUDE_CODE_REMOTE
tools/cloud_run.sh start b-test cw-1 opus medium times-1 2>/dev/null; check "it does not run at home" 1 $?
export CLAUDE_CODE_REMOTE=true
tools/cloud_run.sh start b-test RUN opus medium times-1 2>/dev/null
check "the brief's word RUN is refused as a run id: its report would never be matched" 2 $?
tools/cloud_run.sh start b-test cw-1 opus medium times-1 times-2 times-3 times-4 times-5 times-6 times-7 times-8 times-9 >/dev/null
check "a second start starts nothing" 1 "$(tools/cloud_run.sh start b-test cw-1 opus medium times-1 | grep -c 'already started')"
out=$(tools/cloud_run.sh wait b-test)
check "the wait says when all are done" "all done" "$(tail -n 1 <<<"$out")"
check "four runs cut off in a row end the batch" "7 of 9 finished" "$(tail -n 2 <<<"$out" | head -n 1)"
printf 'Cloud-Usage: m input=1\nnoise\n' >"$d/usage"
check "the report goes out" reported "$(tools/cloud_run.sh report b-test "$d/usage" | tail -n 1)"
git fetch -q origin '+refs/heads/claude/burn-b-test:refs/x'
check "its trailers are what home looks for" "Cloud-Usage: m input=1 Cloud-Run: cw-1 Cloud-Report: cw-1" "$(git log -1 --format=%B refs/x | tail -n 4 | xargs)"
check "nothing reached master, and the branch holds none of it" "$master 1" \
  "$(git ls-remote origin refs/heads/master | cut -f1) $(git merge-base refs/x "$master" >/dev/null 2>&1; echo $?)"
check "one folder a puzzle and nothing else" "results" "$(git ls-tree --name-only refs/x | xargs)"
check "the mended fill is the one sent" '{"fill": "times-2 mended"}' "$(git show refs/x:results/times-2/fill.json)"
check "its second look is asked about there, once it is applied" "times-1 | times-1" "$(git show refs/x:results/times-1/asked)"
check "a mended one after the mended fill is applied" "times-2 | times-1 times-2 times-2" "$(git show refs/x:results/times-2/asked)"
check "a run cut off has none" 0 "$(git ls-tree -r --name-only refs/x results/times-4/ | grep -c asked)"
check "a fill whose preamble is still to be read is sent as it is, and home reads it" '{"fill": "times-3"} 0 no' \
  "$(git show refs/x:results/times-3/fill.json) $(git show refs/x:results/times-3/rc) $([ -e readings ] && echo yes || echo no)"
check "the base is the clone's commit" "$master" "$(git show refs/x:results/times-1/base)"
check "home takes the result as it is" "taken 10" "$(python3 - "$REPO/tools" <<'EOF'
import subprocess, sys
sys.path.insert(0, sys.argv[1])
import cloud_burn as cb
files = {}
for row in subprocess.run(["git", "ls-tree", "-r", "refs/x", "results/times-1/"], capture_output=True, text=True).stdout.splitlines():
    meta, path = row.split("\t")
    mode, _, blob = meta.split()
    files[path.split("/", 2)[2]] = (mode, subprocess.run(["git", "cat-file", "blob", blob], capture_output=True).stdout)
print("taken", len(cb.read_result({"ids": ["times-1"], "solve": True}, files)))
EOF
)"

# --- hints on held answers ---
tools/cloud_run.sh start b-hint cw-2 opus medium hint:times-11,times-12 hint:times-13 >/dev/null
check "a bag is one run" "2 of 2 finished" "$(tools/cloud_run.sh wait b-hint | tail -n 2 | head -n 1)"
check "with the bag's task" "times-11: bag of times-11 times-12" "$(sed -n 1p turns)"
check "what does not validate goes back to it, once" 1 "$(grep -c '^times-11: times-12 (its annotations' turns)"
check "a puzzle of its own gets the burn's task" 1 "$(grep -c '^times-13: Annotate the crossword times-13 ' turns)"
git fetch -q origin '+refs/heads/claude/burn-b-hint:refs/y'
check "its puzzles' hints come under its first, with no fill" "results/times-11/ann/times-11.json results/times-11/ann/times-12.json results/times-13/ann/times-13.json" \
  "$(git ls-tree -r --name-only refs/y | grep -E 'ann|fill' | xargs)"
check "a bag's second looks are asked about together" "times-11 times-12" "$(git show refs/y:results/times-11/asked | cut -d'|' -f1 | xargs)"
check "as they are after the mend" 'mended: yes' "$(git show refs/y:results/times-11/ann/times-12.json)"

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
