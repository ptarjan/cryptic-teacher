#!/bin/bash
# The cloud side of a hint batch (docs/cloud-workers.md "A hint batch"): run in a Claude Code cloud session,
# never at home, it solves and annotates the batch's puzzles several at a time with the burn's own worker
# (tools/puzzle_worker.sh) and pushes what each run left, for home to check and land.
#
#   tools/cloud_run.sh start BATCH RUN MODEL EFFORT [kept] [no-post:ID,...] [scan:ID,...] [picture:ID,...] JOB...  # start the batch beside this shell
#   tools/cloud_run.sh wait BATCH                           # up to 9 minutes; prints "all done" at the end
#   tools/cloud_run.sh report BATCH USAGE_FILE              # the report commit, once all are done
#
# A JOB is one session: a puzzle's id, solved cold and then hinted; hint:ID, hints on the answers it holds; or
# hint:ID,ID..., a bag, the few clues due on each of several puzzles. no-post: names those of the jobs' puzzles
# whose series has blog posts (corroborate.NO_POST_ENV): their check does not wait for one. Home found none of them, or
# compares what comes back with the post itself.
#
# kept: the branch claude/kept-BATCH holds the fills and hints earlier runs left of some of them (cloud_burn.push_kept),
# which their runs here start from. Without it they start afresh.
#
# picture: names those whose cut page pictures home lent, in the clone of the private sources repository beside this one
# (tools/cloud_pictures.py). One whose picture is not there is not run. This repository is public: nothing that holds a
# picture is pushed to it (tools/picture_guard.py).
#
# It pushes to one branch, claude/burn-BATCH, which shares no history with master: results/<the job's first id>/
# holds the run's exit status, log, session id, author, model, effort and base commit, the replies to its second
# look's calls, its fill and its annotations as it left them (a hint job's in ann/<id>.json), its withdrawal if it made one, its rows of the
# shared tables, and in grants/<id>.json what a preamble nobody had read lets the clues leave out: that is read first, by a
# model run of its own (tools/read_preamble.py), and committed in this clone alone, as a hint run may not change what is committed. No puzzle file is in it: home builds that itself (tools/cloud_burn.py read_result,
# tools/cloud_lane.sh cloud_land).
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
usage() { sed -n '2,27p' tools/cloud_run.sh >&2; exit 2; }
[ "${CLAUDE_CODE_REMOTE:-}" = true ] || { echo "cloud_run.sh runs in a cloud session only" >&2; exit 1; }
[ $# -ge 2 ] || usage
cmd="$1" batch="$2"
shift 2
case "$batch" in *[!a-z0-9-]*|'') echo "no batch name: $batch" >&2; exit 2 ;; esac
WORK="${TMPDIR:-/tmp}/ct-cloud-$batch"
BRANCH="claude/burn-$batch"
#: Runs at once: 350-490 MB each of the VM's 16 GB, and its 4 cores are what their checks wait for.
WIDTH="${CT_CLOUD_WIDTH:-$(python3 tools/cloud_burn.py width)}"
#: Runs in a row that a limit, the login or the network ended before the rest are left for home.
CUT_OFF_MAX=4
#: The page pictures home lent (scan_crop.LENT_ENV), copied here so that no run sees the name of the clone they came in.
LENT="$WORK/pictures"

# Commit $WORK/tree as it stands on the batch's branch, with message $1, and push it. One at a time.
publish() (
  flock 7
  local tree commit parent=() path pause
  export GIT_INDEX_FILE="$WORK/index"
  export GIT_AUTHOR_NAME="Hint batch" GIT_AUTHOR_EMAIL=noreply@anthropic.com
  export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
  rm -f "$GIT_INDEX_FILE"
  ( cd "$WORK/tree" && find . -type f | sed 's|^\./||' ) | while IFS= read -r path; do
    printf '100644 %s\t%s\n' "$(git hash-object -w --no-filters "$WORK/tree/$path")" "$path"
  done | git update-index --add --index-info || return 1
  tree=$(git write-tree) || return 1
  [ ! -s "$WORK/head" ] || parent=(-p "$(<"$WORK/head")")
  commit=$(git commit-tree "$tree" ${parent[@]+"${parent[@]}"} -m "$1") || return 1
  python3 tools/picture_guard.py commit "$commit" || return 1
  for pause in 0 5 20 60; do
    sleep "$pause"
    git push -q origin "$commit:refs/heads/$BRANCH" && { echo "$commit" >"$WORK/head"; return 0; }
  done
  echo "could not push to $BRANCH"
  return 1
) 7>>"$WORK/lock"

