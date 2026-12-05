"""TELE_PAIR_HEADS (fa.tele_pair_heads, quick_lists): 87 filed Gale Telegraph (47: 1965-76 and 1999-10..2000-11) and Sunday
Telegraph (40: 441, 1787-2049) puzzles hold the Quick's clues on the cryptic's grid, and the pages the write-time refusal
(concise_gale, 57971b0bcf) turned away as "quick-set". The scan's title box is the Quick's ACROSS (grid-first windows round
the Quick's grid; the cryptic's "Crossword No N" row outside them), so the read took the Quick's grid and lists; the cryptic's
own ACROSS/DOWN pair over the Quick's caption is now the heading of the "numbered" window, and quick_held lets a cryptic
reading replace a held list of one direction. Due: a Gale Telegraph or Sunday Telegraph row read before the stamp whose verdict
was refused "quick-set" or whose filed puzzle's list is the Quick's."""
from fix_reasons import Reason

TEXT = "a Gale Telegraph or Sunday Telegraph page filed with (or refused for) the Quick's clue list, the cryptic's own clue columns read since"
REREAD = "2026-12-31T23:59:00+00:00"


def due(row):
    import file_archive_org_puzzles as fa
    rel = row.get("edition") or ""
    if not (rel.startswith("GaleTelegraph") or rel.startswith("GaleSundayTelegraph")) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("cause") == "quick-set" or v.get("id") and filed_quick(v["id"]) for v in row.get("verdicts") or ())


def filed_quick(pid):
    """Whether filed puzzle `pid`'s stored clue list is the Quick's (quick_set_held.held, the write-time refusal's own test)."""
    import json
    import puzzle_paths
    import quick_set_held
    path = puzzle_paths.find(pid)
    return bool(path) and quick_set_held.held(json.loads(open(path, encoding="utf-8").read())) is not None


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
