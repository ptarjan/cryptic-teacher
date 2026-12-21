# A long shell test cut in slices that run on different runners, every section in exactly one:
#
#     . "$REPO/tests/_slices.sh"
#     parts 3
#     if part 0; then
#     ...a section that shares nothing with the others...
#     fi  # part
#
# CI_SLICE=i/3 (dealt out by SLICED in tools/ci_shards.js) runs the parts whose number is i mod 3;
# with no CI_SLICE every part runs. tests/_slices.py and tests/_slices.js do it for the other two
# languages; tests/test_slices.py holds all three to it. A mistake ends the script, red: a part
# that said no by accident would drop its checks in silence.
_parts=""
parts() {
  [[ "${1:-}" =~ ^[1-9][0-9]*$ ]] || { echo "_slices.sh: parts takes a count" >&2; exit 2; }
  _parts=$1
  [ -z "${CI_SLICE:-}" ] && return 0
  [[ "$CI_SLICE" =~ ^(0|[1-9][0-9]*)/([1-9][0-9]*)$ ]] && [ "${BASH_REMATCH[2]}" = "$_parts" ] \
    && [ "${BASH_REMATCH[1]}" -lt "$_parts" ] \
    || { echo "_slices.sh: CI_SLICE=$CI_SLICE, and this script cuts itself in $_parts" >&2; exit 2; }
}
part() {
  [ -n "$_parts" ] && [[ "${1:-}" =~ ^(0|[1-9][0-9]*)$ ]] || { echo "_slices.sh: part takes a number, after parts" >&2; exit 2; }
  [ -z "${CI_SLICE:-}" ] || [ $(($1 % _parts)) -eq "${CI_SLICE%/*}" ]
}
