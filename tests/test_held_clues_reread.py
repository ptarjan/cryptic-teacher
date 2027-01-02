#!/usr/bin/env python3
# Does a reread keep the held clue text and count unless it corrects them?
#
#     python3 tests/test_held_clues_reread.py
#
# The 10-24 reread of two archive.org Financial Times 1981 editions laid
# neighbour-column words ("kind Peel of rubber", "Desk, musical instrument")
# and an l read as I ("Iosing interest", its "9" dropped) over held clues
# (ftcryptic-4624, -4642). keep_held_clues now holds a dropped count to the
# words' gate, and guard_held applies it to a reading decided elsewhere at
# write time. A held punctuation mend ("hus- , band" to "husband",
# ftcryptic-4184) still goes through mend_held. In memory and a temp dir,
# a fake HOME, no live ~/.cache.
import _path  # puts tools/ on sys.path
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="held_clues_reread_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import copy
import json
from pathlib import Path

import file_archive_org_puzzles as fa
from _check import detailed as check, fails


def entry(number, y, length, text, enum, solution=None):
    e = {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": length,
         "clue": {"text": text, "enumeration": enum}}
    if solution:
        e["solution"] = solution
    return e


def puzzle(entries, solutions):
    return {"id": "ftcryptic-9999", "number": 9999, "date": "1981-07-20",
            "dimensions": {"cols": 15, "rows": 15},
            "source": {"publisher": "Financial Times", "acquiredBy": fa.TOOL},
            "solutions": {"origin": solutions}, "entries": entries}


HELD = [("In this way rob another kind of rubber", "5", "SORBO"),
        ("Speed appearance by musical instrument", "5", "TEMPO"),
        ("Frightful father turned back losing interest", "9", "APPALLING"),
        ("Second boy attending to part of paper", "8", "BACKPAGE")]
NEW = ["In this way rob another kind Peel of rubber",
       "Speed appearance by Desk, musical instrument",
       "Frightful father turned back Iosing interest",
       "Second boy attending to part of paper"]


def held_puzzle():
    return puzzle([entry(i + 1, 2 * i, int(en), t, en) for i, (t, en, _) in enumerate(HELD)], "unsolved")


def new_puzzle(drop_count=True):
    es = [entry(i + 1, 2 * i, int(en), NEW[i], en, s) for i, (_, en, s) in enumerate(HELD)]
    if drop_count:
        del es[2]["clue"]["enumeration"]
    return puzzle(es, "published")


def clue(p, n):
    return next(e for e in p["entries"] if e["number"] == n)["clue"]


# The dropped count: the held words and "9" stand.
held, new = held_puzzle(), new_puzzle()
kept = fa.keep_held_clues(new, held)
check("neighbour words refused", clue(new, 1)["text"] == HELD[0][0] and clue(new, 2)["text"] == HELD[1][0], clue(new, 1))
check("l read as I refused, count kept", clue(new, 3) == {"text": HELD[2][0], "enumeration": "9"}, clue(new, 3))
check("answers stay", all(e["solution"] for e in new["entries"]))
check("kept lights named", set(kept) >= {"1-across", "2-across", "3-across"}, kept)

# A dropped count with words the reread corrects keeps the count and takes the words.
held, new = held_puzzle(), new_puzzle()
clue(held, 4)["text"] = "Second boy attending to part paper"
del clue(new, 4)["enumeration"]
fa.keep_held_clues(new, held)
check("corrected words taken with the held count", clue(new, 4) == {"text": "Second boy attending to part of paper",
                                                                     "enumeration": "8"}, clue(new, 4))

# The same at write time, for a reading decided elsewhere.
path = Path(TMP) / "ftcryptic-9999.json"
path.write_text(json.dumps(held_puzzle()))
new, verdict = new_puzzle(), {}
fa.guard_held(new, path, verdict)
check("guard_held restores held clues", [clue(new, n)["text"] for n in (1, 2, 3)] == [h[0] for h in HELD[:3]]
      and clue(new, 3)["enumeration"] == "9", clue(new, 3))
check("guard_held names them", bool(verdict.get("heldClues")), verdict)
new, verdict = new_puzzle(), {"mended": {"1-across": "x"}}
fa.guard_held(new, path, verdict)
check("a held file's own mend is not guarded", clue(new, 1)["text"] == NEW[0], clue(new, 1))

