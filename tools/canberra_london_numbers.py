#!/usr/bin/env python3
"""The London Times number of each cached Canberra Times reprint.

    python3 tools/canberra_london_numbers.py                  # write the map, print per-year counts
    python3 tools/canberra_london_numbers.py --ids scanless   # article ids whose London edition has no scan
    python3 tools/canberra_london_numbers.py --ids all        # every numbered article id

The Canberra Times reprinted the London Times cryptic from the 1970s until
January 1982, one to three months late, with stretches of older puzzles
re-run out of order. The article text never carries the London number, so
it is found two ways:

  matched    the article's clue word triples hit one Times
             file (puzzles/times, the filed corrected readings)
             far better than any other, the reading printed first
  bracketed  the article sits between two matched Canberra days whose London
             numbers differ by exactly the number of Canberra cryptic days
             between them, so each day in between is the next number,
             unless a day in between shares too few clue words with the
             reading of its number (contradicted): the run broke there

Run-edge extrapolation was measured and refused: going on from a run of
consecutive numbers past its last matched day is right 36% of the time
within 10 days and ~0% past 30, because Canberra skips and re-runs.

A bracketed number has a London date only when the printed London days
between the two anchors' dates (archive_coverage.PRINTED) count the same
as the numbers between them; otherwise "londonDate" is null.

Writes {article id: {"date", "number", "how", "londonDate"}} to
downloads.TROVE/london_numbers.json. tools/file_trove_puzzles.py stamps
source.reprintOf from it, and tools/archive_coverage.py counts a no-scan
London edition the map covers as recoverable from Trove.
"""
import argparse
import concurrent.futures
import datetime
import json
import os
import re
import sys
from pathlib import Path
import downloads

ROOT = Path(__file__).resolve().parent.parent

CACHE = downloads.TROVE
OUT = CACHE / "london_numbers.json"
#: {Canberra date: {"number", "guardianDates"}} of the Guardian puzzles we do not hold that the Canberra Times
#: printed: tools/credit_canberra_reprints.py numbers them by their dates and writes this every night.
GUARDIANS = CACHE / "guardian_numbers.json"
#: Canberra dates in GUARDIANS whose crossword page Trove does not have: all of that day's articles were read.
NO_PAGE = frozenset({"1982-07-21"})
TIMES = ROOT / "puzzles" / "times"

#: The last Canberra date that reprinted London: from February 1982 none of
#: ~1,100 Canberra cryptics shares clues with any Times or Guardian scan.
LAST_REPRINT = "1982-01-31"
#: The London numbers a reading may name: the 1970s editions sit near 13,000,
#: 1967 near 11,500, and the Canberra Times re-ran puzzles back to ~1960 (9,000).
FIRST_NUMBER, LAST_NUMBER = 9000, 16500
#: A Canberra cryptic prints at least this many enumerations in its OCR.
MIN_COUNTS = 18
#: An article is remembered (ARTICLE_CACHE) from this many up: one whose brackets the OCR broke still
#: holds its clues' words, which tools/credit_canberra_reprints.py proves one by one.
KEPT_COUNTS = 4
#: Share of the reading's clue word triples the article must hold, and how
#: far the best reading must lead the runner-up.
MATCH_SHARE = 0.25
MATCH_LEAD = 2.0
#: The most Canberra days two anchors may bracket.
MAX_SPAN = 80

MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
COUNT = re.compile(r"\(\d[\d,\-]*\)")


def triples(text):
    w = re.findall(r"[a-z]+", text.lower())
    return {" ".join(w[k:k + 3]) for k in range(len(w) - 2)}


def article_date(title):
    """'01 Jan 1972 - CRYPTIC CROSSWORD - Trove' -> ('1972-01-01', 'CRYPTIC CROSSWORD')."""
    m = re.match(r"(\d\d) (\w{3}) (\d{4}) - (.*?) - Trove", title or "")
    if not m or m.group(2) not in MONTHS:
        return None, None
    return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{m.group(1)}", m.group(4)


#: Reads in flight at once: the files are thousands of small ones on a network
#: mount, so one at a time is latency-bound (25 min); threads overlap the waits.
THREADS = 32


