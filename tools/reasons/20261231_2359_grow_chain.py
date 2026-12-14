"""GROW_CHAIN (fa.optional_spent(grown=True) in read_page's alt loop; read-time only, outside scan(): scan keys and solution_key unchanged).
Cause (Gale Telegraph 1958-61, the 1-3 blank-light first reads since line 276000 of ocr_readable.log: 27 pages; 15 of them ended on the
"grow" window with the first numbers of the lists blank for "no reading laid a clue on it": 1-across 12, 1-down 6, 2-down 6 of 41 blank
lights): the layout's default window is the foot of the lists (47 words, x 2997-4044, 350 px tall), its grown window (step 1: the print's
height up, the window's width left) still starts under the heading row (1958-12-30: window top 3557, "1 It is favourable" at y 3536, ACROSS
heading 3506, the lists' numbered columns open on 6 and 4), and the follow-up step 2 that window_grown/GROWN queue ("grow", 2) was never
read: the retries' CPU allowance (optional_spent: what the base read cost, 3.5 s here) was spent by the one grown read, whose crop is
three times the base read's area. Only 5 of the 15 pages have a step-2 window cached (the pages whose default window was wide).
Rule (any paper, no year gate): the CPU of a page's grown reads is not charged against the allowance for the next grown step (the chain of
steps 1, 2, 4 that GROWN asks for while the grown print still touches an edge with page beyond), the wall-clock share and every other
window's allowance unchanged; each step is kept only if the best-window score is better, so a page cannot read worse.
Due (cached words, grow_short_due): a row read before the stamp, no older specific reason, written with a "no reading laid a clue on it"
light and whose kept window is "grow" in a verdict, a cached window of a reader holding print running to an edge that no cached window
containing it reaches past as far as window_grown moves it. On the 27 pages: 15 due (the 15 above); none worsens (a retry kept only if
scored better)."""
from fix_reasons import Reason

TEXT = "page written with lights no reading laid from a grown window whose print still runs to an edge, read since with the next grown step not charged for the earlier one"
REREAD = "2026-12-14T21:53:00+00:00"  # placeholder land_batch.sh stamps with the push time


def due(row):
    import file_archive_org_puzzles as fa
    if not row or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if not any(isinstance(v, dict) and v.get("window") == "grow" and not v.get("refused") and not v.get("skip")
               and isinstance(v.get("blank"), dict)
               and any(str(why).startswith("no reading laid a clue on it") for why in v["blank"].values())
               for v in row.get("verdicts") or ()):
        return False
    return fa.grow_short_due(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
