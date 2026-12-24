#!/usr/bin/env python3
# SUB_BANDS / PROSE_WINDOWS / NUMBER_LEVEL / CLAIMED_RUN: the clue text of a Gale Times page of the 1930s read column by column, and the
# write gate letting the clean reading replace a held clue the neighbouring column's words were spliced into.
#
#     python3 tests/test_sub_bands.py
#
# times-940 (1933-02-10) and times-2042 (1936-08-31), from the cached words of their pages (tests/fixtures/sub_bands_words.json: the words of
# the ch, en5 and times readers right of x 2000, from the grid's foot to the page's last line). In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import json
import os
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def line(y0, x0, text, w=170, h=22):
    return (y0, y0 + h, x0, x0 + w, text)


# SUB_BANDS: the ACROSS list goes on in the second sub-column over the DOWN heading centred on the gutter, DOWN starts in the first
# sub-column under it and goes on in the second.
first = [line(0, 2040, "1 Across one."), line(40, 2040, "6 Across six."), line(80, 2170, "DOWN", w=90),
         line(120, 2040, "1 Down one."), line(160, 2040, "2 Down two.")]
second = [line(0, 2230, "9 Across nine."), line(40, 2230, "10 Across ten."), line(120, 2230, "3 Down three."), line(160, 2230, "4 Down four.")]
text = lambda lines: [ln[4] for ln in lines]
check("a heading across the gutter starts a band", ["1 Across one.", "6 Across six.", "9 Across nine.", "10 Across ten.", "DOWN",
                                                    "1 Down one.", "2 Down two.", "3 Down three.", "4 Down four."],
      text(fa.band_order([first, second], 22)))
fa.SUB_BANDS = False
check("switched off, one sub-column after the other", ["1 Across one.", "6 Across six.", "DOWN", "1 Down one.", "2 Down two.",
                                                       "9 Across nine.", "10 Across ten.", "3 Down three.", "4 Down four."],
      text(fa.band_order([first, second], 22)))
fa.SUB_BANDS = True
plain_subs = [[line(0, 2040, "1 Across one."), line(40, 2040, "6 Across six.")], [line(0, 2230, "9 Across nine."), line(40, 2230, "10 Across ten.")]]
check("no heading, the sub-columns stay as they were", [ln for sub in plain_subs for ln in sub], fa.band_order(plain_subs, 22))
inside = [[line(0, 2040, "ACROSS", w=100), line(40, 2040, "1 Across one."), line(80, 2040, "DOWN", w=100), line(120, 2040, "1 Down one.")],
          [line(0, 2230, "9 Across nine."), line(40, 2230, "3 Down three.")]]
check("a heading over its own sub-column only starts no band", [ln for sub in inside for ln in sub], fa.band_order(inside, 22))
check("one sub-column", first, fa.band_order([first], 22))

# NUMBER_LEVEL: the "23" box (y 3163-3181) falls on the edge of "but not eggs." (3148-3172), the line above, and the line it opens
# ("As if in a word.", 3161-3187) is the nearest by middle.
col = [(3123, 3147, 2040, 2215, "Broadcasts may"), (3148, 3172, 2040, 2215, "but not eggs."), (3163, 3181, 2221, 2241, "23"),
       (3161, 3187, 2246, 2400, "As if in a word."), (3190, 3214, 2221, 2241, "24"), (3190, 3214, 2246, 2400, "Man from old drama.")]
check("a number joins the line it opens", ["Broadcasts may", "but not eggs.", "23 As if in a word.", "24 Man from old drama."],
      [m[4] for m in fa.merge_rows(col)])
fa.NUMBER_LEVEL = False
check("switched off, the line above took it", ["Broadcasts may", "but not eggs. 23 As if in a word.", "24 Man from old drama."],
      [m[4] for m in fa.merge_rows(col)])
fa.NUMBER_LEVEL = True
check("a number with no line right of it is as it was", [(10, 30, 5, 25, "7")], fa.number_levelled([(10, 30, 5, 25, "7")]))

