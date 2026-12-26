"""writes.py TREE OUT N: for N puzzles spread over every series of TREE, mutated by id, a dry-run write and then a real
one; OUT holds each one's refusal or the file and shim text written, and what was printed."""
import sys, os, json, hashlib, collections, io, contextlib, copy
tree, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, tree + "/tools"); os.chdir(tree)
import puzzle_paths
try:
    import puzzle_write as W
except ImportError:
    import fetch_puzzle as W
by = collections.defaultdict(list)
for f in puzzle_paths.puzzle_files():
    by[f.stem.rsplit("-", 1)[0]].append(f)
series, picked, k = sorted(by), [], 0
for s in series:
    by[s].sort(key=lambda f: hashlib.md5(f.stem.encode()).hexdigest())
while len(picked) < n:
    for s in series:
        if k < len(by[s]) and len(picked) < n:
            picked.append(by[s][k])
    k += 1

def mutate(p, kind):
    es = p.get("entries") or []
    if not es:
        return p
    e = es[0]; c = e.get("clue") or {}
    if kind == 1 and c.get("text"):
        c["text"] = c["text"] + " \u2019x\u2019 ..."
    elif kind == 2 and c.get("text"):
        c["missing"] = True
    elif kind == 3 and e.get("solution"):
        e["solution"] += "Q"
    elif kind == 4 and len(es) > 1 and c.get("text"):
        o = es[1]; c["text"] = f"{c['text']} {o['number']} {(o.get('clue') or {}).get('text', '')}"
    elif kind == 5 and c.get("text"):
        p.setdefault("source", {})["retrievedFrom"] = "newspaper"; c["text"] += f" ({e['length']})"
    elif kind == 6:
        p["number"] += 900000; p["id"] = p["id"].rsplit("-", 1)[0] + f"-{p['number']}"
    elif kind == 7:
        p["setter"] = None; p["series"] = p["id"].rsplit("-", 1)[0]
    elif kind == 8:
        for x in es:
            if len(x.get("group") or []) > 1:
                x["group"] = list(reversed(x["group"])); break
    elif kind == 9:
        p.pop("preamble", None); p["awaitsPreamble"] = True
    return p

def said(buf):
    return buf.getvalue().replace(tree, "<T>")

with open(out, "w") as fh:
    counts = collections.Counter()
    for f in picked:
        base = json.loads(f.read_text(encoding="utf-8"))
        kind = int(hashlib.sha1(f.stem.encode()).hexdigest(), 16) % 10
        rec = [f"=== {f.stem} kind={kind}"]
        for dry in (True, False):
            p = mutate(copy.deepcopy(base), kind)
            path = f.with_name(f"{p['id']}.json")
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    dest = W.write_puzzle_file(path, p, dry_run=dry)
                what = f"ok {dest.relative_to(tree)}"
                counts[dry, "ok"] += 1
                if not dry:
                    what += "\n" + dest.read_text(encoding="utf-8") + puzzle_paths.shim_path(dest).read_text(encoding="utf-8")
            except BaseException as err:
                what = f"RAISED {type(err).__name__}: {str(err).replace(tree, '<T>')}"
                counts[dry, type(err).__name__] += 1
            rec.append(f"--- dry={dry} {what}\n{said(buf)}")
        fh.write("\n".join(rec) + "\n")
print(len(picked), "puzzles,", len(series), "series;", dict(counts))
