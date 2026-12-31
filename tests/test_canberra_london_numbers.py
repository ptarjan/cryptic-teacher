#!/usr/bin/env python3
# Does tools/canberra_london_numbers.py name the London number of a Canberra
# reprint only when the clues match a Times reading, or when two matched
# Canberra days bracket it with exactly as many days as numbers; refuse a
# span whose counts disagree; leave a re-run out of order alone; skip Quick
# crosswords and anything after January 1982; and date a bracketed number
# only when the London printed days agree too?
#
#     python3 tests/test_canberra_london_numbers.py
#
# Everything is a synthetic cache in a temp dir; nothing reads the corpus.
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

import canberra_london_numbers as c

tmp = Path(tempfile.mkdtemp())
try:
    cache, src = tmp / "trove", tmp / "src"
    src.mkdir()

    def words(n):
        """24 clues of letters-only words, distinct for each puzzle number."""
        sp = lambda x: "".join(chr(97 + int(d)) for d in str(x))
        return [f"q{sp(n)} r{sp(k)} s{sp(n)}{sp(k)} t{sp(k)}" for k in range(24)]

    # London: 13001 Thu 2 Jan 1975, 13004 Mon 6 Jan (Fri and Sat between), 13006 Wed 8 Jan.
    for n, d in [(13001, "1975-01-02"), (13004, "1975-01-06"), (13006, "1975-01-08")]:
        (src / f"times-{n}.json").write_text(json.dumps({"id": f"times-{n}", "number": n, "date": d,
            "entries": [{"clue": {"text": w}} for w in words(n)]}))

    def article(aid, date, title, clues):
        d = cache / aid
        d.mkdir(parents=True)
        dd = datetime.date.fromisoformat(date)
        (d / "meta.json").write_text(json.dumps({"id": aid, "title": f"{dd.day:02d} {dd.strftime('%b')} {dd.year} - {title} - Trove"}))
        (d / "ocr.txt").write_text("CRYPTIC CROSSWORD ACROSS " + " ".join(f"{k} {w} (5)." for k, w in enumerate(clues)) + " DOWN")

    article("1", "1975-02-10", "CRYPTIC CROSSWORD", words(13001))
    article("2", "1975-02-11", "CRYPTIC CROSSWORD", words(99002))   # unmatched
    article("3", "1975-02-12", "CRYPTIC CROSSWORD", words(99003))   # unmatched
    article("4", "1975-02-13", "CRYPTIC CROSSWORD", words(13004))
    article("5", "1975-02-14", "CRYPTIC CROSSWORD", words(13001))   # a re-run, out of order
    article("6", "1975-02-15", "CRYPTIC CROSSWORD", words(99006))   # unmatched, between a re-run and 13006
    article("7", "1975-02-17", "CRYPTIC CROSSWORD", words(13006))
    article("8", "1975-02-11", "QUICK CROSSWORD", words(13004))     # a Quick: never a reprint
    article("9", "1983-05-02", "CRYPTIC CROSSWORD", words(13006))   # after LAST_REPRINT
    article("10", "1975-02-18", "CRYPTIC CROSSWORD", words(13006)[:3])  # too few counts to be a cryptic

    # A run stopped part way keeps the batches it finished, and the next run reads only the rest.
    half, read, kept = tmp / "half", [], (c.BATCH, c._article)
    for k in range(1, 6):
        (half / str(k)).mkdir(parents=True)
        (half / str(k) / "meta.json").write_text(json.dumps({"title": f"{k:02d} Feb 1975 - CRYPTIC CROSSWORD - Trove"}))
        (half / str(k) / "ocr.txt").write_text("no counts")

    def stops(root, aid):
        if aid == "5":
            raise RuntimeError("stopped")
        return kept[1](root, aid)

    c.BATCH, c._article = 2, stops
    try:
        c.articles(half)
    except RuntimeError:
        pass
    else:
        raise AssertionError("the stop did not happen")
    assert sorted(json.loads((half / ".articles.json").read_text())) == ["1", "2", "3", "4"]
    c._article = lambda root, aid: (read.append(aid), kept[1](root, aid))[1]
    c.articles(half)
    assert read == ["5"], read
    assert sorted(json.loads((half / ".articles.json").read_text())) == ["1", "2", "3", "4", "5"]
    c.BATCH, c._article = kept

    reads = c.readings([src])
    arts = c.articles(cache)
    assert sorted(a[0] for a in arts) == ["1", "2", "3", "4", "5", "6", "7"], [a[0] for a in arts]
    found = c.match(arts, reads)
    assert found == {"1": 13001, "4": 13004, "5": 13001, "7": 13006}, found
    nums = c.number(arts, found, reads)
    assert nums["2"] == {"date": "1975-02-11", "number": 13002, "how": "bracketed", "londonDate": "1975-01-03"}, nums["2"]
    assert nums["3"] == {"date": "1975-02-12", "number": 13003, "how": "bracketed", "londonDate": "1975-01-04"}, nums["3"]
    assert "6" not in nums, nums.get("6")
    assert nums["7"]["how"] == "matched" and nums["7"]["londonDate"] == "1975-01-08"

    # A bracket whose London printed days disagree with its numbers has no date.
    (src / "times-13004.json").write_text((src / "times-13004.json").read_text().replace("1975-01-06", "1975-01-07"))
    nums = c.number(arts, found, c.readings([src]))
    assert nums["2"]["number"] == 13002 and nums["2"]["londonDate"] is None, nums["2"]

    # An article that prints no clue list (race results, its counts their prices) gets no number from its neighbours.
    results = [(a, d, t.replace("ACROSS", "RACE").replace("DOWN", "") if a == "3" else t) for a, d, t in arts]
    assert "3" not in c.number(results, found, reads) and "2" in c.number(results, found, reads)

    # A bracket longer than max_span is refused.
    assert "2" not in c.number(arts, found, reads, max_span=2)

    # The CLI: the map, and the ids whose number has no reading. A kept row stands without its reading, but one
    # numbered by its neighbours only while its article prints clues.
    row = {"date": "1975-02-18", "number": 13007, "londonDate": None}
    (cache / "london_numbers.json").write_text(json.dumps({"10": {**row, "how": "bracketed"}, "11": {**row, "number": 13001, "how": "matched"}}))
    assert c.main(["--cache", str(cache), "--source", str(src)]) == 0
    assert set(c.load(cache / "london_numbers.json")) == {"1", "2", "3", "4", "5", "7", "11"}

    # The Guardian puzzles not held that Canberra printed, by their own dates: one on a day with no page is told apart.
    kept = c.GUARDIANS
    c.GUARDIANS = cache / "guardian_numbers.json"
    assert c.reprint_dates("cryptic") == set()
    c.GUARDIANS.write_text(json.dumps({"1982-06-25": {"number": 12963, "guardianDates": ["1971-06-18"]},
                                       "1982-07-21": {"number": 12985, "guardianDates": ["1971-07-14"]},
                                       "1982-07-22": {"number": 12986, "guardianDates": []}}))
    assert c.reprint_dates("cryptic") == {"1971-06-18"}
    assert c.reprint_dates("cryptic", page=False) == {"1971-07-14"} and c.reprint_dates("ftcryptic") == set()
    c.GUARDIANS = kept
    print("ok   canberra_london_numbers: match, bracket, refusals, dates, map, Guardians not held")

    r = subprocess.run([sys.executable, "tools/canberra_london_numbers.py", "--cache", str(cache),
                        "--source", str(src), "--ids", "scanless"], capture_output=True, text=True)
    ids = " ".join(r.stdout.split()) + " "
    if r.returncode != 0 or ids != "2 3 ":
        print(f"FAIL --ids scanless: got [{ids}]")
        sys.exit(1)
    print("ok   --ids scanless lists only the bracketed articles")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
