#!/usr/bin/env python3
# tools/damaged_print.py: a clue with letters the print lost is filed with a mark for each, says so, and shows a restored
# letter as restored alone; unrestored, more than two in a place or a whole word is refused; no hint quotes a lost letter as printed.
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import annotate_check
import clue_cutoff
import damaged_print as dp
import definitions
import file_typed_pages
import ocr_clues
import page_html
import puzzle_integrity
import puzzle_schema

GREEK = {"text": "\u03bc\u1fc6\u03bd\u03b9\u03bd \u1f04\u03b5\u25af\u03b4\u03b5 \u03b8\u03b5\u1f70", "enumeration": "4",
         "damaged": [{"lost": 1, "restored": "\u03b9", "from": "the line of verse it quotes"}]}
LATIN = {"text": "Every d\u25afg has his d\u25af\u25af, it's said", "damaged": [{"lost": 1}, {"lost": 2}]}


def puzzle(clue):
    return {"id": "made-1", "entries": [{"number": 1, "direction": "across", "clue": clue}]}


def refused(clue):
    flags = []
    puzzle_integrity.check_type_marks(puzzle(clue), flags)
    return "; ".join(why for *_, why in flags) + "; ".join(
        why for why in puzzle_schema.validate(puzzle_schema.order(puzzle(clue))) if "damaged" in why)


blot = {"text": "Stanza", "enumeration": "12", "countFrom": "grid", "damagedCount": "\u25af2"}
check("a damaged count its light's count fits", not dp.faults(puzzle(blot)))
check("a damaged count the count does not fit", dp.faults(puzzle({**blot, "enumeration": "7"})))
check("a damaged count shown as if printed by the paper", dp.faults(puzzle({k: v for k, v in blot.items() if k != "countFrom"})))
check("the page shows the damaged count", "(\u25af2)" in page_html.clue_html_text(blot) and "(12)" not in page_html.clue_html_text(blot))


# --- the clue ---
check("a clue in any alphabet may mark its lost letters", not refused(GREEK) and not refused(LATIN))
check("a mark with no record, and a record with no mark, are refused",
      "lists []" in refused({"text": "d\u25afg"}) and "marks []" in refused({**LATIN, "text": "Every dog"}))
for name, clue in (("a whole word", {"text": "Every \u25af\u25af has", "damaged": [{"lost": 2}]}),
                   ("a word of one letter", {"text": "\u25af dog", "damaged": [{"lost": 1}]}),
                   ("the word after an apostrophe", {"text": "l'\u25af\u25af noir", "damaged": [{"lost": 2}]})):
    check(f"{name} lost is refused", "whole word is lost" in refused(clue))
check("so are three letters in one place", "more than 2" in refused({"text": "ca\u25af\u25af\u25afle", "damaged": [{"lost": 3}]}))
check("a restored letter goes only with where it comes from, and has as many letters as are lost", all(
    why in refused({"text": "d\u25afg", "damaged": [{"lost": 1, **keys}]}) for why, keys in (
        ("go together", {"restored": "o"}), ("go together", {"from": "the proverb"}),
        ("is not 1 letters", {"restored": "oo", "from": "the proverb"}))))

# --- what the others read ---
NOT = [{"lost": 3, "restored": "not", "from": "the answer"}]
filed = "They do \u25af\u25af\u25af permit one"
for name, text, places, said, held in (
        ("a word on the page that the damaged clue lacks", "They do \u25af\u25af\u25af one", NOT, "They do {?} permit one", True),
        ("a word in it that a reader who marks no gap does not have", filed, NOT, "They do one", True),
        ("a word in it that lies under a reader's mark", filed, NOT, "They do {?} one", False),
        ("other letters read where it says they are lost", filed, NOT, "They do now permit one", True),
        ("letters read where nothing is restored", "d\u25afg", [{"lost": 1}], "dog", True),
        ("the same words", filed, NOT, "they do {?} permit one!", False),
        ("the letters restored, read by another", filed, NOT, "They do not permit one", False),
        ("a reader who sees less", filed, NOT, "They {?} per{?} one", False),
        ("the same marks", filed, NOT, filed, False)):
    check(f"{name}: {'held' if held else 'no difference'}", bool(dp.read_otherwise(text, places, {"look": said})) == held)

