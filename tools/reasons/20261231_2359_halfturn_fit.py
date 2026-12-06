"""HALFTURN_FIT (independent-2201): a scanned blocked grid one cell pair off half-turn symmetry, with a clue list that lay on no
grid as read, is completed by the one half-turn completion the clue numbers and counts lie on (tools/grid_halfturn_fit.py). The
1993-11-08 Independent's picture read the cell under a smudged "13" as a block: its clues were laid loose on lights numbered
otherwise and the page was filed (and listed in asymmetric_as_printed.json on counts that fitted those loose lights).
Due: the 68 editions whose filed puzzle holds one such pair today (tools_local class scan 12-06), read before REREAD. A page
whose list lies on its grid as read, or on no single completion, is read as before."""
from fix_reasons import Reason

TEXT = "a scanned grid one cell pair off half-turn symmetry whose clue numbers and counts lie on one completion, read again"
REREAD = "2026-12-06T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = frozenset({
    "FinancialTimes1991UKEnglish/1991-10-15_31582",
    "GaleFT1979UKEnglish/1979-08-31",
    "GaleFT1979UKEnglish/1979-09-26",
    "GaleFT1981UKEnglish/1981-05-14",
    "GaleFT1983UKEnglish/1983-09-14",
    "GaleIndependent1994UKEnglish/1994-03-01",
    "GaleIndependent1997UKEnglish/1997-12-03",
    "GaleIndependent2000UKEnglish/2000-10-11",
    "GaleIndependent2000UKEnglish/2000-12-18",
    "GaleIndependent2013UKEnglish/2013-01-04",
    "GaleTelegraph1959UKEnglish/1959-05-21",
    "GaleTelegraph1964UKEnglish/1964-09-16",
    "GaleTelegraph1964UKEnglish/1964-12-04",
    "GaleTelegraph1966UKEnglish/1966-01-14",
    "GaleTelegraph1966UKEnglish/1966-03-31",
    "GaleTelegraph1966UKEnglish/1966-04-13",
    "GaleTelegraph1966UKEnglish/1966-10-12",
    "GaleTelegraph1967UKEnglish/1967-11-15",
    "GaleTelegraph1969UKEnglish/1969-01-30",
    "GaleTelegraph1969UKEnglish/1969-03-04",
    "GaleTelegraph1969UKEnglish/1969-06-09",
    "GaleTelegraph1969UKEnglish/1969-10-07",
    "GaleTelegraph1969UKEnglish/1969-11-13",
    "GaleTelegraph1970UKEnglish/1970-03-09",
    "GaleTelegraph1970UKEnglish/1970-05-25",
    "GaleTelegraph1970UKEnglish/1970-09-03",
    "GaleTelegraph1971UKEnglish/1971-12-30",
    "GaleTelegraph1972UKEnglish/1972-12-08",
    "GaleTelegraph1973UKEnglish/1973-11-30",
    "GaleTelegraph1974UKEnglish/1974-01-10",
    "GaleTelegraph1974UKEnglish/1974-03-06",
    "GaleTelegraph1974UKEnglish/1974-03-14",
    "GaleTelegraph1975UKEnglish/1975-04-07",
    "GaleTelegraph1975UKEnglish/1975-10-27",
    "GaleTelegraph1976UKEnglish/1976-05-28",
    "GaleTelegraph1976UKEnglish/1976-06-21",
    "GaleTelegraph1980UKEnglish/1980-02-26",
    "GaleTelegraph1980UKEnglish/1980-03-03",
    "GaleTimes1930UKEnglish/1930-04-24",
    "GaleTimes1930UKEnglish/1930-05-06",
    "GaleTimes1930UKEnglish/1930-11-12",
    "GaleTimes1932UKEnglish/1932-11-08",
    "GaleTimes1933UKEnglish/1933-10-24",
    "GaleTimes1935UKEnglish/1935-08-27",
    "GaleTimes1936UKEnglish/1936-02-17",
    "GaleTimes1938UKEnglish/1938-01-27",
    "GaleTimes1938UKEnglish/1938-03-28",
    "GaleTimes1942UKEnglish/1942-03-25",
    "GaleTimes1943UKEnglish/1943-12-17",
    "GaleTimes1944UKEnglish/1944-07-21",
    "GaleTimes1944UKEnglish/1944-12-21",
    "GaleTimes1945UKEnglish/1945-02-12",
    "GaleTimes1946UKEnglish/1946-08-30",
    "GaleTimes1946UKEnglish/1946-12-14",
    "GaleTimes1947UKEnglish/1947-01-25",
    "GaleTimes1949UKEnglish/1949-08-13",
    "GaleTimes1950UKEnglish/1950-01-17",
    "GaleTimes1950UKEnglish/1950-07-20",
    "GaleTimes1950UKEnglish/1950-11-13",
    "GaleTimes1951UKEnglish/1951-10-23",
    "GaleTimes1954UKEnglish/1954-05-15",
    "GaleTimes2004UKEnglish/2004-11-06",
    "GaleTimes2006UKEnglish/2006-03-17",
    "GaleTimes2006UKEnglish/2006-10-27",
    "per_times_the-times_1930-05-09_45508/per_times_the-times_1930-05-09_45508",
    "per_times_the-times_1930-09-03_45608/per_times_the-times_1930-09-03_45608",
    "per_times_the-times_1930-11-22_45677/per_times_the-times_1930-11-22_45677",
    "per_times_the-times_1930-12-22_45702/per_times_the-times_1930-12-22_45702",
})


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or row.get("edition") not in EDITIONS:
        return False
    return bool(fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
