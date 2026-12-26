import json, sys
(a, ca), (b, cb) = (json.load(open(f)) for f in sys.argv[1:])
print(f"COUNT\tcards: puzzles read\t{len(b)}"); print(f"COUNT\tcards: keys compared\t{sum(bool(v[0]) for v in b.values())}")
print(f"COUNT\tcards: keys that moved\t{sum(a.get(k, [0])[0] != v[0] for k, v in b.items())}")
print(f"COUNT\tpageView hashes that moved\t{sum(a.get(k, [0, 0])[1] != v[1] for k, v in b.items())}")
for k in cb: print(f"LIST\tCODE {k}\t{'same' if ca[k] == cb[k] else 'MOVED'}")
