"""rows.py TREE OUT N: index_row and the shim bytes of N ids spread over every series of TREE, as it stands."""
import sys, os, json, hashlib, collections
tree, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, tree + "/tools")
import puzzle_paths
try:
    from index_build import index_row
except ImportError:
    from fetch_puzzle import index_row
by = collections.defaultdict(list)
for f in puzzle_paths.puzzle_files():
    by[f.stem.rsplit("-", 1)[0]].append(f)
picked, k = [], 0
series = sorted(by)
for s in series:
    by[s].sort()
    by[s] = sorted(by[s], key=lambda f: hashlib.md5(f.stem.encode()).hexdigest())
while len(picked) < n:
    for s in series:
        if k < len(by[s]) and len(picked) < n:
            picked.append(by[s][k])
    k += 1
with open(out, "w") as fh:
    for f in picked:
        try:
            row = index_row(f)
            line = json.dumps(row, ensure_ascii=False) + "\t" + puzzle_paths.shim_path(f).read_bytes().decode()
        except BaseException as e:
            line = f"RAISED {type(e).__name__}: {e}"
        fh.write(f"=== {f.stem}\t{line}\n")
print(len(picked), "puzzles over", len(series), "series")
