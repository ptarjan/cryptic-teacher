#!/usr/bin/env bash
# The deploy's caches of files that live directly in puzzles/, carried as one
# tar file each instead of an actions/cache glob over puzzles/.
#
#   bash tools/cache_tar.sh pack pages|shims|gz TAR   # before Save the ...
#   bash tools/cache_tar.sh pack heads TAR         # the social cards' first bytes (tools/card_heads.py)
#   bash tools/cache_tar.sh unpack TAR             # after Restore the ...
#
# Why: @actions/glob lists a directory with stack.push(...entries), one
# argument per entry, and a listing past ~120k entries overflows V8's stack.
# puzzles/ holds a page directory, a .js shim and a .js.gz per puzzle (~140k
# entries since the gzipped shims, commit 7d1b0bb398), so both caches' saves
# failed with "Maximum call stack size exceeded" and the next run started
# cold: every puzzle page rendered again (runs 38498612588, 38499371632).
# find lists the directory instead; the cache's path is just TAR.
# Keep a glob over puzzles/ out of any cache path.
#
# The tar is zstd-compressed (the file keeps its .tar name). The cache service
# then wraps one file it cannot shrink, and a restore writes that file, not an
# uncompressed copy of every page (~3GB) before unpacking it: the restores of
# several caches at once are bound by the runner's disk writes. tar reads
# either form by itself, so a store packed uncompressed still unpacks.
#
# The shims are a plain tar of four zstd-compressed ones (shims-part-0.tar.zst ...), unpacked side by side: ~112,000 small
# files are one core's work to write, 18 s beside a shard's scripts (run 51274609264), and its index waits for them. One
# compressed tar, as they were saved before, unpacks too.
set -euo pipefail
cd "${CACHE_TAR_ROOT:-$(dirname "$0")/..}"  # CACHE_TAR_ROOT: tests/test_cache_tar.sh
case "${1:-}" in
  pack)
    [ $# -eq 3 ] || { echo "usage: $0 pack pages|shims|gz|heads TAR" >&2; exit 2; }
    [ "$2" != heads ] || exec python3 tools/card_heads.py --keep "$3"
    case "$2" in
      pages)  # every page puzzles/<dir>/index.html and the page cache's keys
        list() {
          find puzzles -mindepth 2 -maxdepth 2 -name index.html -type f -print0
          [ -f .page-cache.pickle ] && printf '%s\0' .page-cache.pickle
          return 0
        } ;;
      shims)  # the puzzle shims and tools/shim_record.py's record of their hashes
        list() { find puzzles -maxdepth 1 -type f \( -name '*.js' -o -name shims.md5.json \) -print0; } ;;
      gz)     # the shims' gzipped copies and their manifest: only the deploy ships them, and in one tar with
              # the shims they were half of the 1.6 GB each test job that builds the index fetched and read past
        list() { find puzzles -maxdepth 1 -type f \( -name '*.js.gz' -o -name shims.gz.json \) -print0; } ;;
      *) echo "$0: pack what? pages, shims, gz or heads, not '$2'" >&2; exit 2 ;;
    esac
    tmp="$3.$$.tmp"
    if [ "$2" = shims ]; then   # in four parts, dealt out in turn (unpack, below)
      parts=$(mktemp -d "$3.XXXXXX") making=()
      list | split -t '\0' -n r/4 -a 1 -d - "$parts/list-"
      n=$(cat "$parts"/list-* | tr -dc '\0' | wc -c)
      for i in 0 1 2 3; do
        { tar --null -cf - -T "$parts/list-$i" | zstd -q -T0 -f -o "$parts/shims-part-$i.tar.zst"; } &
        making+=($!)
      done
      for one in "${making[@]}"; do wait "$one"; done
      tar -C "$parts" -cf "$tmp" shims-part-{0,1,2,3}.tar.zst
      rm -rf "$parts"
    else
      list | tar --null -cf - -T - | zstd -q -T0 -f -o "$tmp"
      n=$(tar -tf "$tmp" | wc -l)
    fi
    mv "$tmp" "$3"
    echo "cache_tar: $n file(s) in $3, $(( $(stat -c %s "$3") / 1000000 ))MB"
    ;;
  unpack)
    [ $# -eq 2 ] || { echo "usage: $0 unpack TAR" >&2; exit 2; }
    if [ ! -f "$2" ]; then
      echo "cache_tar: no $2 (a cold cache)"; exit 0
    fi
    # CT_SHIMS_JS_ONLY: without the shims' gzipped copies, which only the deploy ships (half the files).
    out() { tar -xvf "$@" ${CT_SHIMS_JS_ONLY:+--exclude='*.js.gz'} | wc -l; }
    if [ "$(head -c 11 "$2" | tr -d '\0')" = shims-part- ]; then
      counts=$(mktemp -d) running=()
      for part in $(tar -tf "$2"); do
        { tar -xOf "$2" "$part" | out - --zstd > "$counts/$part"; } &
        running+=($!)
      done
      failed=0
      for one in "${running[@]}"; do wait "$one" || failed=1; done
      n=$(cat "$counts"/* | awk '{ n += $1 } END { print n + 0 }')
      rm -rf "$counts"
      [ "$failed" = 0 ] || { echo "cache_tar: a part of $2 did not unpack" >&2; exit 1; }
    else
      n=$(out "$2")
    fi
    rm -f "$2"   # not shipped, and ~200MB of disk
    echo "cache_tar: $n file(s) from $2"
    ;;
  *) echo "usage: $0 pack pages|shims|gz|heads TAR | unpack TAR" >&2; exit 2 ;;
esac
