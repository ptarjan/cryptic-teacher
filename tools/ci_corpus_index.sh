#!/usr/bin/env bash
# The build half of .github/actions/corpus-index: the glossary, the shim unpack, the
# index. A script of its own so tests.yml's corpus tier can start it in the background
# and run the scripts that do not read its output meanwhile.
# Needs the restored caches (the action restores them first) and the toolchain.
# CT_SHIMS_WAIT: a command that ends once the shims are unpacked, for a caller whose restore of them still
# runs; the reindex does what needs none of them first (fetch_puzzle.SHIMS_WAIT).
# CT_INDEX_HAND=TAR: pack the index once it is built, for the run's other jobs (tools/handed_index.py): beside what the
# caller does next, which waits for it with `bg_job.sh wait pack-index` and fails if it did.
# CT_INDEX_TAKE=TAR: take the one a job of this run has built, which `cache_bg.sh bg restore handed` brings; one that
# does not come in time, or does not fit this checkout, is built here as ever.
# CT_INDEX_LIGHT=TAR: before either, the one this run's `tests-passed` job builds without the puzzle files
# (tools/light_index.py), which `cache_bg.sh bg restore light` brings some 30 s after the push.
# STORE_STATS non-empty: print what the restored row store holds (reads all of it).
set -euo pipefail
export CT_ROW_TIMES=1
export CT_VIEW_SPOOL=1
export CT_SHIMS_JS_ONLY=1   # no test reads the deploy's .js.gz copies
: "${RUNNER_TEMP:=${TMPDIR:-/tmp}}"
STORE_STATS=${STORE_STATS:-}

take() {  # take NAME TAR: put the index in place that `cache_bg.sh bg restore NAME` brings as TAR, or say no
  bash tools/cache_bg.sh wait restore "$1"
  [ -f "$2" ] || return 1
  bash -c "${CT_SHIMS_WAIT:?the shims come from the deploy, not with the index}" || exit 1
  python3 tools/handed_index.py take "$2" || return 1
  [ -z "${CT_INDEX_READY:-}" ] || touch "$CT_INDEX_READY"   # as the reindex does (fetch_puzzle.INDEX_READY)
}
if [ -n "${CT_INDEX_LIGHT:-}" ] && take light "$CT_INDEX_LIGHT"; then
  # Nothing to hand on: what waits for the packing is told it is done.
  if [ -n "${CT_INDEX_HAND:-}" ]; then bash tools/bg_job.sh start pack-index true; fi
  exit 0
fi
if [ -n "${CT_INDEX_TAKE:-}" ]; then
  # Beside the wait, this job's part of the rows its builder lacks after an edit to their code; not beside the taking:
  # both write shims.
  if [ -n "${CT_ROWS_JOB:-}" ]; then
    python3 tools/row_share.py part & part=$!
    bash tools/cache_bg.sh wait restore handed
    wait "$part" || true
  fi
  if take handed "$CT_INDEX_TAKE"; then exit 0; fi
  echo "::warning title=Index built here::the run's own did not come, or did not fit; this job makes it again"
fi

ls -l .git/ct-rows.sqlite* .shim-cache.tar 2>/dev/null || true
# What the restored row store holds, by the code that made each row, so the next cut of
# its size can be chosen from the log (only where asked: it reads the whole store).
if [ -n "$STORE_STATS" ]; then
  python3 -I - > "$RUNNER_TEMP/row-store-stats.log" 2>&1 <<'PY' &
import sqlite3
# A row's key starts with 16 hex of the code that made it, then a colon.
conn = sqlite3.connect("file:.git/ct-rows.sqlite?mode=ro", uri=True, timeout=60)
by = conn.execute("SELECT substr(key, 1, instr(key, ':') - 1), count(*), sum(length(val)), sum(length(deps)),"
                  " min(used), max(used) FROM rows GROUP BY 1 ORDER BY 3 DESC").fetchall()
print(f"row store: {sum(r[1] for r in by)} rows, {len(by)} code keys, "
      f"{sum(r[2] or 0 for r in by) / 1e6:.0f} MB of values")
print("  code key             rows   MB values  MB deps  used (day numbers, min..max)")
for code, n, vals, deps, lo, hi in by[:15]:
    print(f"  {code or '(none)':<18} {n:>8} {(vals or 0) / 1e6:>10.1f} {(deps or 0) / 1e6:>8.1f}  {lo}..{hi}")
rest = by[15:]
if rest:
    print(f"  ... {len(rest)} more code keys: {sum(r[1] for r in rest)} rows, {sum(r[2] or 0 for r in rest) / 1e6:.1f} MB")
for used, n, vals in conn.execute("SELECT used, count(*), sum(length(val)) FROM rows GROUP BY 1 ORDER BY 1 DESC LIMIT 6"):
    print(f"  used day {used}: {n} rows, {(vals or 0) / 1e6:.1f} MB")
PY
  stats=$!
fi
# The glossary before --reindex: it restamps index.html with hashes of the files it
# names. It and the shim unpack touch different files (abbreviations.js, puzzles/*.js),
# so they run side by side; the index needs both, and the shims for its row keys.
t0=$SECONDS
python3 tools/build_abbreviations.py &
abbr=$!
[ -n "${CT_SHIMS_WAIT:-}" ] || bash tools/cache_tar.sh unpack .shim-cache.tar
wait "$abbr"
echo "(shim unpack and abbreviations, side by side: $((SECONDS - t0))s)"
CT_INDEX_BESIDE="prune_shims.prune_named ${CT_INDEX_BESIDE:-}" python3 tools/fetch_puzzle.py --reindex
if [ -n "${CT_INDEX_HAND:-}" ]; then bash tools/bg_job.sh start pack-index python3 tools/handed_index.py pack-pruned "$CT_INDEX_HAND"; fi
if [ -n "${stats:-}" ]; then wait "$stats" || true; cat "$RUNNER_TEMP/row-store-stats.log"; fi