# The commit that ends the batch for home, which then has the puzzles back that did not come. $1 is the file with the
# session's Cloud-Usage lines, if there is one.
send_report() {
  local run
  read -r run _ <"$WORK/args" || return 1
  publish "Hint batch $batch: $(cat "$WORK/finished" 2>/dev/null | wc -l) of $(wc -l <"$WORK/ids") runs ended

$(tail -n 5 "$WORK/log")

$(grep '^Cloud-Usage: ' "${1:-/dev/null}" 2>/dev/null)
Cloud-Run: $run
Cloud-Report: $run"
}

# What run $1 (exit status $2) left, into $WORK/out/$1: a solve's read before anything applies it here. $3... are
# the puzzles of a hint job.
take_down() {
  local id="$1" rec="$RUNS/$1" out="$WORK/out/$1" p m signed=""
  local -a list
  rm -rf "$out" && mkdir -p "$out/rows" || return 1
  echo "$2" >"$out/rc"
  tail -c 200000 "$rec.log" >"$out/log"
  worker_sid "$rec.sid" >"$out/sid"
  echo "$WORKER_MODEL" >"$out/model"
  echo "$WORKER_EFFORT" >"$out/effort"
  cp "$WORK/base" "$out/base"
  list=("${@:3}")
  [ ${#list[@]} -gt 0 ] || list=("$id")
  for m in "${list[@]}"; do
    [ ! -s "$WORK/read/$m.json" ] || { mkdir -p "$out/grants" && cp "$WORK/read/$m.json" "$out/grants/"; }
  done
  if [ $# -eq 2 ]; then
    [ ! -s "$rec.fill" ] || cp "$rec.fill" "$out/fill.json"
    if [ -s "tools/_ann_$id.json" ]; then cp "tools/_ann_$id.json" "$out/ann.json"; signed=1; fi
    for p in txt grant; do
      [ ! -e "tools/_withdrawn_$id.$p" ] || cp "tools/_withdrawn_$id.$p" "$out/withdrawn.$p"
    done
  else
    mkdir "$out/ann" "$out/withdrawn"
    for m in "${@:3}"; do
      if [ -s "tools/_ann_$m.json" ]; then cp "tools/_ann_$m.json" "$out/ann/$m.json"; signed=1; fi
      for p in txt grant; do
        [ ! -e "tools/_withdrawn_$m.$p" ] || cp "tools/_withdrawn_$m.$p" "$out/withdrawn/$m.$p"
      done
    done
  fi
  if [ -n "$signed" ]; then
    python3 -c 'import sys; sys.path.insert(0, "tools"); import apply_annotations; print(apply_annotations.session_model(*sys.argv[1:]) or "")' \
      "$(<"$out/sid")" "$id" >"$out/by"
    [ -s "$out/by" ] && [ -n "$(<"$out/by")" ] || rm -f "$out/by"
  fi
  python3 tools/own_rows.py files | while IFS= read -r p; do
    [ -f "$p" ] && mkdir -p "$out/rows/$(dirname "$p")" && cp "$p" "$out/rows/$p"
  done
  python3 tools/cloud_burn.py pack "$out" "$id" "${@:3}"
}

# A hint job's run on the puzzles $2..., its task $1, as run_claude and pool_launch start it at home. The one resume
# a puzzle that does not validate gets (_worker_finish) is had here, where the conversation is; home judges the
# result the same, whatever this says.
hint() {
  local prompt="$1" id="$2" rec="$RUNS/$2" m wrong="" said="$WORK/said-$2" rc
  shift
  rm -f "$rec.bag"
  python3 tools/annotate_check.py --view "$@" >/dev/null 2>&1
  if [ $# -gt 1 ]; then
    printf '%s\n' "$@" >"$rec.bag"
    python3 tools/annotate_bag.py view "$@" >/dev/null
    prompt=$(worker_bag_task "$rec.bag")
  fi
  worker_annotate "$id" "$rec.log" "$rec.sid" "$prompt"
  rc=$?
  [ "$rc" -eq 0 ] || return "$rc"
  for m in "$@"; do
    [ ! -e "tools/_withdrawn_$m.txt" ] && [ -s "tools/_ann_$m.json" ] || continue
    python3 tools/validate_annotations.py "$m" >"$said" 2>&1 ||
      wrong+="$m (its annotations are tools/_ann_$m.json) does not validate:"$'\n'"$(worker_validate_errors "$said")"$'\n\n'
  done
  [ -n "$wrong" ] || return 0
  wrong+="Fix those clues in the tools/_ann_<id>.json of their puzzle and nothing else, following tools/annotate_prompt.md, and run python3 tools/annotate_check.py <id> for each such puzzle until it reports clean. Do not commit. If a puzzle cannot be fixed honestly, leave it."
  worker_annotate "$id" "$rec.log" "$rec.sid" "$wrong" "$wrong"
  return 0
}

# Read the preambles of a job's puzzles that nobody has, before anything else is asked about them, and keep what was read.
# Non-zero when one could not be had: the job is not run then, and home, which gets no result, has its puzzles back.
read_first() {   # id...
  worker_read_preambles "$@" || return 1
  python3 tools/cloud_burn.py keep-readings "$WORK/read" "$(<"$WORK/base")" "$@"
}

# What earlier runs left, where worker_annotate looks for it. Never fails: a run without it solves afresh.
fetch_kept() {
  local pause ref="claude/kept-$batch"
  for pause in 0 5 20; do
    sleep "$pause"
    git fetch -q --no-tags origin "+refs/heads/$ref:refs/kept" && mkdir -p .failed_fills &&
      git archive refs/kept | tar -x -C .failed_fills && return
  done
  echo "$ref could not be read: its puzzles start afresh"
}

# Puzzle $1's run ended with $2: one more in a row that a limit, the login or the network ended, or none.
count_cut_off() {
  if [ "$2" -ne 0 ] && python3 -c 'import sys; sys.path.insert(0, "tools"); import failed_inputs as f; t = open(sys.argv[1], errors="replace").read(); sys.exit(bool(f.BLOCKED.search(t)) or not f.TRANSIENT.search(t))' "$RUNS/$1.log"; then
    echo "$1" >>"$WORK/cut-off"
  else
    rm -f "$WORK/cut-off"
  fi
}

# Whether master has changed every puzzle of a job since this clone was made, by more than hints: another source answered it
# or mended its clues, and home would throw the run's work away. Asked before a model is paid for: of a batch that runs for
# an hour, 19 solves were thrown away so in a night (2026-12-31). A fetch that fails says no: home judges the result as ever.
outdated() {   # solve|hint id...
  (
    flock 8
    [ -z "$(find "$WORK/fetched" -newermt "-60 seconds" 2>/dev/null)" ] || exit 0
    timeout 60 git fetch -q --no-tags origin "+refs/heads/master:refs/master-now" && : >"$WORK/fetched"
  ) 8>>"$WORK/fetch-lock" 2>/dev/null || return 1
  python3 tools/cloud_burn.py outdated "$1" "$(<"$WORK/base")" refs/master-now "${@:2}"
}

# One job: its run, the one resume a refused fill or refused hints get (worker_apply, as at home), its
# result pushed. The apply here only decides on that resume; home applies the fill again and judges.
one() {
  local id rec prompt rc applied ids=() m lent=() read="" why
  case "$1" in hint:*) IFS=, read -ra ids <<<"${1#hint:}" ;; esac
  id="${ids[0]:-$1}" rec="$RUNS/${ids[0]:-$1}"
  prompt="${ANNOTATE_PROMPT//@/$id}"
  for m in "${ids[@]:-$id}"; do
    case ",$(cat "$WORK/picture" 2>/dev/null)," in *",$m,"*) lent+=("$m") ;; *) continue ;; esac
    if [ ! -s "$LENT/$m.png" ]; then
      echo "$id is left for home, the page picture of $m is not here"
      echo "$id" >>"$WORK/finished"
      return
    fi
  done
  if outdated "$([ ${#ids[@]} -gt 0 ] && echo hint || echo solve)" "${ids[@]:-$id}"; then
    echo "$id is left for home, master has changed it since"
    echo "$id" >>"$WORK/finished"
    return
  fi
  if ! read_first "${ids[@]:-$id}" >"$rec.log" 2>&1; then
    echo "$id is left for home, its preamble could not be read: $(tail -n 1 "$rec.log" | cut -c1-200)"
    count_cut_off "$id" 1
    echo "$id" >>"$WORK/finished"
    return
  fi
  if [ ${#ids[@]} -gt 0 ]; then
    hint "$prompt" "${ids[@]}"
  else
    worker_annotate "$id" "$rec.log" "$rec.sid" "$prompt" "" "$rec.fill"
  fi
  rc=$?
  # Its time was up, which is no verdict on the puzzle (failed_inputs.TRANSIENT reads this).
  [ "$rc" -ne 124 ] || echo "run timed out" >>"$rec.log"
  take_down "$id" "$rc" ${ids[@]+"${ids[@]}"}
  if [ "$rc" -eq 0 ] && [ ${#ids[@]} -eq 0 ]; then
    worker_apply "$id" "$rec.fill" "$rec.log" "$rec.verdict" "$rec.sid" "$rec.note"
    applied=$?
    if [ "$applied" -eq 3 ]; then
      worker_annotate "$id" "$rec.log" "$rec.sid" "$prompt" "$(<"$rec.note")" "$rec.fill"
      applied=$?
      take_down "$id" "$applied"
      if [ "$applied" -eq 0 ]; then
        worker_apply "$id" "$rec.fill" "$rec.log" "$rec.verdict" "$rec.sid" "$rec.note"
        applied=$?
      fi
    fi
  else
    applied=$rc
  fi
  # The second look's calls (tools/second_look.py), made here on the puzzle as home will have it: at home each would
  # wait minutes for its start behind the machine's other work. Home judges the replies, and asks again about a clue
  # that reads differently there.
  [ ${#ids[@]} -gt 0 ] || ids=("$id")
  [ "$applied" -ne 0 ] || python3 tools/second_look.py --ask "$WORK/out/$id/asked" "${ids[@]}" || true
  count_cut_off "$id" "$rc"
  if [ ${#lent[@]} -gt 0 ]; then
    read=", page picture opened $(python3 tools/cloud_pictures.py opened "$(worker_sid "$rec.sid")" "${lent[@]}") times"
    echo "$id${read}" >>"$WORK/out/$id/log"
  fi
  if ! why=$(python3 tools/picture_guard.py files "$WORK/out/$id" 2>&1); then
    echo "$id is left for home, its result is $(tail -n 1 <<<"$why" | cut -c1-300)"
    echo "$id" >>"$WORK/finished"
    return
  fi
  mkdir -p "$WORK/tree/results" && mv "$WORK/out/$id" "$WORK/tree/results/$id"
  publish "Hint batch $batch: $id" && echo "$id finished (exit $rc$read)"
  echo "$id" >>"$WORK/finished"
}

drive() {
  . tools/claude_session.sh
  # Not told to anyone here: home judges the same run again and says it there.
  alert() { echo "$*"; }
  . tools/puzzle_worker.sh
  # The one commit made here is a reading (worker_commit_readings, with the index lock held), in this clone alone: what is
  # pushed is the results, and their base is the commit the batch began on.
  worker_commit() {   # subject paths...
    local rc=1
    case "$1" in
      "Read the preamble of "*)
        git -c user.name="Hint batch" -c user.email=noreply@anthropic.com -c commit.gpgsign=false commit -q --no-verify -m "$1"
        rc=$? ;;
      *) echo "a batch commits nothing here" ;;
    esac
    [ "$rc" -eq 0 ] || git reset -q -- "${@:2}"
    index_unlock
    return "$rc"
  }
  # A withdrawn run's ask for a second reading goes home with its withdrawal, and is made there.
  worker_reread_preamble() { return 1; }
  # A puzzle held as its clues alone whose preamble waited for its solve: home files the fill and reads the preamble
  # then (worker_apply's 5), so no model is paid for that here.
  worker_file_unread() {
    [ -s "$2" ] && [[ "$3" == *[Pp]reamble* ]] || return 1
    discard_puzzle "$1"
    python3 tools/clues_only.py unread "$1" >/dev/null
  }
  worker_read_filed() { return 0; }
  read -r _ WORKER_MODEL WORKER_EFFORT <"$WORK/args"
  WORKER_JOB="the cloud batch" WORKER_WRAP="timeout 60m"
  RUNS="$(worker_runs cloud)" || exit 1
  git rev-parse HEAD >"$WORK/base"
  # No page image can be opened here but the pictures home lent: it names the other puzzles it has one of. Grids are
  # searched on this VM.
  export CT_NO_PAGE_IMAGE=1 OCR_REMOTE=
  [ ! -s "$WORK/picture" ] || export CT_LENT_PICTURES="$LENT"
  CT_NO_BLOG_POST="$(cat "$WORK/nopost" 2>/dev/null)"
  CT_SCAN_AT_HOME="$(cat "$WORK/scan" 2>/dev/null)"
  export CT_NO_BLOG_POST CT_SCAN_AT_HOME
  eval "$(grep '^ANNOTATE_PROMPT=' tools/prereset_backfill.sh)"
  python3 tools/build_annotate_prompt.py
  [ ! -e "$WORK/kept" ] || fetch_kept
  local id
  while IFS= read -r id; do
    while [ "$(jobs -pr | wc -l)" -ge "$WIDTH" ]; do wait -n; done
    if [ "$(cat "$WORK/cut-off" 2>/dev/null | wc -l)" -ge "$CUT_OFF_MAX" ]; then
      echo "$CUT_OFF_MAX runs in a row were cut off: the rest are left for home"
      break
    fi
    one "$id" &
  done <"$WORK/ids"
  wait
  # What cut the last runs off, a used-up quota above all, ends the session over this shell too: it never comes to step
  # "report", and home would wait an hour before it took the batch for silent. A session that lives on reports again.
  [ ! -s "$WORK/cut-off" ] || send_report
  : >"$WORK/done"
}

case "$cmd" in
  start)
    [ $# -ge 4 ] || usage
    case "$1" in cw-?*) ;; *) echo "'$1' is no run id: start again with the id on the Cloud-Run line of the brief (cw-...)" >&2; exit 2 ;; esac
    python3 tools/picture_guard.py install || { echo "the guard on pushes could not be put in place: nothing is run" >&2; exit 1; }
    mkdir "$WORK" 2>/dev/null || { echo "batch $batch is already started: wait for it"; exit 0; }
    echo "$1 $2 $3" >"$WORK/args"
    shift 3
    case "${1:-}" in kept) : >"$WORK/kept"; shift ;; esac
    case "${1:-}" in no-post:*) echo "${1#no-post:}" >"$WORK/nopost"; shift ;; esac
    case "${1:-}" in scan:*) echo "${1#scan:}" >"$WORK/scan"; shift ;; esac
    case "${1:-}" in picture:*)
      echo "${1#picture:}" >"$WORK/picture"
      mkdir "$LENT" && cp ../*/pictures/*.png "$LENT/" 2>/dev/null   # one that is not there is not run (one)
      shift ;;
    esac
    printf '%s\n' "$@" >"$WORK/ids"
    setsid nohup tools/cloud_run.sh drive "$batch" >"$WORK/log" 2>&1 </dev/null &
    echo $! >"$WORK/pid"
    echo "started $# runs, $WIDTH at a time" ;;
  drive) drive ;;
  wait)
    [ -d "$WORK" ] || { echo "batch $batch is not started" >&2; exit 1; }
    for _ in $(seq 54); do
      [ ! -e "$WORK/done" ] && kill -0 "$(<"$WORK/pid")" 2>/dev/null || break
      sleep "${CT_CLOUD_WAIT:-10}"
    done
    tail -n 5 "$WORK/log"
    echo "$(cat "$WORK/finished" 2>/dev/null | wc -l) of $(wc -l <"$WORK/ids") finished"
    if [ -e "$WORK/done" ] || ! kill -0 "$(<"$WORK/pid")" 2>/dev/null; then echo "all done"; else echo "still running: wait again"; fi ;;
  report)
    send_report "${1:-}" && echo "reported" ;;
  *) usage ;;
esac
