#!/usr/bin/env python3
# Does tools/gale_docs.py find the day's crossword in a Gale issue's contents
# (the numbered Times or Listener puzzle, not the Concise or a competition)
# and a Listener report in the weeks after its puzzle, build Gale's Download
# link with a citation naming its document, and look a miss up again only
# when an older matcher made it? Does tools/gale_listener.py want each
# Listener puzzle not filed or read, then its report?
#
#     python3 tests/test_gale_docs.py
#
# Gale is a stand-in object: nothing is asked of Gale, the portal, the Mac or
# the desktop, and nothing is written outside a temp dir.
import _path  # puts tools/ on sys.path
import os
import sys
import atexit
import shutil
import tempfile
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
sys.argv[1:] = [tmp]

import datetime, json, sys, urllib.parse
from pathlib import Path
import gale_docs as gd
import gale_inbox as gi
import gale_listener as gl
from _check import want_got_expected as check, fails

D = datetime.date
tmp = Path(sys.argv[1])

def issue(titles, pages=24):
    toc = [{"docId": None, "docTitle": f"Page {p}", "startingPage": p, "subArticleDocuments": [
        {"docId": f"IF{1000 + i:010}", "docTitle": t, "startingPage": p, "pageCount": n, "subArticleDocuments": []}
        for i, (t, p2, n) in enumerate(titles) if p2 == p]} for p in range(1, pages + 1)]
    return {"originalDocument": {"articleTableOfContents": toc},
            "pageDocuments": [{"pageNumber": p, "mediaRecordId": f"rec{p}%2F"} for p in range(1, pages + 1)]}

class FakeGale:
    def __init__(self, days, fail=()):
        self.days, self.fail, self.asked = days, set(fail), []
    def issues(self, prod, day):
        self.asked.append(day)
        if day in self.fail:
            raise OSError("Gale said 500")
        return [{"mcode": "0FFO", "date": f"1{day:%Y%m%d}", "issueNumber": "1", "volume": ""}] if day in self.days else []
    def issue(self, prod, i):
        return self.days[datetime.datetime.strptime(i["date"][1:], "%Y%m%d").date()]

times = issue([("Concise crossword No 1460", 8, 1), ("The Times Crossword Puzzle No 17,563", 18, 1),
               ("Solution to Puzzle No 17,562", 18, 1)])
saved_contents, gd.CONTENTS = gd.CONTENTS, tmp / "contents"
check("a contents row keeps the issue's lists and downloads nothing", ("contents kept", [times]),
      (gd.lookup("TTDA", D(1987, 12, 12), FakeGale({D(1987, 12, 12): times}), kind=gd.CONTENTS_KIND, docs={})["why"],
       gd.contents("TTDA", D(1987, 12, 12))))
check("no contents kept, none read", None, gd.contents("TTDA", D(1987, 12, 13)))
gd.CONTENTS = saved_contents
e = gd.entry("TTDA", times, 17563)
check("the Times cryptic, not the Concise or the solution", ("IF0000001001", 18, ["rec18%2F"]),
      (e["doc"], e["page"], e["records"]))
listener = issue([("Competition No. 8", 13, 1), ("Crossword No. 1,309", 42, 2)], 44)
e = gd.entry("LSNR", listener, 1309)
check("the Listener crossword, both its pages", ("IF0000001001", ["rec42%2F", "rec43%2F"]), (e["doc"], e["records"]))
check("the numbered one first", 1, gd.crossword("TTDA", ["The Times Crossword Puzzle No 17,562",
                                                         "The Times Crossword Puzzle No 17,563"], 17563))
check("no crossword, no entry", None, gd.entry("LSNR", issue([("Competition No. 8", 13, 1)]), 8))

# The link: Gale's BulkPDF GET, its citation the one the inbox files by.
day = D(1988, 1, 12)
url = gd.download_url("TTDA", day, gd.entry("TTDA", times, 17563))
q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
check("the Download target", "https://go.gale.com/ps/callisto/BulkPDF/UBER2", url.split("?")[0])
check("the document and its page record", ("IF0000001001", "TTDA", "rec18%2F"), (q["dl"], q["p"], q["recordIds"]))
cite = urllib.parse.unquote(q["citationTextJson"])
check("the citation is recognised as Gale's", True, gi.is_gale("IF0000001001.pdf", cite))
m = gi.CITED.search(cite)
check("and dates the page", (day, 18), (D(int(m.group(3)), gi.MONTHS[m.group(2)[:3].lower()], int(m.group(1))),
                                        int(m.group(4))))
lday = D(1955, 6, 2)
lcite = urllib.parse.unquote(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(
    gd.download_url("LSNR", lday, gd.entry("LSNR", listener, 1309))).query))["citationTextJson"])
check("the Listener citation dates the page", lday, gl.cited_day(lcite))

# lookup: a day with no issue is a miss, said so.
check("a day with no issue is a miss", "Gale has no issue that day", gd.lookup("TTDA", D(1988, 1, 7), FakeGale({}))["why"])
check("a day's crossword is found", "IF0000001001", gd.lookup("TTDA", day, FakeGale({day: times}), 17563)["doc"])

# What tools/gale_fetch.py fetches for the Listener: each printed puzzle not
# filed or read, earliest first, its report page after it.
idx = [{"number": 1309, "title": "Crossword No. 1,309", "setter": None, "date": lday},
       {"number": 1310, "title": "[No crossword]", "setter": None, "date": lday + datetime.timedelta(weeks=1)}]
check("to_save lists it", [1309], [r["number"] for r in gl.to_save(idx, tmp / "store", tmp / "none")])
check("wanted: its page, then its report", [(lday, 1309, False), (lday, 1309, True)],
      gl.wanted(idx, tmp / "store", tmp / "none"))

# Gale's OCR'd titles still find the crossword; a report is found by its number.
check("OCR'd crossword titles", [0, 0, 0, 0], [gd.crossword("LSNR", [t], n) for t, n in [
    ("Grossword No. 630", 630), ("Crossward No. 607", 607), ("No. 360. 'Cross-number XIV'. By Afrit", 360),
    ("Crossnumber No. 793", 793)]])
check("a report is not the crossword", None, gd.crossword("LSNR", ["Report on Crossword No. 81"], 83))
# The other papers' titles, as their archives' contents give them.
check("the Telegraph's clue heading names its cryptic, not the Quick's", [1, 0, None],
      [gd.crossword("TGRH", ["Quick Crossword across", "No. 12,212 across"]),
       gd.crossword("TGRH", ["Crossword / 21,502", "Quick crossword"]),
       gd.crossword("TTDA", ["No. 12,212 across"])])
# A children's crossword never outranks the main one, whatever order the contents list them in.
check("1930: the numbered 'Today's Crossword Puzzle' outranks the Children's one", [2, 1, 0],
      gd.crosswords("TGRH", ["Children's Crossword Puzzle", "Daily Telegraph Crossword", "Today's Crossword Puzzle. No. 1,619"]))
check("a children's crossword is last for every paper, kept as the fallback", [[1, 0], [1, 0], [0]],
      [gd.crosswords(p, ["Children's Crossword", "Crossword No. 1,500"]) for p in ("TGRH", "TTDA")]
      + [gd.crosswords("TGRH", ["Children's Crossword"])])
check("the Telegraph's puzzle outranks features naming crosswords", [1, 1, 1, 1, 0],
      [gd.crossword("TGRH", ["Big Book of Crosswords", "Crossword 19,222"]),
       gd.crossword("TGRH", ["Crossword nostalgia", "No. 18,000 across"]),
       gd.crossword("TGRH", ["Crossworditis?", "Prize Competition—No. 17,831"]),
       gd.crossword("TGRH", ["Crossword compiling competition", "Prize Crosswod"]),
       gd.crossword("TGRH", ["Summer Special Prize Competition—No. 16,938", "Quick Crossword"])])