def _pool_map(fn, items):
    """fn over items in order, the reads overlapped."""
    with concurrent.futures.ThreadPoolExecutor(THREADS) as ex:
        return list(ex.map(fn, items))


#: Parsed articles kept between runs (id -> [date, ocr text], or null when the article is no
#: cryptic of ours), so a run reads only the ids it has not seen.
ARTICLE_CACHE = Path.home() / ".cache" / "canberra_articles.json"


def _article(root, aid):
    """[date, ocr text] of cached article `aid` when it is a cryptic of ours (any date), null when
    not, None when it cannot be read (not cached: asked again next run)."""
    try:
        m = json.loads(downloads.read_bytes(root / aid / "meta.json"))
        text = downloads.read_bytes(root / aid / "ocr.txt").decode("utf-8", "replace")
    except (OSError, ValueError):
        return None
    date, title = article_date(m.get("title"))
    if not date or "QUICK" in title.upper() or len(COUNT.findall(text)) < KEPT_COUNTS:
        return False
    return [date, text]


#: The search index, on the media drive, is read only when at least this many articles are
#: new: it saves opening the Quicks and the later years. A night's few are opened instead.
INDEX_FROM = 500
#: Articles read between two writes of the list of those read.
BATCH = 500


def _ruled_out(cache, last):
    """({article id} the search index titles a Quick, {article id} it dates after `last`): no need to open them."""
    quick, later = set(), set()
    for path in Path(cache, "index").glob("*.jsonl"):
        try:
            for line in downloads.read_text(path).splitlines():
                h = json.loads(line)
                day = datetime.datetime.strptime(h["date"], "%A %d %B %Y").date().isoformat()
                if "quick" in (h.get("title") or "").lower():
                    quick.add(str(h["id"]))
                elif day > last:
                    later.add(str(h["id"]))
        except (OSError, ValueError, KeyError):
            continue
    return quick, later


def _ids(root):
    """The article ids cached under `root`: off the trove-titles manifest (on the local disk,
    fetch_trove appends each article it writes) where it is complete, so the media drive is
    not listed; else listed."""
    import media_manifest
    if media_manifest.on_media(root) and media_manifest.complete(media_manifest.TROVE_TITLES):
        return sorted(a for a in media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title") if a.isdigit())
    return sorted(e.name for e in os.scandir(root) if e.name.isdigit())


def articles(cache=CACHE, last=LAST_REPRINT, memo=None, counts=MIN_COUNTS):
    """[(id, date, ocr text)] of every cached cryptic article up to `last` printing `counts` enumerations."""
    root = Path(cache)
    memo = memo or (ARTICLE_CACHE if root == CACHE else root / ".articles.json")
    try:
        seen = json.loads(Path(memo).read_text())
    except (OSError, ValueError):
        seen = {}
    ids = _ids(root)
    new = [a for a in ids if a not in seen]
    quick, later = _ruled_out(root, last) if len(new) >= INDEX_FROM else (set(), set())
    seen |= {a: None for a in new if a in quick}
    todo = [a for a in new if a not in quick and a not in later]
    print(f"articles: {len(ids)} cached, {len(ids) - len(new)} remembered, {len(new) - len(todo)} ruled out by the index, "
          f"reading {len(todo)}", file=sys.stderr, flush=True)
    def save():
        Path(memo).parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(memo).with_suffix(".tmp")
        tmp.write_text(json.dumps(seen))
        tmp.replace(memo)

    # Saved a batch at a time: a run stopped part way carries on from its last batch.
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        downloads.prefetch(root / aid / name for aid in batch for name in ("meta.json", "ocr.txt"))
        for aid, got in zip(batch, _pool_map(lambda a: _article(root, a), batch)):
            if got is not None:
                seen[aid] = got or None
        save()
    if new and not todo:
        save()
    out = [(a, v[0], v[1]) for a, v in sorted(seen.items())
           if v and v[0] <= last and len(COUNT.findall(v[1])) >= counts]
    print(f"articles: {len(out)} cryptics to {last}", file=sys.stderr, flush=True)
    return out


def _reading(path):
    try:
        p = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    n = p.get("number")
    if not isinstance(n, int) or not FIRST_NUMBER <= n <= LAST_NUMBER:
        return None
    sh = set()
    for e in p.get("entries", ()):
        sh |= triples((e.get("clue") or {}).get("text") or "")
    return (n, p.get("date"), sh) if len(sh) >= 20 else None


def _in_range(path):
    """False when the file name (times-N.json) puts it outside the numbers a reading may name."""
    m = re.fullmatch(r"times-(\d+)\.json", path.name)
    return not m or FIRST_NUMBER <= int(m.group(1)) <= LAST_NUMBER


def readings(dirs=(TIMES,)):
    """{number: (date, clue word triples)} of the Times readings and files; a number's first reading
    (dirs in order, files sorted) wins."""
    import row_cache  # here: coverage.py and the filers import this module only to read the map
    out = {}
    for d in dirs:
        paths = [p for p in sorted(Path(d).glob("**/times-*.json")) if _in_range(p)]
        print(f"readings: reading {len(paths)} files of {d}", file=sys.stderr, flush=True)
        # Kept between runs: only a new or changed file is read.
        for r in row_cache.cached_map("canberra_london_numbers", _reading, paths):
            if r and r[0] not in out:
                out[r[0]] = (r[1], r[2])
    print(f"readings: {len(out)} numbers", file=sys.stderr, flush=True)
    return out


def match(arts, reads):
    """{article id: number} of the articles one reading claims."""
    index = {}
    for n, (_, sh) in reads.items():
        for t in sh:
            index.setdefault(t, []).append(n)
    found = {}
    for aid, date, text in arts:
        hits = {}
        for t in triples(text):
            for n in index.get(t, ()):
                hits[n] = hits.get(n, 0) + 1
        ranked = sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))
        if not ranked:
            continue
        n, k = ranked[0]
        rdate, sh = reads[n]
        if k / len(sh) < MATCH_SHARE or (len(ranked) > 1 and k < MATCH_LEAD * ranked[1][1]):
            continue
        if rdate and rdate > date:
            continue
        found[aid] = n
    return found


