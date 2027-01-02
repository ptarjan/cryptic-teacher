#!/bin/bash
# The cloud side of a hint batch (tools/cloud_run.sh), run whole in a scratch clone with a stub worker:
# it refuses to run at home; it pushes each run's result to claude/burn-<batch> and nothing to master; the
# result is one home takes (tools/cloud_burn.py read_result); a refused fill is resumed once; runs cut off by
# a limit stop the batch; a preamble is read and committed in the clone before the first hint, and its reading sent; the report commit ends it; a bag is one run, resumed once for what does not validate.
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
cp "$REPO/tools/cloud_run.sh" "$REPO/tools/picture_guard.py" "$REPO/tools/cloud_pictures.py" "$REPO/tools/gitio.py" tools/
# The sources clone beside this one, with the pictures of times-31 and times-33 and 34, each a real PNG.
sources="$d/kept-apart"
python3 - "$sources/pictures" <<'EOF'
import struct, sys, zlib
from pathlib import Path
out = Path(sys.argv[1])
out.mkdir(parents=True)
part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
for n in (31, 33, 34):
    rows = b"".join(b"\0" + bytes((x * y * n) % 251 for x in range(64)) for y in range(64))
    (out / f"times-{n}.png").write_bytes(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 0, 0, 0, 0))
                                         + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))
(out / "note.txt").write_text("a page's own words, kept private\n")
EOF
( cd "$sources" && git init -q && git add -A && git -c user.name=t -c user.email=t@example.com commit -qm pictures )
grep '^ANNOTATE_PROMPT=' "$REPO/tools/prereset_backfill.sh" >tools/prereset_backfill.sh
: >tools/claude_session.sh; : >tools/build_annotate_prompt.py; : >tools/annotate_check.py; : >tools/annotate_bag.py
# times-12's hints fail until a resume has mended them.
printf 'import os, sys\nif sys.argv[1] == "times-12" and not os.path.exists("tools/ok"): sys.exit("  ERROR: 1A: no")\n' >tools/validate_annotations.py
# The modules the script asks, the real ones.
printf 'import sys\nsys.path.insert(0, "%s")\nimport cloud_burn\ncloud_burn.REPO = cloud_burn.Path.cwd()\nsys.exit(cloud_burn.main(sys.argv[1:]))\n' "$REPO/tools" >tools/cloud_burn.py
printf 'import re\nTRANSIENT = re.compile("weekly limit|API Error")\nBLOCKED = re.compile("Output blocked")\n' >tools/failed_inputs.py
printf 'def session_model(sid, pid): return "claude-opus-5-6"\n' >tools/apply_annotations.py
echo 'print("tools/data/other.json")' >tools/own_rows.py
printf 'import sys\nopen(sys.argv[2], "w").write(" ".join(sys.argv[3:]) + " | " + " ".join(open("applies").read().split()))\n' >tools/second_look.py
: >applies
mkdir tools/data; echo '{}' >tools/data/other.json
mkdir -p puzzles/times/2000
for n in 21 22 23 24; do echo '{"preamble": "Read me"}' >"puzzles/times/2000/times-$n.json"; done
# The worker: times-2 is refused once and mended; times-4 onward meet the limit.
cat >tools/puzzle_worker.sh <<'EOF'
worker_runs() { mkdir -p "$PWD/runs"; echo "$PWD/runs"; }
worker_sid() { cut -d' ' -f1 "$1"; }
worker_annotate() {   # id log sidfile task note fill
  echo "01234567-89ab-cdef-0123-456789abcdef solve" >"$3"
  # A hint run finds the reading committed, and what it writes over it is not what is sent.
  case "$1" in times-2[1-3])
    echo "$1 $(git show "HEAD:puzzles/times/2000/$1.json" | grep -c preambleGrants)" >>"$PWD/began"
    echo '{"preamble": "Read me", "preambleGrants": ["mine"]}' >"puzzles/times/2000/$1.json" ;;
  esac
  case "$1" in times-5[0-9]) echo "API Error: Output blocked by content filtering policy" >"$2"; return 1 ;; esac
  case "$1" in times-[4-9]*) echo "You've hit your weekly limit" >"$2"; return 1 ;; esac
  echo "ran $1${5:+ again: $5}" >"$2"
  if [ -n "${6:-}" ]; then
    echo "{\"fill\": \"$1${5:+ mended}\"}" >"$6"; echo '{}' >"tools/_ann_$1.json"
    # A run that leaves its picture in its result: as it is, and written out in its log.
    case "$1" in
      times-31) echo "pictures: ${CT_LENT_PICTURES:-none}" >>"$2" ;;
      times-33) cp "$CT_LENT_PICTURES/times-33.png" tools/_ann_times-33.json ;;
      times-34) base64 "$CT_LENT_PICTURES/times-34.png" >>"$2" ;;
    esac
    return
  fi
  echo "$1: ${5:-$4}" >>"$PWD/turns"
  local m
  for m in $(cat "${3%.sid}.bag" 2>/dev/null || echo "$1"); do echo "mended: ${5:+yes}" >"tools/_ann_$m.json"; done
  [ -z "${5:-}" ] || : >tools/ok
}
# A model's reading of the preambles of times-21 and times-23, committed as the real one is; times-22's cannot be had.
index_unlock() { :; }
worker_read_preambles() {
  local id
  for id in "$@"; do
    case "$id" in
      times-2[13]) echo '{"preamble": "Read me", "preambleGrants": [{"words": "Read me"}]}' >"puzzles/times/2000/$id.json"
        git add -A "puzzles/times/2000/$id.json"; worker_commit "Read the preamble of $id" "puzzles/times/2000/$id.json" || return 1 ;;
      times-22) echo "read_preamble: times-22: refused twice" >&2; return 1 ;;
    esac
  done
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
# `wait` gives up after 54 sleeps and says to wait again, as a session then does. At 0.2 s a sleep that is 11 s, which
# a loaded runner outlasts. Bounded, so a driver that hangs still fails what follows.
wait_out() {
  local said _
  for _ in $(seq 30); do
    said=$(tools/cloud_run.sh wait "$1")
    [ "${said##*$'\n'}" = "still running: wait again" ] || break
  done
  echo "$said"
}