check("the Sunday Times' cryptic, not its Mephisto or French one", [1, 1],
      [gd.crossword("STHA", ["Mephisto Crossword", "Crossword"]),
       gd.crossword("STHA", ['"Sunday Times" French Cross-Word No. 15', '"Sunday Times" Cross-Word Puzzle No. 792'])])
check("FT and Independent titles", [0, 1, 1],
      [gd.crossword("FTHA", ["F. T. Crossword Puzzle No. 2,718"]), gd.crossword("INDA", ["Concise crossword #9171",
       "Cryptic crossword #9172"]), gd.crossword("INDA", ["BritishRedCross", "The Tuesday Crossword"])])
check("the TLS's newest crossword, not the last one's solution under its title", 0,
      gd.crossword("TLSH", ["TLS Crossword 604", "TLS Crossword 603", "Engrossing items"]))
check("the report on the number asked", 1, gd.report(["Report on Crossword No. 1,308", "Report on Crossword No. 1,309"],
                                                    1309))
# 2006's Times: the cryptic, not page 2's index entry for it, Times2's quick,
# the Listener, or a championship report printed before it.
check("the Times cryptic among 2006's crossword titles", [2, 1, None, 1, 1],
      [gd.crossword("TTDA", ["Crossword Today's Weather", "Crossword 95", "The Times Crossword 23,296",
                             "times2 Crossword No 3910"]),
       gd.crossword("TTDA", ["Are you the next Times Crossword Champion?", "The Times Crossword 23,359",
                             "Times2 Crossword No 3973"]),
       gd.crossword("TTDA", ["The Listener Crossword 3890", "Crossword 67 Miscellany"]),
       gd.crossword("TTDA", ["Crossword", "Times Crossword"]),
       gd.crossword("TTDA", ["Crossword contest gives clue to staying young", "The Times Crossword Puzzle No 17,563"])])
check("the Times cryptic under Gale's OCR misreadings of its title", [0, 0, 0, 0, 0, None],
      [gd.crossword("TTDA", [t]) for t in (
          "The Times Crossworld Puzzle No. 426", "The Times Crossmord Puzzle No. 714", "The Times Crosssword Puzzle No 19,888",
          "The Times Crossw0rd 22,568", "The Times Crosswor", "Gross worth of Times Two")])
# 2004: page 2's "The Times Today ... Crossword; 26" line was kept as the
# crossword (saving page 1); the real one is "The Temes Crossword" / "The
# Times Corssword", or untitled, then its page is the contents line's number.
check("the Times Today contents line is never the crossword", [1, 1, None],
      [gd.crossword("TTDA", ["The Time Today; page 2. Crossword; 26 law Roport; 41", "The Temes Crossword"]),
       gd.crossword("TTDA", ["The Times Today page 2. Crossword: and weather: 30.", "The Times Corssword"]),
       gd.crossword("TTDA", ["The Times Today: page2. crossword: 22. The Register.", "The Times"])])
d04 = D(2004, 4, 8)
g04 = FakeGale({d04: issue([("The Times Today: page2. crossword: 22. The Register.", 1, 1), ("The Times", 21, 1)])})
check("no crossword article: the contents line's page", ("Crossword", 22),
      (lambda e: (e["title"], e["page"]))(gd.lookup("TTDA", d04, g04)))
# No crossword article nor contents line: the page of the solution to the last
# cryptic, which the Times prints on the cryptic's page (1983's Saturdays,
# 2003-12-27 index their crossword page only by it).
d83, d03 = D(1983, 1, 15), D(2003, 12, 27)
g83 = FakeGale({d83: issue([("Today's events", 22, 1), ("Solution of Puzzle No 16,022", 22, 1),
                            ("Concise Crossword (No 152)", 23, 1), ("Bridge", 24, 1)]),
                d03: issue([("The Listener Crossword No 3754 by Apex", 10, 1), ("T2 Crossword No 3159", 11, 1),
                            ("Jumbo Crossword 500", 12, 1), ("Solution to yesterday's crossword 22,544", 20, 1)])})
check("no crossword article: the solution's page", [(22, "solution's page"), (20, "solution's page")],
      [(e["page"], e.get("how")) for e in (gd.lookup("TTDA", d, g83) for d in (d83, d03))])
e = gd.entry("TTDA", issue([("The Times Crossword Puzzle No 17,563", 18, 1), ("Solution of Puzzle No 17,562", 20, 1)]), 17563)
check("a day with its cryptic keeps it, not the solution's page", ("IF0000001000", 18, None),
      (e["doc"], e["page"], e.get("how")))
check("OCR's Cossword and Crcssword are the cryptic", [0, 0],
      [gd.crossword("TTDA", [t, "Women's Lacrosse", "The Weather"]) for t in
       ["Thee Times Cossword Puzzle No. 1,866", "The Times Crcssword Puzzle No. 11,924"]])
check("OCR's Crassword and Crosword are the cryptic too", [0, 0],
      [gd.crossword("TTDA", [t, "Solution to yesterday's crossword 22,544"]) for t in
       ["The Times Crassword Puzzle No 14,936", "The Times Crosword"]])
sun = issue([("The Sunday Times Concise Crossword No 517", 10, 1), ("The Sunday Times Word", 14, 1)])
check("the Sunday Times cryptic as \"The Sunday Times Word\", not the Concise", 14, gd.entry("STHA", sun, sunday=True)["page"])
check("its real title still wins", 12, gd.entry("STHA", issue([("The Sunday Times Word", 14, 1),
                                                               ("The Sunday Times Crossword", 12, 1)]), sunday=True)["page"])
check("unnumbered Sunday Times titles: the paper's name, OCR's Word, plain Crossword, before features", [1, 1, 1, 2, 1],
      [gd.crossword("STHA", ["Daphne Du Maurier Crossword Competition", "Crossword", "Mephisto Crossword"]),
       gd.crossword("STHA", ["Crossword", "The Sunday Times Crossword"]),
       gd.crossword("STHA", ["Crossword fans, cutting-edge photographs and comedy", "The Sunday Times Cross Word"]),
       gd.crossword("STHA", ["Cross Words", "The Sunday Times Concise Crossword No 571", "The Sunday Times Word"]),
       gd.crossword("STHA", ["Crosswords", "Crossword"])])
e = gd.entry("STHA", issue([("Guinness Book of Records Crossword", 44, 1), ("Crossword", 50, 1)], pages=64), sunday=True)
check("the other candidates ride along for the fetcher", (50, [44]), (e["page"], [o["page"] for o in e["others"]]))
check("other puzzles' solutions are not the cryptic's", [None] * 6,
      [gd.TIMES_SOLUTION.search(t) for t in ["Solution to No 3S49 Why?", "Crossword Solution for November",
                                              "Solution to Times 2 Crossword No 2680", "Solution to Jumbo Crossword 269",
                                              "Concise solution No 2643", "Solution to Concise Crossword No 2,643"]])
check("the Jumbo lookup never falls back to a solution", None,
      gd.entry("TTDA", g83.days[d83], find=lambda ts: gd.jumbo_article(ts)))
check("a Times link an older matcher picked is stale unless the cryptic's", [True, True, False, False],
      [gd.stale("TTDA", {"doc": "x", "title": t, **m}) for t, m in [
          ("Crossword 95", {}), ("Crossword", {}), ("The Times Crossword 23,296", {}),
          ("Crossword 95", {"matcher": gd.MATCHER["TTDA"]})]])
rej = tmp / "rejected.txt"
rej.write_text("# note\n1976-04-17 jumbo cs0000001001\n\n2010-04-22..27 front-page IF0000001002\n")
check("the rejected list's docIds, upper-cased", {"CS0000001001", "IF0000001002"}, gd.rejected(rej))
check("no rejected file, none", set(), gd.rejected(tmp / "none.txt"))
check("the shipped list holds the reported documents", True,
      {"CS117669521", "IF0503933187", "IF0504059963"} <= gd.REJECTED_DOCS)