# PROSE_WINDOWS: a window of the page's prose is no part of the clue text (en5's "down Park IRish TEMiPlE" opened its DOWN list); never the only one.
clues = [line(40 * i, 2040, f"{i + 1} Clue number {i + 1} here (5)") for i in range(14)]
prose = [line(40 * i, 1500, "A line of the page's ordinary prose set in a column") for i in range(14)]
check("the prose window is not read", "\n".join(ln[4] for ln in clues), fa.column_text([prose, clues]))
check("the prose window alone is read", "\n".join(ln[4] for ln in prose), fa.column_text([prose]))
fa.PROSE_WINDOWS = False
check("switched off, the prose is read first", "\n".join(ln[4] for ln in prose + clues), fa.column_text([prose, clues]))
fa.PROSE_WINDOWS = True


# CLAIMED_RUN: times-2042, 7 down "What to do with gests conviction mistletoe at Christ (mas three words)": "gests conviction", two words, stand whole
# in 1 down's "suggests conviction" and the reread has them out; 14 down "Repulsive folk do mountains" has 5 down's "mountains" in it.
def puzzle(**clues):
    return {"id": "times-0", "entries": [{"number": int(k.split("_")[0]), "direction": k.split("_")[1], "length": 5,
                                          "clue": {"text": t}} for k, t in clues.items()]}


held_7 = "What to do with gests conviction mistletoe at Christ (mas three words)"
read_7 = "What to do with mistletoe at Christ- mas (three words)"
check("a run of two words the other clue holds whole is strong", 2, fa.glued_run(held_7, read_7, {"1-down": "Broadly, it suggests conviction"}))
check("one word it shares is weak", 1, fa.glued_run("Repulsive folk do mountains", "Repulsive folk do it", {"5-down": "Call of the mountains"}))
fa.CLAIMED_RUN = False
check("switched off, weak", 1, fa.glued_run(held_7, read_7, {"1-down": "Broadly, it suggests conviction"}))
fa.CLAIMED_RUN = True
held = puzzle(**{"7_down": held_7, "14_down": "Repulsive folk do mountains", "1_down": "Broadly, it suggests conviction",
                 "5_down": "Call of the mountains", "8_down": "Willie Winkie"})
reread = puzzle(**{"7_down": read_7, "14_down": "Repulsive folk do it", "1_down": "Broadly, it suggests conviction",
                   "5_down": "Call of the mountains", "8_down": "Willie Winkie"})
check("both spliced clues are the reread's", ["14-down", "7-down"], sorted(fa.glue_counted(held, reread)))
fa.CLAIMED_RUN = False
check("switched off, a file with two weak runs is left", [], sorted(fa.glue_counted(held, reread)))
fa.CLAIMED_RUN = True

# The cached words of the two pages, read as fa.run reads them: cuts pooled over the readers, notices and joined gaps from the word-level reader.
FIXTURE = json.loads((Path(__file__).resolve().parent / "fixtures" / "sub_bands_words.json").read_text())


def read(page):
    """{reader: {(direction, numbers): clue text}} for ch and en5 of the page."""
    data = FIXTURE[page]
    gbox = tuple(data["gbox"])
    rapid = {k: [[tuple(w)] for w in data[k]] for k in ("ch", "en5", "times")}
    every = [ws for rows in rapid.values() for ws in rows]
    split = fa.under_gutter(every, gbox, None)
    main = [e for e in fa.windows(gbox, None, 40, None, None, split, None, None, None) if len(e) == 4]
    gutters = [e[1] for e in main[:-1]]
    fa.NOTICE_BOXES.set(frozenset(fa.across_notices({"djvu": [], **rapid}, gutters, ["times"])))
    fa.JOINED_GAPS.set(fa.gap_rows([w for ws in rapid["times"] for w in ws], gutters))
    fa.set_sub_cuts([[], *rapid.values()], gbox, None, 40, None, None, split, None, None, None, fa.word_boxes(rapid))
    out = {}
    for reader in ("ch", "en5"):
        cols = fa.columns(rapid[reader], gbox, None, 40, None, None, split, None, None, None)
        parsed, _ = fa.parse(fa.column_text(cols), False)
        out[reader] = {(d, tuple(sorted(c["tokens"][0])) if c["tokens"] else ()): c["text"]
                       for d in ("across", "down") for c in (parsed or {}).get(d, ())}
    return out