# --- the typing ---
rows = {"1-across": [{"lost": 1}, {"lost": 2}]}
typed = "Every d{?}g has his d[?], it's said"
check("two rows that count the lost letters turn the readers' {?}s into marks", dp.marked(typed, rows["1-across"]) == LATIN["text"])
check("rows of another number of places leave them unread", dp.marked(typed, [{"lost": 1}]) == typed)
clues, _, _, lines = file_typed_pages.settled({r: {"1-across": (dp.marked(typed, rows["1-across"]), "3")} for r in ("a", "b")})
check("so marked, the clue stands on its two readers", not lines and clues["1-across"] == (LATIN["text"], "3"))
check("and with no rows it is held", file_typed_pages.settled({r: {"1-across": (typed, "3")} for r in ("a", "b")})[3])
laid = puzzle({"text": LATIN["text"]})
check("the rows go on the clue", dp.lay(laid, rows) is None and laid["entries"][0]["clue"] == LATIN)
check("a page is held where they do not fit its words, or name no light", all(
    str(dp.lay(puzzle({"text": "Every d\u25afg"}), said)).startswith("held: the damage told of") for said in (rows, {"2-down": [{"lost": 1}]})))
check("or where a word is lost whole", "whole word" in str(dp.lay(puzzle({"text": "Every \u25af"}), {"1-across": [{"lost": 1}]})))

# --- the hint ---
hint = dp.hint_faults
check("a hint quotes the marks", not hint(LATIN, {"definitions": [{"text": "d\u25afg"}], "explanation": {"definitionFit": "A 'd\u25afg' is a pet."}}))
check("one that quotes the lost letter is refused", all("lost" in str(hint(clue, ann)) for clue, ann in (
    (LATIN, {"definitions": [{"text": "Every dog"}]}), (LATIN, {"wordplay": {"parts": [{"words": "Dog", "gives": "CUR"}]}}),
    (LATIN, {"explanation": {"definitionFit": "The word 'dog' is a pet."}}),
    (GREEK, {"blocks": [{"text": "\u03b8\u03b5\u1f70", "note": "\u1f04\u03b5\u03b9\u03b4\u03b5 is sing"}]}))))
check("one that says the letter is restored is not", not hint(LATIN, {"explanation": {"definitionFit": "With its lost letter restored, 'dog'."}}))
check("nor plain English that happens to fit, nor the answer", not hint(LATIN, {"answer": "DOG", "explanation": {"definitionFit": "A dog is a pet."}}))
check("a clue with no damage is asked nothing", not hint({"text": "Every dog"}, {"definitions": [{"text": "Every dog"}]}))

# --- the queue ---
check("the damage is no garble of ours", clue_cutoff.clue_why("He put the st\u25afne on his fr\u25afend", "5", ocr=True) is None
      and clue_cutoff.clue_why("He put the st ne on his fr end", "5", ocr=True))
check("and no page is asked for it", clue_cutoff.blames_text("a letter of the clue is lost", "Every dog")
      and not clue_cutoff.blames_text("a letter of the clue is lost", LATIN["text"]))
check("a run is told of it, and what is restored from where", "do not withhold" in dp.told(LATIN) and "the line of verse" in dp.told(GREEK)
      and dp.told({"text": "Every dog"}) is None and annotate_check.damaged_print is dp)

# --- the clue changed, and shown ---
entry = {"clue": {**LATIN}}
definitions.set_clue_text(entry, "Every dog has his day, it's said")
check("words found in another print take the record off", "damaged" not in entry["clue"])
entry = {"clue": {**LATIN}}
definitions.set_clue_text(entry, LATIN["text"].replace("Every", "Each"))
check("words mended elsewhere keep it", entry["clue"]["damaged"] == LATIN["damaged"])
check("the puzzle's page says the print is damaged and gives no restored letter as printed",
      "print damaged" in page_html.clue_html_text(GREEK) and "restored" not in page_html.clue_html_text(GREEK))

# --- words lost whole, or more than two letters, and restored ---
def back(word):
    """The damaged place of `word`, restored."""
    return {"lost": len(word), "restored": word, "from": "the answer and its crossings"}


def gone(n):
    return "\u25af" * n


