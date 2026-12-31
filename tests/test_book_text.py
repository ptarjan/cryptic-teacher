#!/usr/bin/env python3
# What a book's own page settles is put right (tools/book_text.py), and what it
# leaves in doubt is left as read, for the checks after it to refuse.
#
#     python3 tests/test_book_text.py
import _path  # puts tools/ on sys.path
import acquire_book
import book_text
import parse_penguin_book as ppb
from _check import silent_noted_got_want as check, fails as failed
from light_spec import build_spec


def clue(number, count, text="Some words here", **more):
    return {"number": number, "clue": text, "enumeration": count, **more}


# A linked label that names each further light's direction (The Herald's).
for line, want in [("8, 27ac Mix night-drugs, please (8,8)", ("8,27", {"27": "across"})),
                   ("1,16dn Justice for circus animal? (7,6)", ("1,16", {"16": "down"})),
                   ("3, 6ac, 19ac They're not crude (4,5,3)", ("3,6,19", {"6": "across", "19": "across"})),
                   ("18, 23 What prizewinners must do (4,2)", ("18,23", None)),
                   ("24, 24dn What oldie has enjoyed (4-4)", ("24,24", {"24": "down"})),
                   ("24ac, 24ac What oldie has enjoyed (4-4)", (None, None)),
                   ("8 27 across is a clue to this (4)", (None, None))]:
    got = ppb.parse_clue_chunk(line)
    check(line, (got["number"], got.get("linkSides")), want)
check("see 8dn", ppb.parse_clue_chunk("27 see 8dn"), clue("27", None, "see 8dn"))
across, down, _, damage = build_spec(
    {"across": [clue("1", "6"), ppb.parse_clue_chunk("27 see 8dn")],
     "down": [clue("2", "6"), ppb.parse_clue_chunk("8, 27ac Mix night-drugs, please (8,8)")]})
check("27 across is the linked light, once", [(n, size) for n, size, *_ in across], [(1, 6), (27, 8)])
check("the leader keeps its own length", [(n, size) for n, size, *_ in down], [(2, 6), (8, 8)])
check("nothing out of order", damage, [])

# One number in both lists: the down light is no repeat of the across one, its "See" numbered or not.
for name, see in [("numbered", clue("24", None, "See 24 ac")), ("its number lost", clue(None, None, "See 24"))]:
    across, down, _, damage = build_spec(
        {"across": [clue("22", "6"), ppb.parse_clue_chunk("24, 24dn What oldie has enjoyed (4-4)")],
         "down": [clue("22", "6"), see]})
    check(f"24, 24dn, {name}", ([(n, size) for n, size, *_ in across], [(n, size) for n, size, *_ in down], damage),
          ([(22, 6), (24, 4)], [(22, 6), (24, 4)], []))

# A clue that opens on another clue's number loses its own number, and keeps the other.
across, *_ = build_spec({"across": [clue("21", "7"), ppb.parse_clue_chunk("23 29 from vales (5)")], "down": []})
check("23 29 from vales", (across[1][0], across[1][3]["clue"]), (23, "29 from vales"))

# A count that lost its commas: the light opposite says what it is.
a = [clue("1", "3333"), clue("5", "7"), clue("9", "12")]
check("(3333) opposite a 12", (book_text.joined_counts(a, []), a[0]["enumeration"]), (1, "3,3,3,3"))
for name, a, d in [("no length opposite agrees", [clue("1", "3333"), clue("9", "11")], []),
                   ("the light opposite has no count", [clue("1", "3333"), clue("9", None)], []),
                   ("two breaks give one length", [clue("1", "1112"), clue("9", "14")], [])]:
    was = [c["enumeration"] for c in a]
    check(name, (book_text.joined_counts(a, d), [c["enumeration"] for c in a]), (0, was))

