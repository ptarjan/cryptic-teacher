# dump.py SHARD SHARDS [ids...]: a line a puzzle {id, kind, old, new} to stdout; sizes and card facts to stderr.
import json, multiprocessing, os, sys
sys.path.insert(0, "tools")
import fetch_puzzle as fp, provenance
MARKS, NOTE = fp.with_blog_marks, provenance.solve_note
def one(f):
    try:
        p = fp.read_puzzle_file(f)
        fp.with_blog_marks, provenance.solve_note = fp.with_blog_facts, lambda _p: ""
        old = fp.browser_puzzle(p); a = len(fp.shim_text(f, p).encode())
        fp.with_blog_marks, provenance.solve_note = MARKS, NOTE
        new = fp.browser_puzzle(p); b = len(fp.shim_text(f, p).encode())
        # The new file is the old one and the new fields, nothing else.
        bare = json.loads(json.dumps(new)); bare.pop("solveNote", None)
        for e, o in zip(bare["entries"], old["entries"]):
            if e.get("blog"):
                e["blog"].pop("markAt", None)
                for x, y in zip(e["blog"].get("blocks") or [], o["blog"].get("blocks") or []):
                    if "note" not in y: x.pop("note", None)
        same = json.dumps(bare, sort_keys=True) == json.dumps(old, sort_keys=True)
        noted = any("note" in b for e in old["entries"] for b in (e.get("blog") or {}).get("blocks") or [])
        row = fp.read_puzzle_view(f)
        return json.dumps({"id": p["id"], "kind": provenance.index_kind(row), "old": old, "new": new}, ensure_ascii=False), a, b, a != b, same, noted
    except Exception as err:
        return None, 0, 0, False, f"{f}: {err!r}", False
if __name__ == "__main__":
    if not sys.argv[3:] and os.environ.get("GITHUB_ACTIONS") != "true": sys.exit("name the puzzles")
    i, n = int(sys.argv[1]), int(sys.argv[2])
    files = [f for f in map(fp.puzzle_paths.find, sys.argv[3:])] if sys.argv[3:] else fp.puzzle_files()[i::n]
    tot = [0, 0, 0, 0]; noted = 0
    with multiprocessing.Pool(os.cpu_count()) as pool:
        for line, a, b, moved, same, had in pool.imap(one, files, chunksize=32):
            if line is None: print("LIST\tDUMP FAILED\t" + same, file=sys.stderr); continue
            print(line)
            tot = [tot[0] + 1, tot[1] + a, tot[2] + b, tot[3] + moved]; noted += had
            if not same: print("LIST\tNEW FILE DIFFERS BEYOND THE NEW FIELDS\t" + json.loads(line)["id"], file=sys.stderr)
    for k, v in zip(("files", "bytes before", "bytes after", "files that change"), tot): print(f"COUNT\tshim {k}\t{v}", file=sys.stderr)
    print(f"COUNT\tshim files whose facts already hold a block note\t{noted}", file=sys.stderr)