def printed_between(d1, d2):
    """The London printed dates strictly between ISO dates d1 and d2."""
    import archive_coverage
    spec = archive_coverage.PRINTED["times"]
    gaps = [(datetime.date.fromisoformat(x), datetime.date.fromisoformat(y)) for x, y in spec["gaps"]]
    a, b = datetime.date.fromisoformat(d1), datetime.date.fromisoformat(d2)
    out = []
    d = a + datetime.timedelta(days=1)
    while d < b:
        if d.weekday() in spec["weekdays"] and (d.month, d.day) != (12, 25) and not any(x <= d <= y for x, y in gaps):
            out.append(d.isoformat())
        d += datetime.timedelta(days=1)
    return out


def contradicted(text, reading):
    """Whether article `text` cannot be the Times puzzle of `reading` (its
    (date, clue word triples), or None where unread): it shares under
    MATCH_SHARE of the reading's triples. A bracket whose days are true share
    most (60% up); one a re-run broke shares none."""
    return reading is not None and len(triples(text) & reading[1]) < MATCH_SHARE * len(reading[1])


def clue_list(text):
    """Whether article `text` prints a crossword's clues: a page of race results, or of the solution alone, has no
    ACROSS and DOWN. The Trove filer's own "not a cryptic" is no such sign: most it says that of are."""
    return all(re.search(head, text, re.I) for head in ("across", "down"))


def number(arts, found, reads, max_span=MAX_SPAN):
    """{article id: {date, number, how, londonDate}} for matched and bracketed articles."""
    # One article a Canberra day: the matched one, else the one with most counts.
    day = {}
    for aid, date, text in arts:
        key = (aid in found, len(COUNT.findall(text)))
        if date not in day or key > day[date][0]:
            day[date] = (key, aid)
    days = sorted(day)
    out = {}
    anchors = []
    for i, d in enumerate(days):
        aid = day[d][1]
        if aid in found:
            n = found[aid]
            out[aid] = {"date": d, "number": n, "how": "matched", "londonDate": reads[n][0]}
            anchors.append((i, n))
    text = {aid: t for aid, _, t in arts}
    for (i1, n1), (i2, n2) in zip(anchors, anchors[1:]):
        if not (1 < i2 - i1 <= max_span and n2 - n1 == i2 - i1):
            continue
        if any(contradicted(text[day[days[i1 + k]][1]], reads.get(n1 + k)) for k in range(1, i2 - i1)):
            continue
        l1, l2 = reads[n1][0], reads[n2][0]
        between = printed_between(l1, l2) if l1 and l2 else []
        dated = len(between) == n2 - n1 - 1
        for k in range(1, i2 - i1):
            aid = day[days[i1 + k]][1]
            if not clue_list(text[aid]):
                continue
            out[aid] = {"date": days[i1 + k], "number": n1 + k, "how": "bracketed",
                        "londonDate": between[k - 1] if dated else None}
    return out


