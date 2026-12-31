# Put the `claude` CLI on PATH, wherever this machine keeps it. Source it.
#
# One home for a fact that every timed job needs and that is different on every
# machine they run on: a Mac installs the CLI under ~/.local/bin or
# ~/.claude/local, the bridge container symlinks it into /usr/local/bin, and on
# a host where nothing installed it separately the only copy is the one the
# agent SDK ships inside its own wheel. A job that cannot find it does not
# fail — it skips annotation and reports the machine as logged out — so this
# looks in all of them before giving up.
export PATH="$HOME/.local/bin:$HOME/.claude/local:$HOME/.local/node/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"
if ! command -v claude >/dev/null 2>&1; then
  # Located through the package rather than by path, which is pinned to a
  # Python version this script has no business knowing.
  bundled=$(python3 -c 'import claude_agent_sdk, os; print(os.path.join(os.path.dirname(claude_agent_sdk.__file__), "_bundled"))' 2>/dev/null)
  if [ -n "$bundled" ] && [ -x "$bundled/claude" ]; then
    export PATH="$bundled:$PATH"
  fi
fi

# Then the page readers' own Python and tesseract, where this machine keeps them apart. tools/ocr_remote.py reads on
# the desktop only when both ends hold the same versions (matched()); where the shared Python has others,
# ~/.local/ocr-venv holds the desktop's: a venv that sees the shared packages behind its pinned ones, with a link in
# bin/ to the desktop's tesseract build. `python3 tools/ocr_remote.py check`, OCR_REMOTE set, names what differs.
[ ! -x "$HOME/.local/ocr-venv/bin/python3" ] || export PATH="$HOME/.local/ocr-venv/bin:$PATH"

# A job started from a bridge session (track-job, a hand start) inherits the
# bridge's own claude variables, and its runs would pass for bridge turns:
# tagged entrypoint sdk-py, which the usage tally skips as the bridge's, and
# carrying the bridge's session id. Every run starts from none of them.
# CLAUDE_CONFIG_DIR stays: it is where the job's login lives.
unset CLAUDECODE CLAUDE_PID CLAUDE_EFFORT CLAUDE_MODEL CLAUDE_AGENT_SDK_VERSION \
  CLAUDE_CODE_ENTRYPOINT CLAUDE_CODE_SESSION_ID CLAUDE_CODE_CHILD_SESSION \
  CLAUDE_CODE_MESSAGING_SOCKET CLAUDE_CODE_MESSAGING_TOKEN CLAUDE_CODE_SHELL_PREFIX \
  CLAUDE_CODE_SESSION_ATTENDED CLAUDE_CODE_EXECPATH CLAUDE_CODE_TMPDIR \
  CLAUDE_CODE_STREAM_CLOSE_TIMEOUT CLAUDE_CODE_ENABLE_PROMPT_SUGGESTION

# Claude Code builds a gitStatus block for its context by running `git status`
# in the cwd: 1.5-3 minutes of CPU in this repo, the biggest single
# load-average cost of every burn, and no job here reads it. Verified: with
# this set, no git child appears during a run.
export CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1

# Report every run's API requests to the bridge's usage books. A run with
# `--setting-sources project` never reads the login's settings, which carry the
# telemetry variables, and a `--no-session-persistence` run writes no
# transcript, so without these its spend is in no book. household's
# settings/otlpenv.py is the one list of them; a caller's own value wins. The
# household checkout is found as tools/alert.sh finds it. Where there is none
# (a machine with no bridge) nothing is set.
_ct_hh=""
[ -z "${HOUSEHOLD_LIVE_CHECKOUT:-}" ] || _ct_hh="${HOUSEHOLD_CHECKOUT:-/app}"
if [ -z "$_ct_hh" ]; then
  _ct_git="$(dirname "${BASH_SOURCE[0]}")"
  _ct_hh="$(dirname "$(dirname "$(git -C "$_ct_git" rev-parse --path-format=absolute \
    --git-common-dir 2>/dev/null || echo "$_ct_git/../.git")")")/household"
  unset _ct_git
fi
if [ -f "$_ct_hh/settings/otlpenv.py" ]; then
  eval "$(python3 "$_ct_hh/settings/otlpenv.py" 2>/dev/null)" || true
fi
unset _ct_hh
