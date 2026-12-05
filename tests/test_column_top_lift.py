"""measured_columns, clipped_top_strips, lifted_words (a column whose first line the clue box's top edge cuts: Independent 1999-03-12
No 3868's third column, "no way out" under the edge, "book of useful hints" and "Accused left in a pickle" above it) and split_across's
straddling number (two columns' first lines under the grid read as one box: Times 1961-11-22 No 9843 "4 Done by turnspits ? 22 i.e. ...",
1963-04-26 No 10283 "6 Riot rule might in-\"'22 Joseph"). A plain script; the words are the cached RapidOCR readings."""
import os
import sys
import tempfile

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "tools")
import file_archive_org_puzzles as fa

BOX = (166, 4165, 1441, 5301)
# Words of the window read in BOX: three columns of lines (the third's first, "no way out", starts 1 px under the edge).
INSIDE = [(323, 4185, 446, 4215, "ACROSS"), (248, 4216, 495, 4244, "Fly home by way of"), (248, 4243, 494, 4272, "Luxembourg in the"),
          (248, 4271, 540, 4300, "dark? Absolutely! (3-5)"), (248, 4298, 493, 4326, "No time for articles"),
          (616, 4189, 930, 4220, "to lose heart, maybe? (6)"), (571, 4216, 924, 4250, "23 Stolen biscuits originally"),
          (616, 4248, 844, 4274, "seen in picture (8)"), (610, 4274, 881, 4306, "Hard to get into dirty"),
          (984, 4166, 1205, 4192, "no way out (3-2-3)"), (984, 4191, 1214, 4218, "Lots of whitewash"),
          (983, 4217, 1284, 4249, "deliveries in small open"), (983, 4247, 1141, 4274, "vessels (5-3)")]
# The same page read in a window that began higher.
ABOVE = [(985, 4108, 1285, 4135, "book of useful hints (10)"), (986, 4138, 1289, 4161, "Accused left in a pickle"),
         (982, 4164, 1206, 4192, "no way out (3-2-3)"), (984, 4192, 1214, 4217, "Lots of whitewash")]

cols = fa.measured_columns(INSIDE)
assert len(cols) == 3, cols

strips = fa.clipped_top_strips(INSIDE, BOX)
# Only the third column is cut: the first opens on a heading, the second 24 px under the edge (a step is ~28).
assert len(strips) == 1 and strips[0][0] <= 984 and strips[0][2] >= 1284, strips
assert strips[0][1] < BOX[1] < strips[0][3], strips

lifted = fa.lifted_words(INSIDE, ABOVE, BOX)
texts = [w[4] for w in lifted]
assert "book of useful hints (10)" in texts and "Accused left in a pickle" in texts, texts
assert texts.count("no way out (3-2-3)") == 1 and texts.count("Lots of whitewash") == 1, texts
assert len(lifted) == len(INSIDE) + 2, texts

# A line above that is not the column's own (a gap of two lines, another column's x) is not taken.
FAR = [(985, 4000, 1285, 4027, "far above"), (300, 4130, 400, 4160, "other column")]
assert fa.lifted_words(INSIDE, FAR, BOX) == INSIDE

# A column that opens on a clue number is whole.
OWN = [(10, 100, 200, 126, "7 Lots of whitewash"), (10, 128, 200, 154, "deliveries in small"), (10, 156, 200, 182, "vessels (5-3)")]
assert fa.clipped_top_strips(OWN, (0, 98, 300, 300)) == []

# split_across: the gutter at x = 810 (9843) and 775 (10283).
a = (564, 4770, 1291, 4815, "4 Done by turnspits ? 22 i.e., three ells, with one ell finally")
got = fa.split_across([a], [810], 29)
assert [w[4] for w in got] == ["4 Done by turnspits ?", "22 i.e., three ells, with one ell finally"], got
b = (498, 4674, 1215, 4707, "6 Riot rule might in-\"'22 Joseph,  the bottleand make it")
got = fa.split_across([b], [775], 29)
assert len(got) == 2 and got[1][4].startswith("22 Joseph") and got[0][4] == "6 Riot rule might in-", got
# A row with no second number at the gutter stays whole (a notice across both columns).
c = (498, 4674, 1215, 4707, "5 Moussorgsky's agile little fellow had a nip at X, as the notice says in full")
assert fa.split_across([c], [775], 29) == [c]
print("ok")
