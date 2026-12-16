"""JOIN_UNFILED (fa.joined_unfiled in decide(); read-time, any paper; no scan, solution or key reads it).
Fault (12-16, 439 of the 3,388 unfiled 1-2 blank pages that are live or already due; unfiled_rounds/blankonly/d3.py): the stored unfiled copy
of a puzzle is blank on a light the last clue read laid, and the read is blank on lights the copy holds. improves() keeps a file unless the new
reading loses none of its clues, so the read that laid the copy's missing clue was dropped, its words stored nowhere (the ledger keeps no clue
text); 213 pages stood so, the copy and the read together whole.
Rule: a reading short of clues that fills a light the copy leaves blank is joined with the copy: each light takes the clue of the file that
holds it clean, keep_held_clues decides where both do, a doubted clue (duplicated, strayed, a fault, bled, cutClues) is never carried over, and
the two must be one puzzle (id, number, grid, lights, counts alike, more shared clues alike in words than not). A union complete() and unclipped
files as a new puzzle by the normal path; one still short only improves the copy.
Due: a row not read since REREAD, a verdict of a real clue read (not refused, skipped, answers-only, answered, mended, held whole, refused at the
write, clipped or with cutClues) that left an unfiled puzzle whose every unfiled clue is a listed blank, wrote nothing over the copy, and whose
stored unfiled copy is blank only on lights this read does not list as blank (the copy's lights as many as the read's). Cached data only:
one small file a puzzle. Named to sort first in the registry so that a row due under another registered reason is claimed here (rank 1: it
goes ahead; the other reason is asked again once this read is made, as every reason's due() is)."""
import json

from fix_reasons import Reason

TEXT = "Page left unfiled whose stored copy is blank only on lights its last clue read laid, read again to join the clues the copy and the read each hold since"
REREAD = "2026-12-16T22:03:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def copy_of(fa, pid):
    try:
        return json.loads((fa.CROPS / "unfiled" / f"{pid}.json").read_text())
    except (OSError, ValueError, TypeError):
        return None


def blanks_of(puzzle):
    """{light} of `puzzle`'s entries with no clue text, and the number of its lights."""
    es = (puzzle or {}).get("entries") or ()
    return {f"{e.get('number')}-{e.get('direction')}" for e in es if not ((e.get("clue") or {}).get("text") or "").strip()}, len(es)


def real_clue_read(v):
    """Whether verdict `v` is a clue read that left an unfiled puzzle and wrote nothing over its copy."""
    blank = v.get("blank")
    return isinstance(blank, dict) and bool(blank) and bool(v.get("unfiled")) and v.get("unfiled") == len(blank) \
        and v.get("number") is not None and bool(v.get("id")) \
        and not any(v.get(k) for k in ("refused", "skip", "answersOnly", "answered", "mended", "heldWhole", "refusedWrite", "wrote", "clipped",
                                       "cutClues", "heldClues"))


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    series = fa.paper_of(row.get("edition") or "").series
    for v in row.get("verdicts") or ():
        if not real_clue_read(v):
            continue
        copy = copy_of(fa, v["id"])
        if not copy or (copy.get("source") or {}).get("acquiredBy") != fa.TOOL or copy.get("number") != v["number"]:
            continue
        missing, lights = blanks_of(copy)
        if not missing or lights != v.get("lights") or missing & set(v["blank"]) or fa.filed_state(series, v["number"]) is not None:
            continue
        return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