unset CLAUDE_CODE_REMOTE
tools/cloud_run.sh start b-test cw-1 opus medium times-1 2>/dev/null; check "it does not run at home" 1 $?
export CLAUDE_CODE_REMOTE=true
tools/cloud_run.sh start b-test RUN opus medium times-1 2>/dev/null
check "the brief's word RUN is refused as a run id: its report would never be matched" 2 $?
tools/cloud_run.sh start b-test cw-1 opus medium times-1 times-2 times-3 times-4 times-5 times-6 times-7 times-8 times-9 >/dev/null
check "a second start starts nothing" 1 "$(tools/cloud_run.sh start b-test cw-1 opus medium times-1 | grep -c 'already started')"
out=$(wait_out b-test)
check "the wait says when all are done" "all done" "$(tail -n 1 <<<"$out")"
check "four runs cut off in a row end the batch" "7 of 9 finished" "$(tail -n 2 <<<"$out" | head -n 1)"
git fetch -q origin '+refs/heads/claude/burn-b-test:refs/x'
check "and the script reports it itself, for the session may be cut off too" "Cloud-Run: cw-1 Cloud-Report: cw-1" \
  "$(git log -1 --format=%B refs/x | tail -n 3 | xargs)"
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

# --- what earlier runs left ---
kept=$(printf '100644 blob %s\ttimes-14.json\n' "$(echo '{"old": 1}' | git hash-object -w --stdin)" | git mktree)
git push -q origin "$(git commit-tree "$kept" -m kept):refs/heads/claude/kept-b-kept"
tools/cloud_run.sh start b-kept cw-9 opus medium kept hint:times-14 >/dev/null
check "a batch with kept work runs its jobs" "1 of 1 finished" "$(wait_out b-kept | tail -n 2 | head -n 1)"
check "and has that work where its runs look for it" '{"old": 1}' "$(cat .failed_fills/times-14.json)"
rm -f turns

# --- hints on held answers ---
tools/cloud_run.sh start b-hint cw-2 opus medium hint:times-11,times-12 hint:times-13 >/dev/null
check "a bag is one run" "2 of 2 finished" "$(wait_out b-hint | tail -n 2 | head -n 1)"
check "with the bag's task" "times-11: bag of times-11 times-12" "$(sed -n 1p turns)"
check "what does not validate goes back to it, once" 1 "$(grep -c '^times-11: times-12 (its annotations' turns)"
check "a puzzle of its own gets the burn's task" 1 "$(grep -c '^times-13: Annotate the crossword times-13 ' turns)"
git fetch -q origin '+refs/heads/claude/burn-b-hint:refs/y'
check "its puzzles' hints come under its first, with no fill" "results/times-11/ann/times-11.json results/times-11/ann/times-12.json results/times-13/ann/times-13.json" \
  "$(git ls-tree -r --name-only refs/y | grep -E 'ann|fill' | xargs)"
check "a bag's second looks are asked about together" "times-11 times-12" "$(git show refs/y:results/times-11/asked | cut -d'|' -f1 | xargs)"
check "as they are after the mend" 'mended: yes' "$(git show refs/y:results/times-11/ann/times-12.json)"

# --- preambles nobody has read ---
tools/cloud_run.sh start b-read cw-3 opus medium times-21 times-22 hint:times-23,times-24 >/dev/null
out=$(wait_out b-read)
check "a job whose preamble could not be read is not run, and says so" "1 0" \
  "$(grep -c '^times-22 is left for home, its preamble could not be read: read_preamble: times-22: refused twice' <<<"$out") $(grep -c times-22 began)"