rtimes = issue([("The Times Crossword Puzzle No 17,563", 18, 1), ("Crossword", 20, 1)])
gd.REJECTED_DOCS = {"IF0000001000"}
check("a rejected document is never picked, the next-best is", ("IF0000001001", 20),
      (lambda e: (e["doc"], e["page"]))(gd.entry("TTDA", rtimes, 17563)))
check("an entry naming it is stale even under the current matcher", [True, False],
      [gd.stale("TTDA", {"doc": "if0000001000", "title": "The Times Crossword 23,296", "matcher": gd.MATCHER["TTDA"]}),
       gd.stale("TTDA", {"doc": "IF0000001001", "title": "The Times Crossword 23,296", "matcher": gd.MATCHER["TTDA"]})])
gd.REJECTED_DOCS = gd.rejected()
check("the other papers' links are not", False, gd.stale("LSNR", {"doc": "x", "title": "Competition"}))
check("a Telegraph competition article an older matcher picked is stale, its numbered crossword not",
      [True, False, False],
      [gd.stale("TGRH", {"doc": "x", "title": "How to Crack the Cryptic Crossword and Win \u00a35,000", "matcher": 2}),
       gd.stale("TGRH", {"doc": "x", "title": "Crossword / 21,053", "matcher": 2}),
       gd.stale("TGRH", {"doc": "x", "title": "How to Crack the Cryptic Crossword and Win \u00a35,000",
                         "alone": True, "matcher": gd.MATCHER["TGRH"]})])
# The Sunday papers inside TGRH and INDA: their titles count as numbered, and
# the citation names the Sunday paper on a Sunday.
check("the Sunday Telegraph's numbered title is a numbered crossword", [True, True, False],
      [gd.numbered("Crossword No. 214"), gd.numbered("Two-in-One Crossword No. 2060"),
       gd.numbered("How to Crack the Cryptic Crossword and Win \u00a35,000")])
check("a Sunday Telegraph crossword title is picked", 1, gd.crossword("TGRH", ["Letters", "Crossword No. 214"]))
check("so is the Beelzebub", 0, gd.crossword("INDA", ["Beelzebub Prize Crossword No 954", "Quick Crossword"]))
# Captured contents of missed Sundays (2000-03-26, 1990-06-03, 1980-06-01, INDA 2008-06-01).
check("Sunday Telegraph 1990s: the Prize Puzzle, not the general knowledge crossword", 0,
      gd.crossword("TGRH", ["Prize Puzzle No. 2022", "General knowledge Prize Crossword", "Letters"]))
check("1990: Two-into-One is not rejected", 1, gd.crossword("TGRH", ["BAA: A profits and property puzzle",
      "Sunday Telegraph Two-into-One Crossword", "A Chinese puzzle personified"]))
check("1980: Two-in-One", 1, gd.crossword("TGRH", ["Elimination Puzzle", "Two-in-One Crossword"]))
check("a Prize Puzzle title counts as numbered", True, gd.numbered("Prize Puzzle No. 1976"))
check("the Independent on Sunday's Beelzebub first", 3, gd.crossword("INDA", ["British Red Cross", "The Prize Crossword",
      "Concise Crossword No. 955", "Beelzebub Crossword No 954"]))
check("Sunday Telegraph two-into-one: 'Sunday Telegraph Two–into–One Crossword'", 0, gd.crossword("TGRH", ['Sunday Telegraph Two–into–One Crossword'], sunday=True))
check("Sunday Telegraph two-into-one: 'Two—in—One Crossword'", 0, gd.crossword("TGRH", ['Two—in—One Crossword'], sunday=True))
check("Sunday Telegraph two-into-one: 'Sunday Telegraph Two — into—One Crossword'", 0, gd.crossword("TGRH", ['Sunday Telegraph Two — into—One Crossword'], sunday=True))
check("Sunday Telegraph two-into-one: 'Sunday Telegraph Two-Into-One Christmas Crossword'", 0, gd.crossword("TGRH", ['Sunday Telegraph Two-Into-One Christmas Crossword'], sunday=True))
check("Sunday Telegraph two-into-one: 'Sunday Telegraph Two-Into-One-Crossword'", 0, gd.crossword("TGRH", ['Sunday Telegraph Two-Into-One-Crossword'], sunday=True))
check("the Sunday Times still refuses two-into-one", None, gd.crossword("STHA", ["Two-into-One Crossword"]))
_cite = lambda prod, day: urllib.parse.unquote(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(gd.download_url(
    prod, day, {"doc": "X1", "title": "Crossword No. 214", "page": 26, "records": ["r"]})).query))["citationTextJson"])
check("the citation names the Sunday paper on a Sunday only", [True, True, True],
      ["Sunday Telegraph, 7 Mar. 1965" in _cite("TGRH", D(1965, 3, 7)), "Daily Telegraph, 6 Mar. 1965" in _cite("TGRH", D(1965, 3, 6)),
       "Independent on Sunday, 1 June 2008" in _cite("INDA", D(2008, 6, 1))])
# The Saturday Times' Listener article: its own kind, picked from the issue's
# contents, apart from the daily crossword (which still rejects it).
check("the Listener article among a Saturday's titles", [1, None, None, 1],
      [gd.listener_article(ts) for ts in (["The Times Crossword 23,296", "The Listener Crossword 3890"],
                                          ["The Times Crossword 23,296", "Crossword 67 Miscellany"],
                                          ["Report on Listener Crossword No 3,890", "Listener crossword solution"],
                                          ["Times2 Crossword", "Listener crossword"])])
# Gale's contents also name the article by its number and setter alone, or garble "Crossword".
check("a Listener article titled by number and setter, or a garbled name", [1, 0, 0, 0, None],
      [gd.listener_article(ts) for ts in (["The Times Crossword No 19,488", "No. 3307: Across the Divide by Phi"],
                                          ["No 3405:25 Across by Psyche"], ["The Listener Crossworld 3855"],
                                          ["The Listener Crossword No 4289 Popularity Contest"],
                                          ["Solution to Listener Crossword No 3438 by Radix"])])
check("the numbered Listener article first", 1, gd.listener_article(["Listener Crossword 3889", "Listener Crossword 3890"], 3890))
check("the daily pick never takes it", None, gd.crossword("TTDA", ["The Listener Crossword 3890"]))
# The Saturday Times' Jumbo cryptic: its own kind, picked beside the daily
# cryptic (titles as Gale printed them, found in its contents 2026-11).
check("the Jumbo among a Saturday's titles", [1, 0, 1, 0, 1, 0, None, None, None, None, None, None, None, 1],
      [gd.jumbo_article(ts) for ts in (
          ["The Times Crossword 22,333", "Jumbo Crossword 129"],
          ["Jumbo Crossword 130", "The Times Crossword 22,334"],
          ["Times Crossword 24,001", "Jumbo crossword no 838"],
          ["Jumbo Crosswrd 140", "Solution to Jumbo Crossword 138"],
          ["The Times Crossword", "Christmas Jumbo Crossword 141"],
          ["Jumbo Crossword", "Jumbo Crossword 527 Cryptic Clue"][::-1],
          ["Solution to Jumbo Crossword 132", "Jumbo Crossword Winners"],
          ["Win \u00a3100 in the May Day jumbo crossword", "Times Two Crossword Bank Holiday Jumbo"],
          ["New Year Concise Jumbo Crossword", "Test your knowledge with the Jumbo Sports Crossword"],
          ["The Times Jumbo Crossword competition", "Jumbo Crossword Answers"],
          ["The Times Crossword 23,296", "The Listener Crossword 3890"],
          ["The Listener Crossword No 3611 Mini Jumbo by Waterloo"],
          ["Jumbo Crossword Solution"],
          ["Jumbo Crossword", "Jumbo Crossword 294"])])
