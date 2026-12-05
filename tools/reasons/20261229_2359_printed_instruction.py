"""PREAMBLE_OVER / STAR_LEAD (clue_preamble; any paper whose clue column opens on lines over its ACROSS heading).
Cause (FT No 13,359, 2010-04-14, Gale HS2307277037): columns() drops every line over a column's first heading, so the instruction a
crossword prints between its title and ACROSS ("Asterisked clues have something in common and are not further defined", x 1008-1368 of
the clue window) was never filed, and ocr_clues.clean / SYMBOL_JUNK cut the "*" after a clue's number ("1 * 5 in 2 and 100 more").
Rule (page's own words): the unbroken stack of lines over the ACROSS heading, flush with its left edge, of the clue lines' size and
line pitch, ended by the title, a setter's name, a prize notice, an address, a clue; kept where two engines agree word for word
(gale_preamble.vote). A star after a clue's number stays where two readers read it. A held preamble is never replaced (keep_held_preamble).
Due: a row read before the cutoff whose cached clue-window words (CROPS/rapid, either reader) show such a stack over ACROSS."""
from fix_reasons import Reason

TEXT = "newspaper crossword printing an instruction over its ACROSS list and stars after clue numbers, read with them since"
REREAD = "2999-01-01T00:00:00+00:00"  # the lander stamps the real minute


def due(row):
    import json
    import file_archive_org_puzzles as fa
    import clue_preamble as cp
    rel = (row or {}).get("edition") or ""
    if not rel.startswith(("GaleFT", "GaleTimes", "Gale", "GaleTelegraph", "GaleIndependent")) or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    name, n = rel.rsplit("/", 1)[-1], (row.get("number") or row.get("n"))
    if not n:
        return False
    readers = {}
    for which in ("en5", "ch"):
        try:
            held = json.loads((fa.CROPS / "rapid" / f"{name}_{n}.{which}.json").read_text())
        except (OSError, ValueError):
            continue
        words = [tuple(w) for w in held.get("words") or ()]
        win = held.get("box")
        head = next((w for w in words if w[4].strip().upper() == "ACROSS"), None)
        if head and win:
            rows = cp.stack_over(words, (head[1], head[3], head[0], head[2], head[4]), (win[0], win[2]))
            if len(" ".join(t for _, t in rows).split()) >= 3:
                readers[which] = rows
    return len(readers) >= 2


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