def load(path=OUT):
    """The map tools/file_trove_puzzles.py and archive_coverage.py read; {} if never built."""
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def held_dates(series, texts, table=None):
    """The print dates of the `series` puzzles we hold as the Canberra Times reprint of them: each date the map gives
    a Guardian number a file of `texts` is the reprint of (source.reprintOf), or a Times article that one of `texts` (the filed canberra puzzle files) was read from, matched and bracketed rows alike,
    as tools/file_trove_puzzles.py takes either for source.reprintOf. `texts` is read only for the series the map dates."""
    if series == "cryptic":  # only a copy filed as that number's reprint: the map alone is a guess
        held = {int(n) for text in texts for n in re.findall(r'"reprintOf": *"cryptic-(\d+)"', text or "")}
        return {day for r in (load(GUARDIANS) if table is None else table).values() if r.get("number") in held for day in r["guardianDates"]}
    if series != "times":
        return set()
    held = {a for text in texts for a in re.findall(r"nla\.gov\.au/newspaper/article/(\d+)", text or "")}
    return {r["londonDate"] for a, r in (load() if table is None else table).items() if a in held and r.get("londonDate")}


def reprint_dates(series, page=True):
    """The print dates of the `series` puzzles we do not hold that a Canberra Times page on Trove reprints; with
    `page` False, of those it reprinted on a day whose page Trove lacks."""
    if series == "times":
        return {r["londonDate"] for r in load().values() if r.get("londonDate")} if page else set()
    if series == "cryptic":
        return {day for d, r in load(GUARDIANS).items() if (d not in NO_PAGE) == page for day in r["guardianDates"]}
    return set()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=CACHE)
    ap.add_argument("--source", type=Path, action="append", help="reading dirs (default puzzles/times: the filed, corrected readings)")
    ap.add_argument("--out", type=Path, default=None, help="default <cache>/london_numbers.json")
    ap.add_argument("--ids", choices=["scanless", "all"], help="print article ids, one a line, and write nothing")
    args = ap.parse_args(argv)
    reads = readings(args.source or (TIMES,))
    arts = articles(args.cache)
    found = match(arts, reads)
    nums = number(arts, found, reads)
    # A row stands until a reading contradicts it: an article the readings no longer reach (its Times
    # puzzle was read from archive.org before and is not filed yet) keeps the number it had. One numbered by
    # its neighbours alone keeps it only while its article prints clues.
    clued = {aid for aid, _, text in arts if clue_list(text)}
    kept = {a: r for a, r in load(args.out or args.cache / "london_numbers.json").items()
            if a not in nums and (r["how"] == "matched" or a in clued)}
    nums.update(kept)
    if args.ids:
        for aid, r in sorted(nums.items(), key=lambda kv: kv[1]["date"]):
            if args.ids == "all" or r["number"] not in reads:
                print(aid)
        return 0
    out = args.out or args.cache / "london_numbers.json"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(nums, indent=1, sort_keys=True))
    tmp.replace(out)
    per = {}
    for r in nums.values():
        y = (r["londonDate"] or "????")[:4]
        c = per.setdefault(y, [0, 0, 0])
        c[0 if r["how"] == "matched" else 1] += 1
        c[2] += r["number"] not in reads
    print(f"{len(arts)} Canberra cryptics to {LAST_REPRINT}, {len(reads)} Times readings, "
          f"{sum(1 for r in nums.values() if r['how'] == 'matched')} matched, "
          f"{sum(1 for r in nums.values() if r['how'] == 'bracketed')} bracketed -> {out}")
    print("London year  matched  bracketed  no-scan-reading")
    for y in sorted(per):
        print(f"{y:>11}  {per[y][0]:>7}  {per[y][1]:>9}  {per[y][2]:>15}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
