#!/usr/bin/env python3
# Is a date-keyed puzzle number (the Canberra Times) named by its day?
# (Metro was one until 2026-10-11; it now counts days, series.py numberIsDayCount.)
# Their papers print no number, so the stored number is the print date, and
# formatting it as a number would read "Cryptic 20,260,922".
# Renders every numberIsDate series' page and refuses a separated number in the
# title, heading, description or archive row.
#
#     python3 tests/test_date_numbers.py
#
# Synthetic puzzles, so nothing here reads the corpus or writes to the tree.
import contextlib
import io
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path


def section1():
    import html
    import re
    import series as S
    import build_seo_pages as B

    dated = {k: S.meta(k)["numberIsDate"] for k in S.SERIES if "numberIsDate" in S.meta(k)}
    print("SOME", "canberra" in dated and "metro" not in dated)

    ok = True
    for key, prefix in dated.items():
        num = int("20260922"[len(prefix):])
        day = S.number_date(key, num)
        puz = {"id": f"{key}-{num}", "series": key, "number": num, "setter": None,
               "date": day.isoformat(), "name": "x", "entries": [],
               "dimensions": {"cols": 15, "rows": 15}}
        page = B.puzzle_page(puz, {"annotated": True}, None, None)
        parts = re.findall(r"<title>(.*?)</title>|<h1>(.*?)</h1>|"
                           r'name="description" content="([^"]*)"', page)
        texts = [t for tup in parts for t in tup if t] + [B.named(puz)]
        words = f"{day:%A} {day.day} {day:%B %Y}"
        for t in texts:
            if re.search(r"\d,\d{3}", t) or str(num) in t or words not in t:
                ok = False
                print(f"BAD {key}: {t!r}")
        title = re.search(r"<title>(.*?)</title>", page).group(1)
        if not title.startswith(f"{S.paper_kind(key)}, {words}"):
            ok = False
            print(f"BAD title {key}: {title!r}")
        if S.display_number(key, num) != f"{day.day} {day:%b %Y}":
            ok = False
            print(f"BAD display {key}: {S.display_number(key, num)!r}")
    print("PAGES", ok)

    # The archive row: the date in the date column like every other row, the
    # publisher in the title slot ("Canberra Times"); the kind alone ("Cryptic")
    # named no paper, and publisher plus kind made the column too wide.
    rows = True
    for key in dated:
        num = int("20260922"[len(dated[key]):])
        day = S.number_date(key, num)
        row = B.hub_row({"id": f"{key}-{num}", "series": key, "number": num, "setter": None,
                         "date": day.isoformat()})
        want_num = f'<span class="p-num">{B.esc(S.publisher(key))}</span>'
        meta = re.search(r'<span class="p-meta">(.*?)</span>', row).group(1)
        if want_num not in row or not meta or str(day.year) not in meta:
            rows = False
            print(f"BAD row {key}: {row!r}")
    print("ROWS", rows)

    # Every series, not just today's date-keyed ones: a row whose title slot is a
    # name rather than a number names the publisher, and two puzzles of one series
    # never print the same title and date. Catches any series that falls back to
    # its bare kind ("Cryptic"), whatever field it is missing.
    def slots(row):
        return tuple(html.unescape(re.search(rf'<span class="{c}">(.*?)</span>', row).group(1))
                     for c in ("p-num", "p-meta"))
    names = True
    for key in sorted(S.SERIES):
        if S.is_book(key):
            continue
        prefix = S.meta(key).get("numberIsDate")
        pair = []
        for i, iso in enumerate(("2026-09-22", "2026-09-23")):
            num = (int(iso.replace("-", "")[len(prefix):]) if prefix is not None
                   else 1000 + i)
            pair.append(slots(B.hub_row({"id": f"{key}-{num}", "series": key,
                                         "number": num, "setter": None, "date": iso})))
        for title, _ in pair:
            if not re.search(r"\d", title) and S.publisher(key) not in title:
                names = False
                print(f"BAD name {key}: {title!r} does not name {S.publisher(key)!r}")
        if pair[0] == pair[1]:
            names = False
            print(f"BAD name {key}: two puzzles both read {pair[0]!r}")
    print("NAMES", names)

    # Mirror: a non-date number still names itself.
    # A day's second puzzle names the same day and sorts after the first (series.SECOND_OF_DAY).
    second = 900527 + S.SECOND_OF_DAY
    print("SECOND", S.puzzle_id("canberra", second) == "canberra-900577"
          and S.number_date("canberra", second) == S.number_date("canberra", 900527)
          and S.display_number("canberra", second) == "27 May 1990"
          and S.number_date("canberra", 900581) == S.number_date("canberra", 900531)
          and sorted([900531, second, 900526, 900527], key=lambda n: S.place("canberra", n))
          == [900526, 900527, second, 900531])
    import datetime
    import integrity_dates as D
    day = datetime.date(1990, 5, 27)
    held = [("canberra", n, d, f"canberra-{n}") for n, d in
            ((900526, day - datetime.timedelta(1)), (900527, day), (second, day), (900531, day + datetime.timedelta(4)))]
    good, wrong = [], []
    D.check_dates(held, good)
    D.check_dates(held[:2] + [("canberra", second, day + datetime.timedelta(9), "canberra-900577")] + held[3:], wrong)
    below, above = (900527, day, "canberra-900527"), (900531, day + datetime.timedelta(4), "canberra-900531")
    print("ORDERED", not good and [f[1] for f in wrong] == ["canberra-900531"]
          and not D.order_flags(day, "canberra-900577", below, above)
          and not D.order_flags(day, "canberra-900527", None, (second, day, "canberra-900577"))
          and bool(D.order_flags(day, "canberra-900528", below, above)))
    # A number the paper printed over two puzzles (series.py printedTwice): the second shows the printed number,
    # sorts by its day between its neighbours, and is outside the sequence; its id stays its own.
    twice = ("independent", 102527)
    print("TWICE", S.puzzle_id(*twice) == "independent-102527"
          and S.display_number(*twice) == S.display_number("independent", 2527) == "No 2,527"
          and S.display_name({"id": "independent-102527"}) == "Independent cryptic crossword No 2,527"
          and B.named({"series": "independent", "number": 102527}) == "Independent Cryptic No 2,527"
          and S.is_special(*twice) and not S.is_special("independent", 2527)
          and sorted([2528, 102527, 2527, 2526], key=lambda n: S.place("independent", n)) == [2526, 102527, 2527, 2528])
    print("TWICE DAY", [S.printed_twice_on("independent", n, d) for n, d in
                        ((2527, "1994-11-23"), (102527, "1994-11-23"), (2527, "1994-11-24"), (102527, "1994-11-24"),
                         (2526, "1994-11-23"))] == [102527, 102527, None, None, None]
          and all(n == 100000 + r["printed"] and r["after"] < r["printed"] and datetime.date.fromisoformat(r["date"])
                  for s in S.SERIES for n, r in S.meta(s).get("printedTwice", {}).items()))
    nov = [("independent", n, datetime.date(1994, 11, d), f"independent-{n}")
           for n, d in ((2526, 22), (102527, 23), (2527, 24), (2528, 25))]
    good = []
    D.check_dates(nov, good)
    print("TWICE DATES", not good)
    print("PLAIN", S.number_date("cryptic", 30111) is None
          and B.named({"series": "cryptic", "number": 30111}) == "Guardian Cryptic No 30,111")