check("the Jumbo naming the number first", 0, gd.jumbo_article(["Jumbo Crossword 295", "Jumbo Crossword 294"], 295))
check("a holiday's prize Jumbo is titled as a competition", [0, 0, None],
      [gd.jumbo_article([t]) for t in ("Boxing Day Jumbo Crossword Competition",
                                       "May Day Monday Jumbo Crossword Competition",
                                       "The Times Jumbo Crossword competition")])
check("an older Jumbo miss is asked again only where a listed title is now taken", [True, False],
      [gd.stale("TTDA", {"kind": "jumbo", "matcher": 1, "why": "x", "crosswordish": [t]})
       for t in ("New Year Jumbo Crossword Competition", "Jumbo Crossword Answers")])
check("the daily pick never takes a Jumbo", 1, gd.crossword("TTDA", ["Jumbo Crossword 129", "The Times Crossword 22,333"]))
check("the Jumbo kind is stale only when a miss of an older matcher", [False, True],
      [gd.stale("TTDA", {"kind": "jumbo", "matcher": 1, "why": "x"}), gd.stale("TTDA", {"kind": "jumbo", "matcher": 0, "why": "x"})])
import gale_jumbo as gj
check("the Jumbo days: Saturdays and weekday holidays", [True, True, False, False],
      [datetime.date(2000, 4, 24) in gj.days(datetime.date(2000, 4, 1), datetime.date(2000, 4, 30)),
       datetime.date(2018, 1, 1) in gj.days(datetime.date(2017, 12, 30), datetime.date(2018, 1, 5)),
       datetime.date(2018, 3, 30) in gj.days(datetime.date(2018, 3, 1), datetime.date(2018, 3, 31)),
       datetime.date(2018, 12, 25) in gj.days(datetime.date(2018, 12, 1), datetime.date(2018, 12, 31))])
check("dated Jumbos reproduce from the anchors", [datetime.date(1997, 9, 27), datetime.date(2000, 5, 27), datetime.date(2009, 10, 17),
                                                  datetime.date(2014, 7, 19)],
      [gj.date_of(n)[0] for n in (129, 288, 839, 1101)])
check("Jumbos held are not wanted again", [False, True],
      [datetime.date(2009, 10, 17) in gj.wanted({839: None}), datetime.date(2009, 10, 10) in gj.wanted({839: None})])
# A held number whose counted day is not its printed one hides only the day it was printed on.
check("a held Jumbo's own date, not the count, says which day is held", [True, False],
      [gj.date_of(1029)[0] in gj.wanted({1029: datetime.date(2013, 4, 13)}),
       datetime.date(2013, 4, 13) in gj.wanted({1029: datetime.date(2013, 4, 13)})])
check("Easter Monday 2013 and the Saturday after are Jumbos 1029 and 1030",
      [datetime.date(2013, 4, 1), datetime.date(2013, 4, 6), datetime.date(2013, 4, 13)],
      [gj.date_of(n)[0] for n in (1029, 1030, 1031)])
check("the Jumbo rows run 1997 to 2014, newest first", [datetime.date(2014, 12, 27), datetime.date(1997, 1, 1)],
      [gj.wanted({})[0], gj.wanted({})[-1]])
# The Jumbo's solution: its own title (1997-2003), else a line of the "Answers" article.
check("the Jumbo solution among titles", [1, 0, 0, 1, None, None, None, 0],
      [gd.jumbo_solution_article(ts) for ts in (
          ["Jumbo Crossword 131", "Solution to Jumbo 129"],
          ["Solution to jumbo 130", "Jumbo crossword 132"],
          ["Solution to Bank Holiday Jumbo 168", "Solution to No 3S49 Why?"],
          ["Solution to Times Two Jumbo 5", "Solution to Jumbo Corssword 169"],
          ["Jumbo Crossword 131", "The Times Crossword 22,333"],
          ["Jumbo Crossword Winners", "Solution to T2 Jumbo 10"],
          ["Solution to Puzzle No 17,562"],
          ["Solution to Jumbo Crossword 132", "Solution to Jumbo 131"])])
check("the solution naming the number first", 1, gd.jumbo_solution_article(["Solution to Jumbo 477", "Solution to Jumbo 476"], 476))
check("the daily pick never takes a Jumbo solution", 1, gd.crossword("TTDA", ["Solution to Jumbo 129", "The Times Crossword 22,333"]))
check("Jumbo solutions are their own kind", True, gd.KINDS["jumbo-solution"] is gd.jumbo_solution_article)
class TextGale(FakeGale):
    def get(self, prod, url):
        return '"fullTexts":' + (self.text if gd.DOC_OF_URL(url) == "IF0000001000" else '["Crossword 1"]')
gd.DOC_OF_URL = lambda url: urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["id"][0].split("|")[1]
ans = day_issue = issue([("Answers", 151, 1), ("Jumbo Crossword 571", 152, 1)], 160)
sat = D(2005, 3, 19)
tg = TextGale({sat: ans})
tg.text = '["ANSWERS", "SOLUTION TO CRYPTIC JUMBO 569 n d q m"]'
sol = gd.lookup("TTDA", sat, tg, kind="jumbo-solution")
check("a Jumbo solution inside the Answers article", ("Answers", 151, "answers page", "jumbo-solution"),
      (sol.get("title"), sol.get("page"), sol.get("how"), sol.get("kind")))
tg.text = '["ANSWERS", "SOLUTION TO T2 JUMBO 569 n d q m", "Solution to Crossword 5804"]'
check("an Answers article with no Jumbo solution is no entry", None, gd.lookup("TTDA", sat, tg, kind="jumbo-solution").get("doc"))
sat = D(2006, 8, 12)
lk = FakeGale({sat: issue([("The Times Crossword 23,296", 60, 1), ("The Listener Crossword 3890", 70, 1)], 80)})
le = gd.lookup("TTDA", sat, lk, kind="listener")
daily = gd.lookup("TTDA", sat, lk)
check("lookup(kind) takes the Listener article, marked", ("The Listener Crossword 3890", 70, "listener"),
      (le["title"], le["page"], le["kind"]))
check("the daily lookup still takes the cryptic", ("The Times Crossword 23,296", 60), (daily["title"], daily["page"]))
check("no Listener article that day, a why", "no crossword in the issue's contents",
      gd.lookup("TTDA", sat, FakeGale({sat: issue([("The Times Crossword 23,296", 60, 1)], 80)}), kind="listener")["why"])
check("a Listener-kind miss is stale only under an older matcher", [True, False],
      [gd.stale("TTDA", {"kind": "listener", "why": "x"}), gd.stale("TTDA", {"kind": "listener", "why": "x", "matcher": gd.MATCHER["listener"]})])
check("a Listener-kind hit is never stale, whatever its title", False,
      gd.stale("TTDA", {"kind": "listener", "doc": "x", "title": "Listener 3890"}))
# A miss from an older matcher is asked again once; a current one is not.
check("an old miss is stale", True, gd.stale("LSNR", {"why": "no crossword in the issue's contents"}))
check("a current miss is not", False, gd.stale("LSNR", {"why": "x", "matcher": gd.MATCHER["LSNR"]}))
# The report on a puzzle: in an issue some weeks after it, its issue's date kept.
rday = lday + datetime.timedelta(weeks=2)
fake = FakeGale({rday: issue([("Report on Crossword No. 1,309", 40, 1)], 44)})
r = gd.lookup_report("LSNR", lday, fake, 1309)
check("its issue's date kept", "1955-06-16", r["day"])
rq = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(gd.download_url("LSNR", D.fromisoformat(r["day"]), r)).query))
check("its link cites the report's issue", True, "16 June 1955, p. 40" in urllib.parse.unquote(rq["citationTextJson"]))
check("no report, a miss", True, "no report" in gd.lookup_report("LSNR", lday, FakeGale({}), 1309)["why"])

