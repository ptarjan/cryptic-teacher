#!/usr/bin/env python3
# The cache pruning that keeps the 10 GB allowance from evicting the small daily caches, and the
# daily units' reading of a deferred tool (rc 75).
#
#     python3 tests/test_prune_caches.py
#
# 2026-12-16: a build's saves are ~5.7 GB under keys that carry the commit, and the older
# generation was deleted only at the build's last step, so ~11.5 GB sat in the 10 GB allowance
# for a while after every save and GitHub evicted the entries used least often: fetchers-state,
# fifteensquared, blog-timesforthetimes (read by the Daily units run, which then ran cold and
# died). No network here: the listings are made up and `gh` is never run.
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path

import prune_caches as P
from _check import want_got_expected_brackets as check, fails
from _workflow import expanded


A, B, C = "a" * 40, "b" * 40, "c" * 40
NOW = datetime(2026, 12, 16, 12, 30, tzinfo=UTC)


def entry(key, minutes_ago_accessed):
    return {"key": key, "lastAccessedAt": (NOW - timedelta(minutes=minutes_ago_accessed)).isoformat().replace("+00:00", "Z")}


# 1. Families: a commit's sha, else a run id (and its attempt), ends a key.
check("a sha key's family", "og-all-", P.family(f"og-all-{A}"))
check("a fingerprinted sha key's family", "seo-pages-", P.family(f"seo-pages-{'7' * 64}-{A}"))
check("an hourly key under a 64-hex hash is one family", "integrity-rows-g-",
      P.family(f"integrity-rows-g-{'d' * 64}-2026121612"))
check("a run-id key's family", "fetchers-state-", P.family("fetchers-state-49790634517"))
check("a run-id-and-attempt key's family", "row-cache-ratings-", P.family("row-cache-ratings-49672964982-1"))
check("row-cache by sha and by run id are not one family", False,
      P.family(f"row-cache-{A}") == P.family("row-cache-ratings-49672964982-1"))
check("two blogs are two families", False,
      P.family("blog-bigdave44-49756198096") == P.family("blog-timesforthetimes-49756198096"))
check("a fixed key has no generation", "rapidocr-models-v1", P.family("rapidocr-models-v1"))

# 2. superseded(): what to delete right after KEY is saved.
listed = [entry(f"og-all-{C}", 1), entry(f"og-all-{B}", 44), entry(f"og-all-{A}", 600), entry(f"git-store-{C}", 1)]
check("the older generations go, the newest stays", [f"og-all-{B}", f"og-all-{A}"],
      P.superseded(listed, f"og-all-{C}", NOW))
check("another family is not touched", [], P.superseded(listed, f"git-store-{C}", NOW))
check("nothing goes when the save is not listed (it failed or was skipped)", [],
      P.superseded(listed[1:], f"og-all-{C}", NOW))
check("an entry restored in the last minutes stays (a run may be downloading it)", [f"og-all-{A}"],
      P.superseded([entry(f"og-all-{C}", 1), entry(f"og-all-{B}", 1), entry(f"og-all-{A}", 600)], f"og-all-{C}", NOW))
check("one the same build restored 99 s before its save goes (git-store, 2026-12-16)", [f"og-all-{B}"],
      P.superseded([entry(f"og-all-{C}", 0), entry(f"og-all-{B}", 99 / 60)], f"og-all-{C}", NOW))
check("a slower save of an older commit keeps the newer entry and itself",
      [f"og-all-{A}"], P.superseded([entry(f"og-all-{C}", 5), entry(f"og-all-{B}", 6), entry(f"og-all-{A}", 600)],
                                    f"og-all-{B}", NOW))
check("ci-results is never touched", [], P.superseded([entry(f"ci-results-{B}", 600), entry(f"ci-results-{A}", 600)],
                                                      f"ci-results-{B}", NOW))
check("a run-id family keeps its newest", ["fetchers-state-1111111111"],
      P.superseded([entry("fetchers-state-2222222222", 1), entry("fetchers-state-1111111111", 900)],
                   "fetchers-state-2222222222", NOW))
