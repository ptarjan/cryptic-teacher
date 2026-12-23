#!/usr/bin/env bash
# The deploy's checkout (.github/workflows/pages.yml, build/Check out) run
# twice against a local origin: once cold, then on what Restore the git store
# brings back, where it must fetch only what the new commit added rather than
# the whole tree again (that refetch was ~58s a run). Then that every cache
# the build restores is saved again with the same paths and key, and that
# the site is uploaded stored, not deflated.
set -euo pipefail
trap 'echo "test_ci_checkout: failed at line $LINENO: $BASH_COMMAND" >&2' ERR
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
# A detached auto-gc can still be writing into $tmp when the script ends, so
# cleanup raced it and failed a passing run (39246802910): gc in the
# foreground, and a cleanup that misses a file is not a test failure.
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=gc.autoDetach GIT_CONFIG_VALUE_0=false
trap 'rm -rf "$tmp" 2>/dev/null || true' EXIT
wf=.github/workflows/pages.yml

python3 - "$wf" "$tmp" <<'EOF'
import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
steps = {s.get("name"): s for s in wf["jobs"]["build"]["steps"]}
open(f"{sys.argv[2]}/checkout.sh", "w").write(steps["Check out"]["run"])
open(f"{sys.argv[2]}/paths", "w").write(steps["Restore the git store"]["with"]["path"])
# The same two steps run in the annotate shards and in tests.yml's jobs (one script, by YAML anchor
# in each file, so what runs there is what the runs below test); restored only, saved by the build.
tests = yaml.safe_load(open(sys.argv[1].replace("pages.yml", "tests.yml")))
# tests.yml's differ in `shell: bash` (its jobs default to the offline shell), in no id, and in two steps for the one: Fetch
# the commit ends by taking out the files the cache restores start from, which run beside Check out.
norm = lambda s: {k: v for k, v in (s or {}).items() if k not in ("id", "shell")}
SAFE = "set -euo pipefail\n"
for where, jobs in ((wf, ("annotate",)), (tests, ("generated", "smoke", "pages", "test"))):
    for job in jobs:
        listed = [s.get("name") for s in where["jobs"][job]["steps"]]
        got = {s.get("name"): s for s in where["jobs"][job]["steps"]}
        if where is tests:
            fetch, rest = got["Fetch the commit"], got["Check out"]
            whole, mark, early = fetch["run"].partition("# What starts the restores, ahead of the rest.\n")
            if not (mark and early.startswith("git checkout -q refs/remotes/origin/master -- ") and early.count("\n") == 1
                    and rest["run"].startswith(SAFE) and listed.index("Fetch the commit") < listed.index("Check out")):
                sys.exit(f"test_ci_checkout: {job} does not fetch the commit, take the restores' files out and then the rest")
            open(f"{sys.argv[2]}/split.sh", "w").write(fetch["run"] + rest["run"])
            open(f"{sys.argv[2]}/early", "w").write("\n".join(early.split(" -- ")[1].split()) + "\n")
            # Some of the shards check out a part (tests/test_ci_coverage.js holds the two conditions to each other).
            if (rest.get("if") is not None) != (job == "test"):
                sys.exit(f"test_ci_checkout: {job}'s Check out is under the condition {rest.get('if')}")
            got["Check out"] = {**fetch, "name": "Check out", "run": whole + rest["run"][len(SAFE):]}
        if where is wf:  # a shard of the check has its own puzzles alone: two lines more, and an env for them
            own = got["Check out"]
            if own["env"].pop("SHARD", None) != "${{ matrix.shard }}/${{ strategy.job-total }}":
                sys.exit("test_ci_checkout: annotate does not check out the shard it checks")
            for line in ("git sparse-checkout set --no-cone '/*' '!/puzzles/'\n",
                         'python3 tools/shard_files.py "$SHARD" | git -c checkout.workers=0 checkout-index -z --stdin --ignore-skip-worktree-bits\n'):
                if own["run"].count(line) != 1:
                    sys.exit(f"test_ci_checkout: annotate's checkout lacks: {line}")
                own["run"] = own["run"].replace(line, "")
        if where is tests:
            # tests.yml streams the store first (tests/test_stream_cache.js) and restores it the build's way when that fails.
            stream = got.get("Stream the git store") or {}
            restore = got["Restore the git store"] = dict(got["Restore the git store"])
            if not (restore.pop("if", None) == "${{ steps.stream.outputs.ok != 'true' }}" and stream.get("id") == "stream"
                    and stream.get("continue-on-error") is True
                    and stream["env"]["CACHE_PATHS"] == steps["Restore the git store"]["with"]["path"].rstrip("\n")
                    and steps["Restore the git store"]["with"]["key"].startswith(stream["env"]["CACHE_PREFIX"] + "$")
                    and listed.index("Stream the git store") + 1 == listed.index("Restore the git store")):
                sys.exit(f"test_ci_checkout: {job} does not stream the git store and fall back on the build's restore of it")
        for name in ("Restore the git store", "Check out"):
            if norm(got.get(name)) != norm(steps[name]):
                sys.exit(f"test_ci_checkout: {job} does not run the build's {name} step")
