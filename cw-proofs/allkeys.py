"""allkeys.py TREE OUT: every saved key tools/ computes, as TREE computes it."""
import sys, os, json, hashlib, io, contextlib
tree, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree + "/tools"); os.chdir(tree + "/tools")
import code_reach as c, row_cache
T, S = c.TRANSPORT, c.SIZING
keys = {}
def put(name, fn):
    try:
        v = fn()
        if isinstance(v, dict):
            keys.update({f"{name}[{k}]": x for k, x in v.items()})
        else:
            keys[name] = v
    except Exception as e:
        keys[name] = f"ERR {type(e).__name__}: {str(e)[:120]}"
import file_archive_org_puzzles as fa
put("scan_key per paper (CORPUS)", lambda: fa.scan_keys(T + S))
put("sized_scan_key per paper", lambda: fa.scan_keys(T))
put("solution_key", fa.solution_key)
def code(m, roots, opaque=T):
    put(f"code_reach.key {m} {sorted(roots)} opaque={len(opaque)}", lambda: c.key(m, set(roots), opaque=opaque))
F = "file_archive_org_puzzles"
code(F, {"read_solution", "page"}, T + S)
code("trove_solution_ocr", {"crop_strips"})
code(F, {"suspect_held_file"})
for r in ("read_edition", "brief", "scan_anywhere"):
    code(F, {r}, T + S)
import fetch_archive_org_editions as fe
put("fetch_archive_org_editions.stale_version", fe.stale_version)
P = (*T, "code_pins")
for m, roots in (("file_gale_listener", ("run",)), ("listener_grid", ("find_grids", "fit", "printed_numbers")),
                 ("gale_tls_read", ("read_grid_letters",)), ("file_gale_listener", ("report_glyph",))):
    code(m, roots, P)
code("trove_solution_ocr", {"read_word", "word_image", "VARIANTS"})
code("trove_solution_ocr", {"framings", "sure_framing", "block_agreement", "glyph", "classified", "cell_model",
                            "lights", "_crop_framed", "cell_probs"})
put("ocr_remote reconstruct cache (reconstruct_grid.py bytes)", lambda: hashlib.sha1(open("reconstruct_grid.py", "rb").read()).hexdigest()[:16])
code("blog_facts", {"_regraft"}); code("letter_facts", {"stated"})
for r in ({"_puzzle_rows", "Packed"}, {"_chunk_counts"}, {"_puzzle_facts"}, {"_summed"}, {"_laid"}):
    code("letter_facts", r)
code("indicator_keys", {"clue_pairs"})
for m, roots in (("file_trove_puzzles", ["read_unit"]), ("file_gale_listener", ["rejoin_unit"]),
                 ("gale_mephisto_read", ["read_unit"]), ("gale_jumbo_read", ["read_unit"]),
                 ("gale_tls_read", ["read_back_unit"]), ("gale_tls_read", ["read_unit"]), ("gale_listener", ["read_unit"]),
                 (F, ["scan_unit"]), (F, ["read_unit"])):
    code(m, roots)
import plan_saved
put("plan_saved.reach_identity", plan_saved.reach_identity)
import difficulty
salt = difficulty._files_hash(difficulty.LEXICON, difficulty.WORDNET)
MAPS = [("blog_comment_difficulty", "score_row"), ("blog_comment_difficulty", "per_clue_row"), ("blog_facts", "puzzle_row"),
        ("build_clue_joints", "joint_row"), ("build_fill_floors", "answer_row"), ("clue_cutoff", "puzzle_row"),
        ("cross_validate", "model_solved"), ("difficulty", "difficulty_row"), ("difficulty", "check_row"),
        ("fetch_puzzle", "index_row"), ("known_grids", "grid_row"), ("letter_facts", "puzzle_clues"),
        ("og_list", "annotated_row"), ("og_list", "card_row"), ("page_rows", "solved_stub_row"), ("plan_rows", "plan_row"),
        ("puzzle_integrity", "_file_row"), ("puzzle_integrity", "_summary"), ("puzzle_schema", "_check_file"),
        ("view_digest", "digest_row")]
ROOTS = {("difficulty", "difficulty_row"): {"_load_clue_inputs"}, ("difficulty", "check_row"): {"_load_clue_inputs"},
         ("fetch_puzzle", "index_row"): {"index_row_deps"}, ("page_rows", "solved_stub_row"): {"solved_stub"}}
for m, f in MAPS:
    put(f"row_cache {m}.{f}", lambda: row_cache.code_for(m, f, ROOTS.get((m, f), ()),
                                                         salt if m == "difficulty" else "").split(":")[1])
put("row_cache shape_queue.verdict (verdict_code)", lambda: row_cache.verdict_code().split(":")[1])
import progress_record
put("progress_record.code_digest", lambda: progress_record.code_digest()[:16])
import puzzle_integrity
put("puzzle_integrity._fingerprint", lambda: puzzle_integrity._fingerprint()[:16])
import page_cache
put("page_cache.fingerprint", lambda: (lambda v: v if isinstance(v, str) else hashlib.sha1(repr(v).encode()).hexdigest()[:16])(page_cache.fingerprint()))
json.dump(keys, open(out, "w"), indent=1, sort_keys=True)
