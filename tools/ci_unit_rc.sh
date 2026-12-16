#!/usr/bin/env bash
# How a CI unit step reads the exit status of one tool it ran.
#
#   bash tools/ci_unit_rc.sh NAME RC      # 0: nothing to say. 75: a ::warning, exit 0. else: ::error, exit 1
#
# 75 is downloads.DEFERRED_RC, the "never began" of every filer: a source (the media disk, or a
# blog that did not answer after every retry: downloads.SourceUnavailable) was not there, nothing
# was changed, and the next tick tries again. That is not a failed step, but it is not silent
# either: the warning is an annotation on the run and a line in its summary, and a series that
# then stops arriving goes red in series-health (tools/series_health.py STALE_AFTER_DAYS). Any
# other status is a failure, with the status in the message; a traceback is rc 1, never 75.
#
# Used by .github/workflows/daily-units.yml; tests/test_ci_unit_rc.py runs it.
set -u
name=${1:?usage: ci_unit_rc.sh NAME RC}
rc=${2:?usage: ci_unit_rc.sh NAME RC}
case "$rc" in
  0) exit 0 ;;
  75)
    echo "::warning title=Deferred::$name deferred (rc=75): its source did not answer; nothing changed, the next tick retries"
    [ -z "${GITHUB_STEP_SUMMARY:-}" ] || echo "- deferred: \`$name\` (a source did not answer; retried at the next tick)" >> "$GITHUB_STEP_SUMMARY"
    exit 0 ;;
  *)
    echo "::error::$name failed (rc=$rc)"
    exit 1 ;;
esac
