#!/bin/bash
# Checks what cloud sessions wrote and publishes what passes, on a GitHub runner
# (.github/workflows/cloud-landings.yml), so landing does not wait for the home machine.
#
#   tools/cloud_publish.sh run [SECONDS]      # turn after turn while a batch is out, for at most that long; 3: time was up
#   tools/cloud_publish.sh turn               # one turn: claim, check side by side, publish. 4: nothing is out
#   tools/cloud_publish.sh replay BATCH...    # judge all that these batches pushed, each on its puzzle as its run read
#                                             # it, and publish nothing; a line an id: "landed ID" or "home ID why"
#
# The checks are the home burn's own, not a copy: a result is laid out and applied by tools/cloud_lane.sh
# (cloud_unpack, cloud_apply) and judged by tools/puzzle_worker.sh (worker_apply, worker_finish), as at home. What
# differs is that this machine has no model, no scans, no ledgers and nobody to alert. So whatever the worker would do
# but commit a puzzle that passed (a fix run, a dropped clue, a record of a failure, an alert) leaves the result to home,
# which judges it again from the start. No check is made easier here, and none is skipped: what this machine cannot
# check (cloud_landings.py needs) is left too.
#
# Two things of home's need no model and are done here as there. An answer the second look doubts is blanked, once, to be
# solved again, and what stands beside it is published without it (worker_look_reopen). And a preamble that was read
# before the hints is published first, in a commit of its own, so the hints are judged by it (read_first).
#
# The branch claude/burn-<batch> is a stranger's data, read as home reads it (cloud_burn.py read_result), and only for
# the jobs home lent. Who lands what is settled in the ledger (tools/cloud_landings.py), which moves in one atomic push
# with the puzzles.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

WORK="${CT_PUBLISH_DIR:-${RUNNER_TEMP:-/tmp}/ct-publish}"
export CT_CLOUD_DIR="$WORK/cloud"
#: Puzzles a turn claims, and how many results are checked at once: python, about 400 MB each.
MOST="${CT_PUBLISH_MOST:-80}"
WIDTH="${CT_PUBLISH_WIDTH:-$(nproc --all)}"   # --all: a plain nproc says 1 where OMP_NUM_THREADS is 1
#: Seconds from one push to the next: every push starts CI runs and a site build.
GAP="${CT_PUBLISH_GAP:-240}"
#: Seconds between looks while nothing waits, and how long nothing may be out before the run ends.
NAP="${CT_PUBLISH_NAP:-30}"
QUIET="${CT_PUBLISH_QUIET:-600}"
LEDGER=burn-landings

setup() {
  . tools/claude_session.sh
  alert() { echo "$*"; }
  . tools/puzzle_worker.sh
  . tools/cloud_lane.sh
  WORKER_JOB="the cloud landing" WORKER_WRAP="" WORKER_MODEL=opus WORKER_EFFORT=medium
  RUNS="$(worker_runs cloud-publish)" || exit 1
  # No page image can be opened here, and nothing may ask for one: home names the puzzles it has one of (land).
  export CT_NO_PAGE_IMAGE=1 OCR_REMOTE=
  python3 tools/build_annotate_prompt.py
  # Every turn has a folder of its own, so nothing of an earlier one is ever read as this one's.
  mkdir -p "$WORK"
  TURN="$(mktemp -d "$WORK/turn.XXXXXX")" || exit 1
  export CT_CLOUD_DIR="$TURN/cloud"
  mkdir -p "$TURN"/{passed,left,said,held,reread,reopened} "$CT_CLOUD_DIR/in"
}

# As the launcher has them (tools/prereset_backfill.sh): the fill applied under the model that wrote it. The second
# look's calls are only ever home's or the session's to make.
pool_apply_fill() {
  WORKER_BY="$(cat "$RUNS/$1.by" 2>/dev/null)" WORKER_EFFORT="$(<"$RUNS/$1.effort")" WORKER_MODEL="$(<"$RUNS/$1.model")" \
    worker_apply "$1" "$RUNS/$1.fill" "/tmp/ct-prereset-$1.txt" "/tmp/ct-prereset-$1.verdict" "$RUNS/$1.sid"
}
pool_ask_looks() { :; }

