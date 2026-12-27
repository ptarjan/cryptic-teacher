#!/bin/bash
# The runner's landing of cloud results (tools/cloud_publish.sh), whole turns of it in a scratch clone with the real
# worker, ledger and push, and stubs for the checkers:
#   - what passes whole reaches master in one commit, and the ledger says so in the same push;
#   - a refused solve, a failed validation, a doubted answer, a look not made and a puzzle master changed since are
#     each left to home, with the reason, and nothing of them stays in the tree or reaches master;
#   - one home takes back during the checks is not published;
#   - one whose commit conflicts costs only itself;
#   - a replay judges and publishes nothing.
#
#     bash tests/test_cloud_publish.sh
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/tests/_check.sh"
check() { want_got "$@"; }

d="$(mktemp -d)"
P="pubtest$$"   # a series of its own: the run files are in /tmp
trap 'rm -rf "$d" /tmp/ct-prereset-'"$P"'-*' EXIT
export HOME="$d/home" TMPDIR="$d/tmp" CT_PUBLISH_WIDTH=3 PUSH_BATCH_SECS=0
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
mkdir -p "$HOME" "$TMPDIR" "$d/bin"
git init -q --bare -b master "$d/origin"
git clone -q "$d/origin" "$d/run" 2>/dev/null
cd "$d/run" || exit 1
mkdir -p "puzzles/$P/1900" tools
for f in cloud_publish.sh cloud_lane.sh puzzle_worker.sh claude_session.sh claude_path.sh index_lock.sh worker_verdict.py push_puzzle_commit.sh yield_cpu.sh; do cp "$REPO/tools/$f" tools/; done
printf 'alert() { echo "$*"; }\n' >tools/alert.sh
printf 'tools/_*\n.ct-runs/\n.failed_fills/\n' >.gitignore
for n in $(seq 20); do echo "$P-$n" >"puzzles/$P/1900/$P-$n.json"; done
mkdir -p "clues_only/$P"   # two held as their clues alone
for n in 31 32; do echo "clues $n" >"clues_only/$P/$P-$n.json"; done
git add -A && git commit -qm base && git push -q origin HEAD:master
base=$(git rev-parse HEAD)

# python3 as the scripts call it: the ledger is the real one, on this clone; the checkers do what the result says.
real=$(command -v python3)
cat >"$d/ledger.py" <<EOF
import os, sys
from pathlib import Path
sys.path.insert(0, "$REPO/tools")
import cloud_burn, cloud_landings
cloud_burn.REPO = Path(os.environ.get("AT") or "$d/run")
sys.exit(cloud_landings.main(sys.argv[1:]))
EOF
cat >"$d/bin/python3" <<EOF
#!/bin/bash
file() { echo puzzles/$P/1900/\$1.json; }
case "\$1" in
  -c|*/worker_verdict.py) exec "$real" "\$@" ;;
  tools/cloud_landings.py)
    if [ "\$2" = needs ]; then
      ! grep -q GOOD "\$(file "\$5")" || echo "{\"\$5\": [\"printedClue\"]}" >"\$4"
      ! grep -q UNLOOKED "\$(file "\$5")" || echo "\$5: its second look is not made"
      exit 0
    fi
    exec "$real" "$d/ledger.py" "\${@:2}" ;;
  tools/cloud_burn.py) for id in "\${@:4}"; do cat "\$3/ann/\$id.json" >>"\$(file "\$id")"; done ;;
  tools/apply_solution.py)
    fill=\$(<"\$4")
    case "\$fill" in
      REFUSED) echo "REJECTED — 1 problem"; echo "  1a does not fit"; exit 1 ;;
      TAKEN) "$real" "$d/home.py" "\$2" ;;
      CONFLICT) "$d/elsewhere" "\$2" ;;
    esac
    rm -f "clues_only/$P/\$2.json"   # its grid is found: it is filed
    echo "\$fill" >>"\$(file "\$2")" ;;
  tools/validate_annotations.py) for id in "\${@:2}"; do ! grep -q INVALID "\$(file "\$id")" || { echo "  ERROR 1A: no"; exit 1; }; done ;;
  tools/second_look.py) if grep -q DOUBTED "\$(file "\$2")"; then echo "flagged: 1a"; else echo "flagged: "; fi ;;
  tools/puzzle_paths.py) file "\$2" ;;
  tools/provenance.py) echo "Made-by: a test" ;;
  tools/downloads.py|*/resolve_promotion_conflict.py|*/reapply_annotation.py|*/legacy_table.py) exit 1 ;;