check("row-cache by sha leaves the nightly's row-cache-ratings alone", [f"row-cache-{A}"],
      P.superseded([entry(f"row-cache-{B}", 1), entry("row-cache-ratings-4967296498-1", 800), entry(f"row-cache-{A}", 800)],
                   f"row-cache-{B}", NOW))
check("an entry with no access time counts as idle", [f"og-all-{A}"],
      P.superseded([entry(f"og-all-{B}", 1), {"key": f"og-all-{A}"}], f"og-all-{B}", NOW))

# 2b. A deploy's row store saved after a later commit's rows would be what the next pushes restore: it goes.
times = {A: "2026-12-22T20:37:20Z", B: "2026-12-22T20:54:00Z"}
ahead = [entry(f"row-cache-{A}", 0), entry(f"row-cache-index-{B}", 4)]
check("the rows of an older commit, saved after a later one's, are outrun", True, P.outrun(ahead, f"row-cache-{A}", times.get))
check("the later commit's own deploy is not", False,
      P.outrun([entry(f"row-cache-{B}", 0), entry(f"row-cache-index-{A}", 4)], f"row-cache-{B}", times.get))
check("nor the same commit's", False,
      P.outrun([entry(f"row-cache-{B}", 0), entry(f"row-cache-index-{B}", 4)], f"row-cache-{B}", times.get))
check("a commit whose time is not known outruns nothing, and is not outrun", (False, False),
      (P.outrun(ahead, f"row-cache-{A}", {A: times[A], B: ""}.get), P.outrun(ahead, f"row-cache-{A}", {A: "", B: times[B]}.get)))
check("no other family is", False, P.outrun([entry(f"og-all-{A}", 0), entry(f"row-cache-index-{B}", 4)], f"og-all-{A}", times.get))

# 3. The end-of-run sweep covers the run-id families now, and honours the same grace.
swept = P.stale_families([entry("fetchers-state-2222222222", 1), entry(f"og-all-{C}", 1), entry("fetchers-state-1111111111", 900),
                          entry(f"og-all-{B}", 1), entry(f"og-all-{A}", 900)], NOW)
check("the sweep takes the older run-id entry and the idle older sha entry only",
      ["fetchers-state-1111111111", f"og-all-{A}"], swept)
check("without a clock it takes every older entry", [f"og-all-{B}", f"og-all-{A}"],
      P.stale_families([entry(f"og-all-{C}", 1), entry(f"og-all-{B}", 1), entry(f"og-all-{A}", 900)]))

# With prefixes the sweep asks for those families alone, and keeps the newest of each.
facts, gone, asked = [f"test-facts-{s}-{sha}" for sha in (C, B) for s in ("0", "f0")], [], []
was = P.listing, P.delete
P.listing = lambda *args: asked.append(args) or ([entry(k, 900) for k in facts] if "test-facts-" in args else [])
P.delete = gone.append
P.main(["prune_caches.py", "families", "test-facts-", "integrity-facts-"])
P.listing, P.delete = was
check("the sweep of a prefix keeps the newest of each of its families", [f"test-facts-0-{B}", f"test-facts-f0-{B}"], gone)
check("and lists nothing else", [("--key", "test-facts-", "--limit", "200"), ("--key", "integrity-facts-", "--limit", "200")], asked)

# 4. The wiring: a save prunes its family at once, in the background beside the deploy.


