"""RELAY (fa.relaid_clues, _cut_judged's last step; read-time, cached words only, no scan, solution or key reads it).
Fault (12-18, 173 held Telegraph and 90 other pages, "incomplete: 0 blank, unfiled"): a clue cut at a line's end or in its middle is held, though both
RapidOCR readers (ch, en5) print its whole lines in some cached window; the vote and CUT_MEND (which lays only the words two readers print
from the clue's break) leave it. telegraph-9764's 6 down "A miss the toreador score a bull with" is "A miss the toreador may well score a bull with".
Rule (any paper, any year): each clue held cut is laid again from the cached lines: the line that starts with its number (and, where its number heads
an across and a down, its first letters), then each line under it at the page's own pitch and indent down to the line ending on a count, lines no
window's edge cut, none past the column's right margin (print glued on). A line stands where the two readers print it letter for letter or the known
word of a pair; the count must be the light's; the held words must stand in it in order (a held word one letter off keeps its spelling); a figure
alone, an "rn" read as "m", a winner's name glued on, a count inside the body refuse the clue, which stays cut.
Replay on cached words from the ledger's cutClues (not cuts_of: it is blind on a held copy): the 50 held 1957 Telegraphs, 6 whole against 1; the
268 cut-held rows of every paper, 33 whole against 0. Controls, 68 filed pages: of 950 clues laid, 899 the filed text, 51 not, about 0.7% wrong
by eye; with one to three words cut from the end of each first line, 1,479 laid, 1,377 the filed text, 78 longer (the filed clue had lost words),
24 wrong (1.6%: the dropped words are a slip both readers share: "in" for "it", "of" for "on").
Due: a row whose verdict is a listed puzzle (tools/data/relay_ids.tsv: the pages whose replay lays at least one cut clue) with cutClues, read
before the stamp, no older specific reason due. Cached words only; a row is read once after the stamp."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "page held for a clue cut in a printed line whose whole lines both readers print, read again with the clue laid whole from them"
REREAD = "2026-12-19T04:46:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
_IDS = None


def ids():
    """The listed puzzle ids (tools/data/relay_ids.tsv: id, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "relay_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in ids() and v.get("cutClues") and v.get("wrote") and not v.get("refused") and not v.get("complete")
               for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