esac
exit 0
EOF
# Home takes a result back while the runner checks it.
cat >"$d/home.py" <<EOF
import sys
from pathlib import Path
sys.path.insert(0, "$REPO/tools")
import cloud_burn, cloud_landings
cloud_burn.REPO = Path("$d/home-clone")
cloud_landings.take_back("batch-b", [sys.argv[1]])
EOF
# Master changes a puzzle while the runner checks it.
cat >"$d/elsewhere" <<EOF
#!/bin/bash
cd "$d/home-clone" && git pull -q origin master && echo changed >"puzzles/$P/1900/\$1.json" && git commit -qam "elsewhere" && git push -q origin HEAD:master
EOF
printf '#!/bin/bash\necho "gh $*" >>"%s/gh"\n' "$d" >"$d/bin/gh"
chmod +x "$d/bin/python3" "$d/bin/gh" "$d/elsewhere"
git clone -q "$d/origin" "$d/home-clone"

# batch NAME JOB...: a batch home lent, in the ledger, and its results on its branch. A JOB is ID=FILL, solved, or
# ID,ID=HINT, hinted in a bag.
batch() {
  "$real" - "$REPO" "$d/home-clone" "$base" "$@" <<'EOF'
import os, subprocess, sys, time
from pathlib import Path
repo, clone, base, batch, *args = sys.argv[1:]
sys.path.insert(0, repo + "/tools")
import cloud_burn, cloud_landings
cloud_burn.REPO = Path(clone)
jobs, rows = [], ""
def git(*a, **kw): return subprocess.run(["git", "-C", clone, *a], check=True, capture_output=True, text=True, **kw).stdout.strip()
for arg in args:
    ids, _, word = arg.partition("=")
    ids = ids.split(",")
    job = {"ids": ids, "solve": len(ids) == 1}
    jobs.append(job)
    read, word = word.startswith("READ+"), word.removeprefix("READ+")
    files = {"rc": "0", "sid": "01234567-89ab-cdef-0123-456789abcdef", "by": "claude-opus-5-6", "model": "opus",
             "effort": "medium", "base": base, "log": "", "asked": "[]"}
    files.update({"fill.json": word, "ann.json": "{}"} if job["solve"] else {f"ann/{p}.json": word + "\n" for p in ids})
    if read:
        files[f"grants/{ids[0]}.json"] = "[]"
    for rel, text in files.items():
        rows += f"100644 {git('hash-object', '-w', '--stdin', input=text)}\tresults/{ids[0]}/{rel}\n"
env = {**os.environ, "GIT_INDEX_FILE": f"{clone}/../index-{batch}"}
git("update-index", "--add", "--index-info", input=rows, env=env)
commit = git("commit-tree", git("write-tree", env=env), "-m", "results")
git("push", "-q", "origin", f"{commit}:refs/heads/claude/burn-{batch}")
cloud_landings.start_workflow = lambda: True
cloud_landings.offer(batch, jobs, time.time() + 9000)
EOF
}
says() { git fetch -q origin "+refs/heads/burn-landings:refs/seen" && git show refs/seen:landings.json | "$real" -c '
import json, sys
print(*sorted(f"{lead.rpartition(chr(45))[2]}:{d[chr(119)+"hat"]}" for r in json.load(sys.stdin).values() for lead, d in r["done"].items()))'; }
why() { git show refs/seen:landings.json | grep -A2 "\"$P-$1\": {" | grep why; }
master() { git fetch -q origin master && git show "origin/master:puzzles/$P/1900/$P-$1.json" | xargs; }
turn() { git fetch -q origin master && git checkout -q -f -B master origin/master && PATH="$d/bin:$PATH" CT_PUBLISH_DIR="$d/work" tools/cloud_publish.sh turn >"$d/said" 2>&1; }

turn; check "with no ledger nothing is out" 4 $?

# --- a turn ------------------------------------------------------------------------
echo changed >>"puzzles/$P/1900/$P-6.json" && git commit -qam "a re-read" && git push -q origin HEAD:master
batch batch-a "$P-1=GOOD" "$P-2=REFUSED" "$P-3=INVALID" "$P-4=DOUBTED" "$P-5=UNLOOKED" "$P-6=GOOD" "$P-7,$P-8=HINT"
before=$(git rev-parse origin/master)
turn; check "a turn that did something" 0 $?
check "the ledger says what became of each" "1:landed 2:home 3:home 4:home 5:home 6:home 7:landed" "$(says)"
check "what passed is on master" "$P-1 GOOD|$P-7 HINT|$P-8 HINT" "$(master 1)|$(master 7)|$(master 8)"
check "in one commit that holds nothing else" "1 $P-1.json $P-7.json $P-8.json" \
  "$(git rev-list --count "$before..origin/master") $(git diff --name-only "$before" origin/master | sed 's|.*/||' | sort -V | xargs)"
check "the reasons are kept" 5 "$( { why 2 | grep 'does not fit'; why 3 | grep 'mend it'; why 4 | grep 'doubts an answer'; why 5 | grep 'not made'; why 6 | grep 'changed while'; } | wc -l)"
check "with what home is to ask of a scan" 1 "$(git show refs/seen:landings.json | grep -c printedClue)"
check "nothing of the rest stays in the tree" "" "$(git status --porcelain)"
turn; check "then nothing is out" 4 $?

# --- taken back, and refused by the push ---------------------------------------------
batch batch-b "$P-11=TAKEN" "$P-12=GOOD" "$P-13=CONFLICT" "$P-14=GOOD"
turn; check "a turn with a race in it" 0 $?
check "home's word stands, and the conflict costs only itself" "11:home 12:landed 13:home 14:landed" "$(says | xargs -n1 | grep '^1[1-4]:' | xargs)"
check "master has the two" "$P-11|$P-12 GOOD|changed|$P-14 GOOD" "$(master 11)|$(master 12)|$(master 13)|$(master 14)"
check "and the tree is clean again" "" "$(git status --porcelain)"

# --- held as its clues alone ------------------------------------------------------------
git fetch -q origin master && git checkout -q -f -B master origin/master
echo "clues 32, read again" >"clues_only/$P/$P-32.json" && git commit -qam "a re-read" && git push -q origin HEAD:master
batch batch-d "$P-31=GOOD" "$P-32=GOOD" "$P-16=READ+GOOD"
before=$(git ls-remote origin refs/heads/master | cut -f1)
turn; check "a turn with two held as their clues alone" 0 $?
check "the one whose clues are as its run read them is landed" "31:landed 32:home" "$(says | xargs -n1 | grep '^3[12]:' | xargs)"
git fetch -q origin master
check "filed with its grid and gone from the clues, in one commit" "GOOD A puzzles/$P/1900/$P-31.json D clues_only/$P/$P-31.json" \
  "$(master 31) $(git diff --no-renames --name-status "$before" origin/master | sort | sed "s/\t/ /" | xargs)"
check "one whose preamble was read there too is home's, which files the reading first" "16:home 1 $P-16" \
  "$(says | xargs -n1 | grep '^16:') $(why 16 | grep -c 'preamble was read') $(master 16)"
check "the other is as it was" "clues 32, read again" "$(git show "origin/master:clues_only/$P/$P-32.json")"

# --- the loop, and a replay ----------------------------------------------------------
batch batch-c "$P-15=GOOD"
( PATH="$d/bin:$PATH" CT_PUBLISH_DIR="$d/work" CT_PUBLISH_GAP=0 CT_PUBLISH_NAP=0 CT_PUBLISH_QUIET=0 tools/cloud_publish.sh run 60 ) >"$d/said" 2>&1
check "the loop ends by itself when nothing is out" "0 $P-15 GOOD" "$? $(master 15)"
check "and has master's checks started" "gh workflow run check.yml --ref master -f before=" "$(cut -c1-49 "$d/gh")"
before=$(git ls-remote origin refs/heads/master refs/heads/burn-landings)
git checkout -q -f -B master origin/master
PATH="$d/bin:$PATH" CT_PUBLISH_DIR="$d/work" tools/cloud_publish.sh replay batch-a >"$d/said" 2>&1
check "a replay judges a landed batch as its runs read it" "home $P-2 home $P-3 home $P-4 home $P-5 landed $P-1 landed $P-6 landed $P-7 landed $P-8" \
  "$(grep -E '^(landed|home) ' "$d/said" | cut -d' ' -f1,2 | sort -V | xargs)"
check "and publishes nothing" "$before" "$(git ls-remote origin refs/heads/master refs/heads/burn-landings)"
( unset GITHUB_ACTIONS; tools/cloud_publish.sh turn ) 2>/dev/null; check "it does not run at home" 1 $?

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; cat "$d/said"; exit 1; }