one = {"text": f"He saw {gone(8)} in the park", "damaged": [back("sleeping")]}
two = {"text": f"the {gone(3)} {gone(5)} dog", "damaged": [back("old"), back("black")]}
part = {"text": f"ca{gone(3)}le", "damaged": [back("ndl")]}
check("a restored place may be a whole word, two in a row, or over two letters",
      not refused(one) and not refused(two) and not refused(part))
check("unrestored places keep their limits beside restored ones",
      "whole word is lost" in refused({**two, "damaged": [back("old"), {"lost": 5}]})
      and "more than 2" in refused({**part, "damaged": [{"lost": 3}]}))
check("restored letters are letters, as many as are lost: no apostrophe, hyphen or figure", all(
    "is not 4 letters" in refused({"text": f"The {gone(4)} bone", "damaged": [{**back("dogs"), "restored": odd}]})
    for odd in ("dog's", "d-og", "1980", "dog")))
check("an apostrophe stays in the text, between two places",
      not refused({"text": f"The {gone(3)}'{gone(1)} bone", "damaged": [back("dog"), back("s")]}))

# a small paper's page: two readers' rows, their {?} for each whole word
places = two["damaged"]
with tempfile.TemporaryDirectory() as tmp:
    sheet = Path(tmp) / "shape.tsv"
    row = f"times-1\tdamagedClues\t{json.dumps({'1-across': places})}\t"
    sheet.write_text(f"page\tattribute\tvalue\twho\n{row}a\n{row}b\n", encoding="utf-8")
    seen = file_typed_pages.seen_shapes(sheet)["times-1"]
    agreed = file_typed_pages.shape_values(seen)[0]["damagedClues"]
typed = dp.marked("the {?} {?} dog", agreed["1-across"])
clues, _, _, lines = file_typed_pages.settled({r: {"1-across": (typed, "3")} for r in ("a", "b")})
check("a times page's rows and {?}s settle whole lost words", not lines and clues["1-across"] == (two["text"], "3"))
laid = puzzle({"text": typed})
check("and lay them on the clue", dp.lay(laid, agreed) is None and laid["entries"][0]["clue"] == two)
check("one {?} for two words is left unread", dp.marked("the {?} dog", places) == "the {?} dog")
check("no mark is a word OCR made up", all(not ocr_clues.suspect(text) for text in (LATIN["text"], one["text"], two["text"])))
check("and no such page is asked for a better print", clue_cutoff.clue_why(one["text"], "8", ocr=True) is None)

check("a hint of a clue restored whole quotes its marks", not hint(one, {"definitions": [{"text": f"{gone(8)} in"}],
      "wordplay": {"parts": [{"words": gone(8), "gives": "SLEEPING"}]},
      "explanation": {"surface": "With the lost word restored, 'sleeping' is a dog's habit."}}))
check("never the restored word as printed", "lost" in str(hint(one, {"definitions": [{"text": "sleeping"}]}))
      and "lost" in str(hint(one, {"explanation": {"surface": "Read 'sleeping' as resting."}})))
check("another word of its length is no quote of it", not hint(one, {"explanation": {"surface": "'Homeward' is not here."}}))
check("a run is told the restored words, and how wordplay takes their letters",
      "'old' is restored" in dp.told(two) and "`gives`" in dp.told(two) and "`gives`" not in dp.told(LATIN))

# --- a page whose clues are a story has one text, and "story" names it (Listener 1137: "they ferri d to Fowey") ---
STORY = {"story": [{"lost": 1}, {"lost": 2}]}


def told_as_story(running=True, text="They ferri{?}d 1A to{?} 2D", said=STORY):
    page = {**puzzle({}), "offGrid": [{"clue": {"text": text}}], **({"runningClues": True} if running else {})}
    return dp.lay(page, said), page["offGrid"][0]["clue"]


check("a story's lost letters are marked in its one text", told_as_story() == (
    None, {"text": "They ferri\u25afd 1A to\u25af\u25af 2D", "damaged": STORY["story"]}))
check("on a page with a clue for each light `story` names nothing", str(told_as_story(False)[0]).startswith("held: the damage told of story"))
check("nor is a story with fewer typed gaps than told filed", str(told_as_story(text="They ferri{?}d 1A")[0]).startswith("held"))
check("nor one that lost a whole word", "whole word" in str(told_as_story(text="you {?} 1A", said={"story": [{"lost": 2}]})[0]))


sys.exit(1 if fails else 0)
