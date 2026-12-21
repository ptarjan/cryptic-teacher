#!/usr/bin/env python3
# SUB_WORDY: a sub-column cut only the word-level reading finds (stray figures in a cluster of their own, taken for a second column of clue
# numbers) is dropped where the line-level readings' numbered lines run across it; LINE_CONTINUED: the last word of such a line, starting
# near the grid's edge and ending past the window's, is not a speck.
#
#     python3 tests/test_sub_wordy.py
#
# ftcryptic-80 (FT 1966-06-24), right window x 634-1013: the word-level reading has "1", "4", "1m", "4" at x 918-947, y 4407-4757, and the
# window was cut at x 917; "26 Pussy gives a talk although" (x 640-1024, one box in each line reader) lost "although" to the other
# sub-column. In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import os
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


def box(x0, y0, x1, text, h=20):
    return (x0, y0, x1, y0 + h, text)


NUMS = (4, 6, 7, 8, 13, 14, 15, 17, 24, 25, 26)
YS = [3780 + 45 * i for i in range(len(NUMS))]
STRAY = [(947, 4407, "1"), (933, 4559, "4"), (918, 4667, "1m"), (923, 4757, "4")]
WIN = [(634, 1013, 1013, 3700)]


def word_level(stray=True):
    """One box per word: the list's numbers alone, the stray figures at the foot."""
    rows = [[box(660, y, 672, str(n))] + [box(690, y, 760, "word")] for n, y in zip(NUMS, YS)]
    return rows + ([[box(x, y, x + 12, t)] for x, y, t in STRAY] if stray else [])


def line_level(width):
    """One box per line: "26 Pussy gives a talk although" runs `width` px from the number's x."""
    return [[box(660, y, 660 + width(n), f"{n} Clue words of the line")] for n, y in zip(NUMS, YS)]


word = word_level()
long_lines = line_level(lambda n: 364)      # every clue's first line runs to 1024, across x 917
short_lines = line_level(lambda n: 150)     # the lines end at 810
ch, en5 = long_lines, [list(r) for r in long_lines]

old = fa.pooled_sub_cuts([ch, en5, word], WIN, 20)
check("old: the stray figures' cut is made", True, any(abs(c - 917) <= 1 for c in old))
dropped = []
new = fa.pooled_sub_cuts([ch, en5, word], WIN, 20, [word], [ch, en5], dropped)
check("new: lines run across it, no cut there", [], [c for c in new if c > 700])
check("new: the dropped cut is named", [917], dropped)
check("the cut left of the numbers stays", [c for c in old if c < 700], [c for c in new if c < 700])

# Lines that end before the cut: the second column is a column of print, the cut stands.
two = word_level(stray=False) + [[box(930, y, 942, str(n))] + [box(955, y, 1000, "word")] for n, y in zip((19, 21, 22, 25, 26), YS)]
dropped = []
kept = fa.pooled_sub_cuts([short_lines, short_lines, two], WIN, 20, [two], [short_lines, short_lines], dropped)
check("short lines: the word-level cut stands", True, any(abs(c - 929) <= 1 for c in kept))
check("short lines: nothing dropped", [], dropped)

# A cut a line-level reading finds itself stands, whatever its lines do.
pair = line_level(lambda n: 150) + [[box(930, y, 1000, f"{n} Right column line")] for n, y in zip((19, 21, 22, 25, 26), YS)]
dropped = []
kept = fa.pooled_sub_cuts([pair, pair, word], WIN, 20, [word], [pair, pair], dropped)
check("a line-level cut stands (the stray figures' cut 12 px away is its)", True, any(abs(c - 929) <= 20 for c in kept))
check("... and nothing is dropped", [], dropped)

# No numbered column before the cut in a line-level reading: nothing to measure it by, it stands.
dropped = []
fa.pooled_sub_cuts([[], [], word], WIN, 20, [word], [[], []], dropped)
check("no line-level reading: nothing dropped", [], dropped)

# A word-level cluster whose numbers open lines of words is a column of clues, whatever the line readers' joined boxes do: it stands.
two_cols = word_level(stray=False) + [[box(930, y, 942, str(n))] + [box(955, y, 1000, "word")] for n, y in zip((19, 21, 22, 25, 26), YS)]
dropped = []
kept = fa.pooled_sub_cuts([ch, en5, two_cols], WIN, 20, [two_cols], [ch, en5], dropped)
check("a column of clues the lines are joined across stands", ([], True), (dropped, any(abs(c - 929) <= 1 for c in kept)))

# Off: as it was.
fa.SUB_WORDY = False
dropped = []
check("switched off", old, fa.pooled_sub_cuts([ch, en5, word], WIN, 20, [word], [ch, en5], dropped))
fa.SUB_WORDY = True

# sub_columns, which asks window_cuts afresh of the word-level reading's own window, makes no cut where the pooling dropped one.
fa.SUB_CUTS.set(())
fa.SUB_DROPPED.set(())
check("the word-level window alone is cut at the stray figures", 2, len(fa.sub_columns(word, 20)))
fa.SUB_DROPPED.set((917,))
check("... not once the pooling dropped that cut", 1, len(fa.sub_columns(word, 20)))
fa.SUB_DROPPED.set(())

# LINE_CONTINUED: "5 Produces Ancient | Roman" (x 658-909, 946-1027, window edge 1013, grid edge 998): the last word is kept.
first, last = box(658, 3820, 909, "5 Produces Ancient", h=24), box(946, 3820, 1027, "Roman", h=24)
check("a word that follows the line", True, fa.line_continued(last, [first], 60))
check("... not a speck of one letter", False, fa.line_continued(box(946, 3820, 952, "'", h=24), [first], 60))
check("... not one on another line", False, fa.line_continued(box(946, 3900, 1027, "Roman", h=24), [first], 60))
check("... not one far from the line", False, fa.line_continued(last, [box(658, 3820, 800, "5 Produces", h=24)], 60))

if fails:
    raise SystemExit(f"{fails} failed")
print("ok")
