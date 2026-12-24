#!/usr/bin/env bash
# No tracked Python file carries a `# noqa` lint suppression: fix the code
# the rule flags instead (narrow the except, hoist the import, use `with`).
# A broad catch or a lazy import that is right says why in a plain comment.
set -euo pipefail
cd "$(dirname "$0")/.."
tools/no_noqa.sh || exit 1
echo "test_no_noqa: all passed"
