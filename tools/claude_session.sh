# Session ids for the `claude` runs these jobs make, so a run that dies can be
# RESUMED instead of bought a second time. A run that was cut off had already
# read the puzzle, worked out the wordplay and written half of it down; a fresh
# -p pays for all of that again.
#
# Sourced by both daily_update.sh and prereset_backfill.sh rather than written
# twice, because the way this fails is silent. The CLI accepts an empty
# --session-id by ignoring it, so a generator that is missing does not stop
# anything: every run simply gets its own fresh conversation, every --resume
# finds no transcript, and the mechanism is off with nothing in the log to say
# so. One copy, and it reports its own failure.

# claude_warm runs `claude -p`, so it needs the CLI on PATH as every such script does.
. "$(dirname "${BASH_SOURCE[0]}")/claude_path.sh"

# A fresh conversation id. python3 and not uuidgen: both callers already
# require python3 and neither can require uuidgen, which macOS has and the
# bridge's container does not.
session_id() {
  local id
  id=$(python3 -c 'import uuid; print(uuid.uuid4())') || id=""
  if [ -z "$id" ]; then
    echo "WARNING: no session id, so a failed run cannot be resumed and will" \
         "start over" >&2
    return 1
  fi
  printf '%s\n' "$id"
}

# Does the CLI still hold that conversation? A --resume naming a transcript
# that was never written fails on the spot, which would spend the run's one
# retry on nothing. An empty id is never a conversation.
session_exists() {
  [ -n "${1:-}" ] || return 1
  [ -n "$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects" -maxdepth 2 \
            -name "$1.jsonl" 2>/dev/null | head -1)" ]
}

# The CLI resumes a conversation only from the project directory of the cwd it
# runs in (the path with every character but a letter or digit made a dash), so
# one begun in another tree, a daily unit retried in a sibling tree, is copied
# into this tree's first. 0 when it is here.
session_here() {
  local root="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects" here src
  [ -n "${1:-}" ] || return 1
  here="$root/$(pwd -P | sed 's/[^A-Za-z0-9]/-/g')"
  [ -f "$here/$1.jsonl" ] && return 0
  src=$(find "$root" -maxdepth 2 -name "$1.jsonl" 2>/dev/null | head -1)
  [ -n "$src" ] && mkdir -p "$here" && cp "$src" "$here/"
}

# A one-shot run's conversation, named in sid file $1 so that a run stopped from
# outside (a restart, its unit's time limit) is resumed by the next attempt at
# the same task rather than bought again. Fills the array named $2 with the
# flags for it; when it resumes, the variable named $3 (the task) becomes the
# note saying it was stopped and what that may have cost, with the task after it.
# The caller removes $1 when the run ends: one still there was stopped. A day
# old, or with no transcript, it is not resumed.
session_args() {   # sidfile array-name task-var
  local -n _args="$2" _task="$3"
  local sid=""
  _args=()
  [ -s "$1" ] && read -r sid _ <"$1"
  if [ -n "$sid" ] && [ -z "$(find "$1" -mmin +1440 2>/dev/null)" ] && session_here "$sid"; then
    _args=(--resume "$sid")
    _task="You were stopped from outside (the job restarted or hit its time limit) and are now resumed. Edits you made to files may have been reset since: check them, redo from your reasoning above whatever is missing, and finish the task. As it stands now:

$_task"
    touch "$1"
    return 0
  fi
  sid=$(session_id) || { rm -f "$1"; return 0; }
  echo "$sid" >"$1"
  _args=(--session-id "$sid")
}

# Headless runs read the repo's settings alone: no user plugins, MCP servers or
# auto-memory, which put ~8k tokens in every turn and drew a third of sessions
# into the memory directory. The 5-minute cache, because nine turn gaps in ten
# are under 90s and a 1-hour cache write is billed at the higher rate.
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 CLAUDE_CODE_PROMPT_CACHE_TTL=5m
# CLAUDE_CODE_PROMPT_CACHE_TTL covers only the main-thread request sources; a
# run whose requests carry another source (annotate runs: 13 transcripts on
# 10-25 wrote 1-hour cache and no 5-minute) takes the subagent setting, so name
# that too, and FORCE_PROMPT_CACHING_5M beats every other source and setting.
export CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL=5m FORCE_PROMPT_CACHING_5M=1
# No gitStatus block in the context: building it runs `git status`, which costs
# minutes of CPU per run in this repo and nothing here reads it.
export CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1
# A -p run exits when the model ends its turn, so a command it backgrounds (or
# that the 2-minute Bash timeout backgrounds for it) never reports back and the
# work after it never happens. Every command runs in the foreground, with room
# for a whole-corpus check to finish.
export CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 BASH_DEFAULT_TIMEOUT_MS=900000
# shellcheck disable=SC2034  # used by the scripts that source this
CLAUDE_HEADLESS=(--strict-mcp-config --setting-sources project)

# The CLI picks its experiment settings at startup from the copy saved in its config file and
# refreshes that copy in the background, so a session that starts on an old copy can open on
# settings since withdrawn (2026-12-14: one opened on the wrong side of a lifted hold). Every
# session refreshes the copy, so it is old only where a batch begins: then one throwaway call
# ($0.004, ~2 s) refreshes it first. --bare and CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC skip
# the refresh: no run here may use either. Never fails its caller.
CLAUDE_WARM_SECS="${CLAUDE_WARM_SECS:-600}"
claude_warm() {   # model effort
  local cfg="${CLAUDE_CONFIG_DIR:-$HOME}/.claude.json"
  claude_settings_old "$cfg" || return 0
  (
    # Runs launched together wait for the first one's call, then find the copy fresh.
    if command -v flock >/dev/null 2>&1 && exec 9>"${TMPDIR:-/tmp}/ct-claude-warm.lock"; then
      flock -w 60 9 && claude_settings_old "$cfg" || exit 0
    fi
    local t0=$SECONDS before after
    before=$(claude_settings_age "$cfg")
    timeout 60 claude -p "Reply with: ok" --no-session-persistence --model "$1" --effort "$2" \
      "${CLAUDE_HEADLESS[@]}" --tools "" --disable-slash-commands --system-prompt "Reply with: ok" </dev/null >/dev/null 2>&1 9>&-
    after=$(claude_settings_age "$cfg")
    # One line when it fires (never when it skips), so a log shows a batch start did it.
    echo "claude_warm: settings copy was ${before:-?} s old, now ${after:-?} s old (refreshed: $([ -n "$after" ] && [ "${after:-99999}" -lt 120 ] && echo yes || echo no)), took $((SECONDS - t0)) s" >&2
  ) 2>&1 | cat >&2 || true
  return 0
}
# Seconds since the saved copy in config file $1 was refreshed; empty when unreadable.
claude_settings_age() {
  python3 - "$1" 2>/dev/null <<'PY' || true
import json, sys, time
print(int(time.time() - json.load(open(sys.argv[1]))["cachedGrowthBookFeaturesAt"] / 1000))
PY
}
# 0 when the saved copy in config file $1 is older than CLAUDE_WARM_SECS; 1 when fresh or not there.
claude_settings_old() {
  python3 - "$1" "$CLAUDE_WARM_SECS" 2>/dev/null <<'PY'
import json, sys, time
at = json.load(open(sys.argv[1]))["cachedGrowthBookFeaturesAt"] / 1000
sys.exit(0 if time.time() - at > float(sys.argv[2]) else 1)
PY
}