# report_lookups reads the ledger once, not once a row (it took 55 s on 3,000 rows).
calls = []
real = gl.solutions
gl.solutions = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
try:
    gl.report_lookups([{"number": n, "title": "x", "date": D(1950, 1, 1)} for n in range(1, 50)],
                      store=tmp / "nostore", root=tmp / "noroot")
finally:
    gl.solutions = real
check("report_lookups asks for the solutions a fixed number of times", True, len(calls) <= 3)

# The Sunday papers: only a numbered puzzle, not the book ads, features or winners notices.
SUN_BAD = ["Millennium Crossword Book", "Classics master tackles the Cross words", "A cross word over the Durrell family",
           "Crossword fun for all the family", "Easter Crossword winners", "Christmas Crossword"]
for prod, good in [("TGRH", "Prize Puzzle No. 2022"), ("TGRH", "Sunday Telegraph Two-into-One Crossword"),
                   ("TGRH", "Prize Crossword Competition No 1512"), ("TGRH", "Two-in-One Crossword"),
                   ("INDA", "Beelzebub Crossword No 954")]:
    check(f"Sunday {prod} {good}", 1, gd.crossword(prod, ["Millennium Crossword Book", good, "Crossword fun for all the family"], sunday=True))
check("Sunday ads, features, notices are no puzzle", [None] * len(SUN_BAD),
      [gd.crossword(p, [t], sunday=True) for t in SUN_BAD for p in ("TGRH",)])
check("INDA Sunday: unnumbered Beelzebub years and the Prize Crossword", [1, 1, 0, 1],
      [gd.crossword("INDA", ["Concise Crossword", "Beelzebub prize crossword"], sunday=True),
       gd.crossword("INDA", ["The Concise Crossword", "Beelzebub Crossword"], sunday=True),
       gd.crossword("INDA", ["The Prize Crossword", "Beelzebub Crossword No 954"], sunday=True) - 1,
       gd.crossword("INDA", ["Sunday Crosswords", "The Prize Crossword"], sunday=True)])
check("INDA Sunday: a feature on crosswords is no puzzle", None, gd.crossword("INDA", ["Crossword fun for all the family"], sunday=True))
check("a weekday keeps its looser match", 0, gd.crossword("TGRH", ["Prize Crossword"]))

# Text search: no article titled as the crossword (Times 2000-02-05 p.32 is one
# whole-page "The Saturday Times"), so the viewer pages of a few candidates are
# read: those on the page the neighbouring Saturdays had it, then bare titles.
fixture = (Path(__file__).parent / "fixtures" / "gale_viewer_times_2000-02-05.html").read_text()
lines = gd.viewer_text(fixture)
check("viewer text lines read from the page data", True, "THE TIMES CROSSWORD NO 21,331" in lines)
check("a page with no text", [], gd.viewer_text("<html></html>"))
check("title with its number is the crossword", True, gd.text_is_crossword(["THE TIMES CROSSWORD NO 21,331"]))
check("solution notice is the crossword", True, gd.text_is_crossword(["x", "Solution tO Puzzle No 21,330"]))
check("fixture text is the crossword", True, gd.text_is_crossword(lines))
check("Concise or Jumbo numbers are no cryptic", False, gd.text_is_crossword(["Concise Crossword No 1,460", "Jumbo Crossword 129"]))
check("a news page is not", False, gd.text_is_crossword(["Crossword fans gather in Cheltenham", "Solution to the crisis, 21,000 jobs"]))
# The other papers' untitled pages are read by their own title lines.
for prod, line in (("TGRH", "CROSSWORD 19,222"), ("TGRH", "No. 15. 256 across"), ("TGRH", "Prize Competition-No. 15,257"),
                   ("TGRH", "Solution to Last Week's Crossword"), ("FTHA", "F.T. CROSSWORD PUZZLE No. 4,321"),
                   ("FTHA", "Solution to Crossword No. 4,320"), ("STHA", "The Sunday Times Crossword No. 1,882")):
    check(f"{prod} {line!r} is its crossword", True, gd.text_is_crossword(["x", line], prod))
for prod, line in (("TGRH", "Quick Crossword 123"), ("FTHA", "Crossword fans gather in Cheltenham"),
                   ("TGRH", "Solution to the crisis, 21,000 jobs"), ("FTHA", "Concise Crossword No. 1,460")):
    check(f"{prod} {line!r} is not", False, gd.text_is_crossword([line], prod))
check("the Telegraph's masthead is a bare title", True, bool(gd.MASTHEAD.search("The Daily Telegraph")))
check("the Independent is searched by title only", False, "INDA" in gd.TEXT_PRODUCTS)

PRIZES = (["Beelzebub Prize Crossword No 6", "Independent on Sunday Crosswords"], ["Beeizebub Prize Crossword No 631", "Sunday Crosswords"],
          ["Concise Crossword", "Cryptic Crossword"], ["Concise Crossword No. 908", "The Prize Crossword"],
          ["Red Cross", "Crosswords"], ["Concise", "Cryptic"])
check("the Independent on Sunday's Prize Crossword, not the Beelzebub or the Concise", [1] * 6,
      [gd.inda_prize_article(t) for t in PRIZES])
check("nor a page with neither", None, gd.inda_prize_article(["Beelzebub Prize Crossword", "Concise Crossword", "Booker Prize"]))
_m = gd.MATCHER["inda-prize"]
check("the Sundays Gale lacks: missed by the finder in use now, of that kind", {"2003-01-05"},
      gd.absent("INDA", "inda-prize", {"INDA/inda-prize/2003-01-05": {"kind": "inda-prize", "why": "x", "matcher": _m},
                                       "INDA/inda-prize/2003-01-12": {"kind": "inda-prize", "why": "x", "matcher": _m - 1},
                                       "INDA/inda-prize/1997-03-09": {"kind": "inda-prize", "doc": "FQ1", "matcher": _m},
                                       "INDA/2003-01-19": {"why": "x", "matcher": gd.MATCHER["INDA"]}}))

back = issue([("Births", 28, 1), ("Across", 28, 1), ("City", 2, 1), ("Sport", 26, 1)], 28)
e = gd.page_guess("TGRH", D(1964, 2, 26), [back], {"TGRH/1964-02-19": {"doc": "X", "page": 26}})
check("an untitled Telegraph puzzle: the back page, then the weekday's usual one", (28, [26]),
      (e["page"], [o["page"] for o in e["others"]]))
old = issue([("News", p, 1) for p in range(1, 23)], 22)
e = gd.page_guess("TGRH", D(1937, 3, 6), [old], {"TGRH/1937-02-27": {"doc": "X", "page": 16}})
check("before 1950 the weekday's usual page, then the back page", (16, [22]), (e["page"], [o["page"] for o in e["others"]]))
e = gd.page_guess("TGRH", D(1938, 7, 14), [old], {})
check("with no neighbouring week, its usual places inside", (16, [18, 22]), (e["page"], [o["page"] for o in e["others"]]))
class Previews(FakeGale):
    def __init__(self, days):
        super().__init__(days)
        self.looked, self.glanced, self.openers = [], {}, {"TGRH": 1}
    def preview(self, prod, record):
        self.looked.append(record)
        return record
    def get(self, prod, url, xhr=False):
        return ""
# What a lookup asks of other dates: the whole cache once, then only what was added.
log = tmp / "placed.json"
log.write_text(json.dumps({"TGRH/1937-02-27": {"doc": "A", "page": 16, "records": ["R"], "others": [{"doc": "B", "records": ["S"]}]}}))
check("placed: an entry's page and article, not its records", {"TGRH/1937-02-27": {"doc": "A", "page": 16, "others": [{"doc": "B"}]}},
      gd.placed(log))
