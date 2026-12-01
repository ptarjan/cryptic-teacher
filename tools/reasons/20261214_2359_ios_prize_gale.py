"""IOS_PRIZE_GALE (read-time routing only; scan keys and solution_key 432a5818529a9b11 unchanged): a Gale Independent on Sunday page prints up to
three puzzles (the Prize cryptic, the barred Beelzebub, the Concise). The Gale pages' puzzles file as `beelzebub` (FILED_AS) and the Prize
Crossword files as `indysunday` from the blog and the publisher's feed, so a page whose heading was the Prize's was refused
"prize-heading" on the assumption that the Prize is held from there. It is held only from 2011 (indysunday-1099): about 39 Gale rows
(Dec 2005 - Sep 2011, Prize numbers 826-1125) were refused with no indysunday file of their number and nothing else holding them.
Rule (general, any Gale paper whose page prints another series' puzzle under its own heading): the page's heading kind decides the
series. A Prize-headed page whose number no held indysunday file has is read, numbered against (and filed among) the indysunday
series and written as indysunday-N, its printed number kept as the Prize's own (the Beelzebub run's held numbers no longer move it:
five of the rows had the printed N filed as N-1); one whose number is held keeps being refused (the blog or feed copy wins).
Prize and Beelzebub share one numbering 7-14 days apart, but puzzle_integrity's DATE order is checked inside a series, so a Prize
cannot collide with a beelzebub file; against indysunday files it is ordered by number and date as any write.
Due: a Gale Independent on Sunday row read before the cutoff whose last verdict is the prize-heading refusal, no indysunday file
held for any title number of the page, no specific fix due."""
from fix_reasons import Reason

TEXT = "Gale Independent on Sunday page refused as the Prize Crossword's, no held indysunday file of its number, filed as the Prize since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependentSunday") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    verdicts = row.get("verdicts") or ()
    if not verdicts or verdicts[-1].get("cause") != "prize-heading":
        return False
    held = {n for n, _ in fa.held_files(fa.GALE_INDY_SUNDAY.series)}
    titles = {p.get("number") for p in ((row.get("scan") or {}).get("puzzles") or ())}
    return not titles & held


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
