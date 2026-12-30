#!/usr/bin/env python3
# Findings read off clues two annotation runs filed differently
# (tools/lesson_checks.py): a double definition that hides the answer, and an
# answer with an apostrophe or accent filed without its spelling.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import lesson_checks as L
import validate_annotations as v
from _check import want_got_args as check, fails

DD = {"definitions": [{"text": "a", "at": 0}, {"text": "b", "at": 2}]}
check("an anagram of whole clue words filed as a double definition",
      "anagram", L.dd_misses_wordplay(DD, "Strip, broken piles do", "DESPOIL"))
check("an anagram with no indicator among the other clue words is a bonus, not a miss", None,
      L.dd_misses_wordplay(DD, "Strip, like piles do", "DESPOIL"))
check("a word hidden across clue words", "hidden", L.dd_misses_wordplay(DD, "Lift off is no longer early", "REAR"))
check("a word hidden backwards", "hidden", L.dd_misses_wordplay(DD, "Is pinching more than just a dram", "NIPS"))
check("a run over every word of the clue has no word to signal it (times-18223 ELLIS)", None,
      L.dd_misses_wordplay(DD, "Bell island?", "ELLIS"))
check("one more word, and the hidden word is flagged again", "hidden", L.dd_misses_wordplay(DD, "Some bell island?", "ELLIS"))
check("a hidden word inside one clue word is chance", None, L.dd_misses_wordplay(DD, "One who is offering", "RING"))
check("the answer as a whole clue word is the definition", None, L.dd_misses_wordplay(DD, "Good news", "GOOD"))
check("a parsed clue is not a double definition", None, L.dd_misses_wordplay(
    {**DD, "wordplay": {"op": "charade", "parts": []}}, "Strip, broken piles do", "DESPOIL"))
check("one definition is not a double definition", None, L.dd_misses_wordplay(
    {"definitions": [{"text": "a"}]}, "Strip, broken piles do", "DESPOIL"))
# The collapsed double definitions of the study (ANUS from MEAN MUSE less MEME, AVE from
# AVERAGE less RAGE, SEEMED from SEE + MED, TARANDS from TARS round AND) hide nothing the
# clue's letters show, so these checks leave them alone.
check("a real double definition is left alone", None, L.dd_misses_wordplay(
    DD, "Appeared to be what you can do on Riviera", "SEEMED"))

prose = lambda text: {"explanation": {"walkthrough": text}}
check("a missing accent the prose writes (FLANEUR, once filed with its spelling)", "FLÂNEUR",
      L.spelling_unsaid(prose("A flâneur is an idle man-about-town"), "FLANEUR"))
check("the same answer with its spelling is fine", None, L.spelling_unsaid(
    {**prose("A flâneur is an idle man-about-town"), "spelling": "FLÂNEUR"}, "FLANEUR"))
check("an answer another annotation spelled with an apostrophe", "GET SOMEONE'S GOAT",
      L.spelling_unsaid(prose("to annoy someone"), "GETSOMEONESGOAT", "3,7,4"))
check("an apostrophe spelling in the prose of a phrase", "TEACHER'S PET",
      L.spelling_unsaid(prose("a teacher's pet is the favourite"), "TEACHERSPET", "8,3"))
check("a pun in the prose (she'd for SHED) is not a spelling", None,
      L.spelling_unsaid(prose("she'd sounds like shed"), "SHED", "4"))
check("a phrase that counts more words than the enumeration is not one", None,
      L.spelling_unsaid(prose("I'm port"), "IMPORT", "6"))
check("a known two-word spelling is not wanted by a one-word enumeration", None,
      L.spelling_unsaid(prose("a plain word"), "IMPATIENT", "9"))
check("a plain word is not asked for the apostrophe of another word with its letters (listener-1124 SNAILS)", None,
      L.spelling_unsaid(prose("Helicidae are land snails"), "SNAILS", "6"))
check("a quoted plain word is not the oath", None, L.spelling_unsaid(prose("the word 'snails' is meant"), "SNAILS", "6"))
check("the oath is still asked for its apostrophe where the prose writes it", "'SNAILS",
      L.spelling_unsaid(prose("The old oath ’snails is short for God's nails"), "SNAILS", "6"))
check("a contraction whose letters are no plain word is asked for it whatever the prose says", "WASN'T",
      L.spelling_unsaid(prose("a plain word"), "WASNT", "5"))
check("an accent is asked for whatever the prose says", "FLÂNEUR", L.spelling_unsaid(prose("an idler"), "FLANEUR", "7"))
check("the known spellings that share their letters with a plain word",
      ["BUTCHER'S", "'SNAILS", "WE'RE"], [s for s in ("BUTCHER'S", "'SNAILS", "WE'RE", "DON'T", "O'CLOCK", "BULL'S-EYE",
                                                        "TEACHER'S PET", "FLÂNEUR") if L.two_words(s)])
check("an unaccented answer with nothing to say is fine", None, L.spelling_unsaid(prose("a plain word"), "PLAIN"))

spellings = L.known_spellings()
check("the spelling list is keyed by the letters of its values", [],
      [k for k, s in spellings.items() if L.letters(s) != k])
check("and holds only spellings with a mark", [], [s for s in spellings.values() if s.isascii() and "'" not in s])

for field in ("wordplay.ddMissesWordplay", "spelling.unsaid"):
    check(f"{field} is a ratchet field", True, field in v.BACKLOG_MARKERS)
held = {"clue": {"text": "Strip, broken piles do", "enumeration": "7"}, "solution": "DESPOIL"}
warn = v.lesson_warnings("1A", DD, held)
check("the validator warns of a double definition that hides its answer", 1, len(warn))
check("the ratchet refuses one more than a puzzle is allowed", 1, len(v.backlog_errors("x-1", warn, {"wordplay.ddMissesWordplay": {}})))
check("and allows what it has", 0, len(v.backlog_errors("x-1", warn, {"wordplay.ddMissesWordplay": {"x-1": 1}})))
# Restoring a lost word break (tools/repair_fetched.restore_word_breaks) can make an
# annotated apostrophe answer count as said-but-unspelt: the restore writes the spelling.
import repair_fetched as R
for solution, bare, now, spelling in (("KEEPONESSHIRTON", "15", "4,4,5,2", "KEEP ONE'S SHIRT ON"),
                                      ("BLOWONESTOP", "11", "4,4,3", "BLOW ONE'S TOP")):
    unsaid = {"id": "1a", "solution": solution, "clue": {"text": "x", "enumeration": bare},
              "annotation": {"definitions": []}}
    R.source_rows.lost_word_breaks = lambda puzzle, now=now: {"1a": now}
    R.puzzle_io.enumeration_separators = lambda entries: None
    R.entry_id = lambda e: e["id"]
    R.restore_word_breaks({"entries": [unsaid]})
    check(f"a restored break writes the spelling of {spelling}", spelling, unsaid["annotation"].get("spelling"))
raise SystemExit(len(fails))