gd.keep("TGRH/1937-03-06", {"doc": "C", "page": 18, "records": ["T"]}, log)
whole, gd.gale_log.briefs = gd.gale_log.briefs, None  # not read again
check("placed: then the lines added", {"doc": "C", "page": 18}, gd.placed(log).get("TGRH/1937-03-06"))
check("placed: nothing new, the same", 2, len(gd.placed(log)))
gd.gale_log.briefs = whole
check("placed: no file, no entries", {}, gd.placed(tmp / "none-placed.json"))
# A guess with other pages: the first whose preview shows a grid goes first, each page looked at once.
saved_grid, gd.preview_grid = gd.preview_grid, lambda jpeg: jpeg == "R22"
pv, guess = Previews({}), {"doc": "A", "page": 16, "records": ["R16"], "how": "page guess",
                           "others": [{"doc": "B", "page": 22, "records": ["R22"], "how": "page guess"}]}
e = gd.best_guess("TGRH", D(1937, 3, 6), guess, pv)
check("the guessed page whose preview shows a grid goes first", ("B", ["A"], ["R16", "R22"]),
      (e["doc"], [o["doc"] for o in e["others"]], pv.looked))
gd.preview_grid = lambda jpeg: False
pv = Previews({})
check("with none, the guess as it was", guess, gd.best_guess("TGRH", D(1937, 3, 6), guess, pv))
gd.glance("TGRH", D(1937, 3, 6), guess, pv)
check("no page is previewed twice", ["R16", "R22"], pv.looked)
gd.preview_grid = saved_grid
# The Sunday Times' Mephisto, not in the contents: looked for beside the columns printed with it, by a barred grid.
sunday = D(1994, 1, 30)
columns = issue([("The Sunday Times Crossword", 5, 1), ("Chess", 8, 1), ("Brainteaser", 20, 1), ("Bridge", 20, 1),
                 ("Bridge of sighs", 9, 1), ("Bridget Jones", 22, 1)])
check("the page with the most of its columns first, the pages beside it last", [20, 9, 8, 21, 19],
      gd.mephisto_pages(list(gd.articles(columns["originalDocument"]["articleTableOfContents"])), 24))
pv = Previews({sunday: columns})
saved_barred, gd.preview_barred = gd.preview_barred, lambda jpeg: jpeg == "rec8%2F"
e = gd.lookup("STHA", sunday, pv, kind=gd.MEPHISTO_KIND, docs={})
check("an unlisted Mephisto: the page whose preview shows a barred grid", (8, "Mephisto", "mephisto", ["rec20%2F", "rec9%2F", "rec8%2F"]),
      (e["page"], e["title"], e["kind"], pv.looked))
shared = issue([("Crossword", 12, 1), ("Weather", 12, 1), ("Chess", 8, 1)])
gd.preview_barred = lambda jpeg: jpeg == "rec12%2F"
e = gd.lookup("STHA", D(1981, 7, 12), Previews({D(1981, 7, 12): shared}), kind=gd.MEPHISTO_KIND,
              docs={"STHA/1981-07-12": {"doc": "IF0000001000", "page": 12}})
check("in 1981 the ordinary crossword's own page, under another of its documents", (12, "IF0000001001"), (e["page"], e["doc"]))
gd.preview_barred = saved_barred
# A Beelzebub's magazine page moves by dozens between weeks: more of the issue is previewed than for another grid.
bz = {"INDA/2010-02-14": {"doc": "X", "title": "Beelzebub Crossword No. 1043", "page": 100},
      "INDA/2010-02-28": {"doc": "Y", "title": "Beelzebub Crossword No. 1045", "page": 140}}
check("the Beelzebub's previews: seven pages round each neighbour, the Mephisto's limit of 12 lifted", (14, "preview_beelzebub"),
      (len(gd.preview_pages("INDA", D(2010, 2, 21), 160, bz, gd.BEELZEBUB_KIND)),
       gd.PREVIEW_CHECKS[gd.BEELZEBUB_KIND]))
check("a scan's run-on Mephisto title, not an article on Mephistopheles", [0, 0, None],
      [gd.mephisto_article([t]) for t in ("Mephistor Crossword", "Mephistocrossword", "Mephistopheles")])
check("a Mephisto missed before the finder looked beside its columns is asked again, a found one is not", [True, False, False],
      [gd.stale("STHA", {"kind": "mephisto", "matcher": m, **e}) for m, e in
       ((1, {"why": "x", "previewed": [8]}), (2, {"why": "x", "previewed": [8]}), (1, {"doc": "X", "title": "Mephisto"}))])
inda = D(1997, 5, 14)
pv = Previews({inda: issue([("News", p, 1) for p in range(1, 31)], 30)})
around = {"INDA/1997-05-07": {"doc": "X", "page": 28}, "INDA/1997-05-21": {"doc": "Y", "page": 26}}
saved_grid, gd.preview_grid = gd.preview_grid, lambda jpeg: jpeg == "rec25%2F"
e = gd.lookup("INDA", inda, pv, docs=around)
check("an unlisted puzzle: the previewed page with a grid", (25, "page preview"), (e["page"], e["how"]))
check("the neighbouring weeks' pages first, then those round them", ["rec28%2F", "rec26%2F", "rec27%2F", "rec29%2F", "rec25%2F"], pv.looked)
gd.preview_grid = lambda jpeg: False
e = gd.lookup("INDA", inda, pv, docs=around)
check("none with a grid: a miss that looked at the whole issue, the likely pages first", (gd.NO_CROSSWORD, [28, 26, 27, 29, 25, 30, 24, 23, 22], 30, True),
      (e["why"], e["previewed"][:9], len(set(e["previewed"])), e["whole"]))
gd.preview_grid = lambda jpeg: jpeg == "rec3%2F"
check("a page far from the neighbouring weeks' is found", 3, gd.lookup("INDA", inda, pv, docs=around).get("page"))
check("the back page is the first past the likely ones, and a kind's far pages are not looked at", (46, 12),
      (gd.preview_pages("FTHA", D(1999, 5, 10), 46, {"FTHA/1999-05-03": {"doc": "X", "title": "Crossword", "page": 32},
                                                   "FTHA/1999-05-17": {"doc": "Y", "title": "Crossword", "page": 20}})[gd.PREVIEWS],
       len(gd.preview_pages("TTDA", D(2000, 1, 8), 90, {"TTDA/listener/2000-01-01": {"doc": "X", "title": "Listener Crossword", "page": 32},
                                                        "TTDA/listener/2000-01-15": {"doc": "Y", "title": "Listener Crossword", "page": 50}}, "listener"))))
check("a main puzzle's miss with part of its issue seen has pages left, a kind's has not", (True, False, False),
      (gd.unseen("INDA", inda, {"previewed": [28]}), gd.unseen("INDA", inda, e), gd.unseen("STHA", D(1994, 1, 30), {"previewed": [8]}, "mephisto")))
# A title that is another puzzle's or about crosswords is looked past: its page only when nothing else is found.
check("the day's own crossword title", [True] * 9, [gd.own_title(p, t) for p, t in [
    ("TGRH", "Today's Crossword Puzzle. No. 999"), ("TGRH", "Crossword / 21.053"), ("TGRH", "No. 12,212 across"),
    ("TTDA", "The Timies Crossword Puzzle No. 2,669"), ("FTHA", "F. T. Crosswords Puzzle No. 3,123"),
    ("FTHA", "Christmas Crossword Set by Cinephile"), ("STHA", "Cross-Word Puzzle No. 396"), ("STHA", "Sundaytimes Crossword No. 1882"),
    ("LSNR", "Crossword No. 150. Latin")]])
