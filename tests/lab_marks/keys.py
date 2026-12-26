# keys.py SHARD SHARDS OUT: card keys, page views and code keys of the tools/ in this tree, for every 8th of the shard's puzzles.
import json, multiprocessing, os, sys
sys.path.insert(0, "tools")
import code_reach, fetch_puzzle as fp, og_list, page_cache, provenance
def one(f):
    p = fp.read_puzzle_view(f); b = fp.with_blog_facts(p)
    return f.stem, [og_list.card_row(f)[1], fp.view_hash([b, provenance.unverified(b)])]
if __name__ == "__main__":
    i, n = int(sys.argv[1]), int(sys.argv[2])
    with multiprocessing.Pool(os.cpu_count()) as pool:
        rows = dict(pool.imap_unordered(one, fp.puzzle_files()[i::n * 8], chunksize=32))
    code = {"page fingerprint": str(page_cache.fingerprint()), "card code": code_reach.key("make_og_card", ["card_html"]), "index row code": code_reach.key("fetch_puzzle", ["index_row"])}
    json.dump([rows, code], open(sys.argv[3], "w"))
