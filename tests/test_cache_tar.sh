#!/usr/bin/env bash
# tools/cache_tar.sh round trip on a small tree: pack takes exactly the files
# each deploy cache carried as a glob (puzzles/*/index.html and the page
# store; puzzles/*.js, *.js.gz, shims.gz.json, shims.md5.json) with their mtimes, unpack puts
# them back and removes the tar, and a missing tar is a cold cache, not an error.
set -euo pipefail
cd "$(dirname "$0")/.."
tool=$PWD/tools/cache_tar.sh
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CACHE_TAR_ROOT=$tmp/a
mkdir -p "$tmp/a/puzzles/times-1" "$tmp/a/puzzles/cryptic/2020" "$tmp/a/puzzles/times-2"
echo one > "$tmp/a/puzzles/times-1/index.html"
echo two > "$tmp/a/puzzles/times-2/index.html"
echo hub > "$tmp/a/puzzles/cryptic/index.html"
echo '{}' > "$tmp/a/puzzles/cryptic/2020/x.json"      # a puzzle file: in neither
echo deep > "$tmp/a/puzzles/cryptic/2020/index.html"  # too deep for */index.html
echo store > "$tmp/a/.page-cache.pickle"
echo shim > "$tmp/a/puzzles/times-1.js"
echo gz > "$tmp/a/puzzles/times-1.js.gz"
echo '{}' > "$tmp/a/puzzles/shims.gz.json"
echo '{}' > "$tmp/a/puzzles/shims.md5.json"
echo '{}' > "$tmp/a/puzzles/index.json"               # not a shim
touch -d 2020-01-02 "$tmp/a/puzzles/times-1.js.gz"
fail() { echo "test_cache_tar: $*" >&2; exit 1; }
listed() { tar -tf "$1" | sort | tr '\n' ' '; }

bash "$tool" pack pages "$tmp/pages.tar" >/dev/null
[ "$(listed "$tmp/pages.tar")" = ".page-cache.pickle puzzles/cryptic/index.html puzzles/times-1/index.html puzzles/times-2/index.html " ] \
  || fail "pages packed: $(listed "$tmp/pages.tar")"
bash "$tool" pack shims "$tmp/shims.tar" >/dev/null
[ "$(listed "$tmp/shims.tar")" = "shims-part-0.tar.zst shims-part-1.tar.zst shims-part-2.tar.zst shims-part-3.tar.zst " ] \
  || fail "shims packed: $(listed "$tmp/shims.tar")"
in_parts() { for i in 0 1 2 3; do tar -xOf "$1" "shims-part-$i.tar.zst" | tar --zstd -tf -; done | sort | tr '\n' ' '; }
[ "$(in_parts "$tmp/shims.tar")" = "puzzles/shims.md5.json puzzles/times-1.js " ] || fail "shims in the parts: $(in_parts "$tmp/shims.tar")"
bash "$tool" pack gz "$tmp/gz.tar" >/dev/null
[ "$(listed "$tmp/gz.tar")" = "puzzles/shims.gz.json puzzles/times-1.js.gz " ] || fail "gzipped shims packed: $(listed "$tmp/gz.tar")"

# Unpack into a fresh checkout: the files come back, mtimes kept, tar gone.
export CACHE_TAR_ROOT=$tmp/b
mkdir -p "$tmp/b/puzzles"
cp "$tmp/pages.tar" "$tmp/b/.page-cache.tar"
cp "$tmp/shims.tar" "$tmp/b/.shim-cache.tar"
cp "$tmp/gz.tar" "$tmp/b/.shim-gz-cache.tar"
bash "$tool" unpack .page-cache.tar | grep "4 file(s)" >/dev/null || fail "unpack pages count"
bash "$tool" unpack .shim-cache.tar | grep "2 file(s)" >/dev/null || fail "unpack shims count"
bash "$tool" unpack .shim-gz-cache.tar | grep "2 file(s)" >/dev/null || fail "unpack gzipped shims count"
[ ! -e "$tmp/b/.page-cache.tar" ] && [ ! -e "$tmp/b/.shim-cache.tar" ] || fail "tar left behind"
cmp -s "$tmp/a/puzzles/times-2/index.html" "$tmp/b/puzzles/times-2/index.html" || fail "page differs"
cmp -s "$tmp/a/.page-cache.pickle" "$tmp/b/.page-cache.pickle" || fail "store differs"
[ "$(stat -c %Y "$tmp/b/puzzles/times-1.js.gz")" = "$(stat -c %Y "$tmp/a/puzzles/times-1.js.gz")" ] \
  || fail "mtime lost"

