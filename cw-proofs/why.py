import sys, os, json, pickle
tree, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree + "/tools"); os.chdir(tree + "/tools")
import code_reach as c, row_cache
T, S = c.TRANSPORT, c.SIZING
F = "file_archive_org_puzzles"; P = (*T, "code_pins")
Q = {"read_edition": (F, {"read_edition"}, T+S), "brief": (F, {"brief"}, T+S), "suspect": (F, {"suspect_held_file"}, T),
     "scan_anywhere": (F, {"scan_anywhere"}, T+S), "solution": (F, {"read_solution"}, T+S),
     "fa.read_unit": (F, ["read_unit"], T), "fa.scan_unit": (F, ["scan_unit"], T), "gale.run": ("file_gale_listener", ["run"], P),
     "rejoin_unit": ("file_gale_listener", ["rejoin_unit"], T), "trove.read_unit": ("file_trove_puzzles", ["read_unit"], T)}
for m in ("gale_jumbo_read", "gale_listener", "gale_mephisto_read", "gale_tls_read"):
    Q[m + ".read_unit"] = (m, ["read_unit"], T)
Q["gale_tls_read.read_back_unit"] = ("gale_tls_read", ["read_back_unit"], T)
for n, (m, f) in {"clue_cutoff": ("clue_cutoff", "puzzle_row"), "og": ("og_list", "annotated_row"), "integrity": ("puzzle_integrity", "_file_row"),
                  "verdict": ("shape_queue", "verdict"), "digest": ("view_digest", "digest_row")}.items():
    Q["row " + n] = (m, {f}, row_cache.opaque_for(m, {f}))
pickle.dump({k: c.reach(m, set(r), opaque=o) for k, (m, r, o) in Q.items()}, open(out, "wb"))
