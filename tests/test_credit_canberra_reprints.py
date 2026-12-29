#!/usr/bin/env python3
# Does credit_canberra_reprints name the held puzzle an article prints, only when the puzzle's own
# clues are in it one by one; refuse a puzzle sharing a few clues, two equal rivals and an original
# dated after the article; prefer a paper's file to a book's copy; credit a date once and a re-run
# on each of its dates; and change nothing but source.reprintedIn? Does the queue then drop that
# date's reads (edition_queue.uncredited)? Does it number an unheld Guardian only between two proven
# days that leave no doubt, date it, and fold a filed copy into the original it prints on the same grid?
#
#     python3 tests/test_credit_canberra_reprints.py
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import credit_canberra_reprints as C
import edition_queue
import row_cache
from _check import got_want_expected as check, fails


def clues(tag, n=24):
    """`n` made-up clues of `tag`'s own, the same every run, with only the word "soldier" in common."""
    word = lambda k, w: "".join(chr(97 + b % 26) for b in hashlib.md5(f"{tag} {k} {w}".encode()).digest()[:7])
    return [" ".join([word(k, 0), word(k, 1), word(k, 2), "soldier", *(word(k, w) for w in range(3, 7))]) for k in range(n)]


tmp = Path(tempfile.mkdtemp())
row_cache.STORE = tmp / "rows.sqlite"
try:
    def held(series, number, date, texts):
        d = tmp / series / (date or "undated")[:4]
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{series}-{number}.json"
        p.write_text(json.dumps({"id": f"{series}-{number}", "number": number, **({"date": date} if date else {}),
                                 "source": {"publisher": "Times"},
                                 "entries": [{"number": k + 1, "direction": "across", "clue": {"text": t}}
                                             for k, t in enumerate(texts)]}))
        return p

    alpha, beta, gamma = clues("quom"), clues("zeph"), clues("vlix")
    a = held("times", 13001, "1975-01-02", alpha)
    b = held("cryptic", 13002, "1971-06-03", beta)
    book = held("book", 1030, None, beta)
    later = held("times", 13003, "1980-01-02", gamma)
    paths = [a, b, book, later]
    page = lambda texts: "CRYPTIC CROSSWORD ACROSS " + " ".join(f"{k} {t.upper()} (5)." for k, t in enumerate(texts))
    names = lambda got: [(p.stem, date) for p, _, date in got]

    arts = [("1", "1975-02-10", page(alpha)), ("2", "1982-06-04", page(beta)), ("3", "1979-01-06", page(alpha[:20])),
            ("4", "1975-02-11", page(clues("other"))), ("5", "1975-02-12", page(alpha[:6] + clues("other")[:18])),
            ("6", "1975-02-13", page(gamma)), ("7", "1975-02-10", page(alpha))]
    check("each print goes to its original, a re-run too", names(C.credits(arts, C.original_rows(paths), set())),
          [("times-13001", "1975-02-10"), ("times-13001", "1979-01-06"), ("cryptic-13002", "1982-06-04")])
    check("a date credited already is left", names(C.credits(arts, C.original_rows(paths), {"canberra-750210"})),
          [("times-13001", "1979-01-06"), ("cryptic-13002", "1982-06-04")])
    check("a book alone takes the credit", names(C.credits(arts[1:2], C.original_rows([a, book]), set())), [("book-1030", "1982-06-04")])
    rival = held("times", 13009, "1974-01-02", alpha)
    check("two papers' files alike: neither", names(C.credits(arts[:1], C.original_rows([a, rival]), set())), [])
    check("clue share counts whole clues", C.clue_share(page(alpha[:6]), json.loads(a.read_text())), (6, 24))
    check("a misread letter a clue is forgiven", C.proven(page(alpha).replace("SOLDIER", "SOLDJER"),
                                                           json.loads(a.read_text()), "1975-02-10"), True)

    kappa = clues("wemb")
    ours = held("canberra", 890102, "1989-01-02", kappa)
    copy = held("canberra", 890103, "1989-01-03", alpha)
    copy.write_text(json.dumps({**json.loads(copy.read_text()), "source": {"reprintOf": "times-13001"}}))
    again = [("8", "1984-10-09", page(kappa)), ("9", "1984-10-10", page(alpha))]
    check("a Canberra file's puzzle run on an earlier day too is credited to the file; a file that is a copy takes none",
          names(C.credits(again, C.original_rows([ours, copy]), {"canberra-890102", "canberra-890103"}, rerun=True)),
          [("canberra-890102", "1984-10-09")])

    before = json.loads(a.read_text())
    C.write(a, "1975-02-10")
    after = json.loads(a.read_text())
    check("the print is recorded", after["source"].pop("reprintedIn"),
          [{"series": "canberra", "number": 750210, "date": "1975-02-10"}])
    check("and nothing else changes", after, before)

    known = {"1982-06-24": 12962, "1982-06-26": 12964, "1982-06-28": 12965, "1982-07-03": 12971, "1989-05-08": 17157,
             "1989-05-15": 17163, "1989-04-22": 17144, "1989-04-25": 17146}
    for name, day, want in [("between two days in step", "1982-06-25", 12963), ("the numbers skip one", "1982-06-30", None),
                            ("a Sunday, with room for one", "1989-04-23", None),
                            ("past the last proven day", "1990-01-02", None), ("too long a gap", "1985-03-02", None),
                            ("1989: neighbours not both proven", "1989-05-09", None),
                            ("1989: both proven", "1989-04-24", 17145)]:
        check(f"Guardian number: {name}", C.guardian_number(day, known), want)

    units = [{"rel": "1", "date": "1975-02-10"}, {"rel": "2", "date": "1982-06-04"},
             {"rel": "7", "date": "1975-02-10", "force": True}, {"rel": "article/9", "article": "9"}, {"rel": "8", "date": ""}]
    check("the queue drops a credited date's reads, not an asked one",
          [u["rel"] for u in edition_queue.uncredited(units, {"canberra-750210", "metro-820604"})],
          ["2", "7", "article/9", "8"])

    grid = {"dimensions": {"cols": 15, "rows": 15}, "source": {}}
    light = lambda k, t, row: {"number": k + 1, "direction": "across", "position": {"x": 0, "y": row}, "length": 5, "clue": {"text": t}}
    laid = lambda pid, texts, shift=0: {**grid, "id": pid, "entries": [light(k, t, k + shift) for k, t in enumerate(texts)]}
    delta, eps = clues("drub"), clues("fewk")
    for n, day, texts in [(12962, "1971-06-17", delta), (12964, "1971-06-19", eps)]:
        path = held("cryptic", n, day, texts)
        path.write_text(json.dumps({**laid(f"cryptic-{n}", texts), "number": n, "date": day}))
    files = sorted((tmp / "cryptic" / "1971").glob("cryptic-1296*.json"))
    copies = [("a", "1982-06-24", page(delta)), ("b", "1982-06-25", page(clues("lone"))), ("c", "1982-06-26", page(eps))]
    filed = {f"canberra-{d}": {**laid(f"canberra-{d}", texts, shift), "date": f"1982-06-{str(d)[4:]}"}
             for d, texts, shift in [(820624, delta, 0), (820625, clues("lone"), 0), (820626, eps, 1)]}
    for cid, p in filed.items():
        (tmp / f"{cid}.json").write_text(json.dumps(p))
        filed[cid] = tmp / f"{cid}.json"
    prints = C.credits(copies, C.original_rows(files), set())
    known, own = C.guardian_days(prints, C.original_rows(files))
    check("the days that print a held Guardian, recorded or found now", (known, own),
          ({"1982-06-24": 12962, "1982-06-26": 12964}, {12962: "1971-06-17", 12964: "1971-06-19"}))
    unheld = C.unheld_guardians(known, own)
    check("the unheld one between them, dated between its neighbours", unheld,
          {"1982-06-25": {"number": 12963, "guardianDates": ["1971-06-18"]}})
    check("with days to spare between its neighbours it may be any of them",
          C.unheld_guardians(known, {12962: "1971-06-17", 12964: "1971-06-22"})["1982-06-25"]["guardianDates"],
          ["1971-06-18", "1971-06-19", "1971-06-21"])
    check("a filed copy goes to its original, or to the unheld number its date gives; another grid's stays",
          C.filed_copies(prints, filed, unheld), {"canberra-820624": "cryptic-12962", "canberra-820625": "cryptic-12963"})
finally:
    shutil.rmtree(tmp)
sys.exit(1 if fails else 0)
