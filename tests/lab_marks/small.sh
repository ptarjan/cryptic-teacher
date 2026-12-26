# small.sh SRC DST: a copy of the tree with a handful of puzzles, for booting the app in
set -e
mkdir -p "$2"; cd "$1"
git ls-files -z -- ':!puzzles' ':!clues_only' ':!docs' | xargs -0 cp --parents -t "$2"
cp -r --parents puzzles/quiptic/2001 puzzles/cryptic/2026 "$2" 2>/dev/null || cp -r --parents puzzles/quiptic/2001 "$2"
cp --parents tools/fixtures/format-puzzles/*/*.json "$2"
cd "$2"; git init -q .; git add -A . >/dev/null 2>&1; git -c user.name=x -c user.email=x@x commit -qm x