# A held FT fragment mend (ftcryptic-4184 "hus- , band" to "husband", 4186 "in-' side" to "inside") passes the
# same gate as corrected_clues' (ft_fragments_mended), so a reading that improves() the file keeps it.
for was, now, printed in [("Dealing tactfully with hus- , band getting older", "Dealing tactfully with husband getting older", ["hus-"]),
                          ("Sensational ancient city in-' side cover", "Sensational ancient city inside cover", [])]:
    held, new = held_puzzle(), new_puzzle(drop_count=False)
    clue(held, 4).update(text=was, enumeration="8", **({"asPrinted": printed} if printed else {}))
    clue(new, 4).update(text=now, enumeration="8")
    fa.keep_held_clues(new, held)
    check("hyphen mend kept: " + now, clue(new, 4)["text"] == now, clue(new, 4))

# ft_cut_restored (also corrected_clues' gate) no longer takes a capitalised neighbour word as restored text.
FT = "Financial Times"
check("ft_cut_restored refuses Peel", not fa.ft_cut_restored(FT, HELD[0][0], NEW[0]))
check("ft_cut_restored refuses Desk", not fa.ft_cut_restored(FT, HELD[1][0], NEW[1]))
check("ft_cut_restored still restores lost words",
      fa.ft_cut_restored(FT, "Intend one entering receive care", "Intend one entering asylum to receive care"))
check("ft_cut_restored still restores a cut word",
      fa.ft_cut_restored(FT, "Fool pickpockets ment", "Fool pickpockets with deferred payment"))
# ftcryptic-7408 28A: a line-broken "dormi-" read as "dorm" beside the whole word is no restored text.
check("ft_cut_restored refuses a fragment of its neighbour",
      not fa.ft_cut_restored(FT, "session in dormitory?", "session in dorm dormitory?"))
check("a pair the corpus prints is no fragment gain", not fa.fragment_gained("visits the theatre".split(), 1))

# times-1756: the held clues hold the neighbouring column's lines; the reread's clean clues replace them in a file the
# reread does not improve whole, and a last word cut at a line's end is whole again only in a file so joined.
GLUED = [("Why Jones, may be, standing order in is entertained", "Why Jones, may be, is entertained"),
         ("It sounds like the pledge the chessman way the country is governed", "It sounds like the way the country is governed"),
         ("Make a minute sub the pace (two words) division", "Make a minute subdivision"),
         ("Material for a top", "Material for a topcoat")]
OTHERS = ["Comply with a standing order in the Army", "Pledge the chessman way of it", "Sea dogs, who go the pace (two words)"]


def clued(texts):
    return {"id": "times-9999", "number": 9999, "source": {"publisher": "Times", "acquiredBy": fa.TOOL},
            "entries": [{"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 7,
                         "clue": {"text": t, "enumeration": "7"}} for n, t in enumerate(texts, 1)]}


now = clued([n for _, n in GLUED] + OTHERS)
mended = fa.glue_mended(clued([w for w, _ in GLUED] + OTHERS), now)
check("joined clues and a cut end are the reread's", mended == {f"{n}-across" for n in (1, 2, 3, 4)}, mended)
held = clued([GLUED[0][1], GLUED[1][1], GLUED[2][1], GLUED[3][0]] + OTHERS)
check("a lone cut end is not", not fa.glue_mended(held, now), fa.glue_mended(held, now))

# JOINED_HELD (times-2185 9a, times-796 1d, times-1569 25d): in a file read where print columns' rows were joined, a held clue
# takes the reread's only when it holds a run of words the reread lacks that another reread clue's letters hold (a cut word's
# half included), or itself fails what a new clue must pass. A held clue the reread merely reads differently stays.
JOINED_OLD = ["What one does in this establish to make Aunty ment",
              "The schoolboy thought it meant company without.",
              "The accent sticks to",
              "Dismiss in this establishment"]
JOINED_NEW = ["What one does to make Aunty jaunty",
              "The thought it meant company without.",
              "U words required, one",
              "Dismiss in this establishment"]
fa.JOINED_HELD.set(True)
try:
    got = fa.glue_mended(clued(JOINED_OLD), clued(JOINED_NEW))
finally:
    fa.JOINED_HELD.set(False)