def section2():
    import html, json, re, subprocess
    import series as S
    import build_seo_pages as B
    books = {str(i): {k: r[k] for k in ("shelf", "volume", "was") if k in r}
             for i, r in S.BOOKS.items()}
    dated = sorted(k for k in S.SERIES if "numberIsDate" in S.meta(k))
    cases = [{"series": "cryptic", "number": 30127, "date": "2026-10-02"},
             {"series": "quiptic", "number": 999, "date": "2026-10-02"},
             {"series": "independent", "number": 102527, "date": "1994-11-23"},
             {"series": "book", "number": 3018, "year": 1995},
             # A standalone book: no volume, so no number in its label.
             {"series": "book", "number": 49003, "year": 1969}]
    for k in dated:
        num = int("20260922"[len(S.meta(k)["numberIsDate"]):])
        cases.append({"series": k, "number": num, "date": S.number_date(k, num).isoformat()})
    js = r"""
    const src = require("./tools/app_src").read(".");
    const cut = (a, b) => { const s = src.indexOf(a), e = src.indexOf(b, s); return src.slice(s, src.indexOf("\n  }\n", e) + 4); };
    const body = cut("  const BOOKS = INDEX.books", "function displayNumber")
      + cut("  const WEEKDAYS", "function puzzleDate");
    // pickerRow's title slot, lifted out of it whole.
    const title = src.match(/const title = (isDateNumbered\(p\)[^;]*);/)[1];
    const f = new Function("INDEX", body + "; return { displayNumber, title: (p) => " + title + " };")(JSON.parse(process.argv[1]));
    console.log(JSON.stringify(JSON.parse(process.argv[2]).map((p) => [f.displayNumber(p), f.title(p)])));
    """
    # The index's dateNumbered as index_build.reindex() writes it.
    got = json.loads(subprocess.run(["node", "-e", js, json.dumps({"books": books, "dateNumbered": S.date_numbered(),
                                                          "printedTwice": {"independent-102527": 2527}}),
                                     json.dumps(cases)], capture_output=True, text=True, check=True).stdout)
    ok = picker = True
    for c, (g, t) in zip(cases, got):
        want = S.display_number(c["series"], c["number"])
        if g != want:
            ok = False
            print(f"BAD mirror {c['series']}-{c['number']}: app {g!r}, archive {want!r}")
        # The picker row's title slot is the archive row's, character for character.
        row = B.hub_row(dict(c, id=f"{c['series']}-{c['number']}", setter=None))
        slot = html.unescape(re.search(r'<span class="p-num">(.*?)</span>', row).group(1))
        if t != slot:
            picker = False
            print(f"BAD picker title {c['series']}-{c['number']}: app {t!r}, archive {slot!r}")
    # A row with no volume loads, shows no number, and has no legacy ids.
    sa = S.display_number("book", 49003)
    print("STANDALONE", "volume" not in S.BOOKS[49] and sa == "Guardian Coronet book No 3"
          and S.legacy_ids("book", 49003) == [] and S.volume_of("book", 49003) is None
          and S.kind("book", 49003) == "Coronet Book Cryptic")
    print("MIRROR", ok and len(got) == len(cases))
    print("PICKER", picker and len(got) == len(cases))


