"""CLIPPED_ABOVE (fa._read_page, fa.rapid_lines clip=; read-time, no scan or solution key moves).
Fault (Telegraph 1940-58, lists over the grid): the window ends OVERHANG past the grid's right edge, or at column_rule, which a dark
scan edge wider than 24 px defeats, and the DOWN column runs on past it: every Down line loses its end (1956-03-27, No 9443, 200 px
of clean print). ABOVE_REACH widens first reads only, where it finds a rule; the counts stand on the second lines, so nothing flagged the
cut clues (1952-03-31, No 8227: one light blank, thirteen other clues shortened; read again with the fix, all 32 whole).
Rule (any paper, any year): the window's own reading is put to crop_window.clipped_edge, the test the window under a grid has
(CLIPPED_WINDOW): four or more lines open a numbered clue and end at the edge, with print running on. The window is widened to the
gutter past them and read again.
Due: the held Telegraph pages whose widest cached window shows that (measured 2026-12-23 on the cached words), written and not complete."""
from fix_reasons import Reason

TEXT = "Telegraph page whose clue lists over the grid were cut at the window's right edge, read again to the column's far edge"
REREAD = "2026-12-31T23:59:00+00:00"  # ahead on purpose: the lander stamps the push minute (UTC)
NUMBERS = frozenset((
    2054, 4493, 4494, 4949, 5274, 5294, 5326, 5457, 7372, 7421, 7987, 8071, 8122, 8128, 8198, 8205, 8223, 8227, 8228, 8239,
    8310, 8311, 8488, 8532, 8556, 8566, 8595, 8632, 8776, 8793, 8843, 8896, 8924, 8934, 8970, 9019, 9028, 9032, 9062, 9113,
    9118, 9278, 9288, 9307, 9370, 9428, 9434, 9443, 9456, 9547, 9553, 9563, 9573, 9600, 9901, 9951, 9991, 11386, 17015, 18256))


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or "Telegraph" not in str(row.get("edition")) or "Sunday" in str(row.get("edition")) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(isinstance(v, dict) and v.get("number") in NUMBERS and v.get("wrote") and not v.get("complete")
               and not v.get("refused") and not v.get("skip") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, kept=True, corrects=True, due=due)