p940, p2042 = read("940"), read("2042")
en5 = p940["en5"]
check("940: 5 down has no neighbour's words", "China town.", en5.get(("down", (5,))))
check("940: 8 down has no 'dogs are in the war', 'ren already hidden'", "City famed for its good temper.", en5.get(("down", (8,))))
check("940: 17 down is whole", "Not what one likes to find bred in the bone.", en5.get(("down", (17,))))
check("940: 20 down has no number in it", "Broadcasts may but not eggs.", en5.get(("down", (20,))))
check("940: 23 down is its own", "As if in a word.", en5.get(("down", (23,))))
check("940: 11 across has no '12 found on this side'", "Garment that Channel swimmers do.", en5.get(("across", (11,))))
check("940: 12 across is its own", "Better halves may be found on this side.", en5.get(("across", (12,))))
check("940: the across clues", {1, 6, 9, 10, 11, 12, 13, 15, 16, 19, 21, 22, 25, 26, 27},
      {k[1][0] for k in en5 if k[0] == "across" and k[1]})
check("940 ch: 5 down", "China town.", p940["ch"].get(("down", (5,))))
check("940 ch: 11 across", "Garment that Channel swimmers do.", p940["ch"].get(("across", (11,))))
check("940 ch: 23 down", "As if in a word.", p940["ch"].get(("down", (23,))))
check("2042: 7 down has no 'gests conviction'", "What to do with mistletoe at Christ- mas (three words)", p2042["en5"].get(("down", (7,))))
check("2042: 14 down has no 'mountains'", "Repulsive folk do it", p2042["en5"].get(("down", (14,))))
check("2042 ch: 14 down ends as the print does", True, p2042["ch"].get(("down", (14,)), "").endswith("folk do it"))
check("2042 ch: 7 down has nothing of 1 down", False, any(w in p2042["ch"].get(("down", (7,)), "") for w in ("gests", "conviction")))

# Each cause alone, on the same words (the 2042 reading was whole without SUB_BANDS and NUMBER_LEVEL; the prose windows are left of x 2000,
# out of the fixture, and the synthetic window above holds them).
fa.SUB_BANDS = False
off = read("940")["en5"]
check("940 switched off SUB_BANDS: DOWN's first half is read after ACROSS's second, 8 down is lost", None, off.get(("down", (8,))))
fa.SUB_BANDS = True
fa.NUMBER_LEVEL = False
off = read("940")["en5"]
check("940 switched off NUMBER_LEVEL: 20 down holds the 23", "Broadcasts may 23 but not eggs. As if in a word.", off.get(("down", (20,))))
check("940 switched off NUMBER_LEVEL: 23 down has no number", None, off.get(("down", (23,))))
fa.NUMBER_LEVEL = True

# EDGE_OVERHANG: times-2400 (1937-10-26), four print columns 4-6 px apart. The second column's lines end x 2383-2385, the third's start
# x 2392 and a bracket box opens at 2383, so the window edge opening_cut gives is 2382, inside the second column's print: its lines that
# end past it were dropped whole, leaving "slave (7)." with no "19 Hamlet's sort of" to open it (the word-level reader's lines end x 2380
# and stayed, so its pieces were laid in the neighbouring clues). A line that overhangs by less than a line stays in its column.
fa.NOTICE_BOXES.set(())
fa.JOINED_GAPS.set(())
fa.SUB_CUTS.set(())
fa.SUB_GAPS.set(())
page = (2027, 2236, 2759, 2984)
quarters = (2200, 2382, 2577, 2774)
boxes = [(2019, 3146, 2199, 3170, "10 Carried by women"), (2046, 3163, 2199, 3186, "for the sake of"),
         (2207, 3114, 2385, 3139, "19 Hamlet's sort of"), (2230, 3131, 2308, 3155, "slave (7)."),
         (2203, 3147, 2383, 3170, "20 Cutting remarks"), (2231, 3164, 2262, 3186, "(4)."),
         (2392, 3115, 2575, 3142, "18 A hill placed upon"), (2420, 3134, 2508, 3156, "a town (7).")]
second = lambda: [ln[4] for ln in fa.columns([[b] for b in boxes], page, None, 40, None, None, quarters, None, None, None)[1]]
check("EDGE_OVERHANG: lines ending 1-3 px past the edge stay in their column",
      ["19 Hamlet's sort of", "slave (7).", "20 Cutting remarks", "(4)."], second())
fa.EDGE_OVERHANG = False
check("switched off, the overhanging lines are dropped whole", False, "19 Hamlet's sort of" in second() or "20 Cutting remarks" in second())
fa.EDGE_OVERHANG = True

