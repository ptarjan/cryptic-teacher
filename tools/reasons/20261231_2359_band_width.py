"""BAND_WIDTH (fa.garbled_band; read-time, no scan, solution or key reads it).
Fault: a close-up of a blank clue's band (BAND_ASK, or a flagged word's clue) came back cut mid-line: 124 of the 372 refused close-ups
(50 of 78 since BAND_ASK landed 12-15) had no closing count, no line on the light's number, or a stub ("Not the first time, obvi",
"(5)"). Cause measured on the cached words and the page images: the band's width was the first reader's column, and a reader's column
ends where its window did, so the crop's right edge cut the clue's lines. Against the lines every cached reader window holds for the
clue, the old band missed the right end in 47 of 284 windows of the short replies and 6 of 176 of the accepted ones (left end 51 and
16); the band of the print column's widest extent (every reader's column whose x range meets the first's) misses neither. Rows are not
the cause: the top and bottom misses are alike in both groups (the 2 px pad touches ink in every crop, accepted ones too).
Rule: garbled_band widens the band to that column width (BAND_WIDTH); its rows, its text, tiled() and garbled_accept's exactness are
unchanged. The crop is another image, so the VLM is asked again.
Due: a row of EDITIONS (the pages whose close-up came back cut), read before REREAD, whose verdict has 1-3 blank lights each a flagged
word's or "no reading laid a clue on it" (garbled_lines' own gate) not filed since."""
from fix_reasons import Reason

