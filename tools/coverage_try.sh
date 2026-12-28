#!/bin/bash
# One of the day's tries at the coverage ledger (household-plugins/cryptic-archive-coverage):
# tools/coverage.sh, with the arguments given, unless today's ledger is saved. Asked here,
# before that script waits for memory or sets up its tree, so a try with nothing to do costs
# nothing. A day with no ledger after the last try is told by tools/pile_track.py (ledger_missing).
# shellcheck disable=SC2034  # it files nothing, and neither does what it starts (see there)
CT_SALVAGE_PATHS=""
if [ -s "${COVERAGE_STATE:-$HOME/.cache/coverage_ledger}/$(date +%F).json" ]; then
  echo "coverage: today's ledger is saved already"
  exit 0
fi
exec "$(dirname "$0")/coverage.sh" "$@"