check "the others begin on a committed reading" "times-21 1 times-23 1" "$(xargs <began)"
git fetch -q origin '+refs/heads/claude/burn-b-read:refs/z'
check "each reading goes with its result, and the job not run has none" "results/times-21/grants/times-21.json results/times-23/grants/times-23.json" \
  "$(git ls-tree -r --name-only refs/z | grep -E 'grants|times-22' | xargs)"
check "as it was read, not as the hint run left it" '[{"words": "Read me"}]' "$(git show refs/z:results/times-21/grants/times-21.json)"
check "the base is the commit home knows, not the clone's own" "$master $master" \
  "$(git show refs/z:results/times-21/base) $(git show refs/z:results/times-23/base)"
check "the reading's commit is pushed nowhere" "$master 1" "$(git ls-remote origin refs/heads/master | cut -f1) $(git log -n 5 --format=%s | grep -c '^Read the preamble of times-21$')"

# --- page pictures, which must not reach this repository ---
export CLAUDE_CONFIG_DIR="$d/claude"
mkdir -p "$CLAUDE_CONFIG_DIR/projects/x"
printf '%s\n' '{"message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": "/r/tools/_scan_times-31.png"}}]}}' \
  '{"message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls tools/_scan_times-31.png"}}]}}' \
  >"$CLAUDE_CONFIG_DIR/projects/x/01234567-89ab-cdef-0123-456789abcdef.jsonl"
tools/cloud_run.sh start b-pic cw-4 opus medium picture:times-31,times-32,times-33,times-34 times-31 times-32 times-33 times-34 >/dev/null
out=$(wait_out b-pic)
check "a run with its picture says how often it opened it" 1 "$(grep -c '^times-31 finished (exit 0, page picture opened 1 times)$' <<<"$out")"
check "one whose picture is not there is not run" 1 "$(grep -c '^times-32 is left for home, the page picture of times-32 is not here$' <<<"$out")"
check "a result with a picture in it is not pushed" 1 "$(grep -c '^times-33 is left for home, its result is not pushed to a public repository: ann.json is no text$' <<<"$out")"
check "nor one with a picture written out as text" 1 "$(grep -c '^times-34 is left for home, its result is not pushed to a public repository: log holds a picture written as base64$' <<<"$out")"
tools/cloud_run.sh report b-pic "$d/usage" >/dev/null
git fetch -q origin '+refs/heads/claude/burn-b-pic:refs/p'
check "the branch has the one good result" "times-31" "$(git ls-tree --name-only refs/p results/ | cut -d/ -f2 | xargs)"
check "whose run was shown the batch's own copy, not the clone" 1 "$(git show refs/p:results/times-31/log | grep -c 'pictures: .*/ct-cloud-b-pic/pictures$')"

# --- a puzzle another source answered since the clone was made ---
git reset -q --hard && git clean -fdq
# Its clone is not beside this one: the guard takes one there for the sources', whose files no result may hold.
( git clone -q "$d/origin" "$d/away/other" && cd "$d/away/other" && echo '{"preamble": "Read me", "entries": [1]}' >puzzles/times/2000/times-24.json &&
  git -c user.name=t -c user.email=t@example.com commit -qam "the answers" && git push -q origin HEAD:master ) 2>/dev/null
tools/cloud_run.sh start b-old cw-5 opus medium times-24 times-1 >/dev/null
out=$(wait_out b-old)
check "one master changed since is not run, the next is" "1 1" \
  "$(grep -c '^times-24 is left for home, master has changed it since$' <<<"$out") $(grep -c '^times-1 finished' <<<"$out")"

# Blocked output is the item's: it breaks the row of runs cut off.
tools/cloud_run.sh start b-block cw-6 opus medium times-41 times-42 times-43 times-50 times-44 times-45 >/dev/null
out=$(wait_out b-block)
check "a run with blocked output is not one cut off" "6 of 6 finished" "$(tail -n 2 <<<"$out" | head -n 1)"

# Anything else in the clone that pushes meets the hook.
leak() {   # name, from file: a commit on master's with that file, pushed
  { cp "$2" "$1" && git add -f "$1" && git commit -qm leak; } || { echo "$1 was not committed"; return; }
  git push -q origin "HEAD:refs/heads/claude/leak" >"$d/said" 2>&1
  echo "$? $(grep -c 'not pushed to a public repository' "$d/said") $(git ls-remote origin refs/heads/claude/leak | wc -l)"
  git reset -q --hard HEAD~1
}
git reset -q --hard && git clean -fdq
check "a commit with a picture is refused by the hook" "1 1 0" "$(leak page.png "$sources/pictures/times-31.png")"
check "under another name too" "1 1 0" "$(leak page.txt "$sources/pictures/times-31.png")"
check "and any file of the sources clone, text or not" "1 1 0" "$(leak words.txt "$sources/pictures/note.txt")"
echo "read it in $sources/pictures" >"$d/named"
check "and the clone's name" "1 1 0" "$(leak named.txt "$d/named")"
echo "a hint's own words" >"$d/plain"
check "a plain file goes" "0 0 1" "$(leak plain.txt "$d/plain")"

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
