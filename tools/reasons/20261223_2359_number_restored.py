"""NUMBER_RESTORED (fa.number_restored, read-time in the ungluing re-read; scan keys and solution_key unchanged; r358 clusters Gale
Independent "blanks(1): no other reading has '..'" 12, Gale Sunday Telegraph "blanks(2-3): no other reading has '..'" 11).
Cause, from the cached reader lines of the pages (no OCR): the word the refusal names IS printed by the second reader, but the clue's
stretch in that reader's list is cut or missing, so the vote finds no word there. Sunday Telegraph 1984-10-28 4-down "Mean to affirm
how old you are (7)": ch and en5 read the line whole ("Mean to affrm how old you") but lost its clue number "4" (their line box starts
where the number is), the word reader read the "4" as a box of its own and mangled the words; no reader had both, so the clue stood
under no number in the readers that spelt it. Independent 2004-01-19 6-down and 2003-02-15 16-down have the word in every reader's
raw lines (line breaks / a gutter figure cut the stretch); only the numberless-line shape is mended here.
Rule (general, any paper, no gate): in the re-read after a poor first read (ungluing, kept only if crop_window.score reads better), a
column line that opens a clue with no number (the line before it ends with a count, it starts with a letter or a quote, no figure
stands in front of it) is given the clue number another reader prints at the same row (rows overlapping by half the line's height,
left edges within one line's height, the number opening that line); every reader that has a number there must have the same one. The
words stay the line's own reader's; the number is a second reader's, so the 2-reader rule is kept and nothing is taken from one reader.
Due: a Gale row read before the cutoff, last verdict not refused, one to three blank lights, one "no other reading has", with no older
specific reason making it due."""
from fix_reasons import Reason

TEXT = "Gale page with a clue blank for a word only one reader has, whose clue-opening line another reader's number is put to and read since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    blank = v.get("blank")
    if v.get("refused") or v.get("skip") or not isinstance(blank, dict) or not 1 <= len(blank) <= 3:
        return False
    return any(str(why).startswith("no other reading has") for why in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