def cache_bg(mode, prune_rc=0, action_rc=0, **env):
    """(rc, what ran in order) of `tools/cache_bg.sh run MODE x`, the cache action and prune_caches.py stubbed."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "tools").mkdir()
        shutil.copy(REPO / "tools" / "cache_bg.sh", tmp / "tools")
        (tmp / "tools" / "prune_caches.py").write_text(
            f"import sys\nopen({str(tmp / 'ran')!r}, 'a').write('prune ' + ' '.join(sys.argv[1:]) + '\\n')\nsys.exit({prune_rc})\n")
        for each in ("save", "restore"):
            entry = tmp / "action" / "dist" / f"{each}-only" / "index.js"
            entry.parent.mkdir(parents=True)
            entry.write_text(f"require('fs').appendFileSync({json.dumps(str(tmp / 'ran'))}, '{each}\\n'); process.exit({action_rc})\n")
        base = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_REPOSITORY") and not k.startswith("CB_")}
        p = subprocess.run(["bash", str(tmp / "tools" / "cache_bg.sh"), "run", mode, "x"], capture_output=True, text=True, timeout=60,
                           env={**base, "RUNNER_TEMP": str(tmp), "CB_ACTION_DIR": str(tmp / "action"), "CB_KEY": "row-cache-1", "CB_PATH": "p",
                                "ACTIONS_RUNTIME_TOKEN": "t", **env})
        return p.returncode, (tmp / "ran").read_text().splitlines()


TOKEN = {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "o/r"}
check("cache_bg.sh prunes the key's family after a save, once the action ran", (0, ["save", "prune superseded row-cache-1"]),
      cache_bg("save", **TOKEN))
check("a prune that fails never fails the save", (0, ["save", "prune superseded row-cache-1"]), cache_bg("save", prune_rc=1, **TOKEN))
check("a save that failed, a job with no token and a restore prune nothing", [(1, ["save"]), (0, ["save"]), (0, ["restore"])],
      [cache_bg("save", action_rc=1, **TOKEN), cache_bg("save"), cache_bg("restore", **TOKEN)])
pages = (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
build_env = re.search(r"\n    env:\n((?:      .*\n)+)    steps:", pages).group(1)
check("the build job has the token the prune needs", True, "GH_TOKEN: ${{ github.token }}" in build_env)
check("and the permission to delete caches", True, "\n  actions: write" in pages)
du = expanded("daily-units.yml")
check("daily-units may delete caches and prunes the fetchers' state after saving it", (True, True),
      ("\n  actions: write" in du, 'prune_caches.py superseded "fetchers-state-$GITHUB_RUN_ID"' in du))

# 5. tools/ci_unit_rc.sh: 0 quiet, 75 a warning and not a failure, anything else a failure.
def unit(rc):
    with tempfile.TemporaryDirectory() as tmp:
        summary = Path(tmp) / "summary.md"
        p = subprocess.run(["bash", "tools/ci_unit_rc.sh", "genius_puzzles.py", str(rc)], capture_output=True, text=True,
                           cwd=REPO, env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)})
        return p.returncode, p.stdout.strip(), summary.read_text() if summary.exists() else ""


check("rc 0 says nothing", (0, "", ""), unit(0))
rc, out, summary = unit(75)
check("rc 75 is not a failure, and is a visible warning", (0, True, True),
      (rc, out.startswith("::warning") and "genius_puzzles.py deferred" in out, "genius_puzzles.py" in summary))
check("rc 1 (a traceback) is a failure", (1, "::error::genius_puzzles.py failed (rc=1)"), unit(1)[:2])
check("rc 2 is a failure", 1, unit(2)[0])
check("rc 127 is a failure", 1, unit(127)[0])
check("no ::error for a deferral", False, "::error" in out)

# 6. Every unit step in daily-units.yml reads its status through the helper, so none treats 75 as red.
check("no step still tests its own `rc = 0`", [], re.findall(r'.*\[ "\$rc" = 0 \] \|\| \{ echo "::error.*', du))
check("the genius, azed and xval steps use the helper", True,
      all(f'ci_unit_rc.sh {n}' in du for n in ("genius_puzzles.py", "azed_puzzles.py", "andlit_azed.py", '"$step"')))
check("a deferred xval step still stops the pair (the second needs the first)", True,
      bool(re.search(r'ci_unit_rc.sh "\$step" "\$rc" \|\| echo "failed=\$failed \$step" >> "\$GITHUB_ENV"\n\s+\[ "\$rc" = 0 \] \|\| break', du)))

if fails:
    print(f"{len(fails)} failure(s)")
    raise SystemExit(1)
print("all ok")
