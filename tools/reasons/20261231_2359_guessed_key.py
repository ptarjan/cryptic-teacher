"""GUESSED_KEY (read-time only; scan keys unchanged): a published solution key's reading kept answers that were words only
through trove_solution_ocr.wordnet()'s old generator, which put every ending (-s -ed -ing -er -est) on every lemma: the
noun bullbat made BULLBATER (a misread of PULLBAKER, times-3390 16-down) a word, and its wrong crossing letter forced
FREEBIE for THESPIS. wordnet() now inflects by part of speech, and fa.guessed_cleared blanks, once, each held answer of
a file this tool filed from a published key that is blanket_only (known() then, neither known() nor listed() now; not
read by hand, not a blog's, not vouched), so the key is read again and the lights it reads stay, the rest blank.
Measured on every paper's filed keys (305 answers of 298 puzzles; 26 of 32 looked at against their clues were wrong, the
6 right ones real phrases and names WordNet lacks, which stay blank unless the reading takes them another way).
Rule general, every paper, no year or edition gate. Due: a row read before the cutoff with a verdict that read a
solution key (solutionFrom) whose held file has such an answer (fa.guessed_lights)."""
from fix_reasons import Reason

TEXT = "answers of a published solution key that were a word only through every ending on every WordNet lemma (BULLBATER, a misread of PULLBAKER) blanked and the key read again"
REREAD = "2026-12-04T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC); hand-set ~25 min past it


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        pid = v.get("id")
        if not pid or not v.get("solutionFrom") or "-" not in pid:
            continue
        series, number = pid.rsplit("-", 1)
        if not number.isdigit():
            continue
        held = fa.held_file(series, int(number))
        if held and fa.guessed_lights(held):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