check("a joined file's held clue with a neighbour's cut words takes the reread's", "1-across" in got, got)
check("a held clue the reread merely drops a word of stays", "2-across" not in got, got)
check("a held clue the reread replaces with another line stays", "3-across" not in got, got)
# CLAIMED_RUN: "in this establish" stands whole in 4 across's letters, so that one clue mends without the joined flag.
got = fa.glue_mended(clued(JOINED_OLD), clued(JOINED_NEW))
check("outside a joined file a run another clue claims is mended, the rest stay", got == {"1-across"}, got)
# A held light with no clue text (Times 1938-06-21's file) is no neighbour to compare with, and no crash.
blank = clued(JOINED_OLD)
blank["entries"][3]["clue"]["text"] = None
fa.JOINED_HELD.set(True)
try:
    got = fa.glue_mended(blank, clued(JOINED_NEW))
finally:
    fa.JOINED_HELD.set(False)
check("a held light with no clue text is passed over", "1-across" in got, got)

# GLUE_PIECES (times-2396, 2848, 2160, 2185): a read with no joinedRows mends a file with COLUMN_GLUE_FILE clues that hold other
# clues' words; a run two clues' lines made is covered by pieces; a run inside a replaced span is found; respacing is no run.
PIECES_OLD = ["Made by forward people", "Flying officer? people", "Purer meat (anag the bee.)", "Bear gone without the bee",
              "Talk nonsense that mice may get the sack", "Garment for she mice",
              "Aim at eminence in bun taken in by them the Church", "The nippers are taken in by them", "Drug in a bun",
              "An elk's transfer for the barrister nation", "Not enough cheese for the barrister",
              "Made by accountants (two words)"]
PIECES_NEW = ["Made by forward people", "Flying officer?", "Purer meat (anag.)", "Bear gone without the bee",
              "Talk nonsense that may get the sack", "Garment for she mice",
              "Aim at eminence in the Church", "The nippers are taken in by them", "Drug in a bun",
              "An elk's transformation", "Not enough cheese for the barrister",
              "Made by accountants (twowords)"]
got = fa.glue_mended(clued(PIECES_OLD), clued(PIECES_NEW))
check("a file holding several neighbours' words is mended with no joinedRows", {"2-across", "3-across", "5-across"} <= got, got)
check("a run of two clues' pieces is the neighbours'", "7-across" in got, got)
check("a replaced span holding a neighbour's run is mended", "10-across" in got, got)
check("a respaced count is no run", "12-across" not in got, got)
few = fa.glue_mended(clued(PIECES_OLD[:2] + PIECES_OLD[3:4]), clued(PIECES_NEW[:2] + PIECES_NEW[3:4]))
check("a file with fewer glued clues than COLUMN_GLUE_FILE stays held", not few, few)

# times-2160 16a: a neighbour's words standing whole where the reread has other words of its own ("better than" of 27 across for
# "with punishments"), however many clues of the file hold such words: the run is strong, a lone word is not (times-2396 14a).
SPLICE_OLD = ['"It matters not how strait the to gate, How charged better than the" (with)', "This competition seems to go one better than the talking mongoose",
              "Before the time is changed for one version", "By Tosti; French version"]
SPLICE_NEW = ['"It matters not how strait the gate, How charged with punishments the" (Henley)', "This competition seems to go one better than the talking mongoose",
              "Before the time is changed for one alone ?", "By Tosti; French version"]
got = fa.glue_mended(clued(SPLICE_OLD), clued(SPLICE_NEW))
check("a replaced span of a neighbour's whole words is mended in a file with one such clue", "1-across" in got, got)
check("a lone word shared with a neighbour's last line goes with the file's strong run", "3-across" in got, got)
alone = fa.glue_mended(clued(SPLICE_OLD[2:]), clued(SPLICE_NEW[2:]))
check("a lone word alone in a file is not enough", not alone, alone)

# times-2160 4d, times-2185 22d: a last word cut or garbled to a fragment is the reread's, in a file with nothing else glued.
FRAG_OLD = ["Chinaman's rc", "Very appealing, no ous", "Material for a top"]
FRAG_NEW = ["Chinaman's reward", "Very appealing, no doubt", "Material for a topcoat"]
got = fa.glue_mended(clued(FRAG_OLD), clued(FRAG_NEW))
check("a fragment last word is mended alone", {"1-across", "2-across"} <= got, got)
check("a word cut at a line's end stays held in a lone clue", "3-across" not in got, got)