# One compressed tar, as the shims were saved before they were packed in parts, unpacks too.
(cd "$tmp/a" && tar -cf - puzzles/times-1.js puzzles/shims.md5.json | zstd -q -o "$tmp/b/.shim-cache.tar")
rm "$tmp/b/puzzles/times-1.js"
bash "$tool" unpack .shim-cache.tar | grep "2 file(s)" >/dev/null && [ -e "$tmp/b/puzzles/times-1.js" ] || fail "unpack shims in one piece"

# The shims in parts: the same files come back, without the gzipped ones where only the shims are asked for, and a part
# cut off is an error, never a corpus some of whose shims are missing.
export CACHE_TAR_ROOT=$tmp/c
mkdir -p "$tmp/c" "$tmp/parts"
(cd "$tmp/a" && tar -cf - puzzles/times-1.js puzzles/times-1.js.gz | zstd -q -o "$tmp/parts/shims-part-0.tar.zst"
 tar -cf - puzzles/shims.md5.json | zstd -q -o "$tmp/parts/shims-part-1.tar.zst")
(cd "$tmp/parts" && tar -cf "$tmp/parts.tar" shims-part-0.tar.zst shims-part-1.tar.zst)
cp "$tmp/parts.tar" "$tmp/c/.shim-cache.tar"
bash "$tool" unpack .shim-cache.tar | grep "3 file(s)" >/dev/null || fail "unpack parts count"
cmp -s "$tmp/a/puzzles/times-1.js" "$tmp/c/puzzles/times-1.js" && [ -e "$tmp/c/puzzles/shims.md5.json" ] || fail "a part's file is missing"
[ "$(stat -c %Y "$tmp/c/puzzles/times-1.js.gz")" = "$(stat -c %Y "$tmp/a/puzzles/times-1.js.gz")" ] || fail "mtime lost in the parts"
rm -r "$tmp/c/puzzles"; cp "$tmp/parts.tar" "$tmp/c/.shim-cache.tar"
CT_SHIMS_JS_ONLY=1 bash "$tool" unpack .shim-cache.tar | grep "2 file(s)" >/dev/null || fail "unpack parts, shims only"
[ ! -e "$tmp/c/puzzles/times-1.js.gz" ] && [ ! -e "$tmp/c/.shim-cache.tar" ] || fail "a gzipped shim, or the tar, left"
head -c 20 "$tmp/parts/shims-part-1.tar.zst" > "$tmp/cut" && mv "$tmp/cut" "$tmp/parts/shims-part-1.tar.zst"
(cd "$tmp/parts" && tar -cf "$tmp/c/.shim-cache.tar" shims-part-0.tar.zst shims-part-1.tar.zst)
if bash "$tool" unpack .shim-cache.tar >/dev/null 2>&1; then fail "a part cut off passed"; fi
export CACHE_TAR_ROOT=$tmp/b

# A cold cache: nothing restored is not an error.
bash "$tool" unpack .page-cache.tar | grep cold >/dev/null || fail "missing tar"
# No page store yet (a first build) still packs the pages.
rm "$tmp/a/.page-cache.pickle"
CACHE_TAR_ROOT=$tmp/a bash "$tool" pack pages "$tmp/p2.tar" >/dev/null
[ "$(tar -tf "$tmp/p2.tar" | wc -l)" = 3 ] || fail "pack without a store"
echo "test_cache_tar: all passed"