# A figure that could be a word, in a count that comes to more than a light holds.
a = [clue("1", "2,14"), clue("5", "5"), clue("9", "7")]
check("(2,14) opposite a 7", (book_text.joined_counts(a, []), a[0]["enumeration"]), (1, "2,1,4"))
for name, a in [("(2,14) opposite an 8", [clue("1", "2,14"), clue("9", "8")]),
                ("(8,8) is over two lights", [clue("1", "8,8"), clue("9", "7")]),
                ("(11,4) fills one light", [clue("1", "11,4"), clue("9", "6")]),
                ("either of two figures could be closed up", [clue("1", "12,11"), clue("9", "5")])]:
    was = [c["enumeration"] for c in a]
    check(name, (book_text.joined_counts(a, []), [c["enumeration"] for c in a]), (0, was))

# A linked label that lost its first number: the other light's "See 12" names it.
def linked(number="19", see="See 12", count="2,3,3,3,3,3,5", ends=("5", "5")):
    return [clue("1", ends[0]), {**clue(number, count), "clue": "Anon-U hooter"},
            {**clue(None, None), "clue": see}, clue(None, ends[1])]


for name, given, want in [("opposite each other, they halve it", linked(), "12,19"),
                          ("an odd count has no halves", linked(count="2,3,3,3,3,3,4"), "19"),
                          ("the redirect names another clue", linked(see="See 1"), "19"),
                          ("the clue has no number of its own", linked(number=None), None),
                          ("a count one light holds", linked(count="2,3,5"), "19")]:
    book_text.lost_leader(given)
    check(name, given[1]["number"], want)

# Words: one answer is taken, two or none leave the clue as read.
for text, want in [("According to Spooner, sensible man can be found ona ship",
                    "According to Spooner, sensible man can be found on a ship"),
                   ("Underground group needs itto change", "Underground group needs it to change"),
                   ("Transport just a litde hackneyed?", "Transport just a little hackneyed?"),
                   ("Alternate aiways", "Alternate always"),
                   ("Cunning retrogressive politician — a ~ shabby fellow",
                    "Cunning retrogressive politician — a shabby fellow"),
                   ("Has to enter Anglican church to do some ) engraving",
                    "Has to enter Anglican church to do some engraving"),
                   ("Academic halls located by Croy", "Academic halls located by Croy"),
                   ("Losing head, bint finished with betrothed", "Losing head, bint finished with betrothed"),
                   ("Rulertakingabit offruit", "Rulertakingabit offruit"),
                   ("“1 ~ Piece of bad luck", "“1 ~ Piece of bad luck"),
                   ("Regular West End occurence", "Regular West End occurence"),
                   ("Mix night-drugs, please", "Mix night-drugs, please")]:
    check(text, book_text.mended(text, "6"), want)

# A titled jigsaw is a puzzle of its own, not the rest of a Down list.
letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
jigsaw = "\n".join(["42  Perimetrical  Jigsaw", "Around  the  perimeter  goes  a  proverb.  Other  solutions  must",
                    "be  arranged  jigsaw-wise.  (3,4)  is  its  middle.",
                    *(f"{i}  Relates  badly  to  a  studio  (7)" for i in range(1, 15))])
check("a jigsaw page is no continuation", ppb.is_continuation_leaf(jigsaw), False)
puzzle = ppb.build_puzzle(1, 0, [], [jigsaw])
check("its clues", (puzzle["mode"], len(puzzle["clues"]), puzzle["clues"][0]["clue"]),
      ("jigsaw", 14, "Relates badly to a studio"))
check("its instructions", puzzle["preamble"],
      "Perimetrical Jigsaw. Around the perimeter goes a proverb. Other solutions must "
      "be arranged jigsaw-wise. (3,4) is its middle.")
check("a page with no title is still a continuation",
      ppb.is_continuation_leaf("\n".join(f"{i} Old Bob drinks (8)" for i in range(11, 24))), True)
whole = [clue(None, "5", f"{c}, a clue") for c in letters]
check("a whole lettered list", acquire_book.jigsaw_gap(whole), None)
check("a letter lost", acquire_book.jigsaw_gap(whole[:7] + whole[8:]),
      "its lettered list is not whole: no clue for H")
check("a number lost", acquire_book.jigsaw_gap([clue("1", "5"), clue("2", "5"), clue("4", "5")]),
      "its numbered list is not whole: clue 3 is printed 4")
check("a count lost", acquire_book.jigsaw_gap([clue(None, "5"), clue(None, None)]), "clue 2 closes on no count")
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