check("not the day's own", [False] * 9, [gd.own_title(p, t) for p, t in [
    ("TGRH", "Children's Crossword Puzzle No. 43"), ("TGRH", "Crossword Speed"), ("TGRH", "Daily Telegraph Crossword Book"),
    ("STHA", '"Sunday Times" Latin Cross-Word Puzzle'), ("STHA", "The Sunday Times Junior Crossword"),
    ("TTDA", "The Times Week-End Crossword Puzzle No. 27"), ("TTDA", "Full turn-out for regional crossword final"),
    ("FTHA", "Clyde Yard 'Crossword' Strike Talks"), ("FTHA", "Yields Rise across World")]])
latin = {"doc": "x", "title": "A Latin Cross-Word Puzzle", "page": 9, "matcher": gd.MATCHER["STHA"]}
check("such a pick is stale whatever its matcher, until a lookup finds nothing better", (True, False, False),
      (gd.stale("STHA", latin), gd.stale("STHA", {**latin, "alone": True}), gd.stale("STHA", {**latin, "how": "page preview"})))
sunday = D(1939, 3, 19)
lv = Previews({sunday: issue([("A Latin Cross-Word Puzzle", 9, 1)] + [("News", p, 1) for p in range(1, 21)], 20)})
near = {"STHA/1939-03-12": {"doc": "X", "title": "A Latin Cross-Word Puzzle", "page": 3},
        "STHA/1939-03-26": {"doc": "Y", "title": "Crossword", "page": 9}}
gd.preview_grid = lambda jpeg: jpeg in ("rec9%2F", "rec11%2F")
e = gd.lookup("STHA", sunday, lv, docs=near)
check("a Latin puzzle's page has a grid too: another page's is taken", (11, "page preview"), (e["page"], e["how"]))
check("a week whose pick was not the puzzle names no page", [9], gd.near_pages("STHA", sunday, near))
saturday = D(1930, 1, 4)
sv = Previews({saturday: issue([("Children's Crossword Puzzle No. 43", 7, 1)] + [("News", p, 1) for p in range(1, 21)], 20)})
gd.preview_grid = lambda jpeg: jpeg in ("rec7%2F", "rec16%2F")
e = gd.lookup("TGRH", saturday, sv, docs={"TGRH/1930-01-03": {"doc": "X", "title": "Today's Crossword Puzzle No. 1,331", "page": 17},
                                          "TGRH/1930-01-11": {"doc": "Y", "title": "Children's Crossword Puzzle No. 44", "page": 7}})
check("the Telegraph's children's puzzle: the main one looked for round that week's page", (16, "page preview", ["rec17%2F", "rec16%2F"]),
      (e["page"], e["how"], sv.looked))
ft = D(1968, 1, 17)
fv = Previews({ft: issue([("News", p, 1) for p in range(1, 21)], 20)})
guess = {"doc": "Z", "title": "Crossword", "how": "page guess", "page": 16, "gridless": True, "others": [{"page": 14}]}
gd.preview_grid = lambda jpeg: jpeg in ("rec13%2F", "rec16%2F")
e = gd.lookup("FTHA", ft, fv, docs={"FTHA/1968-01-17": guess, "FTHA/1968-01-10": {"doc": "X", "title": "Crossword", "page": 16}})
check("a guess whose page held no grid is stale, and its pages are not looked at again", (True, 13, False),
      (gd.stale("FTHA", {**guess, "matcher": gd.MATCHER["FTHA"]}), e["page"], bool({"rec16%2F", "rec14%2F"} & set(fv.looked))))
gd.preview_grid = lambda jpeg: False
e = gd.lookup("STHA", sunday, lv, docs=near)
check("nothing better: the contents' title after all, marked", ("A Latin Cross-Word Puzzle", 9, True), (e["title"], e["page"], e["alone"]))
gd.preview_grid = saved_grid
check("a Sunday Times cryptic is not looked for on its Mephisto's page", [30, 29],
      gd.preview_pages("STHA", D(1970, 6, 7), 30, {"STHA/1970-05-31": {"doc": "X", "page": 30}, "STHA/mephisto/1970-06-07": {"doc": "M", "page": 28}})[:2])
check("the Listener's, Jumbo's and Prize's rows and the Times' own cryptic are previewed, another paper's Jumbo not",
      (True, True, True, True, True, False),
      (gd.previewed("LSNR", D(1950, 1, 5)), gd.previewed("TTDA", D(1999, 6, 5), "listener"), gd.previewed("TTDA", D(1999, 6, 5)),
       gd.previewed("TTDA", D(1999, 6, 5), "jumbo"), gd.previewed("INDA", D(1999, 6, 6), "inda-prize"),
       gd.previewed("STHA", D(1999, 6, 6), "jumbo")))
weekend = issue([("Games", 200, 1), ("Chess", 83, 1), ("Bridge", 83, 1), ("Concise Jumbo", 201, 1), ("News", 1, 1)], 260)
pages = gd.jumbo_pages(list(gd.articles(weekend["originalDocument"]["articleTableOfContents"])), 260, D(2006, 4, 1),
                       {"TTDA/jumbo/2006-03-25": {"doc": "X", "title": "Jumbo Crossword 600", "page": 150}})
check("an unlisted Jumbo: the Games page, the puzzle columns, the next page, the neighbouring Saturday's",
      ([200, 83, 84, 150], False), (pages[:4], 201 in pages))
check("no page is guessed for the Times", None, gd.page_guess("TTDA", D(1964, 2, 26), [back], {}))
check("nor for a Sunday", None, gd.page_guess("TGRH", D(1964, 2, 23), [back], {}))

sat = issue([("Football", 30, 1), ("The Saturday Times", 31, 1), ("No Title", 31, 1), ("Weather", 32, 1),
             ("The Saturday Times", 32, 1), ("Cricket", 32, 1)], 40)
arts = list(gd.articles(sat["originalDocument"]["articleTableOfContents"]))
check("near pages: nearest found Saturdays", [32, 31], gd.near_pages("TTDA", D(2000, 2, 5), {
    "TTDA/2000-02-12": {"doc": "X", "page": 32}, "TTDA/2000-01-29": {"doc": "Y", "page": 32},
    "TTDA/2000-02-19": {"doc": "Z", "page": 31}, "TTDA/2000-02-26": {"why": "miss"}}))
check("candidates: the nearest page's bare title first, at most 3", ["The Saturday Times", "Weather", "Cricket"],
      [a["docTitle"] for a in gd.text_candidates(arts, [32, 31])])
check("a crossword-titled article the matcher rejects is read first", "Jumbo crossword winners",
      gd.text_candidates(arts + [{"docId": "J", "docTitle": "Jumbo crossword winners", "startingPage": 30, "pageCount": 1}],
                         [32, 31])[0]["docTitle"])
check("with no neighbour page, bare titles anywhere", ["The Saturday Times", "No Title", "The Saturday Times"],
      [a["docTitle"] for a in gd.text_candidates(arts, [])])

class TextGale(FakeGale):
    def __init__(self, days, texts):
        super().__init__(days)
        self.texts, self.viewed = texts, []
    def get(self, prod, url):
        doc = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))["id"].split("|")[1]
        self.viewed.append(doc)
        return self.texts.get(doc, '"fullTexts":["Football"]')
    def preview(self, prod, record):  # no page of these issues shows a grid
        return b""

