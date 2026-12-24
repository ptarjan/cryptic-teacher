#!/usr/bin/env bash
# Prints each `# noqa` lint suppression in tracked Python files; exit 1 when there is one.
#
#     tools/no_noqa.sh                    # every tracked .py, as the working tree has it
#     tools/no_noqa.sh <commit> <file>... # those files as <commit> holds them
#
# tests/test_no_noqa.sh and tools/push_checks.py both ask here.
set -euo pipefail
rev="${1:-}"
[ $# -eq 0 ] || shift
[ $# -gt 0 ] || set -- '*.py'
hits=$(git grep -n -E '#[[:space:]]*noqa\b' ${rev:+"$rev"} -- "$@" || true)
[ -z "$hits" ] && exit 0
printf '%s\n' "$hits"
echo "fix what each noqa above suppresses, then delete it"
echo "  (\`import _path  # puts tools/ on sys.path\` needs none: the linter already allows that import)"
exit 1