# The result being landed (in a subshell of its own) is home's, for the reason $1: its puzzles go back as committed.
leave() {
  local id
  alert() { echo "$*"; }
  [ -e "$TURN/left/$LEAD" ] || printf '%s\n' "$(printf '%s' "$1" | tr '\n' ' ' | cut -c1-300)" >"$TURN/left/$LEAD"
  for id in "${KEEP[@]}"; do discard_puzzle "$id"; worker_clean "$id"; done
  exit 0
}

# Judge the result in/$1. passed/$1 lists its puzzles when every one of them is to be published, their files in the
# tree as they are to be committed; else left/$1 says why not, and the tree is as it was.
land() {   # the id the result came under
  local in="$CT_CLOUD_DIR/in/$1" kind run="/tmp/ct-prereset-$1" id changed why
  local -a specs=()
  LEAD="$1" LANDED_IDS=()
  kind=$(<"$in/kind")
  mapfile -t KEEP <"$in/ids"
  # What home found no blog post of when it lent it: this runner has no index of the posts (corroborate.NO_POST_ENV).
  CT_NO_BLOG_POST="$(paste -sd, "$in/nopost")"
  # What home has a page image of (annotate_check.SCAN_AT_HOME_ENV).
  CT_SCAN_AT_HOME="$(paste -sd, "$in/scan")"
  export CT_NO_BLOG_POST CT_SCAN_AT_HOME
  alert() { leave "at home this is said out loud: $*"; }
  worker_annotate() { leave "it does not pass as it is, and the model is asked to mend it"; }
  worker_mark_alone() {
    [ $# -eq 0 ] || [ -z "$(python3 tools/reopen_answers.py --alone "$@" 2>/dev/null)" ] ||
      leave "an answer sent back is still to be solved"
  }
  worker_withdraw() { leave "withdrawn: $2"; }
  worker_file_unread() { leave "its preamble is to be read"; }
  worker_read_filed() { leave "its preamble is to be read"; }
  # Only a puzzle with its doubted answers blanked comes here (worker_reopen, which holds the index lock): it stays in
  # the tree and goes out with the turn's others of its kind.
  worker_commit() {   # subject paths...
    local id
    git reset -q -- "${@:2}"
    index_unlock
    case "$1" in "Reopen "*) ;; *) leave "it would commit something else: $1" ;; esac
    id="${1#Reopen }" id="${id%% *}"
    LANDED_IDS+=("$id")
    : >"$TURN/reopened/$LEAD"
  }
  # What passed whole is published with the rest of the turn; a clue dropped or still wrong is home's to record.
  worker_commit_soon() {
    [ -z "$3$5" ] || leave "part of it does not pass: $5"
    LANDED_IDS+=("$1")
  }
  worker_commit_batch() {
    local id post
    for id in "${WORKER_BATCH_IDS[@]}"; do
      post="${WORKER_BATCH_POST[$id]}"
      [ -z "${post%%|*}${post#*|*|}" ] || leave "part of it does not pass: $post"
      LANDED_IDS+=("$id")
    done
  }
  worker_in_turn() { "$@"; }
  for id in "${KEEP[@]}"; do specs+=("$(puzzle_spec "$id")" "$(clues_spec "$id")"); done
  changed=$(git diff --name-only "$(<"$in/base")" HEAD -- "${specs[@]}") || leave "the commit its run read is not to be had"
  # A reading alone (read_first's, or another's) moves no clue, as at home (cloud_lane.sh cloud_land).
  for id in "${KEEP[@]}"; do
    case "$changed" in
      *"/$id.json"*)
        [ -e "$in/grants/$id.json" ] && python3 tools/cloud_burn.py read-since "$(<"$in/base")" "$id" ||
          leave "changed while the cloud had it" ;;
    esac
  done
  cloud_unpack "$in" "$kind" "${KEEP[@]}"
  cloud_apply "$in" "$kind" "${KEEP[@]}"
  [ "$kind" != solve ] || [ "$(<"$run.apply")" = 0 ] || leave "its solve is refused: $(worker_verdict_line "$run.verdict")"
  why=$(python3 tools/cloud_landings.py needs "$run.asked" "$TURN/reread/$LEAD" "${KEEP[@]}") || leave "what it still needs could not be told"
  [ -z "$why" ] || leave "$why"
  WORKER_ASKED="$run.asked" WORKER_TURN_LIMIT=""
  worker_finish "$LEAD" Annotate "$RUNS/$LEAD.sid" "$run.txt"
  [ ! -e "$TURN/left/$LEAD" ] || leave ""
  [ "$(printf '%s\n' "${LANDED_IDS[@]}" | sort)" = "$(printf '%s\n' "${KEEP[@]}" | sort)" ] ||
    leave "not all of it would be committed: $(tail -n 1 "$TURN/said/$LEAD")"
  printf '%s\n' "${KEEP[@]}" >"$TURN/passed/$LEAD"
}

