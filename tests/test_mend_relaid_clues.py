import _path  # puts tools/ on sys.path
import mend_relaid_clues as m


def test_pure_addition():
    assert m.pure_addition("Hold up that black stuff trimmed", "Hold up that black stuff trimmed with red.")
    assert m.pure_addition("Tropical tree-I note one", "Tropical tree-I \u2014 I note one")  # a dash is no word, the added I is
    assert not m.pure_addition("Cut it", "Cut it"), "nothing added"
    assert not m.pure_addition("Tea & coffee", "Tea a coffee"), "a word of the filed clue changed"
    assert not m.pure_addition("More than half the flat is on one side", "More than half the flat is one one side")


def test_lacks_blank():
    assert m.lacks_blank('"Ye have taken away the key" of (Luke)')
    assert not m.lacks_blank('"Ye have taken away the key of \u2014" (Luke)')
    assert not m.lacks_blank("Hold up that black stuff trimmed (6)"), "no quotation"


def test_undoes_correction():
    row = ["Buildings on with southerly bias?", "Buildings with southerly bias?", "OCR misread"]
    assert m.undoes_correction("Buildings on with southerly bias?", row)
    assert not m.undoes_correction("New buildings with southerly bias?", row)
    assert not m.undoes_correction("Buildings on with southerly bias?", None), "never corrected"


def test_stray_tail():
    assert m.stray_tail("She's always back at 10!", "She's always back at 10! I")
    assert m.stray_tail("Fur felt design dug up from somewhere or other!", "Fur felt design dug up from somewhere or other! And")
    assert not m.stray_tail("Typical home in store for 4?", "Typical home in store for 4? down?")
    assert not m.stray_tail("Hold up that black stuff trimmed", "Hold up that black stuff trimmed with red")


def test_unheld():
    # a filed word a letter off, put back by the filer's held spelling over a word both readers print right, goes back to the readers' word
    assert m.unheld("Warm coverings by a couple of firms on Sunday", "Warm coverings by a couple on firms on Sunday") == "Warm coverings by a couple of firms on Sunday"
    assert m.unheld("Natural tendency in one's character to sing.", "Natural tendency in one's character to song.") == "Natural tendency in one's character to sing."
    assert m.unheld("Hold up that black stuff trimmed", "Hold up that black stuff trimmed") == "Hold up that black stuff trimmed"
    assert m.unheld("They sat in the quarreis", "They sat in the quarrels") == "They sat in the quarrels", "a slip both readers share is no word: the filed spelling stands"
    assert m.unheld(None, "Hold up that black stuff") == "Hold up that black stuff"
    assert m.unheld("a b c", "a b") == "a b", "the words do not stand one for one"


def test_stops_mid_clue():
    assert m.stops_mid_clue("In which (as Macbeth said) blood. will have blood.", "In which (as Macbeth said) blood will have blood.")
    assert m.stops_mid_clue("The sort of story over in no more than a! flick!", "The sort of story over in no more than a flick!")
    assert not m.stops_mid_clue("Hold up that black stuff trimmed with red.", "Hold up that black stuff trimmed with red.")
    assert not m.stops_mid_clue("Fine. Then go on.", "Fine. Then go on."), "the laid text stops there too"


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
print("ok")
