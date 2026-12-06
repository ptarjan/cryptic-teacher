"""GUESSED_KEY (read-time only; scan keys unchanged): a published solution key's reading kept answers that were words only
through trove_solution_ocr.wordnet()'s old generator, which put every ending (-s -ed -ing -er -est) on every lemma: the
noun bullbat made BULLBATER (a misread of PULLBAKER, times-3390 16-down) a word, and its wrong crossing letter forced
FREEBIE for THESPIS. wordnet() now inflects by part of speech, and fa.guessed_cleared blanks each such held answer, so
the key is read again without it. Measured on every paper's filed keys: 305 such answers, 218 of them wrong for their
clues (tools/data/guessed_key.json), in 211 puzzles. Due: a row read before the fix with a verdict of a listed id
that read a solution key (solutionFrom). Again for a row read before known() ran only listed words together (BULLBATER as
BULL + BATER; 14 of the 218 wrong answers still passed): solved() marks a reading "joined"."""
from fix_reasons import Reason

TEXT = "answers of a published solution key that were a word only through every ending on every WordNet lemma (BULLBATER, a misread of PULLBAKER) blanked and the key read again"
REREAD = "2026-12-05T00:39:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in fa.guessed_keys() and v.get("solutionFrom") for v in row.get("verdicts", ())):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due)
