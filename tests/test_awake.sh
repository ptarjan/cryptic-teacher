#!/usr/bin/env bash
# The owner's predicted nights (tools/awake.py: the profile from synthetic message times), which the burn's planner
# fills around. The planner's own cases are tests/test_planner_*.py. The cases here live in the script (--self-test).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/awake.py --self-test