TEXT = "Page left unfiled whose close-up of a blank clue came back cut at the band's right edge, its band widened to the print column"
REREAD = "2026-12-15T23:36:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = frozenset({
    "FinancialTimes1980UKEnglish/1980-05-29_28178",
    "FinancialTimes1991UKEnglish/1991-09-19_31560",
    "GaleFT1967UKEnglish/1967-11-13",
    "GaleFT1968UKEnglish/1968-04-30",
    "GaleFT1968UKEnglish/1968-11-09",
    "GaleFT1970UKEnglish/1970-09-21",
    "GaleFT1973UKEnglish/1973-12-18",
    "GaleFT1996UKEnglish/1996-08-28",
    "GaleFT2001UKEnglish/2001-06-28",
    "GaleFT2003UKEnglish/2003-08-09",
    "GaleFT2003UKEnglish/2003-12-13",
    "GaleFT2005UKEnglish/2005-04-06",
    "GaleFT2009UKEnglish/2009-03-21",
    "GaleFT2009UKEnglish/2009-04-25",
    "GaleIndependent1991UKEnglish/1991-02-15",
    "GaleIndependent2013UKEnglish/2013-01-22",
    "GaleIndependent2015UKEnglish/2015-06-06",
    "GaleIndependentSunday2007UKEnglish/2007-04-22",
    "GaleIndependentSunday2008UKEnglish/2008-09-14",
    "GaleSundayTelegraph1992UKEnglish/1992-10-11",
    "GaleSundayTimes1938UKEnglish/1938-08-14",
    "GaleSundayTimes1938UKEnglish/1938-09-04",
    "GaleSundayTimes1941UKEnglish/1941-06-22",
    "GaleSundayTimes1949UKEnglish/1949-01-02",
    "GaleSundayTimes1949UKEnglish/1949-02-13",
    "GaleSundayTimes1949UKEnglish/1949-05-29",
    "GaleSundayTimes1949UKEnglish/1949-07-17",
    "GaleSundayTimes1956UKEnglish/1956-02-12",
    "GaleSundayTimes1956UKEnglish/1956-03-04",
    "GaleSundayTimes1957UKEnglish/1957-03-31",
    "GaleSundayTimes1957UKEnglish/1957-04-21",
    "GaleSundayTimes1957UKEnglish/1957-09-08",
    "GaleSundayTimes1957UKEnglish/1957-12-08",
    "GaleTelegraph1934UKEnglish/1934-09-17",
    "GaleTelegraph1935UKEnglish/1935-05-17",
    "GaleTelegraph1935UKEnglish/1935-07-02",
    "GaleTelegraph1942UKEnglish/1942-12-22",
    "GaleTelegraph1943UKEnglish/1943-02-12",
    "GaleTelegraph1943UKEnglish/1943-03-18",
    "GaleTelegraph1947UKEnglish/1947-12-17",
    "GaleTelegraph1947UKEnglish/1947-12-24",
    "GaleTelegraph1949UKEnglish/1949-05-02",
    "GaleTelegraph1949UKEnglish/1949-05-10",
    "GaleTelegraph1949UKEnglish/1949-05-23",
    "GaleTelegraph1949UKEnglish/1949-05-24",
    "GaleTelegraph1949UKEnglish/1949-05-25",
    "GaleTelegraph1949UKEnglish/1949-05-27",
    "GaleTelegraph1949UKEnglish/1949-06-07",
    "GaleTelegraph1949UKEnglish/1949-06-09",
    "GaleTelegraph1949UKEnglish/1949-06-10",
    "GaleTelegraph1949UKEnglish/1949-06-15",
    "GaleTelegraph1949UKEnglish/1949-06-20",
    "GaleTelegraph1949UKEnglish/1949-07-20",
    "GaleTelegraph1949UKEnglish/1949-09-08",
    "GaleTelegraph1949UKEnglish/1949-09-12",
    "GaleTelegraph1950UKEnglish/1950-12-05",
    "GaleTelegraph1955UKEnglish/1955-01-27",
    "GaleTelegraph1960UKEnglish/1960-05-24",
    "GaleTelegraph1962UKEnglish/1962-02-16",
    "GaleTelegraph1964UKEnglish/1964-06-03",
    "GaleTelegraph1965UKEnglish/1965-05-20",
    "GaleTelegraph1967UKEnglish/1967-10-19",
    "GaleTelegraph1970UKEnglish/1970-08-31",
    "GaleTelegraph1970UKEnglish/1970-09-07",
    "GaleTelegraph1973UKEnglish/1973-12-29",
    "GaleTelegraph1975UKEnglish/1975-06-21",
    "GaleTelegraph1981UKEnglish/1981-08-15",
    "GaleTimes1930UKEnglish/1930-09-18",
    "GaleTimes1932UKEnglish/1932-07-12",
    "GaleTimes1932UKEnglish/1932-07-15",
    "GaleTimes1933UKEnglish/1933-06-03",
    "GaleTimes1938UKEnglish/1938-09-17",
    "GaleTimes1939UKEnglish/1939-02-01",
    "GaleTimes1939UKEnglish/1939-05-09",
    "GaleTimes1942UKEnglish/1942-11-02",
    "GaleTimes1943UKEnglish/1943-02-12",
    "GaleTimes1948UKEnglish/1948-11-23",
    "GaleTimes1954UKEnglish/1954-04-12",
    "GaleTimes1957UKEnglish/1957-02-25",
    "GaleTimes1958UKEnglish/1958-12-13",
    "GaleTimes1960UKEnglish/1960-07-30",
    "GaleTimes1961UKEnglish/1961-01-24",
    "GaleTimes1961UKEnglish/1961-03-11",
    "GaleTimes1961UKEnglish/1961-03-23",
    "GaleTimes1962UKEnglish/1962-05-24",
    "GaleTimes1962UKEnglish/1962-09-20",
    "GaleTimes1964UKEnglish/1964-07-24",
    "GaleTimes1965UKEnglish/1965-05-29",
    "GaleTimes1965UKEnglish/1965-07-21",
    "GaleTimes1965UKEnglish/1965-10-15",
    "GaleTimes1966UKEnglish/1966-07-14",
    "GaleTimes1966UKEnglish/1966-08-22",
    "GaleTimes1966UKEnglish/1966-12-28",
    "GaleTimes1976UKEnglish/1976-02-12",
    "GaleTimes1978UKEnglish/1978-03-23",
    "GaleTimes2006UKEnglish/2006-08-02",
    "GaleTimes2007UKEnglish/2007-05-12",
    "GaleTimes2009UKEnglish/2009-01-23",
    "GaleTimes2012UKEnglish/2012-11-05",
    "GaleTimes2013UKEnglish/2013-11-15",
    "TheGuardian1998UKEnglish/1998-12-04_768"
})


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or row.get("edition") not in EDITIONS or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.paper_of(row["edition"]).series
    for v in row.get("verdicts") or ():
        blank = v.get("blank")
        if v.get("refused") or v.get("skip") or v.get("number") is None or not isinstance(blank, dict) or not 1 <= len(blank) <= fa.LOST_LINE_MOST \
                or not all(fa.garbled_blank(w) or str(w).startswith(fa.LOST_WHY_REASON) for w in blank.values()) \
                or fa.filed_state(series, v["number"]) is not None:
            continue
        return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
