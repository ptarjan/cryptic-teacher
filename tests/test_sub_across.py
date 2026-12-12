#!/usr/bin/env python3
# LIST_PREFIX, EDGE_COLUMN, NUMBER_PADDED, SUB_ACROSS: a clue window holding two print columns is cut where the print has its columns, and a
# recogniser's box across the cut is split, so merge_rows no longer joins one column's line to the other's.
#
#     python3 tests/test_sub_across.py
#
# times-2042 (1936-08-31): the right window's first column ran down into a cricket report's figures ("14" at y 3348, "3" at y 3586: two
# falls) and had no cluster, so "18 Sandy end of 20 27 She let down" was one line. times-940 (1933-02-10): the right window's first column
# held two numbers (18, 19) over the foot of the list, so its one cluster made no cut; "20Broadcasts may" stood 17 px left of its number.
# In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import os
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def box(x0, y0, text, w=160, h=13):
    return (x0, y0, x0 + w, y0 + h, text)


# times-2042's right window: numbers 17-23 down the first column, the cricket report's 14 and 3 under them, 27-31 down the second.
left = [box(2399, 3025, "17 The way up Air sort"), box(2399, 3056, "18 Sandy end of"), box(2400, 3094, "21 The toes help at"),
        box(2402, 3127, "23 Does it look like"), box(2412, 3348, "14 Hammond played well"), box(2408, 3586, "3 Total (3 wkts.)")]
right = [box(2576, 3061, "27 She let down"), box(2587, 3098, "28 Piggish form"), box(2585, 3130, "29 Half a bark"),
         box(2580, 3144, "31 Orchid discovered")]
window = left + right
cols = fa.number_columns(fa.opening_numbers(window), 13)
check("the first column's list runs to the second fall", [[17, 18, 21, 23, 14], [27, 28, 29, 31]], [[n for _, n in c] for c in cols])
check("two columns of numbers make two cuts", [2398, 2575], fa.window_cuts(window, 13))
fa.LIST_PREFIX = False
fa.LEFT_PRINT = False  # (the lone second column stands beside the first's print: LEFT_PRINT cuts them apart, below)
check("LIST_PREFIX off: the column with two falls is none, one cluster makes no cut", [], fa.window_cuts(window, 13))
fa.LEFT_PRINT = True
check("LIST_PREFIX off, LEFT_PRINT: the lone column is cut from the print left of it", [2575], fa.window_cuts(window, 13))
fa.LIST_PREFIX = True
# A table's figures still fall as often as they rise, prefix or not.
table = [box(2040, 100 + 40 * i, f"{n} Winner of the race", w=179) for i, n in enumerate((9, 3, 7, 5, 8))]
check("a table's figures are no column", [], fa.number_columns(fa.opening_numbers(table), 20))

# times-940's right window: the first column's two numbers (18, 19) at the window's left edge, the second column's three (20, 23, 24).
first = [box(2411, 3117, "18 London law-", w=100), box(2439, 3132, "breakers used to", w=100), box(2415, 3177, "19 This fabulous", w=100)]
second = [box(2599, 3135, "20 Broadcasts", w=100), box(2599, 3165, "23 As if in", w=100), box(2599, 3181, "24 Man from old", w=100)]
check("a first column of two numbers, beside a second of three, is cut from it", [2410, 2598], fa.window_cuts(first + second, 14))
fa.EDGE_COLUMN = False
fa.LEFT_PRINT = False  # (LEFT_PRINT cuts the lone second column from the first's print as well: below)
check("EDGE_COLUMN off: one cluster, no cut", [], fa.window_cuts(first + second, 14))
fa.LEFT_PRINT = True
check("EDGE_COLUMN off, LEFT_PRINT: the lone column is cut from the print left of it", [2598], fa.window_cuts(first + second, 14))
fa.EDGE_COLUMN = True
check("a lone column of three numbers is not cut", [], fa.window_cuts(second, 14))
# The pair must stand at the window's left edge: two numbers in the middle of other print are not a column.
stray = [box(2411, 3117, "The words of the line", w=100), box(2500, 3132, "7 Not a column", w=100), box(2505, 3177, "9 Nor this", w=100)]
fa.LEFT_PRINT = False  # (LEFT_PRINT cuts a lone column from the print left of it: tests/test_left_print.py)
check("two numbers away from the window's edge are no first column", [], fa.window_cuts(stray + second, 14))
fa.LEFT_PRINT = True
check("LEFT_PRINT: the lone column is cut from the print left of it", [2598], fa.window_cuts(stray + second, 14))

# NUMBER_PADDED: the box opening on a number that starts left of the cut belongs right of it; a word box does not.
row = [box(2564, 3135, "to", w=28), box(2582, 3128, "20Broadcasts may", w=166)]
groups = fa._cut_rows([row], [2592], 14)
check("two groups", 2, len(groups))
check("the word stays left", [["to"]], [[w[4] for w in part] for part in groups[0]])
check("the number's box goes right", [["20Broadcasts may"]], [[w[4] for w in part] for part in groups[1]])
fa.NUMBER_PADDED = False
check("NUMBER_PADDED off: both boxes start left of the cut", 1, len(fa._cut_rows([row], [2592], 14)))
fa.NUMBER_PADDED = True

# SUB_ACROSS: a box across a cut is cut at the clue number beside it ("1 Not a bearded|16 City of Palestine.", times-940's first row) ...
across = box(2043, 3127, "1 Not a bearded|16 City of Palestine.", w=343, h=31)
pieces = fa.split_across([across], [2218], 14)
check("the box is cut in two", 2, len(pieces))
check("no piece holds both clues", False, any("bearded" in p[4] and "Palestine" in p[4] for p in pieces))
check("the second clue's words are whole", True, any("City of Palestine." in p[4] for p in pieces))
# ... and, with no number to cut at, where the word-level reading has white across the cut (SUB_GAPS).
words = [box(2043, 3200, "aaaa", w=40, h=14), box(2090, 3200, "bbbb", w=40, h=14), box(2290, 3200, "cccc", w=40, h=14), box(2340, 3200, "dddd", w=40, h=14)]
gaps = fa.gap_rows(words, [2218])
check("the word row has white at the cut", [(3200, 3214, 2218)], list(gaps))
line = box(2043, 3200, "aaaa bbbb cccc dddd", w=343, h=14)
halves = fa.joined_cut([line], gaps, [2218], 14)
check("the boxes across the white are two columns' lines", ["aaaa bbbb", "cccc dddd"], [h[4] for h in halves])
check("no gaps, no cut", [line], fa.joined_cut([line], (), [2218], 14))

# The reasons that only correct held clues follow the solution reads (Reason.corrects), not the queue's last tier.
registered = fix_reasons.registered()
for stem in ("20261231_2359_count_spliced", "20261229_2359_spliced_pieces", "20261231_2359_sub_across", "20261231_2359_edge_overhang", "20261231_2359_stands_in_file"):
    check(f"{stem} is a correcting reread", True, registered[stem].corrects)

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