# The preamble readings the results $2... bring, checked as one made at home is (cloud_burn.py readings) and committed
# before any hint is applied. $1 is "publish", or "keep" for a replay, whose commit stays in this clone. A result whose
# reading is refused or does not reach master is home's.
read_first() {   # publish|keep lead...
  local how="$1" lead in id read base ok=1
  local -a ids=() got=() with=() specs=()
  shift
  for lead in "$@"; do
    in="$CT_CLOUD_DIR/in/$lead"
    [ -d "$in/grants" ] || continue
    mapfile -t ids <"$in/ids"
    specs=()
    for id in "${ids[@]}"; do specs+=("$(puzzle_spec "$id")"); done
    git diff --quiet "$(<"$in/base")" HEAD -- "${specs[@]}" || continue   # land says what of that
    if read=$(python3 tools/cloud_burn.py readings "$in" "${ids[@]}"); then
      with+=("$lead")
      # shellcheck disable=SC2206  # one id per word
      got+=($read)
    else
      for id in $read; do discard_puzzle "$id"; done
      echo "the reading of its preamble is refused" >"$TURN/left/$lead"
    fi
  done
  [ ${#got[@]} -gt 0 ] || return 0
  base=$(git rev-parse HEAD) specs=()
  for id in "${got[@]}"; do specs+=("$(puzzle_spec "$id")"); done
  if [ "$how" = keep ]; then
    git add -A -- "${specs[@]}" && git commit -q --no-verify -m "As the runs read their preambles" || ok=0
  else
    # Its own word is not taken for it (worker_commit goes on after a push that failed): master's is.
    PUSH_NOW=1 worker_commit_readings "${got[@]}" && git fetch -q --no-tags origin master &&
      git diff --quiet HEAD FETCH_HEAD -- "${specs[@]}" || ok=0
    [ "$(git rev-parse HEAD)" = "$base" ] || echo "$base" >>"$WORK/pushed"
  fi
  if [ "$ok" = 1 ]; then
    echo "read before their hints: ${got[*]}"
    return 0
  fi
  git reset -q "$base"
  for id in "${got[@]}"; do discard_puzzle "$id"; done
  for lead in "${with[@]}"; do echo "the reading of its preamble did not reach master" >"$TURN/left/$lead"; done
}

# Judge the results $@, $WIDTH at a time.
judge() {
  local lead
  for lead in "$@"; do
    [ ! -e "$TURN/left/$lead" ] || continue
    while [ "$(jobs -pr | wc -l)" -ge "$WIDTH" ]; do wait -n; done
    ( land "$lead" ) >"$TURN/said/$lead" 2>&1 &
  done
  wait
  for lead in "$@"; do
    [ -e "$TURN/passed/$lead" ] || [ -s "$TURN/left/$lead" ] || echo "its landing was cut off" >"$TURN/left/$lead"
  done
}

# Publish the results $@, all passed, in one commit, and the verdicts so far with it. When that push is refused, by
# halves, so that one that cannot go out costs only itself. $1 is the commit's verb: "Annotate", or "Reopen" for those with
# a doubted answer blanked, whose answers are not given to a reprint before that one is solved, as at home.
publish() {   # verb, the ids the results came under
  local what="$1" lead id with tip base half
  local -a gone=() open=()
  shift
  mapfile -t gone < <(python3 tools/cloud_landings.py settled "$@")
  for lead in "$@"; do
    if [[ " ${gone[*]} " == *" $lead "* ]]; then drop "$lead"; echo "[$lead] home took it back"; else open+=("$lead"); fi
  done
  [ ${#open[@]} -gt 0 ] || return 0
  base=$(git rev-parse HEAD)
  WORKER_BATCH_IDS=()
  for lead in "$TURN"/passed/*; do [[ " ${open[*]} " == *" ${lead##*/} "* ]] || mv "$lead" "$TURN/held/"; done
  for lead in "${open[@]}"; do
    while read -r id; do WORKER_BATCH_IDS+=("$id"); WORKER_BATCH_POST[$id]="||"; done <"$TURN/passed/$lead"
  done
  with=$(python3 tools/cloud_landings.py verdicts "$TURN")
  for lead in "$TURN"/held/*; do [ ! -e "$lead" ] || mv "$lead" "$TURN/passed/"; done
  if [ -n "$with" ]; then
    id="${WORKER_BATCH_IDS[*]}"
    # Its own word is not taken for it (worker_commit goes on after a push that failed): the ledger's is.
    ( [ "$what" = Annotate ] || worker_carry() { :; }
      PUSH_NOW=1 PUSH_WITH="$with" worker_commit_batch "$what" )
    tip=$(git ls-remote origin "refs/heads/$LEDGER" | cut -f1)
    if [ "$tip" = "${with%% *}" ]; then
      echo "published $(wc -w <<<"$id") puzzles: $id"
      echo "$base" >>"$WORK/pushed"
      for lead in "${open[@]}"; do rm -f "$TURN/passed/$lead"; done
      return 0
    fi
  fi
  git reset -q "$base"
  if [ ${#open[@]} -eq 1 ]; then
    drop "${open[0]}"
    echo "its commit was refused by the push" >"$TURN/left/${open[0]}"
    return 0
  fi
  half=$((${#open[@]} / 2))
  publish "$what" "${open[@]:0:half}"
  publish "$what" "${open[@]:half}"
}

# A passed result that is not published after all: its puzzles go back as committed.
drop() {
  local id
  while read -r id; do discard_puzzle "$id"; done <"$TURN/passed/$1"
  rm -f "$TURN/passed/$1"
}

turn() {
  local rc lead new branch old
  local -a leads=() passed=() reopened=()
  setup
  python3 tools/cloud_landings.py claim "$MOST" >"$TURN/claimed"; rc=$?
  [ "$rc" = 0 ] || return "$rc"
  mapfile -t leads < <(grep . "$TURN/claimed")
  read_first publish ${leads[@]+"${leads[@]}"}
  judge ${leads[@]+"${leads[@]}"}
  for lead in "$TURN"/passed/*; do
    [ -e "$lead" ] || continue
    if [ -e "$TURN/reopened/${lead##*/}" ]; then reopened+=("${lead##*/}"); else passed+=("${lead##*/}"); fi
  done
  [ ${#passed[@]} -eq 0 ] || publish Annotate "${passed[@]}"
  [ ${#reopened[@]} -eq 0 ] || publish Reopen "${reopened[@]}"
  # The rest of the verdicts, when no puzzle's push took them along.
  new=$(python3 tools/cloud_landings.py verdicts "$TURN") || return 1
  if [ -n "$new" ]; then
    read -r new branch old <<<"$new"
    git push -q --no-verify "--force-with-lease=refs/heads/$branch:$old" origin "$new:refs/heads/$branch" ||
      echo "the ledger moved: these are judged again"
  fi
  for lead in "$TURN"/left/*; do [ ! -e "$lead" ] || echo "left to home [${lead##*/}] $(<"$lead")"; done
  [ ${#leads[@]} -gt 0 ] || return 5
}

# Every turn is a process of its own on master as it stands, so its checks and its code are master's newest.
run() {
  local end=$((SECONDS + ${1:-18000})) rc pushed=-99999 busy=$SECONDS before
  mkdir -p "$WORK"
  while [ "$SECONDS" -lt "$end" ]; do
    if ! { git fetch -q --no-tags origin master && git checkout -q -f -B master FETCH_HEAD && git clean -qfd puzzles clues_only tools; }; then
      sleep "$NAP"; continue
    fi
    before=$(git rev-parse HEAD)
    rm -f "$WORK/pushed"
    env -u GH_TOKEN tools/cloud_publish.sh turn; rc=$?
    if [ -s "$WORK/pushed" ]; then
      pushed=$SECONDS
      # A push made with this workflow's own token starts no other workflow; a dispatch does.
      gh workflow run check.yml --ref master -f before="$before" || echo "::warning::check.yml did not start for the push after $before"
    fi
    case $rc in
      0) busy=$SECONDS; while [ "$SECONDS" -lt $((pushed + GAP)) ] && [ "$SECONDS" -lt "$end" ]; do sleep 5; done ;;
      5) busy=$SECONDS; sleep "$NAP" ;;   # out, and nothing of it is back
      4) [ $((SECONDS - busy)) -lt "$QUIET" ] || return 0
         sleep "$NAP" ;;
      *) echo "::warning::a turn ended with $rc"; sleep "$NAP" ;;
    esac
  done
  return 3
}

# Each result's puzzles put back as its run read them, in a commit of this clone alone; then judged.
replay() {
  local lead id base rel n=0
  local -a leads=()
  setup
  mapfile -t leads < <(python3 tools/cloud_landings.py replay "$@" | grep .)
  for lead in "${leads[@]}"; do
    base=$(<"$CT_CLOUD_DIR/in/$lead/base")
    while read -r id; do
      while read -r rel; do rm -f "$rel"; done < <(git ls-files -- "$(puzzle_spec "$id")")
      git checkout -q "$base" -- "$(puzzle_spec "$id")" 2>/dev/null
      git checkout -q "$base" -- "$(clues_spec "$id")" 2>/dev/null
      python3 tools/own_rows.py graft "$id" "$TURN/then/$lead"
      n=$((n + 1))
    done <"$CT_CLOUD_DIR/in/$lead/ids"
  done
  for rel in puzzles clues_only tools/data; do [ ! -d "$rel" ] || git add -A "$rel"; done
  git commit -q --no-verify -m "As the runs read them"
  echo "replaying ${#leads[@]} results of $n puzzles, $WIDTH at a time"
  SECONDS=0
  read_first keep "${leads[@]}"
  judge "${leads[@]}"
  echo "judged in ${SECONDS}s"
  for lead in "$TURN"/passed/*; do [ ! -e "$lead" ] || sed 's/^/landed /' "$lead"; done
  for lead in "$TURN"/left/*; do [ ! -e "$lead" ] || echo "home ${lead##*/} $(<"$lead")"; done
}

main() {
  local cmd="${1:-}"
  # It resets and commits in the tree it runs in.
  [ -n "${GITHUB_ACTIONS:-}${CT_PUBLISH_DIR:-}" ] || { echo "cloud_publish.sh is for a GitHub runner" >&2; exit 1; }
  shift
  case "$cmd" in
    run|turn|replay) "$cmd" "$@" ;;
    *) sed -n '2,10p' tools/cloud_publish.sh >&2; exit 2 ;;
  esac
}
main "$@"; exit
