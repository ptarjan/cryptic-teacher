#!/usr/bin/env python3
# A damaged OCR clue may be restored from a web page, by code, never the model's word: the printedClue's
# evidence "Web page: <url>" is fetched when the row is filed, the clue must be on the page whole (or the
# words it changes quoted beside ours), the page must hold the answer, and our copy must read as a damaged
# copy of the clue. The proof is written into the row, which the validator rechecks offline.
# (burn sessions of 12-20: times-23849 4-down, times-23665 16-down, times-23825 21-down, a 'velocity' read
# 'veto'; each cited a clue database or a blog, and the check refused the words as a reword.)
#
#     python3 tests/test_web_clue_proof.py
import json
import shutil
import tempfile
from pathlib import Path
import _path  # puts tools/ on sys.path
import annotate_check as AC
import fetch_puzzle as F
import validate_annotations as V
import web_clue_proof as W
from groups import entry_id

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

def no_sleep(_s):
    pass

def listing(*clues, answer="SING"):
    """A clue database's page for `answer`: its similar clues, one list item each."""
    return (f"<html><head><title>{answer} - clue answers</title><script>var x='CELEBRATE';</script></head><body>"
            f"<h1>Crossword clues for {answer}</h1><ul>" + "".join(f"<li><a href='/x'>{c}</a></li>" for c in clues)
            + "</ul></body></html>")

def get_of(markup):
    return lambda url: markup

URL = "https://clues.example.com/amp/crossword-clue/SING"

print("a listing that holds the whole clue proves it, in its own words")
held, whole = "Celebrate tennis match the", "Celebrate tennis match the French lost"
page = listing("SPILL THE BEANS", "CELEBRATE TENNIS MATCH THE FRENCH LOST", "UTTER MELODIOUS SOUNDS")
ev, why = W.evidence(URL, held, whole, "SING", get=get_of(page), sleep=no_sleep)
check("accepted", why is None and ev == f"Web page: {URL} prints: CELEBRATE TENNIS MATCH THE FRENCH LOST")
check("the row's proof is rechecked from the row alone", W.proof_problems(held, whole, ev) == [])
check("and the validator reads it as a page read", V.web_page_read(held, whole, ev))
check("a count after the clue does not matter", V.web_page_read(held, whole + " (4)", ev))

print("a page that is not for this answer proves nothing")
ev, why = W.evidence(URL, held, whole, "SING", get=get_of(listing("CELEBRATE TENNIS MATCH THE FRENCH LOST", answer="SLOW")),
                     sleep=no_sleep)
check("the answer is not on it", ev is None and "does not hold the answer SING" in why)
ev, why = W.evidence(URL, held, whole, "SING", get=get_of(listing("CELEBRATE TENNIS MATCH THE FRENCH LOST", answer="SINGER")),
                     sleep=no_sleep)
check("a longer word holding the answer is not the answer", ev is None and "does not hold the answer" in why)

print("a page that lacks the clue proves nothing, and is asked again only a few times")
asked = []
def counting(url):
    asked.append(url)
    return listing("SPILL THE BEANS", "WARBLE DURING CLASS IN GERMAN")
ev, why = W.evidence(URL, held, whole, "SING", get=counting, sleep=no_sleep)
check("refused, naming the page", ev is None and URL in why and "not the clue" in why)
check(f"asked {W.TRIES} times, no more", len(asked) == W.TRIES)
pages = iter([listing("SPILL THE BEANS"), listing("CELEBRATE TENNIS MATCH THE FRENCH LOST")])
ev, why = W.evidence(URL, held, whole, "SING", get=lambda u: next(pages), sleep=no_sleep)
check("a listing that shows other clues first holds ours on a later fetch", why is None and "FRENCH LOST" in ev)
def refuses(url):
    raise OSError("HTTP Error 401: Unauthorized")
ev, why = W.evidence(URL, held, whole, "SING", get=refuses, sleep=no_sleep)
check("a page that refuses code cannot be cited", ev is None and "could not be fetched" in why)
ev, why = W.evidence("file:///etc/passwd", held, whole, "SING", get=None, sleep=no_sleep)
check("only a web address is fetched", ev is None and "could not be fetched" in why)

print("a reworded clue is no proof: our copy must be a damaged copy of what the page prints")
other = "Celebrate society does with gin cocktail"
ev, why = W.evidence(URL, held, other, "SING", get=get_of(listing(other.upper())), sleep=no_sleep)
check("another clue for the answer is refused", ev is None and "damaged copy" in why)
check("the row is refused offline too", W.proof_problems(held, other, f"Web page: {URL} prints: {other.upper()}") != [])
ev, why = W.evidence(URL, held, "Celebrate tennis match the French lost it", "SING", get=get_of(page), sleep=no_sleep)
check("a clue the proposed words reword from the page's is refused", ev is None)
check("a model's own words under a page's name are refused offline",
      not V.web_page_read(held, whole, f"Web page: {URL} prints: SPILL THE BEANS"))
check("an evidence without a url is refused offline", not V.web_page_read(held, whole, "Web page: "))
check("a held clue of one word is no copy", not W.fits("Celebrate", whole))
check("a word read for another ('veto' for 'velocity') is a misread", W.fits(
    "Unexplained changes in veto a good sign", "Unexplained changes in velocity a good sign"))
