#!/usr/bin/env python3
# tools/damaged_print.py: a clue with a letter or two the print lost is filed with a mark for each, says so, and shows a restored
# letter as restored alone; a clue that lost a word is refused, and no hint quotes a lost letter as printed.
import sys

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import annotate_check
import clue_cutoff
import damaged_print as dp
import definitions
import file_typed_pages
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

sys.exit(1 if fails else 0)
