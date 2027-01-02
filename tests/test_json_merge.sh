#!/bin/bash
# Do the keyed JSON data files merge per key in a real rebase?
#
# Two writers adding neighbouring rows to tools/data/corroboration_ledger.json
# conflicted line by line and stopped the pre-reset burn. This
# rebases such a pair with the driver registered the way tools/nightly_worktree.sh
# registers it, through .gitattributes as committed, and through the
# merge-tree tools/push_puzzle_commit.sh pushes with.
#
#     bash tests/test_json_merge.sh
set -uo pipefail
export PUSH_BATCH_SECS=0  # every push at once, not batched 5 min apart (tools/push_puzzle_commit.sh)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$ROOT/tests/_check.sh"
check() { got_want "$@"; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp" || exit 1
git init -q -b master repo && cd repo || exit 1
git config user.email nobody@example.com
git config user.name test
mkdir -p tools/data
cp "$ROOT/tools/json_merge.py" "$ROOT/tools/puzzle_schema.py" "$ROOT/.gitattributes" tools/ 2>/dev/null
cp "$ROOT/tools/data/puzzle.schema.json" tools/data/
mv tools/.gitattributes .
_ct_cfg() { git config "$1" "$2"; }
eval "$(grep -E "^_ct_cfg (merge|filter)\.(json-keys|puzzle-json)" "$ROOT/tools/nightly_worktree.sh")"
check "driver registered from nightly_worktree.sh" \
  "$(git config merge.json-keys.driver)" "python3 tools/json_merge.py %O %A %B"
check "clean filter registered from nightly_worktree.sh" \
  "$(git config filter.json-keys.clean)" "python3 tools/json_merge.py --clean"
canonical() { python3 -c 'import json,sys; sys.path.insert(0,"tools"); from json_merge import dump_lines; t=sys.stdin.read(); print(dump_lines(json.loads(t)) == t)'; }

ledger() { python3 - "$@" <<'PY'
import json, sys
sys.path.insert(0, "tools")
from json_merge import dump_lines
p = "tools/data/corroboration_ledger.json"
try: held = json.load(open(p))
except FileNotFoundError: held = {}
for kv in sys.argv[1:]:
    k, v = kv.split("=")
    held[k] = {"winner": v, "rule": "grid"}
open(p, "w").write(dump_lines(held))
PY
}
ledger "a 1=X" "c 1=Z"
git add -A && git commit -qm base
git checkout -qb burn
ledger "b 1=Y" "c 1=Z2"
git commit -qam burn
git checkout -q master
ledger "b 2=W"
git commit -qam upstream
# The commit push_puzzle_commit.sh would build: merge-tree, never a worktree.
if tree=$(git merge-tree --write-tree --merge-base master~1 master burn 2>&1); then mt=clean; else mt="conflict: $tree"; fi
check "merge-tree (push_puzzle_commit.sh) merges per key" "$mt" clean
git checkout -q burn
git rebase -q master >/dev/null 2>&1; check "rebase completes" "$(git ls-files -u | wc -l | tr -d ' ')" 0
check "ledger keeps every row, valid JSON" \
  "$(python3 -c 'import json; d=json.load(open("tools/data/corroboration_ledger.json")); print(sorted((k, v["winner"]) for k, v in d.items()))')" \
  "[('a 1', 'X'), ('b 1', 'Y'), ('b 2', 'W'), ('c 1', 'Z2')]"
check "ledger keeps its one-line-per-key layout" \
  "$(python3 -c 'import json,sys; sys.path.insert(0,"tools"); from json_merge import dump_lines; p="tools/data/corroboration_ledger.json"; print(dump_lines(json.load(open(p))) == open(p).read())')" True

# Both sides changing one row differently: the replayed side wins, no conflict.
git checkout -q master; ledger "a 1=UP"; git commit -qam up2
git checkout -q burn; ledger "a 1=MINE"; git commit -qam mine2
git rebase -q master >/dev/null 2>&1
check "same row changed both sides takes the replayed commit's" \
  "$(python3 -c 'import json; print(json.load(open("tools/data/corroboration_ledger.json"))["a 1"]["winner"])')" MINE

# Rows typed in by hand, without dump_lines' spacing, on both sides, by writers
# the clean filter did not cover (cat stands in for no filter). Both sides parse,
# so they merge, and the merge writes the canonical layout; a file neither side
# of which is canonical is no reason to refuse.
handrow() { python3 - "$1" <<'PY'
import sys
p = "tools/data/corroboration_ledger.json"
t = open(p).read()
open(p, "w").write(t[:t.rindex("}")].rstrip() + ',\n"%s":{"rule": "grid","winner":"%s"}\n}\n' % (sys.argv[1], sys.argv[1][0].upper()))
PY
}
nofilter() { git -c filter.json-keys.clean=cat "$@"; }
git checkout -q master; handrow "h 1"; nofilter commit -qam handwritten
check "the hand-written row is committed as written" \
  "$(git show HEAD:tools/data/corroboration_ledger.json | canonical)" False
nofilter checkout -qb burn2; handrow "d 1"; nofilter commit -qam d
nofilter checkout -q master; handrow "e 1"; nofilter commit -qam e
nofilter checkout -q burn2
nofilter rebase -q master >/dev/null 2>&1
check "rebase with both sides hand-written completes" "$(git ls-files -u | wc -l | tr -d ' ')" 0
check "the merge keeps every hand-written row" \
  "$(python3 -c 'import json; d=json.load(open("tools/data/corroboration_ledger.json")); print(d["h 1"]["winner"], d["d 1"]["winner"], d["e 1"]["winner"])')" "H D E"
check "the merge writes one line per key" "$(canonical < tools/data/corroboration_ledger.json)" True
nofilter checkout -q burn

# The clean filter: a hand edit is staged in the canonical layout.
sed -i 's/^}$/,"g 1":{"winner":"G","rule":"grid"}}/' tools/data/corroboration_ledger.json
git add tools/data/corroboration_ledger.json
check "git add stages a hand edit one line per key" \
  "$(git show :tools/data/corroboration_ledger.json | canonical)" True
git commit -qm g

# Not JSON on one side: an ordinary conflict, never a silently broken file.
git checkout -q master; echo '{ broken' > tools/data/corroboration_ledger.json; git commit -qam broken
git checkout -q burn; ledger "z 9=Q"; git commit -qam z
git rebase -q master >/dev/null 2>&1
check "unparseable side is left as a conflict" "$([ -n "$(git ls-files -u)" ] && echo conflict)" conflict
git rebase --abort 2>/dev/null

# Two daily units diagnosing misses of one puzzle (listener-3 6-across and
# 40-down, 10-12) each add a row under the same puzzle key, from the same
# base. The second one's push_puzzle_commit.sh conflicted line by line when
# diagnosed_misses.json was not on the driver; now both rows land.
diag() { python3 - "$@" <<'PY'
import sys
sys.path.insert(0, "tools")
import solve_misses
solve_misses.record(*sys.argv[1:])
PY
}
(
  set -e
  cd "$tmp"
  git init -q --bare -b master origin.git
  git clone -q origin.git a 2>/dev/null && cd a || exit 1
  git config user.email nobody@example.com; git config user.name test
  mkdir -p tools/data
  cp "$ROOT/tools/json_merge.py" "$ROOT/tools/puzzle_schema.py" "$ROOT/tools/push_puzzle_commit.sh" "$ROOT/tools/index_lock.sh" "$ROOT/tools/push_store.sh" "$ROOT/tools/drop_credit.py" "$ROOT/tools/already_landed.py" "$ROOT/tools/reapply_annotation.py" "$ROOT/tools/same_history.sh" "$ROOT/tools/clobber_guard.py" "$ROOT/tools/gitio.py" tools/
  cp "$ROOT/tools/data/puzzle.schema.json" tools/data/
  cp "$ROOT/.gitattributes" .
  # solve_misses.record, standing in for the daily unit's writer, without the
  # puzzle-reading half of solve_misses.py it does not need.
  printf '%s\n' 'import datetime, json' 'from pathlib import Path' 'from json_merge import dump_lines' \
    "$(sed -n '/^ROOT = /p;/^MISSES = /p;/^DIAGNOSED = /p;/^def load(/,/^$/p;/^def record(/,/^$/p' "$ROOT/tools/solve_misses.py")" \
    > tools/solve_misses.py
  diag everyman-4168 15-across fixed "base row"
  git add -A && git commit -qm base && git push -q origin master
  git clone -q "$tmp/origin.git" "$tmp/b"
  for c in "$tmp/a" "$tmp/b"; do
    git -C "$c" config user.email nobody@example.com; git -C "$c" config user.name test
    _ct_cfg() { git -C "$c" config "$1" "$2"; }
    eval "$(grep -E "^_ct_cfg (merge|filter)\.(json-keys|puzzle-json)" "$ROOT/tools/nightly_worktree.sh")"
  done
  diag listener-3 6-across nothing-generalises "first unit"; git commit -qam "daily miss:listener-3:6-across"
  cd "$tmp/b" || exit 1
  diag listener-3 40-down nothing-generalises "second unit"; git commit -qam "daily miss:listener-3:40-down"
  git -C "$tmp/a" push -q origin master
  rc=0; bash tools/push_puzzle_commit.sh HEAD 2>&1 || rc=$?; echo "rc=$rc"
) > "$tmp/push.out" 2>&1
check "second diagnosis pushes through push_puzzle_commit.sh" "$(tail -1 "$tmp/push.out")" "rc=0"
git -C "$tmp/origin.git" cat-file -e master:tools/data/diagnosed_misses.json 2>/dev/null ||
  sed 's/^/       /' "$tmp/push.out"
check "origin keeps both units' rows under listener-3, and the base row" \
  "$(git -C "$tmp/origin.git" show master:tools/data/diagnosed_misses.json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(sorted(d), sorted(d.get("listener-3", {})))')" \
  "['everyman-4168', 'listener-3'] ['40-down', '6-across']"
check "origin's diagnosed_misses.json is one line per key" \
  "$(git -C "$tmp/origin.git" show master:tools/data/diagnosed_misses.json | canonical)" True

# Every keyed table more than one job writes is on the driver: the per-puzzle
# tables (tools/puzzle_rows.py TABLES) and the book reads every acquire_book run
# records. A new table added to puzzle_rows without a .gitattributes line fails here.
for t in $(cd "$ROOT/tools" && python3 -c 'import puzzle_rows; print(*puzzle_rows.TABLES)') book_reads form_parked; do
  # a sharded ledger is a folder of shards (tools/sharded_table.py): check its first shard
  rel=$(cd "$ROOT/tools" && python3 -c 'import sys, sharded_table as S; print(S.rel_paths(sys.argv[1]))' "$t")
  rel=$(cd "$ROOT" && ls $rel | head -1)
  check "$rel is merged per key" \
    "$(git -C "$ROOT" check-attr merge -- "$rel" | awk '{print $NF}')" json-keys
done

# annotation_backlog.json (field -> puzzle -> count) was once unregistered, so two
# writers touching one field conflicted as text (blog-facts cf61487b14b).
check "tools/annotation_backlog.json is merged per key" \
  "$(git -C "$ROOT" check-attr merge -- tools/annotation_backlog.json | awk '{print $NF}')" json-keys
bl=$(mktemp -d)
echo '{"f": {"a": 1, "b": 2}}' > "$bl/o"; echo '{"f": {"a": 1, "b": 2, "c": 3}}' > "$bl/a"
echo '{"f": {"a": 1, "b": 1, "d": 4}}' > "$bl/b"
python3 "$ROOT/tools/json_merge.py" "$bl/o" "$bl/a" "$bl/b" 2>/dev/null
check "both sides editing one backlog field merge per puzzle" \
  "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])))' "$bl/a")" \
  "{'f': {'a': 1, 'b': 1, 'c': 3, 'd': 4}}"

# Both sides moved one puzzle's allowance (a stale sweep lowering what a rule
# change raised): the larger stays, and a field the other side filled is not emptied.
echo '{"_why": "w", "f": {"a": 3, "b": 2}, "g": {"x": 1}}' > "$bl/o"
echo '{"_why": "w", "f": {"a": 5, "b": 2, "c": 1}, "g": {"x": 1, "y": 7}}' > "$bl/a"
echo '{"_why": "w", "f": {"a": 4}, "g": {}}' > "$bl/b"
python3 "$ROOT/tools/json_merge.py" "$bl/o" "$bl/a" "$bl/b" 2>/dev/null
check "backlog: larger allowance wins, entries the other side added survive" \
  "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])))' "$bl/a")" \
  "{'_why': 'w', 'f': {'a': 5, 'c': 1}, 'g': {'y': 7}}"

# What is committed: every json-keys file in its one-line-per-key layout, which
# is what lets the merge and the filter be no-ops on it.
# One python reads them all: started afresh for each of the 1,233 files it took a minute.
held=$(sed -n 's/^\([^#][^ ]*\) .*merge=json-keys.*filter=json-keys.*/\1/p' "$ROOT/.gitattributes" |
  while read -r f; do (cd "$ROOT" && ls $f); done |   # a shard folder's glob names many files
  python3 -c 'import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
from json_merge import dump_lines
for name in sys.stdin.read().split():
    try:
        text = (Path(sys.argv[1]) / name).read_text(encoding="utf-8")
        said = dump_lines(json.loads(text)) == text
    except (OSError, ValueError) as e:
        said = f"unreadable:_{e}".replace(" ", "_")
    print(name, said)' "$ROOT")
while read -r g said; do
  check "$g is one line per key" "$said" True
done <<< "$held"
check "the files of every json-keys line were read" "$(wc -l <<< "$held" | tr -d ' ')" \
  "$(sed -n 's/^\([^#][^ ]*\) .*merge=json-keys.*filter=json-keys.*/\1/p' "$ROOT/.gitattributes" |
    while read -r f; do (cd "$ROOT" && ls $f); done | wc -l | tr -d ' ')"

# A puzzle both nightly jobs annotated (everyman-4172): the update's
# commit also carried new data, the burn's only its annotation. The rebase
# resolves itself, keeps origin's annotation, and keeps the update's data.
git checkout -q master
mkdir -p puzzles/x
puzzle() { python3 - "$@" <<'PY'
import json, sys
p = "puzzles/x/x-1.json"
try: d = json.load(open(p))
except FileNotFoundError: d = {"id": "x-1", "entries": [
    {"number": n, "direction": "across", "solution": s} for n, s in ((1, "AB"), (2, "CD"))]}
for kv in sys.argv[1:]:
    k, v = kv.split("=")
    if k == "date": d["date"] = v
    elif k == "bare":
        for e in d["entries"]: e.pop("annotation", None)
    elif k.startswith("clue"):
        d["entries"][int(k[4:])]["clue"] = {"text": v} if v else {"missing": True}
    else:
        e = d["entries"][int(k)]
        e["annotation"] = {"by": v}
        d["annotatedBy"] = sorted(set(d.get("annotatedBy", []) + [v]))
open(p, "w").write(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
PY
}
puzzle; git add -A; git commit -qm puzzle
git checkout -qb update; puzzle 0=update 1=update date=2026-10-04; git commit -qam update
git checkout -q master; puzzle 0=burn 1=burn; git commit -qam burn
git checkout -q update; git rebase -q master >/dev/null 2>&1
check "rebase over a puzzle both sides annotated completes" "$(git ls-files -u | wc -l | tr -d ' ')" 0
check "origin's annotation is kept whole, the update's data too" \
  "$(python3 -c 'import json; d=json.load(open("puzzles/x/x-1.json")); print([e["annotation"]["by"] for e in d["entries"]], d["date"], d["annotatedBy"])')" \
  "['burn', 'burn'] 2026-10-04 ['burn', 'update']"
# The replayed side adds annotatedBy, the upstream side changed the date: the
# merged file keeps the schema's key order (annotatedBy before entries), as
# book-17010 did not.
git checkout -q master; puzzle date=2026-03-03; git commit -qam d0
git checkout -q update; git reset -q --hard master~1; puzzle 0=late; git commit -qam late
git rebase -q master >/dev/null 2>&1
check "a merged puzzle's keys are in the schema's order" \
  "$(python3 -c 'import json; d=list(json.load(open("puzzles/x/x-1.json"))); print(d.index("annotatedBy") < d.index("entries"))')" True
git rebase --abort 2>/dev/null
git checkout -q master; puzzle date=2026-01-01; git commit -qam d1
git checkout -q update; puzzle date=2026-02-02; git commit -qam d2
git rebase -q master >/dev/null 2>&1
check "a field both sides changed differently is a marked conflict" \
  "$([ -n "$(git ls-files -u)" ] && grep -c '^<<<<<<< ' puzzles/x/x-1.json)" 1
git rebase --abort 2>/dev/null

# One side re-reads a clue blank, the other annotates the old words
# (times-5 4-down): the merged entry has the new clue and no annotation,
# while an annotation written beside its own clue change survives.
git checkout -q master; puzzle bare= clue0=Old clue1=Kept; git commit -qam clues
git checkout -q update; git reset -q --hard master
puzzle clue0=; git commit -qam reread
git checkout -q master; puzzle 0=burn 1=burn; git commit -qam annotate
git checkout -q update; git rebase -q master >/dev/null 2>&1
check "an annotation of words the other side re-read is dropped" \
  "$(python3 -c 'import json; d=json.load(open("puzzles/x/x-1.json")); print([(e.get("clue"), "annotation" in e) for e in d["entries"]])')" \
  "[({'missing': True}, False), ({'text': 'Kept'}, True)]"
git checkout -q master; puzzle date=2026-05-05; git commit -qam d3
git checkout -q update
python3 -c 'import json; p="puzzles/x/x-1.json"; d=json.load(open(p)); d["entries"][1].update(clue={"text": "New"}, annotation={"by": "fixer"}); open(p, "w").write(json.dumps(d, indent=1) + "\n")'
git commit -qam fix; git rebase -q master >/dev/null 2>&1
check "an annotation written with its own clue change is kept" \
  "$(python3 -c 'import json; d=json.load(open("puzzles/x/x-1.json")); e=d["entries"][1]; print(e["clue"], e["annotation"])')" \
  "{'text': 'New'} {'by': 'fixer'}"

# tools/data/shape_reannotate.json: a list of {id, reason} rows the burn prunes
# (removes done ids) while other sessions append thousands. genius-161's rebase
# hit a conflict, then the driver crashed on a row one side removed and the other
# edited (10-17). Three-way rebase: the burn removes r2 and r3, upstream appends
# r5 and r6, re-words r1, and re-words r3 (removed by the burn): the rebase
# completes, additions survive, removals are honoured, and r1 keeps upstream's words.
git checkout -q master
rows() { python3 -c '
import json, sys
rs = [dict(zip(("id", "reason"), (r.partition("=")[0], r.partition("=")[2] or "redo"))) for r in sys.argv[1:]]
open("tools/data/shape_reannotate.json", "w").write("[\n" + ",\n".join(json.dumps(r) for r in rs) + "\n]\n")' "$@"; }
rows "r1" "r2" "r3" "r4"; git add -A; git commit -qm rows-base
git checkout -qb burnrows; rows "r1" "r4"; git commit -qam "burn prunes r2 r3"
git checkout -q master; rows "r1=reworded" "r2" "r3=reworded" "r4" "r5" "r6"; git commit -qam "upstream appends"
git checkout -q burnrows; git rebase -q master >/dev/null 2>&1
check "rebase over appended and pruned shape_reannotate rows completes" "$(git ls-files -u | wc -l | tr -d ' ')" 0
check "pruned ids are gone, appended ids kept, upstream's reason kept" \
  "$(python3 -c 'import json; print([(r["id"], r["reason"]) for r in json.load(open("tools/data/shape_reannotate.json"))])')" \
  "[('r1', 'reworded'), ('r4', 'redo'), ('r5', 'redo'), ('r6', 'redo')]"

# A source table's row is a record [served, printed, why], its fields held by
# position. Two writers filing the same light with different words of `why`
# must leave one row of three fields (the replayed side's), never a union of
# both versions: a four-field row breaks every reader that unpacks it.
git checkout -q master
srow() { python3 -c '
import json, os, sys
sys.path.insert(0, "tools")
from json_merge import dump_lines
p = "tools/data/source_answer_wrong/x-00.json"
os.makedirs(os.path.dirname(p), exist_ok=True)
try:
    d = json.load(open(p))
except FileNotFoundError:
    d = {}
d.update({k: ["SERVED", "PRINTED", w] for k, w in zip(sys.argv[1::2], sys.argv[2::2])})
open(p, "w").write(dump_lines(d))' "$@"; }
srow "base-1/1-across" "base"; git add -A; git commit -qm srow-base
git checkout -qb srow-replayed; srow "x-1/2-down" "replayed why"; git commit -qam "replayed files x-1/2-down"
git checkout -q master; srow "x-1/2-down" "origin why"; git commit -qam "origin files x-1/2-down"
git checkout -q srow-replayed; git rebase -q master >/dev/null 2>&1
check "rebase of one light filed twice in source_answer_wrong completes" "$(git ls-files -u | wc -l | tr -d ' ')" 0
check "the row keeps three fields, the replayed side's" \
  "$(python3 -c 'import json; print(json.load(open("tools/data/source_answer_wrong/x-00.json"))["x-1/2-down"])')" \
  "['SERVED', 'PRINTED', 'replayed why']"
git rebase --abort 2>/dev/null; git checkout -q -f master

# annotationWithheld is one value per clue, like annotation (cryptic-28650 would
# not publish: two reasons for one clue). Merged or replayed, two reasons keep
# origin's, and an entry never ends holding both an annotation and a withheld
# reason (it stands only while the clue has no annotation).
wcheck() { python3 -c '
import sys, json
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def pz(**kw):
    e = {"number": 1, "direction": "down", "solution": "AB", "clue": {"text": "Clue"}}
    e.update(kw)
    return {"id": "x-9", "entries": [e, {"number": 2, "direction": "down", "solution": "CD", "clue": {"text": "Two"}}]}
W = lambda why: {"annotationWithheld": {"why": why, "clue": "Clue"}}
A = lambda by: {"annotation": {"by": by}}
def keys(p): return sorted(k for k in p["entries"][0] if k.startswith("annotation"))
def why(p): return p["entries"][0].get("annotationWithheld", {}).get("why")
o = pz()
print("both withheld differently, merge keeps origin:", why(J.merge_puzzle(o, pz(**W("origin")), pz(**W("replayed")))))
r, _ = J.reapply(o, pz(**W("origin")), pz(**W("replayed")))
print("both withheld differently, reapply keeps origin:", why(r))
print("origin annotates, replay withholds:", keys(J.merge_puzzle(o, pz(**A("o")), pz(**W("r")))))
print("origin withholds, replay annotates:", keys(J.merge_puzzle(o, pz(**W("o")), pz(**A("r")))))
print("changed reason over annotated origin:", keys(J.merge_puzzle(pz(**W("w")), pz(**A("o")), pz(**W("w2")))))
r, _ = J.reapply(pz(**W("w")), pz(**A("o")), pz(**W("w2")))
print("reapply withheld over annotated origin:", keys(r))
r, _ = J.reapply(o, pz(**W("o")), pz(**A("r")))
print("reapply annotation over withheld origin:", keys(r))
' "$ROOT"; }
check "annotationWithheld merges as one value, never beside an annotation" "$(wcheck)" \
"both withheld differently, merge keeps origin: origin
both withheld differently, reapply keeps origin: origin
origin annotates, replay withholds: ['annotation']
origin withholds, replay annotates: ['annotation']
changed reason over annotated origin: ['annotation']
reapply withheld over annotated origin: ['annotation']
reapply annotation over withheld origin: ['annotation']"

# A replay never leaves a puzzle with fewer annotated lights than origin has
# (12-05 timesjumbo-445: the daily run and the burn annotated it at once, and the
# replay of the burn's copy dropped 35-down, whose clue words origin had fixed).
# A light origin annotated since the base keeps origin's annotation; a light
# only the replay annotated, or a redo of one origin left alone, lands.
rcheck() { python3 -c '
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def pz(ann=None, clue2="Two"):
    ann = ann or {}
    es = [{"number": n, "direction": "down", "solution": s, "clue": {"text": t}}
          for n, s, t in ((1, "AB", "One"), (2, "CD", clue2), (3, "EF", "Three"))]
    for e in es:
        if e["number"] in ann:
            e["annotation"] = {"by": ann[e["number"]]}
    return {"id": "x-9", "entries": es}
def by(p): return [(e.get("annotation") or {}).get("by") for e in p["entries"]]
o = pz()
# both annotated everything; origin fixed 2-down'"'"'s clue words, so the replay conflicts there
merged, notes = J.reapply(o, pz({1: "o", 2: "o", 3: "o"}, clue2="Two fixed"), pz({1: "r", 2: "r", 3: "r"}))
print("concurrent copies, origin stands:", by(merged), merged["entries"][1]["clue"]["text"])
print("concurrent copies, annotated lights:", sum(1 for x in by(merged) if x))
# the replay annotated a light origin has not: it lands beside origin'"'"'s
merged, _ = J.reapply(o, pz({1: "o"}), pz({1: "r", 3: "r"}))
print("replay adds a light:", by(merged))
# a redo of a light origin left as it was lands
base = pz({1: "old", 2: "old"})
merged, _ = J.reapply(base, pz({1: "old", 2: "old", 3: "o"}), pz({1: "old", 2: "redo"}))
print("redo lands:", by(merged))
# a replay that wrote nothing origin lacks still refuses when origin has none of it
try:
    J.reapply(o, pz(clue2="Two fixed"), pz())
except J.Conflict:
    print("no annotation written: refused")
' "$ROOT"; }
check "a replay never leaves fewer annotated lights than origin has" "$(rcheck)" \
"concurrent copies, origin stands: ['o', 'o', 'o'] Two fixed
concurrent copies, annotated lights: 3
replay adds a light: ['o', None, 'r']
redo lands: ['old', 'redo', 'o']
no annotation written: refused"

# times-1638 (12-05): the burn cold-solved it (solutions.origin "model") while origin
# published the answers for 3 of 4 lights and corrected a clue. Origin's whole
# solutions record stands, no answer of the model's lands in a light origin leaves
# blank, and an annotation survives only on the answer it was written for.
scheck() { python3 -c '
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def e(n, sol, clue, ann=None):
    d = {"number": n, "direction": "down", "clue": {"text": clue}}
    if sol: d["solution"] = sol
    if ann: d["annotation"] = {"by": ann}
    return d
o = {"id": "x-9", "solutions": {"origin": "unsolved"},
     "entries": [e(1, None, "One"), e(2, None, "Two"), e(3, None, "Three"), e(4, None, "Four")]}
a = {"id": "x-9", "solutions": {"origin": "published"},
     "entries": [e(1, "AB", "One"), e(2, "CD", "Two"), e(3, None, "Three"), e(4, "GH", "Four fixed")]}
b = {"id": "x-9", "solutions": {"origin": "model", "model": "m", "date": "d", "check": "c"},
     "entries": [e(1, "AB", "One", "r"), e(2, "XX", "Two", "r"), e(3, "EF", "Three", "r"), e(4, "GH", "Four", "r")]}
m, notes = J.reapply(o, a, b)
print("solutions:", m["solutions"])
print("solutions:", [x.get("solution") for x in m["entries"]])
print("annotated:", [(x.get("annotation") or {}).get("by") for x in m["entries"]])
print("noted:", sorted(int(n.split("-")[0]) for n in notes if "annotation dropped, origin" in n and "answer differ" in n))
print("both answers:", [n for n in notes if n.startswith("2-down: annotation dropped")])
# the ordinary merge: origin settled 2-down to another answer than the annotated one
o2 = {"id": "x-9", "entries": [e(1, "AB", "One"), e(2, "CD", "Two")]}
a2 = {"id": "x-9", "entries": [e(1, "AB", "One"), e(2, "EF", "Two")]}
b2 = {"id": "x-9", "entries": [e(1, "AB", "One", "r"), e(2, "CD", "Two", "r")]}
m = J.merge_puzzle(o2, a2, b2)
print("merge:", [((x.get("annotation") or {}).get("by"), x["solution"]) for x in m["entries"]])
' "$ROOT"; }
check "a replay keeps origin's solutions record and annotates only the answer it was written for" "$(scheck)" \
"solutions: {'origin': 'published'}
solutions: ['AB', 'CD', None, 'GH']
annotated: ['r', None, None, None]
noted: [2, 3, 4]
both answers: [\"2-down: annotation dropped, origin's clue words or answer differ (session XX, origin CD)\"]
merge: [('r', 'AB'), (None, 'EF')]"

# telegraph-15592 (12-09): origin filled a light by program (wrong, on a misread printed answer) while the burn solved
# the whole grid and corrected the misread. The whole solve stands over the program's fill; without the correction's row,
# or against a key or a hint of origin's, origin's record stands and unlike() names the lights whose rows go.
fcheck() { python3 -c '
import copy, sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J, puzzle_schema
def e(n, sol, ann=None):
    d = {"number": n, "direction": "down", "clue": {"text": f"Clue {n}"}}
    if sol: d["solution"] = sol
    if ann: d["annotation"] = {"by": ann}
    return d
o = {"id": "x-9", "solutions": {"origin": "published"}, "entries": [e(1, "TASK"), e(2, None), e(3, None)]}
a = {"id": "x-9", "solutions": {"origin": "model", "model": puzzle_schema.CLUE_SOLVER, "printed": {"1-down": "TASK"}},
     "entries": [e(1, "TASK"), e(2, "BAD"), e(3, None)]}
b = {"id": "x-9", "solutions": {"origin": "model", "model": "m", "printed": {"1-down": "TACK"}},
     "entries": [e(1, "TACK", "r"), e(2, "GOOD", "r"), e(3, "FINE", "r")]}
row = {"1-down": ["TASK", "TACK", "why"]}
def show(name, a, b, fixes):
    m, _ = J.reapply(o, a, b, fixes)
    print(name, m["solutions"]["model"] if "model" in m["solutions"] else "published",
          [x.get("solution") for x in m["entries"]], [(x.get("annotation") or {}).get("by") for x in m["entries"]],
          sorted(n for n, _ in J.unlike(m, b)))
b2 = copy.deepcopy(b); b2["entries"][2]["solution"] = None; b2["entries"][2].pop("annotation")
key = copy.deepcopy(a); key["solutions"] = {"origin": "published", "previousOrigin": "model"}; key["entries"][0]["solution"] = "TACK"
hinted = copy.deepcopy(a); hinted["entries"][1]["annotation"] = {"by": "o"}
hinted["entries"][0]["solution"] = hinted["solutions"]["printed"]["1-down"] = "TACK"
show("solve over fill:", a, b, row)
for name, x, y, f in (("no row:", a, b, {}), ("solve not whole:", a, b2, row)):
    try:
        show(name, x, y, f)
    except J.Conflict as err:
        print(name, "refused")
show("origin has a key:", key, b, row)
show("origin hinted its fill:", hinted, b, row)
' "$ROOT"; }
check "a whole solve stands over a program's fill, and no row is left for a light it did not land on" "$(fcheck)" \
"solve over fill: m ['TACK', 'GOOD', 'FINE'] ['r', 'r', 'r'] []
no row: refused
solve not whole: refused
origin has a key: published ['TACK', 'BAD', None] ['r', None, None] [2, 3]
origin hinted its fill: clue-wordplay+wordnet ['TACK', 'BAD', None] ['r', 'o', None] [2, 3]"

# times-5897, times-5904 (12-09): origin re-recorded the puzzle's solutions while the burn's commit changed it too, so
# origin's answers stood over the burn's, including the one the burn corrected with a source_answer_wrong row: the row
# landed on a grid still holding the misread. A row naming origin's answer as its served word keeps the corrected answer.
rcheck() { python3 -c '
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def e(n, sol, ann=None):
    d = {"number": n, "direction": "across", "clue": {"text": f"Clue {n}"}}
    if sol: d["solution"] = sol
    if ann: d["annotation"] = {"by": ann}
    return d
o = {"id": "x-9", "solutions": {"origin": "model", "model": "m", "printed": {"1-across": "BEEVER"}}, "entries": [e(1, "BEEVER"), e(2, "TWO")]}
a = {"id": "x-9", "solutions": {"origin": "published", "previousOrigin": "model"}, "entries": [e(1, "BEEVER"), e(2, "TWO")]}
b = {"id": "x-9", "solutions": {"origin": "model", "model": "m", "date": "d", "printed": {"1-across": "BEEVER"}},
     "entries": [e(1, "DEEVER", "r"), e(2, "TWO", "r")]}
for name, f in (("row:", {"1-across": ["BEEVER", "DEEVER", "why"]}), ("no row:", {}),
                ("row for another word:", {"1-across": ["XEEVER", "DEEVER", "why"]})):
    m, _ = J.reapply(o, a, b, f)
    print(name, [x.get("solution") for x in m["entries"]], sorted(n for n, _ in J.unlike(m, b)))
' "$ROOT"; }
check "a replay keeps the answer the burn corrected with a row, and only then" "$(rcheck)" \
"row: ['DEEVER', 'TWO'] []
no row: ['BEEVER', 'TWO'] [1]
row for another word: ['BEEVER', 'TWO'] [1]"

# A puzzle's preamble read twice, by the burn and by a session, keeps origin's whole reading: neither a conflict,
# which held the burn's tree on old code, nor a splice of the two.
gcheck() { python3 -c '
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def p(clues=None):
    d = {"id": "x-10", "entries": [{"number": 1, "direction": "across", "clue": {"text": "C"}}]}
    if clues: d["preambleGrants"] = [{"grants": ["noDefinition"], "clues": clues, "words": "All plants"}]
    return d
o, a, b = p(), p(["across"]), p(["1-across"])
print(J.merge_puzzle(o, a, b)["preambleGrants"][0]["clues"], J.merge_puzzle(a, a, b)["preambleGrants"][0]["clues"])
' "$ROOT"; }
check "two readings of one preamble keep origin's, and a later reading replaces it" "$(gcheck)" "['across'] ['1-across']"

# A reading of the preamble opens `fullSquares: []`; a puzzle filed at the same time brings the squares themselves. The
# filled list stands whichever side lands first, by the merge and by the replay, but not over one origin emptied.
fcheck() { python3 -c '
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def p(answer=None, **more):
    return {"id": "x-12", **more, "entries": [{"number": 1, "direction": "across", "clue": {"text": "Drink"},
            **({"solution": answer} if answer else {})}]}
full = [{"x": 0, "y": 0, "holds": "TEA"}]
o, read, filed = p(), p(fullSquares=[]), p("TEA", fullSquares=full)
print(J.merge_puzzle(o, read, filed)["fullSquares"] == full, J.merge_puzzle(o, filed, read)["fullSquares"] == full,
      J.reapply_puzzle(o, read, filed, [])["fullSquares"] == full, J.reapply_puzzle(o, filed, read, [])["fullSquares"] == full,
      J.merge_puzzle(p(fullSquares=full[:]), read, p(fullSquares=[{"x": 0, "y": 0, "holds": "TE"}]))["fullSquares"])
' "$ROOT"; }
check "a filed list of full squares stands over the empty one a reading opens" "$(fcheck)" "True True True True []"

# A second reading that grants full squares opens the empty list, and the first reading, which grants none, stands: the
# list goes too, by the merge and by the replay. One the standing reading grants is kept.
ucheck() { python3 -c '
import json, sys, tempfile, os
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def p(*grants, **more):
    return {"id": "x-13", **more, **({"preambleGrants": [{"grants": list(grants), "words": "w"}]} if grants else {}), "entries": []}
def merged(o, a, b):
    paths = [os.path.join(tempfile.mkdtemp(), n) for n in "oab"]
    for path, held in zip(paths, (o, a, b)):
        open(path, "w").write(json.dumps(held))
    assert J.main_puzzle(*paths) == 0
    return json.load(open(paths[1])).get("fullSquares")
read = p("fullSquares", fullSquares=[])
print(merged(p(), p("twoSteps"), read), merged(p(), p("fullSquares"), read),
      "fullSquares" in J.unasked_list(J.reapply_puzzle(p(), p("twoSteps"), read, [])))
' "$ROOT"; }
check "an empty list of full squares goes with the reading that opened it" "$(ucheck)" "None [] False"

# A clue of no light (offGrid) merges line by line as an entry does: a note on one line's reading and master's split of
# another line's answer both stand, and one line changed both ways is the only conflict.
ocheck() { python3 -c '
import copy, sys
sys.path.insert(0, sys.argv[1] + "/tools")
import json_merge as J
def line(n):
    return {"number": n, "direction": "offgrid", "clue": {"text": f"Clue {n}"}, "solution": "GIN AND IT",
            "annotation": {"definition": "Drink", "wordplay": {"type": "charade", "parts": [{"text": "x"}]}}}
o = {"id": "x-11", "entries": [], "offGrid": [line(1), line(2)]}
a, b = copy.deepcopy(o), copy.deepcopy(o)
a["offGrid"][0]["solution"] = "GINANDIT"
b["offGrid"][1]["annotation"]["wordplay"]["parts"][0]["note"] = "Italian"
m = J.merge_puzzle(o, a, b)
print(m["offGrid"][0]["solution"], m["offGrid"][1]["annotation"]["wordplay"]["parts"][0].get("note"), len(m["offGrid"]))
b["offGrid"][0]["solution"] = "GIN"
try:
    J.merge_puzzle(o, a, b); print("merged")
except J.Conflict:
    print("conflict")
' "$ROOT"; }
check "two edits to different clues of no light both stand, two to one conflict" "$(ocheck)" "GINANDIT Italian 2
conflict"

[ "$fails" = 0 ] && echo "json_merge: all checks passed" || { echo "json_merge: $fails FAILED"; exit 1; }