def section3():
    import json, re, subprocess
    import series as S
    import build_seo_pages as B
    dated = sorted(k for k in S.SERIES if "numberIsDate" in S.meta(k))
    cases = []
    for k in dated:
        num = int("20261011"[len(S.meta(k)["numberIsDate"]):])
        day = S.number_date(k, num)
        iso = day.isoformat()
        long, wd = f"{day.day} {day:%B %Y}", f"{day:%A} {day.day} {day:%B %Y}"
        for name in (f"{S.publisher(k)} cryptic crossword, {long}",
                     f"{S.publisher(k)} cryptic crossword, {wd} (English cryptic)"):
            cases.append({"series": k, "number": num, "date": iso, "name": name})
    cases.append({"series": "cryptic", "number": 30127, "date": "2026-10-02", "name": "Cryptic No 30,127"})
    js = r"""
    const src = require("./tools/app_src").read(".");
    const cut = (a, b) => { const s = src.indexOf(a), e = src.indexOf(b, s); return src.slice(s, src.indexOf("\n  }\n", e) + 4); };
    const body = cut("  const WEEKDAYS", "function puzzleDate") + cut("  function puzzleDate", "function puzzleDate")
      + cut("  function headingParts", "function headingParts");
    const f = new Function(body + "; return headingParts;")();
    // The same string the app writes into #puzzle-title.
    console.log(JSON.stringify(JSON.parse(process.argv[1]).map((p) => {
      const h = f(p.name, p); return h.name + " · " + h.date; })));
    """
    got = json.loads(subprocess.run(["node", "-e", js, json.dumps(cases)],
                                    capture_output=True, text=True, check=True).stdout)
    DATE = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b")
    ok = True
    for c, h in zip(cases, got):
        if len(DATE.findall(h)) != 1:
            ok = False
            print(f"BAD heading {c['series']}: {h!r} does not hold its date exactly once")
    for key in dated:
        num = int("20261011"[len(S.meta(key)["numberIsDate"]):])
        puz = {"id": f"{key}-{num}", "series": key, "number": num, "setter": None,
               "date": S.number_date(key, num).isoformat(), "name": "x", "entries": [],
               "dimensions": {"cols": 15, "rows": 15}}
        page = B.puzzle_page(puz, {"annotated": True}, None, None)
        for t in re.findall(r"<title>(.*?)</title>|<h1>(.*?)</h1>", page):
            t = "".join(t)
            if len(DATE.findall(t)) != 1:
                ok = False
                print(f"BAD page heading {key}: {t!r}")
    print("HEADING", ok and len(got) == len(cases))


# Section 2: the picker row prints exactly what the archive row prints, for a
# feed, a book and each date-keyed series. app.js's displayNumber() is run
# against tools/series.py display_number() on the same puzzles.
# Section 3: the date shows once in the heading. The puzzle file's name holds
# the day for a date-keyed paper, so the app's headingParts() (lifted out of
# app.js and run in node) must not append it again, and neither may a static
# answer page's <title> or <h1>.
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    section1()
    section2()
    section3()
out = buf.getvalue()
print(out, end="" if out.endswith("\n") else "\n")
lines = out.splitlines()
for k in ("SOME", "PAGES", "ROWS", "NAMES", "SECOND", "ORDERED", "TWICE", "TWICE DAY", "TWICE DATES", "PLAIN", "STANDALONE", "MIRROR", "PICKER", "HEADING"):
    if f"{k} True" not in lines:
        print(f"FAIL: {k}")
        sys.exit(1)
print("PASS")
