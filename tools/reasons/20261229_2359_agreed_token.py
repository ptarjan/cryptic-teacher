"""AGREED_TOKEN (read-time, file_archive_org_puzzles.agreed_tokens in tail(); ocr_clues and clue_text untouched, so solution_key
432a5818529a9b11 and the scan keys stay): r364 GaleTimes "blanks: a word misread as a name" (21 rows) and "a stray letter" (20).
Measured on the 41 ledger rows' last verdicts and the VLM corpus's lines for each blank clue: the flagged token is, in 8 of the 12
rows with 3+ readings or a VLM column reading, what the readers print alike and the setter set: an unlisted name one letter from
a listed word ("Tully," in ch, en5, times and the VLM, 1949-08-08; "Hetty", ch and VLM, 1947-12-16; "Reuter,"; "Marta"), or a lone
letter an abbreviation ("Hardy b, and c." 1949-07-29: ch "c:", en5 "c.", VLM "c."; "as you know, w Caesar's" 1948-11-23: ch, en5,
VLM "w"). printed_alike(names=True) is never called by tail() and, called, refuses any name one letter off a listed word (Tully
-> bully); held_strays needs EVERY reading to print the letter inside the clue, so one reader's other-clue text ("J Cues!", 1948-11-23's
times reading) or the clue's edge (c., d) refuses it. The rest of the cluster has no VLM column reading in its verdict (33 of 41),
so nothing votes there; they stay blank.
Rule (general, every paper's Times-shape tail): a token suspect() refuses only as a stray letter or an unlisted name stands as the
print's own, kept in the clue's asPrinted, when the readings that hold the words either side of it (the voters) all print its
letters between them, AGREED_TOKEN (3) of them or two with the VLM's among them; with four agreeing, one voter may dissent. The
clue then goes through unfit_blanked() as before: any other flagged word, its count or a bleed still refuses it.
Due: a Gale row read before the cutoff, unfiled, not refused, 1-3 blanks each "a stray letter" or a name, its verdict read by 3+
readers or the VLM, no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale page unfiled with a clue blank as a stray letter or an unlisted name that three readers, or two with the VLM's, print alike between the same words, kept as printed, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
MOST = 3
WHYS = ("a word misread as a name", "a letter lost from a name")


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    if v.get("refused") or v.get("skip") or not v.get("unfiled"):
        return False
    readings = v.get("readings") or ()
    if len(readings) < 3 and "vlm" not in readings:
        return False
    blank = v.get("blank") if isinstance(v.get("blank"), dict) else {}
    return 0 < len(blank) <= MOST and all(str(w).endswith(": a stray letter") or str(w).endswith(WHYS) for w in blank.values())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
