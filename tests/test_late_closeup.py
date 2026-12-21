"""LATE_KIND + CLOSEUP_UNASKED: the blank reasons a whole-clue gate gives are read from their band (late_kind), a flagged word's or a lost line's way is not
changed, and a row whose close-up found the band but could not ask the VLM is due the reread (closeup_unasked). Pure, on typed reasons and rows (plain script)."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


for why in ("readings differ: Stirk / Stick", "holds a clue number and text: '24 Hours - time f'", "the same clue as 4-down",
            "glued: ends on the whole of 17-across's clue", "holds the page's text: 'Printed for'",
            "its count (5) does not fill its 6 squares", "its words end in a count (4) that does not fill its 5 squares"):
    same(f"late kind: {why}", True, fa.late_kind(why))
    same(f"not a flagged word: {why}", False, fa.garbled_blank(why))  # the flagged-word way is unchanged; these take the band way (exact)
for why in ("'bk': not a word", "no other reading has 'sma'", "starts mid-clue", "no reading laid a clue on it", "the clue's start is lost: other readings have ore / one",
            "", None):
    same(f"not a late kind: {why!r}", False, fa.late_kind(why))
same("a flagged word is still a garbled blank", True, fa.garbled_blank("'bk': not a word"))

note = {"close-up": fa.UNASKED_NOTE + " (the VLM was not wanted)"}
row = {"verdicts": [{"number": 7, "unfiled": 1, "blank": {"3-down": "readings differ: a / b"}, "lostWhy": {"3-down": note}}]}
same("band found, VLM not asked: due", True, fa.closeup_unasked(row))
same("a refused reply is not unasked", False, fa.closeup_unasked({"verdicts": [{**row["verdicts"][0], "lostWhy": {"3-down": {"close-up": "reply refused: word check"}}}]}))
same("a crop too small is not unasked", False, fa.closeup_unasked({"verdicts": [{**row["verdicts"][0], "lostWhy": {"3-down": {"close-up": "band found, not asked: crop too small"}}}]}))
same("a filed verdict is not due", False, fa.closeup_unasked({"verdicts": [{**row["verdicts"][0], "unfiled": 0}]}))
same("a refused page is not due", False, fa.closeup_unasked({"verdicts": [{**row["verdicts"][0], "refused": "x"}]}))
same("no verdicts", False, fa.closeup_unasked({}))
print("FAIL" if fails else "ok", fails)
raise SystemExit(1 if fails else 0)