check("two words of seven read as others still fit", W.fits(
    "Unexplained changes in veto a good sign", "Unexplained alterations in velocity a good sign"))
check("three do not", not W.fits("Unexplained changes in veto a good sign", "Unexplained alterations in velocity a bad sign"))
check("two of six do not", not W.fits("Unexplained changes in veto a sign", "Unexplained alterations in velocity a sign"))
check("words kept out of order are no damaged copy", not W.fits("the match tennis Celebrate", whole))
check("a cut-short word and a missing 'to' fit", W.fits("Carbon material, as alternat charcoal",
                                                         "Carbon material, as alternative to charcoal"))
check("a word run into its neighbour fits", W.fits("Deliver reformedsinner", "O deliver reformed sinner"))

print("a blog that quotes only the fodder proves the change when a word of ours stands each side")
served, printed = "Lift load of Vietnam shirts, fake", "Lift load of Vietnam war T-shirts, fake"
blog = ("<table><tr><td>16</td><td>STRAW MAN &#8211; nicely hidden reversed in &#8220;VietNAM WAR T-Shirts&#8221;. "
        "How do setters find these phrases?</td></tr></table>")
ev, why = W.evidence("https://blog.example.com/times-23665", served, printed, "STRAW MAN", get=get_of(blog), sleep=no_sleep)
check("the words the change touches are quoted, with our words beside", why is None and ev.endswith("prints: VietNAM WAR T-Shirts"))
check("and so recheck offline", V.web_page_read(served, printed, ev))
quoted_less = blog.replace("VietNAM WAR T-Shirts", "T-Shirts")
ev, why = W.evidence("https://blog.example.com/times-23665", served, printed, "STRAW MAN", get=get_of(quoted_less), sleep=no_sleep)
check("a quote that leaves out words the change adds is no proof", ev is None)
tail = "Celebrate tennis match the French lost"
ev, why = W.evidence("https://blog.example.com/x", held, tail, "SING", get=get_of("<p>SING: the French lost, as the blog says. French lost.</p>"),
                     sleep=no_sleep)
check("a clue cut short at its end cannot be proved by a quote", ev is None)
midway = W.page_lines("<p>I read the clue as Celebrate tennis match the French lost, which is odd. SING.</p>")
check("a quote mid-sentence is not the clue whole", W.find(midway, "SING", held, whole) is None)

print("a filed row: the check fetches the page and writes the proof into the row")
tmp = Path(tempfile.mkdtemp())
try:
    data = tmp / "data"
    data.mkdir()
    for name in ("source_clue_wrong",):
        if AC.sharded_table.sharded(name):
            shutil.copytree(AC.DATA / name, data / name)
        else:
            shutil.copy(AC.DATA / f"{name}.json", data / f"{name}.json")
    src = F.puzzle_paths.find("times-18749")
    path = tmp / src.name
    shutil.copy(src, path)
    puzzle = F.read_puzzle_file(path)
    a = entry_id(puzzle["entries"][0])
    shown = puzzle["entries"][0]["clue"]["text"]
    answer = puzzle["entries"][0]["solution"]
    fuller = shown + " zebra quokka wombat"
    pending = AC.default_input(path)

    def attempt(markup, why_text="Web page: " + URL):
        pending.write_text(json.dumps({a: {"def": "d", "printedClue": [fuller, why_text]}}))
        return AC.file_rows(path, pending, data, page_get=get_of(markup))

    filed, err = attempt(listing("NOTHING LIKE IT", answer=answer))
    check("a page lacking the clue stops the filing, naming the way out", filed == [] and err and
          "not proved by the web page" in err and "Withhold the clue now" in err)
    filed, err = attempt(listing(fuller.upper(), answer="XXXXX"))
    check("a page for another answer stops it", filed == [] and err and "does not hold the answer" in err)
    reworded = shown + " zebra quokka giraffe"
    filed, err = attempt(listing(reworded.upper(), answer=answer))
    check("a page whose clue words differ stops it", filed == [] and err and "not proved" in err)
    check("nothing was filed by the refusals", not AC.sharded_table.load("source_clue_wrong", data).get(f"times-18749/{a}"))
    filed, err = attempt(listing("OTHER CLUE", fuller.upper(), answer=answer))
    row = AC.sharded_table.load("source_clue_wrong", data).get(f"times-18749/{a}")
    check("the page that holds the clue files it", err is None and filed == [f"printedClue {a}"])
    check("the row keeps the clue as shown, the clue, and the proof", row and row[0] == shown and row[1] == fuller
          and row[2].startswith(f"Web page: {URL} prints: ") and W.key(fuller) in W.key(row[2]))
    check("a row read off the page is no misread to hold to the limit", V.web_page_read(*row))
    pending.write_text(json.dumps({a: {"def": "d", "printedClue": [fuller, row[2]]}}))
    filed, err = AC.file_rows(path, pending, data, page_get=refuses)
    check("a row sent again with its proof is not fetched again", err is None and filed == [f"printedClue {a}"])
    pending.write_text(json.dumps({a: {"def": "d", "printedClue": [fuller, "OCR misread: the feed reads words the page lacks"]}}))
    filed, err = AC.file_rows(path, pending, data, page_get=get_of(""))
    check("the same words under a misread's name are still refused, with the web page route named",
          filed == [] and err and "changes more than" in err and "Web page: " in err)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
raise SystemExit(1 if fails else 0)