# times-2381 17d: "Metallic tone (two trouble)" for "(two words)", "trouble (7)" the last line of 23a, level with it in the next
# column. level_lines measures that off the column lines (the whole lines of other columns level with one of the clue's own
# lines); a held stretch that is such a whole line, where the reread has words of its own (or the held clue ends), replaces the
# held clue, in a file of any count, annotated or not. A word inside a longer neighbour line, a line with no level box, and a
# word the reread merely lost from the middle stay held.
COLS = [[(100, 120, 100, 400, "trouble (7)."), (200, 220, 100, 400, "24 Sea dog by the door (4)")],
        [(100, 120, 500, 800, "17 Metallic tone (two words)"), (200, 220, 500, 800, "18 Attack by bear (4)")]]
LAID = {"1-across": ("Metallic tone (two words)", "5", None), "2-across": ("Attack by bear", "4", None)}
level = fa.level_lines({"djvu": COLS}, LAID)
check("a whole line of the next column level with the clue's line is measured", "trouble" in level.get("1-across", ()), level)
check("a line not level is not", "sea dog by the door" not in level.get("1-across", ()), level)
check("the clue's own line is not", "metallic tone two words" not in level.get("1-across", ()), level)
HEAD = [[(100, 120, 100, 400, "12 Does it tell when to say"), (118, 138, 100, 400, "Neigh ? (5,5).")], [(108, 126, 500, 800, "DOWN")]]
level_head = fa.level_lines({"en5": HEAD}, {"12-across": ("Down Neigh?", "5,5", None)})
check("the next column's heading is no clue's own line", "does it tell when to say" not in level_head.get("12-across", ()), level_head)
LOW = [[(300, 320, 100, 400, "trouble (7)."), COLS[0][1]], COLS[1]]
low = fa.level_lines({"djvu": LOW}, LAID)
check("the line with no box at the clue's height is not", "trouble" not in low.get("1-across", ()), low)

CROSS_NEW = clued(["Metallic tone (two words)", "Sea dog", "Fruit"])
CROSS_OLD = clued(["Metallic tone (two trouble)", "Sea dog", "Fruit"])
got = fa.glue_mended(CROSS_OLD, CROSS_NEW, level)
check("a lone measured stray line is the reread's", got == {"1-across"}, got)
got = fa.glue_mended(CROSS_OLD, CROSS_NEW, low)
check("the same word with no box at that height stays held", not got, got)
got = fa.glue_mended(CROSS_OLD, CROSS_NEW)
check("no evidence, no change", not got, got)
CROSS_OLD["entries"][0]["annotation"] = {"definition": "Metallic tone"}
got = fa.glue_mended(CROSS_OLD, CROSS_NEW, level)
check("an annotated clue goes too", got == {"1-across"}, got)
other = clued(["Metallic tune (two trouble)", "Sea dog", "Fruit"])
check("a held clue differing by another word too stays", not fa.glue_mended(other, CROSS_NEW, level), "")
# "by" is a word of a longer neighbour line, level with the clue's second line: a reread without it is no evidence.
by_level = fa.level_lines({"djvu": [[(200, 220, 100, 400, "24 Sea dog by the door (4)")], COLS[1]]}, LAID)
by_new = clued(["Metallic tone (two words)", "Attack bear", "Fruit"])
by_old = clued(["Metallic tone (two words)", "Attack by bear", "Fruit"])
check("a word inside a longer neighbour line stays held", not fa.glue_mended(by_old, by_new, by_level), by_level)
# a word the reread lost from the middle, whole line or not, is no evidence either.
mid_old = clued(["Metallic trouble tone (two words)", "Sea dog", "Fruit"])
check("a mid-clue word the reread lost stays held", not fa.glue_mended(mid_old, CROSS_NEW, level), "")

# without_edge_marks: one short mark left of the numbers is the page's neighbouring print, not the line's first word.
EDGE = [[(2047, y, 2200, y + 20, "13 Insect in a heap on")] for y in (100, 140, 180)] + \
       [[(2019, 200, 2034, 210, "ns"), (2071, 198, 2168, 218, "the roof (7).")]]
kept = fa.without_edge_marks(EDGE, (2000, 2220, 2220, 50))
check("one margin mark is dropped", all(w[4] != "ns" for ws in kept for w in ws), kept)

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