day = D(2000, 2, 5)
docs = {"TTDA/2000-02-12": {"doc": "X", "page": 32}}
found = next(a["docId"] for a in arts if a["startingPage"] == 32 and a["docTitle"] == "The Saturday Times")
saved_grid, gd.preview_grid = gd.preview_grid, lambda jpeg: False
g = TextGale({day: sat}, {found: fixture})
e = gd.lookup("TTDA", day, g, docs=docs)
check("text search finds the page", (found, 32, "text search", ["rec32%2F"]), (e.get("doc"), e.get("page"), e.get("how"), e.get("records")))
check("the cap and the page order bound the lookups", True, len(g.viewed) <= gd.TEXT_LOOKUPS and g.viewed[0] == found)
g = TextGale({day: sat}, {})
e = gd.lookup("TTDA", day, g, docs=docs)
check("no crossword text: a miss, after at most 3 lookups", ("no crossword in the issue's contents", True),
      (e.get("why"), len(g.viewed) == gd.TEXT_LOOKUPS))
g = TextGale({day: sat}, {found: fixture})
check("other papers do not read pages", True, "why" in gd.lookup("LSNR", day, g, docs=docs) and not g.viewed)
g = TextGale({day: times}, {})
gd.lookup("TTDA", day, g, docs=docs)
check("titled crossword needs no lookups", [], g.viewed)
check("Times matcher moved so earlier misses are asked again", True,
      gd.stale("TTDA", {"why": "no crossword in the issue's contents", "matcher": 7}))
gd.preview_grid = saved_grid

# Gale's calendar lists an issue under another's date (TTDA 1935-05): the page
# images name the true day, and a day gets its true issue, never another's.
check("image names carry a date", [D(1935, 5, 25), D(1985, 3, 12), D(1990, 5, 8), None],
      [gd.image_day(n) for n in ("0FFO-1935-MAY25-005", "TGRH-1985-0312-0001", "FTDA-1990-0508-0040", "page5")])
real = {D(1935, 5, d): n for d, n in [(13, 47062), (14, 47063), (15, 47064), (16, 47065), (17, 47066), (18, 47067),
                                      (20, 47068), (21, 47069), (22, 47070), (23, 47071), (24, 47072), (25, 47073),
                                      (27, 47074), (28, 47075)]}
# true date: the date Gale's calendar lists it under (05-14's issue is listed under 05-27, and so on)
listed_under = {D(1935, 5, 14): D(1935, 5, 27), D(1935, 5, 25): D(1935, 5, 14), D(1935, 5, 27): D(1935, 5, 25)}
by_listed = {listed_under.get(d, d): d for d in real}   # listed date: the true date of the issue under it

class MonthGale(gd.Gale):
    def __init__(self):
        super().__init__(pace=0)
        self.asked = []
    def get(self, prod, url, xhr=False):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        if "issuesForMonth" in url:
            return json.dumps({f"1{d:%Y%m%d}": [{"mcode": "0FFO", "date": f"1{d:%Y%m%d}", "volume": "",
                                                  "issueNumber": str(real[t])}] for d, t in by_listed.items()})
        self.asked.append(q["issueDate"])
        t = by_listed[datetime.datetime.strptime(q["issueDate"][1:], "%Y%m%d").date()]
        assert q["issueNumber"] == str(real[t])
        return "var dviResponse = " + json.dumps({"originalDocument": {"articleTableOfContents": []}, "pageDocuments": [
            {"pageNumber": p, "mediaRecordId": f"{t:%d}-rec{p}", "sourceRecordId": f"0FFO-1935-{t:%b%d}-{p:03}".upper()} for p in (1, 2, 3)]}) + ";\n"

g = MonthGale()
got = {d: [(i["issueNumber"], g.issue("TTDA", i)["pageDocuments"][0]["mediaRecordId"]) for i in g.issues("TTDA", d)]
       for d in (D(1935, 5, 14), D(1935, 5, 25), D(1935, 5, 27), D(1935, 5, 13))}
check("each day gets the issue whose images name it", {d: [(str(real[d]), f"{d:%d}-rec1")] for d in got}, got)
check("three misdated issues found, by listed and true date",
      [("19350514", "19350525"), ("19350525", "19350527"), ("19350527", "19350514")],
      sorted((m["listed"], m["true"]) for m in g.misdated))

class BlankMonth(gd.Gale):
    def __init__(self, body):
        super().__init__(pace=0)
        self.body = body
    def get(self, prod, url, xhr=False):
        return self.body

for body in ("", "\n\n\n\n\n\n", " \r\n "):
    check(f"blank month body {body!r} is an empty month", {}, BlankMonth(body).month("TTDA", D(1935, 5, 14)))
try:
    BlankMonth("<html>login</html>").month("TTDA", D(1935, 5, 14))
    check("an HTML body is not an empty month", "raises", "returned")
except json.JSONDecodeError:
    pass

# The TLS indexes some crossword pages under the paper's name: found by the heading in their text.
class TlsPages:
    def get(self, prod, url, xhr=False):
        text = "TLS Crossword 618 ACROSS" if "IF0000001001" in url else "The winner of Crossword 614"
        return '"fullTexts":' + json.dumps([text])

tls = issue([("The Times Literary Supplement", 2, 1), ("The Times Literary Supplement", 35, 1),
             ("Author, Author", 35, 1)], 36)
e = gd.text_entry("TLSH", D(2005, 9, 23), [tls], TlsPages(), {})
check("an unnamed TLS page is found by its heading", ("TLS Crossword 618", 35), e and (e["title"], e["page"]))
check("a misspelt TLS title is the crossword", 0, gd.crossword("TLSH", ["T.L.S. Croosword 222"]))
check("a TLS find of matcher 2 stands, its miss is looked up again", (False, True),
      (gd.stale("TLSH", {"doc": "X", "matcher": 2}), gd.stale("TLSH", {"why": gd.NO_CROSSWORD, "matcher": 2})))

# A Jumbo's and a Prize's grid are told from a page's other grids by their size, and from a solution by their blanks.
import gale_grids
from PIL import Image, ImageDraw


def page(side, filled=False, cell=30):
    img = Image.new("L", (1500, 2100), 255)
    draw = ImageDraw.Draw(img)
    for y in range(side):
        for x in range(side):
            box = (100 + x * cell, 900 + y * cell, 100 + (x + 1) * cell, 900 + (y + 1) * cell)
            draw.rectangle(box, fill=0 if x % 2 and y % 2 else 255, outline=0, width=2)
            if filled and not (x % 2 and y % 2):
                draw.rectangle((box[0] + 10, box[1] + 8, box[2] - 10, box[3] - 8), fill=0)
    return img


check("a blank grid of the Jumbo's size", [True, False, False],
      [gale_grids.blank_grid(i, gale_grids.JUMBO_SIDES, gale_grids.JUMBO_LEAST) for i in (page(23), page(23, True), page(13, cell=40))])
check("a blank grid of the Prize's size", [True, False],
      [gale_grids.blank_grid(i, gale_grids.PRIZE_SIDES, gale_grids.PRIZE_LEAST) for i in (page(15), page(13))])

# A page asked for is that page, though the contents name the daily crossword on another
# (TTDA 1996-12-21: page 59 brought page 20); when it is the one held, the crossword named elsewhere comes.
ASKED = {"originalDocument": {"articleTableOfContents": [
    {"docId": "IF0502196680", "docTitle": "The Times Crossword No 20,357", "startingPage": 20},
    {"docId": "IF0502196949", "docTitle": "Christmas Chess Quiz", "startingPage": 59}]},
    "pageDocuments": [{"pageNumber": p, "mediaRecordId": f"r{p}"} for p in (20, 59)]}
XMAS = datetime.date(1996, 12, 21)
check("a page asked for, by what is held", [59, 20, 59],
      [gd.asked_page("TTDA", XMAS, [ASKED], 59, docs)["page"] for docs in (
          {}, {"TTDA/1996-12-21": {"doc": "IF0502196949", "records": ["r59"], "page": 59}},
          {"TTDA/1996-12-21": {"doc": "IF0502196000", "records": ["r7"], "page": 7}})])

print(f"{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