# Deflate was the upload's bottleneck (65s at 6, 40s at 1) on an artifact
# that is half PNG: stored, it is bound by the network.
if steps["Upload the site"]["with"].get("compression-level") != 0:
    sys.exit("test_ci_checkout: Upload the site should be stored (compression-level: 0)")
# Every restore has its save: same paths (part of the cache version), same key.
for name, s in steps.items():
    if not name or "actions/cache/restore" not in s.get("uses", ""):
        continue
    save = steps.get(name.replace("Restore", "Save", 1))
    if not save or "actions/cache/save" not in save.get("uses", ""):
        sys.exit(f"test_ci_checkout: {name} has no {name.replace('Restore', 'Save', 1)} step")
    for k in ("path", "key"):
        if save["with"][k] != s["with"][k]:
            sys.exit(f"test_ci_checkout: {name} and its save differ in {k}")
    if "!cancelled()" not in str(save.get("if", "")):
        sys.exit(f"test_ci_checkout: {save['name']} would be skipped by an earlier failed step")
EOF

g() { git -c user.name=t -c user.email=t@t -c init.defaultBranch=master "$@"; }
g init -q "$tmp/origin"
for i in $(seq 1 200); do head -c 2000 /dev/urandom | base64 > "$tmp/origin/f$i"; done
while read -r p; do mkdir -p "$tmp/origin/$(dirname "$p")"; echo "$p" > "$tmp/origin/$p"; done < "$tmp/early"
g -C "$tmp/origin" add .
g -C "$tmp/origin" commit -qm one
a=$(git -C "$tmp/origin" rev-parse HEAD)
echo changed >> "$tmp/origin/f1"
g -C "$tmp/origin" commit -qam two
b=$(git -C "$tmp/origin" rev-parse HEAD)

run() {  # run <dir> <sha> [checkout|split]
  (cd "$1" && GITHUB_SERVER_URL="file://$tmp" GITHUB_REPOSITORY=origin GITHUB_SHA="$2" TOKEN= \
     bash -e "$tmp/${3:-checkout}.sh" >/dev/null 2>&1) || { echo "test_ci_checkout: the checkout failed in $1"; exit 1; }
  [ "$(git -C "$1" rev-parse HEAD)" = "$2" ] || { echo "test_ci_checkout: $1 is not at $2"; exit 1; }
  diff -rq --exclude=.git "$tmp/origin" "$1" >/dev/null || { echo "test_ci_checkout: $1 differs from the commit"; exit 1; }
}
objects() { git -C "$1" count-objects -v | awk '/^(count|in-pack):/ {n += $2} END {print n}'; }

mkdir "$tmp/cold"
git -C "$tmp/origin" checkout -q "$a"
run "$tmp/cold" "$a"
git -C "$tmp/origin" checkout -q master

# tests.yml's two steps leave the same tree.
mkdir -p "$tmp/two/.git"
cp -r "$tmp/cold/.git/objects" "$tmp/two/.git/"
run "$tmp/two" "$b" split

# What the cache carries, and nothing else.
mkdir -p "$tmp/warm"
while read -r p; do
  [ -n "$p" ] && [ -e "$tmp/cold/$p" ] || continue  # the cache skips a missing path too
  mkdir -p "$tmp/warm/$(dirname "$p")"
  cp -r "$tmp/cold/$p" "$tmp/warm/$p"
done < "$tmp/paths"
before=$(objects "$tmp/cold")  # the warm store is a copy of it
run "$tmp/warm" "$b"
added=$(( $(objects "$tmp/warm") - before ))
# The new commit, its tree and the one changed blob: 3. A refetch is ~200.
[ "$added" -le 5 ] || { echo "test_ci_checkout: the warm fetch took $added objects, not just the change"; exit 1; }

# A store whose refs/ct/base is missing still checks out (just slower).
mkdir -p "$tmp/noref/.git"
cp -r "$tmp/cold/.git/objects" "$tmp/noref/.git/"
run "$tmp/noref" "$b"

# The fast tier's checkout (.github/workflows/fast-tests.yml): everything but puzzles/, from nothing and then on the store
# its job saves, where it must fetch only what the push added; and a git that knows the puzzles' files are not there.
python3 - "$tmp" <<'EOF'
import sys, yaml
jobs = yaml.safe_load(open(".github/workflows/fast-tests.yml"))["jobs"]
steps = {s.get("name"): s for s in jobs["fast"]["steps"]}
keep, save, tree = steps["Restore the light git store"], steps["Save the light git store"], steps["Check out all but the puzzles"]
if keep["with"]["path"] != save["with"]["path"]:
    sys.exit("test_ci_checkout: the light git store is restored and saved with different paths, so it is never found")
