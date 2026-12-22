"""CUT_COUNTLESS: a close-up reply holding a neighbour's tail over a clue that printed no count is cut to the clue, but not where the
lines only run to the reply's end (a column's foot). LONE_JOINED: a letter-spaced word the lexicon has is closed up when a reader has
the same letters. On replies the model gave (plain script)."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import ocr_clues

assert _path.__file__

reply = "6 Crete or its capital (6)\n7 Ask for one and depart\n15 A little 28 across comes"
assert fa.garbled_own(reply, "7-down", 6) == "7 Ask for one and depart"
readers = ["7 Ask for one and depart", "7 Ask for one and depart"]
assert fa.garbled_accept(reply, "7-down", 6, (), readers[0], readers) == ("Ask for one and depart", "6")

foot = "person?) (4)\n15 With her this"  # the clue goes on at the head of the next column
assert fa.garbled_own(foot, "15-across", 3, ["15 With her this", "15 With her this"]) == foot
assert fa.garbled_accept(foot, "15-across", 3, (), "15 With her this", ["15 With her this", "15 With her this"]) is None

assert fa.garbled_own("(7)\n7 A thing of this sort (5)", "7-down", 5) == "7 A thing of this sort (5)"  # a count line opens no clue
wrong = "(9)\n17 Little Diana\n(Burns). (8)"
assert fa.garbled_own(wrong, "17-down", 5) == wrong  # a count that does not fill the light: as it was

assert ocr_clues.lone_joined("M e d iterranean island") == "Mediterranean island"
assert ocr_clues.lone_joined("looking like s e a movement") == "looking like sea movement"
assert ocr_clues.lone_joined("U n d e rground it must") == "Underground it must"
assert ocr_clues.lone_joined("Includes b o w wine") == "Includes bow wine"
assert ocr_clues.lone_joined("out on a s e a") == "out on a s e a"  # "a sea" or "asea"
assert ocr_clues.lone_joined("has de p a r t e d") == "has de p a r t e d"  # spaced_joined's: "departed", never "de parted"

reply = "18 M e d iterranean\nisland (5)"
reader = "18 M e d iterranean island (5)"
assert fa.garbled_accept(reply, "18-across", 5, (), reader, [reader]) == ("Mediterranean island", "5")
other = "18 M e d iterranean isle (5)"
assert fa.garbled_accept(reply, "18-across", 5, (), other, [other]) is None  # no reader has the reread's letters