# STANDS_IN_FILE, OWNED_GAIN, TRIMMED_HELD in the corrected_clues gate: times-940 (1933-02-10) reread 12-11 06:21 gave clean clues
# ("City famed for its good temper.", "London lawbreakers used to foregather in this district of Europe.") but the filed file kept its
# held ones, which the neighbours' lines were laid in ("City famed for its dogs are in the war-good temper, ren already hidden", "London
# breakers used foregather in district of Europe, is more without us."): the reread fills no more lights than the file holds, so it
# does not improves() it and only corrected_clues takes it, which (a) lost 8 down's held neighbour words to the reread's shorter 2 down
# ("hidden" stood only in the held 8 down), (b) read "to", "this" and a note's bare "anag", words of several clues, as a gain from a
# neighbour (gains_neighbour), (c) had no TRIMMED_HELD. The words of the held and reread texts of 940, notes cut off.
import copy

PAIR = json.loads((Path(__file__).resolve().parent / "fixtures" / "held_reread_940.json").read_text())
# The rules are tried on the fixture alone: a hand correction since filed for the real times-940 (NAMED_KEPT) would hold its clue.
import fetch_puzzle
for row in [k for k in fetch_puzzle.SOURCE_CLUE_WRONG if k[0] == PAIR["held"]["id"]]:
    del fetch_puzzle.SOURCE_CLUE_WRONG[row]
fa.JOINED_HELD.set(True)
fixed = fa.corrected_clues(copy.deepcopy(PAIR["reread"]), copy.deepcopy(PAIR["held"]))
check("940: 8 down is its own", "City famed for its good temper.", fixed.get("8-down"))
check("940: 18 down is the reread's whole", "London lawbreakers used to foregather in this district of Europe.", fixed.get("18-down"))
check("940: 2 down keeps the 'hidden' only its held clue has", None, fixed.get("2-down"))
# The page prints 3 down as "Sent free." alone; the held "nation" is the end of 13 down's "illumi-nation" (NEIGHBOUR_TAIL).
check("940: 3 down drops the end of 13 down's broken word", "Sent free", fixed.get("3-down"))
check("940: 5 down still goes", "China town.", fixed.get("5-down"))
# NAMED_KEPT: a clue a source_clue_wrong row names was read off the page, so the same reread leaves its words and count alone.
RAN = lambda: (lambda new: (fa.keep_held_clues(new, copy.deepcopy(PAIR["held"])), {fa.entry_id(e): e["clue"]["text"] for e in new["entries"]})[1])(copy.deepcopy(PAIR["reread"]))
check("940: 8 down, no correction, takes the reread's clue", "City famed for its good temper.", RAN()["8-down"])
fetch_puzzle.SOURCE_CLUE_WRONG[(PAIR["held"]["id"], "8-down")] = ("City", "City famed", "Scan reads: ")
check("940: 8 down, corrected by hand, keeps its held clue",
      next(e["clue"]["text"] for e in PAIR["held"]["entries"] if fa.entry_id(e) == "8-down"), RAN()["8-down"])
del fetch_puzzle.SOURCE_CLUE_WRONG[(PAIR["held"]["id"], "8-down")]
fa.JOINED_HELD.set(False)
check("a gained word several clues have is nobody's gain", False,
      fa.gains_neighbour("Plain clue here", "Plain clue here pigeon", {"1-down": "a pigeon", "2-down": "pigeon too"}))
check("a gained word one clue has is that clue's", True,
      fa.gains_neighbour("Plain clue here", "Plain clue here pigeon", {"1-down": "a pigeon", "2-down": "other words"}))

# HYPHEN_ALONE: times-1308 (1934-04-20) 25 across "Nothing gets (5). no- 13 May be seen in the thing in return" shares "may be seen in the"
# with 13 across, and a run two clues share whole names no spliced one, so the clue number after the line-end hyphen was never looked at:
# the reread "Nothing gets nothing in return" was "already held".
held_1308 = puzzle(**{"25_across": "Nothing gets (5). no- 13 May be seen in the thing in return", "13_across": "May be seen in the Marylebone Road"})
check("a clue number after a line-end hyphen is a fault whatever run the clue shares", ["25-across"], sorted(fa.interleaved_lights(held_1308)))

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