mine = yaml.safe_load(open(".github/workflows/tests.yml"))["jobs"]["tests-passed"]["steps"]
# tests.yml builds its early index on the same checkout, in two steps: the restores start between them.
if [{k: v for k, v in s.items() if k != "continue-on-error"} for s in mine if s.get("name") == keep["name"]] != [keep]:
    sys.exit(f"test_ci_checkout: tests.yml's {keep['name']!r} is not fast-tests.yml's")
named = {s.get("name"): s["run"] for s in mine if "run" in s}
fetch, rest = named["Fetch the commit"], named["Check out all but the puzzles, and start the puzzles' fetcher"]
whole, early = tree["run"].partition("git -c checkout.workers=0 checkout ")[0], fetch.splitlines()[-1]
if fetch != whole + early + "\n" or not early.startswith("git checkout -q refs/remotes/origin/master -- "):
    sys.exit("test_ci_checkout: tests-passed does not fetch as fast-tests.yml's checkout does, then take the restores' files out")
if not set(early.split(" -- ")[1].split()) <= set(open(f"{sys.argv[1]}/early").read().split()):
    sys.exit("test_ci_checkout: tests-passed takes out files the other jobs do not")
out, fetcher, _ = rest.partition('mkdir -p "$RUNNER_TEMP/ask"\n')
if not fetcher:
    sys.exit("test_ci_checkout: tests-passed starts the puzzles' fetcher before its checkout is done")
open(f"{sys.argv[1]}/light-split.sh", "w").write(fetch + out)
open(f"{sys.argv[1]}/light.sh", "w").write(tree["run"])
open(f"{sys.argv[1]}/light-paths", "w").write(keep["with"]["path"])
EOF
git -C "$tmp/origin" config uploadpack.allowFilter true
git -C "$tmp/origin" config uploadpack.allowAnySHA1InWant true
mkdir -p "$tmp/origin/puzzles/x/2000"
for i in 1 2 3; do echo "puzzle $i" > "$tmp/origin/puzzles/x/2000/x-$i.json"; done
g -C "$tmp/origin" add puzzles
g -C "$tmp/origin" commit -qm "puzzles"
c=$(git -C "$tmp/origin" rev-parse HEAD)
echo again >> "$tmp/origin/f1"; echo "puzzle 1, mended" > "$tmp/origin/puzzles/x/2000/x-1.json"
g -C "$tmp/origin" commit -qam "one of each"
d=$(git -C "$tmp/origin" rev-parse HEAD)
light() {  # light <dir> <sha> [light|light-split]
  (cd "$1" && GITHUB_SERVER_URL="file://$tmp" GITHUB_REPOSITORY=origin GITHUB_SHA="$2" TOKEN= GITHUB_OUTPUT="$tmp/light.out" \
     bash -e "$tmp/${3:-light}.sh" > "$tmp/light.log" 2>&1) || { cat "$tmp/light.log"; echo "test_ci_checkout: the light checkout failed in $1"; exit 1; }
  [ "$(git -C "$1" rev-parse HEAD)" = "$2" ] || { echo "test_ci_checkout: $1 is not at $2"; exit 1; }
  [ ! -e "$1/puzzles" ] || { echo "test_ci_checkout: the light checkout holds puzzles"; exit 1; }
  [ -z "$(git -C "$1" status --porcelain)" ] || { echo "test_ci_checkout: the light checkout is dirty"; exit 1; }
  [ "$(git -C "$1" ls-files puzzles | wc -l)" = 3 ] || { echo "test_ci_checkout: the light checkout's git does not know the puzzles"; exit 1; }
}
mkdir "$tmp/light1" "$tmp/light2" "$tmp/light3"
git -C "$tmp/origin" checkout -q "$c"
light "$tmp/light1" "$c"
git -C "$tmp/origin" checkout -q master
while read -r p; do
  [ -n "$p" ] && [ -e "$tmp/light1/$p" ] || continue
  for to in light2 light3; do
    mkdir -p "$tmp/$to/$(dirname "$p")"
    cp -r "$tmp/light1/$p" "$tmp/$to/$p"
  done
done < "$tmp/light-paths"
before=$(objects "$tmp/light1")   # the restored store is a copy of it
light "$tmp/light2" "$d"
light "$tmp/light3" "$d" light-split
for to in light2 light3; do
  diff -rq --exclude=.git --exclude=puzzles "$tmp/origin" "$tmp/$to" > /dev/null || { echo "test_ci_checkout: the light tree differs from the commit in $to"; exit 1; }
done
added=$(( $(objects "$tmp/light2") - before ))
# The commit, its four trees and the two changed blobs: 7. All of it is ~200.
[ "$added" -le 9 ] || { echo "test_ci_checkout: the warm light fetch took $added objects, not just the change"; exit 1; }
grep -q '^hour=[0-9]\{10\}$' "$tmp/light.out" || { echo "test_ci_checkout: the light checkout does not say the hour its store is saved under"; exit 1; }
[ "$(git -C "$tmp/light2" show HEAD:puzzles/x/2000/x-1.json)" = "puzzle 1, mended" ] || { echo "test_ci_checkout: a changed puzzle did not come with the push"; exit 1; }

echo "test_ci_checkout: all passed"
